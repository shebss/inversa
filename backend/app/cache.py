import time
from typing import Any

from app.config import settings


class TTLCache:
    def __init__(self, ttl_seconds: float = 3600):
        self._ttl = ttl_seconds
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.time() > expires_at:
            del self._store[key]
            return None
        return value

    def set(self, key: str, value: Any) -> None:
        self._store[key] = (time.time() + self._ttl, value)


route_species_cache = TTLCache(ttl_seconds=settings.cache_ttl_seconds)
nl_query_cache = TTLCache(ttl_seconds=settings.cache_ttl_seconds)
# Keyed only by (start, end, mode, sample_interval) - route geometry doesn't
# depend on date window, so this avoids re-hitting ORS when only the window changes.
route_cache = TTLCache(ttl_seconds=settings.cache_ttl_seconds)
