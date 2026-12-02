from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from ..db import repositories as repo
from ..deps import admin_user
from ..errors import err
from ..services import audit, backup

router = APIRouter(tags=["library"])


class PathBody(BaseModel):
    path: str


@router.post("/library/export")
async def export(b: PathBody, user: dict = Depends(admin_user)):
    try: r = await run_in_threadpool(backup.export_library, b.path)
    except (ValueError, OSError) as e: raise err(400, "export_failed", str(e))
    audit.log(user, "export", r["path"])
    return r


@router.post("/library/restore")
async def restore(b: PathBody, user: dict = Depends(admin_user)):
    if repo.queue_depth(): raise err(409, "busy", "Files are still being processed. Wait for the queue to finish, then restore.")
    try: man = await run_in_threadpool(backup.stage_restore, b.path)
    except (ValueError, OSError) as e: raise err(400, "restore_failed", str(e))
    audit.log(user, "restore_staged", b.path)
    return {"ok": True, "validated": True, "originals": man.get("originals"),
            "message": "Backup validated. It will replace the current library the next time OMRAG starts; your current data is kept under data/backups/."}
