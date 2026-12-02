import os
from fastapi import APIRouter, Depends, Request
from ..config import settings
from ..db import repositories as repo
from ..deps import current_user
from ..security import violations
from ..services.generation import get_llm
from ..services.model_manager import mm, selfcheck
from ..services.vector_store import get_store

router = APIRouter(tags=["status"])


@router.get("/health")
def health():
    return {"status": "ok"}


def _dir_size(p):
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.exists() else 0


@router.get("/status")
async def status(request: Request, user: dict = Depends(current_user)):
    import psutil
    vm, proc = psutil.virtual_memory(), psutil.Process(os.getpid())
    store = get_store()
    return {"loaded_models": mm.loaded(),
            "ram": {"process_mb": round(proc.memory_info().rss / 1e6), "system_used_pct": vm.percent, "system_total_mb": round(vm.total / 1e6)},
            "index": {"chunks": repo.chunk_count(), "text_vectors": store.count("chunks"), "image_vectors": store.count("images"),
                      "size_mb": round(_dir_size(settings.qdrant_dir) / 1e6, 1)},
            "queue_depth": repo.queue_depth(), "llm_reachable": await get_llm().ping(),
            "offline_ok": not violations(), "violations": violations(), "missing_models": selfcheck()}
