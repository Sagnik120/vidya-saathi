"""Stock the demo student's library for the "Ask Saathi" demo.

Adds to demo@vidyasaathi.in (CBSE Class 9):
  * two real YouTube lectures on Newton's laws, with their real timestamped
    transcripts (fetched once, then cached in data/demo_library/ so the demo
    also works offline),
  * a textbook PDF and the teacher's slide deck on "Force and Laws of Motion"
    (original demo content, generated here),
  * typed class notes,
  * a Science class test, "Laws of Motion: quick check", so a wrong answer
    shows "revise the right answer here" with the video second / page / slide.

No language model is called. Safe to re-run: earlier demo sources are replaced.

    python scripts/seed_demo_library.py                 # uses DATABASE_URL from .env
    python scripts/seed_demo_library.py --offline       # never touch the network
    DATABASE_URL=sqlite:///data/demo.db python scripts/seed_demo_library.py
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import select  # noqa: E402

from modules.backend.src.db.base import SessionLocal, init_db  # noqa: E402
from modules.backend.src.db.models import ClassTest, StudySource, User  # noqa: E402
from modules.backend.src.services import library  # noqa: E402
from modules.backend.src.services.simple_pdf import make_pdf  # noqa: E402

CACHE = ROOT / "data" / "demo_library"

VIDEOS = [
    ("kKKM8Y-u7ds", "Newton's Laws: Crash Course Physics #5"),
    ("5-ZFOhHQS68", "Newton's first law of motion | Khan Academy"),
]

TEXTBOOK = [
    ["# Chapter 9 Force and Laws of Motion",
     "In everyday life we push, pull, hit and throw things. Each of these actions is a force. A force can make a "
     "stationary object move, stop a moving object, change its speed, change its direction of motion, or change its shape.",
     "# 9.1 Balanced and unbalanced forces",
     "When two equal forces act on an object in opposite directions, they cancel and the object does not move. Such forces "
     "are called balanced forces. Balanced forces do not change the state of rest or of uniform motion of an object.",
     "If the forces acting on an object do not cancel, the net force is called an unbalanced force. An unbalanced force "
     "acting on an object changes its speed or its direction of motion: it produces an acceleration.",
     "Friction is a force that opposes motion between two surfaces in contact. A rolling ball slows down and stops because "
     "friction from the ground acts against its motion."],
    ["# 9.2 First law of motion",
     "Galileo observed that a ball rolling down one incline climbs the opposite incline to almost the same height. He "
     "argued that if there were no friction, a ball on a level surface would keep moving forever.",
     "Newton stated the first law of motion: an object remains in a state of rest or of uniform motion in a straight line "
     "unless compelled to change that state by an applied unbalanced force.",
     "# 9.3 Inertia and mass",
     "The tendency of an object to resist a change in its state of rest or of uniform motion is called inertia. This is why "
     "the first law of motion is also known as the law of inertia.",
     "Passengers in a bus fall forward when the bus stops suddenly: their bodies tend to stay in motion because of inertia. "
     "The mass of an object is a measure of its inertia; a heavier object has more inertia and is harder to start or stop."],
    ["# 9.4 Second law of motion",
     "Momentum p of an object is the product of its mass m and velocity v: p = m v. Momentum has both direction and "
     "magnitude, and its SI unit is kilogram metre per second (kg m/s).",
     "The second law of motion states that the rate of change of momentum of an object is proportional to the applied "
     "unbalanced force in the direction of the force.",
     "From the second law, force equals mass times acceleration: F = m a. The SI unit of force is the newton (N). One newton "
     "is the force that gives a mass of 1 kg an acceleration of 1 m/s squared.",
     "A cricket player moves the hands backwards while catching a fast ball. This increases the time over which the ball's "
     "momentum changes, so the force on the hands is smaller."],
    ["# 9.5 Third law of motion",
     "The third law of motion states that to every action there is an equal and opposite reaction. Action and reaction "
     "always act on two different objects, so they never cancel each other.",
     "When a gun is fired it exerts a forward force on the bullet, and the bullet exerts an equal and opposite force on the "
     "gun. The gun recoils backwards.",
     "A rocket pushes hot gases backwards out of its nozzle; the gases push the rocket forward with an equal force. A swimmer "
     "pushes water backwards and the water pushes the swimmer forward.",
     "# Summary",
     "Balanced forces keep the state of motion unchanged. An unbalanced force causes acceleration. Inertia is resistance to "
     "change in motion and depends on mass. F = m a. Action and reaction are equal, opposite and act on different bodies."],
]

SLIDES = [
    ("Force and Laws of Motion", "Class 9 Science · Chapter 9. Today: balanced forces, inertia, F = m a, action and reaction."),
    ("What a force can do", "Start motion, stop motion, change speed, change direction, change shape."),
    ("Balanced vs unbalanced forces", "Balanced forces cancel: no change in motion. An unbalanced (net) force produces acceleration."),
    ("Newton's first law (law of inertia)", "An object stays at rest or in uniform straight-line motion unless an unbalanced force acts on it."),
    ("Inertia depends on mass", "More mass means more inertia. Example: it is harder to push a loaded trolley than an empty one."),
    ("Momentum", "Momentum p = m v. A vector quantity. SI unit: kg m/s."),
    ("Newton's second law", "Rate of change of momentum is proportional to the unbalanced force. F = m a. 1 N = 1 kg × 1 m/s²."),
    ("Newton's third law", "Every action has an equal and opposite reaction, acting on different bodies. Examples: gun recoil, rocket, swimming."),
]

NOTES = """# Laws of Motion: my quick notes
First law: no net force means no change in velocity. This is the law of inertia.
Second law: F = m a. Double the force and the acceleration doubles; double the mass and it halves.
Third law: forces come in pairs. The pair acts on different objects, so they do not cancel.

