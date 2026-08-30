import { ReconciliationReport, AskResponse, DocumentInfo } from "@/lib/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

// ---------------------------------------------------------------------------
// Report endpoints
// ---------------------------------------------------------------------------
export async function fetchReport(): Promise<ReconciliationReport | null> {
  try {
    const response = await fetch(`${API_URL}/api/report`, {
      cache: "no-store",
    });
    if (!response.ok) {
      if (response.status === 404) return null;
      throw new Error(`Failed to fetch report: ${response.statusText}`);
    }
    return response.json();
  } catch (error) {
    console.error("Error fetching report:", error);
    return null;
  }
}

export async function runReconciliation(): Promise<{ success: boolean; message?: string }> {
  try {
    const response = await fetch(`${API_URL}/api/run-reconciliation`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
    });
    if (!response.ok) {
      throw new Error(`Failed to run reconciliation: ${response.statusText}`);
    }
    return { success: true };
  } catch (error) {
    console.error("Error running reconciliation:", error);
    return { success: false, message: error instanceof Error ? error.message : "Unknown error" };
  }
}

export async function askQuestion(question: string): Promise<string> {
  try {
    const response = await fetch(`${API_URL}/api/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    if (!response.ok) {
      throw new Error(`Failed to ask question: ${response.statusText}`);
    }
    const data: AskResponse = await response.json();
    return data.answer;
  } catch (error) {
    console.error("Error asking question:", error);
    return "Sorry, I couldn't process your question. Please try again.";
  }
}

// ---------------------------------------------------------------------------
// Document endpoints
// ---------------------------------------------------------------------------
export async function fetchDocuments(category?: string): Promise<DocumentInfo[]> {
  try {
    const url = category
      ? `${API_URL}/api/documents?category=${category}`
      : `${API_URL}/api/documents`;
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) throw new Error(`Failed to fetch documents: ${response.statusText}`);
    const data = await response.json();
    return data.documents || [];
  } catch (error) {
    console.error("Error fetching documents:", error);
    return [];
  }
}

export async function uploadDocument(
  file: File,
  category: string = "general"
): Promise<{ success: boolean; document?: DocumentInfo; error?: string }> {
  try {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("category", category);

    const response = await fetch(`${API_URL}/api/documents/upload`, {
      method: "POST",
      body: formData,
    });
    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: "Upload failed" }));
      return { success: false, error: err.detail || "Upload failed" };
    }
    const data = await response.json();
    return { success: true, document: data.document };
  } catch (error) {
    return { success: false, error: error instanceof Error ? error.message : "Upload failed" };
  }
}

export async function downloadDocument(docId: string): Promise<void> {
  try {
    const response = await fetch(`${API_URL}/api/documents/${docId}/download`);
    if (!response.ok) throw new Error("Download failed");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  } catch (error) {
    console.error("Error downloading document:", error);
  }
}

export async function deleteDocument(docId: string): Promise<boolean> {
  try {
    const response = await fetch(`${API_URL}/api/documents/${docId}`, {
      method: "DELETE",
    });
    return response.ok;
  } catch (error) {
    console.error("Error deleting document:", error);
    return false;
  }
}

export async function downloadInvoicePdf(referenceId: string): Promise<void> {
  try {
    const response = await fetch(`${API_URL}/api/invoice/${referenceId}`);
    if (!response.ok) throw new Error("Failed to generate invoice");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `invoice_${referenceId}.pdf`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  } catch (error) {
    console.error("Error downloading invoice:", error);
  }
}

export async function downloadReportPdf(): Promise<void> {
  try {
    const response = await fetch(`${API_URL}/api/report/pdf`);
    if (!response.ok) throw new Error("Failed to generate report PDF");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "reconciliation_report.pdf";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  } catch (error) {
    console.error("Error downloading report PDF:", error);
  }
}
