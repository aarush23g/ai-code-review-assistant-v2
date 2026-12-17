import os
import subprocess
import sys
import time

import pytest
from test_ai import fake, reviewer

from app.ai.metrics import aggregate
from app.storage.redis_client import SharedCache


def test_cache_outage():
    cache = SharedCache("redis://127.0.0.1:1")
    assert cache.get("missing") is None


if os.getenv("TEST_REDIS"):

    @pytest.mark.asyncio
    async def test_shared_cache():
        url = os.environ["TEST_REDIS"]
        provider = fake()

        def make(epoch="1"):
            return reviewer(
                provider,
                ai_cache_entries=3,
                shared_cache=True,
                redis_url=url,
                ai_cache_epoch=epoch,
            )

        async def call(r, repo="org/demo", bypass=False):
            events = []
            await r.generate_pr_summary_review(
                "system", "user", repository=repo, events=events, bypass=bypass
            )
            return aggregate(events)

        assert (await call(make()))["calls"] == 1
        hit = await call(make())
        assert (
            hit["cache_hits"] == 1
            and hit["reported_tokens"] == 0
            and hit["cost"] is None
        )
        assert (await call(make(), "org/second"))["calls"] == 1
        assert (await call(make("2")))["calls"] == 1
        assert (await call(make(), bypass=True))["calls"] == 1
        cache = SharedCache(url)
        cache.put("expiry", provider.complete.return_value, 120, 1)
        subprocess.run(
            [
                sys.executable,
                "-c",
                "import os;from app.storage.redis_client import SharedCache; assert SharedCache(os.environ['TEST_REDIS']).get('expiry').model=='v1'",
            ],
            check=True,
        )
        cache.put("expiry", provider.complete.return_value, 1, 1)
        assert cache.get("expiry") is not None
        time.sleep(1.2)
        assert cache.get("expiry") is None
