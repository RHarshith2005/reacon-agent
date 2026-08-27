from datetime import datetime, timedelta
from typing import List, Dict, Set, Optional
from collections import defaultdict

import pandas as pd

from .models import (
    BankTransaction, SettlementTransaction, LedgerTransaction,
    MatchedTransaction, Classification
)


TOLERANCE = 1.0
PENDING_WINDOW_DAYS = 3


def parse_date(date_str: str) -> datetime:
    return datetime.strptime(date_str, "%Y-%m-%d")


def is_recent_settlement(settlement_date: str, reference_dates: List[str], window: int = PENDING_WINDOW_DAYS) -> bool:
    try:
        sett_date = parse_date(settlement_date)
        if not reference_dates:
            return False
        latest_ref = max(parse_date(d) for d in reference_dates)
        delta = (latest_ref - sett_date).days
        return 0 <= delta <= window
    except Exception:
        return False


def load_bank_transactions(path: str) -> List[BankTransaction]:
    df = pd.read_csv(path)
    return [
        BankTransaction(
            date=str(row["date"]),
            amount=float(row["amount"]),
            reference_id=str(row["reference_id"])
        )
        for _, row in df.iterrows()
    ]


def load_settlement_transactions(path: str) -> List[SettlementTransaction]:
    df = pd.read_csv(path)
    return [
        SettlementTransaction(
            txn_id=str(row["txn_id"]),
            gross_amount=float(row["gross_amount"]),
            fee=float(row["fee"]),
            net_settled=float(row["net_settled"]),
            reference_id=str(row["reference_id"]),
            settlement_date=str(row["settlement_date"])
        )
        for _, row in df.iterrows()
    ]


def load_ledger_transactions(path: str) -> List[LedgerTransaction]:
    df = pd.read_csv(path)
    return [
        LedgerTransaction(
            order_id=str(row["order_id"]),
            amount=float(row["amount"]),
            order_date=str(row["order_date"]),
            linked_reference_id=str(row["linked_reference_id"])
        )
        for _, row in df.iterrows()
    ]


def find_duplicates(transactions: List, id_field: str) -> Set[str]:
    counts = defaultdict(int)
    for t in transactions:
        counts[getattr(t, id_field)] += 1
    return {k for k, v in counts.items() if v > 1}


def build_ref_index(transactions: List, id_field: str) -> Dict[str, List]:
    index = defaultdict(list)
    for t in transactions:
        index[getattr(t, id_field)].append(t)
    return index


