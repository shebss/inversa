"""City-scale sighting store - proof of concept, Montreal only, GBIF + iNaturalist.

Unlike db.py's route_window_cache (a computed-response blob keyed by exact route hash),
this stores individual raw sightings keyed by (source, source_id), queryable by a
coordinate bounding box, source, and date. That's what lets ANY route drawn inside a
covered city be answered from the DB - not just an exact match on one of the 5 pinned
hot trails.

Deliberately scoped down as a proof of concept, not a general solution:
  - One city (Montreal). eBird isn't included - its public API only exposes recent (last
    30 days) sightings, no general historical/regional bulk search, and the live pipeline
    only ever calls eBird for the current window anyway (never the 6 baseline years), so
    there's no repeated-history cost to eliminate for it the way there was for GBIF and
    iNaturalist.
  - No PostGIS - a plain lat/lng bounding-box filter, an approximation (not true
    great-circle distance), acceptable here but the real answer at production scale.
  - A few thousand records per source, not an exhaustive historical archive - proves the
    pattern, doesn't claim completeness.
"""

import math
from datetime import date

from app import db

# (min_lat, min_lng, max_lat, max_lng) - roughly the island of Montreal.
CITY_BBOXES: dict[str, tuple[float, float, float, float]] = {
    "montreal": (45.40, -73.75, 45.70, -73.45),
}


async def init_table() -> None:
    if db._pool is None:
        return
    async with db._pool.acquire() as conn:
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS city_observations (
                source          TEXT NOT NULL,
                source_id       TEXT NOT NULL,
                city            TEXT NOT NULL,
                scientific_name TEXT,
                common_name     TEXT,
                category        TEXT,
                observed_on     DATE,
                lat             DOUBLE PRECISION NOT NULL,
                lng             DOUBLE PRECISION NOT NULL,
                photo_url       TEXT,
                source_url      TEXT,
                fetched_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
                PRIMARY KEY (source, source_id)
            )
            """
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_city_obs_lookup "
            "ON city_observations (city, source, lat, lng, observed_on)"
        )


def city_for_point(lat: float, lng: float) -> str | None:
    for city, (min_lat, min_lng, max_lat, max_lng) in CITY_BBOXES.items():
        if min_lat <= lat <= max_lat and min_lng <= lng <= max_lng:
            return city
    return None


async def clear_city(city: str, source: str) -> int:
    """Deletes existing rows before a re-backfill, so a corrected fetch (e.g. one that now
    spans the right years) doesn't just accumulate alongside a previous, wrongly-scoped run."""
    if db._pool is None:
        return 0
    async with db._pool.acquire() as conn:
        result = await conn.execute(
            "DELETE FROM city_observations WHERE city = $1 AND source = $2", city, source
        )
    return int(result.split()[-1])


async def has_city_data(city: str, source: str) -> bool:
    if db._pool is None:
        return False
    async with db._pool.acquire() as conn:
        return await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM city_observations WHERE city = $1 AND source = $2)",
            city,
            source,
        )


async def upsert_observations(city: str, records: list[dict]) -> int:
    if db._pool is None or not records:
        return 0
    async with db._pool.acquire() as conn:
        await conn.executemany(
            """
            INSERT INTO city_observations
                (source, source_id, city, scientific_name, common_name, category,
                 observed_on, lat, lng, photo_url, source_url)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            ON CONFLICT (source, source_id) DO UPDATE SET
                scientific_name = EXCLUDED.scientific_name,
                common_name = EXCLUDED.common_name,
                category = EXCLUDED.category,
                observed_on = EXCLUDED.observed_on
            """,
            [
                (
                    r["source"],
                    r["source_id"],
                    city,
                    r["scientific_name"],
                    r["common_name"],
                    r["category"],
                    # asyncpg needs an actual date object for a DATE column, not the ISO
                    # string every other layer of this app uses for dates.
                    date.fromisoformat(r["observed_on"]) if r["observed_on"] else None,
                    r["lat"],
                    r["lng"],
                    r["photo_url"],
                    r["source_url"],
                )
                for r in records
            ],
        )
    return len(records)


def _bbox_around(lat: float, lng: float, radius_km: float) -> tuple[float, float, float, float]:
    """Degrees-per-km approximation, not great-circle distance - fine for a bounding-box
    prefilter at this scope, see the module docstring."""
    lat_delta = radius_km / 111.0
    lng_delta = radius_km / (111.0 * max(math.cos(math.radians(lat)), 0.01))
    return (lat - lat_delta, lng - lng_delta, lat + lat_delta, lng + lng_delta)


async def query_near(
    city: str,
    source: str,
    lat: float,
    lng: float,
    radius_km: float,
    d1: str | None,
    d2: str | None,
) -> list[dict]:
    if db._pool is None:
        return []

    min_lat, min_lng, max_lat, max_lng = _bbox_around(lat, lng, radius_km)
    clauses = ["city = $1", "source = $2", "lat BETWEEN $3 AND $4", "lng BETWEEN $5 AND $6"]
    params: list = [city, source, min_lat, max_lat, min_lng, max_lng]

    if d1 and d2:
        # asyncpg needs actual date objects for a DATE column, not the ISO strings every
        # other layer of this app uses for dates (bit us the same way in upsert_observations).
        params.extend([date.fromisoformat(d1), date.fromisoformat(d2)])
        clauses.append(f"observed_on BETWEEN ${len(params) - 1} AND ${len(params)}")

    query = f"""
        SELECT source, source_id, scientific_name, common_name, category,
               observed_on, lat, lng, photo_url, source_url
        FROM city_observations
        WHERE {' AND '.join(clauses)}
        ORDER BY observed_on DESC
        LIMIT 30
    """

    async with db._pool.acquire() as conn:
        rows = await conn.fetch(query, *params)

    return [
        {
            "source": r["source"],
            "source_id": r["source_id"],
            "scientific_name": r["scientific_name"],
            "common_name": r["common_name"],
            "observed_on": r["observed_on"].isoformat() if r["observed_on"] else None,
            "lat": r["lat"],
            "lng": r["lng"],
            "photo_url": r["photo_url"],
            "source_url": r["source_url"],
            "category": r["category"],
        }
        for r in rows
    ]
