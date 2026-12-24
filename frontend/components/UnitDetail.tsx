"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Reason, Unit } from "@/lib/types";
import { Shuttle, TrackChip } from "./ui";

interface Score { unit_id: string; score: number; track: Unit["track"]; reasons: Reason[]; features: Record<string, number>; model_version: string }

const FEATURE_NAME: Record<string, string> = {
  gstr1_3b_gap: "GSTR-1 vs 3B gap", itc_excess_2b: "Credit beyond 2B", late_filings: "Late filings",
  itc04_missed: "ITC-04 missed", reg_age_months: "Registration age (months)", shared_links: "Shared phone/address/bank",
  power_per_loom: "Power per loom (kWh)", round_invoice_share: "Round-figure invoices", supplier_risk: "Risky suppliers",
};
const fmt = (k: string, v: number) => ["gstr1_3b_gap", "itc_excess_2b", "late_filings", "round_invoice_share", "supplier_risk"].includes(k)
  ? `${Math.round(v * 100)}%` : k === "itc04_missed" ? (v ? "Yes" : "No") : Math.round(v).toLocaleString("en-IN");

export default function UnitDetail({ unit, dark = false }: { unit: Unit; dark?: boolean }) {
  const [s, setS] = useState<Score | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { setS(null); setErr(""); api<Score>(`/units/${unit.unit_id}/score`).then(setS).catch(e => setErr(e.message)); }, [unit.unit_id]);
  const muted = dark ? "text-white/70" : "text-ink-2";
  const head = dark ? "text-white" : "text-indigo";
  const maxPush = s ? Math.max(...s.reasons.map(r => Math.abs(r.push)), 0.01) : 1;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className={`text-2xl font-bold ${head} display`}>Unit {unit.unit_id}</div>
          <div className={`text-sm ${muted}`}>GSTIN {unit.gstin}</div>
        </div>
        <div className="text-right">
          <div className={`num text-4xl font-bold ${head}`}>{unit.score.toFixed(3)}</div>
          <TrackChip track={unit.track} />
        </div>
      </div>
      <div className="grid grid-cols-3 gap-2 text-sm">
        {[["Looms", unit.looms], ["Karigars", unit.karigars], ["Free looms", unit.free_looms]].map(([l, v]) => (
          <div key={l as string} className={`rounded-lg border p-2 ${dark ? "border-white/15" : "border-line bg-white"}`}><div className={muted}>{l}</div><div className={`num text-xl ${head}`}>{v as number}</div></div>
        ))}
      </div>
      {err && <p className={`text-sm ${muted}`}>{/forbidden|403|not allowed|can't/i.test(err) ? "The reasons behind this score are for GST officers and the unit's own owner and CA." : err}</p>}
      {err ? null : !s ? <Shuttle label="Working out the reasons" /> : (
        <>
          <div>
            <div className={`mb-1 font-medium ${head}`}>Top reasons for this score</div>
            {s.reasons.length === 0 ? <p className={`text-sm ${muted}`}>Nothing pushes this score up.</p> : (
              <ul className="space-y-2">
                {s.reasons.map(r => (
                  <li key={r.feature}>
                    <div className="flex justify-between gap-2 text-sm"><span className={dark ? "text-white" : "text-ink"}>{r.reason}</span><span className={`num ${muted}`}>+{r.push.toFixed(2)}</span></div>
                    <div className={`mt-1 h-1.5 rounded ${dark ? "bg-white/10" : "bg-line"}`}><div className="h-1.5 rounded bg-saffron" style={{ width: `${(Math.abs(r.push) / maxPush) * 100}%` }} /></div>
                  </li>
                ))}
              </ul>
            )}
            <p className={`mt-2 text-xs ${muted}`}>Bars show how much each signal pushed the score (SHAP). Model {s.model_version}. A score is advice to an officer, never a decision.</p>
          </div>
          <details>
            <summary className={`cursor-pointer text-sm font-medium ${head}`}>All 9 signals</summary>
            <table className="mt-2 w-full text-sm"><tbody>
              {Object.entries(s.features).map(([k, v]) => (
                <tr key={k} className={`border-t ${dark ? "border-white/10" : "border-line"}`}><td className={`py-1 ${muted}`}>{FEATURE_NAME[k] || k}</td><td className={`num py-1 text-right ${head}`}>{fmt(k, v)}</td></tr>
              ))}
            </tbody></table>
          </details>
        </>
      )}
    </div>
  );
}
