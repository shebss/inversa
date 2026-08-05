"""Rule-based answers for queries that don't need Claude's judgment - pure sorts/filters
over fields already computed by merge.py/scoring.py. A match requires every word in the
query to be accounted for (a known phrase, a "top N" limit, or a stopword) - any leftover
word we don't recognize means we don't understand the full request, so we fall through to
the LLM path in nl_query.py rather than silently drop part of what was asked.
"""

import re
from dataclasses import dataclass, replace
from typing import Callable


@dataclass
class ObjectiveMatch:
    label: str
    sort_key: Callable[[dict], object]
    reverse: bool
    reason: Callable[[dict], str]
    requires_field: str | None = None
    category_filter: str | None = None
    limit: int | None = None


def _reason_rarest(s: dict) -> str:
    n = s["observation_count"]
    return f"Only {n} sighting{'s' if n != 1 else ''} recorded on this route — the least-seen species here."


def _reason_common(s: dict) -> str:
    n = s["observation_count"]
    return f"Seen {n} times on this route — more than most other species here."


def _reason_recent(s: dict) -> str:
    return f"Last spotted on {s['most_recent_observed_on']} — the most recently seen species here."


def _reason_stale(s: dict) -> str:
    return f"Not seen since {s['most_recent_observed_on']} — the longest gap of any species here."


def _reason_corroborated(s: dict) -> str:
    sources = s.get("sources") or []
    return f"Confirmed by {len(sources)} independent source{'s' if len(sources) != 1 else ''} ({', '.join(sources)})."


def _reason_category(label: str) -> Callable[[dict], str]:
    return lambda s: f"One of the {label} species observed on this route."


# Order matters: first match wins. Keep phrases exact/conservative - anything ambiguous
# or novel should fall through to Claude, not get silently mis-answered by a rule.
_RULES: list[tuple[list[str], ObjectiveMatch]] = [
    (
        [
            "rarest", "least common", "least seen", "most uncommon", "hardest to find",
            "rare", "scarcest", "least abundant", "least frequently seen", "least often seen",
            "hardest to spot", "most uncomon",
        ],
        ObjectiveMatch("rarest", lambda s: s["observation_count"], False, _reason_rarest),
    ),
    (
        [
            "most common", "most seen", "most frequent", "easiest to find",
            "common", "most abundant", "abundant", "most often seen", "easiest to spot",
            "most commom", "most abundent", "abundent",
        ],
        ObjectiveMatch("most common", lambda s: s["observation_count"], True, _reason_common),
    ),
    (
        [
            "most recent", "most recently seen", "newest sighting", "just seen", "seen most recently",
            "latest sighting", "last seen", "most recently observed", "recently seen",
        ],
        ObjectiveMatch(
            "most recent",
            lambda s: s["most_recent_observed_on"],
            True,
            _reason_recent,
            requires_field="most_recent_observed_on",
        ),
    ),
    (
        [
            "least recently seen", "hasnt been seen", "longest since", "oldest sighting",
            "least recent", "longest gap", "stalest sighting", "not seen recently",
            "not seen in a while", "longest time since",
        ],
        ObjectiveMatch(
            "least recently seen",
            lambda s: s["most_recent_observed_on"],
            False,
            _reason_stale,
            requires_field="most_recent_observed_on",
        ),
    ),
    (
        [
            "most confirmed", "most corroborated", "most verified", "most sources",
            "best confirmed", "most reliable", "most trusted", "most validated",
            "best documented", "most corroberated", "most corraborated",
        ],
        ObjectiveMatch("most corroborated", lambda s: len(s.get("sources") or []), True, _reason_corroborated),
    ),
]

_CATEGORY_RULES: list[tuple[list[str], str]] = [
    (["plants only", "just plants", "just the plants", "only plants", "plants"], "plant"),
    (["fungi only", "just fungi", "just the fungi", "mushrooms", "only fungi", "fungi"], "fungus"),
    (["animals only", "just animals", "just the animals", "only animals", "animals"], "animal"),
]

# Filler words that don't carry meaning on their own - if anything OTHER than these and a
# recognized phrase/limit remains after stripping, we didn't fully understand the query.
_STOPWORDS = {
    "the", "a", "an", "show", "me", "what", "whats", "which", "is", "are", "on",
    "in", "this", "route", "trail", "of", "species", "list", "give", "find", "get",
    "and", "or", "here", "for",
}

_LIMIT_RE = re.compile(r"\btop\s+(\d+)\b|\bfirst\s+(\d+)\b")


def _extract_limit(text: str) -> tuple[str, int | None]:
    match = _LIMIT_RE.search(text)
    if not match:
        return text, None
    n = next(g for g in match.groups() if g is not None)
    remainder = text[: match.start()] + " " + text[match.end():]
    return " ".join(remainder.split()), int(n)


def _strip_first_match(text: str, phrases: list[str]) -> tuple[str, bool]:
    for phrase in phrases:
        if phrase in text:
            remainder = text[: text.index(phrase)] + " " + text[text.index(phrase) + len(phrase):]
            return " ".join(remainder.split()), True
    return text, False


def _fully_recognized(remainder: str) -> bool:
    return all(token in _STOPWORDS for token in remainder.split())


def classify(query: str) -> ObjectiveMatch | None:
    # Drop apostrophes so "hasn't"/"hasnt" and similar contractions match the same
    # way - a very common typo, not worth a whole phrase variant per case.
    stripped = query.strip().lower().replace("'", "").replace("’", "")
    normalized = " ".join(stripped.split())
    remainder, limit = _extract_limit(normalized)

    sort_match: ObjectiveMatch | None = None
    for phrases, match in _RULES:
        remainder, found = _strip_first_match(remainder, phrases)
        if found:
            sort_match = match
            break

    category: str | None = None
    for phrases, cat in _CATEGORY_RULES:
        remainder, found = _strip_first_match(remainder, phrases)
        if found:
            category = cat
            break

    if sort_match is None and category is None:
        return None  # nothing objective recognized at all - let Claude read the whole thing

    if not _fully_recognized(remainder):
        return None  # leftover words we don't understand (e.g. "bird") - don't guess

    if sort_match is None:
        sort_match = ObjectiveMatch(
            category, lambda s: s.get("score", 0), True, _reason_category(category)
        )

    return replace(sort_match, category_filter=category, limit=limit)


def apply(species: list[dict], match: ObjectiveMatch) -> list[dict]:
    pool = species
    if match.requires_field:
        pool = [s for s in pool if s.get(match.requires_field)]
    if match.category_filter:
        pool = [s for s in pool if s.get("category") == match.category_filter]

    ranked = sorted(pool, key=match.sort_key, reverse=match.reverse)
    if match.limit:
        ranked = ranked[: match.limit]

    results = []
    for s in ranked:
        result = dict(s)
        result["reason"] = match.reason(s)
        results.append(result)
    return results
