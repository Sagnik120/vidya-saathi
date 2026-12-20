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


def offender(db: Session, row: SecurityIncident) -> Optional[dict]:
    """Who triggered it, for the admin: account details plus their incident history.
    Guests have no account, only a hashed caller key (attempts are still grouped by it)."""
    who = SecurityIncident.user_id == row.user_id if row.user_id else SecurityIncident.client_key == row.client_key
    if not row.user_id and not row.client_key:
        return None
    total = db.scalar(select(func.count()).select_from(SecurityIncident).where(who)) or 0
    first = db.scalar(select(func.min(SecurityIncident.created_at)).where(who))
    info: dict = {"incident_count": total, "first_seen": first.isoformat() if first else None}
    if not row.user_id:
        return {**info, "guest": True, "caller": (row.client_key or "")[:10]}
    u = db.get(User, row.user_id)
    if u is None:
        return {**info, "guest": False, "deleted": True}
    return {**info, "guest": False, "id": u.id, "name": u.full_name, "email": u.email, "role": u.role,
            "grade": u.grade, "board": u.board, "is_active": u.is_active,
            "joined": u.created_at.isoformat() if u.created_at else None,
            "last_login": u.last_login_at.isoformat() if u.last_login_at else None}


def as_dict(row: SecurityIncident, db: Optional[Session] = None) -> dict:
    out = {"id": row.id, "source": row.source, "kind": row.kind, "severity": row.severity, "layer": row.layer,
           "text": row.text_redacted, "status": row.status, "guest": row.user_id is None,
           "reviewer_note": row.reviewer_note,
           "created_at": row.created_at.isoformat() if row.created_at else None,
           "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None}
    if db is not None:
        out["user"] = offender(db, row)
    return out


ACTIONS = ("warn", "suspend", "reactivate")


def act_on_user(db: Session, row: SecurityIncident, admin: User, action: str, note: str = "") -> dict:
    """Admin action against the account behind an incident.
    warn: a notification to the user. suspend: account disabled and every session
    signed out. reactivate: undo a suspension. Admin accounts cannot be suspended here."""
    if action not in ACTIONS:
        raise ValueError("Unknown action.")
    if not row.user_id:
        raise ValueError("This came from a guest (not signed in): there is no account to act on.")
    u = db.get(User, row.user_id)
    if u is None:
        raise ValueError("That account no longer exists.")
    if u.id == admin.id or (u.role == "admin" and action == "suspend"):
        raise ValueError("Admin accounts can't be suspended from here.")
    reason = (note or "").strip()[:300]
    if action == "warn":
        db.add(Notification(user_id=u.id, kind="security", title="⚠️ Warning from the VidyaSaathi team",
                            body="A message you sent to Mor broke our safety rules (" + row.kind.replace("_", " ")
                                 + "). Repeated attempts will suspend your account." + (f" Note: {reason}" if reason else "")))
    elif action == "suspend":
        u.is_active = False
        u.token_version += 1  # signs the user out everywhere, immediately
    else:
        u.is_active = True
    stamp = f"[{action} by {admin.full_name}]" + (f" {reason}" if reason else "")
    row.reviewer_note = ((row.reviewer_note + "\n") if row.reviewer_note else "") + stamp
    if row.status == "open":
        row.status, row.reviewer_id, row.reviewed_at = "resolved", admin.id, datetime.now(timezone.utc)
    db.flush()
    logger.warning("Admin %s applied %s to user %s (incident %s)", admin.id, action, u.id, row.id)
    return as_dict(row, db)


def resolve(db: Session, row: SecurityIncident, reviewer: User, status: str, note: str = "") -> SecurityIncident:
    row.status = status if status in ("resolved", "dismissed") else "resolved"
    row.reviewer_id = reviewer.id
    row.reviewer_note = (note or "")[:1000] or None
    row.reviewed_at = datetime.now(timezone.utc)
    db.flush()
    return row
