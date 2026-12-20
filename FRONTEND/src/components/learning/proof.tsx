"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "motion/react";
import { BookOpen, BookText, ExternalLink, FileText, Loader2, NotebookPen, Play, Presentation, ScrollText, SearchX, ShieldCheck, StickyNote, X, SquarePlay as Youtube } from "lucide-react";
import { api } from "@/core/api";
import type { Coverage, EvidenceSource } from "@/core/types";
import { useI18n } from "@/providers/i18n";
import { cn, EASE } from "@/lib/utils";

const L = {
  en: {
    proof: "Where this is in your material", watch: "Watch from {t}", approx: "≈", open: "Open lesson",
    covered: "From your lessons", partial: "Partly in your lessons", none: "Not in your lessons yet",
    nearest: "Closest thing you've studied", loading: "Loading the video…", failed: "Couldn't load this video.",
    page: "Page", said: "What was said", openPage: "Open page {p}", openSlide: "Open slide {p}", openFile: "Open file",
    onYoutube: "Open on YouTube", slide: "Slide",
  },
  hi: {
    proof: "यह आपकी सामग्री में कहाँ है", watch: "{t} से देखें", approx: "≈", open: "पाठ खोलें",
    covered: "आपके पाठों से", partial: "आंशिक रूप से आपके पाठों में", none: "अभी आपके पाठों में नहीं",
    nearest: "आपने जो पढ़ा उसमें सबसे क़रीब", loading: "वीडियो लोड हो रहा है…", failed: "वीडियो लोड नहीं हो सका।",
    page: "पृष्ठ", said: "क्या कहा गया", openPage: "पृष्ठ {p} खोलें", openSlide: "स्लाइड {p} खोलें", openFile: "फ़ाइल खोलें",
    onYoutube: "YouTube पर खोलें", slide: "स्लाइड",
  },
};

export const clock = (s?: number | null) => {
  const v = Math.max(0, Math.floor(s ?? 0));
  return `${Math.floor(v / 60)}:${String(v % 60).padStart(2, "0")}`;
};

/** "[S1]" markers in an answer become "[1]", matching the numbered proof chips. */
export const tidyCitations = (text: string) => text.replace(/\[S(\d+)\]/g, "[$1]");

const ICON = {
  video: Play, script: ScrollText, notes: StickyNote, document: FileText,
  youtube: Youtube, slides: Presentation, textbook: BookText, upload: NotebookPen,
} as const;

/** Tone per kind of proof, so a student sees at a glance: watch, read, slides. */
export const KIND_TONE: Record<string, string> = {
  video: "bg-sky-600", script: "bg-sky-600", notes: "bg-sage", document: "bg-ink-2",
  youtube: "bg-rose", slides: "bg-marigold-600", textbook: "bg-sage", upload: "bg-ink-2",
};
export const proofIcon = (kind: string) => ICON[kind as keyof typeof ICON] ?? BookOpen;
export const isWatchable = (s: EvidenceSource) =>
  (s.kind === "youtube" && !!s.embed_url) || (s.kind === "video" && !!s.video_url && s.t_start != null);

/** Open a library file (fetched with the student's token) at the cited page or slide. */
export async function openSourceFile(s: EvidenceSource) {
  if (!s.source_id) return;
  const win = window.open("", "_blank");
  try {
    const url = await api.mediaObjectUrl(api.libraryFileUrl(s.source_id));
    const at = s.page ?? s.slide;
    const pdf = (s.filename ?? "").toLowerCase().endsWith(".pdf");
    if (win) win.location.href = pdf && at ? `${url}#page=${at}` : url;
    else window.location.href = url;
  } catch {
    win?.close();
  }
}

export function CoverageBadge({ coverage, grounded }: { coverage?: Coverage; grounded?: boolean }) {
  const { lang } = useI18n();
  const lx = L[lang === "hi" ? "hi" : "en"];
  if (!coverage) return null;
  const tone = coverage === "covered" ? "bg-sage-100 text-sage" : coverage === "partial" ? "bg-marigold-50 text-marigold-600" : "bg-paper-2 text-ink-3";
  const Icon = coverage === "not_covered" ? SearchX : ShieldCheck;
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[0.68rem] font-semibold", tone)}>
      <Icon className="h-3 w-3" />{coverage === "covered" && grounded !== false ? lx.covered : coverage === "not_covered" ? lx.none : lx.partial}
    </span>
  );
}

