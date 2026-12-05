import json
import logging
import re

import httpx

from app import http_client
from app.config import settings

logger = logging.getLogger(__name__)

# api.openrouteservice.org was retired on 2026-11-24 (returns 410 Gone) in favour of api.heigit.org.
ORS_BASE = "https://api.heigit.org/openrouteservice/v2/directions"

PROFILE_MAP = {
    "walking": "foot-walking",
    "cycling": "cycling-regular",
}

# ORS coordinates are 0-indexed [start, end] - matches the order we send.
_COORDINATE_LABELS = {"0": "start", "1": "end"}

# ORS error codes meaning "the points can't be connected", not a service problem.
_POINT_NOT_ROUTABLE = 2010  # "Could not find routable point within a radius..."
_NO_ROUTE_FOUND = 2009  # "Route could not be found"


class RouteError(Exception):
    pass


def _friendly_routing_error(status_code: int, body_text: str) -> str:
    if status_code in (401, 403, 410, 429) or status_code >= 500:
        return "The routing service is unavailable right now. Please try again later."

    try:
        error = json.loads(body_text).get("error", {})
    except (json.JSONDecodeError, AttributeError):
        error = {}
    if not isinstance(error, dict):
        error = {}

    code = error.get("code")
    message = error.get("message", "")

    if code == _POINT_NOT_ROUTABLE:
        match = re.search(r"coordinate (\d+)", message)
        label = _COORDINATE_LABELS.get(match.group(1)) if match else None
        point_desc = f"your {label} point" if label else "one of your points"
        return (
            f"We couldn't find a walkable or bikeable path near {point_desc}. "
            "Try clicking somewhere closer to an actual road, trail, or path "
            "(not water, a building, or open field)."
        )

    if code == _NO_ROUTE_FOUND:
        return (
            "We couldn't find a walkable or bikeable path between those points. "
            "Please try different locations."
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
        logger.warning("Routing failed: ORS request timed out")
        raise RouteError(
            "The routing service is taking too long to respond. Please try again in a moment."
        )
    except httpx.HTTPError as e:
        logger.warning("Routing failed: could not reach ORS (%s)", e)
        raise RouteError(
            "We couldn't reach the routing service. Please try again in a moment."
        )

    if resp.status_code != 200:
        logger.warning(
            "Routing failed: HTTP %s, body=%s", resp.status_code, resp.text[:300]
        )
        raise RouteError(_friendly_routing_error(resp.status_code, resp.text))

    data = resp.json()
    feature = data["features"][0]
    coordinates = [(lat, lng) for lng, lat in feature["geometry"]["coordinates"]]
    summary = feature["properties"]["summary"]

    return {
        "coordinates": coordinates,
        "distance_m": summary["distance"],
        "duration_s": summary["duration"],
    }
