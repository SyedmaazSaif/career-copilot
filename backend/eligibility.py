"""Four-bucket location-eligibility classification for a Pakistan-based user.

Labels: Worldwide, Pakistan OK, Restricted, Unclear. Derived only from the free
text of the posting (location + description), so it is a hint, never a
guarantee — the job description is the source of truth.

The country/region spellings mirror backend/countries.py (kept in sync there),
but this module stays pure-stdlib so it can be unit-tested without a database.
"""
from __future__ import annotations

import re

# Regions/countries a Pakistan-based candidate can reasonably take remote work
# from, or where the employer is explicitly open to them.
_OK = (
    "pakistan", "islamabad", "karachi", "lahore", "rawalpindi", "faisalabad",
    "multan", "peshawar", "quetta", "sialkot", "hyderabad",
    "south asia", "south asian",
    "apac", "asia-pacific", "asia pacific", "asia", "southeast asia", "asean",
    "emea", "middle east", "mena", "gcc",
    "india", "bangladesh", "sri lanka", "nepal", "bhutan",
    "uae", "dubai", "saudi", "qatar", "kuwait", "oman", "bahrain",
)

# Regions/countries that typically lock out a Pakistan-based candidate.
_RESTRICTED = (
    "united states", "usa", "us", "united kingdom", "uk", "britain", "england",
    "canada", "europe", "eu", "germany", "france", "netherlands", "spain",
    "italy", "ireland", "sweden", "portugal", "australia", "new zealand",
    "latam", "latin america",
)

_AUTH_LOCK = re.compile(
    r"\b(?:citizens?|green\s*card|security\s*clearance|permanent\s*residents?|"
    r"authori[sz]ed\s+to\s+work|right\s+to\s+work|citizenship)\b",
    re.I,
)

# Time-zone locks that exclude Pakistan (US/EU/AU/NZ zones). Deliberately NOT
# ist/sgt/pkt/hkt/jst/kst — those are Asian zones a Pakistan-based candidate
# can work in.
_TIMEZONE_LOCK = re.compile(
    r"\b(?:est|edt|pst|pdt|cst|cdt|mst|mdt|cet|cest|bst|aest|aedt|nzst|nzdt)\b|"
    r"\bus\s+(?:business\s+)?hours?\b|"
    r"\b(?:pacific|eastern|central|mountain)\s+time\b",
    re.I,
)

_LOCK_REGION = re.compile(
    r"\b(us|usa|united states|uk|united kingdom|canada|europe|eu|emea|apac|"
    r"asia|south asia|middle east|mena|gcc|india|australia|pakistan|latam|"
    r"latin america|germany|france|netherlands|spain|italy|ireland|sweden)\s+only\b|"
    r"(?:must\s+be\s+)?(?:based|located|resident)\s+in\s+(?:the\s+)?"
    r"([a-z][a-z .\-]{1,40}?)(?:[,.)]|$)",
    re.I,
)

_WORLDWIDE_PHRASES = (
    "work from anywhere", "anywhere in the world", "any time zone",
    "any timezone", "fully remote", "100% remote", "remote-first",
    "remote first",
)
_WORLDWIDE_WORDS = ("worldwide", "anywhere", "global", "globally")

# US working-hours / overlap signals ("must be available 9-5 EST", "PST hours",
# "US business hours", "Eastern time").
_US_HOURS = re.compile(
    r"\b(?:est|edt|pst|pdt|cst|cdt|mst|mdt)\b|"
    r"\bus\s+(?:business\s+)?hours?\b|"
    r"\b(?:us|american)\s+(?:hours?|time\s*zones?)\b|"
    r"\b(?:pacific|eastern|central|mountain)\s+time\b",
    re.I,
)


def requires_us_hours(text: str | None = "") -> bool:
    """True when the posting demands US working hours / overlap."""
    return bool(_US_HOURS.search(text or ""))


def _norm(raw: str | None) -> str:
    s = (raw or "").lower()
    # "u.s." / "u.k." -> plain tokens so word-boundary matching works.
    s = re.sub(r"\bu\.s\.", " us ", s)
    s = re.sub(r"\bu\.k\.", " uk ", s)
    return s


def _mentions(blob: str, terms: tuple[str, ...]) -> bool:
    for term in terms:
        if re.search(rf"\b{re.escape(term)}\b", blob, re.I):
            return True
    return False


def _locked_region(blob: str) -> str | None:
    m = _LOCK_REGION.search(blob)
    if not m:
        return None
    return (m.group(1) or m.group(2) or "").strip().lower()


def classify_eligibility(location: str | None = "", description: str | None = "") -> str:
    """Worldwide | Pakistan OK | Restricted | Unclear."""
    loc = _norm(location)
    text = _norm(description)
    blob = f"{loc} {text}"

    # Hard gates: citizenship / clearance / work-authorisation requirements.
    if _AUTH_LOCK.search(blob):
        return "Restricted"

    # Time-zone lock to a non-Asian zone ("must be available 9-5 EST").
    if _TIMEZONE_LOCK.search(blob) and "any time" not in blob:
        return "Restricted"

    # A named region lock ("US only", "must be based in Germany").
    locked = _locked_region(blob)
    if locked:
        return "Pakistan OK" if _mentions(locked, _OK) else "Restricted"

    # Worldwide / work-from-anywhere.
    if any(p in blob for p in _WORLDWIDE_PHRASES) or _mentions(blob, _WORLDWIDE_WORDS):
        return "Worldwide"

    # Pakistan, South Asia, APAC or EMEA are reachable.
    if _mentions(blob, _OK):
        return "Pakistan OK"

    return "Unclear"
