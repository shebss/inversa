import httpx

from app.taxonomy import categorize

BASE_URL = "https://api.gbif.org/v1/occurrence/search"

# GBIF's occurrence search has no sort param - results come back in an
# arbitrary internal order, not by date. To surface the most recent
# observations we fetch a wide page (GBIF's per-request max) and sort
# client-side, rather than trusting the first N results to be recent.
GBIF_FETCH_LIMIT = 300


async def fetch_gbif(
    client: httpx.AsyncClient,
    point: tuple[float, float],
    radius_km: float,
    d1: str | None = None,
    d2: str | None = None,
    keep_limit: int = 30,
) -> list[dict]:
    lat, lng = point
    params = {
        "geoDistance": f"{lat},{lng},{radius_km}km",
        "hasCoordinate": "true",
        "limit": GBIF_FETCH_LIMIT,
    }
    if d1 and d2:
        params["eventDate"] = f"{d1},{d2}"

    resp = await client.get(BASE_URL, params=params)
    resp.raise_for_status()
    data = resp.json()

    raw_results = data.get("results", [])
    raw_results.sort(key=lambda occ: occ.get("eventDate") or "", reverse=True)
    raw_results = raw_results[:keep_limit]

    results = []
    for occ in raw_results:
        event_date = occ.get("eventDate") or ""
        results.append(
            {
                "source": "gbif",
                "source_id": str(occ.get("key")),
                "scientific_name": occ.get("species") or occ.get("scientificName"),
                "common_name": occ.get("vernacularName"),
                "observed_on": event_date[:10] or None,
                "lat": occ.get("decimalLatitude", lat),
                "lng": occ.get("decimalLongitude", lng),
                "photo_url": None,
                "source_url": (
                    f"https://www.gbif.org/occurrence/{occ.get('key')}"
                    if occ.get("key")
                    else None
                ),
                "category": categorize(occ.get("kingdom")),
            }
        )
    return results
