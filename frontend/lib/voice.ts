"use client";
/*
 * voice.ts — the browser does the speech (Web Speech API), the API does the thinking.
 * speak(): reads Hindi / Marathi / English aloud with the best matching installed voice.
 * listen(): turns the owner's speech into text (Chrome and Edge; others fall back to typing).
 */
import type { Lang } from "./types";

export const BCP47: Record<Lang, string> = { en: "en-IN", hi: "hi-IN", mr: "mr-IN" };

function pickVoice(lang: Lang): SpeechSynthesisVoice | null {
  const voices = typeof speechSynthesis !== "undefined" ? speechSynthesis.getVoices() : [];
  const want = BCP47[lang].toLowerCase();
  return voices.find(v => v.lang.toLowerCase() === want)
    || voices.find(v => v.lang.toLowerCase().startsWith(want.slice(0, 2)))
    // No Marathi voice installed: a Hindi voice reads Devanagari well enough.
    || (lang === "mr" ? voices.find(v => v.lang.toLowerCase().startsWith("hi")) : undefined)
    || null;
}

export function canSpeak() { return typeof window !== "undefined" && "speechSynthesis" in window; }

/* Voices load late in some browsers; wait for them once. */
export function voicesReady(): Promise<void> {
  if (!canSpeak()) return Promise.resolve();
  if (speechSynthesis.getVoices().length) return Promise.resolve();
  return new Promise(res => {
    const done = () => res();
    speechSynthesis.addEventListener("voiceschanged", done, { once: true });
    setTimeout(done, 1500);
  });
}

/* Is there a voice that can read this language? English always can; Hindi and Marathi need an Indian voice. */
export function hasVoice(lang: Lang) { return lang === "en" ? canSpeak() : !!pickVoice(lang); }

export const NO_VOICE: Record<Lang, string> = {
  en: "This browser can't read aloud.",
  hi: "This browser has no Hindi voice. Use Chrome or Edge, or add Hindi under Windows Settings, Time & language, Speech.",
  mr: "This browser has no Marathi or Hindi voice. Use Chrome or Edge, or add Hindi under Windows Settings, Time & language, Speech.",
};

export function speak(text: string, lang: Lang, onEnd?: () => void) {
  if (!canSpeak() || !hasVoice(lang)) return false;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text.replace(/₹/g, "रुपये ").replace(/\n+/g, ". "));
  u.lang = BCP47[lang];
  const v = pickVoice(lang);
  if (v) u.voice = v;
  u.rate = 0.95;
  u.onend = () => onEnd?.();
  u.onerror = () => onEnd?.();
  speechSynthesis.speak(u);
  return true;
}

export function stopSpeaking() { if (canSpeak()) speechSynthesis.cancel(); }

type Rec = { lang: string; interimResults: boolean; maxAlternatives: number; start(): void; stop(): void;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null; onend: (() => void) | null };

export function canListen() {
  return typeof window !== "undefined" && ("SpeechRecognition" in window || "webkitSpeechRecognition" in window);
}

export function listen(lang: Lang, onText: (t: string) => void, onDone: (err?: string) => void) {
  const W = window as unknown as { SpeechRecognition?: new () => Rec; webkitSpeechRecognition?: new () => Rec };
  const R = W.SpeechRecognition || W.webkitSpeechRecognition;
  if (!R) { onDone("Voice input isn't supported in this browser. Type your question instead."); return null; }
  const r = new R();
  r.lang = BCP47[lang]; r.interimResults = false; r.maxAlternatives = 1;
  r.onresult = e => onText(e.results[0][0].transcript);
  r.onerror = e => onDone(e.error === "not-allowed" ? "Allow the microphone to ask by voice." :
    e.error === "no-speech" ? "Didn't hear anything. Tap the mic and speak again." : "Voice input stopped. Try again.");
  r.onend = () => onDone();
  r.start();
  return r;
}
