from typing import Optional
from fastapi import APIRouter, Depends, Response
from ..deps import admin_user
from ..services import audit

router = APIRouter(tags=["logs"])


@router.get("/logs")
def logs(action: Optional[str] = None, username: Optional[str] = None, date_from: Optional[str] = None,
         date_to: Optional[str] = None, format: str = "json", limit: int = 500, user: dict = Depends(admin_user)):
    items = audit.search(action, username, date_from, date_to, limit)
    if format == "csv":
        return Response(audit.to_csv(items), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=audit_log.csv"})
    return items
