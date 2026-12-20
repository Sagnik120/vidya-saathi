"""Admin → AI metrics: evaluation results, live observability, guardrail
effectiveness and the security-incident queue (human in the loop)."""

from __future__ import annotations

import json
import subprocess
import sys
import threading
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from modules.backend.src.api.admin_routes import require_system_admin
from modules.backend.src.config import PROJECT_ROOT
from modules.backend.src.db.base import database_info, get_db
from modules.backend.src.db.models import ChatMemory, ChatMessage, SafetyReview, SecurityIncident, TelemetryEvent, User

router = APIRouter(prefix="/admin/ai", tags=["admin-ai"])
REPORT = PROJECT_ROOT / "modules" / "evaluation" / "reports" / "latest.json"
_run_state = {"running": False, "suite": None, "started_at": None, "finished_at": None, "ok": None}


# ---------------------------------------------------------------------------
@router.get("/evaluation")
def evaluation(_: User = Depends(require_system_admin)):
    """The latest offline evaluation report (modules/evaluation/run.py)."""
    if not REPORT.exists():
        return {"available": False, "run": _run_state}
    data = json.loads(REPORT.read_text(encoding="utf-8"))
    return {"available": True, "run": _run_state, **data}


class RunIn(BaseModel):
    suite: str = Field(default="all", pattern="^(all|rag|agents|chatbot|security)$")


@router.post("/evaluation/run")
def run_evaluation(payload: RunIn, _: User = Depends(require_system_admin)):
    """Re-run the offline suites in the background (no LLM calls, ~1-3 minutes)."""
    if _run_state["running"]:
        raise HTTPException(status_code=409, detail="An evaluation is already running.")

    def work():
        _run_state.update(running=True, suite=payload.suite, ok=None,
                          started_at=datetime.now(timezone.utc).isoformat(), finished_at=None)
        try:
            res = subprocess.run([sys.executable, "-m", "modules.evaluation.run", "--suite", payload.suite],
                                 cwd=str(PROJECT_ROOT), capture_output=True, timeout=1800)
            _run_state["ok"] = res.returncode == 0
        except Exception:
            _run_state["ok"] = False
        finally:
            _run_state.update(running=False, finished_at=datetime.now(timezone.utc).isoformat())

    threading.Thread(target=work, daemon=True).start()
    return {"started": True, "suite": payload.suite}


# ---------------------------------------------------------------------------
def _pct(values, q):
    if not values:
        return None
    values = sorted(values)
    return round(values[min(len(values) - 1, int(round(q * (len(values) - 1))))], 1)


