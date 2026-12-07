"""Calls the model on every case. Only V0 and V1 call the model; V2 and V3 are computed from
V1's stored runs by report.py.

    python run.py --model gpt61 --version V0 --cases cases_dev.json
    python run.py --model gpt61 --version V1 --cases cases_dev.json
    python run.py --model mock  --version V0 --cases cases_dev.json --limit 3   # quick test
    python run.py --model qwen2.5-7b --version V0 --method icl --cases cases_dev2.json

Runs already stored are skipped, so the same command continues after a stop.
"""
import argparse
import json
import time

import config
import llm
import prompt
import store
import verify
import examples
import rag


def call(fn, *args):
    """Calls the model, retrying on network or rate-limit errors."""
    for wait in (5, 20, 60, None):
        try:
            return fn(*args)
        except Exception as e:
            if wait is None:
                raise
            print(f"    call failed ({type(e).__name__}: {str(e)[:80]}); retrying in {wait}s")
            time.sleep(wait)
            
def build_messages(case, version, method, dev_cases):
    """The messages for one case: the plain p4 prompt (baseline) or with worked examples (ICL)."""
    if method == "icl":
        return examples.messages_with_examples(case, version, examples.ICL_EXAMPLES, dev_cases)
    elif method == "rag":
        return examples.messages_with_examples(case, version, rag.examples_for(case, dev_cases), dev_cases, max_evidence=5) 
    else:
        return prompt.messages(case, version)
    


def run_one(model, conn, case, version, run_no, method, dev_cases, first=None):
    """One run: the first answer (given if it was sampled in a batch), then V1's retries."""
    msgs = build_messages(case, version, method, dev_cases)
    attempts = config.MAX_RETRIES + 1 if version == "V1" else 1
    for attempt in range(attempts):
        if attempt == 0 and first is not None:
            text, tin, tout = first
        else:
            text, tin, tout = call(model.chat, msgs)
        parsed, errors = verify.check(text, case)
        last = attempt == attempts - 1 or not errors
        store.save(conn, case["case_id"], version, run_no, attempt, text, parsed, errors, last, tin, tout)
        if last:
            return attempt, errors
        msgs = msgs + [{"role": "assistant", "content": text},
                       {"role": "user", "content": verify.retry_message(errors)}]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=list(config.MODELS))
    ap.add_argument("--version", required=True, choices=["V0", "V1"])
    ap.add_argument("--cases", default="cases_dev.json")
    ap.add_argument("--runs", type=int, default=config.N_RUNS)
    ap.add_argument("--limit", type=int, help="only the first N cases (for a quick test)")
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
    cases = cases[: args.limit]
    dev_cases = examples.load_dev_cases() if args.method != "base" else None
    if args.method == "icl":
        example_ids = {ex_id for ex_id, _ in examples.ICL_EXAMPLES}
        removed = [c for c in cases if c["case_id"] in example_ids]
        if removed:
            print(f"skipping {', '.join(c['case_id'] for c in removed)}: they are the ICL examples")
        cases = [c for c in cases if c["case_id"] not in example_ids]
    conn = store.connect(args.model, args.method)
    model = llm.load(args.model)
    todo = [(c, r) for c in cases for r in range(1, args.runs + 1)
            if not store.run_done(conn, c["case_id"], args.version, r)]
    print(f"{args.model} {args.method} {args.version}: {len(todo)} runs to do ({len(cases)} cases x {args.runs} runs, "
          f"{len(cases) * args.runs - len(todo)} already stored)")
    t0 = time.time()
    i = 0
    for case in cases:
        runs = [r for c, r in todo if c is case]
        if not runs:
            continue
        # a GPU model samples the first answer of all pending runs of a case in one batch
        firsts = [None] * len(runs)
        if len(runs) > 1 and hasattr(model, "chat_n"):
            firsts = call(model.chat_n, build_messages(case, args.version, args.method, dev_cases), len(runs))
        for r, first in zip(runs, firsts):
            i += 1
            attempt, errors = run_one(model, conn, case, args.version, r, args.method, dev_cases, first)
            status = "ok" if not errors else f"{len(errors)} problem(s)"
            extra = f", {attempt} retr{'y' if attempt == 1 else 'ies'}" if attempt else ""
            print(f"  [{i}/{len(todo)}] {case['case_id']} run {r}: {status}{extra}"
                  f"   ({(time.time() - t0) / i:.1f}s per run)")
    n, tin, tout = store.usage(conn)
    print(f"Done. Stored calls for {args.model} ({args.method}): {n}; tokens in {tin or 0:,}, out {tout or 0:,}")


if __name__ == "__main__":
    main()
