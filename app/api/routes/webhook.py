import asyncio
import logging
import time
from time import perf_counter

import httpx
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
from app.core.logging import attempt_var
from app.core.logging import stage as mark_stage
from app.core.security import verify_github_signature
from app.github.comments import format_pr_summary_comment
from app.review.preview import identity, save_preview
from app.schemas.webhook import PullRequestWebhookPayload, WebhookAckResponse
from app.services.review_service import ReviewService, StaleReview, inline_preview
from app.storage.database import Database
from app.storage.jobs import Queue

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

logger = logging.getLogger(__name__)

SUPPORTED_PR_ACTIONS = {"opened", "reopened", "synchronize"}


def publication(key: str, state: str) -> bool:
    with Database(get_settings().storage).transaction(True) as db:
        if state == "pending":
            return bool(
                db.execute(
                    "INSERT INTO publications VALUES(?,?,?) ON CONFLICT(review_id) DO NOTHING",
                    (key, state, time.time()),
                ).rowcount
            )
        db.execute(
            "UPDATE publications SET state=?,updated=? WHERE review_id=?",
            (state, time.time(), key),
        )
        return True


async def process_background_review(payload: PullRequestWebhookPayload) -> str:
    if payload.installation is None:
        return "failed"
    args = (
        payload.repository.full_name,
        payload.pull_request.number,
        payload.installation.id,
    )
    start = perf_counter()
    current = attempt_var.get()
    expected = payload.pull_request.head.sha if payload.pull_request.head else None
    stage = "initialize"
    try:
        service = ReviewService()
        stage = "fetch_context"
        if current is not None:
            current["stage"] = stage
        context = await service.fetch_pull_request_context(*args)
        sha = context["pull_request"]["head_sha"]
        rid = identity(args[0], args[1], sha)
        if current is not None:
            current["review_id"] = rid
        if get_settings().production and not expected:
            raise StaleReview()
        if expected:
            if sha != expected:
                raise StaleReview()
            await service.verify_head(*args)
        mark_stage("generation")
        findings = []
        posted = []
        summary = {}
        context["cache_writes"] = []
        try:
            stage = "summary"
            result = await service.generate_pr_summary_review(context)
        except AIError as exc:
            result = dict(status="failed", reason=str(exc), strategy="ai", review=None)
            logger.warning("Summary generation failed (%s)", str(exc))
        if result["status"] == "completed":
            try:
                stage = "inline"
                findings = await service.generate_inline_review_findings(context)
            except AIError as exc:
                context["inline_error"] = str(exc)
            if "inline_error" in context:
                stage = "partial_preview"
                warning = "Partial review. Inline analysis is incomplete. Do not treat this review as clean."
                result.update(
                    status="partial", reason=context["inline_error"], warning=warning
                )
                summary = dict(
                    status="dry_run",
                    body=warning
                    + "\n\n"
                    + format_pr_summary_comment(result["review"], args[0], args[1]),
                )
                posted = [inline_preview(finding) for finding in findings]
            else:
                stage = "cache"
                for write in context["cache_writes"]:
                    await asyncio.to_thread(write)
                stage = "summary_output"
                live = get_settings().can_publish(args[0])
                reserved = False
                fenced = bool(expected or current or get_settings().production)
                try:
                    if live:
                        await service.verify_head(*args)
                        mark_stage("publication")
                        reserved = fenced and publication(rid, "pending")
                        if fenced and not reserved:
                            result.update(
                                status="skipped", reason="publication_already_reserved"
                            )
                    if not live or reserved or not fenced:
                        summary = await service.publish_pr_summary_review(
                            *args, result["review"]
                        )
                        stage = "inline_output"
                        posted = await service.publish_inline_review_comments(
                            *args, sha, findings
                        )
                        if live and (
                            summary.get("status") not in ("updated", "posted")
                            or any(x["status"] == "uncertain" for x in posted)
                        ):
                            result.update(
                                status="uncertain", reason="publication_uncertain"
                            )
                except StaleReview:
                    result.update(status="stale", reason="head_changed")
                except Exception:
                    result.update(
                        status="uncertain" if live else "failed",
                        reason="publication_uncertain" if live else "preview_failed",
                    )
                if reserved:
                    publication(rid, result["status"])
        mark_stage("persistence")
        stage = "telemetry"
        context.pop("cache_writes")
        ai = aggregate(context.get("ai_events", []))
        ai.update(
            head_sha=sha,
            event_sha=expected,
            publication=dict(
                summary=summary.get("status"),
                summary_id=summary.get("comment_id"),
                inline_ids=[
                    p.get("comment_id") for p in posted if p.get("status") == "posted"
                ],
            ),
            rejections=context.get("rejections", []),
            rejection_details=context.get("rejection_details", []),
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
        if result["status"] == "failed":
            ai.update(
                failed_stage="summary",
                findings_available=False,
                inline_skipped_reason="summary_failed",
            )
        elif result["status"] == "partial":
            ai.update(
                failed_stage="inline",
                failure_category=result["reason"],
                findings_available=bool(findings),
                inline_complete=False,
                publication_suppressed=True,
            )
        result["ai"] = ai
        if ai["requests"]:
            result["usage"] = ai["usage"]
        if current is not None and result["status"] != "completed":
            current.update(reason=result.get("reason"), retryable=False)
        preview_failed = False
        if result["status"] == "partial" or not get_settings().can_publish(args[0]):
            stage = "preview"
            try:
                save_preview(
                    args[0],
                    args[1],
                    context["pull_request"]["head_sha"],
                    result,
                    summary,
                    posted,
                )
            except OSError:
                preview_failed = True
                ai["preview_error"] = "storage_unavailable"
                logger.error(
                    "Preview persistence failed",
                    extra={"stage": "preview", "category": "storage_unavailable"},
                )
        stage = "metrics"
        service.record_review_metrics(
            repository_full_name=args[0],
            pull_number=args[1],
            pr_context=context,
            review_result=result,
            inline_findings=findings,
            inline_publish_results=[row for row in posted if row["status"] == "posted"],
            duration_ms=round((perf_counter() - start) * 1000, 2),
        )
        if preview_failed:
            if current is not None:
                current.update(reason="preview_failed", retryable=False)
            return "failed"
        return str(result["status"])
    except StaleReview:
        if current is not None:
            current.update(reason="head_changed", retryable=False)
        return "stale"
    except Exception as exc:
        status_code = (
            exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
        )
        transient = stage == "fetch_context" and (
            isinstance(exc, httpx.TransportError)
            or status_code in (429, 500, 502, 503, 504)
        )
        reason = (
            "github_rate_limit"
            if status_code == 429
            else (
                "github_auth"
                if status_code in (401, 403)
                else "github_transient" if transient else stage + "_failure"
            )
        )
        if current is not None:
            current.update(reason=reason, retryable=transient)
            if isinstance(exc, httpx.HTTPStatusError) and transient:
                hint = exc.response.headers.get("Retry-After", "")
                if hint.isascii() and hint.isdigit() and len(hint) <= 8:
                    current["delay"] = int(hint)
        # EventFormatter omits format arguments. Only emit controlled metadata.
        error = type(exc).__name__
        if not error.isascii() or not error.isidentifier() or len(error) > 64:
            error = "Exception"
        tb = exc.__traceback__
        line = tb.tb_lineno if tb else 0
        logger.error(
            f"Review failed for PR {args[1]} stage={stage} error={error} line={line}",
            extra={
                "category": reason,
                "stage": stage,
                "status": status_code,
                "elapsed_ms": round((perf_counter() - start) * 1000, 2),
            },
        )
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
    if not settings.webhook_enabled:
        raise HTTPException(503, "Ingress disabled")
    body = bytearray()
    async for part in request.stream():
        if len(body) + len(part) > settings.webhook_max_bytes:
            raise HTTPException(413, "Payload too large")
        body.extend(part)
    raw_body = bytes(body)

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

    if payload.repository.full_name.split("/")[1] in (".", ".."):
        raise HTTPException(400, "Invalid repository")
    if (
        payload.action not in SUPPORTED_PR_ACTIONS
        or payload.pull_request.draft
        or payload.pull_request.state == "closed"
    ):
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

    if (
        settings.production
        and settings.github_app_enabled
        and not (payload.pull_request.head and payload.pull_request.head.sha)
    ):
        raise HTTPException(400, "Missing head SHA")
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
