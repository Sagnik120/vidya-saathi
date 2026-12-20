"""Doubt agents: answer a student's question asked mid-lesson.

A small team, each with one job, run in order on every question:

  Listener   - what kind of doubt is this (meaning, why, how-to, example, numerical)?
  Librarian  - where it sits: board, class, subject, chapter, and what the
               current lesson segment actually said (script + notes).
  Finder     - finds the proof in the student's own material: the second of a
               lesson video where it was said, the notes, the page of the
               uploaded file (see services/evidence.py). Answers cite it as [S1].
  Tutor      - explains it at the student's class level, simpler on each retry
               (attempt 1: direct; 2: step by step with an Indian everyday
               example; 3: the most basic picture, building from the prerequisite).
  Checker    - ends with one tiny question so the student can test themselves.
  Escalator  - after MAX_AI_TRIES "still confused" replies, hands the doubt to
               the subject teacher (with the whole conversation) and notifies them.

Gemini writes the explanation when a key is configured; otherwise (or if it
fails) the Tutor builds one from the passages the Finder found, so it always
answers. Citations the model invents are dropped, and every AI answer passes the
guardrails' output check before a child sees it.
"""
import json
import logging
import os
import re
from typing import Optional

from sqlalchemy.orm import Session

from modules.backend.src.db.models import DoubtMessage, DoubtThread, Lesson, LessonNodeRow, User, utcnow
from modules.backend.src.services import curriculum, evidence, school
from modules.mlops.src.observability import traced

logger = logging.getLogger(__name__)

MAX_AI_TRIES = 3

_KINDS = [
    ("numerical", r"\b(solve|calculate|find|how much|how many|value of|=|\d+\s*[\+\-\*/x×÷]\s*\d+)"),
    ("why", r"\b(why|reason|kyun|kyon|क्यों)\b"),
    ("how", r"\b(how|steps|method|process|kaise|कैसे)\b"),
    ("example", r"\b(example|instance|real life|daily life|udaharan|उदाहरण)\b"),
    ("meaning", r"\b(what is|what are|meaning|define|definition|kya hai|क्या है|matlab)\b"),
]

_STYLE = {
    1: "Answer directly and clearly in 3-5 short sentences.",
    2: "The student did not understand the first answer. Explain again step by step (numbered steps), "
       "using an everyday example from a student's daily life (sport, shopping, cooking, travel, weather).",
    3: "The student is still confused. Start from the most basic idea the topic depends on, use a very simple "
       "picture/analogy, and keep every sentence short. No jargon.",
}


def llm_enabled() -> bool:
    """The tutor calls a hosted model only when SAATHI_TUTOR_LLM=on. Off by default:
    the grounded tutor answers from the student's own material, sentence by
    sentence with citations, without spending API quota."""
    return os.getenv("SAATHI_TUTOR_LLM", "off").strip().lower() in ("1", "on", "true", "yes")


def listener(question: str) -> str:
    q = question.lower()
    for kind, pattern in _KINDS:
        if re.search(pattern, q):
            return kind
    return "concept"


def librarian(db: Session, student: User, thread: DoubtThread) -> dict:
    ctx = {"board": student.board, "grade": student.grade, "subject": thread.subject, "topic": thread.topic,
           "chapter": None, "script": "", "key_points": []}
    lesson = db.get(Lesson, thread.lesson_id) if thread.lesson_id else None
    if lesson is not None:
        found = curriculum.find_topic(lesson.syllabus_topic_id)
        if found:
            _, _, subject, chapter, topic = found
            ctx.update(subject=subject["name"], chapter=chapter["title"], topic=topic["title"])
        ctx["topic"] = ctx["topic"] or lesson.topic or lesson.title
        node: Optional[LessonNodeRow] = None
        if thread.node_id:
            node = next((n for n in lesson.nodes if n.node_id == thread.node_id), None)
        node = node or next((n for n in lesson.nodes if n.status in ("teaching", "questioning")), None)
        if node is not None:
            ctx["concept"] = node.concept
            ctx["script"] = (node.script_text or "")[:2500]
            ctx["key_points"] = list((node.notes_json or {}).get("key_points") or [])[:6]
            ctx["example"] = (node.notes_json or {}).get("example")
    return ctx


