from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ebird_api_key: str = ""
    ors_api_key: str = ""
    anthropic_api_key: str = ""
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

    # Recency decay: a species last seen this many days ago scores 0.5;
    # by 3x this it's down near 0.05. Tuned to the 30-day default window -
    # a sighting from today should clearly outrank one from three weeks ago.
    recency_half_life_days: float = 10

    # Default sort blends recency and rarity, weighted toward recency to
    # match the product's "what's being seen right now" framing.
    recency_weight: float = 0.7
    rarity_weight: float = 0.3

    # "Previously seen" comparison: checks every year back to this one (same
    # as the timeline's own earliest year - see TimelinePicker.tsx for the
    # empirical data-density check behind that cutoff) in the same-season
    # window, rather than just one prior year. A species needs at least
    # min_baseline_observations in a given year to count for that year, and
    # needs to qualify in at least min_regular_years of them to be flagged -
    # a single fluky absent (or present) year isn't enough either way.
    earliest_data_year: int = 2020
    min_baseline_observations: int = 2
    min_regular_years: int = 2
    previously_seen_limit: int = 10


settings = Settings()
