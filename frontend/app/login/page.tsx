"use client";
import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { MessageCircle, Briefcase, ShieldAlert, Map } from "lucide-react";
import { HOME, useAuth } from "@/lib/auth";
import { Wordmark } from "@/components/Logo";
import { Btn, Notice } from "@/components/ui";

const Spool3D = dynamic(() => import("@/components/Spool3D"), { ssr: false });

const ACCOUNTS = [
  { id: "owner-a112", name: "Mohammed", role: "Unit owner, A-112", does: "Sends bills on WhatsApp, approves fixes", icon: MessageCircle },
  { id: "ca-1", name: "CA Priya", role: "Chartered accountant", does: "Edits notice replies, signs and files", icon: Briefcase },
  { id: "officer-1", name: "GST Officer 1", role: "Department", does: "Reviews risk scores and reasons", icon: ShieldAlert },
  { id: "officer-2", name: "GST Officer 2", role: "Department", does: "Second key for suspensions", icon: ShieldAlert },
  { id: "dic-1", name: "DIC Officer", role: "District Industries Centre", does: "Watches jobs across the cluster", icon: Map },
];

export default function Login() {
  const { user, ready, signIn } = useAuth();
  const router = useRouter();
  const [id, setId] = useState("owner-a112");
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (ready && user) router.replace(HOME[user.role]); }, [ready, user, router]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!pw) { setErr("Enter the password."); return; }
    setBusy(true); setErr("");
    try { const u = await signIn(id, pw); router.replace(HOME[u.role]); }
    catch (e) { setErr((e as Error).message); }
    finally { setBusy(false); }
  }

  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.1fr_1fr]">
      <section className="relative flex flex-col justify-between overflow-hidden bg-indigo px-6 py-6 text-white lg:px-12 lg:py-10">
        <Wordmark light />
        <Spool3D className="mx-auto h-56 w-full max-w-lg sm:h-72 lg:h-[420px]" />
        <div className="max-w-md">
          <h1 className="text-4xl font-bold leading-tight sm:text-5xl">keep the looms running</h1>
          <p className="mt-3 text-lg text-white/80">
            Catch GST mismatches before filing, explain notices in Hindi and Marathi, and keep a person in charge of every decision that can stop a business.
          </p>
        </div>
      </section>

      <section className="flex items-center justify-center bg-white px-5 py-8 lg:px-12">
        <form onSubmit={submit} className="w-full max-w-md" noValidate>
          <h2 className="text-3xl font-bold text-indigo">Sign in</h2>
          <p className="mt-1 text-ink-2">Pick a demo account. Each one sees only what that person would see.</p>

          <fieldset className="mt-5 space-y-2">
            <legend className="sr-only">Demo account</legend>
            {ACCOUNTS.map(a => (
              <label key={a.id} className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3 transition-colors ${id === a.id ? "border-indigo bg-indigo-soft" : "border-line hover:border-indigo/40"}`}>
                <input type="radio" name="acct" value={a.id} checked={id === a.id} onChange={() => setId(a.id)} className="sr-only" />
                <span className={`mt-0.5 flex h-9 w-9 flex-none items-center justify-center rounded-lg ${id === a.id ? "bg-indigo text-white" : "bg-muslin text-indigo"}`}><a.icon size={18} aria-hidden="true" /></span>
                <span className="min-w-0">
                  <span className="block font-medium text-indigo">{a.name}</span>
                  <span className="block text-sm text-ink">{a.role}</span>
                  <span className="block text-sm text-ink-2">{a.does}</span>
                </span>
              </label>
            ))}
          </fieldset>

          <label htmlFor="pw" className="mt-5 block font-medium text-indigo">Password</label>
          <input id="pw" type="password" value={pw} onChange={e => { setPw(e.target.value); setErr(""); }}
            autoComplete="current-password" aria-describedby="pw-hint pw-err"
            className="mt-1 h-12 w-full rounded-lg border border-line px-3 text-lg outline-none focus:border-indigo" />
          <p id="pw-hint" className="mt-1 text-sm text-ink-2">Demo password for every account: <code className="rounded bg-muslin px-1">dhaaga@2026</code></p>
          <p id="pw-err" aria-live="polite" className="mt-2 min-h-5 text-sm text-sindoor">{err}</p>

          <Btn kind="primary" type="submit" busy={busy} className="mt-2 w-full text-lg">Sign in</Btn>
          <div className="mt-4"><Notice>Synthetic data only. All GSTINs starting 27DEMO are fake.</Notice></div>
        </form>
      </section>
    </div>
  );
}
