"""GCC job-portal directory.

A curated, static list of Gulf job portals the user can open from the app and
browse by hand. These are NOT scanned by the job scanner: most of them block
automated access (Cloudflare, robots.txt, or a login wall), and the app's rule
is to never sneak past bot protection. They are listed so the user has a
one-click shortcut to each portal; the user searches and applies themselves,
exactly as the app already works for any pasted job link.
"""
from __future__ import annotations

# name, url, country and focus match the portal list the user supplied.
# url is where the "Open" button goes (always https, no trailing spaces).
PORTALS: list[dict] = [
    {"name": "Bayt.com", "url": "https://www.bayt.com", "country": "All GCC", "focus": "All industries & levels"},
    {"name": "GulfTalent", "url": "https://www.gulftalent.com", "country": "All GCC", "focus": "Mid-level, senior & executive"},
    {"name": "Naukrigulf", "url": "https://www.naukrigulf.com", "country": "All GCC", "focus": "Popular with expats, IT, engineering"},
    {"name": "Foundit Gulf", "url": "https://www.founditgulf.com", "country": "All GCC", "focus": "Corporate & mid-level"},
    {"name": "LinkedIn", "url": "https://www.linkedin.com/jobs/", "country": "All GCC", "focus": "Multinationals & networking"},
    {"name": "Tanqeeb", "url": "https://www.tanqeeb.com", "country": "All GCC", "focus": "Job aggregator across MENA"},
    {"name": "Laimoon", "url": "https://www.laimoon.com", "country": "All GCC", "focus": "Jobs & professional courses"},
    {"name": "Akhtaboot", "url": "https://www.akhtaboot.com", "country": "MENA & GCC", "focus": "General careers"},
    {"name": "GrabJobs", "url": "https://grabjobs.co", "country": "All GCC", "focus": "Retail, hospitality & service"},
    {"name": "Indeed UAE", "url": "https://ae.indeed.com", "country": "UAE", "focus": "General job aggregator"},
    {"name": "Dubizzle UAE", "url": "https://www.dubizzle.com", "country": "UAE", "focus": "SMEs, retail, admin & hospitality"},
    {"name": "Khaleej Times Jobs", "url": "https://www.khaleejtimes.com", "country": "UAE", "focus": "Local & regional listings"},
    {"name": "Oliv", "url": "https://www.oliv.com", "country": "UAE & GCC", "focus": "Internships & fresh graduates"},
    {"name": "Indeed Saudi Arabia", "url": "https://sa.indeed.com", "country": "Saudi Arabia", "focus": "General job aggregator"},
    {"name": "Jadarat", "url": "https://jadarat.sa", "country": "Saudi Arabia", "focus": "Public & private sector"},
    {"name": "Taqat", "url": "https://www.taqat.sa", "country": "Saudi Arabia", "focus": "National labor portal"},
    {"name": "Mihnati", "url": "https://www.mihnati.com", "country": "Saudi Arabia", "focus": "Local & expat corporate"},
    {"name": "Qatar Living Jobs", "url": "https://www.qatarliving.com/jobs", "country": "Qatar", "focus": "Local & expat community board"},
    {"name": "Indeed Qatar", "url": "https://qa.indeed.com", "country": "Qatar", "focus": "General job aggregator"},
    {"name": "Kawader", "url": "https://kawader.gov.qa", "country": "Qatar", "focus": "Government & public sector"},
    {"name": "Kuwait Jobs (Indeed)", "url": "https://kw.indeed.com", "country": "Kuwait", "focus": "General job aggregator"},
    {"name": "4Sale Kuwait", "url": "https://www.q84sale.com", "country": "Kuwait", "focus": "Classifieds & local hiring"},
    {"name": "Oman Jobs (Indeed)", "url": "https://om.indeed.com", "country": "Oman", "focus": "General job aggregator"},
    {"name": "Ministry of Labour Oman", "url": "https://www.mol.gov.om", "country": "Oman", "focus": "National employment portal"},
    {"name": "Bahrain Jobs (Indeed)", "url": "https://bh.indeed.com", "country": "Bahrain", "focus": "General job aggregator"},
    {"name": "Expatriates.com", "url": "https://www.expatriates.com", "country": "All GCC", "focus": "Classifieds & direct local hiring"},
    {"name": "Overseas Employment Corp (OEC)", "url": "https://oec.gov.pk", "country": "All GCC", "focus": "Govt-verified jobs from Pakistan"},
    {"name": "Bureau of Emigration (BE&OE)", "url": "https://beoe.gov.pk", "country": "All GCC", "focus": "Verified overseas vacancies from Pakistan"},
]


def portal_list() -> list[dict]:
    """Return a defensive copy so callers can't mutate the module constant."""
    return [dict(p) for p in PORTALS]
