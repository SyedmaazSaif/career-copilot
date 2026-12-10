"""The Autopilot runner: a daemon thread that processes new scan results.

Every 10 minutes, if Autopilot is enabled and there is a completed scan newer
than `last_processed_run_id`, it (re)runs eligibility + fit review for jobs
that have no review yet or whose description changed. It never starts a scan
and never crashes the app — every failure is caught and logged.
"""
from __future__ import annotations

import threading
import time
import traceback
from datetime import datetime

from ..db import SessionLocal
from ..models import Job, ScrapeRun
from . import eligibility, review as review_mod
from .models import AutopilotReview, AutopilotSettings

_lock = threading.Lock()
_thread: threading.Thread | None = None

_status: dict = {
    "running": False,
    "last_run_at": None,
    "last_counts": None,
    "last_error": None,
}

_MAX_AI_PER_RUN = 10
# Only the best `_REVIEW_POOL` eligible jobs (by the normal match score) are
# ever sent for AI review, so reviewing stops once they are done instead of
# working through thousands of weak matches.
_REVIEW_POOL = 50


def get_settings(db) -> AutopilotSettings:
    """The singleton settings row, created (off) if it does not exist yet."""
    s = db.get(AutopilotSettings, 1)
    if s is None:
        s = AutopilotSettings(id=1)
        db.add(s)
        db.commit()
        db.refresh(s)
    _repair_home_country(db, s)
    return s


def _repair_home_country(db, s) -> None:
    """Fix a home country saved by the first version's location parser (e.g.
    "UTC+5)" from "Islamabad, Pakistan (PKT, UTC+5)"), and re-seed the regions
    if they are still the generic default."""
    from ..models import Profile
    from . import regions

    if not s.home_country or not regions.looks_wrong(s.home_country):
        return
    profile = db.get(Profile, 1)
    fixed = regions.country_from_location(profile.location if profile else "")
    if not fixed or regions.looks_wrong(fixed):
        return
    generic = regions.default_regions_for("")
    if sorted(s.accepted_regions or []) == sorted(generic):
        s.accepted_regions = regions.default_regions_for(fixed)
    s.home_country = fixed
    db.commit()


def _set(obj, field, value) -> bool:
    """Assign only when the value changes, so unchanged rows are never written
    (the previous version rewrote all ~10,000 review rows every pass)."""
    if getattr(obj, field) != value:
        setattr(obj, field, value)
        return True
    return False


def process_new_jobs(db, settings: AutopilotSettings, max_ai: int = _MAX_AI_PER_RUN) -> dict:
    """Eligibility for every remote job (cheap, re-checked every run so a
    settings change takes effect), then AI fit review for up to `max_ai` of the
    best not-yet-reviewed eligible jobs. Returns counts.

    Database locking: the eligibility pass is committed BEFORE any AI call, and
    each AI result is committed on its own. AI calls can take a minute; holding
    SQLite's write lock that long made the rest of the app fail with
    "database is locked" (seen in the UI as "Failed to fetch").
    """
    jobs = db.query(Job).filter(Job.work_type == "remote").all()
    existing = {r.job_id: r for r in db.query(AutopilotReview).all()}
    processed = 0
    changed = 0
    ai_used = 0
    eligible: list = []
    now = datetime.utcnow()

    from .shortlist import is_strong

    for job in jobs:
        review = existing.get(job.id)
        h = review_mod.description_hash(job)
        dirty = False
        if review is None:
            review = AutopilotReview(job_id=job.id, status="new")
            db.add(review)
            dirty = True
        if review.description_hash != h:
            # New or changed job: any earlier AI verdict no longer applies.
            review.ai_score = None
            review.ai_reasons = []
            review.ai_gaps = []
            review.description_hash = h
            dirty = True
        if review.status == "applied" and job.stage == "Sourced":
            # Moved back on the Jobs page: show it in Autopilot again.
            review.status = "pack_ready" if review.cv_pack_id else "new"
            dirty = True
        elig = eligibility.check(job, settings)
        dirty |= _set(review, "eligibility", elig["eligibility"])
        dirty |= _set(review, "eligibility_reason", elig["reason"])
        if review.ai_score is None:
            dirty |= _set(review, "final_score", job.score or 0)
        is_open = (
            elig["eligibility"] != "blocked"
            and job.stage == "Sourced"
            and job.closed_at is None
            and review.status not in ("applied", "skipped")
        )
        if is_open:
            eligible.append((job, review))
        if review.status not in ("pack_ready", "applied", "skipped"):
            dirty |= _set(review, "status",
                          "shortlisted" if is_open and is_strong(review, settings) else "new")
        if dirty:
            review.reviewed_at = now
            changed += 1
        processed += 1
    db.commit()  # release the write lock before any slow AI call

    # AI review: the best eligible jobs by match score that have no verdict yet.
    pending = 0
    if getattr(settings, "ai_review", True) and max_ai > 0:
        pool = [
            jr for jr in sorted(eligible, key=lambda jr: -(jr[0].score or 0))[:_REVIEW_POOL]
            if jr[1].ai_score is None
        ]
        pending = len(pool)
        for job, review in pool[:max_ai]:
            data = review_mod.review_job(db, job, settings)  # slow; no write lock held
            db.rollback()  # end the read transaction the AI prompt-building opened
            if not data["used_ai"]:
                break  # AI off or unreachable: stop trying this run
            review.ai_score = data["ai_score"]
            review.ai_reasons = data["ai_reasons"]
            review.ai_gaps = data["ai_gaps"]
            review.final_score = data["final_score"]
            if review.status not in ("pack_ready", "applied", "skipped"):
                review.status = "shortlisted" if is_strong(review, settings) else "new"
            review.reviewed_at = datetime.utcnow()
            db.commit()  # short write, then the lock is free again
            ai_used += 1
            pending -= 1
    return {"processed": processed, "changed": changed, "ai_used": ai_used,
            "ai_pending": max(pending, 0)}


