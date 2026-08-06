"""Curated, well-known trails. Pinned on purpose: nothing else in this app makes two
different visitors converge on the same route (start/end are picked by clicking the map),
so without a shared reference point the DB cache in db.py rarely gets reused across
sessions. These are also the list a future warming job iterates over to keep pre-fetched.

Coordinates are best-effort landmark approximations, not surveyed - worth spot-checking on
a map before relying on them for anything other than this demo.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class HotTrail:
    id: str
    label: str
    city: str
    start_lat: float
    start_lng: float
    end_lat: float
    end_lng: float
    mode: str = "walking"


HOT_TRAILS: list[HotTrail] = [
    HotTrail(
        id="nyc-central-park",
        label="Central Park",
        city="New York City",
        start_lat=40.7681,
        start_lng=-73.9819,
        end_lat=40.7947,
        end_lng=-73.9528,
    ),
    HotTrail(
        id="montreal-mount-royal",
        label="Mount Royal",
        city="Montreal",
        start_lat=45.5048,
        start_lng=-73.5772,
        end_lat=45.5048,
        end_lng=-73.5900,
    ),
    HotTrail(
        id="everglades-anhinga",
        label="Anhinga Trail",
        city="Everglades, FL",
        start_lat=25.3861,
        start_lng=-80.5928,
        end_lat=25.3875,
        end_lng=-80.5905,
    ),
    HotTrail(
        id="san-jose-guadalupe-river",
        label="Guadalupe River Park Trail",
        city="San Jose",
        start_lat=37.3300,
        start_lng=-121.8890,
        end_lat=37.3550,
        end_lng=-121.9080,
    ),
    HotTrail(
        id="san-francisco-golden-gate-park",
        label="Golden Gate Park (JFK Drive)",
        city="San Francisco",
        start_lat=37.7716,
        start_lng=-122.4601,
        end_lat=37.7694,
        end_lng=-122.5107,
    ),
]
