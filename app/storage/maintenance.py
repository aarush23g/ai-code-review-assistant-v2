from datetime import UTC, datetime
from time import time

from app.storage.database import Database


def heartbeat(db: Database) -> None:
    with db.transaction(True) as session:
        session.execute(
            "INSERT INTO worker_health VALUES(1,?) ON CONFLICT(id) DO UPDATE SET seen=excluded.seen",
            (time(),),
        )


def retain(db: Database, days: int) -> None:
    if days <= 0:
        return
    cutoff = time() - days * 86400
    with db.transaction(True) as session:
        session.execute(
            "DELETE FROM jobs WHERE updated<? AND state IN ('failed','denied','completed','skipped')",
            (cutoff,),
        )
        session.execute(
            "UPDATE finding_feedback SET actor=NULL,explanation=NULL WHERE created_at<? AND (actor IS NOT NULL OR explanation IS NOT NULL)",
            (datetime.fromtimestamp(cutoff, UTC).isoformat(),),
        )
