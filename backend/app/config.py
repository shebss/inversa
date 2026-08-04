from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ebird_api_key: str = ""
    ors_api_key: str = ""
    inaturalist_user_agent: str = "wildlife-trail-explorer/0.1 (dev)"

    cors_origins: list[str] = ["http://localhost:5173"]

    # When a request doesn't specify d1/d2, queries default to this rolling
    # window instead of "all time" - this is what actually makes "recency"
    # correct: it's a real server-side filter on the source APIs, not a sort
    # applied after the fact to whatever page happened to come back.
    # Matches eBird's own ~30-day cap on its recent-observations endpoint,
    # so "recent" means roughly the same thing across all three sources,
    # and avoids blending sightings across multiple seasons.
    default_recent_window_days: int = 30

    # Caps the route/sample-point fan-out: without this, a very long route
    # (e.g. a 50km+ bike route) generates dozens of sample points, each
    # firing 3 concurrent source requests - slow, and enough of a burst to
    # risk getting throttled by iNaturalist/GBIF. 30km comfortably covers a
    # long day hike or a solid bike ride while keeping fan-out bounded.
    max_route_distance_m: float = 30000


settings = Settings()
