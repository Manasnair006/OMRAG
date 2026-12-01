import os
from app.ingest.loaders import extract_pdf, extract_docx
from app.index.chunker import chunk_text
from app.index.store import add_chunks

LOADERS = {".pdf": extract_pdf, ".docx": extract_docx}

for root, _, files in os.walk("data"):
    for f in files:
        ext = os.path.splitext(f)[1].lower()
        if ext not in LOADERS:
            continue
        path = os.path.join(root, f)
        chunks = []
        for seg in LOADERS[ext](path):
            for piece in chunk_text(seg["text"]):
                chunks.append({"text": piece, "source": f, "page": seg["page"], "type": ext[1:]})
        if chunks:
            add_chunks(chunks)
            print(f"Indexed {f}: {len(chunks)} chunks")