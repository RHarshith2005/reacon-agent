"use client";

import { useState, useEffect, useCallback, useMemo } from "react";
import {
  RefreshCw,
  Loader2,
  Search,
  MessageSquare,
  Sparkles,
  TrendingUp,
  AlertTriangle,
  CheckCircle,
  XCircle,
  HelpCircle,
  Download,
  Sun,
  Moon,
  Calendar,
  Filter,
  ChevronDown,
  ChevronUp,
  BarChart3,
  Clock,
  Eye,
  EyeOff,
  AlertOctagon,
  Info,
  Copy,
  Check,
  FileText as FileIcon,
} from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Skeleton } from "@/components/ui/skeleton";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table";

import { fetchReport, runReconciliation, askQuestion, fetchDocuments, uploadDocument, downloadDocument, deleteDocument, downloadInvoicePdf, downloadReportPdf } from "@/lib/api";
import {
  ReconciliationReport,
  MatchedTransaction,
  ChatMessage,
  Classification,
  DocumentInfo,
} from "@/lib/types";
import {
  formatCurrency,
  formatCurrencySigned,
  getClassificationColor,
  getConfidenceColor,
  getConfidenceBadgeVariant,
  getRecommendationBadge,
  getVarianceColor,
  CHART_CATEGORIES,
  exportTransactionsToCSV,
  applyTheme,
  getSystemTheme,
} from "@/lib/utils";

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------
const EXCEPTION_CLASSIFICATIONS: Classification[] = [
  "EXCEPTION_UNRESOLVED",
  "INVESTIGATION_FAILED",
  "FLAG_FOR_HUMAN_REVIEW",
];

const SUGGESTED_QUESTIONS = [
  "Which transactions are still unresolved?",
  "Explain the biggest variance",
  "Show me all transactions that need human review",
  "What is the auto-reconciliation rate?",
  "Show pending settlements",
  "What's the summary?",
];

// ---------------------------------------------------------------------------
// Toast System
// ---------------------------------------------------------------------------
type ToastType = "success" | "error" | "info";

interface Toast {
  id: string;
  type: ToastType;
  message: string;
}

