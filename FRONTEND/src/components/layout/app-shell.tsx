"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { motion } from "motion/react";
import { useEffect } from "react";
import { BookOpen, ClipboardList, FlaskConical, Gauge, Home, Library, LogOut, Map as MapIcon, MessageCircleQuestion, Plus, Route, Search, Shield, Sparkles, UserRound } from "lucide-react";
import { Logo } from "@/components/brand/logo";
import { Avatar } from "@/components/brand/avatar";
import { LanguageToggle } from "./language-toggle";
import { NotificationBell } from "./notification-bell";
import { CommandPalette, useCommandPalette } from "./command-palette";
import { useAuth } from "@/providers/auth";
import { useI18n } from "@/providers/i18n";
import type { MessageKey } from "@/core/i18n";
import { cn } from "@/lib/utils";
import { ADMIN_TABS, LEARNER_ONLY, TEACHER_TABS, isStaff, portalFor } from "@/lib/staff";

const NAV: Array<{ href: string; key: MessageKey; icon: React.ReactNode }> = [
  { href: "/dashboard", key: "nav.dashboard", icon: <Home className="h-[18px] w-[18px]" /> },
  { href: "/new", key: "nav.newLesson", icon: <Plus className="h-[18px] w-[18px]" /> },
  { href: "/path", key: "nav.path", icon: <Route className="h-[18px] w-[18px]" /> },
  { href: "/map", key: "nav.map", icon: <MapIcon className="h-[18px] w-[18px]" /> },
  { href: "/lab", key: "nav.lab", icon: <FlaskConical className="h-[18px] w-[18px]" /> },
  { href: "/tests", key: "nav.tests", icon: <ClipboardList className="h-[18px] w-[18px]" /> },
  { href: "/tutor", key: "nav.tutor", icon: <Sparkles className="h-[18px] w-[18px]" /> },
  { href: "/library", key: "nav.library", icon: <Library className="h-[18px] w-[18px]" /> },
  { href: "/doubts", key: "nav.doubts", icon: <MessageCircleQuestion className="h-[18px] w-[18px]" /> },
  { href: "/lessons", key: "nav.lessons", icon: <BookOpen className="h-[18px] w-[18px]" /> },
  { href: "/progress", key: "nav.progress", icon: <Gauge className="h-[18px] w-[18px]" /> },
  { href: "/profile", key: "nav.profile", icon: <UserRound className="h-[18px] w-[18px]" /> },
];

// Desktop sidebar for learners: grouped so all of it fits on one screen, no scrolling.
const GROUPS: Array<{ en: string; hi: string; hrefs: string[] }> = [
  { en: "Learn", hi: "सीखें", hrefs: ["/dashboard", "/new", "/path", "/map", "/lessons", "/progress"] },
  { en: "Get help", hi: "मदद", hrefs: ["/tutor", "/library", "/doubts"] },
  { en: "Practice", hi: "अभ्यास", hrefs: ["/tests", "/lab"] },
];
const TIGHT = "[@media(max-height:820px)]:py-1.5 [@media(max-height:720px)]:py-1";

