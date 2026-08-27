import random
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Any

random.seed(42)

NUM_TRANSACTIONS = 90
START_DATE = datetime(2026, 9, 1)
END_DATE = datetime(2026, 9, 14)

PERFECT_MATCH_PCT = 0.70
FEE_ACCOUNTED_PCT = 0.10
PENDING_SETTLEMENT_PCT = 0.08
GENUINE_MISMATCH_PCT = 0.07
DUPLICATE_PCT = 0.05

def generate_reference_id() -> str:
    return f"RZP{random.randint(1000000, 9999999)}"

def generate_amount() -> float:
    return round(random.uniform(500, 50000), 2)

def generate_date(start: datetime, end: datetime) -> str:
    delta = end - start
    random_days = random.randint(0, delta.days)
    return (start + timedelta(days=random_days)).strftime("%Y-%m-%d")

def generate_business_date(start: datetime, end: datetime) -> str:
    while True:
        d = generate_date(start, end)
        dt = datetime.strptime(d, "%Y-%m-%d")
        if dt.weekday() < 5:
            return d

def calculate_fee(gross: float) -> float:
    fee = round(gross * random.uniform(0.015, 0.025), 2)
    return max(fee, 2.0)

def generate_order_id() -> str:
    return f"ORD{random.randint(100000, 999999)}"

class TransactionBuilder:
    def __init__(self):
        self.ref_ids = set()
        self.order_ids = set()
        self.records = {
            "bank": [],
            "settlement": [],
            "ledger": []
        }
        self.stats = {
            "perfect_match": 0,
            "fee_accounted": 0,
            "pending_settlement": 0,
            "genuine_mismatch": 0,
            "duplicates": 0
        }

    def get_unique_ref(self) -> str:
        while True:
            ref = generate_reference_id()
            if ref not in self.ref_ids:
                self.ref_ids.add(ref)
                return ref

    def get_unique_order_id(self) -> str:
        while True:
            oid = generate_order_id()
            if oid not in self.order_ids:
                self.order_ids.add(oid)
                return oid

    def add_perfect_match(self, count: int):
        for _ in range(count):
            ref = self.get_unique_ref()
            gross = generate_amount()
            fee = calculate_fee(gross)
            net = round(gross - fee, 2)
            date = generate_business_date(START_DATE, END_DATE)
            settlement_date = generate_business_date(
                datetime.strptime(date, "%Y-%m-%d"),
                END_DATE
            )
            order_id = self.get_unique_order_id()

            self.records["bank"].append({
                "date": date,
                "amount": net,
                "reference_id": ref
            })
            self.records["settlement"].append({
                "txn_id": f"TXN{random.randint(100000, 999999)}",
                "gross_amount": gross,
                "fee": fee,
                "net_settled": net,
                "reference_id": ref,
                "settlement_date": settlement_date
            })
            self.records["ledger"].append({
                "order_id": order_id,
                "amount": gross,
                "order_date": date,
                "linked_reference_id": ref
            })
            self.stats["perfect_match"] += 1

    def add_fee_accounted(self, count: int):
        for _ in range(count):
            ref = self.get_unique_ref()
            gross = generate_amount()
            fee = calculate_fee(gross)
            net = round(gross - fee, 2)
            date = generate_business_date(START_DATE, END_DATE)
            settlement_date = generate_business_date(
                datetime.strptime(date, "%Y-%m-%d"),
                END_DATE
            )
            order_id = self.get_unique_order_id()

            self.records["bank"].append({
                "date": date,
                "amount": net,
                "reference_id": ref
            })
            self.records["settlement"].append({
                "txn_id": f"TXN{random.randint(100000, 999999)}",
                "gross_amount": gross,
                "fee": fee,
                "net_settled": net,
                "reference_id": ref,
                "settlement_date": settlement_date
            })
            self.records["ledger"].append({
                "order_id": order_id,
                "amount": gross,
                "order_date": date,
                "linked_reference_id": ref
            })
            self.stats["fee_accounted"] += 1

    def add_pending_settlement(self, count: int):
        for _ in range(count):
            ref = self.get_unique_ref()
            gross = generate_amount()
            fee = calculate_fee(gross)
            net = round(gross - fee, 2)
            date = generate_business_date(START_DATE, END_DATE - timedelta(days=3))
            settlement_date = generate_business_date(
                END_DATE - timedelta(days=2),
                END_DATE
            )
            order_id = self.get_unique_order_id()

            self.records["settlement"].append({
                "txn_id": f"TXN{random.randint(100000, 999999)}",
                "gross_amount": gross,
                "fee": fee,
                "net_settled": net,
                "reference_id": ref,
                "settlement_date": settlement_date
            })
            self.records["ledger"].append({
                "order_id": order_id,
                "amount": gross,
                "order_date": date,
                "linked_reference_id": ref
            })
            self.stats["pending_settlement"] += 1

    def add_genuine_mismatch(self, count: int):
        for _ in range(count):
            ref = self.get_unique_ref()
            gross = generate_amount()
            fee = calculate_fee(gross)
            net = round(gross - fee, 2)
            mismatch = round(random.uniform(50, 500), 2)
            ledger_amount = round(gross + random.choice([-mismatch, mismatch]), 2)
            date = generate_business_date(START_DATE, END_DATE)
            settlement_date = generate_business_date(
                datetime.strptime(date, "%Y-%m-%d"),
                END_DATE
            )
            order_id = self.get_unique_order_id()

            self.records["bank"].append({
                "date": date,
                "amount": net,
                "reference_id": ref
            })
            self.records["settlement"].append({
                "txn_id": f"TXN{random.randint(100000, 999999)}",
                "gross_amount": gross,
                "fee": fee,
                "net_settled": net,
                "reference_id": ref,
                "settlement_date": settlement_date
            })
            self.records["ledger"].append({
                "order_id": order_id,
                "amount": ledger_amount,
                "order_date": date,
                "linked_reference_id": ref
            })
            self.stats["genuine_mismatch"] += 1

    def add_duplicates(self, count: int):
        for _ in range(count):
            ref = self.get_unique_ref()
            gross = generate_amount()
            fee = calculate_fee(gross)
            net = round(gross - fee, 2)
            date = generate_business_date(START_DATE, END_DATE)
            settlement_date = generate_business_date(
                datetime.strptime(date, "%Y-%m-%d"),
                END_DATE
            )
            order_id = self.get_unique_order_id()

            self.records["bank"].append({
                "date": date,
                "amount": net,
                "reference_id": ref
            })
            self.records["bank"].append({
                "date": date,
                "amount": net,
                "reference_id": ref
            })
            self.records["settlement"].append({
                "txn_id": f"TXN{random.randint(100000, 999999)}",
                "gross_amount": gross,
                "fee": fee,
                "net_settled": net,
                "reference_id": ref,
                "settlement_date": settlement_date
            })
            self.records["ledger"].append({
                "order_id": order_id,
                "amount": gross,
                "order_date": date,
                "linked_reference_id": ref
            })
            self.stats["duplicates"] += 1

    def build(self):
        total = sum(self.stats.values())
        remaining = NUM_TRANSACTIONS - total
        if remaining > 0:
            self.add_perfect_match(remaining)

        random.shuffle(self.records["bank"])
        random.shuffle(self.records["settlement"])
        random.shuffle(self.records["ledger"])

        return self.records, self.stats

