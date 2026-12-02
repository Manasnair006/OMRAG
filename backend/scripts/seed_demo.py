"""Create the admin user and a small demo corpus, then index it (needs the models installed).
  python scripts/seed_demo.py            # uses OMRAG_ADMIN_USER / OMRAG_ADMIN_PASSWORD from .env (default password: demo-admin-123)"""
import io, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("OMRAG_ADMIN_PASSWORD", "demo-admin-123")
from fastapi.testclient import TestClient
from app.config import settings
from app.main import app


def make_files(d: Path) -> list[Path]:
    import fitz, docx
    from PIL import Image, ImageDraw, ImageFont
    out = []
    for name, text in [("contract.pdf", "SERVICE CONTRACT\nThis service contract was signed by Alice Smith and Rahul Verma on 4 March 2026 in Indore.\nThe agreed delivery date is 20 April 2026."),
                       ("report.pdf", "INCIDENT REPORT\nA white van with plate MP09 AB 1234 was seen near the warehouse at 9 pm on 2 March.\nThe witness described two men unloading boxes.")]:
        pdf = fitz.open(); pdf.new_page().insert_text((72, 72), text, fontsize=12); pdf.save(d / name); out.append(d / name)
    doc = docx.Document(); doc.add_heading("Meeting Notes", 1); doc.add_paragraph("The committee approved the budget of 5 lakh rupees for the new library wing."); doc.save(d / "notes.docx"); out.append(d / "notes.docx")
    img = Image.new("RGB", (900, 220), "white"); dr = ImageDraw.Draw(img)
    try: font = ImageFont.truetype("DejaVuSans.ttf", 40)
    except OSError: font = ImageFont.load_default()
    dr.text((30, 70), "Warehouse gate pass No. 5521", fill="black", font=font); img.save(d / "gatepass.png"); out.append(d / "gatepass.png")
    if shutil.which("espeak-ng") and shutil.which("ffmpeg"):  # optional offline TTS => demo audio
        wav = d / "call.wav"; subprocess.run(["espeak-ng", "-w", str(wav), "The delivery will arrive on twenty April at the main gate."], check=True); out.append(wav)
    return out


def main():
    with TestClient(app) as c:  # starts the worker
        tok = c.post("/api/auth/login", json={"username": settings.OMRAG_ADMIN_USER, "password": settings.OMRAG_ADMIN_PASSWORD})
        if tok.status_code != 200: sys.exit("Admin login failed. Set OMRAG_ADMIN_PASSWORD to the real admin password.")
        h = {"Authorization": "Bearer " + tok.json()["token"]}
        with tempfile.TemporaryDirectory() as td:
            files = make_files(Path(td))
            res = c.post("/api/files", headers=h, files=[("files", (f.name, f.read_bytes())) for f in files]).json()["results"]
        print([(r["file_name"], r["status"]) for r in res])
        ids = [r["doc_id"] for r in res if r["status"] in ("queued", "duplicate")]
        for _ in range(900):
            st = [c.get(f"/api/files/{i}", headers=h).json()["status"] for i in ids]
            if all(s in ("indexed", "failed") for s in st): break
            time.sleep(1)
        print("final:", st)
        ev = settings.DATA_DIR / "eval"; ev.mkdir(parents=True, exist_ok=True)
        (ev / "eval_set.json").write_text(json.dumps({"questions": [
            {"question": "Who signed the service contract?", "expected_file": "contract.pdf", "expected_page_or_time": "1", "modality": "pdf", "cross_modal": False},
            {"question": "What is the plate number of the van?", "expected_file": "report.pdf", "expected_page_or_time": "1", "modality": "pdf", "cross_modal": False},
            {"question": "How much budget was approved for the library wing?", "expected_file": "notes.docx", "expected_page_or_time": "1", "modality": "docx", "cross_modal": False},
            {"question": "What is the gate pass number?", "expected_file": "gatepass.png", "expected_page_or_time": "", "modality": "image", "cross_modal": False}], "references": []}, indent=2))
        print("Demo eval set written to", ev / "eval_set.json")


if __name__ == "__main__":
    main()
