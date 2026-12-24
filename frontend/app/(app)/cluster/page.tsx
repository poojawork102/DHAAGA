"use client";
/* Cluster: the 66 synthetic Bhiwandi units as a 3D map, with a searchable list and the unit's reasons. */
import dynamic from "next/dynamic";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { useRequireRole } from "@/lib/auth";
import type { Unit } from "@/lib/types";
import UnitDetail from "@/components/UnitDetail";
import { Notice, Shuttle, TrackChip, TRACK_LABEL } from "@/components/ui";

const Cluster3D = dynamic(() => import("@/components/Cluster3D"), { ssr: false, loading: () => <div className="flex h-full items-center justify-center"><Shuttle label="Building the 3D map" /></div> });

export default function ClusterPage() {
  const user = useRequireRole();
  const [units, setUnits] = useState<Unit[] | null>(null);
  const [sel, setSel] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | Unit["track"]>("all");
  const [q, setQ] = useState("");
  const [err, setErr] = useState("");
  useEffect(() => {
    api<Unit[]>("/units").then(u => {
      const sorted = u.slice().sort((a, b) => a.unit_id.localeCompare(b.unit_id));
      setUnits(sorted); setSel(user?.unit_id || "A-112");
    }).catch(e => setErr(e.message));
  }, [user?.unit_id]);

  const counts = useMemo(() => {
    const c = { friction: 0, review: 0, fraud_review: 0 } as Record<Unit["track"], number>;
    units?.forEach(u => { c[u.track] += 1; });
    return c;
  }, [units]);
  const visible = (units || []).filter(u => !u.anonymous);      // owners and CAs see only their own units by name
  const hidden = (units?.length || 0) - visible.length;
  const shown = visible.filter(u => (filter === "all" || u.track === filter) && u.unit_id.toLowerCase().includes(q.toLowerCase()));
  const current = units?.find(u => u.unit_id === sel) || null;
  const karigars = visible.reduce((a, u) => a + (u.karigars || 0), 0);

  if (!user) return null;
  return (
    <div className="px-4 py-5 lg:px-8">
      <h1 className="text-3xl font-bold text-indigo">Bhiwandi cluster</h1>
      <p className="mb-4 text-ink-2">{units ? (hidden ? `${units.length} units. ${hidden} belong to other businesses, so they show only size and track, with no name. ` : `${units.length} units, ${karigars.toLocaleString("en-IN")} karigars. `) : ""}Each block is a unit: taller means more looms, colour is the model&apos;s track. Drag to turn, tap a block to open it.</p>
      {err && <Notice kind="error">{err}</Notice>}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <div className="space-y-3">
          <div className="h-[340px] overflow-hidden rounded-2xl border border-line bg-white sm:h-[440px]">
            {units ? <Cluster3D units={units} selected={sel} onSelect={setSel} className="h-full w-full" /> : <div className="flex h-full items-center justify-center"><Shuttle label="Loading the cluster" /></div>}
          </div>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Filter by track">
            <button onClick={() => setFilter("all")} aria-pressed={filter === "all"} className={`rounded-lg border px-3 py-1.5 text-sm ${filter === "all" ? "border-indigo bg-indigo text-white" : "border-line bg-white text-indigo"}`}>All {units?.length ?? ""}</button>
            {(Object.keys(counts) as Unit["track"][]).map(t => (
              <button key={t} onClick={() => setFilter(t)} aria-pressed={filter === t} className={`rounded-lg border px-3 py-1.5 text-sm ${filter === t ? "border-indigo bg-indigo text-white" : "border-line bg-white text-indigo"}`}>{TRACK_LABEL[t]} {counts[t]}</button>
            ))}
          </div>
        </div>
        <div className="rounded-2xl border border-line bg-white p-4">
          {current?.anonymous ? (
            <div className="space-y-2">
              <div className="text-2xl font-bold text-indigo">Another business</div>
              <div className="flex items-center gap-2 text-sm text-ink-2"><span className="num">{current.looms} looms</span><TrackChip track={current.track} /></div>
              <p className="text-ink-2">This unit belongs to someone else, so its name, GSTIN and reasons stay private. Only GST and DIC officers can open it.</p>
            </div>
          ) : current ? <UnitDetail unit={current} /> : <p className="text-ink-2">Tap a block on the map or pick a unit below.</p>}
        </div>
      </div>

      <section className="mt-6">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xl font-bold text-indigo">{hidden ? "Your units" : "All units"}</h2>
          <label className="text-sm"><span className="sr-only">Find a unit</span>
            <input value={q} onChange={e => setQ(e.target.value)} placeholder="Find a unit, e.g. A-112" className="h-10 w-56 rounded-lg border border-line bg-white px-3 outline-none focus:border-indigo" /></label>
        </div>
        <div className="overflow-x-auto rounded-xl border border-line bg-white">
          <table className="w-full min-w-[520px] text-sm">
            <thead><tr className="text-left text-ink-2"><th className="px-3 py-2 font-medium">Unit</th><th className="px-3 py-2 font-medium">Looms</th><th className="px-3 py-2 font-medium">Karigars</th><th className="px-3 py-2 font-medium">Score</th><th className="px-3 py-2 font-medium">Track</th></tr></thead>
            <tbody>
              {shown.map(u => (
                <tr key={u.unit_id} onClick={() => setSel(u.unit_id)} className={`cursor-pointer border-t border-line ${sel === u.unit_id ? "bg-indigo-soft" : "hover:bg-wash"}`}>
                  <td className="px-3 py-2"><button className="font-medium text-indigo" onClick={() => setSel(u.unit_id)}>{u.unit_id}</button></td>
                  <td className="num px-3 py-2">{u.looms}</td><td className="num px-3 py-2">{u.karigars}</td>
                  <td className="num px-3 py-2">{u.score.toFixed(3)}</td><td className="px-3 py-2"><TrackChip track={u.track} /></td>
                </tr>
              ))}
              {units && shown.length === 0 && <tr><td colSpan={5} className="px-3 py-4 text-ink-2">No unit matches. Clear the search or pick All.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
