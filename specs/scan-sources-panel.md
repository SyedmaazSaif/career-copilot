# Scan "sources" panel redesign

## Goal
Replace the always-visible wall of monospace per-source text on the scan strip
with a compact default view, plus an expandable, grouped, sortable, filterable
"View sources" breakdown. UX/UI only: scanning logic, the source list, and job
saving are unchanged.

## Decisions
- **Default view** (collapsed): status line, live jobs count (thousands
  separator), "N of M sources done", a determinate progress bar, an optional
  one-line "Now scanning: …" ticker, and the existing Tracking pill / Custom
  feeds / Scan buttons. The per-source wall no longer renders.
- **Breakdown** (only on "View sources"): an inline accordion under the
  progress bar with a summary chip row, single-select filter chips
  (All / Bringing jobs / No jobs / Blocks bots / Failed), and a real `<table>`
  grouped under Job boards / Company career pages / Custom feeds. Columns:
  Source, Type, Jobs (right-aligned, thousands), Status. Rows with 0 jobs are
  dimmed and sorted to the bottom of their group; then "Blocks bots" rows
  (neutral grey), then failed rows last with an amber/red style and the error
  in a tooltip. The Jobs header toggles asc/desc.
- **Finished scan**: the strip collapses to a one-line summary with a
  "View sources" link that opens the same table for the last scan.
- **Persistence**: the last scan's per-source results live on the `ScrapeRun`
  row (`source_list` + `source_health` JSON), so the breakdown survives a
  reload until the next scan. Expanded/collapsed choice is remembered in
  `localStorage` (try/catch), default collapsed.
- **Per-source status**: the backend now streams status
  (`waiting`/`scanning`/`done`/`blocked`/`failed`) and an error message through
  `on_progress`, persisted in `source_health`. Fetchers raise on hard failure
  (non-200, timeout, bad URL, no parser) instead of silently returning `[]`,
  so "blocked"/"failed" is distinguishable from "worked but empty".
  Classification (`http_client.is_blocked_error` / `looks_blocked_html`):
  HTTP 403/429, captcha or "access denied" pages, Cloudflare challenges, and
  `robots.txt` disallow → **blocked** (neutral grey); timeouts, bad URLs,
  parse errors and crashes → **failed**. We never try to bypass the blocking.
  No change to which jobs are found — every raise is caught at the scan level
  and yields the same empty result for the job list.
- **Style**: matches the existing clay/dark theme tokens; table uses the body
  font; the breakdown scrolls within ~55vh so it never pushes the job list off
  screen; keyboard/ARIA friendly.

## Out of scope
- No scan-logic, source-list, scraper, or job-saving changes.
- No remove/disable controls in the table (view-only).
- No auto-fix of 0-result/failed sources.
- Custom feeds, Remote tab and job list untouched.

## Files
- `backend/scan_manager.py`, `backend/scrapers.py`,
  `backend/custom_scrapers.py`, `backend/ats.py`, `backend/http_client.py`,
  `backend/company_registry.py`, `backend/models.py`, `backend/schemas.py`,
  `backend/db.py`
- `src/components/JobsPage.jsx`, `src/styles.css`
- Tests: `tests/test_scan_sources.py`
