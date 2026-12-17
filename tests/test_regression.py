import hashlib
import hmac
import json
from unittest.mock import AsyncMock

import pytest

from app.api.routes import webhook
from app.review.repo_config import parse_repo_review_config
from app.schemas.review import InlineReviewResult, PRSummaryReview
from app.services.review_service import ReviewService
from evaluation.evaluate import build_pr_context, evaluate_snippet, load_dataset
from evaluation.metrics import compute_metrics, load_run


def send(client, action="opened", event="pull_request", raw=None):
    body = (
        raw
        if raw is not None
        else json.dumps(
            {
                "action": action,
                "repository": {"full_name": "org/demo"},
                "pull_request": {"number": 7},
                "installation": {"id": 42},
            }
        ).encode()
    )
    digest = hmac.new(b"fixture-only", body, hashlib.sha256).hexdigest()
    return client.post(
        "/webhooks/github",
        content=body,
        headers={"X-GitHub-Event": event, "X-Hub-Signature-256": "sha256=" + digest},
    )


def test_routes(client):
    assert client.get("/").json() == {
        "message": "AI Code Review Assistant API is running"
    }
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/webhooks/github").status_code == 401
    assert send(client, event="push").status_code == 400
    assert send(client, raw=b"").status_code == 400
    assert send(client, raw=b"{}").status_code == 400
    assert send(client, "closed").json()["status"] == "ignored"


@pytest.mark.parametrize("action", ["opened", "synchronize", "reopened"])
def test_events(client, action, monkeypatch):
    task = AsyncMock()
    monkeypatch.setattr(webhook, "process_background_review", task)
    response = send(client, action)
    assert response.status_code == 202 and response.json()["status"] == "accepted"
    task.assert_awaited_once()
    assert task.await_args.args[0].installation.id == 42


@pytest.mark.asyncio
async def test_original_review_and_evaluation(client):
    config = parse_repo_review_config("mode: maintainability\nignored_paths: [docs/]")
    assert config and config.ignored_paths == ["docs/"]
    _, safe = load_dataset()
    context = build_pr_context(safe[0], "quick")
    model = AsyncMock()
    model.generate_pr_summary_review.return_value = {
        "review": PRSummaryReview(
            summary=" OK ",
            top_issues=[],
            risky_files=[],
            suggested_tests=["test", "test"],
        )
    }
    model.generate_inline_findings.return_value = {
        "result": InlineReviewResult(findings=[])
    }
    service = ReviewService(llm_reviewer=model)
    assert (await service.generate_pr_summary_review({}))["status"] == "skipped"
    result = await service.generate_pr_summary_review(context)
    assert result["review"]["summary"] == "OK"
    assert result["review"]["suggested_tests"] == ["test"]
    assert await service.generate_inline_review_findings(context) == []
    sample = await evaluate_snippet(model, safe[0], "quick", is_vulnerable=False)
    assert (
        sample["inline"]["finding_count"] == 0 and sample["summary"]["issue_count"] == 0
    )
    assert model.generate_inline_findings.await_count == 2
    assert model.generate_pr_summary_review.await_count == 2
    run = load_run("evaluation/results/run_20260504_121707.json")
    assert sum(compute_metrics(run)["dataset_size"].values()) == len(run["results"]) > 0
