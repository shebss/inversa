import math


def _haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1 = a
    lat2, lng2 = b
    r = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    h = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def sample_route(
    coordinates: list[tuple[float, float]], interval_m: float = 750
) -> list[tuple[float, float]]:
    """Evenly-spaced sample points along a polyline, always including the first and last point."""
    if not coordinates:
        return []
    if len(coordinates) == 1:
        return [coordinates[0]]

    samples = [coordinates[0]]
    dist_since_last_sample = 0.0

    for prev, curr in zip(coordinates, coordinates[1:]):
        dist_since_last_sample += _haversine_m(prev, curr)
        if dist_since_last_sample >= interval_m:
            samples.append(curr)
            dist_since_last_sample = 0.0

    if samples[-1] != coordinates[-1]:
        samples.append(coordinates[-1])

    return samples
