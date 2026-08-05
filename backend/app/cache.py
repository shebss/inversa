import time
from typing import Any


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


route_species_cache = TTLCache(ttl_seconds=3600)
nl_query_cache = TTLCache(ttl_seconds=3600)
# Route geometry doesn't depend on date window - a separate cache keyed only
# by (start, end, mode, sample_interval) avoids re-hitting ORS every time the
# same route is queried for a different window (e.g. dragging the timeline).
route_cache = TTLCache(ttl_seconds=3600)
