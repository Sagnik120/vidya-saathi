"""What a student should do next, and why: mistake review, course map, study plan.

Deterministic arithmetic, no language model, so every number is testable and the
app keeps working without an API key:

* **Mistake review.** Every wrong answer in a lesson with the misconception it
  revealed, the correct idea, and the exact place in the student's own material
  that clears it up (video second / notes / page), found by services/evidence.py.
* **Mastery with forgetting.** A topic's mastery is its last score, decaying
  towards a floor with a time constant that grows with every success (the
  spacing effect): ``floor + (p - floor) * exp(-days / tau)``,
  ``tau = 7 days * (1 + 0.7 * successes)``.
* **Course map.** The syllabus as a graph in learning order (topic -> next topic,
  chapter -> next chapter), every node coloured by that mastery.
* **Study plan.** Seven days of short tasks built from misconceptions first,
  then weak topics, then fading ones, then new ground, each with its reason.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.backend.src.db.models import DoubtThread, Interaction, Lesson, LessonNodeRow, TopicProgress, User
from modules.backend.src.services import curriculum, evidence

FLOOR = 0.10
TAU_DAYS = 7.0
TAU_GROWTH = 0.7
MASTERED = 0.80
WEAK = 0.50
FADING = 0.65          # a once-mastered topic below this is due for review
PLAN_DAYS = 7
TASKS_PER_DAY = 3
DAY = 86400.0


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def retention(days: float, successes: int) -> float:
    tau = TAU_DAYS * (1 + TAU_GROWTH * max(0, successes))
    return math.exp(-max(days, 0.0) / tau)


def decayed(p: float, days: float, successes: int) -> float:
    floor = min(p, FLOOR)
    return floor + (p - floor) * retention(days, successes)


def days_until(p: float, successes: int, threshold: float) -> Optional[float]:
    """Days from the last practice until decayed mastery drops below `threshold`."""
    floor = min(p, FLOOR)
    if p <= threshold or threshold <= floor:
        return None
    return -TAU_DAYS * (1 + TAU_GROWTH * successes) * math.log((threshold - floor) / (p - floor))


# ---------------------------------------------------------------------------
# Misconceptions
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _taxonomy() -> dict[str, str]:
    folder = Path(__file__).resolve().parents[3] / "ml_core" / "src" / "misconception" / "taxonomy"
    out: dict[str, str] = {}
    for f in folder.glob("*.json"):
        try:
            for item in json.loads(f.read_text(encoding="utf-8")).get("taxonomies", []):
                out[item["tag"]] = item.get("description", "")
        except (OSError, ValueError, KeyError):
            continue
    return out


def misconception(tag: Optional[str]) -> Optional[dict]:
    """A stored tag as something a student can read: {tag, label, description}."""
    if not tag or tag.lower() in ("none", "null", "correct", "no_misconception"):
        return None
    label = re.sub(r"[_\-]+", " ", tag).strip()
    return {"tag": tag, "label": label[:1].upper() + label[1:], "description": _taxonomy().get(tag, "")}


# ---------------------------------------------------------------------------
# Mistake review
# ---------------------------------------------------------------------------

def mistakes(db: Session, user: User, lesson: Lesson) -> dict:
    """Every answer that was not right, with what it revealed and where to fix it."""
    nodes = {n.node_id: n for n in lesson.nodes}
    rows = db.scalars(select(Interaction).where(Interaction.lesson_id == lesson.id,
                                                Interaction.correct.is_not(None))
                      .order_by(Interaction.asked_at)).all()
    items = []
    for i, r in enumerate(rows):
        if r.correct:
            continue
        node = nodes.get(r.node_id)
        concept = node.concept if node else r.node_id
        query = " ".join(x for x in [r.question_text, r.expected_concept, concept] if x)
        found = evidence.locate(db, user, query, lesson.id, r.node_id, limit=2, lessons=[lesson])
        later = any(x.correct and x.node_id == r.node_id for x in rows[i + 1:])
        items.append({
            "interaction_id": r.id, "node_id": r.node_id, "concept": concept,
            "question": r.question_text, "type": r.question_type, "options": r.options or [],
            "your_answer": r.raw_answer, "partial_credit": round(r.partial_credit or 0.0, 2),
            "correct_idea": r.expected_concept, "feedback": r.feedback_text,
            "misconception": misconception(r.misconception_tag),
            "sources": found["sources"] or ([found["nearest"]] if found.get("nearest") else []),
            "fixed_later": later,
            "asked_at": r.asked_at.isoformat() if r.asked_at else None,
        })
    tags = Counter(m["misconception"]["label"] for m in items if m["misconception"])
    return {
        "lesson_id": lesson.id, "title": lesson.title, "total": len(rows),
        "wrong": len(items), "fixed": sum(1 for m in items if m["fixed_later"]),
        "patterns": [{"label": k, "count": v} for k, v in tags.most_common(5)],
        "items": items,
    }


# ---------------------------------------------------------------------------
# Mastery per syllabus topic
# ---------------------------------------------------------------------------

def _topic_states(db: Session, user: User) -> dict[str, dict]:
    """topic id -> {p, current, successes, last, state} from progress rows and lesson answers."""
    rows = {r.topic_id: r for r in db.scalars(select(TopicProgress).where(TopicProgress.user_id == user.id)).all()}
    lessons = db.scalars(select(Lesson).where(Lesson.user_id == user.id, Lesson.syllabus_topic_id.is_not(None))).all()
    by_topic: dict[str, list[Lesson]] = defaultdict(list)
    for l in lessons:
        by_topic[l.syllabus_topic_id].append(l)
    answers = defaultdict(list)
    if lessons:
        ids = {l.id: l.syllabus_topic_id for l in lessons}
        for q in db.scalars(select(Interaction).where(Interaction.lesson_id.in_(list(ids)),
                                                      Interaction.correct.is_not(None))).all():
            answers[ids[q.lesson_id]].append(q)
    now = _now()
    out = {}
    for tid in set(rows) | set(by_topic):
        row = rows.get(tid)
        qs = answers.get(tid, [])
        successes = sum(1 for q in qs if q.correct)
        if qs:
            recent = sorted(qs, key=lambda q: _aware(q.answered_at or q.asked_at) or now)[-6:]
            p = sum(1.0 if q.correct else float(q.partial_credit or 0.0) for q in recent) / len(recent)
        elif row is not None and row.score is not None:
            p = float(row.score)
        elif row is not None and row.status == "completed":
            p = 0.7
        else:
            p = None
        stamps = [_aware(q.answered_at or q.asked_at) for q in qs] + \
                 [_aware(row.completed_at or row.started_at) if row else None]
        stamps = [s for s in stamps if s]
        last = max(stamps) if stamps else None
        days = (now - last).total_seconds() / DAY if last else 0.0
        current = decayed(p, days, successes) if p is not None else None
        if p is None:
            state = "started" if row else "new"
        elif current >= MASTERED:
            state = "mastered"
        elif p >= MASTERED and current < FADING:
            state = "fading"
        elif current < WEAK:
            state = "weak"
        else:
            state = "learning"
        due = days_until(p, successes, FADING) if p is not None else None
        out[tid] = {"p": round(p, 3) if p is not None else None, "mastery": round(current, 3) if current is not None else None,
                    "successes": successes, "answers": len(qs), "last": last.isoformat() if last else None,
                    "review_in_days": round(due - days, 1) if due is not None else None, "state": state,
                    "lesson_id": (sorted(by_topic[tid], key=lambda l: _aware(l.updated_at) or now)[-1].id
                                  if by_topic.get(tid) else (row.lesson_id if row else None))}
    return out


def _open_doubt_topics(db: Session, user: User) -> set[str]:
    return {d.syllabus_topic_id for d in db.scalars(select(DoubtThread).where(
        DoubtThread.student_id == user.id, DoubtThread.kind == "doubt", DoubtThread.status != "resolved",
        DoubtThread.syllabus_topic_id.is_not(None))).all()}


# ---------------------------------------------------------------------------
# Course map
# ---------------------------------------------------------------------------

def course_map(db: Session, user: User, subject: Optional[str] = None) -> dict:
    """One subject's syllabus as a graph in learning order, coloured by mastery."""
    b, g = curriculum.normalise(user.board, user.grade)
    if not b or not g:
        return {"configured": False, "subjects": [], "subject": None, "chapters": [], "nodes": [], "edges": []}
    subjects = curriculum.tree(b, g)
    names = [s["name"] for s in subjects]
    chosen = next((s for s in subjects if s["name"] == subject), subjects[0] if subjects else None)
    if chosen is None:
        return {"configured": True, "subjects": names, "subject": None, "chapters": [], "nodes": [], "edges": []}
    states = _topic_states(db, user)
    doubts = _open_doubt_topics(db, user)
    nodes, edges, chapters = [], [], []
    prev_last = None
    next_id = None
    for c in chosen["chapters"]:
        ids = []
        for i, t in enumerate(c["topics"]):
            s = states.get(t["id"], {"state": "new", "mastery": None})
            state = "doubt" if t["id"] in doubts and s["state"] != "mastered" else s["state"]
            if next_id is None and state in ("new", "started"):
                next_id = t["id"]
            nodes.append({"id": t["id"], "number": t["number"], "title": t["title"], "chapter_id": c["id"],
                          "chapter": c["title"], "state": state, "mastery": s.get("mastery"),
                          "review_in_days": s.get("review_in_days"), "lesson_id": s.get("lesson_id")})
            if i > 0:
                edges.append({"from": c["topics"][i - 1]["id"], "to": t["id"], "kind": "topic"})
            ids.append(t["id"])
        if prev_last and ids:
            edges.append({"from": prev_last, "to": ids[0], "kind": "chapter"})
        prev_last = ids[-1] if ids else prev_last
        known = [n["mastery"] for n in nodes if n["chapter_id"] == c["id"] and n["mastery"] is not None]
        chapters.append({"id": c["id"], "number": c["number"], "title": c["title"], "topics": ids,
                         "mastery": round(sum(known) / len(known), 3) if known else None})
    counts = Counter(n["state"] for n in nodes)
    return {"configured": True, "board": b, "grade": g, "subjects": names, "subject": chosen["name"],
            "chapters": chapters, "nodes": nodes, "edges": edges, "next": next_id, "counts": dict(counts)}


