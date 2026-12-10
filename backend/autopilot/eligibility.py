"""Deterministic remote-eligibility check. No AI, no network.

Takes a job and the Autopilot settings and returns one of open / blocked /
unclear plus a short reason. The caller only runs this for `work_type ==
"remote"` jobs.

The job's LOCATION field decides first; the description is only trusted for
strong, explicit phrases. (The first version scanned the whole description for
region words, so "global leader" or "anywhere" in marketing copy marked US-only
jobs as open to everyone.) All matching is word-bounded.
"""
from __future__ import annotations

import re

# Explicit "not open to you" phrases (checked in location, then description).
_BLOCK_PHRASES = (
    "us only", "usa only", "u.s. only", "uk only", "eu only", "canada only",
    "us-only", "uk-only", "eu-only", "north america only", "europe only",
    "must be authorized to work in the us", "must be authorized to work in the uk",
    "must be authorized to work in the eu", "must be authorized to work in canada",
    "must be authorised to work in the us", "must be authorised to work in the uk",
    "must be authorised to work in the eu", "must be authorised to work in canada",
    "authorized to work in the united states", "authorised to work in the united kingdom",
    "eligible to work in the us", "eligible to work in the united states",
    "eligible to work in the uk", "right to work in the uk",
    "must reside in", "residents only", "must be based in", "must be located in",
    "must live in", "must be a resident of", "security clearance",
)

# Explicit "open to anyone anywhere" phrases.
_OPEN_PHRASES = (
    "work from anywhere", "anywhere in the world", "fully distributed",
    "globally distributed", "any time zone", "any timezone", "remote worldwide",
    "worldwide remote", "hire globally", "hiring globally", "hire anywhere",
)

# Broad words trusted only in the location field ("global" in a description is
# usually marketing copy, not a hiring rule).
_BROAD = {"worldwide", "anywhere", "global", "remote"}

# Places that lock a job to somewhere, used on the location field only.
_COUNTRIES = (
    "united states", "usa", "united kingdom", "canada", "australia",
    "new zealand", "germany", "france", "netherlands", "ireland", "spain",
    "portugal", "italy", "sweden", "denmark", "norway", "finland", "poland",
    "switzerland", "austria", "belgium", "india", "pakistan", "bangladesh",
    "uae", "saudi arabia", "egypt", "nigeria", "kenya", "south africa",
    "philippines", "indonesia", "brazil", "mexico", "argentina", "colombia",
    "singapore", "japan", "israel", "turkey", "uk", "us", "u.s.",
)
_REGIONS = (
    "north america", "latin america", "latam", "americas", "europe", "eu",
    "eea", "dach", "nordics", "benelux", "emea", "apac", "asia", "mena",
    "gcc", "africa", "middle east",
)
# US states and big hiring cities -> where they are, so "Boston" or
# "Massachusetts - Boston" is not treated as an unknown location.
_PLACES = {
    **{s: "united states" for s in (
        "alabama", "alaska", "arizona", "arkansas", "california", "colorado",
        "connecticut", "delaware", "florida", "georgia", "hawaii", "idaho",
        "illinois", "indiana", "iowa", "kansas", "kentucky", "louisiana",
        "maine", "maryland", "massachusetts", "michigan", "minnesota",
        "mississippi", "missouri", "montana", "nebraska", "nevada",
        "new hampshire", "new jersey", "new mexico", "new york",
        "north carolina", "north dakota", "ohio", "oklahoma", "oregon",
        "pennsylvania", "rhode island", "south carolina", "south dakota",
        "tennessee", "texas", "utah", "vermont", "virginia", "washington",
        "west virginia", "wisconsin", "wyoming", "nyc", "san francisco",
        "boston", "seattle", "austin", "chicago", "los angeles", "denver",
        "atlanta", "miami", "bay area",
    )},
    "london": "united kingdom", "manchester": "united kingdom",
    "berlin": "germany", "munich": "germany", "amsterdam": "netherlands",
    "paris": "france", "dublin": "ireland", "madrid": "spain",
    "barcelona": "spain", "lisbon": "portugal", "toronto": "canada",
    "vancouver": "canada", "montreal": "canada", "sydney": "australia",
    "melbourne": "australia", "dubai": "uae", "riyadh": "saudi arabia",
    "bangalore": "india", "bengaluru": "india", "karachi": "pakistan",
    "lahore": "pakistan", "islamabad": "pakistan",
}
_ALIASES = {"us": "united states", "usa": "united states", "u.s.": "united states",
            "uk": "united kingdom"}


def _has(word: str, text: str) -> bool:
    return re.search(rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])", text) is not None


def _norm(place: str) -> str:
    return _ALIASES.get(place, place)


def _locked_place(loc: str) -> str:
    for c in _COUNTRIES:
        if _has(c, loc):
            return _norm(c)
    for p, country in _PLACES.items():
        if _has(p, loc):
            return country
    for r in _REGIONS:
        if _has(r, loc):
            return r
    return ""


def _region_near_remote(region: str, desc: str) -> bool:
    """A specific region named next to a hiring word, e.g. 'remote (EMEA)' or
    'candidates based in Pakistan' — not 'expanding our Asia business'."""
    r = re.escape(region)
    hire = r"(remote|based|location|located|time ?zones?|hiring|candidates|reside|residing)"
    near = rf"{hire}[^.\n]{{0,40}}(?<![a-z0-9]){r}(?![a-z0-9])|(?<![a-z0-9]){r}(?![a-z0-9])[^.\n]{{0,20}}{hire}"
    return re.search(near, desc) is not None


def check(job, settings) -> dict:
    """Return {"eligibility": open|blocked|unclear, "reason": str}."""
    home = _norm((settings.home_country or "").strip().lower())
    regions = [r.strip().lower() for r in (settings.accepted_regions or []) if r.strip()]
    loc = " ".join([job.location or "", job.country or ""]).lower()
    desc = (job.description or "").lower()

    # Pay gate: only when the salary was parsed. "Top of the range" = the
    # higher parsed bound; unknown pay never blocks.
    min_pay = settings.min_monthly_usd
    if min_pay is not None:
        top = job.salary_max if job.salary_max is not None else job.salary_min
        if top is not None and top / 12 < min_pay:
            return {"eligibility": "blocked", "reason": "below your minimum pay"}

    # 1. The location field decides first.
    if any(_has(p, loc) for p in _BLOCK_PHRASES):
        return {"eligibility": "blocked", "reason": "restricted to a location you are not in"}
    for r in regions:
        if _has(r, loc):
            return {"eligibility": "open", "reason": f"accepts your region ({r})"}
    if home and _has(home, loc):
        return {"eligibility": "open", "reason": f"based in {home}"}
    if any(_has(p, loc) for p in _OPEN_PHRASES):
        return {"eligibility": "open", "reason": "open to any location"}
    locked = _locked_place(loc)
    if locked:
        if locked == home:
            return {"eligibility": "open", "reason": f"based in {locked}"}
        return {"eligibility": "blocked", "reason": f"limited to {locked}"}

    # 2. The description: strong, explicit phrases only.
    if any(_has(p, desc) for p in _BLOCK_PHRASES):
        return {"eligibility": "blocked", "reason": "restricted to a location you are not in"}
    if any(_has(p, desc) for p in _OPEN_PHRASES):
        return {"eligibility": "open", "reason": "open to any location / time zone"}
    for r in regions:
        if r not in _BROAD and _region_near_remote(r, desc):
            return {"eligibility": "open", "reason": f"accepts your region ({r})"}

    return {"eligibility": "unclear", "reason": "location not specified"}
