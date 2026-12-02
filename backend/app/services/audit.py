import csv, io
from typing import Optional
from ..db.repositories import now, rows
from ..db.session import tx


def log(user: Optional[dict], action: str, target: str = "", detail: str = "") -> None:
    with tx() as c:
        c.execute("INSERT INTO audit_log(user_id,username,action,target,detail,timestamp) VALUES(?,?,?,?,?,?)",
                  ((user or {}).get("user_id"), (user or {}).get("username"), action, target, detail, now()))


def search(action=None, username=None, date_from=None, date_to=None, limit=500) -> list[dict]:
    q, a = "SELECT * FROM audit_log WHERE 1=1", []
    if action: q += " AND action=?"; a.append(action)
    if username: q += " AND username=?"; a.append(username)
    if date_from: q += " AND timestamp>=?"; a.append(date_from)
    if date_to: q += " AND timestamp<=?"; a.append(date_to)
    return rows(q + " ORDER BY log_id DESC LIMIT ?", tuple(a + [limit]))


def to_csv(items: list[dict]) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=["log_id", "timestamp", "username", "user_id", "action", "target", "detail"])
    w.writeheader()
    for r in items:
        w.writerow({k: r.get(k) for k in w.fieldnames})
    return out.getvalue()
