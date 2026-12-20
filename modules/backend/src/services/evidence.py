"""Evidence: find exactly where the student's own material says something.

Every doubt answer and every mistake review points back to its proof:

  video     the second of a lesson video where it was said (from the captions;
            estimated from the script's position when a node has no captions)
  notes     a key point or worked example from the lesson's study notes
  document  the page or slide of the file the student uploaded (RAG chunks)
  library   the student's own study sources (services/library.py): the second
            of a YouTube lecture, the slide of the class deck, the page and
            section of the textbook, the heading of their notes

Everything here is deterministic and runs without a language model: passages
are ranked with BM25 over the same analyser the retrieval index uses, and a
question counts as "covered" only when the best passage contains most of its
content words. The model (when there is one) may only cite what this module
found; `enforce_citations` drops any citation it invents.
"""
from __future__ import annotations

import logging
import math
import re
from pathlib import Path
from typing import Iterable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.backend.src.config import settings
from modules.backend.src.db.models import Document, Lesson, LessonNodeRow, User

logger = logging.getLogger(__name__)

# Coverage bands on the share of the question's content terms found in the best passage.
COVERED_AT = 0.5
PARTIAL_AT = 0.25
MAX_LESSONS = 15          # most recent lessons searched besides the one the doubt came from
WINDOW = 3                # caption cues joined into one citable passage
_K1, _B = 1.2, 0.75       # BM25 parameters (same as the retrieval index)
_SENTENCE = re.compile(r"(?<=[.!?।])\s+")


def _analyze(text: str) -> list[str]:
    from modules.rag.src.retrieval.lexical import analyze

    return analyze(text)


def clock(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 60}:{s % 60:02d}"


# ---------------------------------------------------------------------------
# Passages ("units") a citation can point at
# ---------------------------------------------------------------------------

def _vtt_time(stamp: str) -> float:
    parts = stamp.strip().replace(",", ".").split(":")
    total = 0.0
    for p in parts:
        total = total * 60 + float(p)
    return total


def parse_vtt(text: str) -> list[tuple[float, float, str]]:
    """WEBVTT -> [(start_sec, end_sec, text)]; tolerant of SRT-style commas and cue ids."""
    cues: list[tuple[float, float, str]] = []
    for block in re.split(r"\n\s*\n", text.replace("\r", "")):
        lines = [l.strip() for l in block.strip().split("\n") if l.strip()]
        for i, line in enumerate(lines):
            if "-->" in line:
                start, _, end = line.partition("-->")
                try:
                    a, b = _vtt_time(start), _vtt_time(end.split()[0])
                except (ValueError, IndexError):
                    break
                body = " ".join(lines[i + 1:]).strip()
                body = re.sub(r"<[^>]+>", "", body)
                if body:
                    cues.append((a, b, body))
                break
    return cues


def _caption_file(lesson_id: str, node_id: str) -> Optional[Path]:
    folder = settings.media_root / lesson_id
    if not folder.is_dir():
        return None
    matches = list(folder.glob(f"{node_id}_*.vtt"))
    return max(matches, key=lambda p: p.stat().st_mtime) if matches else None


def _base(lesson: Lesson, node: LessonNodeRow) -> dict:
    return {"lesson_id": lesson.id, "lesson_title": lesson.title, "node_id": node.node_id, "concept": node.concept}


