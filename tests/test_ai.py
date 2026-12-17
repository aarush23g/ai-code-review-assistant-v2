import asyncio
import json
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from pydantic import ValidationError

from app.ai.budget import bound, fit
from app.ai.cache import cache
from app.ai.config import Price, Route
from app.ai.metrics import aggregate
from app.ai.providers import AIError, Chat, Request, Response, Usage, registry
from app.ai.retrieval import candidates, rank
from app.ai.validation import duplicate, parse
from app.core.config import Settings
from app.review.llm_reviewer import LLMReviewer
from app.review.prompt_builder import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_inline_findings_prompt,
    build_pr_summary_review_prompt,
)
from app.schemas.review import InlineReviewFinding

SUMMARY = json.dumps(
    dict(summary="No issues", top_issues=[], risky_files=[], suggested_tests=[])
)
COUNT = Usage(prompt_tokens=10, completion_tokens=5, total_tokens=15)
PRICE = Price(
    input_per_million=1,
    output_per_million=2,
    currency="USD",
    source="test only",
    effective=date(2026, 1, 1),
)
CHUNK = {
    "filename": "a.py",
    "patch": "@@ -0,0 +1 @@\n+return total()",
    "changed_lines": [1],
    "context": {"language": "Python"},
}
ITEM = dict(
    line=1,
    filename="a.py",
    severity="high",
    category="correctness",
    confidence=0.9,
    title="Missing check",
    explanation="Empty list crashes",
    suggested_improvement="Check length before division",
)


def settings(**kwargs):
    return Settings(_env_file=None, **kwargs)


def fake(name="test", content=SUMMARY):
    return SimpleNamespace(
        available=lambda: True,
        complete=AsyncMock(
            return_value=Response(
                provider=name, model="v1", content=content, usage=COUNT
            )
        ),
    )


def reviewer(provider, **kwargs):
    return LLMReviewer(
        settings(ai_routes=[Route(provider="test", model="v1", price=PRICE)], **kwargs),
        {"test": provider},
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["openai", "nim", "anthropic", "ollama"])
async def test_contract(name, monkeypatch):
    s = settings(
        openai_api_key="fixture",
        nim_api_key="fixture",
        anthropic_api_key="fixture",
        ollama_url="http://localhost:11434/api/chat",
    )
    providers = registry(s, Chat("openai", "fixture", None))
    adapter = providers[name]

    def handler(request):
        body = json.loads(request.content)
        assert "enable_thinking" not in json.dumps(body) and "extra_body" not in body
        if name == "anthropic":
            assert body["system"] == "rules" and body["max_tokens"] == 50
            result = dict(
                model="v1",
                content=[dict(type="text", text=SUMMARY)],
                stop_reason="end_turn",
                usage=dict(input_tokens=10, output_tokens=5),
            )
        else:
            assert body["options"]["num_predict"] == 50 and not body["stream"]
            result = dict(
                model="v1",
                message=dict(content=SUMMARY),
                done=True,
                prompt_eval_count=10,
                eval_count=5,
            )
        return httpx.Response(200, json=result)

    if isinstance(adapter, Chat):
        call = AsyncMock(
            return_value=SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content=SUMMARY), finish_reason="stop"
                    )
                ],
                model="v1",
                usage=COUNT,
            )
        )
        monkeypatch.setattr(adapter.client.chat.completions, "create", call)
    else:
        original = httpx.AsyncClient
        monkeypatch.setattr(
            httpx,
            "AsyncClient",
            lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs),
        )
    result = await adapter.complete(
        Request(
            model="v1", system="rules", user="input", max_output=50, temperature=0.1
        )
    )
    if isinstance(adapter, Chat):
        assert "extra_body" not in call.await_args.kwargs
    assert (
        result.usage == COUNT
        and result.provider == name
        and result.content == SUMMARY
        and not result.partial
    )


@pytest.mark.asyncio
async def test_routing():
    routes = [
        Route(provider="absent", model="off"),
        Route(provider="test", model="python", languages=["Python"], min_bytes=5),
        Route(provider="test", model="other", price=PRICE, expected_ms=50),
    ]
    s = settings(ai_routes=routes)
    r = LLMReviewer(s, {"test": fake()})
    assert r.routes("a", "abcdef", {"Python"})[0][0].model == "python"
    assert r.routes("a", "x", {"Python"})[0][0].model == "other"
    assert r.routes("a", "abcdef", {"Java"})[0][0].model == "other"
    s.ai_latency_ms = 60
    assert r.routes("a", "abcdef", {"Python"})[0][0].model == "other"
    s.ai_cost_limit = 0
    with pytest.raises(AIError, match="price_limit"):
        r.routes("a", "x", set())
    s.ai_cost_limit = None
    s.ai_latency_ms = None
    s.ai_manual_model = "python"
    assert r.routes("a", "x", set())[0][2] == "manual"
    with pytest.raises(AIError, match="no_available_route"):
        await LLMReviewer(s, {}).generate_pr_summary_review("x", "y")


