"""One-off admin script - not part of the running app. Run manually to (re)populate
city_observations for Montreal:

    cd backend && source .venv/Scripts/activate && python -m scripts.backfill_montreal
"""

import asyncio

from app import city_store, db
from app.config import settings
from app.gbif_backfill import backfill_bbox


async def main() -> None:
    if not settings.database_url:
        print("DATABASE_URL not set - nothing to backfill into.")
        return

    await db.init_pool()
    if db._pool is None:
        print("Could not connect to the database.")
        return

    bbox = city_store.CITY_BBOXES["montreal"]
    print(f"Fetching GBIF occurrences for Montreal bbox {bbox}...")
    records = await backfill_bbox(bbox, max_records=3000)
    print(f"Fetched {len(records)} records, upserting...")

    inserted = await city_store.upsert_observations("montreal", records)
    print(f"Done - {inserted} records upserted into city_observations.")

    await db.close_pool()


if __name__ == "__main__":
    asyncio.run(main())
