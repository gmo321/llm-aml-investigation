"""Pairs every method with the baseline on cases_test2.json: accuracy and exact McNemar test.

    python compare.py
"""
import csv
import os

import config
import report

# (label, decisions CSV, column) — column "V0" or "V1" of that CSV
METHODS = [
    ("Baseline V0",    "qwen2.5-7b_p4h2_test2_decisions.csv",                    "V0"),
    ("Baseline V1",    "qwen2.5-7b_p4h2_test2_decisions.csv",                    "V1"),
    ("Rules only",     "qwen2.5-7b-16k_p4h2_icl_test2_decisions.csv",            "Rules only"),
    ("ICL V0",         "qwen2.5-7b-16k_p4h2_icl_test2_decisions.csv",            "V0"),
    ("ICL V1",         "qwen2.5-7b-16k_p4h2_icl_test2_decisions.csv",            "V1"),
    ("RAG V0",         "qwen2.5-7b-16k_p4h2_rag_test2_decisions.csv",            "V0"),
    ("Fine-tuned V0",  "ctx16k_out4096/qwen2.5-7b-aml_p4h2_test2_decisions.csv", "V0"),
    ("Fine-tuned V1",  "ctx16k_out4096/qwen2.5-7b-aml_p4h2_test2_decisions.csv", "V1"),
]


def correct(path, column):
    """{case_id: True/False}: was the decision in `column` right for that case?"""
    out = {}
    with open(os.path.join(config.RESULTS_DIR, path)) as f:
        for row in csv.DictReader(f):
            right_decision = "escalate" if row["label"] == "laundering" else "close"
            out[row["case_id"]] = (row[column] == right_decision)
    return out


def main():
    results = {}
    for label, path, column in METHODS:
        if not os.path.exists(os.path.join(config.RESULTS_DIR, path)):
            print(f"skipping {label}: {path} not found")
            continue
        results[label] = correct(path, column)

    base = results.get("Baseline V0")
    print("| Method | Accuracy | only baseline right | only method right | McNemar p |")
    print("|---|---|---|---|---|")
    for label, ok in results.items():
        ids = sorted(ok)                      # the same 100 case ids in every file
        acc = sum(ok[i] for i in ids)
        if base is None or label == "Baseline V0":
            print(f"| {label} | {acc}/{len(ids)} | — | — | — |")
            continue
        b, c, p = report.mcnemar([base[i] for i in ids], [ok[i] for i in ids])
        print(f"| {label} | {acc}/{len(ids)} | {b} | {c} | {p:.3f} |")


if __name__ == "__main__":
    main()