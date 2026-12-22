"""Strict single-document decoding and value-free validation diagnostics."""

import json
import re
from typing import Any, NoReturn

from pydantic import ValidationError

from app.ai.providers import AIError, Response
from app.schemas.review import (
    InlineReviewFinding,
    InlineReviewResult,
    PRSummaryReview,
    TopIssue,
)

FIELDS = frozenset(
    name
    for model in (InlineReviewFinding, InlineReviewResult, PRSummaryReview, TopIssue)
    for name in model.model_fields
)
FENCE = re.compile(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n[ \t]*```", re.I | re.S)


def field_path(location: tuple[Any, ...]) -> str:
    return "$" + "".join(
        f"[{v}]" if isinstance(v, int) else "." + (v if v in FIELDS else "?")
        for v in location
    )


def fail(
    info: dict[str, Any],
    code: str,
    stage: str,
    category: str,
    location: tuple[Any, ...] = (),
    count: int = 1,
) -> NoReturn:
    info.update(
        stage=stage,
        category=category,
        field_path=field_path(location),
        error_count=count,
    )
    raise AIError(code) from None


def schema_issue(exc: ValidationError) -> dict[str, Any]:
    first = exc.errors(include_input=False, include_context=False, include_url=False)[0]
    return dict(
        stage="schema",
        category=schema_category(first["type"]),
        field_path=field_path(first["loc"]),
        error_count=exc.error_count(),
    )


def schema_category(kind: str) -> str:
    return {
        "string_pattern_mismatch": "empty_description",
        "missing": "missing_required_field",
        "string_too_long": "field_length_exceeded",
        "too_long": "item_limit_exceeded",
        "extra_forbidden": "unexpected_field",
        "literal_error": "invalid_enum_value",
    }.get(
        kind,
        "invalid_field_type" if kind.endswith("_type") else "schema_validation_failed",
    )


MAX_DIAGNOSTICS = 32


def json_type(value: Any) -> str:
    return {
        str: "string",
        list: "array",
        dict: "object",
        int: "integer",
        float: "number",
        bool: "boolean",
        type(None): "null",
    }.get(type(value), "unknown")


def candidate_issue(
    index: int, raw: Any, key: str, stage: str, category: str, count: int
) -> dict[str, Any]:
    # Neither the offending object nor arbitrary property names enter telemetry.
    known = key in InlineReviewFinding.model_fields
    path = field_path(("findings", index))
    expected = "object"
    actual = json_type(raw)
    if key:
        path += "." + key if known else ".?"
        expected = (
            {"line": "integer", "confidence": "number"}.get(key, "string")
            if known
            else "not_allowed"
        )
        actual = (
            json_type(raw[key]) if isinstance(raw, dict) and key in raw else "missing"
        )
    return dict(
        candidate_index=index,
        stage=stage,
        category=category,
        field_path=path,
        expected_type=expected,
        actual_type=actual,
        error_count=count,
    )


def candidate_errors(
    exc: ValidationError, index: int, raw: Any, limit: int
) -> list[dict[str, Any]]:
    issues = []
    for error in exc.errors(
        include_input=False, include_context=False, include_url=False
    )[:limit]:
        key = str(error["loc"][0]) if error["loc"] else ""
        kind = error["type"]
        category = schema_category(kind)
        if kind in ("greater_than_equal", "less_than_equal"):
            category = (
                "invalid_confidence_range" if key == "confidence" else "invalid_line"
            )
        if key == "evidence" and kind == "string_pattern_mismatch":
            category = "empty_evidence"
        issues.append(
            candidate_issue(index, raw, key, "schema", category, exc.error_count())
        )
    return issues


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_key")
        result[key] = value
    return result


def invalid_constant(_: str) -> NoReturn:
    raise ValueError("invalid_constant")


def decode_object(response: Response, info: dict[str, Any]) -> dict[str, Any]:
    changes: list[str] = []
    info.update(
        response_chars=len(response.content), json_parsed=False, normalization=changes
    )
    if response.empty_choices:
        fail(info, "empty_choices", "completion", "empty_choices")
    if response.finish_reason in ("length", "max_tokens"):
        fail(info, "output_token_limit", "completion", "output_token_limit")
    if response.partial:
        fail(info, "incomplete_response", "completion", "incomplete_response")
    if response.unsupported_content:
        fail(info, "invalid_structure", "completion", "unsupported_response_format")
    text = response.content.strip(" \t\r\n")
    if text != response.content:
        changes.append("whitespace")
    if text.startswith("\ufeff"):
        text = text[1:].strip(" \t\r\n")
        changes.append("bom")
    if not text:
        fail(info, "empty_response", "completion", "empty_response")
    if match := FENCE.fullmatch(text):
        text = match[1]
        changes.append("json_fence")
    code = "invalid_json_or_schema"
    try:
        data = json.loads(
            text, object_pairs_hook=unique_object, parse_constant=invalid_constant
        )
    except json.JSONDecodeError as exc:
        info.update(position=exc.pos, line=exc.lineno, column=exc.colno)
        if exc.msg == "Extra data":
            reason = "trailing_content"
        elif exc.pos == len(text) or exc.msg.startswith("Unterminated string"):
            reason = "truncated_json"
        else:
            reason = "malformed_json"
        fail(info, code, "json", reason)
    except (ValueError, RecursionError) as exc:
        fail(
            info,
            code,
            "json",
            (
                str(exc)
                if str(exc) in ("duplicate_key", "invalid_constant")
                else "malformed_json"
            ),
        )
    info["json_parsed"] = True
    if not isinstance(data, dict):
        fail(info, "invalid_structure", "schema", "unexpected_root_type")
    return data