@pytest.mark.asyncio
async def test_timeout_and_fallback():
    first, second = fake(), fake("second")

    async def slow(req):
        await asyncio.sleep(0.2)

    first.complete.side_effect = slow
    r = reviewer(first, ai_timeout_seconds=0.01)
    r.providers["second"] = second
    r.settings.ai_routes.append(Route(provider="second", model="v1"))
    with pytest.raises(AIError, match="timeout"):
        await r.generate_pr_summary_review("rules", "input")
    second.complete.assert_not_called()
    first.complete.side_effect = RuntimeError("private")
    r.settings.ai_fallback = True
    events = []
    result = await r.generate_pr_summary_review("rules", "input", events=events)
    assert result["provider"] == "second" and events[0]["error"] == "provider_failure"
    assert aggregate(events)["failed_requests"] == 1 and "private" not in str(events)


@pytest.mark.asyncio
async def test_cache_usage(monkeypatch):
    cache.clear()
    clock = [1]
    monkeypatch.setattr("app.ai.cache.monotonic", lambda: clock[0])
    provider = fake()
    r = reviewer(
        provider,
        ai_cache_entries=1,
        ai_cache_seconds=5,
        ai_instructions="Prefer clarity",
    )
    events = []

    async def run(repo="a/b", **kw):
        return await r.generate_pr_summary_review(
            SYSTEM_PROMPT,
            "untrusted",
            repository=repo,
            languages={"Python"},
            events=events,
            **kw,
        )

    await run()
    await run()
    metrics = aggregate(events)
    assert (
        metrics["calls"] == 1 and metrics["cache_hits"] == metrics["cache_misses"] == 1
    )
    assert (
        metrics["cost"] == pytest.approx(0.00002)
        and metrics["usage"] == COUNT.model_dump()
    )
    assert events[0]["duration_ms"] >= 0 and events[0]["price"]["source"] == "test only"
    req = provider.complete.await_args.args[0]
    assert (
        PROMPT_VERSION in req.system
        and "None handling" in req.system
        and "Prefer clarity" in req.system
    )
    assert "untrusted" == req.user
    await run("c/d")
    await run()
    clock[0] += 10
    await run()
    await run(scope="changed")
    await run(scope="changed", bypass=True)
    r.settings.ai_cache_epoch = "2"
    await run(scope="changed")
    assert provider.complete.await_count == 7 and len(cache.items) == 1
    cache.clear()


@pytest.mark.asyncio
async def test_unknown_usage():
    provider = fake()
    provider.complete.return_value.usage = None
    events = []
    await reviewer(provider).generate_pr_summary_review("rules", "data", events=events)
    assert aggregate(events)["cost"] is None and "estimated_tokens" in events[0]
    with pytest.raises(ValidationError):
        Usage(prompt_tokens=10, completion_tokens=1, total_tokens=2)


@pytest.mark.parametrize("bad", ["", "[]", "{", "{}", "null", '{"findings":[{}]}'])
def test_malformed(bad):
    with pytest.raises(AIError):
        parse(
            Response(content=bad, provider="test", model="v1"),
            True,
            {"a.py"},
            ["correctness"],
        )


def test_validation():
    data = [
        ITEM,
        *[
            dict(ITEM, **change)
            for change in (
                {"line": 0},
                {"category": "unknown"},
                {"severity": "bad"},
                {"confidence": 1.1},
                {"filename": "bad.py"},
                {"suggested_improvement": "fix it"},
                {"line": "1"},
            )
        ],
    ]
    response = Response(
        content=json.dumps({"findings": data}), model="v1", provider="test"
    )
    parsed, reasons = parse(response, True, {"a.py"}, ["correctness"])
    assert len(parsed.findings) == 1 and len(reasons) == 7
    assert duplicate(
        parsed.findings[0],
        InlineReviewFinding(**dict(ITEM, title="Missing checks")),
        0.85,
    )
    response.partial = True
    with pytest.raises(AIError, match="incomplete"):
        parse(response, True, set(), [])


