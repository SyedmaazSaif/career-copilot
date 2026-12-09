"""The application pack: tailored CV + cover letter + a short "why" note.

Reuses the existing generators (cv_generator.generate_cv + CVPack, and
cover_letter.generate_cover_letter) exactly the way the Jobs page does — no
forked code. One job failing never stops the others.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from .. import cover_letter, llm
from ..cv_boundary import NO_INVENTION_RULE
from ..cv_generator import generate_cv
from ..models import CVPack, Job
from .models import AutopilotReview
from .review import profile_text


def _why_note(db: Session, job: Job) -> str | None:
    """A short AI 'why this role/company' note from profile facts only."""
    if llm.preflight() is not None:
        return None
    prompt = (
        "Write a short 'why this role and company' note (80-120 words) for a job "
        "application, using ONLY the candidate facts below. Implied third person "
        "(no 'I', 'my'), no invented facts.\n\n"
        f"Role: {job.title or ''}\nCompany: {job.company or ''}\n\n"
        f"Candidate facts:\n{profile_text(db)}\n\n"
        'Return JSON: {"why": "..."}'
    )
    data, err = llm.generate_json(prompt, system="You write job applications. " + NO_INVENTION_RULE, timeout=120)
    if err or not isinstance(data, dict):
        return None
    text = str(data.get("why") or "").strip()
    return text or None


def prepare_job(db: Session, job: Job, review: AutopilotReview, settings) -> None:
    """Build the pack for one job and mark it pack_ready. Raises on failure so
    the caller can catch per job."""
    # Tailored CV — same path as backend/routers/cv.py::create_cv.
    result = generate_cv(db, job, {})
    pack = CVPack(
        job_id=job.id,
        file_path=result["file_path"],
        filename=result["filename"],
        target_title=result["target_title"],
        used_ai=result["used_ai"],
        flags=result["flags"],
    )
    db.add(pack)
    db.flush()  # get pack.id

    # Cover letter.
    letter = cover_letter.generate_cover_letter(db, job)

    review.cv_pack_id = pack.id
    review.cover_letter_path = letter["file_path"]
    review.why_answer = _why_note(db, job) if settings.ai_review else None
    review.status = "pack_ready"
    review.updated_at = datetime.utcnow()


def prepare_today(db: Session, settings) -> dict:
    """Prepare every job in Today. One failing job does not stop the others."""
    from .shortlist import today

    prepared = 0
    errors = []
    for review in today(db, settings):
        job = db.get(Job, review.job_id)
        if job is None:
            continue
        try:
            prepare_job(db, job, review, settings)
            prepared += 1
        except Exception as exc:  # noqa: BLE001
            errors.append({"job_id": job.id, "error": str(exc)})
    db.commit()
    return {"prepared": prepared, "errors": errors}
