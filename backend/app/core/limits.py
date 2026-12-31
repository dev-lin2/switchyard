"""In-memory limits. They apply per process, so keep one API process or move these to Redis."""

import time
from collections import defaultdict, deque


class SlidingWindow:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def count(self, key: str, seconds: float) -> int:
        hits = self._hits.get(key)
        if hits is None:
            return 0
        cutoff = time.monotonic() - seconds
        while hits and hits[0] < cutoff:
            hits.popleft()
        if not hits:
            del self._hits[key]
            return 0
        return len(hits)

    def add(self, key: str) -> None:
        self._hits[key].append(time.monotonic())

    def clear(self, key: str) -> None:
        self._hits.pop(key, None)


login_failures = SlidingWindow()
api_key_requests = SlidingWindow()
chat_messages = SlidingWindow()
file_uploads = SlidingWindow()
