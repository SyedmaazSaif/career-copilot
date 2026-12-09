"""career-copilot FastAPI backend.

Spawned by Electron as a sidecar on launch and killed on quit. Runs fully
local. No paid API is ever called from here.
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .db import DB_PATH, init_db, rescore_stale_jobs
from .routers import ai, cover_letter, cv, experiences, importer, jobs, own_cv, portals, profile, settings

# Autopilot (opt-in). Imported here so its models register on Base before
# create_all; the router and runner are wired below, each wrapped in try/except
# so an Autopilot problem can never stop the backend from starting.
try:
    from .autopilot import router as autopilot_router, runner as autopilot_runner
    _AUTOPILOT_OK = True
except Exception as exc:  # noqa: BLE001
    print(f"[autopilot] failed to import: {exc}")
    _AUTOPILOT_OK = False
from .routers.flat import (
    certification_router,
    education_router,
    language_router,
    skill_router,
)
from .scheduler import start_scheduler

# Load .env from the career-copilot root (one level up from backend/).
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

app = FastAPI(title="career-copilot", version="0.0.1")

# The frontend runs on the Vite dev server (5173) in dev and from a file URL
# in the packaged app. Allow both to reach the local backend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    # Rescoring after a scoring upgrade runs in the background so the app is
    # usable straight away; jobs show their new scores as it finishes.
    import threading

    threading.Thread(target=_safe_rescore, name="rescore", daemon=True).start()
    start_scheduler()
    # Autopilot's background runner. Off by default; the thread checks the
    # enabled flag each loop and does nothing while it is off.
    if _AUTOPILOT_OK:
        try:
            autopilot_runner.start()
        except Exception as exc:  # noqa: BLE001
            print(f"[autopilot] failed to start runner: {exc}")


def _safe_rescore() -> None:
    try:
        rescore_stale_jobs()
    except Exception as exc:  # never take the app down over a rescore
        print(f"[startup] background rescore failed: {exc}")


# Profile CMS routers
app.include_router(profile.router)
app.include_router(experiences.router)
app.include_router(education_router)
app.include_router(certification_router)
app.include_router(skill_router)
app.include_router(language_router)
app.include_router(importer.router)

# Jobs + CRM
app.include_router(jobs.router)
app.include_router(settings.router)
app.include_router(ai.router)
app.include_router(cv.router)
app.include_router(own_cv.router)
app.include_router(cover_letter.router)
app.include_router(portals.router)

if _AUTOPILOT_OK:
    app.include_router(autopilot_router.router)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "career-copilot",
        "version": app.version,
        "db": DB_PATH.exists(),
        "ollama_enabled": os.getenv("OLLAMA_ENABLED", "false").lower() == "true",
    }
