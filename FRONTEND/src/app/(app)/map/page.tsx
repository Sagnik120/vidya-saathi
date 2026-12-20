"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { ArrowRight, CalendarDays, Clock, Map as MapIcon, Microscope, RotateCcw, Sparkles, Target, Wrench } from "lucide-react";
import { api } from "@/core/api";
import type { CourseMap, MapNode, MapState, PlanTask, StudyPlan } from "@/core/types";
import { useI18n } from "@/providers/i18n";
import { Badge, Card, Skeleton } from "@/components/ui/primitives";
import { ProofChips } from "@/components/learning/proof";
import { findTopicById, lessonHref } from "@/lib/syllabus";
import { cn, EASE } from "@/lib/utils";

const L = {
  en: {
    title: "Course map & plan", sub: "Your syllabus in learning order. Colour is how well you know each topic today — mastery fades if you don't revisit it.",
    setup: "Set your board and class in your profile to see your map.", plan: "Your next 7 days", method: "How this plan is built",
    today: "Today", day: "Day {n}", min: "{n} min", noTasks: "Nothing planned — you're up to date.", mistakes: "Misconceptions to fix",
    next: "You are here", mastery: "Mastery", reviewIn: "Review in {n} days", reviewNow: "Review now",
    start: "Start lesson", continue: "Open lesson", close: "Close",
    state: { new: "Not started", started: "Started", learning: "Learning", weak: "Weak", fading: "Fading", mastered: "Mastered", doubt: "Open doubt" },
    type: { fix: "Fix", revise: "Revise", review: "Review", learn: "Learn", recheck: "Check" },
  },
  hi: {
    title: "कोर्स मैप और योजना", sub: "सीखने के क्रम में आपका सिलेबस। रंग बताता है कि आज आप हर विषय कितना जानते हैं — दोहराएँ नहीं तो याद कम होती है।",
    setup: "मैप देखने के लिए प्रोफ़ाइल में अपना बोर्ड और कक्षा चुनें।", plan: "आपके अगले 7 दिन", method: "यह योजना कैसे बनी",
    today: "आज", day: "दिन {n}", min: "{n} मिनट", noTasks: "कुछ बाकी नहीं — आप आगे हैं।", mistakes: "ठीक करने वाली गलत धारणाएँ",
    next: "आप यहाँ हैं", mastery: "महारत", reviewIn: "{n} दिन में दोहराएँ", reviewNow: "अभी दोहराएँ",
    start: "पाठ शुरू करें", continue: "पाठ खोलें", close: "बंद करें",
    state: { new: "शुरू नहीं", started: "शुरू किया", learning: "सीख रहे हैं", weak: "कमज़ोर", fading: "भूल रहे हैं", mastered: "पक्का", doubt: "खुला डाउट" },
    type: { fix: "ठीक करें", revise: "दोहराएँ", review: "समीक्षा", learn: "सीखें", recheck: "जाँचें" },
  },
};
type Lx = (typeof L)["en"];

const STATE_STYLE: Record<MapState, string> = {
  new: "border-line bg-surface text-ink-2",
  started: "border-sky-200 bg-sky-50 text-sky-800",
  learning: "border-sky-300 bg-sky-100 text-sky-900",
  weak: "border-rose-200 bg-rose-100 text-rose",
  fading: "border-marigold-100 bg-marigold-50 text-marigold-600",
  mastered: "border-sage-100 bg-sage-100 text-sage",
  doubt: "border-amber-100 bg-amber-100 text-amber",
};
const STATE_DOT: Record<MapState, string> = {
  new: "#cbd5e1", started: "#7dd3fc", learning: "#0ea5e9", weak: "#e11d48", fading: "#f59e0b", mastered: "#16a34a", doubt: "#d97706",
};

const COL_W = 210, ROW_H = 74, NODE_W = 180, NODE_H = 56, PAD = 24, HEAD = 56;

