# Maps iNaturalist's iconic_taxon_name (a mix of kingdom- and class-level
# groupings) and GBIF's kingdom field onto one shared category. iNaturalist's
# animal subdivisions (Aves, Mammalia, ...) never appear as a GBIF kingdom
# value, but having them in one shared map is harmless and keeps both
# sources going through a single categorization function.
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
