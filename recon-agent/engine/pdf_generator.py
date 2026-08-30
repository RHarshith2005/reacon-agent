"""
PDF Document Generator
======================
Generates PDF invoices, reconciliation reports, and supports
arbitrary document storage/retrieval for the finance controller.
"""

import json
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
    HRFlowable, Image
)
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.graphics import renderPDF


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
DOCUMENTS_DIR = ROOT_DIR / "documents"
UPLOADS_DIR = DOCUMENTS_DIR / "uploads"
GENERATED_DIR = DOCUMENTS_DIR / "generated"

for d in [DOCUMENTS_DIR, UPLOADS_DIR, GENERATED_DIR]:
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------
def _get_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="InvoiceTitle",
        parent=styles["Heading1"],
        fontSize=24,
        spaceAfter=6,
        textColor=colors.HexColor("#1e40af"),
    ))
    styles.add(ParagraphStyle(
        name="SectionHeader",
        parent=styles["Heading2"],
        fontSize=14,
        spaceBefore=12,
        spaceAfter=6,
        textColor=colors.HexColor("#374151"),
    ))
    styles.add(ParagraphStyle(
        name="SmallText",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#6b7280"),
    ))
    styles.add(ParagraphStyle(
        name="TotalText",
        parent=styles["Normal"],
        fontSize=14,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#111827"),
    ))
    styles.add(ParagraphStyle(
        name="BodyText2",
        parent=styles["Normal"],
        fontSize=11,
        leading=16,
        textColor=colors.HexColor("#374151"),
    ))
    return styles


