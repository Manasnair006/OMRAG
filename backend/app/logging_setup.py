import json, logging, logging.handlers
from .config import settings


class JsonFormatter(logging.Formatter):
    def format(self, r: logging.LogRecord) -> str:
        d = {"ts": self.formatTime(r), "level": r.levelname, "logger": r.name, "msg": r.getMessage()}
        extra = getattr(r, "data", None)
        if extra:
            d.update(extra)
        if r.exc_info:
            d["exc"] = self.formatException(r.exc_info)
        return json.dumps(d, default=str)


def setup_logging() -> None:
    (settings.DATA_DIR / "logs").mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    if getattr(root, "_omrag", False):
        return
    root.setLevel(logging.INFO)
    fh = logging.handlers.RotatingFileHandler(settings.DATA_DIR / "logs" / "omrag.log",
                                              maxBytes=5_000_000, backupCount=3, encoding="utf-8")
    fh.setFormatter(JsonFormatter())
    sh = logging.StreamHandler()
    sh.setFormatter(JsonFormatter())
    root.addHandler(fh)
    root.addHandler(sh)
    root._omrag = True  # type: ignore[attr-defined]