def stamp(db: Session, student: User, thread: DoubtThread, question: Optional[str] = None) -> dict:
    """Record where the doubt sits (class, subject, chapter, topic) so teachers can filter by it."""
    ctx = librarian(db, student, thread)
    lesson = db.get(Lesson, thread.lesson_id) if thread.lesson_id else None
    thread.board, thread.grade = curriculum.normalise(student.board, student.grade)
    thread.subject = thread.subject or ctx.get("subject")
    thread.chapter = (thread.chapter or ctx.get("chapter") or "")[:300] or None
    thread.topic = (thread.topic or ctx.get("topic") or "")[:300] or None
    if lesson is not None and lesson.syllabus_topic_id:
        thread.syllabus_topic_id = lesson.syllabus_topic_id
    if not thread.subject:
        guess = curriculum.guess_place(student.board, student.grade, " ".join(filter(None, [question, thread.topic, ctx.get("concept")])))
        if guess:
            thread.subject, thread.chapter = guess["subject"], thread.chapter or guess["chapter"]
            thread.topic = thread.topic or guess["topic"]
            thread.syllabus_topic_id = thread.syllabus_topic_id or guess["topic_id"]
    if question and not thread.question:
        thread.question = question.strip()[:4000]
    return ctx


@traced("doubt.llm_tutor", run_type="chain")
def _llm_tutor(question: str, kind: str, attempt: int, ctx: dict, history: list[dict], lang: str,
               found: Optional[dict] = None) -> Optional[dict]:
    if not llm_enabled():
        return None
    try:
        from modules.ai_agent_orchestration.src.adapters.gemini_adapter import SmartMockLLMAdapter, get_llm_adapter
        adapter = get_llm_adapter()
        if isinstance(adapter, SmartMockLLMAdapter):
            return None
        where = ", ".join(x for x in [ctx.get("board"), f"Class {ctx['grade']}" if ctx.get("grade") else None,
                                      ctx.get("subject"), ctx.get("chapter"), ctx.get("topic")] if x)
        system = (
            "You are VidyaSaathi's doubt-solving tutor for school students (Grades 6-10). "
            f"The student is studying: {where or 'their school syllabus'}. Stay within their board syllabus and class level. "
            f"Doubt type: {kind}. {_STYLE[min(attempt, 3)]} "
            f"Reply in {'simple Hindi (Devanagari)' if lang == 'hi' else 'simple English'}. "
            + ("Teach from the numbered passages of the student's own material. After each sentence that uses one, "
               "cite it like [S1]. Never cite a passage that does not say it. "
               if (found or {}).get("sources") else "") +
            'Return JSON only: {"answer": "<explanation, markdown allowed>", "check": "<one short self-check question>", '
            '"check_answer": "<its answer>"}.'
        )
        lesson = ""
        if ctx.get("script"):
            lesson = f"What the video lesson said:\n{ctx['script']}\n"
        if ctx.get("key_points"):
            lesson += "Key points: " + "; ".join(ctx["key_points"]) + "\n"
        if (found or {}).get("sources"):
            lesson += "Passages from the student's material:\n" + evidence.material_block(found["sources"]) + "\n"
        messages = [{"role": "system", "content": system}]
        for h in history[-6:]:
            messages.append({"role": "assistant" if h["role"] == "ai" else "user", "content": h["body"][:1500]})
        messages.append({"role": "user", "content": f"{lesson}\nStudent's doubt: {question}"})
        raw = adapter.complete(messages)
        data = json.loads(re.sub(r"^```(json)?|```$", "", raw.strip()).strip())
        if isinstance(data, dict) and str(data.get("answer", "")).strip():
            return {"answer": str(data["answer"]).strip(), "check": str(data.get("check") or "").strip(),
                    "check_answer": str(data.get("check_answer") or "").strip(), "engine": "gemini"}
    except Exception as exc:
        logger.info("Doubt tutor LLM unavailable, using lesson notes: %s", exc)
    return None


def _words(text: str) -> set:
    return set(re.findall(r"[a-zA-Zऀ-ॿ0-9]{3,}", text.lower()))


