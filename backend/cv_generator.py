"""Generate ATS-format CVs from Profile facts only.

Two kinds of CV come out of here, both in the one ATS layout in ats_cv.py:
- a general CV from the whole profile (Profile page -> "Generate my CV"), and
- a tailored CV for one job (job details -> Prepare -> "Generate CV").

Follows the no-invention rule in cv_boundary.py: the CV only selects, reorders
and rewords content that already exists in the Profile. The AI model the user
chose (free local Ollama, or their own paid API key) tidies the wording into
ATS style -- one sentence, strong verb first, numbers untouched -- and groups
loose skills into competency headings. With no AI available the same layout
is produced with the user's own wording. A verification pass flags anything
in the output that cannot be traced back to the Profile.
"""
from __future__ import annotations

import re
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import llm
from .ats_cv import build_docx, build_pdf, esc as _esc  # noqa: F401  (_esc re-exported for cover_letter)
from .models import Certification, Education, Experience, Language, Profile, Skill

CV_DIR = Path(__file__).resolve().parent / "data" / "cv"

_NO_INVENT = (
    "You must NOT add, remove or change any fact, metric, employer, title, date, "
    "tool or number. Every number must stay exactly as written. Never add "
    "achievements that are not in the text. No first person (no 'I', 'my')."
)


def gather_profile(db: Session) -> dict:
    profile = db.get(Profile, 1)
    exps = db.scalars(select(Experience).order_by(Experience.sort_order, Experience.id)).all()
    return {
        "profile": profile,
        "experiences": exps,
        "skills": db.scalars(select(Skill).order_by(Skill.sort_order)).all(),
        "education": db.scalars(select(Education).order_by(Education.sort_order)).all(),
        "certifications": db.scalars(select(Certification).order_by(Certification.sort_order)).all(),
        "languages": db.scalars(select(Language).order_by(Language.sort_order)).all(),
    }


def _job_keywords(job) -> set[str]:
    text = f"{job.title} {job.description}".lower()
    return set(re.findall(r"[a-z][a-z+/.-]{2,}", text))


def _bullet_relevance(bullet, keywords: set[str]) -> int:
    """How many of the bullet's own words / skill tags appear in the job."""
    words = set(re.findall(r"[a-z][a-z+/.-]{2,}", bullet.text.lower()))
    tag_hit = sum(1 for t in (bullet.skill_tags or []) if t.lower() in " ".join(keywords))
    return len(words & keywords) + 2 * tag_hit


def select_content(data: dict, job, emphasis: str = "") -> dict:
    """Choose and order the most relevant experiences/bullets/skills for the job.
    Nothing new is created — only selection and ordering."""
    keywords = _job_keywords(job)
    if emphasis:
        keywords |= set(re.findall(r"[a-z][a-z+/.-]{2,}", emphasis.lower()))

    experiences = []
    for exp in data["experiences"]:
        ranked = sorted(exp.bullets, key=lambda b: _bullet_relevance(b, keywords), reverse=True)
        experiences.append({"exp": exp, "bullets": ranked})

    # Skills ordered by whether they appear in the job.
    skills = sorted(
        data["skills"],
        key=lambda s: (s.name.lower().split()[0] if s.name else "") in keywords,
        reverse=True,
    )
    return {"experiences": experiences, "skills": skills}


# ------------------------------------------------------------ wording ----

def _numbers(s: str) -> list[str]:
    return re.findall(r"\d[\d,.]*", s or "")


def tidy_bullet(text: str) -> str:
    """Deterministic ATS clean-up that needs no AI: no leading bullet symbols or
    dashes, capital first letter, one closing full stop, single spaces."""
    t = re.sub(r"^[\s•·▪◦‣*\-–—>]+", "", text or "").strip()
    t = re.sub(r"\s+", " ", t)
    if not t:
        return ""
    t = t[0].upper() + t[1:]
    t = t.rstrip(" .;,")
    return t + "."


def _same_numbers(a: str, b: str) -> bool:
    return sorted(_numbers(a)) == sorted(_numbers(b))


def polish_bullets(bullets: list[str], *, current: bool, job=None, use_ai: bool) -> list[str]:
    """Reword one role's bullets into ATS style in ONE model call (one call per
    bullet was far too slow on a laptop model). Any bullet whose numbers change,
    or that comes back empty, keeps its original wording."""
    originals = [tidy_bullet(b) for b in bullets if (b or "").strip()]
    if not use_ai or not originals:
        return originals
    tense = "present tense (this is the current role)" if current else "past tense"
    focus = f" Use wording that matches this job where it is truthful: {job.title}." if job else ""
    prompt = (
        "Rewrite each resume bullet in ATS style: one sentence, starts with a strong "
        f"action verb in {tense}, specific and concise, keeps the result or metric.{focus}\n\n"
        "Bullets (JSON list):\n" + _json_list(originals) + "\n\n"
        'Return JSON: {"bullets": [ ...same number of items, same order... ]}'
    )
    data, _err = llm.generate_json(prompt, system="You edit resumes. " + _NO_INVENT, timeout=180)
    out = data.get("bullets") if isinstance(data, dict) else None
    if not isinstance(out, list) or len(out) != len(originals):
        return originals
    result = []
    for orig, new in zip(originals, out):
        new = tidy_bullet(str(new or ""))
        ok = new and _same_numbers(orig, new) and len(new) <= max(260, int(len(orig) * 1.5))
        result.append(new if ok else orig)
    return result


