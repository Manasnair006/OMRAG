import pymupdf as fitz
from docx import Document

def extract_pdf(path):
    pages = []
    for i, page in enumerate(fitz.open(path), start=1):
        text = page.get_text().strip()
        if text:
            pages.append({"text": text, "page": i})
    return pages

def extract_docx(path):
    text = "\n".join(p.text for p in Document(path).paragraphs if p.text.strip())
    return [{"text": text, "page": None}] if text else []