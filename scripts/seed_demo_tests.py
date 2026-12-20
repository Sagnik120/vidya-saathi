"""Create ready-to-demo class tests from the demo teachers (CBSE Class 9 by default).

Real questions with topics, MCQ and MSQ, each test made by the demo teacher of its
subject, so the student sees them under Tests and the teacher sees results on
their desk. Safe to re-run: a test whose title already exists for the class is kept.

    python scripts/seed_demo_tests.py
    python scripts/seed_demo_tests.py --board CBSE --grade 9
    python scripts/seed_demo_tests.py --hide-placeholder   # unpublish old "<Subject> — weekly check" filler tests
"""
from __future__ import annotations

import argparse
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import select  # noqa: E402

from modules.backend.src.db.base import SessionLocal, init_db  # noqa: E402
from modules.backend.src.db.models import ClassTest, User  # noqa: E402

# (teacher email, subject, title, minutes, due in days, [(text, options, answer indexes, topic)])
TESTS = [
    ("science.teacher@vidyasaathi.in", "Science", "Laws of Motion: quick check", 10, 5, [
        ("Which law of motion gives the relation F = m a?", ["First law", "Second law", "Third law", "Law of gravitation"], [1], "Second law of motion"),
        ("The tendency of an object to resist a change in its state of motion is called", ["Momentum", "Friction", "Inertia", "Acceleration"], [2], "Inertia and mass"),
        ("What is the SI unit of momentum?", ["kg m/s", "newton", "m/s²", "joule"], [0], "Momentum"),
        ("A gun recoils when a bullet is fired. This is explained by", ["First law", "Second law", "Third law", "Law of inertia"], [2], "Third law of motion"),
        ("Balanced forces acting on an object", ["Change its speed", "Do not change its state of motion", "Always stop it", "Change its direction"], [1], "Balanced and unbalanced forces"),
    ]),
    ("science.teacher@vidyasaathi.in", "Science", "Motion: speed, velocity and acceleration", 12, 7, [
        ("A car covers 120 km in 2 hours. Its average speed is", ["40 km/h", "60 km/h", "120 km/h", "240 km/h"], [1], "Speed"),
        ("Which of these are vector quantities? (choose all)", ["Speed", "Velocity", "Displacement", "Distance"], [1, 2], "Distance and displacement"),
        ("A body moving in a circle at constant speed has", ["Zero acceleration", "Changing velocity", "Constant velocity", "No displacement ever"], [1], "Uniform circular motion"),
        ("The slope of a distance–time graph gives", ["Acceleration", "Speed", "Displacement", "Force"], [1], "Graphs of motion"),
        ("SI unit of acceleration is", ["m/s", "m/s²", "m²/s", "km/h"], [1], "Acceleration"),
    ]),
    ("science.teacher@vidyasaathi.in", "Science", "Matter in Our Surroundings", 10, 9, [
        ("The change of a solid directly into vapour is called", ["Evaporation", "Sublimation", "Condensation", "Fusion"], [1], "Change of state"),
        ("Evaporation increases with (choose all)", ["Higher temperature", "Higher humidity", "Larger surface area", "Faster wind"], [0, 2, 3], "Evaporation"),
        ("The melting point of ice is", ["273 K", "373 K", "0 K", "100 K"], [0], "Kelvin scale"),
        ("Particles of matter are held together by", ["Force of attraction", "Gravity only", "Magnetism", "Friction"], [0], "Particles of matter"),
    ]),
    ("teacher@vidyasaathi.in", "Mathematics", "Number Systems: quick check", 10, 4, [
        ("Which of these is irrational?", ["√16", "22/7", "√2", "0.25"], [2], "Irrational numbers"),
        ("The decimal expansion of 1/3 is", ["Terminating", "Non-terminating repeating", "Non-terminating non-repeating", "Zero"], [1], "Decimal expansions"),
        ("(√3 + √2)(√3 − √2) equals", ["1", "5", "√6", "0"], [0], "Operations on real numbers"),
        ("Which are rational numbers? (choose all)", ["0", "−7/3", "π", "1.5"], [0, 1, 3], "Rational numbers"),
        ("Rationalising 1/√7 gives", ["√7/7", "7/√7", "√7", "1/7"], [0], "Rationalising the denominator"),
    ]),
    ("teacher@vidyasaathi.in", "Mathematics", "Polynomials practice", 15, 8, [
        ("The degree of 5x³ + 4x² + 7 is", ["2", "3", "5", "7"], [1], "Degree of a polynomial"),
        ("If p(x) = x² − 4, then p(2) is", ["0", "4", "−4", "8"], [0], "Value of a polynomial"),
        ("x − 1 is a factor of", ["x² + 1", "x² − 1", "x² + x + 1", "x + 1"], [1], "Factor theorem"),
        ("(a + b)² equals", ["a² + b²", "a² + 2ab + b²", "a² − 2ab + b²", "2a + 2b"], [1], "Algebraic identities"),
    ]),
    ("sst.teacher@vidyasaathi.in", "Social Science", "The French Revolution", 10, 6, [
        ("The French Revolution began in", ["1689", "1789", "1848", "1917"], [1], "Outbreak of the revolution"),
        ("The storming of which prison marked its start?", ["Tower of London", "Bastille", "Alcatraz", "Versailles"], [1], "Outbreak of the revolution"),
        ("Which ideas did the revolution spread? (choose all)", ["Liberty", "Equality", "Divine right of kings", "Fraternity"], [0, 1, 3], "Ideals of the revolution"),
        ("The tax paid directly to the Church was called", ["Taille", "Tithe", "Livre", "Subsistence"], [1], "French society"),
    ]),
    ("english.teacher@vidyasaathi.in", "English", "Grammar: tenses", 8, 6, [
        ("She ___ to school every day.", ["go", "goes", "going", "gone"], [1], "Simple present"),
        ("By next year, they ___ the bridge.", ["will build", "will have built", "built", "are building"], [1], "Future perfect"),
        ("I ___ my homework when the lights went out.", ["was doing", "did", "have done", "do"], [0], "Past continuous"),
        ("Which sentences are in the present perfect? (choose all)", ["I have eaten.", "She has left.", "He ate.", "They are eating."], [0, 1], "Present perfect"),
    ]),
]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", default="CBSE")
    ap.add_argument("--grade", default="9")
    ap.add_argument("--hide-placeholder", action="store_true", help='unpublish old filler tests ("<Subject> — weekly check")')
    args = ap.parse_args()
    init_db()
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        made = 0
        for email, subject, title, minutes, due_days, questions in TESTS:
            teacher = db.scalars(select(User).where(User.email == email)).first() or \
                db.scalars(select(User).where(User.role.in_(("teacher", "admin")))).first()
            if teacher is None:
                sys.exit("No teacher account found. Start the server once so the demo teachers are seeded.")
            if db.scalars(select(ClassTest).where(ClassTest.title == title, ClassTest.board == args.board,
                                                  ClassTest.grade == args.grade)).first():
                print(f"  have  {subject:15s} {title}")
                continue
            db.add(ClassTest(
                teacher_id=teacher.id, board=args.board, grade=args.grade, subject=subject, title=title,
                duration_min=minutes, due_at=now + timedelta(days=due_days), published=True,
                questions=[{"id": uuid.uuid4().hex[:10], "text": text, "type": "msq" if len(ans) > 1 else "mcq",
                            "options": opts, "answer": sorted(ans), "topic": topic, "marks": 1}
                           for text, opts, ans, topic in questions]))
            made += 1
            print(f"  added {subject:15s} {title}  ({len(questions)} questions, by {teacher.full_name})")
        hidden = 0
        if args.hide_placeholder:
            for t in db.scalars(select(ClassTest).where(ClassTest.title.like("% — weekly check"))).all():
                if t.questions and all(str(q.get("text", "")).startswith(f"{t.subject} question") for q in t.questions):
                    t.published = False
                    hidden += 1
        db.commit()
        print(f"Done: {made} new test(s) for {args.board} Class {args.grade}" + (f", {hidden} filler test(s) hidden." if args.hide_placeholder else "."))


if __name__ == "__main__":
    main()
