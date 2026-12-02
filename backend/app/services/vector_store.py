from __future__ import annotations
import threading
from abc import ABC, abstractmethod
from typing import Optional
from ..config import settings


class VectorStore(ABC):
    @abstractmethod
    def upsert(self, collection: str, ids: list[str], vectors: list[list[float]], payloads: list[dict]) -> None: ...
    @abstractmethod
    def search(self, collection: str, vector: list[float], n: int, doc_ids: Optional[list[str]] = None) -> list[tuple[str, float, dict]]: ...
    @abstractmethod
    def delete_doc(self, doc_id: str) -> None: ...
    @abstractmethod
    def count(self, collection: str) -> int: ...


class QdrantStore(VectorStore):
    def __init__(self, path):
        from qdrant_client import QdrantClient
        path.mkdir(parents=True, exist_ok=True)
        self.c = QdrantClient(path=str(path))
        self.lock = threading.Lock()

    def _ensure(self, coll: str, dim: int):
        from qdrant_client import models as qm
        if not self.c.collection_exists(coll):
            self.c.create_collection(coll, vectors_config=qm.VectorParams(size=dim, distance=qm.Distance.COSINE))

    def upsert(self, collection, ids, vectors, payloads):
        if not ids:
            return
        from qdrant_client import models as qm
        with self.lock:
            self._ensure(collection, len(vectors[0]))
            self.c.upsert(collection, points=[qm.PointStruct(id=i, vector=v, payload=p) for i, v, p in zip(ids, vectors, payloads)])

    def search(self, collection, vector, n, doc_ids=None):
        from qdrant_client import models as qm
        with self.lock:
            if not self.c.collection_exists(collection):
                return []
            flt = qm.Filter(must=[qm.FieldCondition(key="doc_id", match=qm.MatchAny(any=doc_ids))]) if doc_ids is not None else None
            res = self.c.query_points(collection, query=vector, limit=n, query_filter=flt, with_payload=True).points
        return [((p.payload or {}).get("chunk_id") or str(p.id), float(p.score), p.payload or {}) for p in res]

    def delete_doc(self, doc_id):
        from qdrant_client import models as qm
        flt = qm.FilterSelector(filter=qm.Filter(must=[qm.FieldCondition(key="doc_id", match=qm.MatchValue(value=doc_id))]))
        with self.lock:
            for coll in ("chunks", "images"):
                if self.c.collection_exists(coll):
                    self.c.delete(coll, points_selector=flt)

    def count(self, collection):
        with self.lock:
            return self.c.count(collection).count if self.c.collection_exists(collection) else 0


_store: Optional[VectorStore] = None


def get_store() -> VectorStore:
    global _store
    if _store is None:
        _store = QdrantStore(settings.qdrant_dir)
    return _store


def reset_store() -> None:
    global _store
    _store = None
