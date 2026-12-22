import json
import time
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.api.access import authorize, identity
from app.core.config import get_settings
from app.storage.database import Database
from app.storage.jobs import Queue

router = APIRouter(prefix="/repos/{owner}/{name}", tags=["operations"])


def project_telemetry(run: dict[str, Any]) -> None:
    """Expose the same bounded telemetry fields in SQL and API views."""
    ai = json.loads(run.pop("telemetry") or "{}")
    run["head_sha"] = ai.get("head_sha")
    run["publication"] = ai.get("publication")
    run["rejected"] = len(ai.get("rejections", []))
    reasons = ai.get("rejections", [])
    failures = sum(r in ("evidence_mismatch", "outside_changed_lines") for r in reasons)
    checks = (run.get("inline_finding_count") or 0) + sum(
        r
        in (
            "evidence_mismatch",
            "outside_changed_lines",
            "duplicate",
            "below_confidence",
            "below_severity",
            "comment_limit",
        )
        for r in reasons
    )
    run["evidence_rejection_rate"] = failures / checks if checks else None
    if run["status"] == "partial":
        run["warning"] = (
            "Inline analysis incomplete. Do not treat this review as clean."
        )
    run["usage"] = {
        key: ai.get(key)
        for key in (
            "currency",
            "cost",
            "calls",
            "failed_requests",
            "cache_hits",
            "cache_misses",
        )
    }
    run["models"] = [
        {
            k: e.get(k)
            for k in (
                "model",
                "provider",
                "duration_ms",
                "usage",
                "cost",
                "kind",
            )
        }
        | {
            "currency": (e.get("price") or {}).get("currency"),
            "tier": (e.get("price") or {}).get("tier"),
            "failed": bool(e.get("error")),
        }
        for e in ai.get("requests", [])
        if e.get("called")
    ]


def overview(
    database: Database, repo: str, before: int | None = None
) -> dict[str, Any]:
    with database.transaction() as db:

        def rows(sql: str, *args: Any) -> list[dict[str, Any]]:
            return [dict(row) for row in db.execute(sql, (repo, *args))]

        runs = rows(
            """SELECT r.*,a.review_id,a.telemetry FROM review_runs r LEFT JOIN ai_runs a ON r.id=a.run_id
           WHERE lower(r.repository)=lower(?) AND r.id<? ORDER BY r.id DESC LIMIT 100""",
            before if before is not None else 2**63 - 1,
        )
        for run in runs:
            project_telemetry(run)
        now = time.time()
        health = db.execute("SELECT seen FROM worker_health WHERE id=1").fetchone()
        info = dict(
            db.execute(
                """SELECT MIN(CASE WHEN state IN ('queued','retry') THEN COALESCE(created,updated) END) AS oldest,
            COUNT(CASE WHEN state='running' AND due<=? THEN 1 END) AS expired,
            AVG(processing_ms) AS mean_attempt_ms FROM jobs WHERE lower(repository)=lower(?)""",
                (now, repo),
            ).fetchone()
        )
        oldest = info.pop("oldest")
        info.update(
            oldest_pending_seconds=max(0, now - oldest) if oldest else None,
            heartbeat_age_seconds=max(0, now - health["seen"]) if health else None,
        )
        return dict(
            operational=info,
            outcomes=rows(
                "SELECT status,COUNT(*) AS total,SUM(summary_issue_count) AS issues,SUM(inline_finding_count) AS findings,COUNT(total_tokens) AS usage_known FROM review_runs WHERE lower(repository)=lower(?) GROUP BY status"
            ),
            reviews=runs,
            summary=rows(
                """SELECT COUNT(*) AS reviews,AVG(duration_ms) AS latency_ms,SUM(total_tokens) AS tokens FROM review_runs WHERE lower(repository)=lower(?)"""
            )[0],
            feedback=rows(
                """SELECT category,COUNT(*) AS total FROM finding_feedback WHERE review_id IN
            (SELECT review_id FROM ai_runs a JOIN review_runs r ON a.run_id=r.id WHERE lower(r.repository)=lower(?)) GROUP BY category"""
            ),
            queue=rows(
                "SELECT state,COUNT(*) AS total FROM jobs WHERE lower(repository)=lower(?) GROUP BY state"
            ),
            jobs=rows(
                "SELECT id,pr,state,attempts,updated,error,head_sha,stage,processing_ms FROM jobs WHERE lower(repository)=lower(?) ORDER BY updated DESC LIMIT 100"
            ),
        )


@router.get("/reviews")
def history(
    request: Request, owner: str, name: str, before: int | None = None
) -> dict[str, Any]:
    repo = f"{owner}/{name}"
    authorize(identity(request), repo)
    db = Database(get_settings().storage)
    db.migrate()
    return overview(db, repo, before)


@router.get("/jobs/{key}")
def status(request: Request, owner: str, name: str, key: str) -> dict[str, Any]:
    repo = f"{owner}/{name}"
    authorize(identity(request), repo)
    job = Queue(get_settings().storage).status(key, repo)
    if not job:
        raise HTTPException(404, "Unknown job")
    return job
