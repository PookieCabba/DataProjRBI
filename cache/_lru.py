"""Thread-safe in-memory LRU + TTL cache primitive."""

from collections import OrderedDict
import threading
import time
from typing import Any


class LRUTTLCache:
    """Thread-safe in-memory LRU cache with per-entry TTL expiration."""

    def __init__(self, name: str) -> None:
        self.name = name
        self._lock = threading.Lock()
        self._entries: OrderedDict[str, tuple[Any, float]] = OrderedDict()
        self._hits = 0
        self._misses = 0

    def get(
        self,
        key: str,
        max_entries: int = 100,
        ttl_seconds: int = 1800,
    ) -> tuple[bool, Any]:
        """Return ``(True, value)`` on hit or ``(False, None)`` on miss/expiry."""
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                self._misses += 1
                return False, None

            value, created_at = entry
            if now - created_at > ttl_seconds:
                self._entries.pop(key, None)
                self._misses += 1
                return False, None

            self._entries.move_to_end(key)
            while len(self._entries) > max_entries:
                self._entries.popitem(last=False)
            self._hits += 1
            return True, value

    def set(
        self,
        key: str,
        value: Any,
        max_entries: int = 100,
    ) -> None:
        """Insert or update ``key`` and evict least-recently-used entries beyond ``max_entries``."""
        now = time.monotonic()
        with self._lock:
            if key in self._entries:
                self._entries.move_to_end(key)
            self._entries[key] = (value, now)
            while len(self._entries) > max_entries:
                self._entries.popitem(last=False)

    def delete(self, key: str) -> None:
        """Remove ``key`` from the cache if present."""
        with self._lock:
            self._entries.pop(key, None)

    def clear(self) -> int:
        """Clear all entries and reset hit/miss counters; return number of cleared entries."""
        with self._lock:
            count = len(self._entries)
            self._entries.clear()
            self._hits = 0
            self._misses = 0
            return count

    def stats(self) -> dict[str, Any]:
        """Return current cache size, hits, and misses."""
        with self._lock:
            return {
                "size": len(self._entries),
                "hits": self._hits,
                "misses": self._misses,
            }