def video_units(lesson: Lesson, node: LessonNodeRow) -> list[dict]:
    """Citable stretches of one node's video, each with the second it starts at."""
    units: list[dict] = []
    path = _caption_file(lesson.id, node.node_id)
    cues: list[tuple[float, float, str]] = []
    if path is not None:
        try:
            cues = parse_vtt(path.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            cues = []
    if cues:
        step = max(1, WINDOW - 1)
        for i in range(0, len(cues), step):
            window = cues[i:i + WINDOW]
            units.append({**_base(lesson, node), "kind": "video", "approx": False,
                          "t_start": round(window[0][0], 1), "t_end": round(window[-1][1], 1),
                          "text": " ".join(c[2] for c in window), "video_url": node.video_url})
        return units
    # No captions: place each script sentence by its share of the narration.
    script = (node.script_text or "").strip()
    if not script:
        return units
    sentences = [s.strip() for s in _SENTENCE.split(script) if len(s.strip()) > 20]
    total = max(1, len(script))
    duration = float(node.duration_sec or 0.0)
    offset = 0
    for i in range(0, len(sentences), 2):
        chunk = " ".join(sentences[i:i + 2])
        pos = script.find(sentences[i], offset)
        offset = pos if pos >= 0 else offset
        start = duration * offset / total if duration else None
        units.append({**_base(lesson, node), "kind": "video" if node.video_url else "script", "approx": True,
                      "t_start": round(start, 1) if start is not None else None, "t_end": None,
                      "text": chunk, "video_url": node.video_url})
    return units


def note_units(lesson: Lesson, node: LessonNodeRow) -> list[dict]:
    notes = node.notes_json or {}
    out = [{**_base(lesson, node), "kind": "notes", "text": str(p)} for p in (notes.get("key_points") or []) if p]
    if notes.get("example"):
        out.append({**_base(lesson, node), "kind": "notes", "text": f"Example: {notes['example']}", "example": True})
    return out


def document_units(db: Session, lesson: Lesson, query: str, top_k: int = 3) -> list[dict]:
    """Passages of the uploaded file behind a lesson, with page/slide and section."""
    if not lesson.document_id:
        return []
    doc = db.get(Document, lesson.document_id)
    if doc is None or doc.status != "ready":
        return []
    try:
        from modules.backend.src.integrations.container import get_services

        rag = get_services()["rag_service"]
        result = rag.retrieve_context(document_id=doc.id, query_text=query, top_k=top_k)
    except Exception as exc:  # retrieval must never break an answer
        logger.info("Document evidence unavailable for %s: %s", doc.id, exc)
        return []
    return [{"kind": "document", "lesson_id": lesson.id, "lesson_title": lesson.title, "node_id": None,
             "concept": c.section_title or doc.filename, "text": c.text, "page": c.page_or_slide,
             "section": c.section_title, "document_id": doc.id, "document": doc.filename}
            for c in (result.chunks or [])]


# ---------------------------------------------------------------------------
# Ranking
# ---------------------------------------------------------------------------

def rank(query: str, units: list[dict], boost: Optional[dict] = None) -> list[tuple[float, float, dict]]:
    """BM25 over the units -> [(score, coverage, unit)], best first.

    coverage is the share of the query's distinct terms that the unit contains;
    it decides whether the material answers the question at all.
    """
    q_terms = set(_analyze(query))
    if not q_terms or not units:
        return []
    docs = [_analyze(u["text"]) for u in units]
    n = len(docs)
    avgdl = sum(len(d) for d in docs) / n or 1.0
    df = {t: sum(1 for d in docs if t in d) for t in q_terms}
    out = []
    for unit, terms in zip(units, docs):
        if not terms:
            continue
        tf: dict[str, int] = {}
        for t in terms:
            if t in q_terms:
                tf[t] = tf.get(t, 0) + 1
        if not tf:
            continue
        score = 0.0
        for t, f in tf.items():
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            score += idf * f * (_K1 + 1) / (f + _K1 * (1 - _B + _B * len(terms) / avgdl))
        score *= (boost or {}).get(_where(unit), 1.0) * (boost or {}).get(unit.get("lesson_id"), 1.0)
        out.append((score, len(tf) / len(q_terms), unit))
    out.sort(key=lambda x: -x[0])
    return out


def _where(unit: dict) -> str:
    if unit.get("source_id"):
        return f"src:{unit['source_id']}"
    return f"{unit.get('lesson_id')}:{unit.get('node_id')}"


LIBRARY_KINDS = ("youtube", "slides", "textbook", "upload")
PER_SOURCE = 2            # at most this many places cited from one library source


def best_excerpt(text: str, query: str, limit: int = 280) -> str:
    """The sentence(s) of a passage that share the most words with the query."""
    sentences = [s.strip() for s in _SENTENCE.split(text) if s.strip()] or [text]
    wanted = set(_analyze(query))
    best = max(range(len(sentences)), key=lambda i: (len(wanted & set(_analyze(sentences[i]))), -i))
    excerpt = sentences[best]
    if len(excerpt) < 110 and best + 1 < len(sentences):
        excerpt += " " + sentences[best + 1]
    if len(excerpt) > limit:
        excerpt = excerpt[: limit - 1].rsplit(" ", 1)[0] + "…"
    return excerpt


def _label(unit: dict) -> str:
    kind = unit["kind"]
    if kind in LIBRARY_KINDS:
        title = unit.get("source_title") or "Your source"
        if kind == "youtube":
            return f"YouTube · {title}" + (f" · {clock(unit['t_start'])}" if unit.get("t_start") is not None else "")
        if kind == "slides":
            where = f"slide {unit['slide']}" if unit.get("slide") else (f"p. {unit['page']}" if unit.get("page") else "")
            return " · ".join(x for x in ["Slides", title, where, unit.get("section")] if x)
        where = f"p. {unit['page']}" if unit.get("page") else ""
        lead = "Textbook" if kind == "textbook" else "Your notes"
        return " · ".join(x for x in [lead, title, where, f"§ {unit['section']}" if unit.get("section") else None] if x)
    if kind == "video":
        when = clock(unit["t_start"]) if unit.get("t_start") is not None else ""
        return f"Video · {unit['concept']}" + (f" · {'~' if unit.get('approx') else ''}{when}" if when else "")
    if kind == "script":
        return f"Lesson script · {unit['concept']}"
    if kind == "notes":
        return f"Notes · {unit['concept']}" + (" · worked example" if unit.get("example") else "")
    where = f"p. {unit['page']}" if unit.get("page") else ""
    return " · ".join(x for x in [unit.get("document") or "Your file", where, unit.get("section")] if x)


def as_source(index: int, unit: dict, query: str, score: float, coverage: float) -> dict:
    out = {k: unit.get(k) for k in ("kind", "lesson_id", "lesson_title", "node_id", "concept", "t_start", "t_end",
                                    "approx", "video_url", "page", "section", "document", "document_id",
                                    "source_id", "source_title", "source_kind", "slide", "video_id", "url", "has_file", "filename")
           if unit.get(k) is not None}
    # A slide or a short passage is quoted whole: a fragment of it reads as nonsense.
    whole = unit["kind"] in LIBRARY_KINDS and (unit["kind"] == "slides" or len(unit["text"]) <= 260)
    out.update(id=f"S{index}", label=_label(unit), quote=unit["text"].strip() if whole else best_excerpt(unit["text"], query),
               score=round(score, 3), coverage=round(coverage, 2))
    if unit["kind"] == "youtube" and unit.get("video_id"):
        t = int(unit.get("t_start") or 0)
        out["watch_url"] = f"https://www.youtube.com/watch?v={unit['video_id']}&t={t}s"
        out["embed_url"] = f"https://www.youtube-nocookie.com/embed/{unit['video_id']}?start={t}&autoplay=1&rel=0"
    return out


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

def _lessons_for(db: Session, user: User, lesson_id: Optional[str]) -> list[Lesson]:
    recent = db.scalars(select(Lesson).where(Lesson.user_id == user.id)
                        .order_by(Lesson.updated_at.desc()).limit(MAX_LESSONS)).all()
    first = db.get(Lesson, lesson_id) if lesson_id else None
    if first is not None and first.user_id != user.id:
        first = None
    return ([first] if first else []) + [l for l in recent if not first or l.id != first.id]


def locate(db: Session, user: User, query: str, lesson_id: Optional[str] = None, node_id: Optional[str] = None,
           limit: int = 3, lessons: Optional[Iterable[Lesson]] = None, library: bool = True,
           source_ids: Optional[list[str]] = None, include_lessons: bool = True) -> dict:
    """Where the student's material answers `query`.

    Returns {"sources": [...], "coverage": covered|partial|not_covered, "nearest": source|None}.
    Sources come from at most `limit` different places, video first when it is as good.
    """
    lessons = list(lessons) if lessons is not None else _lessons_for(db, user, lesson_id)
    if not include_lessons:
        lessons = []
    units: list[dict] = []
    if library:
        try:
            from modules.backend.src.services import library as library_service

            units += library_service.units(library_service.sources_for(db, user, source_ids))
        except Exception:
            logger.exception("Library evidence unavailable; using lessons only")
    for lesson in lessons:
        for node in sorted(lesson.nodes, key=lambda n: n.position):
            if node.script_text or node.notes_json:
                units += video_units(lesson, node) + note_units(lesson, node)
    if lessons and lessons[0].document_id:
        units += document_units(db, lessons[0], query)
    boost = {}
    if lesson_id:
        boost[lesson_id] = 1.3
        if node_id:
            boost[f"{lesson_id}:{node_id}"] = 1.3
    ranked = rank(query, units, boost)
    searched = len(lessons) + len({u["source_id"] for u in units if u.get("source_id")})
    if not ranked:
        return {"sources": [], "coverage": "not_covered", "nearest": None, "searched": searched}

    picked, seen = [], set()
    per_source: dict[str, int] = {}
    top_cov = max(c for _, c, _ in ranked[:5])
    for score, cov, unit in ranked:
        key = (unit["kind"], _where(unit), unit.get("page"), unit.get("slide"), unit.get("t_start") if unit.get("source_id") else None)
        if key in seen or cov < PARTIAL_AT:
            continue
        if unit.get("source_id"):
            if per_source.get(unit["source_id"], 0) >= PER_SOURCE:
                continue
            per_source[unit["source_id"]] = per_source.get(unit["source_id"], 0) + 1
        seen.add(key)
        picked.append((score, cov, unit))
        if len(picked) >= limit:
            break
    coverage = "covered" if top_cov >= COVERED_AT else "partial" if top_cov >= PARTIAL_AT else "not_covered"
    sources = [as_source(i, u, query, s, c) for i, (s, c, u) in enumerate(picked, start=1)]
    nearest = None if sources else as_source(1, ranked[0][2], query, ranked[0][0], ranked[0][1])
    return {"sources": sources, "coverage": coverage, "nearest": nearest, "searched": searched}


def material_block(sources: list[dict]) -> str:
    """The found passages, numbered for a model prompt: [S1] (Video · Photosynthesis · 1:23) "…"."""
    return "\n".join(f"[{s['id']}] ({s['label']}) {s['quote']}" for s in sources)


_CITE = re.compile(r"\[(S\d+)\]")


def enforce_citations(answer: str, sources: list[dict]) -> tuple[str, list[str]]:
    """Keep only citations that point at a real source; return (answer, cited ids in order)."""
    valid = {s["id"] for s in sources}
    cited: list[str] = []

    def keep(m: re.Match) -> str:
        sid = m.group(1)
        if sid not in valid:
            return ""
        if sid not in cited:
            cited.append(sid)
        return m.group(0)

    cleaned = re.sub(r"[ \t]+([.,;:!?])", r"\1", _CITE.sub(keep, answer)).strip()
    return cleaned, cited
