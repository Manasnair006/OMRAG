from dataclasses import dataclass, field
from typing import Callable, Optional

Progress = Callable[[str, str], None]  # (stage, detail)


@dataclass
class RawSegment:
    text: str
    page_no: Optional[int] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    bbox: Optional[list[float]] = None


@dataclass
class Extracted:
    segments: list[RawSegment]
    page_count: Optional[int] = None
    duration_s: Optional[float] = None
    language: Optional[str] = None
    full_text: Optional[str] = None
    transcript_segments: Optional[list[dict]] = field(default=None)
