"""What if the vote needs only 4 of 5 (or 3 of 5) runs to say close?

Run from your harness folder (it uses report.py, store.py and config.py there):
    python vote_threshold.py --model qwen2.5-7b --cases cases_test2.json

Uses V1's 5 stored runs, so no model calls. A run that still failed the checks counts as escalate,
exactly as in report.py. "k of 5" means: close only if at least k runs say close, otherwise escalate.
k = 5 is our V2 (unanimous). k = 1 means close if any run says close.
"""
import argparse
import json

import config
import report
import store

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True)
ap.add_argument("--cases", required=True)
a = ap.parse_args()

cases = json.load(open(a.cases))
conn = store.connect(a.model)
v1 = store.final_runs(conn, "V1")
n = config.N_RUNS

rows, first = [], {}
for c in cases:
    r = v1.get(c["case_id"], {})
    runs = [report.run_decision(r.get(i), "V1") for i in range(1, n + 1)]
    if None in runs:
        continue
    rows.append((c, runs.count("close")))
    first[c["case_id"]] = report.correct(runs[0], c)

laund = [x for x in rows if x[0]["truth"]["label"] == "laundering"]
normal = [x for x in rows if x[0]["truth"]["label"] != "laundering"]
print(f"# {a.model}: {len(rows)} cases with all {n} V1 runs ({len(laund)} laundering, {len(normal)} normal)\n")
print("| Rule | Misses | False alarms | Accuracy | vs V1 (one run): only V1 right / only vote right, p |")
print("|---|---|---|---|---|")
for k in range(n, 0, -1):
    dec = {c["case_id"]: ("close" if closes >= k else "escalate") for c, closes in rows}
    fn = sum(1 for c, _ in laund if dec[c["case_id"]] == "close")
    fp = sum(1 for c, _ in normal if dec[c["case_id"]] == "escalate")
    ok = [report.correct(dec[c["case_id"]], c) for c, _ in rows]
    base = [first[c["case_id"]] for c, _ in rows]
    b, cc, p = report.mcnemar(base, ok)
    name = f"close if ≥{k} of {n} say close" + (" (V2)" if k == n else "")
    print(f"| {name} | {report.rate(fn, len(laund))} | {report.rate(fp, len(normal))} | "
          f"{report.rate(sum(ok), len(ok))} | {b} / {cc}, p = {p:.3f} |")

print("\nHow many of the 5 runs said close, by true label:")
for label, group in (("laundering", laund), ("normal", normal)):
    counts = [sum(1 for _, x in group if x == j) for j in range(n + 1)]
    print(f"  {label:10s} " + "  ".join(f"{j} close: {counts[j]}" for j in range(n + 1)))
