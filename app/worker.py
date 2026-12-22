import asyncio
import logging
import signal
import time
from contextlib import suppress

from app.api.routes.webhook import process_background_review
from app.core.config import get_settings
from app.core.logging import attempt_var, request_id_var, setup_logging
from app.schemas.webhook import PullRequestWebhookPayload
from app.storage.jobs import Queue
from app.storage.maintenance import heartbeat, retain


async def once(queue: Queue) -> bool:
    settings = get_settings()
    if not settings.webhook_enabled:
        return False
    job = await asyncio.to_thread(queue.claim, settings.job_timeout + 30)
    if job is None:
        return False
    token = request_id_var.set(job["request_id"])
    current: dict = {"queue": queue, "job": job, "stage": "claim"}
    marker = attempt_var.set(current)
    outcome = "failed"
    try:
        repo = job["repository"]
        if (
            settings.allowed_repositories
            or settings.publish_reviews
            or settings.production
        ) and not settings.allows(repo):
            outcome = "denied"
        else:
            payload = PullRequestWebhookPayload.model_validate(
                dict(
                    action=job["action"],
                    repository=dict(full_name=repo),
                    pull_request=dict(number=job["pr"], head={"sha": job["head_sha"]}),
                    installation=dict(id=job["installation"]),
                )
            )
            async with asyncio.timeout(settings.job_timeout):
                outcome = await process_background_review(payload)
    except Exception as exc:
        current["reason"] = (
            "worker_timeout" if isinstance(exc, TimeoutError) else "worker_failure"
        )
        if current["stage"] in ("generation", "publication", "persistence"):
            outcome = "uncertain"
        logging.getLogger(__name__).error("Worker attempt failed")
    finally:
        logging.getLogger(__name__).info(
            "Worker attempt ended",
            extra={"elapsed_ms": round((time.time() - job["updated"]) * 1000, 2)},
        )
        request_id_var.reset(token)
        attempt_var.reset(marker)
    await asyncio.to_thread(
        queue.finish,
        job,
        outcome,
        current.get("reason"),
        current.get("retryable", True),
        current.get("delay", 0),
    )
    return True


async def run() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)
    settings.validate_runtime()
    stop = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    queue = Queue(settings.storage)
    next_cleanup = 0.0

    async def ping() -> None:
        while True:
            try:
                await asyncio.to_thread(heartbeat, queue.db)
            except Exception:
                logging.error("Worker heartbeat unavailable")
            await asyncio.sleep(10)

    task = asyncio.create_task(ping())
    try:
        while not stop.is_set():
            try:
                if settings.webhook_enabled and time.monotonic() >= next_cleanup:
                    await asyncio.to_thread(retain, queue.db, settings.retention_days)
                    next_cleanup = time.monotonic() + 3600
                if await once(queue):
                    continue
            except Exception:
                logging.error("Worker database unavailable")
            await asyncio.sleep(1)
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except Exception:
        raise SystemExit("Worker startup failed") from None
