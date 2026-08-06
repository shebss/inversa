"""City-scale sighting store - proof of concept, Montreal only, GBIF only.

Unlike db.py's route_window_cache (a computed-response blob keyed by exact route hash),
this stores individual raw sightings keyed by (source, source_id), queryable by a
coordinate bounding box and date. That's what lets ANY route drawn inside a covered city
be answered from the DB - not just an exact match on one of the 5 pinned hot trails.

Deliberately scoped down as a proof of concept, not a general solution:
  - One city (Montreal), one source (GBIF) - GBIF's /occurrence/search pagination and
    hasCoordinate/eventDate filters make it the most backfill-friendly of the three
    sources; iNaturalist and eBird have tighter per-request limits that would need a
    different ingestion approach.
  - No PostGIS - a plain lat/lng bounding-box filter, an approximation (not true
    great-circle distance), acceptable here but the real answer at production scale.
  - A few thousand records, not an exhaustive historical archive - proves the pattern,
    doesn't claim completeness.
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
            "ON city_observations (city, lat, lng, observed_on)"
        )


def city_for_point(lat: float, lng: float) -> str | None:
    for city, (min_lat, min_lng, max_lat, max_lng) in CITY_BBOXES.items():
        if min_lat <= lat <= max_lat and min_lng <= lng <= max_lng:
            return city
    return None


async def has_city_data(city: str) -> bool:
    if db._pool is None:
        return False
    async with db._pool.acquire() as conn:
        return await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM city_observations WHERE city = $1)", city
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
    city: str, lat: float, lng: float, radius_km: float, d1: str | None, d2: str | None
) -> list[dict]:
    if db._pool is None:
        return []

    min_lat, min_lng, max_lat, max_lng = _bbox_around(lat, lng, radius_km)
    clauses = ["city = $1", "lat BETWEEN $2 AND $3", "lng BETWEEN $4 AND $5"]
    params: list = [city, min_lat, max_lat, min_lng, max_lng]

    if d1 and d2:
        params.extend([d1, d2])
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