# ---------------------------------------------------------------------------
# Invoice PDF Generation
# ---------------------------------------------------------------------------
def generate_invoice_pdf(
    reference_id: str,
    transaction: dict,
    output_path: Optional[str] = None,
) -> str:
    """Generate a professional invoice PDF for a single transaction."""
    if output_path is None:
        output_path = str(GENERATED_DIR / f"invoice_{reference_id}.pdf")

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = _get_styles()
    elements = []

    # ── Header ──
    elements.append(Paragraph("INVOICE", styles["InvoiceTitle"]))
    elements.append(Spacer(1, 4))
    elements.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#2563eb")))
    elements.append(Spacer(1, 12))

    # ── Invoice Meta ──
    meta_data = [
        ["Invoice Reference:", reference_id],
        ["Generated:", datetime.now().strftime("%Y-%m-%d %H:%M")],
        ["Classification:", transaction.get("classification", "N/A").replace("_", " ").title()],
    ]
    meta_table = Table(meta_data, colWidths=[120, 300])
    meta_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#6b7280")),
        ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#111827")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(meta_table)
    elements.append(Spacer(1, 20))

    # ── Amounts Section ──
    elements.append(Paragraph("Transaction Details", styles["SectionHeader"]))

    amounts_data = [
        ["Source", "Amount (₹)", "Date"],
    ]

    if transaction.get("bank_amount") is not None:
        amounts_data.append([
            "Bank Statement",
            f"{transaction['bank_amount']:,.2f}",
            transaction.get("bank_date", "—"),
        ])
    if transaction.get("settlement_gross") is not None:
        amounts_data.append([
            "Settlement (Gross)",
            f"{transaction['settlement_gross']:,.2f}",
            transaction.get("settlement_date", "—"),
        ])
    if transaction.get("settlement_fee") is not None:
        amounts_data.append([
            "Settlement (Fee)",
            f"({transaction['settlement_fee']:,.2f})",
            "",
        ])
    if transaction.get("settlement_net") is not None:
        amounts_data.append([
            "Settlement (Net)",
            f"{transaction['settlement_net']:,.2f}",
            "",
        ])
    if transaction.get("ledger_amount") is not None:
        amounts_data.append([
            "Merchant Ledger",
            f"{transaction['ledger_amount']:,.2f}",
            transaction.get("ledger_date", "—"),
        ])

    if transaction.get("variance") is not None and transaction["variance"] != 0:
        amounts_data.append([""] * 3)
        amounts_data.append([
            "Variance",
            f"{transaction['variance']:+,.2f}",
            "",
        ])

    amounts_table = Table(amounts_data, colWidths=[160, 140, 120])
    amounts_table.setStyle(TableStyle([
        # Header row
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f3f4f6")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#374151")),
        # Body
        ("FONTSIZE", (0, 1), (-1, -1), 10),
        ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#111827")),
        # Amount column right-aligned
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("ALIGN", (2, 0), (2, -1), "RIGHT"),
        # Grid
        ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#e5e7eb")),
        ("LINEBELOW", (0, -1), (-1, -1), 1, colors.HexColor("#e5e7eb")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#fafafa")]),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(amounts_table)
    elements.append(Spacer(1, 20))

    # ── Agent Analysis ──
    if transaction.get("agent_explanation"):
        elements.append(Paragraph("AI Agent Analysis", styles["SectionHeader"]))

        confidence = transaction.get("agent_confidence")
        if confidence is not None:
            conf_color = "#22c55e" if confidence >= 70 else "#f97316" if confidence >= 40 else "#ef4444"
            elements.append(Paragraph(
                f'<font color="{conf_color}"><b>Confidence: {confidence}%</b></font>',
                styles["BodyText2"]
            ))
            elements.append(Spacer(1, 6))

        elements.append(Paragraph(transaction["agent_explanation"], styles["BodyText2"]))
        elements.append(Spacer(1, 12))

        rec = transaction.get("agent_recommendation", "")
        if rec:
            rec_color = "#22c55e" if rec == "AUTO_RESOLVE" else "#f97316"
            rec_text = "Auto-Resolve" if rec == "AUTO_RESOLVE" else "Needs Human Review"
            elements.append(Paragraph(
                f'<font color="{rec_color}"><b>Recommendation: {rec_text}</b></font>',
                styles["BodyText2"]
            ))

    # ── Footer ──
    elements.append(Spacer(1, 30))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e5e7eb")))
    elements.append(Spacer(1, 8))
    elements.append(Paragraph(
        "Generated by AI Finance Controller • Reconciliation Engine v2.0",
        styles["SmallText"]
    ))

    doc.build(elements)
    return output_path


# ---------------------------------------------------------------------------
# Reconciliation Summary Report PDF
# ---------------------------------------------------------------------------
def generate_summary_report_pdf(
    summary: dict,
    transactions: list,
    output_path: Optional[str] = None,
) -> str:
    """Generate a full reconciliation summary report as PDF."""
    if output_path is None:
        output_path = str(GENERATED_DIR / f"reconciliation_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf")

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )

    styles = _get_styles()
    elements = []

    # ── Title ──
    elements.append(Paragraph("Reconciliation Summary Report", styles["InvoiceTitle"]))
    elements.append(Spacer(1, 4))
    elements.append(Paragraph(
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        styles["SmallText"]
    ))
    elements.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#2563eb")))
    elements.append(Spacer(1, 16))

    # ── Summary Table ──
    elements.append(Paragraph("Summary Metrics", styles["SectionHeader"]))

    summary_data = [
        ["Metric", "Count", "Percentage"],
        ["Total Transactions", str(summary.get("total_transactions", 0)), "100%"],
        ["Auto Matched", str(summary.get("auto_matched", 0)),
         f"{summary.get('auto_matched', 0) / max(summary.get('total_transactions', 1), 1) * 100:.1f}%"],
        ["Fee Adjusted", str(summary.get("auto_matched_fee_adjusted", 0)),
         f"{summary.get('auto_matched_fee_adjusted', 0) / max(summary.get('total_transactions', 1), 1) * 100:.1f}%"],
        ["Pending Settlement", str(summary.get("pending_settlement", 0)),
         f"{summary.get('pending_settlement', 0) / max(summary.get('total_transactions', 1), 1) * 100:.1f}%"],
        ["Duplicates", str(summary.get("duplicate_flags", 0)),
         f"{summary.get('duplicate_flags', 0) / max(summary.get('total_transactions', 1), 1) * 100:.1f}%"],
        ["Resolved by Agent", str(summary.get("resolved_by_agent", 0)),
         f"{summary.get('resolved_by_agent', 0) / max(summary.get('total_transactions', 1), 1) * 100:.1f}%"],
        ["Unresolved (Needs Human)", str(summary.get("unresolved_needs_human", 0)),
         f"{summary.get('unresolved_needs_human', 0) / max(summary.get('total_transactions', 1), 1) * 100:.1f}%"],
        ["Auto-Recon Rate", f"{summary.get('auto_reconciliation_rate_pct', 0):.1f}%", "—"],
    ]

    summary_table = Table(summary_data, colWidths=[200, 100, 100])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e40af")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f0f4ff")]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#d1d5db")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        # Highlight auto-recon rate row
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#dcfce7")),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 20))

    # ── Exception Transactions ──
    exception_txns = [
        t for t in transactions
        if t.get("classification") in (
            "EXCEPTION_UNRESOLVED", "INVESTIGATION_FAILED", "FLAG_FOR_HUMAN_REVIEW"
        )
    ]

    if exception_txns:
        elements.append(Paragraph(
            f"Exception Transactions ({len(exception_txns)} requiring review)",
            styles["SectionHeader"]
        ))

        exc_data = [["Reference ID", "Classification", "Variance", "Confidence", "Status"]]
        for t in exception_txns[:30]:  # Limit to 30 for readability
            exc_data.append([
                t.get("reference_id", "—"),
                t.get("classification", "").replace("_", " ").title()[:20],
                f"₹{t['variance']:+,.0f}" if t.get("variance") is not None else "—",
                f"{t['agent_confidence']}%" if t.get("agent_confidence") is not None else "—",
                t.get("agent_recommendation", "—").replace("_", " ").title() if t.get("agent_recommendation") else "—",
            ])

        exc_table = Table(exc_data, colWidths=[100, 120, 80, 70, 100])
        exc_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#fef3c7")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (2, 0), (3, -1), "CENTER"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#fffbeb")]),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#e5e7eb")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(exc_table)
        elements.append(Spacer(1, 16))

    # ── Footer ──
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e5e7eb")))
    elements.append(Spacer(1, 8))
    elements.append(Paragraph(
        f"AI Finance Controller • {len(transactions)} transactions processed • "
        f"Auto-recon rate: {summary.get('auto_reconciliation_rate_pct', 0):.1f}%",
        styles["SmallText"]
    ))

    doc.build(elements)
    return output_path


