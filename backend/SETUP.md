# OMRAG: full setup (backend + your React frontend + llama-server)

Layout (the backend serves `../frontend/dist` automatically):
```
omrag/
  backend/     <- this project
  frontend/    <- your React app
  llm/         <- llama-server binary + GGUF model
```

## A. On an ONLINE machine (one time)
1. `cd backend && ./scripts/setup_offline.sh prepare`   (Windows: `.\scripts\setup_offline.ps1 prepare`) -> fills `wheelhouse/`
2. Models into `backend/models_store/`:
   ```
   pip install huggingface_hub
   huggingface-cli download BAAI/bge-small-en-v1.5 --local-dir models_store/bge-small-en-v1.5
   huggingface-cli download Systran/faster-whisper-base --local-dir models_store/faster-whisper-base
   huggingface-cli download Qwen/Qwen2.5-3B-Instruct-GGUF qwen2.5-3b-instruct-q4_k_m.gguf --local-dir llm
   ```
   CLIP: put an open_clip ViT-B/32 weights file at `models_store/clip-vit-b-32.pt` (optional; only image search needs it).
3. llama.cpp: download the release zip for your OS from github.com/ggml-org/llama.cpp/releases, unzip into `llm/`.
4. Frontend: `cd frontend && npm ci && npm run build`  (see section C first).
5. Install ffmpeg (and optionally Tesseract, LibreOffice for .doc).
6. Copy the whole `omrag/` folder (plus `wheelhouse/`) to the target PC.

## B. On the target PC (offline)
1. `cd backend && ./scripts/setup_offline.sh install`  -> venv, offline install, checks models + ffmpeg.
2. Edit `backend/.env`: set `OMRAG_ADMIN_PASSWORD` (>= 8 chars), keep `LLM_BACKEND=llama_server`, `LLM_URL=http://127.0.0.1:8080`.
3. Terminal 1, the LLM (4 cores, CPU only):
   - Linux/macOS: `./llm/llama-server -m llm/qwen2.5-3b-instruct-q4_k_m.gguf --host 127.0.0.1 --port 8080 -c 4096 -t 4`
   - Windows: `.\llm\llama-server.exe -m llm\qwen2.5-3b-instruct-q4_k_m.gguf --host 127.0.0.1 --port 8080 -c 4096 -t 4`
   Check: `curl http://127.0.0.1:8080/health`
4. Terminal 2, the backend: `source .venv/bin/activate && python -m app.run`  (Windows: `.\.venv\Scripts\python.exe -m app.run`)
5. Open http://127.0.0.1:8000 and sign in as `admin`.
6. Demo data (optional): `python scripts/seed_demo.py`, then `python scripts/verify_offline.py`; finally unplug the network and repeat the demo.
7. Evaluation: `python scripts/build_eval_set.py --template`, edit `data/eval/eval_set.json`, then run it from the Evaluation page (or `POST /api/eval/run`).

Ollama instead of llama-server: `LLM_BACKEND=ollama`, `LLM_URL=http://127.0.0.1:11434`, `LLM_MODEL=qwen2.5:3b-instruct-q4_K_M`.

## C. Frontend wiring checklist
- **Same-origin build (recommended):** call the API with relative URLs (`/api/...`), no absolute base URL. Then `npm run build` and the backend serves it on port 8000.
- **Dev mode:** `npm run dev` on :5173 works (CORS allows it). Add a Vite proxy `server.proxy = {'/api': 'http://127.0.0.1:8000'}` or set your API base to `http://127.0.0.1:8000`.
- Send `Authorization: Bearer <token>`; after every response, if the header `X-Refreshed-Token` is present, replace the stored token (sliding 30-minute expiry). Treat HTTP 401 as session expired.
- Streaming: `POST /api/query/stream` needs `fetch` + `ReadableStream` (EventSource cannot POST). Events: `sources`, `token`, `done`, `error`. Use the `answer` from `done` as the final text (it has invalid citations removed).
- `<audio>`, `<img>`, PDF `<iframe>` cannot send headers: append `?token=<jwt>` to `/api/files/{id}/raw` and `/page/{n}`.
- Errors are always `{error:{code,message}}`; show `message`.
- Role values are `"analyst"` and `"admin"`. Upload returns `{results:[{file_name,status,doc_id}]}` with status `queued|duplicate|rejected`.
- The Evaluation page: `GET /api/eval/results` returns `cards`, `ablation`, `questions`, `metrics`, `status`, `progress`. I had to guess this shape, so adapt key names on whichever side is easier.

## D. Troubleshooting
- "LLM not reachable" in answers: llama-server not running or wrong `LLM_URL`; check `/api/status` -> `llm_reachable`.
- Files stuck as failed with a model error: path in `/api/status` -> `missing_models`.
- Slow first answer: the model loads on first use; later queries are faster. Keep `LLM_CTX` at 4096 on 8 GB RAM.
- Port already in use: `PORT=8001 python -m app.run`.