# ---------------------------------------------------------------------------
# Study plan
# ---------------------------------------------------------------------------

def _misconception_tasks(db: Session, user: User, limit: int = 4) -> list[dict]:
    rows = db.scalars(select(Interaction).join(Lesson, Lesson.id == Interaction.lesson_id)
                      .where(Lesson.user_id == user.id, Interaction.correct.is_(False),
                             Interaction.misconception_tag.is_not(None))
                      .order_by(Interaction.asked_at.desc()).limit(80)).all()
    by_tag: dict[str, list[Interaction]] = defaultdict(list)
    for r in rows:
        if misconception(r.misconception_tag):
            by_tag[r.misconception_tag].append(r)
    tasks = []
    for tag, items in sorted(by_tag.items(), key=lambda kv: -len(kv[1]))[:limit]:
        r = items[0]
        lesson = db.get(Lesson, r.lesson_id)
        node = next((n for n in lesson.nodes if n.node_id == r.node_id), None) if lesson else None
        concept = node.concept if node else r.node_id
        found = evidence.locate(db, user, f"{r.question_text} {r.expected_concept} {concept}",
                                r.lesson_id, r.node_id, limit=1, lessons=[lesson] if lesson else None)
        m = misconception(tag)
        tasks.append({"type": "fix", "title": f"Fix: {m['label']}", "minutes": 8,
                      "why": f"Showed up {len(items)}× in your answers on {concept}.",
                      "concept": concept, "misconception": m, "lesson_id": r.lesson_id,
                      "link": f"/report/{r.lesson_id}#mistakes", "source": (found["sources"] or [None])[0]})
    return tasks


