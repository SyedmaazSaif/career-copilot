"""SQLAlchemy models for the Profile CMS.

The Profile CMS is the single source of truth for every CV, cover letter, and
screener answer the app produces. Nothing may be generated that is not present
in these records. See cv_boundary.py for the rule enforced at generation time.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from .db import Base


def _now() -> datetime:
    return datetime.utcnow()


class Profile(Base):
    """Singleton (id=1). The person and their job-search parameters."""

    __tablename__ = "profile"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)

    # Identity and contact
    name: Mapped[str] = mapped_column(String, default="")
    title: Mapped[str] = mapped_column(String, default="")
    email: Mapped[str] = mapped_column(String, default="")
    phone: Mapped[str] = mapped_column(String, default="")
    location: Mapped[str] = mapped_column(String, default="")
    linkedin: Mapped[str] = mapped_column(String, default="")
    portfolio: Mapped[str] = mapped_column(String, default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    # Optional line under the contact details, e.g. "Open to remote roles".
    availability: Mapped[str] = mapped_column(String, default="")

    # Job-search parameters
    work_authorization: Mapped[str] = mapped_column(Text, default="")
    notice_period: Mapped[str] = mapped_column(String, default="")
    salary_expectation_usd: Mapped[str] = mapped_column(String, default="")
    salary_expectation_pkr: Mapped[str] = mapped_column(String, default="")
    # Where generated CV/cover-letter files are saved. Empty = the app's own
    # data folder (the original behavior).
    cv_folder: Mapped[str] = mapped_column(String, default="")

    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_now, onupdate=_now
    )


class Experience(Base):
    __tablename__ = "experience"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company: Mapped[str] = mapped_column(String, default="")
    role: Mapped[str] = mapped_column(String, default="")
    location: Mapped[str] = mapped_column(String, default="")
    dates: Mapped[str] = mapped_column(String, default="")  # e.g. "Mar 2026 – Present"
    context: Mapped[str] = mapped_column(Text, default="")  # one-line role summary
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    bullets: Mapped[list[Bullet]] = relationship(
        back_populates="experience",
        cascade="all, delete-orphan",
        order_by="Bullet.sort_order",
    )


class Bullet(Base):
    """A single achievement line. Skill tags are stored as a JSON list of
    strings so a bullet can carry the skills it demonstrates."""

    __tablename__ = "bullet"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    experience_id: Mapped[int] = mapped_column(
        ForeignKey("experience.id", ondelete="CASCADE")
    )
    text: Mapped[str] = mapped_column(Text, default="")
    skill_tags: Mapped[list] = mapped_column(JSON, default=list)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    experience: Mapped[Experience] = relationship(back_populates="bullets")


class Education(Base):
    __tablename__ = "education"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    degree: Mapped[str] = mapped_column(String, default="")
    school: Mapped[str] = mapped_column(String, default="")
    location: Mapped[str] = mapped_column(String, default="")
    dates: Mapped[str] = mapped_column(String, default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Certification(Base):
    __tablename__ = "certification"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, default="")
    issuer: Mapped[str] = mapped_column(String, default="")
    date: Mapped[str] = mapped_column(String, default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Skill(Base):
    """A skill with an honest self-assessed proficiency. Category groups skills
    the way the master CV does (e.g. 'Growth & Monetization')."""

    __tablename__ = "skill"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, default="")
    category: Mapped[str] = mapped_column(String, default="")
    proficiency: Mapped[str] = mapped_column(String, default="")  # e.g. Expert
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Language(Base):
    __tablename__ = "language"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, default="")
    proficiency: Mapped[str] = mapped_column(String, default="")  # e.g. Native
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


# ---- Jobs + CRM (Phase 2) ----
STAGES = ["Sourced", "Applied", "Screening", "Interview", "Offer", "Closed"]


class Job(Base):
    """A discovered job, scored against the Profile and tracked through the
    pipeline. dedupe_key normalises title+company so re-scans do not duplicate."""

    __tablename__ = "job"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Raw scraped fields
    source: Mapped[str] = mapped_column(String, default="")
    title: Mapped[str] = mapped_column(String, default="")
    company: Mapped[str] = mapped_column(String, default="")
    location: Mapped[str] = mapped_column(String, default="")
    # City and country, split out from location for the Jobs-page filter. City
    # is the first non-country comma-part of the location; empty when unknown.
    city: Mapped[str] = mapped_column(String, default="")
    country: Mapped[str] = mapped_column(String, default="")
    # Visa sponsorship / relocation, as MENTIONED by the posting (never a
    # guarantee). Filled only by sources that can detect it (EU portals).
    visa_sponsorship: Mapped[bool] = mapped_column(default=False)
    relocation: Mapped[bool] = mapped_column(default=False)
    url: Mapped[str] = mapped_column(String, default="", index=True)
    # The company's own careers page, when known. Job boards often paywall or
    # gate the listing, so this is the link the user actually applies through.
    # Resolved best-effort by /api/jobs/{id}/find-company-site, or pasted by hand.
    company_url: Mapped[str | None] = mapped_column(String, nullable=True)
    # Direct-link resolver fields (see resolver.py). direct_url is the resolved
    # company/ATS link (empty when not found); link_type says what kind of link
    # it is; resolved_via records which method found it; resolved_at is when it
    # was last attempted. company_url is the legacy single-field predecessor.
    direct_url: Mapped[str | None] = mapped_column(String, nullable=True)
    link_type: Mapped[str] = mapped_column(String, default="original")  # direct_job|careers_page|original
    resolved_via: Mapped[str] = mapped_column(String, default="")  # source_field|redirect|ats|search|careers_page|none|legacy|manual
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    description: Mapped[str] = mapped_column(Text, default="")
    requirements: Mapped[list] = mapped_column(JSON, default=list)  # extracted lines
    posted: Mapped[str] = mapped_column(String, default="")
    tags: Mapped[list] = mapped_column(JSON, default=list)

    # Classification
    work_type: Mapped[str] = mapped_column(String, default="unknown", index=True)  # remote|hybrid|onsite|unknown
    employment_type: Mapped[str] = mapped_column(String, default="unknown", index=True)  # full-time|part-time|contract|internship|unknown
    # Location eligibility for the Pakistan-based user: Worldwide / Pakistan OK /
    # Restricted / Unclear (see eligibility.py).
    eligibility: Mapped[str] = mapped_column(String, default="Unclear", index=True)

    # Scoring
    score: Mapped[int] = mapped_column(Integer, default=0)  # 0-100 fit
    score_reason: Mapped[dict] = mapped_column(JSON, default=dict)  # component breakdown
    red_flags: Mapped[list] = mapped_column(JSON, default=list)

    # Salary (best-effort, parsed from the text; annual USD estimate).
    # None = unknown/unparsed; salary_parsed guards re-parsing.
    salary_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_text: Mapped[str] = mapped_column(String, default="")  # raw matched text
    salary_parsed: Mapped[bool] = mapped_column(default=False)

    # Dedupe
    dedupe_key: Mapped[str] = mapped_column(String, default="", index=True)

    # Category from the O*NET-SOC major groups (see taxonomy.py). Drives the
    # "which kinds of work do I want to see" filter in Settings.
    category: Mapped[str] = mapped_column(String, default="unclassified", index=True)

    # Scoring provenance. score_version is the rubric the score was produced
    # by; a row carrying an older version is rescored rather than trusted.
    # explanations are the plain sentences the UI shows instead of a bare
    # number -- each one traceable to a line in the resume or the posting.
    score_version: Mapped[int] = mapped_column(Integer, default=0)
    explanations: Mapped[list] = mapped_column(JSON, default=list)

    # Staleness. A posting that vanishes from the boards has not necessarily
    # closed -- it may have hit a free-listing window or run out of sponsored
    # budget -- so it takes two consecutive misses to retire one, and a
    # re-listing reopens it. sightings counts how many separate scans have seen
    # it, which is the repost signal.
    # When the board said the job was posted, parsed from the free-text
    # `posted` field where possible. Age is the strongest honest ghost-job
    # signal there is, and it cannot be used while it is only a string.
    posted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    missed_scans: Mapped[int] = mapped_column(Integer, default=0)
    sightings: Mapped[int] = mapped_column(Integer, default=1)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    closed_reason: Mapped[str] = mapped_column(String, default="")

    # CRM
    stage: Mapped[str] = mapped_column(String, default="Sourced", index=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")

    # Lifecycle timestamps (drive analytics)
    first_scanned_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    first_reply_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Desktop-alert bookkeeping: True once this job has been surfaced in a
    # "new strong match" notification, so it is never re-alerted.
    notified: Mapped[bool] = mapped_column(default=False)


class DismissedJob(Base):
    """A job the user removed as "not qualified / not interested".

    Deleting the Job row alone is not enough: the next scan would re-ingest the
    same posting as new, because ingest dedupes only against rows still in the
    table. This blocklist is checked before insert, so a removed job stays gone
    until the user undoes it from Settings."""

    __tablename__ = "dismissed_job"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dedupe_key: Mapped[str] = mapped_column(String, default="", index=True)
    url: Mapped[str] = mapped_column(String, default="", index=True)
    # Kept only so Settings can show what was removed.
    title: Mapped[str] = mapped_column(String, default="")
    company: Mapped[str] = mapped_column(String, default="")
    source: Mapped[str] = mapped_column(String, default="")
    dismissed_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class SearchConfig(Base):
    """Singleton (id=1). What the scanner searches for and which boards it uses.
    Editable from the Settings screen so the user controls their own search."""

    __tablename__ = "search_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    queries: Mapped[list] = mapped_column(JSON, default=list)  # search terms
    enabled_sources: Mapped[list] = mapped_column(JSON, default=list)  # board names
    # Every board this config has been offered. A board the app ships later is
    # switched on once, on first sight; a board the user switched off stays off,
    # because it is already known.
    known_sources: Mapped[list] = mapped_column(JSON, default=list)
    # Boards the user explicitly turned on even though they are off by default
    # (see scrapers.OPT_IN_SOURCES). A source listed here AND in enabled_sources
    # runs; one that is merely in enabled_sources from an old default does not.
    opted_in_sources: Mapped[list] = mapped_column(JSON, default=list)
    # Cities/regions to search in addition to the default global/remote pass.
    # Empty = search everywhere (the original behavior).
    locations: Mapped[list] = mapped_column(JSON, default=list)
    # Which work arrangements the user wants; drives scoring + the default filter.
    preferred_arrangements: Mapped[list] = mapped_column(
        JSON, default=lambda: ["remote", "hybrid", "onsite"]
    )

    # Job categories (taxonomy.py codes). Empty shown_categories means "show
    # everything" -- the sane default for someone who has not opened Settings.
    # excluded_categories is the stronger instruction: those postings are
    # dropped at ingest and never stored, so they cost nothing to keep out.
    shown_categories: Mapped[list] = mapped_column(JSON, default=list)
    excluded_categories: Mapped[list] = mapped_column(JSON, default=list)

    # Companies never to show. The blunt instrument every job seeker asks for.
    company_block_list: Mapped[list] = mapped_column(JSON, default=list)

    # Words and industries to hide: a job whose text contains any of these is
    # dropped at ingest and never stored.
    exclusion_keywords: Mapped[list] = mapped_column(JSON, default=list)
    excluded_industries: Mapped[list] = mapped_column(JSON, default=list)

    # Postings older than this are flagged as stale. 0 = don't flag on age.
    # 30 days is the point where a posting is more likely to be a ghost than
    # an active search -- see docs/MATCHING.md.
    max_age_days: Mapped[int] = mapped_column(Integer, default=30)

    # Desktop alerts for new strong matches (score >= 70). On by default; the
    # Settings screen turns it off for people who find notifications noisy.
    notify_strong_matches: Mapped[bool] = mapped_column(default=True)


class CustomSource(Base):
    """A user-added job source: an RSS feed, a Greenhouse/Lever company board, or
    a best-effort generic page. Scanned alongside the built-in boards."""

    __tablename__ = "custom_source"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String, default="rss")  # rss|greenhouse|lever|url
    value: Mapped[str] = mapped_column(String, default="")  # url or company slug
    label: Mapped[str] = mapped_column(String, default="")
    enabled: Mapped[bool] = mapped_column(default=True)


class Company(Base):
    """A target company's ATS job board (user-added or auto-discovered).

    Each row points at one ATS board so a later scan can pull ALL of that
    company's open jobs. consecutive_failures drives the auto-drop rule in
    company_registry.py."""

    __tablename__ = "company"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, default="")
    ats: Mapped[str] = mapped_column(String, default="")  # greenhouse|lever|ashby|workable|recruitee
    slug: Mapped[str] = mapped_column(String, default="")
    last_checked: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0)
    auto_added: Mapped[bool] = mapped_column(default=False)
    enabled: Mapped[bool] = mapped_column(default=True)


class CVPack(Base):
    """A generated CV for a specific job. The docx lives on disk; this row links
    it to the job and records the verification flags."""

    __tablename__ = "cv_pack"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("job.id", ondelete="CASCADE"), index=True)
    file_path: Mapped[str] = mapped_column(String, default="")
    filename: Mapped[str] = mapped_column(String, default="")
    target_title: Mapped[str] = mapped_column(String, default="")
    used_ai: Mapped[bool] = mapped_column(default=False)
    flags: Mapped[list] = mapped_column(JSON, default=list)  # untraceable-claim warnings
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class UploadedCv(Base):
    """The user's own resume file, kept as-is and separate from the generated
    CVs. It is never parsed into the profile; it exists so the apply window's
    Attach CV button can reveal the user's real CV instead of an app-made one."""

    __tablename__ = "uploaded_cv"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    filename: Mapped[str] = mapped_column(String, default="")
    file_path: Mapped[str] = mapped_column(String, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class ScrapeRun(Base):
    """One scan. Logged for the run history and analytics."""

    __tablename__ = "scrape_run"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, default="running")  # running|done|error
    trigger: Mapped[str] = mapped_column(String, default="manual")  # manual|daily
    total_found: Mapped[int] = mapped_column(Integer, default=0)
    total_new: Mapped[int] = mapped_column(Integer, default=0)
    # How many postings this scan retired to Closed, so the run history shows
    # the list being kept clean rather than only growing.
    total_closed: Mapped[int] = mapped_column(Integer, default=0)
    source_counts: Mapped[dict] = mapped_column(JSON, default=dict)
    # Per-source health: {source: {fetched, status, error}}. `status` is one of
    # waiting|scanning|done|failed, written live as each source reports.
    source_health: Mapped[dict] = mapped_column(JSON, default=dict)
    # Ordered full source list for this scan: [{key, type, name, ...}], so the
    # UI can group/sort the breakdown and show total sources even after reload.
    source_list: Mapped[list] = mapped_column(JSON, default=list)
    error: Mapped[str] = mapped_column(Text, default="")


class ScanAlert(Base):
    """One pending desktop-alert summary from a scan, waiting for Electron to
    show it. `delivered` flips once the main process has shown the
    notification, so the same summary is never shown twice."""

    __tablename__ = "scan_alert"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    delivered: Mapped[bool] = mapped_column(default=False)
    count: Mapped[int] = mapped_column(Integer, default=0)
    job_ids: Mapped[list] = mapped_column(JSON, default=list)
    titles: Mapped[list] = mapped_column(JSON, default=list)
