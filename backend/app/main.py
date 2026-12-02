import os
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

import logging, secrets, threading
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from .api import auth, eval as eval_api, files, images, library, logs, query, settings as settings_api, sources, status, tasks, users
from .config import apply_overrides, settings
from .db import repositories as repo
from .db.migrations import migrate
from .errors import default_code
from .logging_setup import setup_logging
from .security import hash_password, install_offline_guard
from .services.ingestion.worker import Worker
from .services.model_manager import mm, selfcheck

log = logging.getLogger("omrag")


def seed_admin() -> None:
    if repo.count_users():
        return
    pw = settings.OMRAG_ADMIN_PASSWORD or secrets.token_urlsafe(12)
    repo.create_user(settings.OMRAG_ADMIN_USER, hash_password(pw), "admin", True)
    if not settings.OMRAG_ADMIN_PASSWORD:
        print(f"\n*** First run: admin user '{settings.OMRAG_ADMIN_USER}' created with ONE-TIME password: {pw}\n*** Change it in Settings > Users.\n", flush=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    for d in ("originals", "tmp", "logs", "backups"):
        (settings.DATA_DIR / d).mkdir(parents=True, exist_ok=True)
    from .services.backup import apply_pending_restore
    if apply_pending_restore(): log.warning("Backup restored; previous data kept in data/backups/")
    migrate()
    apply_overrides(repo.load_setting_rows())
    install_offline_guard()
    selfcheck()
    seed_admin()
    app.state.worker = Worker(); app.state.worker.start()
    stop = threading.Event(); mm.start_idle_thread(stop)
    log.info("OMRAG started", extra={"data": {"auth": settings.AUTH_ENABLED, "lan": settings.LAN_ACCESS}})
    yield
    stop.set()
    app.state.worker.stop()  # an unfinished job stays 'processing' and is re-queued on next start
    mm.unload_all()


def create_app() -> FastAPI:
    app = FastAPI(title="OMRAG", version="1.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:8000", "http://127.0.0.1:8000"],
                       allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Refreshed-Token"], allow_credentials=True)

    @app.exception_handler(StarletteHTTPException)
    async def http_err(request: Request, exc: StarletteHTTPException):
        d = exc.detail
        body = d if isinstance(d, dict) and "code" in d else {"code": default_code(exc.status_code), "message": str(d)}
        return JSONResponse({"error": body}, status_code=exc.status_code, headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def val_err(request: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(x) for x in first.get("loc", []) if x != "body")
        return JSONResponse({"error": {"code": "validation_error", "message": f"Please check your input ({loc}): {first.get('msg', 'invalid value')}."}}, status_code=422)

    @app.exception_handler(Exception)
    async def crash(request: Request, exc: Exception):
        log.exception("unhandled error")
        return JSONResponse({"error": {"code": "internal_error", "message": "Something went wrong on the server. Please try again; if it continues, check the logs."}}, status_code=500)

    for m in (auth, files, library, query, tasks, sources, images, status, settings_api, users, logs, eval_api):
        app.include_router(m.router, prefix="/api")
    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if dist.exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app()