def main():
    builder = TransactionBuilder()

    perfect_count = int(NUM_TRANSACTIONS * PERFECT_MATCH_PCT)
    fee_count = int(NUM_TRANSACTIONS * FEE_ACCOUNTED_PCT)
    pending_count = int(NUM_TRANSACTIONS * PENDING_SETTLEMENT_PCT)
    mismatch_count = int(NUM_TRANSACTIONS * GENUINE_MISMATCH_PCT)
    duplicate_count = int(NUM_TRANSACTIONS * DUPLICATE_PCT)

    builder.add_perfect_match(perfect_count)
    builder.add_fee_accounted(fee_count)
    builder.add_pending_settlement(pending_count)
    builder.add_genuine_mismatch(mismatch_count)
    builder.add_duplicates(duplicate_count)

    records, stats = builder.build()

    pd.DataFrame(records["bank"]).to_csv("D:\\razorpay\\recon-agent\\data\\bank_statement.csv", index=False)
    pd.DataFrame(records["settlement"]).to_csv("D:\\razorpay\\recon-agent\\data\\settlement_report.csv", index=False)
    pd.DataFrame(records["ledger"]).to_csv("D:\\razorpay\\recon-agent\\data\\merchant_ledger.csv", index=False)

    print("=" * 60)
    print("SYNTHETIC DATA GENERATION SUMMARY")
    print("=" * 60)
    print(f"Total transactions targeted: {NUM_TRANSACTIONS}")
    print(f"Bank statement rows: {len(records['bank'])}")
    print(f"Settlement report rows: {len(records['settlement'])}")
    print(f"Merchant ledger rows: {len(records['ledger'])}")
    print("-" * 60)
    print("Injected mismatch types (ground truth):")
    print(f"  Perfect matches (Tier 1):           {stats['perfect_match']}")
    print(f"  Fee-accounted matches (Tier 2):     {stats['fee_accounted']}")
    print(f"  Pending settlement (Tier 3):        {stats['pending_settlement']}")
    print(f"  Genuine mismatches (Tier 5):        {stats['genuine_mismatch']}")
    print(f"  Duplicates (Tier 4):                {stats['duplicates']}")
    print("=" * 60)

if __name__ == "__main__":
    main()