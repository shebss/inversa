import asyncio
import hashlib
import json
from datetime import date, timedelta

import httpx
from fastapi import APIRouter, HTTPException

from app.cache import route_species_cache
from app.config import settings
from app.merge import merge_species
from app.models import RouteSpeciesRequest
from app.routing import RouteError, get_route
from app.sampling import sample_route
from app.sources.ebird import fetch_ebird
from app.sources.gbif import fetch_gbif
from app.sources.inaturalist import fetch_inaturalist

router = APIRouter()

SOURCE_ORDER = ["inaturalist", "gbif", "ebird"]


def _resolve_date_window(req: RouteSpeciesRequest) -> tuple[str, str]:
    if req.d1 and req.d2:
        return req.d1, req.d2
    today = date.today()
    d1 = (today - timedelta(days=settings.default_recent_window_days)).isoformat()
    return d1, today.isoformat()


def _cache_key(req: RouteSpeciesRequest, d1: str, d2: str) -> str:
    payload = req.model_dump()
    for key in ("start_lat", "start_lng", "end_lat", "end_lng"):
        payload[key] = round(payload[key], 4)
    payload["d1"], payload["d2"] = d1, d2
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _dedupe(records: list[dict]) -> list[dict]:
    """Adjacent sample-point radii overlap, so the same observation can be
    returned by more than one point - collapse on (source, source_id)."""
    seen: set[str] = set()
    deduped = []
    for record in records:
        source_id = record["source_id"]
        if source_id in seen:
            continue
        seen.add(source_id)
        deduped.append(record)
    return deduped


@router.post("/api/route-species")
async def route_species(req: RouteSpeciesRequest):
    d1, d2 = _resolve_date_window(req)
    cache_key = _cache_key(req, d1, d2)
    cached = route_species_cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        route = await get_route(
            (req.start_lat, req.start_lng), (req.end_lat, req.end_lng), req.mode
        )
    except RouteError as e:
        raise HTTPException(status_code=502, detail=str(e))

    if route["distance_m"] > settings.max_route_distance_m:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Route is {route['distance_m'] / 1000:.1f}km, which exceeds the "
                f"{settings.max_route_distance_m / 1000:.0f}km limit for this demo. "
                "Please choose a shorter route."
            ),
        )

    sample_points = sample_route(route["coordinates"], req.sample_interval_m)

    async with httpx.AsyncClient(timeout=15) as client:
        tasks = []
        for point in sample_points:
            tasks.append(fetch_inaturalist(client, point, req.radius_km, d1, d2))
            tasks.append(fetch_gbif(client, point, req.radius_km, d1, d2))
            tasks.append(fetch_ebird(client, point, req.radius_km))

        results = await asyncio.gather(*tasks, return_exceptions=True)

    observations: dict[str, list[dict]] = {source: [] for source in SOURCE_ORDER}
    errors = []
    for i, result in enumerate(results):
        source = SOURCE_ORDER[i % len(SOURCE_ORDER)]
        if isinstance(result, Exception):
            errors.append({"source": source, "error": str(result)})
            continue
        observations[source].extend(result)

    for source in SOURCE_ORDER:
        observations[source] = _dedupe(observations[source])

    species = merge_species(observations)

    response = {
        "route": {
            "coordinates": route["coordinates"],
            "distance_m": route["distance_m"],
            "duration_s": route["duration_s"],
        },
        "sample_points": sample_points,
        "date_window": {"d1": d1, "d2": d2},
        "observations": observations,
        "species": species,
        "errors": errors,
    }

    route_species_cache.set(cache_key, response)
    return response
