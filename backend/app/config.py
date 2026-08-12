from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ebird_api_key: str = ""
    google_maps_api_key: str = ""
    anthropic_api_key: str = ""
    inaturalist_user_agent: str = "wildlife-trail-explorer/0.1 (dev)"

    # Postgres connection string. Empty means "no persistence" - db.py no-ops in that case,
    # so local dev works without provisioning a database.
    database_url: str = ""

    # How long a DB-cached response for the *current* (live) window stays trustworthy before
    # a fresh live fetch is required. Past/baseline windows never expire once cached - history
    # doesn't change. Matches the in-memory TTLCache's ttl in cache.py.
    cache_ttl_seconds: int = 3600

    # Comma-separated, not JSON - so it can be typed directly into a host's env var dashboard.
    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    # Matches eBird's own ~30-day cap, so "recent" means the same thing across all three sources.
    default_recent_window_days: int = 30

    # Bounds sample-point fan-out on long routes; 30km covers most day hikes/bike rides.
    max_route_distance_m: float = 30000

    # A species last seen this many days ago scores 0.5, tuned to the 30-day default window.
    recency_half_life_days: float = 10

    # Default sort blends recency and rarity, weighted toward recency.
    recency_weight: float = 0.7
    rarity_weight: float = 0.3

    # "Previously seen" checks every same-season year back to this one (see TimelinePicker.tsx
    # for the data-density check behind the cutoff). A year counts only with at least
    # min_baseline_observations, and a species needs min_regular_years of those to be flagged.
    earliest_data_year: int = 2020
    min_baseline_observations: int = 2
    min_regular_years: int = 2
    previously_seen_limit: int = 10

    # query-species is stricter since unrecognized queries fall through to the paid Claude call.
    route_species_rate_limit: str = "20/minute"
    query_species_rate_limit: str = "10/minute"


settings = Settings()
