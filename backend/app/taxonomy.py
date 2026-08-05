# Maps both iNaturalist's iconic_taxon_name and GBIF's kingdom onto one shared category.
_CATEGORY_MAP = {
    "plantae": "plant",
    "fungi": "fungus",
    "animalia": "animal",
    "aves": "animal",
    "mammalia": "animal",
    "reptilia": "animal",
    "amphibia": "animal",
    "actinopterygii": "animal",
    "insecta": "animal",
    "arachnida": "animal",
    "mollusca": "animal",
    "chromista": "other",
    "protozoa": "other",
    "bacteria": "other",
    "archaea": "other",
    "viruses": "other",
}


def categorize(raw: str | None) -> str:
    if not raw:
        return "other"
    return _CATEGORY_MAP.get(raw.strip().lower(), "other")
