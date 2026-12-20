"""Make the demo student's account feel lived-in, and the class around it busy.

For demo@vidyasaathi.in (CBSE Class 9) this adds:
  * finished lessons on real syllabus topics (Motion, Laws of Motion, Number
    Systems, Matter, French Revolution) with narration, notes, checkpoint answers
    (some wrong, with the misconception) -> course map colours, progress, mistake
    review, and lesson moments Ask Saathi can cite and open as a transcript;
  * classmates' attempts on every published class test -> full leaderboards
    (the demo student's own tests are left untaken, to take live);
  * a chat with the Science teacher, a doubt a teacher answered, notifications,
    and Practice Lab game scores.

No language model is called. Additive and idempotent: run it again and it only
fills what is missing. Classmates come from the demo school
(scripts/seed_demo_data.py); without it the leaderboards stay empty.

    python scripts/seed_demo_student.py
"""
from __future__ import annotations

import argparse
import hashlib
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import select  # noqa: E402

from modules.backend.src.db.base import SessionLocal, init_db  # noqa: E402
from modules.backend.src.db.models import (  # noqa: E402
    ClassTest, DoubtMessage, DoubtThread, GameScore, Interaction, Lesson, LessonNodeRow, Notification, ReportRow,
    TestAttempt, TopicProgress, User,
)
from modules.backend.src.services import curriculum  # noqa: E402

R = random.Random(7)
NOW = datetime.now(timezone.utc)

# subject, chapter, topic, days ago, [(concept, narration, key points, example, [(question, answer given, correct, misconception)])]
LESSONS = [
    ("Science", "Motion", "Distance and displacement", 9, [
        ("Distance and displacement",
         "Today we learn how to describe where something has moved. Distance is the total length of the path an object travels, "
         "and it has no direction. Displacement is the shortest straight-line distance from the starting point to the final "
         "point, together with the direction. If you walk three metres east and then three metres back west, you covered six "
         "metres of distance, but your displacement is zero because you are back where you started.",
         ["Distance is the total path length and has no direction.", "Displacement is the shortest distance from start to end, with direction.",
          "Displacement can be zero even when distance is not."],
         "Walk 3 m east and 3 m back: distance 6 m, displacement 0 m.",
         [("A runner completes one full lap of a circular track. What is the displacement?", "The length of the track", False, "concept_reversal"),
          ("Which quantity has direction: distance or displacement?", "Displacement", True, None)]),
        ("Speed and velocity",
         "Speed tells us how fast something moves: the distance covered per unit time. Velocity is speed in a given direction, "
         "so velocity is a vector quantity. Two cars can have the same speed but different velocities if they travel in "
         "different directions. Average speed is total distance divided by total time.",
         ["Speed = distance / time.", "Velocity is speed with direction, a vector.", "Average speed is total distance divided by total time."],
         "A bus covers 120 km in 3 hours: average speed 40 km/h.",
         [("A car covers 150 km in 3 hours. Its average speed?", "50 km/h", True, None),
          ("Is speed a vector?", "Yes", False, "concept_reversal")]),
    ]),
    ("Science", "Force and Laws of Motion", "Newton's first law", 6, [
        ("Balanced and unbalanced forces",
         "A force is a push or a pull. When equal forces act on an object in opposite directions they balance, and the object's "
         "state of motion does not change. An unbalanced force changes the speed or the direction of motion, which means it "
         "produces an acceleration. Friction is a force that opposes motion between surfaces in contact.",
         ["Balanced forces do not change the state of motion.", "An unbalanced force causes acceleration.", "Friction opposes motion."],
         "In a tug of war with equal pulls, the rope does not move.",
         [("Balanced forces acting on a moving ball will", "Stop it", False, "concept_reversal"),
          ("What does an unbalanced force produce?", "Acceleration", True, None)]),
        ("Newton's first law and inertia",
         "Newton's first law says an object stays at rest, or keeps moving in a straight line at constant speed, unless an "
         "unbalanced force acts on it. This tendency to resist a change in motion is called inertia. The more mass an object "
         "has, the more inertia it has. That is why passengers lurch forward when a bus brakes suddenly.",
         ["An object keeps its state of motion unless an unbalanced force acts.", "Inertia is the resistance to change in motion.",
          "More mass means more inertia."],
         "Passengers fall forward when a bus stops suddenly.",
         [("Why do passengers fall forward when a bus brakes?", "Because of inertia", True, None),
          ("Which has more inertia: a cricket ball or a football of the same size?", "The football", False, "partial_recall")]),
    ]),
    ("Mathematics", "Number Systems", "Irrational numbers", 4, [
        ("Rational and irrational numbers",
         "A rational number can be written as p over q, where p and q are integers and q is not zero. Its decimal expansion "
         "either terminates or repeats. An irrational number cannot be written this way, and its decimal expansion never ends "
         "and never repeats. The square root of 2 and pi are irrational numbers.",
         ["Rational: p/q with q ≠ 0; decimals terminate or repeat.", "Irrational: non-terminating, non-repeating decimals.",
          "√2 and π are irrational."],
         "1/3 = 0.333… repeats, so it is rational; √2 = 1.41421… never repeats.",
         [("Is 22/7 rational or irrational?", "Irrational", False, "concept_reversal"),
          ("Is √2 rational?", "No", True, None)]),
    ]),
    ("Science", "Matter in Our Surroundings", "Evaporation", 2, [
        ("Evaporation",
         "Evaporation is the change of a liquid into vapour at any temperature below its boiling point. It happens at the "
         "surface. Evaporation increases with higher temperature, a larger surface area, lower humidity and faster wind. "
         "Evaporation causes cooling, which is why we feel cool after sweating.",
         ["Evaporation happens below the boiling point, at the surface.", "Higher temperature, more surface area, less humidity and wind speed it up.",
          "Evaporation causes cooling."],
         "Clothes dry faster on a sunny, windy day.",
         [("Does higher humidity increase evaporation?", "Yes", False, "concept_reversal"),
          ("Why do we feel cool after sweating?", "Evaporation causes cooling", True, None)]),
    ]),
]

