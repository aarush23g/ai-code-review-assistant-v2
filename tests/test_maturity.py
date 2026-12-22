import asyncio
import json

import httpx
import pytest
from streamlit.testing.v1 import AppTest
from test_ai import SUMMARY
from test_build_budget import build
from test_nim import MODEL, OLD

from app.ai.budget import SEPARATOR
from app.core.config import get_settings
from dashboard.benchmarks import allowed
from evaluation.benchmark import __main__ as cli
from evaluation.benchmark.audit import audit, history, legacy
from evaluation.benchmark.corpus import load, unique, validate
from evaluation.benchmark.report import cell, save
from evaluation.benchmark.scoring import calibration, match, score, summarize


def args(root, *flags):
    return cli.options().parse_args(
        [
            "--output",
            str(root),
            "--run-id",
            "check",
            "--prompt-version",
            "quality-2.3",
            *flags,
        ]
    )


def test_legacy_projection():
    m, x, y = history()
    a = audit(m, x, y)
    assert (a["total"], a["positive"], a["clean"], a["near"]) == (84, 59, 25, [])
    assert sum(a["severity"].values()) == 59
    for k in x:
        assert k not in str(x[k])
        assert list(x[k]["input_diff"]) == ["module.py"]
        assert set(x[k]) == {"input_diff", "supporting_context"}
    with pytest.raises(ValueError):
        legacy({})
    with pytest.raises(ValueError):
        unique([("k", 1), ("k", 2)])
    first, second = list(x)[:2]
    x[first] = x[second]
    with pytest.raises(ValueError, match="Duplicate"):
        audit(m, x, y)


def test_quality_damage():
    _, x, y = load()
    for data, label in [
        (x["Q01"], {}),
        ({"input_diff": {"f": ""}}, y["Q01"]),
        (x["Q01"], dict(y["Q01"], expected_findings=[{"terms": []}])),
    ]:
        with pytest.raises(ValueError):
            validate(data, label)
    assert audit(*load())["distributions"]["files"][2] == 2


def binary(a, b):
    return dict(status="success", binary=True, positive=a, detected=b, predictions=[])


def test_binary_denominators():
    assert summarize([])["cases"]["accuracy"] is None
    clean = summarize([binary(False, False)])["cases"]
    assert clean["precision"] is clean["recall"] is clean["f1"] is None
    assert clean["specificity"] == 1 and clean["balanced_accuracy"] is None
    assert summarize([binary(True, True)])["cases"]["specificity"] is None
    wrong = summarize([binary(True, False), binary(False, True)])["cases"]
    assert wrong["balanced_accuracy"] == wrong["accuracy"] == wrong["f1"] == 0
    assert wrong["fnr"] == wrong["fpr"] == 1
    complete = [binary(True, True), binary(False, False)] * 5
    m = summarize(
        complete
        + [dict(status="failed", positive=True), dict(status="partial", positive=True)]
    )
    assert m["cases"]["accuracy"] == 1 and m["analysis"]["end_to_end_recall"] == 5 / 7
    assert m["analysis"]["bootstrap95"]["f1"]["interval"] == [1, 1]
    assert m["cases"]["accuracy_95"][0] == pytest.approx(0.72246, abs=0.0001)


def test_match_channels():
    _, x, y = load()
    item = dict(
        title="missing units",
        filename="bill.py",
        line=3,
        category="correctness",
        evidence="return price",
        confidence=0.9,
    )
    row = dict(
        status="success",
        language="Python",
        summary_issues=[item.copy()],
        predictions=[item.copy(), item.copy()],
    )
    score(row, x["Q05"], y["Q05"])
    assert row["overlap"] == 1 and row["summary_only_count"] == 0
    assert row["missed"] == [0] and row["matches"][1]["duplicate"]
    assert "missing units" not in json.dumps(row)
    assert summarize([row])["analysis"]["channels"]["summary"]["tp"] == 1
    for bad in [dict(item, evidence="wrong"), dict(item, line=2)]:
        assert match(x["Q05"], y["Q05"], [bad])["matches"][0]["reference"] is None
    ref = y["Q05"]["expected_findings"][1]
    check = match(x["Q05"], dict(expected_findings=[ref, ref]), [item])["matches"][0]
    assert check["ambiguous"] == [0, 1] and check["reference"] is None


