import hashlib
import chromadb
from sentence_transformers import SentenceTransformer

emb = SentenceTransformer("BAAI/bge-small-en-v1.5")
col = chromadb.PersistentClient(path="vectordb").get_or_create_collection(
    "docs", metadata={"hnsw:space": "cosine"})

def add_chunks(chunks):
    texts = [c["text"] for c in chunks]
    vecs = emb.encode(texts, normalize_embeddings=True).tolist()
    ids = [hashlib.md5(f'{c["source"]}{c["page"]}{c["text"]}'.encode()).hexdigest() for c in chunks]
    metas = [{"source": c["source"], "page": c["page"] or -1, "type": c["type"]} for c in chunks]
    col.upsert(ids=ids, documents=texts, embeddings=vecs, metadatas=metas)

def search(query, k=5):
    v = emb.encode([query], normalize_embeddings=True).tolist()
    r = col.query(query_embeddings=v, n_results=k)
    hits = []
    for t, m, d in zip(r["documents"][0], r["metadatas"][0], r["distances"][0]):
        hits.append({"text": t, "score": round(1 - d, 4), **m})  # cosine similarity
    return hits  