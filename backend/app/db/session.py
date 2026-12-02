import contextlib, sqlite3, threading
from pathlib import Path
from ..config import settings

_local = threading.local()
SCHEMA = Path(__file__).with_name("schema.sql")


def db_path() -> Path:
    return settings.DATA_DIR / "omrag.db"


def conn() -> sqlite3.Connection:
    cache = getattr(_local, "c", None)
    if cache is None:
        cache = _local.c = {}
    p = str(db_path())
    c = cache.get(p)
    if c is None:
        c = sqlite3.connect(p, timeout=30, isolation_level=None, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA synchronous=NORMAL")
        cache[p] = c
    return c


@contextlib.contextmanager
def tx():
    """Atomic write transaction."""
    c = conn()
    c.execute("BEGIN IMMEDIATE")
    try:
        yield c
        c.execute("COMMIT")
    except BaseException:
        c.execute("ROLLBACK")
        raise


def init_db() -> None:
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn().executescript(SCHEMA.read_text(encoding="utf-8"))
