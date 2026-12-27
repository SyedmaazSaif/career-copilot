"""career-copilot FastAPI backend.

Spawned by Electron as a sidecar on launch and killed on quit. Runs fully
local. No paid API is ever called from here.
"""
import hmac
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .db import DB_PATH, init_db, rescore_stale_jobs
from .routers import ai, cover_letter, cv, experiences, importer, jobs, notifications, own_cv, portals, profile, settings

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

# ---------------------------------------------------------------------------
# Local-only API guard. The backend serves the user's profile and CVs, so it
# must not be readable by any website the user happens to have open in a
# browser. Three layers:
#   1. CORS is limited to the app's own origins (the Vite dev server and the
#      packaged app's file:// renderer, whose Origin is "null"). No wildcard.
#   2. Every request needs a per-launch secret token in X-Copilot-Token. The
#      Electron shell generates a fresh one each launch and hands it to the
#      backend (COPILOT_TOKEN) and the renderer. /health stays open so the
#      shell's watchdog can tell the backend is alive.
#   3. The Host header must be a loopback host, which blocks DNS-rebinding
#      (an attacker's domain resolving to 127.0.0.1 would send its own Host).
# ---------------------------------------------------------------------------

# Where the renderer can legitimately come from. The packaged app loads from
# file:// (Origin: null); development loads from Vite on either loopback name.
_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "null",
]

# Loopback hostnames the backend answers on (uvicorn is bound to 127.0.0.1).
_ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}

# Per-launch secret, injected by Electron when it spawns this process. Empty in
# a bare `uvicorn` run, which then serves only /health until a token is set.
COPILOT_TOKEN = os.getenv("COPILOT_TOKEN", "").strip()

app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Copilot-Token"],
)


@app.middleware("http")
async def local_only_guard(request, call_next):
    # Host header: only loopback. A malicious page doing DNS rebinding arrives
    # with its own hostname here, even though the socket is 127.0.0.1.
    host = (request.headers.get("host") or "").split(":")[0].strip("[]").lower()
    if host not in _ALLOWED_HOSTS:
        return JSONResponse(status_code=403, content={"detail": "forbidden host"})

    # Preflight OPTIONS is answered by the CORS layer and never carries the
    # token, so let it through (still behind the Host check above).
    if request.method == "OPTIONS":
        return await call_next(request)

    # The minimal health check is the one endpoint the shell's watchdog may
    # hit without a token.
    if request.url.path == "/health":
        return await call_next(request)

    token = request.headers.get("x-copilot-token", "")
    if not COPILOT_TOKEN or not hmac.compare_digest(token, COPILOT_TOKEN):
        return JSONResponse(status_code=401, content={"detail": "missing or invalid token"})

    return await call_next(request)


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
app.include_router(notifications.router)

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
