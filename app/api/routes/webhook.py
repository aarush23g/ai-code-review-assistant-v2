import asyncio
import logging
from time import perf_counter

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Header,
    HTTPException,
    Request,
    Response,
    status,
)

from app.ai.metrics import aggregate
from app.ai.providers import AIError
from app.core.config import get_settings
from app.core.security import verify_github_signature
from app.review.preview import save_preview
from app.schemas.webhook import PullRequestWebhookPayload, WebhookAckResponse
from app.services.review_service import ReviewService
from app.storage.jobs import Queue

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

logger = logging.getLogger(__name__)

SUPPORTED_PR_ACTIONS = {"opened", "reopened", "synchronize"}


async def process_background_review(payload: PullRequestWebhookPayload) -> str:
    if payload.installation is None:
        return "failed"
    args = (
        payload.repository.full_name,
        payload.pull_request.number,
        payload.installation.id,
    )
    start = perf_counter()
    try:
        service = ReviewService()
        context = await service.fetch_pull_request_context(*args)
        findings = []
        posted = []
        summary = {}
        try:
            result = await service.generate_pr_summary_review(context)
            if result["status"] == "completed":
                findings = await service.generate_inline_review_findings(context)
                summary = await service.publish_pr_summary_review(
                    *args, result["review"]
                )
                posted = await service.publish_inline_review_comments(
                    *args, context["pull_request"]["head_sha"], findings
                )
        except AIError as exc:
            result = {
                "status": "failed",
                "reason": str(exc),
                "strategy": "ai",
                "review": None,
            }
            logger.warning("Review generation failed (%s)", str(exc))
        ai = aggregate(context.get("ai_events", []))
        ai.update(
            rejections=context.get("rejections", []),
            duration_ms=round((perf_counter() - start) * 1000, 2),
            chunks=len(context["review_chunks"]),
            inline_requests=sum(e.get("kind") == "inline" for e in ai["requests"]),
            split_files=len(
                {
                    c["filename"]
                    for c in context["review_chunks"]
                    if c.get("total_chunks", 1) > 1
                }
            ),
            skipped_chunks=max(
                0, len(context["review_chunks"]) - get_settings().max_review_chunks
            ),
        )
        result["ai"] = ai
        if ai["requests"]:
            result["usage"] = ai["usage"]
        if not get_settings().can_publish(args[0]):
            save_preview(
                args[0],
                args[1],
                context["pull_request"]["head_sha"],
                result,
                summary,
                posted,
            )
        service.record_review_metrics(
            repository_full_name=args[0],
            pull_number=args[1],
            pr_context=context,
            review_result=result,
            inline_findings=findings,
            inline_publish_results=[row for row in posted if row["status"] == "posted"],
            duration_ms=round((perf_counter() - start) * 1000, 2),
        )
        return str(result["status"])
    except Exception as exc:
        logger.error("Review failed for PR %s (%s)", args[1], type(exc).__name__)
        return "failed"


@router.post(
    "/github", response_model=WebhookAckResponse, status_code=status.HTTP_202_ACCEPTED
)
async def github_webhook(
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    x_github_event: str | None = Header(default=None),
    x_hub_signature_256: str | None = Header(default=None),
) -> WebhookAckResponse:
    settings = get_settings()
    raw_body = await request.body()

    if not verify_github_signature(
        payload=raw_body,
        signature_header=x_hub_signature_256,
        secret=settings.github_webhook_secret,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature",
        )

    if x_github_event != "pull_request":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported GitHub event. Only pull_request is handled.",
        )

    try:
        payload = PullRequestWebhookPayload.model_validate_json(raw_body)
    except Exception as exc:
        logger.warning("Invalid webhook payload")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid webhook payload",
        ) from exc

    if payload.action not in SUPPORTED_PR_ACTIONS:
        return WebhookAckResponse(
            status="ignored",
            event=x_github_event,
            action=payload.action,
            repository=payload.repository.full_name,
            pr_number=payload.pull_request.number,
            message="PR action ignored",
        )

    if payload.installation is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing installation information in webhook payload",
        )

    if (
        settings.allowed_repositories or settings.publish_reviews or settings.production
    ) and not settings.allows(payload.repository.full_name):
        raise HTTPException(status_code=403, detail="Repository not authorized")

    if settings.durable_queue or settings.production:

        def submit() -> str:
            return Queue(settings.storage).submit(
                payload, raw_body, settings.job_attempts
            )

        try:
            response.headers["X-Job-ID"] = await asyncio.to_thread(submit)
        except Exception as exc:
            raise HTTPException(503, "Queue unavailable") from exc
    else:
        background_tasks.add_task(process_background_review, payload)

    return WebhookAckResponse(
        status="accepted",
        event=x_github_event,
        action=payload.action,
        repository=payload.repository.full_name,
        pr_number=payload.pull_request.number,
        message="Pull request webhook accepted and review processing in background",
    )
