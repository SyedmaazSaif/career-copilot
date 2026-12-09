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

_MAX_AI_PER_RUN = 30


def get_settings(db) -> AutopilotSettings:
    """The singleton settings row, created (off) if it does not exist yet."""
    s = db.get(AutopilotSettings, 1)
    if s is None:
        s = AutopilotSettings(id=1)
        db.add(s)
        db.commit()
        db.refresh(s)
    return s


def process_new_jobs(db, settings: AutopilotSettings, max_ai: int = _MAX_AI_PER_RUN) -> dict:
    """Eligibility for every remote job; AI fit review for up to `max_ai` new or
    changed eligible jobs. Upserts the review rows. Returns counts."""
    jobs = db.query(Job).filter(Job.work_type == "remote").all()
    processed = 0
    ai_used = 0
    for job in jobs:
        review = (
            db.query(AutopilotReview).filter(AutopilotReview.job_id == job.id).first()
        )
        h = review_mod.description_hash(job)
        if review is not None and review.description_hash == h:
            continue  # unchanged and already reviewed

        elig = eligibility.check(job, settings)

        ai_data = {
            "ai_score": None, "ai_reasons": [], "ai_gaps": [],
            "final_score": job.score or 0, "used_ai": False,
        }
        if (
            elig["eligibility"] != "blocked"
            and (job.score or 0) >= settings.min_score - 15
            and ai_used < max_ai
        ):
            ai_data = review_mod.review_job(db, job, settings)
            if ai_data["used_ai"]:
                ai_used += 1

        if review is None:
            review = AutopilotReview(job_id=job.id)
            db.add(review)

        review.eligibility = elig["eligibility"]
        review.eligibility_reason = elig["reason"]
        review.ai_score = ai_data["ai_score"]
        review.ai_reasons = ai_data["ai_reasons"]
        review.ai_gaps = ai_data["ai_gaps"]
        review.final_score = ai_data["final_score"]
        review.description_hash = h
        review.reviewed_at = datetime.utcnow()
        if review.status not in ("pack_ready", "applied", "skipped"):
            passes = elig["eligibility"] != "blocked" and review.final_score >= settings.min_score
            review.status = "shortlisted" if passes else "new"
        processed += 1
    db.commit()
    return {"processed": processed, "ai_used": ai_used}


def run_once(db=None) -> dict:
    """One processing pass. Never raises. Returns a small status dict.

    With no `db`, opens its own session (background thread). The router passes
    its request session so "Run now" works inside the same transaction.
    """
    global _status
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
        if (
            settings.last_processed_run_id is not None
            and latest_done.id <= settings.last_processed_run_id
        ):
            return {"status": "nothing new"}

        counts = process_new_jobs(db, settings)
        settings.last_processed_run_id = latest_done.id
        db.commit()
        _status["last_counts"] = counts
        _status["last_run_at"] = datetime.utcnow().isoformat()
        _status["last_error"] = None
        return {"status": "ok", "counts": counts}
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        _status["last_error"] = str(exc)
        return {"status": "error", "error": str(exc)}
    finally:
        _status["running"] = False
        if own:
            db.close()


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
        strong = sum(
            1 for r in reviews
            if r.eligibility != "blocked" and r.final_score >= settings.min_score
        )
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
            run_once()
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
