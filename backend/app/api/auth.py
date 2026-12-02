from fastapi import APIRouter, Depends, Request
from ..config import settings
from ..db import repositories as repo
from ..deps import _token, current_user
from ..errors import err
from ..models.schemas import LoginRequest
from ..security import limiter, make_token, revoke, verify_password
from ..services import audit

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(body: LoginRequest):
    wait = limiter.locked_for(body.username.lower())
    if wait:
        raise err(429, "too_many_attempts", f"Too many failed sign-ins. Please wait {wait} seconds and try again.")
    u = repo.get_user_by_name(body.username)
    if not u or not u["active"] or not verify_password(u["password_hash"], body.password):
        limiter.fail(body.username.lower())
        audit.log({"username": body.username}, "login_failed")
        raise err(401, "bad_credentials", "The username or password is incorrect.")
    limiter.ok(body.username.lower())
    audit.log(u, "login")
    return {"token": make_token(u["user_id"], u["username"], u["role"]), "role": u["role"], "expires_in": settings.SESSION_MINUTES * 60}


@router.post("/logout")
def logout(request: Request, user: dict = Depends(current_user)):
    t = _token(request)
    if t: revoke(t)
    audit.log(user, "logout")
    return {"ok": True}


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return {"user_id": user["user_id"], "username": user["username"], "role": user["role"], "is_evaluator": bool(user.get("is_evaluator"))}
