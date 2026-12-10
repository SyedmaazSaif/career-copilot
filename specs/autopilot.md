# Autopilot (Beta) — opt-in job-hunt automation tab

Status: SPEC ONLY — not built yet. Written 2026-12-09 (Claude, from a chat with
Maaz) after reading the current code. Build it on a separate branch.

## Goal

An optional **Autopilot** tab that takes the jobs the normal scan already finds
and turns them into a short, ready-to-apply daily list:

scan (existing) → remote-eligibility filter → AI fit review → daily shortlist →
application pack (tailored CV + cover letter + answers) → open the apply window
→ the user submits → mark applied.

It is for anyone who installs career-copilot, not only Maaz: every rule that
depends on the person (home country, regions, minimum pay, score threshold) is
a setting, never hard-coded.

## The golden rule: the current app must not change

Autopilot is **off by default**. With it off, a user sees the app exactly as
today: same sidebar, same Jobs page, same scan, same scores, same CVs, no extra
AI calls, no extra network calls.

1. **Additive only.** All new code lives in two new folders:
   - `backend/autopilot/` (Python package)
   - `src/autopilot/` (React components, its own `api.js`, its own CSS)
2. **Read-only on existing data.** Autopilot reads the `jobs`, `profile`,
   `search_config` and `scrape_runs` tables. It never edits or deletes rows in
   them and never adds columns to them. Its own data goes in NEW tables only
   (created by the existing `Base.metadata.create_all` — no change to `db.py`).
   The single allowed write into existing data is marking a job "Applied", and
   that goes through the existing endpoint `PATCH /api/jobs/{id}` with
   `{"stage": "Applied"}` — the same path the Jobs page uses.
3. **Reuse, don't copy.** Call existing functions instead of re-implementing:
   - tailored CV: `backend/cv_generator.generate_cv(db, job, answers)` and save
     a `CVPack` row exactly the way `backend/routers/cv.py::create_cv` does
     (better: call the same code path, do not fork it)
   - cover letter: `backend/cover_letter.generate_cover_letter(db, job)`
   - standard answers: `backend/cover_letter.screener_answers(db)`
   - AI: `backend/llm.py` (`generate_json`, `status`, `preflight`) so the user's
     chosen provider (Ollama or their own API key) is used — no new AI provider
   - apply window: `window.copilot.openApply(url, cvPath)` (existing Electron
     bridge, already has Autofill + Attach CV)
   - job link: prefer `job.direct_url`, fall back to `job.url`
4. **Allowed edits to existing files — this list is complete.** Anything not on
   it needs Maaz's OK first.
   - `backend/main.py`: import + `app.include_router(autopilot router)` and
     start the Autopilot runner thread (a few lines, wrapped in try/except so
     an Autopilot failure can never stop the backend from starting).
   - `src/App.jsx`: one NAV entry `{ id: "autopilot", label: "Autopilot" }`
     shown ONLY when Autopilot is enabled, and one render line for the page.
   - `src/components/SettingsPage.jsx`: render one new component
     `<AutopilotToggle />` (lives in `src/autopilot/`) — a single
     "Autopilot (Beta)" on/off switch with one line of explanation.
   - Docs/history: `specs/autopilot.md`, `PROGRESS.md`, `HONESTY.md`,
     `.forge/progress.md`, and a short "Autopilot (Beta)" section in
     `README.md`.
   - New test files under `tests/` (never edit existing tests).
   NOT allowed: `electron/*`, `backend/matching.py`, `backend/scoring.py`,
   `backend/scan_manager.py`, `backend/scheduler.py`, `backend/models.py`,
   `backend/db.py`, existing routers, `src/api.js`, `src/styles.css`, and any
   existing component other than the two lines above.
5. **The user always clicks Submit.** Autopilot never submits an application,
   never clicks a site's submit/apply button, never logs into job sites, and
   never automates LinkedIn (LinkedIn's terms forbid automation and it can get
   the account restricted).
6. **Kill switch.** Turning Autopilot off hides the tab and stops the runner
   (it checks the setting each loop and does nothing). Data in its tables is
   kept, so switching it back on resumes where it left off.

## New tables (backend/autopilot/models.py, registered on the existing Base)

