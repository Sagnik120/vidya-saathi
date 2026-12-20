"""My Library + Ask Saathi + test revision citations.

The student brings a YouTube lecture, class slides, a textbook PDF and notes; the
doubt tutor and the test review cite them at the exact second, slide, page and
section. Everything here runs offline: no hosted model is called.
"""
import io

import pytest
from sqlalchemy import select

from modules.backend.src.db.base import SessionLocal
from modules.backend.src.db.models import ClassTest, StudySource, User, utcnow
from modules.backend.src.security import create_access_token, hash_password
from modules.backend.src.services import doubt_agents, evidence, library
from modules.backend.src.services.simple_pdf import make_pdf

API = "/api/v1"

TRANSCRIPT = """0:00
Welcome. Today we study Newton's laws of motion.
0:14
The first law says an object stays at rest or keeps moving uniformly unless an unbalanced force acts on it.
0:41
This tendency to resist a change in motion is called inertia.
1:02
The second law of motion says the force equals mass times acceleration, F equals m a.
1:31
So a heavier cricket ball needs a larger force to get the same acceleration.
2:05
The third law says every action has an equal and opposite reaction.
"""

TEXTBOOK = [
    ["# 9.1 Balanced and unbalanced forces",
     "When forces on an object are balanced the object does not change its state of rest or of uniform motion. "
     "An unbalanced force changes the speed or the direction of motion."],
    ["# 9.3 Inertia and mass",
     "Inertia is the natural tendency of an object to resist a change in its state of motion or of rest. "
     "The mass of an object is a measure of its inertia; a heavier object has more inertia."],
    ["# 9.4 Second law of motion",
     "The second law of motion states that the rate of change of momentum of an object is proportional to the "
     "applied unbalanced force in the direction of force. Force equals mass times acceleration, F = m a. "
     "The SI unit of force is the newton."],
]


def make_user(role="student", board="CBSE", grade="9", name="Asha") -> User:
    with SessionLocal() as db:
        u = User(email=f"{role}-{utcnow().timestamp()}@x.in", full_name=name, password_hash=hash_password("Passw0rd!x"),
                 is_verified=True, role=role, board=board, grade=grade)
        db.add(u)
        db.commit()
        db.refresh(u)
        return u


def hdr(u: User):
    return {"Authorization": f"Bearer {create_access_token(u.id, u.email, u.token_version)}"}


def pptx_bytes() -> bytes:
    from pptx import Presentation
    from pptx.util import Inches

    deck = Presentation()
    for title, body in [("Newton's laws", "Three laws describe how forces change motion."),
                        ("Momentum", "Momentum p equals mass times velocity. Its SI unit is kg m/s."),
                        ("Third law", "Action and reaction are equal and opposite and act on different bodies.")]:
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.shapes.title.text = title
        slide.placeholders[1].text = body
    slide = deck.slides.add_slide(deck.slide_layouts[5])
    slide.shapes.title.text = "Rocket example"
    box = slide.shapes.add_textbox(Inches(1), Inches(2), Inches(6), Inches(1))
    box.text_frame.text = "Hot gases pushed back push the rocket forward: the third law at work."
    buf = io.BytesIO()
    deck.save(buf)
    return buf.getvalue()


@pytest.fixture(autouse=True)
def no_hosted_llm(monkeypatch):
    """The tutor must never reach Gemini/Groq unless SAATHI_TUTOR_LLM=on."""
    monkeypatch.delenv("SAATHI_TUTOR_LLM", raising=False)
    from modules.ai_agent_orchestration.src.adapters import gemini_adapter

    def boom(*a, **k):
        raise AssertionError("hosted LLM called")

    monkeypatch.setattr(gemini_adapter, "get_llm_adapter", boom)
    monkeypatch.setattr(library, "fetch_youtube", lambda vid, timeout=8.0: (None, []))
    monkeypatch.setattr(library, "oembed_title", lambda vid, timeout=5.0: None)


