"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import {
  ArrowLeft, BookText, Check, Clapperboard, Library, Loader2, MessageSquarePlus, NotebookPen, Plus, Presentation, Quote, Search, Send, ShieldCheck, Sparkles, SquarePlay as Youtube,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "@/core/api";
import type { DoubtThread, LibraryKind, LibrarySource } from "@/core/types";
import { useI18n } from "@/providers/i18n";
import { Card, Skeleton, Textarea } from "@/components/ui/primitives";
import { DoubtConversation, SaathiBadge, STATUS_TONE, statusLabel, useThread } from "@/components/school/doubt-chat";
import { CoverageBadge } from "@/components/learning/proof";
import { StudyPath } from "@/components/learning/study-path";
import { relativeDays } from "@/lib/lesson";
import { cn, EASE } from "@/lib/utils";

const L = {
  en: {
    searchIn: "Saathi searches in", lessons: "My video lessons & notes", lessonsSub: "Every lesson you've watched",
    library: "My library", all: "All sources", addSource: "Add a YouTube video, slides or textbook", none: "Your library is empty.",
    recent: "Your questions", newQ: "New question", emptyRecent: "Questions you ask appear here.",
    heroTitle: "Ask anything you've studied", heroSub: "Saathi answers only from your own material — and shows the exact place: the second of the video, the slide, the page of the book.",
    placeholder: "e.g. What does Newton's second law say?", ask: "Ask Saathi", asking: "Finding it in your material…",
    try: "Try asking", how: "How every answer is built",
    step1: "Finds the passages", step1b: "BM25 search over your lesson videos (caption timestamps), notes, YouTube transcripts, slides and textbook pages.",
    step2: "Answers with proof", step2b: "Every sentence carries a citation like [1]. A citation that doesn't point to a real passage is deleted by code.",
    step3: "Says when it doesn't know", step3b: "If your material doesn't cover it, Saathi says so and shows the closest thing you've studied.",
    revise: "Go to the source", teacherHint: "Want a person instead?", teacherLink: "Chat with your teacher",
    scopeAll: "everything", scopeN: "{n} selected", noScope: "Pick at least one place to search.",
  },
  hi: {
    searchIn: "साथी यहाँ खोजता है", lessons: "मेरे वीडियो पाठ और नोट्स", lessonsSub: "आपके देखे सभी पाठ",
    library: "मेरी लाइब्रेरी", all: "सभी स्रोत", addSource: "YouTube वीडियो, स्लाइड या किताब जोड़ें", none: "आपकी लाइब्रेरी खाली है।",
    recent: "आपके सवाल", newQ: "नया सवाल", emptyRecent: "आपके पूछे सवाल यहाँ दिखेंगे।",
    heroTitle: "जो पढ़ा है, उसके बारे में कुछ भी पूछें", heroSub: "साथी सिर्फ़ आपकी अपनी सामग्री से जवाब देता है — और सटीक जगह दिखाता है: वीडियो का सेकंड, स्लाइड, किताब का पृष्ठ।",
    placeholder: "जैसे: न्यूटन का दूसरा नियम क्या कहता है?", ask: "साथी से पूछें", asking: "आपकी सामग्री में खोज रहे हैं…",
    try: "ये पूछकर देखें", how: "हर जवाब कैसे बनता है",
    step1: "अंश खोजता है", step1b: "आपके पाठ वीडियो (कैप्शन समय), नोट्स, YouTube ट्रांसक्रिप्ट, स्लाइड और किताब के पृष्ठों में BM25 खोज।",
    step2: "सबूत के साथ जवाब", step2b: "हर वाक्य के साथ [1] जैसा हवाला। जो हवाला असली अंश से न जुड़े, कोड उसे हटा देता है।",
    step3: "न पता हो तो बताता है", step3b: "अगर आपकी सामग्री में नहीं है, तो साथी साफ़ बताता है और सबसे क़रीबी चीज़ दिखाता है।",
    revise: "स्रोत पर जाएँ", teacherHint: "किसी शिक्षक से बात करनी है?", teacherLink: "शिक्षक से चैट करें",
    scopeAll: "सब कुछ", scopeN: "{n} चुने", noScope: "खोजने के लिए कम से कम एक जगह चुनें।",
  },
};

export const SOURCE_ICON: Record<LibraryKind, typeof Youtube> = { youtube: Youtube, slides: Presentation, textbook: BookText, notes: NotebookPen };
export const SOURCE_TONE: Record<LibraryKind, string> = { youtube: "bg-rose", slides: "bg-marigold-600", textbook: "bg-sage", notes: "bg-ink-2" };

