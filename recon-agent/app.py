import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

REPORT_PATH = Path("output/reconciliation_report.json")
MAIN_PY = Path("main.py")

st.set_page_config(
    page_title="AI Finance Controller — Reconciliation Dashboard",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Custom CSS for clean look
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        color: #1f2937;
        margin-bottom: 0.25rem;
    }
    .subtitle {
        font-size: 1.1rem;
        color: #6b7280;
        margin-bottom: 2rem;
    }
    .metric-card {
        background: #f9fafb;
        border-radius: 8px;
        padding: 1rem;
        border: 1px solid #e5e7eb;
    }
    .badge-unresolved {
        background: #fef3c7;
        color: #92400e;
        padding: 0.25rem 0.75rem;
        border-radius: 9999px;
        font-size: 0.75rem;
        font-weight: 600;
    }
    .badge-resolved {
        background: #dcfce7;
        color: #166534;
        padding: 0.25rem 0.75rem;
        border-radius: 9999px;
        font-size: 0.75rem;
        font-weight: 600;
    }
    .stButton > button {
        background-color: #2563eb;
        color: white;
        border-radius: 6px;
        padding: 0.5rem 1.5rem;
        font-weight: 600;
        border: none;
    }
    .stButton > button:hover {
        background-color: #1d4ed8;
    }
    .expander-header {
        font-weight: 600;
        font-size: 0.95rem;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def load_report():
    if not REPORT_PATH.exists():
        return None
    with open(REPORT_PATH, "r") as f:
        return json.load(f)


def run_reconciliation():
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


def render_summary(report):
    summary = report["summary"]
    total = summary["total_transactions"]
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric("Total Transactions", f"{total:,}")
    
    with col2:
        st.metric("Auto-Reconciliation Rate", f"{summary['auto_reconciliation_rate_pct']:.1f}%")
    
    with col3:
        auto_matched = summary['auto_matched'] + summary['auto_matched_fee_adjusted']
        st.metric("Auto Matched", f"{auto_matched:,}", f"{(auto_matched/total*100):.1f}%")
    
    with col4:
        pending = summary['pending_settlement']
        st.metric("Pending Settlement", f"{pending:,}", f"{(pending/total*100):.1f}%")
    
    with col5:
        unresolved = summary['unresolved_needs_human']
        st.metric("Unresolved", f"{unresolved:,}", f"{(unresolved/total*100):.1f}%")

    st.divider()

    # Detailed breakdown
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("**✅ Healthy Categories**")
        st.write(f"• Auto Matched: {summary['auto_matched']:,}")
        st.write(f"• Fee Adjusted: {summary['auto_matched_fee_adjusted']:,}")
        st.write(f"• Pending Settlement: {summary['pending_settlement']:,}")
        st.write(f"• Resolved by Agent: {summary['resolved_by_agent']:,}")
    
    with col2:
        st.markdown("**⚠️ Needs Attention**")
        st.write(f"• Duplicates: {summary['duplicate_flags']:,}")
        st.write(f"• Unresolved: {summary['unresolved_needs_human']:,}")
    
    with col3:
        st.markdown("**📊 Summary**")
        auto_total = summary['auto_matched'] + summary['auto_matched_fee_adjusted'] + summary['pending_settlement'] + summary['resolved_by_agent']
        st.write(f"• Auto-reconciled: {auto_total:,} ({(auto_total/total*100):.1f}%)")
        st.write(f"• Manual review: {summary['unresolved_needs_human']:,} ({(summary['unresolved_needs_human']/total*100):.1f}%)")


def render_charts(report):
    summary = report["summary"]
    
    # Prepare data for chart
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
        "Status": [
            "healthy", "healthy", "healthy", "healthy", "attention", "attention"
        ]
    })
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        fig = px.bar(
            chart_data,
            x="Category",
            y="Count",
            color="Status",
            color_discrete_map={"healthy": "#22c55e", "attention": "#f97316"},
            title="Transaction Classification Breakdown",
            text="Count"
        )
        fig.update_traces(textposition="outside")
        fig.update_layout(
            showlegend=False,
            height=400,
            xaxis_title="",
            yaxis_title="Count",
            plot_bgcolor="white",
            paper_bgcolor="white"
        )
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        fig_pie = px.pie(
            chart_data,
            values="Count",
            names="Category",
            color="Status",
            color_discrete_map={"healthy": "#22c55e", "attention": "#f97316"},
            title="Distribution",
            hole=0.4
        )
        fig_pie.update_layout(height=400, paper_bgcolor="white")
        st.plotly_chart(fig_pie, use_container_width=True)


