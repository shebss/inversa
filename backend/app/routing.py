import json
import re

import httpx

from app import http_client
from app.config import settings

ORS_BASE = "https://api.openrouteservice.org/v2/directions"

PROFILE_MAP = {
    "walking": "foot-walking",
    "cycling": "cycling-regular",
}

# ORS coordinates are 0-indexed [start, end] - matches the order we send.
_COORDINATE_LABELS = {"0": "start", "1": "end"}


class RouteError(Exception):
    pass


def _friendly_routing_error(body_text: str) -> str:
    try:
        error = json.loads(body_text).get("error", {})
    except (json.JSONDecodeError, AttributeError):
        return "We couldn't calculate a route between those points. Please try different locations."

    code = error.get("code")
    message = error.get("message", "")

    if code == 2010:
        match = re.search(r"coordinate (\d+)", message)
        label = _COORDINATE_LABELS.get(match.group(1)) if match else None
        point_desc = f"your {label} point" if label else "one of your points"
        return (
            f"We couldn't find a walkable or bikeable path near {point_desc}. "
            "Try clicking somewhere closer to an actual road, trail, or path "
            "(not water, a building, or open field)."
        )

    return "We couldn't calculate a route between those points. Please try different locations."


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

    try:
        resp = await http_client.client.post(url, json=body, headers=headers)
    except httpx.TimeoutException:
        raise RouteError(
            "The routing service is taking too long to respond. Please try again in a moment."
        )
    except httpx.HTTPError:
        raise RouteError(
            "We couldn't reach the routing service. Please try again in a moment."
        )

    if resp.status_code != 200:
        raise RouteError(_friendly_routing_error(resp.text))

    data = resp.json()
    feature = data["features"][0]
    coordinates = [(lat, lng) for lng, lat in feature["geometry"]["coordinates"]]
    summary = feature["properties"]["summary"]

    return {
        "coordinates": coordinates,
        "distance_m": summary["distance"],
        "duration_s": summary["duration"],
    }
