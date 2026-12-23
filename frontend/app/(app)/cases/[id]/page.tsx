"use client";
/* One case, start to finish: what the AI did, who decided, and the evidence log rows. */
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ArrowLeft } from "lucide-react";
import { api, ddmmyyyy, inr, when } from "@/lib/api";
import { HOME, useRequireRole } from "@/lib/auth";
import type { Case, PreventPayload, ResolvePayload } from "@/lib/types";
import { Notice, Shuttle, StatusChip, Thread } from "@/components/ui";

const ISSUE: Record<string, string> = {
  gstr1_3b_gap: "Tax in GSTR-3B lower than sales in GSTR-1", itc_excess_2b: "Credit claimed beyond GSTR-2B",
  bill_not_in_2b: "Supplier hasn't reported the bill", itc04_due: "ITC-04 not filed", supplier_risk: "Risky supplier",
};

export default function CasePage() {
  const user = useRequireRole();
  const { id } = useParams<{ id: string }>();
  const [c, setC] = useState<Case | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { if (user) api<Case>(`/cases/${id}`).then(setC).catch(e => setErr(e.message)); }, [user, id]);
  if (!user) return null;
  const prevent = c?.loop === "prevent";
  return (
    <div className="mx-auto max-w-3xl px-4 py-5 lg:px-8">
      <Link href={HOME[user.role]} className="mb-3 inline-flex items-center gap-1 text-indigo hover:underline"><ArrowLeft size={16} aria-hidden="true" />Back</Link>
      {err && <Notice kind="error">{err}</Notice>}
      {!c && !err && <Shuttle label="Loading the case" />}
      {c && (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-2"><h1 className="text-3xl font-bold text-indigo">Case {c.case_id}</h1><StatusChip status={c.status} /></div>
          <p className="text-ink-2">Unit {c.unit_id}. {prevent ? "Prevent: a bill checked before filing." : "Resolve: a notice explained and answered."} Opened {when(c.created_at)}.</p>
          <div className="rounded-xl border border-line bg-white p-4">
            <Thread steps={prevent ? ["T1", "T2", "T3", "T4"] : ["T5", "T6"]} labels={prevent ? ["Read bill", "Returns", "Supplier", "Fix"] : ["Explain", "Draft"]}
              done={!c.status.startsWith("waiting")} animate={false} gateLabel={prevent ? "Owner" : "CA files"} />
          </div>
          {prevent ? (() => { const p = c.payload as PreventPayload; return (
            <div className="rounded-xl border border-line bg-white p-4 text-sm">
              <h2 className="mb-2 text-xl font-bold text-indigo">What DHAAGA found</h2>
              <ul className="ml-5 list-disc space-y-1">{p.issues.map(i => <li key={i.type}>{ISSUE[i.type] || i.type}{i.amount ? `: ${inr(i.amount)}` : ""} <span className="text-ink-2">({i.rule})</span></li>)}</ul>
              <p className="mt-2">Fix: pay {inr(p.fix.extra_tax_to_pay)} more in GSTR-3B for {p.fix.period}, claim {inr(p.fix.itc_deferred)} of credit later.</p>
            </div>); })() : (() => { const p = c.payload as ResolvePayload; return (
            <div className="rounded-xl border border-line bg-white p-4 text-sm">
              <h2 className="mb-2 text-xl font-bold text-indigo">The notice</h2>
              <p>{p.explanation.en}</p><p className="mt-2 font-medium text-saffron-deep">Reply by {ddmmyyyy(p.deadline)}</p>
            </div>); })()}
          <section>
            <h2 className="mb-2 text-xl font-bold text-indigo">Human decisions</h2>
            {c.approvals?.length ? (
              <ul className="rounded-xl border border-line bg-white">{c.approvals.map(a => (
                <li key={a.user_id + a.created_at} className="border-b border-line px-3 py-2 last:border-b-0"><span className="font-medium text-check-deep">{a.decision}</span> by {a.user_id} ({a.role}), {when(a.created_at)}{a.note ? `. ${a.note}` : ""}</li>))}</ul>
            ) : <Notice>No decision yet. The case is waiting for a person.</Notice>}
          </section>
          <section>
            <h2 className="mb-2 text-xl font-bold text-indigo">Evidence log for this case</h2>
            <ol className="rounded-xl border border-line bg-white">{c.ledger?.map(l => (
              <li key={l.entry_id} className="border-b border-line px-3 py-2 text-sm last:border-b-0">
                <div className="flex justify-between gap-2"><span className="font-medium text-indigo">{l.actor}: {l.action}</span><span className="text-ink-2">{when(l.created_at)}</span></div>
                {typeof l.detail?.summary === "string" && <div className="text-ink-2">{l.detail.summary}</div>}
                <div className="truncate font-mono text-xs text-ink-2/80">{l.hash}</div>
              </li>))}</ol>
          </section>
        </div>
      )}
    </div>
  );
}
