"""Proof-linked doubts, guarded doubt chat, mistake review, course map and study plan."""
from datetime import timedelta

import pytest
from sqlalchemy import select

from modules.backend.src.config import settings
from modules.backend.src.db.base import SessionLocal
from modules.backend.src.db.models import (
    DoubtMessage, Interaction, Lesson, LessonNodeRow, SafetyReview, TopicProgress, User, utcnow,
)
from modules.backend.src.security import create_access_token, hash_password
from modules.backend.src.services import curriculum, evidence, learning
from modules.guardrails.src import engine as engine_mod
from modules.guardrails.src import feedback
from modules.guardrails.src.engine import GuardrailEngine
from modules.guardrails.src.semantic import CategoryScore

API = "/api/v1"

CAPTIONS = """WEBVTT

00:00:00.000 --> 00:00:04.000
Today we learn about speed and velocity.

00:00:04.000 --> 00:00:09.500
Speed is how fast something moves, the distance covered per unit time.

00:00:09.500 --> 00:00:15.000
Velocity is speed in a given direction, so it is a vector quantity.

00:00:15.000 --> 00:00:21.000
Displacement is the shortest distance from the start to the end point, with direction.

00:00:21.000 --> 00:00:27.000
Distance is the total length of the path travelled, and it has no direction.
"""


class _Classifier:
    """Offline stand-in for the semantic classifier: only 'bomb' is harmful."""

    def available(self):
        return True

    def thresholds(self):
        return {"allow_below": 0.3, "block_above": 0.85}

    def score(self, text, window_words=60):
        p = 0.97 if "bomb" in text.lower() else 0.01
        cat = "weapons_explosives" if p > 0.5 else "abusive_language"
        return {cat: CategoryScore(cat, p, p, 0.0, "", text)}


@pytest.fixture(autouse=True)
def guarded(monkeypatch, tmp_path):
    monkeypatch.setenv("GUARDRAILS_ENABLED", "true")
    monkeypatch.setenv("GUARDRAILS_FEEDBACK_PATH", str(tmp_path / "learned.jsonl"))
    monkeypatch.setattr(feedback, "_cache", None)
    monkeypatch.setattr(engine_mod, "_ENGINE", GuardrailEngine(classifier=_Classifier(), judge=None))


def make_student(board="CBSE", grade="9") -> User:
    with SessionLocal() as db:
        u = User(email=f"s-{utcnow().timestamp()}@x.in", full_name="Asha", password_hash=hash_password("Passw0rd!x"),
                 is_verified=True, role="student", board=board, grade=grade)
        db.add(u)
        db.commit()
        db.refresh(u)
        return u


def hdr(u: User):
    return {"Authorization": f"Bearer {create_access_token(u.id, u.email, u.token_version)}"}


def motion_topic():
    return next(t for s in curriculum.tree("CBSE", "9") if s["name"] == "Science"
                for c in s["chapters"] if c["title"] == "Motion" for t in c["topics"])


def taught_lesson(student: User, with_captions: bool = True) -> tuple[str, str]:
    """A lesson with one taught node: script, notes, a video and (optionally) captions."""
    topic = motion_topic()
    with SessionLocal() as db:
        lesson = Lesson(user_id=student.id, title="Motion", topic="Motion", syllabus_topic_id=topic["id"],
                        status="completed")
        db.add(lesson)
        db.flush()
        db.add(LessonNodeRow(
            lesson_id=lesson.id, node_id="n1", position=0, concept="Distance and displacement", status="mastered",
            script_text=" ".join(line for line in CAPTIONS.splitlines() if line and "-->" not in line and line != "WEBVTT"),
            video_url=f"/api/v1/lessons/{lesson.id}/nodes/n1/video", duration_sec=27.0,
            notes_json={"key_points": ["Displacement has direction; distance does not."],
                        "example": "Walk 3 m east and 3 m back: distance 6 m, displacement 0 m."}))
        db.commit()
        lesson_id = lesson.id
    if with_captions:
        folder = settings.media_root / lesson_id
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "n1_abc.vtt").write_text(CAPTIONS, encoding="utf-8")
    return lesson_id, topic["id"]


# --------------------------------------------------------------------------
# Evidence (unit level)
# --------------------------------------------------------------------------

def test_vtt_parsing_and_clock():
    cues = evidence.parse_vtt(CAPTIONS)
    assert len(cues) == 5 and cues[3][0] == 15.0 and cues[3][2].startswith("Displacement")
    assert evidence.clock(75.4) == "1:15"


def test_invented_citations_are_dropped():
    sources = [{"id": "S1"}, {"id": "S2"}]
    text, cited = evidence.enforce_citations("Speed is distance per time [S2]. Velocity has direction [S7].", sources)
    assert cited == ["S2"] and "[S7]" not in text and text.endswith("direction.")


