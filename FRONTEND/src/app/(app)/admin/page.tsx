"use client";

import { useDeferredValue, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { Activity, AlertTriangle, BookOpen, Clock, Cpu, Gauge, Hand, Radio, Server, ShieldAlert, Users, Video, X } from "lucide-react";
import { api, ApiError } from "@/core/api";
import type { AdminLearners, SafetyItem } from "@/core/types";
import { useAuth } from "@/providers/auth";
import { useI18n } from "@/providers/i18n";
import type { MessageKey } from "@/core/i18n";
import { Avatar } from "@/components/brand/avatar";
import { Badge, Card, Skeleton } from "@/components/ui/primitives";
import { GlassSearch } from "@/components/ui/glass-search";
import { LoadError } from "@/components/ui/load-error";
import { CountUp } from "@/components/motion/reveal";
import { LessonRow } from "@/components/lesson/lesson-row";
import { Legend, TimeChart } from "@/components/charts/charts";
import { relativeDays } from "@/lib/lesson";
import { cn, EASE } from "@/lib/utils";
import { ADMIN_HIDDEN_TABS, tabsFor, type StaffTab } from "@/lib/staff";
import { useRouter, useSearchParams } from "next/navigation";
import dynamic from "next/dynamic";

const AiMetrics = dynamic(() => import("@/components/admin/ai-metrics").then((m) => m.AiMetrics), { loading: () => <Skeleton className="h-96 w-full" /> });
const DoubtManager = dynamic(() => import("@/components/school/doubt-manager").then((m) => m.DoubtManager), { loading: () => <Skeleton className="h-96 w-full" /> });

type Tab = StaffTab;

export default function AdminPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const tabs = tabsFor(user);
  const asked = params.get("tab") as Tab | null;
  const all = [...tabs, ...ADMIN_HIDDEN_TABS];
  const tab: Tab = all.some((x) => x.v === asked) ? asked! : "overview";
  const setTab = (v: Tab) => router.replace(`/admin?tab=${v}`, { scroll: false });
  const overview = useQuery({ queryKey: ["admin", "overview", 14], queryFn: () => api.admin.overview(14), refetchInterval: 15000, retry: false });
  const forbidden = overview.error instanceof ApiError && overview.error.status === 403;
  if (forbidden || (user && user.role !== "admin" && user.role !== "teacher" && overview.isError)) {
    return <div className="grid min-h-[60vh] place-items-center text-center"><div><ShieldAlert className="mx-auto h-10 w-10 text-rose" /><p className="mt-3 text-ink-2">{t("admin.forbidden")}</p></div></div>;
  }
  return (
    <div className="mx-auto max-w-7xl px-5 py-8 lg:px-10 lg:py-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="flex items-center gap-2 font-hand text-xl text-sky-700"><span className="relative flex h-2.5 w-2.5"><span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-sage opacity-60" /><span className="relative h-2.5 w-2.5 rounded-full bg-sage" /></span>{t("admin.refresh", { n: 15 })}</p>
          <h1 className="font-display text-5xl text-ink sm:text-6xl">{t("admin.title")}</h1>
          <p className="mt-2 text-ink-2">{t("admin.sub")}</p>
        </div>
      </header>

      <div className="no-scrollbar sticky top-0 z-30 -mx-5 mt-8 overflow-x-auto bg-paper/90 px-5 py-2 backdrop-blur lg:hidden">
        <div className="flex w-max gap-1 rounded-2xl border border-line bg-surface p-1">
          {tabs.map((x) => (
            <button key={x.v} onClick={() => setTab(x.v)} className={cn("relative flex items-center gap-2 rounded-xl px-3.5 py-2 text-sm font-medium transition-colors", tab === x.v ? "text-white" : "text-ink-2 hover:text-ink")}>
              {tab === x.v && <motion.span layoutId="admin-tab" className="absolute inset-0 rounded-xl bg-ink" transition={{ type: "spring", stiffness: 450, damping: 34 }} />}
              <span className="relative">{x.icon}</span><span className="relative">{t(x.k)}</span>
            </button>
          ))}
        </div>
      </div>

      <AnimatePresence mode="wait">
        <motion.div key={tab} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.3, ease: EASE }} className="mt-6 lg:mt-10">
          <h2 className="hidden items-center gap-2 font-display text-3xl text-ink lg:flex">{all.find((x) => x.v === tab)?.icon}{t(all.find((x) => x.v === tab)!.k)}</h2>
          <p className="mb-6 mt-1 max-w-3xl text-sm text-ink-3">{t(`admin.desc.${tab}` as MessageKey)}</p>
          {tab === "doubts" && <DoubtManager />}
          {tab === "overview" && <Overview />}
          {tab === "safety" && <Safety />}
          {tab === "insights" && <Insights />}
          {tab === "quality" && <Quality />}
          {tab === "ai" && <AiMetrics />}
          {tab === "pipeline" && <Pipeline />}
          {tab === "learners" && <Learners />}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}

function Stat({ icon, label, value, suffix, tone = "sky" }: { icon: React.ReactNode; label: string; value: number; suffix?: string; tone?: "sky" | "sage" | "marigold" | "rose" }) {
  const { n } = useI18n();
  const tones = { sky: "bg-sky-50 text-sky-700", sage: "bg-sage-100 text-sage", marigold: "bg-marigold-50 text-marigold-600", rose: "bg-rose-100 text-rose" };
  return (
    <Card lift className="p-5">
      <span className={cn("grid h-9 w-9 place-items-center rounded-xl [&>svg]:h-[18px] [&>svg]:w-[18px]", tones[tone])}>{icon}</span>
      <p className="mt-4 font-display text-4xl"><CountUp to={value} suffix={suffix} format={(v) => n(v)} /></p>
      <p className="text-xs text-ink-3">{label}</p>
    </Card>
  );
}

