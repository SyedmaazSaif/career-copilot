"""The shortlist: eligible, strong-fit, still-Sourced jobs, ordered by fit."""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import Job
from .models import AutopilotReview


def build_shortlist(db: Session, settings) -> list[AutopilotReview]:
    """Eligible jobs the user has not skipped or applied to, ordered by fit."""
    return (
        db.query(AutopilotReview)
        .join(Job, AutopilotReview.job_id == Job.id)
        .filter(
            AutopilotReview.eligibility != "blocked",
            AutopilotReview.final_score >= settings.min_score,
            Job.stage == "Sourced",
            AutopilotReview.status.notin_(["skipped", "applied"]),
        )
        .order_by(AutopilotReview.final_score.desc(), AutopilotReview.id)
        .all()
    )


def today(db: Session, settings) -> list[AutopilotReview]:
    """The top `daily_limit` of the shortlist — today's ready-to-apply list."""
    return build_shortlist(db, settings)[: settings.daily_limit]
