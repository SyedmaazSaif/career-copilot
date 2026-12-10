"""AI fit review for one job, with a deterministic fallback and a cache.

Only ever calls the user's chosen AI provider through backend.llm. Follows the
no-invention rule from backend.cv_boundary: the model may only reason over the
profile facts it is given, never invent a fact.
"""
from __future__ import annotations

import hashlib

from sqlalchemy.orm import Session

from .. import llm
from ..cv_boundary import NO_INVENTION_RULE
from ..cv_generator import gather_profile


def description_hash(job) -> str:
    """Stable hash of the parts of a job that change an AI fit review."""
    text = f"{job.title or ''}|{job.company or ''}|{job.description or ''}"
    return hashlib.sha1(text.encode("utf-8", "ignore")).hexdigest()[:16]


def profile_text(db: Session) -> str:
    """A compact, factual summary of the profile, safe to show a model."""
    data = gather_profile(db)
    profile = data["profile"]
    parts = []
    if profile:
        if profile.title:
            parts.append(f"Title: {profile.title}")
        if profile.summary:
            parts.append(f"Summary: {profile.summary}")
        if profile.location:
            parts.append(f"Location: {profile.location}")
    for exp in data["experiences"]:
        parts.append(f"{exp.role} at {exp.company} ({exp.dates})")
        parts += [f"- {b.text}" for b in exp.bullets[:6]]
    skills = [s.name for s in data["skills"] if (s.name or "").strip()]
    if skills:
        parts.append("Skills: " + ", ".join(skills))
    return "\n".join(parts)


def review_job(db: Session, job, settings) -> dict:
    """Return {"ai_score", "ai_reasons", "ai_gaps", "final_score", "used_ai"}.

    `final_score` is the AI fit (0-100) when AI ran, otherwise it is the normal
    job.score. (The first version blended in 40% of job.score, but the app's
    match scores sit far below 100 -- the best remote job scored 41 -- so the
    blend kept every job under the 70 threshold.) Never raises.
    """
    fallback = {
        "ai_score": None,
        "ai_reasons": [],
        "ai_gaps": [],
        "final_score": job.score or 0,
        "used_ai": False,
    }
    if not getattr(settings, "ai_review", True):
        return fallback
    if llm.preflight() is not None:  # provider not ready
        return fallback

    prompt = (
        "Score how well this job fits the candidate's profile (0-100).\n\n"
        "Job:\n"
        f"Title: {job.title or ''}\n"
        f"Company: {job.company or ''}\n"
        f"Location: {job.location or ''}\n"
        f"Description: {(job.description or '')[:3000]}\n\n"
        "Candidate profile (facts only):\n"
        f"{profile_text(db)}\n\n"
        'Return JSON: {"fit": 0-100, "reasons": [up to 3 short strengths], '
        '"gaps": [up to 3 short missing/weak points], "seniority_ok": true/false}'
    )
    data, err = llm.generate_json(prompt, system="You assess job fit. " + NO_INVENTION_RULE, timeout=120)
    if err or not isinstance(data, dict) or "fit" not in data:
        return fallback

    try:
        fit = int(data.get("fit", job.score))
    except (TypeError, ValueError):
        return fallback
    fit = max(0, min(100, fit))

    def _strings(key, limit=3):
        out = []
        for x in (data.get(key) or []):
            s = str(x).strip()
            if s:
                out.append(s)
            if len(out) >= limit:
                break
        return out

    reasons = _strings("reasons")
    gaps = _strings("gaps")
    final_score = fit
    return {
        "ai_score": fit,
        "ai_reasons": reasons,
        "ai_gaps": gaps,
        "final_score": final_score,
        "used_ai": True,
    }
