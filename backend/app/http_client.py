"""Shared httpx.AsyncClient for outbound calls to iNaturalist/GBIF/eBird/Google Maps - created once
at startup and reused for the process's lifetime, instead of a fresh client (and a fresh
TCP/TLS handshake per host) on every single fetch. See main.py's lifespan for setup/teardown.

Not used by the standalone backfill scripts (gbif_backfill.py, inaturalist_backfill.py) -
those run as separate one-off processes with no access to the running app's lifespan, so
they keep their own short-lived clients.
"""

import httpx

client: httpx.AsyncClient | None = None


async def init_client() -> None:
    global client
    client = httpx.AsyncClient(timeout=15)


async def close_client() -> None:
    if client is not None:
        await client.aclose()
