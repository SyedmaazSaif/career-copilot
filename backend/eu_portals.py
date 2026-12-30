"""European job portals that allow polite, automated access.

Two boards survived the probe (Step 2 of the EU-portals feature) without a
login wall, Cloudflare challenge, or a robots.txt that blocks the listing path:

- Landing.jobs (Portugal): server-rendered listing page embeds the full result
  set as JSON in a <script id="initial-search-results" type="application/json">
  tag. We parse that JSON, never the disallowed /api/ or /jobs/search paths.
- ICTCareer (Switzerland): Next.js server-rendered listing embeds jobs in
  __NEXT_DATA__; each job's description lives on its own server-rendered page
  (/job/<id>), which we fetch politely and in small numbers.

Every other portal on the brief was skipped and is recorded in docs/STATE.md
with the exact reason. Both adapters return the app's standard job dict shape
plus `city`, `country`, `visa_sponsorship` and `relocation` fields, and drop
postings that require a non-English language via backend/language_filter.py.
"""
from __future__ import annotations

import json
import re
import sys
import time
import xml.etree.ElementTree as ET

from .countries import derive_country
from .http_client import get_json, get_text
from .language_filter import should_drop
from .textutil import clean_description

# ---- visa sponsorship / relocation detection (pure, unit-tested) ----

# Phrases that mean the employer mentions visa sponsorship or work-permit
# support (English plus the obvious German/French/Dutch/etc. equivalents).
VISA_SPONSOR_PHRASES = (
    "visa sponsorship", "sponsor a visa", "sponsors visa", "sponsor visa",
    "sponsorship available", "sponsorship offered", "offer sponsorship",
    "offers sponsorship", "will sponsor", "we sponsor", "can sponsor",
    "visa support", "visa assistance", "visa available", "work visa",
    "work permit support", "work permit assistance", "help with work permit",
    "work permit sponsorship", "visa sponsorship available",
    "arbeitserlaubnis", "aufenthaltserlaubnis", "arbeitsgenehmigung",
    "visumsponsoring", "permis de travail", "titre de séjour", "titre de sejour",
    "autorisation de travail", "werkvergunning", "tewerkstellingsvergunning",
    "arbeidstillatelse", "permesso di lavoro", "permesso di soggiorno",
    "työlupa", "tyolupa", "arbetstillstånd", "arbetstillstand",
    "autorização de trabalho", "autorizacao de trabalho", "visado de trabalho",
    "permiso de trabajo",
)

# Phrases that mean "no sponsorship" — these win even when a positive phrase
# (e.g. "sponsorship") appears elsewhere in the text.
VISA_NEGATION = (
    "no visa sponsorship", "no sponsorship", "not provide sponsorship",
    "not offering sponsorship", "without sponsorship", "unable to sponsor",
    "cannot sponsor", "can't sponsor", "will not sponsor", "does not sponsor",
    "does not offer sponsorship", "do not offer sponsorship", "not offer sponsorship",
    "cannot offer sponsorship", "won't offer sponsorship", "no work permit",
    "kein visum", "keine sponsoring", "pas de visa", "pas de parrainage",
    "geen visum", "geen werkvergunning", "no work visa",
)

# Phrases that mean the employer mentions a relocation package / assistance.
RELOCATION_PHRASES = (
    "relocation package", "relocation assistance", "relocation support",
    "relocation bonus", "relocation allowance", "relocation help",
    "relocation covered", "relocation offered", "relocation provided",
    "relocation paid", "relocation reimbursement", "relocation compensation",
    "relocation expenses", "relocation costs covered", "will relocate",
    "we relocate", "help you relocate", "relocation budget",
    "umzugsunterstützung", "umzugsunterstuetzung", "umzugskosten",
    "umzugshilfe", "relocationsunterstützung",
    "aide au déménagement", "aide au demenagement", "prise en charge du déménagement",
    "verhuisvergoeding", "verhuiskosten", "verhuiskostenvergoeding",
    "flyttehjelp", "flyttekostnader", "flyttestøtte", "flyttestotte",
    "spese di trasloco", "apoio à mudança", "apoio a mudanca",
    "ayuda de mudanza", "ayuda de reubicación",
)

# "No relocation required" is good news (remote-friendly), not a relocation
# package — it must not light the badge.
RELOCATION_NEGATION = (
    "no relocation", "relocation not", "without relocation",
    "relocation required", "relocation is not", "relocation will not",
)


