# AI Finance Controller — Reconciliation Engine v2.0

A production-grade multi-source transaction reconciliation engine with AI-powered exception investigation, real-time dashboard, and full document management.

## What's New in v2.0

- **FastAPI Backend** — RESTful API with 10+ endpoints powering the dashboard
- **Next.js Dashboard** — Modern React 19 frontend with dark mode, charts, and timeline
- **PDF Document System** — Upload, download, and generate invoices + reconciliation reports
- **Enhanced AI Agent** — Real NVIDIA LLM integration with graceful heuristic fallback
- **Docker Support** — One-command full-stack deployment
- **21 Tests** — Comprehensive engine test suite with pytest
- **CSV Export** — Export any transaction set to CSV from the dashboard

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                        Frontend (Next.js)                        │
│   Dashboard │ Documents │ Chat │ Charts │ Dark Mode │ CSV/PDF   │
└────────────────────────┬─────────────────────────────────────────┘
                         │ HTTP
┌────────────────────────▼─────────────────────────────────────────┐
│                     Backend (FastAPI)                             │
│  /api/report  /api/ask  /api/documents  /api/invoice  /api/run  │
└────────────────────────┬─────────────────────────────────────────┘
                         │
┌────────────────────────▼─────────────────────────────────────────┐
│                    Engine (Python)                                │
│  matcher.py (5-tier rules) │ exception_agent.py (LLM/heuristic) │
│  models.py (data models)   │ pdf_generator.py (PDF creation)    │
└────────────────────────┬─────────────────────────────────────────┘
                         │
         ┌───────────────┼───────────────┐
         ▼               ▼               ▼
   Bank Statement   Settlement Report  Merchant Ledger
       (CSV)            (CSV)             (CSV)
```

## Quick Start

### Prerequisites
- Python 3.10+
- Node.js 18+

### 1. Install Dependencies

```bash
# Backend
pip install -r requirements.txt
pip install -r backend/requirements.txt

# Frontend
cd frontend && npm install && cd ..
```

### 2. Generate Data & Run

```bash
# Generate synthetic test data
python data/generate_data.py

# Run the reconciliation engine
python main.py
```

### 3. Start the Backend

```bash
# Terminal 1: FastAPI server
python -m uvicorn backend.main:app --reload --port 8000
```

### 4. Start the Frontend

```bash
# Terminal 2: Next.js dev server
cd frontend && npm run dev
```

Open **http://localhost:3000** — the dashboard is ready!

## Docker (One Command)

```bash
docker-compose up --build
```

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check with data file status |
| `/api/report` | GET | Full reconciliation report |
| `/api/report/exceptions` | GET | Exception transactions only |
| `/api/report/pdf` | GET | Download report as PDF |
| `/api/run-reconciliation` | POST | Trigger full reconciliation pipeline |
| `/api/ask` | POST | Ask the auditor agent a question |
| `/api/invoice/{ref_id}` | GET | Generate & download invoice PDF |
| `/api/documents` | GET | List all uploaded/generated documents |
| `/api/documents/upload` | POST | Upload any file (PDF, CSV, images, etc.) |
| `/api/documents/{id}/download` | GET | Download a document by ID |
| `/api/documents/{id}` | DELETE | Delete a document |

## Classification Tiers

| Tier | Classification | Description |
|------|---------------|-------------|
| 1 | `AUTO_MATCHED` | Perfect 3-way match across all sources |
| 2 | `AUTO_MATCHED_FEE_ADJUSTED` | Fee explains bank-vs-ledger gap |
| 3 | `PENDING_SETTLEMENT` | In settlement & ledger, not yet in bank (T+2) |
| 4 | `DUPLICATE_FLAG` | Same reference_id appears twice in one source |
| 5 | `EXCEPTION_UNRESOLVED` | Genuine mismatch → AI agent investigates |

## Dashboard Features

- **5 Metric Cards** — Total, auto-recon rate, matched, pending, needs review
- **Donut Chart** — Visual breakdown with center percentage
- **Transaction Timeline** — Date-based bar showing healthy vs exception ratio
- **Exception Table** — Sortable, filterable, searchable with CSV export
- **3-Source Comparison** — Side-by-side bank, settlement, ledger for each exception
- **AI Agent Analysis** — Confidence gauge, explanation, recommendation
- **Auditor Chat** — Ask questions about the report (works offline + LLM-powered)
- **Documents Tab** — Upload/download/manage any files, generate invoice PDFs
- **Dark Mode** — Toggle between light and dark themes
- **Toast Notifications** — Success/error/info feedback on all actions
- **Copy Reference IDs** — One-click copy for any reference ID

## Document System

### Upload
- Drag & drop or click to upload
- Supports: PDF, CSV, Excel, images, documents (any file up to 50MB)
- Categorize: General, Invoices, Receipts, Statements, Reports, Supporting Docs
- Filter documents by category

### Generate
- **Invoice PDF** — Professional invoice for any transaction with amounts, dates, and AI analysis
- **Reconciliation Report PDF** — Full summary with exception table
- Download individual invoices from the exception detail dialog
- Bulk download top N invoices

## Testing

```bash
# Run all tests
python -m pytest tests/ -v

