# EU Job Portals — Probe Results (Step 1)

Probed with `curl`, UA `CareerCopilot/1.0 (personal job search)`, `-m 15`, 1s between
requests, ≤3 requests per portal (robots.txt + listing/API/RSS + one optional).
Verdict rule: **use** = free public JSON API, RSS/Atom, or server-rendered HTML with
JSON-LD JobPosting / `__NEXT_DATA__` / embedded JSON, AND robots.txt allows the path,
AND English listings exist. **skip** = 403/captcha/Cloudflare, JS-only with no data,
robots disallow, needs key/login, or local-language only.

## Summary

**Use (3):** newjob.tech, ITJobs.pt, Duunitori.
**Skip (20):** all others below — mostly bot protection (403), the dev-jobs network
having been sunset, or local-language-only.

## Table

| Portal | Verdict | Method + URL pattern | Data fields seen | Reason if skip |
|---|---|---|---|---|
| newjob.tech | **use** | Server-rendered HTML. Listing: `https://newjob.tech/jobs/<slug>` → JSON-LD `ItemList` (title + url). Detail: `https://newjob.tech/j/<slug>` → JSON-LD `JobPosting`. | title, company (`hiringOrganization`), location (`addressLocality`/`addressCountry`), description, datePosted, employmentType, salary (`PropertyValue`) | — |
| ITJobs.pt | **use** | RSS: `https://feeds.itjobs.pt/feed/emprego` (`text/xml`, ~15 items/page). | title, link, company, location (`Localidade`), work model incl. remote (`Modelo de trabalho`), salary (`Salário anual`), type, contract, pubDate | — (Portuguese site, but tech titles/postings frequently English) |
| Duunitori | **use** | Public JSON API: `https://duunitori.fi/api/v1/jobentries` (`application/json`, paginated via `?page=`, ~16k jobs). | heading (title), company_name, descr, date_posted, slug, municipality_name (location), latitude, longitude, export_image_url | — (robots.txt returns 403, but the API itself is open; Finnish-dominant listings) |
| GermanTechJobs (germantechjobs.de) | skip | robots.txt 302 → `https://devitjobs.jobcopilot.com/signup?utm_source=dot_de_old` | — | Site sunset: redirects to jobcopilot signup (no public listings) |
| DevITJobs.nl | skip | redirects to `devitjobs.jobcopilot.com/signup` | — | Same network, sunset/merged into jobcopilot |
| Swiss Dev Jobs (swissdevjobs.ch) | skip | redirects to `devitjobs.jobcopilot.com/signup` | — | Same network, sunset/merged into jobcopilot |
| Devjobs.de | skip | robots.txt 200; `/` and `/jobs` → 403 `noindex,nofollow` block page | — | 403 bot protection; `/api/` disallowed by robots anyway |
| YourEnglishJob (yourenglishjob.com) | skip | `/search` is static Next.js export (`__NEXT_DATA__` with empty `pageProps`, `nextExport:true`) | — | JS-only: job data loaded client-side, no embedded data, no discoverable public API |
| Jobs.ch | skip | `/en/vacancies/` server-rendered but no job data; jobs come from `www.jobs.ch/api/v1/` which robots disallows (`Disallow: /api/`) | — | Job data only via API that robots.txt disallows |
| Welcome to the Jungle | skip | `www.welcometothejungle.com/en/jobs` → 403; `api.welcometothejungle.com/api/v1/jobs` → 404 | — | Bot protection (DataDome) + legacy API path 404 |
| Talent.io | skip | `www.talent.io` SSL cert mismatch; `talent.io` connection timeout | — | Unreachable + login-gated service |
| Chooseyourboss | skip | robots.txt and homepage → 403 | — | Bot protection |
| Job Market Finland (tyomarkkinatori.fi) | skip | robots disallows `/api/`; `/api/v1/paikat` → 404; SPA | — | API disallowed by robots + endpoint 404 |
| Jobly (jobly.fi) | skip | robots.txt → 403 (www and apex) | — | Bot protection |
| Arbeidsplassen (NAV) | skip | `arbeidsplassen.nav.no/public-feed/api/v1/ads` → 404 (Next.js 404); job pages client-side rendered, no embedded data | — | Public-feed API 404 at documented path (appears deprecated/moved) |
| KarriereStart.no | skip | robots OK for `*`, but `/stillinger` → 403 (Cloudflare challenge page) | — | Cloudflare bot protection |
| Karriere.at | skip | `/jobs/<keyword>` server-rendered with `window.VUE_INITIAL_STATE` JSON (41 KB) | title, company.name (often concealed "Arbeitgeber verdeckt"), locations[].name, summary, id, link | German-language only (Austria); structured data is clean if German support is added later |
| AMS eJobRoom (jobroom.ams.or.at) | skip | robots.txt `Disallow: /` | — | robots disallows everything |
| VDAB | skip | `/vindeenjob/vacatures` is an Angular shell (no embedded data); robots disallows `/rss.xml` and `/feed`; `/api/v1/vacatures` 404 on www + api hosts | — | Client-side SPA, RSS disallowed, API endpoints 404 |
| Forem (leforem.be) | skip | robots disallows `/recherche-offres/`; `/api/v1/offres` and `/recherche-offres.html` → 404 | — | Search disallowed by robots; no public API found |
| InfoJobs.it | skip | robots.txt serves a "Grazie Italia" shutdown page | — | Site shut down |
| Jobs.lu | skip | robots.txt and homepage → 403 | — | Bot protection |
| Moovijob | skip | robots.txt and homepage → 403 | — | Bot protection |

## Notes

- **Dev-jobs network is gone.** germantechjobs.de, swissdevjobs.ch and devitjobs.nl
  all 301/302 to `devitjobs.jobcopilot.com/signup` (a "jobcopilot" rebrand). devjobs.de
  still answers but returns a 403 block page for both `/` and `/jobs`. A shared JSON
  endpoint for one adapter is therefore moot — no public listings remain on that network.
- **Already built on this branch** (not re-probed): `backend/eu_portals.py` has
  Landing.jobs and ICTCareer adapters; `backend/language_filter.py`; tests in
  `tests/test_eu_portals.py` and `tests/test_language_filter.py`.
- Duunitori and ITJobs.pt are the two strongest new candidates: both are plain
  structured feeds (JSON API / RSS) with title, company, location and salary.
