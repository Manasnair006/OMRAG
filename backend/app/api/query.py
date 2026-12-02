import json
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from ..db import repositories as repo
from ..deps import current_user
from ..errors import err
from ..models.schemas import QueryRequest, QueryResponse
from ..services import audit
from ..services.generation import run_query

router = APIRouter(tags=["query"])


def _args(b: QueryRequest):
    return b.question.strip(), b.k, (b.filters.model_dump() if b.filters else None), b.session_id


@router.post("/query", response_model=QueryResponse, response_model_exclude_none=True)
async def query(body: QueryRequest, user: dict = Depends(current_user)):
    sources, done = [], {}
    async for name, data in run_query(user, *_args(body)):
        if name == "sources": sources = data["sources"]
        elif name == "done": done = data
    return {**done, "sources": sources}


@router.post("/query/stream")
async def query_stream(body: QueryRequest, request: Request, user: dict = Depends(current_user)):
    def sse(ev, data): return f"event: {ev}\ndata: {json.dumps(data)}\n\n"

    async def gen():
        agen = run_query(user, *_args(body))
        try:
            async for name, data in agen:
                yield sse(name, data)
                if await request.is_disconnected():
                    break
        except Exception as e:  # never leave the stream hanging
            yield sse("error", {"message": "Something went wrong while answering. Please try again."})
        finally:
            await agen.aclose()  # closes the upstream httpx stream => cancels the LLM request
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/history")
def history(all: bool = False, limit: int = 100, user: dict = Depends(current_user)):
    q = "SELECT query_id id, session_id, question, answer, created_at, insufficient, uncited, sources_json FROM queries"
    if all and user["role"] == "admin":
        r = repo.rows(q + " ORDER BY created_at DESC LIMIT ?", (limit,))
    else:
        r = repo.rows(q + " WHERE user_id=? ORDER BY created_at DESC LIMIT ?", (user["user_id"], limit))
    for x in r: x["sources"] = json.loads(x.pop("sources_json") or "[]")
    return r


@router.delete("/history/{qid}")
def delete_history(qid: str, user: dict = Depends(current_user)):
    q = repo.one("SELECT user_id FROM queries WHERE query_id=?", (qid,))
    if not q or (q["user_id"] != user["user_id"] and user["role"] != "admin"):
        raise err(404, "not_found", "That history entry was not found.")
    from ..db.session import tx
    with tx() as c: c.execute("DELETE FROM queries WHERE query_id=?", (qid,))
    audit.log(user, "history_delete", qid)
    return {"ok": True}