# Run specific test class
python -m pytest tests/test_matcher.py::TestMatchTransactions -v
```

21 tests covering:
- Date parsing and settlement window logic
- All 5 classification tiers (perfect match, fee-adjusted, pending, duplicate, exception)
- Mixed transaction scenarios
- Edge cases (empty files, missing sources)
- Heuristic agent investigation
- Data model serialization

## Project Structure

```
recon-agent/
├── backend/
│   ├── main.py                    # FastAPI server (12 endpoints)
│   └── requirements.txt           # Backend dependencies
├── engine/
│   ├── matcher.py                 # 5-tier reconciliation engine
│   ├── exception_agent.py         # LLM + heuristic investigation
│   ├── models.py                  # Data models and enums
│   └── pdf_generator.py           # PDF invoice & report generation
├── frontend/
│   ├── src/
│   │   ├── app/page.tsx           # Main dashboard (1600+ lines)
│   │   ├── lib/api.ts             # API client (report + documents)
│   │   ├── lib/types.ts           # TypeScript interfaces
│   │   ├── lib/utils.ts           # Helpers, CSV export, theme
│   │   └── components/ui/         # Radix UI components
│   ├── Dockerfile
│   └── package.json
├── data/
│   ├── generate_data.py           # Synthetic data generator
│   ├── bank_statement.csv
│   ├── settlement_report.csv
│   └── merchant_ledger.csv
├── tests/
│   ├── test_matcher.py            # 21 engine tests
│   └── conftest.py
├── documents/                     # Uploaded & generated docs
│   ├── uploads/
│   └── generated/
├── output/
│   └── reconciliation_report.json
├── Dockerfile                     # Backend container
├── docker-compose.yml             # Full-stack orchestration
├── .env.example
├── main.py                        # CLI entry point
├── requirements.txt               # Python dependencies
└── README.md
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `NVIDIA_API_KEY` | API key for LLM-powered investigation | (empty = heuristic mode) |
| `NEXT_PUBLIC_API_URL` | Backend URL for frontend | `http://localhost:8000` |

### LLM Integration

Without `NVIDIA_API_KEY`, the system uses rule-based heuristics for exception investigation. With the key, it calls NVIDIA's Nemotron model for more nuanced analysis.

## Results

From a fresh run with seed 42 (90 transactions):

| Metric | Count | Percentage |
|--------|-------|------------|
| **Total Transactions** | 90 | 100% |
| **Auto Matched** (Tier 1) | 73 | 81.1% |
| **Fee Adjusted** (Tier 2) | 0 | 0.0% |
| **Pending Settlement** (Tier 3) | 7 | 7.8% |
| **Duplicates** (Tier 4) | 4 | 4.4% |
| **Genuine Mismatches** (Tier 5) | 6 | 6.7% |
| **Auto-Reconciliation Rate** | — | **88.9%** |

## Tech Stack

- **Backend**: Python, FastAPI, Uvicorn, Pydantic
- **Engine**: Pandas, dataclasses, enum
- **AI**: OpenAI SDK → NVIDIA Nemotron API (optional)
- **Frontend**: Next.js 16, React 19, TypeScript, Tailwind CSS v4
- **UI**: Radix UI, Lucide Icons, Recharts
- **PDF**: ReportLab
- **Testing**: pytest
- **Deploy**: Docker, Docker Compose

---

Built for Razorpay AI Buildathon 2026 • Track 4: AI Finance Controller