CHAT = [
    ("student", "Sir, I keep mixing up distance and displacement in numericals."),
    ("teacher", "Good that you asked! Displacement only cares where you start and finish. Draw an arrow from start to end: that arrow is the displacement."),
    ("student", "So for a full lap of a circular track the displacement is zero?"),
    ("teacher", "Exactly. Try the 'Motion: speed, velocity and acceleration' test this week, it has two questions on this."),
]


def find_topic(subject: str, chapter: str, topic: str):
    for s in curriculum.tree("CBSE", "9"):
        if s["name"] != subject:
            continue
        for c in s["chapters"]:
            if c["title"] == chapter:
                for t in c["topics"]:
                    if t["title"] == topic:
                        return s, c, t
    return None


def ago(days: float = 0, hours: float = 0) -> datetime:
    return NOW - timedelta(days=days, hours=hours)


def grade_q(q: dict, picked: list[int]) -> float:
    from modules.backend.src.api.test_routes import _grade, _norm

    return _grade(_norm(q), picked)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--email", default="demo@vidyasaathi.in")
    args = ap.parse_args()
    init_db()
    with SessionLocal() as db:
        me = db.scalars(select(User).where(User.email == args.email)).first()
        if me is None:
            sys.exit(f"No user {args.email}. Start the server once so demo accounts are seeded.")
        board, grade = curriculum.normalise(me.board or "CBSE", me.grade or "9")
        done = {"lessons": 0, "attempts": 0, "chat": 0, "games": 0}

        # 1. The demo student's lesson history.
        for subject, chapter, topic, days, nodes in LESSONS:
            found = find_topic(subject, chapter, topic)
            if not found:
                continue
            _, ch, tp = found
            if db.scalars(select(Lesson.id).where(Lesson.user_id == me.id, Lesson.syllabus_topic_id == tp["id"])).first():
                continue
            started = ago(days, R.uniform(1, 6))
            lesson = Lesson(user_id=me.id, title=tp["title"], source="topic", topic=tp["title"], syllabus_topic_id=tp["id"],
                            level="intermediate", language="en", status="completed", fsm_state="COMPLETE",
                            started_at=started, completed_at=started + timedelta(minutes=14),
                            total_watch_sec=R.randint(500, 900), created_at=started)
            db.add(lesson)
            db.flush()
            right = total = 0
            for pos, (concept, script, points, example, checks) in enumerate(nodes):
                node_id = f"n{pos + 1}"
                ok_share = sum(1 for c in checks if c[2]) / len(checks)
                db.add(LessonNodeRow(lesson_id=lesson.id, node_id=node_id, position=pos, concept=concept, status="mastered" if ok_share == 1 else "completed",
                                     script_text=script, duration_sec=round(len(script.split()) / 2.4, 1),
                                     video_url=f"/api/v1/lessons/{lesson.id}/nodes/{node_id}/video",
                                     notes_json={"key_points": points, "example": example}, attempts=len(checks),
                                     mastery_score=round(ok_share, 2), first_seen_at=started))
                for q, given, ok, tag in checks:
                    total += 1
                    right += ok
                    db.add(Interaction(lesson_id=lesson.id, node_id=node_id, question_text=q, question_type="short_answer",
                                       expected_concept=concept, raw_answer=given, response_time_sec=round(R.uniform(8, 40), 1),
                                       correct=ok, partial_credit=1.0 if ok else 0.0, confidence=round(R.uniform(0.6, 0.95), 2),
                                       misconception_tag=tag, adaptation_action="advance" if ok else "reexplain",
                                       asked_at=started, answered_at=started + timedelta(seconds=30)))
            score = right / total if total else 0
            db.add(ReportRow(lesson_id=lesson.id, user_id=me.id, score_pct=round(score * 100, 1),
                             strong_areas=[tp["title"]] if score >= 0.6 else [], weak_areas=[] if score >= 0.6 else [tp["title"]],
                             narrative_feedback=f"You worked through {tp['title']} and answered {right} of {total} checkpoints.",
                             created_at=lesson.completed_at))
            db.add(TopicProgress(user_id=me.id, topic_id=tp["id"], board=board, grade=grade, subject=subject, chapter_id=ch["id"],
                                 status="completed", lesson_id=lesson.id, score=round(score, 2), started_at=started,
                                 completed_at=lesson.completed_at))
            done["lessons"] += 1

        # 2. Classmates on every published class test (the demo student's own are left to take live).
        mates = [u for u in db.scalars(select(User).where(User.role == "student", User.id != me.id)).all()
                 if curriculum.normalise(u.board, u.grade) == (board, grade)]
        tests = db.scalars(select(ClassTest).where(ClassTest.board == board, ClassTest.grade == grade, ClassTest.published.is_(True))).all()
        for t in tests:
            taken = set(db.scalars(select(TestAttempt.student_id).where(TestAttempt.test_id == t.id)).all())
            for u in mates:
                if u.id in taken or int(hashlib.md5(f"{u.id}{t.id}".encode()).hexdigest()[:4], 16) % 10 >= 8:
                    continue
                skill = 0.35 + (int(u.id[:6], 16) % 60) / 100
                answers, score, max_score = {}, 0.0, 0.0
                for i, q in enumerate(t.questions):
                    qid = str(q.get("id") or f"q{i}")
                    correct = q.get("answer") or [0]
                    correct = [correct] if isinstance(correct, int) else list(correct)
                    n_opts = max(2, len(q.get("options") or []))
                    pick = correct if R.random() < skill else [R.choice([k for k in range(n_opts) if k not in correct] or [0])]
                    answers[qid] = pick
                    score += grade_q(q, pick)
                    max_score += float(q.get("marks", q.get("points", 1)) or 1)
                db.add(TestAttempt(test_id=t.id, student_id=u.id, answers=answers, score=round(score, 2), max_score=max_score,
                                   time_taken_sec=R.randint(180, t.duration_min * 60), submitted_at=ago(R.uniform(0.1, 3))))
                done["attempts"] += 1

        # 3. A real conversation with the Science teacher, and a doubt a teacher answered.
        sci = db.scalars(select(User).where(User.email == "science.teacher@vidyasaathi.in")).first()
        maths = db.scalars(select(User).where(User.email == "teacher@vidyasaathi.in")).first()
        if sci and not db.scalars(select(DoubtThread.id).where(DoubtThread.kind == "chat", DoubtThread.student_id == me.id,
                                                               DoubtThread.teacher_id == sci.id)).first():
            chat = DoubtThread(student_id=me.id, teacher_id=sci.id, kind="chat", status="answered", topic=f"Chat with {sci.full_name}",
                               board=board, grade=grade, subject="Science", created_at=ago(3))
            db.add(chat)
            db.flush()
            for i, (role, body) in enumerate(CHAT):
                db.add(DoubtMessage(thread_id=chat.id, sender_id=me.id if role == "student" else sci.id, role=role, body=body,
                                    created_at=ago(3, -i * 0.4)))
            done["chat"] += 1
        if maths and not db.scalars(select(DoubtThread.id).where(DoubtThread.student_id == me.id, DoubtThread.kind == "doubt",
                                                                 DoubtThread.teacher_id == maths.id)).first():
            q = "Why is √2 irrational? I don't get the proof by contradiction."
            th = DoubtThread(student_id=me.id, teacher_id=maths.id, kind="doubt", subject="Mathematics", chapter="Number Systems",
                             topic="Irrational numbers", question=q, board=board, grade=grade, status="answered", ai_attempts=3,
                             escalated_at=ago(2), created_at=ago(2, 1))
            db.add(th)
            db.flush()
            db.add(DoubtMessage(thread_id=th.id, sender_id=me.id, role="student", body=q, created_at=ago(2, 1)))
            db.add(DoubtMessage(thread_id=th.id, role="system", body=f"Sent to {maths.full_name} as you asked.", created_at=ago(2)))
            db.add(DoubtMessage(thread_id=th.id, sender_id=maths.id, role="teacher", kind="text", created_at=ago(1, 20),
                                body="Assume √2 = p/q in lowest terms. Then 2q² = p², so p is even; write p = 2k. Then q² = 2k², so q is even too. "
                                     "Both even contradicts 'lowest terms' — so √2 can't be rational. Try the same steps for √3!"))
            db.add(Notification(user_id=me.id, kind="reply", title=f"{maths.full_name} replied", body="Irrational numbers",
                                link=f"/doubts?thread={th.id}", created_at=ago(1, 20)))
            done["chat"] += 1

        # 4. Practice Lab scores.
        if not db.scalars(select(GameScore.id).where(GameScore.user_id == me.id)).first():
            for subject, game, c, total, days in [("Science", "quiz", 8, 10, 5), ("Mathematics", "speed", 7, 10, 3),
                                                  ("Science", "match", 9, 10, 1), ("Mathematics", "quiz", 6, 8, 0.5)]:
                db.add(GameScore(user_id=me.id, board=board, grade=grade, subject=subject, topic="practice", game=game,
                                 correct=c, total=total, points=c * 10, stars=min(3, c * 3 // total), created_at=ago(days)))
                done["games"] += 1
        db.commit()
        print(f"Demo student ready ({me.email}): {done['lessons']} lessons, {done['chat']} teacher conversations, "
              f"{done['games']} game scores; {done['attempts']} classmate test attempts across {len(tests)} tests ({len(mates)} classmates).")


if __name__ == "__main__":
    main()
