"""
AI Finance Controller — FastAPI Backend
========================================
REST API server powering the Next.js reconciliation dashboard.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

load_dotenv()

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
REPORT_PATH = ROOT_DIR / "output" / "reconciliation_report.json"
MAIN_PY = ROOT_DIR / "main.py"
DATA_DIR = ROOT_DIR / "data"

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="AI Finance Controller API",
    description="Multi-source reconciliation engine with AI-powered exception investigation",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    answer: str


class RunResponse(BaseModel):
    success: bool
    message: Optional[str] = None
    stdout: Optional[str] = None


class ReportResponse(BaseModel):
    summary: dict
    transactions: list


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _load_report() -> dict:
    if not REPORT_PATH.exists():
        raise HTTPException(status_code=404, detail="No reconciliation report found. Run reconciliation first.")
    with open(REPORT_PATH, "r") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "report_exists": REPORT_PATH.exists(),
        "data_files": {
            "bank_statement": (DATA_DIR / "bank_statement.csv").exists(),
            "settlement_report": (DATA_DIR / "settlement_report.csv").exists(),
            "merchant_ledger": (DATA_DIR / "merchant_ledger.csv").exists(),
        },
    }


@app.get("/api/report")
async def get_report():
    """Return the full reconciliation report."""
    return _load_report()


@app.get("/api/report/exceptions")
async def get_exceptions():
    """Return only exception transactions (unresolved, failed, flagged for review)."""
    report = _load_report()
    exception_classifications = {
        "EXCEPTION_UNRESOLVED",
        "INVESTIGATION_FAILED",
        "FLAG_FOR_HUMAN_REVIEW",
    }
    exceptions = [
        t for t in report["transactions"]
        if t["classification"] in exception_classifications
    ]
    return {
        "summary": report["summary"],
        "transactions": exceptions,
        "total_exceptions": len(exceptions),
    }


@app.post("/api/run-reconciliation")
async def run_reconciliation():
    """Trigger the full reconciliation pipeline."""
    try:
        result = subprocess.run(
            [sys.executable, str(MAIN_PY)],
            capture_output=True,
            text=True,
            cwd=str(ROOT_DIR),
            timeout=120,
        )
        if result.returncode == 0:
            return RunResponse(success=True, message="Reconciliation completed successfully.", stdout=result.stdout)
        else:
            return RunResponse(
                success=False,
                message=f"Pipeline failed with exit code {result.returncode}",
                stdout=result.stderr or result.stdout,
            )
    except subprocess.TimeoutExpired:
        return RunResponse(success=False, message="Pipeline timed out after 120 seconds.")
    except Exception as e:
        return RunResponse(success=False, message=str(e))


@app.post("/api/ask", response_model=AskResponse)
async def ask_question(req: AskRequest):
    """
    Ask the auditor agent a question about the reconciliation report.
    Uses the report context to generate grounded answers.
    """
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    report = _load_report()
    summary = report["summary"]
    transactions = report["transactions"]

    # Build context from the report
    exception_txns = [
        t for t in transactions
        if t["classification"] in ("EXCEPTION_UNRESOLVED", "INVESTIGATION_FAILED", "FLAG_FOR_HUMAN_REVIEW")
    ]

    # Try LLM if available
    api_key = os.getenv("NVIDIA_API_KEY")
    if api_key:
        try:
            from openai import OpenAI
            client = OpenAI(
                base_url="https://integrate.api.nvidia.com/v1",
                api_key=api_key,
            )

            context = f"""Reconciliation Summary:
- Total Transactions: {summary['total_transactions']}
- Auto Matched: {summary['auto_matched']}
- Fee Adjusted: {summary['auto_matched_fee_adjusted']}
- Pending Settlement: {summary['pending_settlement']}
- Duplicates: {summary['duplicate_flags']}
- Resolved by Agent: {summary['resolved_by_agent']}
- Unresolved (Needs Human): {summary['unresolved_needs_human']}
- Auto-Reconciliation Rate: {summary['auto_reconciliation_rate_pct']}%

Exception Transactions ({len(exception_txns)} total):
{json.dumps(exception_txns[:15], indent=2)}