def _json_list(items: list[str]) -> str:
    import json

    return json.dumps(items, ensure_ascii=False, indent=0)


def group_skills(skills, use_ai: bool) -> list[tuple[str, list[str]]]:
    """Core competencies as "Category: a, b, c". Uses the user's own categories
    when they set them; otherwise the model sorts the SAME skill names into a
    few headings (it may not add or rename skills)."""
    names = [s.name for s in skills if (s.name or "").strip()]
    cats: dict[str, list[str]] = {}
    for s in skills:
        if (s.name or "").strip():
            cats.setdefault((s.category or "").strip() or "Skills", []).append(s.name.strip())
    uncategorised = list(cats.keys()) == ["Skills"]
    if not (use_ai and uncategorised and len(names) >= 6):
        return list(cats.items())

    prompt = (
        "Group these skills under 3 to 7 short headings a recruiter would expect, "
        "for example 'Product Ownership', 'Data & Analytics', 'Tools', 'Domains'. "
        "Use every skill exactly once, spelled exactly as given; do not add skills.\n\n"
        "Skills (JSON list):\n" + _json_list(names) + "\n\n"
        'Return JSON: {"groups": [{"heading": "...", "skills": ["..."]}]}'
    )
    data, _err = llm.generate_json(prompt, system="You organise resume skills. " + _NO_INVENT, timeout=120)
    groups = data.get("groups") if isinstance(data, dict) else None
    if not isinstance(groups, list):
        return list(cats.items())
    lookup = {n.lower(): n for n in names}
    used: set[str] = set()
    out: list[tuple[str, list[str]]] = []
    for g in groups:
        if not isinstance(g, dict):
            continue
        heading = str(g.get("heading") or "").strip()[:40]
        items = []
        for s in g.get("skills") or []:
            key = str(s).strip().lower()
            if key in lookup and key not in used:  # only real, unused skills
                used.add(key)
                items.append(lookup[key])
        if heading and items:
            out.append((heading, items))
    leftover = [n for n in names if n.lower() not in used]
    if leftover:
        out.append(("Other", leftover))
    return out or list(cats.items())


def draft_summary(data: dict, use_ai: bool) -> tuple[str, bool]:
    """The profile's own summary if it has one. With none, the model drafts a
    short one from the profile facts only; any number not already in the
    profile makes us drop it. Returns (summary, was_drafted)."""
    profile = data["profile"]
    own = (profile.summary if profile else "") or ""
    if own.strip() or not use_ai:
        return own.strip(), False
    facts = []
    for exp in data["experiences"]:
        facts.append(f"{exp.role} at {exp.company} ({exp.dates})")
        facts += [b.text for b in exp.bullets[:4]]
    if not facts:
        return "", False
    prompt = (
        "Write a 3 to 4 sentence professional summary for the top of a resume, "
        "third person implied (no 'I'), using ONLY these facts:\n\n- " + "\n- ".join(facts)
        + '\n\nReturn JSON: {"summary": "..."}'
    )
    data_out, _err = llm.generate_json(prompt, system="You write resume summaries. " + _NO_INVENT, timeout=120)
    text = (data_out or {}).get("summary") if isinstance(data_out, dict) else None
    if not text:
        return "", False
    allowed = set()
    for f in facts:
        allowed |= set(_numbers(f))
    if any(n not in allowed for n in _numbers(text)):
        return "", False
    return re.sub(r"\s+", " ", text).strip(), True


# ------------------------------------------------------------ assembly ----

def _is_current(dates: str) -> bool:
    return bool(re.search(r"present|current|now|today", dates or "", re.I))


