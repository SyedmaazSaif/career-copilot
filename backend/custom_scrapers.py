"""User-added job sources and single-job-by-URL fetching.

Reliable source kinds:
- feed:       any job feed URL -- RSS, Atom or JSON, detected automatically
- rss:        any job-board RSS/Atom feed URL
- greenhouse: a company's Greenhouse board (public JSON API)
- lever:      a company's Lever board (public JSON API)
Best-effort:
- url:        scrape a generic careers/job page (many sites block this)
"""
from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from typing import Callable

import requests
from bs4 import BeautifulSoup

from .http_client import is_blocked_error, looks_blocked_html, robots_allows

HEADERS = {
    "User-Agent": (
        "career-copilot/0.9.1 (+https://github.com/SyedmaazSaif/"
        "career-copilot; local job-search assistant)"
    ),
    "Accept": "application/json, text/html, application/xml, */*",
}


def _get(url: str, timeout: int = 25):
    """GET a URL and raise a short human reason on hard failure.

    Returns the response. Raises RuntimeError("HTTP 4xx"/"timeout"/"request
    failed") so a scan can mark the source as failed instead of silently
    empty. The bytes fetched are unchanged; only the error is surfaced.
    """
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
    except requests.exceptions.Timeout as exc:
        raise RuntimeError("timeout") from exc
    except requests.exceptions.RequestException as exc:
        raise RuntimeError("request failed") from exc
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}")
    return r


def _norm(source: str, title: str, company: str, location: str, url: str,
          description: str, posted: str = "") -> dict:
    return {
        "source": source,
        "title": (title or "").strip(),
        "company": (company or "").strip(),
        "location": (location or "Remote").strip(),
        "url": (url or "").strip(),
        "description": (description or "")[:6000],
        "posted": posted or "",
        "tags": [],
    }


def _strip_html(html: str) -> str:
    try:
        return BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)
    except Exception:
        return html or ""


# "Product Manager at Acme" / "Acme: Product Manager" (We Work Remotely style).
# Dashes are deliberately NOT treated as separators: "Product Manager - Payments"
# is a title, not a company.
_AT_COMPANY = re.compile(r"^(?P<title>.{4,}?)\s+(?:at|@)\s+(?P<company>[^@]{2,60})$")
_COMPANY_COLON = re.compile(r"^(?P<company>[^:]{2,60}):\s+(?P<title>.{4,})$")


def _split_title_company(title: str, company: str) -> tuple[str, str]:
    """Many feeds put the company inside the title; split it out."""
    if company and "@" in company:  # an author e-mail, not a company
        company = ""
    if company or not title:
        return title, company
    t = title.strip()
    m = _AT_COMPANY.match(t)
    if m:
        return m.group("title").strip(), m.group("company").strip()
    m = _COMPANY_COLON.match(t)
    if m:
        return m.group("title").strip(), m.group("company").strip()
    return title, company


def fetch_rss(url: str, label: str = "") -> list[dict]:
    src = f"rss:{label or url[:24]}"
    r = _get(url)
    try:
        return _parse_rss(r.content, src)
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError(f"could not parse feed: {exc}") from exc


def _parse_rss(content: bytes, src: str) -> list[dict]:
    root = ET.fromstring(content)
    out = []
    for item in root.iter():
        tag = item.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue

        def get(name):
            for child in item:
                if child.tag.split("}")[-1] == name:
                    return (child.text or "").strip() if child.text else (
                        child.attrib.get("href", "")
                    )
            return ""

        link = get("link")
        title = get("title")
        if not link or not title:
            continue
        desc = _strip_html(get("description") or get("summary") or get("content"))
        company = get("company") or get("company_name") or get("author") or ""
        title, company = _split_title_company(title, company)
        location = get("location") or get("region") or "Remote"
        out.append(_norm(src, title, company, location, link, desc,
                         get("pubDate") or get("updated") or get("published")))
    return out


# ---- JSON feeds -------------------------------------------------------------
# JSON Feed (jsonfeed.org), a plain list of jobs, or an object wrapping one
# ({"jobs": [...]}, {"data": [...]}, {"results": [...]}). Field names vary by
# site, so each value is looked up under the common spellings.
_TITLE_KEYS = ("title", "position", "job_title", "jobTitle", "name", "role")
_URL_KEYS = ("url", "apply_url", "applyUrl", "link", "job_url", "jobUrl",
             "external_url", "absolute_url", "hostedUrl")
_COMPANY_KEYS = ("company", "company_name", "companyName", "employer", "organization")
_LOC_KEYS = ("location", "candidate_required_location", "jobGeo", "region", "city")
_DESC_KEYS = ("description", "content_html", "content_text", "summary", "jobDescription",
              "descriptionPlain", "body")
_DATE_KEYS = ("date_published", "publication_date", "pubDate", "posted_at",
              "created_at", "date", "updated_at")
