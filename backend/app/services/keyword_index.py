import re
from typing import Optional
from ..db.session import conn

_WORD = re.compile(r"[\w][\w'\-]*", re.UNICODE)


def sanitize_fts_query(q: str) -> str:
    """Turn free text into a safe FTS5 expression: quoted terms joined with OR (no operators survive)."""
    terms = []
    for w in _WORD.findall(q):
        w = w.replace('"', "").strip("'-")
        if w:
            terms.append(f'"{w}"')
    return " OR ".join(dict.fromkeys(terms))


def search(q: str, n: int, doc_ids: Optional[list[str]] = None) -> list[tuple[str, float]]:
    expr = sanitize_fts_query(q)
    if not expr or doc_ids == []:
        return []
    sql = ("SELECT c.chunk_id, bm25(chunks_fts) AS s FROM chunks_fts JOIN chunks c ON c.rid=chunks_fts.rowid "
           "WHERE chunks_fts MATCH ?")
    args: list = [expr]
    if doc_ids is not None:
        sql += f" AND c.doc_id IN ({','.join('?' * len(doc_ids))})"
        args += doc_ids
    sql += " ORDER BY s LIMIT ?"
    args.append(n)
    return [(r["chunk_id"], -float(r["s"])) for r in conn().execute(sql, args)]
