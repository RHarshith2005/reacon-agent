import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

import { Classification, AgentRecommendation, MatchedTransaction } from "@/lib/types";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatCurrency(amount: number | null): string {
  if (amount === null || amount === undefined) return "—";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(amount);
}

export function formatCurrencySigned(amount: number | null): string {
  if (amount === null || amount === undefined) return "—";
  const sign = amount > 0 ? "+" : "";
  return `${sign}${formatCurrency(amount)}`;
}

export function getClassificationColor(classification: Classification): {
  bg: string;
  text: string;
  border: string;
  label: string;
} {
  const colors: Record<Classification, { bg: string; text: string; border: string; label: string }> = {
    AUTO_MATCHED: { bg: "bg-green-100 dark:bg-green-900/30", text: "text-green-800 dark:text-green-300", border: "border-green-200 dark:border-green-800", label: "Auto Matched" },
    AUTO_MATCHED_FEE_ADJUSTED: { bg: "bg-blue-100 dark:bg-blue-900/30", text: "text-blue-800 dark:text-blue-300", border: "border-blue-200 dark:border-blue-800", label: "Fee Adjusted" },
    PENDING_SETTLEMENT: { bg: "bg-cyan-100 dark:bg-cyan-900/30", text: "text-cyan-800 dark:text-cyan-300", border: "border-cyan-200 dark:border-cyan-800", label: "Pending Settlement" },
    DUPLICATE_FLAG: { bg: "bg-orange-100 dark:bg-orange-900/30", text: "text-orange-800 dark:text-orange-300", border: "border-orange-200 dark:border-orange-800", label: "Duplicate" },
    EXCEPTION_UNRESOLVED: { bg: "bg-red-100 dark:bg-red-900/30", text: "text-red-800 dark:text-red-300", border: "border-red-200 dark:border-red-800", label: "Unresolved" },
    INVESTIGATION_FAILED: { bg: "bg-red-100 dark:bg-red-900/30", text: "text-red-800 dark:text-red-300", border: "border-red-200 dark:border-red-800", label: "Failed" },
    RESOLVED_BY_AGENT: { bg: "bg-emerald-100 dark:bg-emerald-900/30", text: "text-emerald-800 dark:text-emerald-300", border: "border-emerald-200 dark:border-emerald-800", label: "Agent Resolved" },
    FLAG_FOR_HUMAN_REVIEW: { bg: "bg-amber-100 dark:bg-amber-900/30", text: "text-amber-800 dark:text-amber-300", border: "border-amber-200 dark:border-amber-800", label: "Needs Review" },
  };
  return colors[classification] || { bg: "bg-gray-100 dark:bg-gray-800", text: "text-gray-800 dark:text-gray-300", border: "border-gray-200 dark:border-gray-700", label: classification };
}

export function getConfidenceColor(confidence: number | null): string {
  if (confidence === null) return "text-gray-500";
  if (confidence >= 70) return "text-green-600 dark:text-green-400";
  if (confidence >= 40) return "text-amber-600 dark:text-amber-400";
  return "text-red-600 dark:text-red-400";
}

export function getConfidenceBadgeVariant(confidence: number | null): "success" | "warning" | "destructive" | "default" {
  if (confidence === null) return "default";
  if (confidence >= 70) return "success";
  if (confidence >= 40) return "warning";
  return "destructive";
}

export function getRecommendationBadge(recommendation: AgentRecommendation | null): {
  label: string;
  variant: "success" | "warning" | "default";
} {
  if (!recommendation) return { label: "—", variant: "default" };
  if (recommendation === "AUTO_RESOLVE") return { label: "Auto-Resolved", variant: "success" };
  return { label: "Needs Review", variant: "warning" };
}

export function getVarianceColor(variance: number | null): string {
  if (variance === null || variance === 0) return "text-gray-500";
  if (variance > 0) return "text-red-600 dark:text-red-400";
  return "text-green-600 dark:text-green-400";
}

const CLASSIFICATION_ORDER: Record<Classification, number> = {
  AUTO_MATCHED: 1,
  AUTO_MATCHED_FEE_ADJUSTED: 2,
  PENDING_SETTLEMENT: 3,
  RESOLVED_BY_AGENT: 4,
  DUPLICATE_FLAG: 5,
  FLAG_FOR_HUMAN_REVIEW: 6,
  EXCEPTION_UNRESOLVED: 7,
  INVESTIGATION_FAILED: 8,
};

export function sortTransactionsByClassification(transactions: Array<{ classification: Classification }>) {
  return [...transactions].sort((a, b) =>
    CLASSIFICATION_ORDER[a.classification] - CLASSIFICATION_ORDER[b.classification]
  );
}

export const CHART_CATEGORIES = [
  { key: "auto_matched", label: "Auto Matched", color: "#22c55e", status: "healthy" },
  { key: "auto_matched_fee_adjusted", label: "Fee Adjusted", color: "#3b82f6", status: "healthy" },
  { key: "pending_settlement", label: "Pending Settlement", color: "#06b6d4", status: "healthy" },
  { key: "resolved_by_agent", label: "Agent Resolved", color: "#10b981", status: "healthy" },
  { key: "duplicate_flags", label: "Duplicates", color: "#f97316", status: "attention" },
  { key: "unresolved_needs_human", label: "Unresolved", color: "#ef4444", status: "attention" },
] as const;

// ---------------------------------------------------------------------------
// CSV Export
// ---------------------------------------------------------------------------
export function exportTransactionsToCSV(transactions: MatchedTransaction[], filename: string = "reconciliation_report.csv") {
  const headers = [
    "Reference ID",
    "Classification",
    "Bank Amount",
    "Settlement Gross",
    "Settlement Fee",
    "Settlement Net",
    "Ledger Amount",
    "Variance",
    "Settlement Date",
    "Bank Date",
    "Ledger Date",
    "Agent Explanation",
    "Agent Confidence",
    "Agent Recommendation",
  ];

  const rows = transactions.map((t) => [
    t.reference_id,
    getClassificationColor(t.classification).label,
    t.bank_amount ?? "",
    t.settlement_gross ?? "",
    t.settlement_fee ?? "",
    t.settlement_net ?? "",
    t.ledger_amount ?? "",
    t.variance ?? "",
    t.settlement_date ?? "",
    t.bank_date ?? "",
    t.ledger_date ?? "",
    t.agent_explanation ?? "",
    t.agent_confidence ?? "",
    t.agent_recommendation ?? "",
  ]);

  const csv = [headers.join(","), ...rows.map((r) => r.map((v) => `"${v}"`).join(","))].join("\n");

  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = filename;
  link.click();
  URL.revokeObjectURL(link.href);
}

// ---------------------------------------------------------------------------
// Dark mode helpers
// ---------------------------------------------------------------------------
export function getSystemTheme(): "light" | "dark" {
  if (typeof window === "undefined") return "light";
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function applyTheme(theme: "light" | "dark") {
  if (theme === "dark") {
    document.documentElement.classList.add("dark");
  } else {
    document.documentElement.classList.remove("dark");
  }
}
