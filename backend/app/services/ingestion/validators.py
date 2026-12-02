import re, shutil
from dataclasses import dataclass
from pathlib import Path
from ...config import settings

EXT_MODALITY = {".pdf": "pdf", ".doc": "docx", ".docx": "docx", ".jpg": "image", ".jpeg": "image",
                ".png": "image", ".wav": "audio", ".mp3": "audio", ".m4a": "audio"}


@dataclass
class Rejected(Exception):
    code: str
    message: str


def sanitize_name(name: str) -> str:
    name = Path((name or "file").replace("\\", "/")).name
    name = re.sub(r"[^\w.\- ()]", "_", name).strip(" .") or "file"
    return name[:150]


def _magic_ok(ext: str, h: bytes) -> bool:
    if ext == ".pdf": return h[:5] == b"%PDF-"
    if ext == ".docx": return h[:4] == b"PK\x03\x04"
    if ext == ".doc": return h[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    if ext in (".jpg", ".jpeg"): return h[:3] == b"\xff\xd8\xff"
    if ext == ".png": return h[:8] == b"\x89PNG\r\n\x1a\n"
    if ext == ".wav": return h[:4] == b"RIFF" and h[8:12] == b"WAVE"
    if ext == ".mp3": return h[:3] == b"ID3" or (len(h) > 1 and h[0] == 0xFF and (h[1] & 0xE0) == 0xE0)
    if ext == ".m4a": return h[4:8] == b"ftyp"
    return False


def validate_head(filename: str, head: bytes) -> tuple[str, str]:
    """Extension AND magic bytes must agree. Returns (ext, modality)."""
    ext = Path(filename).suffix.lower()
    if ext not in settings.ALLOWED_EXT or ext not in EXT_MODALITY:
        raise Rejected("unsupported_type", f"'{filename}' is not a supported file type. Use PDF, DOC/DOCX, JPG/PNG, or WAV/MP3/M4A.")
    if not _magic_ok(ext, head):
        raise Rejected("corrupted_file", f"'{filename}' does not look like a valid {ext[1:].upper()} file. It may be corrupted or renamed.")
    if ext == ".doc" and not shutil.which("soffice"):
        raise Rejected("doc_unsupported", "Legacy .doc files need LibreOffice, which is not installed. Please save the file as .docx and upload again.")
    return ext, EXT_MODALITY[ext]


def max_bytes() -> int:
    return settings.MAX_UPLOAD_MB * 1024 * 1024
