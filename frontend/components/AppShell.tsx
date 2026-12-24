"use client";
/*
 * AppShell — the frame around every signed-in page: navigation (sidebar on desktop, tab bar on
 * phones), the live KPI strip with the thread running through it, and the account menu.
 */
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { MessageCircle, Briefcase, ShieldAlert, Map, ScrollText, LogOut, RotateCcw } from "lucide-react";
import { api, announceChange } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Kpis, Role } from "@/lib/types";
import { Wordmark } from "./Logo";
import { CountUp } from "./ui";

const NAV: { href: string; label: string; icon: typeof Map; roles: Role[] }[] = [
  { href: "/owner", label: "WhatsApp", icon: MessageCircle, roles: ["owner"] },
  { href: "/ca", label: "CA workspace", icon: Briefcase, roles: ["ca"] },
  { href: "/officer", label: "Risk scores", icon: ShieldAlert, roles: ["officer"] },
  { href: "/cluster", label: "Cluster", icon: Map, roles: ["owner", "ca", "officer", "dic"] },
  { href: "/ledger", label: "Evidence log", icon: ScrollText, roles: ["owner", "ca", "officer", "dic"] },
];
const ROLE_NAME: Record<Role, string> = { owner: "Unit owner", ca: "CA", officer: "GST officer", dic: "DIC officer" };

function ResetDemo() {
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  async function reset() {
    setBusy(true); setErr("");
    try { await api("/demo/reset", { method: "POST" }); announceChange(); location.reload(); }
    catch (e) { setErr((e as Error).message); setBusy(false); }
  }
  if (!confirm) return <button onClick={() => setConfirm(true)} className="mb-1 flex items-center gap-2 text-indigo hover:underline"><RotateCcw size={15} aria-hidden="true" />Reset demo data</button>;
  return (
    <div className="mb-2 rounded-lg border border-line bg-white p-2">
      <p className="mb-2 text-ink-2">Clear all cases and reload the synthetic data?</p>
      <div className="flex gap-2">
        <button onClick={reset} disabled={busy} className="rounded-md bg-indigo px-2 py-1 text-white">{busy ? "Resetting" : "Reset demo"}</button>
        <button onClick={() => setConfirm(false)} className="rounded-md px-2 py-1 text-indigo">Keep</button>
      </div>
      {err && <p className="mt-1 text-sindoor">{err}</p>}
    </div>
  );
}

function KpiStrip() {
  const [k, setK] = useState<Kpis | null>(null);
  const load = useCallback(() => { api<Kpis>("/kpis").then(setK).catch(() => {}); }, []);
  useEffect(() => {
    load();
    window.addEventListener("dhaaga:changed", load);
    return () => window.removeEventListener("dhaaga:changed", load);
  }, [load]);
  const items: [string, number | undefined][] = [
    ["Fixed before filing", k?.fixed_before_filing], ["Notices explained", k?.notices],
    ["Units suspended", k?.units_suspended], ["Karigars protected", k?.karigars_protected],
  ];
  return (
    <div className="border-b border-line bg-white">
      <div className="grid grid-cols-4 gap-x-3 px-3 py-2 sm:px-4 sm:py-3 lg:px-8">
        {items.map(([label, v]) => (
          <div key={label} className="min-w-0">
            <div className="text-xl font-bold leading-tight text-indigo sm:text-2xl"><CountUp value={v ?? 0} /></div>
            <div className="text-[11px] leading-tight text-ink-2 sm:truncate sm:text-sm">{label}</div>
          </div>
        ))}
      </div>
      <div className="h-[3px] bg-saffron" aria-hidden="true" />
    </div>
  );
}

export default function AppShell({ children }: { children: ReactNode }) {
  const { user, signOut } = useAuth();
  const path = usePathname();
  const router = useRouter();
  if (!user) return null;
  const nav = NAV.filter(n => n.roles.includes(user.role));

  return (
    <div className="flex min-h-dvh">
      <aside className="sticky top-0 hidden h-dvh w-60 flex-none flex-col border-r border-line bg-white lg:flex">
        <div className="px-5 py-5"><Wordmark /></div>
        <nav className="flex-1 px-3" aria-label="Main">
          {nav.map(n => {
            const on = path.startsWith(n.href);
            return (
              <Link key={n.href} href={n.href} aria-current={on ? "page" : undefined}
                className={`mb-1 flex items-center gap-3 rounded-lg px-3 py-2.5 text-[15px] ${on ? "bg-indigo text-white" : "text-ink hover:bg-indigo-soft"}`}>
                <n.icon size={18} aria-hidden="true" />{n.label}
              </Link>
            );
          })}
        </nav>
        <div className="border-t border-line p-4 text-sm">
          <div className="font-medium text-indigo">{user.name}</div>
          <div className="mb-3 text-ink-2">{ROLE_NAME[user.role]}{user.unit_id ? `, unit ${user.unit_id}` : ""}</div>
          {user.role !== "owner" && <ResetDemo />}
          <button onClick={() => { signOut(); router.replace("/login"); }} className="flex items-center gap-2 text-indigo hover:underline"><LogOut size={15} aria-hidden="true" />Sign out</button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col pb-16 lg:pb-0">
        <header className="flex items-center justify-between border-b border-line bg-white px-4 py-3 lg:hidden">
          <Wordmark />
          <div className="flex items-center gap-3 text-sm">
            <span className="text-right leading-tight"><span className="block font-medium text-indigo">{user.name.split(" (")[0]}</span><span className="text-ink-2">{ROLE_NAME[user.role]}</span></span>
            <button onClick={() => { signOut(); router.replace("/login"); }} aria-label="Sign out" className="rounded-lg border border-line p-2 text-indigo"><LogOut size={18} /></button>
          </div>
        </header>
        <KpiStrip />
        <main className="min-w-0 flex-1">{children}</main>
        <footer className="flex flex-wrap items-start justify-between gap-3 px-4 py-4 text-xs text-ink-2 lg:px-8">
          <span>Synthetic data only. All GSTINs starting 27DEMO are fake.</span>
          {user.role !== "owner" && <span className="text-sm lg:hidden"><ResetDemo /></span>}
        </footer>
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-20 flex border-t border-line bg-white lg:hidden" aria-label="Main">
        {nav.map(n => {
          const on = path.startsWith(n.href);
          return (
            <Link key={n.href} href={n.href} aria-current={on ? "page" : undefined}
              className={`flex flex-1 flex-col items-center gap-0.5 py-2 text-xs ${on ? "text-saffron-deep" : "text-ink-2"}`}>
              <n.icon size={20} aria-hidden="true" />{n.label}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
