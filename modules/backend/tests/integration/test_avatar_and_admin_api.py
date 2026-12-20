"""Profile photos / avatars, and the admin portal's access rules and shapes."""
from modules.backend.src.db.base import SessionLocal
from modules.backend.src.db.models import User

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_upload_photo_then_pick_avatar_replaces_it(client, auth_headers):
    r = client.post("/api/v1/account/avatar", headers=auth_headers,
                    files={"file": ("me.png", PNG, "image/png")})
    assert r.status_code == 200, r.text
    url = r.json()["avatar_url"]
    assert url and url.endswith(".png")
    # Public, cacheable, no auth needed for <img>.
    served = client.get(url)
    assert served.status_code == 200 and served.content == PNG
    assert "immutable" in served.headers.get("cache-control", "")

    r = client.patch("/api/v1/account/profile", headers=auth_headers, json={"avatar_choice": "kite-blue"})
    assert r.status_code == 200
    assert r.json()["avatar_choice"] == "kite-blue" and r.json()["avatar_url"] is None
    assert client.get(url).status_code == 404  # old photo file removed


def test_photo_must_really_be_an_image_and_small(client, auth_headers):
    fake = client.post("/api/v1/account/avatar", headers=auth_headers,
                       files={"file": ("x.png", b"<script>alert(1)</script>", "image/png")})
    assert fake.status_code == 415
    big = client.post("/api/v1/account/avatar", headers=auth_headers,
                      files={"file": ("big.png", PNG + b"\x00" * (4 * 1024 * 1024), "image/png")})
    assert big.status_code == 413


def test_avatar_file_names_cannot_traverse(client):
    assert client.get("/api/v1/account/avatar/file/..%2F..%2Fsecret.png").status_code == 404
    assert client.get("/api/v1/account/avatar/file/abc.png").status_code == 404


def test_admin_portal_is_closed_to_students(client, auth_headers):
    assert client.get("/api/v1/admin/overview", headers=auth_headers).status_code == 403


def test_admin_endpoints_answer_for_an_admin(client, auth_headers, verified_user):
    with SessionLocal() as db:
        user = db.get(User, verified_user["user"]["id"])
        user.role = "admin"
        db.commit()
    for path, key in [
        ("/api/v1/admin/overview", "daily"),
        ("/api/v1/admin/live", "sessions"),
        ("/api/v1/admin/escalations", "escalations"),
        ("/api/v1/admin/insights", "hardest_concepts"),
        ("/api/v1/admin/quality", "llm"),
        ("/api/v1/admin/pipeline", "renders"),
        ("/api/v1/admin/learners", "learners"),
        ("/api/v1/admin/staff", "staff"),
    ]:
        r = client.get(path, headers=auth_headers)
        assert r.status_code == 200, f"{path}: {r.text}"
        assert key in r.json()
    me = verified_user["user"]["id"]
    # Staff are listed under /staff, never as learners.
    assert me not in {l["id"] for l in client.get("/api/v1/admin/learners", headers=auth_headers).json()["learners"]}
    assert me in {s["id"] for s in client.get("/api/v1/admin/staff", headers=auth_headers).json()["staff"]}
    assert client.get(f"/api/v1/admin/learners/{me}", headers=auth_headers).status_code == 404
    # Every person has a profile: staff open from /staff/{id}.
    prof = client.get(f"/api/v1/admin/staff/{me}", headers=auth_headers).json()
    assert prof["role"] == "admin" and "joined" in prof and "last_login" in prof


def test_teachers_have_their_own_desk_not_the_admin_portal(client, auth_headers, verified_user):
    with SessionLocal() as db:
        user = db.get(User, verified_user["user"]["id"])
        user.role = "teacher"
        db.commit()
    for path in ("overview", "insights", "learners", "staff", "quality", "pipeline", "safety"):
        assert client.get(f"/api/v1/admin/{path}", headers=auth_headers).status_code == 403, path
    # Live classrooms and the mentor inbox live on the teacher's desk, limited to
    # their own students: a teacher with no students sees nothing.
    assert client.get("/api/v1/admin/live", headers=auth_headers).json() == {"sessions": []}
    esc = client.get("/api/v1/admin/escalations", headers=auth_headers).json()
    assert esc["escalations"] == [] and esc["counts"]["all"] == 0
    assert client.get("/api/v1/teacher/overview", headers=auth_headers).status_code == 200


