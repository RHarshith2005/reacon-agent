import os
import json
import sys
from pathlib import Path
from typing import List

from dotenv import load_dotenv

from engine.matcher import match_transactions
from engine.exception_agent import ExceptionAgent
from engine.models import (
    MatchedTransaction, ReconciliationReport, ReconciliationSummary,
    Classification, AgentRecommendation
)

load_dotenv()

DATA_DIR = Path("D:/razorpay/recon-agent/data")
OUTPUT_DIR = Path("D:/razorpay/recon-agent/output")
BANK_PATH = DATA_DIR / "bank_statement.csv"
SETTLEMENT_PATH = DATA_DIR / "settlement_report.csv"
LEDGER_PATH = DATA_DIR / "merchant_ledger.csv"
REPORT_PATH = OUTPUT_DIR / "reconciliation_report.json"


def print_summary_table(summary: ReconciliationSummary):
    try:
        from rich.table import Table
        from rich.console import Console

        console = Console()
        table = Table(title="Reconciliation Summary", show_header=True, header_style="bold magenta")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", justify="right", style="green")

        table.add_row("Total Transactions", str(summary.total_transactions))
        table.add_row("Auto Matched", str(summary.auto_matched))
        table.add_row("Auto Matched (Fee Adjusted)", str(summary.auto_matched_fee_adjusted))
        table.add_row("Pending Settlement", str(summary.pending_settlement))
        table.add_row("Duplicate Flags", str(summary.duplicate_flags))
        table.add_row("Resolved by Agent", str(summary.resolved_by_agent))
        table.add_row("Unresolved (Needs Human)", str(summary.unresolved_needs_human))
        table.add_row("Auto Reconciliation Rate", f"{summary.auto_reconciliation_rate_pct:.2f}%")

        console.print(table)
    except ImportError:
        print("\n" + "=" * 50)
        print("RECONCILIATION SUMMARY")
        print("=" * 50)
        print(f"Total Transactions:           {summary.total_transactions}")
        print(f"Auto Matched:                 {summary.auto_matched}")
        print(f"Auto Matched (Fee Adjusted):  {summary.auto_matched_fee_adjusted}")
        print(f"Pending Settlement:           {summary.pending_settlement}")
        print(f"Duplicate Flags:              {summary.duplicate_flags}")
        print(f"Resolved by Agent:            {summary.resolved_by_agent}")
        print(f"Unresolved (Needs Human):     {summary.unresolved_needs_human}")
        print(f"Auto Reconciliation Rate:     {summary.auto_reconciliation_rate_pct:.2f}%")
        print("=" * 50)


def compute_summary(transactions: List[MatchedTransaction]) -> ReconciliationSummary:
    summary = ReconciliationSummary()
    summary.total_transactions = len(transactions)

    for t in transactions:
        if t.classification == Classification.AUTO_MATCHED:
            summary.auto_matched += 1
        elif t.classification == Classification.AUTO_MATCHED_FEE_ADJUSTED:
            summary.auto_matched_fee_adjusted += 1
        elif t.classification == Classification.PENDING_SETTLEMENT:
            summary.pending_settlement += 1
        elif t.classification == Classification.DUPLICATE_FLAG:
            summary.duplicate_flags += 1
        elif t.classification == Classification.RESOLVED_BY_AGENT:
            summary.resolved_by_agent += 1
        elif t.classification in (Classification.EXCEPTION_UNRESOLVED, Classification.FLAG_FOR_HUMAN_REVIEW, Classification.INVESTIGATION_FAILED):
            summary.unresolved_needs_human += 1

    auto_resolved = summary.auto_matched + summary.auto_matched_fee_adjusted + summary.pending_settlement + summary.resolved_by_agent
    if summary.total_transactions > 0:
        summary.auto_reconciliation_rate_pct = (auto_resolved / summary.total_transactions) * 100

    return summary


def main():
    print("=" * 60)
    print("AI FINANCE CONTROLLER - RECONCILIATION ENGINE")
    print("=" * 60)

    if not BANK_PATH.exists():
        print(f"ERROR: {BANK_PATH} not found. Run 'python data/generate_data.py' first.")
        sys.exit(1)

    print("\n[1/4] Loading data and running deterministic matcher...")
    matched = match_transactions(str(BANK_PATH), str(SETTLEMENT_PATH), str(LEDGER_PATH))
    print(f"      Processed {len(matched)} transaction records")

    exceptions = [t for t in matched if t.classification == Classification.EXCEPTION_UNRESOLVED]
    print(f"\n[2/4] Found {len(exceptions)} unresolved exceptions")

    if exceptions:
        print("[3/4] Running exception investigation agent...")
        api_key = os.getenv("NVIDIA_API_KEY")
        if not api_key:
            print("      WARNING: NVIDIA_API_KEY not set. Skipping agent investigation.")
            print("      All exceptions will remain as EXCEPTION_UNRESOLVED.")
        else:
            agent = ExceptionAgent(api_key)
            results = agent.investigate_batch(exceptions)

            for txn, result in zip(exceptions, results):
                txn.agent_explanation = result.proposed_explanation
                txn.agent_confidence = result.confidence_score
                txn.agent_recommendation = result.recommendation

                if result.proposed_explanation == "NO_CONFIDENT_EXPLANATION":
                    txn.classification = Classification.FLAG_FOR_HUMAN_REVIEW
                elif result.proposed_explanation.startswith("INVESTIGATION_FAILED") or result.proposed_explanation == "PARSE_ERROR":
                    txn.classification = Classification.INVESTIGATION_FAILED
                elif result.recommendation == AgentRecommendation.AUTO_RESOLVE:
                    txn.classification = Classification.RESOLVED_BY_AGENT
                else:
                    txn.classification = Classification.FLAG_FOR_HUMAN_REVIEW

            resolved_count = sum(1 for r in results if r.recommendation == AgentRecommendation.AUTO_RESOLVE)
            print(f"      Agent resolved {resolved_count}/{len(exceptions)} exceptions automatically")
    else:
        print("[3/4] No exceptions to investigate")

    print("\n[4/4] Generating reconciliation report...")
    summary = compute_summary(matched)
    report = ReconciliationReport(summary=summary, transactions=matched)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(REPORT_PATH, "w") as f:
        json.dump(report.to_dict(), f, indent=2)

    print(f"      Report saved to {REPORT_PATH}")

    print_summary_table(summary)

    print("\n" + "=" * 60)
    print("RECONCILIATION COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()