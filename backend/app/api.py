import asyncio
import hashlib
import json
from dataclasses import asdict
from datetime import date, timedelta

import httpx
from fastapi import APIRouter, HTTPException, Request

from app import city_store, db, http_client, species_descriptions
from app.cache import nl_query_cache, route_cache, route_species_cache
from app.hot_trails import HOT_TRAILS
from app.config import settings
from app.merge import merge_species
from app.models import QuerySpeciesRequest, RouteSpeciesRequest
from app.nl_query import normalize_query, rank_species_by_query
from app.objective_query import apply as apply_objective, classify as classify_objective
from app.rate_limit import limiter
from app.routing import RouteError, get_route
from app.sampling import sample_route
from app.scoring import score_species
from app.sources.ebird import fetch_ebird
from app.sources.gbif import fetch_gbif
from app.sources.inaturalist import fetch_descriptions, fetch_inaturalist

router = APIRouter()

SOURCE_ORDER = ["inaturalist", "gbif", "ebird"]


@router.get("/api/hot-trails")
def hot_trails():
    return [asdict(t) for t in HOT_TRAILS]


def _resolve_date_window(req: RouteSpeciesRequest) -> tuple[str, str]:
    if req.d1 and req.d2:
        return req.d1, req.d2
    today = date.today()
    d1 = (today - timedelta(days=settings.default_recent_window_days)).isoformat()
    return d1, today.isoformat()


def _shift_window_to_year(d1: str, d2: str, year: int) -> tuple[str, str]:
    """Same calendar window, moved to a different year - keeps comparisons same-season.

    Shifts both dates by the same year offset (anchored on d2) rather than pinning both
    to `year` independently - a window spanning New Year's (d1 in the prior calendar year)
    would otherwise land d1 after d2 in the shifted window, an invalid inverted range.
    """
    d1_date, d2_date = date.fromisoformat(d1), date.fromisoformat(d2)
    year_offset = year - d2_date.year

    def _shift(d: date) -> date:
        target_year = d.year + year_offset
        try:
            return d.replace(year=target_year)
        except ValueError:
            return d.replace(year=target_year, day=28)

    return (_shift(d1_date).isoformat(), _shift(d2_date).isoformat())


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
    # Query text is folded in separately when building the NL cache key.
    payload.pop("query", None)
    for key in ("start_lat", "start_lng", "end_lat", "end_lng"):
        payload[key] = round(payload[key], 4)
    payload["d1"], payload["d2"] = d1, d2
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _dedupe(records: list[dict]) -> list[dict]:
    """Collapses on source_id since overlapping sample-point radii can return the same observation twice."""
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
    """Route geometry only - cached independent of date window, reused across timeline/baseline queries."""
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


async def _fetch_or_use_city_store(
    source: str,
    live_fetch,
    client: httpx.AsyncClient,
    point: tuple[float, float],
    radius_km: float,
    d1: str,
    d2: str,
) -> list[dict]:
    """Substitutes a live call with a city_species_stats query when the point falls inside a
    backfilled city for this specific source (currently Montreal, GBIF + iNaturalist - see
    city_store.py). Same record shape either way, so the rest of the pipeline
    (dedupe/merge/score) doesn't need to know which path served it."""
    city = city_store.city_for_point(point[0], point[1])
    if city and await city_store.has_city_data(city, source):
        return await city_store.query_near(city, source, point[0], point[1], radius_km, d1, d2)
    return await live_fetch(client, point, radius_km, d1, d2)


async def _fetch_gbif_for_point(
    client: httpx.AsyncClient, point: tuple[float, float], radius_km: float, d1: str, d2: str
) -> list[dict]:
    return await _fetch_or_use_city_store("gbif", fetch_gbif, client, point, radius_km, d1, d2)


async def _fetch_inaturalist_for_point(
    client: httpx.AsyncClient, point: tuple[float, float], radius_km: float, d1: str, d2: str
) -> list[dict]:
    return await _fetch_or_use_city_store(
        "inaturalist", fetch_inaturalist, client, point, radius_km, d1, d2
    )


