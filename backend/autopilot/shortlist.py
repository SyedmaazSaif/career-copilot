"""The shortlist: eligible, still-open jobs, strongest first.

Order: jobs the AI reviewed and rated at or above `min_score`, then (to fill
the list while reviews are still pending, or when AI review is off) the best
not-yet-reviewed eligible jobs by the normal match score. Jobs the AI rated
below `min_score` are left out.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import Job
from .models import AutopilotReview

# How many not-yet-reviewed jobs "All eligible" shows after the strong ones.
_FILL = 50


def is_strong(review, settings) -> bool:
    if review.eligibility == "blocked":
        return False
    if review.ai_score is not None:
        return review.ai_score >= settings.min_score
    return not settings.ai_review and (review.final_score or 0) >= settings.min_score


def _open_rows(db: Session):
    return (
        db.query(AutopilotReview)
        .join(Job, AutopilotReview.job_id == Job.id)
        .filter(
            AutopilotReview.eligibility != "blocked",
            Job.stage == "Sourced",
            Job.closed_at.is_(None),
            AutopilotReview.status.notin_(["skipped", "applied"]),
        )
        .all()
    )


def build_shortlist(db: Session, settings) -> list[AutopilotReview]:
    rows = _open_rows(db)
    strong = sorted(
        (r for r in rows if is_strong(r, settings)),
        key=lambda r: (-(r.ai_score if r.ai_score is not None else r.final_score or 0), r.id),
    )
    pending = sorted(
        (r for r in rows if r.ai_score is None and not is_strong(r, settings)),
        key=lambda r: (-(r.final_score or 0), r.id),
    )
    return strong + pending[:_FILL]


def today(db: Session, settings) -> list[AutopilotReview]:
    """The top `daily_limit` of the shortlist — today's ready-to-apply list."""
    return build_shortlist(db, settings)[: settings.daily_limit]