function Loading() { return <div className="grid gap-4 md:grid-cols-3">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-32 rounded-[var(--radius)]" />)}</div>; }
function NoData() { const { t } = useI18n(); return <p className="py-6 text-sm text-ink-3">{t("admin.noData")}</p>; }

function Kpi({ icon, label, value, sub, tone = "sky" }: { icon: React.ReactNode; label: string; value: React.ReactNode; sub: string; tone?: "sky" | "sage" | "marigold" | "rose" }) {
  const tones = { sky: "bg-sky-50 text-sky-700", sage: "bg-sage-100 text-sage", marigold: "bg-marigold-50 text-marigold-600", rose: "bg-rose-100 text-rose" };
  return (
    <Card lift className="p-5">
      <div className="flex items-center gap-2">
        <span className={cn("grid h-8 w-8 place-items-center rounded-xl [&>svg]:h-4 [&>svg]:w-4", tones[tone])}>{icon}</span>
        <p className="text-sm font-medium text-ink">{label}</p>
      </div>
      <p className="mt-3 font-display text-4xl text-ink">{value}</p>
      <p className="mt-0.5 text-xs text-ink-3">{sub}</p>
    </Card>
  );
}

const C = { right: "#7fb08f", wrong: "#e3a39a", rescued: "var(--sky-600)", human: "var(--margin)", started: "var(--sky-200)", completed: "var(--sky-600)" };

function Overview() {
  const { t, n } = useI18n();
  const [days, setDays] = useState(14);
  const q = useQuery({ queryKey: ["admin", "overview", days], queryFn: () => api.admin.overview(days), refetchInterval: 15000, placeholderData: (p) => p });
  const o = q.data;
  if (!o) return <Loading />;
  // Tolerate an older backend that predates the funnel / richer daily series.
  const daily = (o.daily ?? []).map((d) => ({
    ...d, right: d.right ?? 0, wrong: d.wrong ?? 0, rescued: d.rescued ?? 0,
    escalations: d.escalations ?? 0, completed: d.completed ?? 0, started: d.started ?? d.lessons ?? 0,
  }));
  const dates = daily.map((d) => d.date);
  const f = o.funnel ?? { concepts_checked: 0, first_time: 0, rescued: 0, still_stuck: 0, needed_human: 0 };
  const struggled = f.rescued + f.still_stuck;
  const saved = struggled ? Math.round((f.rescued / struggled) * 100) : 0;
  const rows = [
    { label: t("admin.f.checked"), v: f.concepts_checked, color: "var(--ink-3)" },
    { label: t("admin.f.first"), v: f.first_time, color: C.right },
    { label: t("admin.f.rescued"), v: f.rescued, color: C.rescued },
    { label: t("admin.f.stuck"), v: f.still_stuck, color: C.wrong },
    { label: t("admin.f.human"), v: f.needed_human, color: C.human },
  ];
  const max = Math.max(1, f.concepts_checked);
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <Kpi icon={<Users />} label={t("admin.kpi.students")} value={<CountUp to={o.learners} format={(v) => n(v)} />} sub={t("admin.kpi.studentsSub")} />
        <Kpi icon={<Activity />} label={t("admin.activeToday")} value={<CountUp to={o.active_today} format={(v) => n(v)} />} sub={t("admin.kpi.activeSub")} tone="sage" />
        <Kpi icon={<Radio />} label={t("admin.liveNow")} value={<CountUp to={o.live_now} format={(v) => n(v)} />} sub={t("admin.kpi.liveSub")} tone="sage" />
        <Kpi icon={<Hand />} label={t("admin.openEsc")} value={<CountUp to={o.open_escalations} format={(v) => n(v)} />} sub={t("admin.kpi.waitingSub")} tone={o.open_escalations ? "marigold" : "sky"} />
        <Kpi icon={<BookOpen />} label={t("admin.kpi.finished")} value={<CountUp to={o.completed} format={(v) => n(v)} />} sub={t("admin.kpi.finishedSub", { n: n(o.lessons) })} />
        <Kpi icon={<Gauge />} label={t("admin.avgScore")} value={<CountUp to={Math.round(o.avg_score_pct)} suffix="%" format={(v) => n(v)} />} sub={t("admin.kpi.scoreSub")} tone="marigold" />
      </div>

      <Card className="p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="max-w-2xl">
            <h2 className="font-display text-2xl">{t("admin.pulse")}</h2>
            <p className="mt-1 text-sm text-ink-3">{t("admin.pulseSub")}</p>
          </div>
          <div className="flex rounded-xl border border-line bg-paper-2 p-0.5 text-xs">
            {[7, 14, 30].map((d) => (
              <button key={d} onClick={() => setDays(d)} className={cn("relative rounded-lg px-3 py-1.5 font-medium", days === d ? "text-ink" : "text-ink-3")}>
                {days === d && <motion.span layoutId="pulse-range" className="absolute inset-0 rounded-lg bg-surface shadow-[var(--shadow-soft)]" />}
                <span className="relative">{t("admin.days", { n: n(d) })}</span>
              </button>
            ))}
          </div>
        </div>
        <div className="mt-4"><Legend items={[
          { label: t("admin.s.right"), color: C.right }, { label: t("admin.s.wrong"), color: C.wrong },
          { label: t("admin.s.rescued"), color: C.rescued, kind: "line" }, { label: t("admin.s.human"), color: C.human, kind: "dot" },
        ]} /></div>
        <TimeChart className="mt-3" dates={dates} height={280} yLabel={t("admin.questions")} series={[
          { key: "right", label: t("admin.s.right"), color: C.right, kind: "bar", values: daily.map((d) => d.right) },
          { key: "wrong", label: t("admin.s.wrong"), color: C.wrong, kind: "bar", values: daily.map((d) => d.wrong) },
          { key: "rescued", label: t("admin.s.rescued"), color: C.rescued, kind: "line", values: daily.map((d) => d.rescued) },
          { key: "human", label: t("admin.s.human"), color: C.human, kind: "dot", values: daily.map((d) => d.escalations) },
        ]} />
      </Card>

      <div className="grid gap-6 lg:grid-cols-[1.2fr_1fr]">
        <Card className="p-6">
          <h2 className="font-display text-2xl">{t("admin.funnel")}</h2>
          <p className="mt-1 text-sm text-ink-3">{t("admin.funnelSub")}</p>
          <div className="mt-5 space-y-3">
            {rows.map((r, i) => (
              <div key={r.label}>
                <div className="flex items-baseline justify-between text-sm">
                  <span className={cn("text-ink-2", i === 0 && "font-semibold text-ink")}>{r.label}</span>
                  <span className="tabular-nums text-ink">{n(r.v)}{i > 0 && f.concepts_checked > 0 && <span className="ml-1.5 text-xs text-ink-3">{n(Math.round((r.v / max) * 100))}%</span>}</span>
                </div>
                <div className="mt-1 h-2.5 overflow-hidden rounded-full bg-paper-3">
                  <motion.div className="h-full rounded-full" style={{ background: r.color }} initial={{ width: 0 }} animate={{ width: `${(r.v / max) * 100}%` }} transition={{ duration: 0.8, ease: EASE, delay: i * 0.08 }} />
                </div>
              </div>
            ))}
          </div>
          {struggled > 0 && <p className="mt-5 rounded-2xl bg-sky-50 px-4 py-3 text-sm text-sky-700">{t("admin.f.story", { p: n(saved) })}</p>}
        </Card>
        <Card className="p-6">
          <h2 className="font-display text-2xl">{t("admin.lessonFlow")}</h2>
          <div className="mt-3"><Legend items={[{ label: t("admin.s.started"), color: C.started }, { label: t("admin.s.completed"), color: C.completed, kind: "line" }]} /></div>
          <TimeChart className="mt-3" dates={dates} height={220} series={[
            { key: "started", label: t("admin.s.started"), color: C.started, kind: "bar", values: daily.map((d) => d.started) },
            { key: "completed", label: t("admin.s.completed"), color: C.completed, kind: "line", values: daily.map((d) => d.completed) },
          ]} />
        </Card>
      </div>
    </div>
  );
}

