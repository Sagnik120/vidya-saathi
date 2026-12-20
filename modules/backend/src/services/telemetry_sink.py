"""Persist mlops observability events to `telemetry_events` off the request path.

record() is called inside requests and LLM threads; writing a row each time
would add a DB round trip (tens of ms on Neon) to every guardrail check. Events
go on a queue and a daemon thread writes them in batches.
"""

import logging
import queue
import threading
from datetime import datetime, timedelta, timezone

from modules.backend.src.db.base import SessionLocal
from modules.backend.src.db.models import TelemetryEvent

logger = logging.getLogger(__name__)
_Q: "queue.Queue[dict]" = queue.Queue(maxsize=10000)
_started = False
RETENTION_DAYS = 30


def _sink(event: dict) -> None:
    try:
        _Q.put_nowait(event)
    except queue.Full:
        pass  # dropping a metric beats blocking a learner


def _writer() -> None:
    last_prune = datetime.now(timezone.utc)
    while True:
        batch = [_Q.get()]
        try:
            while len(batch) < 200:
                batch.append(_Q.get(timeout=1.0))
        except queue.Empty:
            pass
        db = SessionLocal()
        try:
            db.add_all([TelemetryEvent(kind=e["kind"][:20], name=str(e["name"])[:40], ok=e.get("ok", True),
                                       latency_ms=e.get("latency_ms"), attrs=e.get("attrs") or {},
                                       created_at=datetime.fromisoformat(e["at"])) for e in batch])
            now = datetime.now(timezone.utc)
            if now - last_prune > timedelta(hours=6):
                db.query(TelemetryEvent).filter(TelemetryEvent.created_at < now - timedelta(days=RETENTION_DAYS)).delete()
                last_prune = now
            db.commit()
        except Exception:
            db.rollback()
            logger.debug("telemetry write failed", exc_info=True)
        finally:
            db.close()


def install() -> None:
    global _started
    if _started:
        return
    from modules.mlops.src.observability import add_sink
    add_sink(_sink)
    threading.Thread(target=_writer, name="telemetry-writer", daemon=True).start()
    _started = True
    logger.info("Telemetry sink installed (events -> telemetry_events)")