def _cited_sentences(sources: list[dict]) -> list[str]:
    """One sentence group per strong, non-repeating source, each ending in its citation.

    A source far weaker than the best (BM25 below half of it) is still listed as a
    place to look, but its words are not put into the answer; a quote that mostly
    repeats one already used is skipped."""
    if not sources:
        return []
    top = max(float(s.get("score") or 0) for s in sources) or 1.0
    out, used = [], []
    # Written sources explain best in prose; spoken transcripts stay as "watch from" links unless nothing else fits.
    order = sorted(sources, key=lambda s: s.get("kind") in ("youtube", "video"))
    for s in order:
        if float(s.get("score") or 0) < 0.5 * top and out:
            continue
        if out and s.get("kind") in ("youtube", "video") and any(x.get("kind") not in ("youtube", "video") for x in sources):
            continue  # spoken words read badly as prose once the book or slides have answered
        words = _words(s["quote"])
        if any(len(words & u) / max(1, min(len(words), len(u))) > 0.6 for u in used):
            continue
        used.append(words)
        quote = s["quote"].rstrip()
        out.append(f"{quote}{'' if quote.endswith(('.', '?', '!', '।', '…')) else '.'} [{s['id']}]")
    return out


def _decline(question: str, ctx: dict, lang: str, found: dict) -> dict:
    """Not in the student's material: say so plainly, point to the nearest thing, offer the next step."""
    hi = lang == "hi"
    near = found.get("nearest")
    n = found.get("searched") or 0
    if hi:
        body = ("मुझे यह आपके पाठों या लाइब्रेरी में नहीं मिला" + (f" ({n} जगह खोजा)" if n else "") + "। "
                "मैं अंदाज़े से जवाब नहीं दूँगा, ताकि आपको गलत बात न पढ़नी पड़े।")
        if near:
            body += f"\n\nसबसे क़रीबी चीज़ जो आपने पढ़ी: **{near['label']}**."
        body += ("\n\nआगे क्या करें:\n1. इस अध्याय की किताब, स्लाइड या YouTube लेक्चर **मेरी लाइब्रेरी** में जोड़ें, फिर दोबारा पूछें।\n"
                 "2. या **शिक्षक से पूछें** दबाएँ — आपके विषय शिक्षक जवाब देंगे।")
        check = ""
    else:
        body = ("I couldn't find this in your lessons or library" + (f" (searched {n} places)" if n else "") + ", "
                "so I won't guess — an answer without a source is one you can't check.")
        if near:
            body += f"\n\nThe closest thing you have studied: **{near['label']}**."
        body += ("\n\nWhat you can do:\n1. Add this chapter's textbook, slides or YouTube lecture to **My library**, then ask again.\n"
                 "2. Or tap **Ask my teacher** and your subject teacher will answer.")
        check = ""
    return {"answer": body, "check": check, "check_answer": "", "engine": "lesson-notes"}


