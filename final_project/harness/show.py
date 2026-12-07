"""Shows one case next to the model's answers, to analyse it case by case.

    python show.py --model ollama7b --id D005
    python show.py --model ollama7b --id D005 --raw     # also print the model's raw text
"""
import argparse
import json
import sqlite3

import config
import store
import verify


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--id", required=True)
    ap.add_argument("--cases", default="cases_dev.json")
    ap.add_argument("--raw", action="store_true")
    ap.add_argument("--method", default="base", choices=["base", "icl", "rag"],
                    help="base = p4 prompt only (the baseline); icl = with the 2 fixed examples; rag = with the 2 most similar dev cases")
    a = ap.parse_args()

    case = next(c for c in json.load(open(a.cases)) if c["case_id"] == a.id)
    t, f, k = case["truth"], case["redflag_facts"], case["subject"]["kyc"]
    st = case["stats"]
    print(f"=== {a.id}: {t['label']} ({t['case_type']}), typology {t['typology']}, "
          f"{len(case['transactions'])} transactions")
    print(f"KYC: {k['industry']}, opened {k['account_open_date']}, expected in/out "
          f"{k['expected_monthly_inflow_usd']:,.0f} / {k['expected_monthly_outflow_usd']:,.0f} USD")
    print(f"Actual in/out {st['total_inflow_usd']:,.0f} / {st['total_outflow_usd']:,.0f} USD; "
          f"senders {st['distinct_senders']}, receivers {st['distinct_receivers']}")
    print(f"Key transactions: {', '.join(t['key_tx']) or 'none'}")
    right = "escalate" if t["label"] == "laundering" else "close"
    print(f"Correct decision: {right}\n")

    conn = sqlite3.connect(f"{config.RESULTS_DIR}/{store.name(a.model, a.method)}.db")
    rows = conn.execute("SELECT version, run_no, attempt, raw_output, parsed_output, errors, is_final "
                        "FROM runs WHERE case_id=? ORDER BY version, run_no, attempt", (a.id,)).fetchall()
    for v, rn, att, raw, p, e, fin in rows:
        p = json.loads(p) if p else None
        e = json.loads(e)
        tag = "final" if fin else "sent back"
        print(f"--- {v} run {rn}, attempt {att} ({tag})")
        if p is None:
            print("  not valid JSON")
        else:
            flags = {x.get("id"): x for x in p.get("red_flags") or [] if isinstance(x, dict)}
            print(f"  decision {p.get('decision')}, risk {p.get('risk_level')}, typology {p.get('typology')}"
                  f"   -> {'RIGHT' if p.get('decision') == right else 'WRONG'}")
            print(f"  {'flag':<5}{'fact':<7}{'model':<7}{'explained':<11}evidence")
            for r in config.RED_FLAGS:
                x = flags.get(r, {})
                mark = "" if x.get("present") == f[r]["present"] else "  <- differs"
                ev = ", ".join(map(str, x.get("evidence") or []))
                print(f"  {r:<5}{str(f[r]['present']):<7}{str(x.get('present')):<7}"
                      f"{str(x.get('explained')):<11}{ev[:60]}{mark}")
            cites = set(verify.cited(p))
            key = set(t["key_tx"])
            if key:
                print(f"  key transactions cited: {len(cites & key)}/{len(key)}; "
                      f"cited that are not key: {len(cites - key)}")
            if p.get("reason"):
                print(f"  reason: {str(p.get('reason'))[:300]}")
            br = verify.rule_breaks(p, case)
            print(f"  rules broken: {', '.join(br) or 'none'}")
        if e:
            print("  check problems: " + " | ".join(e))
        if a.raw:
            print("  raw:", (raw or "")[:1500])
        print()


if __name__ == "__main__":
    main()