def detect_visa_sponsorship(text: str | None) -> bool:
    """True when the text mentions visa sponsorship / work-permit support.

    "Mentioned" is the operative word: it records what the posting says, never a
    guarantee that the employer will sponsor any given candidate."""
    t = (text or "").lower()
    if any(p in t for p in VISA_NEGATION):
        return False
    return any(p in t for p in VISA_SPONSOR_PHRASES)


def detect_relocation(text: str | None) -> bool:
    """True when the text mentions a relocation package / assistance."""
    t = (text or "").lower()
    if any(p in t for p in RELOCATION_NEGATION):
        return False
    return any(p in t for p in RELOCATION_PHRASES)


# ---- city / country parsing (pure, unit-tested) ----

# ISO country codes Landing.jobs uses.
_COUNTRY_BY_CODE = {
    "AT": "Austria", "BE": "Belgium", "CH": "Switzerland", "DE": "Germany",
    "DK": "Denmark", "ES": "Spain", "FI": "Finland", "FR": "France",
    "GB": "United Kingdom", "IE": "Ireland", "IT": "Italy", "LU": "Luxembourg",
    "NL": "Netherlands", "NO": "Norway", "PT": "Portugal", "SE": "Sweden",
    "PL": "Poland", "CZ": "Czech Republic",
}


def parse_city_country(location: str | None, default_country: str = "") -> tuple[str, str]:
    """Split a free-text location into (city, country).

    The city is the first comma-separated part that is not itself a country
    name; the country is derived from the text, or the default when the text
    names only a city (e.g. ICTCareer's bare "Wabern").
    """
    country = derive_country(location) or default_country
    city = ""
    for part in (location or "").split(","):
        p = part.strip()
        if not p:
            continue
        if derive_country(p) or p.lower() in {
            c.lower() for c in _COUNTRY_BY_CODE.values()
        }:
            continue
        city = p
        break
    return city, country


# ---- Landing.jobs (Portugal) ----

LANDING_BASE = "https://landing.jobs"
_LANDING_SCRIPT = re.compile(
    r'<script id="initial-search-results" type="application/json">(.*?)</script>',
    re.S,
)


def extract_landing_json(html: str) -> dict | None:
    """Pull the server-rendered search JSON out of a Landing.jobs listing page."""
    m = _LANDING_SCRIPT.search(html or "")
    if not m:
        return None
    try:
        data = json.loads(m.group(1))
        return data if isinstance(data, dict) else None
    except (ValueError, TypeError):
        return None


def parse_landing_offers(payload: dict) -> list[dict]:
    """Map Landing.jobs offers to the app's standard job dict shape."""
    out: list[dict] = []
    for offer in payload.get("offers") or []:
        if not isinstance(offer, dict):
            continue
        title = (offer.get("title") or "").strip()
        url = (offer.get("url") or "").strip() or (
            f"{LANDING_BASE}/jobs/{offer.get('slug', '')}"
        )
        if not title or not url:
            continue

        company = (offer.get("company_name") or offer.get("display_company_name") or "").strip()
        location = (offer.get("location") or "").strip() or "Portugal"
        code = (offer.get("country_code") or "").upper()
        default_country = _COUNTRY_BY_CODE.get(code, "Portugal")
        city, country = parse_city_country(location, default_country)

        skills = [s.get("name", "").strip() for s in (offer.get("skills") or []) if isinstance(s, dict)]
        must = [s.get("name", "").strip() for s in (offer.get("must_have_skills") or []) if isinstance(s, dict)]
        skill_tags = sorted({s for s in skills + must if s})

        salary = (offer.get("salary") or "").strip()
        contract = (offer.get("contract_type") or "").strip()
        level = (offer.get("experience_level") or "").strip()
        industry = (offer.get("industry") or "").strip()
        size = (offer.get("company_size") or "").strip()

        # Work-type and employment-type hints, phrased so the existing
        # classifiers (matching.classify_work_type / classify_employment_type)
        # read them. Landing.jobs exposes this structurally, so we carry it
        # through instead of guessing from prose.
        if offer.get("full_remote") or offer.get("global_remote"):
            work = "Fully remote position."
        elif offer.get("partial_remote"):
            work = "Hybrid position."
        elif offer.get("onsite_job"):
            work = "On-site position."
        else:
            work = ""

        parts = [
            work,
            f"Contract type: {contract}." if contract else "",
            f"Experience level: {level}." if level else "",
            f"Industry: {industry}." if industry else "",
            f"Company size: {size}." if size else "",
            f"Salary: {salary}." if salary else "",
            f"Skills: {', '.join(skill_tags)}." if skill_tags else "",
            "Listed on Landing.jobs.",
        ]
        description = " ".join(p for p in parts if p)

        blob = f"{title} {description}"
        out.append({
            "source": "landingjobs",
            "title": title,
            "company": company,
            "location": location,
            "url": url,
            "description": description,
            "posted": (offer.get("published_at") or "").strip(),
            "tags": skill_tags,
            "city": city,
            "country": country,
            "visa_sponsorship": detect_visa_sponsorship(blob),
            "relocation": detect_relocation(blob),
        })
    return out


