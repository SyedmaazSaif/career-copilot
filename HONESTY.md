# HONESTY.md

## Tested and working (ran locally, saw the result)
- **EU job portals (Landing.jobs, ICTCareer, newjob.tech, ITJobs.pt, Duunitori).**
  Five of the ~25 portals on the EU brief allow polite automated access without
  a login wall or Cloudflare challenge (every other one is recorded as skipped
  in docs/eu-portals-probe.md with the exact reason). New adapters
  `backend/eu_portals.py` parse each board's server-rendered JSON. They tag
  every job with city, country, and visa-sponsorship / relocation "mentioned"
  flags (never a guarantee), and a pure heuristic language filter
  (`backend/language_filter.py`) drops postings that require a non-English
  language or are written in one. Verified by 269 unit tests against saved real
  samples in `tests/fixtures/` (no network in tests) and `npm run build`. Live
  smoke (CLI): Duunitori 20 → 8 after the language filter, ITJobs.pt 30,
  newjob.tech 6, Landing.jobs 16, ICTCareer 0 for "python".
- **T12 desktop alert for new strong matches.** The "which jobs" decision is
  a pure function (`backend/notifications.select_new_strong_matches`) locked by
  10 unit tests (threshold boundary, new-vs-old, weak-vs-strong, never
  re-alert an already-notified job). Full suite 230 and `npm run build` pass.
  The native notification itself, the click-to-open-Jobs behaviour, and the
  Settings toggle all need a real Electron launch to verify (see below).
- **T11 min pay + US hours warning.** Verified salary parsing converts GBP/PKR
  to annual USD and normalises hourly/monthly (`tests/test_salary.py`, 7 tests);
  a US-working-hours signal ("9-5 EST", "PST hours", "US business hours",
  "Eastern time") now produces a red-flag warning (5 tests); the min-pay filter
  keeps jobs without pay unless "Hide jobs without pay" is ticked. Full suite
  220 and `npm run build` pass. The badge and toggle need a real launch to
  click through.
- **T10 filters really filter.** The Jobs-page filter is now a pure module
  (`src/jobFilters.mjs`) with strict AND semantics, verified by a plain-node
  test (`scripts/test-job-filters.mjs`, 9 checks, no new dependency), the full
  pytest suite (208) and `npm run build`. The list shows "Showing X of Y jobs",
  and the min-pay filter keeps jobs without pay (the "hide without pay" toggle
  lands in T11).
- **T9 eligibility badge + filter.** Each job is now labelled Worldwide /
  Pakistan OK / Restricted / Unclear (from citizenship/clearance gates,
  time-zone locks, "X only" / "must be based in X", and region mentions), shown
  as a coloured badge and filterable on the Jobs page. Verified by 18 tests
  (real-looking examples), full suite 208 and `npm run build`.
