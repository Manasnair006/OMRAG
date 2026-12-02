# OMRAG backend (Phases 1-3: auth, ingestion, hybrid retrieval, cited streaming answers)

## Prerequisites
Python 3.10+, `ffmpeg` (audio), optional Tesseract (OCR fallback) and LibreOffice (`.doc`), and a local LLM server:
llama.cpp `llama-server` (default, `LLM_URL=http://127.0.0.1:8080`) or Ollama (`LLM_BACKEND=ollama`, `LLM_URL=http://127.0.0.1:11434`).

## Download models ONCE while online (into MODELS_DIR, default ./models_store)
```
huggingface-cli download BAAI/bge-small-en-v1.5 --local-dir models_store/bge-small-en-v1.5
huggingface-cli download Systran/faster-whisper-base --local-dir models_store/faster-whisper-base
# CLIP ViT-B/32 weights file -> models_store/clip-vit-b-32.pt   (open_clip "laion2b_s34b_b79k" or "openai" checkpoint)
# optional reranker: cross-encoder/ms-marco-MiniLM-L-6-v2 -> models_store/ms-marco-MiniLM-L-6-v2
ollama pull qwen2.5:3b-instruct-q4_K_M      # or run llama-server with a Qwen2.5-3B-Instruct Q4 GGUF
```
Startup logs a warning for every missing model path. RapidOCR ships its ONNX models inside its wheel.

## Run
```
pip install -r requirements.txt && cp .env.example .env
python -m app.run            # or: uvicorn app.main:app --host 127.0.0.1 --port 8000
```
First run prints a one-time admin password unless `OMRAG_ADMIN_PASSWORD` is set. If `../frontend/dist` exists it is served at `/`.
LAN: set `LAN_ACCESS=true` in Settings, then start with `python -m app.run` (binds 0.0.0.0). Default is 127.0.0.1.

## curl quick tour
```
T=$(curl -s localhost:8000/api/auth/login -H 'content-type: application/json' -d '{"username":"admin","password":"..."}' | python -c 'import sys,json;print(json.load(sys.stdin)["token"])')
H="Authorization: Bearer $T"
curl -H "$H" -F files=@report.pdf -F files=@call.mp3 localhost:8000/api/files      # -> {"results":[{file_name,status,doc_id}]}
curl -H "$H" localhost:8000/api/tasks
curl -H "$H" localhost:8000/api/files
curl -H "$H" -H 'content-type: application/json' -d '{"question":"Who signed the contract?","k":5,"filters":{"file_types":["pdf"]}}' localhost:8000/api/query
curl -N -H "$H" -H 'content-type: application/json' -d '{"question":"Who signed?"}' localhost:8000/api/query/stream
curl -H "$H" localhost:8000/api/sources/<chunk_id>
curl -H "$H" -H 'Range: bytes=0-99' localhost:8000/api/files/<id>/raw -o /dev/null -w '%{http_code}\n'
curl -H "$H" localhost:8000/api/files/<id>/page/1 -o p1.png
curl -H "$H" -d '{"query":"a red car","k":5}' -H 'content-type: application/json' localhost:8000/api/images/search
curl -H "$H" localhost:8000/api/status ; curl localhost:8000/api/health
curl -H "$H" -X PUT localhost:8000/api/settings -H 'content-type: application/json' -d '{"USE_RERANKER":true}'
curl -H "$H" 'localhost:8000/api/logs?format=csv'
```
Notes: roles are `"analyst"` / `"admin"`; filters = `{file_types, doc_ids, date_from, date_to}`; extra fields beyond the contract
(`uncited`, `session_id`, `query_id`) are additive. A refreshed JWT is returned in the `X-Refreshed-Token` header on every authenticated call (sliding expiry);
media tags may pass `?token=`.

## Score definition (0..1)
`score = 0.7 * cosine(query, chunk) + 0.3 * RRF / (2/(60+1))` where cosine is clipped to [0,1] (0 if the chunk is not in the dense list)
and RRF = sum of 1/(60+rank) over the dense and BM25 lists. Chunks below `RELEVANCE_THRESHOLD` (default 0.35) are dropped; none left => `insufficient_evidence`.

## Config reference
DATA_DIR, MODELS_DIR, MAX_UPLOAD_MB=200, ALLOWED_EXT, CHUNK_TOKENS=400, CHUNK_OVERLAP_PCT=12, DEFAULT_K=5, RELEVANCE_THRESHOLD=0.35,
USE_RERANKER=false, LLM_BACKEND, LLM_URL, LLM_MODEL, LLM_CTX=4096, EMBED_MODEL, ASR_MODEL_SIZE, CLIP_MODEL, LAN_ACCESS=false,
AUTH_ENABLED=true, IDLE_UNLOAD_SECONDS=300, SESSION_MINUTES=30. Admin-editable ones live in `PUT /api/settings`.

## Offline guarantee
HF/Transformers offline env vars are set at import; `security.install_offline_guard()` blocks non-loopback `connect()` and DNS lookups and records violations
(`/api/status` -> `offline_ok`). Test with the network disabled and `pytest`.

## Also included (phase 4)
- `POST /api/files/{id}/summarize` (map-reduce over chunks), `POST /api/library/export|restore` (restore is validated, staged, and applied at next start; old data is kept in `data/backups/pre-restore-*`).
- `POST /api/eval/run {path?, with_answers?}`, `GET /api/eval/results` (cards, ablation, per-question table), `POST /api/eval/label {question, faithful, citation_correct}`. Eval file format: see `scripts/build_eval_set.py`.
- `scripts/seed_demo.py`, `scripts/verify_offline.py`, `scripts/setup_offline.sh|ps1`.

## Deliberately not built (Could-have)
- FR-SEC-4 at-rest encryption: Fernet over originals + index with a passphrase-derived key. Trade-offs: every read (viewer, OCR, Range seeking) must decrypt, key loss means data loss, and the vector index would need whole-folder encryption. Use OS disk encryption (BitLocker/LUKS) meanwhile.
- FR-EXT-7 embedded-image extraction from PDF/DOCX.

## Traceability (built so far)
| Req | Where |
|---|---|
| FR-ING-1..7 | api/files.py `_ingest_one`, ingestion/validators.py, worker.py, db/repositories.py (`fail_job` retries) |
| FR-EXT-1..6 | extractors/pdf.py, docx.py, image_ocr.py, audio_asr.py |
| FR-CHK-1..4 | services/chunking.py, config.py |
| FR-IDX-1,3..8 | embedding.py, vector_store.py, db/schema.sql (FTS5 triggers), pipeline.py, api/files.py (delete/reindex) |
| FR-IDX-2, FR-RET-6 | clip.py, api/images.py |
| FR-RET-1..5,7 | services/retrieval.py |
| FR-GEN-1..5 | services/generation.py, api/query.py |
| FR-UI-6 | api/query.py `/history` |
| FR-SEC-1..3 | security.py (guard), deps.py, api/auth.py, services/audit.py |
| NFR-P5 | services/model_manager.py |
| NFR 5.4 | worker.py, `reset_stuck_jobs`, tx() atomic writes |
| FR-GEN-7 | services/summarize.py |
| FR-SEC-5, NFR 5.4 backup | services/backup.py, api/library.py |
| UC-10, sec 8.2 | services/evaluation.py, api/eval.py, scripts/build_eval_set.py |
| NFR-Q1..Q5, P1, P5 measurement | services/evaluation.py (cards) |
| FR-SEC-1 verification | scripts/verify_offline.py |
| Install without internet (5.6) | scripts/setup_offline.sh / .ps1 |
