"use client";

import Link from "next/link";
import { Sparkles } from "lucide-react";
import { useI18n } from "@/providers/i18n";
import { DoubtInbox } from "@/components/school/doubt-inbox";

export default function DoubtsPage() {
  const { lang } = useI18n();
  const hi = lang === "hi";
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-10 lg:py-10">
      <header className="pb-2">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-sky-700">{hi ? "इंसानी मदद" : "Human help"}</p>
        <h1 className="font-display text-5xl text-ink sm:text-6xl">{hi ? "शिक्षक से चैट" : "Teacher chat"}</h1>
        <p className="mt-2 text-ink-2">{hi ? "अपने शिक्षकों से बात करें — नोट्स, रिकॉर्ड किए वीडियो और लाइव क्लास। जो डाउट साथी हल न कर सका, वे भी यहीं आते हैं।" : "Talk to your teachers — notes, recorded videos and live classes. Doubts Saathi couldn't clear land here too."}</p>
        <Link href="/tutor" className="mt-3 inline-flex items-center gap-2 rounded-2xl border border-sky-200 bg-sky-50 px-3 py-2 text-sm text-sky-800 hover:border-sky-400">
          <Sparkles className="h-4 w-4" />{hi ? "पढ़ाई का डाउट? पहले साथी से पूछें — सबूत के साथ तुरंत जवाब" : "Study doubt? Ask Saathi first — instant answers with proof from your material"} →
        </Link>
      </header>
      <DoubtInbox mode="teacher" />
    </div>
  );
}
