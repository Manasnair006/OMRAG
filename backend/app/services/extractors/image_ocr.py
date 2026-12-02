from __future__ import annotations
import logging
from typing import Optional
import numpy as np
from ..model_manager import mm
from .base import Extracted, Progress, RawSegment

log = logging.getLogger("omrag.ocr")
MIN_CONF = 0.4


def preprocess(bgr: np.ndarray) -> np.ndarray:
    """grayscale -> denoise -> deskew -> Otsu threshold (FR-EXT-4). Output keeps the input size."""
    import cv2
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY) if bgr.ndim == 3 else bgr
    g = cv2.fastNlMeansDenoising(g, None, 10, 7, 21)
    inv = cv2.bitwise_not(g)
    thr = cv2.threshold(inv, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    pts = np.column_stack(np.where(thr > 0))
    if len(pts) > 200:
        angle = cv2.minAreaRect(pts[:, ::-1].astype(np.float32))[-1]
        angle = -(90 + angle) if angle < -45 else -angle if angle > 45 else -angle
        angle = angle - 90 if angle > 45 else angle
        if 0.3 < abs(angle) < 15:
            h, w = g.shape
            M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
            g = cv2.warpAffine(g, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return cv2.threshold(g, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]


def _rapid():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR()


def ocr_array(bgr: np.ndarray) -> list[tuple[str, list[float], float]]:
    """Returns [(text, bbox_norm[x0,y0,x1,y1], conf)] using RapidOCR, falling back to Tesseract."""
    img = preprocess(bgr)
    h, w = img.shape[:2]
    try:
        with mm.use("ocr", _rapid) as eng:
            res, _ = eng(img)
        out = []
        for box, text, conf in (res or []):
            xs, ys = [p[0] for p in box], [p[1] for p in box]
            if float(conf) >= MIN_CONF and text.strip():
                out.append((text.strip(), [min(xs) / w, min(ys) / h, max(xs) / w, max(ys) / h], float(conf)))
        return out
    except Exception as e:  # fallback engine
        log.warning("RapidOCR failed (%s); trying Tesseract", e)
        import pytesseract
        d = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
        lines: dict[tuple, list] = {}
        for i, t in enumerate(d["text"]):
            if t.strip() and float(d["conf"][i]) >= 40:
                lines.setdefault((d["block_num"][i], d["par_num"][i], d["line_num"][i]), []).append(i)
        out = []
        for idx in lines.values():
            x0 = min(d["left"][i] for i in idx); y0 = min(d["top"][i] for i in idx)
            x1 = max(d["left"][i] + d["width"][i] for i in idx); y1 = max(d["top"][i] + d["height"][i] for i in idx)
            out.append((" ".join(d["text"][i] for i in idx), [x0 / w, y0 / h, x1 / w, y1 / h], 0.5))
        return out


def extract(path: str, progress: Progress) -> Extracted:
    import cv2
    progress("ocr_asr", "OCR image")
    bgr = cv2.imread(path)
    if bgr is None:
        raise ValueError("The image could not be opened. It may be corrupted.")
    boxes = ocr_array(bgr)
    segs = [RawSegment(t, 1, bbox=b) for t, b, _ in boxes]
    return Extracted(segs, page_count=1, full_text="\n".join(s.text for s in segs))
