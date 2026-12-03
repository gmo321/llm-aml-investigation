"""A one-feature rule as a reference point for the LLMs.
The threshold is chosen on the development cases only, then applied once to the test cases.
Usage: python simple_rule.py [--dev cases_dev.json] [--test cases_test.json]"""
import argparse
import json
import statistics as st
from collections import Counter

ap = argparse.ArgumentParser()
ap.add_argument("--dev", default="cases_dev.json")
ap.add_argument("--test", default="cases_test.json")
a = ap.parse_args()

# feature: (name, function, direction); "high" = escalate when the value is above the threshold
def cp_stats(c):
    acct = f"{c['subject']['bank_id']}:{c['subject']['account_id']}"
    cps = []
    for x in c["transactions"]:
        src = f"{x['from_bank']}:{x['from_account']}"
        dst = f"{x['to_bank']}:{x['to_account']}"
        cps.append(dst if src == acct else src)
    return Counter(cps), len(cps)

FEATURES = [
    ("share of counterparties seen once", lambda c: (lambda p, n: sum(v == 1 for v in p.values()) / len(p))(*cp_stats(c)), "high"),
    ("transactions per counterparty", lambda c: (lambda p, n: n / len(p))(*cp_stats(c)), "low"),
    ("median amount USD", lambda c: st.median(x["amount_usd"] for x in c["transactions"]), "high"),
]


def laund(c):
    return c["truth"]["label"] == "laundering"


def hard(c):
    return not any(v["present"] for k, v in c["redflag_facts"].items() if k != "RF2")


def decide(v, t, direction):
    return (v > t) if direction == "high" else (v < t)


def metrics(cases, f, t, direction):
    L = [c for c in cases if laund(c)]
    N = [c for c in cases if not laund(c)]
    fn = sum(not decide(f(c), t, direction) for c in L)
    fp = sum(decide(f(c), t, direction) for c in N)
    tp = len(L) - fn
    acc = (len(L) - fn + len(N) - fp) / len(cases)
    f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0
    return f"FNR {fn}/{len(L)} = {fn/len(L):.0%}, FPR {fp}/{len(N)} = {fp/len(N):.0%}, F1 {f1:.2f}, accuracy {acc:.0%}"


dev = json.load(open(a.dev))
test = json.load(open(a.test))
print(f"Thresholds chosen on {len(dev)} development cases; applied once to {len(test)} test cases.\n")
for name, f, direction in FEATURES:
    vals = sorted({f(c) for c in dev})
    cands = [(x + y) / 2 for x, y in zip(vals, vals[1:])] or vals
    def dev_acc(t):
        return sum(decide(f(c), t, direction) == laund(c) for c in dev)
    t = max(cands, key=lambda t: (dev_acc(t), -abs(t - st.median(vals))))
    sign = ">" if direction == "high" else "<"
    print(f"Rule: escalate if {name} {sign} {t:.2f}   (development accuracy {dev_acc(t)}/{len(dev)})")
    print(f"   test, all {len(test)} cases:   {metrics(test, f, t, direction)}")
    h = [c for c in test if hard(c)]
    print(f"   test, hard ({len(h)}, only RF2): {metrics(h, f, t, direction)}\n")
