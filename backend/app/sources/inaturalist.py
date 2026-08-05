import httpx

from app.config import settings
from app.taxonomy import categorize

BASE_URL = "https://api.inaturalist.org/v1/observations"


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
    per_point_limit: int = 30,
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

    # Defensive sort even though the API is asked to order by observed_on
    # desc server-side - don't rely solely on that holding.
    results.sort(key=lambda r: r["observed_on"] or "", reverse=True)
    return results
