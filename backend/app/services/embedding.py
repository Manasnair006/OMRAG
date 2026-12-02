from __future__ import annotations
from ..config import settings
from .model_manager import mm, RESIDENT, device

QUERY_PREFIX = "Represent this sentence for searching relevant passages: "  # bge convention


def _load():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(str(settings.embed_path), device=device())


def embed_texts(texts: list[str], query: bool = False) -> list[list[float]]:
    if query:
        texts = [QUERY_PREFIX + t for t in texts]
    with mm.use("embedder", _load, RESIDENT) as m:
        return m.encode(texts, batch_size=16, normalize_embeddings=True, show_progress_bar=False).tolist()


def count_tokens(text: str) -> int:
    """Token count with the embedder's tokenizer; falls back to a word-based estimate."""
    try:
        with mm.use("embedder", _load, RESIDENT) as m:
            return len(m.tokenizer.encode(text, add_special_tokens=False))
    except Exception:
        return int(len(text.split()) * 1.3) + 1
