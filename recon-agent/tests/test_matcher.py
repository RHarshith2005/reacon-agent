"""
Tests for the reconciliation engine matcher module.
"""

import os
import tempfile
import pytest
import pandas as pd
from pathlib import Path

# Add project root to path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from engine.matcher import match_transactions, parse_date, is_recent_settlement, TOLERANCE
from engine.models import Classification


@pytest.fixture
def temp_data_dir():
    """Create a temporary directory with test CSV files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


def _write_csv(path: Path, data: list[dict], columns: list[str] | None = None):
    if not data:
        # Write an empty CSV with headers so pandas doesn't choke
        if columns:
            pd.DataFrame(columns=columns).to_csv(path, index=False)
        else:
            path.write_text("")
    else:
        pd.DataFrame(data).to_csv(path, index=False)


class TestParseDate:
    def test_valid_date(self):
        result = parse_date("2026-09-14")
        assert result.year == 2026
        assert result.month == 9
        assert result.day == 14

    def test_invalid_date(self):
        with pytest.raises(ValueError):
            parse_date("not-a-date")


class TestIsRecentSettlement:
    def test_within_window(self):
        # settlement_date BEFORE latest ref by 2 days → delta=2, within window=3
        assert is_recent_settlement("2026-09-12", ["2026-09-14"], window=3) is True

    def test_outside_window(self):
        assert is_recent_settlement("2026-09-01", ["2026-09-14"], window=3) is False

    def test_same_day(self):
        assert is_recent_settlement("2026-09-14", ["2026-09-14"], window=3) is True

    def test_empty_dates(self):
        assert is_recent_settlement("2026-09-14", []) is False

    def test_invalid_date(self):
        assert is_recent_settlement("invalid", ["2026-09-14"]) is False


class TestMatchTransactions:
    """Test the full matching pipeline with synthetic data."""

    def test_perfect_match(self, temp_data_dir):
        """Tier 1: Bank amount = net settled, Ledger = gross amount."""
        _write_csv(temp_data_dir / "bank_statement.csv", [
            {"date": "2026-09-01", "amount": 4900.0, "reference_id": "RZP001"}
        ])
        _write_csv(temp_data_dir / "settlement_report.csv", [
            {"txn_id": "TXN001", "gross_amount": 5000.0, "fee": 100.0, "net_settled": 4900.0, "reference_id": "RZP001", "settlement_date": "2026-09-03"}
        ])
        _write_csv(temp_data_dir / "merchant_ledger.csv", [
            {"order_id": "ORD001", "amount": 5000.0, "order_date": "2026-09-01", "linked_reference_id": "RZP001"}
        ])

        results = match_transactions(
            str(temp_data_dir / "bank_statement.csv"),
            str(temp_data_dir / "settlement_report.csv"),
            str(temp_data_dir / "merchant_ledger.csv"),
        )

        assert len(results) == 1
        assert results[0].classification == Classification.AUTO_MATCHED
        assert results[0].bank_amount == 4900.0
        assert results[0].variance == 0.0

    def test_fee_adjusted_match(self, temp_data_dir):
        """Tier 2: Bank != net_settled but bank == gross - fee (fee explains gap)."""
        _write_csv(temp_data_dir / "bank_statement.csv", [
            {"date": "2026-09-01", "amount": 4850.0, "reference_id": "RZP002"}
        ])
        _write_csv(temp_data_dir / "settlement_report.csv", [
            # net_settled=4900 but bank=4850 → bank != net
            # calc_net = 5000-150 = 4850 → bank == calc_net → FEE_ADJUSTED
            {"txn_id": "TXN002", "gross_amount": 5000.0, "fee": 150.0, "net_settled": 4900.0, "reference_id": "RZP002", "settlement_date": "2026-09-03"}
        ])
        _write_csv(temp_data_dir / "merchant_ledger.csv", [
            {"order_id": "ORD002", "amount": 5000.0, "order_date": "2026-09-01", "linked_reference_id": "RZP002"}
        ])

        results = match_transactions(
            str(temp_data_dir / "bank_statement.csv"),
            str(temp_data_dir / "settlement_report.csv"),
            str(temp_data_dir / "merchant_ledger.csv"),
        )

        assert len(results) == 1
        assert results[0].classification == Classification.AUTO_MATCHED_FEE_ADJUSTED

    def test_pending_settlement(self, temp_data_dir):
        """Tier 3: Settlement + Ledger present, Bank missing, settlement is recent."""
        _write_csv(temp_data_dir / "bank_statement.csv", [], columns=["date", "amount", "reference_id"])
        _write_csv(temp_data_dir / "settlement_report.csv", [
            {"txn_id": "TXN003", "gross_amount": 3000.0, "fee": 60.0, "net_settled": 2940.0, "reference_id": "RZP003", "settlement_date": "2026-09-14"}
        ])
        _write_csv(temp_data_dir / "merchant_ledger.csv", [
            {"order_id": "ORD003", "amount": 3000.0, "order_date": "2026-09-12", "linked_reference_id": "RZP003"}
        ])

        results = match_transactions(
            str(temp_data_dir / "bank_statement.csv"),
            str(temp_data_dir / "settlement_report.csv"),
            str(temp_data_dir / "merchant_ledger.csv"),
        )

        assert len(results) == 1
        assert results[0].classification == Classification.PENDING_SETTLEMENT

    def test_duplicate_flag(self, temp_data_dir):
        """Tier 4: Same reference_id appears twice in bank."""
        _write_csv(temp_data_dir / "bank_statement.csv", [
            {"date": "2026-09-01", "amount": 4900.0, "reference_id": "RZP004"},
            {"date": "2026-09-01", "amount": 4900.0, "reference_id": "RZP004"},
        ])
        _write_csv(temp_data_dir / "settlement_report.csv", [
            {"txn_id": "TXN004", "gross_amount": 5000.0, "fee": 100.0, "net_settled": 4900.0, "reference_id": "RZP004", "settlement_date": "2026-09-03"}
        ])
        _write_csv(temp_data_dir / "merchant_ledger.csv", [
            {"order_id": "ORD004", "amount": 5000.0, "order_date": "2026-09-01", "linked_reference_id": "RZP004"}
        ])

        results = match_transactions(
            str(temp_data_dir / "bank_statement.csv"),
            str(temp_data_dir / "settlement_report.csv"),
            str(temp_data_dir / "merchant_ledger.csv"),
        )

        assert len(results) == 1
        assert results[0].classification == Classification.DUPLICATE_FLAG

    def test_exception_unresolved(self, temp_data_dir):
        """Tier 5: Genuine mismatch — ledger != gross."""
        _write_csv(temp_data_dir / "bank_statement.csv", [
            {"date": "2026-09-01", "amount": 4900.0, "reference_id": "RZP005"}
        ])
        _write_csv(temp_data_dir / "settlement_report.csv", [
            {"txn_id": "TXN005", "gross_amount": 5000.0, "fee": 100.0, "net_settled": 4900.0, "reference_id": "RZP005", "settlement_date": "2026-09-03"}
        ])
        _write_csv(temp_data_dir / "merchant_ledger.csv", [
            {"order_id": "ORD005", "amount": 5300.0, "order_date": "2026-09-01", "linked_reference_id": "RZP005"}
        ])

        results = match_transactions(
            str(temp_data_dir / "bank_statement.csv"),
            str(temp_data_dir / "settlement_report.csv"),
            str(temp_data_dir / "merchant_ledger.csv"),
        )

        assert len(results) == 1
        assert results[0].classification == Classification.EXCEPTION_UNRESOLVED
        assert results[0].variance == 300.0

    def test_mixed_transactions(self, temp_data_dir):
        """Multiple transactions with different classification outcomes."""
        _write_csv(temp_data_dir / "bank_statement.csv", [
            # RZP101: perfect match (bank=4900, net=4900, ledger=gross=5000)
            {"date": "2026-09-01", "amount": 4900.0, "reference_id": "RZP101"},
            # RZP102: fee-adjusted (bank=4850 != net=4900, but bank == gross-fee=5000-150=4850)
            {"date": "2026-09-02", "amount": 4850.0, "reference_id": "RZP102"},
            # RZP103: genuine mismatch (ledger=5500 != gross=4000)
            {"date": "2026-09-03", "amount": 3800.0, "reference_id": "RZP103"},
        ])
        _write_csv(temp_data_dir / "settlement_report.csv", [
            {"txn_id": "TXN101", "gross_amount": 5000.0, "fee": 100.0, "net_settled": 4900.0, "reference_id": "RZP101", "settlement_date": "2026-09-03"},
            {"txn_id": "TXN102", "gross_amount": 5000.0, "fee": 150.0, "net_settled": 4900.0, "reference_id": "RZP102", "settlement_date": "2026-09-04"},
            {"txn_id": "TXN103", "gross_amount": 4000.0, "fee": 100.0, "net_settled": 3900.0, "reference_id": "RZP103", "settlement_date": "2026-09-05"},
        ])
        _write_csv(temp_data_dir / "merchant_ledger.csv", [
            {"order_id": "ORD101", "amount": 5000.0, "order_date": "2026-09-01", "linked_reference_id": "RZP101"},
            {"order_id": "ORD102", "amount": 5000.0, "order_date": "2026-09-02", "linked_reference_id": "RZP102"},
            {"order_id": "ORD103", "amount": 5500.0, "order_date": "2026-09-03", "linked_reference_id": "RZP103"},
        ])

        results = match_transactions(
            str(temp_data_dir / "bank_statement.csv"),
            str(temp_data_dir / "settlement_report.csv"),
            str(temp_data_dir / "merchant_ledger.csv"),
        )

        classifications = {r.classification: r.reference_id for r in results}
        assert Classification.AUTO_MATCHED in classifications          # RZP101
        assert Classification.AUTO_MATCHED_FEE_ADJUSTED in classifications  # RZP102
        assert Classification.EXCEPTION_UNRESOLVED in classifications  # RZP103

    def test_empty_files(self, temp_data_dir):
        """All empty files should produce no results."""
        _write_csv(temp_data_dir / "bank_statement.csv", [], columns=["date", "amount", "reference_id"])
        _write_csv(temp_data_dir / "settlement_report.csv", [], columns=["txn_id", "gross_amount", "fee", "net_settled", "reference_id", "settlement_date"])
        _write_csv(temp_data_dir / "merchant_ledger.csv", [], columns=["order_id", "amount", "order_date", "linked_reference_id"])

        results = match_transactions(
            str(temp_data_dir / "bank_statement.csv"),
            str(temp_data_dir / "settlement_report.csv"),
            str(temp_data_dir / "merchant_ledger.csv"),
        )

        assert len(results) == 0


class TestExceptionAgent:
    """Test the exception investigation agent (heuristic mode)."""

    def test_heuristic_small_variance(self):
        from engine.exception_agent import _heuristic_investigate
        from engine.models import MatchedTransaction

        txn = MatchedTransaction(
            reference_id="RZP_TEST",
            classification=Classification.EXCEPTION_UNRESOLVED,
            bank_amount=4900.0,
            settlement_gross=5000.0,
            settlement_fee=100.0,
            settlement_net=4900.0,
            ledger_amount=4930.0,
            variance=30.0,
        )

        result = _heuristic_investigate(txn)
        assert result.confidence_score >= 70
        assert result.recommendation.value == "AUTO_RESOLVE"

    def test_heuristic_large_variance(self):
        from engine.exception_agent import _heuristic_investigate
        from engine.models import MatchedTransaction

        txn = MatchedTransaction(
            reference_id="RZP_TEST2",
            classification=Classification.EXCEPTION_UNRESOLVED,
            bank_amount=4900.0,
            settlement_gross=5000.0,
            settlement_fee=100.0,
            settlement_net=4900.0,
            ledger_amount=5800.0,
            variance=800.0,
        )

        result = _heuristic_investigate(txn)
        assert result.confidence_score <= 50
        assert result.recommendation.value == "FLAG_FOR_HUMAN_REVIEW"

    def test_heuristic_missing_bank(self):
        from engine.exception_agent import _heuristic_investigate
        from engine.models import MatchedTransaction

        txn = MatchedTransaction(
            reference_id="RZP_TEST3",
            classification=Classification.EXCEPTION_UNRESOLVED,
            bank_amount=None,
            settlement_gross=5000.0,
            settlement_fee=100.0,
            settlement_net=4900.0,
            ledger_amount=5000.0,
            variance=0.0,
        )

        result = _heuristic_investigate(txn)
        assert result.confidence_score >= 70
        assert result.recommendation.value == "AUTO_RESOLVE"

    def test_heuristic_missing_settlement(self):
        from engine.exception_agent import _heuristic_investigate
        from engine.models import MatchedTransaction

        txn = MatchedTransaction(
            reference_id="RZP_TEST4",
            classification=Classification.EXCEPTION_UNRESOLVED,
            bank_amount=5000.0,
            settlement_gross=None,
            settlement_fee=None,
            settlement_net=None,
            ledger_amount=5000.0,
            variance=0.0,
        )

        result = _heuristic_investigate(txn)
        assert result.confidence_score == 60
        assert result.recommendation.value == "FLAG_FOR_HUMAN_REVIEW"


class TestModels:
    """Test data model serialization."""

    def test_matched_transaction_to_dict(self):
        from engine.models import MatchedTransaction, Classification

        txn = MatchedTransaction(
            reference_id="RZP_DICT",
            classification=Classification.AUTO_MATCHED,
            bank_amount=5000.0,
            variance=0.0,
        )
        d = txn.to_dict()
        assert d["reference_id"] == "RZP_DICT"
        assert d["classification"] == "AUTO_MATCHED"
        assert d["bank_amount"] == 5000.0

    def test_reconciliation_summary_to_dict(self):
        from engine.models import ReconciliationSummary

        s = ReconciliationSummary(total_transactions=100, auto_matched=80, auto_reconciliation_rate_pct=85.5)
        d = s.to_dict()
        assert d["total_transactions"] == 100
        assert d["auto_reconciliation_rate_pct"] == 85.5

    def test_classification_enum_values(self):
        from engine.models import Classification
        assert Classification.AUTO_MATCHED.value == "AUTO_MATCHED"
        assert Classification.EXCEPTION_UNRESOLVED.value == "EXCEPTION_UNRESOLVED"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
