import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, Any, Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from streamlit_extras.stylable_container import stylable_container

REPORT_PATH = Path("output/reconciliation_report.json")
MAIN_PY = Path("main.py")
DATA_DIR = Path("data")

st.set_page_config(
    page_title="AI Finance Controller — Reconciliation Dashboard",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state for onboarding
if "onboarding_step" not in st.session_state:
    st.session_state.onboarding_step = 0
if "show_onboarding" not in st.session_state:
    st.session_state.show_onboarding = not REPORT_PATH.exists()
if "demo_mode" not in st.session_state:
    st.session_state.demo_mode = False
if "expanded_exception" not in st.session_state:
    st.session_state.expanded_exception = None
if "help_visible" not in st.session_state:
    st.session_state.help_visible = True

# ─── CSS ──────────────────────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }
    
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        color: #1f2937;
        margin-bottom: 0.25rem;
        letter-spacing: -0.02em;
    }
    .subtitle {
        font-size: 1.1rem;
        color: #6b7280;
        margin-bottom: 2rem;
    }
    
    /* Onboarding overlay */
    .onboarding-overlay {
        position: fixed;
        top: 0; left: 0; right: 0; bottom: 0;
        background: rgba(0,0,0,0.6);
        z-index: 9999;
        display: flex;
        align-items: center;
        justify-content: center;
    }
    .onboarding-card {
        background: white;
        border-radius: 16px;
        padding: 2.5rem;
        max-width: 500px;
        margin: 1rem;
        box-shadow: 0 25px 50px -12px rgba(0,0,0,0.25);
        animation: slideUp 0.3s ease;
    }
    @keyframes slideUp {
        from { opacity: 0; transform: translateY(20px); }
        to { opacity: 1; transform: translateY(0); }
    }
    .onboarding-step-indicator {
        display: flex;
        gap: 8px;
        justify-content: center;
        margin-bottom: 1.5rem;
    }
    .onboarding-dot {
        width: 10px; height: 10px;
        border-radius: 50%;
        background: #e5e7eb;
        transition: all 0.3s ease;
    }
    .onboarding-dot.active {
        background: #2563eb;
        transform: scale(1.2);
    }
    .onboarding-dot.complete {
        background: #22c55e;
    }
    
    /* Feature cards */
    .feature-card {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 1.5rem;
        transition: all 0.2s ease;
    }
    .feature-card:hover {
        border-color: #2563eb;
        box-shadow: 0 4px 12px rgba(37,99,235,0.1);
        transform: translateY(-2px);
    }
    .feature-icon {
        width: 48px; height: 48px;
        border-radius: 12px;
        display: flex; align-items: center; justify-content: center;
        font-size: 1.5rem;
        margin-bottom: 1rem;
    }
    
    /* Metric cards */
    .metric-card {
        background: white;
        border: 1px solid #e5e7eb;
        border-radius: 12px;
        padding: 1.25rem;
        transition: all 0.2s ease;
    }
    .metric-card:hover {
        border-color: #d1d5db;
        box-shadow: 0 2px 8px rgba(0,0,0,0.05);
    }
    .metric-value {
        font-size: 2rem; font-weight: 700; color: #1f2937;
        line-height: 1.2;
    }
    .metric-label {
        font-size: 0.875rem; color: #6b7280; font-weight: 500;
        text-transform: uppercase; letter-spacing: 0.05em;
    }
    .metric-delta {
        font-size: 0.875rem; font-weight: 600;
    }
    .metric-delta.positive { color: #22c55e; }
    .metric-delta.negative { color: #ef4444; }
    
    /* Badges */
    .badge {
        display: inline-flex; align-items: center; gap: 0.375rem;
        padding: 0.375rem 0.875rem;
        border-radius: 9999px;
        font-size: 0.75rem; font-weight: 600;
    }
    .badge-success { background: #dcfce7; color: #166534; }
    .badge-warning { background: #fef3c7; color: #92400e; }
    .badge-error { background: #fee2e2; color: #991b1b; }
    .badge-info { background: #dbeafe; color: #1e40af; }
    .badge-neutral { background: #f3f4f6; color: #374151; }
    
    /* Help tooltip */
    .help-tooltip {
        position: relative;
        display: inline-block;
        cursor: help;
    }
    .help-tooltip .tooltip-text {
        visibility: hidden;
        position: absolute;
        bottom: 125%;
        left: 50%;
        transform: translateX(-50%);
        background: #1f2937;
        color: white;
        padding: 0.75rem 1rem;
        border-radius: 8px;
        font-size: 0.8rem;
        white-space: nowrap;
        z-index: 100;
        opacity: 0;
        transition: opacity 0.2s;
        pointer-events: none;
    }
    .help-tooltip:hover .tooltip-text {
        visibility: visible;
        opacity: 1;
    }
    
    /* Pulse animation for CTA */
    @keyframes pulse {
        0%, 100% { box-shadow: 0 0 0 0 rgba(37,99,235,0.4); }
        50% { box-shadow: 0 0 0 10px rgba(37,99,235,0); }
    }
    .pulse-button {
        animation: pulse 2s infinite;
    }
    
    /* Exception card */
    .exception-card {
        background: white;
        border: 1px solid #e5e7eb;
        border-radius: 12px;
        padding: 1.25rem;
        margin-bottom: 0.75rem;
        transition: all 0.2s ease;
    }
    .exception-card:hover {
        border-color: #d1d5db;
        box-shadow: 0 4px 12px rgba(0,0,0,0.05);
    }
    .exception-card.expanded {
        border-color: #2563eb;
        box-shadow: 0 8px 24px rgba(37,99,235,0.1);
    }
    
    /* Source badges */
    .source-badge {
        display: inline-flex; align-items: center; gap: 0.375rem;
        padding: 0.25rem 0.625rem;
        border-radius: 6px;
        font-size: 0.7rem; font-weight: 600;
        text-transform: uppercase;
    }
    .source-bank { background: #dbeafe; color: #1e40af; }
    .source-settlement { background: #fef3c7; color: #92400e; }
    .source-ledger { background: #dcfce7; color: #166534; }
    
    /* Progress ring */
    .progress-ring {
        transform: rotate(-90deg);
    }
    .progress-ring-circle {
        transition: stroke-dashoffset 0.5s ease;
    }
    
    /* Empty state */
    .empty-state {
        text-align: center;
        padding: 4rem 2rem;
        background: #f9fafb;
        border-radius: 16px;
        border: 2px dashed #d1d5db;
    }
    .empty-state-icon {
        font-size: 4rem; margin-bottom: 1rem;
    }
    
    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        background: #f3f4f6;
        border-radius: 8px;
        padding: 0.75rem 1.5rem;
        font-weight: 500;
    }
    .stTabs [aria-selected="true"] {
        background: #2563eb !important;
        color: white !important;
    }
    
    /* Hide streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
</style>
""", unsafe_allow_html=True)


# ─── HELPERS ──────────────────────────────────────────────────────────

@st.cache_data(show_spinner=False)
def load_report() -> Optional[Dict]:
    if not REPORT_PATH.exists():
        return None
    with open(REPORT_PATH, "r") as f:
        return json.load(f)


def run_reconciliation() -> tuple[bool, str, str]:
    try:
        result = subprocess.run(
            [sys.executable, str(MAIN_PY)],
            capture_output=True,
            text=True,
            cwd=Path.cwd(),
            timeout=120
        )
        return result.returncode == 0, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return False, "", "Pipeline timed out after 120 seconds"
    except Exception as e:
        return False, "", str(e)


def create_demo_report() -> Dict:
    """Generate a demo report for onboarding without running pipeline."""
    return {
        "summary": {
            "total_transactions": 1000,
            "auto_matched": 720,
            "auto_matched_fee_adjusted": 85,
            "pending_settlement": 78,
            "duplicate_flags": 12,
            "resolved_by_agent": 45,
            "unresolved_needs_human": 60,
            "auto_reconciliation_rate_pct": 92.8
        },
        "transactions": [
            {
                "reference_id": "RZP1234567",
                "classification": "FLAG_FOR_HUMAN_REVIEW",
                "bank_amount": 45230.00,
                "settlement_gross": 46120.00,
                "settlement_fee": 890.00,
                "settlement_net": 45230.00,
                "ledger_amount": 46450.00,
                "variance": 330.00,
                "settlement_date": "2026-09-14",
                "bank_date": "2026-09-14",
                "ledger_date": "2026-09-14",
                "agent_explanation": "Possible uncaptured promotional discount of ₹330 not reflected in settlement",
                "agent_confidence": 68,
                "agent_recommendation": "FLAG_FOR_HUMAN_REVIEW"
            },
            {
                "reference_id": "RZP7654321",
                "classification": "FLAG_FOR_HUMAN_REVIEW",
                "bank_amount": 28900.00,
                "settlement_gross": 29500.00,
                "settlement_fee": 600.00,
                "settlement_net": 28900.00,
                "ledger_amount": 30100.00,
                "variance": 600.00,
                "settlement_date": "2026-09-13",
                "bank_date": "2026-09-13",
                "ledger_date": "2026-09-13",
                "agent_explanation": "Manual ledger correction detected - amount increased by ₹600 post-settlement",
                "agent_confidence": 82,
                "agent_recommendation": "AUTO_RESOLVE"
            },
            {
                "reference_id": "RZP9999999",
                "classification": "INVESTIGATION_FAILED",
                "bank_amount": 15000.00,
                "settlement_gross": 15000.00,
                "settlement_fee": 300.00,
                "settlement_net": 14700.00,
                "ledger_amount": 15000.00,
                "variance": 0.0,
                "settlement_date": "2026-09-12",
                "bank_date": "2026-09-12",
                "ledger_date": "2026-09-12",
                "agent_explanation": "INVESTIGATION_FAILED: API timeout",
                "agent_confidence": 0,
                "agent_recommendation": "FLAG_FOR_HUMAN_REVIEW"
            }
        ]
    }


def render_onboarding():
    """Render interactive onboarding wizard."""
    steps = [
        {
            "title": "Welcome to AI Finance Controller",
            "content": "This dashboard helps you reconcile transactions across three financial sources automatically. Let me show you around!",
            "icon": "👋"
        },
        {
            "title": "How It Works",
            "content": "**3 Data Sources → Smart Matching → AI Investigation → Actionable Insights**\n\n1. **Bank Statement** - Money actually received\n2. **Settlement Report** - Gateway settlements with fees\n3. **Merchant Ledger** - Internal order records\n\nOur engine matches them in 4 deterministic tiers, then uses AI for the rest.",
            "icon": "🔄"
        },
        {
            "title": "The Dashboard",
            "content": "You'll see:\n• **Summary metrics** - Your reconciliation health at a glance\n• **Visual breakdown** - Charts showing where money flows\n• **Exception drill-down** - Deep-dive into mismatches with AI explanations\n\nClick any exception to see all 3 sources side-by-side.",
            "icon": "📊"
        },
        {
            "title": "Ready to Start?",
            "content": "Choose how you'd like to begin:",
            "icon": "🚀",
            "actions": True
        }
    ]
    
    step = st.session_state.onboarding_step
    total = len(steps)
    
    # Progress dots
    dots_html = '<div class="onboarding-step-indicator">'
    for i in range(total):
        cls = "onboarding-dot"
        if i < step:
            cls += " complete"
        elif i == step:
            cls += " active"
        dots_html += f'<div class="{cls}"></div>'
    dots_html += '</div>'
    
    s = steps[step]
    
    with st.container():
        st.markdown(f"""
        <div class="onboarding-card">
            {dots_html}
            <h2 style="text-align:center; margin-bottom:1rem;">{s['icon']} {s['title']}</h2>
            <div style="color:#374151; line-height:1.7; text-align:center;">{s['content']}</div>
        </div>
        """, unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    if step > 0:
        with col1:
            if st.button("← Back", use_container_width=True):
                st.session_state.onboarding_step -= 1
                st.rerun()
    
    with col3:
        if step < total - 1:
            if st.button("Next →", type="primary", use_container_width=True):
                st.session_state.onboarding_step += 1
                st.rerun()
        else:
            if st.button("🎯 Run My First Reconciliation", type="primary", use_container_width=True):
                st.session_state.show_onboarding = False
                st.session_state.onboarding_step = 0
                st.rerun()
            if st.button("🎮 Try Demo Mode First", use_container_width=True):
                st.session_state.demo_mode = True
                st.session_state.show_onboarding = False
                st.session_state.onboarding_step = 0
                st.rerun()


def render_header():
    """Render main header with help toggle."""
    col1, col2, col3 = st.columns([3, 1, 1])
    
    with col1:
        st.markdown('<div class="main-header">AI Finance Controller</div>', unsafe_allow_html=True)
        st.markdown('<div class="subtitle">Multi-source reconciliation with AI-powered exception investigation</div>', unsafe_allow_html=True)
    
    with col2:
        st.session_state.help_visible = st.checkbox(
            "💡 Show Help", 
            value=st.session_state.help_visible,
            help="Toggle contextual help tooltips throughout the dashboard"
        )
    
    with col3:
        if st.button("🔄 Restart Tour", help="Restart the interactive onboarding"):
            st.session_state.show_onboarding = True
            st.session_state.onboarding_step = 0
            st.rerun()


def render_help_panel():
    """Render contextual help sidebar."""
    with st.sidebar:
        st.markdown("### 💡 Quick Help")
        
        with st.expander("🎯 What am I looking at?", expanded=True):
            st.markdown("""
            This dashboard shows the results of reconciling **3 financial data sources**:
            
            | Source | What it is |
            |--------|------------|
            | 🏦 **Bank Statement** | Actual cash received |
            | 📄 **Settlement Report** | Gateway settlements (gross - fees = net) |
            | 📋 **Merchant Ledger** | Internal order records |
            """)
        
        with st.expander("📈 Understanding Classifications"):
            st.markdown("""
            **✅ Auto-reconciled (Green)**
            - **Auto Matched** - Perfect 3-way match
            - **Fee Adjusted** - Bank = Net, Ledger = Gross (fee explains gap)
            - **Pending Settlement** - In settlement & ledger, not yet in bank (T+2)
            - **Resolved by Agent** - AI explained & auto-resolved
            
            **⚠️ Needs Review (Orange/Red)**
            - **Duplicates** - Same ID appears twice
            - **Unresolved** - AI couldn't explain confidently
            """)
        
        with st.expander("🤖 AI Agent"):
            st.markdown("""
            For **Tier 5 exceptions** (genuine mismatches), our LLM agent:
            1. Reads all 3 sources
            2. Proposes most likely explanation
            3. Scores confidence (0-100%)
            4. Recommends: **Auto-resolve** or **Flag for human**
            
            *Honest uncertainty*: Returns "NO_CONFIDENT_EXPLANATION" rather than guessing.
            """)
        
        with st.expander("⌨️ Keyboard Shortcuts"):
            st.markdown("""
            - `R` - Run new reconciliation
            - `D` - Toggle demo mode
            - `H` - Toggle help panel
            - `Esc` - Close expanded exception
            """)
        
        st.divider()
        
        # Quick actions
        st.markdown("### ⚡ Quick Actions")
        
        if st.button("🔄 Run Reconciliation", use_container_width=True, type="primary"):
            with st.spinner("Running pipeline..."):
                success, stdout, stderr = run_reconciliation()
                if success:
                    st.success("Done! Reloading...")
                    st.cache_data.clear()
                    time.sleep(0.5)
                    st.rerun()
                else:
                    st.error(f"Failed: {stderr or stdout}")
        
        if st.button("🎮 Toggle Demo Mode", use_container_width=True):
            st.session_state.demo_mode = not st.session_state.demo_mode
            st.rerun()
        
        if st.button("🗑️ Clear Cache & Reload", use_container_width=True):
            st.cache_data.clear()
            st.rerun()
        
        st.divider()
        
        # System status
        st.markdown("### 📡 System Status")
        report = load_report() if not st.session_state.demo_mode else create_demo_report()
        if report:
            st.success("✅ Report loaded")
            st.caption(f"{report['summary']['total_transactions']} transactions • {report['summary']['auto_reconciliation_rate_pct']:.1f}% auto-rate")
        else:
            st.warning("⚠️ No report found")
        
        # Data files status
        st.caption("**Data Files:**")
        for f in ["bank_statement.csv", "settlement_report.csv", "merchant_ledger.csv"]:
            exists = (DATA_DIR / f).exists()
            st.caption(f"{'✅' if exists else '❌'} {f}")


def render_summary_cards(report: Dict):
    """Render interactive metric cards with tooltips."""
    summary = report["summary"]
    total = summary["total_transactions"]
    
    metrics = [
        {
            "label": "Total Processed",
            "value": f"{total:,}",
            "delta": None,
            "help": "Total unique transactions across all sources"
        },
        {
            "label": "Auto-Reconciliation Rate",
            "value": f"{summary['auto_reconciliation_rate_pct']:.1f}%",
            "delta": f"+{summary['auto_reconciliation_rate_pct']:.1f}% vs manual",
            "help": "Percentage resolved without human intervention (Tiers 1-4 + AI resolved)"
        },
        {
            "label": "Auto Matched",
            "value": f"{summary['auto_matched'] + summary['auto_matched_fee_adjusted']:,}",
            "delta": f"{(summary['auto_matched'] + summary['auto_matched_fee_adjusted'])/total*100:.1f}%",
            "help": "Perfect matches (Tier 1) + Fee-explained matches (Tier 2)"
        },
        {
            "label": "Pending Settlement",
            "value": f"{summary['pending_settlement']:,}",
            "delta": f"{summary['pending_settlement']} in transit",
            "help": "Present in settlement & ledger, not yet in bank (normal T+2 delay)"
        },
        {
            "label": "Needs Human Review",
            "value": f"{summary['unresolved_needs_human']:,}",
            "delta": f"{summary['unresolved_needs_human']/total*100:.1f}%",
            "help": "Genuine mismatches AI couldn't confidently explain"
        }
    ]
    
    cols = st.columns(5)
    for i, m in enumerate(metrics):
        with cols[i]:
            delta_class = "positive" if m["delta"] and not "review" in m["label"].lower() else "negative"
            help_html = f'<span class="help-tooltip">❓<span class="tooltip-text">{m["help"]}</span></span>' if st.session_state.help_visible else ""
            
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">{m['label']} {help_html}</div>
                <div class="metric-value">{m['value']}</div>
                {f'<div class="metric-delta {delta_class}">{m["delta"]}</div>' if m["delta"] else ''}
            </div>
            """, unsafe_allow_html=True)


def render_breakdown_charts(report: Dict):
    """Render interactive charts with clickable legends."""
    summary = report["summary"]
    
    chart_data = pd.DataFrame({
        "Category": [
            "Auto Matched", "Fee Adjusted", "Pending Settlement",
            "Resolved by Agent", "Duplicates", "Unresolved"
        ],
        "Count": [
            summary['auto_matched'],
            summary['auto_matched_fee_adjusted'],
            summary['pending_settlement'],
            summary['resolved_by_agent'],
            summary['duplicate_flags'],
            summary['unresolved_needs_human']
        ],
        "Status": ["healthy"] * 4 + ["attention"] * 2,
        "Description": [
            "Perfect 3-way match (Tier 1)",
            "Fee explains bank-vs-ledger gap (Tier 2)",
            "Settlement in transit, not yet in bank (Tier 3)",
            "AI agent explained & auto-resolved (Tier 5)",
            "Same reference ID appears twice (Tier 4)",
            "Genuine mismatch - AI uncertain (Tier 5)"
        ]
    })
    
    tab1, tab2, tab3 = st.tabs(["📊 Bar Chart", "🥧 Distribution", "📋 Details"])
    
    with tab1:
        fig = px.bar(
            chart_data,
            x="Category",
            y="Count",
            color="Status",
            color_discrete_map={"healthy": "#22c55e", "attention": "#f97316"},
            text="Count",
            hover_data=["Description"],
            custom_data=["Description"]
        )
        fig.update_traces(
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Count: %{y}<br>%{customdata[0]}<extra></extra>"
        )
        fig.update_layout(
            showlegend=True,
            height=400,
            xaxis_title="",
            yaxis_title="Transaction Count",
            plot_bgcolor="white",
            paper_bgcolor="white",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        st.plotly_chart(fig, use_container_width=True, on_select="rerun")
    
    with tab2:
        fig_pie = px.pie(
            chart_data,
            values="Count",
            names="Category",
            color="Status",
            color_discrete_map={"healthy": "#22c55e", "attention": "#f97316"},
            hole=0.5,
            hover_data=["Description"]
        )
        fig_pie.update_traces(textposition="inside", textinfo="percent+label")
        fig_pie.update_layout(height=400, paper_bgcolor="white", showlegend=True)
        st.plotly_chart(fig_pie, use_container_width=True)
    
    with tab3:
        for _, row in chart_data.iterrows():
            badge_class = "badge-success" if row["Status"] == "healthy" else "badge-warning"
            with st.container():
                c1, c2, c3 = st.columns([3, 1, 4])
                with c1:
                    st.markdown(f"**{row['Category']}**")
                with c2:
                    st.markdown(f"<span class='badge {badge_class}'>{row['Count']:,}</span>", unsafe_allow_html=True)
                with c3:
                    st.caption(row['Description'])


def render_exception_drilldown(report: Dict):
    """Render interactive exception drill-down with full context."""
    transactions = report["transactions"]
    
    exception_txns = [
        t for t in transactions 
        if t["classification"] in ("EXCEPTION_UNRESOLVED", "INVESTIGATION_FAILED", "FLAG_FOR_HUMAN_REVIEW")
    ]
    
    if not exception_txns:
        st.balloons()
        st.success("🎉 No exceptions! All transactions reconciled automatically.")
        return
    
    st.markdown("### 🔍 Exception Drill-Down")
    
    # Search and filters
    col1, col2, col3 = st.columns([3, 1, 1])
    with col1:
        search = st.text_input(
            "🔎 Search Reference ID", 
            placeholder="Type RZP... (e.g., RZP1234567)",
            help="Filter exceptions by reference ID"
        )
    with col2:
        filter_class = st.selectbox(
            "Filter by Type",
            ["All"] + sorted(set(t["classification"] for t in exception_txns))
        )
    with col3:
        sort_by = st.selectbox("Sort by", ["Variance (High→Low)", "Confidence (Low→High)", "Reference ID"])
    
    # Apply filters
    filtered = exception_txns
    if search:
        filtered = [t for t in filtered if search.upper() in t["reference_id"].upper()]
    if filter_class != "All":
        filtered = [t for t in filtered if t["classification"] == filter_class]
    
    # Sort
    if sort_by == "Variance (High→Low)":
        filtered.sort(key=lambda x: abs(x.get("variance") or 0), reverse=True)
    elif sort_by == "Confidence (Low→High)":
        filtered.sort(key=lambda x: x.get("agent_confidence") or 0)
    
    st.caption(f"Showing **{len(filtered)}** of **{len(exception_txns)}** exceptions")
    
    if not filtered:
        st.info("No exceptions match your filters.")
        return
    
    # Render each exception as an interactive card
    for idx, txn in enumerate(filtered):
        ref_id = txn["reference_id"]
        is_expanded = st.session_state.expanded_exception == ref_id
        variance = txn.get("variance") or 0
        classification = txn["classification"]
        confidence = txn.get("agent_confidence", 0)
        explanation = txn.get("agent_explanation")
        recommendation = txn.get("agent_recommendation")
        
        # Classification badge
        badge_map = {
            "EXCEPTION_UNRESOLVED": ("badge-warning", "⚠️ Unresolved"),
            "INVESTIGATION_FAILED": ("badge-error", "❌ Investigation Failed"),
            "FLAG_FOR_HUMAN_REVIEW": ("badge-warning", "👤 Needs Human Review")
        }
        badge_class, badge_text = badge_map.get(classification, ("badge-neutral", classification))
        
        # Variance display
        var_color = "#ef4444" if variance > 0 else "#22c55e" if variance < 0 else "#6b7280"
        var_str = f"₹{variance:,.2f}" if variance != 0 else "—"
        
        card_class = "exception-card expanded" if is_expanded else "exception-card"
        
        with stylable_container(
            key=f"exception_{ref_id}",
            css_styles=f"""
                .stContainer {{ 
                    background: white; 
                    border: 1px solid {'#2563eb' if is_expanded else '#e5e7eb'};
                    border-radius: 12px;
                    padding: 1.25rem;
                    margin-bottom: 0.75rem;
                    transition: all 0.2s ease;
                }}
            """
        ):
            # Header row
            hcol1, hcol2, hcol3, hcol4 = st.columns([3, 2, 1, 1])
            
            with hcol1:
                st.markdown(f"### {ref_id}")
            
            with hcol2:
                st.markdown(f"<span class='badge {badge_class}'>{badge_text}</span>", unsafe_allow_html=True)
            
            with hcol3:
                st.markdown(f"<span style='color:{var_color}; font-weight:600;'>Variance: {var_str}</span>", unsafe_allow_html=True)
            
            with hcol4:
                if confidence is not None:
                    conf_color = "#22c55e" if confidence >= 70 else "#f97316" if confidence >= 40 else "#ef4444"
                    st.markdown(f"<span style='color:{conf_color}; font-weight:600;'>Confidence: {confidence}%</span>", unsafe_allow_html=True)
                else:
                    st.markdown(f"<span style='color:#6b7280; font-weight:600;'>Confidence: —</span>", unsafe_allow_html=True)
            
            # Expand/collapse button
            if st.button(
                "🔽 Collapse" if is_expanded else "🔍 Expand Details",
                key=f"toggle_{ref_id}",
                use_container_width=True
            ):
                st.session_state.expanded_exception = None if is_expanded else ref_id
                st.rerun()
            
            # Expanded content
            if is_expanded:
                st.divider()
                
                # Three-source comparison
                st.markdown("#### 📋 Three-Source Comparison")
                src1, src2, src3 = st.columns(3)
                
                with src1:
                    st.markdown("""
                    <div class="source-badge source-bank">🏦 Bank Statement</div>
                    """, unsafe_allow_html=True)
                    if txn.get("bank_amount"):
                        st.metric("Amount Received", f"₹{txn['bank_amount']:,.2f}")
                        st.caption(f"Date: {txn.get('bank_date', '—')}")
                    else:
                        st.error("❌ Not present in bank")
                
                with src2:
                    st.markdown("""
                    <div class="source-badge source-settlement">📄 Settlement Report</div>
                    """, unsafe_allow_html=True)
                    if txn.get("settlement_gross"):
                        st.metric("Gross Amount", f"₹{txn['settlement_gross']:,.2f}")
                        st.caption(f"Fee: ₹{txn.get('settlement_fee', 0):,.2f}")
                        st.caption(f"Net Settled: ₹{txn.get('settlement_net', 0):,.2f}")
                        st.caption(f"Settlement Date: {txn.get('settlement_date', '—')}")
                    else:
                        st.error("❌ Not present in settlement")
                
                with src3:
                    st.markdown("""
                    <div class="source-badge source-ledger">📋 Merchant Ledger</div>
                    """, unsafe_allow_html=True)
                    if txn.get("ledger_amount"):
                        st.metric("Ledger Amount", f"₹{txn['ledger_amount']:,.2f}")
                        st.caption(f"Order Date: {txn.get('ledger_date', '—')}")
                    else:
                        st.error("❌ Not present in ledger")
                
                st.divider()
                
                # Agent analysis section
                st.markdown("#### 🤖 AI Agent Analysis")
                
                if explanation and explanation not in ("—", "PARSE_ERROR", "INVESTIGATION_FAILED"):
                    if recommendation == "AUTO_RESOLVE":
                        st.markdown("<span class='badge badge-success'>✅ AUTO-RESOLVED BY AGENT</span>", unsafe_allow_html=True)
                    else:
                        st.markdown("<span class='badge badge-warning'>⚠️ FLAGGED FOR HUMAN REVIEW</span>", unsafe_allow_html=True)
                    
                    # Confidence gauge
                    gcol1, gcol2 = st.columns([1, 3])
                    with gcol1:
                        fig_gauge = go.Figure(go.Indicator(
                            mode="gauge+number",
                            value=confidence,
                            domain={'x': [0, 1], 'y': [0, 1]},
                            title={'text': "Confidence"},
                            gauge={
                                'axis': {'range': [0, 100]},
                                'bar': {'color': "#2563eb"},
                                'steps': [
                                    {'range': [0, 40], 'color': "#fee2e2"},
                                    {'range': [40, 70], 'color': "#fef3c7"},
                                    {'range': [70, 100], 'color': "#dcfce7"}
                                ],
                                'threshold': {
                                    'line': {'color': "red", 'width': 4},
                                    'thickness': 0.75,
                                    'value': 70
                                }
                            }
                        ))
                        fig_gauge.update_layout(height=200, margin=dict(l=10, r=10, t=30, b=10))
                        st.plotly_chart(fig_gauge, use_container_width=True)
                    
                    with gcol2:
                        st.markdown("**Proposed Explanation:**")
                        st.info(explanation)
                        
                        if recommendation == "AUTO_RESOLVE":
                            st.success("🤖 Agent recommends: **Auto-resolve** — High confidence explanation")
                        else:
                            st.warning("👤 Agent recommends: **Human review needed** — Uncertainty remains")
                        
                        # Action buttons
                        acol1, acol2 = st.columns(2)
                        with acol1:
                            if st.button("✅ Mark Resolved", key=f"resolve_{ref_id}", use_container_width=True):
                                st.success("Marked as resolved! (In production, this would update the report)")
                        with acol2:
                            if st.button("📝 Add Note", key=f"note_{ref_id}", use_container_width=True):
                                note = st.text_area("Add investigation note:", key=f"note_input_{ref_id}")
                                if note:
                                    st.success("Note saved!")
                else:
                    st.markdown("<span class='badge badge-error'>❌ INVESTIGATION FAILED</span>", unsafe_allow_html=True)
                    st.error("The AI agent could not complete analysis. Manual investigation required.")
                    if st.button("🔁 Retry Investigation", key=f"retry_{ref_id}", use_container_width=True):
                        st.info("Would re-trigger LLM investigation in production.")


def render_empty_state():
    """Render engaging empty state with clear next steps."""
    st.markdown("""
    <div class="empty-state">
        <div class="empty-state-icon">📊</div>
        <h2>No Reconciliation Report Yet</h2>
        <p style="color:#6b7280; font-size:1.1rem; margin-bottom:2rem;">
            Welcome! Let's run your first reconciliation to see the dashboard in action.
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if st.button("🚀 Generate Data & Run Reconciliation", type="primary", use_container_width=True):
            with st.spinner("Generating synthetic data..."):
                subprocess.run([sys.executable, "data/generate_data.py"], capture_output=True)
            with st.spinner("Running reconciliation pipeline..."):
                success, stdout, stderr = run_reconciliation()
                if success:
                    st.success("✅ All done! Loading dashboard...")
                    st.cache_data.clear()
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error(f"Pipeline failed: {stderr or stdout}")


def main():
    # Render onboarding if needed
    if st.session_state.show_onboarding:
        render_onboarding()
        return
    
    # Sidebar help
    render_help_panel()
    
    # Main header
    render_header()
    
    # Demo mode banner
    if st.session_state.demo_mode:
        st.info("🎮 **Demo Mode Active** — Showing sample data. Toggle off in sidebar to use real data.")
    
    # Load report
    report = create_demo_report() if st.session_state.demo_mode else load_report()
    
    if not report:
        render_empty_state()
        return
    
    # Run button row
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        if st.button("🔄 Run New Reconciliation", type="primary", use_container_width=True):
            with st.spinner("Running reconciliation pipeline..."):
                success, stdout, stderr = run_reconciliation()
                if success:
                    st.success("Reconciliation completed! Reloading...")
                    st.cache_data.clear()
                    st.rerun()
                else:
                    st.error(f"Pipeline failed: {stderr or stdout}")
    with col2:
        st.caption(f"Last updated: {time.strftime('%H:%M:%S')}")
    with col3:
        if st.button("🎮 Demo Mode", use_container_width=True):
            st.session_state.demo_mode = not st.session_state.demo_mode
            st.rerun()
    
    st.divider()
    
    # Summary cards
    render_summary_cards(report)
    st.divider()
    
    # Charts
    render_breakdown_charts(report)
    st.divider()
    
    # Exception drill-down
    render_exception_drilldown(report)
    
    # Footer
    st.divider()
    st.caption("AI Finance Controller • Razorpay AI Buildathon 2026 • Track 4")


if __name__ == "__main__":
    main()