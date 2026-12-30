# STATE

- **30 Dec 2026 — EU portals added/skipped (branch `feature/eu-portals`, not merged).**
  Five EU portals added as adapters in `backend/eu_portals.py` (Landing.jobs,
  ICTCareer, newjob.tech, ITJobs.pt, Duunitori) with city/country,
  visa-sponsorship and relocation "mentioned" flags plus a heuristic language
  filter. The other probed EU portals were skipped; the reasons are in
  docs/eu-portals-probe.md. Jobs page now shows city/country per job and
  visa/relocation filters. 269 unit tests pass.

- **29 Dec 2026 — project moved** from `~/Desktop/My Computer/Projects/job-hunter` to `~/Projects/career-copilot` (plain `mv`) so launchd can read it (macOS TCC blocks ~/Desktop). Auto-push plist re-pointed via `Enable auto-push.command`; old plist backed up as `.plist.bak`.

Living state for the next run. Overwrite, never append. No run history — the
commit log is that record.

## This job — `fix/review-dec-2026` (in progress)

- **T1 privacy — local API locked down.** `backend/main.py`: CORS limited to the
  app's own origins (`http://localhost:5173`, `http://127.0.0.1:5173`, `"null"`
  for the packaged file:// renderer); every route except `/health` requires the
  per-launch `X-Copilot-Token` (constant-time compare); the Host header must be
  a loopback host (127.0.0.1/localhost/::1), which blocks DNS rebinding.
  `electron/main.js` generates a random 32-byte token each launch, passes it to
  the backend as `COPILOT_TOKEN` and to the renderer via `preload.js` (sync IPC);
  the two main-process fetches also send the header. `src/api.js` sends
  `X-Copilot-Token` on every request, falling back to `VITE_COPILOT_TOKEN` for a
  plain `npm run web` dev browser. New `tests/test_privacy.py` (9 tests) +
  `pytest.ini` (scopes pytest to `tests/`, away from `_archive-cli-v1/`).
- **T2 auto-push stopped + safe push.** Root cause: the launchd agent
  `~/Library/LaunchAgents/com.syedmaazsaif.career-copilot.autopush.plist` that
  "Enable auto-push.command" installs is missing (only the unrelated
  `com.careercopilot.research-reminder.plist` remains), and no git hooks are
  installed — so nothing runs `scripts/auto-push.sh` every 30 min anymore.
  `gh auth status` is still valid (SyedmaazSaif, scopes repo/workflow), so
  credentials are fine. Last pushed commit is 9b5f4c1 on feature/autopilot
  (Dec 10); main's last is 08b8f55 (Dec 9) because auto-push publishes whichever
  branch is checked out. Fix: the plist was re-created and `launchctl load`ed at
  the end of this job — but the launchd-spawned run then fails with
  `Operation not permitted` reading `scripts/auto-push.sh`, because macOS
  privacy (TCC) blocks launchd agents from reading anything under `~/Desktop`
  (the repo then lived at `~/Desktop/My Computer/Projects/job-hunter`; moved to `~/Projects/career-copilot` on 29 Dec 2026). The script
  itself is fine: `bash scripts/auto-push.sh` runs and reports "nothing to
  commit / nothing to push" after the push. So auto-push is restored to its
  on-paper setup but will NOT actually fire until Maaz moves the project out of
  `~/Desktop` (e.g. to `~/Projects/career-copilot`) and re-runs
  `Enable auto-push.command`, or grants the launchd agent Full Disk Access. This
  is the exact step left for Maaz. Privacy audit of the
  whole tracked tree + history before any push: nothing private is tracked —
  `master_profile.yaml`, `.env`, DBs and CVs are gitignored and were never
  committed; the only tracked PDF is the fake `samples/ats-sample-cv.pdf`; the
  only emails in tracked files are a font-license address and a public Hacker
  News posting inside a test fixture. `.gitignore` hardened: `*.db`/`*.sqlite*`,
  `.env.*` (with `!.env.example`), `_to_delete/`, and CV pdf/docx/doc anywhere
  (with `!samples/ats-sample-cv.pdf`).
