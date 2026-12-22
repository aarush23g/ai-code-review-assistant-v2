from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.storage.database import Database


class ReviewMetricsStore:
    def __init__(self, db_path: str) -> None:
        self.database = Database(db_path)
        self.db_path = None if self.database.postgres else Path(db_path)
        self.database.migrate()
        self.actor: str | None = None

    def record_review_run(self, data: dict[str, Any]) -> int:
        created_at = datetime.now(UTC).isoformat()

        row = {
            "repository": data.get("repository"),
            "pull_number": data.get("pull_number"),
            "status": data.get("status"),
            "strategy": data.get("strategy"),
            "mode": data.get("mode"),
            "reason": data.get("reason"),
            "file_count": data.get("file_count", 0),
            "reviewable_file_count": data.get("reviewable_file_count", 0),
            "chunk_count": data.get("chunk_count", 0),
            "summary_issue_count": data.get("summary_issue_count", 0),
            "inline_finding_count": data.get("inline_finding_count", 0),
            "inline_comment_count": data.get("inline_comment_count", 0),
            "prompt_tokens": data.get("prompt_tokens"),
            "completion_tokens": data.get("completion_tokens"),
            "total_tokens": data.get("total_tokens"),
            "duration_ms": data.get("duration_ms"),
            "model": data.get("model"),
            "created_at": created_at,
        }

        with self.database.transaction(True) as conn:
            run_id = conn.execute(
                f"INSERT INTO review_runs ({','.join(row)}) VALUES ({','.join('?' for _ in row)}) RETURNING id",
                tuple(row.values()),
            ).fetchone()["id"]
            if "ai" in data:
                conn.execute(
                    "INSERT INTO ai_runs VALUES(?,?,?)",
                    (run_id, data["review_id"], json.dumps(data["ai"])),
                )
                for f in data["findings"]:
                    conn.execute(
                        "INSERT INTO finding_metadata VALUES(?,?,?,?) ON CONFLICT(review_id,finding_id) DO UPDATE SET model=excluded.model,prompt_version=excluded.prompt_version",
                        (
                            f["review_id"],
                            f["finding_id"],
                            f["source_model"],
                            f["prompt_version"],
                        ),
                    )
            return int(run_id)

    def feedback(
        self, review_id: str, finding_id: str, entry: dict[str, Any] | None = None
    ) -> list[dict[str, Any]] | None:
        ids = (review_id, finding_id)
        with self.database.transaction(entry is not None) as conn:
            metadata = conn.execute(
                "SELECT model,prompt_version FROM finding_metadata WHERE review_id=? AND finding_id=?",
                ids,
            ).fetchone()
            if metadata is None:
                return None
            if entry is not None:
                cursor = conn.execute(
                    "INSERT INTO finding_feedback(review_id,finding_id,category,explanation,created_at,model,prompt_version,actor) VALUES (?,?,?,?,?,?,?,?) RETURNING id",
                    (
                        *ids,
                        entry["category"],
                        entry.get("explanation"),
                        datetime.now(UTC).isoformat(),
                        metadata["model"],
                        metadata["prompt_version"],
                        self.actor,
                    ),
                )
                return [{"id": cursor.fetchone()["id"]}]
            return [
                dict(row)
                for row in conn.execute(
                    "SELECT * FROM finding_feedback WHERE review_id=? AND finding_id=? ORDER BY id",
                    ids,
                )
            ]

    def get_summary(self) -> dict[str, Any]:
        with self.database.transaction() as conn:

            total_runs = conn.execute(
                "SELECT COUNT(*) AS count FROM review_runs"
            ).fetchone()["count"]

            total_tokens = conn.execute(
                "SELECT COALESCE(SUM(total_tokens), 0) AS value FROM review_runs"
            ).fetchone()["value"]

            avg_latency = conn.execute(
                "SELECT COALESCE(AVG(duration_ms), 0) AS value FROM review_runs"
            ).fetchone()["value"]

            total_inline_comments = conn.execute(
                "SELECT COALESCE(SUM(inline_comment_count), 0) AS value FROM review_runs"
            ).fetchone()["value"]

            partial_runs = conn.execute(
                "SELECT COUNT(*) AS count FROM review_runs WHERE status = 'partial'"
            ).fetchone()["count"]
            skipped_runs = conn.execute(
                "SELECT COUNT(*) AS count FROM review_runs WHERE status = 'skipped'"
            ).fetchone()["count"]

        return {
            "total_runs": total_runs,
            "total_tokens": total_tokens,
            "avg_latency_ms": round(float(avg_latency), 2),
            "total_inline_comments": total_inline_comments,
            "skipped_runs": skipped_runs,
            "partial_runs": partial_runs,
        }
