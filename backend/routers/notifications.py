"""Pending desktop-alert summaries for the Electron main process.

The scan writes one undelivered ScanAlert per scan (see notifications.py); the
Electron main process polls these two endpoints to show a native notification
and then mark the summary delivered. Nothing here touches job data beyond the
already-stored alert row.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ScanAlert

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def _out(alert: ScanAlert) -> dict:
    return {
        "pending": True,
        "id": alert.id,
        "count": alert.count,
        "titles": alert.titles or [],
    }


@router.get("/pending")
def pending(db: Session = Depends(get_db)):
    """The oldest undelivered summary, or {pending: false}. Does not mark it
    delivered -- the caller does that after the notification has been shown, so
    a crash between show and ack re-shows once rather than losing the alert."""
    alert = (
        db.query(ScanAlert)
        .filter(ScanAlert.delivered.is_(False))
        .order_by(ScanAlert.id.asc())
        .first()
    )
    if alert is None:
        return {"pending": False}
    return _out(alert)


@router.post("/{alert_id}/delivered", status_code=204)
def mark_delivered(alert_id: int, db: Session = Depends(get_db)):
    alert = db.get(ScanAlert, alert_id)
    if alert is None:
        raise HTTPException(404, "alert not found")
    alert.delivered = True
    db.commit()
