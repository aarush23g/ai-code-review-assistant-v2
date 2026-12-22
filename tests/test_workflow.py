import base64
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from pydantic import ValidationError
from test_regression import send

from app.api.routes import webhook
from app.core.config import get_settings
from app.github.comments import REVIEW_BOT_MARKER
from app.review.llm_reviewer import LLMReviewer
from app.schemas.review import InlineReviewFinding, ReviewFinding
from app.services.review_service import ReviewService

SOURCE = "def mean(values):\n    return sum(values) / len(values)\n"
PATCH = "@@ -1,2 +1,2 @@\n def mean(values):\n-    return 0\n+    return sum(values) / len(values)"
FILE = {
    "filename": "mean.py",
    "status": "modified",
    "patch": PATCH,
    "additions": 1,
    "deletions": 1,
}
PR = {
    "number": 7,
    "state": "open",
    "title": "Compute average",
    "html_url": "https://example.invalid/pr/7",
    "base": {"sha": "base"},
    "head": {"sha": "head"},
}
ISSUE = {
    "title": "Empty list divides by zero",
    "severity": "high",
    "filename": "mean.py",
    "confidence": 0.96,
    "explanation": "Empty input has length zero.",
}
FINDING = {
    **ISSUE,
    "line": 2,
    "category": "correctness",
    "suggested_improvement": "Raise ValueError before dividing.",
}


@pytest.fixture
def workflow(client, monkeypatch, tmp_path):
    settings = get_settings()
    monkeypatch.setattr(settings, "review_output_dir", str(tmp_path))
    monkeypatch.setattr(settings, "allowed_repositories", ["org/demo"])
    monkeypatch.setattr(settings, "github_app_id", "9")
    monkeypatch.setattr(settings, "max_inline_comments", 3)
    monkeypatch.setattr(settings, "openai_api_key", "fixture")
    monkeypatch.setattr(settings, "openai_base_url", "https://example.invalid/v1")
    model = LLMReviewer()
    prompts = []

    async def chat(**kwargs):
        prompt = kwargs["messages"][1]["content"]
        prompts.append(kwargs["messages"])
        if "review_chunks" in prompt:
            data = {
                "summary": "Handle empty input",
                "top_issues": [ISSUE],
                "suggested_tests": ["Call mean([])"],
                "risky_files": ["mean.py"],
            }
        else:
            data = {
                "findings": [
                    FINDING,
                    FINDING,
                    dict(FINDING, line=0),
                    dict(FINDING, line=0 if FINDING["line"] == 0 else 1),
                    dict(FINDING, line=999),
                    dict(FINDING, filename="other.py"),
                    dict(FINDING, title="minor", severity="low"),
                    dict(FINDING, title="weak", confidence=0.1),
                ]
            }
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)))]
        )

    monkeypatch.setattr(model.client.chat.completions, "create", chat)
    service = ReviewService(llm_reviewer=model)
    monkeypatch.setattr(webhook, "ReviewService", lambda: service)
    monkeypatch.setattr("app.github.client.generate_github_app_jwt", lambda: "fixture")
    files = [FILE]
    writes = []
    existing = []

    def handle(request):
        path = request.url.path
        if path == "/app/installations/42/access_tokens":
            return httpx.Response(201, json={"token": "fixture"})
        assert request.headers["authorization"].endswith("fixture")
        if request.method != "GET":
            writes.append((path, json.loads(request.content)))
            return httpx.Response(201, json={"id": 8})
        if path.endswith("/issues/7/comments"):
            return httpx.Response(
                200,
                json=[
                    {"body": REVIEW_BOT_MARKER, "id": 5, "user": {"type": "User"}},
                    *existing,
                ],
            )
        if path.endswith("/pulls/7/comments"):
            return httpx.Response(200, json=existing)
        if path.endswith("/pulls/7"):
            return httpx.Response(200, json=PR)
        if path.endswith("/files"):
            return httpx.Response(200, json=files)
        config = path.endswith("/.aireview.yml")
        assert request.url.params["ref"] == ("base" if config else PR["head"]["sha"])
        content = "min_inline_severity: high" if config else SOURCE
        return httpx.Response(
            200,
            json={
                "encoding": "base64",
                "content": base64.b64encode(content.encode()).decode(),
            },
        )

    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(handle), **kw),
    )
    return SimpleNamespace(
        api=client,
        service=service,
        prompts=prompts,
        writes=writes,
        files=files,
        existing=existing,
        folder=tmp_path,
    )


def read_report(w):
    (path,) = w.folder.glob("*.json")
    return json.loads(path.read_text())


