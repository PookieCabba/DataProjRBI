"""Cache backend abstraction with in-memory LRU+TTL and fail-open Hazelcast."""

from abc import ABC, abstractmethod
from collections.abc import Callable
import logging
import threading
import time
from typing import Any

from cache._lru import LRUTTLCache
from config import Config

logger = logging.getLogger(__name__)

MAP_NAMES: tuple[str, ...] = ("result", "sql", "explanation", "chart")
PUBLIC_MAP_NAMES: tuple[str, ...] = ("result", "sql", "explanation")
DEFAULT_RETRY_INTERVAL_SECONDS = 60.0


class CacheBackend(ABC):
    """Abstract key-value cache backend segmented by logical map name."""

    @abstractmethod
    def get(self, map_name: str, key: str, ttl_seconds: int = 1800) -> str | None:
        """Return cached JSON string for ``key`` in ``map_name``, or None."""

    @abstractmethod
    def set(self, map_name: str, key: str, value: str, ttl_seconds: int = 1800) -> None:
        """Store JSON string ``value`` under ``key`` in ``map_name`` with TTL."""

    @abstractmethod
    def delete(self, map_name: str, key: str) -> None:
        """Delete ``key`` from ``map_name`` if present."""

    @abstractmethod
    def clear(self, map_name: str | None = None) -> dict[str, int]:
        """Clear ``map_name`` or all maps; return cleared entry counts."""

    @abstractmethod
    def stats(self) -> dict[str, Any]:
        """Return active backend name and per-map hits, misses, and entry counts."""


class InMemoryBackend(CacheBackend):
    """Thread-safe in-memory LRU + TTL backend."""

    def __init__(self, max_entries: int = 100) -> None:
        self._max_entries = max_entries
        self._maps: dict[str, LRUTTLCache] = {name: LRUTTLCache(name) for name in MAP_NAMES}

    def _map(self, map_name: str) -> LRUTTLCache:
        if map_name not in self._maps:
            self._maps[map_name] = LRUTTLCache(map_name)
        return self._maps[map_name]

    def get(
        self,
        map_name: str,
        key: str,
        ttl_seconds: int = 1800,
        max_entries: int | None = None,
    ) -> str | None:
        limit = max_entries if max_entries is not None else self._max_entries
        hit, val = self._map(map_name).get(key, max_entries=limit, ttl_seconds=ttl_seconds)
        return str(val) if hit and isinstance(val, str) else None

    def set(
        self,
        map_name: str,
        key: str,
        value: str,
        ttl_seconds: int = 1800,
        max_entries: int | None = None,
    ) -> None:
        limit = max_entries if max_entries is not None else self._max_entries
        self._map(map_name).set(key, value, max_entries=limit)

    def delete(self, map_name: str, key: str) -> None:
        self._map(map_name).delete(key)

    def clear(self, map_name: str | None = None) -> dict[str, int]:
        if map_name is not None:
            return {map_name: self._map(map_name).clear()}
        cleared = {name: self._map(name).clear() for name in PUBLIC_MAP_NAMES}
        self._map("chart").clear()
        return cleared

    def stats(self) -> dict[str, Any]:
        return {
            "backend": "memory",
            "maps": {name: self._map(name).stats() for name in PUBLIC_MAP_NAMES},
        }


