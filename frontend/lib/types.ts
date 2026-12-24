export type Role = "owner" | "ca" | "officer" | "dic";
export type Lang = "en" | "hi" | "mr";

export interface User { user_id: string; name: string; role: Role; unit_id: string | null }

export interface Step { task: string; agent: string; summary: string; source?: string }

export interface Issue { type: string; amount: number; rule: string; severity: string; vars: Record<string, unknown> }

export interface Fix {
  period: string;
  gstr3b_tax: { before: number; after: number };
  itc_claimed: { before: number; after: number };
  extra_tax_to_pay: number;
  itc_deferred: number;
  deferred_rule: string | null;
  supplier_message: string | null;
}

export interface Bill {
  supplier_name?: string; supplier_gstin?: string; invoice_no?: string; invoice_date?: string;
  description?: string; taxable_value?: number; cgst?: number; sgst?: number; igst?: number | null;
  total_tax?: number; checks?: string[];
}

/* What the privacy gateway decided for an AI step (no content, just the decision). */
export interface Security {
  decision: "ALLOW" | "SANITISE" | "BLOCK" | "HUMAN_REVIEW"; route: "external" | "local";
  masked: Record<string, number>; external_used: boolean; review_required: boolean; reasons: string[];
  request_id: string; policy_version: string;
}

export interface PreventPayload {
  bill: Bill; bill_source: string; security?: Security; issues: Issue[]; supplier: Record<string, unknown>; fix: Fix;
  message: Record<Lang, string>; return: Record<string, number | string>; result?: Record<string, unknown>;
}

export interface ResolvePayload {
  kind: string; deadline: string | null; explanation: Record<Lang, string>; reasons: string[]; cites: string[];
  draft_reply: string; evidence: string[]; source: string; draft_source: string; notice: string;
  edited_by?: string; result?: Record<string, unknown>; security?: Security;
}

export interface Case<P = PreventPayload | ResolvePayload> {
  case_id: number; unit_id: string; loop: "prevent" | "resolve" | "triage" | "protect"; task: string;
  status: string; payload: P; created_at: string; updated_at: string;
  approvals?: { user_id: string; role: string; decision: string; note: string | null; created_at: string }[];
  ledger?: LedgerEntry[];
}

export interface LedgerEntry {
  entry_id: number; created_at: string; actor: string; case_id?: number | null; action: string;
  detail: Record<string, unknown>; prev_hash?: string; hash: string;
}

export interface Reason { feature: string; reason: string; value: number; push: number }

export interface Unit {
  unit_id: string; gstin: string; looms: number; karigars: number; free_looms: number; score: number;
  track: "friction" | "review" | "fraud_review"; reasons: Reason[]; anonymous?: boolean; [k: string]: unknown;
}

export interface Kpis {
  fixed_before_filing: number; notices: number; units_suspended: number; officer_overrides: number;
  karigars_at_risk: number; karigars_protected: number;
}
