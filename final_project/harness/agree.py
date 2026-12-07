"""Do the AI and the red-flags-only rule decide the same cases the same way?

Run from your harness folder, on the decisions file report.py wrote:
    python agree.py results/gpt-6-luna_p4h2_test2_decisions.csv
    python agree.py results/qwen2.5-7b_p4h2_test2_decisions.csv
"""
import csv
import sys

rows = list(csv.DictReader(open(sys.argv[1])))


def right(dec, label):
    return dec == ("escalate" if label == "laundering" else "close")


def rates(decs):
    L = [d for d, r in zip(decs, rows) if r["label"] == "laundering"]
    N = [d for d, r in zip(decs, rows) if r["label"] != "laundering"]
    miss = sum(d != "escalate" for d in L) / len(L)
    fa = sum(d != "close" for d in N) / len(N)
    acc = sum(right(d, r["label"]) for d, r in zip(decs, rows)) / len(rows)
    return f"accuracy {acc:.0%}, misses {miss:.0%}, false alarms {fa:.0%}"


rule = [r["Rules only"] for r in rows]
print(f"{sys.argv[1]}: {len(rows)} cases")
print(f"  Red flags only: {rates(rule)}")
for v in ("V0", "V1"):
    ai = [r[v] for r in rows]
    same = sum(a == b for a, b in zip(ai, rule))
    both_ok = sum(right(a, r["label"]) and right(b, r["label"]) for a, b, r in zip(ai, rule, rows))
    both_bad = sum(not right(a, r["label"]) and not right(b, r["label"]) for a, b, r in zip(ai, rule, rows))
    only_ai = sum(right(a, r["label"]) and not right(b, r["label"]) for a, b, r in zip(ai, rule, rows))
    only_rule = sum(not right(a, r["label"]) and right(b, r["label"]) for a, b, r in zip(ai, rule, rows))
    print(f"\n  {v}: same decision as the rule on {same}/{len(rows)} cases")
    print(f"    both right {both_ok}, both wrong {both_bad}, only AI right {only_ai}, only rule right {only_rule}")
    print(f"    AI alone:                        {rates(ai)}")
    either = ["escalate" if "escalate" in (a, b) else "close" for a, b in zip(ai, rule)]
    both = ["escalate" if a == b == "escalate" else "close" for a, b in zip(ai, rule)]
    print(f"    escalate if EITHER says escalate: {rates(either)}")
    print(f"    escalate only if BOTH say so:     {rates(both)}")