def stocked(client, s):
    """A library with one of each kind of source."""
    h = hdr(s)
    yt = client.post(f"{API}/library/youtube", json={"url": "https://youtu.be/kKKM8Y-u7ds", "transcript": TRANSCRIPT,
                                                     "title": "Newton's Laws — class lecture", "subject": "Science"}, headers=h)
    assert yt.status_code == 200, yt.text
    book = client.post(f"{API}/library/file", files={"file": ("ncert_ch9_force.pdf", make_pdf(TEXTBOOK), "application/pdf")},
                       data={"kind": "textbook", "title": "NCERT Science Ch 9"}, headers=h)
    assert book.status_code == 200, book.text
    deck = client.post(f"{API}/library/file", files={"file": ("forces_slides.pptx", pptx_bytes(),
                       "application/vnd.openxmlformats-officedocument.presentationml.presentation")}, headers=h)
    assert deck.status_code == 200, deck.text
    return yt.json(), book.json(), deck.json()


# ---------------------------------------------------------------------------
# Parsing (unit)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("url", ["https://www.youtube.com/watch?v=kKKM8Y-u7ds&t=30s", "https://youtu.be/kKKM8Y-u7ds",
                                 "https://www.youtube.com/shorts/kKKM8Y-u7ds", "kKKM8Y-u7ds",
                                 "https://www.youtube.com/embed/kKKM8Y-u7ds?start=4"])
def test_youtube_ids(url):
    assert library.youtube_id(url) == "kKKM8Y-u7ds"


def test_not_youtube():
    assert library.youtube_id("https://example.com/video") is None


def test_transcript_formats():
    copied = library.parse_transcript(TRANSCRIPT)
    assert copied[3][0] == 62.0 and copied[3][1] == 91.0 and "second law" in copied[3][2]
    inline = library.parse_transcript("[00:05] one\n(1:02:03) two\n3:04 - three")
    assert [c[0] for c in inline] == [5.0, 3723.0, 184.0] and inline[2][2] == "three"
    vtt = library.parse_transcript("WEBVTT\n\n00:00:01.000 --> 00:00:04.000\nHello class\n")
    assert vtt == [(1.0, 4.0, "Hello class")]
    assert library.parse_transcript("   ") == []


def test_cue_passages_keep_their_start_second():
    passages = library.cue_passages(library.parse_transcript(TRANSCRIPT))
    assert passages[0]["t_start"] == 0.0
    assert all(p["t_start"] < p["t_end"] for p in passages)
    second = next(p for p in passages if "second law" in p["text"])
    assert 41 <= second["t_start"] <= 62


def test_pdf_pages_and_sections(tmp_path):
    path = tmp_path / "book.pdf"
    path.write_bytes(make_pdf(TEXTBOOK))
    parts = library.parse_pdf(path)
    law = next(p for p in parts if "momentum" in p["text"])
    assert law["page"] == 3 and law["section"] == "9.4 Second law of motion"


def test_pptx_slides(tmp_path):
    path = tmp_path / "deck.pptx"
    path.write_bytes(pptx_bytes())
    slides = library.parse_pptx(path)
    assert [s["slide"] for s in slides] == [1, 2, 3, 4]
    assert slides[1]["section"] == "Momentum" and "kg m/s" in slides[1]["text"]
    assert "rocket forward" in slides[3]["text"]


def test_docx_and_markdown(tmp_path):
    import docx

    d = docx.Document()
    d.add_heading("Friction", level=1)
    d.add_paragraph("Friction is a force that opposes the relative motion between two surfaces in contact with each other.")
    path = tmp_path / "notes.docx"
    d.save(str(path))
    parts = library.parse_docx(path)
    assert parts[0]["section"] == "Friction"
    md = library.split_text("# Pressure\nPressure is force acting per unit area of the surface it presses on.\n", {})[0]
    assert md[0]["section"] == "Pressure"


def test_library_labels():
    yt = {"kind": "youtube", "source_title": "Lecture", "t_start": 62.0}
    assert evidence._label(yt) == "YouTube · Lecture · 1:02"
    assert evidence._label({"kind": "slides", "source_title": "Deck", "slide": 2, "section": "Momentum"}) == "Slides · Deck · slide 2 · Momentum"
    assert evidence._label({"kind": "textbook", "source_title": "Book", "page": 3, "section": "9.4"}) == "Textbook · Book · p. 3 · § 9.4"


# ---------------------------------------------------------------------------
# Library API
# ---------------------------------------------------------------------------

