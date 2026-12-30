"""Pydantic schemas for the Profile CMS API."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- Profile (singleton) ----
class ProfileBase(BaseModel):
    name: str = ""
    title: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    portfolio: str = ""
    summary: str = ""
    availability: str = ""
    work_authorization: str = ""
    notice_period: str = ""
    salary_expectation_usd: str = ""
    salary_expectation_pkr: str = ""
    cv_folder: str = ""


class ProfileOut(ProfileBase, ORMModel):
    id: int


# ---- Bullet ----
class BulletBase(BaseModel):
    text: str = ""
    skill_tags: list[str] = []
    sort_order: int = 0


class BulletCreate(BulletBase):
    pass


class BulletOut(BulletBase, ORMModel):
    id: int
    experience_id: int


# ---- Experience ----
class ExperienceBase(BaseModel):
    company: str = ""
    role: str = ""
    location: str = ""
    dates: str = ""
    context: str = ""
    sort_order: int = 0


class ExperienceCreate(ExperienceBase):
    pass


class ExperienceOut(ExperienceBase, ORMModel):
    id: int
    bullets: list[BulletOut] = []


# ---- Education ----
class EducationBase(BaseModel):
    degree: str = ""
    school: str = ""
    location: str = ""
    dates: str = ""
    sort_order: int = 0


class EducationCreate(EducationBase):
    pass


class EducationOut(EducationBase, ORMModel):
    id: int


# ---- Certification ----
class CertificationBase(BaseModel):
    name: str = ""
    issuer: str = ""
    date: str = ""
    sort_order: int = 0


class CertificationCreate(CertificationBase):
    pass


class CertificationOut(CertificationBase, ORMModel):
    id: int


# ---- Skill ----
class SkillBase(BaseModel):
    name: str = ""
    category: str = ""
    proficiency: str = ""
    sort_order: int = 0


class SkillCreate(SkillBase):
    pass


class SkillOut(SkillBase, ORMModel):
    id: int


# ---- Language ----
class LanguageBase(BaseModel):
    name: str = ""
    proficiency: str = ""
    sort_order: int = 0


class LanguageCreate(LanguageBase):
    pass


class LanguageOut(LanguageBase, ORMModel):
    id: int


# ---- Jobs ----
class JobOut(ORMModel):
    id: int
    source: str
    title: str
    company: str
    location: str
    city: str = ""
    country: str = ""
    url: str
    company_url: str | None = None
    direct_url: str | None = None
    link_type: str = "original"
    resolved_via: str = ""
    resolved_at: datetime | None = None
    description: str
    requirements: list[str]
    posted: str
    tags: list[str]
    work_type: str
    employment_type: str
    eligibility: str = "Unclear"
    visa_sponsorship: bool = False
    relocation: bool = False
    category: str = "unclassified"
    score: int
    score_reason: dict
    red_flags: list[str]
    # Plain sentences explaining the score, each traceable to the resume or the
    # posting. The UI leads with these; the numeric breakdown sits underneath.
    explanations: list[str] = []
    salary_min: int | None = None
    salary_max: int | None = None
    salary_text: str = ""
    stage: str
    sort_order: int
    notes: str
    first_scanned_at: datetime | None = None
    last_seen_at: datetime | None = None
    posted_at: datetime | None = None
    applied_at: datetime | None = None
    first_reply_at: datetime | None = None
    # Staleness: how many scans have seen this posting, how many have missed
    # it, and -- if it was retired -- when and why.
    sightings: int = 1
    missed_scans: int = 0
    closed_at: datetime | None = None
    closed_reason: str = ""
    # True when the job was first seen by the most recent completed scan. Set by
    # the router (it needs the run history), not stored on the row.
    is_new: bool = False


class JobPatch(BaseModel):
    stage: str | None = None
    sort_order: int | None = None
    notes: str | None = None
    direct_url: str | None = None


class JobResolveOut(BaseModel):
    """Result of resolving a job's direct link. direct_url is null when nothing
    convincing was found — that is a normal outcome, not an error."""

    direct_url: str | None = None
    link_type: str = "original"
    resolved_via: str = ""
    resolved_at: datetime | None = None


class DismissedJobOut(ORMModel):
    id: int
    dedupe_key: str
    url: str
    title: str
    company: str
    source: str
    dismissed_at: datetime | None = None


class ScrapeRunOut(ORMModel):
    id: int
    started_at: datetime | None = None
    finished_at: datetime | None = None
    status: str
    trigger: str
    total_found: int
    total_new: int
    total_closed: int = 0
    source_counts: dict
    source_health: dict = {}
    source_list: list = []
    error: str


class ScanStatus(BaseModel):
    running: bool
    run: ScrapeRunOut | None = None


# ---- Search settings ----
class SearchConfigIn(BaseModel):
    queries: list[str] = []
    enabled_sources: list[str] = []
    preferred_arrangements: list[str] = ["remote", "hybrid", "onsite"]
    locations: list[str] = []
    # Which kinds of work to show. Empty = show everything.
    shown_categories: list[str] = []
    # Which kinds of work to drop at ingest and never store at all.
    excluded_categories: list[str] = []
    company_block_list: list[str] = []
    max_age_days: int = 30
    exclusion_keywords: list[str] = []
    excluded_industries: list[str] = []
    # Desktop alerts for new strong matches (score >= 70). On by default.
    notify_strong_matches: bool = True


class SearchConfigOut(BaseModel):
    queries: list[str]
    enabled_sources: list[str]
    all_sources: list[str]
    preferred_arrangements: list[str]
    locations: list[str] = []
    shown_categories: list[str] = []
    excluded_categories: list[str] = []
    company_block_list: list[str] = []
    max_age_days: int = 30
    exclusion_keywords: list[str] = []
    excluded_industries: list[str] = []
    # Every category with a display name, so the settings screen does not have
    # to keep its own copy of the taxonomy.
    all_categories: list[dict] = []
    notify_strong_matches: bool = True


# ---- Custom sources ----
class CustomSourceIn(BaseModel):
    kind: str = "feed"  # feed | rss | greenhouse | lever | ashby | company | url
    value: str = ""
    label: str = ""
    enabled: bool = True


class CustomSourceOut(ORMModel):
    id: int
    kind: str
    value: str
    label: str
    enabled: bool


class SourceResolveIn(BaseModel):
    name: str = ""


class SourceResolveOut(BaseModel):
    found: bool
    url: str = ""
    kind: str = ""
    value: str = ""
    label: str = ""


class CompanyIn(BaseModel):
    name: str = ""
    ats: str = ""
    slug: str = ""


class CompanyOut(BaseModel):
    id: int
    name: str
    ats: str
    slug: str
    enabled: bool = True
    auto_added: bool = False
    consecutive_failures: int = 0


# ---- Add job by URL ----
class AddJobByUrl(BaseModel):
    url: str


# ---- CV generation ----
class CVGenerateRequest(BaseModel):
    answers: dict = {}


class CVPackOut(ORMModel):
    id: int
    job_id: int
    filename: str
    file_path: str = ""
    target_title: str
    used_ai: bool
    flags: list[str]
    created_at: datetime | None = None


# ---- Own CV (user-uploaded resume file) ----
class UploadedCvOut(ORMModel):
    id: int
    filename: str
    file_path: str
    created_at: datetime | None = None


# ---- Resume import ----
class ResumeParseResult(BaseModel):
    data: dict
    used_ai: bool
    # Why the AI pass was skipped or fell short, so the UI can say so
    # instead of blaming a switched-off Ollama.
    error: str | None = None


class OllamaSetupRequest(BaseModel):
    """Which model to install. Empty means "whatever this machine can run"."""
    model: str | None = None


class AiConfigIn(BaseModel):
    """The non-secret AI provider settings. The API key is never sent here."""
    provider: str = "ollama"  # ollama | deepseek | custom
    model: str = ""
    base_url: str = ""


class ResumeApplyRequest(BaseModel):
    data: dict
    replace: bool = True


# ---- Import ----
class ImportRequest(BaseModel):
    # Optional inline YAML. If absent, the server loads the bundled
    # master_profile.yaml next to the app root.
    yaml_text: str | None = None
    replace: bool = True  # wipe existing records before importing


class ImportResult(BaseModel):
    experiences: int
    bullets: int
    education: int
    certifications: int
    skills: int
    languages: int
    profile_updated: bool
