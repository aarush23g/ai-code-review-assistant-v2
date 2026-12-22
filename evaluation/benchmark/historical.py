"""Read-only local evidence inspection. Only scalar measurements leave this module."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from app.review.preview import identity


def inspect(preview: Path, database: Path, repository: str, pr: int, sha: str) -> dict:
    key = identity(repository, pr, sha)
    p = json.loads((preview / f"{key}.json").read_text(encoding="utf8"))
    if (p["review_id"], p["repository"], p["number"], p["head_sha"]) != (
        key,
        repository,
        pr,
        sha,
    ):
        raise ValueError("Preview identity mismatch")
    if Path(str(database) + "-wal").exists():
        raise ValueError("Use a consistent offline database snapshot")
    with closing(
        sqlite3.connect(database.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        rows = db.execute(
            """SELECT status,file_count,summary_issue_count,inline_finding_count,
            inline_comment_count,total_tokens,duration_ms,telemetry FROM review_runs
            JOIN ai_runs ON run_id=id WHERE repository=? AND pull_number=? AND review_id=?""",
            (repository, pr, key),
        ).fetchall()
    ai = p["result"]["ai"]
    if len(rows) != 1 or json.loads(rows[0][-1]) != ai:
        raise ValueError("Ambiguous or inconsistent telemetry")
    status, files, issues, inline, published, tokens, ms, _ = rows[0]
    return dict(
        id=key,
        status=status,
        files=files,
        summary=issues,
        inline=inline,
        preview_comments=len(p["comments"]),
        published=published,
        tokens=tokens,
        ms=ms,
        calls=ai["calls"],
        failed=ai["failed_requests"],
        rejected=len(ai["rejections"]),
    )


if __name__ == "__main__":
    for number, head in [
        (2, "eb9e1121e3ef7195d1ca4a32659285c7bce0f556"),
        (2, "f51f37ed323bf59171d126f4aa7bedc5c8276882"),
        (3, "8ad6f117057d958bfe8abd4248da5edafeb82197"),
    ]:
        print(
            json.dumps(
                inspect(
                    Path("review_previews"),
                    Path("data/review_metrics.sqlite3"),
                    "aarush23g/ai-review-demo",
                    number,
                    head,
                )
            )
        )
