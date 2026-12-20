"""My Library: the student's own study sources (YouTube lectures, slides, textbooks, notes)."""
import mimetypes
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from modules.backend.src.db.base import get_db
from modules.backend.src.db.models import StudySource, User
from modules.backend.src.deps import get_current_user
from modules.backend.src.services import evidence, library

router = APIRouter(prefix="/library", tags=["library"])


def _own(db: Session, source_id: str, user: User) -> StudySource:
    src = db.get(StudySource, source_id)
    if src is None or src.user_id != user.id:
        raise HTTPException(status_code=404, detail="Source not found.")
    return src


def _guard_text(db: Session, user: User, text: str) -> None:
    """Titles and typed notes go through the same guardrails as anything a student types."""
    from modules.backend.src.services import safety_service

    decision = safety_service.guard(db, user, text[:4000], "learner_message")
    if decision is not None:
        db.commit()
        raise HTTPException(status_code=422, detail=decision.message("en"))


@router.get("")
def list_sources(user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    rows = library.sources_for(db, user)
    counts = {k: sum(1 for r in rows if r.kind == k) for k in library.KINDS}
    return {"sources": [library.out(r) for r in rows], "counts": counts, "max": library.MAX_SOURCES}


@router.get("/{source_id}")
def get_source(source_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    return library.out(_own(db, source_id, user), with_passages=True)


class YouTubeIn(BaseModel):
    url: str = Field(min_length=5, max_length=600)
    transcript: str = Field(default="", max_length=400_000)
    title: str = Field(default="", max_length=300)
    subject: Optional[str] = Field(default=None, max_length=60)
    chapter: Optional[str] = Field(default=None, max_length=300)


@router.post("/youtube")
def add_youtube(payload: YouTubeIn, user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    if payload.title:
        _guard_text(db, user, payload.title)
    try:
        src = library.add_youtube(db, user, payload.url, payload.transcript, payload.title, payload.subject, payload.chapter)
    except library.LibraryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return library.out(src)


class NotesIn(BaseModel):
    title: str = Field(default="My notes", max_length=300)
    text: str = Field(min_length=20, max_length=200_000)
    subject: Optional[str] = Field(default=None, max_length=60)
    chapter: Optional[str] = Field(default=None, max_length=300)


@router.post("/notes")
def add_notes(payload: NotesIn, user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    _guard_text(db, user, f"{payload.title}\n{payload.text[:3000]}")
    try:
        src = library.add_text(db, user, payload.title, payload.text, payload.subject, payload.chapter)
    except library.LibraryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return library.out(src)


@router.post("/file")
async def add_file(file: UploadFile = File(...), kind: Optional[Literal["slides", "textbook", "notes"]] = Form(default=None),
                   title: str = Form(default="", max_length=300), subject: Optional[str] = Form(default=None),
                   chapter: Optional[str] = Form(default=None),
                   user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    data = await file.read(library.FILE_MAX + 1)
    try:
        src = library.add_file(db, user, file.filename or "file", data, kind, title, subject, chapter)
    except library.LibraryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return library.out(src)


@router.delete("/{source_id}")
def delete_source(source_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    library.remove(db, _own(db, source_id, user))
    return {"ok": True}


@router.get("/{source_id}/file")
def source_file(source_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    """The original file, so a citation can open it at the cited page."""
    src = _own(db, source_id, user)
    if not src.file_path or not Path(src.file_path).exists():
        raise HTTPException(status_code=404, detail="This source has no file.")
    media = mimetypes.guess_type(src.filename or src.file_path)[0] or "application/octet-stream"
    return FileResponse(src.file_path, media_type=media, filename=src.filename,
                        content_disposition_type="inline")


@router.get("/search/find")
def search(q: str = Query(min_length=2, max_length=500), source_id: Optional[list[str]] = Query(default=None),
           lessons: bool = True, user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    """Where your lessons and library say this: a citable list, best first."""
    return evidence.locate(db, user, q, limit=6, source_ids=source_id, include_lessons=lessons)
