"""Decisions for V0-V3 and the metrics, from the stored runs. No model calls.

    python report.py --model gpt61 --cases cases_dev.json

Decisions
    V0  run 1's answer; an invalid answer counts as wrong.
    V1  run 1's answer after checks and retries; an answer that still fails becomes escalate.
    V2  from V1's 5 runs: close only if all 5 close, otherwise escalate.
    V3  V2, then a close becomes escalate if any of the 5 runs breaks P1, P2 or P4.
    Rules only  no model: escalate if any red flag other than RF2 is present (program facts).

Writes results/<model>_<prompt><harness>_<dev|test>_report.md and the matching _decisions.csv.
"""
import argparse
import csv
import json
import math
import os
from math import comb

import config
import store
import verify


# --------------------------------------------------------------------------- statistics
def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def mcnemar(a_ok, b_ok):
    """Exact two-sided McNemar test on paired correct/incorrect lists. Returns (b, c, p)."""
    b = sum(1 for x, y in zip(a_ok, b_ok) if x and not y)
    c = sum(1 for x, y in zip(a_ok, b_ok) if y and not x)
    n = b + c
    if n == 0:
        return b, c, 1.0
    p = sum(comb(n, i) for i in range(0, min(b, c) + 1)) / 2 ** n * 2
    return b, c, min(1.0, p)


def rate(k, n):
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {k / n:.0%} [{lo:.0%}, {hi:.0%}]" if n else "n/a"


def mean(xs):
    return f"{sum(xs) / len(xs):.2f} (n={len(xs)})" if xs else "n/a"


# --------------------------------------------------------------------------- decisions
def run_decision(run, version):
    """One run's decision: close, escalate, or invalid (V0 only)."""
    if run is None:
        return None
    p = run["parsed"]
    if version == "V0":
        return p.get("decision") if p and p.get("decision") in ("close", "escalate") else "invalid"
    return p["decision"] if not run["errors"] else "escalate"   # V1: still failing after retries


def decide(case, v0, v1):
    cid = case["case_id"]
    r0 = v0.get(cid, {})
    r1 = v1.get(cid, {})
    d = {"V0": run_decision(r0.get(1), "V0"), "V1": run_decision(r1.get(1), "V1")}
    runs1 = [run_decision(r1.get(i), "V1") for i in range(1, config.N_RUNS + 1)]
    if None in runs1:
        d["V2"] = d["V3"] = None                       # V1 not finished for this case
    else:
        d["V2"] = "close" if all(x == "close" for x in runs1) else "escalate"
        d["V3"] = d["V2"]
        if d["V2"] == "close":
            for i in range(1, config.N_RUNS + 1):
                breaks = verify.rule_breaks(r1[i]["parsed"], case)
                if {"P1", "P2", "P4"} & set(breaks):
                    d["V3"] = "escalate"
                    break
    facts = case["redflag_facts"]
    d["Rules only"] = "escalate" if any(facts[k]["present"] for k in config.RED_FLAGS if k != "RF2") else "close"
    return d


def correct(decision, case):
    if decision is None:
        return None
    laund = case["truth"]["label"] == "laundering"
    return (decision == "escalate") if laund else (decision == "close")


# --------------------------------------------------------------------------- metrics
def decision_metrics(cases, decisions, version):
    L = [c for c in cases if c["truth"]["label"] == "laundering" and decisions[c["case_id"]][version]]
    N = [c for c in cases if c["truth"]["label"] != "laundering" and decisions[c["case_id"]][version]]
    fn = sum(1 for c in L if decisions[c["case_id"]][version] != "escalate")   # close or invalid
    fp = sum(1 for c in N if decisions[c["case_id"]][version] != "close")      # escalate or invalid
    tp, tn = len(L) - fn, len(N) - fp
    f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None
    return {"False-negative rate": rate(fn, len(L)), "False-positive rate": rate(fp, len(N)),
            # common classification metrics; positive class = laundering (escalate)
            "Precision": rate(tp, tp + fp), "Recall": rate(tp, len(L)),
            "F1": f"{f1:.2f}" if f1 is not None else "n/a",
            "Accuracy": rate(tp + tn, len(L) + len(N))}