function Insights() {
  const { t, n } = useI18n();
  const q = useQuery({ queryKey: ["admin", "insights"], queryFn: api.admin.insights });
  const d = q.data;
  if (!d) return <Loading />;
  const mix = Object.entries(d.adaptation_mix);
  const total = mix.reduce((s, [, v]) => s + v, 0) || 1;
  const colors: Record<string, string> = { ALLOW: "var(--sage)", MODIFY: "var(--sky-500)", REGENERATE: "var(--marigold-400)", HUMAN: "var(--margin)" };
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card className="p-6">
        <h2 className="font-display text-2xl">{t("admin.hardest")}</h2>
        {d.hardest_concepts.length ? <div className="mt-4 space-y-3">{d.hardest_concepts.map((c) => (
          <div key={c.concept} className="grid grid-cols-[minmax(0,1fr)_2fr_3rem] items-center gap-3 text-sm">
            <span className="truncate">{c.concept}</span>
            <div className="h-2.5 overflow-hidden rounded-full bg-paper-3"><motion.div className={cn("h-full rounded-full", c.accuracy_pct < 50 ? "bg-rose" : "bg-marigold-400")} initial={{ width: 0 }} animate={{ width: `${c.accuracy_pct}%` }} transition={{ duration: 0.8, ease: EASE }} /></div>
            <span className="text-right tabular-nums text-ink-3">{n(Math.round(c.accuracy_pct))}%</span>
          </div>
        ))}</div> : <NoData />}
      </Card>
      <Card className="p-6">
        <h2 className="font-display text-2xl">{t("admin.adaptMix")}</h2>
        {mix.length ? (
          <>
            <div className="mt-5 flex h-4 overflow-hidden rounded-full">
              {mix.map(([k, v], i) => <motion.div key={k} title={k} style={{ background: colors[k] ?? "var(--ink-3)" }} initial={{ width: 0 }} animate={{ width: `${(v / total) * 100}%` }} transition={{ delay: i * 0.1, duration: 0.7, ease: EASE }} />)}
            </div>
            <div className="mt-4 grid grid-cols-2 gap-2 text-sm">{mix.map(([k, v]) => <span key={k} className="flex items-center gap-2"><i className="h-2.5 w-2.5 rounded-full" style={{ background: colors[k] ?? "var(--ink-3)" }} />{k} <span className="text-ink-3">{n(v)}</span></span>)}</div>
          </>
        ) : <NoData />}
        <p className="mt-6 text-sm text-ink-3">{t("admin.attemptsToMastery")}</p>
        <p className="font-display text-4xl">{n(d.attempts_to_mastery.toFixed(1))}</p>
      </Card>
      <Card className="p-6 lg:col-span-2">
        <h2 className="font-display text-2xl">{t("admin.missed")}</h2>
        {d.missed_questions.length ? <ul className="mt-4 divide-y divide-line">{d.missed_questions.map((m, i) => (
          <li key={i} className="flex flex-wrap items-center justify-between gap-2 py-3">
            <div className="min-w-0"><p className="text-ink">{m.question}</p><p className="text-xs text-ink-3">{m.concept} · {t("admin.asked", { n: n(m.asked) })}</p></div>
            <Badge tone="rose">{t("admin.wrongPct", { n: n(Math.round(m.wrong_pct)) })}</Badge>
          </li>
        ))}</ul> : <NoData />}
      </Card>
      {d.misconceptions.length > 0 && (
        <Card className="p-6 lg:col-span-2">
          <h2 className="font-display text-2xl">{t("progress.misconceptions")}</h2>
          <div className="mt-4 flex flex-wrap gap-2">{d.misconceptions.map((m) => <Badge key={m.tag} tone="rose">{m.tag} ×{n(m.count)}</Badge>)}</div>
        </Card>
      )}
    </div>
  );
}

