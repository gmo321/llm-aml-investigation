"""Compare V2, V3 and pass^k when only the first 3 runs are used instead of all 5.
Reads stored results only; calls no model.
Usage: python compare_k.py --model qwen2.5-7b --ids D003,D005,D007,D012,D013,D018"""
import argparse
import json

import report
import store
import verify

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="qwen2.5-7b")
ap.add_argument("--cases", default="cases_dev.json")
ap.add_argument("--ids", default="D003,D005,D007,D012,D013,D018")
a = ap.parse_args()

cases = {c["case_id"]: c for c in json.load(open(a.cases))}
ids = a.ids.split(",")
conn = store.connect(a.model)
runs = {"V0": store.final_runs(conn, "V0"), "V1": store.final_runs(conn, "V1")}

for k in (3, 5):
    print(f"\n===== first {k} runs =====")
    print(f"{'case':<6}{'label':<15}{'V2':<10}{'V3':<10}{'V0 all right':<14}V1 all right")
    tot = {"V2": 0, "V3": 0, "p0": 0, "p1": 0}
    for cid in ids:
        c = cases[cid]
        d1 = [report.run_decision(runs["V1"][cid].get(i), "V1") for i in range(1, k + 1)]
        d0 = [report.run_decision(runs["V0"][cid].get(i), "V0") for i in range(1, k + 1)]
        v2 = "close" if all(x == "close" for x in d1) else "escalate"
        v3 = v2
        if v2 == "close" and any({"P1", "P2", "P4"} & set(verify.rule_breaks(runs["V1"][cid][i]["parsed"], c))
                                 for i in range(1, k + 1)):
            v3 = "escalate"
        p0 = all(report.correct(x, c) for x in d0)
        p1 = all(report.correct(x, c) for x in d1)
        tot["V2"] += report.correct(v2, c)
        tot["V3"] += report.correct(v3, c)
        tot["p0"] += p0
        tot["p1"] += p1
        print(f"{cid:<6}{c['truth']['label']:<15}{v2:<10}{v3:<10}{str(p0):<14}{p1}")
    n = len(ids)
    print(f"correct: V2 {tot['V2']}/{n}, V3 {tot['V3']}/{n};  pass^{k}: V0 {tot['p0']}/{n}, V1 {tot['p1']}/{n}")
