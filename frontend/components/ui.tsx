"use client";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Volume2, Square, Loader2 } from "lucide-react";
import { speak, stopSpeaking, canSpeak, hasVoice, voicesReady, NO_VOICE } from "@/lib/voice";
import type { Lang, Security, Unit } from "@/lib/types";

export const TRACK_LABEL: Record<Unit["track"], string> = {
  friction: "Friction", review: "Review", fraud_review: "Fraud review",
};
const TRACK_CLASS: Record<Unit["track"], string> = {
  friction: "bg-check-soft text-check-deep", review: "bg-saffron-soft text-saffron-deep",
  fraud_review: "bg-sindoor-soft text-sindoor",
};

export function TrackChip({ track }: { track: Unit["track"] }) {
  return <span className={`inline-block rounded-md px-2 py-0.5 text-sm font-medium ${TRACK_CLASS[track]}`}>{TRACK_LABEL[track]}</span>;
}

const STATUS: Record<string, [string, string]> = {
  waiting_owner: ["Waiting for owner", "bg-saffron-soft text-saffron-deep"],
  waiting_ca: ["Waiting for CA", "bg-saffron-soft text-saffron-deep"],
  done: ["Done", "bg-check-soft text-check-deep"],
  rejected: ["Rejected", "bg-indigo-soft text-indigo"],
};
export function StatusChip({ status }: { status: string }) {
  const [label, cls] = STATUS[status] || [status.replace(/_/g, " "), "bg-indigo-soft text-indigo"];
  return <span className={`inline-block rounded-md px-2 py-0.5 text-sm font-medium ${cls}`}>{label}</span>;
}

const SOURCE_LABEL: Record<string, string> = {
  fallback: "Pre-written answer", manual: "Typed by you", sample: "Sample bill",
  local_ai: "Read on this device", manual_needed: "Not read yet", blocked: "Stopped by privacy check",
};
export function AiTag({ source }: { source?: string }) {
  const plain = source && source in SOURCE_LABEL;
  return (
    <span className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium ${plain ? "bg-indigo-soft text-indigo-2" : "bg-saffron-soft text-saffron-deep"}`}>
      {plain ? SOURCE_LABEL[source!] : "Drafted by DHAAGA. You decide."}
    </span>
  );
}

const KIND_NAME: Record<string, string> = {
  gstin: "GSTIN", pan: "PAN", aadhaar: "Aadhaar", phone: "phone", email: "email", ifsc: "IFSC",
  bank_account: "bank account", upi: "UPI ID", unit_code: "unit code", reference: "reference",
  party: "name", invoice: "bill number",
};
/* What the privacy gateway did with this AI step, in one short line. Content is never shown here. */
export function PrivacyTag({ sec }: { sec?: Security }) {
  if (!sec) return null;
  const hidden = Object.entries(sec.masked || {}).map(([k, n]) => `${n} ${KIND_NAME[k] || k}`).join(", ");
  const [text, cls] =
    sec.decision === "BLOCK" && /isn't running/.test(sec.reasons[0] || "") ? ["AI off: the local privacy check isn't running. Rules answered.", "bg-indigo-soft text-indigo-2"] :
    sec.decision === "BLOCK" ? [`Privacy check stopped the AI: ${(sec.reasons[0] || "policy").replace(/\.$/, "")}. Rules answered.`, "bg-sindoor-soft text-sindoor"] :
    sec.decision === "HUMAN_REVIEW" ? ["Flagged for a person to check before use", "bg-saffron-soft text-saffron-deep"] :
    sec.route === "local" ? ["Stayed on this system", "bg-check-soft text-check-deep"] :
    hidden ? [`Sent to Gemini with ${hidden} hidden`, "bg-check-soft text-check-deep"] :
    ["Sent to Gemini, nothing personal in it", "bg-check-soft text-check-deep"];
  return (
    <span title={`Policy ${sec.policy_version}. Request ${sec.request_id}.`}
      className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium ${cls}`}>{text}</span>
  );
}

/* The thread: AI steps light up one by one, then stop at the knot (the human gate). */
export function Thread({ steps, labels, done, animate = true, gateLabel = "You decide" }:
  { steps: string[]; labels?: string[]; done: boolean; animate?: boolean; gateLabel?: string }) {
  const [lit, setLit] = useState(animate ? 0 : steps.length);
  const [popped, setPopped] = useState(false);
  const prevDone = useRef(done);
  useEffect(() => {
    if (!animate) return;
    let i = 0;
    const t = setInterval(() => { i += 1; setLit(i); if (i >= steps.length) clearInterval(t); }, 380);
    return () => clearInterval(t);
  }, [animate, steps.length]);
  useEffect(() => { if (done && !prevDone.current) setPopped(true); prevDone.current = done; }, [done]);
  return (
    <div>
      <div className="flex items-center">
        {steps.map((s, i) => (
          <div key={s} className="contents">
            <div className={`flex h-7 w-7 flex-none items-center justify-center rounded-full border-2 text-xs font-medium transition-colors duration-300 ${i < lit ? "border-indigo bg-indigo text-white" : "border-line bg-white text-ink-2"}`}>{s}</div>
            <div className={`seg ${i < lit ? "on" : ""}`}><i /></div>
          </div>
        ))}
        <div className={`flex h-8 w-8 flex-none items-center justify-center rounded-full border-2 transition-colors duration-300 ${done ? "border-check bg-check text-white" : "border-saffron bg-white text-saffron"} ${popped ? "knot-pop" : ""}`}
          aria-label={done ? "Decided by a person" : "Waiting for a person"}>
          {done ? <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8.5l3 3 7-7" stroke="currentColor" strokeWidth="2.4" fill="none" strokeLinecap="round" strokeLinejoin="round"/></svg>
            : <span className="h-2 w-2 rounded-full bg-saffron" />}
        </div>
      </div>
      {labels && (
        <div className="mt-1 flex justify-between text-xs text-ink-2">
          {labels.map(l => <span key={l}>{l}</span>)}<span className="text-right">{gateLabel}</span>
        </div>
      )}
    </div>
  );
}

