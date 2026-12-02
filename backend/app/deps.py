from typing import Optional
from fastapi import Depends, Request, Response
import jwt
from .config import settings
from .db import repositories as repo
from .errors import err
from .security import decode_token, make_token

DEMO_USER = {"user_id": "demo", "username": "demo", "role": "admin", "is_evaluator": 1}


def _token(request: Request) -> Optional[str]:
    h = request.headers.get("authorization", "")
    if h.lower().startswith("bearer "):
        return h[7:].strip()
    return request.query_params.get("token")  # <audio>/<img>/<iframe> cannot send headers


def current_user(request: Request, response: Response) -> dict:
    if not settings.AUTH_ENABLED:
        return DEMO_USER
    t = _token(request)
    if not t:
        raise err(401, "unauthorized", "Please sign in to continue.")
    try:
        p = decode_token(t)
    except jwt.ExpiredSignatureError:
        raise err(401, "session_expired", "Your session expired after a period of inactivity. Please sign in again.")
    except jwt.PyJWTError:
        raise err(401, "unauthorized", "Your session is not valid. Please sign in again.")
    u = repo.get_user(p["sub"])
    if not u or not u["active"]:
        raise err(401, "unauthorized", "This account is no longer active.")
    response.headers["X-Refreshed-Token"] = make_token(u["user_id"], u["username"], u["role"])  # sliding expiry
    return u


def admin_user(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise err(403, "forbidden", "This action needs an administrator account.")
    return user
