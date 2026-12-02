CREATE TABLE IF NOT EXISTS users(
  user_id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('analyst','admin')), is_evaluator INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS documents(
  doc_id TEXT PRIMARY KEY, file_name TEXT NOT NULL, file_type TEXT NOT NULL,
  modality TEXT NOT NULL CHECK(modality IN ('pdf','docx','image','audio')),
  size INTEGER NOT NULL, content_hash TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL CHECK(status IN ('queued','processing','indexed','failed')),
  page_count INTEGER, duration_s REAL, uploaded_by TEXT, uploaded_at TEXT NOT NULL,
  storage_path TEXT NOT NULL, error TEXT);

CREATE TABLE IF NOT EXISTS chunks(
  rid INTEGER PRIMARY KEY AUTOINCREMENT, chunk_id TEXT NOT NULL UNIQUE,
  doc_id TEXT NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
  text TEXT NOT NULL, modality TEXT NOT NULL, page_no INTEGER, start_time REAL, end_time REAL,
  bbox TEXT, position INTEGER NOT NULL, token_count INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(doc_id);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
  text, content='chunks', content_rowid='rid', tokenize='porter unicode61');
CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
  INSERT INTO chunks_fts(rowid, text) VALUES (new.rid, new.text); END;
CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
  INSERT INTO chunks_fts(chunks_fts, rowid, text) VALUES ('delete', old.rid, old.text); END;
CREATE TRIGGER IF NOT EXISTS chunks_au AFTER UPDATE OF text ON chunks BEGIN
  INSERT INTO chunks_fts(chunks_fts, rowid, text) VALUES ('delete', old.rid, old.text);
  INSERT INTO chunks_fts(rowid, text) VALUES (new.rid, new.text); END;

CREATE TABLE IF NOT EXISTS embeddings(
  embedding_id TEXT PRIMARY KEY, chunk_id TEXT NOT NULL UNIQUE REFERENCES chunks(chunk_id) ON DELETE CASCADE,
  vector_ref TEXT NOT NULL, model_name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS image_embeddings(
  img_emb_id TEXT PRIMARY KEY, doc_id TEXT NOT NULL UNIQUE REFERENCES documents(doc_id) ON DELETE CASCADE,
  clip_vector_ref TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS transcripts(
  transcript_id TEXT PRIMARY KEY, doc_id TEXT NOT NULL UNIQUE REFERENCES documents(doc_id) ON DELETE CASCADE,
  language TEXT, full_text TEXT, segments TEXT);

CREATE TABLE IF NOT EXISTS chat_sessions(
  session_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, started_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS queries(
  query_id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES chat_sessions(session_id) ON DELETE CASCADE,
  user_id TEXT NOT NULL, question TEXT NOT NULL, answer TEXT, latency_ms INTEGER, created_at TEXT NOT NULL,
  insufficient INTEGER DEFAULT 0, uncited INTEGER DEFAULT 0, sources_json TEXT);
CREATE TABLE IF NOT EXISTS citations(
  citation_id TEXT PRIMARY KEY, query_id TEXT NOT NULL REFERENCES queries(query_id) ON DELETE CASCADE,
  chunk_id TEXT NOT NULL, score REAL, rank INTEGER);

CREATE TABLE IF NOT EXISTS ingestion_jobs(
  job_id TEXT PRIMARY KEY, doc_id TEXT NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
  stage TEXT NOT NULL DEFAULT 'queued' CHECK(stage IN ('queued','extracting','ocr_asr','embedding','indexed')),
  status TEXT NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','processing','done','failed')),
  detail TEXT, error TEXT, retries INTEGER NOT NULL DEFAULT 0, started_at TEXT, finished_at TEXT,
  created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON ingestion_jobs(status);

CREATE TABLE IF NOT EXISTS audit_log(
  log_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, username TEXT, action TEXT NOT NULL,
  target TEXT, detail TEXT, timestamp TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit_log BEGIN SELECT RAISE(ABORT,'audit log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit_log BEGIN SELECT RAISE(ABORT,'audit log is append-only'); END;

CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS eval_runs(
  run_id TEXT PRIMARY KEY, status TEXT NOT NULL, result_json TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS eval_labels(
  question TEXT PRIMARY KEY, faithful INTEGER, citation_correct INTEGER, labelled_by TEXT, updated_at TEXT NOT NULL);
