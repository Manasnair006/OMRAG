import io, json, zipfile
from pathlib import Path
import pytest
from .conftest import FakeLLM, make_pdf, wait_indexed
from app.services import backup, evaluation


def test_eval_location_logic():
    q = {"question": "x", "expected_file": "a.pdf;b.mp3", "expected_page_or_time": "2;00:10-00:20", "cross_modal": True}
    g = evaluation.golds(q)
    src_pdf = {"source": "a.pdf", "page": 2}; src_au = {"source": "b.mp3", "start_time": 15.0, "end_time": 25.0}
    assert evaluation.is_gold(src_pdf, *g[0]) and not evaluation.is_gold({"source": "a.pdf", "page": 3}, *g[0])
    assert evaluation.is_gold(src_au, *g[1]) and not evaluation.is_gold({"source": "b.mp3", "start_time": 30, "end_time": 40}, *g[1])
    s = evaluation.score_question(q, [{"source": "z", "page": 1}, src_pdf, src_au])
    assert s["rank"] == 2 and s["recall_at_5"] == 1.0 and s["rr"] == 0.5


def _upload(client, h, text, name):
    r = client.post("/api/files", headers=h, files=[("files", (name, io.BytesIO(make_pdf(text)), "application/pdf"))]).json()["results"][0]
    assert wait_indexed(client, h, r["doc_id"])["status"] == "indexed"
    return r["doc_id"]


def test_eval_run_end_to_end(client, admin, tmp_path):
    import time
    _upload(client, admin, "The harbour inspection was completed by Meera Joshi on 9 June.", "evaldoc.pdf")
    es = tmp_path / "es.json"
    es.write_text(json.dumps({"questions": [{"question": "Who completed the harbour inspection?", "expected_file": "evaldoc.pdf", "expected_page_or_time": "1", "modality": "pdf", "cross_modal": False}],
                              "references": [{"file": "evaldoc.pdf", "type": "ocr", "text": "The harbour inspection was completed by Meera Joshi on 9 June."}]}))
    FakeLLM.reply = "Meera Joshi [1]."
    assert client.post("/api/eval/run", headers=admin, json={"path": str(es), "with_answers": True}).status_code == 202
    for _ in range(100):
        r = client.get("/api/eval/results", headers=admin).json()
        if r["status"] in ("done", "failed"): break
        time.sleep(0.2)
    assert r["status"] == "done", r
    assert {a["mode"] for a in r["ablation"]} >= {"dense", "bm25", "hybrid"}
    assert r["questions"][0]["hit"] is True and r["questions"][0]["rank"] == 1 and r["questions"][0]["answer"]
    assert r["metrics"]["ocr_accuracy"] > 0.9 and r["metrics"]["recall_at_5"] == 1.0
    assert client.post("/api/eval/label", headers=admin, json={"question": r["questions"][0]["question"], "faithful": 1, "citation_correct": 1}).json()["faithfulness"] == 1.0
    assert any(c["key"] == "faithfulness" and c["pass"] for c in client.get("/api/eval/results", headers=admin).json()["cards"])
    bad = client.post("/api/eval/run", headers=admin, json={"path": "/no/such.json"})
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "bad_eval_set"


def test_eval_rbac(client, admin):
    client.post("/api/users", headers=admin, json={"username": "ana2", "password": "analystpw2", "role": "analyst"})
    t = client.post("/api/auth/login", json={"username": "ana2", "password": "analystpw2"}).json()["token"]
    assert client.get("/api/eval/results", headers={"Authorization": "Bearer " + t}).status_code == 403


def test_summarize(client, admin):
    doc = _upload(client, admin, "Quarterly maintenance covered pumps, valves and the cooling loop at the plant.", "maint.pdf")
    FakeLLM.reply = "- maintenance of pumps and valves"
    r = client.post(f"/api/files/{doc}/summarize", headers=admin)
    assert r.status_code == 200 and "maintenance" in r.json()["summary"] and r.json()["parts"] == 1
    FakeLLM.down = True
    assert client.post(f"/api/files/{doc}/summarize", headers=admin).status_code == 503
    FakeLLM.down = False


def test_backup_roundtrip_and_validation(client, admin, tmp_path):
    r = client.post("/api/library/export", headers=admin, json={"path": str(tmp_path)})
    assert r.status_code == 200
    p = r.json()["path"]
    assert backup.validate(p)["version"] == 1
    assert client.post("/api/library/export", headers=admin, json={"path": "/definitely/missing/dir"}).status_code == 400
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as z: z.writestr("hello.txt", "x")
    assert client.post("/api/library/restore", headers=admin, json={"path": str(bad)}).json()["error"]["code"] == "restore_failed"
    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as z: z.writestr("../escape.txt", "x"); z.writestr("manifest.json", "{}"); z.writestr("omrag.db", "x")
    with pytest.raises(ValueError): backup.validate(str(evil))
