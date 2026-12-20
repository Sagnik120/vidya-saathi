"""My Library: study sources the student brings, made citable.

A student learns from more than our lesson videos: the YouTube lecture their
teacher shared, the class slides, the textbook PDF, their own notes. Each one is
parsed once, here, into short passages that carry their exact place:

  youtube   the second of the video   (from the transcript's timestamps)
  slides    the slide number and its title
  textbook  the page and the section heading it sits under
  notes     the section heading (and page, for a PDF)

The doubt tutor and the test review then cite these passages exactly like the
lesson videos: "watch from 3:42", "slide 7 · Newton's second law",
"p. 112 · §9.4 Second law of motion". Everything is deterministic and offline:
no language model is called to ingest a source. Fetching a YouTube transcript
needs the network; when that fails the student pastes the transcript instead
(YouTube → "…more" → "Show transcript" → copy).
"""
from __future__ import annotations

import html
import json
import logging
import re
import uuid
from pathlib import Path
from typing import Iterable, Optional
from xml.etree import ElementTree

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.backend.src.config import settings
from modules.backend.src.db.models import StudySource, User

logger = logging.getLogger(__name__)

KINDS = ("youtube", "slides", "textbook", "notes")
FILE_EXT = {".pdf", ".pptx", ".docx", ".txt", ".md"}
FILE_MAX = 25 * 1024 * 1024
MAX_SOURCES = 40
PASSAGE_WORDS = 90          # target size of a text passage
CUE_SECONDS = 30.0          # a video passage spans about this long
CUE_WORDS = 70

# Evidence kind of each source kind (the student's "notes" must not collide with lesson notes).
UNIT_KIND = {"youtube": "youtube", "slides": "slides", "textbook": "textbook", "notes": "upload"}

_YT_ID = re.compile(r"(?:v=|/shorts/|/embed/|/live/|youtu\.be/|/v/)([A-Za-z0-9_-]{11})")
_STAMP = re.compile(r"^[\[(]?((?:\d{1,2}:)?\d{1,2}:\d{2})(?:[.,]\d+)?[\])]?\s*[-–:]?\s*(.*)$")
_HEADING = re.compile(r"^(?:chapter\s+\d+|unit\s+\d+|\d{1,2}(?:\.\d{1,2}){0,2}\s+[A-Z(]|[A-Z][A-Z0-9 ,:'()\-]{4,60}$)", re.I)


class LibraryError(ValueError):
    """A source the student gave could not be read; the message is shown to them."""


# ---------------------------------------------------------------------------
# YouTube
# ---------------------------------------------------------------------------

def youtube_id(url: str) -> Optional[str]:
    url = (url or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url):
        return url
    m = _YT_ID.search(url)
    return m.group(1) if m else None


def _seconds(stamp: str) -> float:
    total = 0.0
    for part in stamp.split(":"):
        total = total * 60 + float(part)
    return total


def parse_transcript(text: str) -> list[tuple[float, float, str]]:
    """A pasted transcript -> [(start, end, text)].

    Accepts WEBVTT/SRT, "0:15 text" / "[00:15] text" lines, and YouTube's own
    "Show transcript" copy, where each timestamp sits on its own line above its text.
    """
    text = (text or "").replace("\r", "").strip()
    if not text:
        return []
    if "-->" in text:
        from modules.backend.src.services.evidence import parse_vtt

        return parse_vtt(text)
    cues: list[list] = []
    for raw in text.split("\n"):
        line = raw.strip()
        if not line or line.upper() == "WEBVTT":
            continue
        m = _STAMP.match(line)
        if m:
            cues.append([_seconds(m.group(1)), None, m.group(2).strip()])
        elif cues:
            cues[-1][2] = f"{cues[-1][2]} {line}".strip()
    cues = [c for c in cues if c[2]]
    for i, c in enumerate(cues):
        c[1] = cues[i + 1][0] if i + 1 < len(cues) else c[0] + max(4.0, len(c[2].split()) / 2.5)
    return [(float(a), float(b), html.unescape(t)) for a, b, t in cues]


def _timedtext_xml(xml: str) -> list[tuple[float, float, str]]:
    root = ElementTree.fromstring(xml)
    out = []
    for node in root.iter():
        if node.tag in ("text", "p") and (node.text or "".join(node.itertext())).strip():
            start = float(node.get("start") or int(node.get("t", 0)) / 1000)
            dur = float(node.get("dur") or int(node.get("d", 0)) / 1000 or 3)
            out.append((start, start + dur, html.unescape(" ".join("".join(node.itertext()).split()))))
    return out


