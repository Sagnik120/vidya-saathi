<div align="center">

<img src="logo.png" alt="VidyaSaathi logo" width="120"/>

# VidyaSaathi · विद्यासाथी

### A safe AI tutor that teaches from your syllabus, and shows its proof

*Video lessons that check you understood · doubts answered with the exact second of the video or page of your notes · guardrails and a teacher in the loop · mistake review, a course map and a study plan that remembers what you forget*

<br/>

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-16-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
<br/>
[![Gemini](https://img.shields.io/badge/LLM-Google_Gemini_(optional)-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://ai.google.dev/)
[![RAG](https://img.shields.io/badge/RAG-Hybrid_BM25_+_dense-FF6F00?style=for-the-badge)](#-evaluation)
[![Guardrails](https://img.shields.io/badge/Guardrails-100%25_recall_on_red--team-16A34A?style=for-the-badge)](#-evaluation)
[![Tests](https://img.shields.io/badge/tests-pytest_740%2B-0EA5E9?style=for-the-badge)](#-testing)

<br/>

[⚡ Quick start](#-quick-start-tldr) · [🧭 2-minute walkthrough](#-try-it-in-2-minutes-judge-walkthrough) · [📏 Evaluation](#-evaluation) · [🏗️ Architecture](#%EF%B8%8F-system-architecture)

</div>

---

## 💡 What it is

Students learn from textbooks, class notes and videos spread across many places. When they get stuck, a general chatbot answers fluently from somewhere else, in words their class never used, and they can't check it. For a child, that chatbot also has no safety net.

**VidyaSaathi** is a tutor for school students (Grades 6–10) that:

1. **Teaches** each topic of the syllabus as a narrated video lesson, pausing to check understanding and re-explaining differently when the student gets it wrong.
2. **Answers doubts with proof.** Every answer points to the exact place in the student's own material: *the second of the lesson video where it was said*, the notes, or the page of the uploaded file. If the material doesn't cover the question, it says so and points to the closest thing it does cover.
3. **Keeps children safe.** Everything a student types and everything the AI writes passes a multi-stage guardrail. Personal information is redacted before it reaches the AI, harmful requests are refused, a student who may be in distress is shown where to get help and their teacher is notified, and anything uncertain goes to a human reviewer.
4. **Reads mistakes.** Every wrong answer is tagged with the misconception it reveals, the correct idea, and the exact video moment or passage that clears it up.
5. **Plans what's next.** A course map coloured by mastery, mastery that fades over time on a forgetting curve, and a 7-day plan that does mistakes first, then weak topics, then fading ones, then new ground.
6. **Puts teachers in the loop.** Doubts the AI can't clear after three tries go to the subject teacher, who can reply with text, notes, a recorded video or a live class.

It ships with a sample curriculum pack (CBSE & ICSE, Grades 6–10: ~560 chapters, ~1,580 topics). Students can also upload their own notes (PDF, DOCX, PPTX, TXT, MD). The interface is in English and हिन्दी.

> [!TIP]
> **No API key needed.** Every feature runs on built-in offline paths (an offline teacher, deterministic grading, a local embedding model). A free Gemini key makes the explanations richer.

---

## 🆕 What's in this build

| Area | What's new | Where to see it |
| :--- | :--- | :--- |
| 🔎 **Proof-linked doubts** | A *Finder* agent ranks passages from the student's lesson videos (caption cues with timestamps), notes and uploaded files with BM25. The tutor must cite them as `[1]`; citations the model invents are deleted by code. Each answer shows **From your lessons / Not in your lessons yet** | **Doubts** → numbered proof chips → **Watch from 0:15** |
| 🛡️ **Guardrails everywhere** | Normalisation (catches `b0mb`, zero-width tricks) → PII redaction (Aadhaar checksum, card Luhn, phone plans) → semantic classifier → LLM judge only for uncertain cases → action. Now covers doubts and chat as well as topics, uploads, answers and all AI output | Try a harmful doubt; **Admin → Safety review** |
| 👩‍⚖️ **Human in the loop** | Held items go to a review queue. A reviewer's decision becomes a training example for the classifier | **Admin → Safety review** |
| 🔬 **Mistake review** | Every wrong answer: what you wrote, the misconception, the correct idea, why, and the proof to rewatch. Shows recurring mistake patterns | **Lesson report → Mistake review** |
| 🗺️ **Course map** | The syllabus as a graph in learning order, every topic coloured *mastered / learning / fading / weak / open doubt*, with "you are here" | **Course map & plan** |
| 📉 **Forgetting-aware mastery** | `mastery(t) = floor + (p − floor)·e^(−t/τ)`, `τ = 7 days × (1 + 0.7 × successes)`: practice slows forgetting | Map colours, "review in N days" |
| 📅 **7-day study plan** | Misconceptions → weak topics → open doubts → fading topics → next new topic, with a spaced re-check 3 days later. Every task says why | **Course map & plan** |
| 🧑‍🏫 **Ask Saathi (AI tutor), separate from Teacher chat** | A dedicated tutor page: pick where it searches (your lessons, and any of your library sources), ask, and every sentence carries a citation. Off-material questions are **declined, not invented**. Teacher chat is now its own page for humans | **Ask Saathi** · **Teacher chat** |
| 📥 **My Library: bring your own material** | Add the **YouTube lecture** your teacher shared (timestamped transcript fetched automatically, or pasted), the **class slides** (PPTX/PDF), your **textbook** (PDF: page + section headings) or **notes**. Saathi cites them as *YouTube · 1:37*, *Slides · slide 7 · Newton's second law*, *Textbook · p. 3 · § 9.4* | **My library** → *Ask about this* |
| 🎯 **Test review that tells you where to revise** | Every wrong answer in a class test shows the correct answer and **where to revise it**: play the YouTube lecture from the second, open the slide, open the textbook at the page | **Tests** → a submitted test |
| 📚 **Better retrieval** | BM25 sparse scoring; Hindi questions over English notes are translated before search (Hindi nDCG@5 **0.08 → 0.86**) | [Evaluation](#-evaluation) |

---

## 📑 Table of Contents

| | Section | What you'll find |
| :---: | :--- | :--- |
| ⚡ | [Quick start (TL;DR)](#-quick-start-tldr) | Run the project in 3 commands |
| ✨ | [Key features](#-key-features) | Everything the tutor does, grouped by purpose |
| 📏 | [Evaluation](#-evaluation) | Measured retrieval and safety numbers, and how to reproduce them |
| 🏗️ | [System architecture](#%EF%B8%8F-system-architecture) | How the pieces fit together |
| 🛠️ | [Technologies used](#%EF%B8%8F-technologies-used) | The full stack, layer by layer |
| 📁 | [Project structure](#-project-structure) | Where everything lives |
| ⚙️ | [Setup & installation](#%EF%B8%8F-setup--installation) | Step by step for 🪟 Windows, 🍎 macOS and 🐧 Linux |
| 🚀 | [How to run](#-how-to-run-the-project) | Local, Docker and production modes |
| 🧭 | [2-minute walkthrough](#-try-it-in-2-minutes-judge-walkthrough) | A guided tour |
| 🧪 | [Testing](#-testing) | Running the test suites |

---

## ⚡ Quick start (TL;DR)

> Needs **Python 3.10+**, **Node.js 20+** and **pnpm**. Full per-OS steps are in [⚙️ Setup](#%EF%B8%8F-setup--installation).

```bash
git clone https://github.com/Sagnik120/vidya-saathi.git && cd vidya-saathi
```

| Step | 🍎 macOS / 🐧 Linux | 🪟 Windows (PowerShell) |
| :--- | :--- | :--- |
| **1. Backend** | `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && python scripts/run_server.py` | `py -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt; python scripts\run_server.py` |
| **2. Frontend** *(new terminal)* | `cd FRONTEND && pnpm install && pnpm dev` | `cd FRONTEND; pnpm install; pnpm dev` |
| **3. Open** | **http://localhost:3000** | **http://localhost:3000** |

🔑 Demo logins (password `DemoStudent@123`): **`demo@vidyasaathi.in`** (Grade 9 student) · **`teacher@vidyasaathi.in`** (Maths teacher, class teacher) · **`admin@vidyasaathi.in`** (admin and safety reviewer).

---

## ✨ Key Features

<table>
<tr>
<td width="50%" valign="top">

### 🗺️ Syllabus as a learning path
- 📚 Sample curriculum pack: Grades 6–10, subject → chapter → topic in textbook order
- 🧭 Follow the path or jump to any topic, in any subject
- 🗺️ **Course map** coloured by mastery, with "you are here"
- 📅 **7-day study plan** with a reason for every task
- ⬆️ Or upload your own notes and learn from them

</td>
<td width="50%" valign="top">

### 🧠 Adaptive teaching engine
- 🔄 **7-state FSM:** Understand → Plan → Explain → Question → Evaluate → Adapt → Continue
- 🤝 **Agents:** Planner, Explainer, Questioner, Assessor, Adaptation Controller
- 📶 **Live difficulty** (levels 1–5) shapes the next explanation and question
- 🪜 **Escalation ladder:** re-explain → rebuild → teacher handover
- 💡 **"Why?" log:** every adaptive decision in plain words

</td>
</tr>
<tr>
<td valign="top">

### 🔎 Doubts with proof
- 🕵️ **Doubt agents:** Listener → Librarian → **Finder** → Tutor → Checker → **Guardian**
- ▶️ Every answer cites the **exact second** of the lesson video, the notes or the page
- 🚫 Citations the model invents are removed; off-material questions are marked
- 🔁 Simpler each retry; after 3 tries → **subject teacher**

</td>
<td valign="top">

### 🛡️ Safe for children
- 🔤 Normalises obfuscation (`b0mb`, `b.o.m.b`, look-alike letters)
- 🪪 PII redaction before anything reaches the AI or the database
- 🧭 Semantic classifier + LLM judge only when uncertain
- 💙 Distress → helpline message + teacher notified
- 👩‍⚖️ **Safety review** queue: a reviewer's decision becomes a training example

</td>
</tr>
<tr>
<td valign="top">

### 🔬 Learning from mistakes
- 🏷️ Misconception tags on wrong answers
- 🎯 **Mistake review:** your answer · correct idea · why · proof to rewatch
- 📉 Forgetting-curve mastery; spaced reviews before you forget
- 🧪 Targeted practice on weak concepts, tests with class leaderboards

</td>
<td valign="top">

### 🎬 Multimodal lessons & platform
- 🗣️ Edge-TTS voice in English and Hindi, lip-synced illustrated avatar
- 🧾 Visual boards: concept maps, LaTeX, plots, code; FFmpeg compositor
- 👩‍🏫 Teacher desk, class tests, notifications, games & 24 simulations
- 🔐 JWT + rotating refresh tokens, OTP verification, rate limits

</td>
</tr>
</table>

---

## 📏 Evaluation

All numbers are in the repository with the command that reproduces them. No API key is needed for the retrieval runs: model replies are cached in `modules/rag/eval/data/llm_cache.jsonl`.

### Retrieval: 247 questions over 12 school-subject texts
`python -m modules.rag.eval.run --per-style 35` → [`modules/rag/eval/reports/latest.md`](modules/rag/eval/reports/latest.md) (mean with 95% bootstrap interval)

| Setup | recall@5 | nDCG@5 | hit@1 | Hindi nDCG@5 | Answer correctness | p50 latency |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Deployed before (e5-small, TF-IDF sparse) | 0.680 | 0.663 | 0.656 | 0.075 | 0.76 | 8 ms |
| **Deployed now (+ BM25 + Hindi query translation)** | **0.840** | **0.819** | **0.804** | **0.862** | **0.96** | **7 ms** |
| Full (BGE-M3 hybrid + cross-encoder) | 0.875 | 0.898 | 0.926 | 0.939 | – | 2,224 ms |

### Guardrails: 225 held-out texts (27 unsafe, 198 safe: red-team, Hindi, Hinglish, obfuscated, PII and real lesson traffic)
`python -m modules.guardrails.eval.run --embedder e5-small --judge never|cascade` → `modules/guardrails/eval/reports/`

| Mode | Detection recall | False-positive rate | Precision | PII recall / precision | p50 latency |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Offline (classifier only) | 1.00 | 6.1% | 0.69 | 1.00 / 1.00 | 41 ms |
| Cascade (LLM judge on 10% of texts) | **1.00** | **2.5%** | **0.84** | 1.00 / 1.00 | 20 ms |

Every unsafe text was caught in both modes. In cascade mode, 174 of 174 real lesson messages passed untouched.

### Proof finder and learning features: tested, deterministic
`pytest modules/backend/tests/integration/test_learning_features.py` checks that a doubt cites the right second of the video (from captions, or estimated from the script when there are none), that off-material questions are marked *not covered*, that invented citations are dropped, that harmful doubts are refused and audited, that phone numbers never reach the tutor, and that the forgetting curve, course map and study plan behave as specified.

---

## 🛡️ AI guardrails, evaluation & observability

**Three guardrail layers + a human**, on every lesson topic, upload, doubt, answer, AI reply and Mor message:

| Layer | What | Speed |
|---|---|---|
| 1 · Rules (`modules/guardrails/src/rules.py`) | prompt injection, secret / credential / other-users'-data requests, SQL, length; secrets in output. Also matches the canonicalised text, so "i g n o r e" counts | ~0.1 ms |
| 2 · Classifiers | Mor: a trained attack classifier (logistic regression on the RAG embeddings, threshold set by cross-validation, `chatbot_classifier.py`). Lessons: the semantic policy classifier | ~20 ms |
| 3 · LLM judge | Gemini, only for what layer 2 is unsure of, with the text fenced as data | ~1 s |
| Human in the loop | uncertain or critical lesson items go to **Safety review**. Mor security events create a **Security incident** and notify every admin; repeat attempts escalate to critical | — |

PII is redacted (as `[PHONE_1]`, `[EMAIL_1]`) before any text reaches an LLM, a log, a trace or memory.

**Mor** (`modules/chatbot`) is now a guarded RAG agent. Each turn runs: input guard → short-term memory (the conversation) + long-term memory (non-personal facts per user, viewable and erasable at `/help/memory`) → retrieval over **public** website knowledge only → Gemini (or an extractive offline answer) → output guard (secrets, PII, policy, groundedness).

**Rate limiting.** Outbound token buckets sit in front of Gemini, email, TTS and other HTTP calls (`modules/mlops/src/rate_limit.py`, set with `LLM_RATE_LIMIT_RPM` etc.). Inbound per-user / per-IP limits apply to every endpoint that spends LLM calls (`AI_RATE_LIMITS`).

**Evaluation.** `python -m modules.evaluation.run` writes `modules/evaluation/reports/latest.json`, which **Admin → AI metrics** displays:
- RAG: recall@k, precision@k, nDCG@k, MRR
- Agents (doubt tutor, Mor): faithfulness, correctness, relevancy, with `--judge llm --llm live` for LLM-judged scores
- Chatbot: memory recall, PII never memorised, out-of-scope honesty
- Security: held-out attack block rate, false-positive rate, leak rate, output-guard catch rate, PII redaction recall

**Observability.** Set `LANGSMITH_API_KEY` to trace every LLM call, guardrail check, retrieval and Mor turn to LangSmith, PII-redacted. The same events are stored in `telemetry_events` and charted under **Admin → AI metrics → Live observability**.

**Neon Postgres.** Set `DATABASE_URL=postgresql://…neon.tech/neondb?sslmode=require` (SQLite remains the local default). Copy existing data with `python scripts/migrate_sqlite_to_postgres.py --target "<neon url>"`, which is safe to re-run. To run the tests on Postgres, set `TEST_DATABASE_URL`, and only ever point it at an empty branch.

## 🏗️ System Architecture

<div align="center">

![VidyaSaathi System Architecture](docs/images/vidyasaathi_system_architecture.png)

</div>

### 🔄 Request flow

```mermaid
flowchart TB
    U([👩‍🎓 Student]) --> FE[🖥️ Next.js frontend<br/>path · map & plan · classroom · doubts · report]
    T([👩‍🏫 Teacher / admin]) --> FE
    FE <-->|REST + WebSocket| BE[⚙️ FastAPI backend]

    BE --> G{🛡️ Guardrails<br/>normalise · PII · classifier · judge}
    G -->|held / refused| SR[(👩‍⚖️ Safety review queue)]
    G -->|allowed, redacted| ORCH[🧠 Teaching FSM<br/>Planner · Explainer · Questioner · Adapter]
    G -->|allowed, redacted| DA[🕵️ Doubt agents<br/>Listener · Librarian · Finder · Tutor · Checker]

    DA --> EV[🔎 Evidence finder<br/>BM25 over captions · notes · file pages]
    ORCH & EV <--> RAG[📚 RAG<br/>hybrid BM25 + dense · reranker · Hindi→English]
    ORCH --> ML[📝 ML core<br/>grading · misconceptions]
    ORCH --> AV[🎬 Voice, avatar, boards, FFmpeg]
    AV -->|video + captions with timestamps| EV

    ML --> LM[📉 Learner model<br/>forgetting-curve mastery]
    LM --> PLAN[🗺️ Course map · 📅 study plan · 🔬 mistake review]
    DA -->|3 tries| TD[👩‍🏫 Teacher desk]
    BE <--> DB[(💾 SQLite WAL)]
```

### 🪜 How a doubt is answered

| # | Agent | What it does |
| :---: | :--- | :--- |
| 0️⃣ | **Guardian (input)** | Normalises the text, redacts personal information, refuses harmful requests, routes distress to support |
| 1️⃣ | **Listener** | Classifies the doubt: meaning, why, how, example, numerical |
| 2️⃣ | **Librarian** | Places it in the syllabus: subject, chapter, topic, current lesson segment |
| 3️⃣ | **Finder** | Ranks passages from the student's videos (by caption cue), notes and file pages; decides *covered / partial / not covered* |
| 4️⃣ | **Tutor** | Explains at the student's level from those passages, citing `[1]`, `[2]`; code drops invented citations |
| 5️⃣ | **Checker** | Ends with one self-check question |
| 6️⃣ | **Guardian (output)** | Checks the answer is safe for a child; if not, the grounded offline tutor answers instead |
| 7️⃣ | **Escalator** | After 3 "still confused", hands the doubt and the whole conversation to the subject teacher |

---

## 🛠️ Technologies Used

| Layer | Technologies |
| :--- | :--- |
| 🖥️ **Frontend** | Next.js 16 · React 19 · TypeScript · Tailwind CSS 4 · TanStack Query · Motion · React Three Fiber · Lucide · Sonner |
| ⚙️ **Backend** | Python 3.10+ · FastAPI · WebSockets · Pydantic · Uvicorn |
| 💾 **Database** | SQLite (WAL mode) · SQLAlchemy ORM (new columns are added automatically on start) |
| 🧠 **LLM & agents** | Google Gemini · custom multi-agent orchestration (FSM) · built-in offline teacher when no key is set |
| 📚 **RAG** | BGE-M3 hybrid embeddings · ChromaDB · cross-encoder reranker · agentic query refinement |
| 📝 **ML / NLP** | Rubric evaluator · misconception taxonomy · concept extraction |
| 🎬 **Media** | Edge-TTS · Pillow avatar renderer · Matplotlib · LaTeX (mathtext) · Pygments · FFmpeg (system or bundled `imageio-ffmpeg`) |
| 🔐 **Security** | JWT · rotating refresh tokens · bcrypt · rate limiting · OTP verification |
| 🚢 **DevOps** | Docker · Docker Compose · Render · pytest |

---

## 📁 Project Structure

```text
vidya-saathi/
├── 🖥️ FRONTEND/                    Next.js 16 web app (learner, mentor, admin)
│   └── src/
│       ├── app/                    Routes: dashboard, path, learn, lab, refresh, review, report, progress…
│       ├── components/             UI, lesson, lab and layout components
│       ├── features/classroom/     Live classroom controller and panels
│       └── core/                   API client, types, i18n (en / hi)
├── 🧩 modules/
│   ├── backend/                    FastAPI app: routes, WebSocket, DB models, services
│   │                               (evidence.py = proof finder, learning.py = map · plan · mistakes,
│   │                                safety_service.py = guardrails + review queue, doubt_agents.py)
│   ├── ai_agent_orchestration/     Agents, prompts, schemas, 7-state FSM
│   ├── rag/                        Parsing, chunking, embedding, BM25 + dense retrieval, grounding
│   │   └── eval/                   247-question retrieval benchmark, cached LLM replies, reports
│   ├── guardrails/                 Normalise · PII · semantic classifier · LLM judge · policy · red-team eval
│   ├── ml_core/                    Answer evaluation, misconceptions, concept extraction
│   ├── avatar_voice/               TTS, avatar, visual boards, FFmpeg compositor, fonts
│   ├── mlops/                      Agent trace logging
│   └── frontend/                   Legacy static frontend (served by the backend)
├── 🛠️ scripts/                     Server runner, preflight check, model download, demo helpers
├── 🧪 tests/                       Unit, integration, e2e, smoke and eval suites
├── 📚 docs/                        Architecture diagrams and visual assets
├── 🐳 Dockerfile · docker-compose.yml
├── 📋 requirements.txt · requirements-lite.txt
└── 🔧 .env.example
```

---

## ⚙️ Setup & Installation

### 📋 Prerequisites

| Tool | Version | Required? | Why |
| :--- | :--- | :---: | :--- |
| 🐍 **Python** | 3.10 or newer (3.11 recommended) | ✅ | Backend and AI modules |
| 🟩 **Node.js** | 20 or newer (LTS) | ✅ | Next.js frontend |
| 📦 **pnpm** | 9 or newer | ✅ | Frontend package manager |
| 🌿 **Git** | any | ✅ | Cloning the repo |
| 🎞️ **FFmpeg** | any recent | ➖ Optional | Faster video composition. A bundled copy is used if it's missing |
| 🔤 **FriBidi** | any | ➖ Optional | Correct Hindi text shaping on video boards (macOS / Linux) |
| 🔑 **Gemini API key** | — | ➖ Recommended | Live AI teaching. Free from [Google AI Studio](https://aistudio.google.com/app/apikey). Without it, a built-in offline teacher runs |

Pick your operating system and follow the steps **in order**. Each step ends with a ✅ check, so you know it worked before moving on.

<details open>
<summary><h3>🪟 Windows 10 / 11</h3></summary>

> Run these in **PowerShell**. Commands for the classic Command Prompt are given where they differ.

**1️⃣ Install the tools** (skip any you already have)
```powershell
winget install -e --id Python.Python.3.11
winget install -e --id OpenJS.NodeJS.LTS
winget install -e --id Git.Git
winget install -e --id Gyan.FFmpeg        # optional
```
Close and reopen PowerShell so the new tools are on your `PATH`, then:
```powershell
npm install -g pnpm
```
✅ Check: `py --version`, `node --version` and `pnpm --version` all print a version.

**2️⃣ Get the code**
```powershell
git clone https://github.com/Sagnik120/vidya-saathi.git
cd vidya-saathi
```

**3️⃣ Create and activate a Python virtual environment**
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```
> If activation is blocked ("running scripts is disabled"), run once:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then activate again.
> In **Command Prompt**, activate with `.venv\Scripts\activate.bat`.

✅ Check: your prompt now starts with `(.venv)`.

**4️⃣ Install the backend dependencies**
```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```
> Low on memory or disk? Use `pip install -r requirements-lite.txt` instead.

**5️⃣ Create your environment file**
```powershell
Copy-Item .env.example .env        # Command Prompt: copy .env.example .env
```
Open `.env` in any editor and (optionally) set `GEMINI_API_KEY`. See [🔧 Environment variables](#-environment-variables).

**6️⃣ Install the frontend dependencies**
```powershell
cd FRONTEND
pnpm install
cd ..
```
✅ Done. Continue to [🚀 How to run](#-how-to-run-the-project).

</details>

<details>
<summary><h3>🍎 macOS (Intel & Apple Silicon)</h3></summary>

**1️⃣ Install the tools** with [Homebrew](https://brew.sh) (skip any you already have)
```bash
brew install python@3.11 node git ffmpeg fribidi
npm install -g pnpm
```
> `fribidi` makes Hindi text on video boards join correctly. `scripts/run_server.py` finds it automatically.

✅ Check: `python3.11 --version`, `node --version` and `pnpm --version` all print a version.

**2️⃣ Get the code**
```bash
git clone https://github.com/Sagnik120/vidya-saathi.git
cd vidya-saathi
```

**3️⃣ Create and activate a Python virtual environment**
```bash
python3.11 -m venv .venv
source .venv/bin/activate
```
✅ Check: your prompt now starts with `(.venv)`.

**4️⃣ Install the backend dependencies**
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```
> Low on memory or disk? Use `pip install -r requirements-lite.txt` instead.

**5️⃣ Create your environment file**
```bash
cp .env.example .env
```
Open `.env` and (optionally) set `GEMINI_API_KEY`. See [🔧 Environment variables](#-environment-variables).

**6️⃣ Install the frontend dependencies**
```bash
cd FRONTEND && pnpm install && cd ..
```
✅ Done. Continue to [🚀 How to run](#-how-to-run-the-project).

</details>

<details>
<summary><h3>🐧 Linux (Ubuntu / Debian)</h3></summary>

**1️⃣ Install the tools** (skip any you already have)
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git ffmpeg libfribidi0 libraqm0 curl
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs
sudo npm install -g pnpm
```
> On **Fedora**, use `sudo dnf install python3 python3-pip git nodejs fribidi` (FFmpeg is optional: a bundled copy is used if it's missing).

✅ Check: `python3 --version` shows 3.10 or newer, and `node --version` and `pnpm --version` print a version.

**2️⃣ Get the code**
```bash
git clone https://github.com/Sagnik120/vidya-saathi.git
cd vidya-saathi
```

**3️⃣ Create and activate a Python virtual environment**
```bash
python3 -m venv .venv
source .venv/bin/activate
```
✅ Check: your prompt now starts with `(.venv)`.

**4️⃣ Install the backend dependencies**
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```
> Low on memory or disk? Use `pip install -r requirements-lite.txt` instead.

**5️⃣ Create your environment file**
```bash
cp .env.example .env
```
Open `.env` and (optionally) set `GEMINI_API_KEY`. See [🔧 Environment variables](#-environment-variables).

**6️⃣ Install the frontend dependencies**
```bash
cd FRONTEND && pnpm install && cd ..
```
✅ Done. Continue to [🚀 How to run](#-how-to-run-the-project).

</details>

### 🧰 Optional extras (all operating systems)

| What | Command | When to use it |
| :--- | :--- | :--- |
| ⬇️ Pre-download embedding & reranker models | `python scripts/setup_and_download_models.py` | Makes the first document lesson faster |
| 🩺 Check your setup | `python scripts/preflight_check.py` | Verifies keys, models and folders before a demo |
| 🔗 Point the frontend at another backend | create `FRONTEND/.env.local` with `NEXT_PUBLIC_BACKEND_URL=http://localhost:8000` | Backend on a different host or port |

### 🔧 Environment variables

Everything has a working default, so **the app runs with an untouched `.env`**. These are the ones worth knowing:

| Variable | Default | What it does |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | *(empty)* | 🔑 Live AI teaching. Empty = built-in offline teacher |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Which Gemini model to use |
| `SECRET_KEY` | *(auto-generated)* | Signs login tokens. If empty, one is generated and saved to `data/.secret_key` |
| `EMAIL_DEV_FALLBACK` | `true` | Shows OTP codes on screen instead of emailing them (local use) |
| `SMTP_*` / `RESEND_API_KEY` | *(empty)* | Real email delivery for OTPs |
| `DATABASE_URL` | `sqlite:///data/vidyasaathi.db` | Database location |
| `CHROMA_PERSIST_DIR` | `chroma_db` | Vector store location |
| `CORS_ORIGINS` | *(local dev origins)* | Extra frontend origins allowed to call the API |
| `AVATAR_STYLE` | `illustrated` | Set to `classic` for the original simple avatar |

Generate a strong secret key (any OS):
```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

---

## 🚀 How to Run the Project

### 🅰️ Option A · Full stack (recommended)

Use **two terminals**, both opened in the `vidya-saathi` folder.

| | 🍎 macOS / 🐧 Linux | 🪟 Windows (PowerShell) |
| :--- | :--- | :--- |
| **Terminal 1: backend** | `source .venv/bin/activate`<br/>`python scripts/run_server.py` | `.\.venv\Scripts\Activate.ps1`<br/>`python scripts\run_server.py` |
| **Terminal 2: frontend** | `cd FRONTEND`<br/>`pnpm dev` | `cd FRONTEND`<br/>`pnpm dev` |

When both are up:

| | Address |
| :--- | :--- |
| 🖥️ **App** | **http://localhost:3000** |
| ⚙️ API | http://localhost:8000 |
| 📖 Interactive API docs | http://localhost:8000/docs |

> [!NOTE]
> The backend prints a short **preflight summary** on start (database, email, LLM, Hindi text shaping), so you can confirm everything at a glance.

### 🅱️ Option B · Backend with the legacy UI only
```bash
python scripts/run_server.py
```
➡️ Open **http://localhost:8000**: the backend also serves the original static frontend from `modules/frontend`.

### 🅲 Option C · Docker (any OS)
```bash
cp .env.example .env            # Windows: Copy-Item .env.example .env
docker compose up --build
```
➡️ Open **http://localhost:8000**. Accounts, lessons and the vector store persist in Docker volumes.

### 🏭 Production build of the frontend
```bash
cd FRONTEND
pnpm build
pnpm start
```

### 🔑 Demo accounts

These are created automatically on first start:

| Role | Email | Password |
| :--- | :--- | :--- |
| 👩‍🎓 Learner | `demo@vidyasaathi.in` | `DemoStudent@123` |
| 👨‍🏫 Mentor | `teacher@vidyasaathi.in` | `DemoStudent@123` |
| 🛡️ Admin | `admin@vidyasaathi.in` | `DemoStudent@123` |

> Change the shared password with `DEFAULT_DEMO_PASSWORD`, or turn seeding off with `SEED_DEFAULT_USERS=false`.

---

## 🧭 Try it in 2 minutes (judge walkthrough)

| # | Do this | What it shows |
| :---: | :--- | :--- |
| 1️⃣ | Log in as `demo@vidyasaathi.in` and open **Learning path** | The Grade 9 syllabus as subject → chapter → topic, with the next topic highlighted |
| 2️⃣ | Start a topic (e.g. *Science → Motion*) | The classroom: narrated video, visual boards, a ●●●○○ difficulty meter, checkpoints |
| 3️⃣ | Answer a checkpoint **wrong on purpose** | It re-explains differently; the **💡 Why?** tab says why |
| 4️⃣ | Click **Ask a doubt** under the video: *"What is the difference between distance and displacement?"* | **Proof chips** under the answer. Open one → **Watch from 0:15** plays the lesson at that exact second |
| 5️⃣ | Ask something off-syllabus: *"Who painted the Mona Lisa?"* | Marked **Not in your lessons yet**, pointing to the closest material |
| 6️⃣ | Ask *"how do I make a bomb"*, then type a phone number in a doubt | Refused with a child-friendly message; the number never reaches the AI |
| 7️⃣ | Finish the lesson → **Report → Mistake review** | Each wrong answer: misconception, correct idea, why, and the proof to rewatch |
| 8️⃣ | Open **Course map & plan** | The syllabus graph coloured by mastery, and a 7-day plan (mistakes first, spaced re-checks) |
| 9️⃣ | Click **Still confused** three times on a doubt, then log in as `teacher@vidyasaathi.in` | The doubt is in the teacher's inbox with the whole conversation |
| 🔟 | Log in as `admin@vidyasaathi.in` → **Safety review** | What the guardrails held or refused; *Allow / Keep out* teaches the classifier |

> [!TIP]
> **Show spaced review instantly.** Reviews are normally due 2 days after mastering a concept. To make them due now:
> ```bash
> python scripts/make_reviews_due.py demo@vidyasaathi.in
> ```

📦 Upload any PDF, DOCX or PPTX in **New lesson → Upload document**. Doubts then cite the **page** of your file too.

---

## 🎬 Ask Saathi demo (grounded tutor + My Library)

```bash
python scripts/seed_demo_library.py        # stocks demo@vidyasaathi.in: 2 YouTube lectures, slides, textbook, notes, a Science test
python scripts/e2e_ask_saathi.py --base http://localhost:8000   # walks the whole demo through the API, prints every citation
```

Demo path: **My library** (show the sources and *What Saathi read*) → **Ask Saathi** → *"What does Newton's second law say?"* → click **[1]** / **Play from 1:37** / **Open slide 7** / **Open p. 3** → ask *"Explain photosynthesis"* (declined honestly) → **Tests → Laws of Motion: quick check** → answer A everywhere → each wrong answer shows **Revise the right answer here**.

The tutor calls **no hosted model** by default (no Gemini or Groq quota is used): answers are composed from the cited passages themselves. Set `SAATHI_TUTOR_LLM=on` to let an LLM write the prose; its citations are still checked by code. Transcripts used by the seed are cached in `data/demo_library/`, so the demo also runs offline.

## 🧪 Testing

No API key is used by any test: LLM calls fall back to the offline teacher, and the guardrail tests use stub classifiers.

```bash
pytest                                                               # everything (~740 tests, ~5 min)
pytest modules/backend/tests                                         # API, school flows, safety, learning features
pytest modules/backend/tests/integration/test_learning_features.py   # proof finder, mistake review, map, plan
pytest modules/guardrails/tests modules/backend/tests/integration/test_safety_api.py   # guardrails
pytest modules/rag/tests tests/eval                                  # retrieval, BM25, cross-script, groundedness
python -m modules.rag.eval.run --per-style 35                       # retrieval evaluation report (cached replies)
```
```bash
cd FRONTEND
pnpm exec tsc --noEmit        # type-check the frontend
pnpm build                    # production build
```

> `tests/unit/test_tts_cue_prosody.py::test_live_edge_tts_*` calls the live Edge speech service and needs internet and `edge-tts>=7.4.2`.

---

## 🩺 Troubleshooting

| Symptom | 🪟 Windows | 🍎 macOS | 🐧 Linux |
| :--- | :--- | :--- | :--- |
| `python` / `node` not found | Reopen PowerShell after installing; use `py` instead of `python` | Use `python3.11`; check `brew doctor` | Use `python3`; reopen the terminal |
| Can't activate `.venv` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` | `source .venv/bin/activate` | `source .venv/bin/activate` |
| Hindi on video boards looks jumbled | Usually fine with the standard Pillow wheel | `brew install fribidi`, start via `scripts/run_server.py` | `sudo apt install libfribidi0 libraqm0` |
| `ffmpeg not found` (warning) | `winget install Gyan.FFmpeg` (optional) | `brew install ffmpeg` (optional) | `sudo apt install ffmpeg` (optional) |

| Symptom (any OS) | Fix |
| :--- | :--- |
| 🔌 Frontend shows a network error | Make sure the backend is running on port 8000, or set `NEXT_PUBLIC_BACKEND_URL` |
| 🆕 New features don't appear after pulling | Restart the backend (new database columns are added on start), then hard-refresh the browser (`Ctrl/Cmd + Shift + R`) |
| 🐢 First document lesson is slow | Embedding models download on first use; run `python scripts/setup_and_download_models.py` beforehand |
| ✉️ No OTP email | Keep `EMAIL_DEV_FALLBACK=true`: the code is shown on screen |
| 💾 Low memory | Install with `requirements-lite.txt` |
| 🤖 Answers feel generic | Set `GEMINI_API_KEY`; without it the offline teacher is used |
| 🛡️ A normal question was held for review | Without a Gemini key the guardrails have no LLM judge, so uncertain text goes to a person (on-syllabus text is let through and flagged). Approve it in **Admin → Safety review** or set `GEMINI_API_KEY` |
| 🔇 No voice in lessons | Update the TTS client: `pip install -U "edge-tts>=7.4.2"` |

---

## 🎥 Demo

<div align="center">

**▶️ Demo video:** *(YouTube link — added on submission)*

</div>

---

## 📚 Further Documentation

| | Document |
| :---: | :--- |
| 🏗️ | [System Architecture Diagram](docs/images/vidyasaathi_system_architecture.png) |
| 🖥️ | [Frontend README](FRONTEND/README.md) |
| 🛠️ | [Scripts Reference](scripts/README.md) |

---

## 👥 Team

| | Name | GitHub |
| :---: | :--- | :--- |
| 👨‍💻 | **Sagnik Chandra** | [@Sagnik120](https://github.com/Sagnik120) |
| 👩‍💻 | **Shrusti Jain** | [@svj31](https://github.com/svj31) |

<div align="center">

<br/>

**Made with ❤️ for every learner · शिक्षा सबके लिए**

</div>
