"""Pydantic models mirroring the frontend TypeScript types (snake_case, unchanged names)."""
from typing import Literal, Optional
from pydantic import BaseModel, Field

Modality = Literal["pdf", "docx", "image", "audio"]


class Source(BaseModel):
    source: str
    page: Optional[int] = None
    type: Modality
    score: float
    text: str
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    bbox: Optional[list[float]] = None
    chunk_id: Optional[str] = None
    doc_id: Optional[str] = None


class Timings(BaseModel):
    retrieval_s: float = 0.0
    llm_s: float = 0.0


class QueryResponse(BaseModel):
    answer: str
    sources: list[Source]
    timings: Timings
    prompt_tokens: int = 0
    completion_tokens: int = 0
    insufficient_evidence: Optional[bool] = None
    llm_unavailable: Optional[bool] = None
    uncited: Optional[bool] = None
    session_id: Optional[str] = None
    query_id: Optional[str] = None


class Filters(BaseModel):
    file_types: Optional[list[str]] = None
    doc_ids: Optional[list[str]] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    k: Optional[int] = Field(default=None, ge=1, le=20)
    filters: Optional[Filters] = None
    session_id: Optional[str] = None


class Task(BaseModel):
    id: str
    name: str
    status: Literal["queued", "running", "done", "failed"]
    detail: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str
    role: Literal["analyst", "admin"] = "analyst"
    is_evaluator: bool = False


class UserPatch(BaseModel):
    password: Optional[str] = None
    role: Optional[Literal["analyst", "admin"]] = None
    is_evaluator: Optional[bool] = None
    active: Optional[bool] = None


class ImageSearchRequest(BaseModel):
    query: str = Field(min_length=1)
    k: int = Field(default=5, ge=1, le=30)