# Names currently being backfilled in the background - prevents two overlapping requests
# for the same never-before-seen species from each kicking off their own redundant fetch.
_pending_description_fetches: set[str] = set()


async def _backfill_descriptions(client: httpx.AsyncClient, names: list[str]) -> None:
    """Fire-and-forget: fetches and permanently caches descriptions for names missing from
    species_descriptions, without making any request wait on it - see _resolve_descriptions.
    Best-effort; a name that fails here is simply tried again by whichever request next asks
    for it, since it never got marked cached."""
    try:
        fetched = await fetch_descriptions(client, names)
        await species_descriptions.set_many(fetched)
    except Exception:
        pass
    finally:
        _pending_description_fetches.difference_update(names)


async def _resolve_descriptions(
    client: httpx.AsyncClient, species_lists: list[list[dict]]
) -> dict[str, str | None]:
    """Returns whatever descriptions are already cached for the species across one or more
    lists - a fast DB read only, never a network call, so a response is never held up behind
    an iNaturalist lookup (worst case, with retries/backoff, that can take several seconds).

    Names with no cached description yet are handed to a background task instead of being
    awaited here; they'll simply have no description in *this* response and be there for
    the next one, once the backfill lands - see species_descriptions.py and
    sources/inaturalist.py:fetch_descriptions."""
    names = {s["scientific_name"] for lst in species_lists for s in lst if s.get("scientific_name")}
    if not names:
        return {}
    names = list(names)

    cached = await species_descriptions.get_many(names)
    missing = [
        name for name in names if name not in cached and name not in _pending_description_fetches
    ]
    if missing:
        _pending_description_fetches.update(missing)
        asyncio.create_task(_backfill_descriptions(client, missing))
    return cached


def _with_descriptions(species: list[dict], descriptions: dict[str, str | None]) -> list[dict]:
    return [{**s, "description": descriptions.get(s.get("scientific_name"))} for s in species]


async def _attach_descriptions(client: httpx.AsyncClient, species: list[dict]) -> list[dict]:
    return _with_descriptions(species, await _resolve_descriptions(client, [species]))


async def _fetch_species_for_window(
    req: RouteSpeciesRequest, route: dict, sample_points: list, d1: str, d2: str
) -> dict:
    """Tri-source fetch -> dedupe -> merge -> score for one route + date window."""
    cache_key = _cache_key(req, d1, d2)
    cached = route_species_cache.get(cache_key)
    if cached is not None:
        return cached

    # eBird always returns today's sightings regardless of d1/d2, so only include it
    # for the current window - otherwise it'd mislabel today's sightings as historical.
    is_current_window = d2 == date.today().isoformat()

    # Second tier beneath the in-memory cache (see db.py) - past windows are permanent
    # once fetched, since history doesn't change, so any DB hit for them is trusted. The
    # current window still needs freshness, so only trust a recent DB hit for it.
    db_hit = await db.get_cached_response(cache_key)
    if db_hit is not None:
        db_response, fetched_at = db_hit
        if not (is_current_window and db.is_stale(fetched_at)):
            route_species_cache.set(cache_key, db_response)
            return db_response

    client = http_client.client
    tasks = []
    for point in sample_points:
        tasks.append(_fetch_inaturalist_for_point(client, point, req.radius_km, d1, d2))
        tasks.append(_fetch_gbif_for_point(client, point, req.radius_km, d1, d2))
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
    await db.set_cached_response(cache_key, response)
    return response


async def _fetch_route_species(req: RouteSpeciesRequest, d1: str, d2: str) -> dict:
    route, sample_points = await _get_route_and_samples(req)
    return await _fetch_species_for_window(req, route, sample_points, d1, d2)