_LIST_KEYS = ("items", "jobs", "data", "results", "postings", "positions")


def _pick(d: dict, keys: tuple) -> str:
    for k in keys:
        v = d.get(k)
        if isinstance(v, dict):  # e.g. {"location": {"name": "Berlin"}}
            v = v.get("name") or v.get("title") or ""
        if isinstance(v, list):
            v = ", ".join(str(x.get("name", x)) if isinstance(x, dict) else str(x) for x in v)
        if v:
            return str(v)
    return ""


def _parse_json_feed(data, src: str) -> list[dict]:
    items = data
    if isinstance(data, dict):
        items = next((data[k] for k in _LIST_KEYS if isinstance(data.get(k), list)), [])
    if not isinstance(items, list):
        return []
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        title = _pick(it, _TITLE_KEYS)
        link = _pick(it, _URL_KEYS)
        if not title or not link:
            continue
        title, company = _split_title_company(title, _pick(it, _COMPANY_KEYS))
        out.append(_norm(
            src, title, company, _pick(it, _LOC_KEYS) or "Remote", link,
            _strip_html(_pick(it, _DESC_KEYS)), _pick(it, _DATE_KEYS),
        ))
    return out


def fetch_feed(url: str, label: str = "") -> list[dict]:
    """Any job feed URL: works out by itself whether it is RSS/Atom or JSON."""
    src = f"feed:{label or url[:24]}"
    r = _get(url)
    try:
        body = r.content.lstrip()
        ctype = r.headers.get("content-type", "").lower()
        if "json" in ctype or body[:1] in (b"{", b"["):
            return _parse_json_feed(r.json(), src)
        return _parse_rss(body, src)
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError(f"could not parse feed: {exc}") from exc


def fetch_greenhouse(company: str) -> list[dict]:
    slug = company.strip().rstrip("/").split("/")[-1]
    r = _get(
        f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
    )
    out = []
    for j in r.json().get("jobs", []):
        out.append(_norm(
            f"greenhouse:{slug}",
            j.get("title", ""),
            (j.get("company_name") or slug),
            (j.get("location", {}) or {}).get("name", "Remote"),
            j.get("absolute_url", ""),
            _strip_html(j.get("content", "")),
            j.get("updated_at", ""),
        ))
    return out


def fetch_lever(company: str) -> list[dict]:
    slug = company.strip().rstrip("/").split("/")[-1]
    r = _get(f"https://api.lever.co/v0/postings/{slug}?mode=json")
    out = []
    for j in r.json():
        cat = j.get("categories", {}) or {}
        out.append(_norm(
            f"lever:{slug}",
            j.get("text", ""),
            slug,
            cat.get("location", "Remote"),
            j.get("hostedUrl", ""),
            _strip_html(j.get("descriptionPlain") or j.get("description", "")),
            "",
        ))
    return out


def fetch_ashby(company: str) -> list[dict]:
    """A company's Ashby board (public JSON API)."""
    slug = company.strip().rstrip("/").split("/")[-1]
    r = _get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
    out = []
    for j in r.json().get("jobs", []):
        loc = j.get("location")
        if isinstance(loc, dict):
            loc = loc.get("name") or "Remote"
        out.append(_norm(
            f"ashby:{slug}",
            j.get("title", ""),
            slug,
            loc or "Remote",
            j.get("jobUrl") or j.get("applyUrl", ""),
            _strip_html(j.get("descriptionHtml") or j.get("description", "")),
            j.get("publishedAt", ""),
        ))
    return out


def fetch_single_job(url: str, raise_on_error: bool = False) -> dict | None:
    """Best-effort extraction of one job posting from a page URL.

    Returns None when no job could be read (no title, or a hard failure with
    `raise_on_error=False`). With `raise_on_error=True`, hard failures raise a
    short RuntimeError reason instead, so the scan can mark the source blocked
    (bots refused) or failed (a real error).
    """
    if not robots_allows(url):
        if raise_on_error:
            raise RuntimeError("blocked by robots.txt")
        return None
    try:
        r = requests.get(url, headers=HEADERS, timeout=25)
    except requests.exceptions.Timeout as exc:
        if raise_on_error:
            raise RuntimeError("timeout") from exc
        return None
    except requests.exceptions.RequestException as exc:
        if raise_on_error:
            raise RuntimeError("request failed") from exc
        print(f"[single job] {url} failed: {exc}", file=sys.stderr)
        return None
    if r.status_code != 200:
        if raise_on_error:
            raise RuntimeError(f"HTTP {r.status_code}")
        return None
    if looks_blocked_html(r.text):
        if raise_on_error:
            raise RuntimeError("blocked by the site (captcha / access denied)")
        return None
    try:
        soup = BeautifulSoup(r.text, "html.parser")

        def meta(prop):
            el = soup.find("meta", property=prop) or soup.find("meta", attrs={"name": prop})
            return el.get("content", "").strip() if el else ""

        title = meta("og:title") or (soup.title.get_text(strip=True) if soup.title else "")
        h1 = soup.find("h1")
        if h1 and len(h1.get_text(strip=True)) > 3:
            title = title or h1.get_text(strip=True)
        company = meta("og:site_name")
        # body text as description
        for tag in soup(["script", "style", "nav", "header", "footer"]):
            tag.decompose()
        body = soup.get_text(" ", strip=True)
        description = meta("og:description") or body[:6000]
        if not title:
            return None
        return _norm("manual", title, company, "Unknown", url, description)
    except Exception as exc:
        if raise_on_error:
            raise RuntimeError(f"could not parse page: {exc}") from exc
        print(f"[single job] {url} failed: {exc}", file=sys.stderr)
        return None


