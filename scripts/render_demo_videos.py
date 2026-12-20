"""Render real teacher videos for lesson nodes that have a script but no video.

Seeded demo lessons carry scripts and notes but were never rendered, so
"Play" on them had nothing to show. This runs the same local pipeline the
classroom uses (edge-tts voice + avatar + ffmpeg compositor) on the SAVED
script — no LLM call — and records the file exactly like a live lesson.

    .venv/bin/python scripts/render_demo_videos.py [--email demo@vidyasaathi.in] [--limit 12]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import select  # noqa: E402

from modules.backend.src.db.base import SessionLocal, init_db  # noqa: E402
from modules.backend.src.db.models import Lesson, LessonNodeRow, User  # noqa: E402
from modules.backend.src.services import lesson_service  # noqa: E402


def _visual(node: LessonNodeRow) -> dict:
    if node.visual_json and node.visual_json.get("type"):
        return node.visual_json
    pts = list((node.notes_json or {}).get("key_points") or [])[:4]
    return {"type": "diagram", "content": {"title": node.concept, "points": pts}, "steps": pts or None}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", default="demo@vidyasaathi.in")
    ap.add_argument("--limit", type=int, default=12)
    args = ap.parse_args()

    from modules.avatar_voice.src.service import AvatarVoiceService

    init_db()
    svc = AvatarVoiceService()
    done = 0
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == args.email))
        if not user:
            sys.exit(f"no user {args.email}")
        rows = db.execute(
            select(Lesson, LessonNodeRow)
            .join(LessonNodeRow, LessonNodeRow.lesson_id == Lesson.id)
            .where(Lesson.user_id == user.id, LessonNodeRow.script_text.is_not(None))
            .order_by(Lesson.created_at.desc(), LessonNodeRow.position)
        ).all()
        for lesson, node in rows:
            if done >= args.limit:
                break
            if node.video_path and Path(node.video_path).exists():
                continue
            seg = {"node_id": node.node_id, "script_text": node.script_text,
                   "language": getattr(lesson, "language", None) or "en",
                   "visual_spec": _visual(node), "avatar_cue": "neutral"}
            try:
                out = svc.render_segment_sync(seg)
            except Exception as exc:  # keep going; one bad node shouldn't stop the rest
                print(f"  ✗ {lesson.title} / {node.concept}: {exc}")
                continue
            prev = lesson.total_watch_sec
            lesson_service.attach_media(db, lesson, node.node_id, out.video_url,
                                        out.duration_sec, out.captions_vtt_url)
            lesson.total_watch_sec = prev  # a render is not watch time
            db.commit()
            done += 1
            print(f"  ✓ {lesson.title} / {node.concept}: {out.duration_sec:.0f}s")
    print(f"rendered {done} video(s)")


if __name__ == "__main__":
    main()