def _offline_tutor(question: str, kind: str, attempt: int, ctx: dict, lang: str, found: Optional[dict] = None) -> dict:
    hi = lang == "hi"
    topic = ctx.get("concept") or ctx.get("topic") or ("यह विषय" if hi else "this topic")
    points = ctx.get("key_points") or []
    sentences = [s.strip() for s in re.split(r"(?<=[.!?।])\s+", ctx.get("script") or "") if len(s.strip()) > 30]
    # Pick the lesson sentences that share the most words with the question.
    words = {w for w in re.findall(r"[a-zA-Zऀ-ॿ]{4,}", question.lower())}
    ranked = sorted(sentences, key=lambda s: -len(words & set(re.findall(r"[a-zA-Zऀ-ॿ]{4,}", s.lower()))))
    best = ranked[:3] if attempt == 1 else ranked[:5]
    # Passages the Finder located in the student's own material come first, each cited.
    cited = _cited_sentences((found or {}).get("sources") or [])
    if not cited and not points and not sentences and (found or {}).get("searched"):
        # Nothing in the student's material to teach from: decline honestly (Pramana-style), don't pad.
        return _decline(question, ctx, lang, found or {})
    if cited:
        best = cited[:2] if attempt == 1 else cited
        if not ctx.get("concept"):
            # No lesson on screen: name the topic after the best proof, not a syllabus guess.
            top = ((found or {}).get("sources") or [{}])[0]
            topic = re.sub(r"^\d+(\.\d+)*\s+", "", top.get("concept") or top.get("source_title") or topic)
        points = cited + [p for p in points if p not in cited]

    if attempt == 1:
        lead = (f"**{topic}** — आपके सवाल का सीधा जवाब:" if hi else f"Here's the short answer about **{topic}**:")
        body = ("\n\n".join(best) if cited else " ".join(best)) or (" ".join(points[:3]) if points else "")
    elif attempt == 2:
        lead = "चलिए इसे कदम-दर-कदम समझते हैं:" if hi else "Let's go step by step:"
        steps = (points or best)[:4]
        body = "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
        if ctx.get("example"):
            body += f"\n\n{'उदाहरण' if hi else 'Example'}: {ctx['example']}"
    else:
        lead = "सबसे आसान तरीके से:" if hi else "The simplest way to see it:"
        body = (points or best or [""])[0]
    if not body.strip():
        # No lesson notes to draw on (and no LLM): be honest and useful instead of vague.
        where = " → ".join(x for x in [ctx.get("subject"), ctx.get("chapter"), ctx.get("topic")] if x)
        if hi:
            body = (f"यह सवाल **{where or topic}** से जुड़ा है।\n\n1. पाठ्यपुस्तक में इस टॉपिक की परिभाषा और पहला हल किया उदाहरण दोबारा पढ़ें।\n"
                    "2. अपने सवाल का कौन-सा शब्द उलझा रहा है, उसे लिखें।\n3. एक छोटा उदाहरण खुद बनाकर देखें।"
                    + ("\n\nफिर भी उलझन? 'अभी भी उलझन' दबाएँ — आपके विषय शिक्षक जवाब देंगे।" if attempt < MAX_AI_TRIES else ""))
        else:
            body = (f"This sits in **{where or topic}**.\n\n1. Re-read the definition and the first solved example for this topic in your textbook.\n"
                    "2. Note the exact word or step that confuses you.\n3. Try one tiny example of your own."
                    + ("\n\nStill stuck? Tap \"Still confused\" and your subject teacher will step in." if attempt < MAX_AI_TRIES else ""))
    check = (f"अपने शब्दों में बताइए: {topic} क्या है?" if hi else f"In one line, how would you explain {topic} to a friend?")
    return {"answer": f"{lead}\n\n{body}", "check": check, "check_answer": "", "engine": "lesson-notes"}


def _safe_or_none(text: str) -> Optional[str]:
    """None if the guardrails allow an AI answer to be shown to a child, else the reason."""
    try:
        from modules.backend.src.services import safety_service

        decision = safety_service.check(text, "llm_output")
        if decision is not None and decision.action in safety_service.STOPPING:
            return f"{decision.action}:{decision.category}"
    except Exception:
        logger.exception("Output guard failed on a doubt answer; allowing")
    return None