function ToastContainer({
  toasts,
  onDismiss,
}: {
  toasts: Toast[];
  onDismiss: (id: string) => void;
}) {
  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2">
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={`flex items-center gap-3 rounded-lg px-4 py-3 shadow-lg backdrop-blur-sm animate-in slide-in-from-right-8 duration-300 ${
            toast.type === "success"
              ? "bg-green-50 border border-green-200 dark:bg-green-900/50 dark:border-green-800"
              : toast.type === "error"
              ? "bg-red-50 border border-red-200 dark:bg-red-900/50 dark:border-red-800"
              : "bg-blue-50 border border-blue-200 dark:bg-blue-900/50 dark:border-blue-800"
          }`}
        >
          {toast.type === "success" && <CheckCircle className="h-5 w-5 text-green-600 dark:text-green-400" />}
          {toast.type === "error" && <XCircle className="h-5 w-5 text-red-600 dark:text-red-400" />}
          {toast.type === "info" && <Info className="h-5 w-5 text-blue-600 dark:text-blue-400" />}
          <span className="text-sm font-medium">{toast.message}</span>
          <button
            onClick={() => onDismiss(toast.id)}
            className="ml-2 text-muted-foreground hover:text-foreground"
          >
            ×
          </button>
        </div>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Error Boundary
// ---------------------------------------------------------------------------
function ErrorFallback({ error, reset }: { error: Error; reset: () => void }) {
  return (
    <div className="min-h-screen flex items-center justify-center bg-background">
      <Card className="max-w-md mx-auto">
        <CardContent className="p-8 text-center">
          <AlertOctagon className="mx-auto h-16 w-16 text-destructive mb-4" />
          <h2 className="text-xl font-bold mb-2">Something went wrong</h2>
          <p className="text-muted-foreground mb-6">
            {error.message || "An unexpected error occurred."}
          </p>
          <Button onClick={reset} size="lg">
            <RefreshCw className="h-4 w-4 mr-2" />
            Try Again
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Theme Toggle
// ---------------------------------------------------------------------------
function ThemeToggle({ theme, onToggle }: { theme: "light" | "dark"; onToggle: () => void }) {
  return (
    <Button
      variant="outline"
      size="icon"
      onClick={onToggle}
      className="h-9 w-9"
      title={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
    >
      {theme === "light" ? (
        <Moon className="h-4 w-4" />
      ) : (
        <Sun className="h-4 w-4" />
      )}
    </Button>
  );
}

// ---------------------------------------------------------------------------
// Copy to Clipboard
// ---------------------------------------------------------------------------
function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <Button variant="ghost" size="icon" className="h-6 w-6" onClick={handleCopy}>
      {copied ? (
        <Check className="h-3 w-3 text-green-500" />
      ) : (
        <Copy className="h-3 w-3" />
      )}
    </Button>
  );
}

// ---------------------------------------------------------------------------
// MetricCard
// ---------------------------------------------------------------------------
function MetricCard({
  label,
  value,
  delta,
  isHighlight = false,
  icon,
  color = "primary",
}: {
  label: string;
  value: string | number;
  delta?: string;
  isHighlight?: boolean;
  icon?: React.ReactNode;
  color?: "primary" | "success" | "warning" | "destructive";
}) {
  const colorClasses = {
    primary: "border-blue-200 bg-blue-50 dark:border-blue-800 dark:bg-blue-950/30",
    success: "border-green-200 bg-green-50 dark:border-green-800 dark:bg-green-950/30",
    warning: "border-amber-200 bg-amber-50 dark:border-amber-800 dark:bg-amber-950/30",
    destructive: "border-red-200 bg-red-50 dark:border-red-800 dark:bg-red-950/30",
  };

  return (
    <Card className={`${colorClasses[color]} relative overflow-hidden`}>
      <CardContent className="p-6">
        <div className="flex items-start justify-between">
          <div>
            <p className="text-sm font-medium text-muted-foreground">{label}</p>
            <p
              className={`${
                isHighlight ? "text-4xl" : "text-3xl"
              } font-bold text-foreground mt-1`}
            >
              {value}
            </p>
            {delta && <p className="text-sm text-muted-foreground mt-1">{delta}</p>}
          </div>
          {icon && <div className="text-3xl opacity-20">{icon}</div>}
        </div>
      </CardContent>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Timeline View
// ---------------------------------------------------------------------------
function TimelineView({ transactions }: { transactions: MatchedTransaction[] }) {
  const dateGroups = useMemo(() => {
    const groups: Record<string, MatchedTransaction[]> = {};
    transactions.forEach((t) => {
      const date = t.bank_date || t.settlement_date || t.ledger_date || "Unknown";
      if (!groups[date]) groups[date] = [];
      groups[date].push(t);
    });
    return Object.entries(groups)
      .sort(([a], [b]) => a.localeCompare(b))
      .slice(0, 14);
  }, [transactions]);

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-lg flex items-center gap-2">
          <Calendar className="h-5 w-5" />
          Transaction Timeline
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {dateGroups.map(([date, txns]) => {
            const exceptionCount = txns.filter((t) =>
              EXCEPTION_CLASSIFICATIONS.includes(t.classification)
            ).length;
            const totalCount = txns.length;
            const healthyPct = ((totalCount - exceptionCount) / totalCount) * 100;

            return (
              <div key={date} className="flex items-center gap-3">
                <div className="w-24 text-xs font-mono text-muted-foreground shrink-0">
                  {date}
                </div>
                <div className="flex-1">
                  <div className="h-6 bg-muted rounded-full overflow-hidden flex">
                    <div
                      className="h-full bg-green-500 transition-all"
                      style={{ width: `${healthyPct}%` }}
                    />
                    {exceptionCount > 0 && (
                      <div
                        className="h-full bg-red-500 transition-all"
                        style={{ width: `${(exceptionCount / totalCount) * 100}%` }}
                      />
                    )}
                  </div>
                </div>
                <div className="w-20 text-xs text-right">
                  <span className="text-muted-foreground">{totalCount} txn</span>
                  {exceptionCount > 0 && (
                    <span className="text-red-500 ml-1">({exceptionCount} ⚠)</span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// BreakdownChart (Enhanced with Recharts)
// ---------------------------------------------------------------------------
function BreakdownChart({ summary }: { summary: ReconciliationReport["summary"] }) {
  const data = CHART_CATEGORIES.map((cat) => ({
    label: cat.label,
    value: summary[cat.key as keyof typeof summary] as number,
    color: cat.color,
    status: cat.status,
  }));

  const total = data.reduce((sum, d) => sum + d.value, 0);

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-lg flex items-center gap-2">
          <BarChart3 className="h-5 w-5" />
          Transaction Breakdown
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-4">
          <div className="h-64 flex items-center justify-center">
            <svg viewBox="0 0 200 200" className="w-64 h-64" role="img" aria-label="Transaction breakdown donut chart">
              <circle
                cx="100"
                cy="100"
                r="80"
                fill="none"
                stroke="#e5e7eb"
                strokeWidth="60"
                className="dark:stroke-gray-800"
              />
              {data
                .filter((d) => d.value > 0)
                .map((segment, index) => {
                  const prevSegments = data
                    .slice(0, index)
                    .filter((d) => d.value > 0);
                  const startAngle =
                    -90 +
                    (prevSegments.reduce((sum, s) => sum + s.value, 0) / total) *
                      360;
                  const endAngle =
                    startAngle + (segment.value / total) * 360;
                  const largeArcFlag = segment.value / total > 0.5 ? 1 : 0;

                  const startX =
                    100 + 80 * Math.cos((startAngle * Math.PI) / 180);
                  const startY =
                    100 + 80 * Math.sin((startAngle * Math.PI) / 180);
                  const endX =
                    100 + 80 * Math.cos((endAngle * Math.PI) / 180);
                  const endY =
                    100 + 80 * Math.sin((endAngle * Math.PI) / 180);

                  return (
                    <path
                      key={segment.label}
                      d={`M ${startX} ${startY} A 80 80 0 ${largeArcFlag} 1 ${endX} ${endY}`}
                      fill="none"
                      stroke={segment.color}
                      strokeWidth="60"
                      strokeLinecap="round"
                    />
                  );
                })}
              {/* Center text */}
              <text
                x="100"
                y="95"
                textAnchor="middle"
                className="fill-foreground text-3xl font-bold"
                style={{ fontSize: "28px" }}
              >
                {summary.auto_reconciliation_rate_pct.toFixed(1)}%
              </text>
              <text
                x="100"
                y="115"
                textAnchor="middle"
                className="fill-muted-foreground"
                style={{ fontSize: "10px" }}
              >
                Auto-Recon Rate
              </text>
            </svg>
          </div>
          <div className="flex flex-wrap justify-center gap-3">
            {data
              .filter((d) => d.value > 0)
              .map((segment) => (
                <div key={segment.label} className="flex items-center gap-2">
                  <span
                    className="w-3 h-3 rounded-full"
                    style={{ backgroundColor: segment.color }}
                  />
                  <span className="text-sm font-medium">{segment.label}</span>
                  <span className="text-sm text-muted-foreground">
                    {segment.value} ({((segment.value / total) * 100).toFixed(1)}%)
                  </span>
                </div>
              ))}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Documents Tab
// ---------------------------------------------------------------------------
function DocumentsPanel({
  transactions,
  addToast,
}: {
  transactions: MatchedTransaction[];
  addToast: (type: ToastType, message: string) => void;
}) {
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [docFilter, setDocFilter] = useState<string>("all");
  const [uploadCategory, setUploadCategory] = useState("general");

  const loadDocs = useCallback(async () => {
    const docs = await fetchDocuments();
    setDocuments(docs);
  }, []);

  useEffect(() => {
    loadDocs();
  }, [loadDocs]);

  const handleUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setIsUploading(true);
    let successCount = 0;
    for (let i = 0; i < files.length; i++) {
      const result = await uploadDocument(files[i], uploadCategory);
      if (result.success) successCount++;
    }
    setIsUploading(false);
    if (successCount > 0) {
      addToast("success", `${successCount} file(s) uploaded successfully`);
      await loadDocs();
    } else {
      addToast("error", "Upload failed. Is the backend running?");
    }
  };

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    await handleUpload(e.dataTransfer.files);
  };

  const handleDelete = async (docId: string) => {
    const ok = await deleteDocument(docId);
    if (ok) {
      addToast("success", "Document deleted");
      await loadDocs();
    } else {
      addToast("error", "Failed to delete document");
    }
  };

  const filteredDocs = docFilter === "all"
    ? documents
    : documents.filter((d) => d.category === docFilter);

  const categories = [...new Set(documents.map((d) => d.category))];

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const formatDate = (iso: string) => {
    try {
      return new Date(iso).toLocaleString();
    } catch {
      return iso;
    }
  };

  const getFileIcon = (filename: string) => {
    const ext = filename.split(".").pop()?.toLowerCase();
    if (ext === "pdf") return "📄";
    if (ext === "csv") return "📊";
    if (ext === "xlsx" || ext === "xls") return "📈";
    if (ext === "png" || ext === "jpg" || ext === "jpeg") return "🖼️";
    if (ext === "doc" || ext === "docx") return "📝";
    return "📁";
  };

  return (
    <div className="space-y-4">
      {/* Upload Zone */}
      <Card>
        <CardContent className="p-6">
          <div
            className={`border-2 border-dashed rounded-xl p-8 text-center transition-all cursor-pointer ${
              dragActive
                ? "border-primary bg-primary/5 scale-[1.01]"
                : "border-muted-foreground/25 hover:border-primary/50 hover:bg-muted/30"
            }`}
            onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleDrop}
            onClick={() => document.getElementById("file-upload")?.click()}
          >
            <input
              id="file-upload"
              type="file"
              multiple
              className="hidden"
              onChange={(e) => handleUpload(e.target.files)}
              accept=".pdf,.csv,.xlsx,.xls,.doc,.docx,.png,.jpg,.jpeg,.txt,.json"
            />
            <div className="flex flex-col items-center gap-3">
              <div className="w-16 h-16 rounded-full bg-primary/10 flex items-center justify-center">
                <Download className="h-8 w-8 text-primary" />
              </div>
              <div>
                <p className="text-lg font-medium">
                  {isUploading ? "Uploading..." : "Drop files here or click to upload"}
                </p>
                <p className="text-sm text-muted-foreground mt-1">
                  PDF, CSV, Excel, images, documents — any file up to 50MB
                </p>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-sm text-muted-foreground">Category:</span>
                <select
                  value={uploadCategory}
                  onChange={(e) => { e.stopPropagation(); setUploadCategory(e.target.value); }}
                  onClick={(e) => e.stopPropagation()}
                  className="h-8 rounded-md border border-input bg-background px-2 text-sm"
                >
                  <option value="general">General</option>
                  <option value="invoices">Invoices</option>
                  <option value="receipts">Receipts</option>
                  <option value="statements">Bank Statements</option>
                  <option value="reports">Reports</option>
                  <option value="supporting">Supporting Docs</option>
                </select>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Quick Actions */}
      <div className="flex flex-wrap gap-2">
        <Button
          variant="outline"
          size="sm"
          onClick={async () => {
            addToast("info", "Generating report PDF...");
            await downloadReportPdf();
            addToast("success", "Report PDF downloaded");
          }}
          className="gap-1"
        >
          <Download className="h-4 w-4" />
          Download Full Report PDF
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={async () => {
            addToast("info", "Generating invoices...");
            for (const txn of transactions.slice(0, 5)) {
              await downloadInvoicePdf(txn.reference_id);
            }
            addToast("success", "Invoices downloaded");
          }}
          className="gap-1"
        >
          <Download className="h-4 w-4" />
          Download Top 5 Invoices
        </Button>
      </div>

      {/* Document List */}
      <Card>
        <CardHeader className="pb-2">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <CardTitle className="text-lg">
              Documents ({filteredDocs.length})
            </CardTitle>
            <div className="flex items-center gap-2">
              <select
                value={docFilter}
                onChange={(e) => setDocFilter(e.target.value)}
                className="h-8 rounded-md border border-input bg-background px-2 text-sm"
              >
                <option value="all">All Categories</option>
                {categories.map((c) => (
                  <option key={c} value={c}>
                    {c.charAt(0).toUpperCase() + c.slice(1)}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          {filteredDocs.length === 0 ? (
            <div className="text-center py-12 text-muted-foreground">
              <FileIcon className="mx-auto h-12 w-12 opacity-30 mb-3" />
              <p>No documents yet. Upload files or generate invoices above.</p>
            </div>
          ) : (
            <ScrollArea className="h-[400px]">
              <div className="space-y-2">
                {filteredDocs.map((doc) => (
                  <div
                    key={doc.id}
                    className="flex items-center gap-3 p-3 rounded-lg border hover:bg-muted/50 transition-colors group"
                  >
                    <span className="text-2xl shrink-0">{getFileIcon(doc.filename)}</span>
                    <div className="flex-1 min-w-0">
                      <p className="font-medium text-sm truncate">{doc.filename}</p>
                      <p className="text-xs text-muted-foreground">
                        {formatSize(doc.size_bytes)} • {doc.category} • {formatDate(doc.uploaded_at)}
                      </p>
                    </div>
                    <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-8 w-8"
                        onClick={() => downloadDocument(doc.id)}
                        title="Download"
                      >
                        <Download className="h-4 w-4" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-8 w-8 text-destructive hover:text-destructive"
                        onClick={() => handleDelete(doc.id)}
                        title="Delete"
                      >
                        <XCircle className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            </ScrollArea>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------------------
// ExceptionTable
// ---------------------------------------------------------------------------
function ExceptionTable({
  transactions,
  onRowClick,
  onExport,
}: {
  transactions: MatchedTransaction[];
  onRowClick: (txn: MatchedTransaction) => void;
  onExport: () => void;
}) {
  const [search, setSearch] = useState("");
  const [filterClass, setFilterClass] = useState<string>("All");
  const [sortField, setSortField] = useState<string>("variance");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  const filtered = useMemo(() => {
    let result = transactions;

    if (search) {
      result = result.filter((txn) =>
        txn.reference_id.toLowerCase().includes(search.toLowerCase())
      );
    }

    if (filterClass !== "All") {
      result = result.filter((txn) => txn.classification === filterClass);
    }

    result = [...result].sort((a, b) => {
      if (sortField === "variance") {
        const aVal = Math.abs(a.variance || 0);
        const bVal = Math.abs(b.variance || 0);
        return sortDir === "asc" ? aVal - bVal : bVal - aVal;
      }
      if (sortField === "confidence") {
        const aVal = a.agent_confidence || 0;
        const bVal = b.agent_confidence || 0;
        return sortDir === "asc" ? aVal - bVal : bVal - aVal;
      }
      return sortField === "ref"
        ? sortDir === "asc"
          ? a.reference_id.localeCompare(b.reference_id)
          : b.reference_id.localeCompare(a.reference_id)
        : 0;
    });

    return result;
  }, [transactions, search, filterClass, sortField, sortDir]);

  const exceptionTypes = [...new Set(transactions.map((t) => t.classification))];

  return (
    <Card>
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <CardTitle className="text-lg flex items-center gap-2">
            <AlertTriangle className="h-5 w-5" />
            Exceptions Requiring Review
          </CardTitle>
          <div className="flex items-center gap-2 flex-wrap">
            <Input
              placeholder="Search Reference ID..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-48"
            />
            <select
              value={filterClass}
              onChange={(e) => setFilterClass(e.target.value)}
              className="h-9 rounded-md border border-input bg-background px-3 text-sm"
            >
              <option value="All">All Types</option>
              {exceptionTypes.map((c) => (
                <option key={c} value={c}>
                  {getClassificationColor(c).label}
                </option>
              ))}
            </select>
            <select
              value={`${sortField}-${sortDir}`}
              onChange={(e) => {
                const [field, dir] = e.target.value.split("-");
                setSortField(field);
                setSortDir(dir as "asc" | "desc");
              }}
              className="h-9 rounded-md border border-input bg-background px-3 text-sm"
            >
              <option value="variance-desc">Variance (High→Low)</option>
              <option value="variance-asc">Variance (Low→High)</option>
              <option value="confidence-asc">Confidence (Low→High)</option>
              <option value="confidence-desc">Confidence (High→Low)</option>
              <option value="ref-asc">Reference ID (A→Z)</option>
            </select>
            <Button variant="outline" size="sm" onClick={onExport} className="gap-1">
              <Download className="h-4 w-4" />
              CSV
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        {filtered.length === 0 ? (
          <div className="text-center py-12">
            <CheckCircle className="mx-auto text-green-500 mb-3 h-12 w-12" />
            <h3 className="text-lg font-medium text-foreground">No exceptions found</h3>
            <p className="text-muted-foreground">
              All transactions have been reconciled automatically!
            </p>
          </div>
        ) : (
          <>
            <ScrollArea className="h-[400px]">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="w-[200px]">Reference ID</TableHead>
                    <TableHead className="w-[140px] text-right">Variance</TableHead>
                    <TableHead className="w-[180px]">Classification</TableHead>
                    <TableHead className="w-[280px]">Agent Explanation</TableHead>
                    <TableHead className="w-[120px] text-center">Confidence</TableHead>
                    <TableHead className="w-[140px]">Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filtered.map((txn) => (
                    <TableRow
                      key={txn.reference_id}
                      onClick={() => onRowClick(txn)}
                      className="cursor-pointer hover:bg-muted/50 transition-colors"
                    >
                      <TableCell className="font-mono font-medium">
                        <div className="flex items-center gap-1">
                          {txn.reference_id}
                          <CopyButton text={txn.reference_id} />
                        </div>
                      </TableCell>
                      <TableCell
                        className="text-right font-mono"
                        style={{ color: getVarianceColor(txn.variance) }}
                      >
                        {txn.variance !== null
                          ? formatCurrencySigned(txn.variance)
                          : "—"}
                      </TableCell>
                      <TableCell>
                        <Badge variant="outline" className="text-xs">
                          {getClassificationColor(txn.classification).label}
                        </Badge>
                      </TableCell>
                      <TableCell className="max-w-[280px] truncate text-muted-foreground text-sm">
                        {txn.agent_explanation || "—"}
                      </TableCell>
                      <TableCell className="text-center">
                        <Badge variant={getConfidenceBadgeVariant(txn.agent_confidence)}>
                          {txn.agent_confidence !== null
                            ? `${txn.agent_confidence}%`
                            : "—"}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        <Badge variant={getRecommendationBadge(txn.agent_recommendation).variant}>
                          {getRecommendationBadge(txn.agent_recommendation).label}
                        </Badge>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </ScrollArea>
            <p className="text-xs text-muted-foreground mt-2 text-right">
              Showing {filtered.length} of {transactions.length} exceptions
            </p>
          </>
        )}
      </CardContent>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// ExceptionDetailDialog
// ---------------------------------------------------------------------------
function ExceptionDetailDialog({
  transaction,
  open,
  onOpenChange,
}: {
  transaction: MatchedTransaction | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  if (!transaction) return null;

  const { bg, text, border, label } = getClassificationColor(transaction.classification);
  const { label: recLabel, variant: recVariant } = getRecommendationBadge(
    transaction.agent_recommendation
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-4xl max-h-[90vh] overflow-hidden">
        <DialogHeader>
          <DialogTitle className="flex items-center justify-between">
            <span>Exception Details</span>
            <div className="flex items-center gap-2">
              <Badge variant="outline" className={`${bg} ${text} ${border}`}>
                {label}
              </Badge>
            </div>
          </DialogTitle>
          <DialogDescription className="flex items-center justify-between">
            <span>{transaction.reference_id} • {recLabel}</span>
            <Button
              variant="outline"
              size="sm"
              className="gap-1"
              onClick={() => downloadInvoicePdf(transaction.reference_id)}
            >
              <Download className="h-3 w-3" />
              Invoice PDF
            </Button>
          </DialogDescription>
        </DialogHeader>

        <div className="grid grid-cols-3 gap-4 py-4">
          {/* Bank Statement */}
          <Card className="border-blue-200 bg-blue-50 dark:border-blue-800 dark:bg-blue-950/30">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2 text-blue-800 dark:text-blue-300">
                <HelpCircle className="h-4 w-4" /> Bank Statement
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <div>
                <p className="text-xs text-muted-foreground">Amount Received</p>
                <p className="font-mono text-lg font-semibold">
                  {formatCurrency(transaction.bank_amount)}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Date</p>
                <p className="font-mono">{transaction.bank_date || "—"}</p>
              </div>
            </CardContent>
          </Card>

          {/* Settlement Report */}
          <Card className="border-amber-200 bg-amber-50 dark:border-amber-800 dark:bg-amber-950/30">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2 text-amber-800 dark:text-amber-300">
                <HelpCircle className="h-4 w-4" /> Settlement Report
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <div>
                <p className="text-xs text-muted-foreground">Gross Amount</p>
                <p className="font-mono text-lg font-semibold">
                  {formatCurrency(transaction.settlement_gross)}
                </p>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <p className="text-xs text-muted-foreground">Fee</p>
                  <p className="font-mono">{formatCurrency(transaction.settlement_fee)}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Net Settled</p>
                  <p className="font-mono font-semibold">
                    {formatCurrency(transaction.settlement_net)}
                  </p>
                </div>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Settlement Date</p>
                <p className="font-mono">{transaction.settlement_date || "—"}</p>
              </div>
            </CardContent>
          </Card>

          {/* Merchant Ledger */}
          <Card className="border-green-200 bg-green-50 dark:border-green-800 dark:bg-green-950/30">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2 text-green-800 dark:text-green-300">
                <HelpCircle className="h-4 w-4" /> Merchant Ledger
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <div>
                <p className="text-xs text-muted-foreground">Ledger Amount</p>
                <p className="font-mono text-lg font-semibold">
                  {formatCurrency(transaction.ledger_amount)}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Order Date</p>
                <p className="font-mono">{transaction.ledger_date || "—"}</p>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Variance callout */}
        {transaction.variance !== null && transaction.variance !== 0 && (
          <div className="mx-1 p-3 rounded-lg bg-muted/50 border flex items-center justify-between">
            <span className="text-sm font-medium">Variance (Ledger − Gross)</span>
            <span
              className="text-lg font-bold font-mono"
              style={{ color: getVarianceColor(transaction.variance) }}
            >
              {formatCurrencySigned(transaction.variance)}
            </span>
          </div>
        )}

        <div className="pt-2">
          <Card
            className={
              transaction.agent_recommendation === "AUTO_RESOLVE"
                ? "border-green-200 bg-green-50 dark:border-green-800 dark:bg-green-950/30"
                : "border-amber-200 bg-amber-50 dark:border-amber-800 dark:bg-amber-950/30"
            }
          >
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2">
                <Sparkles className="h-4 w-4" /> AI Agent Analysis
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center gap-4">
                <Badge variant={recVariant}>{recLabel}</Badge>
                <span
                  className="text-sm"
                  style={{ color: getConfidenceColor(transaction.agent_confidence) }}
                >
                  Confidence:{" "}
                  {transaction.agent_confidence !== null
                    ? `${transaction.agent_confidence}%`
                    : "—"}
                </span>
              </div>

              <div className="p-4 bg-background rounded-lg border">
                <p className="text-sm font-medium mb-2">Proposed Explanation:</p>
                <p className="text-sm text-foreground whitespace-pre-wrap">
                  {transaction.agent_explanation || "No explanation provided"}
                </p>
              </div>

              {transaction.classification === "INVESTIGATION_FAILED" && (
                <div className="p-4 bg-red-50 border border-red-200 rounded-lg dark:bg-red-950/30 dark:border-red-800">
                  <p className="text-sm text-red-800 dark:text-red-300">
                    <XCircle className="inline h-4 w-4 mr-1" />
                    The AI agent could not complete analysis. Manual investigation required.
                  </p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </DialogContent>
    </Dialog>
  );
}

// ---------------------------------------------------------------------------
// ChatPanel
// ---------------------------------------------------------------------------
function ChatPanel({ addToast }: { addToast: (type: ToastType, message: string) => void }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (question: string) => {
    if (!question.trim() || isLoading) return;

    const userMessage: ChatMessage = {
      id: Date.now().toString(),
      role: "user",
      content: question,
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setIsLoading(true);

    try {
      const answer = await askQuestion(question);
      const assistantMessage: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: answer,
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, assistantMessage]);
    } catch (error) {
      const errorMessage: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: "Sorry, I couldn't process your question. Please try again.",
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, errorMessage]);
      addToast("error", "Failed to get answer. Is the backend running?");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <Card className="h-full flex flex-col">
      <CardHeader className="pb-2">
        <CardTitle className="text-lg flex items-center gap-2">
          <MessageSquare className="h-5 w-5" />
          Ask the Auditor Agent
        </CardTitle>
      </CardHeader>
      <CardContent className="flex-1 flex flex-col min-h-0">
        <ScrollArea className="flex-1 pr-2">
          <div className="space-y-4 pb-4">
            {messages.length === 0 ? (
              <div className="text-center text-muted-foreground py-8">
                <MessageSquare className="mx-auto h-12 w-12 opacity-30 mb-3" />
                <p className="text-sm">Ask me anything about the reconciliation results</p>
                <p className="text-xs mt-2 opacity-60">
                  Works offline with rule-based answers. Add NVIDIA_API_KEY for LLM-powered responses.
                </p>
              </div>
            ) : (
              messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                >
                  <div
                    className={`max-w-[80%] rounded-2xl px-4 py-2 ${
                      msg.role === "user"
                        ? "bg-primary text-primary-foreground rounded-tr-none"
                        : "bg-muted rounded-tl-none"
                    }`}
                  >
                    <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                  </div>
                </div>
              ))
            )}
            {isLoading && (
              <div className="flex justify-start">
                <div className="bg-muted rounded-2xl rounded-tl-none px-4 py-2">
                  <div className="flex gap-1">
                    <span
                      className="w-2 h-2 bg-muted-foreground/50 rounded-full animate-bounce"
                      style={{ animationDelay: "0ms" }}
                    />
                    <span
                      className="w-2 h-2 bg-muted-foreground/50 rounded-full animate-bounce"
                      style={{ animationDelay: "150ms" }}
                    />
                    <span
                      className="w-2 h-2 bg-muted-foreground/50 rounded-full animate-bounce"
                      style={{ animationDelay: "300ms" }}
                    />
                  </div>
                </div>
              </div>
            )}
          </div>
        </ScrollArea>

        <div className="space-y-2 pt-4 border-t">
          <div className="flex flex-wrap gap-2">
            {SUGGESTED_QUESTIONS.map((q) => (
              <Button
                key={q}
                variant="outline"
                size="sm"
                onClick={() => handleSubmit(q)}
                disabled={isLoading}
                className="h-8 text-xs"
              >
                {q}
              </Button>
            ))}
          </div>
          <div className="flex gap-2">
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSubmit(input)}
              placeholder="Ask a question..."
              disabled={isLoading}
              className="flex-1"
            />
            <Button
              onClick={() => handleSubmit(input)}
              disabled={isLoading || !input.trim()}
              size="icon"
            >
              <MessageSquare className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Header
// ---------------------------------------------------------------------------
function Header({
  onRunReconciliation,
  isRunning,
  theme,
  onThemeToggle,
}: {
  onRunReconciliation: () => void;
  isRunning: boolean;
  theme: "light" | "dark";
  onThemeToggle: () => void;
}) {
  return (
    <header className="border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60 sticky top-0 z-40">
      <div className="container mx-auto px-4 py-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-foreground flex items-center gap-2">
              <span className="text-3xl">💰</span>
              AI Finance Controller
            </h1>
            <p className="text-muted-foreground text-sm mt-0.5">
              Multi-Source Reconciliation Agent — Bank, Settlement & Ledger matching
              with AI exception investigation
            </p>
          </div>
          <div className="flex items-center gap-2">
            <ThemeToggle theme={theme} onToggle={onThemeToggle} />
            <Button
              onClick={onRunReconciliation}
              disabled={isRunning}
              size="lg"
              className="gap-2 bg-primary hover:bg-primary/90 text-primary-foreground shadow-lg hover:shadow-xl transition-all duration-200"
            >
              {isRunning ? (
                <>
                  <Loader2 className="h-5 w-5 animate-spin" />
                  Running...
                </>
              ) : (
                <>
                  <RefreshCw className="h-5 w-5" />
                  Run Reconciliation
                </>
              )}
            </Button>
          </div>
        </div>
      </div>
    </header>
  );
}

// ---------------------------------------------------------------------------
// SummaryCards
// ---------------------------------------------------------------------------
function SummaryCards({ summary }: { summary: ReconciliationReport["summary"] }) {
  const autoRate = summary.auto_reconciliation_rate_pct;
  const total = summary.total_transactions;
  const autoMatched = summary.auto_matched + summary.auto_matched_fee_adjusted;
  const pending = summary.pending_settlement;
  const unresolved = summary.unresolved_needs_human;

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
      <MetricCard
        label="Total Processed"
        value={total.toLocaleString()}
        icon={<TrendingUp className="h-8 w-8" />}
      />
      <MetricCard
        label="Auto-Reconciliation Rate"
        value={`${autoRate.toFixed(1)}%`}
        delta="Headline metric"
        isHighlight
        icon={<CheckCircle className="h-10 w-10" />}
        color="success"
      />
      <MetricCard
        label="Auto Matched"
        value={autoMatched.toLocaleString()}
        delta={`${((autoMatched / total) * 100).toFixed(1)}% of total`}
        icon={<CheckCircle className="h-8 w-8" />}
        color="primary"
      />
      <MetricCard
        label="Pending Settlement"
        value={pending.toLocaleString()}
        delta={`${pending} in transit (T+2)`}
        icon={<AlertTriangle className="h-8 w-8" />}
        color="warning"
      />
      <MetricCard
        label="Needs Human Review"
        value={unresolved.toLocaleString()}
        delta={`${((unresolved / total) * 100).toFixed(1)}% of total`}
        icon={<XCircle className="h-8 w-8" />}
        color="destructive"
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// Loading Skeleton
// ---------------------------------------------------------------------------
function LoadingSkeleton() {
  return (
    <div className="min-h-screen bg-background">
      <div className="container mx-auto px-4 py-8 space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <Skeleton className="h-8 w-64 mb-2" />
            <Skeleton className="h-4 w-96" />
          </div>
          <Skeleton className="h-10 w-40" />
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          {[1, 2, 3, 4, 5].map((i) => (
            <Card key={i}>
              <CardContent className="p-6">
                <Skeleton className="h-4 w-3/4 mb-3" />
                <Skeleton className="h-8 w-1/2" />
              </CardContent>
            </Card>
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <Card className="lg:col-span-2">
            <CardContent className="p-6 h-80">
              <Skeleton className="h-full w-full rounded-lg" />
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-6 h-80">
              <Skeleton className="h-full w-full rounded-lg" />
            </CardContent>
          </Card>
        </div>
        <Card>
          <CardContent className="p-6 h-64">
            <Skeleton className="h-full w-full rounded-lg" />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main Dashboard
// ---------------------------------------------------------------------------

export default function Dashboard() {
  const [report, setReport] = useState<ReconciliationReport | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedException, setSelectedException] = useState<MatchedTransaction | null>(null);
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [activeTab, setActiveTab] = useState("charts");

  // Initialize theme
  useEffect(() => {
    const saved = localStorage.getItem("theme") as "light" | "dark" | null;
    const initial = saved || getSystemTheme();
    setTheme(initial);
    applyTheme(initial);
  }, []);

  const toggleTheme = useCallback(() => {
    const next = theme === "light" ? "dark" : "light";
    setTheme(next);
    applyTheme(next);
    localStorage.setItem("theme", next);
  }, [theme]);

  const addToast = useCallback((type: ToastType, message: string) => {
    const id = Date.now().toString();
    setToasts((prev) => [...prev, { id, type, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4000);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const loadReport = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    const data = await fetchReport();
    setReport(data);
    setIsLoading(false);
    if (!data) {
      setError("No report found. Click 'Run Reconciliation' to generate one.");
    } else {
      addToast("success", "Report loaded successfully");
    }
  }, [addToast]);

  const handleRunReconciliation = async () => {
    setIsRunning(true);
    addToast("info", "Running reconciliation pipeline...");
    const result = await runReconciliation();
    setIsRunning(false);
    if (result.success) {
      addToast("success", "Reconciliation completed! Refreshing report...");
      await loadReport();
    } else {
      setError(result.message || "Failed to run reconciliation");
      addToast("error", result.message || "Pipeline failed");
    }
  };

  const handleExportCSV = useCallback(() => {
    if (!report) return;
    exportTransactionsToCSV(report.transactions);
    addToast("success", "CSV exported successfully");
  }, [report, addToast]);

  const handleExportExceptions = useCallback(() => {
    if (!report) return;
    const exceptions = report.transactions.filter((t) =>
      EXCEPTION_CLASSIFICATIONS.includes(t.classification)
    );
    exportTransactionsToCSV(exceptions, "exceptions_report.csv");
    addToast("success", "Exceptions CSV exported");
  }, [report, addToast]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  const exceptionTransactions = useMemo(
    () =>
      report?.transactions.filter((txn) =>
        EXCEPTION_CLASSIFICATIONS.includes(txn.classification)
      ) || [],
    [report]
  );

  if (isLoading) return <LoadingSkeleton />;

  return (
    <div className="min-h-screen bg-background">
      <ToastContainer toasts={toasts} onDismiss={dismissToast} />

      <Header
        onRunReconciliation={handleRunReconciliation}
        isRunning={isRunning}
        theme={theme}
        onThemeToggle={toggleTheme}
      />

      <main className="container mx-auto px-4 py-8 space-y-6">
        {error && !report && (
          <Card className="border-destructive bg-destructive/10">
            <CardContent className="p-8 text-center">
              <AlertOctagon className="mx-auto h-16 w-16 text-destructive mb-4" />
              <h2 className="text-xl font-bold mb-2">No Report Available</h2>
              <p className="text-muted-foreground mb-6">{error}</p>
              <Button onClick={handleRunReconciliation} disabled={isRunning} size="lg">
                {isRunning ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin mr-2" />
                    Running...
                  </>
                ) : (
                  <>
                    <RefreshCw className="h-4 w-4 mr-2" />
                    Run Reconciliation
                  </>
                )}
              </Button>
            </CardContent>
          </Card>
        )}

        {report && (
          <>
            <SummaryCards summary={report.summary} />

            <Tabs value={activeTab} onValueChange={setActiveTab}>
              <TabsList>
                <TabsTrigger value="charts">
                  <BarChart3 className="h-4 w-4 mr-1" />
                  Charts & Timeline
                </TabsTrigger>
                <TabsTrigger value="exceptions">
                  <AlertTriangle className="h-4 w-4 mr-1" />
                  Exceptions ({exceptionTransactions.length})
                </TabsTrigger>
                <TabsTrigger value="all">
                  <Eye className="h-4 w-4 mr-1" />
                  All Transactions ({report.transactions.length})
                </TabsTrigger>
                <TabsTrigger value="documents">
                  <FileIcon className="h-4 w-4 mr-1" />
                  Documents
                </TabsTrigger>
              </TabsList>

              <TabsContent value="charts" className="space-y-4 mt-4">
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                  <div className="lg:col-span-2">
                    <BreakdownChart summary={report.summary} />
                  </div>
                  <ChatPanel addToast={addToast} />
                </div>
                <TimelineView transactions={report.transactions} />
              </TabsContent>

              <TabsContent value="exceptions" className="mt-4">
                <ExceptionTable
                  transactions={exceptionTransactions}
                  onRowClick={setSelectedException}
                  onExport={handleExportExceptions}
                />
              </TabsContent>

              <TabsContent value="all" className="mt-4">
                <Card>
                  <CardHeader className="pb-2">
                    <div className="flex items-center justify-between">
                      <CardTitle className="text-lg">All Transactions</CardTitle>
                      <Button variant="outline" size="sm" onClick={handleExportCSV} className="gap-1">
                        <Download className="h-4 w-4" />
                        Export All CSV
                      </Button>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <ScrollArea className="h-[500px]">
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHead>Reference ID</TableHead>
                            <TableHead>Classification</TableHead>
                            <TableHead className="text-right">Bank</TableHead>
                            <TableHead className="text-right">Settlement Net</TableHead>
                            <TableHead className="text-right">Ledger</TableHead>
                            <TableHead className="text-right">Variance</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {report.transactions.map((txn) => (
                            <TableRow
                              key={txn.reference_id}
                              onClick={() => setSelectedException(txn)}
                              className="cursor-pointer hover:bg-muted/50"
                            >
                              <TableCell className="font-mono text-sm">
                                {txn.reference_id}
                              </TableCell>
                              <TableCell>
                                <Badge variant="outline" className="text-xs">
                                  {getClassificationColor(txn.classification).label}
                                </Badge>
                              </TableCell>
                              <TableCell className="text-right font-mono text-sm">
                                {formatCurrency(txn.bank_amount)}
                              </TableCell>
                              <TableCell className="text-right font-mono text-sm">
                                {formatCurrency(txn.settlement_net)}
                              </TableCell>
                              <TableCell className="text-right font-mono text-sm">
                                {formatCurrency(txn.ledger_amount)}
                              </TableCell>
                              <TableCell
                                className="text-right font-mono text-sm"
                                style={{ color: getVarianceColor(txn.variance) }}
                              >
                                {txn.variance !== null
                                  ? formatCurrencySigned(txn.variance)
                                  : "—"}
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    </ScrollArea>
                  </CardContent>
                </Card>
              </TabsContent>
            </Tabs>

              <TabsContent value="documents" className="mt-4">
                <DocumentsPanel
                  transactions={report.transactions}
                  addToast={addToast}
                />
              </TabsContent>

            <ExceptionDetailDialog
              transaction={selectedException}
              open={!!selectedException}
              onOpenChange={(open) => !open && setSelectedException(null)}
            />
          </>
        )}
      </main>

      <footer className="border-t py-4 px-4 text-center text-sm text-muted-foreground">
        <p>AI Finance Controller v2.0 • Built with Next.js, FastAPI & AI</p>
        <p className="text-xs mt-1 opacity-60">Razorpay AI Buildathon 2026 • Track 4</p>
      </footer>
    </div>
  );
}
