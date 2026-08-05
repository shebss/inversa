import httpx

from app.config import settings

BASE_URL = "https://api.ebird.org/v2/data/obs/geo/recent"

# eBird's radius-based "nearby observations" endpoint only covers a recent
# lookback window (max ~30 days) - it can't answer arbitrary historical date
# queries, so it's only used for the "current" view, not the timeline feature.
MAX_BACK_DAYS = 30


async def fetch_ebird(
    client: httpx.AsyncClient,
    point: tuple[float, float],
    radius_km: float,
    back_days: int = MAX_BACK_DAYS,
) -> list[dict]:
    if not settings.ebird_api_key:
        return []

    lat, lng = point
    params = {
        "lat": lat,
        "lng": lng,
        "dist": min(radius_km, 50),
        "back": min(back_days, MAX_BACK_DAYS),
    }
    headers = {"X-eBirdApiToken": settings.ebird_api_key}
    resp = await client.get(BASE_URL, params=params, headers=headers)
    resp.raise_for_status()
    data = resp.json()

    results = []
    for obs in data:
        results.append(
            {
                "source": "ebird",
                "source_id": str(obs.get("obsId") or obs.get("subId")),
                "scientific_name": obs.get("sciName"),
                "common_name": obs.get("comName"),
                "observed_on": (obs.get("obsDt") or "").split(" ")[0] or None,
                "lat": obs.get("lat", lat),
                "lng": obs.get("lng", lng),
                "photo_url": None,
                "source_url": (
                    f"https://ebird.org/species/{obs.get('speciesCode')}"
                    if obs.get("speciesCode")
                    else None
                ),
                "category": "animal",  # eBird is birds-only
            }
        )
    return results
