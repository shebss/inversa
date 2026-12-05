import asyncio
import re

import httpx

from app.config import settings
from app.taxonomy import categorize

BASE_URL = "https://api.inaturalist.org/v1/observations"
TAXA_URL = "https://api.inaturalist.org/v1/taxa"

# Keeps card copy skimmable and bounds how much of a Wikipedia paragraph we store/ship.
DESCRIPTION_MAX_CHARS = 220

# Bounds concurrent name-resolution requests against iNaturalist's public API - there's no
# batch "search by name" endpoint, only batch "fetch by id", so resolving names one request
# each is unavoidable. Kept modest (plus the retry/backoff below) since a large cold batch
# (many never-before-seen species at once) was observed tripping iNaturalist's rate limit at
# higher concurrency - see fetch_descriptions' docstring.
_NAME_LOOKUP_CONCURRENCY = 3

# iNaturalist's /taxa/{ids} accepts a comma-separated list; keeping chunks modest avoids an
# overlong URL and an overlong single response.
_TAXA_DETAIL_CHUNK_SIZE = 30

_MAX_RETRIES = 3
_RETRY_BACKOFF_S = 1.5

_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")


async def _get_with_retry(
    client: httpx.AsyncClient, url: str, params: dict | None, headers: dict
) -> httpx.Response | None:
    """GETs with retry/backoff on 429 and 5xx - a transient rate-limit or server hiccup here
    must never look the same as a confirmed "no such taxon", since the caller permanently
    caches confirmed misses. Returns None only once retries are exhausted, which the caller
    treats as "unresolved, try again on a future request" rather than "not found"."""
    for attempt in range(_MAX_RETRIES):
        try:
            resp = await client.get(url, params=params, headers=headers)
        except httpx.HTTPError:
            resp = None
        if resp is not None and resp.status_code == 200:
            return resp
        if resp is not None and resp.status_code < 500 and resp.status_code != 429:
            return resp  # a real 4xx (e.g. 404) - no point retrying
        if attempt < _MAX_RETRIES - 1:
            retry_after = resp.headers.get("Retry-After") if resp is not None else None
            try:
                delay = float(retry_after) if retry_after else _RETRY_BACKOFF_S * (2**attempt)
            except ValueError:
                delay = _RETRY_BACKOFF_S * (2**attempt)
            await asyncio.sleep(delay)
    return None


def _parse_location(obs: dict, fallback: tuple[float, float]) -> tuple[float, float]:
    location = obs.get("location")
    if not location:
        return fallback
    try:
        lat_str, lng_str = location.split(",")
        return float(lat_str), float(lng_str)
    except (ValueError, AttributeError):
        return fallback


async def fetch_inaturalist(
    client: httpx.AsyncClient,
    point: tuple[float, float],
    radius_km: float,
    d1: str | None = None,
    d2: str | None = None,
    per_point_limit: int = 100,
) -> list[dict]:
    lat, lng = point
    params = {
        "lat": lat,
        "lng": lng,
        "radius": radius_km,
        "per_page": per_point_limit,
        "order_by": "observed_on",
        "order": "desc",
        "quality_grade": "research,needs_id",
    }
    if d1:
        params["d1"] = d1
    if d2:
        params["d2"] = d2

    headers = {"User-Agent": settings.inaturalist_user_agent}
    resp = await client.get(BASE_URL, params=params, headers=headers)
    resp.raise_for_status()
    data = resp.json()

    results = []
    for obs in data.get("results", []):
        taxon = obs.get("taxon") or {}
        obs_lat, obs_lng = _parse_location(obs, fallback=(lat, lng))
        results.append(
            {
                "source": "inaturalist",
                "source_id": str(obs.get("id")),
                "scientific_name": taxon.get("name"),
                "common_name": taxon.get("preferred_common_name"),
                "observed_on": obs.get("observed_on"),
                "lat": obs_lat,
                "lng": obs_lng,
                "photo_url": (taxon.get("default_photo") or {}).get("square_url"),
                "source_url": f"https://www.inaturalist.org/observations/{obs.get('id')}",
                "category": categorize(taxon.get("iconic_taxon_name")),
            }
        )

    # Defensive sort - don't rely solely on the API's server-side ordering.
    results.sort(key=lambda r: r["observed_on"] or "", reverse=True)
    return results


