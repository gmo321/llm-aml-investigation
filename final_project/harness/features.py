"""What separates laundering from normal cases in the data itself?
For each case: simple features of its transactions; then the median per class,
and Luna's / Qwen's V0 run-1 decision for the hard cases (only RF2).
Usage: python features.py [--cases cases_test.json] [--hard]"""
import argparse
import json
import statistics as st
from collections import Counter
from datetime import datetime

ap = argparse.ArgumentParser()
ap.add_argument("--cases", default="cases_test.json")
ap.add_argument("--hard", action="store_true", help="only cases where RF2 is the only red flag")
a = ap.parse_args()


def features(c):
    acct = f"{c['subject']['bank_id']}:{c['subject']['account_id']}"
    tx = c["transactions"]
    t = [datetime.fromisoformat(x["timestamp"]) for x in tx]
    amts = [x["amount_usd"] for x in tx]
    cps, ins = [], 0
    for x in tx:
        src = f"{x['from_bank']}:{x['from_account']}"
        dst = f"{x['to_bank']}:{x['to_account']}"
        out = src == acct
        ins += not out
        cps.append(dst if out else src)
    per_cp = Counter(cps)
    days = Counter(d.date() for d in t)
    mean = st.mean(amts)
    return {
        "transactions": len(tx),
        "active days": len(days),
        "span (days)": (max(t) - min(t)).total_seconds() / 86400,
        "max tx in one day": max(days.values()),
        "share inflows": ins / len(tx),
        "counterparties": len(per_cp),
        "share cp seen once": sum(1 for v in per_cp.values() if v == 1) / len(per_cp),
        "tx per counterparty": len(tx) / len(per_cp),
        "median amount USD": st.median(amts),
        "amount CV": (st.pstdev(amts) / mean) if mean else 0,
        "share self/same cp both ways": 0,
        "payment formats": len({x["payment_format"] for x in tx}),
        "currencies": len({x["currency"] for x in tx}),
        "share ACH": sum(x["payment_format"] == "ACH" for x in tx) / len(tx),
        "share Cheque": sum(x["payment_format"] == "Cheque" for x in tx) / len(tx),
        "share Wire": sum(x["payment_format"] == "Wire" for x in tx) / len(tx),
        "share Credit Card": sum(x["payment_format"] == "Credit Card" for x in tx) / len(tx),
    }


cases = json.load(open(a.cases))
if a.hard:
    cases = [c for c in cases if not any(v["present"] for k, v in c["redflag_facts"].items() if k != "RF2")]
rows = {"laundering": [], "not_laundering": []}
for c in cases:
    rows[c["truth"]["label"]].append(features(c))
names = [k for k in rows["laundering"][0] if k != "share self/same cp both ways"]
print(f"{len(cases)} cases ({'hard: only RF2' if a.hard else 'all'}); "
      f"{len(rows['laundering'])} laundering, {len(rows['not_laundering'])} normal\n")
print(f"{'feature (median)':<28}{'laundering':>12}{'normal':>12}")
for n in names:
    l = st.median(r[n] for r in rows["laundering"])
    m = st.median(r[n] for r in rows["not_laundering"])
    print(f"{n:<28}{l:>12.2f}{m:>12.2f}")
