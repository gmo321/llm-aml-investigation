"""How often does each model get the red flags wrong (its "math" vs the program's facts)?

Usage (from your harness folder):
    python check_math.py --db results/<model>_<version>.db --cases cases_test.json [--ids M001,...]

For each version (V0, V1) it reads the FIRST attempt of every run (before any retry feedback)
and, for V1, also the final attempt. An answer counts as wrong on a red flag when its
"present" value differs from the program's fact for that case.
"""
import argparse
import glob
import json
import sqlite3
from collections import Counter

ap = argparse.ArgumentParser()
ap.add_argument("--db", required=True)
ap.add_argument("--cases", help="cases file; if left out, the .json file in this folder that matches the database is used")
ap.add_argument("--ids", help="only these cases, e.g. M001,M002")
a = ap.parse_args()

conn = sqlite3.connect(a.db)
in_db = {r[0] for r in conn.execute("SELECT DISTINCT case_id FROM runs")}


def load(path):
    try:
        data = json.load(open(path))
        return {c["case_id"]: c for c in data if isinstance(c, dict) and "redflag_facts" in c}
    except Exception:
        return {}


if a.cases:
    cases = load(a.cases)
else:
    best = max(glob.glob("*.json"), key=lambda f: len(in_db & set(load(f))), default=None)
    cases = load(best) if best else {}
    print(f"cases file: {best} ({len(in_db & set(cases))} of {len(in_db)} cases in the database)")
if a.ids:
    keep = set(a.ids.split(","))
    cases = {k: v for k, v in cases.items() if k in keep}


def tally(rows):
    n = bad_any = 0
    per = Counter()
    for cid, p in rows:
        if cid not in cases or not p:
            continue
        p = json.loads(p)
        facts = cases[cid]["redflag_facts"]
        n += 1
        wrong = []
        for f in p.get("red_flags") or []:
            if isinstance(f, dict) and f.get("id") in facts and isinstance(f.get("present"), bool):
                if f["present"] != facts[f["id"]]["present"]:
                    wrong.append(f["id"])
        per.update(set(wrong))
        bad_any += bool(wrong)
    return n, bad_any, per


def show(label, rows):
    n, bad, per = tally(rows)
    if not n:
        print(f"{label}: no answers")
        return
    flags = ", ".join(f"{k} {v} ({v / n:.0%})" for k, v in sorted(per.items()))
    print(f"{label}: {bad}/{n} answers ({bad / n:.0%}) have at least one red flag wrong")
    print(f"    by flag: {flags or 'none'}")


for v in ("V0", "V1"):
    first = conn.execute("SELECT case_id, parsed_output FROM runs WHERE version=? AND attempt=0", (v,)).fetchall()
    show(f"{v} first attempt", first)
    if v == "V1":
        final = conn.execute("SELECT case_id, parsed_output FROM runs WHERE version=? AND is_final=1", (v,)).fetchall()
        show(f"{v} final answer ", final)
