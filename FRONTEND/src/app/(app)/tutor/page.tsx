"use client";

import { useI18n } from "@/providers/i18n";
import { TutorWorkspace } from "@/components/tutor/tutor-workspace";

export default function TutorPage() {
  const { lang } = useI18n();
  const hi = lang === "hi";
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-10 lg:py-10">
      <header className="pb-1">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-sky-700">{hi ? "AI ट्यूटर" : "AI tutor"}</p>
        <h1 className="font-display text-5xl text-ink sm:text-6xl">{hi ? "साथी से पूछें" : "Ask Saathi"}</h1>
        <p className="mt-2 max-w-3xl text-ink-2">
          {hi ? "आपके डाउट, आपकी अपनी सामग्री से हल — हर वाक्य के साथ सबूत: वीडियो का सेकंड, स्लाइड नंबर, किताब का पृष्ठ।"
            : "Your doubts, cleared from your own material — with proof on every sentence: the second of the video, the slide, the page of the book."}
        </p>
      </header>
      <TutorWorkspace />
    </div>
  );
}
