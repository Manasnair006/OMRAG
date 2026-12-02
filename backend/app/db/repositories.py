import json, uuid
from datetime import datetime, timezone
from typing import Any, Optional
from .session import conn, tx


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def uid() -> str:
    return uuid.uuid4().hex


def rows(sql: str, args: tuple = ()) -> list[dict]:
    return [dict(r) for r in conn().execute(sql, args).fetchall()]


def one(sql: str, args: tuple = ()) -> Optional[dict]:
    r = conn().execute(sql, args).fetchone()
    return dict(r) if r else None


# ---- users
def create_user(username, password_hash, role="analyst", is_evaluator=False) -> str:
    u = uid()
    with tx() as c:
        c.execute("INSERT INTO users(user_id,username,password_hash,role,is_evaluator,created_at) VALUES(?,?,?,?,?,?)",
                  (u, username, password_hash, role, int(is_evaluator), now()))
    return u


def get_user_by_name(username): return one("SELECT * FROM users WHERE username=?", (username,))
def get_user(user_id): return one("SELECT * FROM users WHERE user_id=?", (user_id,))
def list_users(): return rows("SELECT user_id,username,role,is_evaluator,active,created_at FROM users ORDER BY created_at")
def count_users() -> int: return conn().execute("SELECT COUNT(*) FROM users").fetchone()[0]


# ---- documents
def get_document(doc_id): return one("SELECT * FROM documents WHERE doc_id=?", (doc_id,))
def get_doc_by_hash(h): return one("SELECT * FROM documents WHERE content_hash=?", (h,))


def insert_document_and_job(d: dict) -> str:
    j = uid()
    with tx() as c:
        c.execute("""INSERT INTO documents(doc_id,file_name,file_type,modality,size,content_hash,status,uploaded_by,uploaded_at,storage_path)
                     VALUES(:doc_id,:file_name,:file_type,:modality,:size,:content_hash,'queued',:uploaded_by,:uploaded_at,:storage_path)""", d)
        c.execute("INSERT INTO ingestion_jobs(job_id,doc_id,created_at) VALUES(?,?,?)", (j, d["doc_id"], now()))
    return j


def list_documents() -> list[dict]:
    return rows("""SELECT d.*, (SELECT COUNT(*) FROM chunks c WHERE c.doc_id=d.doc_id) AS chunk_count
                   FROM documents d ORDER BY d.uploaded_at DESC""")


def requeue_document(doc_id: str) -> None:
    with tx() as c:
        c.execute("DELETE FROM chunks WHERE doc_id=?", (doc_id,))
        c.execute("DELETE FROM transcripts WHERE doc_id=?", (doc_id,))
        c.execute("DELETE FROM image_embeddings WHERE doc_id=?", (doc_id,))
        c.execute("DELETE FROM ingestion_jobs WHERE doc_id=? AND status IN ('queued','failed')", (doc_id,))
        c.execute("UPDATE documents SET status='queued', error=NULL WHERE doc_id=?", (doc_id,))
        c.execute("INSERT INTO ingestion_jobs(job_id,doc_id,created_at) VALUES(?,?,?)", (uid(), doc_id, now()))


def delete_document_row(doc_id: str) -> None:
    with tx() as c:
        c.execute("DELETE FROM documents WHERE doc_id=?", (doc_id,))


# ---- jobs
def reset_stuck_jobs() -> None:
    with tx() as c:
        c.execute("UPDATE ingestion_jobs SET status='queued', stage='queued', detail='Resuming after restart' WHERE status='processing'")
        c.execute("UPDATE documents SET status='queued' WHERE status='processing'")


def claim_job() -> Optional[dict]:
    with tx() as c:
        r = c.execute("SELECT * FROM ingestion_jobs WHERE status='queued' ORDER BY created_at LIMIT 1").fetchone()
        if not r:
            return None
        c.execute("UPDATE ingestion_jobs SET status='processing', stage='extracting', started_at=?, detail='Starting' WHERE job_id=?",
                  (now(), r["job_id"]))
        c.execute("UPDATE documents SET status='processing' WHERE doc_id=?", (r["doc_id"],))
        return dict(r)


def set_job_stage(job_id, stage, detail):
    with tx() as c:
        c.execute("UPDATE ingestion_jobs SET stage=?, detail=? WHERE job_id=?", (stage, detail, job_id))


def finish_job_ok(job_id):
    with tx() as c:
        c.execute("UPDATE ingestion_jobs SET status='done', stage='indexed', detail='Indexed', finished_at=? WHERE job_id=?", (now(), job_id))


def fail_job(job_id, doc_id, error, max_retries=3) -> bool:
    """Returns True if it was re-queued for an automatic retry."""
    with tx() as c:
        r = c.execute("SELECT retries FROM ingestion_jobs WHERE job_id=?", (job_id,)).fetchone()
        retries = (r["retries"] if r else 0) + 1
        if retries < max_retries:
            c.execute("UPDATE ingestion_jobs SET status='queued', stage='queued', retries=?, error=?, detail=? WHERE job_id=?",
                      (retries, error, f"Retry {retries}/{max_retries - 1} after error", job_id))
            c.execute("UPDATE documents SET status='queued' WHERE doc_id=?", (doc_id,))
            return True
        c.execute("UPDATE ingestion_jobs SET status='failed', retries=?, error=?, detail=?, finished_at=? WHERE job_id=?",
                  (retries, error, "Failed", now(), job_id))
        c.execute("UPDATE documents SET status='failed', error=? WHERE doc_id=?", (error, doc_id))
        return False


def list_tasks(limit=50):
    return rows("""SELECT j.job_id, j.status, j.stage, j.detail, j.error, d.file_name
                   FROM ingestion_jobs j JOIN documents d ON d.doc_id=j.doc_id
                   ORDER BY j.created_at DESC LIMIT ?""", (limit,))


def queue_depth() -> int:
    return conn().execute("SELECT COUNT(*) FROM ingestion_jobs WHERE status IN ('queued','processing')").fetchone()[0]


# ---- chunks
def get_chunk(chunk_id):
    return one("""SELECT c.*, d.file_name, d.file_type, d.modality AS doc_modality, d.page_count, d.duration_s
                  FROM chunks c JOIN documents d ON d.doc_id=c.doc_id WHERE c.chunk_id=?""", (chunk_id,))


def get_chunks(ids: list[str]) -> dict[str, dict]:
    if not ids:
        return {}
    q = ",".join("?" * len(ids))
    out = rows(f"""SELECT c.*, d.file_name, d.modality AS doc_modality FROM chunks c
                   JOIN documents d ON d.doc_id=c.doc_id WHERE c.chunk_id IN ({q})""", tuple(ids))
    return {r["chunk_id"]: r for r in out}


def chunk_count() -> int:
    return conn().execute("SELECT COUNT(*) FROM chunks").fetchone()[0]


# ---- settings
def load_setting_rows():
    return [(r["key"], r["value"]) for r in conn().execute("SELECT key,value FROM settings")]


def save_settings(d: dict[str, Any]):
    with tx() as c:
        for k, v in d.items():
            c.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      (k, json.dumps(v)))
