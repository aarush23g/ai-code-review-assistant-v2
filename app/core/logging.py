import json
import logging
import sys
from contextvars import ContextVar

request_id_var: ContextVar[str] = ContextVar("request_id", default="")


class EventFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        # Emit application event templates only. Never interpolate third-party URLs or payloads.
        return json.dumps(
            dict(
                timestamp=record.created,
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
