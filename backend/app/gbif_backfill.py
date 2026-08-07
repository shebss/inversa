"""One-time bulk ingestion into city_store's city_species_stats table. Not wired into any
live request path - this is meant to be run as a standalone script (see
scripts/backfill_montreal.py), since backfilling a city is an admin action, not something
that should be a public, unauthenticated HTTP endpoint.

Uses GBIF's /occurrence/search with a bounding box (decimalLatitude/decimalLongitude range
params) instead of fetch_gbif's point+geoDistance search, since we want broad city coverage
here rather than one route's radius.

Fetches per-year, not one undated bulk grab - GBIF's search has no reliable sort order, so
an unbounded query returns an arbitrary slice of matching records that may not span the
years the app actually queries (this bit the first version: it landed entirely in a few
months of 2026, leaving every 2020-2025 baseline-year query with zero coverage). Explicitly
windowing by year, the same way the live pipeline windows by year, guarantees each year is
represented.
"""

import asyncio
from datetime import date

import httpx

from app.taxonomy import categorize

BASE_URL = "https://api.gbif.org/v1/occurrence/search"
PAGE_SIZE = 300


def _to_record(occ: dict) -> dict | None:
    lat, lng = occ.get("decimalLatitude"), occ.get("decimalLongitude")
    if lat is None or lng is None:
        return None
    event_date = occ.get("eventDate") or ""
    key = occ.get("key")
    return {
        "source": "gbif",
        "source_id": str(key),
        "scientific_name": occ.get("species") or occ.get("scientificName"),
        "common_name": occ.get("vernacularName"),
        "observed_on": event_date[:10] or None,
        "lat": lat,
        "lng": lng,
        "photo_url": None,
        "source_url": f"https://www.gbif.org/occurrence/{key}" if key else None,
        "category": categorize(occ.get("kingdom")),
    }


async def _fetch_year(
    client: httpx.AsyncClient,
    bbox: tuple[float, float, float, float],
    d1: str,
    d2: str,
    max_records: int,
) -> list[dict]:
    min_lat, min_lng, max_lat, max_lng = bbox
    records: list[dict] = []
    offset = 0

    while len(records) < max_records:
        params = {
            "decimalLatitude": f"{min_lat},{max_lat}",
            "decimalLongitude": f"{min_lng},{max_lng}",
            "eventDate": f"{d1},{d2}",
            "hasCoordinate": "true",
            "limit": PAGE_SIZE,
            "offset": offset,
        }

        data = None
        for attempt in range(3):
            try:
                resp = await client.get(BASE_URL, params=params)
                resp.raise_for_status()
                data = resp.json()
                break
            except httpx.HTTPStatusError as e:
                if e.response.status_code < 500 or attempt == 2:
                    raise
                await asyncio.sleep(2 * (attempt + 1))
            except httpx.TransportError:
                if attempt == 2:
                    raise
                await asyncio.sleep(2 * (attempt + 1))

        results = data.get("results", [])
        if not results:
            break

        for occ in results:
            record = _to_record(occ)
            if record is not None:
                records.append(record)

        offset += PAGE_SIZE
        if data.get("endOfRecords") or offset >= max_records:
            break

    return records[:max_records]


async def backfill_bbox(
    bbox: tuple[float, float, float, float],
    years: list[int],
    records_per_year: int = 500,
) -> list[dict]:
    """Fetches up to records_per_year GBIF occurrences within bbox for each year in years,
    so the result actually spans the years the app queries (current + baseline years)
    instead of an arbitrary undated slice."""
    today = date.today()
    all_records: list[dict] = []

    async with httpx.AsyncClient(timeout=30) as client:
        for year in years:
            d1 = f"{year}-01-01"
            d2 = f"{year}-12-31" if year < today.year else today.isoformat()
            year_records = await _fetch_year(client, bbox, d1, d2, records_per_year)
            all_records.extend(year_records)

    return all_records
