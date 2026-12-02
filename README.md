# OMRAG — Offline Multimodal Retrieval-Augmented Generation

**OMRAG** is a fully offline, air-gapped multimodal RAG system for ingesting, indexing, searching, and querying local evidence collections—including **PDFs**, **Word documents** (`.doc`, `.docx`), **images/scans** (`.png`, `.jpg`, `.jpeg`), and **audio recordings** (`.wav`, `.mp3`, `.m4a`)—with verifiable inline citations, visual/audio evidence inspection, and zero outbound network calls.

---

## Table of Contents

1. [Key Features](#key-features)
2. [Repository Structure](#repository-structure)
3. [Architecture & Tech Stack](#architecture--tech-stack)
4. [Prerequisites](#prerequisites)
5. [Setup Guide (Online Prep -> Offline Run)](#setup-guide-online-prep---offline-run)
6. [Configuration Reference](#configuration-reference)
7. [Web UI Overview](#web-ui-overview)
8. [API Reference](#api-reference)
9. [Retrieval, Scoring & Grounded Generation](#retrieval-scoring--grounded-generation)
10. [Evaluation, Seeding & Verification Scripts](#evaluation-seeding--verification-scripts)
11. [Running Tests](#running-tests)
12. [Root CLI Prototype](#root-cli-prototype)
13. [Troubleshooting](#troubleshooting)

---

## Key Features

- **Strict Offline Guarantee**:
  - Forces `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `ANONYMIZED_TELEMETRY=False`, and `HF_HUB_DISABLE_TELEMETRY=1` on startup.
  - Installs a runtime socket/DNS offline guard (`backend/app/security.py`) that blocks outbound TCP connections and DNS lookups to non-loopback addresses (with private LAN support only when `LAN_ACCESS=true`) and records any violations on `/api/status`.
- **Multimodal Ingestion Pipeline**:
  - **PDF**: Extracts text, heading structure, and markdown tables via PyMuPDF (`fitz`); automatically falls back to 200 DPI page rasterization + OCR on scanned pages (`< 30` extracted characters).
  - **DOCX / DOC**: Extracts paragraphs and tables via `python-docx`; converts legacy `.doc` files via headless LibreOffice (`soffice`).
  - **Images**: Preprocesses with OpenCV (grayscale, denoising, deskewing, Otsu thresholding) and runs **RapidOCR** (`rapidocr-onnxruntime`), with **Tesseract** (`pytesseract`) as a fallback; also computes **CLIP ViT-B/32** image embeddings when weights are present.
  - **Audio**: Converts audio to 16 kHz mono WAV with `ffmpeg` and transcribes with timestamped segments via **faster-whisper**.
  - **Deduplication & Background Queue**: SHA-256 content hashing skips duplicate uploads; background ingestion worker tracks per-job stages (`queued`, `extracting`, `ocr_asr`, `embedding`, `indexed`) and retries failures.
- **Hybrid Search & Grounded Answers**:
  - Combines dense vector similarity (**Qdrant** local storage with `BAAI/bge-small-en-v1.5`) and BM25-style keyword search (**SQLite FTS5** with Porter stemming), merged via Reciprocal Rank Fusion (RRF) and optionally reranked with a local Cross-Encoder (`ms-marco-MiniLM-L-6-v2`).
  - Streams cited answers over SSE from a local **llama.cpp** (`llama-server`) or **Ollama** instance, strips invalid citations, and refuses to guess (`INSUFFICIENT_EVIDENCE`) when retrieved chunks fall below `RELEVANCE_THRESHOLD`.
  - Supports **text-to-image semantic search** via CLIP (`/api/images/search`) and **single-document map-reduce summarization** (`/api/files/{doc_id}/summarize`).
- **Security, RBAC & Operations**:
  - **Argon2** password hashing, **HS256 JWT** sessions with sliding expiry (`X-Refreshed-Token` header), and login rate limiting (5 failures -> 60 s lockout).
  - Role-based access (`admin`, `analyst`, plus `is_evaluator` permission flag) and an **append-only SQLite audit log** protected by database triggers.
  - **Model Manager** (`backend/app/services/model_manager.py`) keeps the embedder resident while loading heavy models (`ocr`, `asr`, `clip`, `reranker`) exclusively one at a time and unloading idle models automatically to stay within RAM budgets.
  - **Library Export & Staged Restore** (`POST /api/library/export`, `POST /api/library/restore`) for portable ZIP backups.
- **Built-in Evaluation Harness**:
  - Measures **Recall@5**, **Recall@10**, **MRR**, **dense vs. BM25 vs. hybrid** ablation, **ASR WER** (`jiwer`), **OCR accuracy** (`rapidfuzz`), retrieval latency, peak RAM, and manual faithfulness/citation-correctness labels.

---

## Repository Structure

```text
omrag/
├── .gitignore                  # Ignores venvs, node_modules, models, llm/, runtime data & logs
├── README.md                   # This documentation
│
├── backend/                    # Production FastAPI backend
│   ├── app/
│   │   ├── api/                # REST & SSE routers (auth, files, query, sources, images, eval, etc.)
│   │   ├── db/                 # SQLite schema (FTS5, append-only audit triggers), migrations, repos
│   │   ├── models/             # Pydantic request/response schemas
│   │   ├── services/
│   │   │   ├── extractors/     # pdf.py, docx.py, image_ocr.py, audio_asr.py
│   │   │   ├── ingestion/      # validators.py, pipeline.py, worker.py
│   │   │   ├── audit.py        # Audit logging helpers
│   │   │   ├── backup.py       # ZIP export & staged restore
│   │   │   ├── chunking.py     # Token-aware chunking with overlap
│   │   │   ├── clip.py         # OpenCLIP ViT-B/32 text/image embeddings
│   │   │   ├── embedding.py    # SentenceTransformer embedding service
│   │   │   ├── evaluation.py   # Benchmark runner & ablation metrics
│   │   │   ├── generation.py   # llama-server / Ollama clients, SSE streaming & citation parsing
│   │   │   ├── keyword_index.py# SQLite FTS5 query sanitizer & search
│   │   │   ├── model_manager.py# Exclusive heavy-model locking & idle unloading
│   │   │   ├── retrieval.py    # Hybrid dense + FTS5 + RRF + optional CrossEncoder reranking
│   │   │   ├── summarize.py    # Map-reduce document summarization
│   │   │   └── vector_store.py # Local Qdrant client wrapper (chunks & images collections)
│   │   ├── config.py           # Pydantic settings (.env + SQLite admin overrides)
│   │   ├── deps.py             # Auth, RBAC, and token refresh dependencies
│   │   ├── errors.py           # Standardized {error: {code, message}} formatting
│   │   ├── logging_setup.py    # Rotating/structured application logging
│   │   ├── main.py             # FastAPI app factory, lifespan, offline guard & static UI mount
│   │   ├── run.py              # Uvicorn entrypoint (127.0.0.1 or 0.0.0.0 when LAN_ACCESS=true)
│   │   └── security.py         # Argon2, JWT, LoginLimiter, runtime offline socket/DNS guard
│   ├── scripts/
│   │   ├── build_eval_set.py   # Generate/validate data/eval/eval_set.json from template or CSV
│   │   ├── seed_demo.py        # Create sample PDF/DOCX/image/audio corpus & demo eval set
│   │   ├── setup_offline.ps1   # Windows wheelhouse download & offline venv installer
│   │   ├── setup_offline.sh    # Linux/macOS wheelhouse download & offline venv installer
│   │   └── verify_offline.py   # Smoke test verifying offline env vars, guard & API
│   ├── tests/                  # Pytest unit, API, and Phase 4 (eval/backup) tests
│   ├── .env.example            # Template environment configuration
│   ├── requirements.txt        # Pinned backend Python dependencies
│   ├── README.md               # Backend-specific quick notes & traceability table
│   └── SETUP.md                # Concise offline deployment checklist
│
├── frontend/                   # React + TypeScript + Vite + Tailwind CSS UI
│   ├── src/
│   │   ├── api/                # API client, SSE streaming helper, TypeScript types & mock fallback
│   │   ├── components/         # Shell (Sidebar/TopBar), ChatPanel, Evidence viewer, LoginScreen, UI
│   │   ├── pages/              # Dashboard, Upload, Library, Sources, Evaluation, Settings, Logs
│   │   ├── store/              # Zustand stores (authStore, chatStore, uiStore)
│   │   ├── styles/             # Tailwind & CSS design tokens
│   │   └── utils/              # Citation parsing helpers
│   ├── package.json
│   └── vite.config.ts          # Proxies /api -> http://127.0.0.1:8000 in dev mode
│
├── llm/                        # (Not committed) Local llama.cpp binaries & GGUF model weights
├── backend/models_store/       # (Not committed) Local Hugging Face / CLIP model directories
├── backend/data/               # (Not committed) SQLite DB, Qdrant index, originals, logs, backups
│
└── [Root CLI Prototype]        # Early minimal ChromaDB + CLI prototype
    ├── app/                    # Simple PyMuPDF/DOCX loaders, word chunker & ChromaDB store
    ├── ask.py                  # Single-question CLI RAG script with trace logging
    ├── download_models.py      # Caches bge-small-en-v1.5 and faster-whisper base
    ├── ingest_cli.py           # Indexes PDFs/DOCX from ./data into ./vectordb
    ├── smoke_test.py           # Quick check for Tesseract, embeddings, Chroma, and local LLM
    └── requirements.txt        # Minimal prototype dependencies
```

---

## Architecture & Tech Stack

| Layer | Technology |
|---|---|
| **Backend API** | Python 3.10+, FastAPI, Uvicorn, Pydantic v2, HTTPX |
| **Frontend UI** | React 18, TypeScript, Vite, Tailwind CSS, Zustand, Lucide icons |
| **Relational & Keyword DB** | SQLite (with FTS5 Porter tokenizer & append-only audit triggers) |
| **Vector Store** | Qdrant (`qdrant-client` local disk persistence at `backend/data/qdrant`) |
| **Embeddings** | `BAAI/bge-small-en-v1.5` (`sentence-transformers`) |
| **Image Search (Optional)** | OpenCLIP ViT-B/32 (`open_clip_torch`) |
| **Reranker (Optional)** | `cross-encoder/ms-marco-MiniLM-L-6-v2` |
| **OCR** | OpenCV preprocessing + `rapidocr-onnxruntime` (Tesseract fallback) |
| **Audio Transcription (ASR)** | `ffmpeg` + `faster-whisper` (`base`, `int8`) |
| **Local LLM** | `llama.cpp` (`llama-server` OpenAI-compatible SSE) or **Ollama** (e.g., `Qwen2.5-3B-Instruct` Q4_K_M) |

---

## Prerequisites

- **Python 3.10+**
- **Node.js 18+ & npm** (for building or developing `frontend/`)
- **`ffmpeg`** on `PATH` (required for audio ingestion/conversion)
- **Optional**:
  - **Tesseract OCR** (fallback if RapidOCR fails on an image)
  - **LibreOffice (`soffice`)** on `PATH` (required only if uploading legacy `.doc` files)

---

## Setup Guide (Online Prep -> Offline Run)

### 1. Download Dependencies & Models (Online Machine)

#### A. Python Wheelhouse (for air-gapped installs)
On Windows (PowerShell):
```powershell
cd backend
.\scripts\setup_offline.ps1 prepare
```
On Linux/macOS:
```bash
cd backend
./scripts/setup_offline.sh prepare
```
*(Alternatively, if installing directly on an online machine: `pip install -r backend/requirements.txt`.)*

#### B. Local Models (`backend/models_store/` and `llm/`)
```bash
pip install huggingface_hub

# Required: Text embedding & Audio ASR models
huggingface-cli download BAAI/bge-small-en-v1.5 --local-dir backend/models_store/bge-small-en-v1.5
huggingface-cli download Systran/faster-whisper-base --local-dir backend/models_store/faster-whisper-base

# Local LLM GGUF (for llama-server)
huggingface-cli download Qwen/Qwen2.5-3B-Instruct-GGUF qwen2.5-3b-instruct-q4_k_m.gguf --local-dir llm

# Optional: Reranker model (used when USE_RERANKER=true)
huggingface-cli download cross-encoder/ms-marco-MiniLM-L-6-v2 --local-dir backend/models_store/ms-marco-MiniLM-L-6-v2
```
- **CLIP (optional, for image search)**: Place an `open_clip` ViT-B/32 weights file at `backend/models_store/clip-vit-b-32.pt`.
- **RapidOCR**: ONNX OCR models are bundled inside the `rapidocr-onnxruntime` Python package.
- **llama.cpp**: Download the release archive for your OS from [ggml-org/llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases) and extract its binaries into `llm/`.

#### C. Build Frontend
```bash
cd frontend
npm ci
npm run build
```
When `frontend/dist/` exists, the FastAPI backend automatically serves the compiled SPA at `/`.

---

### 2. Install & Configure (Target / Offline Machine)

1. Install backend packages from the wheelhouse and verify models + `ffmpeg`:
   ```powershell
   # Windows
   cd backend
   .\scripts\setup_offline.ps1 install
   ```
   ```bash
   # Linux / macOS
   cd backend
   ./scripts/setup_offline.sh install
   ```
2. Configure `backend/.env` (created automatically from `backend/.env.example`):
   - Set a strong `OMRAG_ADMIN_PASSWORD` (minimum 8 characters), or leave it blank to have OMRAG print a **one-time generated password** on first startup.

---

### 3. Run the Application

#### Terminal 1 — Start the Local LLM Server
Using `llama-server` (CPU example with 4 threads, 4096 context):
```powershell
# Windows (from project root)
.\llm\llama-server.exe -m llm\qwen2.5-3b-instruct-q4_k_m.gguf --host 127.0.0.1 --port 8080 -c 4096 -t 4
```
```bash
# Linux / macOS (from project root)
./llm/llama-server -m llm/qwen2.5-3b-instruct-q4_k_m.gguf --host 127.0.0.1 --port 8080 -c 4096 -t 4
```
*(Using **Ollama** instead? Set `LLM_BACKEND=ollama`, `LLM_URL=http://127.0.0.1:11434`, and `LLM_MODEL=qwen2.5:3b-instruct-q4_K_M` in `backend/.env`, then run `ollama serve`.)*

#### Terminal 2 — Start the Backend
```powershell
# Windows (from backend/)
.\.venv\Scripts\python.exe -m app.run
```
```bash
# Linux / macOS (from backend/)
source .venv/bin/activate
python -m app.run
```
Open **http://127.0.0.1:8000** in your browser and sign in as `admin`.

#### Optional: Frontend Dev Server (Hot Reload)
If developing the UI, run Vite separately while the backend is running on `:8000`:
```bash
cd frontend
npm run dev
```
Vite runs on **http://localhost:5173** and proxies `/api` requests to `http://127.0.0.1:8000`.

#### Optional: LAN Access
By default, `app.run` binds to `127.0.0.1`. To expose OMRAG on your local network, enable `LAN_ACCESS=true` in `backend/.env` (or in Admin **Settings**, or start with `OMRAG_LAN=1`) and restart `python -m app.run` (binds `0.0.0.0`).

---

## Configuration Reference

Defined in `backend/app/config.py` and loaded from `backend/.env`. Admin-editable settings are persisted in SQLite (`settings` table) and override `.env` at startup.

| Variable | Default | Admin Editable | Description |
|---|---:|:---:|---|
| `DATA_DIR` | `./data` | No | Directory for SQLite DB, Qdrant, originals, logs, temp files, backups |
| `MODELS_DIR` | `./models_store` | No | Directory containing local embedding, ASR, CLIP, and reranker models |
| `MAX_UPLOAD_MB` | `200` | Yes | Maximum upload size per file (MB) |
| `ALLOWED_EXT` | `.pdf,.doc,.docx,.jpg,.jpeg,.png,.wav,.mp3,.m4a` | No | Accepted file extensions (also validated by magic bytes) |
| `CHUNK_TOKENS` | `400` | Yes | Target tokens per chunk |
| `CHUNK_OVERLAP_PCT` | `12` | Yes | Overlap percentage between consecutive chunks |
| `DEFAULT_K` | `5` | Yes | Default number of retrieved chunks |
| `RELEVANCE_THRESHOLD` | `0.35` | Yes | Minimum fused score `[0, 1]` required to keep a retrieved chunk |
| `USE_RERANKER` | `false` | Yes | Enable Cross-Encoder reranking (`ms-marco-MiniLM-L-6-v2`) |
| `RERANK_MODEL` | `ms-marco-MiniLM-L-6-v2` | No | Reranker folder name inside `MODELS_DIR` |
| `LLM_BACKEND` | `llama_server` | Yes | `"llama_server"` or `"ollama"` |
| `LLM_URL` | `http://127.0.0.1:8080` | Yes | Base URL of the local LLM server |
| `LLM_MODEL` | `qwen2.5-3b-instruct-q4` | Yes | Model identifier sent to the LLM backend |
| `LLM_CTX` | `4096` | Yes | LLM context window size |
| `EMBED_MODEL` | `bge-small-en-v1.5` | Yes | Embedding model folder name inside `MODELS_DIR` |
| `ASR_MODEL_SIZE` | `base` | Yes | Faster-Whisper model suffix (`faster-whisper-<size>`) |
| `CLIP_MODEL` | `clip-vit-b-32.pt` | No | CLIP weights filename inside `MODELS_DIR` |
| `LAN_ACCESS` | `false` | Yes | Allow binding `0.0.0.0` and private IP connections in offline guard |
| `AUTH_ENABLED` | `true` | No | Enforce JWT authentication on API endpoints |
| `IDLE_UNLOAD_SECONDS` | `300` | Yes | Seconds of inactivity before heavy models are unloaded from RAM |
| `SESSION_MINUTES` | `30` | Yes | Sliding JWT session lifetime (minutes) |
| `OMRAG_ADMIN_USER` | `admin` | No | Initial admin username seeded on first run |
| `OMRAG_ADMIN_PASSWORD` | `""` | No | Initial admin password (min 8 chars; auto-generated once if empty) |

---

## Web UI Overview

The React frontend (`frontend/src/App.tsx` & `components/Shell.tsx`) includes 8 workspace pages with dark/light/system theme support and live system status (LLM reachability, process RAM, loaded models, queue depth, offline status):

| Page | Access | Purpose |
|---|---|---|
| **Dashboard** | All users | Corpus summary, system health, quick navigation |
| **Chat** | All users | Multi-session RAG chat with SSE streaming, filters, inline `[n]` citations, and evidence side panel |
| **Upload** | All users | Drag-and-drop multimodal file upload with live ingestion queue & stage tracking |
| **Library** | All users | Browse indexed/failed documents, view raw PDF/image/audio, transcripts, extracted text, summarize, reindex, retry, delete, and ZIP export/restore |
| **Sources** | All users | Inspect indexed chunks and run CLIP text-to-image search |
| **Evaluation** | Admin or `is_evaluator` | Run retrieval/generation benchmarks, view Recall@5/MRR/ablation tables, and label faithfulness & citation correctness |
| **Settings** | Admin only | Edit runtime RAG/LLM/threshold settings and manage user accounts & roles |
| **Logs** | Admin only | View and export append-only audit logs |

---

## API Reference

All routes are mounted under `/api`. Authenticated calls accept `Authorization: Bearer <jwt>` (or `?token=<jwt>` for `<audio>`, `<img>`, and `<iframe>` media requests) and return a sliding refreshed token in `X-Refreshed-Token`. Errors follow `{ "error": { "code": "...", "message": "..." } }`.

- **Health & Status**:
  - `GET /api/health` — Public health check (`{"status": "ok"}`)
  - `GET /api/status` — LLM reachability, offline guard status, missing models, loaded models, RAM, queue depth
- **Authentication & Users**:
  - `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`
  - `GET /api/users`, `POST /api/users`, `PATCH /api/users/{uid}`, `DELETE /api/users/{uid}` *(admin)*
- **Files & Ingestion**:
  - `POST /api/files` — Multipart upload (`queued` | `duplicate` | `rejected`)
  - `GET /api/files`, `GET /api/files/{doc_id}`, `DELETE /api/files/{doc_id}`
  - `GET /api/files/{doc_id}/raw` *(supports HTTP `Range` requests)*, `GET /api/files/{doc_id}/page/{n}` *(PNG render)*
  - `GET /api/files/{doc_id}/transcript`, `GET /api/files/{doc_id}/text`
  - `POST /api/files/{doc_id}/reindex`, `POST /api/files/{doc_id}/retry`, `POST /api/library/reindex-all`
  - `POST /api/files/{doc_id}/summarize` — Map-reduce summary of a document
  - `GET /api/tasks` — Ingestion job queue status
- **Retrieval, Chat & Image Search**:
  - `POST /api/query` — Non-streaming RAG query (supports `k`, `filters`: `{file_types, doc_ids, date_from, date_to}`)
  - `POST /api/query/stream` — SSE stream emitting `sources`, `token`, `done`, and `error` events
  - `GET /api/history`, `DELETE /api/history/{qid}`
  - `GET /api/sources/{chunk_id}`
  - `POST /api/images/search` — Semantic image search via CLIP
- **Backup, Settings, Logs & Evaluation**:
  - `POST /api/library/export`, `POST /api/library/restore`
  - `GET /api/settings`, `PUT /api/settings` *(admin)*
  - `GET /api/logs` *(supports `format=csv`)* *(admin)*
  - `POST /api/eval/run`, `GET /api/eval/results`, `POST /api/eval/label`

---

## Retrieval, Scoring & Grounded Generation

In `backend/app/services/retrieval.py`:
1. Optional metadata filters (`file_types`, `doc_ids`, `date_from`, `date_to`) narrow candidate `doc_id`s in SQLite.
2. **Dense search** embeds the query with `bge-small-en-v1.5` and queries Qdrant (`chunks` collection).
3. **Keyword search** queries SQLite FTS5 (`chunks_fts`) with sanitized terms.
4. Both ranked lists are combined with **Reciprocal Rank Fusion** ($k_{\text{RRF}} = 60$), optionally reranked by the Cross-Encoder, and scored on `[0, 1]`:
   $$\text{score} = 0.7 \times \text{cosine}(\text{query}, \text{chunk}) + 0.3 \times \frac{\text{RRF}}{\text{RRF}_{\max}}$$
   where $\text{RRF}_{\max} = \frac{2}{60 + 1}$.
5. Chunks below `RELEVANCE_THRESHOLD` (default `0.35`) are dropped. If none remain, OMRAG short-circuits with `insufficient_evidence` instead of calling the LLM.
6. During streaming generation (`backend/app/services/generation.py`), the `done` event delivers the cleaned final answer with any out-of-range `[n]` citations stripped.

---

## Evaluation, Seeding & Verification Scripts

Run from `backend/` with the virtual environment activated:

- **Seed a Demo Corpus** (creates sample PDFs, DOCX, PNG gate pass, optional WAV audio if `espeak-ng` + `ffmpeg` exist, and `data/eval/eval_set.json`):
  ```bash
  python scripts/seed_demo.py
  ```
- **Verify Offline Enforcement** (verifies offline env vars, blocks `8.8.8.8:53` and `example.com` DNS, tests `/api/health`, `/api/auth/login`, `/api/status`):
  ```bash
  python scripts/verify_offline.py
  ```
- **Build or Validate an Evaluation Set** (writes a template or converts a CSV with columns `question,expected_file,expected_page_or_time,modality,cross_modal`):
  ```bash
  python scripts/build_eval_set.py --template
  python scripts/build_eval_set.py questions.csv
  ```

---

## Running Tests

The backend test suite uses temporary directories, deterministic hash-based fake embeddings, and a mock LLM client so all unit, API, RBAC, ingestion, evaluation, and backup/restore tests run offline without external models:

```bash
cd backend
pytest
```

---

## Root CLI Prototype

Before the full FastAPI + React system in `backend/` and `frontend/`, an initial CLI prototype was built at the repository root:

- `download_models.py` — Downloads `BAAI/bge-small-en-v1.5` and `faster-whisper` `base` into the Hugging Face cache.
- `ingest_cli.py` — Walks `./data` for `.pdf` and `.docx` files, splits into 300-word chunks (50-word overlap) via `app/index/chunker.py`, and upserts into a local **ChromaDB** collection at `./vectordb` via `app/index/store.py`.
- `ask.py "<question>"` — Retrieves top-5 chunks from `./vectordb`, calls `http://localhost:8080/v1`, prints debug timing/tokens, and appends traces to `logs/trace.jsonl`.
- `smoke_test.py` — Checks Tesseract, `bge-small-en-v1.5`, ChromaDB, and `http://localhost:8080/v1`.

*(For the full web application, use `backend/` and `frontend/`.)*

---

## Troubleshooting

- **"LLM not reachable" / `LLM off` in UI**: Ensure `llama-server` (port `8080`) or Ollama (port `11434`) is running and matches `LLM_BACKEND` and `LLM_URL` in `backend/.env`. Check `GET /api/status` -> `llm_reachable`.
- **Files fail during ingestion**: Check `GET /api/status` -> `missing_models` to verify `bge-small-en-v1.5` / `faster-whisper-base` exist in `backend/models_store/`, and confirm `ffmpeg` is installed for audio files.
- **`.doc` upload fails**: Ensure LibreOffice (`soffice`) is installed and on `PATH`, or convert the file to `.docx`.
- **Slow first answer**: Local models load lazily on first request; subsequent queries reuse resident/cached models. Keep `LLM_CTX=4096` on 8 GB RAM systems.
- **Port `8000` already in use**: Start with `PORT=8001 python -m app.run` (Linux/macOS) or `$env:PORT=8001; .\.venv\Scripts\python.exe -m app.run` (PowerShell).
