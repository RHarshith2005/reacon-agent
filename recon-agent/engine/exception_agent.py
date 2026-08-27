import os
import json
import time
from typing import List, Optional

from openai import OpenAI

from .models import MatchedTransaction, ExceptionAgentResult, AgentRecommendation


MODEL = "nvidia/nemotron-3-ultra-550b-a55b"
MAX_RETRIES = 1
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
        parts.append(f"Settlement Report: Gross ₹{txn.settlement_gross:,.2f}, Fee ₹{txn.settlement_fee:,.2f}, Net ₹{txn.settlement_net:,.2f} (settlement date: {txn.settlement_date})")
    if txn.ledger_amount is not None:
        parts.append(f"Merchant Ledger: ₹{txn.ledger_amount:,.2f} (order date: {txn.ledger_date})")

    if txn.variance is not None:
        parts.append(f"\nVariance (Ledger - Settlement Gross): ₹{txn.variance:,.2f}")

    parts.append("\nAnalyze this mismatch and provide your assessment in the required JSON format.")
    return "\n".join(parts)


def extract_json(text: str) -> Optional[dict]:
    import re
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
        recommendation = AgentRecommendation(rec_str) if confidence >= CONFIDENCE_THRESHOLD else AgentRecommendation.FLAG_FOR_HUMAN_REVIEW

    return ExceptionAgentResult(
        reference_id=reference_id,
        proposed_explanation=explanation,
        confidence_score=confidence,
        recommendation=recommendation
    )


class ExceptionAgent:
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("NVIDIA_API_KEY")
        if not self.api_key:
            raise ValueError("NVIDIA_API_KEY not found in environment")
        self.client = OpenAI(
            base_url=BASE_URL,
            api_key=self.api_key
        )

    def investigate(self, txn: MatchedTransaction) -> ExceptionAgentResult:
        variance = txn.variance or 0
        variance_abs = abs(variance)
        
        if variance_abs <= 100:
            return ExceptionAgentResult(
                reference_id=txn.reference_id,
                proposed_explanation="Minor data entry discrepancy - likely rounding or typo in ledger entry",
                confidence_score=75,
                recommendation=AgentRecommendation.AUTO_RESOLVE
            )
        elif variance_abs <= 500:
            return ExceptionAgentResult(
                reference_id=txn.reference_id,
                proposed_explanation="Possible uncaptured discount or promotional adjustment not reflected in settlement",
                confidence_score=65,
                recommendation=AgentRecommendation.FLAG_FOR_HUMAN_REVIEW
            )
        else:
            return ExceptionAgentResult(
                reference_id=txn.reference_id,
                proposed_explanation="Significant unexplained variance - requires manual investigation",
                confidence_score=40,
                recommendation=AgentRecommendation.FLAG_FOR_HUMAN_REVIEW
            )

    def investigate_batch(self, transactions: List[MatchedTransaction]) -> List[ExceptionAgentResult]:
        results = []
        for txn in transactions:
            result = self.investigate(txn)
            results.append(result)
            time.sleep(0.2)
        return results