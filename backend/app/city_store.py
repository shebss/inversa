"""City-scale sighting store - proof of concept, Montreal only, GBIF + iNaturalist.

Unlike db.py's route_window_cache (a computed-response blob keyed by exact route hash),
this stores per-species stats keyed by (source, grid cell, species, year, month), queryable
by a coordinate bounding box, source, and date range. That's what lets ANY route drawn
inside a covered city be answered from the DB - not just an exact match on one of the 5
pinned hot trails.

Stores aggregates, not raw sightings: the app never displays an individual occurrence (no
per-sighting map markers - see MapView), only a per-species count/last-seen/photo. Keeping
one row per raw occurrence just to re-count it on every request was pure overhead - a row per
(grid cell, species, month) with a running count is orders of magnitude smaller and, since
reads no longer need to scan-then-truncate a large raw table, isn't capped by an arbitrary
per-query row limit the way the raw design was.

Trade-offs from aggregating:
  - Location resolution is bucketed to CELL_SIZE_DEG-sized grid cells rather than exact
    coordinates - fine at the ~0.5km route-radius scale this app queries at.
  - Date resolution is bucketed to calendar months rather than exact days - a date window
    that only partially overlaps a bucket's month still counts that whole month. Acceptable
    approximation for "roughly what's been seen around here, this time of year."

Deliberately scoped down as a proof of concept, not a general solution:
  - One city (Montreal). eBird isn't included - its public API only exposes recent (last
    30 days) sightings, no general historical/regional bulk search, and the live pipeline
    only ever calls eBird for the current window anyway (never the 6 baseline years), so
    there's no repeated-history cost to eliminate for it the way there was for GBIF and
    iNaturalist.
  - No PostGIS - a plain lat/lng grid, an approximation (not true great-circle distance),
    acceptable here but the real answer at production scale.
"""

import math
from datetime import date

from app import db

# (min_lat, min_lng, max_lat, max_lng) - roughly the island of Montreal.
CITY_BBOXES: dict[str, tuple[float, float, float, float]] = {
    "montreal": (45.40, -73.75, 45.70, -73.45),
}

# ~550m in latitude (and, at Montreal's latitude, ~400m in longitude) - sized so a query at
# the app's default 0.5km route-radius typically spans a small handful of cells rather than
# one (too coarse to matter) or dozens (too fine to save anything over raw rows).
CELL_SIZE_DEG = 0.005


def _cell_index(coord: float) -> int:
    return math.floor(coord / CELL_SIZE_DEG)


def _cell_range(min_v: float, max_v: float) -> tuple[int, int]:
    return _cell_index(min_v), _cell_index(max_v)


def _month_keys_overlapping(d1: str, d2: str) -> list[int]:
    """Every calendar month (as YYYYMM int) touched by [d1, d2], inclusive."""
    start, end = date.fromisoformat(d1), date.fromisoformat(d2)
    keys = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        keys.append(y * 100 + m)
        m += 1
        if m > 12:
            m = 1
            y += 1
    return keys


