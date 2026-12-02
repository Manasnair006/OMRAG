from fastapi import APIRouter, Depends
from ..db import repositories as repo
from ..db.session import tx
from ..deps import admin_user
from ..errors import err
from ..models.schemas import UserCreate, UserPatch
from ..security import hash_password
from ..services import audit

router = APIRouter(tags=["users"])


def _hash(p):
    try: return hash_password(p)
    except ValueError as e: raise err(422, "weak_password", str(e))


@router.get("/users")
def list_users(user: dict = Depends(admin_user)): return repo.list_users()


@router.post("/users", status_code=201)
def create(b: UserCreate, user: dict = Depends(admin_user)):
    if repo.get_user_by_name(b.username): raise err(409, "exists", "That username is already taken.")
    uid = repo.create_user(b.username, _hash(b.password), b.role, b.is_evaluator)
    audit.log(user, "user_create", uid, b.username)
    return {"user_id": uid, "username": b.username, "role": b.role}


@router.patch("/users/{uid}")
def patch(uid: str, b: UserPatch, user: dict = Depends(admin_user)):
    u = repo.get_user(uid)
    if not u: raise err(404, "not_found", "User not found.")
    if uid == user["user_id"] and (b.active is False or (b.role and b.role != "admin")):
        raise err(409, "self_lockout", "You cannot remove your own admin access.")
    sets, a = [], []
    if b.password: sets.append("password_hash=?"); a.append(_hash(b.password))
    if b.role: sets.append("role=?"); a.append(b.role)
    if b.is_evaluator is not None: sets.append("is_evaluator=?"); a.append(int(b.is_evaluator))
    if b.active is not None: sets.append("active=?"); a.append(int(b.active))
    if sets:
        with tx() as c: c.execute(f"UPDATE users SET {','.join(sets)} WHERE user_id=?", (*a, uid))
    audit.log(user, "user_update", uid, u["username"])
    return {"ok": True}


@router.delete("/users/{uid}")
def delete(uid: str, user: dict = Depends(admin_user)):
    if uid == user["user_id"]: raise err(409, "self_delete", "You cannot delete your own account.")
    u = repo.get_user(uid)
    if not u: raise err(404, "not_found", "User not found.")
    with tx() as c: c.execute("DELETE FROM users WHERE user_id=?", (uid,))
    audit.log(user, "user_delete", uid, u["username"])
    return {"ok": True}
