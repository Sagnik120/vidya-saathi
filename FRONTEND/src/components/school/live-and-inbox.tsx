"use client";

/**
 * The teacher's live views: classrooms in progress and the mentor inbox
 * (lessons the AI could not get unstuck). The server limits both to the
 * teacher's own students.
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { AlertTriangle, Clock, Mail, MailX, Radio } from "lucide-react";
import { api } from "@/core/api";
import type { MessageKey } from "@/core/i18n";
import { useI18n } from "@/providers/i18n";
import { Badge, Card, Skeleton } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";

function Loading() { return <div className="grid gap-4 md:grid-cols-3">{Array.from({ length: 3 }, (_, i) => <Skeleton key={i} className="h-32 rounded-[var(--radius)]" />)}</div>; }

export function LiveClassrooms() {
  const { t, n } = useI18n();
  const q = useQuery({ queryKey: ["admin", "live"], queryFn: api.admin.live, refetchInterval: 5000 });
  if (!q.data) return <Loading />;
  if (!q.data.sessions.length) return <Card className="grid place-items-center px-6 py-16 text-center text-ink-3"><Radio className="h-8 w-8" /><p className="mt-3">{t("admin.noLive")}</p></Card>;
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      <AnimatePresence>
        {q.data.sessions.map((s) => (
          <motion.div key={s.lesson_id} layout initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.96 }}>
            <Card className="relative overflow-hidden p-5">
              <span className="absolute right-4 top-4 flex items-center gap-1.5 text-xs font-semibold text-sage"><span className="h-2 w-2 animate-pulse rounded-full bg-sage" />{s.fsm_state}</span>
              <p className="pr-20 font-medium text-ink">{s.learner}</p>
              <p className="mt-0.5 truncate text-sm text-ink-2">{s.title}</p>
              {s.concept && <Badge tone="sky" className="mt-3">{s.concept}</Badge>}
              <div className="mt-4 h-1.5 overflow-hidden rounded-full bg-paper-3"><motion.div className="h-full bg-sky-600" animate={{ width: `${s.progress_pct}%` }} /></div>
              <p className="mt-2 text-xs text-ink-3">{t("admin.connectedFor", { n: n(Math.round(s.connected_for_sec / 60)) })}</p>
            </Card>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}

export function MentorInbox() {
  const { t, n } = useI18n();
  const [status, setStatus] = useState<string>("open");
  const q = useQuery({ queryKey: ["admin", "esc", status], queryFn: () => api.admin.escalations(status === "all" ? undefined : status), refetchInterval: 10000 });
  const statuses = ["open", "continued", "resolved", "all"];
  return (
    <div>
      <div className="flex flex-wrap gap-2">
        {statuses.map((s) => (
          <button key={s} onClick={() => setStatus(s)} className={cn("rounded-full border px-3 py-1 text-sm", status === s ? "border-ink bg-ink text-white" : "border-line bg-surface text-ink-2")}>
            {s === "all" ? t("admin.all") : t(`admin.esc.${s}` as MessageKey)}{q.data?.counts?.[s] != null && q.data.counts[s] > 0 && <span className="ml-1.5 opacity-70">{n(q.data.counts[s])}</span>}
          </button>
        ))}
      </div>
      {!q.data ? <div className="mt-4"><Loading /></div> : q.data.escalations.length === 0 ? (
        <Card className="mt-4 px-6 py-14 text-center text-ink-3">{t("admin.noEsc")}</Card>
      ) : (
        <div className="mt-4 space-y-3">
          {q.data.escalations.map((e) => (
            <Card key={e.id} className={cn("p-5", e.needs_mentor && "border-marigold-200")}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-medium text-ink">{e.learner} <span className="text-sm font-normal text-ink-3">· {e.learner_email}</span></p>
                  <p className="text-sm text-ink-2">{e.lesson_title} → <span className="font-medium">{e.concept}</span></p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={e.needs_mentor ? "marigold" : e.status === "resolved" ? "sage" : "neutral"} dot>{t(`admin.esc.${e.needs_mentor ? "open" : e.status}` as MessageKey)}</Badge>
                  {e.learner_moved_on && e.needs_mentor && <Badge tone="neutral">{t("admin.movedOn")}</Badge>}
                  <Badge tone={e.mentor_notified ? "sky" : "rose"}>{e.mentor_notified ? <Mail className="h-3 w-3" /> : <MailX className="h-3 w-3" />}{t(e.mentor_notified ? "admin.mentorEmailed" : "admin.noMentor")}</Badge>
                </div>
              </div>
              <div className="mt-3 flex flex-wrap gap-4 text-xs text-ink-3">
                <span className="flex items-center gap-1"><AlertTriangle className="h-3.5 w-3.5 text-rose" />{t("admin.wrongAnswers", { n: n(e.wrong_answers) })}</span>
                <span className="flex items-center gap-1"><Clock className="h-3.5 w-3.5" />{t("admin.minutesOpen", { n: n(Math.round(e.minutes_open)) })}</span>
              </div>
              {e.last_question && (
                <div className="mt-3 rounded-2xl bg-paper-2 p-3 text-sm">
                  <p className="text-ink">{e.last_question}</p>
                  {e.last_answer && <p className="mt-1 text-ink-2"><span className="text-ink-3">{t("admin.lastAnswer")}: </span>{e.last_answer}</p>}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
