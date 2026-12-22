import json
from unittest.mock import AsyncMock

import httpx
import pytest
from test_ai import ITEM, SUMMARY, fake
from test_nim import MODEL

from app.ai.budget import SEPARATOR
from app.ai.providers import AIError, Response
from app.ai.structured import MAX_DIAGNOSTICS
from app.ai.validation import parse
from app.core.config import Settings
from app.review.llm_reviewer import LLMReviewer
from app.review.prompt_builder import (
    COMPACT_VERSION,
    INLINE_FINDINGS_SYSTEM_PROMPT,
    build_inline_findings_prompt,
)
from app.schemas.review import ContractFinding
from evaluation.benchmark.__main__ import isolated, options, run
from evaluation.benchmark.pipeline import review
from evaluation.benchmark.scoring import summarize

VALID = dict(ITEM, evidence="return items[0]")


def invalid(items, canonical=True):
    info = {}
    with pytest.raises(AIError, match="invalid_fields"):
        parse(
            Response(
                content=json.dumps({"findings": items}), provider="test", model="v1"
            ),
            True,
            {"a.py"},
            ["correctness"],
            info,
            canonical=canonical,
        )
    return info


@pytest.mark.parametrize("canonical", [True, False])
def test_all_errors(canonical):
    # The second missing property is deliberately synthetic.
    bad = {k: v for k, v in VALID.items() if k not in ("explanation", "confidence")}
    info = invalid([bad, bad], canonical)
    assert info["error_count"] == 4 and not info["diagnostics_truncated"]
    errors = info["rejected_items"]
    assert len(errors) == 4
    assert {e["field_path"] for e in errors} == {
        f"$.findings[{i}].{k}" for i in (0, 1) for k in ("confidence", "explanation")
    }
    for e in errors:
        assert e["candidate_index"] in (0, 1) and e["actual_type"] == "missing"
        assert e["expected_type"] == (
            "number" if e["field_path"].endswith("confidence") else "string"
        )
        assert e["stage"] == "schema" and e["category"] == "missing_required_field"
        assert (
            e["total_error_count"] == 4
            and e["error_count"] == 2
            and not e["diagnostics_truncated"]
        )


def test_diagnostic_cap():
    info = invalid([{}] * 10)
    assert (
        info["error_count"] == 10 * len(ContractFinding.model_fields)
        and info["diagnostics_truncated"]
    )
    assert len(info["rejected_items"]) == MAX_DIAGNOSTICS
    assert all(d["diagnostics_truncated"] for d in info["rejected_items"])
    info = invalid(
        [
            dict(
                VALID,
                confidence="0.9",
                line="1",
                **{"sensitive-key": "sensitive-value"},
            )
        ]
    )
    assert info["error_count"] == 3 and "sensitive" not in json.dumps(info)
    assert all(d["actual_type"] == "string" for d in info["rejected_items"])


@pytest.mark.parametrize(
    "field,alias",
    [
        ("explanation", "description"),
        ("suggested_improvement", "suggestion"),
        ("suggested_improvement", "suggested_fix"),
        ("filename", "file"),
        ("filename", "path"),
        ("line", "line_number"),
        ("evidence", "code"),
        ("severity", "priority"),
    ],
)
def test_no_aliases(field, alias):
    bad = dict(VALID)
    bad[alias] = bad.pop(field)
    errors = invalid([bad])["rejected_items"]
    assert {e["category"] for e in errors} == {
        "missing_required_field",
        "unexpected_field",
    }
    assert (
        invalid([dict(VALID, **{alias: "private"})])["category"] == "unexpected_field"
    )


@pytest.mark.asyncio
async def test_serialized_compact_contract(monkeypatch):
    bodies = []

    async def send(self, request, **kwargs):
        bodies.append(json.loads(request.content))
        return httpx.Response(
            200,
            request=request,
            json=dict(
                id="fixture",
                object="chat.completion",
                created=1,
                model=MODEL,
                choices=[
                    dict(
                        index=0,
                        message=dict(role="assistant", content='{"findings":[]}'),
                        finish_reason="stop",
                    )
                ],
            ),
        )

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    s = Settings(
        _env_file=None,
        nim_api_key="fixture",
        ai_routes=[dict(provider="nim", model=MODEL, enable_thinking=False)],
        ai_prompt_version=COMPACT_VERSION,
    )
    model = LLMReviewer(s)
    chunk = dict(
        filename="a.py",
        changed_lines=[21],
        patch="@@ -0,0 +21 @@\n+return items[0]",
        context={"language": "Python"},
    )
    prompt = build_inline_findings_prompt(chunk)
    for version in (COMPACT_VERSION, "quality-2.2", COMPACT_VERSION):
        s.ai_prompt_version = version
        s.ai_cache_entries = 8
        await model.generate_inline_findings(
            INLINE_FINDINGS_SYSTEM_PROMPT, prompt, repository="org/contract"
        )
    assert len(bodies) == 2
    body = bodies[0]
    assert body["response_format"] == {"type": "json_object"} and body[
        "chat_template_kwargs"
    ] == {"enable_thinking": False}
    system, user = (m["content"] for m in body["messages"])
    assert "$defs" not in system + user and "$ref" not in system + user
    assert "$defs" in bodies[1]["messages"][1]["content"]
    assert json.loads(user.split(SEPARATOR)[1])["review_chunk"] == chunk
    example = json.loads(system.split("values as evidence: ")[1].splitlines()[0])
    (item,) = example["findings"]
    assert set(item) == set(ContractFinding.model_fields)
    assert all(f.is_required() for f in ContractFinding.model_fields.values())
    assert ContractFinding.model_validate(item, strict=True).line == 12
    assert "file-global RIGHT" in system and "numeric confidence" in system


@pytest.mark.asyncio
async def test_partial_benchmark(tmp_path):
    args = options().parse_args(
        [
            "--mode",
            "mock",
            "--run-id",
            "contract",
            "--prompt-version",
            COMPACT_VERSION,
            "--dry-run",
        ]
    )
    plan = await run(args)
    config = plan["configurations"][0]
    settings = isolated(config, plan)
    provider = fake("mock")
    provider.complete = AsyncMock(
        side_effect=[
            Response(provider="mock", model="fixture", content=x)
            for x in [SUMMARY, '{"findings":[{}]}']
        ]
    )
    row = await review(
        dict(input_diff={"a.py": "@@ -0,0 +1 @@\n+pass"}, supporting_context={}),
        config,
        settings,
        tmp_path,
        provider,
    )
    assert row["status"] == "partial" and row["error"] == "invalid_fields"
    m = summarize([row])
    assert (
        m["partial"] == 1
        and m["scored"] == m["successful"] == m["skipped"] == m["failed"] == 0
    )
    assert m["cases"]["fpr"] is None
    assert m["calls"] == 2 and m["failed_calls"] == 1


def test_missing_evidence_and_conflicting_legacy_fields():
    item = dict(VALID)
    del item["evidence"]
    diagnostic = invalid([item])
    assert diagnostic["field_path"] == "$.findings[0].evidence"
    assert diagnostic["category"] == "missing_required_field"
    assert (
        invalid([dict(VALID, description="private")], canonical=False)["category"]
        == "unexpected_field"
    )