def _clean_summary(html: str | None) -> str | None:
    if not html:
        return None
    text = _WHITESPACE_RE.sub(" ", _TAG_RE.sub("", html)).strip()
    if not text:
        return None
    if len(text) <= DESCRIPTION_MAX_CHARS:
        return text
    truncated = text[:DESCRIPTION_MAX_CHARS]
    last_space = truncated.rfind(" ")
    if last_space > 0:
        truncated = truncated[:last_space]
    return truncated.rstrip(",.;: ") + "…"


async def _resolve_taxon_id(
    client: httpx.AsyncClient, semaphore: asyncio.Semaphore, name: str
) -> tuple[str, int | None, bool]:
    """Third element is `confirmed`: True means the API gave a real answer (a match or a
    genuine no-match) safe to cache permanently; False means retries were exhausted without
    one, and the name should be left for a future request to try again."""
    headers = {"User-Agent": settings.inaturalist_user_agent}
    params = {"q": name, "rank": "species", "is_active": "true", "per_page": 1}
    async with semaphore:
        resp = await _get_with_retry(client, TAXA_URL, params, headers)
    if resp is None or resp.status_code != 200:
        return name, None, False
    results = resp.json().get("results") or []
    return name, (results[0]["id"] if results else None), True


async def fetch_descriptions(
    client: httpx.AsyncClient, scientific_names: list[str]
) -> dict[str, str | None]:
    """Looks up a short description per scientific name against iNaturalist's general
    taxonomy, regardless of which source(s) actually reported sightings of it - so coverage
    doesn't depend on iNaturalist specifically having been the one to see this species here.

    Only confirmed results (a real match, or a genuine "iNaturalist has no such taxon") are
    returned; a name that couldn't be resolved even after retries (persistent rate-limiting,
    an outage) is simply omitted rather than returned as None, since the caller persists
    every entry it gets back as a permanent cache row - an omitted name just gets tried again
    on a later request instead of being wrongly recorded as "no description exists"."""
    if not scientific_names:
        return {}

    semaphore = asyncio.Semaphore(_NAME_LOOKUP_CONCURRENCY)
    resolved = await asyncio.gather(
        *(_resolve_taxon_id(client, semaphore, name) for name in scientific_names)
    )

    id_to_name: dict[int, str] = {}
    descriptions: dict[str, str | None] = {}
    for name, taxon_id, confirmed in resolved:
        if not confirmed:
            continue
        if taxon_id is None:
            descriptions[name] = None
        else:
            id_to_name[taxon_id] = name

    headers = {"User-Agent": settings.inaturalist_user_agent}
    ids = list(id_to_name)
    for i in range(0, len(ids), _TAXA_DETAIL_CHUNK_SIZE):
        chunk = ids[i : i + _TAXA_DETAIL_CHUNK_SIZE]
        resp = await _get_with_retry(
            client, f"{TAXA_URL}/{','.join(str(t) for t in chunk)}", None, headers
        )
        chunk_confirmed = resp is not None and resp.status_code == 200
        chunk_results = resp.json().get("results") or [] if chunk_confirmed else []
        for taxon in chunk_results:
            name = id_to_name.get(taxon.get("id"))
            if name:
                descriptions[name] = _clean_summary(taxon.get("wikipedia_summary"))
        if chunk_confirmed:
            # Any id that didn't come back in this (successful) response is a genuine miss
            # (removed/merged taxon) - safe to cache as "no description".
            for taxon_id in chunk:
                descriptions.setdefault(id_to_name[taxon_id], None)
        # else: leave this chunk's names out entirely - retries were exhausted, so nothing
        # here is confirmed either way; a future request will try them again.

    return descriptions
