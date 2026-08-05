import asyncio
import hashlib
import json
from datetime import date, timedelta

import httpx
from fastapi import APIRouter, HTTPException

from app.cache import nl_query_cache, route_species_cache
from app.config import settings
from app.merge import merge_species
from app.models import QuerySpeciesRequest, RouteSpeciesRequest
from app.nl_query import normalize_query, rank_species_by_query
from app.routing import RouteError, get_route
from app.sampling import sample_route
from app.scoring import score_species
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
    # QuerySpeciesRequest adds a `query` field on top of RouteSpeciesRequest -
    # exclude it here so the route-level cache key only reflects route
    # parameters. The query text is folded in separately (normalized) when
    # building the NL cache key.
    payload.pop("query", None)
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


async def _fetch_route_species(req: RouteSpeciesRequest, d1: str, d2: str) -> dict:
    """The full pipeline: route -> sample -> fetch -> dedupe -> merge -> score.
    Cached under the route+window key. Shared by the plain route-species
    endpoint and the NL query endpoint, so a query never re-fetches data
    that's already sitting in the cache."""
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

    # eBird's endpoint always returns *today's* recent sightings regardless of
    # what d1/d2 is passed - it has no way to answer a historical query. For
    # any window that isn't the current one, including it would mislabel
    # today's bird sightings as belonging to the past.
    is_current_window = d2 == date.today().isoformat()

    async with httpx.AsyncClient(timeout=15) as client:
        tasks = []
        for point in sample_points:
            tasks.append(fetch_inaturalist(client, point, req.radius_km, d1, d2))
            tasks.append(fetch_gbif(client, point, req.radius_km, d1, d2))
            if is_current_window:
                tasks.append(fetch_ebird(client, point, req.radius_km))

        results = await asyncio.gather(*tasks, return_exceptions=True)

    sources_per_point = SOURCE_ORDER if is_current_window else SOURCE_ORDER[:2]

    observations: dict[str, list[dict]] = {source: [] for source in SOURCE_ORDER}
    errors = []
    for i, result in enumerate(results):
        source = sources_per_point[i % len(sources_per_point)]
        if isinstance(result, Exception):
            errors.append({"source": source, "error": str(result)})
            continue
        observations[source].extend(result)

    for source in SOURCE_ORDER:
        observations[source] = _dedupe(observations[source])

    species = score_species(merge_species(observations))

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


@router.post("/api/route-species")
async def route_species(req: RouteSpeciesRequest):
    d1, d2 = _resolve_date_window(req)
    return await _fetch_route_species(req, d1, d2)


@router.post("/api/query-species")
async def query_species(req: QuerySpeciesRequest):
    d1, d2 = _resolve_date_window(req)
    route_data = await _fetch_route_species(req, d1, d2)

    normalized_query = normalize_query(req.query)
    route_key = _cache_key(req, d1, d2)
    nl_key = hashlib.sha256(f"{route_key}:{normalized_query}".encode()).hexdigest()

    cached = nl_query_cache.get(nl_key)
    if cached is not None:
        return {"species": cached, "cached": True}

    try:
        ranked = await rank_species_by_query(route_data["species"], req.query)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

    nl_query_cache.set(nl_key, ranked)
    return {"species": ranked, "cached": False}
