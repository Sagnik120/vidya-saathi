"""Glue between the Mor agent and the database: memory, incidents, own-progress tool."""

from __future__ import annotations

import uuid
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from modules.backend.src.db.models import TopicProgress, User
from modules.chatbot.src import incidents, memory
from modules.chatbot.src.agent import MorAgent

_AGENT: Optional[MorAgent] = None


def agent() -> MorAgent:
    global _AGENT
    if _AGENT is None:
        _AGENT = MorAgent()
    return _AGENT


def my_progress(db: Session, user: Optional[User]) -> Optional[str]:
    """Tool: the caller's OWN learning counts. Never another user's, never identity details."""
    if not user or user.role != "student":
        return None
    done = db.scalar(select(func.count()).select_from(TopicProgress)
                     .where(TopicProgress.user_id == user.id, TopicProgress.status == "completed")) or 0
    started = db.scalar(select(func.count()).select_from(TopicProgress).where(TopicProgress.user_id == user.id)) or 0
    avg = db.scalar(select(func.avg(TopicProgress.score)).where(TopicProgress.user_id == user.id,
                                                                TopicProgress.score.is_not(None)))
    s = f"You have completed {done} of {started} topics you started"
    return s + (f", with an average score of {round(float(avg) * 100)}%." if avg is not None else ".")


def respond(db: Session, user: Optional[User], ip: str, message: str, lang: str = "en",
            conversation_id: Optional[str] = None) -> dict:
    conv = (conversation_id or "").strip()[:64] or uuid.uuid4().hex
    uid = user.id if user else None
    hist = memory.history(db, conv, user_id=uid)
    mems = memory.recall(db, uid, message)
    turn = agent().run(message, role=user.role if user else "guest", lang=lang, signed_in=bool(user),
                       history=hist, memories=mems, progress=my_progress(db, user))

    # Human in the loop for anything security-relevant.
    incident_id = None
    if turn.incident_kind:
        from modules.guardrails.src.pii import redact
        row = incidents.raise_incident(
            db, kind=turn.incident_kind, text_redacted=redact(message)[0], layer=turn.incident_layer or "rules",
            user=user, ip_key=incidents.client_key(ip),
            severity="critical" if turn.incident_kind in ("self_harm", "secret_leak") else "high")
        incident_id = row.id
        if turn.incident_kind == "self_harm" and user:
            _safety_review(db, user, message)

    from modules.guardrails.src.pii import redact
    memory.append(db, conv, uid, "user", redact(message)[0], {"input": turn.input_action})
    memory.append(db, conv, uid, "bot", turn.reply, {"mode": turn.mode, "output": turn.output_action,
                                                     "sources": [s["id"] for s in turn.sources]})
    if uid and not turn.blocked and turn.facts:
        memory.remember(db, uid, turn.facts)
    if not uid:
        memory.prune_guests(db)
    return {**turn.public(), "conversation_id": conv, "escalated": bool(incident_id)}


def _safety_review(db: Session, user: User, message: str) -> None:
    """Learner who may need care: also into the mentors' Safety review queue."""
    try:
        from modules.backend.src.services import safety_service
        d = safety_service.check(message, "chatbot")
        if d is not None:
            safety_service.record(db, user, d, safety_service._hash(d.text))
    except Exception:
        pass
