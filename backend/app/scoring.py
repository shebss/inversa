import math
from datetime import date

from app.config import settings


def _days_since(observed_on: str | None, today: date) -> float | None:
    if not observed_on:
        return None
    try:
        seen = date.fromisoformat(observed_on)
    except ValueError:
        return None
    return max((today - seen).days, 0)


def score_species(species_list: list[dict]) -> list[dict]:
    """Adds recency_score (exponential decay on days since last observed), rarity_score
    (1 / observation_count within this result set), and a blended score; sorts by that blend."""
    today = date.today()

    for entry in species_list:
        days_since = _days_since(entry.get("most_recent_observed_on"), today)
        recency_score = (
            math.exp(-days_since / settings.recency_half_life_days)
            if days_since is not None
            else 0.0
        )

        observation_count = entry.get("observation_count") or 1
        rarity_score = 1 / observation_count

        entry["recency_score"] = round(recency_score, 4)
        entry["rarity_score"] = round(rarity_score, 4)
        entry["score"] = round(
            recency_score * settings.recency_weight
            + rarity_score * settings.rarity_weight,
            4,
        )

    species_list.sort(key=lambda s: s["score"], reverse=True)
    return species_list