- **T8 work-type badge + filter.** Work type now classifies freelance,
  fractional and project-based (not just contract), shows as a badge on each
  row (and in JobDetail's Type fact), and the scan queries add
  fractional/project-based/contract + title forms. Verified by 11 tests, full
  suite 190 and `npm run build`.
- **T7 The Muse job board.** The Muse API was already wired in; added a polite
  0.3s pause between pages and strengthened the fixture test to assert the full
  app job-model shape against `tests/fixtures/muse.json` (no network). Full
  suite 179 and `npm run build` pass.
- **T6 jobs empty state without a resume.** The Jobs page now detects a missing
  resume/profile and, instead of an empty table, shows "no jobs yet because
  there's no resume to match against" with an Upload resume button that opens
  the Profile page. Verified by `npm run build` and the full suite (179 pass).
  The actual button and copy need a real launch to click through.
- **T5 short acronyms in matching.** AI, ML, PM, BA, UX, QA, BI, HR, UI, PO,
  SRE and NLP now survive matching as whole words (matched only as standalone
  tokens, so "ai" never matches inside "maintain"). Verified by 8 tests
  (`tests/test_short_acronyms.py`), full suite 179, and `npm run build`.
- **T4 LinkedIn off by default.** New installs and upgraded installs no longer
  scrape LinkedIn unless the user explicitly turns it on in Settings, where a
  short warning now says it risks the account and is against LinkedIn's terms.
  Verified by 5 pure-logic tests (`tests/test_linkedin_optin.py`) and the full
  suite (171 pass) + `npm run build`. The Settings warning and the on/off toggle
  need a real app launch to click through.
- **T3 README honesty.** Removed the stale Kanban-pipeline and "analytics tab"
  claims and deleted `src/components/Kanban.jsx` (grep confirms nothing imports
  it; `npm run build` still passes). The privacy section now states that the
  optional DeepSeek AI sends profile/CV/job text to DeepSeek's servers, whereas
  local Ollama keeps it on the Mac.
- **T2 auto-push + public-repo privacy audit.** Why auto-push stopped: the
  launchd agent `com.syedmaazsaif.career-copilot.autopush.plist` is missing from
  `~/Library/LaunchAgents/` and no git hooks are installed, so
  `scripts/auto-push.sh` no longer runs every 30 min; `gh auth status` is still
  valid. Audited the whole tracked tree and history for private data before any
  push: nothing private is tracked — `master_profile.yaml`, `.env`, DBs and CVs
  are gitignored (and were never committed); the only tracked PDF is the fake
  `samples/ats-sample-cv.pdf`; the only emails in tracked files are a
  font-license address and a public Hacker News posting inside a test fixture.
  `.gitignore` hardened (`*.db`, `*.sqlite*`, `.env.*`, `_to_delete/`, CV
  pdf/docx/doc anywhere). The launchd agent is re-created and loaded at the end
  of the job (see Partial until then).
- **T1 privacy — local API locked down.** The backend no longer answers any
  website open in the user's browser: CORS is limited to the app's own origins
  (the Vite dev server and the packaged app's `file://` renderer, whose Origin
  is `null`), every route except `/health` requires the per-launch
  `X-Copilot-Token` (a fresh random value each launch, passed
  Electron → backend env → renderer via preload), and the Host header must be a
  loopback host (blocks DNS rebinding). Verified: 9 new tests in
  `tests/test_privacy.py` (wrong-origin preflight refused, no ACAO for a hostile
  origin, missing/wrong token → 401, bad Host → 403, correct token and allowed
  origin work, `/health` stays open); full suite 166 pass; `npm run build`
  passes. Not verified: the real Electron launch (token hand-off through preload
  into the first renderer request) — needs a GUI launch.
- **Autopilot fix: random "Failed to fetch" (2026-12-10, Claude via chat, NOT committed)**
  — likely cause (not confirmed from Maaz's log): the runner held SQLite's
  write lock while waiting for DeepSeek (up to 10 calls per pass), and also
  rewrote all ~10k review rows every 10 minutes, so other saves hit
  "database is locked" (5 s default) and the UI showed "Failed to fetch".
  This got worse after the 2026-12-09 fix, because AI reviews then actually
  ran. Fixed in `backend/autopilot/runner.py`: commit the eligibility pass
  before any AI call, commit each AI result on its own, write only rows that
  changed, one pass at a time (Run now vs background), and the background
  loop skips a pass when there is no new scan and no AI review waiting.
  Verified: new `tests/test_autopilot_locking.py` FAILS against the old
  behaviour and passes now; 156 tests pass (Linux VM, not the Mac venv).
  Not verified: the live app on the Mac after restart.
- **Autopilot fix: empty Today list (2026-12-09, Claude via chat, NOT committed)**
  — Maaz reported "Autopilot complete" with nothing listed. Causes found in
  his real DB: (1) the app's match scores top out around 41 (no remote job
  reached 70), and the AI review only ran for jobs >= 55, so AI never ran and
  nothing passed; (2) home country was saved as "UTC+5)" (the location parser
  took the text after the last comma of "Islamabad, Pakistan (PKT, UTC+5)");
  (3) eligibility scanned the whole description for region words, so
  "US Only", "Remote Canada", "USA" and Boston jobs were marked "open".
  Fixed: location-first, word-bounded eligibility (+ US states/cities, region
  markers); `country_from_location` + auto-repair of the bad saved country;
  final score = AI fit (no 0.6/0.4 blend); AI reviews the best 50 eligible jobs
  by match score, 10 per run; Today = AI-strong jobs first, then filled with
  not-yet-reviewed jobs by match score (card says so); Run now always
  re-checks (no "nothing new" skip). Verified: 154 tests pass (11 new) in a
  Linux VM with the same requirements (not the Mac venv); dry run on a copy of
  his DB with AI off: 469 open / 5,591 unclear / 4,109 blocked, Today shows 10
  real jobs. Not verified: the app restarted with this code, real DeepSeek
  reviews, `npm run build` (frontend only gained one note line).
- **Autopilot (Beta) backend + wiring** — on branch `feature/autopilot`. Verified
  with a live backend restart: `/api/autopilot/settings` returns
  `enabled:false` (off by default), `/api/autopilot/today` returns 409 while
  off, `/health` is unchanged, and all 12 routes are registered with no startup
  error (the three new tables are created by the existing `create_all`).
  17 new unit tests pass (eligibility rules incl. pay gate and
  settings-driven home country; AI review fallback + description-hash cache;
  isolation: off = 409 + inert, a run changes no existing `jobs` columns, and
  only "I applied" moves a job to Applied via the Jobs page's
  `_apply_stage_change`). Full suite: 143 tests pass; `npm run build` passes.
- **Scan "sources" panel redesign** — the scan strip no longer renders the
  wall of per-source monospace text. Default view is compact (jobs found with
  thousands separator, "N of M sources done", a determinate progress bar,
  one-line "Now scanning…" ticker); "View sources ▾" opens a grouped, sorted,
  filterable `<table>` (Job boards / Company career pages / Custom feeds) with
  Source / Type / Jobs / Status columns, dimmed 0-job rows, failed rows styled
  with the error in a tooltip, and a "possible duplicate" tag. Collapsed state
  is remembered in `localStorage`. Backend streams per-source status
  (`waiting`/`scanning`/`done`/`failed`) + error through `on_progress` into
  `ScrapeRun.source_health`, and stores the full `source_list` for grouping;
  fetchers now raise a short reason ("HTTP 403", "timeout", "no parser
  matched") on hard failure so "failed" is distinct from "worked but empty" —
  every raise is caught at the scan level, so which jobs are found is
  unchanged. A separate **"Blocks bots"** status (neutral grey, not a warning)
  is now distinguished from "Failed": `is_blocked_error`/`looks_blocked_html`
  classify HTTP 403/429, captcha/"access denied" pages, Cloudflare challenges
  and `robots.txt` disallow as blocked; timeouts, bad URLs and parse errors
  stay "Failed". We never try to bypass the blocking. Also fixed a
  pre-existing bug: the scan-completion block wrote to a detached `ScrapeRun`
  object, so `status="done"`, `source_health` and `finished_at` were silently
  dropped and every scan since Oct 30 stayed stuck as "running" (193 stuck
  runs). It now re-fetches the run in its own session (verified by a scripted
  save-and-reread). Verified: 126 Python tests pass (7 new in
  `tests/test_scan_sources.py`), `npm run build` succeeds, `init_db` adds the
  `source_list` column, `ScrapeRunOut` serialises `source_list` +
  `source_health`, and `_build_source_list` against the live DB returns 139
  sources (13 boards + 107 companies + 19 custom) with the Stripe duplicate
  (`company:greenhouse:stripe` vs `company:stripe`) flagged. Two runtime bugs
  found only during a live scan and fixed: (1) `on_progress` mutated a nested
  dict in place so SQLAlchemy saw "no change" and never saved "done"/"blocked"/
  "failed" — every source stayed "scanning"; the inner dict is now copied
  first. (2) `company_registry.py` used `sys.stderr` without importing `sys`,
  so the scan crashed with "name 'sys' is not defined" when a company board
  failed; `import sys` added. Both verified: the isolated save-and-reread shows
  correct statuses, and a live scan (run 245) now reports Done/Scanning
  correctly and is progressing. See Partial for what still needs a real launch.
- **Dark mode** — added a dark clay theme for the main app (Profile / Jobs /
  Settings) with a sidebar toggle that cycles Auto → Light → Dark. Auto follows
  the OS `prefers-color-scheme`, the choice is stored in `localStorage`, and an
  inline script in `index.html` sets the theme before first paint (no light
  flash). The dark palette is `[data-theme="dark"]` overrides of the existing
  CSS tokens; the light theme is unchanged. Contrast verified by script: ink
  11.9–15.1:1, muted 6.0–7.4:1, petrol text 5.0–6.6:1, white-on-violet badge
  5.6:1, amber 7.4–8.9:1, rose 5.6–6.1:1 (all ≥ 4.5:1). `npm run build`
  succeeds; 97 Python tests pass. The actual look, toggle cycle and persistence
  need a real app launch (see Partial).
- **Apply window dark theme + fonts** — the "Apply" helper window now reads the
  same `cc-theme` key (falls back to the OS) and has `[data-theme="dark"]`
  overrides for its own clay chrome. Added JetBrains Mono to its Google Fonts
  link so the address bar matches the main app; both windows now load the same
  three fonts (Fredoka, Nunito, JetBrains Mono), and the dark theme changes no
  font tokens, so fonts are identical in light and dark. Both inline scripts
  pass `node --check`; build and 97 tests still pass.
- **GCC job-portal directory** — added a built-in "GCC job portals" panel in
  Settings listing all 28 Gulf portals (name, country, focus) with an Open
  button per portal. These are one-click shortcuts, not scanner sources: most
  of the boards block automated access, so the app never tries to bypass them.
  Also scrubbed the user's real name from a code comment and a HONESTY.md note
  (replaced with a generic example). `tests/test_portals.py` passes;
  `npm run build` succeeds; `backend.main` imports cleanly. The panel itself
  needs a real app launch to click through (see Partial).
- **Scan-page visibility + stale-job cleanup** — the Jobs page now shows the
  target companies by name ("Tracking N target companies: …") and friendly names
  in the live "Scanning your sources" line (mapping the internal
  `company:ats:slug` keys to company names). Also, the job list now hides
  "Sourced" postings older than 30 days by default (new `hide_stale` query
  param, default on, with a checkbox on the Jobs page to show them again).
  Verified live against the real DB: 8,194 non-closed jobs → 6,825 with old
  postings hidden (1,369 old Sourced postings hidden). 92 tests pass;
  `npm run build` succeeds.
- **Resume AI model choice + DeepSeek model-name fix** — the resume upload now
  lets the user pick which AI reads it (Ollama / DeepSeek / Custom), defaults to
  the Settings choice, and when that model isn't ready shows the real error plus
  a hint and a "read again" button. Root cause found and fixed: the saved model
  name was "Deepseek" (invalid — DeepSeek only accepts `deepseek-chat` or
  `deepseek-reasoner`), so every paid call failed and the upload silently fell
  back to the basic reader. `save_ai_config` now normalizes DeepSeek model names
  and the Settings UI shows a dropdown of the two valid ones. Verified the
  provider override routes correctly (`preflight("deepseek")` → "no API key set",
  `preflight("ollama")` → "local AI is switched off"). 92 tests pass; `npm run
  build` succeeds.
- **Netherlands companies** — added 16 companies to the target-companies scanner
  (Optiver, Flow Traders, Maven Securities, BlockTech, Leaseweb, Bitvavo, Stream,
  Plumerai, GreenFlux, Gerimedica, OLYX, Flexport, A2G Consulting, Wypoon,
  Riverflex, Rightangled). New connectors verified live: `recruitee`
  (`{slug}.recruitee.com/api/offers`), `teamtailor` (`{slug}.teamtailor.com/jobs.json`),
  `rss` (any jobs feed), and `optiver` (parses the sitemap). Fetched 580 jobs
  across the 16 and ingested 403 new jobs into the DB; Product Manager /
  Business Analyst / Program Manager roles are present. 91 unit tests pass;
  `backend.main` imports cleanly.
- **Direct-link resolver** — new `direct_url` / `link_type` / `resolved_via` /
  `resolved_at` fields; an ordered resolver (source field → redirects → ATS
  slug lookup → web search → careers page) with verification before saving; and
  a config-file aggregator blocklist. Backfill ran on 32 real jobs: 21
  direct_job, 10 careers_page, 1 original (methods: source_field 12, ats 9,
  careers_page 10, none 1). 5 direct_job links open-checked live — all returned
  HTTP 200 with the job title on the page. Mirror/aggregator domains
  (role.com, jobee.pro, campusbuilding.com, statenaukri.com, sprouthrjobs.com,
  jobera.com) are rejected by a company-name-in-domain + known-ATS check and
  blocklisted. 91 unit tests pass; `npm run build` succeeds; `backend.main`
  imports cleanly. Also fixed a Himalayas scraper bug that double-prefixed its
  `applicationLink`.
- **CV headline fix** — a generated CV no longer prints the job's title under
  the name. Generated a real PDF against the live profile for a fake
  "Senior Technical Product Manager - AvaCloud" job and read the first lines:
  the name is followed by the profile's own title ("Product Manager — Consumer
  Platforms, Fintech & AI Products"), while the job title is kept only in the
  filename. The "Target title" field that caused the mix-up was removed from
  the job page.
- **Country filter** — new "Any country" dropdown on the jobs screen derives a
  country from each job's free-text location (`src/countries.js`). The mapping
  was exercised with node against real location strings ("USA" → United States,
  "Corby, England, United Kingdom" → United Kingdom, "New South Wales, Australia"
  → Australia, "Remote - US only" → United States). `npm run build` succeeds; the
  Settings section is relabelled "Countries to search". The dropdown itself needs
  a real app launch to click through (see Partial).
- **Country tagging (backend)** — new `country` column on jobs, derived from
  location at ingest and backfilled on the live DB (5,494 of 10,674 jobs got a
  country). `derive_country` unit-tested (6 tests, including "New South Wales"
  → Australia and "Northern America, LATAM…" → no country). Verified `JobOut`
  returns the country ("USA" → United States). Career-page jobs flow through the
  same ingest path, so they are tagged too. Full suite now 70 tests pass;
  `npm run build` succeeds; `backend.main` imports cleanly.
- **CV output** — generated on a throwaway DB with a fake profile: filename
  `Firstname_Lastname_Product_Manager.pdf`, PDF + Word copy both written to the
  chosen `cv_folder`, PDF text extractable (ATS-safe).
- **Cover letters + screener answers** — fact-based, cover letter saved as PDF.
- **Follow-up assistant** — returns only "Applied" jobs with no reply after 5
  days (correctly excluded a replied job).
- **"Where am I stuck"** — diagnosis returns the expected heading.
- **ATS keyword check** — correct missing keywords + profile tips.
- **Company careers-page scanning** — ATS detection unit-tested (Greenhouse,
  Lever, Ashby, embed URL, no-ATS); live Greenhouse "stripe" fetch returned 714
  jobs.
- Existing suite: `python -m unittest discover -s tests` → 64 tests pass.
- **AI provider choice** — new DeepSeek / OpenAI-compatible client + `llm` dispatch
  unit-tested (success, provider error, JSON parsing, fence stripping, provider
  routing); 10 tests pass. `backend.main` imports cleanly with the new
  `/api/ai/config` endpoints.
- **Claymorphism reskin** — the whole UI (main app + apply window) moved from the
  dark neon theme to a light pastel clay theme: lavender ground, white clay
  surfaces, soft violet accent, Fredoka + Nunito typography, inner+outer clay
  shadows. `npm run build` succeeds; electron files pass `node --check`; all text
  accent colours verified ≥ 4.5:1 contrast on their backgrounds.
- **Own CV upload** — new `/api/own-cv` router unit-tested (upload stores the
  file + row, empty file and wrong extension rejected, newest-first list, delete
  removes the file). 5 tests pass; `backend.main` imports with the new route.
- **Jobicy source** — `fetch_jobicy` fetched 100 real jobs live, and a fixture
  test (`tests/test_jobicy.py`) parses a saved real Jobicy reply.
- **Scan-coverage diagnosis** — verified live that Hiring.cafe now redirects to
  `hiringcafe.com` behind Cloudflare (403 blocks), and that a Bing-RSS "search
  the web" pass returns dictionary/Wikipedia pages rather than jobs (so it was
  not shipped).
- `backend.main` imports cleanly; `npm run build` succeeds; electron files pass
  `node --check`.
- **Arc-style browser (files)** — `electron/main.js`, `electron/apply-preload.js`
  and the inline script in `electron/apply-window.html` pass `node --check`, and
  the frontend still builds cleanly. The window itself needs a real launch.
- **Browser architecture** — rebuilt on `WebContentsView` (one managed view per
  tab, owned by the main process) instead of the deprecated `<webview>` tag,
  which was causing pages to fail to render.
- **Password CSV import** — the CSV parser was exercised against Chrome and
  Firefox export shapes (quoted fields, embedded commas and doubled quotes) and
  produced the expected rows.
- **Company-by-name resolver** — `resolve_source` unit-tested (Greenhouse board,
  generic careers page, not-found, empty name rejected); 4 tests pass.
- **Job discovery upgrade** — live-verified connectors for Greenhouse, Lever,
  Ashby, Workable, Hacker News "Who is hiring" and The Muse. A real scan (2
  queries, 9 sources) returned 658 unique jobs, ~364 from the new sources
  (HN 224, Jobicy 100, Muse 40). Location-eligibility, title expansion, skills
  weighting, dedup and the auto-growing registry are unit-tested.

## Partial / unproven
- **EU portals GUI + language filter.** The visa/relocation badges, the country
  shown per job, and the visa/relocation filters are in the Jobs page but no
  GUI click-through was done here (needs Maaz to open the app). The language
  filter is a heuristic (keyword/script detection), not a language model, so
  some non-English postings may slip through and some English ones may be
  dropped.
- **T12 desktop alert (native notification + click-to-open + Settings toggle)**
  — the selection logic is unit-tested, and the backend endpoints/Electron
  polling/syntax all pass checks, but no GUI launch was done here. The native
  `Notification` on macOS may not appear from an unsigned/dev build (Apple
  shows notifications under the app's identity only when properly signed); this
  needs Maaz to run a scan with a strong match present and confirm the
  notification, the click-to-Jobs behaviour, and the Settings off-toggle.
- **Autopilot (Beta) GUI + real AI** — the whole tab needs Maaz to click
  through: toggle ON in Settings, the Autopilot tab appearing, Run now
  producing a funnel + Today list from real scanned jobs, Prepare generating a
  real CV + cover letter, Open & apply opening the apply window, and I applied
  moving the job to Applied. A real AI fit review (Ollama is enabled on this
  machine) and a real "why this role/company" note have not been run here; the
  code paths are unit-tested with the LLM mocked. Light/dark look of the
  `ap-` styles needs a visual check.
- **Scan "sources" panel (live scan + GUI)** — the backend is currently running
  the previous build, so a real live scan was not run against the new code; the
  "failed vs empty" distinction and the breakdown table updating live need a
  real scan after a restart. The actual look (grouped table, dimming, filter
  chips, sticky header, scroll), the remembered expanded/collapsed choice, and
  the after-scan one-line summary need a real app launch to click through.
- **Dark mode (look + toggle)** — verified by build + contrast script only;
  the real look on dark surfaces, the Auto/Light/Dark toggle cycle, and
  `localStorage` persistence need a real app launch to confirm (both the main
  app and the Apply window).
- **GCC job-portal panel** — verified by unit test + build + import only; the
  actual list and Open buttons need a real app launch to click through, and the
  portal URLs are a hand-curated directory (not all verified live).
- **AI provider (end-to-end)** — the DeepSeek client is unit-tested with mocked
  HTTP, but a real DeepSeek/Custom API call, and the Settings key-save flow
  (safeStorage → backend restart → config re-read), need a real app launch with
  a real key to confirm. No live paid call has been made.
- The desktop app was not launched in this environment — no GUI click-through.
  All UI, apply-window buttons, and the `cv_folder` migration against the live
  database (runs on next app start) need a real launch to confirm.
- **Claymorphism reskin** — verified by build + syntax + contrast checks only; the
  actual look (soft 3D clay surfaces, fonts, hover/press feel) needs a real app
  launch to confirm it reads as intended.
- Lever and Ashby live fetches were not run (only Greenhouse verified live).
- **Arc-style browser UI** — the tab sidebar, pinned boards, and save/fill login
  were not launched in a GUI; they pass syntax/build checks only. Tab switching,
  cookie sharing across tabs, and login save/fill need a real app launch.
- **Password import + company search UI** — the "Import from file" button and the
  "Find a company by name" field build cleanly but need a real app launch to
  confirm end-to-end (file picker → import; name → resolve → add).
- **Own CV upload UI + apply-window attach** — the "Your own resume" box on the
  Profile page and the updated `Attach CV` button (now prefers the user's own CV)
  build cleanly and pass syntax checks, but need a real app launch to confirm the
  upload → attach flow end-to-end.
- **Jobicy in a real scan** — verified `fetch_jobicy` alone; a full scan with
  Jobicy enabled (and its jobs ingested + scored) needs a real app run.
- **Recruitee connector** — implemented but not verified: no live public
  endpoint found (`{company}.recruitee.com/api/offers` 404s; the app API is
  auth-gated). Kept disabled-by-default, returns [].
- **Web-search ATS discovery** — implemented but returns ~0 boards in practice:
  DuckDuckGo challenges, Bing returns no `site:` results, Mojeek disallows
  `/search`. Auto-grow is the effective discovery path.
- **Gmail alerts ("alerts inbox" source)** — skipped by the user's request. No
  Google sign-in or account access is requested; the source is off and not built.
- **Settings UI (target companies, exclusion words/industries)** — builds cleanly
  but needs a real app launch to confirm end-to-end.
- **Direct-link resolver in the live scan + UI** — the resolver runs at the end
  of each scan (capped at 10 jobs/scan) and the Apply button/labels are wired,
  but neither was launched in a GUI. The in-app browser opening a resolved
  direct link, and the automatic per-scan resolution, need a real app launch.
- **Secfi + AMOLF** — no public, machine-readable job source found (Secfi uses a
  Homerun JS embed whose account slug isn't discoverable from the page; AMOLF is
  a custom WordPress site with no vacancy feed/API). Both are added disabled as
  "needs source" and are not scanned.
- **Optiver** — jobs come from the sitemap and titles are derived from the URL
  slug (no description fetched), so titles are approximate. Ingest of the ~580
  new-company jobs took ~7–8 min (scoring is CPU-bound) — existing behaviour.

## Needs human review
- Privacy: generated files and the profile stay local. `cv_folder` is a user-set
  path; no name/path is hard-coded. // HUMAN REVIEW NEEDED: resume/profile data
- "Attach CV" reveals the file in Finder/Explorer (one drag away); it does not
  inject files into a job site's upload field — browsers block that, and the
  app's rule is "you apply yourself; the app never submits for you".
- **Local logins** — the in-app browser can save website passwords (encrypted
  via the OS keychain) and fill them on the saved site. // HUMAN REVIEW NEEDED:
  password handling
- **Password import** — imports passwords from a user-chosen CSV (exported from
  another browser); each is encrypted via the OS keychain before writing to disk
  and nothing is logged. // HUMAN REVIEW NEEDED: password import
- **AI API key** — the DeepSeek / custom-model key is stored with Electron
  `safeStorage` (OS keychain/DPAPI), passed to the backend only as an in-memory
  environment variable, and never written to a file or logged. The Settings UI
  never shows the saved key back. // HUMAN REVIEW NEEDED: API key handling
- **Gmail alerts (skipped)** — not built. If revisited later, it must be
  READ-ONLY (never send, delete, label or change read state). // HUMAN REVIEW
  NEEDED: email access
