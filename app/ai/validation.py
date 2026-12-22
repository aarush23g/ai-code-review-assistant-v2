import re
from difflib import SequenceMatcher
from typing import Any

from pydantic import ValidationError

from app.ai.providers import AIError, Response
from app.ai.structured import (
    MAX_DIAGNOSTICS,
    candidate_errors,
    candidate_issue,
    decode_object,
    fail,
    schema_issue,
)
from app.schemas.review import (
    MAX_ITEMS,
    ContractFinding,
    InlineReviewFinding,
    InlineReviewResult,
    PRSummaryReview,
    TopIssue,
)

LEVELS = ("low", "medium", "high")


def parse(
    response: Response,
    inline: bool,
    files: set[str],
    categories: list[str],
    diagnostics: dict[str, Any] | None = None,
    *,
    canonical: bool = False,
) -> tuple[Any, list[str]]:
    info = {} if diagnostics is None else diagnostics
    data = decode_object(response, info)
    root_fields = (
        InlineReviewResult.model_fields if inline else PRSummaryReview.model_fields
    )
    # Extra fields have historically been ignored. Record a count, never the keys.
    extras = len(data.keys() - root_fields.keys())
    children = data.get("findings" if inline else "top_issues")
    child_fields = InlineReviewFinding.model_fields if inline else TopIssue.model_fields
    if isinstance(children, list):
        extras += sum(
            len(row.keys() - child_fields.keys())
            for row in children
            if isinstance(row, dict)
        )
    if inline and canonical and data.keys() - root_fields.keys():
        fail(info, "invalid_structure", "schema", "unexpected_field")
    if extras and not (inline and canonical):
        info["ignored_unexpected_fields"] = extras
    if not inline:
        try:
            review = PRSummaryReview.model_validate(data, strict=True)
        except ValidationError as exc:
            info.update(schema_issue(exc))
            raise AIError("invalid_json_or_schema") from None
        if not review.summary.strip():
            fail(info, "empty_summary", "semantic", "empty_summary", ("summary",))
        for i, issue in enumerate(review.top_issues):
            prefix = ("top_issues", i)
            if issue.severity not in LEVELS:
                fail(
                    info,
                    "invalid_issue",
                    "semantic",
                    "invalid_enum_value",
                    (*prefix, "severity"),
                )
            if not 0 <= issue.confidence <= 1:
                fail(
                    info,
                    "invalid_issue",
                    "semantic",
                    "invalid_confidence_range",
                    (*prefix, "confidence"),
                )
            for key in ("title", "explanation"):
                if not getattr(issue, key).strip():
                    fail(
                        info,
                        "invalid_issue",
                        "semantic",
                        "empty_description",
                        (*prefix, key),
                    )
            if issue.filename is not None and issue.filename not in files:
                fail(
                    info,
                    "unknown_file",
                    "semantic",
                    "unknown_file",
                    (*prefix, "filename"),
                )
        for i, name in enumerate(review.risky_files):
            if name not in files:
                fail(
                    info, "unknown_file", "semantic", "unknown_file", ("risky_files", i)
                )
        return review, []
    if not isinstance(children, list):
        fail(
            info,
            "invalid_structure",
            "schema",
            "invalid_field_type" if "findings" in data else "missing_required_field",
            ("findings",),
        )
    if len(children) > MAX_ITEMS:
        fail(info, "invalid_fields", "schema", "item_limit_exceeded", ("findings",))
    valid = []
    rejected = []
    problems: list[dict[str, Any]] = []
    total = 0
    for i, raw in enumerate(children):
        remaining = MAX_DIAGNOSTICS - len(problems)
        try:
            finding = (
                ContractFinding.model_validate(raw, strict=True)
                if canonical
                else InlineReviewFinding.model_validate(raw, strict=True)
            )
        except ValidationError as exc:
            total += exc.error_count()
            if remaining:
                problems.extend(candidate_errors(exc, i, raw, remaining))
            rejected.append("invalid_fields")
            continue
        errors = inline_problems(finding, raw, files, categories)
        if not errors:
            valid.append(finding)
            continue
        rejected.append(errors[0][0])
        total += len(errors)
        for reason, key in errors[:remaining]:
            category = {
                "severity": "invalid_enum_value",
                "confidence": "invalid_confidence_range",
                "category": "invalid_enum_value",
            }.get(reason, reason)
            problems.append(
                candidate_issue(i, raw, key, "semantic", category, len(errors))
            )
    if problems:
        for problem in problems:
            problem.update(
                total_error_count=total, diagnostics_truncated=total > len(problems)
            )
        info.update(
            rejected_items=problems,
            error_count=total,
            diagnostics_truncated=total > len(problems),
        )
        if not valid:
            info.update(
                {k: problems[0][k] for k in ("stage", "category", "field_path")}
            )
            raise AIError("invalid_fields")
    return InlineReviewResult(findings=valid), rejected


def inline_problems(
    finding: InlineReviewFinding, raw: dict, files: set[str], categories: list[str]
) -> list[tuple[str, str]]:
    # Never let ignored legacy extras override or contradict canonical properties.
    errors = [
        ("unexpected_field", key)
        for key in (
            "description",
            "suggestion",
            "suggested_fix",
            "file",
            "path",
            "line_number",
            "code",
            "priority",
        )
        if key in raw
    ]
    if finding.filename not in files:
        errors.append(("unknown_file", "filename"))
    if finding.line < 1:
        errors.append(("invalid_line", "line"))
    if "category" not in raw or finding.category not in categories:
        errors.append(("category", "category"))
    if finding.severity not in LEVELS:
        errors.append(("severity", "severity"))
    if not 0 <= finding.confidence <= 1:
        errors.append(("confidence", "confidence"))
    for key in ("title", "explanation"):
        if not getattr(finding, key).strip():
            errors.append(("empty_description", key))
    if len(
        finding.suggested_improvement.split()
    ) < 2 or finding.suggested_improvement.strip().casefold() in {
        "fix it",
        "do better",
    }:
        errors.append(("not_actionable", "suggested_improvement"))
    return errors


def duplicate(a: InlineReviewFinding, b: InlineReviewFinding, threshold: float) -> bool:
    if (a.filename, a.line) != (b.filename, b.line):
        return False
    left, right = (" ".join(f.title.casefold().split()) for f in (a, b))
    return left == right or (
        a.category == b.category
        and SequenceMatcher(None, left[:300], right[:300]).ratio() >= threshold
    )


_CURRENCY = re.compile(
    r"(?i)(?:\b(?:Rs\.?|INR|USD|EUR|GBP)|[$\u20b9\u20ac\u00a3])(?=\s*\d)"
)


def summary_warnings(review: PRSummaryReview, prompt: str) -> list[str]:
    """Advisory only. Mixed units can be legitimate, for example in conversions."""

    def markers(text: str) -> set[str]:
        return {m.casefold().rstrip(".") for m in _CURRENCY.findall(text)}

    output = markers(
        " ".join(
            [
                review.summary,
                *review.suggested_tests,
                *(issue.title + " " + issue.explanation for issue in review.top_issues),
            ]
        )
    )
    warnings = []
    if len(output) > 1:
        warnings.append("mixed_currency_markers")
    if output - markers(prompt):
        warnings.append("currency_marker_absent_from_input")
    return warnings
