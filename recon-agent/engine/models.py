from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from enum import Enum
from datetime import date


class Classification(str, Enum):
    AUTO_MATCHED = "AUTO_MATCHED"
    AUTO_MATCHED_FEE_ADJUSTED = "AUTO_MATCHED_FEE_ADJUSTED"
    PENDING_SETTLEMENT = "PENDING_SETTLEMENT"
    DUPLICATE_FLAG = "DUPLICATE_FLAG"
    EXCEPTION_UNRESOLVED = "EXCEPTION_UNRESOLVED"
    INVESTIGATION_FAILED = "INVESTIGATION_FAILED"
    RESOLVED_BY_AGENT = "RESOLVED_BY_AGENT"
    FLAG_FOR_HUMAN_REVIEW = "FLAG_FOR_HUMAN_REVIEW"


class AgentRecommendation(str, Enum):
    AUTO_RESOLVE = "AUTO_RESOLVE"
    FLAG_FOR_HUMAN_REVIEW = "FLAG_FOR_HUMAN_REVIEW"


@dataclass
class BankTransaction:
    date: str
    amount: float
    reference_id: str


@dataclass
class SettlementTransaction:
    txn_id: str
    gross_amount: float
    fee: float
    net_settled: float
    reference_id: str
    settlement_date: str


@dataclass
class LedgerTransaction:
    order_id: str
    amount: float
    order_date: str
    linked_reference_id: str


@dataclass
class MatchedTransaction:
    reference_id: str
    classification: Classification
    bank_amount: Optional[float] = None
    settlement_gross: Optional[float] = None
    settlement_fee: Optional[float] = None
    settlement_net: Optional[float] = None
    ledger_amount: Optional[float] = None
    variance: Optional[float] = None
    settlement_date: Optional[str] = None
    bank_date: Optional[str] = None
    ledger_date: Optional[str] = None
    agent_explanation: Optional[str] = None
    agent_confidence: Optional[int] = None
    agent_recommendation: Optional[AgentRecommendation] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "reference_id": self.reference_id,
            "classification": self.classification.value,
            "bank_amount": self.bank_amount,
            "settlement_gross": self.settlement_gross,
            "settlement_fee": self.settlement_fee,
            "settlement_net": self.settlement_net,
            "ledger_amount": self.ledger_amount,
            "variance": self.variance,
            "settlement_date": self.settlement_date,
            "bank_date": self.bank_date,
            "ledger_date": self.ledger_date,
            "agent_explanation": self.agent_explanation,
            "agent_confidence": self.agent_confidence,
            "agent_recommendation": self.agent_recommendation.value if self.agent_recommendation else None
        }


@dataclass
class ReconciliationSummary:
    total_transactions: int = 0
    auto_matched: int = 0
    auto_matched_fee_adjusted: int = 0
    pending_settlement: int = 0
    duplicate_flags: int = 0
    resolved_by_agent: int = 0
    unresolved_needs_human: int = 0
    auto_reconciliation_rate_pct: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_transactions": self.total_transactions,
            "auto_matched": self.auto_matched,
            "auto_matched_fee_adjusted": self.auto_matched_fee_adjusted,
            "pending_settlement": self.pending_settlement,
            "duplicate_flags": self.duplicate_flags,
            "resolved_by_agent": self.resolved_by_agent,
            "unresolved_needs_human": self.unresolved_needs_human,
            "auto_reconciliation_rate_pct": round(self.auto_reconciliation_rate_pct, 2)
        }


@dataclass
class ReconciliationReport:
    summary: ReconciliationSummary
    transactions: List[MatchedTransaction]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "summary": self.summary.to_dict(),
            "transactions": [t.to_dict() for t in self.transactions]
        }


@dataclass
class ExceptionAgentResult:
    reference_id: str
    proposed_explanation: str
    confidence_score: int
    recommendation: AgentRecommendation