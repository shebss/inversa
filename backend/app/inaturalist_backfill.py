"""One-time bulk ingestion into city_store's city_species_stats table, iNaturalist side -
see gbif_backfill.py for the GBIF equivalent (including why this fetches per-month rather
than one undated bulk grab per year) and city_store.py for why this exists.

Uses a bounding box (nelat/nelng/swlat/swlng) instead of fetch_inaturalist's point+radius
search, since we want broad city coverage here rather than one route's radius. Paced with a
delay between pages - iNaturalist's API guidance asks for roughly 1 request/second, unlike
GBIF which has no such expectation.

Results are requested newest-first (order_by=observed_on desc) so that, within whatever cap
is hit first, the freshest data wins - but that's exactly why a year-wide window doesn't
work: capping at a few hundred/thousand records for a whole year reliably exhausted on
Nov-Dec of that year and never reached Jan-Oct at all. Windowing per month (like
gbif_backfill.py) keeps the newest-first ordering meaningful within each month while still
guaranteeing every month gets its own capped fetch.
"""

import asyncio
import calendar
from datetime import date

import httpx

from app.config import settings
from app.taxonomy import categorize

BASE_URL = "https://api.inaturalist.org/v1/observations"
PAGE_SIZE = 200
REQUEST_DELAY_SECONDS = 1.0


def _parse_location(obs: dict) -> tuple[float, float] | None:
    location = obs.get("location")
    if not location:
        return None
    try:
        lat_str, lng_str = location.split(",")
        return float(lat_str), float(lng_str)
    except (ValueError, AttributeError):
        return None


def _to_record(obs: dict) -> dict | None:
    point = _parse_location(obs)
    if point is None:
        return None
    taxon = obs.get("taxon") or {}
    obs_id = obs.get("id")
    return {
        "source": "inaturalist",
        "source_id": str(obs_id),
        "scientific_name": taxon.get("name"),
        "common_name": taxon.get("preferred_common_name"),
        "observed_on": obs.get("observed_on"),
        "lat": point[0],
        "lng": point[1],
        "photo_url": (taxon.get("default_photo") or {}).get("square_url"),
        "source_url": f"https://www.inaturalist.org/observations/{obs_id}",
        "category": categorize(taxon.get("iconic_taxon_name")),
    }


async def _fetch_window(
    client: httpx.AsyncClient,
    headers: dict,
    bbox: tuple[float, float, float, float],
    d1: str,
    d2: str,
    max_records: int,
) -> list[dict]:
    min_lat, min_lng, max_lat, max_lng = bbox
    records: list[dict] = []
    page = 1

    while len(records) < max_records:
        params = {
            "swlat": min_lat,
            "swlng": min_lng,
            "nelat": max_lat,
            "nelng": max_lng,
            "d1": d1,
            "d2": d2,
            "per_page": PAGE_SIZE,
            "page": page,
            "order_by": "observed_on",
            "order": "desc",
            "quality_grade": "research,needs_id",
        }

        data = None
        for attempt in range(3):
            try:
                resp = await client.get(BASE_URL, params=params, headers=headers)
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

        for obs in results:
            record = _to_record(obs)
            if record is not None:
                records.append(record)

        # A short page means we've hit the end of what iNaturalist has for this window -
        # stop rather than requesting a page we know will be empty. Otherwise keep paging
        # (checked by the while condition) until max_records is actually reached, rather
        # than stopping one page early.
        if len(results) < PAGE_SIZE:
            break

        page += 1
        await asyncio.sleep(REQUEST_DELAY_SECONDS)

    return records[:max_records]


async def backfill_bbox(
    bbox: tuple[float, float, float, float],
    years: list[int],
    records_per_month: int = 150,
) -> list[dict]:
    """Fetches up to records_per_month iNaturalist observations within bbox for each
    (year, month) pair, so the result actually spans every month of every requested year -
    see module docstring for why year-wide windowing doesn't achieve that."""
    today = date.today()
    headers = {"User-Agent": settings.inaturalist_user_agent}
    all_records: list[dict] = []

    async with httpx.AsyncClient(timeout=30) as client:
        for year in years:
            last_month = today.month if year == today.year else 12
            for month in range(1, last_month + 1):
                d1 = date(year, month, 1).isoformat()
                d2 = (
                    today
                    if year == today.year and month == today.month
                    else date(year, month, calendar.monthrange(year, month)[1])
                ).isoformat()
                month_records = await _fetch_window(
                    client, headers, bbox, d1, d2, records_per_month
                )
                all_records.extend(month_records)
                await asyncio.sleep(REQUEST_DELAY_SECONDS)

    return all_records