def test_library_crud_and_privacy(client):
    s, other = make_user(), make_user(name="Ravi")
    yt, book, deck = stocked(client, s)
    assert yt["kind"] == "youtube" and yt["video_id"] == "kKKM8Y-u7ds" and yt["meta"]["transcript"] == "pasted"
    assert book["kind"] == "textbook" and book["meta"]["pages"] == 3 and "9.4 Second law of motion" in book["sections"]
    assert deck["kind"] == "slides" and deck["meta"]["slides"] == 4
    listing = client.get(f"{API}/library", headers=hdr(s)).json()
    assert listing["counts"] == {"youtube": 1, "slides": 1, "textbook": 1, "notes": 0}
    full = client.get(f"{API}/library/{book['id']}", headers=hdr(s)).json()
    assert full["items"][2]["page"] == 3
    f = client.get(f"{API}/library/{book['id']}/file", headers=hdr(s))
    assert f.status_code == 200 and f.content.startswith(b"%PDF") and f.headers["content-type"] == "application/pdf"
    # another student cannot see or delete it
    assert client.get(f"{API}/library/{book['id']}", headers=hdr(other)).status_code == 404
    assert client.get(f"{API}/library/{book['id']}/file", headers=hdr(other)).status_code == 404
    assert client.delete(f"{API}/library/{book['id']}", headers=hdr(other)).status_code == 404
    assert client.get(f"{API}/library", headers=hdr(other)).json()["sources"] == []
    assert client.delete(f"{API}/library/{book['id']}", headers=hdr(s)).json() == {"ok": True}
    assert client.get(f"{API}/library", headers=hdr(s)).json()["counts"]["textbook"] == 0


def test_youtube_without_transcript_asks_to_paste(client):
    s = make_user()
    r = client.post(f"{API}/library/youtube", json={"url": "https://youtu.be/kKKM8Y-u7ds"}, headers=hdr(s))
    assert r.status_code == 422 and "Show transcript" in r.json()["detail"]
    bad = client.post(f"{API}/library/youtube", json={"url": "https://vimeo.com/123", "transcript": TRANSCRIPT}, headers=hdr(s))
    assert bad.status_code == 422 and "YouTube" in bad.json()["detail"]


def test_youtube_fetched_transcript(client, monkeypatch):
    s = make_user()
    monkeypatch.setattr(library, "fetch_youtube", lambda vid, timeout=8.0: ("Fetched title", library.parse_transcript(TRANSCRIPT)))
    r = client.post(f"{API}/library/youtube", json={"url": "https://youtu.be/kKKM8Y-u7ds"}, headers=hdr(s)).json()
    assert r["title"] == "Fetched title" and r["meta"]["transcript"] == "fetched" and r["passages"] >= 2


def test_bad_files_are_refused(client):
    s = make_user()
    r = client.post(f"{API}/library/file", files={"file": ("virus.exe", b"MZ", "application/octet-stream")}, headers=hdr(s))
    assert r.status_code == 422
    r = client.post(f"{API}/library/file", files={"file": ("broken.pdf", b"not a pdf", "application/pdf")}, headers=hdr(s))
    assert r.status_code == 422
    r = client.post(f"{API}/library/file", files={"file": ("empty.txt", b"", "text/plain")}, headers=hdr(s))
    assert r.status_code == 422


def test_typed_notes(client):
    s = make_user()
    r = client.post(f"{API}/library/notes", json={"title": "Class notes", "text": "# Momentum\nMomentum is the product of mass and velocity of a moving body."}, headers=hdr(s))
    assert r.status_code == 200 and r.json()["kind"] == "notes" and r.json()["sections"] == ["Momentum"]


# ---------------------------------------------------------------------------
# Ask Saathi: doubts cited from the library
# ---------------------------------------------------------------------------

