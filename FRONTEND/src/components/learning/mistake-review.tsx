"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, CircleAlert, Microscope, Sparkles } from "lucide-react";
import { api } from "@/core/api";
import type { MistakeItem } from "@/core/types";
import { useI18n } from "@/providers/i18n";
import { Badge, Card, Skeleton } from "@/components/ui/primitives";
import { ProofChips } from "@/components/learning/proof";

const L = {
  en: {
    title: "Mistake review", sub: "Every answer that wasn't right — what it showed, the correct idea, and exactly where your lesson explains it.",
    none: "No mistakes in this lesson. Nothing to fix!", you: "You answered", idea: "The correct idea", why: "Why",
    fixed: "Fixed later in the lesson", open: "Not fixed yet", patterns: "Patterns in your mistakes", ofN: "{a} of {b} fixed",
  },
  hi: {
    title: "गलतियों की समीक्षा", sub: "हर गलत उत्तर — उसने क्या दिखाया, सही विचार, और आपका पाठ उसे ठीक कहाँ समझाता है।",
    none: "इस पाठ में कोई गलती नहीं। ठीक करने को कुछ नहीं!", you: "आपने लिखा", idea: "सही विचार", why: "क्यों",
    fixed: "पाठ में बाद में ठीक किया", open: "अभी ठीक नहीं हुआ", patterns: "आपकी गलतियों के पैटर्न", ofN: "{b} में से {a} ठीक",
  },
};

export function MistakeReview({ lessonId }: { lessonId: string }) {
  const { lang } = useI18n();
  const lx = L[lang === "hi" ? "hi" : "en"];
  const q = useQuery({ queryKey: ["mistakes", lessonId], queryFn: () => api.lessonMistakes(lessonId) });
  const d = q.data;
  return (
    <section id="mistakes" className="scroll-mt-24 rounded-3xl border border-line bg-surface p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 font-display text-2xl text-ink"><Microscope className="h-5 w-5 text-rose" />{lx.title}</h2>
          <p className="mt-1 max-w-2xl text-sm text-ink-3">{lx.sub}</p>
        </div>
        {d && d.wrong > 0 && <Badge tone={d.fixed === d.wrong ? "sage" : "marigold"}>{lx.ofN.replace("{a}", String(d.fixed)).replace("{b}", String(d.wrong))}</Badge>}
      </div>
      {q.isLoading && <Skeleton className="mt-4 h-40 w-full" />}
      {d && d.items.length === 0 && (
        <p className="mt-4 flex items-center gap-2 rounded-2xl bg-sage-100 p-4 text-sm text-sage"><CheckCircle2 className="h-4 w-4" />{lx.none}</p>
      )}
      {d && d.patterns.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-ink-3">{lx.patterns}</span>
          {d.patterns.map((p) => <Badge key={p.label} tone="rose">{p.label} · {p.count}×</Badge>)}
        </div>
      )}
      <div className="mt-4 space-y-3">
        {d?.items.map((m) => <MistakeCard key={m.interaction_id} m={m} lx={lx} />)}
      </div>
    </section>
  );
}

function MistakeCard({ m, lx }: { m: MistakeItem; lx: (typeof L)["en"] }) {
  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <p className="text-xs font-semibold uppercase tracking-wider text-sky-700">{m.concept}</p>
        <Badge tone={m.fixed_later ? "sage" : "marigold"} dot>{m.fixed_later ? lx.fixed : lx.open}</Badge>
      </div>
      <p className="mt-1.5 font-medium text-ink">{m.question}</p>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        <div className="rounded-xl bg-rose/5 p-3">
          <p className="flex items-center gap-1 text-[0.68rem] font-semibold uppercase tracking-wider text-rose"><CircleAlert className="h-3 w-3" />{lx.you}</p>
          <p className="mt-1 text-sm text-ink">{m.your_answer || "—"}</p>
          {m.misconception && (
            <p className="mt-2 text-xs text-ink-2"><span className="rounded-md bg-rose/10 px-1.5 py-0.5 font-semibold text-rose">{m.misconception.label}</span>
              {m.misconception.description && <span className="ml-1.5">{m.misconception.description}</span>}</p>
          )}
        </div>
        <div className="rounded-xl bg-sage-100/60 p-3">
          <p className="flex items-center gap-1 text-[0.68rem] font-semibold uppercase tracking-wider text-sage"><Sparkles className="h-3 w-3" />{lx.idea}</p>
          <p className="mt-1 text-sm text-ink">{m.correct_idea || "—"}</p>
          {m.feedback && <p className="mt-2 text-xs text-ink-2"><span className="font-semibold">{lx.why}:</span> {m.feedback}</p>}
        </div>
      </div>
      <ProofChips sources={m.sources} />
    </Card>
  );
}
