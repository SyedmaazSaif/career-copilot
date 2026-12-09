"""Autopilot's own tables, registered on the existing Base so the app's
`create_all` makes them with no change to db.py. Autopilot never adds columns
to existing tables — everything it persists lives here."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from ..db import Base


def _now() -> datetime:
    return datetime.utcnow()


class AutopilotSettings(Base):
    """Singleton (id=1). The opt-in switch and the person-specific rules."""

    __tablename__ = "autopilot_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    enabled: Mapped[bool] = mapped_column(default=False)
    home_country: Mapped[str] = mapped_column(String, default="")
    accepted_regions: Mapped[list] = mapped_column(JSON, default=list)
    min_score: Mapped[int] = mapped_column(Integer, default=70)
    daily_limit: Mapped[int] = mapped_column(Integer, default=10)
    min_monthly_usd: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ai_review: Mapped[bool] = mapped_column(default=True)
    last_processed_run_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class AutopilotReview(Base):
    """One row per job Autopilot has looked at."""

    __tablename__ = "autopilot_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("job.id", ondelete="CASCADE"), index=True, unique=True
    )
    eligibility: Mapped[str] = mapped_column(String, default="unclear")  # open|blocked|unclear
    eligibility_reason: Mapped[str] = mapped_column(String, default="")
    ai_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ai_reasons: Mapped[list] = mapped_column(JSON, default=list)
    ai_gaps: Mapped[list] = mapped_column(JSON, default=list)
    final_score: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String, default="new")  # new|shortlisted|pack_ready|applied|skipped
    cv_pack_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cover_letter_path: Mapped[str | None] = mapped_column(String, nullable=True)
    why_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    description_hash: Mapped[str] = mapped_column(String, default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class AutopilotAnswer(Base):
    """The answer bank: questions the user fills in, reused in every pack."""

    __tablename__ = "autopilot_answers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    question: Mapped[str] = mapped_column(String, default="")
    answer: Mapped[str] = mapped_column(Text, default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
