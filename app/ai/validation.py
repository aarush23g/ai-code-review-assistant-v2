import json
from difflib import SequenceMatcher
from typing import Any

from pydantic import ValidationError

from app.ai.providers import AIError, Response
from app.schemas.review import InlineReviewFinding, InlineReviewResult, PRSummaryReview

LEVELS = ("low", "medium", "high")


def ensure_complete(response: Response) -> None:
    if response.empty_choices:
        raise AIError("empty_choices")
    if response.finish_reason in ("length", "max_tokens"):
        raise AIError("output_token_limit")
    if response.partial:
        raise AIError("incomplete_response")
    if not response.content.strip():
        raise AIError("empty_response")


def parse(
    response: Response, inline: bool, files: set[str], categories: list[str]
) -> tuple[Any, list[str]]:
    ensure_complete(response)
    try:
        data = json.loads(response.content)
        if not isinstance(data, dict):
            raise AIError("invalid_structure")
        if not inline:
            review = PRSummaryReview.model_validate(data, strict=True)
            if not review.summary.strip():
                raise AIError("empty_summary")
            for issue in review.top_issues:
                if (
                    issue.severity not in LEVELS
                    or not 0 <= issue.confidence <= 1
                    or not issue.title.strip()
                    or not issue.explanation.strip()
                ):
                    raise AIError("invalid_issue")
                if issue.filename is not None and issue.filename not in files:
                    raise AIError("unknown_file")
            if set(review.risky_files) - files:
                raise AIError("unknown_file")
            return review, []
        if not isinstance(data.get("findings"), list):
            raise AIError("invalid_structure")
        valid = []
        rejected = []
        for raw in data["findings"]:
            try:
                finding = InlineReviewFinding.model_validate(raw, strict=True)
            except ValidationError:
                rejected.append("invalid_fields")
                continue
            if finding.filename not in files:
                rejected.append("unknown_file")
            elif finding.line < 1:
                rejected.append("invalid_line")
            elif "category" not in raw or finding.category not in categories:
                rejected.append("category")
            elif finding.severity not in LEVELS:
                rejected.append("severity")
            elif not 0 <= finding.confidence <= 1:
                rejected.append("confidence")
            elif not finding.title.strip() or not finding.explanation.strip():
                rejected.append("empty_description")
            elif len(
                finding.suggested_improvement.split()
            ) < 2 or finding.suggested_improvement.strip().casefold() in {
                "fix it",
                "do better",
                "fix this",
            }:
                rejected.append("not_actionable")
            else:
                valid.append(finding)
        if rejected and not valid and all(r == "invalid_fields" for r in rejected):
            raise AIError("invalid_fields")
        return InlineReviewResult(findings=valid), rejected
    except (ValueError, TypeError, RecursionError):
        raise AIError("invalid_json_or_schema") from None


def duplicate(a: InlineReviewFinding, b: InlineReviewFinding, threshold: float) -> bool:
    if (a.filename, a.line) != (b.filename, b.line):
        return False
    left, right = (" ".join(f.title.casefold().split()) for f in (a, b))
    return left == right or (
        a.category == b.category
        and SequenceMatcher(None, left[:300], right[:300]).ratio() >= threshold
    )