function suggestions(sources: LibrarySource[], hi: boolean): string[] {
  const out: string[] = [];
  for (const s of sources) {
    for (const sec of s.sections.slice(0, 2)) {
      const clean = sec.replace(/^\d+(\.\d+)*\s*/, "").trim();
      if (clean.length > 3 && clean.length < 60) out.push(hi ? `"${clean}" को आसान शब्दों में समझाइए` : `Explain "${clean}" simply`);
    }
    if (out.length >= 4) break;
  }
  const defaults = hi
    ? ["न्यूटन का दूसरा नियम क्या कहता है?", "जड़त्व क्या है?", "संवेग की SI इकाई क्या है?"]
    : ["What does Newton's second law say?", "What is inertia?", "What is the SI unit of momentum?"];
  return [...new Set([...out, ...defaults])].slice(0, 5);
}

/** Ask Saathi: the AI tutor. Separate from teacher chat; answers are grounded and cited. */
export function TutorWorkspace() {
  const { lang } = useI18n();
  const hi = lang === "hi";
  const lx = L[hi ? "hi" : "en"];
  const qc = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const [useLessons, setUseLessons] = useState(true);
  const [picked, setPicked] = useState<string[] | "all">("all");
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const lib = useQuery({ queryKey: ["library"], queryFn: api.library });
  const threads = useQuery({ queryKey: ["doubts", { kind: "doubt", tutor: true }], queryFn: () => api.doubts({ kind: "doubt", limit: 40 }), refetchInterval: 15000 });
  const thread = useThread(selected);
  const sources = useMemo(() => lib.data?.sources ?? [], [lib.data]);

  useEffect(() => {
    const p = new URLSearchParams(window.location.search);
    const id = p.get("thread");
    if (id) setSelected(id);
    const src = p.get("source");
    if (src) setPicked([src]);
    const ask = p.get("q");
    if (ask) setQ(ask);
  }, []);

  const ids = picked === "all" ? sources.map((s) => s.id) : picked;
  const toggle = (id: string) => {
    const cur = picked === "all" ? sources.map((s) => s.id) : picked;
    const next = cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id];
    setPicked(next.length === sources.length ? "all" : next);
  };

  const ask = async (question: string) => {
    const text = question.trim();
    if (text.length < 2 || busy) return;
    if (!useLessons && ids.length === 0) { toast.error(lx.noScope); return; }
    setBusy(true);
    try {
      const t = await api.askDoubt({
        question: text, lang,
        use_lessons: useLessons,
        use_library: ids.length > 0,
        source_ids: picked === "all" ? [] : ids,
      });
      qc.setQueryData(["doubt", t.id], t);
      setSelected(t.id);
      setQ("");
      void threads.refetch();
    } catch (e) { toast.error((e as Error).message); }
    finally { setBusy(false); }
  };

  const latestAi = [...(thread.data?.messages ?? [])].reverse().find((m) => m.role === "ai");
  const rows = threads.data?.threads ?? [];

  return (
    <div className="grid gap-5 lg:grid-cols-[320px_minmax(0,1fr)]">
      {/* Where to search + history */}
      <aside className={cn("space-y-4", selected && "max-lg:hidden")}>
        <Card className="p-4">
          <p className="flex items-center gap-1.5 text-[0.7rem] font-semibold uppercase tracking-wider text-ink-3"><Search className="h-3.5 w-3.5" />{lx.searchIn}</p>
          <button type="button" onClick={() => setUseLessons((v) => !v)}
            className={cn("mt-2.5 flex w-full items-center gap-2.5 rounded-xl border p-2.5 text-left", useLessons ? "border-sky-300 bg-sky-50" : "border-line bg-surface")}>
            <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-sky-600 text-white"><Clapperboard className="h-4 w-4" /></span>
            <span className="min-w-0 flex-1"><span className="block text-sm font-medium text-ink">{lx.lessons}</span><span className="block text-xs text-ink-3">{lx.lessonsSub}</span></span>
            <Tick on={useLessons} />
          </button>
          <div className="mt-3 flex items-center justify-between">
            <p className="text-xs font-semibold text-ink-2">{lx.library} <span className="font-normal text-ink-3">· {picked === "all" ? lx.scopeAll : lx.scopeN.replace("{n}", String(ids.length))}</span></p>
            {sources.length > 1 && (
              <button type="button" onClick={() => setPicked(picked === "all" ? [] : "all")} className="text-xs font-medium text-sky-700">{picked === "all" ? "×" : lx.all}</button>
            )}
          </div>
          <div className="mt-2 space-y-1.5 lg:max-h-[30vh] lg:overflow-y-auto lg:pr-1">
            {lib.isLoading && <Skeleton className="h-12 w-full rounded-xl" />}
            {!lib.isLoading && sources.length === 0 && <p className="text-xs text-ink-3">{lx.none}</p>}
            {sources.map((s) => {
              const Icon = SOURCE_ICON[s.kind];
              const on = ids.includes(s.id);
              return (
                <button key={s.id} type="button" onClick={() => toggle(s.id)}
                  className={cn("flex w-full items-center gap-2 rounded-xl border p-2 text-left", on ? "border-sky-300 bg-sky-50/60" : "border-line bg-surface opacity-70")}>
                  <span className={cn("grid h-7 w-7 shrink-0 place-items-center rounded-lg text-white", SOURCE_TONE[s.kind])}><Icon className="h-3.5 w-3.5" /></span>
                  <span className="min-w-0 flex-1 truncate text-xs font-medium text-ink" title={s.title}>{s.title}</span>
                  <Tick on={on} />
                </button>
              );
            })}
          </div>
          <Link href="/library" className="mt-3 flex items-center justify-center gap-1.5 rounded-xl border border-dashed border-line-2 py-2 text-xs font-medium text-sky-700 hover:border-sky-300">
            <Plus className="h-3.5 w-3.5" />{lx.addSource}
          </Link>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between">
            <p className="text-[0.7rem] font-semibold uppercase tracking-wider text-ink-3">{lx.recent}</p>
            {selected && <button onClick={() => setSelected(null)} className="inline-flex items-center gap-1 text-xs font-medium text-sky-700"><MessageSquarePlus className="h-3.5 w-3.5" />{lx.newQ}</button>}
          </div>
          <div className="mt-2 space-y-1.5 lg:max-h-[34vh] lg:overflow-y-auto lg:pr-1">
            {threads.isLoading && Array.from({ length: 3 }, (_, i) => <Skeleton key={i} className="h-12 w-full rounded-xl" />)}
            {!threads.isLoading && rows.length === 0 && <p className="text-xs text-ink-3">{lx.emptyRecent}</p>}
            {rows.map((t) => <ThreadRow key={t.id} t={t} active={t.id === selected} onClick={() => setSelected(t.id)} />)}
          </div>
        </Card>
      </aside>

      {/* Ask, then the grounded answer and where to go */}
      <section className={cn("min-w-0 space-y-4", !selected && "max-lg:order-first")}>
        <AnimatePresence mode="wait">
          {!selected || !thread.data ? (
            <motion.div key="ask" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.25, ease: EASE }} className="space-y-4">
              <Card className="relative overflow-hidden p-5 sm:p-7">
                <div className="pointer-events-none absolute -right-16 -top-16 h-56 w-56 rounded-full bg-sky-100/60 blur-3xl" />
                <div className="relative flex items-start gap-3">
                  <SaathiBadge size={48} thinking={busy} />
                  <div className="min-w-0">
                    <h2 className="font-display text-3xl text-ink">{lx.heroTitle}</h2>
                    <p className="mt-1 max-w-2xl text-sm text-ink-2">{lx.heroSub}</p>
                  </div>
                </div>
                <form className="relative mt-5" onSubmit={(e) => { e.preventDefault(); void ask(q); }}>
                  <Textarea value={q} onChange={(e) => setQ(e.target.value)} placeholder={lx.placeholder} maxLength={2000} className="min-h-24 pr-14 text-base"
                    onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void ask(q); } }} aria-label={lx.ask} />
                  <button type="submit" disabled={busy || q.trim().length < 2} aria-label={lx.ask}
                    className="absolute bottom-3 right-3 grid h-10 w-10 place-items-center rounded-xl bg-sky-600 text-white hover:bg-sky-700 disabled:opacity-50">
                    {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                  </button>
                </form>
                {busy && <p className="mt-2 flex items-center gap-2 text-sm text-sky-700"><Loader2 className="h-4 w-4 animate-spin" />{lx.asking}</p>}
                <div className="mt-4">
                  <p className="text-[0.7rem] font-semibold uppercase tracking-wider text-ink-3">{lx.try}</p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {suggestions(sources, hi).map((s) => (
                      <button key={s} type="button" disabled={busy} onClick={() => void ask(s)}
                        className="rounded-full border border-line bg-surface px-3 py-1.5 text-xs text-ink-2 hover:border-sky-300 hover:text-ink">{s}</button>
                    ))}
                  </div>
                </div>
              </Card>
              <Card className="p-5">
                <p className="flex items-center gap-1.5 text-[0.7rem] font-semibold uppercase tracking-wider text-ink-3"><ShieldCheck className="h-3.5 w-3.5" />{lx.how}</p>
                <div className="mt-3 grid gap-3 sm:grid-cols-3">
                  {[[Search, lx.step1, lx.step1b], [Quote, lx.step2, lx.step2b], [Library, lx.step3, lx.step3b]].map(([Icon, t, b], i) => {
                    const I = Icon as typeof Search;
                    return (
                      <div key={i} className="rounded-2xl bg-paper-2/60 p-3">
                        <span className="grid h-8 w-8 place-items-center rounded-lg bg-sky-600 text-white"><I className="h-4 w-4" /></span>
                        <p className="mt-2 text-sm font-semibold text-ink">{t as string}</p>
                        <p className="mt-0.5 text-xs leading-relaxed text-ink-2">{b as string}</p>
                      </div>
                    );
                  })}
                </div>
                <p className="mt-4 text-xs text-ink-3">{lx.teacherHint} <Link href="/doubts" className="font-medium text-sky-700">{lx.teacherLink} →</Link></p>
              </Card>
            </motion.div>
          ) : (
            <motion.div key={thread.data.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.25, ease: EASE }} className="space-y-4">
              <Card className="flex min-h-[50vh] flex-col p-4 sm:p-5">
                <div className="flex items-center gap-3 border-b border-line pb-3">
                  <button onClick={() => setSelected(null)} className="grid h-8 w-8 place-items-center rounded-xl border border-line" aria-label="back"><ArrowLeft className="h-4 w-4" /></button>
                  <SaathiBadge size={36} />
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-medium text-ink">{thread.data.question || thread.data.topic}</p>
                    <p className="truncate text-xs text-ink-3">{[thread.data.subject, thread.data.chapter].filter(Boolean).join(" · ")}</p>
                  </div>
                  {latestAi?.meta.coverage && <CoverageBadge coverage={latestAi.meta.coverage} grounded={latestAi.meta.grounded} />}
                  <span className={cn("rounded-full px-2 py-0.5 text-[0.68rem] font-semibold", STATUS_TONE[thread.data.status])}>{statusLabel(thread.data.status, lang)}</span>
                </div>
                <DoubtConversation thread={thread.data} onUpdate={() => { void threads.refetch(); }} />
              </Card>
              {latestAi && (latestAi.meta.sources?.length || latestAi.meta.nearest) ? (
                <Card className="p-4 sm:p-5">
                  <StudyPath sources={latestAi.meta.sources?.length ? latestAi.meta.sources : latestAi.meta.nearest ? [latestAi.meta.nearest] : []}
                    title={lx.revise} />
                </Card>
              ) : null}
            </motion.div>
          )}
        </AnimatePresence>
      </section>
    </div>
  );
}

function Tick({ on }: { on: boolean }) {
  return (
    <span className={cn("grid h-5 w-5 shrink-0 place-items-center rounded-md border", on ? "border-sky-600 bg-sky-600 text-white" : "border-line-2 bg-surface")}>
      {on && <Check className="h-3 w-3" />}
    </span>
  );
}

function ThreadRow({ t, active, onClick }: { t: DoubtThread; active: boolean; onClick: () => void }) {
  const { lang } = useI18n();
  return (
    <button onClick={onClick} className={cn("flex w-full items-start gap-2 rounded-xl border p-2.5 text-left", active ? "border-sky-400 bg-sky-50" : "border-line bg-surface hover:border-sky-300")}>
      <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sky-600" />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm text-ink">{t.question || t.topic || "Doubt"}</span>
        <span className="flex items-center gap-1.5 text-[0.68rem] text-ink-3">
          <span className={cn("rounded-full px-1.5 font-semibold", STATUS_TONE[t.status])}>{statusLabel(t.status, lang)}</span>
          {relativeDays(t.updated_at, lang)}
        </span>
      </span>
    </button>
  );
}