def test_overview_tells_first_time_rescued_and_human(client, auth_headers, verified_user):
    with SessionLocal() as db:
        db.get(User, verified_user["user"]["id"]).role = "admin"
        db.commit()
    body = client.get("/api/v1/admin/overview?days=30", headers=auth_headers).json()
    assert len(body["daily"]) == 30
    assert {"right", "wrong", "rescued", "escalations", "completed", "learners"} <= set(body["daily"][0])
    f = body["funnel"]
    assert f["first_time"] + f["rescued"] + f["still_stuck"] == f["concepts_checked"]
    assert client.get("/api/v1/admin/overview?days=3", headers=auth_headers).status_code == 422


def test_journey_for_a_new_learner(client, auth_headers):
    j = client.get("/api/v1/journey", headers=auth_headers).json()
    assert j["days"] and j["days"][-1]["date"] == j["today"]
    assert j["streak"]["current"] == 0 and j["level"]["level"] == 1
    groups = {b["group"] for b in j["badges"]}
    assert {"streak", "lessons_completed", "answers", "first_lesson"} <= groups
    assert not any(b["earned"] for b in j["badges"])
    assert j["months"][-1]["month"] == j["today"][:7]


def test_admin_sees_full_profiles_for_students_and_teachers(client, auth_headers, verified_user):
    from modules.backend.src.db.models import Escalation, Lesson

    with SessionLocal() as db:
        admin = db.get(User, verified_user["user"]["id"])
        admin.role = "admin"
        teacher = User(email="t.profile@example.com", password_hash="x", full_name="Tara Teacher", role="teacher",
                       is_verified=True, teaching_json=[{"board": "CBSE", "grade": "8", "subject": "Science"}],
                       class_teacher_of=["CBSE-8"])
        student = User(email="s.profile@example.com", password_hash="x", full_name="Sam Student", role="student",
                       is_verified=True, board="CBSE", grade="8")
        other = User(email="o.profile@example.com", password_hash="x", full_name="Olu Other", role="student",
                     is_verified=True, board="ICSE", grade="10")
        # The other student's class has its own teacher, so it isn't Tara's.
        their_teacher = User(email="t2.profile@example.com", password_hash="x", full_name="Ivo ICSE", role="teacher",
                             is_verified=True, teaching_json=[{"board": "ICSE", "grade": "10", "subject": "Physics"}],
                             class_teacher_of=["ICSE-10"])
        db.add_all([teacher, their_teacher, student, other])
        db.flush()
        for who in (student, other):
            lesson = Lesson(user_id=who.id, title="Light", topic="Light")
            db.add(lesson)
            db.flush()
            db.add(Escalation(lesson_id=lesson.id, user_id=who.id, node_id="n1", concept="Reflection", status="open"))
        db.commit()
        tid, sid = teacher.id, student.id

    t = client.get(f"/api/v1/admin/staff/{tid}", headers=auth_headers).json()
    names = {x["full_name"] for x in t["student_list"]}
    assert t["role"] == "teacher" and "Sam Student" in names and "Olu Other" not in names
    assert t["students"] == len(names) and t["mentees"] >= 1
    assert t["teaching"][0]["subject"] == "Science" and t["open_escalations"] >= 1
    assert {"total", "waiting", "answered"} <= set(t["doubts"]) and "avg_pct" in t["tests"]

    s = client.get(f"/api/v1/admin/learners/{sid}", headers=auth_headers).json()["profile"]
    assert s["board"] == "CBSE" and s["grade"] == "8"
    assert s["class_teacher"]["name"] == "Tara Teacher"
    assert any(x["subject"] == "Science" and x["teacher"] == "Tara Teacher" for x in s["teachers"])
    assert {"syllabus_pct", "subjects", "doubts", "tests", "last_login"} <= set(s)
    assert client.get(f"/api/v1/admin/staff/{sid}", headers=auth_headers).status_code == 404

    # The teacher's mentor inbox holds only their own student's paused lesson.
    from modules.backend.src.security import create_access_token

    with SessionLocal() as db:
        t_user = db.get(User, tid)
        teacher_hdr = {"Authorization": f"Bearer {create_access_token(t_user.id, t_user.email, t_user.token_version)}"}
    inbox = client.get("/api/v1/admin/escalations", headers=teacher_hdr).json()
    learners = {e["learner"] for e in inbox["escalations"]}
    assert "Sam Student" in learners and "Olu Other" not in learners
    # The admin sees everyone's, the other school's student included.
    every = {e["learner"] for e in client.get("/api/v1/admin/escalations", headers=auth_headers).json()["escalations"]}
    assert {"Sam Student", "Olu Other"} <= every
