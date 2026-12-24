"use client";
/*
 * Owner view: a WhatsApp-style chat (simulator). The owner sends a bill photo or forwards a notice,
 * DHAAGA answers in Hindi, Marathi or English, and reads it aloud. The owner can also ask by voice.
 * Approving a fix is always a button the owner presses: the AI never approves anything.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Paperclip, Mic, SendHorizontal, FileText, Image as ImageIcon, Camera, X } from "lucide-react";
import { api, announceChange, API, ddmmyyyy, inr } from "@/lib/api";
import { useRequireRole } from "@/lib/auth";
import { fileToDataUrl, urlToDataUrl } from "@/lib/image";
import { canListen, listen, speak, stopSpeaking } from "@/lib/voice";
import type { Case, Lang, PreventPayload, ResolvePayload, Security } from "@/lib/types";
import { AiTag, Btn, LangSwitch, ListenButton, Notice, PrivacyTag, Shuttle, StatusChip, Thread } from "@/components/ui";

const T = {
  hello: { en: "Namaste. Send me a photo of a purchase bill before you file, or forward a GST notice. I'll check it and explain it in your language. Nothing is filed without you.",
    hi: "नमस्ते। रिटर्न भरने से पहले खरीद बिल की फ़ोटो भेजें, या GST नोटिस फ़ॉरवर्ड करें। मैं जाँच कर आपकी भाषा में समझाऊँगा। आपकी मंज़ूरी के बिना कुछ भी फ़ाइल नहीं होगा।",
    mr: "नमस्कार. रिटर्न भरण्यापूर्वी खरेदी बिलाचा फोटो पाठवा, किंवा GST नोटीस फॉरवर्ड करा. मी तपासून तुमच्या भाषेत समजावेन. तुमच्या मंजुरीशिवाय काहीही फाइल होणार नाही." },
  approve: { en: "Approve fix", hi: "फ़िक्स मंज़ूर करें", mr: "दुरुस्ती मंजूर करा" },
  notnow: { en: "Not now", hi: "अभी नहीं", mr: "आत्ता नाही" },
  ask: { en: "Ask DHAAGA a question", hi: "DHAAGA से सवाल पूछें", mr: "DHAAGA ला प्रश्न विचारा" },
  approved: { en: "Fix approved. Return updated for", hi: "फ़िक्स मंज़ूर। रिटर्न अपडेट हुआ:", mr: "दुरुस्ती मंजूर. रिटर्न अपडेट झाले:" },
  ca: { en: "Your CA is preparing the reply.", hi: "आपके CA जवाब तैयार कर रहे हैं।", mr: "तुमचे CA उत्तर तयार करत आहेत." },
  filed: { en: "Your CA has signed and filed the reply.", hi: "आपके CA ने जवाब पर हस्ताक्षर करके फ़ाइल कर दिया है।", mr: "तुमच्या CA ने उत्तरावर सही करून फाइल केले आहे." },
  typeBill: { en: "This photo was not read, so nothing left your phone. Type three things from the bill:",
    hi: "यह फ़ोटो पढ़ी नहीं गई, इसलिए कुछ भी आपके फ़ोन से बाहर नहीं गया। बिल से तीन चीज़ें लिखें:",
    mr: "हा फोटो वाचला गेला नाही, त्यामुळे काहीही तुमच्या फोनबाहेर गेले नाही. बिलातील तीन गोष्टी लिहा:" },
  check: { en: "Check this bill", hi: "यह बिल जाँचें", mr: "हे बिल तपासा" },
  deadline: { en: "Reply by", hi: "जवाब की आखिरी तारीख", mr: "उत्तराची शेवटची तारीख" },
};

type Chat = { kind: "case"; c: Case; image?: string; fresh: boolean } | { kind: "q"; text: string; voice: boolean } |
  { kind: "a"; text: string; lang: Lang; source: string; security?: Security };

const GSTIN_RE = /^\d{2}[A-Z0-9]{10}[0-9A-Z]Z[0-9A-Z]$/;

/* Shown when a bill photo could not be read on the device. The owner types the three facts the checks need. */
function TypeBill({ c, lang, onDone }: { c: Case<PreventPayload>; lang: Lang; onDone: (newId: number) => void }) {
  const [g, setG] = useState(""); const [no, setNo] = useState(""); const [tax, setTax] = useState("");
  const [busy, setBusy] = useState(false); const [err, setErr] = useState("");
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    const gstin = g.trim().toUpperCase(), amount = Number(tax.replace(/[,₹\s]/g, ""));
    if (!GSTIN_RE.test(gstin)) { setErr("Supplier GSTIN should be 15 characters, like 27ABCDE1234F1Z5."); return; }
    if (!no.trim()) { setErr("Type the bill number printed on the bill."); return; }
    if (!(amount > 0)) { setErr("Type the total GST on the bill in rupees, like 3810."); return; }
    setBusy(true);
    try {
      const r = await api<{ case_id: number }>("/prevent/check", { method: "POST",
        body: { unit_id: c.unit_id, bill: { supplier_gstin: gstin, invoice_no: no.trim(), total_tax: amount } } });
      if (c.status.startsWith("waiting")) await api(`/cases/${c.case_id}/decide`, { method: "POST", body: { decision: "reject", note: `Replaced by typed bill, case ${r.case_id}` } }).catch(() => {});
      announceChange(); onDone(r.case_id);
    } catch (e) { setErr((e as Error).message); }
    finally { setBusy(false); }
  }
  const field = "h-11 w-full rounded-lg border border-line bg-white px-3 outline-none focus:border-indigo";
  return (
    <form onSubmit={submit} className="space-y-2 rounded-xl bg-muslin p-3 text-sm">
      <p lang={lang} className="text-ink">{T.typeBill[lang]}</p>
      <label className="block"><span className="text-ink-2">Supplier GSTIN</span>
        <input value={g} onChange={e => setG(e.target.value)} autoCapitalize="characters" maxLength={15} className={`${field} num uppercase`} /></label>
      <div className="grid grid-cols-2 gap-2">
        <label className="block"><span className="text-ink-2">Bill number</span><input value={no} onChange={e => setNo(e.target.value)} maxLength={40} className={field} /></label>
        <label className="block"><span className="text-ink-2">Total GST (₹)</span><input value={tax} onChange={e => setTax(e.target.value)} inputMode="decimal" className={`${field} num`} /></label>
      </div>
      <Btn kind="primary" busy={busy} type="submit">{T.check[lang]}</Btn>
      {err && <p role="alert" className="text-sindoor">{err}</p>}
    </form>
  );
}

