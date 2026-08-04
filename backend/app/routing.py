import httpx

from app.config import settings

ORS_BASE = "https://api.openrouteservice.org/v2/directions"

PROFILE_MAP = {
    "walking": "foot-walking",
    "cycling": "cycling-regular",
}


class RouteError(Exception):
    pass


async def get_route(
    start: tuple[float, float],
    end: tuple[float, float],
    mode: str = "walking",
) -> dict:
    """start/end are (lat, lng). Returns coordinates as (lat, lng) pairs, distance_m, duration_s."""
    if not settings.ors_api_key:
        raise RouteError("ORS_API_KEY is not configured (backend/.env)")

    profile = PROFILE_MAP.get(mode, "foot-walking")
    url = f"{ORS_BASE}/{profile}/geojson"
    body = {"coordinates": [[start[1], start[0]], [end[1], end[0]]]}
    headers = {"Authorization": settings.ors_api_key}

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(url, json=body, headers=headers)

    if resp.status_code != 200:
        raise RouteError(f"ORS request failed ({resp.status_code}): {resp.text[:300]}")

    data = resp.json()
    feature = data["features"][0]
    coordinates = [(lat, lng) for lng, lat in feature["geometry"]["coordinates"]]
    summary = feature["properties"]["summary"]

    return {
        "coordinates": coordinates,
        "distance_m": summary["distance"],
        "duration_s": summary["duration"],
    }