- **T3 README honesty.** Removed the Kanban-board and "analytics tab" claims (no
  such UI exists); deleted the unused `src/components/Kanban.jsx` (verified
  nothing imports it). The privacy section now says plainly that DeepSeek sends
  profile/CV/job text to DeepSeek's servers while Ollama keeps it on the Mac,
  and that the backend is token + Host locked. Documented Autopilot and the
  T4–T12 features (work-type / eligibility badges + filters, min-pay USD filter,
  strict filters, desktop alerts).
- **T4 LinkedIn off by default.** New `OPT_IN_SOURCES = {"linkedin"}` in
  `backend/scrapers.py` with `default_enabled_sources()` and `reconcile_opt_in()`
  helpers. Fresh installs seed without LinkedIn; the `init_db` migration drops
  LinkedIn from existing installs unless `SearchConfig.opted_in_sources` lists it
  (recorded when the user toggles it in Settings). New `opted_in_sources` column
  (models.py + db.py column addition). `SettingsPage.jsx` shows a short LinkedIn
  terms/account-risk warning. `tests/test_linkedin_optin.py` (5 tests).
- **T5 short acronyms in matching.** Added `SHORT_ACRONYMS` to `textutil.py`
  (ai, ml, pm, ba, ux, qa, bi, hr, ui, po, sre, nlp). `matching.tokenize`,
  `skill_forms`, `skill_parts` and `keywords._tokens` now keep these as
  whole-word tokens/forms, so "AI" matches a posting that says "AI" but never
  matches "maintain". `SCORE_VERSION` bumped 5 → 6 so cached scores are
  recomputed. `tests/test_short_acronyms.py` (8 tests).
- **T6 jobs empty state without a resume.** `JobsPage.jsx` now detects (via
  `/api/profile`, `/api/skills`, `/api/experiences`) whether a resume/profile
  exists and, when the list is empty and there is nothing to match against,
  shows a friendly explanation with an **Upload resume** button that jumps to
  the Profile page. `App.jsx` passes `onGoToProfile={setView("profile")}`.
- **T7 The Muse job board.** Already present (`fetch_muse` in
  `backend/aggregators.py`, in RSS_SOURCES, with `MUSE_PAGES = 2` paging limit);
  added polite rate limiting (0.3s pause between pages) and strengthened the
  fixture test (`tests/test_connectors.py` MuseTests) to assert the parsed job
  matches the app's job-model shape against `tests/fixtures/muse.json` (no
  network in tests).
- **T8 work-type badge + filter.** Extended `classify_employment_type` to
  distinguish freelance / fractional / project-based (checked before the broad
  contract bucket): full-time / part-time / contract / freelance / fractional /
  project-based / internship / unknown. Added an employment-type badge to each
  Jobs row (`work-pill work-emp`; JobDetail already shows it as the "Type"
  fact). `derive_queries` now also searches "fractional <title>",
  "project-based <title>" and "contract <title>" derived from the user's own
  titles. `tests/test_work_type.py` (11 tests).
- **T9 eligibility badge + filter.** New `backend/eligibility.py`
  (`classify_eligibility`) classifies location eligibility for a Pakistan-based
  user into Worldwide / Pakistan OK / Restricted / Unclear from the free text
  (citizenship/clearance gates, non-Asian time-zone locks, "X only" /
  "must be based in X", worldwide phrases, then Pakistan/South Asia/APAC/EMEA).
  Stored as a new `Job.eligibility` column (models.py + db.py column addition),
  computed in `score_job` and saved at ingest/backfill/rescore; exposed in
  `JobOut`. JobsPage: eligibility badge (`.elig-pill` styles) + an
  "Eligibility" filter. `tests/test_eligibility.py` (18 tests).