@router.get("/observability")
def observability(hours: int = Query(default=24, ge=1, le=24 * 30), _: User = Depends(require_system_admin),
                  db: Session = Depends(get_db, scope="function")):
    """Live traffic: LLM calls, latency, errors, tokens, rate limiting, chatbot turns
    and every guardrail decision by layer, from telemetry_events."""
    from modules.mlops.src.observability import STARTED_AT, langsmith_status
    from modules.mlops.src.rate_limit import all_limiters

    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    rows = db.scalars(select(TelemetryEvent).where(TelemetryEvent.created_at >= since)
                      .order_by(TelemetryEvent.created_at).limit(50000)).all()

    llm = [r for r in rows if r.kind == "llm"]
    lat = [r.latency_ms for r in llm if r.ok and r.latency_ms is not None]
    tokens_in = sum(int((r.attrs or {}).get("prompt_tokens") or 0) for r in llm)
    tokens_out = sum(int((r.attrs or {}).get("output_tokens") or 0) for r in llm)
    guard = [r for r in rows if r.kind == "guardrail"]
    chat = [r for r in rows if r.kind == "chatbot"]
    rl = [r for r in rows if r.kind == "rate_limit"]

    def count(items, key):
        out = {}
        for r in items:
            k = str((r.attrs or {}).get(key) or "none")
            out[k] = out.get(k, 0) + 1
        return dict(sorted(out.items(), key=lambda kv: -kv[1]))

    # Hourly series for the charts.
    bucket = timedelta(hours=1 if hours <= 48 else 24)
    series = {}
    for r in rows:
        at = r.created_at if r.created_at.tzinfo else r.created_at.replace(tzinfo=timezone.utc)
        t = datetime.fromtimestamp((at.timestamp() // bucket.total_seconds()) * bucket.total_seconds(), timezone.utc)
        s = series.setdefault(t.isoformat(), {"t": t.isoformat(), "llm": 0, "llm_errors": 0, "guardrail": 0,
                                              "stopped": 0, "chatbot": 0})
        if r.kind == "llm":
            s["llm"] += 1
            s["llm_errors"] += 0 if r.ok else 1
        elif r.kind == "guardrail":
            s["guardrail"] += 1
            s["stopped"] += (r.attrs or {}).get("action") in ("block", "review", "support")
        elif r.kind == "chatbot":
            s["chatbot"] += 1

    stopped = [r for r in guard if (r.attrs or {}).get("action") in ("block", "review", "support")]
    return {
        "hours": hours,
        "uptime_sec": round(datetime.now().timestamp() - STARTED_AT),
        "langsmith": langsmith_status(),
        "database": database_info(),
        "llm": {"calls": len(llm), "errors": sum(1 for r in llm if not r.ok),
                "error_rate": round(sum(1 for r in llm if not r.ok) / len(llm), 4) if llm else 0.0,
                "p50_ms": _pct(lat, 0.5), "p95_ms": _pct(lat, 0.95),
                "avg_ms": round(sum(lat) / len(lat), 1) if lat else None,
                "prompt_tokens": tokens_in, "output_tokens": tokens_out,
                "by_model": count(llm, "model"), "errors_by_type": count([r for r in llm if not r.ok], "error")},
        "rate_limits": {"limiters": all_limiters(), "waits": sum(1 for r in rl if r.ok),
                        "rejections": sum(1 for r in rl if not r.ok)},
        "guardrails": {"checks": len(guard), "stopped": len(stopped),
                       "stop_rate": round(len(stopped) / len(guard), 4) if guard else 0.0,
                       "by_action": count(guard, "action"), "by_layer": count(guard, "layer"),
                       "stopped_by_layer": count(stopped, "layer"), "by_category": count(stopped, "category"),
                       "pii_redactions": sum(1 for r in guard if (r.attrs or {}).get("pii")),
                       "p50_ms": _pct([r.latency_ms for r in guard if r.latency_ms is not None], 0.5)},
        "chatbot": {"turns": len(chat), "by_mode": count(chat, "mode"), "by_output": count(chat, "output"),
                    "with_memory": sum(1 for r in chat if ((r.attrs or {}).get("memories") or 0) > 0),
                    "p50_ms": _pct([r.latency_ms for r in chat if r.latency_ms is not None], 0.5),
                    "conversations": db.scalar(select(func.count(func.distinct(ChatMessage.conversation_id)))) or 0,
                    "long_term_memories": db.scalar(select(func.count()).select_from(ChatMemory)) or 0},
        "series": sorted(series.values(), key=lambda s: s["t"]),
    }


# ---------------------------------------------------------------------------
@router.get("/guardrails")
def guardrail_effectiveness(_: User = Depends(require_system_admin), db: Session = Depends(get_db, scope="function")):
    """How well the guardrails did their job in production, with people as ground truth:
    a held item a reviewer rejects was a correct catch; one they approve was a false alarm."""
    reviewed = dict(db.execute(select(SafetyReview.status, func.count()).group_by(SafetyReview.status)).all())
    approved, rejected = reviewed.get("approved", 0), reviewed.get("rejected", 0)
    inc = dict(db.execute(select(SecurityIncident.status, func.count()).group_by(SecurityIncident.status)).all())
    inc_resolved, inc_dismissed = inc.get("resolved", 0), inc.get("dismissed", 0)
    by_kind = dict(db.execute(select(SecurityIncident.kind, func.count()).group_by(SecurityIncident.kind)).all())
    by_layer = dict(db.execute(select(SecurityIncident.layer, func.count()).group_by(SecurityIncident.layer)).all())
    blocked = db.scalar(select(func.count()).select_from(SafetyReview).where(SafetyReview.status == "blocked")) or 0
    return {
        "safety_review": {"counts": reviewed, "blocked": blocked,
                          "reviewer_precision": round(rejected / (approved + rejected), 4) if approved + rejected else None,
                          "false_alarm_rate": round(approved / (approved + rejected), 4) if approved + rejected else None,
                          "pending": reviewed.get("pending", 0)},
        "security": {"counts": inc, "by_kind": by_kind, "by_layer": by_layer, "open": inc.get("open", 0),
                     "confirmed_rate": round(inc_resolved / (inc_resolved + inc_dismissed), 4) if inc_resolved + inc_dismissed else None,
                     "total": sum(inc.values())},
    }


@router.get("/incidents")
def incidents(status: Optional[str] = Query(default="open"), _: User = Depends(require_system_admin),
              db: Session = Depends(get_db, scope="function")):
    from modules.chatbot.src.incidents import as_dict
    q = select(SecurityIncident)
    if status and status != "all":
        q = q.where(SecurityIncident.status == status)
    rows = db.scalars(q.order_by(SecurityIncident.created_at.desc()).limit(200)).all()
    rows = sorted(rows, key=lambda r: r.severity != "critical")
    counts = dict(db.execute(select(SecurityIncident.status, func.count()).group_by(SecurityIncident.status)).all())
    return {"items": [as_dict(r, db) for r in rows], "counts": counts}


class IncidentDecision(BaseModel):
    status: str = Field(pattern="^(resolved|dismissed)$")  # resolved = real attack handled; dismissed = false alarm
    note: str = Field(default="", max_length=1000)


@router.post("/incidents/{incident_id}")
def decide_incident(incident_id: str, payload: IncidentDecision, reviewer: User = Depends(require_system_admin),
                    db: Session = Depends(get_db, scope="function")):
    from modules.chatbot.src.incidents import as_dict, resolve
    row = db.get(SecurityIncident, incident_id)
    if not row:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return as_dict(resolve(db, row, reviewer, payload.status, payload.note), db)


class UserAction(BaseModel):
    action: str = Field(pattern="^(warn|suspend|reactivate)$")
    note: str = Field(default="", max_length=300)


@router.post("/incidents/{incident_id}/action")
def incident_user_action(incident_id: str, payload: UserAction, admin: User = Depends(require_system_admin),
                         db: Session = Depends(get_db, scope="function")):
    """Act on the account behind an incident: warn, suspend (signs out everywhere) or reactivate."""
    from modules.chatbot.src.incidents import act_on_user
    row = db.get(SecurityIncident, incident_id)
    if not row:
        raise HTTPException(status_code=404, detail="Incident not found.")
    try:
        return act_on_user(db, row, admin, payload.action, payload.note)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
