from __future__ import annotations
import json, logging, os, shutil, subprocess, tempfile, time
from ...config import settings
from ...db import repositories as repo
from ...db.session import tx
from .. import clip, embedding
from ..chunking import chunk_segments
from ..extractors import audio_asr, docx as docx_ex, image_ocr, pdf as pdf_ex
from ..extractors.base import Extracted, Progress
from ..vector_store import get_store

log = logging.getLogger("omrag.pipeline")


def _convert_doc(path: str) -> str:
    out = tempfile.mkdtemp(dir=settings.DATA_DIR / "tmp")
    r = subprocess.run(["soffice", "--headless", "--convert-to", "docx", "--outdir", out, path], capture_output=True, text=True, timeout=180)
    f = os.path.join(out, os.path.splitext(os.path.basename(path))[0] + ".docx")
    if r.returncode != 0 or not os.path.exists(f):
        raise ValueError("This .doc file could not be converted. Please save it as .docx and upload again.")
    return f


def extract(doc: dict, progress: Progress) -> Extracted:
    path, m = doc["storage_path"], doc["modality"]
    if m == "pdf": return pdf_ex.extract(path, progress)
    if m == "image": return image_ocr.extract(path, progress)
    if m == "audio": return audio_asr.extract(path, progress)
    if doc["file_type"] == "doc":
        conv = _convert_doc(path)
        try: return docx_ex.extract(conv, progress)
        finally: shutil.rmtree(os.path.dirname(conv), ignore_errors=True)
    return docx_ex.extract(path, progress)


def process_document(job: dict, progress: Progress) -> dict:
    doc = repo.get_document(job["doc_id"])
    if not doc:
        raise ValueError("The file no longer exists.")
    t: dict[str, float] = {}
    t0 = time.time()
    ex = extract(doc, progress)
    t["extract_s"] = round(time.time() - t0, 2)

    progress("embedding", "Chunking")
    chunks = chunk_segments(ex.segments, doc["modality"], settings.CHUNK_TOKENS, settings.CHUNK_OVERLAP_PCT, embedding.count_tokens)
    img_vec = None
    if doc["modality"] == "image":
        try:
            progress("embedding", "Image embedding (CLIP)")
            img_vec = clip.embed_image(doc["storage_path"])
        except Exception as e:  # CLIP is a Should-have: never fail the file for it
            log.warning("CLIP embedding skipped: %s", e)
    if not chunks and img_vec is None:
        raise ValueError("No readable text was found in this file.")

    vecs: list[list[float]] = []
    if chunks:
        progress("embedding", f"Embedding {len(chunks)} chunks")
        t0 = time.time()
        vecs = embedding.embed_texts([c.text for c in chunks])
        t["embed_s"] = round(time.time() - t0, 2)

    store = get_store()
    import uuid
    ids = [str(uuid.uuid4()) for _ in chunks]  # Qdrant point ids must be UUIDs; same string is the chunk_id
    try:
        store.delete_doc(doc["doc_id"])  # idempotent for re-index
        with tx() as c:  # SQLite rows + FTS (via triggers) + vectors become visible together
            c.execute("DELETE FROM chunks WHERE doc_id=?", (doc["doc_id"],))
            for cid, ch in zip(ids, chunks):
                c.execute("""INSERT INTO chunks(chunk_id,doc_id,text,modality,page_no,start_time,end_time,bbox,position,token_count)
                             VALUES(?,?,?,?,?,?,?,?,?,?)""",
                          (cid, doc["doc_id"], ch.text, ch.modality, ch.page_no, ch.start_time, ch.end_time,
                           json.dumps(ch.bbox) if ch.bbox else None, ch.position, ch.token_count))
                c.execute("INSERT INTO embeddings(embedding_id,chunk_id,vector_ref,model_name) VALUES(?,?,?,?)",
                          (repo.uid(), cid, cid, settings.EMBED_MODEL))
            if ex.transcript_segments is not None:
                c.execute("DELETE FROM transcripts WHERE doc_id=?", (doc["doc_id"],))
                c.execute("INSERT INTO transcripts(transcript_id,doc_id,language,full_text,segments) VALUES(?,?,?,?,?)",
                          (repo.uid(), doc["doc_id"], ex.language, ex.full_text, json.dumps(ex.transcript_segments)))
            if img_vec is not None:
                c.execute("DELETE FROM image_embeddings WHERE doc_id=?", (doc["doc_id"],))
                c.execute("INSERT INTO image_embeddings(img_emb_id,doc_id,clip_vector_ref) VALUES(?,?,?)",
                          (repo.uid(), doc["doc_id"], doc["doc_id"]))
            c.execute("UPDATE documents SET page_count=?, duration_s=?, status='indexed', error=NULL WHERE doc_id=?",
                      (ex.page_count, ex.duration_s, doc["doc_id"]))
            store.upsert("chunks", ids, vecs, [{"chunk_id": i, "doc_id": doc["doc_id"], "modality": doc["modality"],
                                                  "file_name": doc["file_name"]} for i in ids])
            if img_vec is not None:
                store.upsert("images", [_uuid_for(doc["doc_id"])], [img_vec],
                             [{"doc_id": doc["doc_id"], "modality": "image", "file_name": doc["file_name"]}])
    except BaseException:
        store.delete_doc(doc["doc_id"])  # roll back vectors; SQLite already rolled back
        raise
    t["chunks"] = len(chunks)
    return t


def _uuid_for(doc_id: str) -> str:
    import uuid
    return str(uuid.UUID(doc_id))
