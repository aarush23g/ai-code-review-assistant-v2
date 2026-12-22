import json
import os
import time
from unittest.mock import AsyncMock

import httpx
import pytest
from rehearsal import payload
from test_regression import send

from app.api.routes.operations import overview
from app.core.config import Grant, Settings, get_settings
from app.github.client import GitHubAPIClient
from app.schemas.webhook import PullRequestWebhookPayload
from app.storage.backup import Archive
from app.storage.jobs import Queue
from evaluation.benchmark.__main__ import options, run
from evaluation.benchmark.recovery import inspect_runs


def test_isolation():
    assert os.environ.get("CODESAVER_NUMBERED_DIFF") is None
    s = Settings()
    assert not s.database_url and not s.publish_reviews and not s.ai_routes
    assert (
        not s.ai_cache_entries
        and not s.ai_prompt_version
        and not s.ai_fallback
        and not s.durable_queue
    )
    s.validate_runtime()


def test_config_preflight(tmp_path):
    s = Settings(
        app_env="production",
        database_url="postgresql://localhost/disposable",
        webhook_enabled=False,
    )
    s.validate_runtime()
    s.webhook_enabled = True
    with pytest.raises(ValueError):
        s.validate_runtime()
    s.allowed_repositories = ["org/demo"]
    s.access_grants = [
        Grant(
            user="test",
            digest="a" * 64,
            repositories=["org/demo"],
            expires=int(time.time() + 120),
        )
    ]
    s.github_app_id = "1"
    s.github_webhook_secret = "s" * 32
    s.github_private_key_path = str(tmp_path / "synthetic")
    (tmp_path / "synthetic").write_text("fixture")
    s.openai_api_key = "fixture"
    s.validate_runtime()
    for name, value in dict(
        app_env="typo",
        publish_reviews=True,
        redis_url="bad",
        review_output_dir="unsafe",
        log_level="DEBUG",
        github_app_id="0",
        openai_api_key="",
        database_url="sqlite://bad",
        ai_timeout_seconds=999,
        github_webhook_secret="short",
        access_grants=[],
    ).items():
        trial = s.model_copy(update={name: value})
        if name == "publish_reviews":
            trial.webhook_enabled = False
        with pytest.raises(ValueError):
            trial.validate_runtime()


def test_signed_limits(client, monkeypatch):
    s = get_settings()
    body, headers = payload(3, "fixture-only")
    monkeypatch.setattr(s, "durable_queue", True)
    response = client.post("/webhooks/github", content=body, headers=headers)
    assert response.status_code == 202
    q = Queue(s.storage)
    assert (
        q.status(response.headers["x-job-id"], "synthetic/demo")["head_sha"]
        == f"{3:040x}"
    )
    for extra in ({"draft": True}, {"state": "closed"}):
        data = json.loads(body)
        data["pull_request"].update(extra)
        assert send(client, raw=json.dumps(data).encode()).json()["status"] == "ignored"
    monkeypatch.setattr(s, "webhook_max_bytes", 12)
    assert send(client).status_code == 413


@pytest.mark.parametrize(
    "engine", ["local"] + (["pg"] if os.getenv("TEST_POSTGRES") else [])
)
def test_fence_and_uncertain(tmp_path, engine):
    target = (
        os.environ["TEST_POSTGRES"] if engine == "pg" else str(tmp_path / "queue.db")
    )
    q = Queue(target)
    second = Queue(target)
    for i, stage in enumerate(("generation", "publication", "persistence"), 1):
        body, _ = payload(i, "fixture")
        key = q.submit(PullRequestWebhookPayload.model_validate_json(body), body, 3)
        job = q.claim(60)
        assert job["id"] == key
        second.finish(job, "completed")
        assert q.status(key, "synthetic/demo")["state"] == "running"
        q.stage(job, stage)
        with q.db.transaction(True) as db:
            db.execute("UPDATE jobs SET due=0 WHERE id=?", (key,))
        q.finish(job, "completed")
        assert second.claim(60) is None
        assert second.status(key, "synthetic/demo")["state"] == "uncertain"
    assert overview(q.db, "synthetic/demo")["operational"]["expired"] == 0


@pytest.mark.asyncio
async def test_installation_refresh(monkeypatch):
    import app.github.client as module

    monkeypatch.setattr(module, "generate_github_app_jwt", lambda: "fixture")
    post = AsyncMock(
        return_value=httpx.Response(
            201,
            request=httpx.Request("POST", "https://example.invalid"),
            json={"token": "synthetic", "expires_at": "2099-01-01T00:00:00Z"},
        )
    )
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    api = GitHubAPIClient()
    await api.get_installation_access_token(1)
    await api.get_installation_access_token(1)
    assert post.await_count == 1
    api._tokens[1] = ("synthetic", time.time() + 10)
    await api.get_installation_access_token(1)
    await api.get_installation_access_token(2)
    assert post.await_count == 3


@pytest.mark.asyncio
async def test_recovery_segments(tmp_path):
    for name, key in (("first", "Q01"), ("next", "Q02")):
        a = options().parse_args(
            [
                "--mode",
                "mock",
                "--run-id",
                name,
                "--case",
                key,
                "--output",
                str(tmp_path),
                "--profile",
                "paired",
                "--prompt-version",
                "quality-2.3",
            ]
        )
        await run(a)
    report = inspect_runs(tmp_path, ["first", "next"])
    assert report["comparable"] == ["Q02"] and report["counts"]["partial"] == 1
    with pytest.raises(ValueError, match="Duplicate"):
        inspect_runs(tmp_path, ["first", "first"])
    file = tmp_path / "next" / "Q02-improved.json"
    file.rename(file.with_suffix(".part"))
    report = inspect_runs(tmp_path, ["next"])
    assert report["counts"]["uncertain"] == 1 and report["total_tokens"] is None
    file.write_text("{}")
    with pytest.raises(ValueError, match="mismatch"):
        inspect_runs(tmp_path, ["next"])


def test_bad_archive(tmp_path):
    archive = Archive("a" * 12, "review")
    with pytest.raises(ValueError):
        archive.backup("reviews", tmp_path / "missing")
    (tmp_path / "metadata.json").write_text('{"schema":0}')
    with pytest.raises(ValueError):
        archive.restore(tmp_path)
