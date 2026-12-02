"""Settings: .env + environment, with admin-editable overrides stored in SQLite."""
from __future__ import annotations
import json
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]

EDITABLE = {
    "MAX_UPLOAD_MB", "CHUNK_TOKENS", "CHUNK_OVERLAP_PCT", "DEFAULT_K", "RELEVANCE_THRESHOLD",
    "USE_RERANKER", "LLM_BACKEND", "LLM_URL", "LLM_MODEL", "LLM_CTX", "EMBED_MODEL",
    "ASR_MODEL_SIZE", "LAN_ACCESS", "IDLE_UNLOAD_SECONDS", "SESSION_MINUTES",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATA_DIR: Path = BASE_DIR / "data"
    MODELS_DIR: Path = BASE_DIR / "models_store"
    MAX_UPLOAD_MB: int = 200
    ALLOWED_EXT: list[str] = [".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png", ".wav", ".mp3", ".m4a"]
    CHUNK_TOKENS: int = 400
    CHUNK_OVERLAP_PCT: int = 12
    DEFAULT_K: int = 5
    RELEVANCE_THRESHOLD: float = 0.35
    USE_RERANKER: bool = False
    RERANK_MODEL: str = "ms-marco-MiniLM-L-6-v2"
    LLM_BACKEND: str = "llama_server"  # "llama_server" | "ollama"
    LLM_URL: str = "http://127.0.0.1:8080"
    LLM_MODEL: str = "qwen2.5-3b-instruct-q4"
    LLM_CTX: int = 4096
    EMBED_MODEL: str = "bge-small-en-v1.5"
    ASR_MODEL_SIZE: str = "base"
    CLIP_MODEL: str = "clip-vit-b-32.pt"
    LAN_ACCESS: bool = False
    AUTH_ENABLED: bool = True
    IDLE_UNLOAD_SECONDS: int = 300
    SESSION_MINUTES: int = 30
    OMRAG_ADMIN_USER: str = "admin"
    OMRAG_ADMIN_PASSWORD: str = ""

    @property
    def embed_path(self) -> Path:
        return self.MODELS_DIR / self.EMBED_MODEL

    @property
    def asr_path(self) -> Path:
        return self.MODELS_DIR / f"faster-whisper-{self.ASR_MODEL_SIZE}"

    @property
    def clip_path(self) -> Path:
        return self.MODELS_DIR / self.CLIP_MODEL

    @property
    def rerank_path(self) -> Path:
        return self.MODELS_DIR / self.RERANK_MODEL

    @property
    def originals_dir(self) -> Path:
        return self.DATA_DIR / "originals"

    @property
    def qdrant_dir(self) -> Path:
        return self.DATA_DIR / "qdrant"


settings = Settings()


def apply_overrides(rows: list[tuple[str, str]]) -> None:
    for k, v in rows:
        if k in EDITABLE:
            setattr(settings, k, json.loads(v))