function KV({ data }: { data: Record<string, number> }) {
  const { n } = useI18n();
  const entries = Object.entries(data);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  if (!entries.length) return <NoData />;
  return <div className="mt-4 space-y-2.5">{entries.map(([k, v]) => (
    <div key={k} className="grid grid-cols-[8rem_1fr_3rem] items-center gap-3 text-sm">
      <span className="truncate text-ink-2">{k}</span>
      <div className="h-2 overflow-hidden rounded-full bg-paper-3"><motion.div className="h-full rounded-full bg-sky-500" initial={{ width: 0 }} animate={{ width: `${(v / max) * 100}%` }} transition={{ duration: 0.7, ease: EASE }} /></div>
      <span className="text-right tabular-nums text-ink-3">{n(v)}</span>
    </div>
  ))}</div>;
}

function Quality() {
  const { t, n } = useI18n();
  const q = useQuery({ queryKey: ["admin", "quality"], queryFn: api.admin.quality, refetchInterval: 15000 });
  const d = q.data;
  if (!d) return <Loading />;
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <Card className="p-6">
        <h2 className="font-display text-2xl">{t("admin.llm")}</h2>
        <div className="mt-4 flex items-center gap-3">
          <span className={cn("grid h-12 w-12 place-items-center rounded-2xl text-white", d.llm.live && (!d.llm.cooldown_active || d.llm.fallback) ? "bg-sage" : "bg-amber")}><Cpu className="h-6 w-6" /></span>
          <div><p className="font-semibold">{d.llm.live && (!d.llm.cooldown_active || d.llm.fallback) ? t("admin.liveModel") : t("admin.offlineModel")}</p><p className="text-sm text-ink-3">{d.llm.model}</p></div>
        </div>
        {d.llm.cooldown_active && <p className="mt-3 text-sm text-amber">{d.llm.fallback ? `Gemini paused ${n(Math.round(d.llm.cooldown_remaining_sec))}s — Groq is answering` : t("admin.cooldown", { n: n(Math.round(d.llm.cooldown_remaining_sec)) })}</p>}
        <p className="mt-6 text-sm text-ink-3">{t("admin.explanations")}</p><p className="font-display text-4xl">{n(d.explanations)}</p>
        {d.script_words_vs_target != null && <><p className="mt-3 text-sm text-ink-3">{t("admin.scriptLen")}</p><p className="font-display text-4xl">{n(Math.round(d.script_words_vs_target * 100))}%</p></>}
      </Card>
      <Card className="p-6"><h2 className="font-display text-2xl">{t("admin.grounding")}</h2><KV data={d.grounding} /></Card>
      <Card className="p-6"><h2 className="font-display text-2xl">{t("admin.questionsByType")}</h2><KV data={d.questions_by_type} /></Card>
    </div>
  );
}

function Pipeline() {
  const { t, n } = useI18n();
  const q = useQuery({ queryKey: ["admin", "pipeline"], queryFn: api.admin.pipeline, refetchInterval: 10000 });
  const d = q.data;
  if (!d) return <Loading />;
  const up = d.uptime_sec;
  const upText = up >= 3600 ? `${n(Math.floor(up / 3600))}h ${n(Math.floor((up % 3600) / 60))}m` : `${n(Math.floor(up / 60))}m`;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <Stat icon={<Video />} label={t("admin.renders")} value={d.renders.total} />
        <Stat icon={<AlertTriangle />} label={t("admin.failed")} value={d.renders.failed} tone={d.renders.failed ? "rose" : "sage"} />
        <Stat icon={<Clock />} label={t("admin.avgVideo")} value={Math.round(d.renders.avg_video_sec)} suffix="s" />
        <Stat icon={<Radio />} label={t("admin.reconnects")} value={d.reconnects_today} tone="marigold" />
        <Card className="p-5"><span className="grid h-9 w-9 place-items-center rounded-xl bg-sage-100 text-sage"><Server className="h-[18px] w-[18px]" /></span><p className="mt-4 font-display text-4xl">{upText}</p><p className="text-xs text-ink-3">{t("admin.uptime")}{d.memory_mb != null ? ` · ${t("admin.memory")} ${n(Math.round(d.memory_mb))} MB` : ""}</p></Card>
      </div>
      <Card className="p-6"><h2 className="font-display text-2xl">{t("admin.events")}</h2><KV data={d.events_last_hour} /></Card>
    </div>
  );
}

function Learners() {
  const { lang } = useI18n();
  const hi = lang === "hi";
  const params = useSearchParams();
  const first = params.get("view");
  const [view, setView] = useState<"students" | "teachers" | "admins">(first === "teachers" || first === "admins" ? first : "students");
  const labels = { students: hi ? "छात्र" : "Students", teachers: hi ? "शिक्षक" : "Teachers", admins: hi ? "एडमिन" : "Admins" };
  return (
    <div>
      <div className="mb-4 flex gap-2">
        {(["students", "teachers", "admins"] as const).map((v) => (
          <button key={v} onClick={() => setView(v)} className={cn("rounded-full border px-3 py-1 text-sm", view === v ? "border-ink bg-ink text-white" : "border-line bg-surface text-ink-2")}>
            {labels[v]}
          </button>
        ))}
      </div>
      {view === "students" ? <LearnerList /> : view === "teachers" ? <TeacherList /> : <StaffList role="admin" />}
    </div>
  );
}