- `autopilot_settings` (singleton id=1)
  - `enabled` bool, default **False**
  - `home_country` str — prefilled ONCE from the last part of
    `Profile.location` when the user first enables (user can change it)
  - `accepted_regions` JSON list — region words that include the user, e.g.
    for Pakistan: `["worldwide","anywhere","global","emea","apac","asia",
    "south asia","middle east","mea","pakistan"]`. Seed a sensible default
    from a small country→regions map in `backend/autopilot/regions.py`
    (cover at least: Pakistan, India, Bangladesh, UAE, Saudi Arabia, Egypt,
    Nigeria, Kenya, Philippines, Indonesia, Brazil, plus a generic default);
    user can edit.
  - `min_score` int, default 70
  - `daily_limit` int, default 10
  - `min_monthly_usd` int, nullable (null = no pay filter)
  - `ai_review` bool, default True
  - `last_processed_run_id` int, nullable
- `autopilot_reviews` (one row per job Autopilot has looked at)
  - `job_id` (FK jobs.id, unique), `eligibility` str
    (`open` | `blocked` | `unclear`), `eligibility_reason` str,
    `ai_score` int nullable, `ai_reasons` JSON, `ai_gaps` JSON,
    `final_score` int, `status` str
    (`new` | `shortlisted` | `pack_ready` | `applied` | `skipped`),
    `cv_pack_id` int nullable, `cover_letter_path` str nullable,
    `why_answer` text nullable, `description_hash` str, `reviewed_at`,
    `updated_at`
- `autopilot_answers` (the answer bank)
  - `id`, `question` str, `answer` text, `sort_order` int
  - On first enable, seed EMPTY-answer questions the user fills in:
    "Expected salary (monthly, USD)", "Notice period / start date",
    "Time zone and working-hours overlap", "Are you open to contractor /
    employer-of-record (Deel, Remote) hiring?", "Why do you want to work
    remotely?", "Do you need visa sponsorship?" — never pre-fill answers with
    anyone's personal data.

## Pipeline (backend/autopilot/)

1. **eligibility.py** — deterministic, no AI. Only for `work_type == "remote"`
   jobs (field already exists). Look at `location`, `country` and
   `description`:
   - `blocked`: phrases like "US only", "must be authorized to work in the
     US/UK/EU/Canada", "must reside in <X>", "<X> residents only",
     "security clearance", or a location locked to a country that is not
     `home_country` and has no accepted region word.
   - `open`: any `accepted_regions` word appears in location/description, or
     "work from anywhere", "fully distributed", "any time zone".
   - `unclear`: neither — kept, but shown with an "unclear location" tag.
   - Pay: if `salary_min`/`salary_max` are parsed and the top of the range
     converted to monthly is below `min_monthly_usd` → `blocked` with reason
     "below your minimum pay". Unknown pay is never blocked.
   It may IMPORT helpers from `backend/matching.py` read-only, but must not
   change that file.
2. **review.py** — AI fit review, only for `open`/`unclear` jobs whose
   existing `job.score >= min_score - 15`, max 30 jobs per run (so a run stays
   short on a laptop). Prompt the model with the job title/company/description
   and the user's profile (via the same profile-gathering the CV code uses).
   Ask for JSON: `{"fit": 0-100, "reasons": [max 3 short], "gaps": [max 3
   short], "seniority_ok": bool}`. Follow the no-invention rule in
   `backend/cv_boundary.py`. Cache by `description_hash`; never re-review an
   unchanged job. If AI is off or unreachable, `final_score = job.score` and the
   UI says "AI review off — using the normal match score".
   `final_score = ai_fit` when AI ran. (Changed 2026-12-09: blending in
   job.score kept everything under 70 because match scores top out ~41. AI now
   reviews the best 50 eligible jobs by match score, 10 per run, with no
   absolute score gate; Today fills with not-yet-reviewed jobs meanwhile.)
3. **shortlist** — jobs with eligibility not `blocked`, `final_score >=
   min_score`, job stage still "Sourced", not dismissed, not closed, review
   status not `skipped`/`applied`. Sorted by final_score; the top
   `daily_limit` form "Today".
4. **pack.py** — "Prepare" for one job, or "Prepare all" for Today: tailored
   CV (existing generator + CVPack row), cover letter (existing), and a short
   "Why this role/company?" draft (AI, profile facts only, 80–120 words).
   Sets status `pack_ready`. One job failing must not stop the others.
