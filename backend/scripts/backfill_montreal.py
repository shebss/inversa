"""One-off admin script - not part of the running app. Run manually to (re)populate
city_species_stats for Montreal:

    cd backend && source .venv/Scripts/activate && python -m scripts.backfill_montreal

Clears existing Montreal rows per source before fetching, so re-running this after a
backfill-logic change doesn't leave old, differently-scoped records mixed in with new ones.
"""

import asyncio
from datetime import date

from app import city_store, db
from app.config import settings
from app.gbif_backfill import backfill_bbox as backfill_gbif_bbox
from app.inaturalist_backfill import backfill_bbox as backfill_inaturalist_bbox

GBIF_RECORDS_PER_MONTH = 200
INATURALIST_RECORDS_PER_MONTH = 150


async def main() -> None:
    if not settings.database_url:
        print("DATABASE_URL not set - nothing to backfill into.")
        return

    await db.init_pool()
    if db._pool is None:
        print("Could not connect to the database.")
        return

    bbox = city_store.CITY_BBOXES["montreal"]
    years = list(range(settings.earliest_data_year, date.today().year + 1))
    print(f"Years to backfill: {years}")

    for source in ("gbif", "inaturalist"):
        removed = await city_store.clear_city("montreal", source)
        if removed:
            print(f"Cleared {removed} existing {source} rows for montreal.")

    print(f"Fetching GBIF occurrences for Montreal bbox {bbox}, {GBIF_RECORDS_PER_MONTH}/month...")
    gbif_records = await backfill_gbif_bbox(bbox, years, records_per_month=GBIF_RECORDS_PER_MONTH)
    print(f"Fetched {len(gbif_records)} GBIF records, upserting...")
    gbif_inserted = await city_store.upsert_observations("montreal", gbif_records)

    print(
        f"Fetching iNaturalist observations for Montreal bbox {bbox}, "
        f"{INATURALIST_RECORDS_PER_MONTH}/month..."
    )
    inat_records = await backfill_inaturalist_bbox(
        bbox, years, records_per_month=INATURALIST_RECORDS_PER_MONTH
    )
    print(f"Fetched {len(inat_records)} iNaturalist records, upserting...")
    inat_inserted = await city_store.upsert_observations("montreal", inat_records)

    print(
        f"Done - {gbif_inserted} GBIF + {inat_inserted} iNaturalist records "
        "upserted into city_species_stats."
    )

    await db.close_pool()


if __name__ == "__main__":
    asyncio.run(main())