/** Signed-out visitors go to login, which sends them back here afterwards. */
export function useRequireAuth() {
  const { ready, signedIn } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (ready && !signedIn) {
      const here = window.location.pathname + window.location.search;
      router.replace(`/login?next=${encodeURIComponent(here)}`);
    }
  }, [ready, signedIn, router]);
  return ready && signedIn;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const allowed = useRequireAuth();
  const { user, signOut } = useAuth();
  const { t, lang } = useI18n();
  const pathname = usePathname();
  const params = useSearchParams();
  const router = useRouter();
  const palette = useCommandPalette();
  const staff = isStaff(user);
  const teacher = user?.role === "teacher";
  const base = teacher ? "/teacher" : "/admin";
  const tab = params.get("tab") || (teacher ? "home" : "overview");
  // Staff get their own portal navigation; learners get the learning app.
  const nav: Array<{ href: string; key: MessageKey; icon: React.ReactNode }> = staff
    ? [...(teacher ? TEACHER_TABS : ADMIN_TABS).map((x) => ({ href: `${base}?tab=${x.v}`, key: x.k, icon: x.icon })), NAV[NAV.length - 1]]
    : NAV;
  const isActive = (href: string) => {
    if (href.startsWith(`${base}?`)) return pathname === base && href.endsWith(`tab=${tab}`);
    return pathname === href || pathname.startsWith(`${href}/`);
  };
  // Each role has its own home: learners never see a desk, teachers never see the admin portal.
  const misplaced = (staff && LEARNER_ONLY.some((p) => pathname === p || pathname.startsWith(`${p}/`)))
    || (!!user && pathname === "/admin" && user.role !== "admin")
    || (!!user && pathname === "/teacher" && user.role !== "teacher");
  useEffect(() => { if (misplaced) router.replace(portalFor(user)); }, [misplaced, router, user]);

  if (!allowed || misplaced) {
    return <div className="grid min-h-dvh place-items-center"><div className="skeleton h-10 w-40" /></div>;
  }

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[264px_1fr]">
      {/* desktop sidebar */}
      <aside className="sticky top-0 hidden h-dvh flex-col overflow-hidden border-r border-line bg-paper px-4 py-4 lg:flex">
        <div className="flex shrink-0 items-center justify-between gap-2 px-2">
          <Link href={portalFor(user)}><Logo size={32} /></Link>
          <NotificationBell />
        </div>
        {staff && <span className="mx-2 mt-3 inline-flex w-fit items-center gap-1.5 rounded-full bg-ink px-2.5 py-0.5 text-[0.7rem] font-semibold text-white"><Shield className="h-3 w-3" />{t(user?.role === "admin" ? "staff.admin" : "staff.teacher")}</span>}
        <button
          onClick={() => palette.setOpen(true)}
          className="mt-4 flex shrink-0 items-center gap-2 rounded-2xl border border-line bg-surface px-3 py-2 text-sm text-ink-3 shadow-[var(--shadow-soft)] transition-colors hover:text-ink [@media(max-height:720px)]:mt-3"
        >
          <Search className="h-4 w-4" />
          <span className="flex-1 text-left">{t("nav.command")}</span>
          <kbd className="rounded-md border border-line bg-paper-2 px-1.5 text-[0.68rem]">⌘K</kbd>
        </button>
        <nav className="no-scrollbar mt-3 flex min-h-0 flex-1 flex-col gap-0.5 overflow-y-auto">
          {(staff ? [{ en: "", hi: "", hrefs: nav.map((n) => n.href) }] : GROUPS).map((g) => [
            g.en ? <p key={`g-${g.en}`} className="mt-2 px-3 pb-0.5 text-[0.62rem] font-semibold uppercase tracking-[0.16em] text-ink-3 first:mt-0 [@media(max-height:720px)]:mt-1">{lang === "hi" ? g.hi : g.en}</p> : null,
            ...nav.filter((n) => g.hrefs.includes(n.href)).map((item) => {
            const active = isActive(item.href);
            return (
              <Link key={item.href} href={item.href} className={cn("relative flex items-center gap-3 rounded-2xl px-3 py-2 text-[0.92rem] transition-colors", TIGHT, active ? "text-ink" : "text-ink-2 hover:text-ink")}>
                {active && (
                  <motion.span layoutId="nav-pill" className="absolute inset-0 rounded-2xl border border-line bg-surface shadow-[var(--shadow-soft)]" transition={{ type: "spring", stiffness: 420, damping: 34 }}>
                    <span className="absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-r-full bg-sky-600" />
                  </motion.span>
                )}
                <span className={cn("relative", active ? "text-sky-600" : "text-ink-3")}>{item.icon}</span>
                <span className="relative">{t(item.key)}</span>
              </Link>
            );
          })])}
        </nav>
        <div className="mt-3 shrink-0 space-y-2">
          <LanguageToggle className="w-fit" />
          <div className="flex items-center gap-2.5 rounded-2xl border border-line bg-surface p-2">
            <Link href="/profile" className="flex min-w-0 flex-1 items-center gap-2.5 rounded-xl hover:opacity-80" title={t("nav.profile")}>
              <Avatar user={user} size={34} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium">{user?.full_name}</p>
                <p className="truncate text-xs text-ink-3">{user?.email}</p>
              </div>
            </Link>
            <button onClick={() => void signOut()} className="grid h-8 w-8 place-items-center rounded-xl text-ink-3 hover:bg-paper-2 hover:text-rose" aria-label={t("nav.signOut")} title={t("nav.signOut")}>
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* mobile top bar */}
      <header className="sticky top-0 z-40 flex items-center justify-between border-b border-line bg-paper/85 px-4 py-3 backdrop-blur lg:hidden">
        <Link href={portalFor(user)}><Logo size={28} withWord={false} /></Link>
        <div className="flex items-center gap-2">
          <NotificationBell align="right" />
          <button onClick={() => palette.setOpen(true)} className="grid h-9 w-9 place-items-center rounded-xl border border-line bg-surface" aria-label={t("nav.command")}><Search className="h-4 w-4" /></button>
          <LanguageToggle />
          <Link href="/profile"><Avatar user={user} size={34} /></Link>
        </div>
      </header>

      {/* bottom room so floating buttons (Mor) never sit on top of the last bit of a page */}
      <main className="min-w-0 pb-28 lg:pb-24">{children}</main>

      {/* mobile tab bar with a raised "new lesson" button */}
      <nav className="fixed inset-x-3 bottom-3 z-40 flex items-center justify-around rounded-3xl border border-line bg-surface/95 px-2 py-2 shadow-[var(--shadow-lift)] backdrop-blur lg:hidden">
        {(staff ? nav.filter((n) => n.href !== "/profile").slice(0, 5) : nav.filter((n) => !["/profile", "/lab", "/lessons", "/progress", "/map", "/library", "/path"].includes(n.href))).map((item) =>
          item.href === "/new" ? (
            <Link key={item.href} href={item.href} aria-label={t(item.key)} className="-mt-8 grid h-14 w-14 place-items-center rounded-2xl bg-sky-600 text-white shadow-[0_10px_24px_-8px_rgb(59_102_174/0.8)]">
              <Plus className="h-6 w-6" />
            </Link>
          ) : (
            <Link key={item.href} href={item.href} className={cn("relative flex flex-col items-center gap-0.5 rounded-2xl px-3 py-1.5 text-[0.68rem]", isActive(item.href) ? "text-sky-700" : "text-ink-3")}>
              {isActive(item.href) && <motion.span layoutId="tab-pill" className="absolute inset-0 rounded-2xl bg-sky-50" />}
              <span className="relative">{item.icon}</span>
              <span className="relative max-w-16 truncate">{t(item.key)}</span>
            </Link>
          )
        )}
      </nav>

      <CommandPalette open={palette.open} onClose={() => palette.setOpen(false)} />
    </div>
  );
}