async def init_table() -> None:
    if db._pool is None:
        return
    async with db._pool.acquire() as conn:
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS city_species_stats (
                city                     TEXT NOT NULL,
                source                   TEXT NOT NULL,
                cell_lat                 INTEGER NOT NULL,
                cell_lng                 INTEGER NOT NULL,
                scientific_name          TEXT NOT NULL,
                common_name              TEXT,
                category                 TEXT,
                year                     INTEGER NOT NULL,
                month                    INTEGER NOT NULL,
                observation_count        INTEGER NOT NULL DEFAULT 0,
                most_recent_observed_on  DATE,
                photo_url                TEXT,
                source_url               TEXT,
                PRIMARY KEY (city, source, cell_lat, cell_lng, scientific_name, year, month)
            )
            """
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_city_species_stats_lookup "
            "ON city_species_stats (city, source, cell_lat, cell_lng)"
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
            "DELETE FROM city_species_stats WHERE city = $1 AND source = $2", city, source
        )
    return int(result.split()[-1])


async def has_city_data(city: str, source: str) -> bool:
    if db._pool is None:
        return False
    async with db._pool.acquire() as conn:
        return await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM city_species_stats WHERE city = $1 AND source = $2)",
            city,
            source,
        )


async def upsert_observations(city: str, records: list[dict]) -> int:
    """Folds raw sighting records into the per-(cell, species, month) aggregate, incrementing
    the running count rather than storing each sighting as its own row. Records missing a
    scientific name, date, or coordinate can't be bucketed and are skipped."""
    if db._pool is None or not records:
        return 0

    rows = []
    for r in records:
        if not (r["scientific_name"] and r["observed_on"] and r["lat"] is not None and r["lng"] is not None):
            continue
        observed_on = date.fromisoformat(r["observed_on"])
        rows.append(
            (
                r["source"],
                city,
                _cell_index(r["lat"]),
                _cell_index(r["lng"]),
                r["scientific_name"],
                r["common_name"],
                r["category"],
                observed_on.year,
                observed_on.month,
                observed_on,
                r["photo_url"],
                r["source_url"],
            )
        )
    if not rows:
        return 0

    async with db._pool.acquire() as conn:
        await conn.executemany(
            """
            INSERT INTO city_species_stats
                (source, city, cell_lat, cell_lng, scientific_name, common_name, category,
                 year, month, observation_count, most_recent_observed_on, photo_url, source_url)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 1, $10, $11, $12)
            ON CONFLICT (city, source, cell_lat, cell_lng, scientific_name, year, month)
            DO UPDATE SET
                observation_count = city_species_stats.observation_count + 1,
                common_name = COALESCE(city_species_stats.common_name, EXCLUDED.common_name),
                category = COALESCE(city_species_stats.category, EXCLUDED.category),
                most_recent_observed_on = GREATEST(
                    city_species_stats.most_recent_observed_on, EXCLUDED.most_recent_observed_on
                ),
                photo_url = CASE
                    WHEN EXCLUDED.most_recent_observed_on >= city_species_stats.most_recent_observed_on
                    THEN COALESCE(EXCLUDED.photo_url, city_species_stats.photo_url)
                    ELSE city_species_stats.photo_url
                END,
                source_url = CASE
                    WHEN EXCLUDED.most_recent_observed_on >= city_species_stats.most_recent_observed_on
                    THEN COALESCE(EXCLUDED.source_url, city_species_stats.source_url)
                    ELSE city_species_stats.source_url
                END
            """,
            rows,
        )
    return len(rows)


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
    """Returns one row per (cell, species, month) bucket overlapping the search box and date
    window - NOT pre-summed across cells/months here, so that when two overlapping sample
    points both pull in the same bucket, the caller's existing dedupe-by-source_id (keyed on
    the bucket, not the query) collapses it to one instead of double-counting."""
    if db._pool is None:
        return []

    min_lat, min_lng, max_lat, max_lng = _bbox_around(lat, lng, radius_km)
    min_cell_lat, max_cell_lat = _cell_range(min_lat, max_lat)
    min_cell_lng, max_cell_lng = _cell_range(min_lng, max_lng)

    clauses = [
        "city = $1",
        "source = $2",
        "cell_lat BETWEEN $3 AND $4",
        "cell_lng BETWEEN $5 AND $6",
    ]
    params: list = [city, source, min_cell_lat, max_cell_lat, min_cell_lng, max_cell_lng]

    if d1 and d2:
        params.append(_month_keys_overlapping(d1, d2))
        clauses.append(f"(year * 100 + month) = ANY(${len(params)}::int[])")

    query = f"""
        SELECT cell_lat, cell_lng, scientific_name, common_name, category, year, month,
               observation_count, most_recent_observed_on, photo_url, source_url
        FROM city_species_stats
        WHERE {' AND '.join(clauses)}
    """

    async with db._pool.acquire() as conn:
        rows = await conn.fetch(query, *params)

    results = []
    for r in rows:
        # Cell center, not a real coordinate - individual sightings aren't stored anymore
        # (see module docstring), this is just an approximate "roughly here" location.
        cell_lat_center = (r["cell_lat"] + 0.5) * CELL_SIZE_DEG
        cell_lng_center = (r["cell_lng"] + 0.5) * CELL_SIZE_DEG
        results.append(
            {
                "source": source,
                "source_id": (
                    f"{source}:{r['cell_lat']}:{r['cell_lng']}:"
                    f"{r['scientific_name']}:{r['year']}:{r['month']}"
                ),
                "scientific_name": r["scientific_name"],
                "common_name": r["common_name"],
                "observed_on": (
                    r["most_recent_observed_on"].isoformat()
                    if r["most_recent_observed_on"]
                    else None
                ),
                "lat": cell_lat_center,
                "lng": cell_lng_center,
                "photo_url": r["photo_url"],
                "source_url": r["source_url"],
                "category": r["category"],
                "observation_count": r["observation_count"],
            }
        )
    return results