def test_dry_run(workflow):
    w = workflow
    assert send(w.api).status_code == 202
    report = read_report(w)
    assert report["dry_run"] and not w.writes
    assert "Handle empty input" in report["summary"]["body"]
    (comment,) = report["comments"]
    f = ReviewFinding.model_validate(comment["finding"])
    assert f.review_id == report["review_id"] and f.finding_id and f.source_model
    assert (
        f.line == f.start_line == f.end_line == 2
        and f.evidence == SOURCE.splitlines()[1]
    )
    assert f.category == "correctness" and f.suggested_improvement in comment["body"]
    assert comment["side"] == "RIGHT"
    assert w.service.metrics_store.get_summary()["total_inline_comments"] == 0
    assert len(w.prompts) == 2
    for messages in w.prompts:
        for term in [
            "correctness",
            "maintainability",
            "performance",
            "duplication",
            "missing error handling",
            "readability",
            "conventions",
            "tests",
        ]:
            assert term in messages[0]["content"]
        assert (
            "def mean" in messages[1]["content"] and "Python" in messages[1]["content"]
        )


def test_explicit_publish_mock(workflow, monkeypatch):
    w = workflow
    monkeypatch.setattr(get_settings(), "publish_reviews", True)
    send(w.api)
    summary, inline = w.writes
    assert summary[0].endswith("/issues/7/comments")
    assert inline[1]["commit_id"] == "head" and inline[1]["line"] == 2
    w.existing.extend(
        [dict(data, id=8, performed_via_github_app={"id": 9}) for _, data in w.writes]
    )
    send(w.api, "synchronize")
    assert len(w.writes) == 3 and w.writes[-1][0].endswith("/issues/comments/8")
    assert w.service.metrics_store.get_summary()["total_inline_comments"] == 1


@pytest.mark.parametrize("case", ["empty", "oversize", "truncated"])
def test_empty_scope(workflow, case, monkeypatch):
    w = workflow
    if case == "empty":
        w.files.clear()
    elif case == "oversize":
        monkeypatch.setattr(get_settings(), "max_file_bytes", 10)
    else:
        w.files[:] = [dict(FILE, truncated=True)]
    send(w.api)
    assert read_report(w)["result"]["status"] == "skipped"
    assert not w.prompts and not w.writes


def test_authorization(workflow, monkeypatch):
    monkeypatch.setattr(get_settings(), "allowed_repositories", ["org/other"])
    assert send(workflow.api).status_code == 403
    assert not workflow.prompts and not workflow.writes


def test_failure(workflow, monkeypatch, caplog):
    monkeypatch.setattr(
        workflow.service.github_client,
        "get_pull_request",
        AsyncMock(side_effect=ValueError("private detail")),
    )
    assert send(workflow.api).status_code == 202
    assert "Review failed" in caplog.text and "private detail" not in caplog.text
    assert not workflow.writes and not workflow.prompts


def test_schema():
    with pytest.raises(ValidationError):
        InlineReviewFinding.model_validate(dict(FINDING, line=True))
    with pytest.raises(ValidationError):
        ReviewFinding.model_validate(FINDING)


@pytest.mark.parametrize(
    "category,title,fix",
    [
        ("maintainability", "Mixed responsibilities", "Extract input validation."),
        ("performance", "Repeated scan", "Compute the aggregate once."),
        ("duplication", "Repeated calculation", "Use the shared mean function."),
    ],
)
def test_quality_output(workflow, monkeypatch, category, title, fix):
    monkeypatch.setitem(FINDING, "category", category)
    monkeypatch.setitem(FINDING, "title", title)
    monkeypatch.setitem(FINDING, "suggested_improvement", fix)
    send(workflow.api)
    (comment,) = read_report(workflow)["comments"]
    assert comment["finding"]["category"] == category
    assert title in comment["body"] and fix in comment["body"]


def test_line_zero_is_rejected(workflow, monkeypatch):
    monkeypatch.setitem(FINDING, "line", 0)
    workflow.files[:] = [
        dict(FILE, deletions=0, patch="@@ -0,0 +1 @@\n+def mean(values):")
    ]
    send(workflow.api)
    assert read_report(workflow)["result"]["status"] == "completed"
    assert read_report(workflow)["comments"] == []


def test_missing_installation(client):
    data = {
        "action": "opened",
        "repository": {"full_name": "org/demo"},
        "pull_request": {"number": 7},
    }
    assert send(client, raw=json.dumps(data).encode()).status_code == 400


@pytest.mark.asyncio
async def test_worker_recovery(workflow, monkeypatch):
    from app.storage.jobs import Queue
    from app.worker import once

    s = get_settings()
    monkeypatch.setattr(s, "durable_queue", True)
    queue = Queue(s.storage)
    key = send(workflow.api).headers["X-Job-ID"]
    assert not workflow.prompts
    with monkeypatch.context() as change:
        change.setattr(
            workflow.service.github_client,
            "get_pull_request",
            AsyncMock(side_effect=httpx.ReadTimeout("temporary")),
        )
        assert await once(queue)
    assert queue.status(key, "org/demo")["state"] == "retry"
    with queue.db.transaction(True) as db:
        db.execute("UPDATE jobs SET due=0 WHERE id=?", (key,))
    restarted = Queue(s.storage)
    assert await once(restarted)
    assert restarted.status(key, "org/demo")["state"] == "completed"
    assert send(workflow.api).headers["X-Job-ID"] == key and not await once(restarted)
    assert len(workflow.prompts) == 2 and not workflow.writes
    report = read_report(workflow)
    assert (
        report["dry_run"]
        and report["comments"][0]["finding"]["evidence"] == SOURCE.splitlines()[1]
    )
    assert workflow.service.metrics_store.get_summary()["total_runs"] == 1