class HazelcastBackend(CacheBackend):
    """Fail-open Hazelcast IMap backend with automatic InMemoryBackend fallback."""

    def __init__(
        self,
        cluster_name: str = "dev",
        cluster_members: tuple[str, ...] | list[str] = ("127.0.0.1:5701",),
        map_prefix: str = "nl2sql",
        max_entries: int = 100,
        retry_interval_seconds: float = DEFAULT_RETRY_INTERVAL_SECONDS,
        client_factory: Callable[..., Any] | None = None,
    ) -> None:
        self._cluster_name = cluster_name
        self._cluster_members = list(cluster_members)
        self._map_prefix = map_prefix
        self._retry_interval_seconds = retry_interval_seconds
        self._client_factory = client_factory
        self._fallback = InMemoryBackend(max_entries=max_entries)

        self._lock = threading.Lock()
        self._client: Any = None
        self._failed_at: float | None = None
        self._warned = False
        self._hits: dict[str, int] = {name: 0 for name in MAP_NAMES}
        self._misses: dict[str, int] = {name: 0 for name in MAP_NAMES}

        # Attempt initial connection fail-open so startup never raises.
        self._ensure_client()

    def _full_map_name(self, map_name: str) -> str:
        return f"{self._map_prefix}_{map_name}"

    def _mark_failed(self, exc: Exception) -> None:
        self._client = None
        self._failed_at = time.monotonic()
        if not self._warned:
            logger.warning(
                "Hazelcast cache unreachable (%s); falling back to InMemoryBackend.",
                exc,
            )
            self._warned = True

    def _ensure_client(self) -> Any:
        with self._lock:
            if self._client is not None:
                return self._client
            now = time.monotonic()
            if (
                self._failed_at is not None
                and (now - self._failed_at) < self._retry_interval_seconds
            ):
                return None
            try:
                if self._client_factory is not None:
                    client = self._client_factory(
                        cluster_name=self._cluster_name,
                        cluster_members=self._cluster_members,
                    )
                else:
                    import hazelcast

                    client = hazelcast.HazelcastClient(
                        cluster_name=self._cluster_name,
                        cluster_members=self._cluster_members,
                    )
                self._client = client
                self._failed_at = None
                self._warned = False
                return self._client
            except Exception as exc:
                self._mark_failed(exc)
                return None

    def _get_blocking_map(self, map_name: str) -> Any:
        client = self._ensure_client()
        if client is None:
            return None
        return client.get_map(self._full_map_name(map_name)).blocking()

    @property
    def active_backend(self) -> str:
        """Return 'hazelcast' when connected, or 'memory' when in fallback."""
        return "hazelcast" if self._client is not None else "memory"

    def get(self, map_name: str, key: str, ttl_seconds: int = 1800) -> str | None:
        try:
            bmap = self._get_blocking_map(map_name)
            if bmap is None:
                return self._fallback.get(map_name, key, ttl_seconds=ttl_seconds)
            val = bmap.get(key)
            if val is None:
                self._misses[map_name] = self._misses.get(map_name, 0) + 1
                return None
            self._hits[map_name] = self._hits.get(map_name, 0) + 1
            return str(val)
        except Exception as exc:
            with self._lock:
                self._mark_failed(exc)
            return self._fallback.get(map_name, key, ttl_seconds=ttl_seconds)

    def set(self, map_name: str, key: str, value: str, ttl_seconds: int = 1800) -> None:
        try:
            bmap = self._get_blocking_map(map_name)
            if bmap is None:
                self._fallback.set(map_name, key, value, ttl_seconds=ttl_seconds)
                return
            bmap.put(key, value, ttl=ttl_seconds)
        except Exception as exc:
            with self._lock:
                self._mark_failed(exc)
            self._fallback.set(map_name, key, value, ttl_seconds=ttl_seconds)

    def delete(self, map_name: str, key: str) -> None:
        try:
            bmap = self._get_blocking_map(map_name)
            if bmap is None:
                self._fallback.delete(map_name, key)
                return
            bmap.delete(key)
        except Exception as exc:
            with self._lock:
                self._mark_failed(exc)
            self._fallback.delete(map_name, key)

    def clear(self, map_name: str | None = None) -> dict[str, int]:
        try:
            if map_name is not None:
                bmap = self._get_blocking_map(map_name)
                if bmap is None:
                    return self._fallback.clear(map_name)
                size = int(bmap.size())
                bmap.clear()
                self._hits[map_name] = 0
                self._misses[map_name] = 0
                return {map_name: size}

            client = self._ensure_client()
            if client is None:
                return self._fallback.clear()
            cleared: dict[str, int] = {}
            for name in PUBLIC_MAP_NAMES:
                bmap = client.get_map(self._full_map_name(name)).blocking()
                cleared[name] = int(bmap.size())
                bmap.clear()
                self._hits[name] = 0
                self._misses[name] = 0
            chart_map = client.get_map(self._full_map_name("chart")).blocking()
            chart_map.clear()
            return cleared
        except Exception as exc:
            with self._lock:
                self._mark_failed(exc)
            return self._fallback.clear(map_name)

    def stats(self) -> dict[str, Any]:
        try:
            client = self._ensure_client()
            if client is None:
                return self._fallback.stats()
            maps_stats: dict[str, dict[str, Any]] = {}
            for name in PUBLIC_MAP_NAMES:
                bmap = client.get_map(self._full_map_name(name)).blocking()
                maps_stats[name] = {
                    "size": int(bmap.size()),
                    "hits": self._hits.get(name, 0),
                    "misses": self._misses.get(name, 0),
                }
            return {"backend": "hazelcast", "maps": maps_stats}
        except Exception as exc:
            with self._lock:
                self._mark_failed(exc)
            return self._fallback.stats()


_backend_lock = threading.Lock()
_active_backend: CacheBackend | None = None
_active_signature: tuple[Any, ...] | None = None
_custom_backend_override: CacheBackend | None = None


def set_cache_backend(backend: CacheBackend | None) -> None:
    """Override the active cache backend (useful for tests)."""
    global _custom_backend_override
    with _backend_lock:
        _custom_backend_override = backend


def reset_cache_backend() -> None:
    """Reset the cached backend instance and any test override."""
    global _active_backend, _active_signature, _custom_backend_override
    with _backend_lock:
        _active_backend = None
        _active_signature = None
        _custom_backend_override = None


def get_cache_backend(config: Config | None = None) -> CacheBackend:
    """Return the active ``CacheBackend`` for ``config``."""
    global _active_backend, _active_signature
    with _backend_lock:
        if _custom_backend_override is not None:
            return _custom_backend_override

        backend_type = config.cache_backend if config else "memory"
        max_entries = config.cache_max_entries if config else 100
        cluster_name = config.hazelcast_cluster_name if config else "dev"
        members = config.hazelcast_members if config else ("127.0.0.1:5701",)
        map_prefix = config.hazelcast_map_prefix if config else "nl2sql"

        sig = (backend_type, max_entries, cluster_name, members, map_prefix)
        if _active_backend is not None and _active_signature == sig:
            return _active_backend

        if backend_type == "hazelcast":
            _active_backend = HazelcastBackend(
                cluster_name=cluster_name,
                cluster_members=members,
                map_prefix=map_prefix,
                max_entries=max_entries,
            )
        else:
            _active_backend = InMemoryBackend(max_entries=max_entries)
        _active_signature = sig
        return _active_backend

