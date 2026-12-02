"""Benchmark runner (UC-10). Eval-set JSON: {"questions":[{question,expected_file,expected_page_or_time,modality,cross_modal}],
"references":[{file,type:"asr"|"ocr",text}]}  or a CSV with the question columns.
Multiple gold items: separate with ';' (expected_file and expected_page_or_time are aligned)."""
from __future__ import annotations
import asyncio, csv, json, logging, threading, time
from pathlib import Path
from typing import Callable, Optional
from ..config import settings
from ..db import repositories as repo
from ..db.session import tx
from . import retrieval

log = logging.getLogger("omrag.eval")
_lock = threading.Lock()
_state = {"status": "idle", "progress": "", "run_id": None}

TARGETS = [("recall_at_5", "Recall@5", 0.80, ">=", ""), ("asr_wer", "ASR WER", 0.20, "<=", ""), ("ocr_accuracy", "OCR accuracy", 0.90, ">=", ""),
           ("faithfulness", "Faithfulness", 0.85, ">=", ""), ("citation_correctness", "Citation correctness", 0.90, ">=", ""),
           ("retrieval_s", "Retrieval latency", 2.0, "<=", "s"), ("peak_ram_mb", "Peak RAM", 7000, "<=", "MB")]


def load_eval_set(path: str) -> tuple[list[dict], list[dict]]:
    p = Path(path).expanduser()
    if not p.is_file():
        raise ValueError(f"Evaluation file not found: {p}")
    if p.suffix.lower() == ".csv":
        qs, refs = list(csv.DictReader(p.open(encoding="utf-8-sig"))), []
    else:
        d = json.loads(p.read_text(encoding="utf-8"))
        qs, refs = (d, []) if isinstance(d, list) else (d.get("questions", []), d.get("references", []))
    for q in qs:
        if not q.get("question") or not q.get("expected_file"):
            raise ValueError("Every evaluation question needs 'question' and 'expected_file'.")
        cm = q.get("cross_modal", False)
        q["cross_modal"] = cm if isinstance(cm, bool) else str(cm).strip().lower() in ("1", "true", "yes")
        q["expected_page_or_time"] = str(q.get("expected_page_or_time") or "")
    return qs, refs


def _tsec(x: str) -> float:
    parts = [float(v) for v in x.strip().split(":")]
    return sum(v * 60 ** i for i, v in enumerate(reversed(parts)))


def parse_loc(s: str):
    s = (s or "").strip()
    if not s: return None
    if "-" in s or ":" in s:
        a, _, b = s.partition("-")
        return ("time", (_tsec(a), _tsec(b or a)))
    return ("page", int(float(s)))


def is_gold(src: dict, file: str, loc) -> bool:
    if src["source"] != file: return False
    if loc is None: return True
    if loc[0] == "page": return src.get("page") == loc[1]
    a, b = loc[1]
    return src.get("start_time") is not None and src["start_time"] <= b and (src.get("end_time") or src["start_time"]) >= a


def golds(q: dict) -> list[tuple[str, object]]:
    files = [f.strip() for f in q["expected_file"].split(";") if f.strip()]
    locs = (q["expected_page_or_time"].split(";") + [""] * len(files))[: len(files)]
    return [(f, parse_loc(l)) for f, l in zip(files, locs)]


def score_question(q: dict, srcs: list[dict]) -> dict:
    g = golds(q)
    rank = next((i for i, s in enumerate(srcs, 1) if any(is_gold(s, f, l) for f, l in g)), None)
    def rec(k): return sum(1 for f, l in g if any(is_gold(s, f, l) for s in srcs[:k])) / len(g)
    return {"rank": rank, "recall_at_5": rec(5), "recall_at_10": rec(10), "rr": 1 / rank if rank else 0.0, "hit": bool(rank and rank <= 5)}


def _agg(rows: list[dict]) -> dict:
    n = max(1, len(rows))
    return {"recall_at_5": round(sum(r["recall_at_5"] for r in rows) / n, 4), "recall_at_10": round(sum(r["recall_at_10"] for r in rows) / n, 4),
            "mrr": round(sum(r["rr"] for r in rows) / n, 4)}


def _doc_by_name(name: str):
    return repo.one("SELECT * FROM documents WHERE file_name=? AND status='indexed'", (name,))


def _ref_metrics(refs: list[dict]) -> tuple[Optional[float], Optional[float]]:
    wers, accs = [], []
    for r in refs:
        d = _doc_by_name(r["file"])
        if not d: continue
        if r["type"] == "asr":
            import jiwer
            t = repo.one("SELECT full_text FROM transcripts WHERE doc_id=?", (d["doc_id"],))
            if t: wers.append(jiwer.wer(r["text"].lower(), (t["full_text"] or "").lower()))
        elif r["type"] == "ocr":
            from rapidfuzz.distance import Levenshtein
            hyp = " ".join(c["text"] for c in repo.rows("SELECT text FROM chunks WHERE doc_id=? ORDER BY position", (d["doc_id"],)))
            ref = " ".join(r["text"].split()); hyp = " ".join(hyp.split())
            accs.append(max(0.0, 1 - Levenshtein.distance(ref, hyp) / max(1, len(ref))))
    avg = lambda v: round(sum(v) / len(v), 4) if v else None
    return avg(wers), avg(accs)


def label_metrics() -> dict:
    r = repo.one("SELECT AVG(faithful) f, AVG(citation_correct) c, COUNT(*) n FROM eval_labels")
    return {"faithfulness": round(r["f"], 4) if r["f"] is not None else None,
            "citation_correctness": round(r["c"], 4) if r["c"] is not None else None, "labelled": r["n"]}


