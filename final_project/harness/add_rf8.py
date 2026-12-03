"""Add red flag RF8 and the counterparty statistics to a case file (prompt p4).

RF8  No established business relationships: at least 70% of the account's counterparties appear
     only once in the period. The threshold was chosen on the development cases.
     Evidence: the transactions with those one-off counterparties.
Also adds to "stats": distinct_counterparties, counterparties_seen_once, tx_per_counterparty.
RF1 stays in the file but is no longer used from p4 on (config.RED_FLAGS lists RF2-RF8).

Usage: python add_rf8.py cases_dev.json cases_test.json ...   (rewrites each file in place;
       running it twice gives the same result)
"""
import json
import sys
from collections import Counter

ONE_OFF_SHARE = 0.70


def counterparty(t, acct):
    src = f"{t['from_bank']}:{t['from_account']}"
    dst = f"{t['to_bank']}:{t['to_account']}"
    return dst if src == acct else src


def add_rf8(case):
    acct = f"{case['subject']['bank_id']}:{case['subject']['account_id']}"
    tx = case["transactions"]
    cps = [counterparty(t, acct) for t in tx]
    per = Counter(cps)
    once = {cp for cp, n in per.items() if n == 1}
    share = len(once) / len(per)
    present = share >= ONE_OFF_SHARE
    case["stats"]["distinct_counterparties"] = len(per)
    case["stats"]["counterparties_seen_once"] = len(once)
    case["stats"]["tx_per_counterparty"] = round(len(tx) / len(per), 2)
    case["redflag_facts"]["RF8"] = {
        "present": present,
        "evidence": [t["tx_id"] for t, cp in zip(tx, cps) if cp in once] if present else [],
    }
    return present


if __name__ == "__main__":
    for path in sys.argv[1:]:
        cases = json.load(open(path))
        n = {"laundering": [0, 0], "not_laundering": [0, 0]}
        for c in cases:
            n[c["truth"]["label"]][0] += add_rf8(c)
            n[c["truth"]["label"]][1] += 1
        json.dump(cases, open(path, "w"), indent=2)
        print(f"{path}: RF8 present in {n['laundering'][0]}/{n['laundering'][1]} laundering cases, "
              f"{n['not_laundering'][0]}/{n['not_laundering'][1]} normal cases")
