# GCC job portals directory

## Goal
Give the app a built-in, one-click directory of Gulf job portals so the user
can reach them from the app and browse them by hand.

## Why a directory, not a scanner
Most of the 28 portals block automated access (Cloudflare, robots.txt rules, or
a login wall — e.g. Bayt, GulfTalent, Jadarat, Taqat, Kawader, 4Sale, Indeed).
The app's hard rule is to never sneak past bot protection, so these are NOT
added to the job scanner. They are listed as links; the user searches and
applies themselves, exactly as the app already works for a pasted job link.

## What changed
- `backend/portals.py` — static `PORTALS` list (name, url, country, focus),
  all 28 portals.
- `backend/routers/portals.py` — `GET /api/portals` returns the list.
- `src/components/Portals.jsx` — a "GCC job portals" panel in Settings with an
  Open button per portal (opens in the default browser).
- `src/styles.css` — `.portal-grid` / `.portal-card` styling matching the clay
  theme.

## Privacy
- Removed the user's real name from a code comment (`backend/cv_generator.py`)
  and a testing note (`HONESTY.md`); replaced with a generic example. No API
  key, resume, email or phone number is committed; `.env`,
  `master_profile.yaml` and the local database stay git-ignored.

## Test plan
- `tests/test_portals.py` — 28 portals, fields complete, https + unique URLs,
  unique names, `portal_list()` returns a defensive copy.
- Full suite + `npm run build` + `backend.main` import.
- The panel itself needs a real app launch to click through (listed as Partial
  in HONESTY.md).
