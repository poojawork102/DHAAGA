"use client";
/* Evidence log: every AI step and human decision, newest first, chained by hash. Verify checks the whole chain. */
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { ShieldCheck, ShieldX, User, Cpu, Lock } from "lucide-react";
import { api, when } from "@/lib/api";
import { useRequireRole } from "@/lib/auth";
import type { LedgerEntry } from "@/lib/types";
import { Btn, Notice, Shuttle } from "@/components/ui";

const ACTION: Record<string, string> = {
  "ai:T1": "Read the bill", "ai:T2": "Checked GSTR-1, 3B and 2B", "ai:T3": "Checked the supplier", "ai:T4": "Drafted the fix",
  "ai:T5": "Explained the notice", "ai:T6": "Drafted the reply", "approve:T4": "Approved the fix", "reject:T4": "Said not now to the fix",
  "approve:T6": "Signed and filed the reply", "reject:T6": "Rejected the reply", "edit:T6": "Edited the reply", seed: "Loaded the synthetic data",
  sign_in: "Signed in", "ai:assist": "Answered the owner's question",
  "security:ALLOW": "Privacy check: allowed", "security:SANITISE": "Privacy check: sent with identifiers hidden",
  "security:BLOCK": "Privacy check: stopped", "security:HUMAN_REVIEW": "Privacy check: sent to a person",
};
const label = (a: string) => ACTION[a] || a;

export default function LedgerPage() {
  const user = useRequireRole();
  const [rows, setRows] = useState<LedgerEntry[] | null>(null);
  const [check, setCheck] = useState<{ ok: boolean; entries: number; broken_at: number | null } | null>(null);
  const [checking, setChecking] = useState(false);
  const [err, setErr] = useState("");
  const seen = useRef<Set<number>>(new Set());
  const first = useRef(true);

  const load = useCallback(async () => {
    try { const r = await api<LedgerEntry[]>("/ledger?limit=200"); setRows(r); } catch (e) { setErr((e as Error).message); }
  }, []);
  useEffect(() => { if (user) load(); }, [user, load]);
  useEffect(() => {
    const f = () => load();
    window.addEventListener("dhaaga:changed", f);
    return () => window.removeEventListener("dhaaga:changed", f);
  }, [load]);
  useEffect(() => { if (rows && first.current) { rows.forEach(r => seen.current.add(r.entry_id)); first.current = false; } }, [rows]);

  async function verify() {
    setChecking(true); setErr("");
    try { setCheck(await api("/ledger/verify")); } catch (e) { setErr((e as Error).message); } finally { setChecking(false); }
  }

  if (!user) return null;
  return (
    <div className="px-4 py-5 lg:px-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold text-indigo">Evidence log</h1>
          <p className="text-ink-2">Every AI step and every human decision. Each row holds the fingerprint of the row before it, so changing history breaks the chain.</p>
          {user.role !== "officer" && <p className="text-sm text-ink-2">You see the rows about your own cases. The chain check still covers every row.</p>}
        </div>
        <Btn kind="primary" onClick={verify} busy={checking}>Check the chain</Btn>
      </div>
      <div className="mt-3" aria-live="polite">
        {check && (check.ok
          ? <Notice kind="ok"><span className="inline-flex items-center gap-2"><ShieldCheck size={18} aria-hidden="true" />All {check.entries} entries check out. Nothing has been changed.</span></Notice>
          : <Notice kind="error"><span className="inline-flex items-center gap-2"><ShieldX size={18} aria-hidden="true" />The chain breaks at entry {check.broken_at}. Someone changed the history there.</span></Notice>)}
        {err && <Notice kind="error">{err}</Notice>}
      </div>
      {!rows ? <div className="mt-4"><Shuttle label="Loading the log" /></div> : rows.length === 0 ? <div className="mt-4"><Notice>Nothing here yet. Rows appear when one of your cases moves.</Notice></div> : (
        <ol className="mt-4 rounded-xl border border-line bg-white">
          {rows.map(r => {
            const sec = r.action.startsWith("security:");
            const ai = r.actor.startsWith("ai:") || r.actor === "system";
            const broken = check && !check.ok && check.broken_at !== null && r.entry_id >= check.broken_at;
            const isNew = !first.current && !seen.current.has(r.entry_id);
            return (
              <li key={r.entry_id} className={`flex gap-3 border-b border-line px-3 py-3 last:border-b-0 ${isNew ? "stitch-in" : ""}`}>
                <div className={`seam flex-none self-stretch ${broken ? "broken" : ""}`} aria-hidden="true" />
                <span className={`mt-0.5 flex h-8 w-8 flex-none items-center justify-center rounded-full ${sec ? "bg-indigo-soft text-indigo" : ai ? "bg-saffron-soft text-saffron-deep" : "bg-check-soft text-check-deep"}`}>
                  {sec ? <Lock size={16} aria-label="Privacy check" /> : ai ? <Cpu size={16} aria-label="AI step" /> : <User size={16} aria-label="Human decision" />}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                    <span className="font-medium text-indigo">{label(r.action)}</span>
                    <span className="text-sm text-ink-2">{when(r.created_at)}</span>
                  </div>
                  <div className="text-sm text-ink-2">
                    {r.actor}{r.case_id ? <> on <Link href={`/cases/${r.case_id}`} className="text-indigo hover:underline">case {r.case_id}</Link></> : null}
                    {typeof r.detail?.summary === "string" ? `. ${r.detail.summary}` : ""}
                  </div>
                  <div className="truncate font-mono text-xs text-ink-2/80" title={r.hash}>#{r.entry_id} {r.hash.slice(0, 16)}</div>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