export default function MapPage() {
  const { lang } = useI18n();
  const lx = L[lang === "hi" ? "hi" : "en"];
  const [subject, setSubject] = useState<string | undefined>();
  const map = useQuery({ queryKey: ["course-map", subject ?? ""], queryFn: () => api.courseMap(subject), placeholderData: keepPreviousData });
  const plan = useQuery({ queryKey: ["study-plan"], queryFn: () => api.studyPlan() });
  const m = map.data;
  return (
    <div className="mx-auto max-w-7xl px-5 py-8 lg:px-10 lg:py-10">
      <h1 className="flex items-center gap-3 font-display text-4xl text-ink sm:text-5xl"><MapIcon className="h-8 w-8 text-sky-600" />{lx.title}</h1>
      <p className="mt-2 max-w-3xl text-ink-2">{lx.sub}</p>
      {map.isLoading && <Skeleton className="mt-6 h-96 w-full" />}
      {m && !m.configured && <Card className="mt-6 p-8 text-center text-ink-2">{lx.setup} <Link href="/profile#details" className="font-semibold text-sky-700">→</Link></Card>}
      {m?.configured && (
        <>
          <div className="mt-6 flex flex-wrap gap-2">
            {m.subjects.map((s) => (
              <button key={s} onClick={() => setSubject(s)} className={cn("rounded-full border px-3.5 py-1.5 text-sm font-medium transition-colors",
                m.subject === s ? "border-ink bg-ink text-white" : "border-line bg-surface text-ink-2 hover:border-sky-300")}>{s}</button>
            ))}
          </div>
          <Legend m={m} lx={lx} />
          <Graph m={m} lx={lx} />
        </>
      )}
      <PlanPanel plan={plan.data} loading={plan.isLoading} lx={lx} />
    </div>
  );
}

function Legend({ m, lx }: { m: CourseMap; lx: Lx }) {
  const order: MapState[] = ["mastered", "learning", "fading", "weak", "doubt", "started", "new"];
  return (
    <div className="mt-4 flex flex-wrap gap-3 text-xs text-ink-2">
      {order.map((s) => (
        <span key={s} className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full" style={{ background: STATE_DOT[s] }} />{lx.state[s]}{m.counts?.[s] ? <span className="text-ink-3">· {m.counts[s]}</span> : null}
        </span>
      ))}
    </div>
  );
}