const MONTHS: Record<Lang, string[]> = {
  en: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
  hi: ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
  mr: ["जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून", "जुलै", "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर", "नोव्हेंबर", "डिसेंबर"],
};
const period = (p: string, lang: Lang) => /^\d{4}-\d{2}$/.test(p) ? `${MONTHS[lang][Number(p.slice(5)) - 1]} ${p.slice(0, 4)}` : p;

function Bubble({ me, children }: { me?: boolean; children: React.ReactNode }) {
  return (
    <div className={`bubble-in flex ${me ? "justify-end" : "justify-start"}`}>
      <div className={`max-w-[92%] rounded-2xl px-3.5 py-2.5 sm:max-w-[80%] ${me ? "rounded-br-md bg-[#dcf3dc] text-ink" : "rounded-bl-md border border-line bg-white"}`}>{children}</div>
    </div>
  );
}

function FixCard({ c, lang, fresh, onDecided, onTyped }: { c: Case<PreventPayload>; lang: Lang; fresh: boolean; onDecided: () => void; onTyped: (id: number) => void }) {
  const p = c.payload;
  const unread = p.bill_source === "manual_needed" || p.bill_source === "blocked";
  const [busy, setBusy] = useState<"" | "approve" | "reject">("");
  const [err, setErr] = useState("");
  const waiting = c.status.startsWith("waiting");
  async function decide(decision: "approve" | "reject") {
    setBusy(decision); setErr("");
    try { await api(`/cases/${c.case_id}/decide`, { method: "POST", body: { decision } }); announceChange(); onDecided(); }
    catch (e) { setErr((e as Error).message); }
    finally { setBusy(""); }
  }
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2"><AiTag source={p.bill_source} /><PrivacyTag sec={p.security} /><StatusChip status={c.status} /></div>
      <Thread steps={["T1", "T2", "T3", "T4"]} labels={["Read bill", "Check returns", "Supplier", "Fix"]} done={!waiting} animate={fresh} gateLabel="" />
      {unread && waiting ? <>
        <TypeBill c={c} lang={lang} onDone={onTyped} />
        <div className="flex flex-wrap items-center gap-2">
          <Btn kind="ghost" busy={busy === "reject"} onClick={() => decide("reject")}>{T.notnow[lang]}</Btn>
          <Link href={`/cases/${c.case_id}`} className="text-sm text-indigo underline-offset-2 hover:underline">Case {c.case_id} details</Link>
        </div>
      </> : <>
      {!unread && <div className="rounded-xl bg-muslin p-3 text-sm">
        <div className="font-medium text-indigo">{p.bill.supplier_name}</div>
        <div className="text-ink-2">Bill {p.bill.invoice_no}{p.bill.invoice_date ? `, ${ddmmyyyy(p.bill.invoice_date)}` : ""}. Tax {inr(p.bill.total_tax)}{p.bill.taxable_value ? ` on ${inr(p.bill.taxable_value)}` : ""}</div>
        {p.bill.checks && p.bill.checks.length > 0 && <div className="mt-1 text-sindoor">{p.bill.checks.join(" ")}</div>}
      </div>}
      <p className="whitespace-pre-line text-[15px] leading-relaxed" lang={lang}>{p.message[lang]}</p>
      <div className="grid grid-cols-2 gap-2 text-sm">
        <div className="rounded-lg border border-line p-2"><div className="text-ink-2">Pay in GSTR-3B</div><div className="num text-lg text-indigo">{inr(p.fix.gstr3b_tax.before)} to {inr(p.fix.gstr3b_tax.after)}</div></div>
        <div className="rounded-lg border border-line p-2"><div className="text-ink-2">Credit claimed</div><div className="num text-lg text-indigo">{inr(p.fix.itc_claimed.before)} to {inr(p.fix.itc_claimed.after)}</div></div>
      </div>
      {p.fix.supplier_message && <div className="rounded-lg border border-dashed border-line p-2 text-sm text-ink-2"><span className="font-medium text-indigo">Message for the supplier: </span>{p.fix.supplier_message}</div>}
      <div className="flex flex-wrap items-center gap-2">
        <ListenButton text={p.message[lang]} lang={lang} />
        {waiting && <>
          <Btn kind="approve" busy={busy === "approve"} onClick={() => decide("approve")}>{T.approve[lang]}</Btn>
          <Btn kind="ghost" busy={busy === "reject"} onClick={() => decide("reject")}>{T.notnow[lang]}</Btn>
        </>}
        <Link href={`/cases/${c.case_id}`} className="text-sm text-indigo underline-offset-2 hover:underline">Case {c.case_id} details</Link>
      </div>
      </>}
      {c.status === "done" && <Notice kind="ok">{T.approved[lang]} {period(p.fix.period, lang)}.</Notice>}
      {err && <Notice kind="error">{err}</Notice>}
    </div>
  );
}