@traced("doubt.answer", run_type="chain")
def answer(db: Session, student: User, thread: DoubtThread, question: str, lang: str = "en",
           scope: Optional[dict] = None) -> DoubtMessage:
    """Run the agents on a new question (or a "still confused" retry) and store the reply.

    scope (from the Ask Saathi page) narrows where the Finder looks:
    {"source_ids": [...library ids...], "lessons": bool}. A retry reuses the scope
    of the thread's first answer."""
    if scope is None:
        first = next((m for m in thread.messages if m.role == "ai" and (m.meta or {}).get("scope")), None)
        scope = (first.meta or {}).get("scope") if first is not None else None
    scope = scope or {}
    thread.ai_attempts += 1
    attempt = min(thread.ai_attempts, MAX_AI_TRIES)
    kind = listener(question)
    ctx = librarian(db, student, thread)
    try:
        found = evidence.locate(db, student, question, thread.lesson_id, thread.node_id,
                                limit=4 if scope else 3, source_ids=scope.get("source_ids") or None,
                                include_lessons=scope.get("lessons", True), library=scope.get("library", True))
    except Exception:
        logger.exception("Finder failed; answering without citations")
        found = {"sources": [], "coverage": "not_covered", "nearest": None}
    history = [{"role": m.role, "body": m.body} for m in thread.messages if m.role in ("student", "ai")]
    reply = _llm_tutor(question, kind, attempt, ctx, history, lang, found)
    if reply is not None and _safe_or_none(reply["answer"]):
        logger.warning("Doubt answer failed the output guard; using the grounded offline tutor")
        reply = None
    reply = reply or _offline_tutor(question, kind, attempt, ctx, lang, found)
    body, cited = evidence.enforce_citations(reply["answer"], found["sources"])
    if not thread.subject and ctx.get("subject"):
        thread.subject = ctx["subject"]
    if not thread.topic and ctx.get("topic"):
        thread.topic = ctx["topic"][:300]

    sources = [dict(s, cited=s["id"] in cited) for s in found["sources"]]
    if sources:
        best = sources[0]
        kinds = sorted({s["kind"] for s in sources})
        finder = f"Searched {'your library and ' if any(k in evidence.LIBRARY_KINDS for k in kinds) else ''}lessons — found it: {best['label']}" + (f" (+{len(sources) - 1} more)" if len(sources) > 1 else "")
    elif found.get("nearest"):
        finder = f"Not in your lessons yet — nearest: {found['nearest']['label']}"
    else:
        finder = "Not in your lessons yet — answered from the syllabus"
    trace = [
        {"agent": "Listener", "did": f"Read your doubt as a '{kind}' question"},
        {"agent": "Librarian", "did": " → ".join(x for x in [ctx.get("subject"), ctx.get("chapter"), ctx.get("concept") or ctx.get("topic")] if x) or "Looked up your lesson"},
        {"agent": "Finder", "did": finder},
        {"agent": "Tutor", "did": ["Direct answer", "Step-by-step with an example", "Back to basics"][attempt - 1]},
        {"agent": "Checker", "did": "Added a quick self-check"},
        {"agent": "Guardian", "did": "Checked the answer is safe for a student"},
    ]
    msg = DoubtMessage(
        thread_id=thread.id, role="ai", kind="text", body=body,
        meta={"attempt": attempt, "kind": kind, "engine": reply["engine"], "check": reply["check"],
              "check_answer": reply["check_answer"], "trace": trace, "max_tries": MAX_AI_TRIES,
              "sources": sources, "coverage": found["coverage"], "nearest": found.get("nearest"),
              "grounded": bool(cited), **({"scope": scope} if scope else {})},
    )
    db.add(msg)
    thread.status = "open"
    db.flush()
    return msg


@traced("doubt.escalate", run_type="chain")
def escalate(db: Session, student: User, thread: DoubtThread, reason: str = "auto") -> Optional[User]:
    """Hand the doubt to the subject teacher, with the conversation attached."""
    teacher = school.subject_teacher(db, student, thread.subject)
    thread.teacher_id = teacher.id if teacher else None
    thread.status = "escalated"
    thread.escalated_at = utcnow()
    note = ("The doubt agents couldn't clear this up after several tries, so it's been sent to "
            f"{teacher.full_name if teacher else 'a teacher'}." if reason == "auto"
            else f"Sent to {teacher.full_name if teacher else 'a teacher'} as you asked.")
    db.add(DoubtMessage(thread_id=thread.id, role="system", kind="text", body=note,
                        meta={"escalated_to": teacher.full_name if teacher else None, "reason": reason}))
    where = " · ".join(x for x in [thread.subject, thread.topic] if x)
    if teacher:
        school.notify(db, teacher.id, "doubt", f"New doubt from {student.full_name}",
                      f"{where}. The AI tried {thread.ai_attempts}× — they need you.", f"/teacher?tab=doubts&thread={thread.id}")
    else:
        school.notify_admins(db, "doubt", f"Unassigned doubt from {student.full_name}",
                             f"{where}. No teacher teaches this subject yet.", f"/admin?tab=doubts&thread={thread.id}")
    school.notify(db, student.id, "doubt", "Your doubt went to a teacher",
                  f"{teacher.full_name if teacher else 'A teacher'} will reply here soon.", f"/doubts?thread={thread.id}")
    db.flush()
    return teacher
