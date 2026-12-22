import json
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from openai import BadRequestError
from openai.resources.chat.completions import AsyncCompletions
from pydantic import ValidationError
from test_ai import ITEM, PRICE, SUMMARY

from app.ai.budget import SEPARATOR
from app.ai.config import Route
from app.ai.metrics import aggregate
from app.ai.providers import AIError, Chat, Usage
from app.core.config import Settings, get_settings
from app.review.llm_reviewer import LLMReviewer
from evaluation.benchmark.__main__ import isolated, options, run
from evaluation.benchmark.corpus import digest
from evaluation.benchmark.pipeline import review
from evaluation.evaluate import accounted_usage

pytestmark = pytest.mark.asyncio
MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
CLEAN = '{"findings":[]}'
OLD = dict(prompt_tokens=10, completion_tokens=5, total_tokens=15)


def route(setting=None):
    return Route(provider="nim", model=MODEL, price=PRICE, enable_thinking=setting)


def completion(content=CLEAN, reason="stop", count=0):
    return SimpleNamespace(
        model=MODEL,
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=content, reasoning_content="private trace"
                ),
                finish_reason=reason,
            )
        ],
        usage=SimpleNamespace(
            **OLD, completion_tokens_details=SimpleNamespace(reasoning_tokens=count)
        ),
    )


def reviewer(call, shared=False):
    settings = Settings.model_construct(
        ai_routes=[route(False)],
        ai_cache_entries=20,
        ai_cache_epoch=uuid4().hex,
        shared_cache=shared,
        redis_url=os.getenv("TEST_REDIS", ""),
    )
    adapter = Chat("nim", "fixture", "https://fixture.invalid/v1")
    adapter.client.chat.completions.create = call
    return LLMReviewer(settings, {"nim": adapter})


async def test_route_compatibility(monkeypatch):
    monkeypatch.setenv(
        "AI_ROUTES",
        json.dumps(
            [
                dict(
                    provider="nim",
                    model=MODEL,
                    context=32768,
                    min_bytes=0,
                    enable_thinking=False,
                )
            ]
        ),
    )
    assert Settings(_env_file=None).ai_routes[0].enable_thinking is False
    assert Route(provider="nim", model=MODEL).enable_thinking is None
    for name in ("openai", "anthropic", "ollama"):
        with pytest.raises(ValidationError, match="enable_thinking"):
            Route(provider=name, model=MODEL, enable_thinking=False)
    for value in ("false", 0, {}, 1):
        with pytest.raises(ValidationError):
            Route.model_validate(
                dict(provider="nim", model=MODEL, enable_thinking=value)
            )
    with pytest.raises(ValidationError):
        Route.model_validate(dict(provider="nim", model=MODEL, extra_body={}))


@pytest.mark.parametrize(
    "shared", [False] + ([True] if os.getenv("TEST_REDIS") else [])
)
async def test_thinking_cache(shared):
    call = AsyncMock(return_value=completion())
    model = reviewer(call, shared)
    events = []

    async def predict(repo="org/one"):
        value = await model.generate_inline_findings(
            "rules", "enable_thinking=true", repository=repo, events=events
        )
        assert value["result"].findings == []

    for setting in (None, True, False):
        model.settings.ai_routes = [route(setting)]
        await predict()
        args = call.await_args.kwargs
        if setting is None:
            assert "extra_body" not in args
        else:
            assert args["extra_body"] == {
                "chat_template_kwargs": {"enable_thinking": setting}
            }
        await predict()
        assert [e["cache"] for e in events[-2:]] == ["miss", "hit"]
    await predict("org/two")
    model.settings.ai_cache_epoch = uuid4().hex
    await predict()
    assert call.await_count == 5
    assert aggregate(events)["usage"] == dict(
        prompt_tokens=50, completion_tokens=25, total_tokens=75, reasoning_tokens=0
    )
    assert "private trace" not in json.dumps(events)


@pytest.mark.parametrize(
    "reason,content,error",
    [
        ("length", "", "output_token_limit"),
        ("stop", "   ", "empty_response"),
        ("content_filter", CLEAN, "incomplete_response"),
        ("stop", "{", "invalid_json_or_schema"),
        (None, None, "empty_choices"),
    ],
)
async def test_failed_generation(reason, content, error):
    result = completion(content, reason, 3)
    if content is None:
        result.choices = []
    call = AsyncMock(side_effect=[result, completion()])
    model = reviewer(call)
    events = []
    with pytest.raises(AIError, match=error):
        await model.generate_inline_findings(
            "rules", "data", repository="org/one", events=events
        )
    assert len(events) == 1 and events[0]["finish_reason"] == reason
    assert aggregate(events)["usage"] == dict(**OLD, reasoning_tokens=3)
    assert aggregate(events)["cost"] == 20 / 1_000_000
    await model.generate_inline_findings(
        "rules", "data", repository="org/one", events=events
    )
    assert call.await_count == 2 and events[-1]["cache"] == "miss"


