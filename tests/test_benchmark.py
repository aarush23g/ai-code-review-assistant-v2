from unittest.mock import AsyncMock

import pytest

from app.ai.providers import Response
from evaluation.benchmark.__main__ import isolated, options, run
from evaluation.benchmark.corpus import check_groups, load, sources
from evaluation.benchmark.pipeline import FixtureProvider, review
from evaluation.benchmark.scoring import distribution, feedback_rates, match, summarize


def args(root, *opts):
    return options().parse_args(["--output", str(root), "--run-id", "test", *opts])


def test_integrity():
    manifest, inputs, labels = load()
    assert len(manifest["cases"]) == 20
    assert all(set(x) == {"input_diff", "supporting_context"} for x in inputs.values())
    assert sum(not x["expected_findings"] for x in labels.values()) == 7
    for group, code in [("a", "different"), ("b", "a" * 100), ("c", "a" * 99 + "b")]:
        with pytest.raises(ValueError):
            check_groups([("a", "held", "a" * 100), (group, "dev", code)])


def test_executable_contracts():
    # Only these literal functions execute. Never execute dataset text.
    import inspect
    from textwrap import dedent

    def average(values):
        return sum(values) / len(values)

    def invoice(price, units):
        subtotal = price * units  # noqa: F841
        return price

    def unique(values):
        return list(dict.fromkeys(values))

    def pages(items, size):
        if size <= 0:
            raise ValueError("size")
        return [items[i : i + size] for i in range(0, len(items), size)]

    import ast

    _, items, _ = load()
    for cid, func in [
        ("Q01", average),
        ("Q05", invoice),
        ("Q06", unique),
        ("Q17", pages),
    ]:
        text = next(iter(sources(items[cid]).values()))
        assert ast.dump(ast.parse(text)) == ast.dump(
            ast.parse(dedent(inspect.getsource(func)))
        )
    with pytest.raises(ZeroDivisionError):
        average([])
    assert invoice(8, 3) == 8 and 8 * 3 == 24
    assert unique([1, 3, 1]) == [1, 3]
    assert pages([1, 2, 3], 2) == [[1, 2], [3]]
    with pytest.raises(ValueError):
        pages([], 0)


def test_hand_scoring():
    _, items, labels = load()
    p = dict(
        filename="bill.py",
        category="correctness",
        title="Missing units",
        line=3,
        evidence="return price",
    )

    def record(key, preds):
        return dict(
            status="success",
            language="Python",
            predictions=preds,
            **match(items[key], labels[key], preds),
        )

    rows = [
        record("Q05", [p, p]),
        record("Q06", [p]),
        record("Q17", []),
        record("Q01", []),
        dict(status="failed", error="timeout"),
        dict(status="failed", error="invalid_structure"),
        dict(status="skipped"),
    ]
    result = summarize(rows)
    c = result["cases"]
    assert [c[k] for k in ("tp", "fp", "tn", "fn")] == [1] * 4 and c["fpr"] == 0.5
    assert c["fpr_95"][0] < 0.5 < c["fpr_95"][1]
    assert (
        result["micro"]["precision"]
        == result["micro"]["recall"]
        == result["micro"]["f1"]
        == 1 / 3
    )
    assert result["macro"]["recall"] == 0.25 and result["language"]["Python"]["fn"] == 2
    assert result["review"]["duplicate"] == result["review"]["unsupported"] == 1 / 3
    assert (
        result["review"]["valid_evidence"]
        == result["review"]["accurate_location"]
        == result["review"]["correct_file"]
        == 2 / 3
    )
    assert result["coverage"] == 4 / 7 and result["failure_rate"] == 2 / 7
    assert result["timeout_rate"] == result["invalid_output_rate"] == 1 / 7
    assert summarize([dict(status="failed")])["cases"]["fpr"] is None
    assert summarize([dict(status="success")])["scored"] == 0
    assert feedback_rates({})["accepted"] is None
    assert distribution(list(range(1, 21))) == dict(
        mean=10.5, median=10.5, p95=19, total=210, n=20
    )
    assert (
        match(items["Q05"], labels["Q05"], [dict(p, category="other")])["matches"][0][
            "reference"
        ]
        is None
    )


def test_accounting():
    event = dict(
        price={"currency": "USD"},
        called=True,
        cost=0.01,
        usage=dict(prompt_tokens=10, completion_tokens=4, total_tokens=14),
    )
    result = summarize(
        [
            dict(
                status="success",
                predictions=[{"category": "testing"}],
                matches=[
                    dict(
                        reference=0,
                        duplicate=False,
                        valid_line=True,
                        correct_file=True,
                        accurate_location=True,
                        valid_evidence=True,
                    )
                ],
                categories=["testing"],
                missed=[],
                language="Java",
                requests=[event, dict(called=False, cache="hit")],
            ),
            dict(status="failed", requests=[dict(event, error="timeout")]),
        ]
    )
    assert (
        result["tokens"]["total_tokens"] == 28
        and result["cache_hits"] == 1
        and result["failed_calls"] == 1
    )
    assert result["cost_per"] == dict(
        request=0.01, successful_review=0.02, evaluated_case=0.01, correct_finding=0.02
    )