def test_doubt_cites_youtube_second_textbook_page_and_slide(client):
    s = make_user()
    yt, book, deck = stocked(client, s)
    t = client.post(f"{API}/doubts", json={"question": "What does the second law of motion say about force, mass and acceleration?",
                                           "use_library": True}, headers=hdr(s)).json()
    ai = next(m for m in t["messages"] if m["role"] == "ai")
    meta = ai["meta"]
    assert meta["engine"] == "lesson-notes" and meta["grounded"] is True and meta["coverage"] == "covered"
    kinds = {x["kind"] for x in meta["sources"]}
    assert {"youtube", "textbook"} <= kinds
    video = next(x for x in meta["sources"] if x["kind"] == "youtube")
    assert 41 <= video["t_start"] <= 62 and video["watch_url"].endswith(f"&t={int(video['t_start'])}s")
    assert "youtube-nocookie.com/embed/kKKM8Y-u7ds?start=" in video["embed_url"] and video["source_id"] == yt["id"]
    page = next(x for x in meta["sources"] if x["kind"] == "textbook")
    assert page["page"] == 3 and page["section"] == "9.4 Second law of motion" and page["has_file"] is True
    assert "p. 3" in page["label"]
    # every [S#] in the answer is a real source
    import re
    ids = {x["id"] for x in meta["sources"]}
    assert set(re.findall(r"\[(S\d+)\]", ai["body"])) <= ids and re.search(r"\[S\d+\]", ai["body"])
    assert meta["scope"]["library"] is True
    assert any("library" in step["did"] for step in meta["trace"] if step["agent"] == "Finder")


def test_slides_are_cited_by_slide_number(client):
    s = make_user()
    stocked(client, s)
    t = client.post(f"{API}/doubts", json={"question": "What is the SI unit of momentum?", "use_library": True}, headers=hdr(s)).json()
    meta = next(m for m in t["messages"] if m["role"] == "ai")["meta"]
    slide = next(x for x in meta["sources"] if x["kind"] == "slides")
    assert slide["slide"] == 2 and slide["section"] == "Momentum" and "slide 2" in slide["label"]


def test_scope_to_one_source(client):
    s = make_user()
    yt, book, deck = stocked(client, s)
    t = client.post(f"{API}/doubts", json={"question": "What is inertia?", "source_ids": [book["id"]], "use_lessons": False},
                    headers=hdr(s)).json()
    meta = next(m for m in t["messages"] if m["role"] == "ai")["meta"]
    assert meta["sources"] and {x["source_id"] for x in meta["sources"]} == {book["id"]}
    assert meta["sources"][0]["page"] == 2
    # a "still confused" retry keeps the same scope
    t2 = client.post(f"{API}/doubts/{t['id']}/confused", headers=hdr(s)).json()
    retry = [m for m in t2["messages"] if m["role"] == "ai"][-1]["meta"]
    assert retry["attempt"] == 2 and {x["source_id"] for x in retry["sources"]} == {book["id"]}


def test_off_material_question_is_marked_not_covered(client):
    s = make_user()
    stocked(client, s)
    t = client.post(f"{API}/doubts", json={"question": "Explain photosynthesis in green plants", "use_library": True},
                    headers=hdr(s)).json()
    meta = next(m for m in t["messages"] if m["role"] == "ai")["meta"]
    assert meta["coverage"] == "not_covered" and meta["grounded"] is False


def test_library_search_endpoint(client):
    s = make_user()
    stocked(client, s)
    r = client.get(f"{API}/library/search/find", params={"q": "action and reaction rocket"}, headers=hdr(s)).json()
    assert r["sources"] and r["sources"][0]["kind"] in ("slides", "youtube")


def test_llm_switch_defaults_off(monkeypatch):
    assert doubt_agents.llm_enabled() is False
    monkeypatch.setenv("SAATHI_TUTOR_LLM", "on")
    assert doubt_agents.llm_enabled() is True


# ---------------------------------------------------------------------------
# Test review: wrong answers point to where to revise
# ---------------------------------------------------------------------------