def save_label(question: str, faithful: Optional[int], citation_correct: Optional[int], user: str) -> None:
    with tx() as c:
        c.execute("""INSERT INTO eval_labels(question,faithful,citation_correct,labelled_by,updated_at) VALUES(?,?,?,?,?)
                     ON CONFLICT(question) DO UPDATE SET faithful=COALESCE(excluded.faithful,faithful),
                     citation_correct=COALESCE(excluded.citation_correct,citation_correct), labelled_by=excluded.labelled_by, updated_at=excluded.updated_at""",
                  (question, faithful, citation_correct, user, repo.now()))


async def _answer(question: str) -> dict:
    from .generation import run_query
    ev = {"user_id": "eval", "username": "eval"}
    srcs, done = [], {}
    async for name, data in run_query(ev, question):
        if name == "sources": srcs = data["sources"]
        elif name == "done": done = data
    return {"answer": done.get("answer"), "cited": [f"{s['source']} p{s.get('page')}" for s in srcs], "insufficient": done.get("insufficient_evidence")}


def _run(run_id: str, path: str, with_answers: bool) -> None:
    import psutil
    proc, peak, stop = psutil.Process(), [0], threading.Event()
    def sample():
        while not stop.is_set():
            peak[0] = max(peak[0], proc.memory_info().rss); time.sleep(0.25)
    threading.Thread(target=sample, daemon=True).start()
    try:
        qs, refs = load_eval_set(path)
        modes = ["dense", "bm25", "hybrid"] + (["hybrid_rerank"] if settings.rerank_path.exists() else [])
        per_mode, hybrid_rows, stage = {}, [], {}
        for m in modes:
            rows = []
            for i, q in enumerate(qs, 1):
                _state["progress"] = f"{m}: question {i}/{len(qs)}"
                srcs, t = retrieval.retrieve(q["question"], 10, None, mode="hybrid" if m.startswith("hybrid") else m,
                                             apply_threshold=False, rerank=(m == "hybrid_rerank"))
                sc = score_question(q, srcs); rows.append(sc)
                if m == "hybrid":
                    for k, v in t.items(): stage.setdefault(k, []).append(v)
                    hybrid_rows.append({"question": q["question"], "expected_file": q["expected_file"], "expected": q["expected_page_or_time"],
                                        "modality": q.get("modality"), "cross_modal": q["cross_modal"], "hit": sc["hit"], "rank": sc["rank"],
                                        "top_source": f"{srcs[0]['source']} p{srcs[0].get('page')}" if srcs else None})
            per_mode[m] = rows
        if with_answers:
            for i, row in enumerate(hybrid_rows, 1):
                _state["progress"] = f"answers: {i}/{len(hybrid_rows)}"
                try: row.update(asyncio.run(_answer(row["question"])))
                except Exception as e: row["answer_error"] = str(e)
        wer, ocr = _ref_metrics(refs)
        stop.set()
        avg = lambda l: round(sum(l) / len(l), 3) if l else None
        result = {"run_id": run_id, "questions_total": len(qs), "ablation": [{"mode": m, **_agg(r)} for m, r in per_mode.items()],
                  "questions": hybrid_rows, "metrics": {**_agg(per_mode["hybrid"]), "asr_wer": wer, "ocr_accuracy": ocr,
                  "retrieval_s": avg(stage.get("retrieval_s", [])), "peak_ram_mb": round(peak[0] / 1e6), "stage_latency_s": {k: avg(v) for k, v in stage.items()}},
                  "finished_at": repo.now()}
        status = "done"
    except Exception as e:
        log.exception("evaluation failed"); stop.set()
        result, status = {"run_id": run_id, "error": str(e)}, "failed"
    with tx() as c:
        c.execute("UPDATE eval_runs SET status=?, result_json=? WHERE run_id=?", (status, json.dumps(result), run_id))
    _state.update(status=status, progress="")


def start_run(path: Optional[str], with_answers: bool = False) -> str:
    p = path or str(settings.DATA_DIR / "eval" / "eval_set.json")
    load_eval_set(p)  # fail fast with a clear message
    with _lock:
        if _state["status"] == "running": raise RuntimeError("An evaluation is already running.")
        rid = repo.uid()
        with tx() as c: c.execute("INSERT INTO eval_runs(run_id,status,created_at) VALUES(?,?,?)", (rid, "running", repo.now()))
        _state.update(status="running", progress="starting", run_id=rid)
    threading.Thread(target=_run, args=(rid, p, with_answers), daemon=True, name="eval").start()
    return rid


def results() -> dict:
    r = repo.one("SELECT * FROM eval_runs ORDER BY created_at DESC LIMIT 1")
    out: dict = {"status": _state["status"] if _state["status"] == "running" else (r["status"] if r else "idle"), "progress": _state["progress"]}
    if not r or not r["result_json"]: return out
    res = json.loads(r["result_json"]); out.update(res)
    if "metrics" in res:
        lm = label_metrics()
        m = out["metrics"]; m["faithfulness"], m["citation_correctness"], m["labelled_answers"] = lm["faithfulness"], lm["citation_correctness"], lm["labelled"]
        cards = []
        for key, label, target, op, unit in TARGETS:
            v = m.get(key)
            cards.append({"key": key, "label": label, "value": v, "target": target, "unit": unit,
                          "pass": None if v is None else (v >= target if op == ">=" else v <= target)})
        out["cards"] = cards
    return out