@pytest.mark.asyncio
async def test_queued_sha_and_publication(workflow, monkeypatch):
    from app.api.routes.operations import overview
    from app.storage.jobs import Queue
    from app.worker import once

    s = get_settings()
    monkeypatch.setattr(s, "durable_queue", True)
    monkeypatch.setattr(s, "publish_reviews", True)
    q = Queue(s.storage)

    def submit(sha, action="synchronize"):
        raw = json.dumps(
            dict(
                action=action,
                repository={"full_name": "org/demo"},
                installation={"id": 42},
                pull_request=dict(number=7, head=dict(sha=sha)),
            )
        ).encode()
        return send(workflow.api, raw=raw).headers["x-job-id"]

    key = submit("1" * 40)
    assert await once(q)
    assert q.status(key, "org/demo")["state"] == "stale" and not workflow.prompts
    sha = "2" * 40
    monkeypatch.setitem(PR["head"], "sha", sha)
    key = submit(sha)
    assert await once(q)
    assert q.status(key, "org/demo")["state"] == "completed"
    assert workflow.writes[1][1]["commit_id"] == sha
    assert overview(q.db, "org/demo")["reviews"][0]["head_sha"] == sha
    submit(sha, "reopened")
    assert await once(q)
    assert len(workflow.writes) == 2


@pytest.mark.asyncio
async def test_uncertain_after_mock_write(workflow, monkeypatch):
    from app.storage.jobs import Queue
    from app.worker import once

    s = get_settings()
    monkeypatch.setattr(s, "durable_queue", True)
    monkeypatch.setattr(s, "publish_reviews", True)
    original = workflow.service.github_client.create_pull_request_review_comment

    async def interrupted(**kwargs):
        await original(**kwargs)
        raise httpx.ReadTimeout("private")

    monkeypatch.setattr(
        workflow.service.github_client,
        "create_pull_request_review_comment",
        interrupted,
    )
    q = Queue(s.storage)
    key = send(workflow.api).headers["x-job-id"]
    assert await once(q)
    assert q.status(key, "org/demo")["state"] == "uncertain"
    assert not await once(q) and len(workflow.writes) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "code",
    [
        "provider_authentication",
        "provider_connection",
        "provider_rate_limit",
        "timeout",
    ],
)
async def test_generation_never_replayed(workflow, monkeypatch, code):
    from app.ai.providers import AIError
    from app.storage.jobs import Queue
    from app.worker import once

    s = get_settings()
    monkeypatch.setattr(s, "durable_queue", True)
    call = AsyncMock(side_effect=AIError(code))
    monkeypatch.setattr(workflow.service, "generate_pr_summary_review", call)
    q = Queue(s.storage)
    key = send(workflow.api).headers["x-job-id"]
    assert await once(q)
    status = q.status(key, "org/demo")
    assert status["state"] == "failed" and status["error"] == code
    assert not await once(q) and call.await_count == 1


@pytest.mark.asyncio
async def test_rate_delay(workflow, monkeypatch):
    import time

    from app.storage.jobs import Queue
    from app.worker import once

    s = get_settings()
    monkeypatch.setattr(s, "durable_queue", True)
    error = httpx.HTTPStatusError(
        "private",
        request=httpx.Request("GET", "https://example.invalid"),
        response=httpx.Response(429, headers={"Retry-After": "90"}),
    )
    monkeypatch.setattr(
        workflow.service.github_client, "get_pull_request", AsyncMock(side_effect=error)
    )
    q = Queue(s.storage)
    key = send(workflow.api).headers["x-job-id"]
    assert await once(q)
    with q.db.transaction() as db:
        row = db.execute("SELECT * FROM jobs WHERE id=?", (key,)).fetchone()
    assert row["state"] == "retry" and row["due"] > time.time() + 80
    assert row["error"] == "github_rate_limit"


@pytest.mark.asyncio
async def test_preview_failure_preserves_metrics(workflow, monkeypatch):
    from app.storage.jobs import Queue
    from app.worker import once

    s = get_settings()
    monkeypatch.setattr(s, "durable_queue", True)

    def fail(*args):
        raise OSError("private")

    monkeypatch.setattr(webhook, "save_preview", fail)
    key = send(workflow.api).headers["x-job-id"]
    q = Queue(s.storage)
    assert await once(q)
    assert q.status(key, "org/demo")["error"] == "preview_failed"
    assert workflow.service.metrics_store.get_summary()["total_runs"] == 1
    assert len(workflow.prompts) == 2
