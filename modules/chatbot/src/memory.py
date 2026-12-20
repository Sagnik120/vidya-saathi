"""Mor's memory.

Short-term: the last few turns of this conversation (chat_messages), so
follow-ups like "and where is that?" resolve. Kept for guests too, by the
conversation id their browser holds, and pruned after a day.

Long-term: durable facts about a signed-in user (chat_memories), e.g. "prefers
Hindi" or "finds fractions hard", recalled by relevance in later sessions.
Facts are only stored when they contain no personal information: every
candidate passes the PII recogniser and the deterministic guardrail rules, and
is rejected otherwise, so memory can never become a store of personal data.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from modules.backend.src.db.models import ChatMemory, ChatMessage

SHORT_TERM_TURNS = 8
MAX_MEMORIES_PER_USER = 30
_EXCLUSIVE = ("is in class", "prefers ")  # only one such fact is true at a time
GUEST_TTL = timedelta(days=1)

# "I am in class 9", "I prefer Hindi", "I find fractions hard", "my exam is on Monday"
_FACT_PATTERNS = [
    (r"\b(?:i am|i'm|im)\s+in\s+(class|grade)\s+(\d{1,2})\b", "fact", lambda m: f"is in class {m.group(2)}"),
    (r"\bi\s+(?:prefer|like)\s+(hindi|english)\b", "preference", lambda m: f"prefers {m.group(1).title()}"),
    (r"\bi\s+(?:find|think)\s+([a-z ]{3,40}?)\s+(?:hard|difficult|tough|confusing)\b", "fact", lambda m: f"finds {m.group(1).strip()} hard"),
    (r"\bi\s+(?:love|enjoy|like)\s+([a-z ]{3,30}?)(?:[.!,]|$)", "preference", lambda m: f"enjoys {m.group(1).strip()}"),
    (r"\bmy\s+(exam|test|board exam)s?\s+(?:is|are)\s+(?:on|in|next)\s+([a-z0-9 ]{2,25})", "goal", lambda m: f"has a {m.group(1)} {m.group(2).strip()}"),
    (r"\bi\s+(?:want|need)\s+to\s+(?:learn|study|revise|improve(?: in| at)?)\s+([a-z ]{3,40})", "goal", lambda m: f"wants to work on {m.group(1).strip()}"),
]


def _safe_fact(text: str) -> bool:
    """A fact may be remembered only if it has no PII and trips no guardrail rule."""
    from modules.guardrails.src import pii, rules
    text = (text or "").strip()
    if not (3 <= len(text) <= 200):
        return False
    if pii.redact(text)[1]:
        return False
    # Belt and braces: an ID number that fails its checksum is still not a "fact".
    if re.search(r"(\d[\s-]?){6,}|@|https?://", text):
        return False
    return rules.check_input(text, "chatbot") is None


# ---------------------------------------------------------------------------
def history(db: Session, conversation_id: str, limit: int = SHORT_TERM_TURNS,
            user_id: Optional[str] = None) -> List[dict]:
    """Recent turns of this conversation that belong to this caller only (a guest
    sees guest turns): a leaked or guessed conversation id never exposes another
    user's chat."""
    owner = ChatMessage.user_id == user_id if user_id else ChatMessage.user_id.is_(None)
    rows = db.scalars(select(ChatMessage).where(ChatMessage.conversation_id == conversation_id, owner)
                      .order_by(ChatMessage.created_at.desc()).limit(limit)).all()
    return [{"role": r.role, "text": r.text_redacted} for r in reversed(rows)]


def append(db: Session, conversation_id: str, user_id: Optional[str], role: str, text_redacted: str,
           meta: Optional[dict] = None) -> None:
    db.add(ChatMessage(conversation_id=conversation_id, user_id=user_id, role=role,
                       text_redacted=text_redacted[:4000], meta_json=meta or None))
    db.flush()


def prune_guests(db: Session) -> int:
    cutoff = datetime.now(timezone.utc) - GUEST_TTL
    return db.execute(delete(ChatMessage).where(ChatMessage.user_id.is_(None), ChatMessage.created_at < cutoff)).rowcount or 0


def clear(db: Session, conversation_id: str, user_id: Optional[str]) -> None:
    q = delete(ChatMessage).where(ChatMessage.conversation_id == conversation_id)
    if user_id:
        q = q.where(ChatMessage.user_id == user_id)
    db.execute(q)


# ---------------------------------------------------------------------------
def extract_facts(message: str) -> List[tuple]:
    """Rule-based extraction: (kind, fact) pairs from what the user said about themselves."""
    out = []
    low = message.lower()
    for pattern, kind, fmt in _FACT_PATTERNS:
        for m in re.finditer(pattern, low):
            fact = fmt(m)
            if _safe_fact(fact):
                out.append((kind, fact))
    return out


def remember(db: Session, user_id: str, facts: List[tuple]) -> int:
    if not user_id or not facts:
        return 0
    existing = db.scalars(select(ChatMemory).where(ChatMemory.user_id == user_id)).all()
    known = {m.text.lower(): m for m in existing}
    added = 0
    for kind, fact in facts:
        fact = fact.strip()[:300]
        if not _safe_fact(fact):
            continue
        # A newer "is in class 10" replaces "is in class 9"; same for language preference.
        exclusive = next((p for p in _EXCLUSIVE if fact.lower().startswith(p)), None)
        if exclusive:
            for m in existing:
                if m.text.lower().startswith(exclusive) and m.text.lower() != fact.lower():
                    db.delete(m)
                    known.pop(m.text.lower(), None)
        if fact.lower() in known:
            continue
        db.add(ChatMemory(user_id=user_id, kind=kind, text=fact))
        added += 1
    db.flush()
    rows = db.scalars(select(ChatMemory).where(ChatMemory.user_id == user_id).order_by(ChatMemory.created_at.desc())).all()
    for old in rows[MAX_MEMORIES_PER_USER:]:
        db.delete(old)
    return added


def recall(db: Session, user_id: Optional[str], query: str, k: int = 5) -> List[str]:
    """The user's most relevant memories: keyword overlap first, then recency."""
    if not user_id:
        return []
    rows = db.scalars(select(ChatMemory).where(ChatMemory.user_id == user_id)).all()
    if not rows:
        return []
    from modules.chatbot.src.knowledge import _analyze
    q = set(_analyze(query))
    scored = sorted(rows, key=lambda m: (len(q & set(_analyze(m.text))), m.kind == "preference",
                                         m.created_at), reverse=True)[:k]
    now = datetime.now(timezone.utc)
    for m in scored:
        m.hits += 1
        m.last_used_at = now
    return [m.text for m in scored]


def all_memories(db: Session, user_id: str) -> List[dict]:
    rows = db.scalars(select(ChatMemory).where(ChatMemory.user_id == user_id).order_by(ChatMemory.created_at.desc())).all()
    return [{"id": m.id, "kind": m.kind, "text": m.text} for m in rows]


def forget_all(db: Session, user_id: str) -> int:
    return db.execute(delete(ChatMemory).where(ChatMemory.user_id == user_id)).rowcount or 0