def fetch_landingjobs(q: str) -> list[dict]:
    """Landing.jobs (Portugal), one server-rendered search page per term."""
    try:
        html = get_text(f"{LANDING_BASE}/jobs", params={"query": q})
        if not html:
            return []
        payload = extract_landing_json(html)
        if payload is None:
            return []
        jobs = parse_landing_offers(payload)
        # Language filter: Landing.jobs is an English-language board, but a
        # stray non-English posting must still be dropped honestly.
        return [j for j in jobs if not should_drop(f"{j['title']} {j['description']}")]
    except Exception as exc:  # a dead source logs and returns [], never raises
        print(f"  [landingjobs] '{q}' failed: {exc}", file=sys.stderr)
        return []


# ---- ICTCareer (Switzerland) ----

ICT_BASE = "https://www.ictcareer.ch"
ICT_PAGES = 1          # listing pages per query
ICT_MAX_DETAILS = 6    # detail pages fetched per query (politeness cap)
_NEXT_DATA = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S
)


def extract_next_data(html: str) -> dict | None:
    m = _NEXT_DATA.search(html or "")
    if not m:
        return None
    try:
        data = json.loads(m.group(1))
        return data if isinstance(data, dict) else None
    except (ValueError, TypeError):
        return None


def _ictcareer_list_jobs(payload: dict) -> list[dict]:
    """The SSR list of jobs embedded in an ICTCareer /jobs page."""
    try:
        jobs = payload["props"]["pageProps"]["jobsSSR"]["jobs"]
        return [j for j in jobs if isinstance(j, dict)]
    except (KeyError, TypeError):
        return []


def _ictcareer_detail_job(payload: dict) -> dict | None:
    """Find the single job object inside a /job/<id> page's __NEXT_DATA__."""
    def find(obj):
        if isinstance(obj, dict):
            if "jobId" in obj and "title" in obj and "description" in obj:
                return obj
            for v in obj.values():
                r = find(v)
                if r is not None:
                    return r
        elif isinstance(obj, list):
            for v in obj:
                r = find(v)
                if r is not None:
                    return r
        return None

    return find(payload)


def _ictcareer_tags(tags) -> list[str]:
    """Flatten ICTCareer's [{attributeId, entries:[{value}]}] into strings."""
    out: list[str] = []
    for tag in tags or []:
        if not isinstance(tag, dict):
            continue
        for entry in tag.get("entries") or []:
            if isinstance(entry, dict) and entry.get("value"):
                out.append(str(entry["value"]).strip())
    return out


def _ictcareer_employment_hint(workload: str | None) -> str:
    """'80 - 100%' means part-time is possible; map it for the classifier."""
    wl = (workload or "").strip()
    if not wl:
        return ""
    low = wl.lower()
    if "part" in low or "teilzeit" in low:
        return "Part-time position."
    # A workload range below 100% (e.g. "80 - 100%") is part-time friendly.
    nums = re.findall(r"\d+", wl)
    if "%" in wl and nums and any(int(n) < 100 for n in nums):
        return "Part-time position."
    return "Full-time position."