def test_proxy_calibration():
    assert calibration([])["brier"] is None
    assert calibration([(0.3, True)])["ece"] is None
    m = calibration([(1.0, True), (0.5, False)] * 15)
    assert m["brier"] == 0.125 and m["ece"] == 0.25 and len(m["bins"]) == 2


@pytest.mark.asyncio
async def test_nim_plan_to_wire(tmp_path, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "ai_routes", [build()])
    monkeypatch.setattr(s, "nim_api_key", "fixture")
    sent = []

    async def send(self, request, **kw):
        sent.append(json.loads(request.content))
        content = SUMMARY if len(sent) % 2 else '{"findings":[]}'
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
                        message=dict(role="assistant", content=content),
                        finish_reason="stop",
                    )
                ],
                usage=OLD,
            ),
        )

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    monkeypatch.setenv("CODESAVER_NUMBERED_DIFF", "1")
    a = args(
        tmp_path,
        "--mode",
        "live",
        "--provider",
        "nim",
        "--model",
        MODEL,
        "--case",
        "Q01",
        "--authorize-inference",
    )
    a.dry_run = True
    plan = await cli.run(a)
    assert plan["configurations"][0]["representation"] == "numbered-v1" and not sent
    a.dry_run = False
    a.profile = "paired"
    result = await cli.run(a)
    assert len(sent) == 4 and all(r["status"] == "success" for r in result["rows"])
    for i, b in enumerate(sent):
        assert b["model"] == MODEL and b["max_tokens"] == 1500
        assert b["temperature"] == (0.1 if i % 2 else 0.2)
        assert b["chat_template_kwargs"] == {"enable_thinking": False}
        assert "Q01" not in str(b) and "expected_behavior" not in str(b)
    raw, improved = (
        json.loads(sent[i]["messages"][1]["content"].split(SEPARATOR)[1])
        for i in (1, 3)
    )
    assert (
        "patch" in raw["review_chunk"]
        and improved["review_chunk"]["rows"][2]["line"] == 2
    )
    assert (
        result["rows"][0]["requests"][0]["input_bound"]
        < result["rows"][1]["requests"][0]["input_bound"]
    )
    assert all(
        e["cache"] == "off"
        and e["prompt_version"] == "quality-2.3"
        and e["provider"] == "nim"
        and e["price"]["tier"] == "nvidia_build_free"
        for r in result["rows"]
        for e in r["requests"]
    )
    a.resume = True
    await cli.run(a)
    assert len(sent) == 4
    a.profile = "baseline"
    with pytest.raises(ValueError, match="Incompatible"):
        await cli.run(a)


@pytest.mark.asyncio
async def test_limits(tmp_path):
    for option in ["--max-requests", "--max-tokens"]:
        with pytest.raises(ValueError, match="budget"):
            await cli.run(args(tmp_path, "--mode", "mock", option, "1"))
    with pytest.raises(ValueError, match="offline"):
        await cli.run(
            args(
                tmp_path,
                "--dataset",
                "historical",
                "--mode",
                "live",
                "--provider",
                "nim",
                "--model",
                MODEL,
                "--split",
                "all",
            )
        )
    assert not (tmp_path / "check").exists()


@pytest.mark.asyncio
async def test_checkpoint_cancel(tmp_path, monkeypatch):
    a = args(tmp_path, "--mode", "mock", "--profile", "paired", "--case", "Q01")
    original = cli.review
    seen = []

    async def stop(*params):
        seen.append(params[1]["id"])
        if len(seen) == 2:
            raise asyncio.CancelledError()
        return await original(*params)

    monkeypatch.setattr(cli, "review", stop)
    with pytest.raises(asyncio.CancelledError):
        await cli.run(a)
    a.resume = True
    report = await cli.run(a)
    assert seen == ["baseline", "improved", "improved"]
    assert report["comparisons"][0]["case_changes"]["incomparable"] == ["Q01"]
    assert report["metrics"]["improved"]["partial"] == 1
    assert "observed.outside_changed_lines" in report["failures"]["improved"]
    assert report["execution"]["reviews_per_second"] is None