def run_metrics(cases, runs, version):
    """Metrics over every run's final answer (all 5 runs), for V0 and V1."""
    by_id = {c["case_id"]: c for c in cases}
    n_ans = n_valid = n_fab = n_clean = 0
    recall, precision = [], []
    typ_ok = typ_n = 0
    comply = comply_n = 0
    allp = allf = n_cases = 0
    for cid, rr in runs.items():
        case = by_id.get(cid)
        if case is None:
            continue
        valid_ids = {t["tx_id"] for t in case["transactions"]}
        key = set(case["truth"]["key_tx"])
        oks = []
        for rn in range(1, config.N_RUNS + 1):
            run = rr.get(rn)
            if run is None:
                continue
            n_ans += 1
            p = run["parsed"]
            n_clean += not run["errors"]
            oks.append(correct(run_decision(run, version), case))
            if p is None:
                continue
            n_valid += 1
            cites = set(verify.cited(p))
            if cites - valid_ids:
                n_fab += 1
            if key:
                good = cites & key
                recall.append(len(good) / len(key))
                if cites:
                    precision.append(len(good) / len(cites))
                typ_n += 1
                typ_ok += p.get("typology") == case["truth"]["typology"]
            comply_n += 1
            comply += not (set(verify.rule_breaks(p, case)) - {"P3"})
        if len(oks) == config.N_RUNS:
            n_cases += 1
            allp += all(oks)
            allf += not any(oks)
    return {
        "Readable JSON": rate(n_valid, n_ans),
        "Passed all checks (final answer)": rate(n_clean, n_ans),
        "Evidence fabrication rate": rate(n_fab, n_valid),
        "Key-transaction recall (laundering)": mean(recall),
        "Key-transaction precision (laundering)": mean(precision),
        f"pass^{config.N_RUNS}": rate(allp, n_cases),
        f"fail^{config.N_RUNS}": rate(allf, n_cases),
        "Typology accuracy (laundering)": rate(typ_ok, typ_n),
        "Rule compliance rate": rate(comply, comply_n),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--cases", default="cases_dev.json")
    ap.add_argument("--ids", help="only these cases, e.g. D005,D018")
    ap.add_argument("--method", default="base", choices=["base", "icl", "rag"],
                    help="base = p4 prompt only (the baseline); icl = with the 2 fixed examples; rag = with the 2 most similar dev cases")
    args = ap.parse_args()

    cases = json.load(open(args.cases))
    missing = sorted({k for c in cases for k in config.RED_FLAGS if k not in c["redflag_facts"]})
    if missing:
        raise SystemExit(f"{args.cases} has no facts for {', '.join(missing)}; run: python add_rf8.py {args.cases}")
    if args.ids:
        cases = [c for c in cases if c["case_id"] in args.ids.split(",")]
    conn = store.connect(args.model, args.method)
    v0, v1 = store.final_runs(conn, "V0"), store.final_runs(conn, "V1")
    decisions = {c["case_id"]: decide(c, v0, v1) for c in cases}
    versions = ["Rules only", "V0", "V1", "V2", "V3"]

    out = [f"# Results: {args.model} {args.method} on {os.path.basename(args.cases)} ({len(cases)} cases)", ""]
    out += ["## Decisions", "", "| Metric | " + " | ".join(versions) + " |",
            "|---|" + "---|" * len(versions)]
    dm = {v: decision_metrics(cases, decisions, v) for v in versions}
    for m in ["False-negative rate", "False-positive rate", "Precision", "Recall", "F1", "Accuracy"]:
        out.append(f"| {m} | " + " | ".join(dm[v][m] for v in versions) + " |")
    out += ["", "Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is "
                "higher than it would be in a real alert queue, where most alerts are false positives."]

    forced = sum(1 for c in cases if (v1.get(c["case_id"], {}).get(1) or {}).get("errors"))
    forced_l = sum(1 for c in cases if c["truth"]["label"] == "laundering"
                   and (v1.get(c["case_id"], {}).get(1) or {}).get("errors"))
    out += ["", f"V1 decisions forced to escalate because run 1 still failed the checks: {forced} "
                f"({forced_l} laundering, {forced - forced_l} false positives). "
                "A forced escalation of a laundering case counts as right, but the model did not decide it."]
    out += ["", "## Answers (all runs)", "", "| Metric | V0 | V1 |", "|---|---|---|"]
    rm = {"V0": run_metrics(cases, v0, "V0"), "V1": run_metrics(cases, v1, "V1")}
    for m in rm["V0"]:
        out.append(f"| {m} | {rm['V0'][m]} | {rm['V1'][m]} |")

    out += ["", "## Paired comparisons (McNemar, exact)", "",
            "| Comparison | only first right | only second right | p |", "|---|---|---|---|"]
    for a, b in [("Rules only", "V0"), ("V0", "V1"), ("V1", "V2"), ("V2", "V3")]:
        both = [c for c in cases if decisions[c["case_id"]][a] and decisions[c["case_id"]][b]]
        x = [correct(decisions[c["case_id"]][a], c) for c in both]
        y = [correct(decisions[c["case_id"]][b], c) for c in both]
        bb, cc, p = mcnemar(x, y)
        out.append(f"| {a} vs {b} | {bb} | {cc} | {p:.3f} |")

    hard = [c for c in cases if not any(c["redflag_facts"][k]["present"] for k in config.RED_FLAGS if k != "RF2")]
    out += ["", f"## Hard cases: only RF2 present ({len(hard)} cases)", "",
            "| Metric | " + " | ".join(versions) + " |", "|---|" + "---|" * len(versions)]
    hm = {v: decision_metrics(hard, decisions, v) for v in versions}
    for m in ["False-negative rate", "False-positive rate"]:
        out.append(f"| {m} | " + " | ".join(hm[v][m] for v in versions) + " |")
    out += ["", "Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong."]

    text = "\n".join(out)
    split = os.path.basename(args.cases).replace("cases_", "").replace(".json", "")   # dev or test
    stem = f"{store.name(args.model, args.method)}_{split}"
    path = os.path.join(config.RESULTS_DIR, f"{stem}_report.md")
    open(path, "w").write(text)
    with open(os.path.join(config.RESULTS_DIR, f"{stem}_decisions.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "label", "case_type", *versions])
        for c in cases:
            w.writerow([c["case_id"], c["truth"]["label"], c["truth"]["case_type"],
                        *[decisions[c["case_id"]][v] for v in versions]])
    print(text)
    print(f"\nWrote {path} and results/{stem}_decisions.csv")


if __name__ == "__main__":
    main()
