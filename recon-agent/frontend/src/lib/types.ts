export type Classification =
  | "AUTO_MATCHED"
  | "AUTO_MATCHED_FEE_ADJUSTED"
  | "PENDING_SETTLEMENT"
  | "DUPLICATE_FLAG"
  | "EXCEPTION_UNRESOLVED"
  | "INVESTIGATION_FAILED"
  | "RESOLVED_BY_AGENT"
  | "FLAG_FOR_HUMAN_REVIEW";

export type AgentRecommendation = "AUTO_RESOLVE" | "FLAG_FOR_HUMAN_REVIEW";

export interface MatchedTransaction {
  reference_id: string;
  classification: Classification;
  bank_amount: number | null;
  settlement_gross: number | null;
  settlement_fee: number | null;
  settlement_net: number | null;
  ledger_amount: number | null;
  variance: number | null;
  settlement_date: string | null;
  bank_date: string | null;
  ledger_date: string | null;
  agent_explanation: string | null;
  agent_confidence: number | null;
  agent_recommendation: AgentRecommendation | null;
}

export interface ReconciliationSummary {
  total_transactions: number;
  auto_matched: number;
  auto_matched_fee_adjusted: number;
  pending_settlement: number;
  duplicate_flags: number;
  resolved_by_agent: number;
  unresolved_needs_human: number;
  auto_reconciliation_rate_pct: number;
}

export interface ReconciliationReport {
  summary: ReconciliationSummary;
  transactions: MatchedTransaction[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: Date;
}

export interface AskResponse {
  answer: string;
}

export interface DocumentInfo {
  id: string;
  filename: string;
  stored_name: string;
  category: string;
  size_bytes: number;
  path: string;
  uploaded_at: string;
}