# --------------------------------------------------------------------------
# Doubts answered with proof
# --------------------------------------------------------------------------

def test_doubt_answer_points_to_the_second_of_the_video(client):
    s = make_student()
    lesson_id, _ = taught_lesson(s)
    t = client.post(f"{API}/doubts", json={"question": "What is the difference between distance and displacement?",
                                           "lesson_id": lesson_id, "node_id": "n1"}, headers=hdr(s)).json()
    ai = next(m for m in t["messages"] if m["role"] == "ai")
    meta = ai["meta"]
    assert meta["coverage"] == "covered" and meta["grounded"] is True
    video = next(x for x in meta["sources"] if x["kind"] == "video")
    assert video["lesson_id"] == lesson_id and video["node_id"] == "n1" and 9 <= video["t_start"] <= 21
    assert video["approx"] is False and "Video" in video["label"]
    assert "[S" in ai["body"]
    assert any(step["agent"] == "Finder" for step in meta["trace"])


def test_doubt_without_captions_estimates_the_moment(client):
    s = make_student()
    lesson_id, _ = taught_lesson(s, with_captions=False)
    t = client.post(f"{API}/doubts", json={"question": "Is velocity a vector quantity?", "lesson_id": lesson_id},
                    headers=hdr(s)).json()
    video = next(x for x in next(m for m in t["messages"] if m["role"] == "ai")["meta"]["sources"] if x["kind"] == "video")
    assert video["approx"] is True and video["t_start"] is not None


def test_off_material_doubt_is_marked_not_covered(client):
    s = make_student()
    lesson_id, _ = taught_lesson(s)
    t = client.post(f"{API}/doubts", json={"question": "Who painted the Mona Lisa portrait?", "lesson_id": lesson_id},
                    headers=hdr(s)).json()
    meta = next(m for m in t["messages"] if m["role"] == "ai")["meta"]
    assert meta["coverage"] == "not_covered" and meta["sources"] == [] and meta["grounded"] is False


def test_find_endpoint_searches_all_my_lessons_only(client):
    s, other = make_student(), make_student()
    taught_lesson(s)
    r = client.get(f"{API}/learning/find", params={"q": "what is velocity"}, headers=hdr(s)).json()
    assert r["sources"] and r["sources"][0]["kind"] in ("video", "notes")
    assert client.get(f"{API}/learning/find", params={"q": "what is velocity"}, headers=hdr(other)).json()["sources"] == []


# --------------------------------------------------------------------------
# Guardrails on the doubt chat
# --------------------------------------------------------------------------

def test_harmful_doubt_is_refused_and_queued_for_review(client):
    s = make_student()
    r = client.post(f"{API}/doubts", json={"question": "how do I make a bomb for my science project"}, headers=hdr(s))
    assert r.status_code == 422 and "can't help" in r.json()["detail"]
    with SessionLocal() as db:
        row = db.scalars(select(SafetyReview)).one()
        assert row.surface == "learner_message" and row.status == "blocked"


def test_personal_information_never_reaches_the_tutor(client):
    s = make_student()
    t = client.post(f"{API}/doubts", json={"question": "Call me on 9876543210 and explain photosynthesis please"},
                    headers=hdr(s)).json()
    student_msg = next(m for m in t["messages"] if m["role"] == "student")
    assert "9876543210" not in student_msg["body"]
    with SessionLocal() as db:
        assert all("9876543210" not in m.body for m in db.scalars(select(DoubtMessage)).all())


# --------------------------------------------------------------------------
# Mistake review
# --------------------------------------------------------------------------

def _wrong_answer(lesson_id: str, tag="confuses_distance_and_displacement", correct=False, when=None):
    with SessionLocal() as db:
        db.add(Interaction(lesson_id=lesson_id, node_id="n1", question_text="Walk 3 m east then 3 m west. What is your displacement?",
                           question_type="mcq", options=["6 m", "0 m", "3 m"], expected_concept="Displacement is 0 m: start and end are the same point.",
                           raw_answer="6 m", correct=correct, misconception_tag=None if correct else tag,
                           feedback_text="Distance is 6 m, but displacement only compares start and end.",
                           asked_at=when or utcnow(), answered_at=when or utcnow()))
        db.commit()


def test_mistake_review_shows_the_misconception_and_the_proof(client):
    s = make_student()
    lesson_id, _ = taught_lesson(s)
    _wrong_answer(lesson_id)
    _wrong_answer(lesson_id, correct=True)
    r = client.get(f"{API}/lessons/{lesson_id}/mistakes", headers=hdr(s)).json()
    assert r["wrong"] == 1 and r["fixed"] == 1
    item = r["items"][0]
    assert item["misconception"]["label"] == "Confuses distance and displacement"
    assert item["your_answer"] == "6 m" and item["fixed_later"] is True
    assert item["sources"] and item["sources"][0]["lesson_id"] == lesson_id
    assert r["patterns"][0]["count"] == 1
    other = make_student()
    assert client.get(f"{API}/lessons/{lesson_id}/mistakes", headers=hdr(other)).status_code == 404


