import hashlib, os, re, tempfile, time
_tmp = tempfile.mkdtemp()
os.environ.update(DATA_DIR=_tmp, MODELS_DIR=_tmp + "/m", AUTH_ENABLED="true", OMRAG_ADMIN_USER="admin",
                  OMRAG_ADMIN_PASSWORD="adminpass123", RELEVANCE_THRESHOLD="0.2")
import pytest
from fastapi.testclient import TestClient


def fake_embed(texts, query=False):
    out = []
    for t in texts:
        v = [0.0] * 128
        for w in re.findall(r"\w+", t.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 128] += 1
        n = sum(x * x for x in v) ** 0.5 or 1
        out.append([x / n for x in v])
    return out


class FakeLLM:
    reply = "The contract was signed by Alice Smith [1]."
    down = False
    def __init__(self): pass
    async def stream(self, messages, max_tokens=512):
        from app.services.generation import LLMError
        if FakeLLM.down: raise LLMError("down")
        for w in FakeLLM.reply.split(" "): yield {"t": w + " "}
        yield {"usage": {"prompt": 100, "completion": 9}}
    async def complete(self, messages, max_tokens=128):
        if FakeLLM.down:
            from app.services.generation import LLMError
            raise LLMError("down")
        return FakeLLM.reply if "Summarise" in messages[0]["content"] else "standalone question"
    async def ping(self): return True


@pytest.fixture(scope="session")
def client():
    from app.services import embedding, generation
    embedding.embed_texts = fake_embed
    embedding.count_tokens = lambda t: int(len(t.split()) * 1.3) + 1
    generation.get_llm = lambda: FakeLLM()
    from app.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def admin(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "adminpass123"})
    return {"Authorization": "Bearer " + r.json()["token"]}


def make_pdf(text: str) -> bytes:
    import fitz
    d = fitz.open(); p = d.new_page(); p.insert_text((72, 72), text); b = d.tobytes(); d.close(); return b


def wait_indexed(client, headers, doc_id, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        d = client.get(f"/api/files/{doc_id}", headers=headers).json()
        if d["status"] in ("indexed", "failed"): return d
        time.sleep(0.2)
    raise AssertionError("timeout")