_run_guard = threading.Lock()  # one pass at a time (Run now vs background)


def run_once(db=None, force: bool = True) -> dict:
    """One processing pass. Never raises. Returns a small status dict.

    `force=False` (the background loop) skips the pass when there is no new
    scan and no AI review still waiting. Run now always runs.
    """
    global _status
    if not _run_guard.acquire(blocking=False):
        return {"status": "busy", "message": "Autopilot is already running"}
    with _lock:
        _status["running"] = True
    own = db is None
    if own:
        db = SessionLocal()
    try:
        settings = get_settings(db)
        if not settings.enabled:
            return {"status": "off"}

        latest_done = (
            db.query(ScrapeRun)
            .filter(ScrapeRun.status == "done")
            .order_by(ScrapeRun.id.desc())
            .first()
        )
        if latest_done is None:
            return {"status": "no scan yet"}
        new_scan = (
            settings.last_processed_run_id is None
            or latest_done.id > settings.last_processed_run_id
        )
        waiting_ai = bool((_status.get("last_counts") or {}).get("ai_pending"))
        if not force and not new_scan and not waiting_ai:
            return {"status": "nothing new"}

        counts = process_new_jobs(db, settings)
        settings = get_settings(db)
        settings.last_processed_run_id = latest_done.id
        db.commit()
        _status["last_counts"] = counts
        _status["last_run_at"] = datetime.utcnow().isoformat()
        _status["last_error"] = None
        return {"status": "ok", "counts": counts}
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass
        _status["last_error"] = str(exc)
        return {"status": "error", "error": str(exc)}
    finally:
        _status["running"] = False
        if own:
            db.close()
        _run_guard.release()


def status(db=None) -> dict:
    """Snapshot for the UI, plus funnel counts computed from the tables."""
    out = dict(_status)
    own = db is None
    if own:
        db = SessionLocal()
    try:
        settings = get_settings(db)
        out["enabled"] = settings.enabled
        out["ai_review"] = settings.ai_review
        from ..models import Job

        remote = db.query(Job).filter(Job.work_type == "remote").count()
        reviews = db.query(AutopilotReview).all()
        not_blocked = sum(1 for r in reviews if r.eligibility != "blocked")
        from .shortlist import is_strong

        strong = sum(1 for r in reviews if is_strong(r, settings))
        out["funnel"] = {"remote": remote, "take": not_blocked, "strong": strong}
    except Exception:  # noqa: BLE001
        out["funnel"] = {"remote": 0, "take": 0, "strong": 0}
    finally:
        if own:
            db.close()
    return out


def _loop() -> None:
    while True:
        try:
            run_once(force=False)
        except Exception:  # noqa: BLE001
            pass
        time.sleep(600)


def start() -> None:
    """Start the background runner if it is not already running."""
    global _thread
    with _lock:
        if _thread is not None and _thread.is_alive():
            return
        _thread = threading.Thread(target=_loop, name="autopilot", daemon=True)
        _thread.start()
