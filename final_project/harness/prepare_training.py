"""Prepare an auditable training pool without reading the final test cases.

From harness/:
    python prepare_training.py prepare
    python prepare_training.py status
    python prepare_training.py status --id D003
    python prepare_training.py export --allow-partial
    python prepare_training.py synthetic --count 24 --output <pilot-directory>

The synthetic command expands AI-authored scenario families with seeded Python;
it does not call an LLM API or claim independently LLM-written case completions.

Draft answers are proposals, not gold labels. Export requires an explicit review
record for every selected answer. Frozen prompt/config/verification code is reused.
Only the Python standard library and the existing harness modules are needed.
Preparation writes only cases_pool.json, answers_review.json and manifest.json.
Final export writes only cases_train.json and train.jsonl; audit/provenance stays
in the existing manifest. A partial export uses pilot_ prefixes.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import pickle
import random
import re
import statistics
import tempfile

import config
import prompt
import verify


HERE = Path(__file__).resolve().parent
DEFAULT_OUTPUT = HERE.parent / "training_data"
FLAGS = tuple(config.RED_FLAGS)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def fingerprint(case):
    # Ignore the case identifier: renaming an otherwise identical input is not new data.
    observable = {k: case[k] for k in ("subject", "alert", "transactions")}
    return hashlib.sha256(json.dumps(observable, sort_keys=True).encode()).hexdigest()


def endpoints(t):
    return f"{t['from_bank']}:{t['from_account']}", f"{t['to_bank']}:{t['to_account']}"


def subject_account(case):
    s = case["subject"]
    return f"{s['bank_id']}:{s['account_id']}"


def reserved_accounts(manifest):
    # Only the exclusion manifest is read; cases_test2.json is never opened.
    return {x["centre"] for x in manifest["laundering_attempts"]} | set(manifest["fp_accounts"])


def derive(case, include_self=False):
    acct = subject_account(case)
    all_tx = case["transactions"]
    self_ids = [t["tx_id"] for t in all_tx if endpoints(t) == (acct, acct)]
    tx = all_tx if include_self else [t for t in all_tx if endpoints(t) != (acct, acct)]
    incoming, outgoing, counts = [], [], Counter()
    for t in tx:
        src, dst = endpoints(t)
        if src == acct:
            outgoing.append(t)
            counts[dst] += 1
        else:
            incoming.append(t)
            counts[src] += 1
    senders = {endpoints(t)[0] for t in incoming}
    receivers = {endpoints(t)[1] for t in outgoing}
    near = [t["tx_id"] for t in tx if 9000 <= t["amount_usd"] < 10000]
    once = {cp for cp, n in counts.items() if n == 1}
    return {
        "inflow": sum(t["amount_usd"] for t in incoming),
        "outflow": sum(t["amount_usd"] for t in outgoing),
        "senders": len(senders), "receivers": len(receivers),
        "counterparties": len(counts), "once": len(once),
        "one_off_share": len(once) / len(counts) if counts else 0,
        "near": near, "roundtrip": bool(senders & receivers),
        "self_transfer_ids": self_ids,
    }


def rapid_witness(case):
    """R3: a 48-hour window starting at an inflow, >=10k in and >=80% out.

    Presence agrees with all 120 supplied D/E development cases. The evidence is
    the complete qualifying window, which can differ from the original builder's
    shorter witness. It does not depend on any laundering labels.
    """
    acct = subject_account(case)
    tx = sorted((t for t in case["transactions"] if endpoints(t) != (acct, acct)),
                key=lambda t: (t["timestamp"], t["tx_id"]))
    times = [datetime.fromisoformat(t["timestamp"]) for t in tx]
    for i, start in enumerate(times):
        if endpoints(tx[i])[0] == acct:
            continue
        # Include equal-time transactions, regardless of their row-order tie break.
        window = [t for t, stamp in zip(tx, times) if start <= stamp <= start + timedelta(hours=48)]
        inflow = sum(t["amount_usd"] for t in window if endpoints(t)[0] != acct)
        outflow = sum(t["amount_usd"] for t in window if endpoints(t)[0] == acct)
        if inflow >= 10000 and outflow >= 0.8 * inflow:
            return [t["tx_id"] for t in window]
    return []


def audit_case(case, excluded):
    errors = []
    cid = case["case_id"]
    if cid.startswith("M") or case.get("split", "").lower().startswith("test"):
        errors.append("Final/test cases cannot enter the training pool.")
    tx = case["transactions"]
    if not 1 <= len(tx) <= 150:
        errors.append("Transaction count must be 1..150; never truncate a source account.")
    ids = [t["tx_id"] for t in tx]
    if len(set(ids)) != len(ids):
        errors.append("Repeated transaction ID within this case.")
    acct = subject_account(case)
    accounts = {acct}
    for t in tx:
        src, dst = endpoints(t)
        accounts.update((src, dst))
        if acct not in (src, dst):
            errors.append(f"{t['tx_id']}: transaction does not involve the subject.")
        stamp = datetime.fromisoformat(t["timestamp"])
        if not datetime(2022, 9, 1) <= stamp < datetime(2022, 9, 21):
            errors.append(f"{t['tx_id']}: outside the README observation period.")
        if "bitcoin" in t["currency"].lower():
            errors.append("Bitcoin is excluded by the README.")
        if t["amount_usd"] < 0 or t["amount"] < 0:
            errors.append("Negative transaction amount.")
    overlap = sorted(accounts & excluded)
    if overlap:
        errors.append(f"Account overlap with final-test exclusion manifest: {overlap}")
    if case["truth"]["label"] not in ("laundering", "not_laundering"):
        errors.append("Unknown ground-truth label.")
    if set(case["truth"]["key_tx"]) - set(ids):
        errors.append("Ground-truth evidence contains unknown IDs.")
    if case["truth"]["label"] == "laundering":
        if not case["truth"]["key_tx"]:
            errors.append("A laundering case needs labelled key transactions.")
        if case["truth"]["typology"] not in ("fan_in", "fan_out", "gather_scatter"):
            errors.append("Laundering case has a typology outside the README selection.")
    rules = set(case["alert"]["triggered_rules"])
    if not rules:
        errors.append("A training case must already trigger an alert.")
    d = derive(case)
    st = case["stats"]
    # Original frozen D/E files include self entries in their historical statistics.
    # Preserve those source files; independently audit their red-flag presence below.
    legacy = not case.get("source") and str(cid).startswith(("D", "E"))
    stats_d = derive(case, include_self=legacy)
    expected_stats = {"n_transactions": len(tx), "total_inflow_usd": stats_d["inflow"],
                      "total_outflow_usd": stats_d["outflow"], "distinct_senders": stats_d["senders"],
                      "distinct_receivers": stats_d["receivers"], "distinct_counterparties": stats_d["counterparties"],
                      "counterparties_seen_once": stats_d["once"]}
    for name, value in expected_stats.items():
        if name not in st or abs(st[name] - value) > (0.02 if "usd" in name else 0):
            errors.append(f"Statistics mismatch: {name}.")
    r1 = d["senders"] >= 3 and d["inflow"] >= 10000
    r2 = d["receivers"] >= 3 and d["outflow"] >= 10000
    if ("R1_FAN_IN" in rules) != r1 or ("R2_FAN_OUT" in rules) != r2:
        errors.append("R1/R2 do not agree with recomputed senders/receivers and totals.")
    rapid = bool(rapid_witness(case))
    if ("R3_RAPID_MOVEMENT" in rules) != rapid:
        errors.append("R3 does not agree with the independently computed 48-hour window.")
    computed = {"RF2": r1 or r2, "RF3": rapid,
                "RF4": len(d["near"]) >= 2, "RF7": d["roundtrip"],
                "RF8": d["one_off_share"] >= 0.70}
    for flag in FLAGS:
        fact = case["redflag_facts"].get(flag)
        if not fact:
            errors.append(f"Missing {flag} facts.")
            continue
        if fact["present"] != computed[flag]:
            errors.append(f"{flag} does not agree with recomputed facts/recorded alert.")
        if set(fact["evidence"]) - set(ids):
            errors.append(f"{flag}: unknown evidence IDs.")
        if fact["present"] and not fact["evidence"]:
            errors.append(f"{flag}: present without evidence.")
    return errors, d


def draft_answer(case, d):
    # A transparent p4-based suggestion, never silently treated as a correct answer.
    # Strictly over half of counterparties are repeated when one_off_share < 0.5.
    repeated_majority = d["one_off_share"] < 0.5
    flags = []
    for flag in FLAGS:
        fact = case["redflag_facts"][flag]
        present = fact["present"]
        explained = repeated_majority if flag in ("RF2", "RF3") else False
        flags.append({"id": flag, "present": present,
                      "evidence": list(fact["evidence"]) if present else [],
                      "explained": explained if present else None})
    unexplained = [f["id"] for f in flags if f["present"] and not f["explained"]]
    forced = [f["id"] for f in flags if f["id"] in ("RF4", "RF7") and f["present"]]
    escalate = bool(unexplained or forced)
    if escalate:
        typology = case["truth"]["typology"]
        if typology == "none":
            typology = "other"
        reason = ("The alert requires further review because the following red flags remain unexplained: "
                  + ", ".join(unexplained or forced) + ".")
    else:
        typology = "none"
        reason = ("Most counterparties transact repeatedly, supporting an established trading relationship, "
                  "and no unexplained red flag or mandatory escalation condition is present.")
    answer = {"case_id": case["case_id"], "decision": "escalate" if escalate else "close",
              "risk_level": ("high" if forced else "medium") if escalate else "low",
              "typology": typology, "red_flags": flags, "reason": reason}
    notes = ["Review explained/reason and whether the cited transactions substantiate each flag; check() cannot establish this."]
    if 0.5 <= d["one_off_share"] < 0.7:
        notes.append("Neither a repeated-counterparty majority nor RF8: the p4 explanation guidance is ambiguous here.")
    if any(f["id"] == "RF8" and f["present"] for f in flags):
        notes.append("Check for a clear profile-based explanation of one-time counterparties; the draft assumes none.")
    truth_escalate = case["truth"]["label"] == "laundering"
    conflict = escalate != truth_escalate
    if conflict:
        notes.append("Proposed policy decision differs from the classification label. Preserve truth; review instead of relabelling.")
    return answer, notes, conflict


def prepare(args):
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        raise ValueError(f"Output folder is not empty: {output}. Choose a new --output; existing reviews are never overwritten.")
    sources = [p.resolve() for p in args.sources]
    cases, provenance, sources_info = [], {}, []
    legacy_split_ids = []
    for path in sources:
        if "test" in path.stem.lower():
            raise ValueError("Use development or training source files, not test files.")
        items = read_json(path)
        sources_info.append({"path": os.path.relpath(path, HERE), "sha256": digest(path), "cases": len(items)})
        for c in items:
            cid = c["case_id"]
            if cid in provenance:
                raise ValueError(f"Duplicate case ID: {cid}")
            provenance[cid] = path.name
            # Round-1 test cases were explicitly released for development in p4.
            # Their old split metadata remains in the original JSON. Normalize
            # only this documented source, preserving its file and SHA unchanged.
            if path == (HERE / "cases_dev2.json").resolve() and c.get("split", "").startswith("test") and cid.startswith("E"):
                c = dict(c, split="dev")
                legacy_split_ids.append(cid)
            cases.append(c)
    excluded = reserved_accounts(read_json(HERE / "test2_manifest.json"))
    seen_accts, seen_fingerprints, seen_tx = {}, {}, {}
    audits, reviews = [], []
    for c in cases:
        errors, d = audit_case(c, excluded)
        cid, acct, fp = c["case_id"], subject_account(c), fingerprint(c)
        if acct in seen_accts:
            errors.append(f"Repeated subject account; also in {seen_accts[acct]}.")
        if fp in seen_fingerprints:
            errors.append(f"Repeated observable case; also in {seen_fingerprints[fp]}.")
        # Transaction IDs are local. Match full raw transaction tuples across cases.
        shared_tx = set()
        for t in c["transactions"]:
            key = tuple(t[k] for k in ("timestamp", "from_bank", "from_account", "to_bank", "to_account", "amount", "currency", "payment_format"))
            if key in seen_tx:
                shared_tx.add(seen_tx[key])
            seen_tx[key] = cid
        seen_accts[acct], seen_fingerprints[fp] = cid, cid
        answer, notes, conflict = draft_answer(c, d)
        _, draft_errors = verify.check(json.dumps(answer), c)
        audits.append({"case_id": cid, "source": provenance[cid], "label": c["truth"]["label"],
                       "typology": c["truth"]["typology"], "transactions": len(c["transactions"]),
                       "one_off_share": round(d["one_off_share"], 4), "errors": errors,
                       "draft_check_errors": draft_errors, "policy_label_conflict": conflict,
                       "shared_transaction_cases": sorted(shared_tx)})
        reviews.append({"case_id": cid, "status": "pending", "reviewer": "",
                        "evidence_checked": False, "explanation_checked": False,
                        "policy_label_conflict_acknowledged": False, "review_notes": "",
                        "draft_notes": notes, "answer": answer})
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "cases_pool.json", cases)
    write_json(output / "answers_review.json", reviews)
    write_json(output / "manifest.json", {
        "sources": sources_info, "prompt_version": config.PROMPT_VERSION,
        "harness_version": config.HARNESS_VERSION, "system_prompt_sha256": hashlib.sha256(prompt.SYSTEM.encode()).hexdigest(),
        "cases_pool_sha256": digest(output / "cases_pool.json"),
        "exclusion_manifest_sha256": digest(HERE / "test2_manifest.json"),
        "rf3_audit_scope": "Consistency with the supplied R3 alert only; the original rolling-window case builder is unavailable.",
        "answer_generation": "Deterministic p4-based DRAFT; all entries pending human review; ground truth preserved.",
        "legacy_split_normalized_to_dev": legacy_split_ids,
        "audit": audits,
    })
    lines = ["# Training preparation audit", "", f"Cases: {len(cases)} (target: 200-300 distinct training cases).",
             f"Labels: {dict(Counter(c['truth']['label'] for c in cases))}",
             f"Typologies: {dict(Counter(c['truth']['typology'] for c in cases))}",
             f"Cases with structural/fact audit errors: {sum(bool(a['errors']) for a in audits)}",
             f"Drafts with harness check errors: {sum(bool(a['draft_check_errors']) for a in audits)}",
             f"Proposed policy decisions differing from truth labels: {sum(a['policy_label_conflict'] for a in audits)}",
             f"Cases sharing raw transactions with an earlier case: {sum(bool(a['shared_transaction_cases']) for a in audits)}", "",
             f"Legacy round-1 test split normalized in the pool copy only: {len(legacy_split_ids)} E cases, per README.",
             "All answers are pending review. No train.jsonl has been exported.",
             "RF3 is checked against the existing R3 alert; its original rolling-window computation has not been independently reproduced.",
             "Source labels, transaction completeness and FX conversion are inherited from the supplied case files; raw IBM files are unavailable.",
             "If a supplied source is used for training, do not also call it a held-out validation set.",
             "Account-level exclusion was checked against test2_manifest.json, without opening final-test cases."]
    print("\n".join(lines))
    print(f"\nPrepared files: {output}")


def export(args):
    output = args.output.resolve()
    manifest = read_json(output / "manifest.json")
    if digest(output / "cases_pool.json") != manifest["cases_pool_sha256"]:
        raise ValueError("Case pool changed; prepare a new audit before export.")
    if hashlib.sha256(prompt.SYSTEM.encode()).hexdigest() != manifest["system_prompt_sha256"]:
        raise ValueError("Frozen system prompt changed after preparation.")
    for item in manifest["sources"]:
        if digest(HERE / item["path"]) != item["sha256"]:
            raise ValueError(f"Source changed: {item['path']}")
    if digest(HERE / "test2_manifest.json") != manifest["exclusion_manifest_sha256"]:
        raise ValueError("Exclusion manifest changed; prepare a new audit.")
    cases = {c["case_id"]: c for c in read_json(output / "cases_pool.json")}
    audits = {a["case_id"]: a for a in manifest["audit"]}
    reviews = read_json(output / "answers_review.json")
    if len({r["case_id"] for r in reviews}) != len(reviews) or {r["case_id"] for r in reviews} != set(cases):
        raise ValueError("Review records must match the pool case IDs exactly once.")
    selected, rows = [], []
    for r in reviews:
        if r["status"] not in ("pending", "approved", "rejected"):
            raise ValueError(f"Unknown review status: {r['case_id']}")
        if r["status"] != "approved":
            continue
        cid, answer = r["case_id"], r["answer"]
        if not r["reviewer"].strip() or r["evidence_checked"] is not True or r["explanation_checked"] is not True:
            raise ValueError(f"{cid}: reviewer and evidence/explanation checks are required.")
        if audits[cid]["errors"]:
            raise ValueError(f"{cid}: unresolved source audit errors.")
        if answer.get("case_id") != cid or not isinstance(answer.get("reason"), str) or not answer["reason"].strip():
            raise ValueError(f"{cid}: answer needs the matching ID and a reason.")
        _, errors = verify.check(json.dumps(answer), cases[cid])
        if errors:
            raise ValueError(f"{cid}: {errors}")
        label_decision = "escalate" if cases[cid]["truth"]["label"] == "laundering" else "close"
        if answer["decision"] != label_decision:
            if r["policy_label_conflict_acknowledged"] is not True or not r["review_notes"].strip():
                raise ValueError(f"{cid}: document the policy/label conflict without changing truth.")
        selected.append(cases[cid])
        messages = prompt.messages(cases[cid], "V0")
        messages.append({"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)})
        rows.append({"messages": messages})
    if not rows:
        raise ValueError("No reviewed, approved answers yet; refusing to create a training file.")
    if not args.allow_partial and not 200 <= len(rows) <= 300:
        raise ValueError(f"Only {len(rows)} approved cases; target is 200-300. Use --allow-partial only for a clearly marked pilot.")
    prefix = "pilot_" if args.allow_partial else ""
    destination = getattr(args, "destination", None) or output
    destination = destination.resolve()
    targets = [destination / f"{prefix}cases_train.json", destination / f"{prefix}train.jsonl"]
    if any(p.exists() for p in targets):
        raise ValueError("Export exists; choose a new output folder/version rather than overwriting a training run's data.")
    destination.mkdir(parents=True, exist_ok=True)
    write_json(targets[0], [dict(c, split="train") for c in selected])
    targets[1].write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    manifest.setdefault("exports", []).append({
        "cases": len(rows), "case_ids": [c["case_id"] for c in selected],
        "reviews_sha256": digest(output / "answers_review.json"), "training_jsonl_sha256": digest(targets[1]),
        "prompt_version": config.PROMPT_VERSION, "harness_version": config.HARNESS_VERSION,
        "partial_pilot": args.allow_partial,
        "files": [str(p.relative_to(output)) if p.is_relative_to(output) else str(p) for p in targets],
    })
    write_json(output / "manifest.json", manifest)
    print(f"Exported {len(rows)} reviewed examples to {targets[1]}")


def parse_patterns(path):
    patterns, current = [], None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("BEGIN LAUNDERING ATTEMPT - "):
            current = {"type": line.split(" - ", 1)[1].split(":")[0].strip(),
                       "index": len(patterns), "rows": []}
        elif line.startswith("END LAUNDERING ATTEMPT"):
            if current is None:
                raise ValueError("Pattern end without start.")
            patterns.append(current)
            current = None
        elif line.strip() and current is not None:
            current["rows"].append(next(csv.reader([line])))
    if current is not None:
        raise ValueError("Unterminated laundering pattern.")
    return patterns


def raw_endpoints(row):
    return f"{row[1]}:{row[2]}", f"{row[3]}:{row[4]}"


def pattern_centres(patterns):
    selected = defaultdict(list)
    for pattern in patterns:
        kind, rows = pattern["type"], pattern["rows"]
        if kind not in ("FAN-IN", "FAN-OUT", "GATHER-SCATTER"):
            continue
        src = Counter(raw_endpoints(r)[0] for r in rows)
        dst = Counter(raw_endpoints(r)[1] for r in rows)
        if kind == "FAN-IN":
            centre = dst.most_common(1)[0][0]
        elif kind == "FAN-OUT":
            centre = src.most_common(1)[0][0]
        else:
            both = src.keys() & dst.keys()
            if not both:
                continue
            centre = max(sorted(both), key=lambda x: src[x] + dst[x])
        parties = {b if a == centre else a for a, b in map(raw_endpoints, rows) if centre in (a, b)}
        parties.discard(centre)
        if len(parties) < 3 or any("Bitcoin" in r for r in rows):
            continue
        if any(not "2022/09/01" <= r[0][:10] <= "2022/09/20" for r in rows):
            continue
        selected[centre].append(pattern)
    return selected


def case_from_rows(account, rows, entity_name, dataset, fx, typology, pattern_ids, seed):
    """Rows are every transaction of this account within the fixed observation period."""
    rows = sorted(rows, key=lambda r: (r[0], r[11]))
    bank, number = account.split(":", 1)
    tx, keys, source_rows = [], [], []
    for i, r in enumerate(rows, 1):
        outgoing = raw_endpoints(r)[0] == account
        amount, currency = (float(r[7]), r[8]) if outgoing else (float(r[5]), r[6])
        if currency not in fx:
            raise ValueError(f"No USD conversion rate for {currency} in {dataset}.")
        t = {"tx_id": f"T{i:04d}", "timestamp": r[0].replace("/", "-").replace(" ", "T"),
             "from_bank": r[1], "from_account": r[2], "to_bank": r[3], "to_account": r[4],
             "amount": amount, "currency": currency, "amount_usd": round(amount * fx[currency], 2),
             "payment_format": r[9]}
        tx.append(t)
        source_rows.append(int(r[11]))
        if int(r[10]):
            keys.append(t["tx_id"])
    industries = ("Construction", "Wholesale trade", "Logistics", "Manufacturing", "Restaurant group", "Software services")
    choice = int(hashlib.sha256(f"{seed}:{account}".encode()).hexdigest(), 16)
    entity = entity_name.split(" #", 1)[0]
    case = {"case_id": f"C{dataset.replace('-', '')}_{number}", "split": "train",
            "alert": {"rule_id": "", "triggered_rules": [], "alert_time": "2022-09-20T23:59"},
            "subject": {"bank_id": bank, "account_id": number,
                        "kyc": {"entity_type": entity, "industry": industries[choice % len(industries)],
                                "notes": "No adverse media. No previous alerts."}},
            "transactions": tx, "stats": {}, "redflag_facts": {},
            "truth": {"label": "laundering" if keys else "not_laundering",
                      "case_type": "true_positive" if keys else "false_positive",
                      "typology": typology if keys else "none", "key_tx": keys},
            "source": {"dataset": dataset, "transaction_rows_zero_based": source_rows,
                       "pattern_indices_zero_based": pattern_ids}}
    return annotate_case(case)


def annotate_case(case):
    """Compute observable statistics and flag witnesses, independent of truth."""
    tx, account = case["transactions"], subject_account(case)
    d = derive(case)
    external_tx = [t for t in tx if endpoints(t) != (account, account)]
    ins = [t for t in external_tx if endpoints(t)[0] != account]
    outs = [t for t in external_tx if endpoints(t)[0] == account]
    cp_counts = Counter(endpoints(t)[1] if endpoints(t)[0] == account else endpoints(t)[0] for t in external_tx)
    senders, receivers = {endpoints(t)[0] for t in ins}, {endpoints(t)[1] for t in outs}
    returning = senders & receivers
    r1, r2 = d["senders"] >= 3 and d["inflow"] >= 10000, d["receivers"] >= 3 and d["outflow"] >= 10000
    rapid = rapid_witness(case)
    triggered = (["R1_FAN_IN"] if r1 else []) + (["R2_FAN_OUT"] if r2 else []) + (["R3_RAPID_MOVEMENT"] if rapid else [])
    case["alert"].update(rule_id=triggered[0] if triggered else "", triggered_rules=triggered)
    rf2_evidence = {t["tx_id"] for t in ((ins if r1 else []) + (outs if r2 else []))}
    case["redflag_facts"] = {
        "RF2": {"present": r1 or r2, "evidence": [t["tx_id"] for t in tx if t["tx_id"] in rf2_evidence]},
        "RF3": {"present": bool(rapid), "evidence": rapid},
        "RF4": {"present": len(d["near"]) >= 2, "evidence": d["near"] if len(d["near"]) >= 2 else []},
        "RF7": {"present": bool(returning), "evidence": [t["tx_id"] for t in tx if
                  (endpoints(t)[1] if endpoints(t)[0] == account else endpoints(t)[0]) in returning]},
        "RF8": {"present": d["one_off_share"] >= 0.7, "evidence": [t["tx_id"] for t in external_tx if
                  cp_counts[endpoints(t)[1] if endpoints(t)[0] == account else endpoints(t)[0]] == 1]
                  if d["one_off_share"] >= 0.7 else []}}
    case["stats"] = {"n_transactions": len(tx), "n_self_transfers": len(tx) - len(external_tx),
                     "self_transfer_tx_ids": d["self_transfer_ids"],
                     "n_inflows": len(ins), "n_outflows": len(outs),
                     "total_inflow_usd": round(d["inflow"], 2), "total_outflow_usd": round(d["outflow"], 2),
                     "distinct_senders": d["senders"], "distinct_receivers": d["receivers"],
                     "outflow_to_inflow_ratio": round(d["outflow"] / d["inflow"], 3) if d["inflow"] else None,
                     "tx_9000_to_9999_usd": d["near"],
                     "tx_round_amounts": [t["tx_id"] for t in external_tx if t["amount_usd"] % 1000 == 0],
                     "payment_formats": dict(Counter(t["payment_format"] for t in tx)),
                     "currencies": dict(Counter(t["currency"] for t in tx)),
                     "distinct_counterparties": d["counterparties"], "counterparties_seen_once": d["once"],
                     "tx_per_counterparty": round(len(external_tx) / d["counterparties"], 2) if d["counterparties"] else 0}
    return case


def reference_answer(case):
    """Generate a conservative p4 reference only where policy and IBM truth agree.

    This is programmatic reference construction, not a human/expert gold claim.
    Ambiguous explanation patterns and label/policy conflicts are excluded rather
    than silently rewritten. The excluded counts are recorded in the manifest.
    """
    d = derive(case)
    if 0.5 <= d["one_off_share"] < 0.7:
        return None, "ambiguous_counterparty_explanation"
    answer, _, conflict = draft_answer(case, d)
    if conflict:
        return None, "policy_label_conflict"
    if answer["decision"] == "close":
        reason = (f"Most counterparties recur ({d['counterparties'] - d['once']} of {d['counterparties']}), "
                  "which explains the alert as established trading activity, with no mandatory escalation flag.")
    else:
        parts = []
        if case["redflag_facts"]["RF4"]["present"]:
            parts.append(f"{len(d['near'])} transactions are just below 10,000 USD")
        if case["redflag_facts"]["RF7"]["present"]:
            parts.append("funds move in both directions with the same counterparty")
        if case["redflag_facts"]["RF8"]["present"]:
            parts.append(f"{d['once']} of {d['counterparties']} counterparties appear only once without a clear profile-based explanation")
        reason = "Escalate because " + "; ".join(parts) + "."
    answer["reason"] = reason
    return answer, None


def collect_raw_candidates(raw_dir, dataset, forbidden, seed):
    """Two streaming CSV passes; only small shortlisted accounts are materialized."""
    import pandas as pd
    files = {"transactions": raw_dir / f"{dataset}_Trans.csv", "accounts": raw_dir / f"{dataset}_accounts.csv",
             "patterns": raw_dir / f"{dataset}_Patterns.txt"}
    for path in files.values():
        if not path.is_file():
            raise ValueError(f"Missing required file: {path}")
    signature = {"files": {k: (str(v.resolve()), v.stat().st_size, v.stat().st_mtime_ns) for k, v in files.items()},
                 "code": digest(Path(__file__)), "seed": seed,
                 "forbidden": hashlib.sha256("\n".join(sorted(forbidden)).encode()).hexdigest()}
    cache_dir = Path(tempfile.gettempdir()) / "cmpt983_aml_cache"
    cache_dir.mkdir(exist_ok=True)
    cache = cache_dir / (hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest() + ".pickle")
    if cache.is_file():
        with cache.open("rb") as f:
            result = pickle.load(f)
        print(f"{dataset}: reused local scan cache ({len(result['positive'])} laundering, {len(result['normal'])} normal candidates).", flush=True)
        return result
    patterns = parse_patterns(files["patterns"])
    centres = pattern_centres(patterns)
    centres = {a: ps for a, ps in centres.items() if a not in forbidden and len({p['type'] for p in ps}) == 1}
    positive_rows = {a: [] for a in centres}
    counts, dirty, crypto = Counter(), set(), set()
    rates = defaultdict(list)
    dtype = {name: str for name in ("Timestamp", "From Bank", "Account", "To Bank", "Account.1", "Receiving Currency", "Payment Currency", "Payment Format")}
    row_count = laundering_count = 0
    for number, chunk in enumerate(pd.read_csv(files["transactions"], chunksize=500000, dtype=dtype), 1):
        src = chunk["From Bank"] + ":" + chunk["Account"]
        dst = chunk["To Bank"] + ":" + chunk["Account.1"]
        inside = (chunk["Timestamp"] >= "2022/09/01") & (chunk["Timestamp"] < "2022/09/21")
        btc = (chunk["Receiving Currency"] == "Bitcoin") | (chunk["Payment Currency"] == "Bitcoin")
        labelled = chunk["Is Laundering"] == 1
        for account_series, unique in ((src, pd.Series(True, index=chunk.index)), (dst, src != dst)):
            sampled = account_series.str.endswith("00") & unique
            counts.update(account_series[sampled & inside].value_counts().to_dict())
            dirty.update(account_series[sampled & labelled])  # all dates, not just the case window
            crypto.update(account_series[sampled & btc])
        paid, received = chunk["Amount Paid"], chunk["Amount Received"]
        pc, rc = chunk["Payment Currency"], chunk["Receiving Currency"]
        for names, mask, ratio in (
                (pc, (rc == "US Dollar") & (pc != "US Dollar") & (paid > 0) & (received > 0), received / paid),
                (rc, (pc == "US Dollar") & (rc != "US Dollar") & (paid > 0) & (received > 0), paid / received)):
            for currency in names[mask].unique():
                room = 20000 - len(rates[currency])
                if room > 0:
                    rates[currency].extend(ratio[mask & (names == currency)].head(room).tolist())
        wanted = inside & (src.isin(centres) | dst.isin(centres))
        for idx, row in zip(chunk[wanted].index, chunk[wanted].itertuples(index=False, name=None)):
            row = tuple(row) + (int(idx),)
            a, b = raw_endpoints(row)
            for acct in {a, b} & centres.keys():
                if len(positive_rows[acct]) <= 150:
                    positive_rows[acct].append(row)
        row_count += len(chunk)
        laundering_count += int(labelled.sum())
        print(f"{dataset}: pass 1, {row_count:,} transactions scanned.", flush=True)
    fx = {"US Dollar": 1.0, **{c: statistics.median(samples) for c, samples in rates.items()}}
    accounts = pd.read_csv(files["accounts"], dtype=str)
    entities = {(str(int(bank)), acct): name for bank, acct, name in
                accounts[["Bank ID", "Account Number", "Entity Name"]].itertuples(index=False, name=None)}
    reasons, positive = Counter(), []

    def create(acct, rows, typology="none", pattern_ids=None):
        if len(rows) > 150 or not rows:
            reasons["account_length"] += 1
            return None
        if any(r[6] == "Bitcoin" or r[8] == "Bitcoin" for r in rows):
            reasons["bitcoin"] += 1
            return None
        involved = {x for r in rows for x in raw_endpoints(r)}
        if involved & forbidden:
            reasons["reserved_or_development_account_overlap"] += 1
            return None
        bank, acct_num = acct.split(":", 1)
        entity = entities.get((str(int(bank)), acct_num))
        if entity is None:
            reasons["missing_entity"] += 1
            return None
        c = case_from_rows(acct, rows, entity, dataset, fx, typology, pattern_ids or [], seed)
        if not c["redflag_facts"]["RF2"]["present"]:
            reasons["not_r1_or_r2_alert"] += 1
            return None
        errors, _ = audit_case(c, forbidden)
        if errors:
            raise ValueError(f"Raw case audit failed for {acct}: {errors}")
        answer, why = reference_answer(c)
        if answer is None:
            reasons[why] += 1
            return None
        _, errors = verify.check(json.dumps(answer), c)
        if errors:
            raise ValueError(f"Reference answer failed checks for {acct}: {errors}")
        return {"case": c, "answer": answer}

    for acct, rows in positive_rows.items():
        ps = centres[acct]
        kind = ps[0]["type"].lower().replace("-", "_")
        # Apply the attempt amount criterion to its centre-account transactions.
        attempt_qualifies = False
        for pattern in ps:
            amount = 0
            for r in pattern["rows"]:
                a, b = raw_endpoints(r)
                if acct in (a, b) and a != b:
                    value, currency = (float(r[7]), r[8]) if a == acct else (float(r[5]), r[6])
                    amount += value * fx[currency]
            attempt_qualifies |= amount >= 10000
        if not attempt_qualifies:
            reasons["attempt_below_10000_usd"] += 1
            continue
        item = create(acct, rows, kind, [p["index"] for p in ps])
        if item is not None:
            if item["case"]["truth"]["label"] != "laundering":
                raise ValueError("A pattern centre has no labelled laundering transaction.")
            positive.append(item)
    needs = Counter(len(x["case"]["transactions"]) for x in positive)
    candidates_by_length = defaultdict(list)
    for acct, n in counts.items():
        if n in needs and acct not in dirty and acct not in crypto and acct not in forbidden and n <= 150:
            candidates_by_length[n].append(acct)
    rng = random.Random(seed)
    shortlist = set()
    for length, candidates in sorted(candidates_by_length.items()):
        candidates.sort()
        rng.shuffle(candidates)
        shortlist.update(candidates[:max(30, needs[length] * 4 + 10)])
    normal_rows = {a: [] for a in shortlist}
    print(f"{dataset}: {len(positive)} qualifying laundering candidates; collecting {len(shortlist)} normal-account candidates.", flush=True)
    for number, chunk in enumerate(pd.read_csv(files["transactions"], chunksize=500000, dtype=dtype), 1):
        src = chunk["From Bank"] + ":" + chunk["Account"]
        dst = chunk["To Bank"] + ":" + chunk["Account.1"]
        inside = (chunk["Timestamp"] >= "2022/09/01") & (chunk["Timestamp"] < "2022/09/21")
        wanted = inside & (src.isin(shortlist) | dst.isin(shortlist))
        for idx, row in zip(chunk[wanted].index, chunk[wanted].itertuples(index=False, name=None)):
            row = tuple(row) + (int(idx),)
            a, b = raw_endpoints(row)
            for acct in {a, b} & shortlist:
                normal_rows[acct].append(row)
        print(f"{dataset}: pass 2, chunk {number} collected.", flush=True)
    normal = []
    for acct, rows in normal_rows.items():
        if len(rows) != counts[acct]:
            raise ValueError(f"Incomplete account extraction: {acct}")
        if any(int(r[10]) for r in rows):
            raise ValueError(f"Normal candidate contains a laundering transaction: {acct}")
        item = create(acct, rows)
        if item is not None:
            normal.append(item)
    result = {"positive": positive, "normal": normal,
              "metadata": {"dataset": dataset, "transactions": row_count, "laundering_transactions": laundering_count,
                           "patterns": len(patterns), "screened_centres": len(centres),
                           "positive_candidates": len(positive), "normal_candidates": len(normal),
                           "excluded_counts": dict(reasons), "usd_rates": fx,
                           "files": {k: {"name": p.name, "bytes": p.stat().st_size, "sha256": digest(p)} for k, p in files.items()}}}
    with cache.open("wb") as f:
        pickle.dump(result, f, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"{dataset}: candidate scan complete ({len(positive)} laundering, {len(normal)} normal).", flush=True)
    return result


def build(args):
    """Build independent, balanced, length-matched training cases from raw IBM files."""
    if not 200 <= args.count <= 300 or args.count % 2:
        raise ValueError("Choose an even training count between 200 and 300.")
    raw_dir, output = args.raw_dir.resolve(), args.output.resolve()
    if (output / "cases_train.json").exists() or (output / "train.jsonl").exists():
        raise ValueError("Final training files already exist; do not overwrite a frozen dataset.")
    excluded = reserved_accounts(read_json(HERE / "test2_manifest.json"))
    development = read_json(HERE / "cases_dev.json") + read_json(HERE / "cases_dev2.json")
    # Leave ALL existing D/E cases for development/ICL/RAG. Exclude their subject
    # accounts AND counterparties, so no development account/transaction is reused.
    forbidden = set(excluded)
    for c in development:
        forbidden.add(subject_account(c))
        forbidden.update(a for t in c["transactions"] for a in endpoints(t))
    datasets = [name for name in ("HI-Small", "HI-Medium") if (raw_dir / f"{name}_Trans.csv").is_file()]
    if not datasets:
        raise ValueError("No HI-Small or HI-Medium transaction files found.")
    gathered = [collect_raw_candidates(raw_dir, name, forbidden, args.seed) for name in datasets]
    positives = [x for result in gathered for x in result["positive"]]
    normals = defaultdict(list)
    for result in gathered:
        for x in result["normal"]:
            normals[(x["case"]["source"]["dataset"], len(x["case"]["transactions"]))].append(x)
    rng = random.Random(args.seed)
    for items in normals.values():
        items.sort(key=lambda x: subject_account(x["case"]))
        rng.shuffle(items)
    by_type = defaultdict(list)
    for item in positives:
        by_type[item["case"]["truth"]["typology"]].append(item)
    for items in by_type.values():
        items.sort(key=lambda x: (x["case"]["source"]["dataset"], subject_account(x["case"])))
        rng.shuffle(items)
    chosen, used_accounts, used_rows = [], set(), set()
    quota = args.count // 2
    kinds = ("fan_in", "fan_out", "gather_scatter")
    counts_by_type = Counter()

    def row_keys(item):
        c = item["case"]
        return {(c["source"]["dataset"], i) for i in c["source"]["transaction_rows_zero_based"]}

    while len(chosen) // 2 < quota:
        progressed = False
        for kind in sorted(kinds, key=lambda k: (counts_by_type[k], k)):
            while by_type[kind]:
                positive = by_type[kind].pop()
                c = positive["case"]
                key = (c["source"]["dataset"], len(c["transactions"]))
                p_rows = row_keys(positive)
                if subject_account(c) in used_accounts or p_rows & used_rows:
                    continue
                match = next((n for n in normals[key] if subject_account(n["case"]) not in used_accounts
                              and not row_keys(n) & (used_rows | p_rows)), None)
                if match is None:
                    continue
                normals[key].remove(match)
                chosen.extend((positive, match))
                used_accounts.update((subject_account(c), subject_account(match["case"])))
                used_rows.update(p_rows | row_keys(match))
                counts_by_type[kind] += 1
                progressed = True
                break
            if len(chosen) // 2 >= quota:
                break
        if not progressed:
            break
    if len(chosen) != args.count:
        print(f"Only {len(chosen)} independent matched cases available for requested {args.count}.", flush=True)
        print("Scan caches are retained outside the repository. Add the missing HI-Medium files and rerun the same command.", flush=True)
        raise ValueError("Insufficient raw-data candidates; no final training files were written.")
    rng.shuffle(chosen)
    cases, rows = [], []
    for i, item in enumerate(chosen, 1):
        c, answer = item["case"], item["answer"]
        cid = f"TR2_{i:04d}"
        c["case_id"], answer["case_id"] = cid, cid
        errors, _ = audit_case(c, forbidden)
        _, answer_errors = verify.check(json.dumps(answer), c)
        if errors or answer_errors:
            raise ValueError(f"Final case validation failed for {cid}: {errors + answer_errors}")
        if (answer["decision"] == "escalate") != (c["truth"]["label"] == "laundering"):
            raise ValueError("A reference decision disagrees with IBM ground truth.")
        cases.append(c)
        messages = prompt.messages(c, "V0") + [{"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)}]
        rows.append({"messages": messages})
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "cases_train.json", cases)
    (output / "train.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    manifest = {"phase": "raw_ibm_training_complete", "training_build": {
        "cases": len(cases), "seed": args.seed, "dataset_version": "v2_external_counterparties",
        "case_id_prefix": "TR2_", "labels": dict(Counter(c["truth"]["label"] for c in cases)),
        "typologies": dict(Counter(c["truth"]["typology"] for c in cases)),
        "sources": [r["metadata"] for r in gathered],
        "selected_by_dataset_and_label": dict(Counter(c["source"]["dataset"] + ":" + c["truth"]["label"] for c in cases)),
        "prompt_version": config.PROMPT_VERSION, "harness_version": config.HARNESS_VERSION,
        "prompt_sha256": hashlib.sha256(prompt.SYSTEM.encode()).hexdigest(), "builder_sha256": digest(Path(__file__)),
        "exclusion_manifest_sha256": digest(HERE / "test2_manifest.json"),
        "development_sources": {name: digest(HERE / name) for name in ("cases_dev.json", "cases_dev2.json")},
        "account_isolation": "No subject or counterparty occurs in the D/E development cases or test2 exclusion manifest; no shared raw transaction rows between selected cases.",
        "normal_matching": "One normal account per laundering account, exact transaction count and same source dataset; no laundering transaction on the normal account anywhere in its raw file.",
        "reference_method": "Programmatically constructed from independent IBM labels/patterns, recomputed flags and evidence, and frozen p4 explanation guidance; not human expert annotations or Qwen-generated answers.",
        "selection_limitations": "Cases with ambiguous explanations or policy/label conflict are excluded. Training therefore favors clear, policy-consistent cases; do not generalize its compliance to all alerts.",
        "profile_method": "Entity type from accounts file; one common account-hash rule draws industry for both labels; neutral notes are synthetic; no expected volumes/open dates are added.",
        "self_transfer_policy": "All source transactions remain in each case. Same-bank same-account transfers (including Reinvestment) do not enter external counterparty counts, inflow/outflow, RF2-RF8 facts or their evidence; they are recorded separately in stats.",
        "rf3_method": "48-hour windows starting at inflow timestamps; presence regression-checked against all 120 supplied development cases.",
        "cases_train_sha256": digest(output / "cases_train.json"), "train_jsonl_sha256": digest(output / "train.jsonl")}}
    write_json(output / "manifest.json", manifest)
    print(f"Built {len(cases)} training examples in {output}; labels {manifest['training_build']['labels']}; typologies {manifest['training_build']['typologies']}.", flush=True)


SYNTHETIC_PROFILES = (
    ("Corporation", "Wholesale trade", "Supplies packaged goods to commercial buyers."),
    ("Partnership", "Logistics", "Arranges transport and warehouse services for business clients."),
    ("Corporation", "Manufacturing", "Produces components and purchases industrial materials."),
    ("Corporation", "Construction", "Provides building services and purchases project supplies."),
    ("Partnership", "Software services", "Provides software maintenance and implementation services."),
    ("Corporation", "Restaurant group", "Operates several dining locations and buys food supplies."),
    ("Corporation", "Printing services", "Produces printed materials for business customers."),
    ("Partnership", "Equipment maintenance", "Repairs machinery and buys replacement parts."),
    ("Corporation", "Furniture manufacturing", "Makes furnishings for commercial premises."),
    ("Corporation", "Food distribution", "Distributes packaged food to commercial outlets."),
    ("Partnership", "Commercial cleaning", "Provides cleaning services for commercial properties."),
    ("Corporation", "Textile wholesale", "Supplies fabrics and garments to business buyers."),
    ("Corporation", "Packaging services", "Supplies packaging materials to business customers."),
    ("Partnership", "Engineering services", "Provides design and technical consulting services."),
    ("Corporation", "Electrical supplies", "Distributes electrical components to business clients."),
    ("Corporation", "Agricultural supplies", "Sells tools and materials to agricultural businesses."),
)
SYNTHETIC_FX = {"US Dollar": 1.0, "Canadian Dollar": 0.75, "Euro": 1.10, "UK Pound": 1.25}


def synthetic_pair(topology, mechanism, index, rng, allocate):
    """AI-authored scenarios; Python expands numeric/identity variations.

    Nothing is sampled from IBM transactions. Counterfactual pairs share only
    design attributes (profile, counts, currency and payment-format sequence).
    Their account networks and amounts are generated afresh. Labels represent
    the authored scenario, not independent expert annotations.
    """
    sizes = [8, 12, 16, 20, 24, 28, 32, 36, 42, 48]
    n = sizes[index % len(sizes)]
    if topology == "gather_scatter":
        n = max(12, n)
        ni, no = n // 2, n - n // 2
    elif topology == "fan_in":
        ni, no = n, int(mechanism in ("returning", "rapid"))
    else:
        ni, no = int(mechanism in ("returning", "rapid")), n
    profile = rng.choice(SYNTHETIC_PROFILES)
    currency = rng.choice(tuple(SYNTHETIC_FX))
    formats = [rng.choice(("ACH", "Wire", "Cheque", "Credit Card")) for _ in range(ni + no)]
    fast = mechanism == "rapid"
    start = datetime(2022, 9, rng.randint(2, 15), rng.randint(6, 10))
    stamps_in, stamps_out = [], []
    for count, incoming in ((ni, True), (no, False)):
        for i in range(count):
            if fast:
                minutes = (i * 300 // max(1, count)) if incoming else (720 + i * 500 // max(1, count))
                stamp = start + timedelta(minutes=minutes + rng.randint(0, 9))
            else:
                # Complete inflow and outflow phases are >48h apart. RF3 is
                # deliberately absent in this family, regardless of amounts.
                day = (1 if incoming else 11) + i * 7 // max(1, count)
                stamp = datetime(2022, 9, day, 9) + timedelta(minutes=rng.randint(0, 400))
            (stamps_in if incoming else stamps_out).append(stamp)

    cases = []
    for positive in (True, False):
        account = allocate()

        def parties(count):
            # Repeated relationships have strictly more than half of the
            # counterparties recurring; keep single-flow minority endpoints.
            if not count:
                return []
            repeated = not positive or mechanism in ("near_threshold", "returning")
            cp_count = min(count, max(1, min(7, count // 2))) if repeated else count
            pool = [allocate() for _ in range(cp_count)]
            result = [pool[i % cp_count] for i in range(count)]
            rng.shuffle(result)
            return result

        senders, receivers = parties(ni), parties(no)
        if positive and mechanism == "returning":
            # The same external account appears on both sides. In its matched
            # legitimate case the receiving account remains a different party.
            if topology == "fan_in":
                receivers[0] = senders[0]
            else:
                senders[0] = receivers[0]

        def safe_amount():
            # Both classes use the same mixture; the 9k band is added only by
            # explicit threshold scenarios, including single-hit negatives.
            return round(rng.uniform(1200, 8500) if rng.random() < 0.65 else rng.uniform(10200, 24000), 2)

        amounts_in = [safe_amount() for _ in range(ni)]
        amounts_out = [safe_amount() for _ in range(no)]
        primary = amounts_in if topology == "fan_in" else amounts_out
        if mechanism == "near_threshold":
            primary[0] = rng.choice((9000.0, 9250.37, 9700.21, 9999.0))
            if positive:
                primary[1] = rng.choice((9000.0, 9500.89, 9850.13, 9999.0))
            else:
                # Exactly one near-threshold transaction is not RF4.
                primary[1] = 10000.0
        if mechanism == "one_off" and index % 10 == 0 and topology != "gather_scatter":
            # An exact >=10,000 boundary case, without floating-point fractions.
            target = 10000
            primary[:] = [float(target // len(primary))] * len(primary)
            primary[-1] += target - sum(primary)
            currency_used = "US Dollar"
        else:
            currency_used = currency
        if fast:
            # Positive and negative pairs both have a real RF3 witness; the
            # distinguishing feature is the counterparty relationship network.
            if sum(amounts_in) < 10000:
                amounts_in[0] = 10000.0
            total_in = round(sum(amounts_in), 2)
            target_out = round(total_in * rng.uniform(0.85, 0.98), 2)
            weights = [rng.uniform(0.5, 1.5) for _ in range(no)]
            amounts_out = [round(target_out * w / sum(weights), 2) for w in weights]
            amounts_out[-1] = round(target_out - sum(amounts_out[:-1]), 2)
            # Avoid accidental near-threshold flags in either class. Increasing
            # this amount preserves RF3, whose criterion is a lower bound.
            amounts_out = [10000.0 if 9000 <= a < 10000 else a for a in amounts_out]

        tx = []
        for incoming, cps, stamps, amounts in ((True, senders, stamps_in, amounts_in),
                                                (False, receivers, stamps_out, amounts_out)):
            for cp, stamp, usd in zip(cps, stamps, amounts):
                original = round(usd / SYNTHETIC_FX[currency_used], 2)
                converted = round(original * SYNTHETIC_FX[currency_used], 2)
                # Keep the explicitly chosen USD boundaries exact.
                if converted >= 9000 and converted < 10000 and not (9000 <= usd < 10000):
                    original = round(10000.1 / SYNTHETIC_FX[currency_used], 2)
                    converted = round(original * SYNTHETIC_FX[currency_used], 2)
                src, dst = (cp, account) if incoming else (account, cp)
                src_bank, src_num = src.split(":")
                dst_bank, dst_num = dst.split(":")
                tx.append({"timestamp": stamp.isoformat(timespec="minutes"), "from_bank": src_bank,
                           "from_account": src_num, "to_bank": dst_bank, "to_account": dst_num,
                           "amount": original, "currency": currency_used, "amount_usd": converted})
        tx.sort(key=lambda t: t["timestamp"])
        for i, t in enumerate(tx):
            t.update(tx_id=f"T{i+1:04d}", payment_format=formats[i])
        bank, number = account.split(":")
        case = {"case_id": "pending", "split": "train",
                "alert": {"rule_id": "", "triggered_rules": [], "alert_time": "2022-09-20T23:59"},
                "subject": {"bank_id": bank, "account_id": number,
                            "kyc": {"entity_type": profile[0], "industry": profile[1],
                                    "notes": profile[2] + " No adverse media. No previous alerts."}},
                "transactions": tx, "stats": {}, "redflag_facts": {},
                "truth": {"label": "laundering" if positive else "not_laundering",
                          "case_type": "true_positive" if positive else "false_positive",
                          "typology": topology if positive else "none",
                          "key_tx": [t["tx_id"] for t in tx] if positive else []},
                "source": {"dataset": "AI-authored procedural synthetic", "scenario_topology": topology,
                           "scenario_mechanism": mechanism, "pair_index": f"{topology}:{mechanism}:{index}",
                           "authored_label": "laundering" if positive else "not_laundering"}}
        annotate_case(case)
        errors, d = audit_case(case, set())
        answer, failure = reference_answer(case)
        if errors or failure:
            raise ValueError(f"Synthetic scenario failed: {topology}/{mechanism}/{index}/{positive}: {errors}, {failure}")
        expected = {"near_threshold": "RF4", "returning": "RF7", "rapid": "RF3"}.get(mechanism)
        if expected and positive and not case["redflag_facts"][expected]["present"]:
            raise ValueError(f"Missing intended {expected} in authored scenario.")
        if not positive and any(case["redflag_facts"][f]["present"] for f in ("RF4", "RF7", "RF8")):
            raise ValueError("A legitimate matched case gained an unintended mandatory/unexplained flag.")
        cases.append((case, answer))
    return cases


def synthetic(args):
    """Build new cases from AI-authored scenarios, never from raw IBM rows."""
    import shutil
    import zipfile
    if args.count != 24 and not (200 <= args.count <= 300 and args.count % 24 == 0):
        raise ValueError("Use 24 for a pilot, or 216/240/264/288 for a balanced final dataset.")
    output = args.output.resolve()
    names = ("cases_train.json", "train.jsonl", "manifest.json")
    existing = [output / name for name in names if (output / name).is_file()]
    if existing and not args.replace:
        raise ValueError("Training files exist. Use a different --output, or --replace to back up and replace them.")
    # Only development inputs and the allowed account-exclusion manifest are
    # read. No IBM CSV/Patterns file or final-test case file is opened.
    development = read_json(HERE / "cases_dev.json") + read_json(HERE / "cases_dev2.json")
    forbidden = reserved_accounts(read_json(HERE / "test2_manifest.json"))
    for c in development:
        forbidden.add(subject_account(c))
        forbidden.update(a for t in c["transactions"] for a in endpoints(t))
    rng, allocated = random.Random(args.seed), set()

    def allocate():
        while True:
            account = f"S{rng.randrange(1, 100):03d}:{rng.getrandbits(48):012X}"
            if account not in forbidden and account not in allocated:
                allocated.add(account)
                return account

    items = []
    for topology in ("fan_in", "fan_out", "gather_scatter"):
        for mechanism in ("one_off", "near_threshold", "returning", "rapid"):
            for index in range(args.count // 24):
                items.extend(synthetic_pair(topology, mechanism, index, rng, allocate))
    rng.shuffle(items)
    cases, rows, seen, all_accounts = [], [], set(), set()
    for i, (case, answer) in enumerate(items, 1):
        cid = f"SYN{i:04d}"
        case["case_id"] = answer["case_id"] = cid
        errors, _ = audit_case(case, forbidden)
        _, answer_errors = verify.check(json.dumps(answer), case)
        if errors or answer_errors or verify.rule_breaks(answer, case):
            raise ValueError(f"Synthetic validation failed for {cid}: {errors + answer_errors}")
        fp = fingerprint(case)
        if fp in seen:
            raise ValueError("Duplicate synthetic model input.")
        seen.add(fp)
        accounts = {a for t in case["transactions"] for a in endpoints(t)}
        if accounts & all_accounts:
            raise ValueError("Synthetic accounts are shared across cases.")
        all_accounts.update(accounts)
        cases.append(case)
        rows.append({"messages": prompt.messages(case, "V0") +
                     [{"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)}]})
    with tempfile.TemporaryDirectory(prefix="cmpt983_synthetic_stage_") as tmp:
        stage = Path(tmp)
        write_json(stage / names[0], cases)
        (stage / names[1]).write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
        info = {"cases": len(cases), "seed": args.seed, "dataset_version": "synthetic_v1",
                "case_id_prefix": "SYN", "labels": dict(Counter(c["truth"]["label"] for c in cases)),
                "typologies": dict(Counter(c["truth"]["typology"] for c in cases)),
                "source": "AI-authored procedural synthetic; zero raw IBM transactions",
                "generator": "ChatGPT/Codex assistant authored the scenario design and Python generator in this conversation; exact backend model ID unavailable.",
                "generation_method": "12 network/mechanism families (3 topologies x 4 mechanisms), expanded with seeded Python. This is LLM-assisted procedural synthesis, not 240 independent API model completions.",
                "reference_method": "Scenario-authored latent labels; transaction facts/evidence independently recomputed by the builder; answers follow frozen p4 rules and pass h2. No human AML expert annotation claimed.",
                "scenario_families": dict(Counter(c["source"]["scenario_topology"] + ":" + c["source"]["scenario_mechanism"] for c in cases)),
                "matched_attributes": "Positive/negative pairs share transaction count, inflow/outflow count, profile, currency and payment-format sequence; amounts and accounts are generated afresh. Pair keys are hidden from the model.",
                "rf_present_by_label": {label: {f: sum(c["redflag_facts"][f]["present"] for c in cases if c["truth"]["label"] == label) for f in FLAGS} for label in ("laundering", "not_laundering")},
                "usd_rates": SYNTHETIC_FX, "fx_note": "Fixed synthetic scenario conversion assumptions, not historical market rates or IBM-estimated rates.",
                "account_isolation": "All generated subject/counterparty accounts are unique across cases and absent from development inputs and the test exclusion manifest.",
                "limitations": "Small controlled scenario family pool; paired synthetic cases are not independent natural samples. Clear policy-consistent scenarios only, with recurring-party legitimate cases; cannot prove anything about base-model pretraining exposure or guarantee real-world accuracy.",
                "prompt_version": config.PROMPT_VERSION, "harness_version": config.HARNESS_VERSION,
                "prompt_sha256": hashlib.sha256(prompt.SYSTEM.encode()).hexdigest(), "builder_sha256": digest(Path(__file__)),
                "development_sources": {name: digest(HERE / name) for name in ("cases_dev.json", "cases_dev2.json")},
                "exclusion_manifest_sha256": digest(HERE / "test2_manifest.json"),
                "cases_train_sha256": digest(stage / names[0]), "train_jsonl_sha256": digest(stage / names[1])}
        manifest = {"phase": "synthetic_pilot" if args.count == 24 else "synthetic_training_complete", "training_build": info}
        write_json(stage / names[2], manifest)
        if existing:
            backup_dir = Path(tempfile.mkdtemp(prefix="cmpt983_previous_training_"))
            with zipfile.ZipFile(backup_dir / "previous_training.zip", "w", zipfile.ZIP_DEFLATED) as backup:
                for path in existing:
                    backup.write(path, path.name)
            print(f"Previous training data backed up outside the repository: {backup_dir / 'previous_training.zip'}")
        output.mkdir(parents=True, exist_ok=True)
        for name in names:
            shutil.copyfile(stage / name, output / name)
    print(f"Built {len(cases)} new synthetic cases in {output}; labels {info['labels']}; typologies {info['typologies']}.")


def status(args):
    output = args.output.resolve()
    manifest = read_json(output / "manifest.json")
    if "training_build" in manifest:
        info = manifest["training_build"]
        print(f"Final training cases: {info['cases']}; labels: {info['labels']}; typologies: {info['typologies']}")
        print("Files: cases_train.json, train.jsonl, manifest.json")
        print(f"Dataset version: {info.get('dataset_version', 'unspecified')}; source: {info.get('source', 'See manifest sources')}")
        if args.id:
            c = next((c for c in read_json(output / "cases_train.json") if c["case_id"] == args.id), None)
            if c is None:
                raise ValueError(f"Unknown training case: {args.id}")
            print(prompt.user_message(c, "V0"))
            for line in (output / "train.jsonl").read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                if json.loads(row["messages"][-1]["content"])["case_id"] == args.id:
                    print(row["messages"][-1]["content"])
                    break
        return
    reviews = read_json(output / "answers_review.json")
    print(f"Candidate cases: {len(reviews)}; reviews: {dict(Counter(r['status'] for r in reviews))}")
    print(f"Initial draft decisions differing from source labels: {sum(a['policy_label_conflict'] for a in manifest['audit'])}")
    print("Final training target: 200-300 distinct reviewed cases. Draft answers are not training-ready.")
    if args.id:
        record = next((r for r in reviews if r["case_id"] == args.id), None)
        case = next((c for c in read_json(output / "cases_pool.json") if c["case_id"] == args.id), None)
        if record is None or case is None:
            raise ValueError(f"Unknown candidate case: {args.id}")
        print("\nMODEL INPUT\n" + prompt.user_message(case, "V0"))
        print("\nREVIEW RECORD\n" + json.dumps(record, indent=2, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare", help="Audit source cases and create reviewable answer drafts.")
    p.add_argument("--sources", nargs="+", type=Path, default=[HERE / "cases_dev.json", HERE / "cases_dev2.json"])
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    p.set_defaults(fn=prepare)
    p = sub.add_parser("build", help="Build independent, balanced training data from downloaded raw IBM files.")
    p.add_argument("--raw-dir", type=Path, default=HERE.parent / "AML Dataset")
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    p.add_argument("--count", type=int, default=240)
    p.add_argument("--seed", type=int, default=983)
    p.set_defaults(fn=build)
    p = sub.add_parser("synthetic", help="Expand AI-authored scenarios into fresh synthetic cases without reading IBM transactions.")
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    p.add_argument("--count", type=int, default=240)
    p.add_argument("--seed", type=int, default=983)
    p.add_argument("--replace", action="store_true", help="Back up existing training files outside the repo before replacing them.")
    p.set_defaults(fn=synthetic)
    p = sub.add_parser("status", help="Print progress or inspect one candidate without generating extra files.")
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    p.add_argument("--id", help="Show a case input and its current answer/review record.")
    p.set_defaults(fn=status)
    p = sub.add_parser("export", help="Export only reviewed answers; fail if the requested dataset is incomplete.")
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    p.add_argument("--allow-partial", action="store_true", help="Export a pilot with pilot_ filenames, not a completed 200-300-case dataset.")
    p.add_argument("--destination", type=Path, help="New export directory, e.g. ../training_data/exports/pilot_v2.")
    p.set_defaults(fn=export)
    args = ap.parse_args()
    try:
        args.fn(args)
    except (ValueError, KeyError, OSError) as e:
        ap.exit(1, f"ERROR: {e}\n")


if __name__ == "__main__":
    main()
