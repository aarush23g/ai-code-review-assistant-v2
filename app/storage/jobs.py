import time
from hashlib import sha256
from typing import Any
from uuid import uuid4

from app.core.logging import request_id_var
from app.schemas.webhook import PullRequestWebhookPayload
from app.storage.database import Database


class Queue:
    def __init__(self, target: str):
        self.owner = uuid4().hex
        self.db = Database(target)
        self.db.migrate()

    def submit(
        self, payload: PullRequestWebhookPayload, body: bytes, limit: int
    ) -> str:
        assert payload.installation
        key = sha256(body).hexdigest()
        with self.db.transaction(True) as db:
            db.execute(
                """INSERT INTO jobs(id,repository,pr,installation,action,request_id,state,attempts,max_attempts,due,updated,head_sha,created)
            VALUES(?,?,?,?,?,?,'queued',0,?,0,?,?,?) ON CONFLICT(id) DO NOTHING""",
                (
                    key,
                    payload.repository.full_name,
                    payload.pull_request.number,
                    payload.installation.id,
                    payload.action,
                    request_id_var.get(),
                    limit,
                    time.time(),
                    (
                        payload.pull_request.head.sha
                        if payload.pull_request.head
                        else None
                    ),
                    time.time(),
                ),
            )
        return key

    def claim(self, lease: int) -> dict[str, Any] | None:
        with self.db.transaction(True) as db:
            now = time.time()
            db.execute(
                """UPDATE jobs SET state='uncertain',error='interrupted_after_generation_started',updated=?
            WHERE state='running' AND due<=? AND stage IN ('generation','publication','persistence')""",
                (now, now),
            )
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
            job = dict(
                db.execute(
                    """UPDATE jobs SET attempts=attempts+1,state='running',stage='claim',owner=?,updated=?,due=? WHERE id=? RETURNING *""",
                    (self.owner, now, now + lease, row["id"]),
                ).fetchone()
            )

            db.execute(
                "INSERT INTO job_events VALUES(?,?,?,?,?)",
                (job["id"], job["attempts"], "running", self.owner, now),
            )
            return job

    def stage(self, job: dict, stage: str) -> None:
        with self.db.transaction(True) as db:
            if (
                db.execute(
                    "UPDATE jobs SET stage=? WHERE id=? AND owner=? AND attempts=? AND due>? AND state='running'",
                    (stage, job["id"], self.owner, job["attempts"], time.time()),
                ).rowcount
                != 1
            ):
                raise RuntimeError("Lease expired")

    def finish(
        self,
        job: dict[str, Any],
        outcome: str,
        reason: str | None = None,
        retryable: bool = True,
        delay: int = 0,
    ) -> None:
        now = time.time()
        state = (
            "retry"
            if retryable
            and outcome == "failed"
            and job["attempts"] < job["max_attempts"]
            else outcome
        )
        detail = reason or ("review_failed" if outcome == "failed" else None)
        with self.db.transaction(True) as db:
            now = time.time()
            if db.execute(
                """UPDATE jobs SET state=?,due=?,updated=?,error=?,processing_ms=? WHERE id=? AND state='running' AND attempts=? AND owner=? AND due>?""",
                (
                    state,
                    now + max(delay, 2 ** job["attempts"]),
                    now,
                    detail,
                    (now - job["updated"]) * 1000,
                    job["id"],
                    job["attempts"],
                    self.owner,
                    now,
                ),
            ).rowcount:
                db.execute(
                    "INSERT INTO job_events VALUES(?,?,?,?,?)",
                    (job["id"], job["attempts"], state, detail, now),
                )

    def status(self, key: str, repo: str) -> dict[str, Any] | None:
        with self.db.transaction() as db:
            row = db.execute(
                "SELECT id,repository,pr,state,attempts,updated,error,head_sha,owner,stage,processing_ms FROM jobs WHERE id=? AND lower(repository)=lower(?)",
                (key, repo),
            ).fetchone()
            if not row:
                return None
            return dict(row) | {
                "history": [
                    dict(x)
                    for x in db.execute(
                        "SELECT attempt,state,detail,created FROM job_events WHERE job_id=? ORDER BY created",
                        (key,),
                    )
                ]
            }
