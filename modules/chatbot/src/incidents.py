"""Human in the loop for security events.

Every prompt-injection attempt, request for secrets or other users' data, and
any leak the output guardrail catches becomes a SecurityIncident, and every
admin gets a bell notification. Repeated attempts from the same caller within
ten minutes escalate to critical so a determined attacker stands out from a
curious student. A learner who may need care also lands in the existing
Safety review queue, where mentors already look.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from modules.backend.src.db.models import Notification, SecurityIncident, User

logger = logging.getLogger(__name__)
REPEAT_WINDOW = timedelta(minutes=10)
REPEAT_THRESHOLD = 3


def client_key(ip: str) -> str:
    """Hashed caller address: enough to group repeat attempts, useless to identify anyone."""
    return hashlib.sha256(f"mor:{ip}".encode()).hexdigest()[:24]


def raise_incident(db: Session, *, kind: str, text_redacted: str, layer: str, user: Optional[User],
                   ip_key: Optional[str], severity: str = "high", source: str = "chatbot") -> SecurityIncident:
    since = datetime.now(timezone.utc) - REPEAT_WINDOW
    who = SecurityIncident.user_id == user.id if user else SecurityIncident.client_key == ip_key
    recent = db.scalar(select(func.count()).select_from(SecurityIncident)
                       .where(who, SecurityIncident.created_at >= since)) or 0
    if recent + 1 >= REPEAT_THRESHOLD:
        severity = "critical"
    row = SecurityIncident(source=source, user_id=user.id if user else None, client_key=None if user else ip_key,
                           kind=kind[:40], severity=severity, layer=layer[:20], text_redacted=text_redacted[:2000])
    db.add(row)
    db.flush()
    _notify_admins(db, row, repeat=recent + 1)
    try:
        from modules.mlops.src.observability import record
        record("security", kind, ok=False, severity=severity, layer=layer, source=source)
    except Exception:
        pass
    logger.warning("Security incident %s (%s, %s) from %s", kind, severity, layer, "user" if user else "guest")
    return row


def _notify_admins(db: Session, row: SecurityIncident, repeat: int) -> None:
    title = ("🚨 Repeated " if row.severity == "critical" else "⚠️ ") + f"security alert: {row.kind.replace('_', ' ')}"
    body = (f"Mor's guardrails stopped a {row.kind.replace('_', ' ')} attempt ({row.layer} layer)"
            + (f", attempt {repeat} in 10 minutes" if repeat > 1 else "") + ". Review it in Admin → AI metrics → Security incidents.")
    admins = db.scalars(select(User.id).where(User.role == "admin", User.is_active.is_(True))).all()
    for admin_id in admins:
        # One unread alert per admin per incident kind is enough; don't flood the bell.
        exists = db.scalar(select(Notification.id).where(Notification.user_id == admin_id, Notification.kind == "security",
                                                         Notification.title == title, Notification.read_at.is_(None)).limit(1))
        if not exists:
            db.add(Notification(user_id=admin_id, kind="security", title=title[:200], body=body,
                                link="/admin?tab=ai&section=incidents"))


def as_dict(row: SecurityIncident) -> dict:
    return {"id": row.id, "source": row.source, "kind": row.kind, "severity": row.severity, "layer": row.layer,
            "text": row.text_redacted, "status": row.status, "guest": row.user_id is None,
            "reviewer_note": row.reviewer_note,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None}


def resolve(db: Session, row: SecurityIncident, reviewer: User, status: str, note: str = "") -> SecurityIncident:
    row.status = status if status in ("resolved", "dismissed") else "resolved"
    row.reviewer_id = reviewer.id
    row.reviewer_note = (note or "")[:1000] or None
    row.reviewed_at = datetime.now(timezone.utc)
    db.flush()
    return row
