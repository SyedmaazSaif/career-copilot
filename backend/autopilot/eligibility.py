"""Deterministic remote-eligibility check. No AI, no network.

Takes a job and the Autopilot settings and returns one of open / blocked /
unclear plus a short reason. The caller only runs this for `work_type ==
"remote"` jobs.
"""
from __future__ import annotations

import re

# Explicit "not open to you" phrases.
_BLOCK_PHRASES = (
    "us only", "usa only", "uk only", "eu only", "canada only",
    "must be authorized to work in the us", "must be authorized to work in the uk",
    "must be authorized to work in the eu", "must be authorized to work in canada",
    "must be authorised to work in the us", "must be authorised to work in the uk",
    "must be authorised to work in the eu", "must be authorised to work in canada",
    "must reside in", "residents only", "must be based in", "must be located in",
    "security clearance",
)

# Explicit "open to anyone anywhere" phrases.
_OPEN_PHRASES = (
    "work from anywhere", "fully distributed", "any time zone", "any timezone",
)

# Country words used to detect a location locked to one country. Word-bounded
# so "us" does not match inside another word.
_COUNTRY_MARKERS = (
    "united states", "usa", "united kingdom", "canada", "australia",
    "germany", "france", "netherlands", "ireland", "spain", "portugal",
    "india", "pakistan", "bangladesh", "uae", "saudi arabia", "egypt",
    "nigeria", "kenya", "philippines", "indonesia", "brazil", "singapore",
    "japan", "poland", "uk", "us",
)


def _locked_country(text: str) -> str:
    t = (text or "").lower()
    for marker in _COUNTRY_MARKERS:
        if re.search(rf"\b{re.escape(marker)}\b", t):
            return marker
    return ""


def check(job, settings) -> dict:
    """Return {"eligibility": open|blocked|unclear, "reason": str}."""
    home = (settings.home_country or "").strip().lower()
    regions = [r.lower() for r in (settings.accepted_regions or []) if r.strip()]
    text = " ".join([job.location or "", job.country or "", job.description or ""]).lower()

    # Pay gate: only when the salary was parsed. "Top of the range" = the
    # higher parsed bound; unknown pay never blocks.
    min_pay = settings.min_monthly_usd
    if min_pay is not None:
        top = job.salary_max if job.salary_max is not None else job.salary_min
        if top is not None and top / 12 < min_pay:
            return {"eligibility": "blocked", "reason": "below your minimum pay"}

    # Explicit open signals win.
    if any(p in text for p in _OPEN_PHRASES):
        return {"eligibility": "open", "reason": "open to any location / time zone"}

    # Explicit block signals.
    if any(p in text for p in _BLOCK_PHRASES):
        return {"eligibility": "blocked", "reason": "restricted to a location you are not in"}

    # A region word that includes the user.
    for r in regions:
        if r in text:
            return {"eligibility": "open", "reason": f"accepts your region ({r})"}

    # Location locked to one country, with no accepted region word.
    locked = _locked_country(" ".join([job.location or "", job.country or ""]))
    if locked:
        if locked == home:
            return {"eligibility": "open", "reason": f"based in {locked}"}
        return {"eligibility": "blocked", "reason": f"locked to {locked}"}

    return {"eligibility": "unclear", "reason": "location not specified"}
