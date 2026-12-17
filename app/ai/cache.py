from collections import OrderedDict
from threading import Lock
from time import monotonic

from app.ai.providers import Response


class ResponseCache:
    def __init__(self) -> None:
        self.items: OrderedDict[str, tuple[float, Response]] = OrderedDict()
        self.lock = Lock()

    def get(self, key: str) -> Response | None:
        with self.lock:
            entry = self.items.pop(key, None)
            if entry and entry[0] > monotonic():
                self.items[key] = entry
                return entry[1].model_copy(deep=True)
        return None

    def put(self, key: str, value: Response, seconds: int, limit: int) -> None:
        with self.lock:
            self.items[key] = (monotonic() + seconds, value.model_copy(deep=True))
            self.items.move_to_end(key)
            while len(self.items) > limit:
                self.items.popitem(last=False)

    def clear(self) -> None:
        with self.lock:
            self.items.clear()


cache = ResponseCache()
