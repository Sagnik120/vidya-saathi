"use client";

import { useState } from "react";
import Link from "next/link";
import { motion } from "motion/react";
import { BookOpen, ExternalLink, FileText, Play } from "lucide-react";
import type { EvidenceSource } from "@/core/types";
import { useI18n } from "@/providers/i18n";
import { cn, EASE } from "@/lib/utils";
import { KIND_TONE, ProofPlayer, clock, isWatchable, openSourceFile, proofIcon } from "./proof";

const L = {
  en: {
    watch: "Watch", read: "Read", slides: "Slides", from: "from {t}", page: "p. {p}", slide: "slide {p}",
    play: "Play from {t}", open: "Open p. {p}", openSlide: "Open slide {p}", openFile: "Open", lesson: "Open lesson",
    youtube: "YouTube", lessonVideo: "Lesson video", notes: "Lesson notes", textbook: "Textbook", myNotes: "Your notes", file: "Your file",
    script: "Lesson script", cited: "cited",
  },
  hi: {
    watch: "देखें", read: "पढ़ें", slides: "स्लाइड", from: "{t} से", page: "पृ. {p}", slide: "स्लाइड {p}",
    play: "{t} से चलाएँ", open: "पृ. {p} खोलें", openSlide: "स्लाइड {p} खोलें", openFile: "खोलें", lesson: "पाठ खोलें",
    youtube: "YouTube", lessonVideo: "पाठ वीडियो", notes: "पाठ नोट्स", textbook: "पाठ्यपुस्तक", myNotes: "आपके नोट्स", file: "आपकी फ़ाइल",
    script: "पाठ स्क्रिप्ट", cited: "उद्धृत",
  },
};

type Group = "watch" | "slides" | "read";
const groupOf = (s: EvidenceSource): Group =>
  s.kind === "youtube" || s.kind === "video" ? "watch" : s.kind === "slides" ? "slides" : "read";

/**
 * Where to go next, as cards: every cited place in the student's material with
 * one button that takes them there, at the second, the slide or the page.
 */
export function StudyPath({ sources, title, numbered = true, className }: { sources?: EvidenceSource[] | null; title?: string; numbered?: boolean; className?: string }) {
  const { lang } = useI18n();
  const lx = L[lang === "hi" ? "hi" : "en"];
  const [playing, setPlaying] = useState<EvidenceSource | null>(null);
  const list = sources ?? [];
  if (!list.length) return null;
  const groups: Group[] = ["watch", "slides", "read"];
  const kindName = (s: EvidenceSource) => ({
    youtube: lx.youtube, video: lx.lessonVideo, notes: lx.notes, textbook: lx.textbook, upload: lx.myNotes,
    document: lx.file, slides: lx.slides, script: lx.script,
  } as Record<string, string>)[s.kind] ?? s.kind;
  const place = (s: EvidenceSource) =>
    s.kind === "youtube" || s.kind === "video" ? (s.t_start != null ? lx.from.replace("{t}", `${s.approx ? "≈" : ""}${clock(s.t_start)}`) : null)
      : s.slide ? lx.slide.replace("{p}", String(s.slide)) : s.page ? lx.page.replace("{p}", String(s.page)) : null;

  return (
    <div className={cn("space-y-3", className)}>
      {title && <p className="text-[0.7rem] font-semibold uppercase tracking-wider text-ink-3">{title}</p>}
      {groups.map((g) => {
        const items = list.filter((s) => groupOf(s) === g);
        if (!items.length) return null;
        return (
          <div key={g}>
            <p className="mb-1.5 text-xs font-semibold text-ink-2">{lx[g]}</p>
            <div className="grid gap-2 sm:grid-cols-2">
              {items.map((s, i) => {
                const Icon = proofIcon(s.kind);
                const n = list.indexOf(s) + 1;
                return (
                  <motion.div key={`${s.id}-${i}`} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25, ease: EASE, delay: i * 0.04 }}
                    className="flex flex-col rounded-2xl border border-line bg-surface p-3 shadow-[var(--shadow-soft)]">
                    <div className="flex items-start gap-2">
                      <span className={cn("grid h-8 w-8 shrink-0 place-items-center rounded-xl text-white", KIND_TONE[s.kind] ?? "bg-sky-600")}><Icon className="h-4 w-4" /></span>
                      <div className="min-w-0 flex-1">
                        <p className="flex items-center gap-1.5 text-[0.68rem] font-semibold uppercase tracking-wider text-ink-3">
                          {numbered && <span className="rounded bg-paper-2 px-1 font-mono text-ink-2">[{n}]</span>}{kindName(s)}
                          {place(s) && <span className="rounded bg-sky-50 px-1 font-mono normal-case tracking-normal text-sky-700">{place(s)}</span>}
                        </p>
                        <p className="truncate text-sm font-medium text-ink" title={s.source_title ?? s.lesson_title ?? s.label}>{s.source_title ?? s.lesson_title ?? s.label}</p>
                        {(s.section || s.concept) && <p className="truncate text-xs text-ink-3">§ {s.section ?? s.concept}</p>}
                      </div>
                    </div>
                    <p className="mt-2 line-clamp-3 flex-1 text-[0.82rem] leading-relaxed text-ink-2">“{s.quote}”</p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {isWatchable(s) && (
                        <button type="button" onClick={() => setPlaying(s)} className={cn("inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-white hover:opacity-90", s.kind === "youtube" ? "bg-rose" : "bg-sky-600")}>
                          <Play className="h-3.5 w-3.5" />{lx.play.replace("{t}", `${s.approx ? "≈" : ""}${clock(s.t_start)}`)}
                        </button>
                      )}
                      {s.kind === "youtube" && s.watch_url && (
                        <a href={s.watch_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs font-medium text-sky-700 hover:bg-sky-50"><ExternalLink className="h-3.5 w-3.5" />YouTube</a>
                      )}
                      {s.source_id && s.has_file && (
                        <button type="button" onClick={() => void openSourceFile(s)} className="inline-flex items-center gap-1.5 rounded-lg bg-ink px-2.5 py-1.5 text-xs font-semibold text-white hover:opacity-90">
                          <FileText className="h-3.5 w-3.5" />{s.slide ? lx.openSlide.replace("{p}", String(s.slide)) : s.page ? lx.open.replace("{p}", String(s.page)) : lx.openFile}
                        </button>
                      )}
                      {s.lesson_id && (
                        <Link href={`/review/${s.lesson_id}`} className="inline-flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs font-medium text-sky-700 hover:bg-sky-50"><BookOpen className="h-3.5 w-3.5" />{lx.lesson}</Link>
                      )}
                    </div>
                  </motion.div>
                );
              })}
            </div>
          </div>
        );
      })}
      <ProofPlayer key={playing ? `${playing.id}-${playing.t_start}` : "none"} source={playing} onClose={() => setPlaying(null)} />
    </div>
  );
}
