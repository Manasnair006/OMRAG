from __future__ import annotations
import json, logging, re, time
from abc import ABC, abstractmethod
from typing import AsyncIterator, Optional
import httpx
from starlette.concurrency import run_in_threadpool
from ..config import settings
from ..db import repositories as repo
from ..db.session import tx
from . import audit, embedding, retrieval

log = logging.getLogger("omrag.gen")
INSUFFICIENT = "INSUFFICIENT_EVIDENCE"
NO_EVIDENCE_MSG = "I could not find supporting evidence for that in the indexed files, so I won't guess."
LLM_DOWN_MSG = "The local language model is not reachable, so no written answer could be generated. The matching passages are shown below."

SYSTEM_PROMPT = (
    "You are a careful assistant inside an offline evidence-search system.\n"
    "Rules:\n"
    "1. Answer ONLY from the numbered context blocks provided.\n"
    "2. Cite every claim with [n], where n is the number of the supporting context block.\n"
    f"3. If the context does not contain the answer, reply with exactly: {INSUFFICIENT}\n"
    "4. Never use outside knowledge.\n"
    "5. Be concise.")


# ---------------- LLM clients
class LLMError(Exception): ...


class LLMClient(ABC):
    def __init__(self):
        self.url = settings.LLM_URL.rstrip("/")
        self.model = settings.LLM_MODEL
        self.timeout = httpx.Timeout(connect=3, read=180, write=10, pool=5)

    @abstractmethod
    def stream(self, messages: list[dict], max_tokens: int = 512) -> AsyncIterator[dict]: ...
    @abstractmethod
    async def ping(self) -> bool: ...

    async def complete(self, messages: list[dict], max_tokens: int = 128) -> str:
        out = []
        async for ev in self.stream(messages, max_tokens):
            if "t" in ev: out.append(ev["t"])
        return "".join(out).strip()


class LlamaServerClient(LLMClient):
    async def stream(self, messages, max_tokens=512):
        body = {"model": self.model, "messages": messages, "stream": True, "temperature": 0.1,
                "max_tokens": max_tokens, "stream_options": {"include_usage": True}}
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as c:
                async with c.stream("POST", f"{self.url}/v1/chat/completions", json=body) as r:
                    if r.status_code >= 400:
                        raise LLMError(f"LLM returned HTTP {r.status_code}")
                    async for line in r.aiter_lines():
                        if not line.startswith("data:"): continue
                        data = line[5:].strip()
                        if data == "[DONE]": break
                        j = json.loads(data)
                        if j.get("usage"):
                            yield {"usage": {"prompt": j["usage"].get("prompt_tokens", 0), "completion": j["usage"].get("completion_tokens", 0)}}
                        for ch in j.get("choices", []):
                            tok = (ch.get("delta") or {}).get("content")
                            if tok: yield {"t": tok}
        except httpx.HTTPError as e:
            raise LLMError(str(e) or "connection failed")

    async def ping(self):
        try:
            async with httpx.AsyncClient(timeout=2) as c:
                return (await c.get(f"{self.url}/health")).status_code < 500 or True
        except httpx.HTTPError:
            return False


class OllamaClient(LLMClient):
    async def stream(self, messages, max_tokens=512):
        body = {"model": self.model, "messages": messages, "stream": True,
                "options": {"temperature": 0.1, "num_predict": max_tokens, "num_ctx": settings.LLM_CTX}}
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as c:
                async with c.stream("POST", f"{self.url}/api/chat", json=body) as r:
                    if r.status_code >= 400:
                        raise LLMError(f"LLM returned HTTP {r.status_code}")
                    async for line in r.aiter_lines():
                        if not line.strip(): continue
                        j = json.loads(line)
                        tok = (j.get("message") or {}).get("content")
                        if tok: yield {"t": tok}
                        if j.get("done"):
                            yield {"usage": {"prompt": j.get("prompt_eval_count", 0), "completion": j.get("eval_count", 0)}}
        except httpx.HTTPError as e:
            raise LLMError(str(e) or "connection failed")

    async def ping(self):
        try:
            async with httpx.AsyncClient(timeout=2) as c:
                await c.get(f"{self.url}/api/tags")
                return True
        except httpx.HTTPError:
            return False


