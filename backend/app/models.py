from pydantic import BaseModel


class RouteSpeciesRequest(BaseModel):
    start_lat: float
    start_lng: float
    end_lat: float
    end_lng: float
    mode: str = "walking"  # "walking" | "cycling"
    radius_km: float = 0.5
    sample_interval_m: float = 750
    d1: str | None = None  # YYYY-MM-DD, inclusive start of observation window
    d2: str | None = None  # YYYY-MM-DD, inclusive end of observation window


class QuerySpeciesRequest(RouteSpeciesRequest):
    query: str
