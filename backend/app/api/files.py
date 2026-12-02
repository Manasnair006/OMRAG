import hashlib, json, os, shutil, sqlite3, uuid
from pathlib import Path
from fastapi import APIRouter, Depends, File, Response, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
from ..config import settings
from ..db import repositories as repo
from ..deps import admin_user, current_user
from ..errors import err
from ..services import audit
from ..services.ingestion import validators as V
from ..services.vector_store import get_store

router = APIRouter(tags=["files"])

from ..services.generation import LLMError
from ..services.summarize import summarize_doc
MIME = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4"}


def _view(d: dict) -> dict:
    d = dict(d); d["id"] = d["doc_id"]; d.pop("storage_path", None); d.pop("content_hash", None)
    return d


def _worker(request): return request.app.state.worker


def _ingest_one(f: UploadFile, user: dict) -> dict:
    name = V.sanitize_name(f.filename or "file")
    try:
        head = f.file.read(32); f.file.seek(0)
        ext, modality = V.validate_head(name, head)
        tmp = settings.DATA_DIR / "tmp" / f"{uuid.uuid4().hex}.part"
        h, size = hashlib.sha256(), 0
        with open(tmp, "wb") as out:
            while chunk := f.file.read(1024 * 1024):
                size += len(chunk)
                if size > V.max_bytes():
                    out.close(); tmp.unlink(missing_ok=True)
                    raise V.Rejected("too_large", f"'{name}' is larger than the {settings.MAX_UPLOAD_MB} MB limit.")
                h.update(chunk); out.write(chunk)
        if size == 0:
            tmp.unlink(missing_ok=True)
            raise V.Rejected("empty_file", f"'{name}' is empty.")
        digest = h.hexdigest()
        dup = repo.get_doc_by_hash(digest)
        if dup:
            tmp.unlink(missing_ok=True)
            return {"file_name": name, "status": "duplicate", "doc_id": dup["doc_id"]}
        doc_id = str(uuid.uuid4())
        dest = settings.originals_dir / f"{doc_id}{ext}"
        shutil.move(str(tmp), dest)
        try:
            repo.insert_document_and_job({"doc_id": doc_id, "file_name": name, "file_type": ext[1:], "modality": modality, "size": size,
                                          "content_hash": digest, "uploaded_by": user["user_id"], "uploaded_at": repo.now(), "storage_path": str(dest)})
        except sqlite3.IntegrityError:  # lost a race with an identical upload
            dest.unlink(missing_ok=True)
            return {"file_name": name, "status": "duplicate", "doc_id": repo.get_doc_by_hash(digest)["doc_id"]}
        audit.log(user, "upload", doc_id, name)
        return {"file_name": name, "status": "queued", "doc_id": doc_id}
    except V.Rejected as r:
        return {"file_name": name, "status": "rejected", "error": {"code": r.code, "message": r.message}}


@router.post("/files")
def upload(request: __import__("fastapi").Request, files: list[UploadFile] = File(...), user: dict = Depends(current_user)):
    res = [_ingest_one(f, user) for f in files]
    _worker(request).wake()
    return {"results": res}


@router.get("/files")
def list_files(user: dict = Depends(current_user)):
    return [_view(d) for d in repo.list_documents()]


def _doc(doc_id: str) -> dict:
    d = repo.get_document(doc_id)
    if not d: raise err(404, "not_found", "That file was not found. It may have been deleted.")
    return d


@router.get("/files/{doc_id}")
def get_file(doc_id: str, user: dict = Depends(current_user)):
    d = _doc(doc_id); d["chunk_count"] = repo.one("SELECT COUNT(*) n FROM chunks WHERE doc_id=?", (doc_id,))["n"]
    return _view(d)


@router.get("/files/{doc_id}/raw")
def raw(doc_id: str, user: dict = Depends(current_user)):
    d = _doc(doc_id)  # FileResponse honours HTTP Range (audio seeking, PDF loading)
    return FileResponse(d["storage_path"], media_type=MIME.get("." + d["file_type"], "application/octet-stream"), filename=d["file_name"], content_disposition_type="inline")


