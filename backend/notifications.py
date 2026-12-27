"""Strong-match desktop alerts.

After each scan, the jobs that are BOTH new this scan AND score at or above
the strong-match threshold are worth a desktop notification -- these are the
roles the user should see first. The "which jobs" decision is a pure function
(`select_new_strong_matches`) so it is unit-testable without a database or
Electron; `record_alert` is the DB side that runs inside the scan and writes a
single pending `ScanAlert` row for the Electron main process to pick up.
"""
from __future__ import annotations

from datetime import datetime

from .models import Job, ScanAlert

# The "strong match" line the rest of the app already uses: the Jobs page's
# "Match 70+" filter and Autopilot's default min_score are both 70.
STRONG_MATCH_THRESHOLD = 70


def is_strong_match(score: int | None) -> bool:
    """True at or above the strong-match threshold (None counts as not)."""
    return (score or 0) >= STRONG_MATCH_THRESHOLD


def select_new_strong_matches(jobs, started_at: datetime | None) -> list:
    """Which jobs should alert: new this scan, strong, and never alerted.

    `jobs` is any iterable of objects with `.score`, `.first_scanned_at` and
    `.notified`. `started_at` is the scan's start; a job first seen before it
    is not new this scan. A job already `notified` is never re-alerted.
    """
    if started_at is None:
        return []
    out = []
    for j in jobs:
        if getattr(j, "notified", False):
            continue
        if not is_strong_match(getattr(j, "score", 0)):
            continue
        first = getattr(j, "first_scanned_at", None)
        if first is None or first < started_at:
            continue
        out.append(j)
    return out


def record_alert(
    db,
    run_id: int,
    started_at: datetime | None,
    enabled: bool,
) -> ScanAlert | None:
    """Persist one pending summary alert for this scan's new strong matches.

    Marks the jobs `notified` so they are never re-alerted, and stores a single
    undelivered `ScanAlert` row for Electron. Returns the alert, or None when
    there is nothing to say (or alerts are switched off).
    """
    if not enabled or started_at is None:
        return None

    # Candidate set: jobs first seen this scan that have not been alerted yet.
    # The pure function then applies the score threshold -- it is the single
    # source of truth for "which jobs" and is what the unit tests cover.
    candidates = (
        db.query(Job)
        .filter(Job.first_scanned_at >= started_at, Job.notified.is_(False))
        .all()
    )
    strong = select_new_strong_matches(candidates, started_at)
    if not strong:
        return None

    for j in strong:
        j.notified = True

    alert = ScanAlert(
        run_id=run_id,
        count=len(strong),
        job_ids=[j.id for j in strong],
        titles=[j.title for j in strong if j.title][:5],
    )
    db.add(alert)
    return alert
