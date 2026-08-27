# AI Finance Controller - Reconciliation Engine

A multi-source transaction reconciliation engine for the Razorpay AI Buildathon (Track 4: AI Finance Controller).

## Overview

This project builds an automated reconciliation pipeline that matches transactions across three financial data sources:
- **Bank Statement** - Actual money received
- **Settlement Report** - Payment gateway settlements
- **Merchant Ledger** - Internal order records

The engine classifies each transaction into one of four outcomes using deterministic rules, then uses an LLM to investigate genuine exceptions that cannot be explained by simple arithmetic.

## Classification Tiers

| Tier | Classification | Description |
|------|---------------|-------------|
| 1 | `AUTO_MATCHED` | Perfect match across all 3 sources |
| 2 | `AUTO_MATCHED_FEE_ADJUSTED` | Fee explains bank-vs-ledger gap |
| 3 | `PENDING_SETTLEMENT` | In settlement & ledger, not yet in bank (T+2 delay) |
| 4 | `DUPLICATE_FLAG` | Same reference_id appears twice in one source |
| 5 | `EXCEPTION_UNRESOLVED` | Genuine mismatch requiring LLM investigation |

## Architecture

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────────┐
│  Bank Statement │     │ Settlement Report │     │  Merchant Ledger    │
│    (CSV)        │     │     (CSV)         │     │      (CSV)          │
└────────┬────────┘     └────────┬─────────┘     └──────────┬──────────┘
         │                       │                        │
         └───────────────────────┼────────────────────────┘
                                 ▼
                    ┌────────────────────────┐
                    │   engine/matcher.py    │
                    │   Tiered Rule Engine   │
                    │  (Tiers 1-4: Deterministic)│
                    └───────────┬────────────┘
                                │
              ┌─────────────────┼─────────────────┐
              ▼                 ▼                 ▼
       ┌────────────┐    ┌────────────┐    ┌────────────┐
       │AUTO_MATCHED│    │PENDING_    │    │EXCEPTION_  │
       │AUTO_FEE_   │    │SETTLEMENT  │    │UNRESOLVED  │
       │DUPLICATE_  │    │            │    │            │
       └────────────┘    └────────────┘    └─────┬──────┘
                                                 │
                                                 ▼
                                        ┌────────────────────┐
                                        │ engine/exception_  │
                                        │   agent.py (LLM)   │
                                        │  Tier 5: AI Logic  │
                                        └─────────┬──────────┘
                                                  │
                                                  ▼
                                        ┌────────────────────┐
                                        │ reconciliation_    │
                                        │ report.json        │
                                        └─────────┬──────────┘
                                                  │
                                                  ▼
                                        ┌────────────────────┐
                                        │   app.py (Streamlit)│
                                        │   Dashboard        │
                                        └────────────────────┘
```

**Pipeline Flow:**
1. **Data Generation** (`data/generate_data.py`) - Synthetic transactions with known ground truth
2. **Deterministic Matching** (`engine/matcher.py`) - Tiered rule-based classification (Tiers 1-4)
3. **Exception Investigation** (`engine/exception_agent.py`) - LLM analyzes Tier 5 mismatches
4. **Report Generation** - JSON output with per-transaction details
5. **Dashboard** (`app.py`) - Streamlit UI for visualization and drill-down

## What Broke And How I Fixed It

- **[Matching edge case]**: [Describe a matching edge case you had to handle - e.g., "Fee-adjusted matches where bank_amount == net_settled but ledger_amount == gross_amount required careful ordering of Tier 1 vs Tier 2 checks"]
- **[LLM prompt iteration]**: [Describe an LLM prompt iteration you made - e.g., "Initial Nemotron 3.5 responses included reasoning before JSON; fixed by extracting JSON from response body and switching to a non-reasoning model"]
- **[Data generation realism]**: [Describe a data generation issue - e.g., "Pending settlement transactions needed settlement_date within 3 business days of latest data date; adjusted generator to place settlement_date at END_DATE"]
- **[Dashboard performance]**: [Describe a dashboard issue - e.g., "Large JSON loads were slow; added @st.cache_data and filtered exception table to only unresolved cases"]

## How to Run

### Prerequisites
- Python 3.10+
- NVIDIA API key (for LLM exception investigation)

### Installation
```bash
# Clone and enter repo
cd recon-agent

# Install dependencies
pip install -r requirements.txt

# Set API key
# Windows PowerShell:
$env:NVIDIA_API_KEY="your-api-key-here"
# Or create .env file:
# NVIDIA_API_KEY=your-api-key-here
```

### Generate Synthetic Data
```bash
python data/generate_data.py
```
Outputs: `bank_statement.csv`, `settlement_report.csv`, `merchant_ledger.csv` in `data/`

### Run Backend Pipeline
```bash
python main.py
```
Outputs: `reconciliation_report.json` in `output/`

### Launch Dashboard
```bash
streamlit run app.py
```
Opens at `http://localhost:8501`

## Results

From a fresh run with seed 42 (90 transactions):

| Metric | Count | Percentage |
|--------|-------|------------|
| **Total Transactions** | 90 | 100% |
| **Auto Matched** (Tier 1) | 64 | 71.1% |
| **Fee Adjusted** (Tier 2) | 9 | 10.0% |
| **Pending Settlement** (Tier 3) | 7 | 7.8% |
| **Duplicates** (Tier 4) | 4 | 4.4% |
| **Genuine Mismatches** (Tier 5) | 6 | 6.7% |
| **Auto-Reconciliation Rate** | 84 | **93.3%** |
| **Exceptions for Human Review** | 6 | 6.7% |

All 6 injected genuine mismatches (₹50-500 variance) were correctly caught as exceptions and analyzed by the LLM agent.

## Project Structure

```
recon-agent/
├── app.py                    # Streamlit dashboard
├── main.py                   # CLI pipeline entrypoint
├── requirements.txt
├── README.md
├── data/
│   ├── generate_data.py      # Synthetic data generator
│   ├── bank_statement.csv
│   ├── settlement_report.csv
│   └── merchant_ledger.csv
├── engine/
│   ├── matcher.py            # Deterministic tiered matching
│   ├── exception_agent.py    # LLM exception investigation
│   └── models.py             # Data classes / schemas
└── output/
    └── reconciliation_report.json
```

## License

Hackathon project - Razorpay AI Buildathon 2026