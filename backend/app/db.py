"""Postgres-backed second cache tier, underneath the in-memory route_species_cache.

Exists to survive what the in-memory cache can't: a server restart, or - on Render's
free tier - the service sleeping after 15 minutes idle and wiping process memory. Without
this, an evaluator opening the demo after any idle period pays the full live-fetch cost
every time, including the 6-year "keep an eye out" baseline fan-out in api.py.

Stores exactly the response dict api.py already computes and caches in memory, keyed by
the same cache_key - this is a persisted response cache, not a queryable observation store.
If DATABASE_URL isn't set, every function here no-ops, so local dev works without Postgres.
"""

import json
from datetime import datetime, timezone

import asyncpg

from app.config import settings

_pool: asyncpg.Pool | None = None


async def init_pool() -> None:
    global _pool
    if not settings.database_url:
        return
    try:
        _pool = await asyncpg.create_pool(settings.database_url, min_size=1, max_size=5)
        async with _pool.acquire() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS route_window_cache (
                    cache_key  TEXT PRIMARY KEY,
                    response   TEXT NOT NULL,
                    fetched_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )

        # Local import: city_store/species_descriptions import this module for the pool, so
        # importing them back at module load time here would be circular.
        from app import city_store, species_descriptions

        await city_store.init_table()
        await species_descriptions.init_table()
    except Exception:
        # Persistence is a perf/durability nice-to-have, not a hard dependency - if the DB
        # is unreachable, fall back to in-memory-only caching rather than failing startup.
        _pool = None


async def close_pool() -> None:
    if _pool is not None:
        await _pool.close()


async def get_cached_response(cache_key: str) -> tuple[dict, datetime] | None:
    if _pool is None:
        return None
    async with _pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT response, fetched_at FROM route_window_cache WHERE cache_key = $1",
            cache_key,
        )
    if row is None:
        return None
    return json.loads(row["response"]), row["fetched_at"]


async def set_cached_response(cache_key: str, response: dict) -> None:
    if _pool is None:
        return
    async with _pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO route_window_cache (cache_key, response, fetched_at)
            VALUES ($1, $2, now())
            ON CONFLICT (cache_key) DO UPDATE SET response = EXCLUDED.response, fetched_at = now()
            """,
            cache_key,
            json.dumps(response),
        )


def is_stale(fetched_at: datetime) -> bool:
    return (datetime.now(timezone.utc) - fetched_at).total_seconds() > settings.cache_ttl_seconds