def test_atomic_and_csv(tmp_path):
    p = tmp_path / "report.json"
    save(p, {"ok": 1})
    with pytest.raises(ValueError):
        save(p, {"ok": float("nan")})
    assert json.loads(p.read_text()) == {"ok": 1}
    assert cell(" \t=cmd") == "' \t=cmd"
    assert not allowed(tmp_path, tmp_path / "missing")


def test_dashboard(tmp_path):
    def render(root):
        from pathlib import Path

        from dashboard.benchmarks import render

        render(Path(root))

    def app():
        page = AppTest.from_function(render, args=(str(tmp_path),)).run(timeout=60)
        assert not page.exception
        return page

    assert app().info
    folder = tmp_path / "artifacts"
    result = asyncio.run(
        cli.run(
            args(
                folder,
                "--mode",
                "mock",
                "--profile",
                "paired",
                "--case",
                "Q01",
                "--case",
                "Q02",
            )
        )
    )
    assert result["comparisons"][0]["paired"] == 1
    interrupted = folder / "interrupted"
    interrupted.mkdir()
    save(interrupted / "plan.json", result["plan"])
    page = app()
    assert "interrupted" in page.sidebar.info[0].value
    assert len(page.get("download_button")) == 3
    next(s for s in page.selectbox if s.label == "Configuration").select(
        "improved"
    ).run(timeout=60)
    assert not page.exception and len(page.warning) >= 2
    path = folder / "check" / "report.json"
    result["metrics"]["baseline"]["failed"] = 2
    result["metrics"]["baseline"]["errors"] = {"timeout": 2}
    save(path, result)
    assert next(m for m in app().metric if m.label == "Failed").value == "2"
    save(path, {})
    assert app().warning


@pytest.mark.asyncio
async def test_complete_quality_and_resume_integrity(tmp_path):
    a = args(tmp_path, "--mode", "mock", "--profile", "paired", "--split", "all")
    report = await cli.run(a)
    assert len(report["rows"]) == 40
    assert all(
        x["failed"] == 0 and x["calls"] == 42 for x in report["metrics"].values()
    )
    assert (
        report["metrics"]["baseline"]["analysis"]["localization"][
            "incorrect_coordinates"
        ]
        >= 1
    )
    assert report["metrics"]["improved"]["analysis"]["structured"]["parsed"] == 42
    folder = tmp_path / "check"
    for name in ("cases.csv", "report.json", "report.md"):
        output = (folder / name).read_text(encoding="utf8")
        assert (
            "baseline" in output
            and "improved" in output
            and "return sum(values)" not in output
        )
    with pytest.raises(FileExistsError):
        await cli.run(a)
    a.resume = True
    path = folder / "Q01-baseline.json"
    data = json.loads(path.read_text(encoding="utf8"))
    data["status"] = "failed"
    save(path, data)
    with pytest.raises(ValueError, match="integrity"):
        await cli.run(a)


def test_structured_counts_and_latency():
    events = [
        dict(
            kind="summary",
            called=True,
            duration_ms=1,
            validation=dict(
                json_parsed=True, normalization=["bom"], ignored_unexpected_fields=1
            ),
        ),
        dict(
            kind="inline",
            called=True,
            duration_ms=2,
            error="invalid_fields",
            validation=dict(
                json_parsed=True, stage="schema", category="missing_required_field"
            ),
        ),
    ]
    a = summarize(
        [dict(status="partial", requests=events, inference_ms=3, total_ms=5)]
    )["analysis"]
    s = a["structured"]
    assert (
        s["normalized"],
        s["unexpected"],
        s["schema_rate"],
        s["json_rate"],
        s["required_compliance"],
    ) == (1, 1, 0.5, 1, 0.5)
    assert a["overhead_ms"]["mean"] == 2 and a["request_ms"]["inline"]["p50"] == 2
    assert a["failed_tokens"] is None
