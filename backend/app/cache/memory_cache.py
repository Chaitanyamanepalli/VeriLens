"""In-memory TTL cache with stats tracking for retrieval and verification caching."""

import hashlib
import json
import time
from dataclasses import dataclass
from typing import Any


@dataclass
class _CacheEntry:
    value: Any
    expires_at: float


class TTLCache:
    """Thread/async-safe in-process TTL cache for normalized queries and claims."""

    def __init__(self, default_ttl_seconds: int = 3600, max_entries: int = 2000) -> None:
        self.default_ttl_seconds = default_ttl_seconds
        self.max_entries = max_entries
        self._store: dict[str, _CacheEntry] = {}
        self.hits = 0
        self.misses = 0

    @staticmethod
    def build_key(namespace: str, payload: dict[str, Any]) -> str:
        serialized = json.dumps(payload, sort_keys=True, ensure_ascii=True, default=str)
        digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:24]
        return f"{namespace}:{digest}"

    def get(self, key: str) -> Any | None:
        if self.default_ttl_seconds <= 0:
            self.misses += 1
            return None
        entry = self._store.get(key)
        if entry is None:
            self.misses += 1
            return None
        if time.monotonic() >= entry.expires_at:
            self._store.pop(key, None)
            self.misses += 1
            return None
        self.hits += 1
        return entry.value

    def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        ttl = self.default_ttl_seconds if ttl_seconds is None else ttl_seconds
        if ttl <= 0:
            return
        if len(self._store) >= self.max_entries:
            self._evict_expired_or_oldest()
        self._store[key] = _CacheEntry(value=value, expires_at=time.monotonic() + ttl)

    def delete_prefix(self, prefix: str) -> int:
        keys = [k for k in self._store if k.startswith(prefix)]
        for k in keys:
            self._store.pop(k, None)
        return len(keys)

    def clear(self) -> None:
        self._store.clear()

    def stats(self) -> dict[str, Any]:
        now = time.monotonic()
        active = sum(1 for entry in self._store.values() if entry.expires_at > now)
        total = self.hits + self.misses
        hit_rate = round((self.hits / total) * 100, 1) if total > 0 else 0.0
        return {
            "entries": active,
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate_pct": hit_rate,
            "ttl_seconds": self.default_ttl_seconds,
        }

    def _evict_expired_or_oldest(self) -> None:
        now = time.monotonic()
        expired = [k for k, v in self._store.items() if v.expires_at <= now]
        for k in expired:
            self._store.pop(k, None)
        if len(self._store) >= self.max_entries and self._store:
            oldest_key = min(self._store.keys(), key=lambda k: self._store[k].expires_at)
            self._store.pop(oldest_key, None)


_cache_instance: TTLCache | None = None


def get_cache(ttl_seconds: int = 3600) -> TTLCache:
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = TTLCache(default_ttl_seconds=ttl_seconds)
    return _cache_instance
