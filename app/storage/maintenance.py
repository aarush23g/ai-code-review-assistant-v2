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
            "DELETE FROM jobs WHERE updated<? AND state IN ('failed','denied','completed','partial','skipped','stale')",
            (cutoff,),
        )
        session.execute(
            "DELETE FROM job_events WHERE NOT EXISTS (SELECT 1 FROM jobs WHERE jobs.id=job_events.job_id)"
        )
        session.execute(
            "UPDATE finding_feedback SET actor=NULL,explanation=NULL WHERE created_at<? AND (actor IS NOT NULL OR explanation IS NOT NULL)",
            (datetime.fromtimestamp(cutoff, UTC).isoformat(),),
        )
