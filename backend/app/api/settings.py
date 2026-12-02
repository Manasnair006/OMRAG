from fastapi import APIRouter, Depends
from ..config import EDITABLE, settings
from ..db import repositories as repo
from ..deps import admin_user
from ..errors import err
from ..services import audit

router = APIRouter(tags=["settings"])


def _view(): return {k: getattr(settings, k) for k in sorted(EDITABLE)}


@router.get("/settings")
def get_settings(user: dict = Depends(admin_user)):
    return _view()


@router.put("/settings")
def put_settings(body: dict, user: dict = Depends(admin_user)):
    bad = [k for k in body if k not in EDITABLE]
    if bad: raise err(422, "validation_error", f"These settings cannot be changed here: {', '.join(bad)}.")
    clean = {}
    for k, v in body.items():
        cur = getattr(settings, k)
        try: clean[k] = type(cur)(v) if not isinstance(cur, bool) else bool(v)
        except (TypeError, ValueError): raise err(422, "validation_error", f"'{k}' has an invalid value.")
    if clean.get("LLM_BACKEND", "llama_server") not in ("llama_server", "ollama"):
        raise err(422, "validation_error", "LLM_BACKEND must be 'llama_server' or 'ollama'.")
    if not 1 <= clean.get("CHUNK_OVERLAP_PCT", 12) <= 50 or clean.get("CHUNK_TOKENS", 400) < 50:
        raise err(422, "validation_error", "Chunk size must be at least 50 tokens and overlap between 1 and 50 percent.")
    for k, v in clean.items(): setattr(settings, k, v)
    repo.save_settings(clean)
    audit.log(user, "settings_change", "", ", ".join(clean))
    return {**_view(), "note": "LAN_ACCESS and model changes take effect after restart / next model load." if {"LAN_ACCESS", "EMBED_MODEL"} & clean.keys() else ""}