# Common mistakes
A moving object does not need a force to keep moving at constant velocity; friction is what slows it down.
Action and reaction do not cancel because they act on different bodies.
"""

TEST = {
    "title": "Laws of Motion: quick check",
    "questions": [
        ("Which law of motion gives the relation F = m a?", ["First law", "Second law", "Third law", "Law of gravitation"], [1], "Second law of motion"),
        ("The tendency of an object to resist a change in its state of motion is called", ["Momentum", "Friction", "Inertia", "Acceleration"], [2], "Inertia and mass"),
        ("What is the SI unit of momentum?", ["kg m/s", "newton", "m/s²", "joule"], [0], "Momentum"),
        ("A gun recoils when a bullet is fired. This is explained by", ["First law", "Second law", "Third law", "Law of inertia"], [2], "Third law of motion"),
        ("Balanced forces acting on an object", ["Change its speed", "Do not change its state of motion", "Always stop it", "Change its direction"], [1], "Balanced and unbalanced forces"),
    ],
}


def transcript(vid: str, offline: bool) -> list[tuple[float, float, str]]:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{vid}.json"
    if path.exists():
        return [tuple(c) for c in json.loads(path.read_text())]
    if offline:
        return []
    _, cues = library.fetch_youtube(vid)
    if cues:
        path.write_text(json.dumps(cues, ensure_ascii=False))
    return cues


def slides_pptx() -> bytes:
    from pptx import Presentation

    deck = Presentation()
    for title, body in SLIDES:
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.shapes.title.text = title
        slide.placeholders[1].text = body
    buf = io.BytesIO()
    deck.save(buf)
    return buf.getvalue()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--email", default="demo@vidyasaathi.in")
    ap.add_argument("--offline", action="store_true", help="use cached transcripts only")
    ap.add_argument("--no-test", action="store_true", help="don't create the Science class test")
    args = ap.parse_args()

    init_db()
    with SessionLocal() as db:
        student = db.scalars(select(User).where(User.email == args.email)).first()
        if student is None:
            sys.exit(f"No user {args.email}. Start the server once (it seeds demo accounts) or sign up first.")
        for old in db.scalars(select(StudySource).where(StudySource.user_id == student.id)).all():
            if (old.meta or {}).get("demo"):
                library.remove(db, old)
        db.flush()

        added = []
        for vid, title in VIDEOS:
            cues = transcript(vid, args.offline)
            if not cues:
                print(f"  skip  YouTube {vid}: no transcript (network off and nothing cached)")
                continue
            text = "\n".join(f"{int(a) // 60}:{int(a) % 60:02d} {t}" for a, _, t in cues)
            src = library.add_youtube(db, student, f"https://youtu.be/{vid}", text, title, "Science",
                                      "Force and Laws of Motion", fetch=False)
            src.meta = {**(src.meta or {}), "transcript": "fetched", "demo": True}
            added.append(src)
        for name, data, kind, title in [
            ("force_and_laws_of_motion_textbook.pdf", make_pdf(TEXTBOOK), "textbook", "Science Class 9 · Ch 9 Force and Laws of Motion"),
            ("laws_of_motion_class_slides.pptx", slides_pptx(), "slides", "Mr Rao's slides · Laws of Motion"),
        ]:
            src = library.add_file(db, student, name, data, kind, title, "Science", "Force and Laws of Motion")
            src.meta = {**(src.meta or {}), "demo": True}
            added.append(src)
        notes = library.add_text(db, student, "My notes · Laws of Motion", NOTES, "Science", "Force and Laws of Motion")
        notes.meta = {**(notes.meta or {}), "demo": True}
        added.append(notes)

        if not args.no_test:
            teacher = db.scalars(select(User).where(User.email == "science.teacher@vidyasaathi.in")).first() or \
                db.scalars(select(User).where(User.role.in_(("teacher", "admin")))).first()
            board, grade = (student.board or "CBSE"), (student.grade or "9")
            from modules.backend.src.services import curriculum

            board, grade = curriculum.normalise(board, grade)
            exists = db.scalars(select(ClassTest).where(ClassTest.title == TEST["title"], ClassTest.board == board,
                                                        ClassTest.grade == grade)).first()
            if teacher and not exists:
                db.add(ClassTest(teacher_id=teacher.id, board=board, grade=grade, subject="Science", title=TEST["title"],
                                 duration_min=10, questions=[
                                     {"id": f"lm{i}", "text": q, "type": "mcq", "options": o, "answer": a, "topic": t, "marks": 1}
                                     for i, (q, o, a, t) in enumerate(TEST["questions"], start=1)]))
                print(f"  test  '{TEST['title']}' for {board} Class {grade} (by {teacher.full_name})")
        db.commit()
        for s in added:
            print(f"  added {s.kind:8s} {s.title}  ({len(s.passages)} passages)")
        print(f"Library ready for {student.email}: {len(added)} sources.")


if __name__ == "__main__":
    main()
