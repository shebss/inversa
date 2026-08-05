import asyncio
import hashlib
import json
from datetime import date, timedelta

import httpx
from fastapi import APIRouter, HTTPException

from app.cache import nl_query_cache, route_cache, route_species_cache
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


def _shift_window_to_year(d1: str, d2: str, year: int) -> tuple[str, str]:
    """Same calendar window, moved to a different year - always a
    same-season comparison, never a mismatched one (e.g. summer vs. spring),
    so migratory/seasonal species aren't flagged as "missing" just because
    two windows land in different parts of the year."""

    def _shift(d: date) -> date:
        try:
            return d.replace(year=year)
        except ValueError:
            # Feb 29 falling on a non-leap target year.
            return d.replace(year=year, day=28)

    return (
        _shift(date.fromisoformat(d1)).isoformat(),
        _shift(date.fromisoformat(d2)).isoformat(),
    )


def _route_cache_key(req: RouteSpeciesRequest) -> str:
    payload = {
        "start_lat": round(req.start_lat, 4),
        "start_lng": round(req.start_lng, 4),
        "end_lat": round(req.end_lat, 4),
        "end_lng": round(req.end_lng, 4),
        "mode": req.mode,
        "sample_interval_m": req.sample_interval_m,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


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


async def _get_route_and_samples(req: RouteSpeciesRequest) -> tuple[dict, list]:
    """Route geometry only - independent of date window, so it's cached
    separately and reused across every window queried for the same route
    (current view, timeline scrubbing, and the "previously seen" baseline)."""
    cache_key = _route_cache_key(req)
    cached = route_cache.get(cache_key)
    if cached is not None:
        return cached["route"], cached["sample_points"]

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
    route_cache.set(cache_key, {"route": route, "sample_points": sample_points})
    return route, sample_points


async def _fetch_species_for_window(
    req: RouteSpeciesRequest, route: dict, sample_points: list, d1: str, d2: str
) -> dict:
    """Tri-source fetch -> dedupe -> merge -> score for one route + date
    window. Cached under the route+window key."""
    cache_key = _cache_key(req, d1, d2)
    cached = route_species_cache.get(cache_key)
    if cached is not None:
        return cached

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


async def _fetch_route_species(req: RouteSpeciesRequest, d1: str, d2: str) -> dict:
    route, sample_points = await _get_route_and_samples(req)
    return await _fetch_species_for_window(req, route, sample_points, d1, d2)


def _compute_previously_seen(now_species: list[dict], yearly_results: list[dict]) -> list[dict]:
    """Aggregates the same-season window across every baseline year: a
    species must clear min_baseline_observations in a given year to count
    for that year, and must qualify in at least min_regular_years of them to
    be flagged - a single unusually good (or bad) year isn't enough on its
    own, in either direction."""
    now_names = {s["scientific_name"] for s in now_species}

    by_species: dict[str, dict] = {}
    for yearly in yearly_results:
        for s in yearly["species"]:
            if s["observation_count"] < settings.min_baseline_observations:
                continue
            name = s["scientific_name"]
            entry = by_species.setdefault(name, {**s, "years_seen": 0, "observation_count": 0})
            entry["years_seen"] += 1
            entry["observation_count"] += s["observation_count"]
            if not entry["most_recent_observed_on"] or (
                s["most_recent_observed_on"] or ""
            ) > entry["most_recent_observed_on"]:
                entry["most_recent_observed_on"] = s["most_recent_observed_on"]

    years_checked = len(yearly_results)
    flagged = [
        {**entry, "years_checked": years_checked}
        for name, entry in by_species.items()
        if entry["years_seen"] >= settings.min_regular_years and name not in now_names
    ]
    flagged.sort(key=lambda s: (s["years_seen"], s["observation_count"]), reverse=True)
    return flagged[: settings.previously_seen_limit]


def _apply_true_last_seen(species: list[dict], now_species: list[dict]) -> list[dict]:
    """"Last seen" shouldn't be artificially capped by whatever historical
    window is being browsed - if a species browsed at, say, August 2024 has
    also been seen in the current ~30-day window, show that more recent
    date instead of the older one from the browsed window. Returns a new
    list/dicts rather than mutating in place, since `species` may be the
    same object stored in the response cache."""
    now_last_seen = {s["scientific_name"]: s["most_recent_observed_on"] for s in now_species}

    updated = []
    for s in species:
        recent_date = now_last_seen.get(s["scientific_name"])
        if recent_date and (not s["most_recent_observed_on"] or recent_date > s["most_recent_observed_on"]):
            s = {**s, "most_recent_observed_on": recent_date}
        updated.append(s)
    return updated


@router.post("/api/route-species")
async def route_species(req: RouteSpeciesRequest):
    d1, d2 = _resolve_date_window(req)
    route, sample_points = await _get_route_and_samples(req)
    current = await _fetch_species_for_window(req, route, sample_points, d1, d2)

    today = date.today()
    now_d1 = (today - timedelta(days=settings.default_recent_window_days)).isoformat()
    now_d2 = today.isoformat()

    if d1 == now_d1 and d2 == now_d2:
        now_species = current["species"]
        species = current["species"]
    else:
        now_data = await _fetch_species_for_window(req, route, sample_points, now_d1, now_d2)
        now_species = now_data["species"]
        species = _apply_true_last_seen(current["species"], now_species)

    # "Keep an eye out" always compares the real present to the same season
    # across every prior year back to earliest_data_year - independent of
    # whatever window is being browsed via the timeline. It's an actionable
    # "go look for this" prompt, which only makes sense relative to now, not
    # to some past window someone is scrubbing through out of curiosity.
    # Fired concurrently rather than one-at-a-time, since each additional
    # year is otherwise a fully sequential extra round trip.
    baseline_windows = [
        _shift_window_to_year(now_d1, now_d2, year)
        for year in range(settings.earliest_data_year, today.year)
    ]
    yearly_results = await asyncio.gather(
        *[
            _fetch_species_for_window(req, route, sample_points, bd1, bd2)
            for bd1, bd2 in baseline_windows
        ]
    )
    previously_seen = _compute_previously_seen(now_species, yearly_results)

    # Build a new response dict rather than mutating `current` - it's the
    # same object cached under this window's key, and mutating it would
    # corrupt future cache hits with data computed for this specific request.
    return {**current, "species": species, "previously_seen": previously_seen}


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