- **T10 filters really filter.** Extracted the Jobs-page filter into a pure,
  Node-testable module `src/jobFilters.mjs` (`passesFilters` / `countMatches`)
  with strict AND semantics; `JobsPage.jsx` now calls it and shows
  "Showing X of Y jobs". The min-pay filter no longer silently hides jobs
  without pay (it keeps them unless `hideNoPay` is set — wired up in T11).
  New `scripts/test-job-filters.mjs` (9 checks, `node`, no new dependency).
- **T11 min pay (USD) + US hours warning.** `eligibility.requires_us_hours`
  detects US-hours/overlap signals (EST/PST/"US business hours"/"Eastern time")
  and `score_job` adds a "Requires US working hours / time-zone overlap" red
  flag (surfaces in the row flag badge + JobDetail "Watch out"). The min-pay
  filter is annual USD (`salary.py`'s fixed FX + period normalisation, already
  applied at ingest); jobs without pay are kept by default and a new
  "Hide jobs without pay" checkbox (`hideNoPay`) hides them.
  `tests/test_salary.py` (7 tests) + 5 new `requires_us_hours` tests.
- **T12 desktop alert for new strong matches.** New `backend/notifications.py`:
  `STRONG_MATCH_THRESHOLD = 70`, a pure `select_new_strong_matches` (new this
  scan AND score ≥ 70 AND never `notified`) and `record_alert` which marks those
  jobs `notified` and writes one `ScanAlert` row per scan. New `Job.notified`
  and `SearchConfig.notify_strong_matches` columns + `ScanAlert` table
  (models.py + db.py column additions; `create_all` makes the table).
  `scan_manager._run` calls `record_alert` after ingest. New
  `routers/notifications.py` (`GET /api/notifications/pending`,
  `POST /api/notifications/{id}/delivered`) registered in `main.py`.
  `electron/main.js` polls pending alerts every 30 s, shows a native
  `Notification` (one summary per scan; click restores the window and switches
  to Jobs via `open-jobs`), then marks it delivered. `preload.js` exposes
  `onOpenJobs`; `App.jsx` subscribes. `SettingsPage.jsx` gained a "Desktop
  alerts" toggle. `tests/test_notifications.py` (10 tests).

## Open findings (ranked)

1. **Sources are office/tech-skewed; keyless ATS boards don't reach non-office
   employers.** Verified: greenhouse/`mayoclinic`, `caterpillar`, `starbucks`,
   `target`, `walmart`, `ford`, etc. are all 404 — hospitals and manufacturers
   use Workday/Taleo, which have no keyless API. The one general source that
   works, LinkedIn, does return welder and nurse jobs when asked (20 each,
   verified live). Adding The Muse (414K jobs, keyless, `themuse.com/api/public/jobs?page=1`)
   would widen the general pool; Jobicy is ~90% sales/dev — not worth it.
2. **Cold start scans nothing now** (queries derive from the profile, which is
   empty until a résumé is uploaded). Correct, but the Jobs screen needs an
   honest empty state: "upload your résumé to search for your roles."
3. **Single-word skills that are also common verbs false-positive** (a welder's
   "Grinding" matched a Discord engineering-manager post). Residual ~8/100.
4. **Title tokenizer drops 2-char abbreviations** ("RN", "IT", "AI", "ML"), so
   "RN Case Manager" shares no title word with "Registered Nurse".

## Decisions made

- **SCORE_VERSION 4**: arrangement and eligibility lift a job in proportion to
  how well it already matches; role fit awards no free points. Irrelevant
  remote/open jobs dropped from ~30 to ~0-8; the accountant's real jobs stayed
  on top.
- **Resume parsing is deterministic now** (`backend/resume.py`): the no-AI
  heuristic extracts title, skills (incl. "Category: items" competencies),
  work history ("Role | Company" blocks with bullets) and education. The local
  model still enriches and wins when available. This fixed an observed crash
  where the 8B model dropped the experience-extraction call and left the
  profile with zero skills/experience.
