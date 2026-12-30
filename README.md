# Career Copilot — Free AI Job Search Assistant & Application Tracker

> ### Which file do I run?
>
> | | |
> |---|---|
> | **Use the app** | **`Career Copilot.app`** — or find "Career Copilot" in Launchpad. Nothing else opens. |
> | **First time on this Mac, or something is broken** | **`Setup on Mac.command`** — installs what's missing, then starts the app. Shows a Terminal while it works; that's the progress, and only that once. |
> | **Push your changes to GitHub automatically** | **`Enable auto-push.command`** — run once, then it happens invisibly every 30 minutes. |
>
> On Windows, everything you need is in the **`windows/`** folder.
> `installer/` holds the download packages and is not something you run.

**Career Copilot is a free job search app for job seekers.** It runs
your whole job hunt from one desktop window: it scans job boards daily, scores
every role against your resume, generates tailored ATS-friendly CVs, and keeps
a simple applied / not-applied list — with a built-in browser so you apply
without ever leaving the app.

Think of it as a private, local alternative to a job application tracker,
resume/CV builder, and applicant tracking system rolled into one. It runs on
your own computer. There is **no subscription and no account to create.**
Unless you choose to turn on the optional DeepSeek AI, your data never leaves
your machine (see **[Your privacy](#your-privacy)**).

**Keywords:** job search, job hunt, job application tracker, resume builder, CV
generator, ATS resume, AI job search assistant, remote jobs, applicant tracking
system, job board aggregator.

## How to install or update

Close Career Copilot first. Your data is kept.

**Mac:** open Terminal (Command + Space, type Terminal, Enter), paste this, press Enter:

```bash
curl -fsSL https://github.com/SyedmaazSaif/career-copilot/releases/latest/download/install-macos.sh | bash
```

**Windows:** open PowerShell (Start, type PowerShell, Enter), right-click to paste this, press Enter:

```powershell
irm https://github.com/SyedmaazSaif/career-copilot/releases/latest/download/install-windows.ps1 | iex
```

> **How does it decide what's relevant?** Everything is matched against the
> résumé you upload — there are no built-in assumptions about your industry.
> **[docs/MATCHING.md](docs/MATCHING.md)** explains the scoring, the research
> behind it, and how stale postings are retired.

> **Just want to install it?** Jump to **[Install](#install)** below, or see
> **[INSTALL.md](INSTALL.md)** for the same thing with every step spelled out
> and a troubleshooting section. Prefer to let an AI do the whole setup? See
> **[SETUP_WITH_AI.md](SETUP_WITH_AI.md)**.

---

## What it does

**Jobs**
- Scans 15 free job boards (Remotive, We Work Remotely, Himalayas, RemoteOK,
  Arbeitnow, LinkedIn, Hiring.cafe, Wellfound, Remote.co, Mustakbil, plus EU
  portals Landing.jobs, ICTCareer, newjob.tech, ITJobs.pt, Duunitori) on demand
  and daily. Skipped portals are listed in docs/eu-portals-probe.md.
- Add your own sources too: any RSS feed, a Greenhouse or Lever company board, or
  a single job by pasting its URL.
- **Real location search.** Boards that filter by location natively (LinkedIn,
  and Mustakbil for Pakistan) are searched once per location you configure, on
  top of the default global pass — so on-site roles in Islamabad, Karachi,
  Lahore or anywhere else actually show up. The remote-only boards are searched
  globally, which also makes scans considerably faster.
- Scores every job 0–100 against your profile — skills, seniority, work
  arrangement, visa-friendliness, and domain overlap — shown as a small "match
  meter" gauge. Each score explains itself. A role where you already live is not
  penalised for "requires being based in…".
- Classifies each job as remote / hybrid / on-site, with a **work-type badge and
  filter** (full-time, part-time, contract, freelance, fractional,
  project-based, internship) and an **eligibility badge and filter**
  (Worldwide / Pakistan OK / Restricted / Unclear) for a Pakistan-based job
  seeker.
- **Minimum-pay filter (USD)** — other currencies are converted with a fixed,
  documented table (no paid API); hourly / monthly / yearly are normalised to
  annual. Jobs with no pay listed stay visible unless you tick "hide jobs
  without pay", and a warning badge flags roles that demand US working hours
  or overlap.
- **Filters really filter** — every active filter hides non-matching jobs
  (combined with AND) and the list shows "Showing X of Y jobs".
- **See what's new.** Every job first found by the latest scan is badged "NEW" on
  the board and in the table. The post-scan banner's "N new" is a link straight
  to them, and the table can filter to new-only or sort by newest first.
- **Remove jobs you don't qualify for**, from the table, a card, or the job
  window. Removed jobs are blocklisted, so the next scan cannot resurrect them —
  and Settings lists them with an Undo if you change your mind.
- De-duplicates the same role posted to several boards, and flags red flags.
- A simple Applied / not-applied list. The app can only ever know whether you
  applied, so there is no pretend pipeline or analytics.
- **Desktop alerts** — after a scan, one native notification lists the new
  strong matches; clicking it opens the app on those jobs, and it never
  re-alerts the same job (turn it off in Settings).

**Tailored CV**
- Generate an ATS-friendly Word CV for any job, built from your profile facts
  only, ordered and reworded for that role. A verification pass flags anything
  not traceable to your profile. With the optional local AI on, the wording is
  smarter; without it, your original wording is kept.

**Apply from inside the app**
- Click "Open listing to apply" and the job opens in a browser window built into
  the app, with back / forward / reload and an "open in your normal browser"
  button. You apply yourself; the app never submits anything for you.
- Every job shows its **application links** as plain, selectable text you can
  copy, or open in your real browser (handy when a board paywalls the listing but
  you are signed in elsewhere). "Find company site" looks up the employer's own
  careers page — following the listing's redirects to its ATS (Greenhouse, Lever,
  Workable, Ashby, BambooHR, SmartRecruiters), or searching for it — and you can
  paste or correct the link yourself whenever the guess is off.

**Your profile, your rules**
- A built-in editor for your experience, skills, education, certifications, and
  job-search preferences — or **upload your resume (PDF/DOCX)** and it fills the
  profile for you. This profile is the single source of truth. The app only ever
  uses facts you entered — it never invents anything.

**Settings**
- Edit which job titles/keywords to search, which locations to search in, which
  boards are on, your preferred work arrangements, and add your own job sources.
- Review the jobs you removed, and undo any of them.

## Optional free local AI (Ollama)

Resume parsing and CV wording are smarter with a local AI model, and it stays
free and private. **The installer offers it during setup** — it reads your
computer's memory and graphics, tells you which model it can actually run and
what a larger one would do, and installs it only if you say yes. You can also
turn it on at any time afterwards: open **Settings** in the app and click
**"Set up local AI"**, which runs the identical steps. Automatic install covers
Windows and macOS.

Prefer to do it yourself? Install Ollama (<https://ollama.com>), run
`ollama pull llama3.2:1b`, and set `OLLAMA_ENABLED=true` in `.env`.

The default model is deliberately small so it runs on a laptop with 8 GB of RAM
and no dedicated GPU. A bigger model (`llama3.1`, say) reads a resume more
accurately, but only pick one that fits in the RAM you have free — once Ollama
has to page the model to disk it slows by a factor of ~100 and every request
times out. Set `OLLAMA_MODEL` in `.env` to change it.

The app works fully without this — it just falls back to a simpler built-in
method. No paid API is ever called either way.

---

## Autopilot (Beta)

An optional tab that turns the jobs your normal scan already finds into a short,
ready-to-apply daily list: it filters for roles you can actually take (your home
country and accepted regions), optionally runs an AI fit review, ranks the
strongest matches, and prepares a tailored CV + cover letter + answers for each.

- **Off by default.** Turn it on in Settings; until you do, nothing changes.
- You always click Submit yourself — Autopilot never submits an application,
  never logs into job sites, and never automates LinkedIn.
- Everything it does is local: it reuses the same scan, scoring, CV and AI
  pieces the rest of the app already uses, and stores its own data in new tables
  only.

---

## How it works (under the hood)

```
Electron desktop window
   ├─ React front end (the UI you see)
   └─ Python FastAPI backend (started automatically, stopped on quit)
         └─ SQLite database (one file on your disk: your profile + jobs)
```

- **Front end:** Electron + React (Vite).
- **Back end:** a local Python FastAPI server that Electron launches on start and
  shuts down on quit. It does the scanning, scoring, and storage.
- **Data:** a single SQLite file at `backend/data/career_copilot.db`. It never
  leaves your computer and is never committed to git.
- **Scanning:** reuses a set of board scrapers (`backend/fetch_jobs_vendored.py`)
  that need no API keys.

There is an optional, off-by-default hook for a local AI model (Ollama) for
nicer wording later. Nothing requires it, and no paid AI service is ever called.

---

## Requirements

- Windows 10/11, or macOS on Intel or Apple Silicon.
- About 2 GB of free disk space, plus 1–5 GB more if you choose the local AI.
- Node.js 18+ and Python 3.10+ — **the installer installs these for you if they
  are missing.** You do not need to install anything yourself first.

---

## Install

One installer per system. It downloads the app, installs everything it needs —
**including Node.js and Python if your computer does not have them** — offers
the optional local AI, and starts the app. You are never sent to another website
to install something by hand, and on macOS it never asks for your password.

### Windows

1. Download **[Install-Career-Copilot-Windows.zip](https://github.com/SyedmaazSaif/career-copilot/releases/latest/download/Install-Career-Copilot-Windows.zip)**.
2. Open the zip and double-click **Install Career Copilot** inside it.
3. If Windows says *"Windows protected your PC"*, click **More info** →
   **Run anyway**. That warning is about the file being downloaded, not
   about this file.

It installs to `C:\Users\<you>\career-copilot` and puts a **career-copilot**
shortcut on your Desktop. Launch it from there next time.

### macOS

1. Download **[Install-Career-Copilot-Mac.zip](https://github.com/SyedmaazSaif/career-copilot/releases/latest/download/Install-Career-Copilot-Mac.zip)**.
2. Open the zip. **Right-click** the **Install Career Copilot** file inside
   and choose **Open**, then **Open** again.
3. A Terminal window opens and shows each step.

**Right-click → Open, not double-click** — a plain double-click is refused
the first time with *"cannot be opened"* or *"will damage your computer"*.
macOS flags everything a browser downloads, and clearing that warning for
good requires a paid Apple Developer account to sign and notarise the app.
You only do the right-click once.

It installs to `~/career-copilot`. Launch it next time from Launchpad, or by
double-clicking `Career Copilot.app` in that folder — no warning, the installer
clears it, and no Terminal window. Prefer the Terminal? One line, no warning at all:
`curl -fsSL https://github.com/SyedmaazSaif/career-copilot/releases/latest/download/install-macos.sh | bash`

### Running from source instead

```bash
npm install                                                   # front end
python -m venv backend/.venv                                  # back end
backend/.venv/Scripts/python -m pip install -r backend/requirements.txt   # Windows
backend/.venv/bin/python -m pip install -r backend/requirements.txt       # macOS
npm start                                                     # start everything
```

`npm start` runs the app the way the double-click launchers do: Vite, Electron
and the Python backend all in the background, with their output in
`~/.career-copilot/logs/app.log` instead of a console. Use `npm run dev` when
you want that output live in the terminal instead.

Or double-click **`Setup on Windows.bat`** / **`Setup on Mac.command`** in a copy of the
repo, which does all of the above plus the local-AI offer.

### First run
1. Open the **Profile** tab and click **Upload resume**, or fill in your details
   by hand — or copy `master_profile.example.yaml` to `master_profile.yaml`,
   edit it, and click **Import from YAML**.
2. Open **Settings** and adjust the search terms and boards if you like.
3. Open **Jobs** and click **Scan now**. The first scan takes a few minutes.
4. Click **Mark applied** on roles you have applied to, and open each one to apply.

---

## Your privacy

- Your profile and scanned jobs live only in `backend/data/` on your computer.
- **Where your text goes.** The optional AI has two modes. **Ollama (local)**
  keeps everything on your Mac — your profile, CV and job text never leave the
  machine. **DeepSeek (paid, your own key)** sends your profile, CV and the job
  text to DeepSeek's servers so it can read and reword them; that data then
  leaves your computer. Pick the local model if you want nothing to leave the
  machine.
- The backend is locked to this app: only the app's own windows can reach it
  (a per-launch secret token plus a loopback-only Host check), so a random
  website open in your browser cannot read your profile or CVs.
- Secrets live in `.env` (git-ignored).
- Your real `master_profile.yaml` is git-ignored. Only the fake
  `master_profile.example.yaml` template is shared.
- If you fork or publish this, do not commit those files. The included
  `.gitignore` already excludes them.

---

## License

Personal-use license — see [LICENSE](LICENSE). You can download it, run it, and
make your own version for your own job search. Please don't sell it.

---

## Roadmap

Built: profile editor with resume upload, job scanning + scoring + CRM,
configurable search and custom sources, work-arrangement filters, an in-app apply
browser, and a tailored ATS CV generator. Planned: cover letters and screener
answers, built the same profile-facts-only way.