function TeacherList() {
  const { lang, n } = useI18n();
  const hi = lang === "hi";
  const [search, setSearch] = useState("");
  const term = useDeferredValue(search.trim().toLowerCase());
  const [open, setOpen] = useState<string | null>(null);
  const q = useQuery({ queryKey: ["teacher-dir"], queryFn: api.teacher.directory });
  const rows = (q.data?.teachers ?? []).filter((x) => !term || x.full_name.toLowerCase().includes(term) || (x.email ?? "").toLowerCase().includes(term));
  return (
    <div>
      <GlassSearch value={search} onChange={setSearch} placeholder={hi ? "शिक्षक खोजें" : "Search teachers"} />
      {!q.data ? <Skeleton className="mt-4 h-48 w-full" /> : rows.length === 0 ? (
        <Card className="mt-4 p-8 text-center text-sm text-ink-3">{hi ? "कोई शिक्षक नहीं मिला।" : "No teachers found. They sign up from the staff page with the access code."}</Card>
      ) : (
        <Card className="mt-4 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-sm">
              <thead className="bg-paper-2 text-left text-xs uppercase tracking-wider text-ink-3">
                <tr><th className="px-4 py-3">{hi ? "शिक्षक" : "Teacher"}</th><th className="px-4 py-3">{hi ? "पढ़ाते हैं" : "Teaches"}</th><th className="px-4 py-3">{hi ? "छात्र" : "Students"}</th><th className="px-4 py-3">{hi ? "मेंटी" : "Mentees"}</th></tr>
              </thead>
              <tbody className="divide-y divide-line">
                {rows.map((x) => (
                  <tr key={x.id} onClick={() => setOpen(x.id)} className="cursor-pointer transition-colors hover:bg-sky-50/50">
                    <td className="px-4 py-3"><div className="flex items-center gap-3"><Avatar user={x} size={34} /><div><p className="font-medium">{x.full_name}</p><p className="text-xs text-ink-3">{x.email}</p></div></div></td>
                    <td className="px-4 py-3"><div className="flex flex-wrap gap-1">
                      {x.teaching.slice(0, 3).map((c) => <Badge key={`${c.board}${c.grade}${c.subject}`} tone="sky">{c.subject} · {c.board} {c.grade}</Badge>)}
                      {x.teaching.length > 3 && <Badge tone="neutral">+{n(x.teaching.length - 3)}</Badge>}
                      {!x.teaching.length && <span className="text-xs text-ink-3">{hi ? "प्रोफ़ाइल अधूरी" : "Profile not set"}</span>}
                    </div></td>
                    <td className="px-4 py-3 tabular-nums">{n(x.students)}</td>
                    <td className="px-4 py-3 tabular-nums">{n(x.mentees)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
      <StaffDrawer id={open} onClose={() => setOpen(null)} />
    </div>
  );
}

function StaffList({ role }: { role: "admin" | "teacher" }) {
  const { t, lang } = useI18n();
  const [search, setSearch] = useState("");
  const term = useDeferredValue(search.trim());
  const [open, setOpen] = useState<string | null>(null);
  const q = useQuery({ queryKey: ["admin", "staff", term], queryFn: () => api.admin.staff(term || undefined) });
  const fmt = new Intl.DateTimeFormat(lang === "hi" ? "hi-IN" : "en-IN", { day: "numeric", month: "short", year: "numeric" });
  const rows = (q.data?.staff ?? []).filter((s) => s.role === role);
  return (
    <div>
      <GlassSearch value={search} onChange={setSearch} placeholder={t("admin.searchStaff")} />
      <Card className="mt-4 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[520px] text-sm">
            <thead className="bg-paper-2 text-left text-xs uppercase tracking-wider text-ink-3">
              <tr><th className="px-4 py-3">{t("admin.staffList")}</th><th className="px-4 py-3">{t("staff.role")}</th><th className="px-4 py-3">{t("admin.joined")}</th></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {rows.map((s) => (
                <tr key={s.id} onClick={() => setOpen(s.id)} className="cursor-pointer transition-colors hover:bg-sky-50/50">
                  <td className="px-4 py-3"><div className="flex items-center gap-3"><Avatar user={s} size={34} /><div><p className="font-medium">{s.full_name}</p><p className="text-xs text-ink-3">{s.email}</p></div></div></td>
                  <td className="px-4 py-3"><Badge tone={s.role === "admin" ? "sky" : "sage"}>{t(s.role === "admin" ? "staff.admin" : "staff.teacher")}</Badge></td>
                  <td className="px-4 py-3 text-ink-3">{fmt.format(new Date(s.created_at))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      <StaffDrawer id={open} onClose={() => setOpen(null)} />
    </div>
  );
}

/* -- profile side panel, shared by students and staff ------------------ */

function Drawer({ open, onClose, children }: { open: boolean; onClose: () => void; children: React.ReactNode }) {
  const { t } = useI18n();
  return (
    <AnimatePresence>
      {open && (
        <motion.div className="fixed inset-0 z-[70]" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          <div className="absolute inset-0 bg-ink/30 backdrop-blur-[2px]" onClick={onClose} />
          <motion.aside initial={{ x: "100%" }} animate={{ x: 0 }} exit={{ x: "100%" }} transition={{ type: "spring", stiffness: 300, damping: 34 }}
            className="absolute inset-y-0 right-0 w-full max-w-lg overflow-y-auto bg-paper p-6 shadow-[var(--shadow-lift)]" role="dialog" aria-modal="true">
            <button onClick={onClose} className="absolute right-4 top-4 grid h-9 w-9 place-items-center rounded-xl hover:bg-paper-2" aria-label={t("common.close")}><X className="h-5 w-5" /></button>
            {children}
          </motion.aside>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

function Facts({ rows }: { rows: Array<[string, React.ReactNode]> }) {
  return (
    <dl className="mt-5 grid grid-cols-2 gap-x-4 gap-y-3 rounded-2xl border border-line bg-surface p-4 text-sm">
      {rows.map(([k, v]) => (
        <div key={k} className="min-w-0"><dt className="text-[0.7rem] uppercase tracking-wider text-ink-3">{k}</dt><dd className="mt-0.5 truncate text-ink">{v || "—"}</dd></div>
      ))}
    </dl>
  );
}

function MiniStat({ value, label }: { value: React.ReactNode; label: string }) {
  return <Card className="p-3 text-center"><p className="font-display text-3xl">{value}</p><p className="text-[0.7rem] text-ink-3">{label}</p></Card>;
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return <><p className="mt-6 text-sm font-semibold text-ink">{title}</p><div className="mt-2">{children}</div></>;
}

function useDates() {
  const { lang } = useI18n();
  const fmt = new Intl.DateTimeFormat(lang === "hi" ? "hi-IN" : "en-IN", { day: "numeric", month: "short", year: "numeric" });
  return (iso?: string | null) => (iso ? fmt.format(new Date(iso)) : "");
}

const LANG_NAME: Record<string, string> = { en: "English", hi: "हिन्दी" };

function StaffDrawer({ id, onClose }: { id: string | null; onClose: () => void }) {
  const { n, lang } = useI18n();
  const hi = lang === "hi";
  const date = useDates();
  const q = useQuery({ queryKey: ["admin", "staff-member", id], queryFn: () => api.admin.staffMember(id!), enabled: !!id });
  const d = q.data;
  return (
    <Drawer open={!!id} onClose={onClose}>
      {q.isError ? <LoadError className="mt-10" error={q.error} onRetry={() => void q.refetch()} /> : !d ? <Skeleton className="mt-10 h-60 rounded-2xl" /> : (
        <>
          <div className="flex items-center gap-4 pr-10">
            <Avatar user={d} size={64} />
            <div className="min-w-0">
              <p className="truncate font-display text-3xl">{d.full_name}</p>
              <p className="truncate text-sm text-ink-3">{d.email}</p>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                <Badge tone={d.role === "admin" ? "sky" : "sage"}>{d.role === "admin" ? (hi ? "एडमिन" : "Admin") : (hi ? "शिक्षक" : "Teacher")}</Badge>
                {!d.verified && <Badge tone="marigold">{hi ? "ईमेल सत्यापित नहीं" : "Email not verified"}</Badge>}
                {!d.active && <Badge tone="rose">{hi ? "निष्क्रिय" : "Deactivated"}</Badge>}
              </div>
            </div>
          </div>
          <Facts rows={[
            [hi ? "जुड़े" : "Joined", date(d.joined)],
            [hi ? "आख़िरी लॉगिन" : "Last sign-in", d.last_login ? relativeDays(d.last_login, lang) : (hi ? "कभी नहीं" : "Never")],
            [hi ? "भाषा" : "Language", LANG_NAME[d.language] ?? d.language],
            ...(d.role === "teacher" ? [[hi ? "कक्षा शिक्षक" : "Class teacher of", d.class_teacher_of?.join(", ")] as [string, React.ReactNode]] : []),
          ]} />
          {d.role === "teacher" ? (
            <>
              <div className="mt-5 grid grid-cols-3 gap-3">
                <MiniStat value={n(d.students ?? 0)} label={hi ? "छात्र" : "Students"} />
                <MiniStat value={n(d.doubts?.answered ?? 0)} label={hi ? "डाउट हल किए" : "Doubts answered"} />
                <MiniStat value={n(d.tests?.count ?? 0)} label={hi ? "टेस्ट बनाए" : "Tests created"} />
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5 text-xs">
                {(d.doubts?.waiting ?? 0) > 0 && <Badge tone="marigold">{n(d.doubts!.waiting)} {hi ? "डाउट इंतज़ार में" : "doubts waiting"}</Badge>}
                {(d.open_escalations ?? 0) > 0 && <Badge tone="marigold"><Hand className="h-3 w-3" />{n(d.open_escalations!)} {hi ? "रुके पाठ" : "paused lessons"}</Badge>}
                {d.tests?.avg_pct != null && <Badge tone="sky">{hi ? "टेस्ट औसत" : "Test average"} {n(d.tests.avg_pct)}% · {n(d.tests.attempts)} {hi ? "प्रयास" : "attempts"}</Badge>}
                <Badge tone="neutral">{n(d.mentees ?? 0)} {hi ? "मेंटी" : "mentees"}</Badge>
              </div>
              <Section title={hi ? "पढ़ाते हैं" : "Teaches"}>
                {d.teaching?.length ? <div className="flex flex-wrap gap-1.5">{d.teaching.map((c) => <Badge key={`${c.board}${c.grade}${c.subject}`} tone="sky">{c.subject} · {c.board} {c.grade}</Badge>)}</div>
                  : <p className="text-sm text-ink-3">{hi ? "अभी टीचिंग प्रोफ़ाइल नहीं भरी।" : "Hasn't set a teaching profile yet."}</p>}
              </Section>
              {!!d.recent_doubts?.length && (
                <Section title={hi ? "हाल के डाउट" : "Recent doubts"}>
                  <div className="divide-y divide-line rounded-2xl border border-line bg-surface">
                    {d.recent_doubts.map((x) => (
                      <div key={x.id} className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm">
                        <div className="min-w-0"><p className="truncate text-ink">{x.topic || x.subject || "—"}</p><p className="truncate text-xs text-ink-3">{x.student}{x.subject ? ` · ${x.subject}` : ""}</p></div>
                        <Badge tone={x.status === "resolved" ? "sage" : x.status === "escalated" ? "marigold" : "neutral"}>{x.status}</Badge>
                      </div>
                    ))}
                  </div>
                </Section>
              )}
              {!!d.student_list?.length && (
                <Section title={`${hi ? "छात्र" : "Students"} (${n(d.students ?? 0)})`}>
                  <div className="flex flex-wrap gap-1.5">
                    {d.student_list.map((s) => <Badge key={s.id} tone={s.is_mentor ? "marigold" : "neutral"}>{s.full_name}{s.grade ? ` · ${s.grade}` : ""}</Badge>)}
                  </div>
                </Section>
              )}
            </>
          ) : (
            <div className="mt-5 grid grid-cols-2 gap-3">
              <MiniStat value={n(d.safety_decisions ?? 0)} label={hi ? "सुरक्षा निर्णय" : "Safety reviews decided"} />
              <MiniStat value={d.verified ? "✓" : "—"} label={hi ? "सत्यापित" : "Verified"} />
            </div>
          )}
        </>
      )}
    </Drawer>
  );
}

function LearnerList() {
  const { t, n, lang } = useI18n();
  const [search, setSearch] = useState("");
  const term = useDeferredValue(search.trim());
  const [open, setOpen] = useState<string | null>(null);
  const q = useQuery({ queryKey: ["admin", "learners", term], queryFn: () => api.admin.learners(term || undefined) });
  return (
    <div>
      <GlassSearch value={search} onChange={setSearch} placeholder={t("admin.searchLearners")} />
      <Card className="mt-4 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-sm">
            <thead className="bg-paper-2 text-left text-xs uppercase tracking-wider text-ink-3">
              <tr><th className="px-4 py-3">{t("admin.learners")}</th><th className="px-4 py-3">{t("admin.learnerLessons")}</th><th className="px-4 py-3">{t("admin.accuracy")}</th><th className="px-4 py-3">{t("admin.lastActive")}</th><th className="px-4 py-3" /></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {(q.data?.learners ?? []).map((l) => (
                <tr key={l.id} onClick={() => setOpen(l.id)} className="cursor-pointer transition-colors hover:bg-sky-50/50">
                  <td className="px-4 py-3"><div className="flex items-center gap-3"><Avatar user={l} size={34} /><div><p className="font-medium">{l.full_name}</p><p className="text-xs text-ink-3">{l.email}</p></div></div></td>
                  <td className="px-4 py-3 tabular-nums">{n(l.completed)} / {n(l.lessons)}</td>
                  <td className="px-4 py-3"><div className="flex items-center gap-2"><div className="h-1.5 w-16 overflow-hidden rounded-full bg-paper-3"><div className="h-full bg-sky-500" style={{ width: `${l.accuracy_pct}%` }} /></div><span className="tabular-nums text-ink-3">{n(Math.round(l.accuracy_pct))}%</span></div></td>
                  <td className="px-4 py-3 text-ink-3">{l.last_active ? relativeDays(l.last_active, lang) : "—"}</td>
                  <td className="px-4 py-3 text-right">{l.open_escalations > 0 && <Badge tone="marigold"><Hand className="h-3 w-3" />{n(l.open_escalations)}</Badge>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      <LearnerDrawer id={open} onClose={() => setOpen(null)} />
    </div>
  );
}

function LearnerDrawer({ id, onClose }: { id: string | null; onClose: () => void }) {
  const { t, n, lang } = useI18n();
  const hi = lang === "hi";
  const date = useDates();
  const q = useQuery({ queryKey: ["admin", "learner", id], queryFn: () => api.admin.learner(id!), enabled: !!id });
  const d = q.data;
  const p = d?.profile;
  return (
    <Drawer open={!!id} onClose={onClose}>
      {q.isError ? <LoadError className="mt-10" error={q.error} onRetry={() => void q.refetch()} /> : !d ? <Skeleton className="mt-10 h-60 rounded-2xl" /> : (
        <>
          <div className="flex items-center gap-4 pr-10">
            <Avatar user={d.learner as AdminLearners["learners"][number]} size={64} />
            <div className="min-w-0">
              <p className="truncate font-display text-3xl">{d.learner.full_name}</p>
              <p className="truncate text-sm text-ink-3">{d.learner.email}</p>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                <Badge tone="sage">{hi ? "छात्र" : "Student"}</Badge>
                {p?.board && p.grade && <Badge tone="sky">{p.board} · {hi ? "कक्षा" : "Class"} {p.grade}</Badge>}
                {p && !p.verified && <Badge tone="marigold">{hi ? "ईमेल सत्यापित नहीं" : "Email not verified"}</Badge>}
                {d.learner.open_escalations > 0 && <Badge tone="marigold"><Hand className="h-3 w-3" />{n(d.learner.open_escalations)}</Badge>}
              </div>
            </div>
          </div>
          {p && (
            <Facts rows={[
              [hi ? "जुड़े" : "Joined", date(p.joined)],
              [hi ? "आख़िरी लॉगिन" : "Last sign-in", p.last_login ? relativeDays(p.last_login, lang) : (hi ? "कभी नहीं" : "Never")],
              [hi ? "कक्षा शिक्षक" : "Class teacher", p.class_teacher?.name],
              [hi ? "भाषा · स्तर" : "Language · level", `${LANG_NAME[p.language] ?? p.language} · ${p.level}`],
            ]} />
          )}
          <div className="mt-5 grid grid-cols-3 gap-3">
            <MiniStat value={`${n(p?.syllabus_pct ?? 0)}%`} label={hi ? "सिलेबस पूरा" : "Syllabus done"} />
            <MiniStat value={`${n(Math.round(d.learner.accuracy_pct))}%`} label={t("admin.accuracy")} />
            <MiniStat value={p?.tests.avg_pct != null ? `${n(p.tests.avg_pct)}%` : "—"} label={hi ? `टेस्ट औसत (${n(p?.tests.taken ?? 0)})` : `Test average (${n(p?.tests.taken ?? 0)})`} />
          </div>
          <div className="mt-3 grid grid-cols-3 gap-3">
            <MiniStat value={`${n(d.learner.completed)}/${n(d.learner.lessons)}`} label={t("admin.completed")} />
            <MiniStat value={n(d.practice_attempts)} label={t("admin.practiceAttempts")} />
            <MiniStat value={`${n(p?.doubts.total ?? 0)}`} label={hi ? `डाउट (${n(p?.doubts.waiting ?? 0)} इंतज़ार में)` : `Doubts (${n(p?.doubts.waiting ?? 0)} waiting)`} />
          </div>
          {!!p?.subjects.length && (
            <Section title={hi ? "विषय के अनुसार प्रगति" : "Progress by subject"}>
              <div className="space-y-2 rounded-2xl border border-line bg-surface p-4">
                {p.subjects.map((s) => {
                  const pct = s.total ? Math.round((100 * s.done) / s.total) : 0;
                  const who = p.teachers.find((x) => x.subject === s.name)?.teacher;
                  return (
                    <div key={s.name}>
                      <div className="flex items-baseline justify-between gap-2 text-sm"><span className="truncate text-ink">{s.name}{who && <span className="text-xs text-ink-3"> · {who}</span>}</span><span className="tabular-nums text-xs text-ink-3">{n(s.done)}/{n(s.total)}</span></div>
                      <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-paper-3"><div className="h-full bg-sky-500" style={{ width: `${pct}%` }} /></div>
                    </div>
                  );
                })}
              </div>
            </Section>
          )}
          {d.weak_concepts.length > 0 && <Section title={t("dash.weak")}><div className="flex flex-wrap gap-1.5">{d.weak_concepts.map((c) => <Badge key={c} tone="marigold">{c}</Badge>)}</div></Section>}
          {d.strong_concepts.length > 0 && <Section title={t("dash.strong")}><div className="flex flex-wrap gap-1.5">{d.strong_concepts.map((c) => <Badge key={c} tone="sage">{c}</Badge>)}</div></Section>}
          <Section title={t("admin.learnerLessons")}>
            {d.lessons.length ? <div className="divide-y divide-line rounded-2xl border border-line bg-surface">{d.lessons.map((l) => <div key={l.id} className="pointer-events-none"><LessonRow lesson={l} /></div>)}</div>
              : <p className="text-sm text-ink-3">{hi ? "अभी कोई पाठ नहीं।" : "No lessons yet."}</p>}
          </Section>
        </>
      )}
    </Drawer>
  );
}

const SAFETY_STATUSES = ["pending", "blocked", "flagged", "approved", "rejected", "all"] as const;

function Safety() {
  const { t, n } = useI18n();
  const [status, setStatus] = useState<string>("pending");
  const q = useQuery({ queryKey: ["admin", "safety", status], queryFn: () => api.admin.safety(status), refetchInterval: 10000 });
  return (
    <div>
      <p className="text-sm text-ink-3">{t("admin.safety.sub")}</p>
      <div className="mt-4 flex flex-wrap gap-2">
        {SAFETY_STATUSES.map((s) => (
          <button key={s} onClick={() => setStatus(s)} className={cn("rounded-full border px-3 py-1 text-sm", status === s ? "border-ink bg-ink text-white" : "border-line bg-surface text-ink-2")}>
            {s === "all" ? t("admin.all") : t(`admin.safety.${s}` as MessageKey)}{q.data?.counts?.[s] != null && q.data.counts[s] > 0 && <span className="ml-1.5 opacity-70">{n(q.data.counts[s])}</span>}
          </button>
        ))}
      </div>
      {!q.data ? <div className="mt-4"><Loading /></div> : q.data.items.length === 0 ? (
        <Card className="mt-4 px-6 py-14 text-center text-ink-3">{t("admin.safety.none")}</Card>
      ) : (
        <div className="mt-4 space-y-3">{q.data.items.map((item) => <SafetyCard key={item.id} item={item} />)}</div>
      )}
    </div>
  );
}

function SafetyCard({ item }: { item: SafetyItem }) {
  const { t } = useI18n();
  const qc = useQueryClient();
  const [note, setNote] = useState("");
  const decide = useMutation({
    mutationFn: (approve: boolean) => api.admin.safetyDecide(item.id, approve, note),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "safety"] }),
  });
  const urgent = item.action === "support";
  const open = item.status === "pending" || item.status === "blocked" || item.status === "flagged";
  return (
    <Card className={cn("p-5", urgent && item.status === "pending" && "border-rose/40")}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="font-medium text-ink">{item.learner} <span className="text-sm font-normal text-ink-3">· {item.learner_email}</span></p>
          <p className="text-sm text-ink-2">{t(`admin.safety.surface.${item.surface}` as MessageKey)}{item.created_at && <span className="text-ink-3"> · {relativeDays(item.created_at, "en")}</span>}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {urgent && <Badge tone="rose" dot>{t("admin.safety.urgent")}</Badge>}
          {item.category && <Badge tone={item.severity === "critical" ? "rose" : "marigold"}>{item.category.replace(/_/g, " ")}</Badge>}
          <Badge tone={item.status === "approved" ? "sage" : item.status === "pending" ? "marigold" : "neutral"}>{t(`admin.safety.${item.status}` as MessageKey)}</Badge>
        </div>
      </div>
      <p className="mt-3 whitespace-pre-wrap rounded-2xl bg-paper-2 p-3 text-sm text-ink">{item.text}</p>
      {item.decision?.rationale && (
        <p className="mt-2 flex items-start gap-1.5 text-xs text-ink-3"><ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" /><span><span className="font-medium">{t("admin.safety.why")}:</span> {item.decision.rationale}{item.decision.layer ? ` (${item.decision.layer})` : ""}</span></p>
      )}
      {open && (
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <input value={note} onChange={(e) => setNote(e.target.value)} placeholder={t("admin.safety.note")} className="min-w-0 flex-1 rounded-xl border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-sky-400" />
          <button disabled={decide.isPending} onClick={() => decide.mutate(true)} className="rounded-xl border border-line bg-surface px-4 py-2 text-sm font-medium text-ink hover:bg-paper-2 disabled:opacity-50">{t("admin.safety.allow")}</button>
          <button disabled={decide.isPending} onClick={() => decide.mutate(false)} className="rounded-xl bg-ink px-4 py-2 text-sm font-medium text-white hover:bg-ink/90 disabled:opacity-50">{t("admin.safety.keepOut")}</button>
        </div>
      )}
      {item.reviewer_note && <p className="mt-2 text-xs text-ink-3">{item.reviewer_note}</p>}
    </Card>
  );
}
