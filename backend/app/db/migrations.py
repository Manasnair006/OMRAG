"""Tiny forward-only migration hook (schema.sql is idempotent; add ALTERs here later)."""
from .session import conn, init_db


def migrate() -> None:
    init_db()
    c = conn()
    cols = {r["name"] for r in c.execute("PRAGMA table_info(queries)")}
    if "sources_json" not in cols:
        c.execute("ALTER TABLE queries ADD COLUMN sources_json TEXT")