function NoticeCard({ c, lang }: { c: Case<ResolvePayload>; lang: Lang }) {
  const p = c.payload;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2"><AiTag source={p.source} /><PrivacyTag sec={p.security} /><StatusChip status={c.status} /></div>
      <p className="text-[15px] leading-relaxed" lang={lang}>{p.explanation[lang]}</p>
      {p.deadline && <div className="rounded-xl bg-saffron-soft p-3"><div className="text-sm text-saffron-deep">{T.deadline[lang]}</div><div className="num text-2xl font-bold text-saffron-deep">{ddmmyyyy(p.deadline)}</div></div>}
      <p className="text-sm text-ink-2">{c.status === "done" ? T.filed[lang] : T.ca[lang]}</p>
      <div className="flex flex-wrap items-center gap-2">
        <ListenButton text={p.explanation[lang]} lang={lang} />
        <Link href={`/cases/${c.case_id}`} className="text-sm text-indigo underline-offset-2 hover:underline">Case {c.case_id} details</Link>
      </div>
    </div>
  );
}

export default function OwnerPage() {
  const user = useRequireRole(["owner"]);
  const [lang, setLang] = useState<Lang>("hi");
  const [items, setItems] = useState<Chat[]>([]);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState("");
  const [pendingImg, setPendingImg] = useState("");
  const [err, setErr] = useState("");
  const [menu, setMenu] = useState(false);
  const [q, setQ] = useState("");
  const [listening, setListening] = useState(false);
  const [micOk, setMicOk] = useState(true);
  const fileRef = useRef<HTMLInputElement>(null);
  const camRef = useRef<HTMLInputElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const images = useRef<Record<number, string>>({});
  const fresh = useRef<Set<number>>(new Set());

  const load = useCallback(async () => {
    try {
      const cases = await api<Case[]>("/cases");
      setItems(prev => {
        const extras = prev.filter(i => i.kind !== "case");
        const caseItems: Chat[] = cases.slice().reverse().map(c => ({ kind: "case", c, image: images.current[c.case_id], fresh: fresh.current.has(c.case_id) }));
        return [...caseItems, ...extras];
      });
    } catch (e) { setErr((e as Error).message); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { setMicOk(canListen()); }, []);
  useEffect(() => { if (user) load(); }, [user, load]);
  useEffect(() => {   // keep the chat at the newest message, also when a photo finishes loading
    const el = scrollRef.current;
    if (!el) return;
    const toEnd = () => el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
    toEnd();
    const inner = el.firstElementChild;
    const ro = new ResizeObserver(toEnd);
    Array.from(el.children).forEach(c => ro.observe(c));
    if (inner) ro.observe(inner);
    return () => ro.disconnect();
  }, [items.length, working, pendingImg]);
  useEffect(() => () => stopSpeaking(), []);

  async function sendBill(dataUrl: string) {
    setMenu(false); setErr(""); setPendingImg(dataUrl); setWorking("Reading your bill and checking your returns");
    try {
      const r = await api<Case<PreventPayload> & { case_id: number }>("/prevent/check", { method: "POST", body: { unit_id: user!.unit_id, image_b64: dataUrl } });
      images.current[r.case_id] = dataUrl; fresh.current.add(r.case_id);
      announceChange(); await load();
    } catch (e) { setErr((e as Error).message); }
    finally { setWorking(""); setPendingImg(""); }
  }
  async function sampleBill() { try { await sendBill(await urlToDataUrl(`${API}/samples/bill`)); } catch (e) { setErr((e as Error).message); } }
  async function pickFile(f: File | undefined) { if (!f) return; try { await sendBill(await fileToDataUrl(f)); } catch (e) { setErr((e as Error).message); } }
  async function forwardNotice() {
    setMenu(false); setErr(""); setWorking("Reading the notice");
    try {
      const r = await api<{ case_id: number }>("/resolve/notice", { method: "POST", body: { unit_id: user!.unit_id } });
      fresh.current.add(r.case_id); announceChange(); await load();
    } catch (e) { setErr((e as Error).message); }
    finally { setWorking(""); }
  }
  async function ask(text: string, voice: boolean) {
    const question = text.trim();
    if (!question) { setErr("Type or say a question first."); return; }
    setErr(""); setQ(""); setItems(p => [...p, { kind: "q", text: question, voice }]); setWorking("Thinking");
    try {
      const r = await api<{ answer: string; lang: Lang; source: string; security?: Security }>("/assistant/ask", { method: "POST", body: { question, lang } });
      setItems(p => [...p, { kind: "a", text: r.answer, lang: r.lang, source: r.source, security: r.security }]);
      if (voice) speak(r.answer, r.lang);   // silently skipped if this browser has no voice for the language
    } catch (e) { setErr((e as Error).message); }
    finally { setWorking(""); }
  }
  function mic() {
    if (listening) return;
    setErr(""); setListening(true); stopSpeaking();
    listen(lang, t => ask(t, true), e => { setListening(false); if (e) setErr(e); });
  }

  if (!user) return null;
  return (
    <div className="mx-auto flex h-[calc(100dvh-11.5rem)] max-w-3xl flex-col lg:h-[calc(100dvh-8.5rem)] lg:px-6 lg:py-4">
      <div className="flex flex-col overflow-hidden border-line bg-[#efe6dc] lg:rounded-2xl lg:border" style={{ height: "100%" }}>
        <div className="flex flex-wrap items-center justify-between gap-2 bg-indigo px-4 py-2.5 text-white">
          <div className="leading-tight"><div className="font-medium">DHAAGA</div><div className="text-xs text-white/70">WhatsApp simulator, unit {user.unit_id}</div></div>
          <LangSwitch lang={lang} setLang={setLang} />
        </div>

        <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto px-3 py-4 sm:px-4" aria-live="polite">
          <Bubble><p lang={lang} className="text-[15px] leading-relaxed">{T.hello[lang]}</p><div className="mt-2"><ListenButton text={T.hello[lang]} lang={lang} /></div></Bubble>
          {loading && <Shuttle label="Loading your messages" />}
          {items.map((it, i) => {
            if (it.kind === "q") return <Bubble key={`q${i}`} me><p className="flex items-start gap-2">{it.voice && <Mic size={15} className="mt-1 flex-none text-check-deep" aria-label="Asked by voice" />}{it.text}</p></Bubble>;
            if (it.kind === "a") return <Bubble key={`a${i}`}><div className="mb-1 flex flex-wrap gap-1.5"><AiTag source={it.source} /><PrivacyTag sec={it.security} /></div><p lang={it.lang} className="text-[15px] leading-relaxed">{it.text}</p><div className="mt-2"><ListenButton text={it.text} lang={it.lang} /></div></Bubble>;
            const c = it.c;
            return (
              <div key={`c${c.case_id}`} className="space-y-3">
                <Bubble me>{c.loop === "prevent"
                  ? (it.image ? <img src={it.image} alt="Bill photo sent" className="max-h-52 rounded-lg" /> : <span className="flex items-center gap-2"><ImageIcon size={16} aria-hidden="true" />Bill photo sent</span>)
                  : <span className="flex items-center gap-2"><FileText size={16} aria-hidden="true" />Forwarded a GST notice</span>}</Bubble>
                <Bubble>{c.loop === "prevent"
                  ? <FixCard c={c as Case<PreventPayload>} lang={lang} fresh={it.fresh} onDecided={load} onTyped={id => { fresh.current.add(id); load(); }} />
                  : <NoticeCard c={c as Case<ResolvePayload>} lang={lang} />}</Bubble>
              </div>
            );
          })}
          {pendingImg && <Bubble me><img src={pendingImg} alt="Bill photo being sent" className="max-h-52 rounded-lg" /></Bubble>}
          {working && <Bubble><Shuttle label={working} /></Bubble>}
        </div>

        {err && <div className="px-3 pb-2"><Notice kind="error">{err}</Notice></div>}
        {listening && <div className="flex items-center gap-2 px-4 pb-2 text-sm text-check-deep" role="status"><span className="wave" aria-hidden="true"><span/><span/><span/><span/></span>Listening. Speak now.</div>}

        <div className="relative border-t border-line bg-[#f6f1ea] p-2">
          {menu && (
            <div className="absolute bottom-full left-2 mb-2 w-64 rounded-xl border border-line bg-white p-1 text-[15px]" role="menu">
              <button role="menuitem" onClick={sampleBill} className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left hover:bg-muslin"><ImageIcon size={18} className="text-saffron" aria-hidden="true" />Send the sample yarn bill</button>
              <button role="menuitem" onClick={() => fileRef.current?.click()} className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left hover:bg-muslin"><Paperclip size={18} className="text-saffron" aria-hidden="true" />Upload a bill photo</button>
              <button role="menuitem" onClick={() => camRef.current?.click()} className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left hover:bg-muslin sm:hidden"><Camera size={18} className="text-saffron" aria-hidden="true" />Take a photo</button>
              <button role="menuitem" onClick={forwardNotice} className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left hover:bg-muslin"><FileText size={18} className="text-saffron" aria-hidden="true" />Forward the ITC-04 notice</button>
            </div>
          )}
          <input ref={fileRef} type="file" accept="image/*" className="hidden" onChange={e => { pickFile(e.target.files?.[0]); e.target.value = ""; }} />
          <input ref={camRef} type="file" accept="image/*" capture="environment" className="hidden" onChange={e => { pickFile(e.target.files?.[0]); e.target.value = ""; }} />
          <form onSubmit={e => { e.preventDefault(); ask(q, false); }} className="flex items-center gap-2">
            <button type="button" onClick={() => setMenu(m => !m)} aria-expanded={menu} aria-label={menu ? "Close attachments" : "Send a bill or notice"}
              className="flex h-11 w-11 flex-none items-center justify-center rounded-full text-indigo hover:bg-white">{menu ? <X size={22} /> : <Paperclip size={22} />}</button>
            <label htmlFor="ask" className="sr-only">{T.ask[lang]}</label>
            <input id="ask" value={q} onChange={e => { setQ(e.target.value); setErr(""); }} placeholder={T.ask[lang]} lang={lang}
              className="h-11 min-w-0 flex-1 rounded-full border border-line bg-white px-4 outline-none focus:border-indigo" />
            {q.trim() ? (
              <button type="submit" aria-label="Send question" className="flex h-11 w-11 flex-none items-center justify-center rounded-full bg-check text-white"><SendHorizontal size={20} /></button>
            ) : micOk ? (
              <button type="button" onClick={mic} aria-label="Ask by voice" aria-pressed={listening}
                className={`flex h-11 w-11 flex-none items-center justify-center rounded-full text-white ${listening ? "bg-saffron" : "bg-check"}`}><Mic size={20} /></button>
            ) : (
              <button type="submit" aria-label="Send question" className="flex h-11 w-11 flex-none items-center justify-center rounded-full bg-check text-white"><SendHorizontal size={20} /></button>
            )}
          </form>
        </div>
      </div>
    </div>
  );
}
