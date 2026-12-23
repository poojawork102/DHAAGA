"use client";
/*
 * Officer console: the risk queue, highest score first, with the reasons behind each score and the
 * model card. Scores are advice. Suspension needs two different officers (Triage, built next).
 */
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useRequireRole } from "@/lib/auth";
import type { Unit } from "@/lib/types";
import UnitDetail from "@/components/UnitDetail";
import { Shuttle, TrackChip } from "@/components/ui";

interface Card { version: string; auc: number; precision_at_fraud_band: number; recall_at_fraud_band: number;
  wrongful_flags_per_100_friction_units: number; test_cases: number; thresholds: { friction_below: number; fraud_above: number }; note: string }
interface RealCard { firms: number; positives: number; cv_auc: number; "precision_at_0.70": number; "recall_at_0.70": number;
  wrongful_flags_per_100_honest_firms: number; honest_caveat: string; dataset: string }

export default function OfficerPage() {
  const user = useRequireRole(["officer"]);
  const [units, setUnits] = useState<Unit[] | null>(null);
  const [sel, setSel] = useState<string | null>(null);
  const [card, setCard] = useState<Card | null>(null);
  const [real, setReal] = useState<RealCard | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    api<Unit[]>("/units", { auth: false }).then(u => { setUnits(u); setSel(u[0]?.unit_id ?? null); }).catch(e => setErr(e.message));
    api<Card>("/model/card", { auth: false }).then(setCard).catch(() => {});
    api<RealCard>("/model/card/real", { auth: false }).then(setReal).catch(() => {});
  }, []);
  if (!user) return null;
  const current = units?.find(u => u.unit_id === sel);
  const pct = (v: number) => `${Math.round(v * 1000) / 10}%`;

  return (
    <div className="min-h-full bg-indigo px-4 py-5 text-white lg:px-8">
      <h1 className="text-3xl font-bold">Risk scores</h1>
      <p className="mb-4 text-white/75">Highest risk first. Every score comes with its reasons, so you can agree or disagree. A score never suspends anyone.</p>
      {err && <p className="mb-3 rounded-lg bg-sindoor-soft px-3 py-2 text-sindoor">{err}</p>}
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <section className="overflow-hidden rounded-2xl border border-white/15">
          {!units ? <div className="p-4"><Shuttle label="Scoring the cluster" /></div> : (
            <ul className="max-h-[560px] divide-y divide-white/10 overflow-y-auto">
              {units.map(u => (
                <li key={u.unit_id}>
                  <button onClick={() => setSel(u.unit_id)} aria-current={sel === u.unit_id}
                    className={`flex w-full items-center gap-3 px-4 py-2.5 text-left ${sel === u.unit_id ? "bg-white/12" : "hover:bg-white/5"}`}>
                    <span className="w-16 font-medium">{u.unit_id}</span>
                    <span className="flex-1"><span className="block h-1.5 rounded bg-white/10"><span className={`block h-1.5 rounded ${u.track === "fraud_review" ? "bg-[#ff6b5e]" : u.track === "review" ? "bg-saffron" : "bg-check"}`} style={{ width: `${Math.max(2, u.score * 100)}%` }} /></span></span>
                    <span className="num w-12 text-right">{u.score.toFixed(2)}</span>
                    <TrackChip track={u.track} />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="rounded-2xl border border-white/15 p-4">
          {current ? <UnitDetail unit={current} dark /> : <p className="text-white/70">Pick a unit.</p>}
          <div className="mt-5 rounded-xl border border-dashed border-white/25 p-3 text-sm text-white/80">
            Suspension and ITC blocks need two different officers to approve. Those controls arrive with the Triage step.
          </div>
        </section>
      </div>

      <div className="mt-6 grid gap-5 lg:grid-cols-2">
        {card && (
          <section className="rounded-2xl border border-white/15 p-4">
            <h2 className="text-xl font-bold">Model card, {card.version}</h2>
            <p className="mb-3 text-sm text-white/70">Synthetic test set of {card.test_cases.toLocaleString("en-IN")} cases.</p>
            <dl className="grid grid-cols-2 gap-3">
              {[["AUC", card.auc.toFixed(3)], ["Precision in fraud band", pct(card.precision_at_fraud_band)],
                ["Recall in fraud band", pct(card.recall_at_fraud_band)], ["Wrongful flags per 100 honest units", String(card.wrongful_flags_per_100_friction_units)]].map(([k, v]) => (
                <div key={k}><dt className="text-sm text-white/70">{k}</dt><dd className="num text-2xl font-bold">{v}</dd></div>
              ))}
            </dl>
            <p className="mt-3 text-sm text-white/70">Friction below {card.thresholds.friction_below}, fraud review above {card.thresholds.fraud_above}. {card.note}</p>
          </section>
        )}
        {real && (
          <section className="rounded-2xl border border-white/15 p-4">
            <h2 className="text-xl font-bold">Same method on real Indian data</h2>
            <p className="mb-3 text-sm text-white/70">{real.dataset}</p>
            <dl className="grid grid-cols-2 gap-3">
              {[["Firms", real.firms.toLocaleString("en-IN")], ["AUC (5-fold)", real.cv_auc.toFixed(3)],
                ["Precision at 0.70", pct(real["precision_at_0.70"])], ["Wrongful flags per 100 honest firms", String(real.wrongful_flags_per_100_honest_firms)]].map(([k, v]) => (
                <div key={k}><dt className="text-sm text-white/70">{k}</dt><dd className="num text-2xl font-bold">{v}</dd></div>
              ))}
            </dl>
            <p className="mt-3 rounded-lg bg-white/8 p-3 text-sm text-white/85">{real.honest_caveat}</p>
          </section>
        )}
      </div>
    </div>
  );
}