def get_llm() -> LLMClient:
    return OllamaClient() if settings.LLM_BACKEND == "ollama" else LlamaServerClient()


# ---------------- prompt building
def _fmt_time(s: Optional[float]) -> str:
    s = int(s or 0)
    return f"{s // 60:02d}:{s % 60:02d}"


def label(n: int, s: dict) -> str:
    parts = [f"[{n}] {s['source']}"]
    if s.get("page"): parts[0] += f", page {s['page']}"
    if s["type"] == "audio" and s.get("start_time") is not None:
        parts.append(f"t={_fmt_time(s['start_time'])}-{_fmt_time(s['end_time'])}")
    if s["type"] == "image" and s.get("bbox"):
        parts.append("image region " + str([round(x, 2) for x in s["bbox"]]))
    return " | ".join(parts)


def trim_to_budget(question: str, sources: list[dict], history: list[dict]) -> list[dict]:
    """Drop lowest-scoring chunks until the prompt fits the context window (reserve 600 tokens for the answer)."""
    fixed = embedding.count_tokens(SYSTEM_PROMPT + question) + sum(embedding.count_tokens(h["q"] + h["a"][:600]) for h in history) + 600
    budget = settings.LLM_CTX - fixed
    kept = sorted(sources, key=lambda s: -s["score"])
    while len(kept) > 1 and sum(embedding.count_tokens(s["text"]) + 30 for s in kept) > budget:
        kept.pop()
    return kept


def build_messages(question: str, sources: list[dict], history: list[dict]) -> list[dict]:
    ctx = "\n\n".join(f"{label(i, s)}\n{s['text']}" for i, s in enumerate(sources, 1))
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    for h in history[-3:]:
        msgs += [{"role": "user", "content": h["q"]}, {"role": "assistant", "content": h["a"][:600]}]
    msgs.append({"role": "user", "content": f"Context:\n{ctx}\n\nQuestion: {question}"})
    return msgs


_CIT = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")


def parse_citations(answer: str, n_sources: int) -> tuple[str, list[int], bool]:
    """Keep only markers that map to a real source. Returns (clean_answer, cited_indexes, uncited)."""
    cited: list[int] = []

    def fix(m):
        nums = [int(x) for x in m.group(1).split(",")]
        ok = [x for x in nums if 1 <= x <= n_sources]
        cited.extend(ok)
        return "".join(f"[{x}]" for x in ok)

    clean = re.sub(r"\s{2,}", " ", _CIT.sub(fix, answer)).strip()
    return clean, sorted(set(cited)), not cited


_FOLLOW = re.compile(r"\b(it|its|they|them|their|this|that|those|these|he|she|his|her|there|same|more)\b", re.I)


async def condense(question: str, history: list[dict], llm: LLMClient) -> str:
    if not history or not (len(question.split()) <= 7 or _FOLLOW.search(question)):
        return question
    h = "\n".join(f"User: {x['q']}\nAssistant: {x['a'][:300]}" for x in history[-3:])
    try:
        out = await llm.complete([{"role": "system", "content": "Rewrite the follow-up as one standalone search question. Output only the question."},
                                  {"role": "user", "content": f"{h}\n\nFollow-up: {question}"}], 60)
        return out.strip().strip('"') or question
    except Exception:
        return question


def _history(session_id: str) -> list[dict]:
    r = repo.rows("SELECT question q, COALESCE(answer,'') a FROM queries WHERE session_id=? AND insufficient=0 ORDER BY created_at DESC LIMIT 3", (session_id,))
    return list(reversed(r))


