"""Map-reduce summary of one file with the local LLM (FR-GEN-7)."""
from ..config import settings
from ..db import repositories as repo
from . import embedding
from .generation import get_llm

SYS = "Summarise ONLY the text provided, in a few short bullet points. Do not add outside knowledge."


def _batches(items: list[str], budget: int) -> list[list[str]]:
    out, cur, tok = [], [], 0
    for it in items:
        t = embedding.count_tokens(it)
        if cur and tok + t > budget:
            out.append(cur); cur, tok = [], 0
        cur.append(it); tok += t
    if cur: out.append(cur)
    return out


async def summarize_doc(doc_id: str) -> dict:
    rows = repo.rows("SELECT text FROM chunks WHERE doc_id=? ORDER BY position", (doc_id,))
    if not rows:
        raise ValueError("This file has no indexed text to summarise yet.")
    llm, budget = get_llm(), max(400, settings.LLM_CTX - 900)
    parts = _batches([r["text"] for r in rows], budget)[:40]  # cap very long files
    ask = lambda text: llm.complete([{"role": "system", "content": SYS}, {"role": "user", "content": text}], 220)
    level = [await ask("\n\n".join(p)) for p in parts]
    while len(level) > 1:
        groups = _batches(level, budget)
        if len(groups) >= len(level):  # summaries too large to merge pairwise: truncate and finish
            level = [await ask("\n".join(level)[: budget * 3])]
        else:
            level = [await ask("\n\n".join(g)) for g in groups]
    return {"doc_id": doc_id, "summary": level[0], "parts": len(parts)}
