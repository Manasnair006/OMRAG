import json
from fastapi import APIRouter, Depends
from ..db import repositories as repo
from ..deps import current_user
from ..errors import err

router = APIRouter(tags=["sources"])


@router.get("/sources/{chunk_id}")
def source(chunk_id: str, user: dict = Depends(current_user)):
    c = repo.get_chunk(chunk_id)
    if not c: raise err(404, "not_found", "That source was not found. Its file may have been deleted or re-indexed.")
    return {"chunk_id": c["chunk_id"], "doc_id": c["doc_id"], "source": c["file_name"], "type": c["doc_modality"], "text": c["text"],
            "page": c["page_no"], "start_time": c["start_time"], "end_time": c["end_time"],
            "bbox": json.loads(c["bbox"]) if c["bbox"] else None, "position": c["position"],
            "document": {"doc_id": c["doc_id"], "file_name": c["file_name"], "file_type": c["file_type"],
                         "page_count": c["page_count"], "duration_s": c["duration_s"], "raw_url": f"/api/files/{c['doc_id']}/raw"}}
