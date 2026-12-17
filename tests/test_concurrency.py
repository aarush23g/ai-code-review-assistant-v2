import os
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.schemas.webhook import PullRequestWebhookPayload
from app.storage.jobs import Queue


@pytest.mark.parametrize(
    "engine", ["sqlite"] + (["postgres"] if os.getenv("TEST_POSTGRES") else [])
)
def test_concurrent_claims(tmp_path, engine):
    target = (
        os.environ["TEST_POSTGRES"]
        if engine == "postgres"
        else str(tmp_path / "jobs.db")
    )
    queue = Queue(target)

    def submit(i: int) -> str:
        payload = PullRequestWebhookPayload.model_validate(
            {
                "action": "opened",
                "pull_request": {"number": 1 + i % 6},
                "installation": {"id": 42},
                "repository": {"full_name": "org/race"},
            }
        )
        return queue.submit(payload, payload.model_dump_json().encode(), 3)

    with ThreadPoolExecutor(max_workers=6) as pool:
        keys = set(pool.map(submit, range(18)))
        assert len(keys) == 6
        claimed = [job for job in pool.map(queue.claim, [60] * 12) if job]
        assert len(claimed) == 6 and {job["id"] for job in claimed} == keys
        for job in claimed:
            queue.finish(job, "completed")
    assert not queue.claim(60)
    assert all(queue.status(k, "org/race")["attempts"] == 1 for k in keys)