/** Numbered, clickable proof for an answer: video moments, notes, document pages. */
export function ProofChips({ sources, nearest, className }: { sources?: EvidenceSource[]; nearest?: EvidenceSource | null; className?: string }) {
  const { lang } = useI18n();
  const lx = L[lang === "hi" ? "hi" : "en"];
  const [open, setOpen] = useState<string | null>(null);
  const [playing, setPlaying] = useState<EvidenceSource | null>(null);
  const list = sources && sources.length ? sources : nearest ? [nearest] : [];
  if (!list.length) return null;
  const active = list.find((s) => s.id === open);
  return (
    <div className={cn("mt-2.5", className)}>
      <p className="mb-1.5 text-[0.68rem] font-semibold uppercase tracking-wider text-ink-3">{sources?.length ? lx.proof : lx.nearest}</p>
      <div className="flex flex-wrap gap-1.5">
        {list.map((s, i) => {
          const Icon = ICON[s.kind] ?? BookOpen;
          return (
            <button key={s.id} type="button" onClick={() => setOpen(open === s.id ? null : s.id)}
              className={cn("inline-flex max-w-full items-center gap-1.5 rounded-lg border px-2 py-1 text-left text-xs transition-colors",
                open === s.id ? "border-sky-400 bg-sky-50 text-sky-800" : "border-line bg-surface text-ink-2 hover:border-sky-300")}>
              <span className={cn("grid h-4 w-4 shrink-0 place-items-center rounded text-[0.6rem] font-bold text-white", KIND_TONE[s.kind] ?? "bg-sky-600")}>{i + 1}</span>
              <Icon className="h-3.5 w-3.5 shrink-0 text-sky-700" />
              <span className="truncate">{s.label}</span>
            </button>
          );
        })}
      </div>
      <AnimatePresence initial={false}>
        {active && (
          <motion.div key={active.id} initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2, ease: EASE }} className="overflow-hidden">
            <div className="mt-2 rounded-xl border-l-4 border-sky-400 bg-sky-50/60 p-3 text-ink">
              <p className="text-[0.68rem] font-semibold uppercase tracking-wider text-sky-700">
                {active.source_id
                  ? [active.source_title, active.slide ? `${lx.slide} ${active.slide}` : active.page ? `${lx.page} ${active.page}` : null, active.section].filter(Boolean).join(" · ")
                  : active.kind === "document" && active.page ? `${active.document ?? ""} · ${lx.page} ${active.page}` : active.lesson_title ?? lx.said}
              </p>
              <p className="mt-1 text-sm leading-relaxed">“{active.quote}”</p>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                {active.kind === "video" && active.video_url && active.t_start != null && (
                  <button type="button" onClick={() => setPlaying(active)} className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-sky-700">
                    <Play className="h-3.5 w-3.5" />{lx.watch.replace("{t}", `${active.approx ? lx.approx : ""}${clock(active.t_start)}`)}
                  </button>
                )}
                {active.kind === "youtube" && active.embed_url && (
                  <button type="button" onClick={() => setPlaying(active)} className="inline-flex items-center gap-1.5 rounded-lg bg-rose px-2.5 py-1.5 text-xs font-semibold text-white hover:opacity-90">
                    <Play className="h-3.5 w-3.5" />{lx.watch.replace("{t}", clock(active.t_start))}
                  </button>
                )}
                {active.kind === "youtube" && active.watch_url && (
                  <a href={active.watch_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs font-medium text-sky-700 hover:bg-sky-100">
                    <ExternalLink className="h-3.5 w-3.5" />{lx.onYoutube}
                  </a>
                )}
                {active.source_id && active.has_file && (
                  <button type="button" onClick={() => void openSourceFile(active)} className="inline-flex items-center gap-1.5 rounded-lg bg-ink px-2.5 py-1.5 text-xs font-semibold text-white hover:opacity-90">
                    <FileText className="h-3.5 w-3.5" />{active.slide ? lx.openSlide.replace("{p}", String(active.slide)) : active.page ? lx.openPage.replace("{p}", String(active.page)) : lx.openFile}
                  </button>
                )}
                {active.lesson_id && (
                  <Link href={`/review/${active.lesson_id}`} className="inline-flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs font-medium text-sky-700 hover:bg-sky-100">
                    <BookOpen className="h-3.5 w-3.5" />{lx.open}
                  </Link>
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
      <ProofPlayer key={playing ? `${playing.id}-${playing.t_start}` : "none"} source={playing} onClose={() => setPlaying(null)} />
    </div>
  );
}

/** The lesson video, opened at the second the proof was said, with the quote under it. */
export function ProofPlayer({ source, onClose }: { source: EvidenceSource | null; onClose: () => void }) {
  const { lang } = useI18n();
  const lx = L[lang === "hi" ? "hi" : "en"];
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const ref = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (!source) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [source, onClose]);

  useEffect(() => {
    if (!source?.video_url || source.kind === "youtube") return;
    let made: string | null = null;
    let alive = true;
    api.mediaObjectUrl(source.video_url)
      .then((u) => { made = u; if (alive) setUrl(u); else URL.revokeObjectURL(u); })
      .catch(() => alive && setFailed(true));
    return () => { alive = false; if (made) URL.revokeObjectURL(made); };
  }, [source]);

  return (
    <AnimatePresence>
      {source && (
        <motion.div className="fixed inset-0 z-[80] grid place-items-center bg-ink/60 p-4 backdrop-blur-sm" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose}>
          <motion.div initial={{ scale: 0.96, y: 10 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.96, y: 10 }} transition={{ duration: 0.22, ease: EASE }}
            className="w-full max-w-2xl overflow-hidden rounded-3xl bg-surface shadow-[var(--shadow-lift)]" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between gap-3 px-5 py-3">
              <p className="truncate text-sm font-semibold text-ink">{source.label}</p>
              <button onClick={onClose} className="grid h-8 w-8 place-items-center rounded-full hover:bg-paper-2" aria-label="Close"><X className="h-4 w-4" /></button>
            </div>
            <div className="grid aspect-video place-items-center bg-black text-sm text-white/80">
              {source.kind === "youtube" && source.embed_url ? (
                <iframe src={source.embed_url} title={source.label} className="h-full w-full" allow="autoplay; encrypted-media; picture-in-picture" allowFullScreen />
              ) : url ? (
                <video ref={ref} src={url} controls autoPlay className="h-full w-full"
                  onLoadedMetadata={() => { if (ref.current && source.t_start != null) ref.current.currentTime = source.t_start; }} />
              ) : failed ? lx.failed : <span className="inline-flex items-center gap-2"><Loader2 className="h-4 w-4 animate-spin" />{lx.loading}</span>}
            </div>
            <p className="px-5 py-4 text-sm leading-relaxed text-ink-2">
              <span className="mr-2 rounded-md bg-sky-50 px-1.5 py-0.5 font-mono text-xs text-sky-700">{source.approx ? "≈" : ""}{clock(source.t_start)}</span>“{source.quote}”
            </p>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