def parse_ictcareer_jobs(payload: dict) -> list[dict]:
    """Map an ICTCareer /jobs __NEXT_DATA__ payload to standard job dicts.

    The list carries title/company/location but no description; the caller
    enriches each entry with a detail fetch where the description lives."""
    out: list[dict] = []
    for job in _ictcareer_list_jobs(payload):
        title = (job.get("title") or "").strip()
        job_id = job.get("jobId")
        if not title or not job_id:
            continue
        location = (job.get("location") or "").strip() or "Switzerland"
        city, country = parse_city_country(location, default_country="Switzerland")
        out.append({
            "job_id": job_id,
            "source": "ictcareer",
            "title": title,
            "company": (job.get("companyName") or "").strip(),
            "location": location,
            "url": f"{ICT_BASE}/job/{job_id}",
            "description": "",
            "posted": (job.get("datePosted") or "").strip(),
            "tags": _ictcareer_tags(job.get("tags")),
            "city": city,
            "country": country,
            "workload": (job.get("workload") or "").strip(),
        })
    return out


def parse_ictcareer_detail(detail: dict | None) -> dict | None:
    """Map a single ICTCareer /job/<id> payload to an enrichment dict."""
    if not detail:
        return None
    return {
        "description": clean_description(detail.get("description") or ""),
        "workload": (detail.get("workload") or "").strip(),
        "apply_url": (detail.get("applyUrl") or "").strip(),
        "tags": _ictcareer_tags(detail.get("tags")),
    }


def fetch_ictcareer(q: str) -> list[dict]:
    """ICTCareer (Switzerland). One SSR list page, then a few detail pages."""
    results: list[dict] = []
    try:
        for page in range(ICT_PAGES):
            html = get_text(f"{ICT_BASE}/jobs", params={"q": q, "page": page})
            if not html:
                break
            payload = extract_next_data(html)
            if payload is None:
                break
            jobs = parse_ictcareer_jobs(payload)
            if not jobs:
                break

            for job in jobs[:ICT_MAX_DETAILS]:
                detail_html = get_text(job["url"])
                detail = None
                if detail_html:
                    nd = extract_next_data(detail_html)
                    detail = parse_ictcareer_detail(_ictcareer_detail_job(nd) if nd else None)

                title = job["title"]
                description = (detail or {}).get("description", "")
                workload = (detail or {}).get("workload") or job.get("workload", "")
                emp_hint = _ictcareer_employment_hint(workload)
                if emp_hint:
                    description = f"{description} {emp_hint}".strip()
                tags = sorted(set(job["tags"] + (detail or {}).get("tags", [])))
                blob = f"{title} {description} {' '.join(tags)}"
                if should_drop(blob):
                    continue

                results.append({
                    "source": "ictcareer",
                    "title": title,
                    "company": job["company"],
                    "location": job["location"],
                    "url": job["url"],
                    "description": description[:6000],
                    "posted": job["posted"],
                    "tags": tags,
                    "city": job["city"],
                    "country": job["country"],
                    "visa_sponsorship": detect_visa_sponsorship(blob),
                    "relocation": detect_relocation(blob),
                })
                time.sleep(0.3)
            if len(jobs) < 10:
                break
    except Exception as exc:
        print(f"  [ictcareer] '{q}' failed: {exc}", file=sys.stderr)
    return results


# ---- NewJob.tech (startup jobs, global) ----

NEWJOB_BASE = "https://newjob.tech"
NEWJOB_MAX_DETAILS = 6  # detail pages fetched per query (politeness cap)
_JSON_LD = re.compile(
    r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S,
)

# ISO country codes newjob.tech carries in JobPosting.address.addressCountry.
_NEWJOB_COUNTRY_BY_CODE = {
    "US": "United States", "MX": "Mexico", "CA": "Canada",
    "GB": "United Kingdom", "UK": "United Kingdom", "DE": "Germany",
    "FR": "France", "NL": "Netherlands", "ES": "Spain", "IT": "Italy",
    "PT": "Portugal", "SE": "Sweden", "FI": "Finland", "DK": "Denmark",
    "NO": "Norway", "IE": "Ireland", "CH": "Switzerland", "AT": "Austria",
    "BE": "Belgium", "PL": "Poland", "CZ": "Czech Republic", "LU": "Luxembourg",
}


def _jsonld_blocks(html: str) -> list[dict]:
    """Every JSON-LD object embedded in a page, best effort."""
    out: list[dict] = []
    for raw in _JSON_LD.findall(html or ""):
        try:
            data = json.loads(raw)
        except (ValueError, TypeError):
            continue
        if isinstance(data, dict):
            out.append(data)
    return out


def _newjob_slug(q: str) -> str:
    """Map a query term to a newjob.tech /jobs/<slug> category page."""
    return re.sub(r"[^a-z0-9]+", "-", (q or "").lower()).strip("-")