function Graph({ m, lx }: { m: CourseMap; lx: Lx }) {
  const [picked, setPicked] = useState<MapNode | null>(null);
  const syllabus = useQuery({ queryKey: ["syllabus"], queryFn: () => api.syllabus() });
  const pos = useMemo(() => {
    const out: Record<string, { x: number; y: number }> = {};
    m.chapters.forEach((c, ci) => c.topics.forEach((id, ti) => { out[id] = { x: PAD + ci * COL_W, y: HEAD + ti * ROW_H }; }));
    return out;
  }, [m]);
  const byId = useMemo(() => Object.fromEntries(m.nodes.map((n) => [n.id, n])), [m]);
  const rows = Math.max(1, ...m.chapters.map((c) => c.topics.length));
  const width = PAD * 2 + m.chapters.length * COL_W - (COL_W - NODE_W);
  const height = HEAD + rows * ROW_H + PAD;

  const startHref = (n: MapNode) => {
    const p = syllabus.data;
    const f = p ? findTopicById(p, n.id) : null;
    return p && f ? lessonHref(p, f.s, f.c, f.t) : "/path";
  };

  return (
    <div className="relative mt-4">
      <Card className="no-scrollbar overflow-x-auto p-0">
        <div className="relative" style={{ width, height }}>
          <svg width={width} height={height} className="absolute inset-0">
            {m.edges.map((e) => {
              const a = pos[e.from], b = pos[e.to];
              if (!a || !b) return null;
              const done = byId[e.from]?.state === "mastered";
              if (e.kind === "topic") {
                return <line key={e.from + e.to} x1={a.x + NODE_W / 2} y1={a.y + NODE_H} x2={b.x + NODE_W / 2} y2={b.y}
                  stroke={done ? "#16a34a" : "#cbd5e1"} strokeWidth={2} />;
              }
              const x1 = a.x + NODE_W, y1 = a.y + NODE_H / 2, x2 = b.x, y2 = b.y + NODE_H / 2;
              const mid = (x1 + x2) / 2;
              return <path key={e.from + e.to} d={`M${x1},${y1} C${mid},${y1} ${mid},${y2} ${x2},${y2}`} fill="none"
                stroke={done ? "#16a34a" : "#cbd5e1"} strokeWidth={2} strokeDasharray="5 4" />;
            })}
          </svg>
          {m.chapters.map((c, ci) => (
            <div key={c.id} className="absolute truncate text-xs font-semibold text-ink-2" style={{ left: PAD + ci * COL_W, top: 14, width: NODE_W }} title={c.title}>
              <span className="text-ink-3">{c.number}.</span> {c.title}
              {c.mastery != null && <span className="ml-1 text-ink-3">· {Math.round(c.mastery * 100)}%</span>}
            </div>
          ))}
          {m.nodes.map((n, i) => {
            const p = pos[n.id];
            if (!p) return null;
            const here = m.next === n.id;
            return (
              <motion.button key={n.id} initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: Math.min(i * 0.01, 0.4), ease: EASE }}
                onClick={() => setPicked(n)} title={n.title}
                className={cn("absolute flex flex-col justify-center rounded-2xl border px-3 text-left shadow-sm transition-transform hover:-translate-y-0.5",
                  STATE_STYLE[n.state], here && "ring-2 ring-sky-500 ring-offset-2", picked?.id === n.id && "ring-2 ring-ink")}
                style={{ left: p.x, top: p.y, width: NODE_W, height: NODE_H }}>
                <span className="flex items-center gap-1.5 text-[0.65rem] font-semibold uppercase tracking-wider opacity-80">
                  <span className="h-2 w-2 rounded-full" style={{ background: STATE_DOT[n.state] }} />{n.number}
                  {n.mastery != null && <span className="ml-auto">{Math.round(n.mastery * 100)}%</span>}
                </span>
                <span className="line-clamp-2 text-xs font-medium leading-tight">{n.title}</span>
                {here && <span className="absolute -top-2.5 right-2 rounded-full bg-sky-600 px-2 py-0.5 text-[0.6rem] font-bold text-white">{lx.next}</span>}
              </motion.button>
            );
          })}
        </div>
      </Card>
      {picked && (
        <Card className="mt-3 flex flex-wrap items-center gap-4 p-4">
          <div className="min-w-0 flex-1">
            <p className="text-xs text-ink-3">{picked.chapter}</p>
            <p className="font-display text-xl text-ink">{picked.number} · {picked.title}</p>
            <div className="mt-1 flex flex-wrap items-center gap-2 text-xs">
              <Badge tone={picked.state === "mastered" ? "sage" : picked.state === "weak" ? "rose" : picked.state === "fading" ? "marigold" : "sky"}>{lx.state[picked.state]}</Badge>
              {picked.mastery != null && <span className="text-ink-2">{lx.mastery}: {Math.round(picked.mastery * 100)}%</span>}
              {picked.review_in_days != null && <span className="text-ink-3">{picked.review_in_days <= 0 ? lx.reviewNow : lx.reviewIn.replace("{n}", String(Math.ceil(picked.review_in_days)))}</span>}
            </div>
          </div>
          <div className="flex gap-2">
            {picked.lesson_id && <Link href={`/review/${picked.lesson_id}`} className="rounded-xl border border-line px-4 py-2 text-sm font-medium text-ink hover:bg-paper-2">{lx.continue}</Link>}
            <Link href={startHref(picked)} className="inline-flex items-center gap-1.5 rounded-xl bg-ink px-4 py-2 text-sm font-medium text-white hover:bg-ink/90">{lx.start}<ArrowRight className="h-4 w-4" /></Link>
            <button onClick={() => setPicked(null)} className="rounded-xl px-3 py-2 text-sm text-ink-3 hover:bg-paper-2">{lx.close}</button>
          </div>
        </Card>
      )}
    </div>
  );
}