5. **runner.py** — a daemon thread started from `main.py`. Every 10 minutes:
   if `enabled` and there is a `ScrapeRun` with status "done" and id >
   `last_processed_run_id`, process jobs that have no review yet (or whose
   description changed), then update `last_processed_run_id`. Never starts a
   scan itself (the existing daily scheduler already does). Never crashes the
   app (catch and log everything). "Run now" in the UI does the same on demand.
6. **router.py** — prefix `/api/autopilot`:
   `GET/PUT /settings`, `POST /run`, `GET /status` (running? last run, counts),
   `GET /today`, `GET /eligible`, `POST /jobs/{id}/prepare`,
   `POST /prepare-today`, `POST /jobs/{id}/skip`, `POST /jobs/{id}/applied`
   (calls the same stage-change logic as `PATCH /api/jobs/{id}`, then sets
   review status `applied`), `GET/POST/PUT/DELETE /answers`,
   `GET /jobs/{id}/pack` (CV path, cover letter path, why-answer, plus
   standard answers from `screener_answers` + the answer bank).
   Every endpoint except `GET/PUT /settings` returns 409 "Autopilot is off"
   when disabled.

## The tab (src/autopilot/)

Style it with the app's existing CSS variables so light/dark mode both work;
all class names prefixed `ap-` in `src/autopilot/autopilot.css`.

- **Header**: one funnel line — "Remote jobs 410 → you can take 96 → strong
  fit 14" — plus last-run time, a "Run now" button, and an "AI review off"
  note when relevant.
- **Today** (default view): up to `daily_limit` cards, each with title,
  company, final score, 3 reasons, gaps, eligibility tag, pay if known, and
  buttons: Prepare → (when ready) **Open & apply** (calls
  `window.copilot.openApply(direct_url || url, cvPath)`), **I applied**,
  **Skip**. Under a ready card, an "Answers" panel lists every answer with a
  Copy button (why-answer, answer bank, standard answers). Outside Electron
  (`npm run web`), Open & apply opens the link in a new tab instead.
- **All eligible**: the same jobs as a simple list with the same actions.
- **Answer bank**: add / edit / delete / reorder questions and answers.
- **Autopilot settings**: home country, accepted regions (chips), min score,
  daily limit, min monthly USD, AI review on/off. Save button.
- Empty states in plain words, e.g. "Run a scan on the Jobs page first" or
  "Nothing new today — Autopilot checks again after the next scan."
- No kanban/pipeline view (Maaz decided against it).

## Tests (new files only)

- `tests/test_autopilot_eligibility.py`: US-only blocked; "Remote — EMEA"
  open for Pakistan; "Remote (Pakistan)" open; no location words → unclear;
  pay below minimum blocked; unknown pay not blocked; settings-driven (same
  job, different home_country, different result).
- `tests/test_autopilot_isolation.py`: with Autopilot disabled, endpoints
  return 409, the runner does nothing, and no rows in `jobs` change; with it
  enabled, a run changes no existing `jobs` columns except via "I applied".
- `tests/test_autopilot_review.py`: AI unavailable → falls back to job.score;
  cache hit when description unchanged (mock the LLM — no real AI calls).
- Run the WHOLE suite with `backend/.venv/bin/python -m pytest -q`. Every
  existing test must still pass unchanged. `npm run build` must succeed.

## Done means

- All tests pass, build passes.
- Launch the app with Autopilot OFF: sidebar shows only Jobs / Profile /
  Settings, Jobs page and a scan behave as before.
- Turn it ON in Settings: tab appears; Run now produces a funnel and a Today
  list from real scanned jobs; Prepare makes a CV + cover letter; Open & apply
  opens the existing apply window with Autofill working; I applied moves the
  job to Applied on the Jobs page too.
- HONESTY.md updated in its usual Tested / Partial / Not tested format.

## Ideas for later (not now)

- Let the apply window's Autofill also use the answer bank (needs a change in
  `electron/main.js`, gated on Autopilot enabled — ask Maaz first).
- A morning notification: "8 new strong-fit jobs ready".
- Draft a short LinkedIn note to the hiring manager for the top 3 (user sends).
