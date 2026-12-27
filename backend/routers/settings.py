"""Search settings: what to search for, which boards, and custom sources."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import taxonomy
from ..db import get_db
from ..models import CustomSource, Job, SearchConfig
from ..scrapers import ALL_SOURCES, DEFAULT_QUERIES, OPT_IN_SOURCES
from ..company_registry import add_company as registry_add_company
from ..company_site import find_company_site
from ..custom_scrapers import _detect_ats, test_source
from ..models import Company
from ..schemas import (
    CompanyIn,
    CompanyOut,
    CustomSourceIn,
    CustomSourceOut,
    SearchConfigIn,
    SearchConfigOut,
    SourceResolveIn,
    SourceResolveOut,
)

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _get_or_seed(db: Session) -> SearchConfig:
    config = db.get(SearchConfig, 1)
    if config is None:
        config = SearchConfig(
            id=1,
            queries=list(DEFAULT_QUERIES),
            enabled_sources=[s for s in ALL_SOURCES if s not in OPT_IN_SOURCES],
            known_sources=list(ALL_SOURCES),
        )
        db.add(config)
        db.commit()
        db.refresh(config)
    return config


_ARRANGEMENTS = {"remote", "hybrid", "onsite"}
_CATEGORY_CODES = {row["code"] for row in taxonomy.category_list()}


def _config_out(config: SearchConfig) -> SearchConfigOut:
    return SearchConfigOut(
        queries=config.queries or [],
        enabled_sources=config.enabled_sources or [],
        all_sources=ALL_SOURCES,
        preferred_arrangements=config.preferred_arrangements
        or ["remote", "hybrid", "onsite"],
        locations=config.locations or [],
        shown_categories=config.shown_categories or [],
        excluded_categories=config.excluded_categories or [],
        company_block_list=config.company_block_list or [],
        max_age_days=config.max_age_days if config.max_age_days is not None else 30,
        exclusion_keywords=config.exclusion_keywords or [],
        excluded_industries=config.excluded_industries or [],
        all_categories=taxonomy.category_list(),
        notify_strong_matches=(
            config.notify_strong_matches
            if config.notify_strong_matches is not None
            else True
        ),
    )


@router.get("/search", response_model=SearchConfigOut)
def get_search_config(db: Session = Depends(get_db)):
    return _config_out(_get_or_seed(db))


@router.put("/search", response_model=SearchConfigOut)
def update_search_config(payload: SearchConfigIn, db: Session = Depends(get_db)):
    config = _get_or_seed(db)
    # keep only known sources, drop blank queries
    config.queries = [q.strip() for q in payload.queries if q.strip()]
    config.enabled_sources = [s for s in payload.enabled_sources if s in ALL_SOURCES]
    # Record explicit opt-in for opt-in sources (e.g. LinkedIn), so a re-seed
    # never silently re-enables or drops what the user chose.
    opted = set(config.opted_in_sources or [])
    for s in OPT_IN_SOURCES:
        if s in config.enabled_sources:
            opted.add(s)
        else:
            opted.discard(s)
    config.opted_in_sources = sorted(opted)
    arr = [a for a in payload.preferred_arrangements if a in _ARRANGEMENTS]
    config.preferred_arrangements = arr or ["remote", "hybrid", "onsite"]
    config.locations = [loc.strip() for loc in payload.locations if loc.strip()]
    config.shown_categories = [
        c for c in payload.shown_categories if c in _CATEGORY_CODES
    ]
    config.excluded_categories = [
        c for c in payload.excluded_categories if c in _CATEGORY_CODES
    ]
    config.company_block_list = sorted(
        {c.strip() for c in payload.company_block_list if c.strip()}
    )
    config.exclusion_keywords = sorted(
        {k.strip().lower() for k in payload.exclusion_keywords if k.strip()}
    )
    config.excluded_industries = sorted(
        {i.strip().lower() for i in payload.excluded_industries if i.strip()}
    )
    config.max_age_days = max(0, min(int(payload.max_age_days or 0), 365))
    config.notify_strong_matches = bool(payload.notify_strong_matches)
    db.commit()

    # Scoring reads the arrangements, the locations and the search terms, so a
    # settings change that did not rescore would leave the user looking at a
    # list ranked by the settings they just replaced.
    _rescore_all(db)

    db.refresh(config)
    return _config_out(config)


def _rescore_all(db: Session) -> None:
    """Re-run scoring over every stored job against the current settings."""
    from ..matching import build_profile, score_job

    profile = build_profile(db)
    for job in db.scalars(select(Job)).all():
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
    db.commit()


# ---- Custom sources (user-added job boards / feeds) ----
_KINDS = {"feed", "rss", "greenhouse", "lever", "ashby", "company", "url"}


@router.get("/sources", response_model=list[CustomSourceOut])
def list_sources(db: Session = Depends(get_db)):
    return db.scalars(select(CustomSource).order_by(CustomSource.id)).all()


@router.post("/sources", response_model=CustomSourceOut, status_code=201)
def add_source(payload: CustomSourceIn, db: Session = Depends(get_db)):
    if payload.kind not in _KINDS:
        raise HTTPException(422, f"kind must be one of {sorted(_KINDS)}")
    if not payload.value.strip():
        raise HTTPException(422, "value is required")
    dup = db.scalars(
        select(CustomSource).where(
            CustomSource.kind == payload.kind, CustomSource.value == payload.value.strip()
        )
    ).first()
    if dup is not None:
        raise HTTPException(409, "That source is already in your list")
    src = CustomSource(
        kind=payload.kind,
        value=payload.value.strip(),
        label=payload.label.strip(),
        enabled=payload.enabled,
    )
    db.add(src)
    db.commit()
    db.refresh(src)
    return src


@router.post("/sources/test")
def test_source_endpoint(payload: CustomSourceIn):
    """Fetch a source once WITHOUT saving it, so the user sees whether a feed
    works (and what it returns) before adding it to every scan."""
    if payload.kind not in _KINDS:
        raise HTTPException(422, f"kind must be one of {sorted(_KINDS)}")
    if not payload.value.strip():
        raise HTTPException(422, "value is required")
    jobs = test_source(payload.kind, payload.value, payload.label)
    return {
        "ok": bool(jobs),
        "count": len(jobs),
        "sample": [
            {"title": j["title"], "company": j["company"], "location": j["location"]}
            for j in jobs[:5]
        ],
    }


@router.post("/sources/resolve", response_model=SourceResolveOut)
def resolve_source(payload: SourceResolveIn):
    """Find a company's careers page from just its name (via the existing
    search-engine resolver), then detect its job system (Greenhouse/Lever/Ashby)
    so the frontend can offer a one-tap add. Pure lookup — nothing is saved."""
    name = payload.name.strip()
    if not name:
        raise HTTPException(422, "name is required")
    url = find_company_site("", name)
    if not url:
        return SourceResolveOut(found=False)
    kind, slug = _detect_ats(url)
    if kind:
        return SourceResolveOut(found=True, url=url, kind=kind, value=slug, label=name)
    return SourceResolveOut(found=True, url=url, kind="company", value=url, label=name)


@router.get("/companies", response_model=list[CompanyOut])
def list_companies(db: Session = Depends(get_db)):
    return db.scalars(select(Company).order_by(Company.name)).all()


@router.post("/companies", response_model=CompanyOut, status_code=201)
def add_company_endpoint(payload: CompanyIn, db: Session = Depends(get_db)):
    c, _ = registry_add_company(db, payload.name, payload.ats, payload.slug)
    if c is None:
        raise HTTPException(422, "a valid ATS kind and board slug are required")
    return c


@router.delete("/companies/{company_id}", status_code=204)
def delete_company(company_id: int, db: Session = Depends(get_db)):
    c = db.get(Company, company_id)
    if c is None:
        raise HTTPException(404, "company not found")
    db.delete(c)
    db.commit()


@router.put("/sources/{source_id}", response_model=CustomSourceOut)
def update_source(source_id: int, payload: CustomSourceIn, db: Session = Depends(get_db)):
    src = db.get(CustomSource, source_id)
    if src is None:
        raise HTTPException(404, "source not found")
    src.kind = payload.kind
    src.value = payload.value.strip()
    src.label = payload.label.strip()
    src.enabled = payload.enabled
    db.commit()
    db.refresh(src)
    return src


@router.delete("/sources/{source_id}", status_code=204)
def delete_source(source_id: int, db: Session = Depends(get_db)):
    src = db.get(CustomSource, source_id)
    if src is None:
        raise HTTPException(404, "source not found")
    db.delete(src)
    db.commit()