const TASK_ICON = { fix: Wrench, revise: RotateCcw, review: RotateCcw, learn: Sparkles, recheck: Target } as const;
const TASK_TONE = { fix: "bg-rose-100 text-rose", revise: "bg-marigold-50 text-marigold-600", review: "bg-amber-100 text-amber", learn: "bg-sky-50 text-sky-700", recheck: "bg-sage-100 text-sage" } as const;

function PlanPanel({ plan, loading, lx }: { plan?: StudyPlan; loading: boolean; lx: Lx }) {
  const [day, setDay] = useState(0);
  return (
    <section className="mt-10 grid gap-6 lg:grid-cols-[1fr_360px]">
      <div>
        <h2 className="flex items-center gap-2 font-display text-3xl text-ink"><CalendarDays className="h-6 w-6 text-sky-600" />{lx.plan}</h2>
        {loading && <Skeleton className="mt-4 h-64 w-full" />}
        {plan && (
          <>
            <div className="no-scrollbar mt-4 flex gap-2 overflow-x-auto">
              {plan.days.map((d, i) => (
                <button key={d.day} onClick={() => setDay(i)} className={cn("shrink-0 rounded-2xl border px-3 py-2 text-left text-xs transition-colors",
                  day === i ? "border-ink bg-ink text-white" : "border-line bg-surface text-ink-2 hover:border-sky-300")}>
                  <p className="font-semibold">{i === 0 ? lx.today : lx.day.replace("{n}", String(d.day))}</p>
                  <p className="opacity-70">{d.tasks.length} · {lx.min.replace("{n}", String(d.minutes))}</p>
                </button>
              ))}
            </div>
            <div className="mt-3 space-y-2">
              {plan.days[day]?.tasks.length ? plan.days[day].tasks.map((t, i) => <TaskRow key={i} t={t} lx={lx} />)
                : <Card className="p-6 text-center text-sm text-ink-3">{lx.noTasks}</Card>}
            </div>
            <p className="mt-3 text-xs text-ink-3"><span className="font-semibold">{lx.method}:</span> {plan.method}</p>
          </>
        )}
      </div>
      <aside>
        <h3 className="flex items-center gap-2 font-display text-2xl text-ink"><Microscope className="h-5 w-5 text-rose" />{lx.mistakes}</h3>
        <div className="mt-4 space-y-2">
          {plan?.misconceptions.length ? plan.misconceptions.map((m, i) => (
            <Card key={i} className="p-3">
              <p className="text-sm font-semibold text-rose">{m.label}</p>
              {m.description && <p className="mt-0.5 text-xs text-ink-2">{m.description}</p>}
              <p className="mt-1 text-xs text-ink-3">{m.why}</p>
              <ProofChips sources={m.source ? [m.source] : []} />
            </Card>
          )) : plan && <Card className="p-4 text-sm text-ink-3">—</Card>}
        </div>
      </aside>
    </section>
  );
}

function TaskRow({ t, lx }: { t: PlanTask; lx: Lx }) {
  const Icon = TASK_ICON[t.type];
  return (
    <Card className="flex items-start gap-3 p-3">
      <span className={cn("mt-0.5 inline-flex shrink-0 items-center gap-1 rounded-lg px-2 py-1 text-[0.68rem] font-bold uppercase tracking-wider", TASK_TONE[t.type])}>
        <Icon className="h-3 w-3" />{lx.type[t.type]}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium text-ink">{t.title}</p>
        <p className="text-xs text-ink-3">{[t.subject, t.chapter].filter(Boolean).join(" · ")}{t.subject ? " — " : ""}{t.why}</p>
        {t.source && <ProofChips sources={[t.source]} className="mt-1.5" />}
      </div>
      <div className="flex shrink-0 flex-col items-end gap-1.5">
        <span className="inline-flex items-center gap-1 text-xs text-ink-3"><Clock className="h-3 w-3" />{lx.min.replace("{n}", String(t.minutes))}</span>
        <Link href={t.link} className="text-xs font-semibold text-sky-700 hover:underline">→</Link>
      </div>
    </Card>
  );
}
