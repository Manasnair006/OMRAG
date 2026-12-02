from fastapi import APIRouter, Depends
from ..db import repositories as repo
from ..deps import current_user

router = APIRouter(tags=["tasks"])
_MAP = {"queued": "queued", "processing": "running", "done": "done", "failed": "failed"}


@router.get("/tasks")
def tasks(user: dict = Depends(current_user)):
    return [{"id": t["job_id"], "name": t["file_name"], "status": _MAP[t["status"]],
             "detail": t["error"] if t["status"] == "failed" and t["error"] else t["detail"]} for t in repo.list_tasks()]
