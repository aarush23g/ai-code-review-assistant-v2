import json
from unittest.mock import AsyncMock

import httpx
import pytest
from openai.resources.chat.completions import AsyncCompletions
from pydantic import ValidationError
from test_ai import PRICE, SUMMARY
from test_nim import MODEL, completion

from app.ai.config import BUILD_ENDPOINT, Route
from app.core.config import Settings, get_settings
from evaluation.benchmark.__main__ import isolated, options, run

FREE = dict(
    tier="nvidia_build_free",
    currency="USD",
    input_per_million=0,
    output_per_million=0,
    source="NVIDIA Build prototype - account holder confirmed",
)


def build(price=FREE):
    return Route.model_validate(
        dict(provider="nim", model=MODEL, enable_thinking=False, price=price)
    )


@pytest.fixture
def smoke(tmp_path, monkeypatch):
    source = get_settings()
    monkeypatch.setattr(source, "ai_routes", [build()])
    monkeypatch.setattr(source, "nim_api_key", "fixture")
    monkeypatch.setattr(source, "nim_base_url", BUILD_ENDPOINT)
    call = AsyncMock(side_effect=[completion(SUMMARY), completion()])
    monkeypatch.setattr(AsyncCompletions, "create", call)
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
            "build",
            "--output",
            str(tmp_path),
            "--max-cost",
            "0",
            "--authorize-inference",
        ]
    )
    return args, source, call


@pytest.mark.asyncio
async def test_build_zero_budget(smoke, capsys):
    args, _, call = smoke
    args.dry_run = True
    plan = await run(args)
    preview = json.loads(capsys.readouterr().out)
    assert preview["cost_ceiling_usd"] == preview["max_cost_usd"] == 0
    assert (
        preview["request_ceiling"] == 2 and preview["generation"]["fallback"] is False
    )
    cfg = preview["configurations"][0]
    assert (
        cfg["price"] == dict(FREE, effective=None)
        and cfg["pricing_basis"] == "nvidia_build_free"
    )
    assert cfg["enable_thinking"] is False
    assert isolated(cfg, plan).ai_routes == [build()]
    call.assert_not_awaited()
    args.dry_run = False
    result = await run(args)
    assert call.await_count == 2
    for entry in call.await_args_list:
        assert entry.kwargs["extra_body"] == {
            "chat_template_kwargs": {"enable_thinking": False}
        }
    metrics = result["metrics"]["live"]
    assert metrics["cost"] == 0 and metrics["currency"] == "USD"
    assert metrics["tokens"]["total_tokens"] == 30 and metrics["calls"] == 2
    assert metrics["pricing_basis"] == "nvidia_build_free"
    folder = args.output / args.run_id
    for filename in ("report.md", "report.json", "cases.csv"):
        assert "nvidia_build_free" in (folder / filename).read_text(encoding="utf8")
    assert "Commercial pricing" in (folder / "report.md").read_text(encoding="utf8")


@pytest.mark.parametrize(
    "scenario",
    [
        "missing",
        "paid",
        "unconfirmed",
        "unauthorized",
        "mixed",
        "mixed_zero",
        "underfunded",
    ],
)
@pytest.mark.asyncio
async def test_zero_guard(smoke, scenario):
    args, source, call = smoke
    if scenario == "missing":
        source.ai_routes = [build(None)]
    elif scenario in ("paid", "underfunded"):
        source.ai_routes = [build(PRICE)]
        if scenario == "underfunded":
            args.max_cost = 0.000001
    elif scenario == "unconfirmed":
        source.ai_routes = [build(dict(FREE, tier="commercial"))]
    elif scenario == "unauthorized":
        args.authorize_inference = False
    else:
        args.mode = "compare"
        args.compare = ["openai:other"]
        price = (
            PRICE
            if scenario == "mixed"
            else PRICE.model_copy(
                update=dict(input_per_million=0, output_per_million=0)
            )
        )
        source.ai_routes.append(Route(provider="openai", model="other", price=price))
    with pytest.raises(ValueError, match="authorization and sufficient priced budget"):
        await run(args)
    call.assert_not_awaited()
    assert not (args.output / args.run_id).exists()


@pytest.mark.asyncio
async def test_commercial_budget(smoke):
    args, source, call = smoke
    source.ai_routes = [build(PRICE)]
    args.max_cost = 1
    result = await run(args)
    assert result["metrics"]["live"]["cost"] == 40 / 1_000_000
    assert result["metrics"]["live"]["pricing_basis"] == "commercial"
    assert call.await_count == 2


@pytest.mark.parametrize(
    "change",
    [
        {"input_per_million": 0.01},
        {"output_per_million": 1},
        {"input_per_million": False},
        {"output_per_million": "0"},
        {"currency": "EUR"},
        {"source": None},
        {"source": "unknown"},
    ],
)
def test_build_provenance(change):
    with pytest.raises(ValidationError):
        build(dict(FREE, **change))


def test_route_scope():
    for name, model in (("openai", MODEL), ("nim", "other")):
        with pytest.raises(ValidationError, match="Unsupported NVIDIA"):
            Route.model_validate(dict(provider=name, model=model, price=FREE))


@pytest.mark.asyncio
async def test_build_endpoint(smoke):
    args, source, call = smoke
    args.dry_run = True
    plan = await run(args)
    for url in (
        BUILD_ENDPOINT + "/",
        BUILD_ENDPOINT + "?other",
        "https://example.invalid/v1",
    ):
        with pytest.raises(ValidationError, match="approved endpoint"):
            Settings(_env_file=None, ai_routes=[build()], nim_base_url=url)
        source.nim_base_url = url
        with pytest.raises(ValueError, match="approved endpoint"):
            await run(args)
        with pytest.raises(ValueError, match="approved endpoint"):
            isolated(plan["configurations"][0], plan)
    call.assert_not_awaited()


@pytest.mark.asyncio
async def test_build_redirect(monkeypatch, tmp_path):
    source = get_settings()
    monkeypatch.setattr(source, "ai_routes", [build()])
    monkeypatch.setattr(source, "nim_api_key", "fixture")
    urls = []

    async def redirect(self, request):
        urls.append(str(request.url))
        return httpx.Response(307, headers={"location": "https://other.invalid/chat"})

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", redirect)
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
            "redirect",
            "--output",
            str(tmp_path),
            "--max-cost",
            "0",
            "--authorize-inference",
        ]
    )
    result = await run(args)
    assert result["rows"][0]["status"] == "failed"
    assert urls and set(urls) == {BUILD_ENDPOINT + "/chat/completions"}
