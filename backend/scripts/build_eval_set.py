"""Build/validate the evaluation set.
  python scripts/build_eval_set.py --template            # writes data/eval/eval_set.json with examples to edit
  python scripts/build_eval_set.py questions.csv         # CSV -> data/eval/eval_set.json (+ checks files exist in the library)
CSV columns: question,expected_file,expected_page_or_time,modality,cross_modal
expected_page_or_time: page number (3), time span (00:12-00:30 or 12-30 seconds), or empty. Use ';' for several gold items."""
import csv, json, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import settings

OUT = settings.DATA_DIR / "eval" / "eval_set.json"
TEMPLATE = {"questions": [
    {"question": "Who signed the service contract?", "expected_file": "contract.pdf", "expected_page_or_time": "1", "modality": "pdf", "cross_modal": False},
    {"question": "What did the caller say about the delivery date?", "expected_file": "call.mp3", "expected_page_or_time": "00:10-00:40", "modality": "audio", "cross_modal": False},
    {"question": "Which vehicle appears in the photo and in the report?", "expected_file": "report.pdf;car.png", "expected_page_or_time": "2;", "modality": "pdf", "cross_modal": True}],
    "references": [{"file": "call.mp3", "type": "asr", "text": "exact manual transcript here"}, {"file": "scan_01.png", "type": "ocr", "text": "exact manual text here"}]}


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) < 2 or sys.argv[1] == "--template":
        OUT.write_text(json.dumps(TEMPLATE, indent=2)); print("Template written to", OUT); return
    rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8-sig")))
    for r in rows: r["cross_modal"] = str(r.get("cross_modal", "")).lower() in ("1", "true", "yes")
    db = settings.DATA_DIR / "omrag.db"
    if db.exists():
        names = {n for (n,) in sqlite3.connect(db).execute("SELECT file_name FROM documents")}
        for r in rows:
            for f in r["expected_file"].split(";"):
                if f.strip() and f.strip() not in names: print(f"WARNING: '{f}' is not in the library yet")
    OUT.write_text(json.dumps({"questions": rows, "references": []}, indent=2)); print(len(rows), "questions ->", OUT)


if __name__ == "__main__":
    main()
