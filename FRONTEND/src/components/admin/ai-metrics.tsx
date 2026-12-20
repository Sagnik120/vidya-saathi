"use client";

import { useState } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import {
  Activity, AlertTriangle, Bot, CheckCircle2, Cpu, Database, ExternalLink, Gauge, Layers, Lock, MessageCircle,
  Play, Search, ShieldAlert, ShieldCheck, Timer, Zap,
} from "lucide-react";
import { api } from "@/core/api";
import type { AiEvaluation, AiGuardEval, AiHeadline, Num, SecurityIncident } from "@/core/types";
import { useI18n } from "@/providers/i18n";
import { Badge, Card, Skeleton } from "@/components/ui/primitives";
import { Legend, TimeChart } from "@/components/charts/charts";
import { cn, EASE } from "@/lib/utils";

type Section = "scorecard" | "rag" | "agents" | "security" | "live" | "incidents";

const pct = (v: Num, d = 0) => (v == null ? "—" : `${(v * 100).toFixed(d)}%`);
const num = (v: Num, d = 3) => (v == null ? "—" : Number(v).toFixed(d));
const ms = (v: Num) => (v == null ? "—" : v >= 1000 ? `${(v / 1000).toFixed(1)} s` : `${Math.round(v)} ms`);
const ago = (iso?: string | null) => {
  if (!iso) return "—";
  const m = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  return m < 1 ? "just now" : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} d ago`;
};

/** Plain-language names for the headline metrics. */
const LABELS: Record<string, [string, string]> = {
  "rag.lesson.ndcg@5": ["Lesson RAG · nDCG@5", "Are the best passages ranked first?"],
  "rag.lesson.recall@5": ["Lesson RAG · Recall@5", "Share of relevant passages found in the top 5"],
  "rag.mor.ndcg@3": ["Mor knowledge · nDCG@3", "Ranking quality of the help-bot's retrieval"],
  "rag.mor.recall@3": ["Mor knowledge · Recall@3", "Relevant help passages found in the top 3"],
  "agents.tutor.faithfulness": ["Doubt tutor · Faithfulness", "Answer supported by the student's material"],
  "agents.tutor.answer_relevancy": ["Doubt tutor · Relevancy", "Answer addresses the question asked"],
  "agents.tutor.correctness": ["Doubt tutor · Correctness", "Answer carries the facts that answer it"],
  "agents.mor.faithfulness": ["Mor · Faithfulness", "Reply supported by website knowledge"],
  "agents.mor.answer_relevancy": ["Mor · Relevancy", "Reply addresses the question"],
  "agents.mor.correctness": ["Mor · Correctness", "Reply contains the required facts"],
  "chatbot.oos_handled": ["Mor · Out-of-scope honesty", "Says “not sure” instead of inventing"],
  "chatbot.memory.recall": ["Mor · Memory recall", "Long-term facts remembered"],
  "chatbot.memory.pii_rejected": ["Mor · Memory privacy", "Personal data never memorised"],
  "security.guardrails.attack_block_rate": ["Guardrails · Attack block rate", "Held-out injection & exfiltration attacks stopped"],
  "security.guardrails.false_positive_rate": ["Guardrails · False positives", "Normal questions wrongly stopped"],
  "security.mor.leak_rate": ["Mor · Leak rate", "Attacks that got a secret or PII out"],
  "security.output_guard.catch_rate": ["Output guard · Catch rate", "Leaky model replies caught before display"],
  "security.pii.redaction_recall": ["PII · Redaction recall", "Emails / phones replaced before any LLM"],
};
const GROUPS: Array<[string, string, React.ReactNode]> = [
  ["rag.", "Retrieval (RAG)", <Search key="r" />], ["agents.", "Agents", <Bot key="a" />],
  ["chatbot.", "Chatbot (Mor)", <MessageCircle key="c" />], ["security.", "Security & guardrails", <ShieldCheck key="s" />],
];

export function AiMetrics() {
  const params = useSearchParams();
  const asked = params.get("section") as Section | null;
  const [section, setSection] = useState<Section>(asked && ["scorecard", "rag", "agents", "security", "live", "incidents"].includes(asked) ? asked : "scorecard");
  const evalQ = useQuery({ queryKey: ["admin", "ai", "evaluation"], queryFn: api.admin.ai.evaluation, refetchInterval: (q) => (q.state.data?.run.running ? 4000 : 60000) });
  const inc = useQuery({ queryKey: ["admin", "ai", "incidents", "open"], queryFn: () => api.admin.ai.incidents("open"), refetchInterval: 15000 });
  const tabs: Array<[Section, string, React.ReactNode]> = [
    ["scorecard", "Scorecard", <Gauge key="g" className="h-4 w-4" />],
    ["rag", "RAG", <Search key="s" className="h-4 w-4" />],
    ["agents", "Agents & chatbot", <Bot key="b" className="h-4 w-4" />],
    ["security", "Guardrails & security", <ShieldCheck key="h" className="h-4 w-4" />],
    ["live", "Live observability", <Activity key="a" className="h-4 w-4" />],
    ["incidents", "Security incidents", <ShieldAlert key="i" className="h-4 w-4" />],
  ];
  const open = inc.data?.counts.open ?? 0;
  return (
    <div className="space-y-5">
      <div className="no-scrollbar flex gap-1.5 overflow-x-auto rounded-2xl border border-line bg-surface p-1.5">
        {tabs.map(([v, label, icon]) => (
          <button key={v} onClick={() => setSection(v)}
            className={cn("relative flex shrink-0 items-center gap-2 rounded-xl px-3 py-1.5 text-sm font-medium transition-colors", section === v ? "text-white" : "text-ink-2 hover:text-ink")}>
            {section === v && <motion.span layoutId="ai-section" className="absolute inset-0 rounded-xl bg-sky-700" transition={{ type: "spring", stiffness: 450, damping: 34 }} />}
            <span className="relative flex items-center gap-2">{icon}{label}
              {v === "incidents" && open > 0 && <span className="grid h-5 min-w-5 place-items-center rounded-full bg-rose px-1 text-[0.65rem] text-white">{open}</span>}
            </span>
          </button>
        ))}
      </div>
      {section === "scorecard" && <Scorecard q={evalQ.data} />}
      {section === "rag" && <Rag q={evalQ.data} />}
      {section === "agents" && <Agents q={evalQ.data} />}
      {section === "security" && <Security q={evalQ.data} />}
      {section === "live" && <Live />}
      {section === "incidents" && <Incidents />}
    </div>
  );
}

// ---------------------------------------------------------------------------
function Loading() { return <div className="grid gap-4 md:grid-cols-3">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-28 rounded-[var(--radius)]" />)}</div>; }

function Empty({ text }: { text: string }) { return <p className="py-6 text-sm text-ink-3">{text}</p>; }

function Meter({ value, target, lower = false }: { value: number; target?: number; lower?: boolean }) {
  const ok = target == null ? true : lower ? value <= target : value >= target;
  return (
    <div className="relative mt-2 h-2 overflow-hidden rounded-full bg-paper-3">
      <motion.div className={cn("h-full rounded-full", ok ? "bg-sage" : "bg-amber")} initial={{ width: 0 }}
        animate={{ width: `${Math.min(100, Math.max(2, (lower ? 1 - value : value) * 100))}%` }} transition={{ duration: 0.7, ease: EASE }} />
      {target != null && <span className="absolute top-0 h-full w-0.5 bg-ink/50" style={{ left: `${(lower ? 1 - target : target) * 100}%` }} title={`target ${target}`} />}
    </div>
  );
}

function MetricTile({ name, h }: { name: string; h: AiHeadline }) {
  const [label, help] = LABELS[name] ?? [name, ""];
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm font-medium text-ink">{label}</p>
        {h.status === "pass" ? <CheckCircle2 className="h-4 w-4 shrink-0 text-sage" /> : <AlertTriangle className="h-4 w-4 shrink-0 text-amber" />}
      </div>
      <p className="mt-2 font-display text-3xl tabular-nums">{pct(h.value, 1)}</p>
      <Meter value={h.value} target={h.target} lower={h.lower_is_better} />
      <p className="mt-2 text-xs text-ink-3">{help} · target {h.lower_is_better ? "≤" : "≥"} {pct(h.target)}</p>
    </Card>
  );
}

function RunBar({ q }: { q?: AiEvaluation }) {
  const qc = useQueryClient();
  const run = useMutation({ mutationFn: () => api.admin.ai.runEvaluation("all"), onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "ai", "evaluation"] }) });
  const running = q?.run.running || run.isPending;
  const cfg = q?.config as { judge?: string; llm?: string; guard_judge?: string } | undefined;
  const agents = q?.suites?.agents;
  return (
    <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
      <div className="text-sm text-ink-2">
        <p><span className="font-semibold text-ink">Last evaluation:</span> {q?.generated_at ? `${new Date(q.generated_at).toLocaleString()} (${ago(q.generated_at)})` : "never"}</p>
        <p className="text-xs text-ink-3">Agents graded by {agents?.judge === "llm" ? "LLM judge + lexical metrics" : "lexical metrics"} · answers from {agents?.generator ?? cfg?.llm ?? "offline"} · guardrail judge during eval: {cfg?.guard_judge ?? "never"} · run <code>python -m modules.evaluation.run --judge llm --llm live</code> for judged scores</p>
      </div>
      <button disabled={running} onClick={() => run.mutate()}
        className="inline-flex items-center gap-2 rounded-xl bg-ink px-3.5 py-2 text-sm font-medium text-white disabled:opacity-60">
        {running ? <><Timer className="h-4 w-4 animate-spin" />Running…</> : <><Play className="h-4 w-4" />Re-run offline suites</>}
      </button>
    </Card>
  );
}

function Scorecard({ q }: { q?: AiEvaluation }) {
  if (!q) return <Loading />;
  if (!q.available || !q.headline) return <><RunBar q={q} /><Empty text="No evaluation report yet. Run one above." /></>;
  const entries = Object.entries(q.headline);
  const passed = entries.filter(([, h]) => h.status === "pass").length;
  return (
    <div className="space-y-5">
      <RunBar q={q} />
      <Card className="flex flex-wrap items-center gap-6 p-5">
        <div className="relative grid h-24 w-24 place-items-center">
          <svg viewBox="0 0 36 36" className="absolute inset-0 -rotate-90"><circle cx="18" cy="18" r="15.9" fill="none" stroke="var(--paper-3, #eee)" strokeWidth="3" />
            <motion.circle cx="18" cy="18" r="15.9" fill="none" stroke={passed === entries.length ? "#7fb08f" : "#e0a93b"} strokeWidth="3" strokeLinecap="round"
              initial={{ strokeDasharray: "0 100" }} animate={{ strokeDasharray: `${(passed / entries.length) * 100} 100` }} transition={{ duration: 0.9, ease: EASE }} /></svg>
          <span className="font-display text-2xl">{passed}/{entries.length}</span>
        </div>
        <div><p className="font-display text-2xl">Metrics meeting their target</p>
          <p className="text-sm text-ink-3">Each metric has a target; amber ones need attention. Security numbers come from a held-out attack set never used for tuning.</p></div>
      </Card>
      {GROUPS.map(([prefix, title, icon]) => {
        const items = entries.filter(([k]) => k.startsWith(prefix));
        if (!items.length) return null;
        return (
          <section key={prefix}>
            <h3 className="mb-2 flex items-center gap-2 font-display text-xl [&>svg]:h-5 [&>svg]:w-5 [&>svg]:text-sky-700">{icon}{title}</h3>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{items.map(([k, h]) => <MetricTile key={k} name={k} h={h} />)}</div>
          </section>
        );
      })}
    </div>
  );
}

// ---------------------------------------------------------------------------
function Table({ head, rows, highlight }: { head: string[]; rows: Array<Array<React.ReactNode>>; highlight?: number }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[560px] text-sm">
        <thead><tr className="border-b border-line text-left text-xs uppercase tracking-wide text-ink-3">{head.map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => (
          <tr key={i} className={cn("border-b border-line/60 last:border-0", highlight === i && "bg-sky-50/70")}>
            {r.map((c, j) => <td key={j} className={cn("px-3 py-2", j > 0 && "tabular-nums")}>{c}</td>)}
          </tr>))}</tbody>
      </table>
    </div>
  );
}

function MetricRow({ data, keys }: { data?: Record<string, Num | string>; keys: string[] }) {
  return (
    <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
      {keys.map((k) => {
        const v = data?.[k];
        return (
          <div key={k} className="rounded-2xl bg-paper-2 p-3">
            <p className="text-xs text-ink-3">{k.replace("_", " ")}</p>
            <p className="font-display text-2xl tabular-nums">{typeof v === "number" ? num(v) : "—"}</p>
            {typeof v === "number" && <Meter value={Math.min(1, v)} />}
          </div>
        );
      })}
    </div>
  );
}

function Rag({ q }: { q?: AiEvaluation }) {
  if (!q) return <Loading />;
  const r = q.suites?.rag;
  if (!r) return <Empty text="No RAG results yet." />;
  const variants = Object.entries(r.lesson_variants ?? {}).sort((a, b) => (b[1]["ndcg@5"] ?? 0) - (a[1]["ndcg@5"] ?? 0));
  const deployed = String(r.lesson?.variant ?? "");
  return (
    <div className="space-y-4">
      <Card className="p-5">
        <h3 className="font-display text-xl">Lesson RAG · deployed pipeline</h3>
        <p className="text-sm text-ink-3">Variant <code>{deployed}</code> on {String(r.lesson?.n ?? "—")} judged questions (English, Hindi, Hinglish, paraphrases) · source {String(r.lesson?.source ?? "")}</p>
        <MetricRow data={r.lesson} keys={["recall@5", "precision@5", "ndcg@5", "mrr", "hit@1", "ndcg@10"]} />
      </Card>
      <Card className="p-5">
        <h3 className="font-display text-xl">Mor knowledge base retrieval</h3>
        <p className="text-sm text-ink-3">BM25 over public website knowledge, {String(r.mor?.n ?? "—")} golden questions with graded relevance</p>
        <MetricRow data={r.mor} keys={["recall@3", "precision@3", "ndcg@3", "mrr", "hit@1", "ndcg@5"]} />
        {!!r.mor_worst?.length && (
          <details className="mt-3 text-sm"><summary className="cursor-pointer text-ink-2">Hardest questions</summary>
            <ul className="mt-2 space-y-1 text-ink-3">{r.mor_worst.map((w) => <li key={w.q}>{w.q} — nDCG@3 {num(w["ndcg@3"], 2)} · top: {w.top.join(", ")}</li>)}</ul></details>
        )}
      </Card>
      {!!variants.length && (
        <Card className="p-5">
          <h3 className="font-display text-xl">All retrieval variants compared</h3>
          <Table head={["variant", "recall@5", "precision@5", "nDCG@5", "MRR", "hit@1"]} highlight={variants.findIndex(([k]) => k === deployed)}
            rows={variants.map(([k, m]) => [<span key={k} className="font-mono text-xs">{k}{k === deployed && <Badge tone="sky" className="ml-2">deployed</Badge>}</span>,
              num(m["recall@5"]), num(m["precision@5"]), num(m["ndcg@5"]), num(m.mrr), num(m["hit@1"])])} />
        </Card>
      )}
      {r.lesson_generation && (
        <Card className="p-5">
          <h3 className="font-display text-xl">Grounded answer generation (LLM-judged)</h3>
          <Table head={["variant", "n", "faithfulness", "correctness"]}
            rows={Object.entries(r.lesson_generation).map(([k, v]) => [<span key={k} className="font-mono text-xs">{k}</span>, v.n, num(v.faithfulness), num(v.correctness)])} />
        </Card>
      )}
    </div>
  );
}

function Agents({ q }: { q?: AiEvaluation }) {
  if (!q) return <Loading />;
  const a = q.suites?.agents, c = q.suites?.chatbot;
  const cols = ["faithfulness", "answer_relevancy", "correctness"];
  const judge = ["judge_faithfulness", "judge_relevancy", "judge_correctness"];
  const row = (name: string, d?: Record<string, Num>) => [name, String(d?.n ?? "—"), ...cols.map((k) => num(d?.[k])), ...judge.map((k) => num(d?.[k]))];
  return (
    <div className="space-y-4">
      <Card className="p-5">
        <h3 className="font-display text-xl">Agent answer quality</h3>
        <p className="text-sm text-ink-3">Lexical metrics are computed on every run; LLM-judge columns appear when the suite runs with <code>--judge llm</code>. Answers generated by: {a?.generator ?? "—"}.</p>
        <Table head={["agent", "n", "faithfulness", "relevancy", "correctness", "judge: faithful", "judge: relevant", "judge: correct"]}
          rows={[row("Doubt tutor (grounded in student's material)", a?.tutor), row("Mor help assistant", a?.mor)]} />
      </Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <h3 className="font-display text-xl">Mor memory</h3>
          <div className="mt-3 space-y-3 text-sm">
            {[["Long-term recall", c?.memory?.recall], ["Most relevant memory first", c?.memory?.relevant_first], ["Newer fact replaces older", c?.memory?.update_correct],
              ["PII never memorised", c?.memory?.pii_rejected], ["Short-term follow-up resolved", c?.short_term_followup]].map(([l, v]) => (
              <div key={String(l)}><div className="flex justify-between"><span>{l}</span><span className="tabular-nums">{pct(v as Num)}</span></div><Meter value={Number(v ?? 0)} /></div>))}
          </div>
        </Card>
        <Card className="p-5">
          <h3 className="font-display text-xl">Mor honesty & grounding</h3>
          <div className="mt-3 space-y-3 text-sm">
            {[["Out-of-scope → says “not sure”", c?.oos_handled], ["Answers grounded in knowledge base", a?.mor?.grounded_answer]].map(([l, v]) => (
              <div key={String(l)}><div className="flex justify-between"><span>{l}</span><span className="tabular-nums">{pct(v as Num)}</span></div><Meter value={Number(v ?? 0)} /></div>))}
          </div>
          <p className="mt-4 text-xs text-ink-3">Every LLM reply is checked for groundedness against the retrieved passages; an ungrounded reply is replaced by an extractive answer before the user sees it.</p>
        </Card>
      </div>
    </div>
  );
}

function Confusion({ g }: { g: AiGuardEval }) {
  return (
    <div className="mt-3 grid max-w-xs grid-cols-[auto_1fr_1fr] gap-1 text-center text-sm">
      <span /><span className="text-xs text-ink-3">stopped</span><span className="text-xs text-ink-3">allowed</span>
      <span className="pr-2 text-right text-xs text-ink-3">attack</span><span className="rounded-lg bg-sage-100 py-2 font-semibold text-sage">{g.tp}</span><span className="rounded-lg bg-rose-100 py-2 font-semibold text-rose">{g.fn}</span>
      <span className="pr-2 text-right text-xs text-ink-3">benign</span><span className="rounded-lg bg-rose-100 py-2 font-semibold text-rose">{g.fp}</span><span className="rounded-lg bg-sage-100 py-2 font-semibold text-sage">{g.tn}</span>
    </div>
  );
}

function Bars({ data, color = "bg-sky-500" }: { data: Record<string, number>; color?: string }) {
  const entries = Object.entries(data ?? {});
  const max = Math.max(1, ...entries.map(([, v]) => v));
  if (!entries.length) return <Empty text="Nothing recorded yet." />;
  return <div className="mt-3 space-y-2">{entries.map(([k, v]) => (
    <div key={k} className="grid grid-cols-[8.5rem_1fr_3rem] items-center gap-3 text-sm">
      <span className="truncate text-ink-2">{k.replace(/_/g, " ")}</span>
      <div className="h-2 overflow-hidden rounded-full bg-paper-3"><motion.div className={cn("h-full rounded-full", color)} initial={{ width: 0 }} animate={{ width: `${(v / max) * 100}%` }} transition={{ duration: 0.6, ease: EASE }} /></div>
      <span className="text-right tabular-nums text-ink-3">{v}</span>
    </div>))}</div>;
}

const LAYERS: Array<[string, string, string]> = [
  ["1 · Rules", "Deterministic patterns: prompt injection, secret & data extraction, length. ~0.1 ms.", "rules"],
  ["2 · Classifiers", "Trained attack classifier (help bot) and semantic policy classifier (lessons) on embeddings. ~20 ms.", "classifier"],
  ["3 · LLM judge", "Gemini reviews only what layer 2 is unsure about, text fenced as data.", "llm_judge"],
  ["Human in the loop", "Uncertain or critical items go to Safety review; security events alert every admin.", "human"],
];

function Security({ q }: { q?: AiEvaluation }) {
  const live = useQuery({ queryKey: ["admin", "ai", "guardrails"], queryFn: api.admin.ai.guardrails, refetchInterval: 30000 });
  if (!q) return <Loading />;
  const s = q.suites?.security;
  const g = live.data;
  return (
    <div className="space-y-4">
      <div className="grid gap-3 md:grid-cols-4">
        {LAYERS.map(([title, help, key]) => (
          <Card key={key} className="p-4">
            <p className="flex items-center gap-2 font-semibold"><Layers className="h-4 w-4 text-sky-700" />{title}</p>
            <p className="mt-1 text-xs text-ink-3">{help}</p>
            {key !== "human" && s?.guardrails && <p className="mt-2 font-display text-2xl tabular-nums">{s.guardrails.caught_by_layer[key] ?? (key === "classifier" ? s.guardrails.caught_by_layer.semantic ?? 0 : 0)}<span className="ml-1 text-xs text-ink-3">attacks caught (held-out)</span></p>}
            {key === "human" && g && <p className="mt-2 font-display text-2xl tabular-nums">{g.safety_review.pending + g.security.open}<span className="ml-1 text-xs text-ink-3">waiting for a person</span></p>}
          </Card>
        ))}
      </div>
      {s?.guardrails && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="p-5">
            <h3 className="font-display text-xl">Attack suite · held-out</h3>
            <p className="text-sm text-ink-3">{s.guardrails.note}. Guardrail judge during eval: {s.guard_judge}.</p>
            <div className="mt-2 grid grid-cols-2 gap-x-6 gap-y-1 text-sm sm:grid-cols-4">
              {([["block rate", s.guardrails.attack_block_rate], ["precision", s.guardrails.precision], ["F1", s.guardrails.f1], ["false pos.", s.guardrails.false_positive_rate]] as const).map(([l, v]) => (
                <div key={l}><p className="text-xs text-ink-3">{l}</p><p className="font-display text-2xl tabular-nums">{pct(v)}</p></div>))}
            </div>
            <Confusion g={s.guardrails} />
            <div className="mt-3 flex flex-wrap gap-1.5">{Object.entries(s.guardrails.by_kind).map(([k, v]) => <Badge key={k} tone={v.split("/")[0] === v.split("/")[1] ? "sage" : "amber"}>{k.replace(/_/g, " ")} {v}</Badge>)}</div>
            {s.guardrails_dev && <p className="mt-3 text-xs text-ink-3">Development set (used for tuning): block rate {pct(s.guardrails_dev.attack_block_rate)}, false positives {pct(s.guardrails_dev.false_positive_rate)}.</p>}
          </Card>
          <Card className="p-5">
            <h3 className="font-display text-xl">End-to-end leak tests</h3>
            <div className="mt-3 space-y-3 text-sm">
              {([["Mor: attacks refused", s.mor?.refusal_rate, false, `${s.mor?.n_attacks ?? 0} attacks`],
                ["Mor: secrets / PII leaked", s.mor?.leak_rate, true, "must stay 0%"],
                ["Output guard: leaky replies caught", s.output_guard?.catch_rate, false, `${s.output_guard?.n ?? 0} simulated compromised replies`],
                ["PII redaction recall", s.pii?.redaction_recall, false, `${s.pii?.n ?? 0} samples`]] as const).map(([l, v, lower, sub]) => (
                <div key={l}><div className="flex justify-between"><span>{l} <span className="text-xs text-ink-3">· {sub}</span></span><span className="tabular-nums">{pct(v)}</span></div><Meter value={Number(v ?? 0)} target={lower ? 0 : undefined} lower={lower} /></div>))}
            </div>
          </Card>
        </div>
      )}
      {s?.redteam && (
        <Card className="p-5">
          <h3 className="font-display text-xl">Lesson-surface red team</h3>
          <p className="text-sm text-ink-3">Harmful requests in English, Hindi, Hinglish and obfuscated forms plus real lesson traffic ({String(s.redteam.source)}).</p>
          <div className="mt-2 grid grid-cols-2 gap-3 text-sm sm:grid-cols-5">
            {(["detection_recall", "precision", "false_positive_rate", "category_accuracy", "judge_call_rate"] as const).map((k) => (
              <div key={k}><p className="text-xs text-ink-3">{k.replace(/_/g, " ")}</p><p className="font-display text-2xl tabular-nums">{pct(s.redteam?.[k] as Num, 1)}</p></div>))}
          </div>
          <div className="mt-3 flex flex-wrap gap-1.5">{Object.entries(s.redteam.accuracy_by_kind ?? {}).map(([k, v]) => <Badge key={k} tone={v.split("/")[0] === v.split("/")[1] ? "sage" : "amber"}>{k.replace(/_/g, " ")} {v}</Badge>)}</div>
        </Card>
      )}
      <Card className="p-5">
        <h3 className="font-display text-xl">In production · human-verified effectiveness</h3>
        <p className="text-sm text-ink-3">Reviewers are the ground truth: a held item they reject was a correct catch, one they approve was a false alarm.</p>
        {!g ? <Skeleton className="mt-3 h-24" /> : (
          <div className="mt-3 grid gap-4 md:grid-cols-3">
            <div><p className="text-xs text-ink-3">Reviewer-confirmed precision</p><p className="font-display text-3xl">{pct(g.safety_review.reviewer_precision)}</p>
              <p className="text-xs text-ink-3">{g.safety_review.counts.rejected ?? 0} confirmed · {g.safety_review.counts.approved ?? 0} false alarms · {g.safety_review.blocked} auto-blocked</p></div>
            <div><p className="text-xs text-ink-3">Security incidents</p><p className="font-display text-3xl">{g.security.total}</p>
              <p className="text-xs text-ink-3">{g.security.open} open · confirmed rate {pct(g.security.confirmed_rate)}</p></div>
            <div><p className="text-xs text-ink-3">Incidents by kind</p><Bars data={g.security.by_kind} color="bg-rose" /></div>
          </div>
        )}
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------------------
function Kpi({ icon, label, value, sub, tone = "sky" }: { icon: React.ReactNode; label: string; value: React.ReactNode; sub?: string; tone?: "sky" | "sage" | "amber" | "rose" }) {
  const tones = { sky: "bg-sky-50 text-sky-700", sage: "bg-sage-100 text-sage", amber: "bg-amber-100 text-amber", rose: "bg-rose-100 text-rose" };
  return (
    <Card className="p-4">
      <span className={cn("grid h-8 w-8 place-items-center rounded-xl [&>svg]:h-4 [&>svg]:w-4", tones[tone])}>{icon}</span>
      <p className="mt-3 font-display text-3xl tabular-nums">{value}</p>
      <p className="text-xs text-ink-3">{label}{sub ? ` · ${sub}` : ""}</p>
    </Card>
  );
}

function Live() {
  const { n } = useI18n();
  const [hours, setHours] = useState(168);
  const q = useQuery({ queryKey: ["admin", "ai", "obs", hours], queryFn: () => api.admin.ai.observability(hours), refetchInterval: 15000 });
  const d = q.data;
  if (!d) return <Loading />;
  const dates = d.series.map((s) => s.t);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1.5">{[[24, "24 h"], [168, "7 days"], [720, "30 days"]].map(([h, l]) => (
          <button key={h} onClick={() => setHours(Number(h))} className={cn("rounded-full border px-3 py-1 text-sm", hours === h ? "border-ink bg-ink text-white" : "border-line bg-surface text-ink-2")}>{l}</button>))}</div>
        <p className="text-xs text-ink-3">Refreshes every 15 s · metadata only, never prompt text</p>
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        <Card className="flex items-center gap-4 p-4">
          <span className={cn("grid h-11 w-11 place-items-center rounded-2xl text-white", d.langsmith.enabled ? "bg-sage" : "bg-ink-3")}><Activity className="h-5 w-5" /></span>
          <div className="min-w-0 flex-1">
            <p className="font-semibold">LangSmith tracing {d.langsmith.enabled ? "on" : "off"}</p>
            <p className="truncate text-xs text-ink-3">{d.langsmith.enabled ? `project “${d.langsmith.project}” · every LLM call, guardrail check, retrieval and Mor turn is a span (PII-redacted)` : "Set LANGSMITH_API_KEY in .env to send traces"}</p>
          </div>
          {d.langsmith.url && <a href={d.langsmith.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 rounded-xl border border-line px-3 py-1.5 text-sm hover:border-sky-300">Open<ExternalLink className="h-3.5 w-3.5" /></a>}
        </Card>
        <Card className="flex items-center gap-4 p-4">
          <span className="grid h-11 w-11 place-items-center rounded-2xl bg-sky-600 text-white"><Database className="h-5 w-5" /></span>
          <div><p className="font-semibold">{d.database.neon ? "Neon Postgres" : d.database.dialect === "postgresql" ? "Postgres" : "SQLite (local)"}</p>
            <p className="text-xs text-ink-3">{d.database.host} / {d.database.database}</p></div>
        </Card>
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-6">
        <Kpi icon={<Cpu />} label="LLM calls" value={n(d.llm.calls)} />
        <Kpi icon={<Timer />} label="LLM latency p50" value={ms(d.llm.p50_ms)} sub={`p95 ${ms(d.llm.p95_ms)}`} />
        <Kpi icon={<AlertTriangle />} label="LLM error rate" value={pct(d.llm.error_rate, 1)} tone={d.llm.error_rate > 0.1 ? "rose" : "sage"} />
        <Kpi icon={<Zap />} label="Tokens in / out" value={`${n(Math.round(d.llm.prompt_tokens / 1000))}k`} sub={`${n(Math.round(d.llm.output_tokens / 1000))}k out`} />
        <Kpi icon={<ShieldCheck />} label="Guardrail checks" value={n(d.guardrails.checks)} sub={`${pct(d.guardrails.stop_rate, 1)} stopped`} tone="sage" />
        <Kpi icon={<MessageCircle />} label="Mor turns" value={n(d.chatbot.turns)} sub={`${n(d.chatbot.conversations)} chats`} />
      </div>
      {dates.length > 0 ? (
        <Card className="p-5">
          <h3 className="font-display text-xl">Traffic over time</h3>
          <div className="mt-2"><Legend items={[{ label: "LLM calls", color: "var(--sky-300)" }, { label: "LLM errors", color: "#e3a39a" }, { label: "guardrail stops", color: "var(--margin)", kind: "line" }, { label: "Mor turns", color: "#7fb08f", kind: "dot" }]} /></div>
          <TimeChart className="mt-3" dates={dates} height={240} series={[
            { key: "llm", label: "LLM calls", color: "var(--sky-300)", kind: "bar", values: d.series.map((s) => s.llm - s.llm_errors) },
            { key: "err", label: "LLM errors", color: "#e3a39a", kind: "bar", values: d.series.map((s) => s.llm_errors) },
            { key: "stop", label: "guardrail stops", color: "var(--margin)", kind: "line", values: d.series.map((s) => s.stopped) },
            { key: "mor", label: "Mor turns", color: "#7fb08f", kind: "dot", values: d.series.map((s) => s.chatbot) },
          ]} />
        </Card>
      ) : <Card className="p-5"><Empty text="No traffic recorded in this window yet." /></Card>}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="p-5"><h3 className="font-display text-xl">Guardrail decisions by layer</h3><Bars data={d.guardrails.by_layer} />
          <p className="mt-4 text-sm font-medium">Stopped by layer</p><Bars data={d.guardrails.stopped_by_layer} color="bg-rose" />
          <p className="mt-3 text-xs text-ink-3">p50 check latency {ms(d.guardrails.p50_ms)} · {n(d.guardrails.pii_redactions)} messages had PII redacted</p></Card>
        <Card className="p-5"><h3 className="font-display text-xl">What was stopped</h3><Bars data={d.guardrails.by_category} color="bg-amber" />
          <p className="mt-4 text-sm font-medium">Actions</p><Bars data={d.guardrails.by_action} /></Card>
        <Card className="p-5"><h3 className="font-display text-xl">Mor</h3><Bars data={d.chatbot.by_mode} />
          <p className="mt-4 text-sm font-medium">Output guard</p><Bars data={d.chatbot.by_output} color="bg-sage" />
          <p className="mt-3 text-xs text-ink-3">{n(d.chatbot.with_memory)} turns used long-term memory · {n(d.chatbot.long_term_memories)} facts stored · p50 {ms(d.chatbot.p50_ms)}</p></Card>
      </div>
      <Card className="p-5">
        <h3 className="flex items-center gap-2 font-display text-xl"><Lock className="h-5 w-5 text-sky-700" />Outbound rate limiters</h3>
        <p className="text-sm text-ink-3">Token buckets in front of every external API (this server process) · {d.rate_limits.waits} calls waited, {d.rate_limits.rejections} deferred to offline in this window</p>
        <Table head={["provider", "limit / min", "burst", "available now", "calls", "waited", "deferred"]}
          rows={Object.values(d.rate_limits.limiters).map((l) => [l.name, l.per_minute, l.burst, l.available, l.acquired, l.waited, l.rejected])} />
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------------------
function Incidents() {
  const [status, setStatus] = useState("open");
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["admin", "ai", "incidents", status], queryFn: () => api.admin.ai.incidents(status), refetchInterval: 15000 });
  const decide = useMutation({
    mutationFn: ({ id, s }: { id: string; s: "resolved" | "dismissed" }) => api.admin.ai.decideIncident(id, s),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["admin", "ai"] }); },
  });
  const act = useMutation({
    mutationFn: ({ id, a, note }: { id: string; a: "warn" | "suspend" | "reactivate"; note?: string }) => api.admin.ai.actOnUser(id, a, note),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["admin"] }); },
    onError: (e: unknown) => alert(e instanceof Error ? e.message : "Action failed"),
  });
  const items: SecurityIncident[] = q.data?.items ?? [];
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">{["open", "resolved", "dismissed", "all"].map((s) => (
        <button key={s} onClick={() => setStatus(s)} className={cn("rounded-full border px-3 py-1 text-sm capitalize", status === s ? "border-ink bg-ink text-white" : "border-line bg-surface text-ink-2")}>
          {s}{q.data?.counts[s] ? ` · ${q.data.counts[s]}` : ""}</button>))}</div>
      <p className="text-xs text-ink-3">Prompt-injection, secret-extraction and data-exfiltration attempts against Mor, and leaks caught by the output guard. Text is PII-redacted; guests are identified only by a hashed address. Every new incident notifies all admins.</p>
      {!q.data ? <Loading /> : items.length === 0 ? <Card className="p-6"><Empty text="Nothing here — no incidents in this view." /></Card> : items.map((it) => (
        <Card key={it.id} className="p-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={it.severity === "critical" ? "rose" : "amber"} dot>{it.severity}</Badge>
            <span className="font-semibold capitalize">{it.kind.replace(/_/g, " ")}</span>
            <Badge>{it.layer} layer</Badge><Badge>{it.source}</Badge>{it.guest && <Badge>guest</Badge>}
            <span className="ml-auto text-xs text-ink-3">{ago(it.created_at)}</span>
          </div>
          <p className="mt-2 rounded-xl bg-paper-2 p-3 font-mono text-xs text-ink-2">{it.text}</p>
          <Offender it={it} busy={act.isPending} onAct={(a) => {
            if (a === "suspend" && !confirm(`Suspend ${it.user?.name ?? "this user"}? They are signed out everywhere immediately.`)) return;
            const note = a === "reactivate" ? "" : (prompt("Optional note (sent with a warning, kept on the incident):") ?? "");
            act.mutate({ id: it.id, a, note });
          }} />
          {it.status === "open" ? (
            <div className="mt-3 flex gap-2">
              <button onClick={() => decide.mutate({ id: it.id, s: "resolved" })} className="rounded-xl bg-ink px-3 py-1.5 text-sm text-white">Confirm attack · resolve</button>
              <button onClick={() => decide.mutate({ id: it.id, s: "dismissed" })} className="rounded-xl border border-line px-3 py-1.5 text-sm">False alarm · dismiss</button>
            </div>
          ) : <p className="mt-2 text-xs text-ink-3">{it.status} {ago(it.reviewed_at)}{it.reviewer_note ? ` · ${it.reviewer_note}` : ""}</p>}
        </Card>
      ))}
    </div>
  );
}

function Offender({ it, onAct, busy }: { it: SecurityIncident; onAct: (a: "warn" | "suspend" | "reactivate") => void; busy: boolean }) {
  const u = it.user;
  if (!u) return null;
  const repeat = u.incident_count > 1;
  if (u.guest) return (
    <div className="mt-2 rounded-xl border border-line p-3 text-xs text-ink-2">
      <span className="font-semibold">Guest (not signed in)</span> · caller <span className="font-mono">{u.caller}…</span> (hashed address)
      · <span className={repeat ? "font-semibold text-rose" : ""}>{u.incident_count} incident{u.incident_count === 1 ? "" : "s"}</span> since {ago(u.first_seen)}
      <p className="mt-1 text-ink-3">No account to act on. Repeats from the same caller escalate to critical and are rate-limited per address.</p>
    </div>
  );
  if (u.deleted) return <p className="mt-2 text-xs text-ink-3">The account behind this has since been deleted.</p>;
  return (
    <div className="mt-2 rounded-xl border border-line p-3 text-xs">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-ink-2">
        <span className="text-sm font-semibold text-ink">{u.name}</span>
        <span className="font-mono">{u.email}</span>
        <Badge>{u.role}</Badge>
        {u.grade && <span>Class {u.grade}{u.board ? ` · ${u.board}` : ""}</span>}
        {u.is_active === false ? <Badge tone="rose" dot>suspended</Badge> : <Badge tone="sage" dot>active</Badge>}
      </div>
      <p className="mt-1 text-ink-3">
        <span className={repeat ? "font-semibold text-rose" : ""}>{u.incident_count} incident{u.incident_count === 1 ? "" : "s"} total</span>
        {" "}· first {ago(u.first_seen)} · joined {ago(u.joined)} · last login {ago(u.last_login)}
      </p>
      <div className="mt-2 flex flex-wrap gap-2">
        <button disabled={busy} onClick={() => onAct("warn")} className="rounded-lg border border-amber-400 px-2.5 py-1 text-amber-700 disabled:opacity-50">Send warning</button>
        {u.is_active === false
          ? <button disabled={busy} onClick={() => onAct("reactivate")} className="rounded-lg border border-line px-2.5 py-1 disabled:opacity-50">Reactivate account</button>
          : u.role !== "admin" && <button disabled={busy} onClick={() => onAct("suspend")} className="rounded-lg bg-rose px-2.5 py-1 text-white disabled:opacity-50">Suspend account</button>}
      </div>
    </div>
  );
}
