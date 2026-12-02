"""Offline smoke test. Run it normally, then again with Wi-Fi/Ethernet disabled (and the LLM server running locally).
  python scripts/verify_offline.py"""
import os, socket, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OMRAG_ADMIN_PASSWORD", "verify-offline-1")
from app import security  # noqa
import app.main  # noqa  (sets the offline env vars)
from fastapi.testclient import TestClient

ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)

for v in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"): check(f"{v}=1", os.environ.get(v) == "1")
check("ANONYMIZED_TELEMETRY=False", os.environ.get("ANONYMIZED_TELEMETRY") == "False")
security.install_offline_guard()
for label, fn in (("outbound TCP blocked", lambda: socket.create_connection(("8.8.8.8", 53), timeout=2)),
                  ("DNS lookup blocked", lambda: socket.getaddrinfo("example.com", 80))):
    try: fn(); check(label, False)
    except OSError: check(label, True)
check("violations recorded", len(security.violations()) == 2)
security._violations.clear()
with TestClient(app.main.app) as c:
    check("/api/health", c.get("/api/health").json() == {"status": "ok"})
    t = c.post("/api/auth/login", json={"username": "admin", "password": os.environ["OMRAG_ADMIN_PASSWORD"]})
    check("login works offline", t.status_code == 200)
    st = c.get("/api/status", headers={"Authorization": "Bearer " + t.json()["token"]}).json()
    check("status.offline_ok", st["offline_ok"])
    print("  llm_reachable:", st["llm_reachable"], "| missing models:", st["missing_models"] or "none")
check("no violations during app run", not security.violations())
print("\nALL CHECKS PASSED" if ok else "\nSOME CHECKS FAILED"); sys.exit(0 if ok else 1)
