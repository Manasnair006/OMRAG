from fastapi import APIRouter, Depends
from starlette.concurrency import run_in_threadpool
from ..db import repositories as repo
from ..deps import current_user
from ..errors import err
from ..models.schemas import ImageSearchRequest
from ..services import clip
from ..services.vector_store import get_store

router = APIRouter(tags=["images"])


@router.post("/images/search")
async def image_search(body: ImageSearchRequest, user: dict = Depends(current_user)):
    def work():
        try:
            v = clip.embed_text(body.query)
        except Exception:
            raise err(503, "clip_unavailable", "The image-search model is not installed. Check the CLIP model path in Settings.")
        return get_store().search("images", v, body.k)
    hits = await run_in_threadpool(work)
    out = []
    for _id, score, p in hits:
        d = repo.get_document(p["doc_id"])
        if d:
            out.append({"doc_id": d["doc_id"], "source": d["file_name"], "type": "image", "score": round(max(0.0, score), 4),
                        "raw_url": f"/api/files/{d['doc_id']}/raw"})
    return {"results": out}
