"""RAG: for each case, retrieve the most similar labelled dev cases as worked examples.

Features use only what the program computes from the transactions (stats, alert rules, red flag facts),
never the label, because a test case has no label to use.
"""
import math
import config

MAX_EXAMPLE_TX = 15  # examples with more transactions are left out of the pool, so prompts fit the 16k context
def features(case):
    """One case as a list of numbers, always in the same order."""
    s = case["stats"]
    rules = case["alert"]["triggered_rules"]
    facts = case["redflag_facts"]
    return [
        s["counterparties_seen_once"] / s["distinct_counterparties"],
        math.log(s["tx_per_counterparty"]),
        math.log(s["n_transactions"]),
        s["n_inflows"] / s["n_transactions"],
        1.0 if "R1_FAN_IN" in rules else 0.0,
        1.0 if "R2_FAN_OUT" in rules else 0.0,
        1.0 if "R3_RAPID_MOVEMENT" in rules else 0.0,
        1.0 if facts["RF3"]["present"] else 0.0,
        1.0 if facts["RF4"]["present"] else 0.0,
        1.0 if facts["RF7"]["present"] else 0.0,
        1.0 if facts["RF8"]["present"] else 0.0,
    ]
    
def build_pool(dev_cases):
    """The dev cases that may be retrieved as examples: a list of cases."""
    pool = []
    for c in dev_cases.values():
        facts = c["redflag_facts"]
        normal = c["truth"]["label"] != "laundering"
        if normal and (facts["RF4"]["present"] or facts["RF7"]["present"]):
            continue
        if len(c["transactions"]) > MAX_EXAMPLE_TX:
            continue
        pool.append(c)
    return pool


def scaler(pool):
    """Mean and standard deviation of each feature over the pool, for z-scores."""
    rows = [features(c) for c in pool]
    n = len(rows)
    means = [sum(col) / n for col in zip(*rows)]
    stds = [math.sqrt(sum((x - m) ** 2 for x in col) / n) or 1.0 for col, m in zip(zip(*rows), means)]
    return means, stds          # "or 1.0": a feature that never varies would divide by zero


def retrieve(case, pool, means, stds, k=2):
    """The k pool cases most similar to `case`, nearest first. Never the case itself."""
    def z(c):
        return [(x - m) / s for x, m, s in zip(features(c), means, stds)]
    target = z(case)
    scored = []
    for c in pool:
        if c["case_id"] == case["case_id"]:
            continue
        distance = math.sqrt(sum((a - b) ** 2 for a, b in zip(target, z(c))))
        scored.append((distance, c))
    scored.sort(key=lambda x: x[0])   
    return [c for d, c in scored[:k]]


def template_reason(case):
    """A one-sentence reason for a pool case's correct answer, built from its facts."""
    s = case["stats"]
    present = [rid for rid in config.RED_FLAGS if case["redflag_facts"][rid]["present"]]
    flags = ", ".join(present)
    if case["truth"]["label"] == "laundering":
        if case["redflag_facts"]["RF8"]["present"]:
            return f"{s['counterparties_seen_once']} of the account's {s['distinct_counterparties']} counterparties appear only once, so the red flags present ({flags}) have no established business relationship behind them and are not explained."
        return f"Although most counterparties are repeat ones, the red flags present ({flags}) are not explained by the account's regular activity, so the case is escalated."
    return f"The account deals with the same counterparties again and again ({s['tx_per_counterparty']} transactions per counterparty), as in a regular trading relationship, so the red flags ({flags}) are explained."

_cache = {}


def examples_for(case, dev_cases, k=2):
    """The k retrieved examples for `case`, as [(case_id, reason), ...]: the same shape as ICL_EXAMPLES,
    so examples.messages_with_examples() can use it directly."""
    if "pool" not in _cache:                       # build the pool and scaler once, not for every case
        pool = build_pool(dev_cases)
        _cache["pool"] = pool
        _cache["scale"] = scaler(pool)
    means, stds = _cache["scale"]
    near = retrieve(case, _cache["pool"], means, stds, k)
    return [(c["case_id"], template_reason(c)) for c in near]