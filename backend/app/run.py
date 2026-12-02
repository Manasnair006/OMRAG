"""python -m app.run  -> binds 127.0.0.1 unless the admin enabled LAN access (or OMRAG_LAN=1)."""
import os, uvicorn
from .config import apply_overrides, settings
from .db import repositories as repo
from .db.migrations import migrate

if __name__ == "__main__":
    migrate(); apply_overrides(repo.load_setting_rows())
    lan = settings.LAN_ACCESS or os.environ.get("OMRAG_LAN") == "1"
    uvicorn.run("app.main:app", host="0.0.0.0" if lan else "127.0.0.1", port=int(os.environ.get("PORT", 8000)))
