"""Database worker fleet heartbeat health probe."""

from time import time

from app.core.config import get_settings
from app.storage.database import Database


def healthy() -> bool:
    with Database(get_settings().storage).transaction() as db:
        row = db.execute("SELECT seen FROM worker_health WHERE id=1").fetchone()
        return bool(row and 0 <= time() - row["seen"] < 40)


if __name__ == "__main__":
    try:
        ok = healthy()
    except Exception:
        ok = False
    raise SystemExit(0 if ok else 1)
