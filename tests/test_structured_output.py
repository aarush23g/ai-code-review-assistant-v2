import json
from unittest.mock import AsyncMock

import httpx
import pytest
from openai import APIConnectionError, AuthenticationError, BadRequestError
from test_ai import ITEM, SUMMARY, fake, reviewer
from test_nim import completion
from test_nim import reviewer as nim_reviewer

from app.ai.budget import SEPARATOR
from app.ai.providers import AIError, Response
from app.ai.validation import parse
from app.review.prompt_builder import SYSTEM_PROMPT, build_pr_summary_review_prompt
from evaluation.benchmark.scoring import summarize

ISSUE = dict(
    severity="low", title="Title", filename=None, explanation="Detail", confidence=0.5
)
BASE = json.loads(SUMMARY)
FENCE = "\x60" * 3


def validate(text, info, inline=False):
    return parse(
        Response(provider="fixture", model="test", content=text),
        inline,
        {"a.py"},
        ["correctness"],
        info,
    )


@pytest.mark.parametrize(
    "text,category",
    [
        (" ", "empty_response"),
        ("null", "unexpected_root_type"),
        ("[]", "unexpected_root_type"),
        ("{", "truncated_json"),
        ('{"summary":"partial', "truncated_json"),
        (r'{"summary":"\q"}', "malformed_json"),
        ("prefix " + SUMMARY, "malformed_json"),
        (SUMMARY + " post", "trailing_content"),
        (SUMMARY + SUMMARY, "trailing_content"),
        ('{"summary":"first","summary":"second"}', "duplicate_key"),
        ('{"summary":NaN}', "invalid_constant"),
        (
            FENCE
            + "json\n"
            + SUMMARY
            + "\n"
            + FENCE
            + "\n"
            + FENCE
            + "\n"
            + SUMMARY
            + "\n"
            + FENCE,
            "trailing_content",
        ),
        ("{}", "missing_required_field"),
        (json.dumps(dict(BASE, top_issues=None)), "invalid_field_type"),
        (json.dumps(dict(BASE, summary="a" * 32769)), "field_length_exceeded"),
        (json.dumps(dict(BASE, top_issues=[ISSUE] * 1025)), "item_limit_exceeded"),
        (
            json.dumps(dict(BASE, suggested_tests=[{"private-key": "secret"}])),
            "invalid_field_type",
        ),
        (json.dumps(dict(BASE, risky_files="a.py")), "invalid_field_type"),
        (
            json.dumps(dict(BASE, top_issues=[dict(ISSUE, severity="urgent")])),
            "invalid_enum_value",
        ),
        (
            json.dumps(dict(BASE, top_issues=[dict(ISSUE, confidence=True)])),
            "invalid_field_type",
        ),
        (
            json.dumps(dict(BASE, top_issues=[dict(ISSUE, confidence=-0.1)])),
            "invalid_confidence_range",
        ),
        (
            json.dumps(dict(BASE, top_issues=[dict(ISSUE, confidence=1.01)])),
            "invalid_confidence_range",
        ),
    ],
    ids=lambda v: "payload" if len(v) > 100 else None,
)
def test_invalid_document(text, category):
    info = {}
    with pytest.raises(AIError):
        validate(text, info)
    assert info["category"] == category and info["error_count"] >= 1
    assert info["field_path"].startswith("$")
    assert info["response_chars"] == len(text)
    assert "private-key" not in json.dumps(info) and "secret" not in json.dumps(info)
    if category in ("malformed_json", "truncated_json", "trailing_content"):
        assert info["position"] >= 0 and not info["json_parsed"]
    if category in ("invalid_constant", "duplicate_key"):
        assert not info["json_parsed"]
    if text == "{}":
        assert info["error_count"] == 4


@pytest.mark.parametrize("inline", [True, False])
def test_normalization(inline):
    payload = {"findings": []} if inline else BASE
    info = {}
    text = " \ufeff" + FENCE + "json\r\n" + json.dumps(payload) + "\r\n" + FENCE + " "
    value, rejected = validate(text, info, inline)
    assert not rejected and value.model_dump() == payload
    assert (
        info["normalization"] == ["whitespace", "bom", "json_fence"]
        and info["json_parsed"]
    )
    invalid = (
        {"findings": [dict(ITEM, confidence=2)]} if inline else dict(BASE, summary=None)
    )
    with pytest.raises(AIError):
        validate(FENCE + "\n" + json.dumps(invalid) + "\n" + FENCE, {}, inline)


def test_unexpected_keys_and_inline_error():
    info = {}
    review, _ = validate(
        json.dumps(
            dict(BASE, top_issues=[dict(ISSUE, secret="hidden")], other="extra")
        ),
        info,
    )
    assert (
        info["ignored_unexpected_fields"] == 2
        and "hidden" not in review.model_dump_json()
    )
    assert "secret" not in json.dumps(info)
    info = {}
    with pytest.raises(AIError):
        validate(json.dumps({"findings": [dict(ITEM, severity="unsafe")]}), info, True)
    assert (
        info["field_path"] == "$.findings[0].severity"
        and info["category"] == "invalid_enum_value"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("version", ["quality-2.0", "quality-2.1", "quality-2.2"])
async def test_prompt_contract(version):
    provider = fake()
    model = reviewer(provider, ai_prompt_version=version)
    user = build_pr_summary_review_prompt(
        dict(
            pull_request=dict(number=1, title="Fixture", state="open"), review_chunks=[]
        )
    )
    await model.generate_pr_summary_review(SYSTEM_PROMPT, user)
    req = provider.complete.await_args.args[0]
    schema = json.loads(req.user.split(SEPARATOR)[1])["output_schema"]
    if version == "quality-2.2":
        assert set(schema["required"]) == set(BASE)
        assert schema["properties"]["suggested_tests"]["items"]["type"] == "string"
        fields = schema["$defs"]["TopIssue"]["properties"]
        assert fields["confidence"] == dict(type="number", minimum=0, maximum=1)
        assert fields["severity"]["enum"] == ["low", "medium", "high"]
        assert "Never return the schema itself" in req.system
    else:
        assert schema["top_issues"][0]["confidence"] == "float between 0 and 1"
        assert "Never return the schema itself" not in req.system


@pytest.mark.asyncio
async def test_provider_error_classification():
    req = httpx.Request("POST", "https://fixture.invalid")
    for error, code in [
        (APIConnectionError(request=req), "provider_connection"),
        (
            AuthenticationError(
                "sensitive", response=httpx.Response(401, request=req), body=None
            ),
            "provider_authentication",
        ),
        (
            BadRequestError(
                "sensitive",
                response=httpx.Response(400, request=req),
                body={"param": "response_format"},
            ),
            "unsupported_response_format",
        ),
    ]:
        events = []
        with pytest.raises(AIError, match=code):
            await nim_reviewer(AsyncMock(side_effect=error)).generate_pr_summary_review(
                "rules", "test", events=events
            )
        assert len(events) == 1 and "sensitive" not in json.dumps(events)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "content,category",
    [(None, "empty_response"), (["secret"], "unsupported_response_format")],
)
async def test_invalid_content(content, category):
    events = []
    with pytest.raises(AIError):
        await nim_reviewer(
            AsyncMock(return_value=completion(content))
        ).generate_pr_summary_review("rules", "test", events=events)
    assert events[0]["validation"]["category"] == category
    assert events[0]["usage"]["total_tokens"] == 15
    assert "secret" not in json.dumps(events)
    result = summarize(
        [dict(status="failed", error=events[0]["error"], requests=events)]
    )
    assert result["scored"] == 0 and result["invalid_output_rate"] == 1