def test_wrong_test_answers_cite_where_to_revise(client):
    s = make_user()
    teacher = make_user(role="teacher", name="Meera")
    stocked(client, s)
    with SessionLocal() as db:
        t = ClassTest(teacher_id=teacher.id, board="CBSE", grade="9", subject="Science", title="Forces quiz", duration_min=10,
                      questions=[
                          {"id": "q1", "text": "Which law of motion gives F = m a?", "type": "mcq",
                           "options": ["First law", "Second law", "Third law"], "answer": [1], "topic": "Laws of motion", "marks": 1},
                          {"id": "q2", "text": "The tendency of an object to resist a change in motion is called?", "type": "mcq",
                           "options": ["Inertia", "Momentum", "Friction"], "answer": [0], "topic": "Inertia", "marks": 1},
                      ])
        db.add(t)
        db.commit()
        test_id = t.id
    rep = client.post(f"{API}/tests/{test_id}/submit", json={"answers": {"q1": [0], "q2": [0]}}, headers=hdr(s))
    assert rep.status_code == 200, rep.text
    body = rep.json()
    q1 = next(q for q in body["questions"] if q["id"] == "q1")
    q2 = next(q for q in body["questions"] if q["id"] == "q2")
    assert q1["correct"] is False and q1["correct_text"] == "Second law" and q1["revise"]
    assert any(x["kind"] == "youtube" and x.get("t_start") is not None for x in q1["revise"]) or \
           any(x["kind"] == "textbook" and x.get("page") for x in q1["revise"])
    assert "revise" not in q2  # right answers need no revision
    assert body["revision"] == {"wrong": 1, "with_sources": 1}
    # the stored report gives the same citations
    again = client.get(f"{API}/tests/{test_id}/report", headers=hdr(s)).json()
    assert next(q for q in again["questions"] if q["id"] == "q1")["revise"]
    # teachers' class report is unchanged (no per-student Finder runs)
    teacher_view = client.get(f"{API}/tests/{test_id}/report", headers=hdr(teacher)).json()
    assert "students" in teacher_view


def test_sources_row_shape():
    with SessionLocal() as db:
        assert db.scalars(select(StudySource)).all() == []


def test_off_material_answer_declines_honestly(client):
    s = make_user()
    stocked(client, s)
    t = client.post(f"{API}/doubts", json={"question": "Explain photosynthesis in green plants", "use_library": True},
                    headers=hdr(s)).json()
    ai = next(m for m in t["messages"] if m["role"] == "ai")
    assert "won't guess" in ai["body"] and "My library" in ai["body"] and "[S" not in ai["body"]


def test_answer_does_not_repeat_or_pad():
    sources = [
        {"id": "S1", "quote": "Inertia is the tendency of an object to resist a change in motion.", "score": 9.0},
        {"id": "S2", "quote": "Inertia is the tendency of an object to resist a change in its motion", "score": 8.5},
        {"id": "S3", "quote": "Mass is a measure of inertia.", "score": 7.0},
        {"id": "S4", "quote": "Today: forces, inertia and more.", "score": 2.0},
    ]
    out = doubt_agents._cited_sentences(sources)
    assert out == ["Inertia is the tendency of an object to resist a change in motion. [S1]",
                   "Mass is a measure of inertia. [S3]"]


def test_slides_are_quoted_whole():
    unit = {"kind": "slides", "source_title": "Deck", "slide": 6, "section": "Momentum",
            "text": "Momentum. Momentum p = m v. A vector quantity. SI unit: kg m/s."}
    assert evidence.as_source(1, unit, "SI unit of momentum", 3.0, 1.0)["quote"] == unit["text"]


def test_tests_with_old_question_shape_still_load(client):
    """Older seeds stored "points" instead of "marks" and no type/topic: the student list must not 500."""
    s = make_user()
    teacher = make_user(role="teacher", name="Meera")
    with SessionLocal() as db:
        t = ClassTest(teacher_id=teacher.id, board="CBSE", grade="9", subject="Mathematics", title="Old shape",
                      questions=[{"id": "q0", "text": "2 + 2?", "options": ["3", "4"], "answer": [1], "points": 2},
                                 {"text": "Pick 1", "options": ["1", "2"], "answer": 0}])
        db.add(t)
        db.commit()
        tid = t.id
    listing = client.get(f"{API}/tests", headers=hdr(s))
    assert listing.status_code == 200 and listing.json()["tests"][0]["max_score"] == 3
    got = client.get(f"{API}/tests/{tid}", headers=hdr(s)).json()
    assert [q["type"] for q in got["questions"]] == ["mcq", "mcq"] and "answer" not in got["questions"][0]
    rep = client.post(f"{API}/tests/{tid}/submit", json={"answers": {"q0": [1], "q1": [1]}}, headers=hdr(s))
    assert rep.status_code == 200 and rep.json()["test"]["attempt"]["score"] == 2
    assert client.get(f"{API}/tests/{tid}/report", headers=hdr(teacher)).status_code == 200
