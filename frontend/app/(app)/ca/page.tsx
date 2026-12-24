"use client";
/*
 * CA workspace: every notice DHAAGA has explained, with the draft reply and evidence pack.
 * The CA edits the draft (saved and logged), ticks off evidence, then signs and files (T7, L4: human only).
 * Also shows fixes still waiting for owners, so the CA can follow up.
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { CheckSquare, Square } from "lucide-react";
import { api, announceChange, ddmmyyyy, inr, when } from "@/lib/api";
import { useAuth, useRequireRole } from "@/lib/auth";
import type { Case, Lang, PreventPayload, ResolvePayload } from "@/lib/types";
import { AiTag, Btn, LangSwitch, ListenButton, Notice, PrivacyTag, Shuttle, StatusChip } from "@/components/ui";

export default function CaPage() {
  const user = useRequireRole(["ca"]);
  const [cases, setCases] = useState<Case[] | null>(null);
  const [sel, setSel] = useState<number | null>(null);
  const [err, setErr] = useState("");
  const load = useCallback(async () => {
    try { const c = await api<Case[]>("/cases"); setCases(c); setSel(s => s ?? c.find(x => x.loop === "resolve")?.case_id ?? null); }
    catch (e) { setErr((e as Error).message); }
  }, []);
  useEffect(() => { if (user) load(); }, [user, load]);

  const notices = useMemo(() => (cases || []).filter(c => c.loop === "resolve") as Case<ResolvePayload>[], [cases]);
  const fixes = useMemo(() => (cases || []).filter(c => c.loop === "prevent") as Case<PreventPayload>[], [cases]);
  const current = notices.find(n => n.case_id === sel) || null;

  if (!user) return null;
  return (
    <div className="px-4 py-5 lg:px-8">
      <h1 className="text-3xl font-bold text-indigo">CA workspace</h1>
      <p className="mb-4 text-ink-2">DHAAGA drafts. You edit, sign and file. Nothing reaches the department without you.</p>
      {err && <div className="mb-3"><Notice kind="error">{err}</Notice></div>}
      {!cases ? <Shuttle label="Loading cases" /> : (
        <div className="grid gap-5 lg:grid-cols-[320px_minmax(0,1fr)]">
          <div className="space-y-5">
            <section>
              <h2 className="mb-2 text-xl font-bold text-indigo">Notices</h2>
              {notices.length === 0 ? <Notice>No notices yet. When an owner forwards one on WhatsApp, it appears here with a draft reply.</Notice> : (
                <ul className="divide-y divide-line rounded-xl border border-line bg-white">
                  {notices.map(n => (
                    <li key={n.case_id}>
                      <button onClick={() => setSel(n.case_id)} aria-current={sel === n.case_id}
                        className={`w-full px-3 py-3 text-left ${sel === n.case_id ? "bg-indigo-soft" : "hover:bg-wash"}`}>
                        <div className="flex items-center justify-between gap-2"><span className="font-medium text-indigo">Unit {n.unit_id}, case {n.case_id}</span><StatusChip status={n.status} /></div>
                        <div className="text-sm text-ink-2">{n.payload.kind === "itc04_penalty" ? "ITC-04 show-cause notice" : "GST notice"}. Reply by {ddmmyyyy(n.payload.deadline)}</div>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <section>
              <h2 className="mb-2 text-xl font-bold text-indigo">Fixes waiting for owners</h2>
              {fixes.filter(f => f.status.startsWith("waiting")).length === 0 ? <p className="text-sm text-ink-2">None right now.</p> : (
                <ul className="divide-y divide-line rounded-xl border border-line bg-white">
                  {fixes.filter(f => f.status.startsWith("waiting")).map(f => (
                    <li key={f.case_id} className="px-3 py-3 text-sm">
                      <Link href={`/cases/${f.case_id}`} className="font-medium text-indigo hover:underline">Unit {f.unit_id}, case {f.case_id}</Link>
                      <div className="text-ink-2">Pay {inr(f.payload.fix.extra_tax_to_pay)} more, defer {inr(f.payload.fix.itc_deferred)} credit. Sent {when(f.created_at)}</div>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
          {current ? <NoticeEditor key={current.case_id} c={current} onChanged={load} /> : notices.length > 0 && <Notice>Pick a notice to open it.</Notice>}
        </div>
      )}
    </div>
  );
}

function NoticeEditor({ c, onChanged }: { c: Case<ResolvePayload>; onChanged: () => void }) {
  const p = c.payload;
  const { user } = useAuth();
  const [lang, setLang] = useState<Lang>("en");
  const [signName, setSignName] = useState(user?.name || "");
  const [mno, setMno] = useState("");
  const [arn, setArn] = useState("");
  const [signErr, setSignErr] = useState("");
  const [draft, setDraft] = useState(p.draft_reply);
  const [ticked, setTicked] = useState<Record<number, boolean>>({});
  const [saving, setSaving] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [filing, setFiling] = useState(false);
  const [msg, setMsg] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const open = c.status.startsWith("waiting");
  const dirty = draft !== p.draft_reply;
  const placeholders = (draft.match(/\[[^\]]+\]/g) || []).length;
  const allTicked = p.evidence.every((_, i) => ticked[i]);
  const needsArn = draft.includes("[CA to fill in]");
  const today = new Date().toLocaleDateString("en-GB").replace(/\//g, "-");

  /* Stale page: the case was filed elsewhere (another tab or person). Say so and show the latest. */
  function handle(e: unknown) {
    const m = (e as Error).message;
    if (/already|Only an open/.test(m)) { setMsg({ kind: "error", text: "This reply was already filed, maybe from another tab. Showing the latest version." }); onChanged(); }
    else setMsg({ kind: "error", text: m });
  }

  /* Put the CA's signature into the reply: fills the signature placeholders and adds a signed line. */
  function signed(text: string) {
    let t = text.replace("[CA name and membership no.]", `${signName.trim()}, ICAI M.No. ${mno.trim()}`)
      .replace("[Authorised signatory]", `Proprietor, Unit ${c.unit_id}`);
    if (arn.trim()) t = t.replace("[CA to fill in]", arn.trim().toUpperCase());
    return `${t.trimEnd()}\n\nSigned by ${signName.trim()} (ICAI M.No. ${mno.trim()}) on ${today}.`;
  }

  async function save() {
    setSaving(true); setMsg(null);
    try { await api(`/cases/${c.case_id}/draft`, { method: "PATCH", body: { draft_reply: draft } }); setMsg({ kind: "ok", text: "Reply saved. The edit is in the evidence log." }); onChanged(); }
    catch (e) { handle(e); }
    finally { setSaving(false); }
  }
  function startSigning() {
    if (!signName.trim()) { setSignErr("Enter your name as it should appear on the reply."); return; }
    if (!/^\d{6}$/.test(mno.trim())) { setSignErr("Enter your 6-digit ICAI membership number."); return; }
    if (needsArn && arn.trim() && !/^[A-Z0-9]{10,20}$/i.test(arn.trim())) { setSignErr("The ARN looks wrong: 10 to 20 letters and digits, no spaces."); return; }
    setSignErr(""); setConfirm(true);
  }
  async function file() {
    setFiling(true); setMsg(null);
    try {
      const final = signed(draft);
      await api(`/cases/${c.case_id}/draft`, { method: "PATCH", body: { draft_reply: final } });
      setDraft(final);
      const got = p.evidence.filter((_, i) => ticked[i]);
      await api(`/cases/${c.case_id}/decide`, { method: "POST", body: { decision: "approve",
        note: `Signed and filed by CA. Evidence attached: ${got.length} of ${p.evidence.length}${got.length ? ` (${got.join("; ")})` : ""}.` } });
      announceChange(); setMsg({ kind: "ok", text: "Reply signed and filed. The owner can see it on WhatsApp." }); setConfirm(false); onChanged();
    } catch (e) { handle(e); }
    finally { setFiling(false); }
  }

  return (
    <article className="min-w-0 space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-2xl font-bold text-indigo">Case {c.case_id}, unit {c.unit_id}</h2><StatusChip status={c.status} />
        <Link href={`/cases/${c.case_id}`} className="text-sm text-indigo hover:underline">Full history</Link>
      </div>
      <div className="grid gap-4 xl:grid-cols-2">
        <section className="rounded-xl border border-line bg-white p-4">
          <h3 className="mb-2 text-lg font-bold text-indigo">The notice</h3>
          {p.security?.reasons.some(r => /instruction/i.test(r)) &&
            <div className="mb-2"><Notice kind="error">This notice has text that tries to give orders to an AI. DHAAGA did not follow it. Read the notice yourself before signing.</Notice></div>}
          {p.security?.review_required && !p.security.reasons.some(r => /instruction/i.test(r)) &&
            <div className="mb-2"><Notice>The privacy check wasn&apos;t sure about this notice, so the explanation below is DHAAGA&apos;s pre-written one. Check it against the notice.</Notice></div>}
          <pre className="max-h-72 overflow-auto whitespace-pre-wrap font-sans text-sm text-ink">{p.notice}</pre>
        </section>
        <section className="rounded-xl border border-line bg-white p-4">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2"><h3 className="text-lg font-bold text-indigo">What it means</h3><LangSwitch lang={lang} setLang={setLang} /></div>
          <div className="mb-2 flex flex-wrap gap-1.5"><AiTag source={p.source} /><PrivacyTag sec={p.security} /></div>
          <p lang={lang} className="leading-relaxed">{p.explanation[lang]}</p>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <ListenButton text={p.explanation[lang]} lang={lang} />
            <span className="rounded-lg bg-saffron-soft px-3 py-1.5 text-sm font-medium text-saffron-deep">Reply by {ddmmyyyy(p.deadline)}</span>
          </div>
          <h4 className="mt-4 font-medium text-indigo">Reasons in the notice</h4>
          <ul className="ml-5 list-disc text-sm text-ink-2">{p.reasons.map(r => <li key={r}>{r}</li>)}</ul>
          <h4 className="mt-3 font-medium text-indigo">Rules cited</h4>
          <p className="text-sm text-ink-2">{p.cites.join(", ") || "None"}</p>
        </section>
      </div>

      <section className="rounded-xl border border-line bg-white p-4">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-lg font-bold text-indigo">Draft reply</h3>
          <span className="text-sm text-ink-2">{p.draft_source === "template" ? "From DHAAGA's checked template" : "Drafted by AI. Check every line."}</span>
        </div>
        <label htmlFor="draft" className="sr-only">Draft reply</label>
        <textarea id="draft" value={draft} onChange={e => setDraft(e.target.value)} disabled={!open} rows={14}
          className="w-full rounded-lg border border-line p-3 font-sans text-[15px] leading-relaxed outline-none focus:border-indigo disabled:bg-wash" />
        {open && placeholders > 0 && <p className="mt-1 text-sm text-ink-2">{placeholders} placeholder{placeholders > 1 ? "s" : ""} in square brackets. Your name, membership number and the ARN are filled in when you sign below.</p>}
        {open && <Btn onClick={save} busy={saving} disabled={!dirty} className="mt-2">Save reply</Btn>}
      </section>

      <section className="rounded-xl border border-line bg-white p-4">
        <h3 className="mb-2 text-lg font-bold text-indigo">Evidence pack</h3>
        {open ? (
          <ul className="space-y-1">
            {p.evidence.map((e, i) => (
              <li key={e}>
                <button type="button" onClick={() => setTicked(t => ({ ...t, [i]: !t[i] }))} aria-pressed={!!ticked[i]}
                  className="flex w-full items-start gap-2 rounded-lg px-2 py-1.5 text-left hover:bg-wash">
                  {ticked[i] ? <CheckSquare size={18} className="mt-0.5 flex-none text-check" aria-hidden="true" /> : <Square size={18} className="mt-0.5 flex-none text-ink-2" aria-hidden="true" />}
                  <span className="text-[15px]">{e}</span>
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <>
            <ul className="ml-5 list-disc space-y-1 text-[15px]">{p.evidence.map(e => <li key={e}>{e}</li>)}</ul>
            {typeof p.result?.ca_note === "string" && <p className="mt-2 text-sm text-ink-2">{p.result.ca_note as string}</p>}
          </>
        )}
      </section>

      {open ? (
        <section className="rounded-xl border-2 border-indigo bg-white p-4">
          <h3 className="text-lg font-bold text-indigo">Sign and file</h3>
          <p className="mb-3 text-sm text-ink-2">Only a CA can do this. Your signature goes into the reply, and the filing is recorded in the evidence log under your login.</p>
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="text-sm"><span className="mb-1 block font-medium text-indigo">Your name</span>
              <input value={signName} onChange={e => { setSignName(e.target.value); setSignErr(""); setConfirm(false); }} aria-describedby="sign-err"
                className="h-11 w-full rounded-lg border border-line px-3 outline-none focus:border-indigo" /></label>
            <label className="text-sm"><span className="mb-1 block font-medium text-indigo">ICAI membership no.</span>
              <input value={mno} onChange={e => { setMno(e.target.value.replace(/\D/g, "").slice(0, 6)); setSignErr(""); setConfirm(false); }} inputMode="numeric" placeholder="6 digits" aria-describedby="sign-err"
                className="h-11 w-full rounded-lg border border-line px-3 outline-none focus:border-indigo" /></label>
            {needsArn && <label className="text-sm"><span className="mb-1 block font-medium text-indigo">ARN of the ITC-04 filed <span className="font-normal text-ink-2">(optional)</span></span>
              <input value={arn} onChange={e => { setArn(e.target.value); setSignErr(""); setConfirm(false); }} placeholder="e.g. AA2701250123456" aria-describedby="sign-err"
                className="h-11 w-full rounded-lg border border-line px-3 uppercase outline-none focus:border-indigo" /></label>}
          </div>
          <p id="sign-err" aria-live="polite" className="mt-1 min-h-5 text-sm text-sindoor">{signErr}</p>
          {!confirm ? (
            <Btn kind="primary" onClick={startSigning}>Sign and file reply</Btn>
          ) : (
            <div className="space-y-3">
              <div className="rounded-lg bg-muslin px-3 py-2 text-sm"><span className="text-ink-2">Signature line: </span><span className="font-medium text-indigo">Signed by {signName.trim()} (ICAI M.No. {mno}) on {today}.</span></div>
              {(signed(draft).match(/\[[^\]]+\]/g) || []).length > 0 && <Notice>{(signed(draft).match(/\[[^\]]+\]/g) || []).join(", ")} will stay in the reply as written. Fill it in above if you can.</Notice>}
              {!allTicked && <Notice>Not every evidence item is ticked. The filing records which ones were. You can still file.</Notice>}
              <p className="font-medium">File this reply for unit {c.unit_id} under your name?</p>
              <div className="flex flex-wrap gap-2"><Btn kind="approve" busy={filing} onClick={file}>Yes, sign and file</Btn><Btn kind="ghost" onClick={() => setConfirm(false)}>Go back</Btn></div>
            </div>
          )}
        </section>
      ) : <Notice kind="ok">This reply has been signed and filed{p.edited_by ? ` after edits by ${p.edited_by}` : ""}. The owner can see it on WhatsApp.</Notice>}
      {msg && (open || msg.kind === "error") && <Notice kind={msg.kind}>{msg.text}</Notice>}
    </article>
  );
}
