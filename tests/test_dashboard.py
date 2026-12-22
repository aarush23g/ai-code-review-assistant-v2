import httpx
from streamlit.testing.v1 import AppTest

from app.core.config import get_settings
from app.storage.metrics_store import ReviewMetricsStore


def test_dashboard(client, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "app_env", "production")
    page = AppTest.from_file("dashboard/dashboard_app.py").run(timeout=30)
    assert not page.exception and len(page.text_input) == 2
    store = ReviewMetricsStore(s.review_metrics_db_path)
    from app.api.routes.operations import overview

    def get(self, path, **kwargs):
        data = overview(store.database, "org/demo") if path != "/ready" else {}
        return httpx.Response(
            200, json=data, request=httpx.Request("GET", "https://example.invalid")
        )

    monkeypatch.setattr(httpx.Client, "get", get)
    page.text_input[0].set_value("org/demo")
    page.text_input[1].set_value("fixture")
    page.run(timeout=30)
    assert not page.exception and any("No reviews" in i.value for i in page.info)
    store.record_review_run(
        dict(
            repository="org/demo",
            pull_number=7,
            status="failed",
            review_id="test",
            ai={
                "requests": [
                    {
                        "model": "m",
                        "called": True,
                        "cost": 1.2,
                        "price": {"currency": "USD"},
                        "usage": {"total_tokens": 4},
                    }
                ]
            },
            findings=[],
        )
    )
    page.run(timeout=30)
    assert not page.exception and page.selectbox and len(page.dataframe) == 2

    store.record_review_run(
        dict(
            repository="org/demo",
            pull_number=8,
            status="partial",
            reason="invalid_fields",
        )
    )
    page.run(timeout=30)
    assert not page.exception and any(
        "incomplete inline analysis" in item.value for item in page.warning
    )


def test_model_measurements():
    from dashboard.operations import models

    event = dict(
        provider="nim",
        model="fixture",
        usage={"total_tokens": 14},
        cost=0,
        currency="USD",
        tier="nvidia_build_free",
        failed=False,
    )
    rows = models(
        [
            {
                "models": [
                    event,
                    event | {"tier": "commercial", "cost": None},
                    event | {"tier": None},
                ]
            }
        ]
    )
    assert len(rows) == 3
    assert rows[0]["Basis"] == "NVIDIA Build prototype" and rows[0]["Cost"] == "0"
    assert rows[0]["Reasoning"] is None and rows[0]["Successful"] == 1
    assert rows[1]["Basis"] == "Commercial" and rows[1]["Cost"] == "Unavailable"
    assert rows[2]["Basis"] == "Unavailable"
    assert models([{"models": [event, event | {"usage": None}]}])[0]["Tokens"] is None


def test_history_filters():
    from datetime import date

    from dashboard.operations import filter_rows

    run = dict(
        status="partial",
        pull_number=3,
        created_at="2026-04-11T12:00",
        models=[{"model": "fixture"}],
    )
    dates = (date(2026, 4, 11), date(2026, 4, 11))
    assert filter_rows([run], ["partial"], "3", "fixture", dates) == [run]
    assert not filter_rows([run], ["failed"], "", "")
    assert not filter_rows([run], [], "4", "")
    assert not filter_rows([run], [], "", "other")


def test_access_revocation(client, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "dashboard_api_url", "https://example.invalid")
    status = 200

    def get(self, path, **kwargs):
        data = dict(
            summary={"reviews": 1},
            reviews=[
                dict(
                    id=1,
                    pull_number=42,
                    status="completed",
                    model="<b>literal</b>",
                    private="hidden-fixture",
                )
            ],
        )
        return httpx.Response(
            status, json=data, request=httpx.Request("GET", "https://example.invalid")
        )

    monkeypatch.setattr(httpx.Client, "get", get)
    page = AppTest.from_file("dashboard/dashboard_app.py").run(timeout=30)
    page.text_input[0].set_value("org/demo")
    page.text_input[1].set_value("temporary-fixture")
    page.run(timeout=30)
    assert not page.exception and page.dataframe and page.metric
    assert all(
        "hidden-fixture" not in j.value and "temporary-fixture" not in j.value
        for j in page.json
    )
    assert not any("<b>" in m.value for m in page.markdown)
    for code in (401, 403):
        status = code
        page.run(timeout=30)
        assert page.warning and not page.exception
        assert (
            not page.dataframe
            and not page.metric
            and not page.json
            and not page.selectbox
        )


def test_local_history(client):
    store = ReviewMetricsStore(get_settings().review_metrics_db_path)
    store.record_review_run(
        dict(
            repository="org/demo",
            pull_number=5,
            status="completed",
            review_id="sample",
            findings=[],
            ai={"requests": []},
        )
    )
    page = AppTest.from_file("dashboard/dashboard_app.py").run(timeout=45)
    assert not page.exception and page.dataframe
    assert any(
        m.label == "Reported tokens" and m.value == "Unavailable" for m in page.metric
    )
    assert any("no recorded findings" in i.value for i in page.info)
    page.text_input[0].set_value("6").run(timeout=30)
    assert any("No matches" in i.value for i in page.info)


def test_derived_integrity(tmp_path):
    import asyncio
    import json

    from evaluation.benchmark.__main__ import options, run
    from evaluation.benchmark.recovery import inspect_runs

    root = tmp_path / "artifacts"
    args = options().parse_args(
        [
            "--mode",
            "mock",
            "--run-id",
            "demo",
            "--case",
            "Q02",
            "--output",
            str(root),
            "--profile",
            "paired",
            "--prompt-version",
            "quality-2.3",
        ]
    )
    asyncio.run(run(args))
    result = inspect_runs(root, ["demo"])
    folder = root / "inspection"
    folder.mkdir()
    path = folder / "derived.json"
    path.write_text(json.dumps(result))

    def show(directory):
        from pathlib import Path

        from dashboard.benchmarks import render

        render(Path(directory))

    page = AppTest.from_function(show, args=(str(tmp_path),)).run(timeout=45)
    assert not page.exception and any(
        "Historical paired" in c.value for c in page.caption
    )
    path.write_text(json.dumps(result | {"saved": 999}))
    page.run(timeout=45)
    assert not page.exception and any("Cannot verify" in i.value for i in page.info)