def _compute_previously_seen(now_species: list[dict], yearly_results: list[dict]) -> list[dict]:
    """Flags species seen in >= min_regular_years of the baseline years (each needing
    >= min_baseline_observations) but absent now - avoids flagging on a single fluky year."""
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
    """Overrides most_recent_observed_on with the true current-window date, if more recent,
    so "last seen" isn't capped by whatever historical window is being browsed. Returns a
    new list rather than mutating, since `species` may be the object stored in the cache."""
    now_last_seen = {s["scientific_name"]: s["most_recent_observed_on"] for s in now_species}

    updated = []
    for s in species:
        recent_date = now_last_seen.get(s["scientific_name"])
        if recent_date and (not s["most_recent_observed_on"] or recent_date > s["most_recent_observed_on"]):
            s = {**s, "most_recent_observed_on": recent_date}
        updated.append(s)
    return updated


@router.post("/api/route-species")
@limiter.limit(settings.route_species_rate_limit)
async def route_species(request: Request, req: RouteSpeciesRequest):
    d1, d2 = _resolve_date_window(req)
    route, sample_points = await _get_route_and_samples(req)

    today = date.today()
    now_d1 = (today - timedelta(days=settings.default_recent_window_days)).isoformat()
    now_d2 = today.isoformat()
    is_browsing_now = d1 == now_d1 and d2 == now_d2

    # "Keep an eye out" always compares to the real present, independent of the
    # timeline window being browsed.
    baseline_windows = [
        _shift_window_to_year(now_d1, now_d2, year)
        for year in range(settings.earliest_data_year, today.year)
    ]

    # None of these windows need each other's *results* to know what to fetch, only to
    # combine afterward - fire them all at once instead of waiting on the current window
    # before even starting the baseline years.
    fetch_jobs = [_fetch_species_for_window(req, route, sample_points, d1, d2)]
    if not is_browsing_now:
        fetch_jobs.append(_fetch_species_for_window(req, route, sample_points, now_d1, now_d2))
    fetch_jobs.extend(
        _fetch_species_for_window(req, route, sample_points, bd1, bd2)
        for bd1, bd2 in baseline_windows
    )
    results = await asyncio.gather(*fetch_jobs)

    descriptions = await _resolve_descriptions(http_client.client, [r["species"] for r in results])
    results = [{**r, "species": _with_descriptions(r["species"], descriptions)} for r in results]

    current = results[0]
    if is_browsing_now:
        now_species = current["species"]
        species = current["species"]
        yearly_results = results[1:]
    else:
        now_data = results[1]
        now_species = now_data["species"]
        species = _apply_true_last_seen(current["species"], now_species)
        yearly_results = results[2:]

    previously_seen = _compute_previously_seen(now_species, yearly_results)

    # New dict, not a mutation of `current` - that object is stored in the cache.
    return {**current, "species": species, "previously_seen": previously_seen}


@router.post("/api/query-species")
@limiter.limit(settings.query_species_rate_limit)
async def query_species(request: Request, req: QuerySpeciesRequest):
    d1, d2 = _resolve_date_window(req)
    route_data = await _fetch_route_species(req, d1, d2)
    route_data = {
        **route_data,
        "species": await _attach_descriptions(http_client.client, route_data["species"]),
    }

    # Objective queries (rarest, most recent, top N, plant/animal filters, ...) are pure
    # sorts over fields we've already computed - answer them directly and skip the LLM call.
    objective_match = classify_objective(req.query)
    if objective_match is not None:
        ranked = apply_objective(route_data["species"], objective_match)
        return {"species": ranked, "cached": False, "answered_by": "rule"}

    normalized_query = normalize_query(req.query)
    route_key = _cache_key(req, d1, d2)
    nl_key = hashlib.sha256(f"{route_key}:{normalized_query}".encode()).hexdigest()

    cached = nl_query_cache.get(nl_key)
    if cached is not None:
        return {"species": cached, "cached": True, "answered_by": "llm"}

    try:
        ranked = await rank_species_by_query(route_data["species"], req.query)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

    nl_query_cache.set(nl_key, ranked)
    return {"species": ranked, "cached": False, "answered_by": "llm"}
