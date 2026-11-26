import logging

import httpx

from app import http_client
from app.config import settings

logger = logging.getLogger(__name__)

# Stadia Maps hosts the open-source Valhalla router (free tier, no credit card).
ROUTE_API_URL = "https://api.stadiamaps.com/route/v1"

COSTING_MAP = {
    "walking": "pedestrian",
    "cycling": "bicycle",
}

# Valhalla error codes meaning "the points can't be connected", not a service problem.
_NO_EDGES_NEAR_POINT = {171}  # "No suitable edges near location"
_NO_PATH = {442, 443}  # "No path could be found for input"


class RouteError(Exception):
    pass


def _decode_polyline(encoded: str, precision: int = 6) -> list[tuple[float, float]]:
    """Decodes an encoded polyline (Valhalla uses 6-digit precision) into (lat, lng) pairs."""
    factor = 10**precision
    coordinates = []
    index = lat = lng = 0

    while index < len(encoded):
        for is_lat in (True, False):
            shift = result = 0
            while True:
                byte = ord(encoded[index]) - 63
                index += 1
                result |= (byte & 0x1F) << shift
                shift += 5
                if byte < 0x20:
                    break
            delta = ~(result >> 1) if result & 1 else (result >> 1)
            if is_lat:
                lat += delta
            else:
                lng += delta
        coordinates.append((lat / factor, lng / factor))

    return coordinates


def _friendly_routing_error(status_code: int, error_code: int | None) -> str:
    if error_code in _NO_EDGES_NEAR_POINT or error_code in _NO_PATH:
        return (
            "We couldn't find a walkable or bikeable path between those points. "
            "Try clicking somewhere closer to an actual road, trail, or path "
            "(not water, a building, or open field)."
        )
    if status_code in (401, 403, 429) or status_code >= 500:
        return "The routing service is unavailable right now. Please try again later."
    return "We couldn't calculate a route between those points. Please try different locations."


async def get_route(
    start: tuple[float, float],
    end: tuple[float, float],
    mode: str = "walking",
) -> dict:
    """start/end are (lat, lng). Returns coordinates as (lat, lng) pairs, distance_m, duration_s."""
    if not settings.stadia_api_key:
        raise RouteError("STADIA_API_KEY is not configured (backend/.env)")

    body = {
        "locations": [
            {"lat": start[0], "lon": start[1]},
            {"lat": end[0], "lon": end[1]},
        ],
        "costing": COSTING_MAP.get(mode, "pedestrian"),
        "units": "kilometers",
    }

    try:
        resp = await http_client.client.post(
            ROUTE_API_URL, json=body, params={"api_key": settings.stadia_api_key}
        )
    except httpx.TimeoutException:
        raise RouteError(
            "The routing service is taking too long to respond. Please try again in a moment."
        )
    except httpx.HTTPError:
        raise RouteError(
            "We couldn't reach the routing service. Please try again in a moment."
        )

    if resp.status_code != 200:
        try:
            error_code = resp.json().get("error_code")
        except ValueError:
            error_code = None
        logger.warning(
            "Routing failed: HTTP %s, error_code=%s, body=%s",
            resp.status_code,
            error_code,
            resp.text[:300],
        )
        raise RouteError(_friendly_routing_error(resp.status_code, error_code))

    trip = resp.json()["trip"]
    coordinates = []
    for leg in trip["legs"]:
        coordinates.extend(_decode_polyline(leg["shape"]))

    return {
        "coordinates": coordinates,
        "distance_m": trip["summary"]["length"] * 1000,
        "duration_s": float(trip["summary"]["time"]),
    }