# ---------------------------------------------------------------------------
# Document Storage (Upload / Download / List)
# ---------------------------------------------------------------------------
def save_uploaded_file(filename: str, file_content: bytes, category: str = "general") -> dict:
    """Save an uploaded file and return metadata."""
    doc_id = str(uuid.uuid4())[:8]
    safe_name = f"{doc_id}_{filename}"
    category_dir = UPLOADS_DIR / category
    category_dir.mkdir(parents=True, exist_ok=True)
    file_path = category_dir / safe_name

    with open(file_path, "wb") as f:
        f.write(file_content)

    return {
        "id": doc_id,
        "filename": filename,
        "stored_name": safe_name,
        "category": category,
        "size_bytes": len(file_content),
        "path": str(file_path),
        "uploaded_at": datetime.now().isoformat(),
    }


def list_documents(category: Optional[str] = None) -> list[dict]:
    """List all stored documents, optionally filtered by category."""
    documents = []

    search_dirs = [UPLOADS_DIR]
    if category:
        search_dirs = [UPLOADS_DIR / category]

    for search_dir in search_dirs:
        if not search_dir.exists():
            continue
        for cat_dir in search_dir.iterdir():
            if not cat_dir.is_dir():
                continue
            for file_path in cat_dir.iterdir():
                if file_path.is_file():
                    stat = file_path.stat()
                    parts = file_path.name.split("_", 1)
                    documents.append({
                        "id": parts[0] if len(parts) > 1 else "unknown",
                        "filename": parts[1] if len(parts) > 1 else file_path.name,
                        "stored_name": file_path.name,
                        "category": cat_dir.name,
                        "size_bytes": stat.st_size,
                        "path": str(file_path),
                        "uploaded_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    })

    # Also list generated PDFs
    if not category or category == "generated":
        for file_path in GENERATED_DIR.iterdir():
            if file_path.is_file() and file_path.suffix == ".pdf":
                stat = file_path.stat()
                documents.append({
                    "id": file_path.stem,
                    "filename": file_path.name,
                    "stored_name": file_path.name,
                    "category": "generated",
                    "size_bytes": stat.st_size,
                    "path": str(file_path),
                    "uploaded_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                })

    return sorted(documents, key=lambda d: d.get("uploaded_at", ""), reverse=True)


def get_document_path(doc_id: str) -> Optional[str]:
    """Find a document by its ID and return the file path."""
    for doc in list_documents():
        if doc["id"] == doc_id:
            return doc["path"]
    return None


def delete_document(doc_id: str) -> bool:
    """Delete a document by ID."""
    for doc in list_documents():
        if doc["id"] == doc_id:
            try:
                os.remove(doc["path"])
                return True
            except OSError:
                return False
    return False
