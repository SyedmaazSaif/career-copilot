"""A small country -> accepted-regions map, so a fresh Autopilot enable has a
sensible starting point without hard-coding anyone's personal details. Every
entry is editable by the user afterwards."""
from __future__ import annotations

_REGIONS: dict[str, list[str]] = {
    "pakistan": ["worldwide", "anywhere", "global", "emea", "apac", "asia",
                 "south asia", "middle east", "mea", "pakistan"],
    "india": ["worldwide", "anywhere", "global", "emea", "apac", "asia",
              "south asia", "middle east", "mea", "india"],
    "bangladesh": ["worldwide", "anywhere", "global", "emea", "apac", "asia",
                   "south asia", "middle east", "mea", "bangladesh"],
    "uae": ["worldwide", "anywhere", "global", "emea", "middle east", "mea",
            "gcc", "uae", "dubai", "abu dhabi"],
    "saudi arabia": ["worldwide", "anywhere", "global", "emea", "middle east",
                     "mea", "gcc", "saudi arabia", "ksa"],
    "egypt": ["worldwide", "anywhere", "global", "emea", "africa",
              "middle east", "mea", "egypt"],
    "nigeria": ["worldwide", "anywhere", "global", "emea", "africa", "nigeria"],
    "kenya": ["worldwide", "anywhere", "global", "emea", "africa", "kenya"],
    "philippines": ["worldwide", "anywhere", "global", "apac", "asia",
                    "southeast asia", "philippines"],
    "indonesia": ["worldwide", "anywhere", "global", "apac", "asia",
                  "southeast asia", "indonesia"],
    "brazil": ["worldwide", "anywhere", "global", "latam", "latin america",
               "south america", "americas", "brazil"],
}

# For any country not in the map. "remote" is deliberately absent — a bare
# "Remote" location should stay "unclear", not count as an accepted region.
_DEFAULT = ["worldwide", "anywhere", "global"]


def default_regions_for(country: str) -> list[str]:
    """The regions that include a remote worker in `country`."""
    c = (country or "").strip().lower()
    return list(_REGIONS.get(c, _DEFAULT))


def known_countries() -> list[str]:
    return sorted(_REGIONS.keys())


def country_from_location(location: str) -> str:
    """Best-guess country from a free-text location such as
    "Islamabad, Pakistan (PKT, UTC+5)" -> "Pakistan". Brackets are dropped
    first (the first version took the text after the last comma, which gave
    "UTC+5)"). Prefers a part that is a known country."""
    import re

    text = re.sub(r"\([^)]*\)", " ", location or "")
    parts = [p.strip() for p in text.split(",") if p.strip()]
    known = set(_REGIONS)
    for p in reversed(parts):
        if p.lower() in known:
            return p
    return parts[-1] if parts else ""


def looks_wrong(country: str) -> bool:
    """True for a saved home country that is clearly not a country name."""
    import re

    return bool(re.search(r"[()\d]|utc|gmt", country or "", re.I))
