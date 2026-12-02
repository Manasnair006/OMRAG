from __future__ import annotations
import time
from typing import Optional
from ..config import settings
from ..db import repositories as repo
from ..db.session import conn
from . import embedding, keyword_index
from .model_manager import mm
from .vector_store import get_store

RRF_K = 60
W_DENSE, W_RRF = 0.7, 0.3


def rrf(lists: list[list[str]], k: int = RRF_K) -> dict[str, float]:
    """Reciprocal Rank Fusion over ranked id lists: score(d)=sum 1/(k+rank)."""
    s: dict[str, float] = {}
    for lst in lists:
        for r, i in enumerate(lst, 1):
            s[i] = s.get(i, 0.0) + 1.0 / (k + r)
    return s


def resolve_filters(f: Optional[dict]) -> Optional[list[str]]:
    """None = unfiltered; list = allowed doc_ids (possibly empty)."""
    if not f or not any(f.get(x) for x in ("file_types", "doc_ids", "date_from", "date_to")):
        return None
    q, a = "SELECT doc_id FROM documents WHERE status='indexed'", []
    if f.get("file_types"):
        q += f" AND modality IN ({','.join('?' * len(f['file_types']))})"; a += f["file_types"]
    if f.get("doc_ids"):
        q += f" AND doc_id IN ({','.join('?' * len(f['doc_ids']))})"; a += f["doc_ids"]
    if f.get("date_from"): q += " AND uploaded_at>=?"; a.append(f["date_from"])
    if f.get("date_to"): q += " AND uploaded_at<=?"; a.append(f["date_to"] + ("T23:59:59" if len(f["date_to"]) == 10 else ""))
    return [r["doc_id"] for r in conn().execute(q, a)]


def to_source(row: dict, score: float) -> dict:
    import json
    return {"source": row["file_name"], "page": row.get("page_no"), "type": row["doc_modality"], "score": round(score, 4),
            "text": row["text"], "start_time": row.get("start_time"), "end_time": row.get("end_time"),
            "bbox": json.loads(row["bbox"]) if row.get("bbox") else None,
            "chunk_id": row["chunk_id"], "doc_id": row["doc_id"]}


def _rerank(question: str, ids: list[str], rows: dict) -> list[str]:
    def load():
        from sentence_transformers import CrossEncoder
        return CrossEncoder(str(settings.rerank_path))
    with mm.use("reranker", load) as ce:
        sc = ce.predict([(question, rows[i]["text"]) for i in ids])
    return [i for i, _ in sorted(zip(ids, sc), key=lambda x: -x[1])]


def retrieve(question: str, k: Optional[int] = None, filters: Optional[dict] = None, mode: str = "hybrid",
             apply_threshold: bool = True, rerank: Optional[bool] = None) -> tuple[list[dict], dict]:
    """Score definition (0..1):  score = 0.7 * cosine(query, chunk)  +  0.3 * RRF / RRF_max
       cosine is the dense similarity clipped to [0,1] (0 if the chunk is absent from the dense list);
       RRF_max = 2/(RRF_K+1) is the best possible fused score (rank 1 in both legs), so a
       rank-1 hit found by only one leg can never score above 0.15 from rank alone."""
    k = k or settings.DEFAULT_K
    n = max(4 * k, 20)
    t: dict[str, float] = {}
    doc_ids = resolve_filters(filters)
    if doc_ids == []:
        return [], {"retrieval_s": 0.0}
    t_all = time.time()
    dense, kw = [], []
    if mode in ("dense", "hybrid"):
        t0 = time.time()
        qv = embedding.embed_texts([question], query=True)[0]
        t["embed_s"] = round(time.time() - t0, 3)
        t0 = time.time()
        dense = get_store().search("chunks", qv, n, doc_ids)
        t["dense_s"] = round(time.time() - t0, 3)
    if mode in ("bm25", "hybrid"):
        t0 = time.time()
        kw = keyword_index.search(question, n, doc_ids)
        t["bm25_s"] = round(time.time() - t0, 3)
    cos = {i: max(0.0, min(1.0, s)) for i, s, _ in dense}
    lists = [[i for i, _, _ in dense], [i for i, _ in kw]]
    lists = [l for l in lists if l]
    fused = rrf(lists)
    rrf_max = 2 / (RRF_K + 1)  # constant: best possible fused score (rank 1 in both legs)
    do_rerank = settings.USE_RERANKER if rerank is None else rerank
    order = [i for i, _ in sorted(fused.items(), key=lambda x: -x[1])]
    pool = order[: (max(3 * k, 15) if do_rerank else k)]
    rows = repo.get_chunks(pool)
    pool = [i for i in pool if i in rows]
    if do_rerank and pool:
        t0 = time.time()
        try:
            pool = _rerank(question, pool, rows)
        except Exception:
            pass
        t["rerank_s"] = round(time.time() - t0, 3)
    out = []
    for i in pool[:k]:
        s = W_DENSE * cos.get(i, 0.0) + W_RRF * (fused[i] / rrf_max)
        out.append(to_source(rows[i], s))
    if apply_threshold:
        out = [o for o in out if o["score"] >= settings.RELEVANCE_THRESHOLD]
    t["retrieval_s"] = round(time.time() - t_all, 3)
    return out, t
