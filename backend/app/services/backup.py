"""Backup = zip(SQLite snapshot via backup API + Qdrant folder + originals). Restore is validated, then staged and
applied at the next start (safe: no open DB / vector handles are swapped under a running server)."""
from __future__ import annotations
import json, shutil, sqlite3, tempfile, time, zipfile
from pathlib import Path
from ..config import settings
from ..db.session import conn
from .vector_store import get_store

MANIFEST = "manifest.json"


def export_library(path: str) -> dict:
    p = Path(path).expanduser()
    if p.suffix.lower() != ".zip":
        p = p / f"omrag-backup-{time.strftime('%Y%m%d-%H%M%S')}.zip"
    if not p.parent.is_dir():
        raise ValueError(f"The folder '{p.parent}' does not exist. Choose an existing local folder.")
    tmp = p.with_suffix(".zip.part")
    n_files = 0
    with tempfile.TemporaryDirectory() as td:
        snap = Path(td) / "omrag.db"
        dst = sqlite3.connect(snap); conn().backup(dst); dst.close()
        store = get_store()
        lock = getattr(store, "lock", None)
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(snap, "omrag.db")
            if lock: lock.acquire()
            try:
                for f in settings.qdrant_dir.rglob("*"):
                    if f.is_file() and f.name != ".lock": z.write(f, "qdrant/" + f.relative_to(settings.qdrant_dir).as_posix())
            finally:
                if lock: lock.release()
            for f in settings.originals_dir.glob("*"):
                if f.is_file(): z.write(f, "originals/" + f.name); n_files += 1
            z.writestr(MANIFEST, json.dumps({"version": 1, "created": time.time(), "originals": n_files, "embed_model": settings.EMBED_MODEL}))
    tmp.replace(p)
    return {"path": str(p), "size_mb": round(p.stat().st_size / 1e6, 2), "originals": n_files}


def _safe_names(z: zipfile.ZipFile) -> None:
    for n in z.namelist():
        if n.startswith(("/", "\\")) or ".." in Path(n).parts:
            raise ValueError("The backup contains unsafe paths and was rejected.")


def validate(path: str) -> dict:
    p = Path(path).expanduser()
    if not p.is_file() or not zipfile.is_zipfile(p):
        raise ValueError("That is not a valid OMRAG backup file.")
    with zipfile.ZipFile(p) as z:
        _safe_names(z)
        names = set(z.namelist())
        if MANIFEST not in names or "omrag.db" not in names:
            raise ValueError("This zip is not an OMRAG backup (manifest or database missing).")
        if z.testzip():
            raise ValueError("The backup is damaged (checksum failure).")
        man = json.loads(z.read(MANIFEST))
        with tempfile.TemporaryDirectory() as td:
            z.extract("omrag.db", td)
            c = sqlite3.connect(Path(td) / "omrag.db")
            try:
                ok = c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                c.execute("SELECT COUNT(*) FROM documents")
            except sqlite3.DatabaseError:
                ok = False
            finally:
                c.close()
        if not ok:
            raise ValueError("The database inside the backup is damaged.")
        if sum(1 for n in names if n.startswith("originals/")) != man.get("originals"):
            raise ValueError("The backup is incomplete (some original files are missing).")
    return man


def stage_restore(path: str) -> dict:
    man = validate(path)
    stage = settings.DATA_DIR / "restore_staging"
    shutil.rmtree(stage, ignore_errors=True); stage.mkdir(parents=True)
    with zipfile.ZipFile(Path(path).expanduser()) as z:
        z.extractall(stage)
    return man


def apply_pending_restore() -> bool:
    """Called at startup before the DB is opened."""
    stage = settings.DATA_DIR / "restore_staging"
    if not (stage / "omrag.db").exists():
        return False
    old = settings.DATA_DIR / "backups" / f"pre-restore-{time.strftime('%Y%m%d-%H%M%S')}"
    old.mkdir(parents=True, exist_ok=True)
    for name in ("omrag.db", "omrag.db-wal", "omrag.db-shm", "qdrant", "originals"):
        src = settings.DATA_DIR / name
        if src.exists(): shutil.move(str(src), old / name)
    shutil.move(str(stage / "omrag.db"), settings.DATA_DIR / "omrag.db")
    for name in ("qdrant", "originals"):
        if (stage / name).exists(): shutil.move(str(stage / name), settings.DATA_DIR / name)
    settings.originals_dir.mkdir(exist_ok=True)
    c = sqlite3.connect(settings.DATA_DIR / "omrag.db")  # storage paths may point at another machine's folder
    for doc_id, sp in c.execute("SELECT doc_id, storage_path FROM documents").fetchall():
        c.execute("UPDATE documents SET storage_path=? WHERE doc_id=?", (str(settings.originals_dir / Path(sp.replace('\\', '/')).name), doc_id))
    c.commit(); c.close()
    shutil.rmtree(stage, ignore_errors=True)
    return True
