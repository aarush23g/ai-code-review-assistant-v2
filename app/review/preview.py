import json
from hashlib import sha256
from pathlib import Path
from typing import Any

from app.core.config import get_settings


def identity(*parts: object) -> str:
    return sha256(json.dumps(parts).encode()).hexdigest()[:24]


def save_preview(
    repository: str,
    number: int,
    sha: str | None,
    result: dict[str, Any],
    summary: dict[str, Any],
    comments: list[dict[str, Any]],
) -> None:
    directory = get_settings().review_output_dir
    if not directory:
        return
    output = Path(directory)
    output.mkdir(exist_ok=True, parents=True)
    review_id = identity(repository, number, sha)
    report = {
        "review_id": review_id,
        "repository": repository,
        "number": number,
        "head_sha": sha,
        "dry_run": True,
        "result": result,
        "summary": summary,
        "comments": comments,
    }
    (output / f"{review_id}.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