- **Scan queries derive from the résumé** (`backend/matching.derive_queries`):
  the scanner used a hardcoded list of 20 product-manager titles, so the DB
  only ever filled with PM/office jobs and a welder/nurse saw nothing. Queries
  now come from the user's titles + distinctive skills, capped at 15. Verified
  live: `run_scan(queries=["welder"])` over LinkedIn returns 20 welding jobs.
- **Backend self-heals after sleep / window reopen** (`electron/main.js`, `src/App.jsx`): on macOS the backend now keeps running while the app lives in the Dock (window-all-closed used to stop it, and reopening the window never restarted it, which left "Failed to fetch" until a full quit). A watchdog (`ensureBackend`) restarts it on Dock reopen, wake from sleep, screen unlock, unexpected exit and every 30s. It only restarts when nothing is listening on :8000, never a busy backend, and allows at most 5 restarts per 2 minutes. The window rechecks /health continuously and remounts the open page when the backend returns. Diagnosed and written by Claude; applied by pi.

## Ideas rejected

- **Hybrid retrieval (FTS5 BM25 + embeddings RRF)** — no embeddings exist in the
  code; the dominant matching failure was the constraint floor, not the text
  axis. Revisit only if embeddings land.
- **Suppressing "Grinding" / other ambiguous skill words** — would hurt real
  machinist/welder matches (constraint 1).
- **ATS company-direct breadth (Greenhouse/Lever/Ashby/Workable) to reach
  non-office employers** — verified those boards don't host hospitals or
  manufacturers; the employers use Workday/Taleo. Not a path to welder/nurse
  jobs.
- **Adding Jobicy** — remote-only and ~90% sales/dev; dilutes rather than helps.

## Job sources

Endpoints verified live this run (2026-10-22, all keyless, no account):

- LinkedIn — `fetch_linkedin(query, location)` returns 20 real results per call;
  returns welder and nurse jobs. Fragile (rate-limits ~page 10); treat a miss
  as an outage, never as "jobs closed".
- Lever — `https://api.lever.co/v0/postings/{slug}?mode=json` → 200 (`leverdemo`).
- Greenhouse — `https://boards-api.greenhouse.io/v1/boards/{slug}/jobs` → 200
  (`greenhouse`); non-tech slugs 404.
- Himalayas — `https://himalayas.app/jobs/api` → 200.
- Arbeitnow — `arbeitnow.com/api/job-board-api`; office/tech only (0 "welder").
- The Muse — `https://www.themuse.com/api/public/jobs?page=1` → 200, 414K total,
  page_count 20701; office-heavy but cross-industry by volume.

DB sources today: linkedin (4095), weworkremotely (647), himalayas (482),
arbeitnow (222), remotive (56), mustakbil (41), remoteok (9).

## Design constraints

- Relevance comes only from the uploaded résumé (constraint 1). Nothing in
  `backend/matching.py` may name an industry, company or job title — and the
  scan queries must come from the profile too, never a fixed list.
- `backend/cv_boundary.py` never invents résumé claims (constraint 2).
- Free, local, no account, no key (constraint 3). New deps must not break this.
- `docs/MATCHING.md` is the matching contract — update it in the same commit as
  any change to `matching.py`/`taxonomy.py`.
- Scoring is pure stdlib (no sklearn/numpy) — keep it that way.
- Tests: `backend/.venv/bin/python -m unittest tests.test_matching tests.test_resume tests.test_queries`
  (stdlib unittest; no pytest). Build: `npx vite build`.
- Backend runs under `backend/.venv` (Python 3.12); system python3 is 3.9.
- Desktop launcher: `Career Copilot.app` (gitignored) runs
  `node scripts/start.js` headless; a Finder alias on the Desktop starts it.
