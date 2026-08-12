import httpx

from app import http_client
from app.config import settings

ROUTES_API_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
FIELD_MASK = "routes.distanceMeters,routes.duration,routes.polyline.encodedPolyline"

PROFILE_MAP = {
    "walking": "WALK",
    "cycling": "BICYCLE",
}


class RouteError(Exception):
    pass


def _decode_polyline(encoded: str) -> list[tuple[float, float]]:
    """Decodes Google's encoded polyline format into (lat, lng) pairs."""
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
        coordinates.append((lat / 1e5, lng / 1e5))

    return coordinates


def _friendly_routing_error(status: str) -> str:
    if status in ("NOT_FOUND", "OUT_OF_RANGE", ""):
        return (
            "We couldn't find a walkable or bikeable path between those points. "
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
    if not settings.google_maps_api_key:
        raise RouteError("GOOGLE_MAPS_API_KEY is not configured (backend/.env)")

    travel_mode = PROFILE_MAP.get(mode, "WALK")
    body = {
        "origin": {"location": {"latLng": {"latitude": start[0], "longitude": start[1]}}},
        "destination": {"location": {"latLng": {"latitude": end[0], "longitude": end[1]}}},
        "travelMode": travel_mode,
    }
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": settings.google_maps_api_key,
        "X-Goog-FieldMask": FIELD_MASK,
    }

    try:
        resp = await http_client.client.post(ROUTES_API_URL, json=body, headers=headers)
    except httpx.TimeoutException:
        raise RouteError(
            "The routing service is taking too long to respond. Please try again in a moment."
        )
    except httpx.HTTPError:
        raise RouteError(
            "We couldn't reach the routing service. Please try again in a moment."
        )

    data = resp.json()

    if resp.status_code != 200:
        raise RouteError(_friendly_routing_error(data.get("error", {}).get("status", "")))

    routes = data.get("routes")
    if not routes:
        raise RouteError(_friendly_routing_error("NOT_FOUND"))

    route = routes[0]
    coordinates = _decode_polyline(route["polyline"]["encodedPolyline"])

    return {
        "coordinates": coordinates,
        "distance_m": route["distanceMeters"],
        "duration_s": float(route["duration"].rstrip("s")),
    }
