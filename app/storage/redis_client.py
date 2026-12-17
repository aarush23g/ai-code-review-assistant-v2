from functools import lru_cache

from redis import Redis
from redis.exceptions import RedisError

from app.ai.providers import Response


@lru_cache(maxsize=4)
def connection(url: str) -> Redis:
    return Redis.from_url(url, socket_connect_timeout=2, socket_timeout=2)


class SharedCache:
    def __init__(self, url: str):
        self.redis = connection(url)

    def get(self, key: str) -> Response | None:
        try:
            raw = self.redis.get("review:v1:" + key)
            if isinstance(raw, bytes):
                return Response.model_validate_json(raw)
        except (RedisError, ValueError):
            return None
        return None

    def put(self, key: str, value: Response, seconds: int, limit: int) -> None:
        # Redis manages capacity at the server. Individual records still expire.
        try:
            self.redis.set("review:v1:" + key, value.model_dump_json(), ex=seconds)
        except RedisError:
            return