def match_transactions(
    bank_path: str,
    settlement_path: str,
    ledger_path: str
) -> List[MatchedTransaction]:
    bank_txns = load_bank_transactions(bank_path)
    settlement_txns = load_settlement_transactions(settlement_path)
    ledger_txns = load_ledger_transactions(ledger_path)

    bank_dupes = find_duplicates(bank_txns, "reference_id")
    settlement_dupes = find_duplicates(settlement_txns, "reference_id")
    ledger_dupes = find_duplicates(ledger_txns, "linked_reference_id")

    all_dupe_refs = bank_dupes | settlement_dupes | ledger_dupes

    bank_index = build_ref_index(bank_txns, "reference_id")
    settlement_index = build_ref_index(settlement_txns, "reference_id")
    ledger_index = build_ref_index(ledger_txns, "linked_reference_id")

    all_refs = set(bank_index.keys()) | set(settlement_index.keys()) | set(ledger_index.keys())

    all_dates = [b.date for b in bank_txns] + [s.settlement_date for s in settlement_txns] + [l.order_date for l in ledger_txns]

    results = []
    processed_refs = set()

    for ref in sorted(all_refs):
        if ref in processed_refs:
            continue

        bank_list = bank_index.get(ref, [])
        settlement_list = settlement_index.get(ref, [])
        ledger_list = ledger_index.get(ref, [])

        is_duplicate = ref in all_dupe_refs

        if is_duplicate:
            bank_amt = bank_list[0].amount if bank_list else None
            bank_date = bank_list[0].date if bank_list else None
            settlement_gross = settlement_list[0].gross_amount if settlement_list else None
            settlement_fee = settlement_list[0].fee if settlement_list else None
            settlement_net = settlement_list[0].net_settled if settlement_list else None
            settlement_date = settlement_list[0].settlement_date if settlement_list else None
            ledger_amt = ledger_list[0].amount if ledger_list else None
            ledger_date = ledger_list[0].order_date if ledger_list else None

            results.append(MatchedTransaction(
                reference_id=ref,
                classification=Classification.DUPLICATE_FLAG,
                bank_amount=bank_amt,
                settlement_gross=settlement_gross,
                settlement_fee=settlement_fee,
                settlement_net=settlement_net,
                ledger_amount=ledger_amt,
                settlement_date=settlement_date,
                bank_date=bank_date,
                ledger_date=ledger_date
            ))
            processed_refs.add(ref)
            continue

        bank = bank_list[0] if bank_list else None
        settlement = settlement_list[0] if settlement_list else None
        ledger = ledger_list[0] if ledger_list else None

        if bank and settlement and ledger:
            gross = settlement.gross_amount
            fee = settlement.fee
            net = settlement.net_settled
            bank_amt = bank.amount
            ledger_amt = ledger.amount

            calc_net = round(gross - fee, 2)

            if abs(ledger_amt - gross) <= TOLERANCE and abs(bank_amt - net) <= TOLERANCE:
                results.append(MatchedTransaction(
                    reference_id=ref,
                    classification=Classification.AUTO_MATCHED,
                    bank_amount=bank_amt,
                    settlement_gross=gross,
                    settlement_fee=fee,
                    settlement_net=net,
                    ledger_amount=ledger_amt,
                    variance=0.0,
                    settlement_date=settlement.settlement_date,
                    bank_date=bank.date,
                    ledger_date=ledger.order_date
                ))
                processed_refs.add(ref)
                continue

            if abs(ledger_amt - gross) <= TOLERANCE and abs(bank_amt - calc_net) <= TOLERANCE:
                results.append(MatchedTransaction(
                    reference_id=ref,
                    classification=Classification.AUTO_MATCHED_FEE_ADJUSTED,
                    bank_amount=bank_amt,
                    settlement_gross=gross,
                    settlement_fee=fee,
                    settlement_net=net,
                    ledger_amount=ledger_amt,
                    variance=round(bank_amt - ledger_amt, 2),
                    settlement_date=settlement.settlement_date,
                    bank_date=bank.date,
                    ledger_date=ledger.order_date
                ))
                processed_refs.add(ref)
                continue

            variance = round(ledger_amt - gross, 2)
            results.append(MatchedTransaction(
                reference_id=ref,
                classification=Classification.EXCEPTION_UNRESOLVED,
                bank_amount=bank_amt,
                settlement_gross=gross,
                settlement_fee=fee,
                settlement_net=net,
                ledger_amount=ledger_amt,
                variance=variance,
                settlement_date=settlement.settlement_date,
                bank_date=bank.date,
                ledger_date=ledger.order_date
            ))
            processed_refs.add(ref)
            continue

        if settlement and ledger and not bank:
            if is_recent_settlement(settlement.settlement_date, all_dates):
                results.append(MatchedTransaction(
                    reference_id=ref,
                    classification=Classification.PENDING_SETTLEMENT,
                    settlement_gross=settlement.gross_amount,
                    settlement_fee=settlement.fee,
                    settlement_net=settlement.net_settled,
                    ledger_amount=ledger.amount,
                    variance=round(ledger.amount - settlement.gross_amount, 2),
                    settlement_date=settlement.settlement_date,
                    ledger_date=ledger.order_date
                ))
                processed_refs.add(ref)
                continue

            results.append(MatchedTransaction(
                reference_id=ref,
                classification=Classification.EXCEPTION_UNRESOLVED,
                settlement_gross=settlement.gross_amount,
                settlement_fee=settlement.fee,
                settlement_net=settlement.net_settled,
                ledger_amount=ledger.amount,
                variance=round(ledger.amount - settlement.gross_amount, 2),
                settlement_date=settlement.settlement_date,
                ledger_date=ledger.order_date
            ))
            processed_refs.add(ref)
            continue

        if bank and settlement and not ledger:
            results.append(MatchedTransaction(
                reference_id=ref,
                classification=Classification.EXCEPTION_UNRESOLVED,
                bank_amount=bank.amount,
                settlement_gross=settlement.gross_amount,
                settlement_fee=settlement.fee,
                settlement_net=settlement.net_settled,
                variance=round(bank.amount - settlement.net_settled, 2),
                settlement_date=settlement.settlement_date,
                bank_date=bank.date
            ))
            processed_refs.add(ref)
            continue

        if bank and ledger and not settlement:
            results.append(MatchedTransaction(
                reference_id=ref,
                classification=Classification.EXCEPTION_UNRESOLVED,
                bank_amount=bank.amount,
                ledger_amount=ledger.amount,
                variance=round(bank.amount - ledger.amount, 2),
                bank_date=bank.date,
                ledger_date=ledger.order_date
            ))
            processed_refs.add(ref)
            continue

        if bank:
            results.append(MatchedTransaction(
                reference_id=ref,
                classification=Classification.EXCEPTION_UNRESOLVED,
                bank_amount=bank.amount,
                bank_date=bank.date
            ))
        elif settlement:
            results.append(MatchedTransaction(
                reference_id=ref,
                classification=Classification.EXCEPTION_UNRESOLVED,
                settlement_gross=settlement.gross_amount,
                settlement_fee=settlement.fee,
                settlement_net=settlement.net_settled,
                settlement_date=settlement.settlement_date
            ))
        elif ledger:
            results.append(MatchedTransaction(
                reference_id=ref,
                classification=Classification.EXCEPTION_UNRESOLVED,
                ledger_amount=ledger.amount,
                ledger_date=ledger.order_date
            ))

        processed_refs.add(ref)

    return results