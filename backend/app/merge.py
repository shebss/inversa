import re

# Strips a trailing taxonomic author citation (e.g. "Brehm, 1854",
# "(Linnaeus, 1758)") from a scientific name, keeping the canonical
# genus (+ species/subspecies) epithets. Not a full taxonomic parser -
# good enough to make cross-source string matching work for the common
# case of "Genus species Author, year".
_BINOMIAL_RE = re.compile(r"^[A-Z][a-zà-ÿ]+(?:\s+[a-zà-ÿ.-]+){0,2}")

# Source priority for picking a representative common name/photo when
# multiple sources disagree or one is missing it.
SOURCE_PRIORITY = ["inaturalist", "ebird", "gbif"]


def clean_scientific_name(name: str | None) -> str | None:
    if not name:
        return None
    match = _BINOMIAL_RE.match(name.strip())
    return match.group(0).strip() if match else name.strip()


def merge_species(observations: dict[str, list[dict]]) -> list[dict]:
    """Groups deduped per-source observations into one entry per species,
    matched on cleaned scientific name. This is string-matching, not real
    taxonomy reconciliation - occasional near-duplicates (subspecies vs.
    species-level records that don't share a clean binomial) are expected."""
    groups: dict[str, dict] = {}

    for source in SOURCE_PRIORITY:
        for obs in observations.get(source, []):
            clean_name = clean_scientific_name(obs.get("scientific_name"))
            if not clean_name:
                continue
            key = clean_name.lower()

            group = groups.get(key)
            if group is None:
                group = {
                    "scientific_name": clean_name,
                    "common_name": None,
                    "category": obs.get("category", "other"),
                    "sources": set(),
                    "observation_count": 0,
                    "most_recent_observed_on": None,
                    "photo_url": None,
                    "source_url": None,
                }
                groups[key] = group

            group["sources"].add(source)
            group["observation_count"] += 1

            if obs.get("common_name") and not group["common_name"]:
                group["common_name"] = obs["common_name"]

            if obs.get("photo_url") and not group["photo_url"]:
                group["photo_url"] = obs["photo_url"]

            obs_category = obs.get("category", "other")
            if obs_category != "other" and group["category"] == "other":
                group["category"] = obs_category

            observed_on = obs.get("observed_on")
            if observed_on and (
                not group["most_recent_observed_on"]
                or observed_on > group["most_recent_observed_on"]
            ):
                group["most_recent_observed_on"] = observed_on
                group["source_url"] = obs.get("source_url") or group["source_url"]

    species_list = list(groups.values())
    for group in species_list:
        group["sources"] = sorted(group["sources"])
    species_list.sort(key=lambda s: s["most_recent_observed_on"] or "", reverse=True)

    return species_list
