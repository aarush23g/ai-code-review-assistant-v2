import secrets
from hashlib import sha256
from time import time

from test_regression import send

from app.core.config import Grant, get_settings
from app.storage.metrics_store import ReviewMetricsStore


def test_permissions(client, monkeypatch):
    s = get_settings()
    token = secrets.token_urlsafe(32)
    grant = Grant(
        user="developer",
        repositories=["org/demo"],
        digest=sha256(token.encode()).hexdigest(),
        expires=int(time()) + 100,
    )
    monkeypatch.setattr(s, "access_grants", [grant])
    monkeypatch.setattr(s, "durable_queue", True)
    monkeypatch.setattr(s, "feedback_token", "old")
    headers = {"Authorization": "Bearer " + token}
    key = send(client).headers["X-Job-ID"]
    store = ReviewMetricsStore(s.storage)
    for repo in ["demo", "private"]:
        store.record_review_run(
            dict(
                repository="org/" + repo,
                pull_number=1,
                status="completed",
                review_id=repo,
                ai={"calls": 2},
                findings=[
                    dict(
                        review_id=repo,
                        finding_id="f",
                        source_model="v1",
                        prompt_version="1",
                    )
                ],
            )
        )
    url = "/repos/org/demo/reviews"
    assert client.get(url).status_code == 401
    assert client.get("/repos/org/private/reviews", headers=headers).status_code == 403
    assert (
        client.get("/repos/org/demo/jobs/" + key, headers=headers).json()["state"]
        == "queued"
    )
    path = "/reviews/demo/findings/f/feedback"
    data = {"category": "helpful"}
    assert client.get(path, headers={"X-Feedback-Token": "old"}).status_code == 401
    assert client.post(path, headers=headers, json=data).status_code == 403
    grant.feedback = True
    assert client.post(path, headers=headers, json=data).status_code == 201
    assert client.get(path, headers=headers).json()[0]["actor"] == "developer"
    assert (
        client.get(path.replace("demo", "private"), headers=headers).status_code == 403
    )
    result = client.get(url, headers=headers).json()
    assert (
        result["summary"]["reviews"] == 1
        and result["reviews"][0]["review_id"] == "demo"
    )
    assert result["feedback"] == [{"category": "helpful", "total": 1}]
    grant.expires = 0
    assert client.get(url, headers=headers).status_code == 401
