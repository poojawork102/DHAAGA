export function LogoMark({ size = 32 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden="true">
      <rect x="9" y="5" width="22" height="4" rx="1.5" fill="#231C55" />
      <rect x="9" y="31" width="22" height="4" rx="1.5" fill="#231C55" />
      <rect x="12" y="9" width="16" height="22" fill="#F26A1B" />
      {[12, 16, 20, 24, 28].map(y => <line key={y} x1="12" x2="28" y1={y} y2={y} stroke="#B8480B" strokeWidth="1" />)}
      <path d="M28 22 C 33 24, 35 28, 38 30" stroke="#F26A1B" strokeWidth="2" fill="none" strokeLinecap="round" />
      <path d="M26 33 l3 3 l7 -8" stroke="#2E9E5B" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Wordmark({ light = false }: { light?: boolean }) {
  return (
    <span className="flex items-center gap-2">
      <LogoMark />
      <span className="display text-2xl font-bold leading-none" style={{ color: light ? "#fff" : "#231C55" }}>DHAAGA</span>
    </span>
  );
}
