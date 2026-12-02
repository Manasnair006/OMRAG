from __future__ import annotations
import statistics
import numpy as np
from .base import Extracted, Progress, RawSegment

MIN_TEXT_CHARS = 30  # fewer characters than this on a page => treat as scanned


def _page_text(page) -> str:
    parts: list[str] = []
    try:
        d = page.get_text("dict")
        sizes = [s["size"] for b in d["blocks"] if b.get("type") == 0 for l in b["lines"] for s in l["spans"] if s["text"].strip()]
        med = statistics.median(sizes) if sizes else 0
        for b in d["blocks"]:
            if b.get("type") != 0:
                continue
            for l in b["lines"]:
                txt = "".join(s["text"] for s in l["spans"]).strip()
                if not txt:
                    continue
                big = med and max((s["size"] for s in l["spans"]), default=0) > med * 1.2 and len(txt) < 120
                parts.append(("# " + txt) if big else txt)
    except Exception:
        parts = [page.get_text("text")]
    text = "\n".join(parts)
    try:
        for t in page.find_tables().tables:
            md = t.to_markdown()
            if md.strip():
                text += "\n\n" + md
    except Exception:
        pass
    return text


def extract(path: str, progress: Progress) -> Extracted:
    import fitz
    from .image_ocr import ocr_array
    try:
        doc = fitz.open(path)
    except Exception:
        raise ValueError("This PDF could not be opened. It may be corrupted or password-protected.")
    if doc.needs_pass:
        raise ValueError("This PDF is password-protected, which is not supported.")
    n, segs = doc.page_count, []
    for i, page in enumerate(doc, 1):
        progress("extracting", f"Reading page {i}/{n}")
        text = _page_text(page)
        if len(text.strip()) < MIN_TEXT_CHARS:  # scanned page -> OCR at 200 DPI (FR-EXT-2)
            progress("ocr_asr", f"OCR page {i}/{n}")
            pix = page.get_pixmap(dpi=200)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            if pix.n == 4:
                arr = arr[:, :, :3]
            if pix.n == 1:
                arr = np.repeat(arr, 3, axis=2)
            text = "\n".join(t for t, _, _ in ocr_array(np.ascontiguousarray(arr[:, :, ::-1])))
        if text.strip():
            segs.append(RawSegment(text, page_no=i))
    return Extracted(segs, page_count=n, full_text="\n\n".join(s.text for s in segs))
