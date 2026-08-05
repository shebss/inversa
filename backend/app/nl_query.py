import json

from anthropic import AsyncAnthropic
from pydantic import BaseModel, ConfigDict

from app.config import settings

MODEL = "claude-opus-5"

# Only send the model's own top-N (species is already sorted by recency/rarity
# score) rather than the full deduped list - keeps prompt/response tokens
# bounded on routes with hundreds of species.
MAX_SPECIES_SENT = 60

SYSTEM_PROMPT = """You are ranking a list of wildlife species observed along a trail, based on a user's request.

The request may be objective ("rarest", "most recent") or subjective/playful \
("goofiest", "prettiest", "most colorful"). There are no photos - for \
subjective requests, use your general knowledge of what each species \
typically looks like and how it behaves.

Given the species list and the user's request:
- Return the species that best satisfy the request, best match first.
- If the request implies a filter (e.g. "birds only", "only the rare ones"), \
exclude species that don't match - don't just reorder the full list.
- If the request doesn't imply a filter, return the full list reordered.
- For each species, give a short one-sentence reason tied to this specific request.
- Only use scientific_name values that appear in the provided list - never invent one."""


class RankedEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scientific_name: str
    reason: str


class QueryRanking(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ranked: list[RankedEntry]


def normalize_query(query: str) -> str:
    return " ".join(query.strip().lower().split())


def _compact_species(species: list[dict]) -> list[dict]:
    return [
        {
            "scientific_name": s["scientific_name"],
            "common_name": s.get("common_name"),
            "observation_count": s.get("observation_count"),
            "recency_score": s.get("recency_score"),
            "rarity_score": s.get("rarity_score"),
            "sources": s.get("sources"),
        }
        for s in species[:MAX_SPECIES_SENT]
    ]


async def rank_species_by_query(species: list[dict], query: str) -> list[dict]:
    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not configured (backend/.env)")

    by_name = {s["scientific_name"]: s for s in species}
    compact = _compact_species(species)

    client = AsyncAnthropic(api_key=settings.anthropic_api_key)
    response = await client.messages.create(
        model=MODEL,
        max_tokens=4096,
        output_config={
            "effort": "low",
            "format": {
                "type": "json_schema",
                "schema": QueryRanking.model_json_schema(),
            },
        },
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Species list:\n{json.dumps(compact)}\n\n"
                    f"User request: {query}"
                ),
            }
        ],
    )

    text = next(block.text for block in response.content if block.type == "text")
    ranking = QueryRanking.model_validate_json(text)

    results = []
    for entry in ranking.ranked:
        matched = by_name.get(entry.scientific_name)
        if matched is None:
            continue
        result = dict(matched)
        result["reason"] = entry.reason
        results.append(result)
    return results
