# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

General public: outdoor enthusiasts (hikers, cyclists) planning a walking or cycling route who want to know what wildlife they're likely to encounter along it, or want to look back at what's been observed there.

## Product Purpose

Wildlife Trail Explorer lets someone pick a start and end point on a map, get a walking or cycling route between them, and see species (animals, plants, fungi, other) observed along that specific path within a chosen date window — with photos, source attribution, and a natural-language search over the results.

## Positioning

Ties species-observation data specifically to the path a person will actually walk or bike, rather than a fixed radius or a whole region the way typical nature-observation apps (iNaturalist, eBird) or generic route planners work independently. The route-scoping is the differentiator neither a plain route planner nor a standalone observation database offers.

## Operating Context

- User clicks two points on the map to set a start/end; a third click after both are set starts a fresh selection.
- Mode toggle: walking or cycling, which determines the route.
- Timeline picker sets a date window used to scope which observations are shown.
- Species results are grouped by category (Animals/Plants/Fungi/Other), each card showing photo (when available), source badge, and sighting stats.
- A "Keep an eye out" section calls out species seasonally expected on this route that haven't been seen yet this year.
- A natural-language search bar re-filters/reorders the current route's species by a free-text query (e.g. "goofiest animal").
- Backend: FastAPI service (`backend/app`) merging route data (OpenRouteService) with species observations from eBird, GBIF, and iNaturalist (`backend/app/sources/`), plus a Claude-backed natural-language query endpoint (`nl_query.py`).
- Deployed on Render (free plan): backend as a Python web service, frontend as a Vite build.

## Capabilities and Constraints

- Route calculation depends on the OpenRouteService API (`ORS_API_KEY`).
- Species data is merged from three external sources (eBird, GBIF, iNaturalist) — availability and coverage vary by source and region.
- Natural-language search is backed by a real, billed Anthropic Claude API call (`ANTHROPIC_API_KEY`). This is a genuine cost constraint: the search should stay a deliberate, user-invoked action rather than growing into a chatty or automatic/live feature, and testing or automation against it should not trigger live calls without explicit intent.
- Free-tier Render hosting — no assumption of high concurrency or guaranteed uptime.

## Brand Commitments

- Displayed product name: "Wildlife Trail Explorer" (page h1).
- Repository/project name: "inversa" — no confirmed meaning or brand story beyond the repo name itself.

## Evidence on Hand

None. No case studies, testimonials, press, or real usage data currently exist for this project; future work should not fabricate any.

## Product Principles

1. Species data must stay scoped to the actual route, not incidental proximity — the route-tie is the core differentiator and should not be diluted into a generic regional browser.
2. Prefer real, source-attributed observation data (eBird/GBIF/iNaturalist) over synthesized content, and keep source attribution visible.
3. Keep the Claude-backed search deliberate and low-frequency by design — a user-invoked action, not a chatty or automatic feature, given its real per-call cost.
4. Be transparent about system status (load times, data freshness, source) so users can trust what they're seeing.
5. Public-facing: the interface should hold up for first-time visitors without assuming prior domain or technical familiarity.
