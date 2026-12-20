"""The notification bell, and "Mor" — the website's friendly help bot."""
import json
import random
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from modules.backend.src.db.base import get_db
from modules.backend.src.db.models import Notification, User, utcnow
from modules.backend.src.deps import get_current_user, get_optional_user, help_chat_limit

router = APIRouter(tags=["notifications"])


@router.get("/notifications")
def notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id)
                      .order_by(Notification.created_at.desc()).limit(50)).all()
    unread = db.scalar(select(func.count()).select_from(Notification)
                       .where(Notification.user_id == user.id, Notification.read_at.is_(None))) or 0
    return {"unread": unread, "items": [
        {"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "link": n.link,
         "read": n.read_at is not None, "created_at": n.created_at.isoformat()} for n in rows]}


class ReadIn(BaseModel):
    ids: Optional[list[str]] = None  # None = mark all read


@router.post("/notifications/read")
def mark_read(payload: ReadIn, user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    q = update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))
    if payload.ids:
        q = q.where(Notification.id.in_(payload.ids))
    db.execute(q.values(read_at=utcnow()))
    return {"ok": True}


@router.delete("/notifications/{notification_id}")
def remove_notification(notification_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    """Remove one notification — only the owner's own."""
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(status_code=404, detail="Notification not found.")
    db.delete(n)
    return {"ok": True}


@router.delete("/notifications")
def clear_notifications(read_only: bool = True, user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    """Clear the bell: read ones by default, or everything with read_only=false."""
    q = delete(Notification).where(Notification.user_id == user.id)
    if read_only:
        q = q.where(Notification.read_at.is_not(None))
    removed = db.execute(q).rowcount or 0
    return {"removed": removed}


# --------------------------------------------------------------------------
# Mor the peacock: answers "where do I do what" for students, teachers, admins
# --------------------------------------------------------------------------

from modules.chatbot.src.faq import _FAQ, _GREETS, _JOKES  # noqa: E402


class HelpIn(BaseModel):
    message: str = Field(min_length=1, max_length=1500)
    lang: str = Field(default="en", max_length=10)
    page: Optional[str] = Field(default=None, max_length=200)
    conversation_id: Optional[str] = Field(default=None, max_length=64)


@router.post("/help/chat", dependencies=[Depends(help_chat_limit)])
def help_chat(payload: HelpIn, request: Request, user: Optional[User] = Depends(get_optional_user),
              db: Session = Depends(get_db, scope="function")):
    """Mor: a guarded RAG agent with short- and long-term memory (modules/chatbot)."""
    from modules.backend.src.deps import client_ip
    from modules.chatbot.src.service import respond

    return respond(db, user, client_ip(request), payload.message, payload.lang, payload.conversation_id)


@router.get("/help/memory")
def help_memory(user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    """What Mor remembers about me: transparent and erasable."""
    from modules.chatbot.src import memory
    return {"memories": memory.all_memories(db, user.id)}


@router.delete("/help/memory")
def help_forget(conversation_id: Optional[str] = None, user: User = Depends(get_current_user),
                db: Session = Depends(get_db, scope="function")):
    from modules.chatbot.src import memory
    removed = memory.forget_all(db, user.id)
    if conversation_id:
        memory.clear(db, conversation_id, user.id)
    return {"removed": removed}
