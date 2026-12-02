import logging, threading
from ...db import repositories as repo
from . import pipeline

log = logging.getLogger("omrag.worker")


class Worker(threading.Thread):
    """Single background worker (RAM-limited). Jobs persist in SQLite so they resume after a crash."""
    def __init__(self):
        super().__init__(daemon=True, name="ingest-worker")
        self.stop_evt, self.wake_evt = threading.Event(), threading.Event()

    def wake(self): self.wake_evt.set()

    def stop(self, timeout=60):
        self.stop_evt.set(); self.wake_evt.set(); self.join(timeout)

    def run(self):
        repo.reset_stuck_jobs()
        while not self.stop_evt.is_set():
            job = repo.claim_job()
            if not job:
                self.wake_evt.wait(2); self.wake_evt.clear(); continue
            def progress(stage, detail, _j=job["job_id"]):
                repo.set_job_stage(_j, stage, detail)
            try:
                timings = pipeline.process_document(job, progress)
                repo.finish_job_ok(job["job_id"])
                log.info("ingested", extra={"data": {"doc_id": job["doc_id"], **timings}})
            except Exception as e:
                log.exception("ingestion failed")
                msg = str(e) or e.__class__.__name__
                retried = repo.fail_job(job["job_id"], job["doc_id"], msg)
                if retried:
                    self.wake_evt.set()
