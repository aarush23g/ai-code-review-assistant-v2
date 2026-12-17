import json
import logging
import os
from uuid import UUID

import pytest
from test_regression import send

from app.core.config import get_settings
from app.core.logging import EventFormatter
from app.storage.jobs import Queue
from app.storage.maintenance import heartbeat, retain


def test_operations(client, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "durable_queue", True)
    assert client.get("/ready").status_code == 503
    queue = Queue(s.storage)
    heartbeat(queue.db)
    assert client.get("/ready").json() == {"status": "ready"}
    ack = send(client)
    key = ack.headers["X-Job-ID"]
    job = queue.claim(30)
    assert str(UUID(job["request_id"])) == ack.headers["X-Request-ID"]
    queue.finish(job, "completed")
    with queue.db.transaction(True) as db:
        db.execute("UPDATE jobs SET updated=0")
    retain(queue.db, 0)
    assert queue.status(key, "org/demo")
    retain(queue.db, 30)
    assert not queue.status(key, "org/demo")
    assert client.get("/metrics").status_code == 401
    monkeypatch.setattr(s, "requests_per_minute", 1)
    assert client.get("/metrics").status_code == 401
    assert client.get("/metrics").status_code == 429
    assert client.get("/health").status_code == 200
    monkeypatch.setattr(s, "database_url", "bad://private")
    response = client.get("/ready")
    assert response.status_code == 503 and "private" not in response.text


def test_logging():
    record = logging.LogRecord("app.test", 20, "", 1, "event %s", ("secret",), None)
    output = EventFormatter().format(record)
    assert json.loads(output)["event"] == "event" and "secret" not in output


if os.getenv("TEST_POSTGRES") and os.getenv("TEST_REDIS"):

    @pytest.mark.asyncio
    async def test_production_services(client, monkeypatch):
        import hashlib
        import secrets
        import time

        from app.core.config import Grant
        from app.worker import once

        s = get_settings()
        token = secrets.token_urlsafe(32)
        grant = Grant(
            user="operator",
            repositories=["org/demo"],
            expires=int(time.time()) + 120,
            digest=hashlib.sha256(token.encode()).hexdigest(),
        )
        for name, value in {
            "app_env": "production",
            "database_url": os.environ["TEST_POSTGRES"],
            "redis_url": os.environ["TEST_REDIS"],
            "allowed_repositories": ["org/demo"],
            "access_grants": [grant],
            "requests_per_minute": 4,
        }.items():
            monkeypatch.setattr(s, name, value)
        queue = Queue(s.storage)
        heartbeat(queue.db)
        assert client.get("/ready").status_code == 200
        headers = {"Authorization": "Bearer " + token}
        assert client.get("/metrics", headers=headers).status_code == 200
        key = send(client, "synchronize").headers["X-Job-ID"]
        monkeypatch.setattr(s, "allowed_repositories", [])
        assert await once(queue)
        assert (
            client.get("/repos/org/demo/jobs/" + key, headers=headers).json()["state"]
            == "denied"
        )
        assert client.get("/repos/org/demo/reviews", headers=headers).json()["queue"]
        assert client.get("/metrics", headers=headers).status_code == 429
