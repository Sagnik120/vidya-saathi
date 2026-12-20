"""End-to-end check of the Ask Saathi demo flow against a running server.

    python scripts/seed_demo_library.py            # once, to stock the demo library
    python scripts/e2e_ask_saathi.py --base http://localhost:8000

Walks the judge demo as the demo student: library listed -> a doubt answered
with a YouTube second, a slide and a textbook page -> a "still confused" retry
-> a scoped question -> an off-syllabus question declined -> the Science test
taken with a wrong answer -> the review cites where to revise -> the cited
textbook page opens. Calls no language model. Exits non-zero on the first failure.
"""
from __future__ import annotations

import argparse
import re
import sys

import httpx

OK = "\033[32m✓\033[0m"


def check(cond: bool, what: str) -> None:
    if not cond:
        print(f"\033[31m✗ {what}\033[0m")
        sys.exit(1)
    print(f"{OK} {what}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--email", default="demo@vidyasaathi.in")
    ap.add_argument("--password", default="DemoStudent@123")
    args = ap.parse_args()
    api = f"{args.base.rstrip('/')}/api/v1"
    c = httpx.Client(timeout=60)

    r = c.post(f"{api}/auth/login", json={"email": args.email, "password": args.password})
    check(r.status_code == 200, f"login as {args.email}")
    c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"

    lib = c.get(f"{api}/library").json()
    kinds = {s["kind"] for s in lib["sources"]}
    check({"youtube", "slides", "textbook"} <= kinds, f"library has YouTube, slides and textbook ({len(lib['sources'])} sources)")
    book = next(s for s in lib["sources"] if s["kind"] == "textbook")

    t = c.post(f"{api}/doubts", json={"question": "What does Newton's second law say?", "use_library": True}).json()
    ai = next(m for m in t["messages"] if m["role"] == "ai")
    meta = ai["meta"]
    check(meta["coverage"] == "covered" and meta["grounded"], "doubt answered from the student's material")
    check(meta["engine"] == "lesson-notes", "answered without calling a hosted LLM")
    ids = {s["id"] for s in meta["sources"]}
    check(set(re.findall(r"\[(S\d+)\]", ai["body"])) <= ids and "[S" in ai["body"], "every [S#] in the answer points to a real source")
    for s in meta["sources"]:
        print(f"    {s['id']}  {s['label']}")
    yt = [s for s in meta["sources"] if s["kind"] == "youtube"]
    check(any(s.get("t_start") is not None and "&t=" in s.get("watch_url", "") for s in yt) or not yt, "YouTube citations carry the second")
    check(any(s["kind"] in ("textbook", "slides") and (s.get("page") or s.get("slide")) for s in meta["sources"]), "a page or slide is cited")

    t2 = c.post(f"{api}/doubts/{t['id']}/confused").json()
    retry = [m for m in t2["messages"] if m["role"] == "ai"][-1]
    check(retry["meta"]["attempt"] == 2 and retry["body"].count("\n") >= 2, "'still confused' gives a step-by-step retry")

    t3 = c.post(f"{api}/doubts", json={"question": "What is inertia?", "source_ids": [book["id"]], "use_lessons": False}).json()
    m3 = next(m for m in t3["messages"] if m["role"] == "ai")["meta"]
    check(m3["sources"] and all(s.get("source_id") == book["id"] for s in m3["sources"]), "a question scoped to the textbook cites only the textbook")
    check(any(s.get("page") for s in m3["sources"]), f"textbook answer names the page ({m3['sources'][0]['label']})")

    t4 = c.post(f"{api}/doubts", json={"question": "Explain photosynthesis in green plants", "use_library": True}).json()
    m4 = next(m for m in t4["messages"] if m["role"] == "ai")
    check(m4["meta"]["coverage"] == "not_covered" and "won't guess" in m4["body"], "an off-material question is declined, not invented")

    esc = c.post(f"{api}/doubts/{t4['id']}/escalate").json()
    check(esc["status"] == "escalated", "the student can hand a doubt to a teacher")

    tests = c.get(f"{api}/tests").json()["tests"]
    quiz = next((x for x in tests if x["title"].startswith("Laws of Motion")), None)
    check(quiz is not None, "the Science quick-check test is visible to the class")
    if quiz["attempt"] is None:
        full = c.get(f"{api}/tests/{quiz['id']}").json()
        answers = {q["id"]: [0] for q in full["questions"]}  # option A everywhere: some right, some wrong
        rep = c.post(f"{api}/tests/{quiz['id']}/submit", json={"answers": answers, "time_taken_sec": 95}).json()
    else:
        rep = c.get(f"{api}/tests/{quiz['id']}/report").json()
    wrong = [q for q in rep["questions"] if not q["correct"]]
    check(bool(wrong), f"{len(wrong)} wrong answer(s) in the report")
    for q in wrong:
        places = ", ".join(s["label"] for s in q.get("revise", []))
        print(f"    ✗ {q['text'][:60]}…  → {places or '(not in material)'}")
    check(all(q.get("revise") for q in wrong), "every wrong answer says where to revise")
    page = next((s for q in wrong for s in q["revise"] if s.get("has_file")), None)
    if page:
        f = c.get(f"{api}/library/{page['source_id']}/file")
        check(f.status_code == 200 and len(f.content) > 200, f"the cited file opens ({page['label']})")
    print("\nAll Ask Saathi demo steps passed.")


if __name__ == "__main__":
    main()