def _save(user, session_id, question, answer, sources, latency_ms, insufficient, uncited, cited_idx) -> str:
    qid = repo.uid()
    with tx() as c:
        c.execute("INSERT INTO queries(query_id,session_id,user_id,question,answer,latency_ms,created_at,insufficient,uncited,sources_json) VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (qid, session_id, user["user_id"], question, answer, latency_ms, repo.now(), int(insufficient), int(uncited), json.dumps(sources)))
        for rank, i in enumerate(cited_idx or range(1, len(sources) + 1), 1):
            s = sources[i - 1]
            c.execute("INSERT INTO citations(citation_id,query_id,chunk_id,score,rank) VALUES(?,?,?,?,?)",
                      (repo.uid(), qid, s["chunk_id"], s["score"], rank))
    audit.log(user, "query", qid, question[:200])
    return qid


async def run_query(user: dict, question: str, k=None, filters=None, session_id=None) -> AsyncIterator[tuple[str, dict]]:
    """Shared by /api/query and /api/query/stream. Yields ('sources'|'token'|'done', data)."""
    t_start = time.time()
    if session_id and not repo.one("SELECT 1 x FROM chat_sessions WHERE session_id=? AND user_id=?", (session_id, user["user_id"])):
        session_id = None
    if not session_id:
        session_id = repo.uid()
        with tx() as c:
            c.execute("INSERT INTO chat_sessions(session_id,user_id,started_at) VALUES(?,?,?)", (session_id, user["user_id"], repo.now()))
    history = _history(session_id)
    llm = get_llm()
    standalone = await condense(question, history, llm)
    sources, timing = await run_in_threadpool(retrieval.retrieve, standalone, k, filters)
    t_ret = timing.get("retrieval_s", 0.0)
    log.info("retrieval", extra={"data": timing})
    done = {"answer": "", "timings": {"retrieval_s": t_ret, "llm_s": 0.0}, "prompt_tokens": 0, "completion_tokens": 0,
            "insufficient_evidence": False, "llm_unavailable": False, "uncited": False, "session_id": session_id}

    if not sources:
        done.update(answer=NO_EVIDENCE_MSG, insufficient_evidence=True)
        yield "sources", {"sources": []}
        done["query_id"] = _save(user, session_id, question, NO_EVIDENCE_MSG, [], int((time.time() - t_start) * 1000), True, False, [])
        yield "done", done
        return

    sources = trim_to_budget(standalone, sources, history)
    yield "sources", {"sources": sources}
    t_llm = time.time()
    text, usage = [], {"prompt": 0, "completion": 0}
    try:
        async for ev in llm.stream(build_messages(standalone, sources, history)):
            if "t" in ev:
                text.append(ev["t"]); yield "token", {"t": ev["t"]}
            elif "usage" in ev:
                usage = ev["usage"]
    except LLMError as e:
        log.warning("LLM unavailable: %s", e)
        done.update(answer=LLM_DOWN_MSG, llm_unavailable=True)
        done["query_id"] = _save(user, session_id, question, LLM_DOWN_MSG, sources, int((time.time() - t_start) * 1000), False, False, [])
        yield "done", done
        return
    raw = "".join(text).strip()
    done["timings"]["llm_s"] = round(time.time() - t_llm, 3)
    done["prompt_tokens"], done["completion_tokens"] = usage["prompt"], usage["completion"] or max(1, len(raw.split()))
    if INSUFFICIENT in raw or not raw:
        done.update(answer=NO_EVIDENCE_MSG, insufficient_evidence=True)
        cited, ans, unc = [], NO_EVIDENCE_MSG, False
    else:
        ans, cited, unc = parse_citations(raw, len(sources))
        done.update(answer=ans, uncited=unc)
    done["query_id"] = _save(user, session_id, question, ans, sources, int((time.time() - t_start) * 1000), done["insufficient_evidence"], unc, cited)
    yield "done", done