def test_budget():
    user = build_inline_findings_prompt(dict(CHUNK, support=["x" * 4000]))
    result = fit("rules", user, 2000, 300)
    assert "support" in result.removed and "return total" in result.prompt
    assert bound("rules", result.prompt) + 300 <= 2000
    with pytest.raises(AIError, match="context_limit"):
        fit("a", "x" * 2000, 200, 100)
    summary = build_pr_summary_review_prompt(
        dict(
            pull_request=dict(number=1, title="x", state="open", body="a" * 5000),
            review_chunks=[CHUNK] * 8,
        )
    )
    assert "description" in fit("x", summary, 1500, 200).removed


def test_retrieval():
    sources = {
        "a.py": "from totals import total\nclass Bill:\n    def run(self):\n        return total()"
    }
    assert candidates(sources, [], 4) == [
        "totals.py",
        "tests/test_a.py",
        "docs/a.md",
        "README.md",
    ]
    sources.update(
        {
            "totals.py": "def total():\n    return 0",
            "tests/test_a.py": "assert total()==0",
            "docs/a.md": "Use total for billing",
            "copy.md": "Use total for billing",
            "misc.py": "unrelated",
        }
    )
    hits = rank(dict(CHUNK, changed_lines=[4]), sources, 5)
    assert hits[0]["path"] == "a.py" and "def run" in hits[0]["text"]
    assert len(hits) == 4 and {x["kind"] for x in hits} == {
        "test",
        "docs",
        "definition",
    }
    assert rank(CHUNK, sources, 1) == rank(CHUNK, sources, 5)[:1]


@pytest.mark.asyncio
async def test_unconfigured_does_not_call():
    s = settings(
        openai_api_key="",
        nim_api_key="",
        anthropic_api_key="",
        ollama_url="",
        ai_routes=[],
    )
    model = LLMReviewer(s)
    assert list(model.providers) == ["openai"]
    events = []
    with pytest.raises(AIError, match="no_available_route"):
        await model.generate_pr_summary_review("rules", "data", events=events)
    assert aggregate(events)["calls"] == 0 and aggregate(events)["failed_requests"] == 1


@pytest.mark.asyncio
async def test_prompt_cache_boundaries(monkeypatch):
    cache.clear()
    provider = fake(content=json.dumps(dict(json.loads(SUMMARY), extra="unnecessary")))
    model = reviewer(provider, ai_cache_entries=10)

    async def ask(text):
        await model.generate_pr_summary_review("rules", text, repository="org/repo")

    await ask("private prompt")
    await ask("changed content")
    monkeypatch.setattr("app.review.llm_reviewer.PROMPT_VERSION", "new-test-version")
    await ask("changed content")
    assert provider.complete.await_count == 3
    assert all(
        "private prompt" not in value.content and "unnecessary" not in value.content
        for _, value in cache.items.values()
    )
    cache.clear()


@pytest.mark.asyncio
async def test_route_window_and_manual_fallback():
    user = build_inline_findings_prompt(dict(CHUNK, support=["X" * 5000]))
    one, two = fake(), fake("second")
    settings_obj = settings(
        ai_routes=[
            Route(provider="test", model="small", context=4000),
            Route(provider="second", model="large", context=15000),
        ],
        ai_fallback=True,
    )
    model = LLMReviewer(settings_obj, {"test": one, "second": two})
    assert model.routes("rules", user, set())[0][0].model == "large"
    settings_obj.ai_manual_model = "small"
    one.complete.side_effect = RuntimeError()
    with pytest.raises(AIError, match="provider_failure"):
        await model.generate_pr_summary_review("rules", "data")
    two.complete.assert_not_called()


def test_summary_scope():
    response = Response(
        provider="test",
        model="v1",
        content=json.dumps(dict(json.loads(SUMMARY), risky_files=["not-in-review.py"])),
    )
    with pytest.raises(AIError, match="unknown_file"):
        parse(response, False, {"a.py"}, ["correctness"])


def test_ignored_and_bounded_retrieval():
    source = {"a.py": "from private.db import limit\nfrom ..other import hidden"}
    assert candidates(source, ["private/", "tests/"], 1) == ["docs/a.md"]
    assert not candidates(source, [], 0)
    assert not rank(CHUNK, source, 0)


@pytest.mark.asyncio
async def test_invalid_provider_metadata():
    provider = fake()
    provider.complete.return_value.provider = "other"
    with pytest.raises(AIError, match="invalid_provider_metadata"):
        await reviewer(provider).generate_pr_summary_review("rules", "data")