@router.get("/files/{doc_id}/page/{n}")
def page_png(doc_id: str, n: int, user: dict = Depends(current_user)):
    d = _doc(doc_id)
    if d["modality"] != "pdf": raise err(400, "bad_request", "Page images are only available for PDF files.")
    import fitz
    with fitz.open(d["storage_path"]) as pdf:
        if not 1 <= n <= pdf.page_count: raise err(404, "not_found", f"This PDF has {pdf.page_count} pages.")
        return Response(pdf[n - 1].get_pixmap(dpi=110).tobytes("png"), media_type="image/png")


@router.get("/files/{doc_id}/transcript")
def transcript(doc_id: str, user: dict = Depends(current_user)):
    t = repo.one("SELECT language, full_text, segments FROM transcripts WHERE doc_id=?", (doc_id,))
    if not t: raise err(404, "not_found", "No transcript exists for this file.")
    return {"language": t["language"], "full_text": t["full_text"], "segments": json.loads(t["segments"] or "[]")}


@router.get("/files/{doc_id}/text")
def text(doc_id: str, user: dict = Depends(current_user)):
    d = _doc(doc_id)
    if d["modality"] != "docx": raise err(400, "bad_request", "Extracted text view is for Word files.")
    from ..services.ingestion.pipeline import extract
    ex = extract(d, lambda *_: None)
    return {"pages": [{"page": s.page_no, "text": s.text} for s in ex.segments]}


def _busy(d):
    if d["status"] == "processing":
        raise err(409, "busy", "This file is being processed right now. Please try again in a moment.")


@router.delete("/files/{doc_id}")
def delete(doc_id: str, user: dict = Depends(admin_user)):
    d = _doc(doc_id); _busy(d)
    get_store().delete_doc(doc_id)
    repo.delete_document_row(doc_id)  # cascades chunks, FTS (triggers), embeddings, transcript, jobs
    Path(d["storage_path"]).unlink(missing_ok=True)
    audit.log(user, "delete", doc_id, d["file_name"])
    return {"ok": True}


@router.post("/files/{doc_id}/reindex")
def reindex(request: __import__("fastapi").Request, doc_id: str, user: dict = Depends(admin_user)):
    d = _doc(doc_id); _busy(d)
    get_store().delete_doc(doc_id); repo.requeue_document(doc_id); _worker(request).wake()
    audit.log(user, "reindex", doc_id, d["file_name"])
    return {"ok": True, "status": "queued"}


@router.post("/files/{doc_id}/retry")
def retry(request: __import__("fastapi").Request, doc_id: str, user: dict = Depends(current_user)):
    d = _doc(doc_id)
    if d["status"] != "failed": raise err(409, "not_failed", "Only failed files can be retried.")
    repo.requeue_document(doc_id); _worker(request).wake()
    audit.log(user, "retry", doc_id, d["file_name"])
    return {"ok": True, "status": "queued"}


@router.post("/library/reindex-all")
def reindex_all(request: __import__("fastapi").Request, user: dict = Depends(admin_user)):
    n = 0
    for d in repo.list_documents():
        if d["status"] != "processing":
            get_store().delete_doc(d["doc_id"]); repo.requeue_document(d["doc_id"]); n += 1
    _worker(request).wake()
    audit.log(user, "reindex_all", "", str(n))
    return {"ok": True, "queued": n}


@router.post("/files/{doc_id}/summarize")
async def summarize(doc_id: str, user: dict = Depends(current_user)):
    d = _doc(doc_id)
    try: r = await summarize_doc(doc_id)
    except ValueError as e: raise err(409, "not_ready", str(e))
    except LLMError: raise err(503, "llm_unavailable", "The local language model is not reachable, so a summary cannot be written right now.")
    audit.log(user, "summarize", doc_id, d["file_name"])
    return r