def oembed_title(video_id: str, timeout: float = 5.0) -> Optional[str]:
    try:
        import httpx

        r = httpx.get("https://www.youtube.com/oembed", timeout=timeout,
                      params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"})
        return r.json().get("title") if r.status_code == 200 else None
    except Exception:
        return None


def _best_transcript(api, video_id: str) -> list[tuple[float, float, str]]:
    """The most useful caption track of a video: human English, auto English, Hindi,
    then any language (translated to English when YouTube offers it)."""
    tracks = list(api.list(video_id))
    if not tracks:
        return []

    def rank(t) -> tuple:
        code = (t.language_code or "").lower()
        return (0 if code.startswith("en") else 1 if code.startswith("hi") else 2, 1 if t.is_generated else 0)

    tracks.sort(key=rank)
    choice = tracks[0]
    if not choice.language_code.lower().startswith(("en", "hi")) and getattr(choice, "is_translatable", False):
        try:
            choice = choice.translate("en")
        except Exception:
            pass
    fetched = choice.fetch()
    return [(float(s.start), float(s.start + s.duration), " ".join(html.unescape(s.text).split()))
            for s in fetched if s.text and s.text.strip()]


def fetch_youtube(video_id: str, timeout: float = 8.0) -> tuple[Optional[str], list[tuple[float, float, str]]]:
    """(title, cues) from YouTube. Either may be empty: the network and YouTube are not guaranteed."""
    title: Optional[str] = None
    cues: list[tuple[float, float, str]] = []
    try:
        import httpx
    except ImportError:  # pragma: no cover
        return None, []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; VidyaSaathi-library/1.0)", "Accept-Language": "en"}
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers=headers) as client:
            try:
                r = client.get("https://www.youtube.com/oembed",
                               params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"})
                if r.status_code == 200:
                    title = r.json().get("title")
            except Exception:
                pass
            try:  # the maintained library, when installed, handles YouTube's changes best
                from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore

                cues = _best_transcript(YouTubeTranscriptApi(), video_id)
                if cues:
                    return title, cues
            except Exception:
                pass
            page = client.get(f"https://www.youtube.com/watch?v={video_id}").text
            m = re.search(r'"captionTracks":(\[.*?\])', page)
            if m:
                tracks = json.loads(m.group(1))
                track = next((t for t in tracks if str(t.get("languageCode", "")).startswith("en")), tracks[0] if tracks else None)
                if track and track.get("baseUrl"):
                    xml = client.get(track["baseUrl"].replace("\\u0026", "&")).text
                    if xml.strip():
                        cues = _timedtext_xml(xml)
    except Exception as exc:
        logger.info("YouTube fetch failed for %s: %s", video_id, exc)
    return title, cues


def cue_passages(cues: Iterable[tuple[float, float, str]]) -> list[dict]:
    """Join caption cues into ~30-second passages, each starting at its first cue."""
    out: list[dict] = []
    cur: list[tuple[float, float, str]] = []

    def flush():
        if cur:
            out.append({"text": " ".join(c[2] for c in cur).strip(), "t_start": round(cur[0][0], 1), "t_end": round(cur[-1][1], 1)})

    for cue in cues:
        cur.append(cue)
        words = sum(len(c[2].split()) for c in cur)
        if cue[1] - cur[0][0] >= CUE_SECONDS or words >= CUE_WORDS or re.search(r"[.!?]$", cue[2]) and words >= CUE_WORDS * 0.6:
            flush()
            cur = []
    flush()
    return [p for p in out if p["text"]]


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------

def _clean(text: str) -> str:
    text = text.replace("\u00ad", "").replace("\ufb01", "fi").replace("\ufb02", "fl")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # words hyphenated across lines
    return text


def _is_heading(line: str) -> bool:
    line = line.strip()
    if not 3 <= len(line) <= 80 or line.endswith((".", ",", ";")) or len(line.split()) > 10:
        return False
    return bool(_HEADING.match(line))


def split_text(text: str, base: dict, section: Optional[str] = None) -> tuple[list[dict], Optional[str]]:
    """Text -> passages of ~PASSAGE_WORDS words that never cross a heading.
    Returns the passages and the section heading in force at the end (it carries to the next page)."""
    passages: list[dict] = []
    buf: list[str] = []

    def flush():
        body = " ".join(" ".join(buf).split())
        if len(body.split()) >= 6:
            passages.append({**base, "text": body, **({"section": section} if section else {})})
        buf.clear()

    for raw in _clean(text).split("\n"):
        marked = raw.strip().startswith("#")
        line = raw.strip().lstrip("#").strip()
        if not line:
            if len(" ".join(buf).split()) >= PASSAGE_WORDS * 0.6:
                flush()
            continue
        if marked or _is_heading(line):
            flush()
            section = line[:120]
            continue
        buf.append(line)
        if len(" ".join(buf).split()) >= PASSAGE_WORDS:
            flush()
    flush()
    return passages, section


def parse_pdf(path: Path, slides: bool = False) -> list[dict]:
    from pypdf import PdfReader

    try:
        reader = PdfReader(str(path))
    except Exception as exc:
        raise LibraryError("This PDF could not be opened. Is it password-protected or damaged?") from exc
    out: list[dict] = []
    section = None
    for i, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        if slides:
            lines = [l.strip() for l in text.split("\n") if l.strip()]
            if lines:
                out.append({"slide": i, "section": lines[0][:120], "text": " ".join(" ".join(lines).split())})
            continue
        parts, section = split_text(text, {"page": i}, section)
        out.extend(parts)
    return out


def parse_pptx(path: Path) -> list[dict]:
    from pptx import Presentation

    try:
        deck = Presentation(str(path))
    except Exception as exc:
        raise LibraryError("These slides could not be opened.") from exc
    out = []
    for i, slide in enumerate(deck.slides, start=1):
        title = ""
        if slide.shapes.title is not None and slide.shapes.title.has_text_frame:
            title = slide.shapes.title.text_frame.text.strip()
        bits = []
        for shape in slide.shapes:
            if shape.has_text_frame and shape != slide.shapes.title:
                bits.extend(p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip())
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            note = slide.notes_slide.notes_text_frame.text.strip()
            if note:
                bits.append(note)
        body = " ".join(" ".join([title + ("." if title and not title.endswith((".", "?", "!")) else "")] + bits).split())
        if body:
            out.append({"slide": i, "section": title[:120] or None, "text": body})
    return out


def parse_docx(path: Path) -> list[dict]:
    import docx

    try:
        document = docx.Document(str(path))
    except Exception as exc:
        raise LibraryError("This Word file could not be opened.") from exc
    out, section, buf = [], None, []

    def flush():
        body = " ".join(" ".join(buf).split())
        if len(body.split()) >= 6:
            out.append({"text": body, **({"section": section} if section else {})})
        buf.clear()

    for para in document.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        if (para.style is not None and str(para.style.name).lower().startswith(("heading", "title"))) or _is_heading(text):
            flush()
            section = text[:120]
            continue
        buf.append(text)
        if len(" ".join(buf).split()) >= PASSAGE_WORDS:
            flush()
    flush()
    return out


def parse_file(path: Path, kind: str) -> list[dict]:
    ext = path.suffix.lower()
    if ext == ".pdf":
        return parse_pdf(path, slides=kind == "slides")
    if ext == ".pptx":
        return parse_pptx(path)
    if ext == ".docx":
        return parse_docx(path)
    if ext in (".txt", ".md"):
        return split_text(path.read_text(encoding="utf-8", errors="ignore"), {})[0]
    raise LibraryError(f"Allowed file types: {', '.join(sorted(FILE_EXT))}.")


def guess_kind(filename: str) -> str:
    name = filename.lower()
    if name.endswith(".pptx") or re.search(r"slide|deck|ppt|lecture", name):
        return "slides"
    if re.search(r"textbook|book|ncert|chapter|ch\d|lesson", name) and name.endswith(".pdf"):
        return "textbook"
    return "notes" if not name.endswith(".pdf") else "textbook"


# ---------------------------------------------------------------------------
# Store
# ---------------------------------------------------------------------------

def _folder(user_id: str) -> Path:
    path = settings.upload_root / "library" / user_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def _check_room(db: Session, user: User) -> None:
    count = len(db.scalars(select(StudySource.id).where(StudySource.user_id == user.id)).all())
    if count >= MAX_SOURCES:
        raise LibraryError(f"Your library holds up to {MAX_SOURCES} sources. Remove one to add another.")


def add_youtube(db: Session, user: User, url: str, transcript: str = "", title: str = "",
                subject: Optional[str] = None, chapter: Optional[str] = None, fetch: bool = True) -> StudySource:
    vid = youtube_id(url)
    if not vid:
        raise LibraryError("That doesn't look like a YouTube link. Paste the address of the video.")
    _check_room(db, user)
    cues = parse_transcript(transcript) if transcript.strip() else []
    fetched_title = None
    how = "pasted"
    if not cues and fetch:
        fetched_title, cues = fetch_youtube(vid)
        how = "fetched"
    elif fetch and not title:
        fetched_title = oembed_title(vid)
    if not cues:
        raise LibraryError("Couldn't get this video's transcript automatically. On YouTube open the video → "
                           "'…more' → 'Show transcript', copy it, and paste it here.")
    passages = cue_passages(cues)
    src = StudySource(user_id=user.id, kind="youtube", title=(title or fetched_title or f"YouTube video {vid}")[:300],
                      url=f"https://www.youtube.com/watch?v={vid}", video_id=vid, subject=subject, chapter=chapter,
                      passages=passages, meta={"transcript": how, "cues": len(cues),
                                               "duration_sec": round(cues[-1][1], 1) if cues else None})
    db.add(src)
    db.flush()
    return src


def add_file(db: Session, user: User, filename: str, data: bytes, kind: Optional[str] = None, title: str = "",
             subject: Optional[str] = None, chapter: Optional[str] = None) -> StudySource:
    name = Path(filename or "file").name[:200]
    ext = Path(name).suffix.lower()
    if ext not in FILE_EXT:
        raise LibraryError(f"Allowed file types: {', '.join(sorted(FILE_EXT))}.")
    if len(data) > FILE_MAX:
        raise LibraryError(f"File is over {FILE_MAX // (1024 * 1024)} MB.")
    if not data:
        raise LibraryError("The file is empty.")
    _check_room(db, user)
    kind = kind if kind in KINDS and kind != "youtube" else guess_kind(name)
    dest = _folder(user.id) / f"{uuid.uuid4().hex}{ext}"
    dest.write_bytes(data)
    try:
        passages = parse_file(dest, kind)
    except LibraryError:
        dest.unlink(missing_ok=True)
        raise
    if not passages:
        dest.unlink(missing_ok=True)
        raise LibraryError("No text could be read from this file. If it's a scanned PDF, upload a text PDF or the slides instead.")
    pages = sorted({p["page"] for p in passages if p.get("page")})
    slides = sorted({p["slide"] for p in passages if p.get("slide")})
    clean_title = title.strip() or re.sub(r"[_\-]+", " ", Path(name).stem).strip().title()
    src = StudySource(user_id=user.id, kind=kind, title=clean_title[:300], filename=name, file_path=str(dest),
                      subject=subject, chapter=chapter, passages=passages,
                      meta={"pages": len(pages) or None, "slides": len(slides) or None,
                            "sections": len({p.get("section") for p in passages if p.get("section")})})
    db.add(src)
    db.flush()
    return src


def add_text(db: Session, user: User, title: str, text: str, subject: Optional[str] = None,
             chapter: Optional[str] = None) -> StudySource:
    _check_room(db, user)
    passages = split_text(text, {})[0]
    if not passages:
        raise LibraryError("Write or paste at least a few sentences of notes.")
    src = StudySource(user_id=user.id, kind="notes", title=(title.strip() or "My notes")[:300], subject=subject,
                      chapter=chapter, passages=passages, meta={"typed": True})
    db.add(src)
    db.flush()
    return src


def remove(db: Session, src: StudySource) -> None:
    if src.file_path:
        Path(src.file_path).unlink(missing_ok=True)
    db.delete(src)


def sources_for(db: Session, user: User, ids: Optional[Iterable[str]] = None) -> list[StudySource]:
    q = select(StudySource).where(StudySource.user_id == user.id, StudySource.status == "ready")
    wanted = [i for i in (ids or []) if i]
    if wanted:
        q = q.where(StudySource.id.in_(wanted))
    return list(db.scalars(q.order_by(StudySource.created_at.desc())).all())


def units(sources: Iterable[StudySource]) -> list[dict]:
    """Passages as evidence units (see services/evidence.py)."""
    out = []
    for src in sources:
        kind = UNIT_KIND.get(src.kind, "upload")
        for i, p in enumerate(src.passages or []):
            out.append({
                "kind": kind, "source_id": src.id, "source_title": src.title, "source_kind": src.kind,
                "lesson_id": None, "node_id": None, "concept": p.get("section") or src.chapter or src.title,
                "text": p.get("text", ""), "t_start": p.get("t_start"), "t_end": p.get("t_end"),
                "page": p.get("page"), "slide": p.get("slide"), "section": p.get("section"),
                "video_id": src.video_id, "url": src.url, "has_file": bool(src.file_path), "passage": i,
                "filename": src.filename,
                "approx": False if kind == "youtube" else None,
            })
    return out


def out(src: StudySource, with_passages: bool = False) -> dict:
    meta = src.meta or {}
    d = {
        "id": src.id, "kind": src.kind, "title": src.title, "url": src.url, "video_id": src.video_id,
        "filename": src.filename, "subject": src.subject, "chapter": src.chapter, "status": src.status,
        "passages": len(src.passages or []), "meta": meta, "has_file": bool(src.file_path),
        "created_at": src.created_at.isoformat() if src.created_at else None,
        "sections": [s for s in dict.fromkeys(p.get("section") for p in (src.passages or [])) if s][:12],
    }
    if with_passages:
        d["items"] = src.passages
    return d