async def test_unknown_and_bad_request():
    missing = completion()
    missing.usage = None
    error = BadRequestError(
        "private trace",
        response=httpx.Response(
            400, request=httpx.Request("POST", "https://fixture.invalid")
        ),
        body=None,
    )
    call = AsyncMock(side_effect=[missing, error])
    model = reviewer(call)
    events = []
    await model.generate_inline_findings("rules", "data", events=events)
    assert events[0]["estimated_tokens"] and events[0]["usage"] is None
    with pytest.raises(AIError, match="provider_bad_request"):
        await model.generate_inline_findings("rules", "data", events=events)
    assert call.await_count == 2 and "private trace" not in json.dumps(events)
    old = dict(called=True, usage=OLD, cache="off")
    assert (
        aggregate([old])["usage"] == accounted_usage([old]) == Usage(**OLD).model_dump()
    )
    assert (
        aggregate([old, dict(old, usage=dict(**OLD, reasoning_tokens=0))])["usage"][
            "reasoning_tokens"
        ]
        is None
    )


async def test_nim_benchmark(monkeypatch, tmp_path, capsys):
    call = AsyncMock(side_effect=[completion(SUMMARY), completion()])
    monkeypatch.setattr(AsyncCompletions, "create", call)
    source = get_settings()
    monkeypatch.setattr(source, "ai_routes", [route(False)])
    monkeypatch.setattr(source, "nim_api_key", "fixture")
    args = options().parse_args(
        [
            "--mode",
            "live",
            "--provider",
            "nim",
            "--model",
            MODEL,
            "--dataset",
            "smoke",
            "--limit",
            "1",
            "--run-id",
            "plan",
            "--output",
            str(tmp_path),
            "--dry-run",
            "--max-cost",
            "1",
        ]
    )
    plan = await run(args)
    assert (
        json.loads(capsys.readouterr().out)["configurations"][0]["enable_thinking"]
        is False
    )
    config = plan["configurations"][0]
    settings = isolated(config, plan)
    assert settings.ai_routes[0].enable_thinking is False
    args.dry_run = False
    with pytest.raises(ValueError, match="authorization"):
        await run(args)
    call.assert_not_awaited()
    args.authorize_inference = True
    await run(args)
    report = json.loads((tmp_path / "plan" / "report.json").read_text(encoding="utf8"))
    assert report["plan"]["fingerprint"] == digest(plan)
    assert report["metrics"]["live"]["tokens"]["reasoning_tokens"] == 0
    assert report["rows"][0]["status"] == "success"
    assert len(report["rows"][0]["requests"]) == 2
    assert call.await_count == 2
    for request in call.await_args_list:
        assert request.kwargs["extra_body"] == {
            "chat_template_kwargs": {"enable_thinking": False}
        }
    args.resume = True
    await run(args)
    assert call.await_count == 2
    monkeypatch.setattr(source, "ai_routes", [route(True)])
    with pytest.raises(ValueError, match="Incompatible run"):
        await run(args)
    args.max_cost = 0
    with pytest.raises(ValueError, match="budget"):
        await run(args)


async def test_nim_coordinates(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "nim_api_key", "fixture")
    config = dict(
        provider="nim",
        model=MODEL,
        context=32768,
        price=None,
        enable_thinking=False,
        cache="off",
        retrieval=True,
        validation=True,
        dedup=True,
        queue=False,
    )
    settings = isolated(config, dict(timeout=45))
    evidence = "    return sum(xs) / len(xs)"
    patch = f"@@ -0,0 +1,6 @@\n+\n+def mean(xs):\n+{evidence}\n+\n+def average(xs):\n+{evidence}"
    data = dict(input_diff={"a.py": patch}, supporting_context={})
    findings = [dict(ITEM, line=n, evidence=evidence) for n in (3, 6, 4, 2, 99)]
    sent = []

    async def send(self, request, **kwargs):
        sent.append(json.loads(request.content))
        content = SUMMARY if len(sent) == 1 else json.dumps(dict(findings=findings))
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
                        message=dict(
                            role="assistant",
                            content=content,
                            reasoning_content="private trace",
                        ),
                        finish_reason="stop",
                    )
                ],
                usage=dict(**OLD, completion_tokens_details=dict(reasoning_tokens=0)),
            ),
        )

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    row = await review(data, config, settings, tmp_path)
    assert row["status"] == "success"
    assert [body["temperature"] for body in sent] == [0.2, 0.1]
    for body in sent:
        assert body["chat_template_kwargs"] == {"enable_thinking": False}
        assert body["model"] == MODEL and body["max_tokens"] == 1500
        assert body["response_format"] == {"type": "json_object"}
    system, user = sent[1]["messages"]
    assert "RIGHT line numbers" in system["content"]
    intro, raw = user["content"].split(SEPARATOR)
    schema = json.loads(raw)["output_schema"]
    assert schema["properties"]["findings"]["type"] == "array"
    assert (
        schema["$defs"]["InlineReviewFinding"]["properties"]["line"]["type"]
        == "integer"
    )
    chunk = json.loads(raw)["review_chunk"]
    assert (
        intro.strip()
        and chunk["patch"] == patch
        and chunk["changed_lines"] == list(range(1, 7))
    )
    assert sorted(p["line"] for p in row["predictions"]) == [3, 6]
    assert sorted(row["rejections"]) == [
        "evidence_mismatch",
        "evidence_mismatch",
        "outside_changed_lines",
    ]
    assert len(row["requests"]) == 2 and "private trace" not in json.dumps(row)
    for event in row["requests"]:
        assert event["finish_reason"] == "stop" and event["enable_thinking"] is False
        assert event["usage"] == dict(**OLD, reasoning_tokens=0)
