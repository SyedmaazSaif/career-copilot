"""SQLite + SQLAlchemy setup for career-copilot.

The database file is created on first run. All app data lives in one shared
SQLite file, read and written only through this backend.
"""
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Store the db next to the backend package so it is easy to find and back up.
DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "career_copilot.db"

engine = create_engine(
    f"sqlite:///{DB_PATH.as_posix()}",
    connect_args={"check_same_thread": False},
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


# Columns added after the first release. On an existing database SQLite's
# create_all cannot add them, so we ALTER them in. Keeps upgrades painless with
# no migration framework. Each entry: table -> {column: "SQL type [DEFAULT ...]"}.
_COLUMN_ADDITIONS = {
    "job": {
        "city": "VARCHAR DEFAULT ''",
        "visa_sponsorship": "BOOLEAN DEFAULT 0",
        "relocation": "BOOLEAN DEFAULT 0",
        "work_type": "VARCHAR DEFAULT 'unknown'",
        "employment_type": "VARCHAR DEFAULT 'unknown'",
        "eligibility": "VARCHAR DEFAULT 'Unclear'",
        "country": "VARCHAR DEFAULT ''",
        "salary_min": "INTEGER",
        "salary_max": "INTEGER",
        "salary_text": "VARCHAR DEFAULT ''",
        "salary_parsed": "BOOLEAN DEFAULT 0",
        "company_url": "VARCHAR",
        "direct_url": "VARCHAR",
        "link_type": "VARCHAR DEFAULT 'original'",
        "resolved_via": "VARCHAR DEFAULT ''",
        "resolved_at": "DATETIME",
        "category": "VARCHAR DEFAULT 'unclassified'",
        "score_version": "INTEGER DEFAULT 0",
        "explanations": "JSON",
        "posted_at": "DATETIME",
        "missed_scans": "INTEGER DEFAULT 0",
        "sightings": "INTEGER DEFAULT 1",
        "notified": "BOOLEAN DEFAULT 0",
        "closed_at": "DATETIME",
        "closed_reason": "VARCHAR DEFAULT ''",
    },
    "scrape_run": {
        "total_closed": "INTEGER DEFAULT 0",
        "source_health": "JSON",
        "source_list": "JSON",
    },
    "search_config": {
        "preferred_arrangements": "JSON",
        "locations": "JSON",
        "known_sources": "JSON",
        "opted_in_sources": "JSON",
        "shown_categories": "JSON",
        "excluded_categories": "JSON",
        "company_block_list": "JSON",
        "max_age_days": "INTEGER DEFAULT 30",
        "exclusion_keywords": "JSON",
        "excluded_industries": "JSON",
        "notify_strong_matches": "BOOLEAN DEFAULT 1",
    },
    "profile": {
        "cv_folder": "VARCHAR DEFAULT ''",
        "availability": "VARCHAR DEFAULT ''",
    },
}


def _ensure_columns() -> None:
    with engine.begin() as conn:
        for table, cols in _COLUMN_ADDITIONS.items():
            existing = {
                row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")
            }
            if not existing:
                continue  # table will be created fresh by create_all
            for col, decl in cols.items():
                if col not in existing:
                    conn.exec_driver_sql(
                        f"ALTER TABLE {table} ADD COLUMN {col} {decl}"
                    )


def _backfill_descriptions() -> None:
    """Clean HTML/entities out of descriptions scanned before text cleaning
    existed. Only touches rows that still look like HTML, so it stops doing
    work after the first pass."""
    from sqlalchemy import or_

    from .models import Job
    from .textutil import clean_description

    with SessionLocal() as session:
        rows = (
            session.query(Job)
            .filter(
                or_(
                    Job.description.like("%<%"),
                    Job.description.like("%&#%"),
                    Job.description.like("%&amp;%"),
                    Job.description.like("%&nbsp;%"),
                    Job.description.like("%&quot;%"),
                    Job.description.like("%&rsquo;%"),
                    Job.description.like("%&lt;%"),
                )
            )
            .all()
        )
        changed = 0
        for job in rows:
            cleaned = clean_description(job.description or "")
            if cleaned != job.description:
                job.description = cleaned
                changed += 1
        if changed:
            session.commit()


def _backfill_salaries() -> None:
    """Parse salaries for jobs scanned before salary parsing existed. Runs once
    per row (guarded by salary_parsed), so it is cheap after the first pass."""
    from .models import Job
    from .salary import parse_salary

    with SessionLocal() as session:
        rows = session.query(Job).filter(Job.salary_parsed.is_(False)).all()
        for job in rows:
            info = parse_salary(f"{job.description or ''} {job.title or ''}")
            if info:
                job.salary_min = info["min"]
                job.salary_max = info["max"]
                job.salary_text = info["text"]
            job.salary_parsed = True
        if rows:
            session.commit()


def rescore_stale_jobs() -> None:
    """Public name for the background rescore (see init_db)."""
    _backfill_matching()


def _backfill_matching() -> None:
    """Classify and rescore jobs stored before the current rubric existed.

    Jobs carry the SCORE_VERSION they were scored under. Anything older is
    rescored here, so upgrading the app fixes the whole existing list rather
    than only affecting jobs found from now on -- which was the old behaviour
    and meant a user's list never improved no matter what changed.
    """
    from . import taxonomy
    from .matching import SCORE_VERSION, build_profile, score_job
    from .models import Job

    with SessionLocal() as session:
        stale = session.query(Job).filter(Job.score_version < SCORE_VERSION).all()
        if not stale:
            return
        profile = build_profile(session)
        from .ingest import parse_posted

        # Commit in batches: on a big list (tens of thousands of jobs) this
        # takes a minute or more, and a batch that is saved is never redone if
        # the app is closed half-way.
        for i, job in enumerate(stale, 1):
            if i % 500 == 0:
                session.commit()
            result = score_job(
                {
                    "title": job.title,
                    "description": job.description,
                    "location": job.location,
                    "tags": job.tags or [],
                },
                profile,
            )
            job.score = result["score"]
            job.score_reason = result["reason"]
            job.red_flags = result["red_flags"]
            job.explanations = result["explanations"]
            job.work_type = result["work_type"]
            job.employment_type = result["employment_type"]
            job.eligibility = result.get("eligibility", "Unclear")
            job.score_version = result["score_version"]
            if not job.category or job.category == "unclassified":
                job.category = taxonomy.classify(job.title, job.description)
            if job.posted_at is None:
                job.posted_at = parse_posted(job.posted or "")
        session.commit()


def _backfill_countries() -> None:
    """Derive and store each job's country from its location text. Jobs that
    predate the country column (and remote/unknown locations) stay empty."""
    from .countries import derive_country
    from .models import Job

    with SessionLocal() as session:
        rows = (
            session.query(Job)
            .filter((Job.country == "") | (Job.country.is_(None)))
            .all()
        )
        changed = 0
        for job in rows:
            country = derive_country(job.location)
            if country:
                job.country = country
                changed += 1
        if changed:
            session.commit()


def _backfill_direct_url() -> None:
    """Migrate the legacy single `company_url` field into the new direct-link
    resolver fields, for databases that predate this feature. Existing data is
    only ever read, never deleted."""
    from .ats import is_ats_url
    from .models import Job

    with SessionLocal() as session:
        rows = (
            session.query(Job)
            .filter(
                (Job.direct_url.is_(None)) | (Job.direct_url == ""),
                Job.company_url.isnot(None),
                Job.company_url != "",
            )
            .all()
        )
        changed = 0
        for job in rows:
            job.direct_url = job.company_url
            job.link_type = "direct_job" if is_ats_url(job.company_url or "") else "careers_page"
            job.resolved_via = "legacy"
            job.resolved_at = datetime.utcnow()
            changed += 1
        if changed:
            session.commit()


def init_db() -> None:
    """Create tables on first run. Models register themselves on Base."""
    # Import models so their tables are registered before create_all runs.
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _ensure_columns()
    _backfill_descriptions()
    _backfill_salaries()
    # _backfill_matching() is NOT run here: rescoring a large list after a
    # scoring change can take minutes, and the app showed "backend offline"
    # the whole time. main.py runs it in a background thread once the server
    # is answering.
    _backfill_countries()
    _backfill_direct_url()

    # Ensure the singleton profile row (id=1) always exists so the UI has a
    # record to edit from the very first launch.
    from .models import Profile, SearchConfig
    from .scrapers import (
        ALL_SOURCES,
        DEFAULT_QUERIES,
        LEGACY_SOURCES,
        OPT_IN_SOURCES,
        default_enabled_sources,
        reconcile_opt_in,
    )

    with SessionLocal() as session:
        if session.get(Profile, 1) is None:
            session.add(Profile(id=1))
        config = session.get(SearchConfig, 1)
        if config is None:
            # Seed with the scraper defaults so a fresh install scans sensibly.
            # Opt-in sources (LinkedIn) stay off until the user turns them on.
            session.add(
                SearchConfig(
                    id=1,
                    queries=list(DEFAULT_QUERIES),
                    enabled_sources=default_enabled_sources(),
                    known_sources=list(ALL_SOURCES),
                )
            )
        else:
            # A board added by an app upgrade is switched on once, the first time
            # this config sees it. Boards the user switched off are already in
            # known_sources, so they stay off. A config written before this
            # column existed has been offered exactly the legacy boards.
            known = set(config.known_sources or LEGACY_SOURCES)
            fresh = [s for s in ALL_SOURCES if s not in known]
            if fresh or not config.known_sources:
                enabled = list(config.enabled_sources or [])
                config.enabled_sources = enabled + [
                    s for s in fresh if s not in enabled and s not in OPT_IN_SOURCES
                ]
                config.known_sources = sorted(known | set(ALL_SOURCES))

            # Opt-in sources run only when explicitly opted in. This also
            # switches LinkedIn off for installs that predate the opt-in idea
            # (it used to be on by default); the user re-enables it in Settings.
            config.enabled_sources = reconcile_opt_in(
                config.enabled_sources, config.opted_in_sources
            )
        session.commit()


def get_db():
    """FastAPI dependency: yield a session and always close it."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
