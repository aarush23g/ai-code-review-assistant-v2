import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.access import identity
from app.api.middleware.request_id import RequestIDMiddleware, counts, lock, timings
from app.api.routes.feedback import router as feedback_router
from app.api.routes.health import router as health_router
from app.api.routes.operations import router as operations_router
from app.api.routes.webhook import router as webhook_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.storage.database import Database
from app.storage.redis_client import connection

settings = get_settings()
setup_logging(settings.log_level)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        settings.validate_runtime()
    except ValueError:
        logger.error(
            "Startup configuration rejected",
            extra={"stage": "startup", "category": "configuration"},
        )
        raise
    logger.info("Starting %s in %s mode", settings.app_name, settings.app_env)
    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(RequestIDMiddleware)
app.include_router(health_router)
app.include_router(operations_router)
app.include_router(feedback_router)
app.include_router(webhook_router)


@app.get("/")
async def root() -> dict[str, str]:
    return {"message": "AI Code Review Assistant API is running"}


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": "Invalid request"}, 422)


@app.get("/metrics")
def metrics(request: Request) -> dict:
    identity(request)
    with lock:
        n = sum(counts.values())
        return {
            "http_status": dict(counts),
            "requests": n,
            "scope": "process",
            "mean_ms": timings["ms"] / n if n else None,
            "error_rate": (
                sum(v for k, v in counts.items() if k >= 500) / n if n else None
            ),
        }


@app.get("/ready")
def ready() -> dict[str, str]:
    try:
        db = Database(settings.storage)
        db.migrate()
        with db.transaction() as session:
            if settings.production or settings.durable_queue:
                row = session.execute(
                    "SELECT seen FROM worker_health WHERE id=1"
                ).fetchone()
                if not row or time.time() - row["seen"] > 40:
                    raise RuntimeError
        if settings.production or settings.shared_cache:
            connection(settings.redis_url).ping()
    except Exception as exc:
        raise HTTPException(503, "Not ready") from exc
    return {"status": "ready"}
