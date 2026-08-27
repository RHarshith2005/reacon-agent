# AI Finance Controller - Reconciliation Engine

A multi-source transaction reconciliation engine for the Razorpay AI Buildathon (Track 4: AI Finance Controller).

## Overview

This project builds an automated reconciliation pipeline that matches transactions across three financial data sources:
- **Bank Statement** - Actual money received
- **Settlement Report** - Payment gateway settlements
- **Merchant Ledger** - Internal order records

The engine classifies each transaction into one of four outcomes using deterministic rules, then uses an LLM (Claude) to investigate genuine exceptions that cannot be explained by simple arithmetic.

## Classification Tiers

| Tier | Classification | Description |
|------|---------------|-------------|
| 1 | `AUTO_MATCHED` | Perfect match across all 3 sources |
| 2 | `AUTO_MATCHED_FEE_ADJUSTED` | Fee explains bank-vs-ledger gap |
| 3 | `PENDING_SETTLEMENT` | In settlement & ledger, not yet in bank (T+2 delay) |
| 4 | `DUPLICATE_FLAG` | Same reference_id appears twice in one source |
| 5 | `EXCEPTION_UNRESOLVED` | Genuine mismatch requiring investigation |

## Project Structure

```
recon-agent/
├── data/
│   ├── generate_data.py      # Synthetic data generator
│   ├── bank_statement.csv
│   ├── settlement_report.csv
│   └── merchant_ledger.csv
├── engine/
│   ├── matcher.py            # Deterministic matching logic
│   ├── exception_agent.py    # LLM-based exception investigator
│   └── models.py             # Data classes / schemas
├── main.py                   # CLI entrypoint
├── output/
│   └── reconciliation_report.json
├── requirements.txt
└── README.md
```

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Set API Key

```bash
# Windows PowerShell
$env:ANTHROPIC_API_KEY="your-api-key-here"

# Or create a .env file in the project root:
# ANTHROPIC_API_KEY=your-api-key-here
```

### 3. Generate Synthetic Data

```bash
python data/generate_data.py
```

This creates three CSV files with ~90 transactions containing realistic mismatch patterns:
- 70% perfect matches
- 10% fee-accounted matches
- 8% pending settlements
- 7% genuine mismatches
- 5% duplicates

### 4. Run Reconciliation Pipeline

```bash
python main.py
```

Output:
- Console summary table (using `rich` if available)
- `output/reconciliation_report.json` with full transaction details

## Example Output

```
╭──────────────────────────────────────────╮
│         Reconciliation Summary           │
├──────────────────────────┬───────────────┤
│ Metric                   │ Value         │
├──────────────────────────┼───────────────┤
│ Total Transactions       │ 90            │
│ Auto Matched             │ 63            │
│ Auto Matched (Fee Adj.)  │ 9             │
│ Pending Settlement       │ 7             │
│ Duplicate Flags          │ 5             │
│ Resolved by Agent        │ 4             │
│ Unresolved (Needs Human) │ 2             │
│ Auto Reconciliation Rate │ 92.22%        │
╰──────────────────────────┴───────────────╯
```

## Architecture

*To be filled in after hackathon*

### Pipeline Flow

1. **Data Generation** - Synthetic transactions with known ground truth
2. **Deterministic Matching** - Tiered rule-based classification (Tiers 1-4)
3. **Exception Investigation** - LLM analyzes Tier 5 mismatches
4. **Report Generation** - JSON output with per-transaction details

### Design Decisions

- **Rule-first, LLM-last**: Only genuinely unexplained mismatches use the LLM
- **Honest uncertainty**: Agent explicitly returns "NO_CONFIDENT_EXPLANATION" rather than guessing
- **Reproducible**: Fixed random seed for consistent demo results
- **Graceful degradation**: API failures don't crash the pipeline

## What Broke And How I Fixed It

*To be filled in after hackathon*

## License

Hackathon project - Razorpay AI Buildathon 2026