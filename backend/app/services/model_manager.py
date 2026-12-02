"""Lazy model loading, one heavy model at a time, idle unload (NFR-P5)."""
from __future__ import annotations
import contextlib, gc, logging, threading, time
from typing import Any, Callable
from ..config import settings

log = logging.getLogger("omrag.models")
RESIDENT, HEAVY = "resident", "heavy"  # embedder is resident; asr/ocr/clip/reranker are exclusive-heavy


class ModelManager:
    def __init__(self) -> None:
        self._cv = threading.Condition()
        self._m: dict[str, dict] = {}

    @contextlib.contextmanager
    def use(self, name: str, loader: Callable[[], Any], group: str = HEAVY):
        with self._cv:
            if name not in self._m:
                if group == HEAVY:  # wait until no other heavy model is in use, then evict them
                    deadline = time.time() + 600
                    while any(v["group"] == HEAVY and v["users"] > 0 for k, v in self._m.items() if k != name):
                        if not self._cv.wait(timeout=max(0.1, deadline - time.time())):
                            raise RuntimeError("Another model is busy; try again shortly.")
                    for k in [k for k, v in self._m.items() if v["group"] == HEAVY]:
                        self._drop(k)
                t0 = time.time()
                obj = loader()
                self._m[name] = {"obj": obj, "group": group, "users": 0, "last": time.time(), "loaded_s": round(time.time() - t0, 2)}
                log.info("model loaded", extra={"data": {"model": name, "seconds": round(time.time() - t0, 2)}})
            e = self._m[name]
            e["users"] += 1
        try:
            yield e["obj"]
        finally:
            with self._cv:
                e["users"] -= 1
                e["last"] = time.time()
                self._cv.notify_all()

    def _drop(self, name: str) -> None:
        if name in self._m and self._m[name]["users"] == 0:
            del self._m[name]
            gc.collect()
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass
            log.info("model unloaded", extra={"data": {"model": name}})

    def unload_idle(self) -> None:
        with self._cv:
            for k, v in list(self._m.items()):
                if v["users"] == 0 and time.time() - v["last"] > settings.IDLE_UNLOAD_SECONDS:
                    self._drop(k)

    def unload_all(self) -> None:
        with self._cv:
            for k in list(self._m):
                self._drop(k)

    def loaded(self) -> list[dict]:
        with self._cv:
            return [{"name": k, "group": v["group"], "in_use": v["users"] > 0,
                     "idle_s": int(time.time() - v["last"])} for k, v in self._m.items()]

    def start_idle_thread(self, stop: threading.Event) -> threading.Thread:
        def loop():
            while not stop.wait(30):
                self.unload_idle()
        t = threading.Thread(target=loop, daemon=True, name="idle-unloader")
        t.start()
        return t


mm = ModelManager()


def device() -> str:
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


def selfcheck() -> list[str]:
    missing = []
    for label, p in [("embedding", settings.embed_path), ("ASR", settings.asr_path), ("CLIP", settings.clip_path)]:
        if not p.exists():
            missing.append(f"{label} model missing at {p}")
    for m in missing:
        log.warning(m)
    return missing