export function Shuttle({ label }: { label: string }) {
  return <div className="flex items-center gap-3 text-sm text-ink-2" role="status"><span className="shuttle" />{label}</div>;
}

/* Read text aloud in the chosen language. */
export function ListenButton({ text, lang, label = "Listen", className = "" }: { text: string; lang: Lang; label?: string; className?: string }) {
  const [on, setOn] = useState(false);
  const [can, setCan] = useState(true);
  const [missing, setMissing] = useState("");
  useEffect(() => { setCan(canSpeak()); return () => stopSpeaking(); }, []);
  useEffect(() => { setMissing(""); }, [lang]);
  if (!can) return null;
  async function toggle() {
    if (on) { stopSpeaking(); setOn(false); return; }
    await voicesReady();
    if (!hasVoice(lang)) { setMissing(NO_VOICE[lang]); return; }
    setOn(true); speak(text, lang, () => setOn(false));
  }
  return (
    <span className={`inline-flex flex-col ${className}`}>
      <button type="button" onClick={toggle} aria-pressed={on}
        className="inline-flex items-center gap-2 self-start rounded-lg border border-line bg-white px-3 py-1.5 text-sm font-medium text-indigo hover:border-indigo">
        {on ? <><Square size={14} aria-hidden="true" /><span className="wave text-saffron" aria-hidden="true"><span/><span/><span/><span/></span>Stop</>
          : <><Volume2 size={16} aria-hidden="true" />{label}</>}
      </button>
      {missing && <span className="mt-1 max-w-xs text-xs text-saffron-deep" role="status">{missing}</span>}
    </span>
  );
}

export function Notice({ kind = "info", children }: { kind?: "info" | "error" | "ok"; children: ReactNode }) {
  const cls = kind === "error" ? "border-sindoor/30 bg-sindoor-soft text-sindoor" : kind === "ok" ? "border-check/30 bg-check-soft text-check-deep" : "border-line bg-white text-ink-2";
  return <div className={`rounded-lg border px-3 py-2 text-sm ${cls}`} role={kind === "error" ? "alert" : undefined}>{children}</div>;
}

export function Btn({ children, kind = "secondary", busy, className = "", ...p }:
  React.ButtonHTMLAttributes<HTMLButtonElement> & { kind?: "primary" | "secondary" | "approve" | "danger" | "ghost"; busy?: boolean }) {
  const base = "inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 text-[15px] font-medium transition-colors disabled:opacity-60";
  const k = {
    primary: "bg-indigo text-white hover:bg-indigo-2",
    approve: "bg-check text-white hover:bg-check-deep",
    danger: "bg-sindoor text-white hover:opacity-90",
    secondary: "border border-line bg-white text-indigo hover:border-indigo",
    ghost: "text-indigo hover:bg-indigo-soft",
  }[kind];
  return <button {...p} disabled={busy || p.disabled} className={`${base} ${k} ${className}`}>{busy && <Loader2 size={16} className="animate-spin" aria-hidden="true" />}{children}</button>;
}

export function LangSwitch({ lang, setLang }: { lang: Lang; setLang: (l: Lang) => void }) {
  const opts: [Lang, string][] = [["hi", "हिंदी"], ["mr", "मराठी"], ["en", "English"]];
  return (
    <div className="inline-flex rounded-lg border border-line bg-white p-0.5" role="group" aria-label="Language">
      {opts.map(([k, l]) => (
        <button key={k} type="button" onClick={() => setLang(k)} aria-pressed={lang === k}
          className={`rounded-md px-2.5 py-1 text-sm ${lang === k ? "bg-indigo text-white" : "text-indigo"}`}>{l}</button>
      ))}
    </div>
  );
}

export function CountUp({ value }: { value: number }) {
  const [shown, setShown] = useState(value);
  const from = useRef(value);
  useEffect(() => {
    const start = from.current, diff = value - start;
    if (!diff) return;
    const t0 = performance.now();
    let raf = 0;
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / 600);
      setShown(Math.round(start + diff * (1 - Math.pow(1 - k, 3))));
      if (k < 1) raf = requestAnimationFrame(step); else from.current = value;
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [value]);
  return <span className="num">{shown.toLocaleString("en-IN")}</span>;
}