def build_cv_data(data: dict, job, answers: dict, use_ai: bool) -> dict:
    """Content for the ATS layout. With a job, bullets are ranked and worded
    for it; without one (job=None) this is the general CV."""
    profile = data["profile"]
    answers = answers or {}
    emphasis = (answers.get("emphasis") or "").strip()
    target_title = (answers.get("target_title") or (job.title if job else "") or "").strip()
    max_bullets = 3 if answers.get("length") == "concise" else 6

    if job is not None:
        selected = select_content(data, job, emphasis)
    else:
        selected = {
            "experiences": [
                {"exp": e, "bullets": sorted(e.bullets, key=lambda b: (b.sort_order, b.id or 0))}
                for e in data["experiences"]
            ],
            "skills": data["skills"],
        }

    experiences_out = []
    for item in selected["experiences"]:
        exp = item["exp"]
        texts = [b.text for b in item["bullets"][:max_bullets]]
        bullets = polish_bullets(texts, current=_is_current(exp.dates), job=job, use_ai=use_ai)
        experiences_out.append({
            "role": exp.role, "company": exp.company, "location": exp.location,
            "dates": exp.dates, "context": (exp.context or "").strip(), "bullets": bullets,
        })

    summary, summary_drafted = draft_summary(data, use_ai)
    return {
        "name": profile.name if profile else "",
        "title": (profile.title if profile else "").strip(),
        "target_title": target_title,
        "contact": _contact_line1(profile),
        "contact2": _contact_line2(profile),
        "availability": (getattr(profile, "availability", "") or "").strip() if profile else "",
        "summary": summary,
        "summary_drafted": summary_drafted,
        "experiences": experiences_out,
        "skills": [s.name for s in selected["skills"]],
        "skills_by_cat": group_skills(selected["skills"], use_ai),
        "education": [
            {"degree": e.degree, "school": e.school, "location": e.location, "dates": e.dates}
            for e in data["education"]
        ],
        "certifications": [
            {"name": c.name, "issuer": c.issuer, "date": c.date} for c in data["certifications"]
        ],
        "languages": [f"{l.name} ({l.proficiency})" if l.proficiency else l.name for l in data["languages"]],
    }


def _contact_line1(profile) -> str:
    """Header line 1: location | phone | email."""
    if not profile:
        return ""
    parts = [profile.location, profile.phone, profile.email]
    return "  |  ".join(p for p in parts if p)


def _contact_line2(profile) -> str:
    """Header line 2: website | linkedin."""
    if not profile:
        return ""
    parts = [profile.portfolio, profile.linkedin]
    return "  |  ".join(p for p in parts if p)


def verify_cv(cv_data: dict, data: dict) -> list[str]:
    """Flag any CV claim not traceable to the Profile. Because we only reword
    existing bullets, this mainly catches AI drift (a changed number or a bullet
    the model invented)."""
    flags: list[str] = []
    all_original_numbers: set[str] = set()
    for exp in data["experiences"]:
        for b in exp.bullets:
            all_original_numbers |= set(_numbers(b.text))
    for exp in cv_data["experiences"]:
        for bullet in exp["bullets"]:
            for num in _numbers(bullet):
                if num not in all_original_numbers:
                    flags.append(f"Number '{num}' in a bullet is not in your profile: \"{bullet[:60]}…\"")
    if cv_data.get("summary_drafted"):
        flags.append("The summary was drafted by AI from your profile because yours is empty — read it before sending.")
    return flags


def _title_slug(text: str, fallback: str = "CV") -> str:
    """'first last' -> 'First_Last'; Title Case, words joined with _."""
    s = re.sub(r"[^A-Za-z0-9]+", " ", (text or "").strip()).title()
    return "_".join(s.split()) or fallback


def _output_dir(profile) -> Path:
    """Where generated files go: the user's chosen folder, or the app default."""
    chosen = getattr(profile, "cv_folder", "") if profile else ""
    chosen = (chosen or "").strip()
    if chosen:
        return Path(chosen).expanduser()
    return CV_DIR


def _render(db: Session, job, answers: dict) -> dict:
    use_ai = llm.preflight() is None
    data = gather_profile(db)
    cv_data = build_cv_data(data, job, answers, use_ai)
    flags = verify_cv(cv_data, data)

    role = cv_data.get("target_title") or cv_data["title"]
    stem = f"{_title_slug(cv_data['name'])}_{_title_slug(role, fallback='CV')}"
    out_dir = _output_dir(data["profile"])
    pdf_path = out_dir / f"{stem}.pdf"
    docx_path = out_dir / f"{stem}.docx"
    build_pdf(cv_data, pdf_path)
    build_docx(cv_data, docx_path)
    return {
        "file_path": str(pdf_path),
        "filename": f"{stem}.pdf",
        "docx_path": str(docx_path),
        "docx_filename": f"{stem}.docx",
        "target_title": role,
        "used_ai": use_ai,
        "flags": flags,
    }


def generate_cv(db: Session, job, answers: dict) -> dict:
    """Tailored CV for one job: gather -> rank + reword -> PDF + docx -> verify."""
    return _render(db, job, answers)


def generate_profile_cv(db: Session, answers: dict | None = None) -> dict:
    """General CV from the whole profile, in the ATS layout."""
    return _render(db, None, answers or {})