def study_plan(db: Session, user: User) -> dict:
    states = _topic_states(db, user)
    index = {}
    b, g = curriculum.normalise(user.board, user.grade)
    if b and g:
        for s in curriculum.tree(b, g):
            for c in s["chapters"]:
                for t in c["topics"]:
                    index[t["id"]] = (s["name"], c["title"], t["title"])
    doubts = _open_doubt_topics(db, user)

    def topic_task(tid: str, kind: str, why: str, minutes: int) -> Optional[dict]:
        if tid not in index:
            return None
        subject, chapter, title = index[tid]
        st = states.get(tid, {})
        lesson_id = st.get("lesson_id")
        return {"type": kind, "title": title, "subject": subject, "chapter": chapter, "topic_id": tid,
                "minutes": minutes, "why": why, "mastery": st.get("mastery"), "lesson_id": lesson_id,
                "link": f"/review/{lesson_id}" if lesson_id and kind != "learn" else "/path"}

    fixes = _misconception_tasks(db, user)
    weak = sorted((t for t, s in states.items() if s["state"] == "weak"), key=lambda t: states[t]["mastery"] or 0)
    doubt = [t for t in doubts if t not in weak]
    fading = sorted((t for t, s in states.items() if s["state"] == "fading"),
                    key=lambda t: states[t]["review_in_days"] if states[t]["review_in_days"] is not None else 0)
    queue: list[dict] = list(fixes)
    for t in weak:
        m = states[t]["mastery"] or 0
        queue.append(topic_task(t, "revise", f"Mastery {round(m * 100)}% — below {round(WEAK * 100)}%.", 12))
    for t in doubt:
        queue.append(topic_task(t, "revise", "You still have an open doubt here.", 10))
    for t in fading:
        queue.append(topic_task(t, "review", "You knew this well, but it is fading — a quick review keeps it.", 6))
    # New ground: the next unstarted topic of each subject, in syllabus order.
    if b and g:
        for s in curriculum.tree(b, g):
            nxt = next((t["id"] for c in s["chapters"] for t in c["topics"]
                        if states.get(t["id"], {}).get("state", "new") in ("new", "started")), None)
            if nxt:
                queue.append(topic_task(nxt, "learn", f"Next new topic in {s['name']}.", 15))
    queue = [q for q in queue if q]

    days = []
    start = _now().date()
    pending = list(queue)
    for d in range(PLAN_DAYS):
        tasks = pending[:TASKS_PER_DAY]
        pending = pending[TASKS_PER_DAY:]
        # Spaced repetition: what was fixed or revised comes back for a quick check three days later.
        if d >= 3:
            for again in days[d - 3]["tasks"]:
                if again["type"] in ("fix", "revise") and len(tasks) < TASKS_PER_DAY + 1:
                    tasks.append({**again, "type": "recheck", "minutes": 5,
                                  "why": f"Spaced check: you worked on this {3} days ago."})
        days.append({"day": d + 1, "date": (start + timedelta(days=d)).isoformat(), "tasks": tasks,
                     "minutes": sum(t["minutes"] for t in tasks)})

    assessed = [s["mastery"] for s in states.values() if s["mastery"] is not None]
    return {
        "summary": {
            "topics_tracked": len(assessed),
            "mastered": sum(1 for s in states.values() if s["state"] == "mastered"),
            "weak": len(weak), "fading": len(fading), "misconceptions": len(fixes), "open_doubts": len(doubts),
            "avg_mastery": round(sum(assessed) / len(assessed), 3) if assessed else None,
        },
        "misconceptions": [{"label": f["misconception"]["label"], "description": f["misconception"]["description"],
                            "why": f["why"], "concept": f["concept"], "link": f["link"], "source": f["source"]}
                           for f in fixes],
        "days": days,
        "method": "Mistakes first, then weak topics, then fading ones (forgetting curve), then new topics; "
                  "anything fixed comes back for a spaced check 3 days later.",
    }
