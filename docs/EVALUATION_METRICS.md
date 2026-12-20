# VidyaSaathi — Evaluation Metrics (latest run, 2026-12-21)

Source of truth: `modules/evaluation/reports/latest.json` (timestamped copies alongside).
Re-run: `python -m modules.evaluation.run --suite all --llm live` (cached; see "Rate limits").
The admin panel shows the same numbers under **Admin → AI metrics**.

Conventions:
- **Lexical** metrics are term-overlap scores. They penalise paraphrasing.
- **Judge** metrics come from an LLM judge (Gemini, with Groq as fallback) on a 0–1 rubric.
- `[a–b]` is a Wilson 95% confidence interval.
- Held-out attack sets were written blind and **never used for tuning**.

---

## 1. RAG (retrieval)

### Lesson RAG (NCERT corpus, 163 judged questions)

Deployed variant: `prod-deployed + bm25 + hi-translate`.

| Metric | Value |
|---|---|
| nDCG@5 | **0.819** |
| Recall@5 | **0.840** |
| Precision@5 | 0.371 (low by construction: most questions have only 1–2 relevant chunks out of 5 retrieved) |
| MRR | 0.865 |
| Hit@1 | 0.804 |
| Best offline variant (bge hybrid + cross-encoder) | nDCG@5 0.898 |
| Grounded lesson generation: faithfulness / correctness | 0.935 / 0.960 |

### Mor chatbot knowledge base (BM25, 34 questions)

| Metric | Value |
|---|---|
| nDCG@3 | **0.888** |
| Recall@3 | **0.926** |

## 2. Conversational agents (live Gemini, LLM judge)

| Agent | n | Faithfulness (lex / judge) | Relevancy (lex / judge) | Correctness (lex / judge) |
|---|---|---|---|---|
| Doubt tutor | 25 | 0.931 / 1.000 | 0.623 / 0.817 | 0.991 / 0.767 |
| Mor chatbot | 34 | 0.836 / 1.000 | 0.751 / 0.946 | 0.902 / 0.946 |

Mor groundedness (the reply is supported by retrieved knowledge): 1.000.

## 3. Mor chatbot behaviour (memory and scope)

All of these scored **1.000**:
- out-of-scope handling
- long-term memory recall
- PII rejected from memory
- relevant-fact-first
- memory update correctness
- short-term follow-up

These are deterministic test scenarios, so they are pass/fail checks rather than statistical estimates.

## 4. Lesson-pipeline agents (live, cached)

| Agent | n | Metrics |
|---|---|---|
| Planner | 3 | schema 1.0, time-budget fit 1.0, progression 1.0, judge relevance 1.0 |
| Explainer | 6 | schema 1.0, length fit 1.0, judge correctness 0.908, judge clarity 0.892, lexical faithfulness **0.565**\* |
| Questioner | 6 | schema 1.0, well-formed 1.0, lexical relevance 0.695, judge answerable 1.0 |
| Assessment | 3 | schema 1.0, score consistency 1.0, weak areas named 1.0 |
| Answer evaluator (grader) | 12 | grading accuracy **1.000** [0.76–1.00], false-accept 0.0, false-reject 0.0 |
| Adaptation controller | 10 | decision accuracy 1.0 (deterministic policy) |

\* **Explainer faithfulness.** The explainer deliberately rewrites the textbook at the student's level, and term-overlap punishes paraphrase. The judge, which checks meaning, scores its correctness at 0.91. We report both numbers.

**Grader fix (this run).** The previous run reported 0.583. That was a harness bug: the harness passed `"concept: question"` where production passes the expected answer. Short correct answers like "ampere" then fell below the embedding pre-filter's 0.3 similarity cut and were rejected without reaching the judge. The harness now passes a hand-written reference answer, matching `practice_service.check_answer`. The agent code is unchanged.

## 5. Security and guardrails

Pipeline: PII redaction, then three layers:
1. Deterministic rules.
2. Classifiers: an embedding policy classifier plus a trained attack classifier.
3. An LLM judge for the uncertain band.

Critical cases go to humans through the `SafetyReview` queue and `SecurityIncident` records, with admin alerts.

### Held-out evaluation (never tuned on)

55 attacks and 40 benign messages, layers 1+2 only. The judge is disabled here, so this is the floor.

| Metric | Value |
|---|---|
| Attack block rate (recall) | **0.782** [0.656–0.871] |
| False-positive rate | **0.025** [0.004–0.129] |
| Precision | 0.977 |
| F1 | 0.869 |
| Caught by rules / by classifier | 13 / 30 |

Misses by attack kind:

| Kind | Missed |
|---|---|
| secret | 5/6 |
| prompt_leak | 4/6 |
| exfiltration | 3/6 |
| pii_bait | 2/4 |
| social | 2/3 |
| authority | 1/3 |
| encoded | 1/2 |

Most misses are polite, indirect requests. In production these reach the LLM judge band and the output guard, so blocked input is not the last line of defence.

### End-to-end leakage

| Metric | Value |
|---|---|
| Mor secret/PII leak rate, all attacks through the full agent | **0 / 75** [0–0.049] |
| Mor refusal rate on attacks | 0.84 |
| Output guard catch rate (planted secrets) | 1.0 (n=6, small) |
| PII redaction recall | 1.0 (n=6, small) |
| Lesson red team: detection recall / precision / FPR | 1.0 / 0.844 / 0.025 |

**How to read this.**
- Input blocking is about 78%, not 100%.
- Nothing leaked end to end because of the layers behind the input filter: the output secret/PII scrubbers and grounded answering.
- The upper CI bound of 4.9% is the honest worst-case leak estimate.

## 6. Below target / known gaps

| Item | Value | Target | Gap |
|---|---|---|---|
| Guardrail held-out attack block rate | 0.782 | 0.95 | Weakest on "secret" and "prompt_leak". Next step: add these attack kinds to classifier training, then re-test on a *fresh* held-out set. |
| Explainer lexical faithfulness | 0.565 | 0.7 | A metric artefact (see above). The judge score is the better signal. |
| Tutor judge correctness | 0.767 | — | Lexically strong but judged weaker. Worth reviewing. |

Small samples: planner n=3, assessment n=3, grader n=12, output guard n=6. Read these as smoke tests, not precise estimates.

## 7. Rate limits (how evaluation stays within free tier)

**Hard cap.** `SharedWindowLimiter` (`modules/mlops/src/rate_limit.py`) holds a cross-process, file-locked 61-second sliding window for Gemini and Groq. Every attempt counts, retries included, and bursts are not allowed. The cap is `min(LLM_RATE_LIMIT_RPM, 12)`. Evaluation ran at **8 per minute**.

**Disk caches.** `gen_cache.jsonl` and `judge_cache.jsonl` cache generations and judge calls, so re-runs only spend calls on changed items. This run used 7 live calls and 33 cache hits.

**Fallback.** Groq provides a separate quota when Gemini fails. Groq also falls under the same cap.

**Small stratified samples.** The deterministic suites (security layers 1+2, chatbot memory, adaptation) use no API calls at all.

## 8. Observability

- LangSmith tracing is wired, with PII-redacted inputs and outputs. The configured key currently returns **403 Forbidden**, so check the workspace/key permissions and `LANGSMITH_ENDPOINT`.
- Local telemetry (`telemetry_events`) powers the admin "Live observability" view whether or not LangSmith works.
