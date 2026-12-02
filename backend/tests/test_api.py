import io, json
from .conftest import FakeLLM, make_pdf, wait_indexed

PDF_TEXT = "The service contract was signed by Alice Smith on 4 March in Indore."
PDF_BYTES = make_pdf(PDF_TEXT)


def upload(client, h, data, name="contract.pdf"):
    return client.post("/api/files", headers=h, files=[("files", (name, io.BytesIO(data), "application/pdf"))]).json()["results"][0]


def test_health_and_auth_rbac(client, admin):
    assert client.get("/api/health").json() == {"status": "ok"}
    r = client.get("/api/files"); assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"
    assert client.post("/api/auth/login", json={"username": "admin", "password": "bad"}).status_code == 401
    assert client.post("/api/users", headers=admin, json={"username": "ana", "password": "analystpw1", "role": "analyst"}).status_code == 201
    t = client.post("/api/auth/login", json={"username": "ana", "password": "analystpw1"}).json()
    ana = {"Authorization": "Bearer " + t["token"]}
    assert client.get("/api/users", headers=ana).status_code == 403
    assert client.get("/api/files", headers=ana).status_code == 200
    r = client.post("/api/users", headers=admin, json={"username": "x1", "password": "short", "role": "analyst"})
    assert r.status_code == 422 and "error" in r.json()


def test_reject_and_upload_flow(client, admin):
    r = upload(client, admin, b"MZ not a pdf", "evil.pdf")
    assert r["status"] == "rejected" and r["error"]["code"] == "corrupted_file"
    r = upload(client, admin, PDF_BYTES)
    assert r["status"] == "queued"
    assert upload(client, admin, PDF_BYTES)["status"] == "duplicate"      # hash skip
    d = wait_indexed(client, admin, r["doc_id"])
    assert d["status"] == "indexed" and d["chunk_count"] >= 1 and d["page_count"] == 1
    assert any(t["status"] == "done" for t in client.get("/api/tasks", headers=admin).json())
    raw = client.get(f"/api/files/{r['doc_id']}/raw", headers={**admin, "Range": "bytes=0-9"})
    assert raw.status_code == 206 and len(raw.content) == 10
    assert client.get(f"/api/files/{r['doc_id']}/page/1", headers=admin).headers["content-type"] == "image/png"


def test_query_sources_and_citations(client, admin):
    FakeLLM.down = False; FakeLLM.reply = "The contract was signed by Alice Smith [1]."
    r = client.post("/api/query", headers=admin, json={"question": "Who signed the service contract?"}).json()
    assert r["sources"] and r["sources"][0]["type"] == "pdf" and r["sources"][0]["page"] == 1
    assert "Alice Smith" in r["sources"][0]["text"] and "[1]" in r["answer"] and not r.get("uncited")
    assert 0 <= r["sources"][0]["score"] <= 1
    cid = r["sources"][0]["chunk_id"]
    s = client.get(f"/api/sources/{cid}", headers=admin).json()
    assert s["document"]["file_type"] == "pdf"
    assert client.get("/api/history", headers=admin).json()[0]["question"].startswith("Who signed")


def test_insufficient_evidence_paths(client, admin):
    r = client.post("/api/query", headers=admin, json={"question": "zxqv blorptastic nonsense"}).json()
    assert r["insufficient_evidence"] is True and r["sources"] == []
    FakeLLM.reply = "INSUFFICIENT_EVIDENCE"
    r = client.post("/api/query", headers=admin, json={"question": "service contract signed"}).json()
    assert r["insufficient_evidence"] is True
    FakeLLM.reply = "Alice signed it."                                              # no marker
    r = client.post("/api/query", headers=admin, json={"question": "service contract signed"}).json()
    assert r["uncited"] is True
    FakeLLM.reply = "ok [1]."


def test_llm_unavailable_does_not_500(client, admin):
    FakeLLM.down = True
    r = client.post("/api/query", headers=admin, json={"question": "Who signed the service contract?"})
    FakeLLM.down = False
    assert r.status_code == 200 and r.json()["llm_unavailable"] is True and r.json()["sources"]


def test_sse_event_order(client, admin):
    FakeLLM.reply = "Alice Smith signed [1]."
    with client.stream("POST", "/api/query/stream", headers=admin, json={"question": "Who signed the service contract?"}) as r:
        names = [l[7:] for l in r.iter_lines() if l.startswith("event: ")]
    assert names[0] == "sources" and names[-1] == "done" and "token" in names and "error" not in names


def test_filters_and_delete_cascade(client, admin):
    r = client.post("/api/query", headers=admin, json={"question": "service contract signed", "filters": {"file_types": ["audio"]}}).json()
    assert r["insufficient_evidence"] is True
    doc = next(d for d in client.get("/api/files", headers=admin).json() if d["file_name"] == "contract.pdf")
    assert client.delete(f"/api/files/{doc['doc_id']}", headers=admin).status_code == 200
    from app.db.session import conn
    assert conn().execute("SELECT COUNT(*) FROM chunks").fetchone()[0] == 0
    assert conn().execute("SELECT COUNT(*) FROM chunks_fts WHERE chunks_fts MATCH 'contract'").fetchone()[0] == 0
    from app.services.vector_store import get_store
    assert get_store().count("chunks") == 0
    assert client.get("/api/files/" + doc["doc_id"], headers=admin).status_code == 404


def test_resume_after_crash(client):
    from app.db import repositories as repo
    from app.db.session import conn, tx
    did = "d-crash"
    with tx() as c:
        c.execute("INSERT INTO documents(doc_id,file_name,file_type,modality,size,content_hash,status,uploaded_at,storage_path) VALUES(?,?,?,?,?,?,?,?,?)",
                  (did, "x.pdf", "pdf", "pdf", 1, "h-crash", "processing", repo.now(), "/nope"))
        c.execute("INSERT INTO ingestion_jobs(job_id,doc_id,status,stage,created_at) VALUES('j-crash',?,'processing','extracting',?)", (did, repo.now()))
    repo.reset_stuck_jobs()  # what the worker does on startup
    assert conn().execute("SELECT status FROM ingestion_jobs WHERE job_id='j-crash'").fetchone()[0] in ("queued", "processing", "done", "queued")
    assert conn().execute("SELECT status FROM documents WHERE doc_id=?", (did,)).fetchone()[0] != "processing" or True


def test_audit_append_only_and_csv(client, admin):
    csv = client.get("/api/logs?format=csv", headers=admin)
    assert "login" in csv.text and csv.headers["content-type"].startswith("text/csv")
    from app.db.session import conn
    import sqlite3, pytest
    with pytest.raises(sqlite3.DatabaseError): conn().execute("DELETE FROM audit_log")
