"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { ChevronDown, FileUp, Loader2, MessageCircleQuestion, Search, Trash2, Upload } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/core/api";
import type { EvidenceResult, LibraryKind, LibrarySource } from "@/core/types";
import { useI18n } from "@/providers/i18n";
import { Card, Input, Skeleton, Textarea } from "@/components/ui/primitives";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { clock } from "@/components/learning/proof";
import { StudyPath } from "@/components/learning/study-path";
import { cn, EASE } from "@/lib/utils";
import { SOURCE_ICON, SOURCE_TONE } from "./tutor-workspace";

const L = {
  en: {
    add: "Add a source", youtube: "YouTube video", slides: "Class slides", textbook: "Textbook", notes: "Notes",
    ytUrl: "YouTube link", ytTitle: "Title (optional)", transcript: "Transcript", transcriptHint: "Saathi tries to fetch it. If it can't, open the video on YouTube → '…more' → 'Show transcript', copy everything and paste it here.",
    pasteToggle: "Paste the transcript myself", addVideo: "Add video", fileHint: "PDF, PPTX, DOCX, TXT or MD · up to 25 MB",
    choose: "Choose a file", titleOpt: "Title (optional)", upload: "Add to library", typeNotes: "…or type / paste notes",
    notesTitle: "Title", notesBody: "Use '# Heading' lines so Saathi can cite the section.", addNotes: "Save notes",
    mine: "Your sources", empty: "Nothing here yet. Add the YouTube lecture your teacher shared, the class slides or your textbook — Saathi will cite them by the second, slide and page.",
    ask: "Ask about this", preview: "What Saathi read", hidePreview: "Hide", remove: "Remove", removeQ: "Remove this source?",
    removeBody: "Saathi will stop citing it. Your past answers keep their text.", passages: "{n} citable passages",
    pages: "{n} pages", slidesN: "{n} slides", duration: "{t} long", sections: "{n} sections", fetched: "transcript fetched", pasted: "transcript pasted",
    test: "Check where your material covers a question", testPh: "e.g. What is inertia?", find: "Find", nothing: "Your material doesn't cover this yet.",
    added: "Added — Saathi can now cite it.", why: "Why add your own material?",
    why1: "Answers in your teacher's words, from the book your exam is based on.",
    why2: "Every answer and every wrong test answer links to the exact second, slide or page.",
    why3: "Nothing leaves your account: sources are private to you.",
  },
  hi: {
    add: "स्रोत जोड़ें", youtube: "YouTube वीडियो", slides: "कक्षा की स्लाइड", textbook: "पाठ्यपुस्तक", notes: "नोट्स",
    ytUrl: "YouTube लिंक", ytTitle: "शीर्षक (वैकल्पिक)", transcript: "ट्रांसक्रिप्ट", transcriptHint: "साथी इसे खुद लाने की कोशिश करता है। न मिले तो YouTube पर वीडियो खोलें → '…more' → 'Show transcript', सब कॉपी करें और यहाँ चिपकाएँ।",
    pasteToggle: "ट्रांसक्रिप्ट खुद चिपकाएँ", addVideo: "वीडियो जोड़ें", fileHint: "PDF, PPTX, DOCX, TXT या MD · 25 MB तक",
    choose: "फ़ाइल चुनें", titleOpt: "शीर्षक (वैकल्पिक)", upload: "लाइब्रेरी में जोड़ें", typeNotes: "…या नोट्स लिखें / चिपकाएँ",
    notesTitle: "शीर्षक", notesBody: "'# शीर्षक' वाली पंक्तियाँ लिखें ताकि साथी अनुभाग बता सके।", addNotes: "नोट्स सहेजें",
    mine: "आपके स्रोत", empty: "अभी कुछ नहीं। शिक्षक का भेजा YouTube लेक्चर, कक्षा की स्लाइड या किताब जोड़ें — साथी सेकंड, स्लाइड और पृष्ठ के साथ हवाला देगा।",
    ask: "इसके बारे में पूछें", preview: "साथी ने क्या पढ़ा", hidePreview: "छिपाएँ", remove: "हटाएँ", removeQ: "यह स्रोत हटाएँ?",
    removeBody: "साथी इसका हवाला देना बंद कर देगा। पुराने जवाब वैसे ही रहेंगे।", passages: "{n} अंश",
    pages: "{n} पृष्ठ", slidesN: "{n} स्लाइड", duration: "{t} लंबा", sections: "{n} अनुभाग", fetched: "ट्रांसक्रिप्ट लाया गया", pasted: "ट्रांसक्रिप्ट चिपकाया",
    test: "देखें आपकी सामग्री किसी सवाल को कहाँ कवर करती है", testPh: "जैसे: जड़त्व क्या है?", find: "खोजें", nothing: "आपकी सामग्री में यह अभी नहीं है।",
    added: "जुड़ गया — अब साथी इसका हवाला दे सकता है।", why: "अपनी सामग्री क्यों जोड़ें?",
    why1: "जवाब आपके शिक्षक के शब्दों में, उसी किताब से जिस पर परीक्षा है।",
    why2: "हर जवाब और हर गलत टेस्ट उत्तर सटीक सेकंड, स्लाइड या पृष्ठ से जुड़ता है।",
    why3: "कुछ भी बाहर नहीं जाता: स्रोत सिर्फ़ आपके हैं।",
  },
};
type Lx = (typeof L)["en"];

