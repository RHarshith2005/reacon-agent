"""
Exception Investigation Agent
==============================
Analyzes transaction mismatches that cannot be resolved by deterministic rules.
Uses NVIDIA LLM API when available, falls back to heuristic-based analysis.
"""

import json
import os
import re
import time
from typing import List, Optional

from .models import MatchedTransaction, ExceptionAgentResult, AgentRecommendation


MODEL = "nvidia/nemotron-3-ultra-550b-a55b"
MAX_RETRIES = 2
CONFIDENCE_THRESHOLD = 70
BASE_URL = "https://integrate.api.nvidia.com/v1"


SYSTEM_PROMPT = """You are a financial reconciliation expert investigating transaction mismatches between three sources:
1. Bank Statement (actual money received)
2. Settlement Report (payment gateway settlement)
3. Merchant Ledger (internal order records)

Your task is to analyze the discrepancy and propose the MOST LIKELY explanation.

Common mismatch patterns in Indian fintech:
- Uncaptured discounts / promotional adjustments
- Manual ledger corrections by finance team
- Data entry errors (typos in amounts)
- Partial refunds not recorded in ledger
- TDS/tax deductions at source
- Currency conversion differences
- Gateway fee structure changes
- Chargebacks or disputes

Rules:
- Respond ONLY with valid JSON at the END of your response
- If you cannot find a PLAUSIBLE explanation, return "NO_CONFIDENT_EXPLANATION" with confidence 0
- Do NOT guess or hallucinate - be honest about uncertainty
- Confidence 0-100: how certain you are in your explanation
- Recommendation: "AUTO_RESOLVE" if confidence >= 70 AND explanation is clear, else "FLAG_FOR_HUMAN_REVIEW"

JSON format (output ONLY this at the end):
{
  "proposed_explanation": "string or NO_CONFIDENT_EXPLANATION",
  "confidence_score": 0-100,
  "recommendation": "AUTO_RESOLVE" | "FLAG_FOR_HUMAN_REVIEW"
}"""


def build_user_prompt(txn: MatchedTransaction) -> str:
    parts = [f"Transaction Reference: {txn.reference_id}", ""]

    if txn.bank_amount is not None:
        parts.append(f"Bank Statement: ₹{txn.bank_amount:,.2f} (date: {txn.bank_date})")
    if txn.settlement_gross is not None:
        parts.append(
            f"Settlement Report: Gross ₹{txn.settlement_gross:,.2f}, "
            f"Fee ₹{txn.settlement_fee:,.2f}, Net ₹{txn.settlement_net:,.2f} "
            f"(settlement date: {txn.settlement_date})"
        )
    if txn.ledger_amount is not None:
        parts.append(f"Merchant Ledger: ₹{txn.ledger_amount:,.2f} (order date: {txn.ledger_date})")

    if txn.variance is not None:
        parts.append(f"\nVariance (Ledger - Settlement Gross): ₹{txn.variance:,.2f}")

    parts.append("\nAnalyze this mismatch and provide your assessment in the required JSON format.")
    return "\n".join(parts)


def extract_json(text: str) -> Optional[dict]:
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except Exception:
            pass
    return None


def parse_agent_response(response_text: str, reference_id: str) -> ExceptionAgentResult:
    data = extract_json(response_text)
    if not data:
        return ExceptionAgentResult(
            reference_id=reference_id,
            proposed_explanation="PARSE_ERROR",
            confidence_score=0,
            recommendation=AgentRecommendation.FLAG_FOR_HUMAN_REVIEW
        )

    explanation = data.get("proposed_explanation", "NO_CONFIDENT_EXPLANATION")
    confidence = int(data.get("confidence_score", 0))
    rec_str = data.get("recommendation", "FLAG_FOR_HUMAN_REVIEW")

    if explanation == "NO_CONFIDENT_EXPLANATION":
        confidence = 0
        recommendation = AgentRecommendation.FLAG_FOR_HUMAN_REVIEW
    else:
        recommendation = (
            AgentRecommendation(rec_str)
            if confidence >= CONFIDENCE_THRESHOLD
            else AgentRecommendation.FLAG_FOR_HUMAN_REVIEW
        )

    return ExceptionAgentResult(
        reference_id=reference_id,
        proposed_explanation=explanation,
        confidence_score=confidence,
        recommendation=recommendation
    )


