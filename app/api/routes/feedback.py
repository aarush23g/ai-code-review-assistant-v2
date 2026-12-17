from hmac import compare_digest
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from app.api.access import authorize, identity
from app.core.config import get_settings
from app.storage.metrics_store import ReviewMetricsStore


def authorized_store(
    request: Request,
    review_id: str,
    x_feedback_token: Annotated[str | None, Header()] = None,
) -> ReviewMetricsStore:
    settings = get_settings()
    if (
        settings.production
        or settings.access_grants
        or request.headers.get("Authorization")
    ):
        grant = identity(request)
        if request.method == "POST" and not grant.feedback:
            raise HTTPException(403, "Feedback permission required")
        store = ReviewMetricsStore(settings.storage)
        with store.database.transaction() as db:
            repos = list(
                db.execute(
                    "SELECT DISTINCT lower(repository) AS repo FROM review_runs JOIN ai_runs ON id=run_id WHERE review_id=?",
                    (review_id,),
                )
            )
        if len(repos) != 1:
            raise HTTPException(404, "Unknown review")
        authorize(grant, repos[0]["repo"])
        store.actor = grant.user
        return store
    if not settings.feedback_token or settings.feedback_token == "replace_me":
        raise HTTPException(503, "Feedback disabled")
    if not compare_digest(
        (x_feedback_token or "").encode(), settings.feedback_token.encode()
    ):
        raise HTTPException(403, "Invalid feedback token")
    return ReviewMetricsStore(settings.storage)


Store = Annotated[ReviewMetricsStore, Depends(authorized_store)]
router = APIRouter(
    prefix="/reviews/{review_id}/findings/{finding_id}/feedback", tags=["feedback"]
)


class Feedback(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    category: Literal[
        "helpful", "incorrect", "irrelevant", "duplicate", "accepted", "dismissed"
    ]
    explanation: str | None = Field(default=None, max_length=1000)


@router.post("", status_code=201)
def submit(
    review_id: str, finding_id: str, feedback: Feedback, store: Store
) -> dict[str, int]:
    row = store.feedback(review_id, finding_id, feedback.model_dump())
    if row is None:
        raise HTTPException(404, "Unknown finding")
    return {"id": row[-1]["id"]}


@router.get("")
def history(review_id: str, finding_id: str, store: Store) -> list[dict[str, Any]]:
    rows = store.feedback(review_id, finding_id)
    if rows is None:
        raise HTTPException(404, "Unknown finding")
    return rows
