"use client";

import { useI18n } from "@/providers/i18n";
import { LibraryManager } from "@/components/tutor/library-manager";

export default function LibraryPage() {
  const { lang } = useI18n();
  const hi = lang === "hi";
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-10 lg:py-10">
      <header className="pb-1">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-sky-700">{hi ? "अपनी सामग्री लाएँ" : "Bring your own material"}</p>
        <h1 className="font-display text-5xl text-ink sm:text-6xl">{hi ? "मेरी लाइब्रेरी" : "My library"}</h1>
        <p className="mt-2 max-w-3xl text-ink-2">
          {hi ? "शिक्षक का भेजा YouTube लेक्चर, कक्षा की स्लाइड, पाठ्यपुस्तक या अपने नोट्स जोड़ें। साथी उन्हें पढ़कर हर जवाब और हर टेस्ट की समीक्षा में सटीक जगह बताएगा।"
            : "Add the YouTube lecture your teacher shared, the class slides, your textbook or your own notes. Saathi reads them and cites the exact place in every answer and every test review."}
        </p>
      </header>
      <LibraryManager />
    </div>
  );
}
