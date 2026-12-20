"""Learning insight endpoints: proof finder, mistake review, course map, study plan."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from modules.backend.src.db.base import get_db
from modules.backend.src.db.models import Lesson, User
from modules.backend.src.deps import get_current_user
from modules.backend.src.services import evidence, learning

router = APIRouter(tags=["learning"])


def _own_lesson(db: Session, lesson_id: str, user: User) -> Lesson:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or lesson.user_id != user.id:
        raise HTTPException(status_code=404, detail="Lesson not found.")
    return lesson


@router.get("/learning/find")
def find(q: str = Query(min_length=2, max_length=500), lesson_id: Optional[str] = None,
         user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    """Where your own material covers a question: video second, notes, page."""
    if lesson_id:
        _own_lesson(db, lesson_id, user)
    return evidence.locate(db, user, q, lesson_id, limit=4)


@router.get("/lessons/{lesson_id}/mistakes")
def mistakes(lesson_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    return learning.mistakes(db, user, _own_lesson(db, lesson_id, user))


@router.get("/learning/map")
def course_map(subject: Optional[str] = Query(default=None, max_length=60),
               user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    return learning.course_map(db, user, subject)


@router.get("/learning/plan")
def plan(user: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    return learning.study_plan(db, user)


@router.get("/learning/transcript")
def lesson_transcript(lesson_id: str, node_id: str, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db, scope="function")):
    """What was said in one lesson video, line by line with the second of each line.

    From the captions when the video was rendered with them; otherwise from the
    narration script, each sentence placed by its share of the video length
    (approx). Lets a cited moment open as readable text even when the video
    file is not available."""
    import re as _re
    from pathlib import Path as _Path

    lesson = _own_lesson(db, lesson_id, user)
    node = next((n for n in lesson.nodes if n.node_id == node_id), None)
    if node is None:
        raise HTTPException(status_code=404, detail="Lesson part not found.")
    cues, approx = [], False
    path = evidence._caption_file(lesson.id, node.node_id)
    if path is not None:
        try:
            cues = [{"t": round(a, 1), "end": round(b, 1), "text": t}
                    for a, b, t in evidence.parse_vtt(path.read_text(encoding="utf-8", errors="ignore"))]
        except OSError:
            cues = []
    if not cues:
        script = (node.script_text or "").strip()
        sentences = [x.strip() for x in _re.split(r"(?<=[.!?।])\s+", script) if x.strip()]
        duration = float(node.duration_sec or 0) or max(20.0, len(script.split()) / 2.5)
        total, pos = max(1, len(script)), 0
        for sentence in sentences:
            at = script.find(sentence, pos)
            pos = at if at >= 0 else pos
            cues.append({"t": round(duration * pos / total, 1), "end": None, "text": sentence})
        for i, c in enumerate(cues):
            c["end"] = cues[i + 1]["t"] if i + 1 < len(cues) else round(duration, 1)
        approx = True
    has_video = bool(node.video_path and _Path(node.video_path).exists())
    notes = node.notes_json or {}
    return {"lesson_id": lesson.id, "lesson_title": lesson.title, "node_id": node.node_id, "concept": node.concept,
            "cues": cues, "approx": approx, "has_video": has_video,
            "key_points": list(notes.get("key_points") or [])[:6], "example": notes.get("example")}
