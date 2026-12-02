from __future__ import annotations
import os, shutil, subprocess, tempfile
from ...config import settings
from ..model_manager import mm, device
from .base import Extracted, Progress, RawSegment


def to_wav16k(src: str) -> str:
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg is not installed, so audio cannot be converted. Install ffmpeg and retry.")
    fd, out = tempfile.mkstemp(suffix=".wav", dir=settings.DATA_DIR / "tmp")
    os.close(fd)
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ar", "16000", "-ac", "1", "-f", "wav", out],
                       capture_output=True, text=True)
    if r.returncode != 0:
        os.unlink(out)
        raise ValueError("This audio file could not be read. It may be corrupted.")
    return out


def _load():
    from faster_whisper import WhisperModel
    return WhisperModel(str(settings.asr_path), device=device(), compute_type="int8", local_files_only=True)


def extract(path: str, progress: Progress) -> Extracted:
    progress("extracting", "Converting audio")
    wav = to_wav16k(path)
    try:
        with mm.use("asr", _load) as model:
            segs_iter, info = model.transcribe(wav, vad_filter=True, beam_size=1)
            segs, tsegs = [], []
            for s in segs_iter:
                text = s.text.strip()
                if text:
                    segs.append(RawSegment(text, start_time=round(s.start, 2), end_time=round(s.end, 2)))
                    tsegs.append({"start": round(s.start, 2), "end": round(s.end, 2), "text": text})
                progress("ocr_asr", f"Transcribing {int(s.end)}s/{int(info.duration)}s")
        return Extracted(segs, duration_s=float(info.duration), language=info.language,
                         full_text=" ".join(s.text for s in segs), transcript_segments=tsegs)
    finally:
        try: os.unlink(wav)
        except OSError: pass