def extract_newjob_itemlist(html: str) -> dict | None:
    """Pull the JSON-LD ItemList out of a newjob.tech /jobs/<slug> page."""
    for block in _jsonld_blocks(html):
        t = block.get("@type")
        if t == "ItemList" or (isinstance(t, list) and "ItemList" in t):
            return block
    return None


def parse_newjob_jobs(payload: dict | None) -> list[dict]:
    """Map a newjob.tech ItemList to standard job dicts (title + url only).

    The list page embeds only title + detail url; company/location/description
    live on each /j/<slug> page, which the caller enriches."""
    if not payload:
        return []
    out: list[dict] = []
    for item in payload.get("itemListElement") or []:
        if not isinstance(item, dict):
            continue
        title = (item.get("name") or "").strip()
        url = (item.get("url") or "").strip()
        if not title or not url:
            continue
        out.append({"source": "newjobtech", "title": title, "url": url})
    return out


def parse_newjob_detail(detail: dict | None) -> dict | None:
    """Map a newjob.tech JobPosting to an enrichment dict."""
    if not detail:
        return None
    org = detail.get("hiringOrganization") or {}
    company = (org.get("name") or "").strip() or (
        (detail.get("identifier") or {}).get("name") or ""
    ).strip()
    address = (detail.get("jobLocation") or {}).get("address") or {}
    locality = (address.get("addressLocality") or "").strip()
    code = (address.get("addressCountry") or "").upper()
    default_country = _NEWJOB_COUNTRY_BY_CODE.get(code, "")
    city, country = parse_city_country(locality, default_country)
    return {
        "description": clean_description(detail.get("description") or ""),
        "company": company,
        "location": locality,
        "posted": (detail.get("datePosted") or "").strip(),
        "employment_type": (detail.get("employmentType") or "").strip(),
        "city": city,
        "country": country,
    }


def fetch_newjob(q: str) -> list[dict]:
    """NewJob.tech (startup jobs). One category page, then a few detail pages."""
    results: list[dict] = []
    slug = _newjob_slug(q)
    try:
        html = get_text(f"{NEWJOB_BASE}/jobs/{slug}")
        if not html:
            return []
        jobs = parse_newjob_jobs(extract_newjob_itemlist(html))
        for job in jobs[:NEWJOB_MAX_DETAILS]:
            detail_html = get_text(job["url"])
            detail = None
            if detail_html:
                posting = next(
                    (b for b in _jsonld_blocks(detail_html)
                     if b.get("@type") == "JobPosting"),
                    None,
                )
                detail = parse_newjob_detail(posting)
            title = job["title"]
            description = (detail or {}).get("description", "")
            company = (detail or {}).get("company", "")
            location = (detail or {}).get("location", "")
            emp = (detail or {}).get("employment_type", "")
            if emp and emp not in ("FULL_TIME", "full_time"):
                description = f"{description} Employment type: {emp}.".strip()
            blob = f"{title} {description}"
            if should_drop(blob):
                continue
            results.append({
                "source": "newjobtech",
                "title": title,
                "company": company,
                "location": location or "Remote",
                "url": job["url"],
                "description": description[:6000],
                "posted": (detail or {}).get("posted", ""),
                "tags": [],
                "city": (detail or {}).get("city", ""),
                "country": (detail or {}).get("country", ""),
                "visa_sponsorship": detect_visa_sponsorship(blob),
                "relocation": detect_relocation(blob),
            })
            time.sleep(0.3)
    except Exception as exc:
        print(f"  [newjobtech] '{q}' failed: {exc}", file=sys.stderr)
    return results


# ---- ITJobs.pt (Portugal) ----

ITJOBS_FEED = "https://feeds.itjobs.pt/feed/emprego"

_ITJOBS_WORK_MODELS = {
    "remoto": "Fully remote position.",
    "híbrido": "Hybrid position.",
    "hibrido": "Hybrid position.",
    "presencial": "On-site position.",
}


def _rss_text(item, tag: str) -> str:
    child = item.find(tag)
    return (child.text or "").strip() if child is not None else ""


def _itjobs_fields(description: str) -> dict[str, str]:
    """Split ITJobs' <description> ("Campo: valor<br/>…") into a dict."""
    fields: dict[str, str] = {}
    for part in re.split(r"<br\s*/?>", description or ""):
        part = part.strip()
        if not part or ":" not in part:
            continue
        key, _, value = part.partition(":")
        fields[key.strip().lower()] = value.strip()
    return fields


