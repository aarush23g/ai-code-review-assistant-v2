import os
from unittest.mock import AsyncMock

import pytest
from test_regression import send

from app import worker
from app.core.config import get_settings
from app.storage.jobs import Queue


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "url",
    [None] + ([os.getenv("TEST_POSTGRES")] if os.getenv("TEST_POSTGRES") else []),
    ids=lambda x: "pg" if x else "local",
)
async def test_worker(client, monkeypatch, url):
    s = get_settings()
    monkeypatch.setattr(s, "durable_queue", True)
    if url:
        monkeypatch.setattr(s, "database_url", url)
    q = Queue(s.storage)
    key = send(client).headers["X-Job-ID"]
    assert send(client).headers["X-Job-ID"] == key
    assert q.status(key, "org/demo")["state"] == "queued"
    assert not q.status(key, "org/other")
    task = AsyncMock(return_value="completed")
    monkeypatch.setattr(worker, "process_background_review", task)
    assert await worker.once(q)
    assert not await worker.once(q)
    assert task.await_args.args[0].installation.id == 42
    assert q.status(key, "org/demo")["state"] == "completed"


def test_lease(client, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "durable_queue", True)
    key = send(client).headers["X-Job-ID"]
    q = Queue(s.storage)
    stale = q.claim(-1)
    current = q.claim(60)
    q.finish(stale, "completed")
    assert q.status(key, "org/demo")["state"] == "running"
    q.finish(current, "failed")
    assert q.status(key, "org/demo")["state"] == "retry"
    assert not q.claim(30)
    with q.db.transaction(True) as db:
        db.execute("UPDATE jobs SET due=0")
    final = q.claim(-1)
    assert final["attempts"] == 3 and not q.claim(1)
    assert q.status(key, "org/demo")["state"] == "failed"


@pytest.mark.asyncio
async def test_partial_is_terminal(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "durable_queue", True)
    key = send(client).headers["X-Job-ID"]
    queue = Queue(settings.storage)
    task = AsyncMock(return_value="partial")
    monkeypatch.setattr(worker, "process_background_review", task)
    assert await worker.once(queue)
    assert queue.status(key, "org/demo")["state"] == "partial"
    assert not await worker.once(queue) and task.await_count == 1
