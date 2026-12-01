import pymupdf as fitz, docx, pytesseract, chromadb
from openai import OpenAI
from sentence_transformers import SentenceTransformer

print("Tesseract:", pytesseract.get_tesseract_version())
emb = SentenceTransformer("BAAI/bge-small-en-v1.5")
print("Embedding dim:", len(emb.encode("hello")))
chromadb.Client().create_collection("smoke_test")
print("Chroma OK")

client = OpenAI(base_url="http://localhost:8080/v1", api_key="not-needed")
r = client.chat.completions.create(model="local", messages=[{"role": "user", "content": "Say OK"}])
print("LLM:", r.choices[0].message.content)