def fetch_generic(url: str, label: str = "") -> list[dict]:
    """Very best-effort: treat the page as a single posting.

    Raises a short reason when nothing can be read, so a url: source that is
    blocked or unparseable shows as failed rather than silently empty.
    """
    job = fetch_single_job(url, raise_on_error=True)
    if job:
        job["source"] = f"url:{label or url[:24]}"
        return [job]
    raise RuntimeError("no parser matched this page")


def _detect_ats(text: str) -> tuple[str | None, str | None]:
    """Find a known applicant-tracking-system board in a URL or HTML string.
    Returns (kind, slug)."""
    t = text or ""
    m = re.search(r"greenhouse\.io/embed/job_board\?for=([a-z0-9-]+)", t)
    if m:
        return ("greenhouse", m.group(1))
    m = re.search(r"boards\.greenhouse\.io/([a-z0-9-]+)", t)
    if m:
        return ("greenhouse", m.group(1))
    m = re.search(r"jobs\.lever\.co/([a-z0-9-]+)", t)
    if m:
        return ("lever", m.group(1))
    m = re.search(r"jobs\.ashbyhq\.com/([a-z0-9-]+)", t)
    if m:
        return ("ashby", m.group(1))
    return (None, None)


def _fetch_by_kind(kind: str, slug: str, label: str = "") -> list[dict]:
    if kind == "greenhouse":
        return fetch_greenhouse(slug)
    if kind == "lever":
        return fetch_lever(slug)
    if kind == "ashby":
        return fetch_ashby(slug)
    return []


def fetch_company(url: str, label: str = "") -> list[dict]:
    """Scan a company's careers page: detect its ATS and pull the whole board.
    Falls back to treating the page as a single posting."""
    kind, slug = _detect_ats(url)
    if kind:
        return _fetch_by_kind(kind, slug, label)
    r = _get(url)
    kind, slug = _detect_ats(r.text)
    if kind:
        return _fetch_by_kind(kind, slug, label)
    return fetch_generic(url, label)


_DISPATCH: dict[str, Callable] = {
    "feed": fetch_feed,
    "rss": fetch_rss,
    "greenhouse": lambda v, label="": fetch_greenhouse(v),
    "lever": lambda v, label="": fetch_lever(v),
    "ashby": lambda v, label="": fetch_ashby(v),
    "company": fetch_company,
    "url": fetch_generic,
}


def run_custom_sources(
    sources: list, on_progress: Callable[[str, int, int, str | None, str], None] | None = None
) -> tuple[list[dict], dict]:
    """sources: list of objects with .kind, .value, .label, .enabled."""
    jobs: list[dict] = []
    counts: dict[str, int] = {}
    seen: set[str] = set()
    for s in sources:
        if not getattr(s, "enabled", True):
            continue
        fn = _DISPATCH.get(s.kind)
        if not fn or not s.value:
            continue
        name = f"{s.kind}:{s.label or s.value}"[:40]
        if on_progress:
            on_progress(name, 0, len(jobs), "scanning", "")
        try:
            batch = fn(s.value, s.label) if s.kind in ("feed", "rss", "url", "company") else fn(s.value)
        except Exception as exc:
            print(f"[custom {s.kind}] {s.value} failed: {exc}", file=sys.stderr)
            if on_progress:
                status = "blocked" if is_blocked_error(str(exc)) else "failed"
                on_progress(name, 0, len(jobs), status, str(exc))
            counts[name] = 0
            continue
        added = 0
        for j in batch:
            u = j.get("url", "")
            if not u or u in seen:
                continue
            seen.add(u)
            jobs.append(j)
            added += 1
        counts[name] = added
        if on_progress:
            on_progress(name, added, len(jobs), "done", "")
    return jobs, counts


def test_source(kind: str, value: str, label: str = "") -> list[dict]:
    """Fetch one source without saving it, so the user can check a feed works."""
    fn = _DISPATCH.get(kind)
    if not fn or not value.strip():
        return []
    try:
        return fn(value.strip(), label) if kind in ("feed", "rss", "url", "company") else fn(value.strip())
    except Exception as exc:
        print(f"[test {kind}] {value} failed: {exc}", file=sys.stderr)
        return []
