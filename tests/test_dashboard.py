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
