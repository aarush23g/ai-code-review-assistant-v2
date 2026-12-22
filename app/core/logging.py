import json
import logging
import sys
from contextvars import ContextVar
from typing import Any

request_id_var: ContextVar[str] = ContextVar("request_id", default="")


attempt_var: ContextVar[dict[str, Any] | None] = ContextVar("attempt", default=None)


def stage(name: str) -> None:
    current = attempt_var.get()
    if current is not None:
        current["stage"] = name
        current["queue"].stage(current["job"], name)


class EventFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        # Emit application event templates only. Never interpolate third-party URLs or payloads.
        current = attempt_var.get() or {}
        job = current.get("job", {})
        return json.dumps(
            dict(
                timestamp=record.created,
                stage=getattr(record, "stage", current.get("stage")),
                category=getattr(record, "category", current.get("reason")),
                review_id=getattr(record, "review_id", current.get("review_id")),
                job_id=job.get("id"),
                attempt=job.get("attempts"),
                level=record.levelname,
                logger=record.name,
                request_id=request_id_var.get(),
                event=(
                    str(record.msg).split("|")[0].split("%")[0].strip()
                    if record.name.startswith("app.")
                    else "dependency"
                ),
                status=getattr(record, "status", None),
                elapsed_ms=getattr(record, "elapsed_ms", None),
            )
        )


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(EventFormatter())
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO), handlers=[handler]
    )
    for name in ("httpx", "httpcore", "openai"):
        logging.getLogger(name).setLevel(logging.WARNING)
