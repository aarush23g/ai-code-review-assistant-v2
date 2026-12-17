import time
from hashlib import sha256
from typing import Any

from app.core.logging import request_id_var
from app.schemas.webhook import PullRequestWebhookPayload
from app.storage.database import Database


class Queue:
    def __init__(self, target: str):
        self.db = Database(target)
        self.db.migrate()

    def submit(
        self, payload: PullRequestWebhookPayload, body: bytes, limit: int
    ) -> str:
        assert payload.installation
        key = sha256(body).hexdigest()
        with self.db.transaction(True) as db:
            db.execute(
                """INSERT INTO jobs(id,repository,pr,installation,action,request_id,state,attempts,max_attempts,due,updated)
            VALUES(?,?,?,?,?,?,'queued',0,?,0,?) ON CONFLICT(id) DO NOTHING""",
                (
                    key,
                    payload.repository.full_name,
                    payload.pull_request.number,
                    payload.installation.id,
                    payload.action,
                    request_id_var.get(),
                    limit,
                    time.time(),
                ),
            )
        return key

    def claim(self, lease: int) -> dict[str, Any] | None:
        now = time.time()
        with self.db.transaction(True) as db:
            db.execute(
                """UPDATE jobs SET state='failed',error='lease_expired',updated=?
            WHERE state='running' AND due<=? AND attempts>=max_attempts""",
                (now, now),
            )
            row = db.execute(
                """SELECT id FROM jobs WHERE state IN ('queued','running','retry') AND due<=?
                AND attempts<max_attempts ORDER BY due,updated LIMIT 1"""
                + (" FOR UPDATE SKIP LOCKED" if db.postgres else ""),
                (now,),
            ).fetchone()
            if not row:
                return None
            return dict(
                db.execute(
                    """UPDATE jobs SET attempts=attempts+1,state='running',updated=?,due=? WHERE id=? RETURNING *""",
                    (now, now + lease, row["id"]),
                ).fetchone()
            )

    def finish(self, job: dict[str, Any], outcome: str) -> None:
        now = time.time()
        state = outcome
        if outcome == "failed" and job["attempts"] < job["max_attempts"]:
            state = "retry"
        with self.db.transaction(True) as db:
            db.execute(
                """UPDATE jobs SET state=?,due=?,updated=?,error=? WHERE id=? AND state='running' AND attempts=?""",
                (
                    state,
                    now + 2 ** job["attempts"],
                    now,
                    "review_failed" if outcome == "failed" else None,
                    job["id"],
                    job["attempts"],
                ),
            )

    def status(self, key: str, repo: str) -> dict[str, Any] | None:
        with self.db.transaction() as db:
            row = db.execute(
                "SELECT id,repository,pr,state,attempts,updated,error FROM jobs WHERE id=? AND lower(repository)=lower(?)",
                (key, repo),
            ).fetchone()
            return dict(row) if row else None
