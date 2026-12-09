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
