"""Autopilot API (prefix /api/autopilot).

Every endpoint except GET/PUT /settings answers 409 "Autopilot is off" until
the user turns it on, so the feature is inert by default.
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..cover_letter import screener_answers
from ..db import get_db
from ..models import CVPack, Job, Profile
# Reuse the exact stage-change logic the Jobs page's PATCH endpoint uses, so
# "I applied" moves the job to Applied with the right timestamps.
from ..routers.jobs import _apply_stage_change
from . import pack, regions, runner, shortlist
from .models import AutopilotAnswer, AutopilotReview

router = APIRouter(prefix="/api/autopilot", tags=["autopilot"])

DEFAULT_QUESTIONS = [
    "Expected salary (monthly, USD)",
    "Notice period / start date",
    "Time zone and working-hours overlap",
    "Are you open to contractor / employer-of-record (Deel, Remote) hiring?",
    "Why do you want to work remotely?",
    "Do you need visa sponsorship?",
]


class SettingsIn(BaseModel):
    enabled: bool | None = None
    home_country: str | None = None
    accepted_regions: list[str] | None = None
    min_score: int | None = None
    daily_limit: int | None = None
    min_monthly_usd: int | None = None  # provided (or null) clears it
    ai_review: bool | None = None


class AnswerIn(BaseModel):
    question: str = ""
    answer: str = ""
    sort_order: int = 0


def _settings_out(db: Session, s) -> dict:
    return {
        "enabled": s.enabled,
        "home_country": s.home_country,
        "accepted_regions": list(s.accepted_regions or []),
        "min_score": s.min_score,
        "daily_limit": s.daily_limit,
        "min_monthly_usd": s.min_monthly_usd,
        "ai_review": s.ai_review,
        "known_countries": regions.known_countries(),
        "has_profile": db.get(Profile, 1) is not None,
    }


def _seed_once(db: Session, s) -> None:
    """Prefill home country + regions and the empty answer bank the first time
    Autopilot is enabled. Never overwrites what the user has already chosen."""
    if not s.home_country:
        profile = db.get(Profile, 1)
        if profile and (profile.location or "").strip():
            s.home_country = regions.country_from_location(profile.location)
    if not s.accepted_regions:
        s.accepted_regions = regions.default_regions_for(s.home_country)
    if db.query(AutopilotAnswer).count() == 0:
        for i, q in enumerate(DEFAULT_QUESTIONS):
            db.add(AutopilotAnswer(question=q, answer="", sort_order=i))


def _enabled_settings(db: Session):
    s = runner.get_settings(db)
    if not s.enabled:
        raise HTTPException(409, "Autopilot is off")
    return s


def _job_out(job: Job, review: AutopilotReview | None, ai_review: bool) -> dict:
    link = job.direct_url or job.url or ""
    return {
        "job_id": job.id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "country": job.country,
        "work_type": job.work_type,
        "score": job.score,
        "final_score": review.final_score if review else job.score,
        "eligibility": review.eligibility if review else "unclear",
        "eligibility_reason": review.eligibility_reason if review else "",
        "ai_reasons": list(review.ai_reasons or []) if review else [],
        "ai_gaps": list(review.ai_gaps or []) if review else [],
        "salary_text": job.salary_text or "",
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "url": job.url or "",
        "direct_url": link,
        "status": review.status if review else "new",
        "cv_pack_id": review.cv_pack_id if review else None,
        "why_answer": review.why_answer if review else None,
        "cover_letter_path": review.cover_letter_path if review else None,
        "ai_review": ai_review,
        "ai_reviewed": bool(review and review.ai_score is not None),
    }


# ---- settings (always reachable) ----

@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    s = runner.get_settings(db)
    return _settings_out(db, s)


@router.put("/settings")
def put_settings(payload: SettingsIn, db: Session = Depends(get_db)):
    s = runner.get_settings(db)
    if payload.enabled is not None:
        s.enabled = payload.enabled
    if payload.home_country is not None:
        s.home_country = payload.home_country
    if payload.accepted_regions is not None:
        s.accepted_regions = list(payload.accepted_regions)
    if payload.min_score is not None:
        s.min_score = max(0, min(100, payload.min_score))
    if payload.daily_limit is not None:
        s.daily_limit = max(1, payload.daily_limit)
    if "min_monthly_usd" in payload.model_fields_set:
        s.min_monthly_usd = payload.min_monthly_usd
    if payload.ai_review is not None:
        s.ai_review = payload.ai_review
    if s.enabled:
        _seed_once(db, s)
    db.commit()
    db.refresh(s)
    return _settings_out(db, s)


# ---- status / run ----

@router.get("/status")
def get_status(db: Session = Depends(get_db)):
    return runner.status(db)


@router.post("/run")
def run_now(db: Session = Depends(get_db)):
    _enabled_settings(db)
    return runner.run_once(db)


# ---- lists ----

def _funnel(db: Session, settings) -> dict:
    remote = db.query(Job).filter(Job.work_type == "remote").count()
    reviews = db.query(AutopilotReview).all()
    take = sum(1 for r in reviews if r.eligibility != "blocked")
    strong = sum(1 for r in reviews if shortlist.is_strong(r, settings))
    return {"remote": remote, "take": take, "strong": strong}


@router.get("/today")
def get_today(db: Session = Depends(get_db)):
    s = _enabled_settings(db)
    reviews = shortlist.today(db, s)
    jobs = [
        _job_out(db.get(Job, r.job_id), r, s.ai_review)
        for r in reviews
        if db.get(Job, r.job_id) is not None
    ]
    return {"funnel": _funnel(db, s), "jobs": jobs}


@router.get("/eligible")
def get_eligible(db: Session = Depends(get_db)):
    s = _enabled_settings(db)
    reviews = shortlist.build_shortlist(db, s)
    jobs = [
        _job_out(db.get(Job, r.job_id), r, s.ai_review)
        for r in reviews
        if db.get(Job, r.job_id) is not None
    ]
    return {"funnel": _funnel(db, s), "jobs": jobs}


# ---- actions ----

@router.post("/jobs/{job_id}/prepare")
def prepare_job(job_id: int, db: Session = Depends(get_db)):
    s = _enabled_settings(db)
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "job not found")
    review = db.query(AutopilotReview).filter(AutopilotReview.job_id == job_id).first()
    if review is None:
        review = AutopilotReview(job_id=job_id)
        db.add(review)
    try:
        pack.prepare_job(db, job, review, s)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise HTTPException(500, f"could not prepare the pack: {exc}")
    db.commit()
    return {"ok": True, "cv_pack_id": review.cv_pack_id}


@router.post("/prepare-today")
def prepare_today(db: Session = Depends(get_db)):
    s = _enabled_settings(db)
    return pack.prepare_today(db, s)


@router.post("/jobs/{job_id}/skip")
def skip_job(job_id: int, db: Session = Depends(get_db)):
    _enabled_settings(db)
    review = db.query(AutopilotReview).filter(AutopilotReview.job_id == job_id).first()
    if review is None:
        review = AutopilotReview(job_id=job_id)
        db.add(review)
    review.status = "skipped"
    review.updated_at = datetime.utcnow()
    db.commit()
    return {"ok": True}


@router.post("/jobs/{job_id}/applied")
def mark_applied(job_id: int, db: Session = Depends(get_db)):
    _enabled_settings(db)
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "job not found")
    _apply_stage_change(job, "Applied")  # same logic as PATCH /api/jobs/{id}
    review = db.query(AutopilotReview).filter(AutopilotReview.job_id == job_id).first()
    if review is None:  # keep a row so the job shows under "Applied & skipped"
        review = AutopilotReview(job_id=job_id, eligibility="unclear", final_score=job.score or 0)
        db.add(review)
    review.status = "applied"
    review.updated_at = datetime.utcnow()
    db.commit()
    return {"ok": True}


@router.post("/jobs/{job_id}/restore")
def restore_job(job_id: int, db: Session = Depends(get_db)):
    """Undo "I applied" or "Skip": the job goes back on the Autopilot list.

    An "I applied" pressed by mistake is fully undone: the job's stage returns
    to "Sourced" and its applied date is cleared (only if no reply was logged
    after it), so the Jobs page and analytics no longer count it as applied.
    """
    _enabled_settings(db)
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "job not found")
    review = db.query(AutopilotReview).filter(AutopilotReview.job_id == job_id).first()
    if review is not None and review.status == "applied" and job.stage == "Applied":
        job.stage = "Sourced"
        if job.first_reply_at is None:
            job.applied_at = None
    if review is not None and review.status in ("applied", "skipped"):
        review.status = "pack_ready" if review.cv_pack_id else "new"
        review.updated_at = datetime.utcnow()
    db.commit()
    return {"ok": True}


@router.get("/done")
def get_done(db: Session = Depends(get_db)):
    """Jobs marked applied or skipped in Autopilot, newest first, so any of
    them can be restored."""
    s = _enabled_settings(db)
    reviews = (
        db.query(AutopilotReview)
        .filter(AutopilotReview.status.in_(["applied", "skipped"]))
        .order_by(AutopilotReview.updated_at.desc())
        .limit(200)
        .all()
    )
    jobs = []
    for r in reviews:
        j = db.get(Job, r.job_id)
        if j is not None:
            jobs.append(_job_out(j, r, s.ai_review))
    return {"funnel": _funnel(db, s), "jobs": jobs}


@router.get("/jobs/{job_id}/pack")
def get_pack(job_id: int, db: Session = Depends(get_db)):
    _enabled_settings(db)
    review = db.query(AutopilotReview).filter(AutopilotReview.job_id == job_id).first()
    cv_path = ""
    cv_filename = ""
    if review and review.cv_pack_id:
        pack_row = db.get(CVPack, review.cv_pack_id)
        if pack_row:
            cv_path = pack_row.file_path
            cv_filename = pack_row.filename
    standard = screener_answers(db)
    bank = [
        {"question": a.question, "answer": a.answer}
        for a in db.query(AutopilotAnswer).order_by(AutopilotAnswer.sort_order, AutopilotAnswer.id).all()
        if (a.answer or "").strip()
    ]
    return {
        "cv_path": cv_path,
        "cv_filename": cv_filename,
        "cover_letter_path": review.cover_letter_path if review else None,
        "why_answer": review.why_answer if review else None,
        "answers": standard + bank,
    }


# ---- answer bank ----

@router.get("/answers")
def list_answers(db: Session = Depends(get_db)):
    _enabled_settings(db)
    return (
        db.query(AutopilotAnswer)
        .order_by(AutopilotAnswer.sort_order, AutopilotAnswer.id)
        .all()
    )


@router.post("/answers", status_code=201)
def add_answer(payload: AnswerIn, db: Session = Depends(get_db)):
    _enabled_settings(db)
    max_order = max((a.sort_order for a in db.query(AutopilotAnswer).all()), default=-1)
    a = AutopilotAnswer(
        question=payload.question.strip(), answer=payload.answer, sort_order=max_order + 1
    )
    db.add(a)
    db.commit()
    db.refresh(a)
    return a


@router.put("/answers/{answer_id}")
def update_answer(answer_id: int, payload: AnswerIn, db: Session = Depends(get_db)):
    _enabled_settings(db)
    a = db.get(AutopilotAnswer, answer_id)
    if a is None:
        raise HTTPException(404, "answer not found")
    a.question = payload.question.strip() or a.question
    a.answer = payload.answer
    a.sort_order = payload.sort_order
    db.commit()
    db.refresh(a)
    return a


@router.delete("/answers/{answer_id}", status_code=204)
def delete_answer(answer_id: int, db: Session = Depends(get_db)):
    _enabled_settings(db)
    a = db.get(AutopilotAnswer, answer_id)
    if a is None:
        raise HTTPException(404, "answer not found")
    db.delete(a)
    db.commit()
    return None
