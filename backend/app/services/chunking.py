from __future__ import annotations
from dataclasses import dataclass
from typing import Callable, Optional
from .extractors.base import RawSegment


@dataclass
class Chunk:
    text: str
    modality: str
    page_no: Optional[int] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    bbox: Optional[list[float]] = None
    position: int = 0
    token_count: int = 0


def _union(boxes):
    b = [x for x in boxes if x]
    if not b:
        return None
    return [min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b)]


def chunk_segments(segs: list[RawSegment], modality: str, size: int, overlap_pct: int,
                   count: Callable[[str], int]) -> list[Chunk]:
    """Token-aware chunking. Text never crosses a page boundary (page_no stays exact);
    audio / image-OCR chunks are built from whole segments so they map to a clean time span / region."""
    out: list[Chunk] = []
    if modality in ("audio", "image"):
        buf: list[RawSegment] = []
        tok = 0

        def flush():
            nonlocal buf, tok
            if buf:
                out.append(Chunk(" ".join(s.text for s in buf), modality, buf[0].page_no,
                                 buf[0].start_time, buf[-1].end_time, _union([s.bbox for s in buf]), token_count=tok))
            buf, tok = [], 0

        for s in segs:
            t = count(s.text)
            if buf and tok + t > size:
                flush()
            buf.append(s); tok += t
        flush()
    else:
        for s in segs:
            words = s.text.split()
            if not words:
                continue
            total = max(1, count(s.text))
            ratio = total / len(words)  # tokens per word, measured once per segment
            win = max(8, int(size / ratio))
            step = max(1, int(win * (1 - overlap_pct / 100)))
            i = 0
            while i < len(words):
                part = words[i:i + win]
                out.append(Chunk(" ".join(part), modality, s.page_no, token_count=int(len(part) * ratio) + 1))
                if i + win >= len(words):
                    break
                i += step
    for n, c in enumerate(out):
        c.position = n
    return out
