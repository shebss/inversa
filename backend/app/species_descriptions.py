"""Permanent cache of short species descriptions, keyed by scientific name only - not tied
to a route, city, or date window like the other caches, since a description is a fact about
the species itself. Populated from iNaturalist's taxonomy (see
sources/inaturalist.py:fetch_descriptions), which is looked up by name so coverage doesn't
depend on which source actually reported a given sighting.

A NULL description is still cached (a name iNaturalist's taxonomy has no match for isn't
going to resolve on retry), so a never-described species is only ever looked up once.
"""

from app import db


async def init_table() -> None:
    if db._pool is None:
        return
    async with db._pool.acquire() as conn:
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS species_descriptions (
                scientific_name TEXT PRIMARY KEY,
                description     TEXT,
                fetched_at      TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )


async def get_many(scientific_names: list[str]) -> dict[str, str | None]:
    if db._pool is None or not scientific_names:
        return {}
    async with db._pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT scientific_name, description FROM species_descriptions "
            "WHERE scientific_name = ANY($1::text[])",
            scientific_names,
        )
    return {r["scientific_name"]: r["description"] for r in rows}


async def set_many(descriptions: dict[str, str | None]) -> None:
    if db._pool is None or not descriptions:
        return
    rows = list(descriptions.items())
    async with db._pool.acquire() as conn:
        await conn.executemany(
            """
            INSERT INTO species_descriptions (scientific_name, description, fetched_at)
            VALUES ($1, $2, now())
            ON CONFLICT (scientific_name) DO UPDATE SET
                description = EXCLUDED.description,
                fetched_at = now()
            """,
            rows,
        )