# ---------------------------------------------------------------------------
# Heuristic-based investigation (no API key required)
# ---------------------------------------------------------------------------
def _heuristic_investigate(txn: MatchedTransaction) -> ExceptionAgentResult:
    """Rule-based investigation when no LLM API key is available."""
    variance = txn.variance or 0
    variance_abs = abs(variance)

    # Missing sources
    if txn.bank_amount is None and txn.settlement_gross is not None:
        return ExceptionAgentResult(
            reference_id=txn.reference_id,
            proposed_explanation=(
                "Transaction present in settlement and ledger but missing from bank statement. "
                "Most likely pending settlement (T+2 delay) or bank processing lag."
            ),
            confidence_score=80,
            recommendation=AgentRecommendation.AUTO_RESOLVE
        )

    if txn.settlement_gross is None and txn.bank_amount is not None:
        return ExceptionAgentResult(
            reference_id=txn.reference_id,
            proposed_explanation=(
                "Bank received funds but no corresponding settlement record found. "
                "Possibly a direct bank transfer or settlement pending."
            ),
            confidence_score=60,
            recommendation=AgentRecommendation.FLAG_FOR_HUMAN_REVIEW
        )

    # Variance-based analysis
    if variance_abs <= 5:
        return ExceptionAgentResult(
            reference_id=txn.reference_id,
            proposed_explanation="Negligible variance — likely rounding difference in amount calculation.",
            confidence_score=85,
            recommendation=AgentRecommendation.AUTO_RESOLVE
        )

    if variance_abs <= 50:
        return ExceptionAgentResult(
            reference_id=txn.reference_id,
            proposed_explanation=(
                f"Small variance of ₹{variance_abs:,.2f} suggests a data entry error "
                f"or rounding adjustment in the ledger."
            ),
            confidence_score=75,
            recommendation=AgentRecommendation.AUTO_RESOLVE
        )

    if variance_abs <= 150:
        possible_causes = []
        if variance > 0:
            possible_causes.append("possible additional charge or adjustment recorded in ledger but not settled")
        else:
            possible_causes.append("possible discount or refund applied at settlement not reflected in ledger")
        possible_causes.append("TDS/tax deduction at source")
        return ExceptionAgentResult(
            reference_id=txn.reference_id,
            proposed_explanation=(
                f"Variance of ₹{variance:,.2f} — {'; '.join(possible_causes)}. "
                f"Requires verification against original order details."
            ),
            confidence_score=60,
            recommendation=AgentRecommendation.FLAG_FOR_HUMAN_REVIEW
        )

    if variance_abs <= 500:
        return ExceptionAgentResult(
            reference_id=txn.reference_id,
            proposed_explanation=(
                f"Significant variance of ₹{variance:,.2f}. Likely causes: "
                f"uncaptured promotional discount, manual ledger correction, "
                f"or partial refund not properly recorded across systems."
            ),
            confidence_score=45,
            recommendation=AgentRecommendation.FLAG_FOR_HUMAN_REVIEW
        )

    # Large variance
    return ExceptionAgentResult(
        reference_id=txn.reference_id,
        proposed_explanation=(
            f"Large unexplained variance of ₹{variance:,.2f} ({variance_abs/max(txn.settlement_gross or 1, 1)*100:.1f}% of gross). "
            f"This requires immediate manual investigation — possible chargeback, "
            f"incorrect amount entry, or cross-merchant reference collision."
        ),
        confidence_score=25,
        recommendation=AgentRecommendation.FLAG_FOR_HUMAN_REVIEW
    )


# ---------------------------------------------------------------------------
# LLM-based investigation
# ---------------------------------------------------------------------------
class ExceptionAgent:
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("NVIDIA_API_KEY")
        self._client = None
        self._use_llm = bool(self.api_key)

        if self._use_llm:
            try:
                from openai import OpenAI
                self._client = OpenAI(base_url=BASE_URL, api_key=self.api_key)
            except ImportError:
                print("      WARNING: openai package not installed. Using heuristic investigation.")
                self._use_llm = False

    def investigate(self, txn: MatchedTransaction) -> ExceptionAgentResult:
        if not self._use_llm:
            return _heuristic_investigate(txn)

        try:
            response = self._client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": build_user_prompt(txn)},
                ],
                temperature=0.2,
                max_tokens=512,
            )
            return parse_agent_response(response.choices[0].message.content, txn.reference_id)
        except Exception as e:
            print(f"      LLM investigation failed for {txn.reference_id}: {e}")
            print("      Falling back to heuristic investigation.")
            return _heuristic_investigate(txn)

    def investigate_batch(self, transactions: List[MatchedTransaction]) -> List[ExceptionAgentResult]:
        results = []
        for txn in transactions:
            result = self.investigate(txn)
            results.append(result)
            if self._use_llm:
                time.sleep(0.2)  # Rate limiting
        return results
