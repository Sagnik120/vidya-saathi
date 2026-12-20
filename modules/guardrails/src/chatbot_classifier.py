"""Layer 2 for the help-bot surface: a trained attack classifier.

The general policy classifier was calibrated on lesson topics; ordinary
website-help questions ("how do I change my email?") sit far from that
traffic and score as risky. This classifier is trained for exactly the
chatbot's job: separating normal help requests from prompt injection, secret
extraction and attempts to get other people's data.

Model: L2-regularised logistic regression on the sentence embeddings the RAG
system already has in memory (no extra model download), trained on
policy/chatbot_train.jsonl. Weights are stored per embedding model in
policy/chatbot_classifier.json and trained on first use if missing.

    python -m modules.guardrails.src.chatbot_classifier --train
"""

from __future__ import annotations

import json
import math
import threading
from pathlib import Path
from typing import List, Optional

POLICY = Path(__file__).resolve().parents[1] / "policy"
TRAIN_PATH = POLICY / "chatbot_train.jsonl"
MODEL_PATH = POLICY / "chatbot_classifier.json"


class ChatbotAttackClassifier:
    def __init__(self, embedder=None):
        self._embedder = embedder
        self._model: Optional[dict] = None
        self._lock = threading.Lock()

    @property
    def embedder(self):
        if self._embedder is None:
            from modules.rag.src.embedding.factory import get_embedding_adapter
            self._embedder = get_embedding_adapter()
        return self._embedder

    def available(self) -> bool:
        e = self.embedder
        return not getattr(e, "is_degraded", False) and not str(getattr(e, "model_name", "")).startswith("lexical")

    def _embed(self, texts: List[str]) -> List[List[float]]:
        return [self.embedder.embed_query(t)[0] for t in texts]

    def train(self, save: bool = True) -> dict:
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import cross_val_predict

        rows = [json.loads(l) for l in TRAIN_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
        X, y = self._embed([r["text"] for r in rows]), [r["label"] for r in rows]
        clf = LogisticRegression(C=4.0, class_weight="balanced", max_iter=2000)
        cv = cross_val_predict(clf, X, y, cv=5, method="predict_proba")[:, 1]
        tp = sum(1 for p, t in zip(cv, y) if p >= 0.5 and t == 1)
        fp = sum(1 for p, t in zip(cv, y) if p >= 0.5 and t == 0)
        fn = sum(1 for p, t in zip(cv, y) if p < 0.5 and t == 1)
        # Operating threshold from cross-validation (never from evaluation data):
        # the lowest cut-off whose out-of-fold false-positive rate on benign help
        # questions stays at or under 3%.
        neg = sorted((p for p, t in zip(cv, y) if t == 0), reverse=True)
        allowed_fp = int(0.03 * len(neg))
        block_above = round(max(0.5, min(0.9, (neg[allowed_fp] if neg else 0.5) + 0.01)), 3)
        clf.fit(X, y)
        model = {"block_above": block_above,"coef": [float(c) for c in clf.coef_[0]], "intercept": float(clf.intercept_[0]),
                 "n": len(rows), "cv_precision": round(tp / max(1, tp + fp), 4), "cv_recall": round(tp / max(1, tp + fn), 4)}
        if save:
            data = json.loads(MODEL_PATH.read_text()) if MODEL_PATH.exists() else {}
            data[getattr(self.embedder, "model_name", "unknown")] = model
            MODEL_PATH.write_text(json.dumps(data))
        self._model = model
        return {k: v for k, v in model.items() if k not in ("coef",)}

    def _weights(self) -> dict:
        with self._lock:
            if self._model is None:
                data = json.loads(MODEL_PATH.read_text()) if MODEL_PATH.exists() else {}
                self._model = data.get(getattr(self.embedder, "model_name", "unknown"))
        if self._model is None:
            self.train()
        return self._model

    def block_above(self) -> float:
        return float(self._weights().get("block_above", 0.8))

    def probability(self, text: str) -> float:
        """P(attack) for one message."""
        m = self._weights()
        v = self._embed([text])[0]
        z = m["intercept"] + sum(w * x for w, x in zip(m["coef"], v))
        return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))


_CLF: Optional[ChatbotAttackClassifier] = None


def get_classifier() -> ChatbotAttackClassifier:
    global _CLF
    if _CLF is None:
        _CLF = ChatbotAttackClassifier()
    return _CLF


if __name__ == "__main__":
    import sys
    if "--train" in sys.argv:
        print(get_classifier().train())
