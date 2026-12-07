"""Print the running example (default D013 and D018) for the slides: case facts, then every run's
decision, red flags and reason, from round 1 (p3h2) and round 2 (p4h2) side by side.
Reads stored results only; calls no model.
Usage: python example_cases.py [--ids D013,D018] [--models qwen2.5-7b,gpt-6-luna] > example_cases.txt"""
import argparse
import json
import os
import sqlite3
from collections import Counter

import config
import store

ap = argparse.ArgumentParser()
ap.add_argument("--ids", default="D013,D018")
ap.add_argument("--models", default="qwen2.5-7b,gpt-6-luna")
ap.add_argument("--cases", default="cases_dev.json")
a = ap.parse_args()

cases = {c["case_id"]: c for c in json.load(open(a.cases))}


def counterparties(c):
    acct = f"{c['subject']['bank_id']}:{c['subject']['account_id']}"
    cps = []
    for t in c["transactions"]:
        src = f"{t['from_bank']}:{t['from_account']}"
        cps.append(f"{t['to_bank']}:{t['to_account']}" if src == acct else src)
    return Counter(cps)


for cid in a.ids.split(","):
    c = cases[cid]
    k = c["subject"]["kyc"]
    per = counterparties(c)
    once = sum(1 for n in per.values() if n == 1)
    present = [f for f, v in sorted(c["redflag_facts"].items()) if v["present"]]
    print("=" * 100)
    print(f"{cid}   truth: {c['truth']['label']}, typology {c['truth'].get('typology')}")
    print(f"Customer: {k['entity_type']}, {k['industry']}   Alert: {', '.join(c['alert']['triggered_rules'])}")
    print(f"Transactions: {len(c['transactions'])}; counterparties {len(per)}, seen once {once} "
          f"({once / len(per):.0%}); red flags present (all versions' facts): {', '.join(present)}")
    print("First transactions:")
    acct = f"{c['subject']['bank_id']}:{c['subject']['account_id']}"
    for t in c["transactions"][:8]:
        src = f"{t['from_bank']}:{t['from_account']}"
        d = "OUT" if src == acct else "IN "
        cp = f"{t['to_bank']}:{t['to_account']}" if d == "OUT" else src
        print(f"   {t['tx_id']} {t['timestamp'][:16]} {d} {cp:<16} {t['amount_usd']:>12,.2f} USD "
              f"({t['amount']:,.2f} {t['currency']}, {t['payment_format']})")
    for tag in ("p3h2", "p4h2"):
        for m in a.models.split(","):
            path = os.path.join(config.RESULTS_DIR, f"{m}_{tag}.db")
            if not os.path.exists(path):
                continue
            conn = sqlite3.connect(path)
            for v in ("V0", "V1"):
                try:
                    runs = store.final_runs(conn, v).get(cid, {})
                except Exception:
                    runs = {}
                if not runs:
                    continue
                print(f"\n--- round {'1 (p3)' if tag == 'p3h2' else '2 (p4)'}  {m}  {v}")
                for rn in sorted(runs):
                    r = runs[rn]
                    p = r["parsed"] or {}
                    flags = [f"{f.get('id')}{'' if f.get('explained') else '!'}"
                             for f in p.get("red_flags", []) if isinstance(f, dict) and f.get("present")]
                    forced = "  [failed checks]" if r["errors"] else ""
                    print(f"  run {rn}: {str(p.get('decision')):<9} risk {str(p.get('risk_level')):<7} "
                          f"flags {','.join(flags) or '-':<22}{forced}")
                    if p.get("reason"):
                        print(f"         reason: {str(p['reason'])[:160]}")
    print()
print("flags: present red flags; '!' = marked not explained")
