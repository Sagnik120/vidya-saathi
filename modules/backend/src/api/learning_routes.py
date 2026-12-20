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
