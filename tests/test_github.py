import json
from unittest.mock import AsyncMock

import httpx
import pytest

from app.github.client import GitHubAPIClient


@pytest.mark.asyncio
async def test_comment_api(monkeypatch):
    def handle(request):
        path = request.url.path
        assert path.startswith("/repos/org/demo/")
        if request.method == "GET":
            return httpx.Response(
                200,
                json=[{}] * 100 if request.url.params["page"] == "1" else [{"id": 2}],
            )
        data = json.loads(request.content)
        if path.endswith("/pulls/7/comments"):
            assert data == dict(
                body="fix", commit_id="abc", path="a.py", line=3, side="RIGHT"
            )
        else:
            assert path.endswith("/issues/7/comments") and data == {"body": "review"}
        return httpx.Response(201, json={"id": 3})

    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(handle), **kw),
    )
    api = GitHubAPIClient()
    monkeypatch.setattr(
        api, "get_installation_access_token", AsyncMock(return_value="fixture")
    )
    assert len(await api.list_issue_comments("org", "demo", 7, 42)) == 101
    assert len(await api.list_review_comments("org", "demo", 7, 42)) == 101
    assert (await api.create_issue_comment("org", "demo", 7, 42, "review"))["id"] == 3
    assert (
        await api.create_pull_request_review_comment(
            "org", "demo", 7, 42, "fix", "abc", "a.py", 3
        )
    )["id"] == 3
