"""Mor's RAG knowledge base: public website knowledge only.

Sources: knowledge/site.md (one passage per `##` section) and the curated FAQ
answers. Nothing about users, accounts or the system's configuration is ever
indexed, so retrieval cannot surface private data whatever the question.

Retrieval is BM25 over the same analyser the lesson RAG uses (stemming,
Hindi-aware), plus a title boost. It is tiny (≈30 passages), so it loads in
milliseconds and needs no embedding model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import List, Optional

from modules.chatbot.src.faq import _FAQ
from modules.mlops.src.observability import traced

KB_PATH = Path(__file__).resolve().parents[1] / "knowledge" / "site.md"


@dataclass(frozen=True)
class Passage:
    id: str
    title: str
    text: str
    link: Optional[str] = None
    label: Optional[str] = None
    roles: tuple = ("guest", "student", "teacher", "admin")


def _analyze(text: str) -> List[str]:
    try:
        from modules.rag.src.retrieval.lexical import analyze
        return analyze(text)
    except Exception:
        return re.findall(r"\w+", text.lower())


@lru_cache(maxsize=1)
def passages() -> tuple:
    out: List[Passage] = []
    raw = re.sub(r"<!--.*?-->", "", KB_PATH.read_text(encoding="utf-8"), flags=re.S)
    for sec in re.split(r"^## ", raw, flags=re.M):
        sec = sec.strip()
        if not sec:
            continue
        title, _, body = sec.partition("\n")
        slug = re.sub(r"\W+", "-", title.lower()).strip("-")
        out.append(Passage(f"site:{slug}", title.strip(), body.strip()))
    for i, (pattern, roles, answer, link, label) in enumerate(_FAQ):
        keys = " ".join(w for w in re.findall(r"[a-z]+", pattern.replace("\\b", " ")) if len(w) > 2)
        out.append(Passage(f"faq:{i}", f"{label or 'Help'} ({keys})", answer, link, label,
                           tuple(roles) + (("guest",) if "student" in roles else ())))
    return tuple(out)


@lru_cache(maxsize=1)
def _index():
    from rank_bm25 import BM25Okapi
    docs = passages()
    return BM25Okapi([_analyze(p.title + " " + p.title + " " + p.text) for p in docs]), docs


@traced("mor.retrieve", run_type="retriever")
def retrieve(query: str, role: str = "guest", k: int = 3) -> List[dict]:
    """Top-k passages visible to this role, with normalised scores in [0, 1]."""
    terms = _analyze(query)
    if not terms:
        return []
    bm25, docs = _index()
    scores = bm25.get_scores(terms)
    top = max(scores) if len(scores) else 0.0
    ranked = sorted(range(len(docs)), key=lambda i: scores[i], reverse=True)
    out = []
    for i in ranked:
        p = docs[i]
        # FAQ entries carry role-specific links ("/teacher?tab=tests"), so every role,
        # admins included, only sees its own; the public site passages are for everyone.
        if scores[i] <= 0 or role not in p.roles:
            continue
        out.append({"id": p.id, "title": p.title, "text": p.text, "link": p.link, "label": p.label,
                    "score": round(float(scores[i] / top) if top else 0.0, 3), "raw": round(float(scores[i]), 3)})
        if len(out) >= k:
            break
    return out
