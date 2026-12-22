import asyncio
import logging
import time
import uuid
from collections import Counter
from hashlib import sha256
from threading import Lock

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import get_settings
from app.core.logging import request_id_var
from app.storage.redis_client import connection

logger = logging.getLogger(__name__)
lock = Lock()
counts: Counter[int] = Counter()
timings: Counter[str] = Counter()
clients: Counter[str] = Counter()
minute = 0


def limited(client: str) -> bool:
    global minute
    s = get_settings()
    limit = s.requests_per_minute
    if not limit and not s.production:
        return False
    window = int(time.time() // 60)
    key = sha256(client.encode()).hexdigest()
    if s.production:
        with connection(s.redis_url).pipeline() as pipe:
            name = f"rate:{window}:{key}"
            pipe.incr(name)
            pipe.expire(name, 120)
            value, _ = pipe.execute()
        return int(value) > (limit or 120)
    with lock:
        if minute != window:
            clients.clear()
            minute = window
        clients[key] += 1
        return clients[key] > limit


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        request_id = str(uuid.uuid4())
        token = request_id_var.set(request_id)
        start = time.monotonic()
        try:
            try:
                if request.url.path not in {
                    "/",
                    "/health",
                    "/ready",
                } and await asyncio.to_thread(
                    limited, request.client.host if request.client else "unknown"
                ):
                    response: Response = JSONResponse(
                        {"detail": "Rate limit exceeded"},
                        429,
                        headers={"Retry-After": "60"},
                    )
                else:
                    response = await call_next(request)
            except Exception:
                response = JSONResponse({"detail": "Service unavailable"}, 503)
            response.headers["X-Request-ID"] = request_id
            with lock:
                counts[response.status_code] += 1
                timings["ms"] += round(1000 * (time.monotonic() - start))
            logger.info(
                "request",
                extra=dict(
                    status=response.status_code,
                    elapsed_ms=round(1000 * (time.monotonic() - start), 2),
                ),
            )
            return response
        finally:
            request_id_var.reset(token)