All transaction reference IDs: {json.dumps([t['reference_id'] for t in transactions])}
"""

            response = client.chat.completions.create(
                model="nvidia/nemotron-3-ultra-550b-a55b",
                messages=[
                    {"role": "system", "content": "You are a financial reconciliation auditor. Answer questions about the reconciliation report using ONLY the provided context data. Be precise with numbers and reference IDs. If you don't have enough information, say so honestly."},
                    {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
                ],
                temperature=0.3,
                max_tokens=1024,
            )
            return AskResponse(answer=response.choices[0].message.content)
        except Exception as e:
            # Fall through to local answer
            pass

    # Local rule-based answering (always works, no API needed)
    answer = _local_answer(question, summary, transactions, exception_txns)
    return AskResponse(answer=answer)


def _local_answer(question: str, summary: dict, transactions: list, exceptions: list) -> str:
    """Rule-based question answering using the report data."""
    q = question.lower()

    # Auto-reconciliation rate
    if any(w in q for w in ["rate", "reconciliation rate", "auto rate", "percentage"]):
        return (
            f"The auto-reconciliation rate is **{summary['auto_reconciliation_rate_pct']}%**.\n\n"
            f"Breakdown:\n"
            f"- Auto Matched: {summary['auto_matched']}\n"
            f"- Fee Adjusted: {summary['auto_matched_fee_adjusted']}\n"
            f"- Pending Settlement: {summary['pending_settlement']}\n"
            f"- Resolved by Agent: {summary['resolved_by_agent']}\n"
            f"- Total: {summary['total_transactions']} transactions"
        )

    # Unresolved transactions
    if any(w in q for w in ["unresolved", "needs human", "need human", "open"]):
        unresolved = [t for t in transactions if t["classification"] == "EXCEPTION_UNRESOLVED"]
        if not unresolved:
            return "No unresolved exceptions found! All transactions have been resolved."
        lines = [f"Found **{len(unresolved)}** unresolved transactions:\n"]
        for t in unresolved:
            lines.append(
                f"- **{t['reference_id']}**: Variance ₹{t['variance'] or 0:,.2f} | "
                f"Bank ₹{t['bank_amount'] or 0:,.2f} vs Ledger ₹{t['ledger_amount'] or 0:,.2f}"
            )
        return "\n".join(lines)

    # Biggest variance
    if any(w in q for w in ["biggest variance", "largest variance", "max variance", "most"]):
        var_txns = [t for t in transactions if t.get("variance") is not None]
        if not var_txns:
            return "No variance data available."
        biggest = max(var_txns, key=lambda t: abs(t["variance"]))
        return (
            f"The biggest variance is for **{biggest['reference_id']}**:\n"
            f"- Variance: ₹{biggest['variance']:,.2f}\n"
            f"- Bank Amount: ₹{biggest['bank_amount'] or 0:,.2f}\n"
            f"- Ledger Amount: ₹{biggest['ledger_amount'] or 0:,.2f}\n"
            f"- Classification: {biggest['classification']}\n"
            f"- Agent Explanation: {biggest.get('agent_explanation') or 'N/A'}"
        )

    # Flagged transactions
    if any(w in q for w in ["flag", "human review", "review"]):
        flagged = [t for t in transactions if t["classification"] == "FLAG_FOR_HUMAN_REVIEW"]
        if not flagged:
            return "No transactions flagged for human review."
        lines = [f"**{len(flagged)}** transactions flagged for human review:\n"]
        for t in flagged:
            lines.append(
                f"- **{t['reference_id']}**: Variance ₹{t.get('variance') or 0:,.2f} | "
                f"Confidence: {t.get('agent_confidence') or 'N/A'}%"
            )
        return "\n".join(lines)

    # Specific reference ID
    if any(ref in q for ref in [f"rzp" for _ in range(1)]):
        import re
        ref_match = re.search(r'rzp\d+', q)
        if ref_match:
            ref_id = ref_match.group().upper()
            for t in transactions:
                if t["reference_id"] == ref_id:
                    return (
                        f"**{ref_id}** details:\n"
                        f"- Classification: {t['classification']}\n"
                        f"- Bank Amount: ₹{t['bank_amount'] or 'N/A'}\n"
                        f"- Settlement Gross: ₹{t['settlement_gross'] or 'N/A'}\n"
                        f"- Settlement Fee: ₹{t['settlement_fee'] or 'N/A'}\n"
                        f"- Settlement Net: ₹{t['settlement_net'] or 'N/A'}\n"
                        f"- Ledger Amount: ₹{t['ledger_amount'] or 'N/A'}\n"
                        f"- Variance: ₹{t.get('variance') or 'N/A'}\n"
                        f"- Agent Explanation: {t.get('agent_explanation') or 'N/A'}\n"
                        f"- Confidence: {t.get('agent_confidence') or 'N/A'}%"
                    )
            return f"Reference ID **{ref_id}** not found in the report."

    # Summary
    if any(w in q for w in ["summary", "overview", "total", "how many"]):
        return (
            f"## Reconciliation Summary\n\n"
            f"| Metric | Count |\n|--------|-------|\n"
            f"| Total Transactions | {summary['total_transactions']} |\n"
            f"| Auto Matched | {summary['auto_matched']} |\n"
            f"| Fee Adjusted | {summary['auto_matched_fee_adjusted']} |\n"
            f"| Pending Settlement | {summary['pending_settlement']} |\n"
            f"| Duplicates | {summary['duplicate_flags']} |\n"
            f"| Agent Resolved | {summary['resolved_by_agent']} |\n"
            f"| Unresolved | {summary['unresolved_needs_human']} |\n"
            f"| **Auto-Recon Rate** | **{summary['auto_reconciliation_rate_pct']}%** |"
        )

    # Pending settlement
    if any(w in q for w in ["pending", "settlement", "transit", "t+2"]):
        pending = [t for t in transactions if t["classification"] == "PENDING_SETTLEMENT"]
        if not pending:
            return "No pending settlements found."
        total_pending = sum(t.get("settlement_net") or 0 for t in pending)
        lines = [
            f"**{len(pending)}** transactions pending settlement (total net: ₹{total_pending:,.2f}):\n"
        ]
        for t in pending:
            lines.append(
                f"- **{t['reference_id']}**: Gross ₹{t['settlement_gross'] or 0:,.2f}, "
                f"Net ₹{t['settlement_net'] or 0:,.2f}, Settlement Date: {t.get('settlement_date', 'N/A')}"
            )
        return "\n".join(lines)

    # Default answer
    return (
        f"I can help you analyze the reconciliation report. Here are some things you can ask:\n\n"
        f"- \"What is the auto-reconciliation rate?\"\n"
        f"- \"Which transactions are still unresolved?\"\n"
        f"- \"Explain the biggest variance\"\n"
        f"- \"Show me all transactions flagged for review\"\n"
        f"- \"Why was RZP1234567 flagged?\"\n"
        f"- \"What's the summary?\"\n"
        f"- \"Show pending settlements\"\n\n"
        f"Current report has **{summary['total_transactions']}** transactions with "
        f"**{summary['auto_reconciliation_rate_pct']}%** auto-reconciliation rate."
    )


# ===========================================================================
# Document / PDF Endpoints
# ===========================================================================

@app.get("/api/documents")
async def list_documents(category: Optional[str] = None):
    """List all uploaded and generated documents."""
    try:
        from engine.pdf_generator import list_documents as _list_docs
        docs = _list_docs(category)
        return {"documents": docs, "total": len(docs)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    category: str = Form("general"),
):
    """Upload any document (PDF, image, CSV, etc.)."""
    try:
        from engine.pdf_generator import save_uploaded_file
        content = await file.read()
        if len(content) > 50 * 1024 * 1024:  # 50MB limit
            raise HTTPException(status_code=413, detail="File too large (max 50MB)")
        result = save_uploaded_file(file.filename, content, category)
        return {"success": True, "document": result}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/documents/{doc_id}/download")
async def download_document(doc_id: str):
    """Download a document by ID."""
    try:
        from engine.pdf_generator import get_document_path
        path = get_document_path(doc_id)
        if not path or not os.path.exists(path):
            raise HTTPException(status_code=404, detail="Document not found")
        filename = os.path.basename(path)
        return FileResponse(path, filename=filename, media_type="application/octet-stream")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/documents/{doc_id}")
async def delete_document(doc_id: str):
    """Delete a document by ID."""
    try:
        from engine.pdf_generator import delete_document as _delete_doc
        success = _delete_doc(doc_id)
        if not success:
            raise HTTPException(status_code=404, detail="Document not found")
        return {"success": True, "message": "Document deleted"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/invoice/{reference_id}")
async def generate_invoice(reference_id: str):
    """Generate and download an invoice PDF for a specific transaction."""
    try:
        from engine.pdf_generator import generate_invoice_pdf
        report = _load_report()
        txn = None
        for t in report["transactions"]:
            if t["reference_id"] == reference_id:
                txn = t
                break
        if not txn:
            raise HTTPException(status_code=404, detail=f"Transaction {reference_id} not found")

        pdf_path = generate_invoice_pdf(reference_id, txn)
        return FileResponse(
            pdf_path,
            filename=f"invoice_{reference_id}.pdf",
            media_type="application/pdf",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/report/pdf")
async def generate_report_pdf():
    """Generate and download the full reconciliation report as PDF."""
    try:
        from engine.pdf_generator import generate_summary_report_pdf
        report = _load_report()
        pdf_path = generate_summary_report_pdf(report["summary"], report["transactions"])
        return FileResponse(
            pdf_path,
            filename="reconciliation_report.pdf",
            media_type="application/pdf",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