def render_exception_table(report):
    transactions = report["transactions"]
    
    # Filter for exceptions
    exception_txns = [
        t for t in transactions 
        if t["classification"] in ("EXCEPTION_UNRESOLVED", "INVESTIGATION_FAILED", "FLAG_FOR_HUMAN_REVIEW")
    ]
    
    if not exception_txns:
        st.info("No exceptions found — all transactions reconciled!")
        return
    
    st.markdown("### 🔍 Exception Drill-Down")
    st.caption(f"Showing {len(exception_txns)} exceptions requiring human review")
    
    # Search filter
    search = st.text_input("🔎 Search by Reference ID", placeholder="Type RZP... to filter")
    
    if search:
        exception_txns = [t for t in exception_txns if search.upper() in t["reference_id"].upper()]
        st.caption(f"Filtered to {len(exception_txns)} results")
    
    # Prepare table data
    table_data = []
    for t in exception_txns:
        variance = t.get("variance")
        var_str = f"₹{variance:,.2f}" if variance is not None else "—"
        table_data.append({
            "Reference ID": t["reference_id"],
            "Classification": t["classification"],
            "Variance": var_str,
            "Agent Explanation": t.get("agent_explanation") or "—",
            "Confidence": f"{t.get('agent_confidence', 0)}%" if t.get("agent_confidence") else "—",
        })
    
    df = pd.DataFrame(table_data)
    
    # Display as expandable rows
    for idx, row in df.iterrows():
        txn = exception_txns[idx]
        with st.expander(f"**{row['Reference ID']}**  |  {row['Classification']}  |  Variance: {row['Variance']}  |  Confidence: {row['Confidence']}", expanded=False):
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.markdown("**🏦 Bank Statement**")
                if txn.get("bank_amount"):
                    st.metric("Amount", f"₹{txn['bank_amount']:,.2f}")
                    st.write(f"Date: {txn.get('bank_date', '—')}")
                else:
                    st.write("*Not present*")
            
            with col2:
                st.markdown("**📄 Settlement Report**")
                if txn.get("settlement_gross"):
                    st.metric("Gross", f"₹{txn['settlement_gross']:,.2f}")
                    st.write(f"Fee: ₹{txn.get('settlement_fee', 0):,.2f}")
                    st.write(f"Net: ₹{txn.get('settlement_net', 0):,.2f}")
                    st.write(f"Settlement Date: {txn.get('settlement_date', '—')}")
                else:
                    st.write("*Not present*")
            
            with col3:
                st.markdown("**📋 Merchant Ledger**")
                if txn.get("ledger_amount"):
                    st.metric("Amount", f"₹{txn['ledger_amount']:,.2f}")
                    st.write(f"Order Date: {txn.get('ledger_date', '—')}")
                else:
                    st.write("*Not present*")
            
            st.divider()
            
            # Agent analysis
            explanation = txn.get("agent_explanation")
            confidence = txn.get("agent_confidence", 0)
            recommendation = txn.get("agent_recommendation")
            
            if explanation and explanation != "—":
                if recommendation == "AUTO_RESOLVE":
                    st.markdown(f'<span class="badge-resolved">✅ AUTO RESOLVED</span>', unsafe_allow_html=True)
                else:
                    st.markdown(f'<span class="badge-unresolved">⚠️ UNRESOLVED — NEEDS HUMAN REVIEW</span>', unsafe_allow_html=True)
                
                st.markdown("**🤖 Agent Analysis**")
                st.write(explanation)
                st.progress(confidence / 100 if confidence else 0)
                st.caption(f"Confidence: {confidence}%")
            else:
                st.markdown(f'<span class="badge-unresolved">⚠️ UNRESOLVED — NEEDS HUMAN REVIEW</span>', unsafe_allow_html=True)
                st.write("No agent explanation available.")


def main():
    # Header
    st.markdown('<div class="main-header">AI Finance Controller — Multi-Source Reconciliation Agent</div>', unsafe_allow_html=True)
    st.markdown('<div class="subtitle">Automated transaction reconciliation across Bank Statement, Settlement Report, and Merchant Ledger with LLM-powered exception investigation</div>', unsafe_allow_html=True)
    
    # Run Reconciliation button at top
    col_btn, col_status = st.columns([1, 4])
    with col_btn:
        if st.button("🔄 Run New Reconciliation", type="primary", use_container_width=True):
            with st.spinner("Running reconciliation pipeline..."):
                success, stdout, stderr = run_reconciliation()
                if success:
                    st.success("Reconciliation completed! Reloading...")
                    st.cache_data.clear()
                    st.rerun()
                else:
                    st.error(f"Pipeline failed: {stderr or stdout}")
    
    with col_status:
        if not REPORT_PATH.exists():
            st.warning("No reconciliation report found. Click **Run New Reconciliation** to generate one.")
            return
    
    st.divider()
    
    # Load and render report
    report = load_report()
    if not report:
        st.error("Failed to load reconciliation report.")
        return
    
    # Summary
    render_summary(report)
    st.divider()
    
    # Charts
    render_charts(report)
    st.divider()
    
    # Exception drill-down
    render_exception_table(report)


if __name__ == "__main__":
    main()