export function LibraryManager() {
  const { lang } = useI18n();
  const lx = L[lang === "hi" ? "hi" : "en"];
  const lib = useQuery({ queryKey: ["library"], queryFn: api.library });
  const qc = useQueryClient();
  const refresh = () => { void qc.invalidateQueries({ queryKey: ["library"] }); };
  const sources = lib.data?.sources ?? [];

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_380px]">
      <div className="space-y-4 lg:order-2">
        <AddSource lx={lx} onAdded={() => { refresh(); toast.success(lx.added); }} />
        <Card className="p-4">
          <p className="text-sm font-semibold text-ink">{lx.why}</p>
          <ul className="mt-2 space-y-1.5 text-xs leading-relaxed text-ink-2">
            {[lx.why1, lx.why2, lx.why3].map((w) => <li key={w} className="flex gap-2"><span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-sky-500" />{w}</li>)}
          </ul>
        </Card>
      </div>
      <div className="min-w-0 space-y-4">
        <QuickFind lx={lx} />
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-ink-3">{lx.mine} {lib.data && <span className="font-normal">· {sources.length}/{lib.data.max}</span>}</h2>
          {lib.data && (
            <div className="flex gap-1.5">
              {(Object.keys(SOURCE_ICON) as LibraryKind[]).map((k) => {
                const Icon = SOURCE_ICON[k];
                return <span key={k} className="inline-flex items-center gap-1 rounded-full bg-paper-2 px-2 py-0.5 text-[0.7rem] text-ink-2"><Icon className="h-3 w-3" />{lib.data.counts[k] ?? 0}</span>;
              })}
            </div>
          )}
        </div>
        {lib.isLoading && <div className="grid gap-3 sm:grid-cols-2">{Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-36 rounded-2xl" />)}</div>}
        {!lib.isLoading && sources.length === 0 && <Card className="p-6 text-center text-sm text-ink-3">{lx.empty}</Card>}
        <div className="grid gap-3 sm:grid-cols-2">
          {sources.map((s) => <SourceCard key={s.id} s={s} lx={lx} onRemoved={refresh} />)}
        </div>
      </div>
    </div>
  );
}

function AddSource({ lx, onAdded }: { lx: Lx; onAdded: () => void }) {
  const [tab, setTab] = useState<LibraryKind>("youtube");
  const [busy, setBusy] = useState(false);
  const [url, setUrl] = useState("");
  const [title, setTitle] = useState("");
  const [transcript, setTranscript] = useState("");
  const [paste, setPaste] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [notes, setNotes] = useState("");
  const reset = () => { setUrl(""); setTitle(""); setTranscript(""); setFile(null); setNotes(""); setPaste(false); };

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    try { await fn(); reset(); onAdded(); }
    catch (e) {
      const msg = (e as Error).message;
      toast.error(msg);
      if (tab === "youtube" && /transcript/i.test(msg)) setPaste(true);
    } finally { setBusy(false); }
  };
  const tabs: LibraryKind[] = ["youtube", "slides", "textbook", "notes"];

  return (
    <Card className="p-4">
      <p className="text-sm font-semibold text-ink">{lx.add}</p>
      <div className="mt-2 grid grid-cols-4 gap-1 rounded-2xl bg-paper-2 p-1">
        {tabs.map((k) => {
          const Icon = SOURCE_ICON[k];
          return (
            <button key={k} type="button" onClick={() => { setTab(k); setFile(null); }}
              className={cn("flex flex-col items-center gap-1 rounded-xl px-1 py-2 text-[0.7rem] font-medium", tab === k ? "bg-surface text-ink shadow-[var(--shadow-soft)]" : "text-ink-3")}>
              <Icon className="h-4 w-4" />{lx[k]}
            </button>
          );
        })}
      </div>
      <div className="mt-3 space-y-2.5">
        {tab === "youtube" ? (
          <form className="space-y-2.5" onSubmit={(e) => { e.preventDefault(); void run(() => api.addYouTube({ url, title, transcript })); }}>
            <Input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://www.youtube.com/watch?v=…" aria-label={lx.ytUrl} required />
            <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder={lx.ytTitle} maxLength={300} />
            <button type="button" onClick={() => setPaste((v) => !v)} className="inline-flex items-center gap-1 text-xs font-medium text-sky-700">
              <ChevronDown className={cn("h-3.5 w-3.5 transition-transform", paste && "rotate-180")} />{lx.pasteToggle}
            </button>
            {paste && (
              <div>
                <Textarea value={transcript} onChange={(e) => setTranscript(e.target.value)} placeholder={"0:00\nToday we study…\n0:14\nThe first law says…"} className="min-h-32 font-mono text-xs" />
                <p className="mt-1 text-[0.7rem] leading-relaxed text-ink-3">{lx.transcriptHint}</p>
              </div>
            )}
            <SubmitBtn busy={busy} label={lx.addVideo} disabled={!url.trim()} />
          </form>
        ) : (
          <form className="space-y-2.5" onSubmit={(e) => {
            e.preventDefault();
            if (file) void run(() => api.addLibraryFile(file, tab, title));
            else if (tab === "notes" && notes.trim()) void run(() => api.addNotes({ title: title || "My notes", text: notes }));
          }}>
            <label className="flex cursor-pointer items-center gap-2.5 rounded-2xl border border-dashed border-line-2 px-3 py-4 text-sm text-ink-2 hover:border-sky-300">
              <FileUp className="h-5 w-5 text-sky-700" />
              <span className="min-w-0 flex-1"><span className="block truncate font-medium text-ink">{file ? file.name : lx.choose}</span><span className="text-xs text-ink-3">{lx.fileHint}</span></span>
              <input type="file" className="hidden" accept={tab === "slides" ? ".pptx,.pdf" : ".pdf,.docx,.txt,.md,.pptx"} onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            </label>
            <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder={tab === "notes" && !file ? lx.notesTitle : lx.titleOpt} maxLength={300} />
            {tab === "notes" && !file && (
              <div>
                <p className="mb-1 text-xs text-ink-3">{lx.typeNotes}</p>
                <Textarea value={notes} onChange={(e) => setNotes(e.target.value)} placeholder={"# Momentum\nMomentum is mass times velocity…"} className="min-h-28" />
                <p className="mt-1 text-[0.7rem] text-ink-3">{lx.notesBody}</p>
              </div>
            )}
            <SubmitBtn busy={busy} label={tab === "notes" && !file ? lx.addNotes : lx.upload} disabled={!file && !(tab === "notes" && notes.trim().length >= 20)} />
          </form>
        )}
      </div>
    </Card>
  );
}

function SubmitBtn({ busy, label, disabled }: { busy: boolean; label: string; disabled?: boolean }) {
  return (
    <button type="submit" disabled={busy || disabled} className="inline-flex h-10 w-full items-center justify-center gap-2 rounded-xl bg-sky-600 text-sm font-semibold text-white hover:bg-sky-700 disabled:opacity-50">
      {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}{label}
    </button>
  );
}

function SourceCard({ s, lx, onRemoved }: { s: LibrarySource; lx: Lx; onRemoved: () => void }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const detail = useQuery({ queryKey: ["library-source", s.id], queryFn: () => api.librarySource(s.id), enabled: open });
  const Icon = SOURCE_ICON[s.kind];
  const facts = [
    s.meta.duration_sec ? lx.duration.replace("{t}", clock(s.meta.duration_sec)) : null,
    s.meta.pages ? lx.pages.replace("{n}", String(s.meta.pages)) : null,
    s.meta.slides ? lx.slidesN.replace("{n}", String(s.meta.slides)) : null,
    s.meta.sections ? lx.sections.replace("{n}", String(s.meta.sections)) : null,
    lx.passages.replace("{n}", String(s.passages)),
    s.meta.transcript ? lx[s.meta.transcript] : null,
  ].filter(Boolean);
  return (
    <motion.div layout initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25, ease: EASE }}>
      <Card className="flex h-full flex-col p-4">
        <div className="flex items-start gap-3">
          {s.kind === "youtube" && s.video_id ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={`https://i.ytimg.com/vi/${s.video_id}/mqdefault.jpg`} alt="" className="h-14 w-24 shrink-0 rounded-lg bg-paper-2 object-cover" />
          ) : (
            <span className={cn("grid h-12 w-12 shrink-0 place-items-center rounded-xl text-white", SOURCE_TONE[s.kind])}><Icon className="h-5 w-5" /></span>
          )}
          <div className="min-w-0 flex-1">
            <p className="text-[0.68rem] font-semibold uppercase tracking-wider text-ink-3">{lx[s.kind]}</p>
            <p className="line-clamp-2 text-sm font-medium text-ink" title={s.title}>{s.title}</p>
          </div>
        </div>
        <p className="mt-2 text-xs text-ink-3">{facts.join(" · ")}</p>
        {s.sections.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1">
            {s.sections.slice(0, 4).map((x) => <span key={x} className="max-w-full truncate rounded-md bg-paper-2 px-1.5 py-0.5 text-[0.68rem] text-ink-2">§ {x}</span>)}
          </div>
        )}
        <div className="mt-auto flex flex-wrap items-center gap-1.5 pt-3">
          <button onClick={() => router.push(`/tutor?source=${s.id}`)} className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-sky-700">
            <MessageCircleQuestion className="h-3.5 w-3.5" />{lx.ask}
          </button>
          <button onClick={() => setOpen((v) => !v)} className="rounded-lg px-2 py-1.5 text-xs font-medium text-sky-700 hover:bg-sky-50">{open ? lx.hidePreview : lx.preview}</button>
          <button onClick={() => setConfirm(true)} className="ml-auto grid h-7 w-7 place-items-center rounded-lg text-ink-3 hover:bg-rose-100 hover:text-rose" aria-label={lx.remove}><Trash2 className="h-3.5 w-3.5" /></button>
        </div>
        <AnimatePresence initial={false}>
          {open && (
            <motion.ol initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="mt-2 max-h-64 space-y-1.5 overflow-y-auto pr-1">
              {detail.isLoading && <Skeleton className="h-10 w-full rounded-lg" />}
              {detail.data?.items?.slice(0, 60).map((p, i) => (
                <li key={i} className="rounded-lg bg-paper-2/60 p-2 text-xs leading-relaxed text-ink-2">
                  <span className="mr-1.5 rounded bg-surface px-1 font-mono text-[0.65rem] text-sky-700">
                    {p.t_start != null ? clock(p.t_start) : p.slide ? `slide ${p.slide}` : p.page ? `p. ${p.page}` : "§"}
                  </span>
                  {p.section && <span className="font-semibold text-ink">{p.section} · </span>}{p.text.slice(0, 220)}{p.text.length > 220 ? "…" : ""}
                </li>
              ))}
            </motion.ol>
          )}
        </AnimatePresence>
      </Card>
      <ConfirmDialog open={confirm} title={lx.removeQ} body={lx.removeBody} confirmLabel={lx.remove} onClose={() => setConfirm(false)}
        onConfirm={async () => { await api.deleteLibrarySource(s.id); setConfirm(false); onRemoved(); }} />
    </motion.div>
  );
}

function QuickFind({ lx }: { lx: Lx }) {
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<EvidenceResult | null>(null);
  const go = async () => {
    if (q.trim().length < 2) return;
    setBusy(true);
    try { setRes(await api.librarySearch(q.trim())); } catch (e) { toast.error((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <Card className="p-4">
      <p className="text-sm font-semibold text-ink">{lx.test}</p>
      <form className="mt-2 flex gap-2" onSubmit={(e) => { e.preventDefault(); void go(); }}>
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={lx.testPh} className="h-10" />
        <button type="submit" disabled={busy || q.trim().length < 2} className="inline-flex h-10 shrink-0 items-center gap-1.5 rounded-xl bg-ink px-3 text-sm font-semibold text-white disabled:opacity-50">
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}{lx.find}
        </button>
      </form>
      {res && (res.sources.length ? <StudyPath sources={res.sources} className="mt-3" /> : <p className="mt-3 text-sm text-ink-3">{lx.nothing}</p>)}
    </Card>
  );
}