@pytest.mark.asyncio
async def test_ablation_and_resume(tmp_path):
    a = args(tmp_path, "--mode", "ablation", "--dataset", "smoke")
    report = await run(a)
    assert len(report["rows"]) == 16
    case = [r for r in report["rows"] if r["case_id"] == "Q01"]
    assert [len(row["predictions"]) for row in case] == [3, 3, 2, 1]
    assert case[0]["requests"][0]["input_bound"] < case[1]["requests"][0]["input_bound"]
    assert report["comparisons"][2]["paired"] == 4
    a.resume = True
    assert (await run(a))["rows"] == report["rows"]
    assert all(
        (tmp_path / "test" / name).exists()
        for name in ("report.md", "report.json", "cases.csv")
    )
    a.seed = 7
    with pytest.raises(ValueError, match="Incompatible"):
        await run(a)


@pytest.mark.asyncio
async def test_no_leakage(tmp_path):
    _, inputs, labels = load()
    provider = FixtureProvider()
    capture = AsyncMock(wraps=provider.complete)
    provider.complete = capture
    c = dict(
        provider="mock",
        model="fixture",
        context=32768,
        price=None,
        retrieval=True,
        validation=True,
        dedup=True,
        queue=False,
        cache="off",
    )
    out = await review(
        inputs["Q01"], c, isolated(c, {"timeout": 3}), tmp_path, provider
    )
    assert out["status"] == "success" and capture.await_count == 2
    for call in capture.await_args_list:
        request = call.args[0]
        assert labels["Q01"]["expected_behavior"] not in request.user
        assert all(
            k not in request.user
            for k in (
                "Q01",
                "expected_findings",
                "verification_status",
                "annotations.json",
            )
        )
    provider.complete = AsyncMock(
        return_value=Response(provider="mock", model="fixture", content="bad")
    )
    failed = await review(
        inputs["Q01"], c, isolated(c, {"timeout": 3}), tmp_path, provider
    )
    assert failed["status"] == "failed" and failed["error"] == "invalid_json_or_schema"


@pytest.mark.asyncio
async def test_live_guard(tmp_path):
    a = args(
        tmp_path,
        "--mode",
        "compare",
        "--provider",
        "openai",
        "--model",
        "gpt-4.1-mini",
        "--compare",
        "nim:example",
        "--dataset",
        "smoke",
        "--dry-run",
    )
    plan = await run(a)
    assert plan["configuration_count"] == 2 and plan["request_ceiling"] == 16
    assert not (tmp_path / "test").exists()
    a.dry_run = False
    with pytest.raises(ValueError, match="authorization"):
        await run(a)


@pytest.mark.asyncio
async def test_queue_and_cache(tmp_path):
    result = await run(
        args(tmp_path, "--mode", "queue", "--cache", "paired", "--dataset", "smoke")
    )
    assert result["metrics"]["cold"]["calls"] == 8
    assert result["metrics"]["warm"]["cache_hits"] == 8
    assert result["metrics"]["warm"]["cost"] is None
    assert all(
        r["job_id"] and r["review_id"] and r["worker_ms"] > 0 for r in result["rows"]
    )


def test_benchmark_dashboard():
    from streamlit.testing.v1 import AppTest

    page = AppTest.from_file("dashboard/dashboard_app.py")
    page.query_params["view"] = "benchmark"
    page.run(timeout=60)
    assert not page.exception
    assert page.title[0].value == "Review benchmarks" and page.metric[1].value == "8"
    page.selectbox[0].select("v1-ablation").run(timeout=60)
    assert not page.exception and "Mock provider" in page.warning[0].value


@pytest.mark.asyncio
async def test_baseline_and_offline(tmp_path):
    check = await run(args(tmp_path, "--split", "all"))
    assert (
        check["metrics"]["offline"]["successful"] == 20
        and not check["metrics"]["offline"]["scored"]
    )
    baseline = await run(
        args(tmp_path / "baseline", "--mode", "baseline", "--dataset", "smoke")
    )
    assert (
        baseline["metrics"]["A"]["skipped"] == 3
        and baseline["metrics"]["A"]["scored"] == 1
    )


def test_archive_exclusion():
    import json
    from pathlib import Path

    from evaluation import visualize

    root = Path("evaluation/results")
    assert (
        len(
            [
                p
                for p in root.glob("run_*.json")
                if not p.stem.endswith("_metrics")
                and json.loads(p.read_text(encoding="utf8")).get("base_url")
                == "simulated"
            ]
        )
        == 3
    )
    assert all(
        m.get("run_id") != "20260504_121707"
        and "20260614_092224" not in str(m.get("run_id"))
        for m in visualize.load_metrics()
    )


def test_paired_baseline():
    import json
    from pathlib import Path

    from evaluation.paired import paired

    a, b = (
        json.loads(
            Path(f"evaluation/reports/v1-{name}/report.json").read_text(encoding="utf8")
        )
        for name in ("baseline", "ablation")
    )
    out = paired(a, b, "E")
    assert (
        out["scope"] == "mock mechanics only"
        and len(out["paired"]) == 8
        and len(out["excluded"]) == 12
    )
    assert out["baseline"]["micro"]["tp"] == 3 and out["review"]["scored"] == 8
    b["rows"].append(next(r for r in b["rows"] if r["configuration"] == "E"))
    with pytest.raises(ValueError, match="duplicated"):
        paired(a, b, "E")
    b["plan"]["split"] = "development"
    with pytest.raises(ValueError, match="frozen"):
        paired(a, b, "E")
