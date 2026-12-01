import sys, time, json, os, datetime
from openai import OpenAI
from app.index.store import search, emb


os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"] = "1"

K = 5
question = " ".join(sys.argv[1:])

def hr(title):
    print("\n" + "=" * 8, title, "=" * 8)

# 1. QUESTION -> tokens -> vector
hr("1. QUESTION")
print(question)
tokens = emb.tokenizer.tokenize(question)
print(f"embedding-model tokens ({len(tokens)}):", tokens)
t0 = time.time()
vec = emb.encode([question], normalize_embeddings=True)[0]
print(f"vector: dim={len(vec)}, norm={float((vec ** 2).sum() ** 0.5):.3f}, "
      f"first 8 values={[round(float(x), 3) for x in vec[:8]]}  ({time.time() - t0:.2f}s)")

# 2. RETRIEVAL
hr("2. RETRIEVAL")
t1 = time.time()
hits = search(question, k=K)
t_ret = time.time() - t1
print(f"{len(hits)} chunks in {t_ret:.2f}s (score = cosine similarity, higher is better)")
for i, h in enumerate(hits, 1):
    print(f"\n[{i}] score={h['score']}  {h['source']}  page={h['page']}  type={h['type']}")
    print("    " + h["text"][:300].replace("\n", " ") + "...")

# 3. PROMPT
context = "\n\n".join(
    f'[{i+1}] ({h["source"]}, page {h["page"]})\n{h["text"]}' for i, h in enumerate(hits))
system = ("Answer ONLY from the context below. Cite sources like [1]. "
          "If the answer is not in the context, say 'Not found in the documents.'")
user = f"Context:\n{context}\n\nQuestion: {question}"

hr("3. PROMPT SENT TO LLM")
print("SYSTEM:", system)
print("\nUSER:\n" + user)
print(f"\n(approx {len((system + user).split())} words)")

# 4. LLM
hr("4. LLM CALL")
client = OpenAI(base_url="http://localhost:8080/v1", api_key="not-needed")
t2 = time.time()
r = client.chat.completions.create(
    model="local", temperature=0.2,
    messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
)
dt = time.time() - t2
answer = r.choices[0].message.content
u = r.usage
print(f"prompt_tokens={u.prompt_tokens}  completion_tokens={u.completion_tokens}  "
      f"time={dt:.1f}s  (~{u.completion_tokens / dt:.1f} tok/s)")
print("finish_reason:", r.choices[0].finish_reason)

# 5. FINAL
hr("5. FINAL ANSWER")
print(answer)

# 6. LOG TO FILE
os.makedirs("logs", exist_ok=True)
with open("logs/trace.jsonl", "a", encoding="utf-8") as f:
    f.write(json.dumps({
        "time": datetime.datetime.now().isoformat(timespec="seconds"),
        "question": question,
        "retrieval_s": round(t_ret, 3),
        "hits": [{k: v for k, v in h.items() if k != "text"} | {"text": h["text"][:200]} for h in hits],
        "prompt_tokens": u.prompt_tokens,
        "completion_tokens": u.completion_tokens,
        "llm_s": round(dt, 2),
        "finish_reason": r.choices[0].finish_reason,
        "answer": answer,
    }, ensure_ascii=False) + "\n")