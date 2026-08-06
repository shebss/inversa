"""One-time (or occasionally re-run) bulk ingestion into city_store's city_observations
table. Not wired into any live request path - this is meant to be run as a standalone
script (see scripts/backfill_montreal.py), since backfilling a city is an admin action,
not something that should be a public, unauthenticated HTTP endpoint.

Uses GBIF's /occurrence/search with a bounding box (decimalLatitude/decimalLongitude range
params) instead of fetch_gbif's point+geoDistance search, since we want broad city coverage
here rather than one route's radius.
"""

import asyncio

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


async def backfill_bbox(
    bbox: tuple[float, float, float, float], max_records: int = 3000
) -> list[dict]:
    """Fetches up to max_records GBIF occurrences within bbox = (min_lat, min_lng, max_lat,
    max_lng). Returns raw record dicts - caller is responsible for storing them (kept
    separate from city_store so this module has no DB dependency, easier to test/run standalone).
    """
    min_lat, min_lng, max_lat, max_lng = bbox
    records: list[dict] = []

    async with httpx.AsyncClient(timeout=30) as client:
        offset = 0
        while len(records) < max_records:
            params = {
                "decimalLatitude": f"{min_lat},{max_lat}",
                "decimalLongitude": f"{min_lng},{max_lng}",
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