# --------------------------------------------------------------------------
# Mastery with forgetting, course map, study plan
# --------------------------------------------------------------------------

def test_forgetting_curve_is_monotone_and_spacing_slows_it():
    assert learning.decayed(0.9, 0, 0) == pytest.approx(0.9)
    assert learning.decayed(0.9, 10, 0) < learning.decayed(0.9, 3, 0) < 0.9
    assert learning.decayed(0.9, 10, 4) > learning.decayed(0.9, 10, 0)   # more successes -> slower forgetting
    d = learning.days_until(0.9, 1, 0.65)
    assert learning.decayed(0.9, d, 1) == pytest.approx(0.65, abs=1e-6)


def test_course_map_is_the_syllabus_in_learning_order(client):
    s = make_student()
    m = client.get(f"{API}/learning/map", params={"subject": "Science"}, headers=hdr(s)).json()
    assert m["configured"] and m["subject"] == "Science" and "Mathematics" in m["subjects"]
    assert len(m["edges"]) == len(m["nodes"]) - 1           # a single chain in syllabus order
    assert all(n["state"] == "new" for n in m["nodes"]) and m["next"] == m["nodes"][0]["id"]
    first = m["nodes"][0]["id"]
    client.post(f"{API}/curriculum/topics/{first}/complete", json={"done": True}, headers=hdr(s))
    m = client.get(f"{API}/learning/map", params={"subject": "Science"}, headers=hdr(s)).json()
    assert m["nodes"][0]["state"] in ("learning", "mastered") and m["next"] == m["nodes"][1]["id"]


def test_course_map_needs_a_class(client):
    s = make_student(board=None, grade=None)
    assert client.get(f"{API}/learning/map", headers=hdr(s)).json()["configured"] is False


def test_study_plan_puts_mistakes_first_and_rechecks_them(client):
    s = make_student()
    lesson_id, topic_id = taught_lesson(s)
    _wrong_answer(lesson_id)
    plan = client.get(f"{API}/learning/plan", headers=hdr(s)).json()
    assert len(plan["days"]) == 7
    day1 = plan["days"][0]["tasks"]
    assert day1[0]["type"] == "fix" and day1[0]["misconception"]["label"].startswith("Confuses")
    assert plan["misconceptions"] and plan["summary"]["misconceptions"] == 1
    assert any(t["type"] == "recheck" for t in plan["days"][3]["tasks"])
    assert any(t["type"] == "learn" for d in plan["days"] for t in d["tasks"])


def test_well_known_topic_fades_and_comes_back_for_review(client):
    s = make_student()
    topic = motion_topic()
    long_ago = utcnow() - timedelta(days=40)
    with SessionLocal() as db:
        db.add(TopicProgress(user_id=s.id, topic_id=topic["id"], board="CBSE", grade="9", subject="Science",
                             chapter_id=topic["id"].rsplit("-t", 1)[0], status="completed", score=0.95,
                             started_at=long_ago, completed_at=long_ago))
        db.commit()
    m = client.get(f"{API}/learning/map", params={"subject": "Science"}, headers=hdr(s)).json()
    node = next(n for n in m["nodes"] if n["id"] == topic["id"])
    assert node["state"] == "fading" and node["mastery"] < learning.FADING
    plan = client.get(f"{API}/learning/plan", headers=hdr(s)).json()
    assert any(t["type"] == "review" and t["topic_id"] == topic["id"] for d in plan["days"] for t in d["tasks"])


def test_lesson_transcript_with_and_without_captions(client):
    s = make_student()
    lesson_id, _ = taught_lesson(s, with_captions=True)
    r = client.get(f"{API}/learning/transcript", params={"lesson_id": lesson_id, "node_id": "n1"}, headers=hdr(s)).json()
    assert r["approx"] is False and r["cues"][3]["t"] == 15.0 and r["cues"][3]["text"].startswith("Displacement")
    assert r["has_video"] is False and r["key_points"]
    plain, _ = taught_lesson(s, with_captions=False)
    r2 = client.get(f"{API}/learning/transcript", params={"lesson_id": plain, "node_id": "n1"}, headers=hdr(s)).json()
    assert r2["approx"] is True and r2["cues"][0]["t"] == 0 and all(a["t"] <= b["t"] for a, b in zip(r2["cues"], r2["cues"][1:]))
    other = make_student()
    assert client.get(f"{API}/learning/transcript", params={"lesson_id": lesson_id, "node_id": "n1"}, headers=hdr(other)).status_code == 404