def _itjobs_work_hint(model: str) -> str:
    return _ITJOBS_WORK_MODELS.get((model or "").strip().lower(), "")


def parse_itjobs_feed(xml_text: str) -> list[dict]:
    """Map the ITJobs.pt RSS feed to standard job dicts."""
    out: list[dict] = []
    try:
        root = ET.fromstring(xml_text)
    except (ET.ParseError, ValueError):
        return out
    for item in root.iter("item"):
        title = _rss_text(item, "title")
        link = _rss_text(item, "link")
        if not title or not link:
            continue
        fields = _itjobs_fields(_rss_text(item, "description"))
        company = fields.get("empresa", "")
        location = fields.get("localidade", "")
        if location.lower() == "n/d":
            location = ""  # "n/d" means not disclosed, not a city
        city, country = parse_city_country(location, default_country="Portugal")

        work = _itjobs_work_hint(fields.get("modelo de trabalho", ""))
        tipo = fields.get("tipo", "")
        contract = fields.get("contrato", "")
        salary = fields.get("salário anual", "")
        parts = [
            work,
            f"Employment type: {tipo}." if tipo and tipo.lower() != "n/d" else "",
            f"Contract: {contract}." if contract and contract.lower() != "n/d" else "",
            f"Salary: {salary}." if salary and salary.lower() != "n/d" else "",
            "Listed on ITJobs.pt.",
        ]
        description = " ".join(p for p in parts if p)
        blob = f"{title} {description}"
        out.append({
            "source": "itjobs",
            "title": title,
            "company": company,
            "location": location,
            "url": link,
            "description": description,
            "posted": _rss_text(item, "pubDate"),
            "tags": [],
            "city": city,
            "country": country,
            "visa_sponsorship": detect_visa_sponsorship(blob),
            "relocation": detect_relocation(blob),
        })
    return out


def fetch_itjobs(q: str) -> list[dict]:
    """ITJobs.pt (Portugal). One page of the latest-jobs RSS feed.

    The feed is a single latest-jobs channel (its search param is ignored), so
    `q` does not narrow it; the language filter keeps only English postings."""
    try:
        xml_text = get_text(ITJOBS_FEED)
        if not xml_text:
            return []
        jobs = parse_itjobs_feed(xml_text)
        return [j for j in jobs if not should_drop(f"{j['title']} {j['description']}")]
    except Exception as exc:
        print(f"  [itjobs] '{q}' failed: {exc}", file=sys.stderr)
        return []


# ---- Duunitori (Finland) ----

DUUNITORI_API = "https://duunitori.fi/api/v1/jobentries"


def parse_duunitori_entries(payload: dict | None) -> list[dict]:
    """Map a Duunitori /api/v1/jobentries response to standard job dicts."""
    if not payload:
        return []
    out: list[dict] = []
    for entry in payload.get("results") or []:
        if not isinstance(entry, dict):
            continue
        title = (entry.get("heading") or "").strip()
        slug = (entry.get("slug") or "").strip()
        if not title or not slug:
            continue
        location = (entry.get("municipality_name") or "").strip()
        city, country = parse_city_country(location, default_country="Finland")
        description = clean_description(entry.get("descr") or "")
        blob = f"{title} {description}"
        out.append({
            "source": "duunitori",
            "title": title,
            "company": (entry.get("company_name") or "").strip(),
            "location": location,
            "url": f"https://duunitori.fi/tyopaikat/{slug}",
            "description": description,
            "posted": (entry.get("date_posted") or "").strip(),
            "tags": [],
            "city": city,
            "country": country,
            "visa_sponsorship": detect_visa_sponsorship(blob),
            "relocation": detect_relocation(blob),
        })
    return out


def fetch_duunitori(q: str) -> list[dict]:
    """Duunitori (Finland). One page of the public jobentries API per term."""
    try:
        payload = get_json(DUUNITORI_API, params={"search": q})
        if not isinstance(payload, dict):
            return []
        jobs = parse_duunitori_entries(payload)
        # Finnish-dominant board: the language filter keeps only English posts.
        return [j for j in jobs if not should_drop(f"{j['title']} {j['description']}")]
    except Exception as exc:
        print(f"  [duunitori] '{q}' failed: {exc}", file=sys.stderr)
        return []
