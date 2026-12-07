"""Worked examples for in-context learning (ICL) and RAG.

build_answer(case, reason) -> the correct answer to a dev case, as a dict in the p4 output format.
Only dev cases (D001-D020, E001-E100) may be used as examples, never test cases (M001-M100).
"""

import json
import config
import prompt

# The two fixed ICL examples in the order the model sees them.
ICL_EXAMPLES = [
    ("D003", "The account sent about 127,000 USD to 11 different receivers in four days with almost no inflow, and 12 of its 13 counterparties appear only once, so the fan-out (RF2) has no established business relationship behind it (RF8) and is not explained."),
    ("E007", "The three senders are repeat counterparties, mostly one customer paying the same 1,590.17 USD by cheque seven times, which fits a manufacturer's regular customer payments, so the many-counterparties flag (RF2) is explained and no other red flag is present."),
]
DEV_FILES = ["cases_dev.json", "cases_dev2.json"]


def build_answer(case, reason, max_evidence=None):
    """The correct answer for one labelled case, built from its hidden facts:
    redflag_facts (present, evidence) and truth (label, typology).

    A laundering case is escalated and none of its red flags are explained.
    A normal case is closed and every red flag present is explained.
    """
    laundering = case["truth"]["label"] == "laundering"

    red_flags = []
    for rid in config.RED_FLAGS:                  # RF2, RF3, RF4, RF7, RF8
        fact = case["redflag_facts"][rid]
        red_flag = {
            "id": rid,
            "present": fact["present"],
            "evidence": fact["evidence"][:max_evidence],
            "explained": None if not fact["present"] else (False if laundering else True)
        }
        red_flags.append(red_flag)
    # return the full answer dict with the keys    
    return {
        "case_id": case["case_id"],
        "decision": "escalate" if laundering else "close",
        "risk_level": "high" if laundering else "low",
        "typology": case["truth"]["typology"] if laundering else "none",
        "red_flags": red_flags,
        "reason": reason
    }

def load_dev_cases():
    """All labelled dev cases (D and E), by case_id."""
    cases = {}  
    for file in DEV_FILES:
        with open(file) as f:
            for c in json.load(f):
                cases[c["case_id"]] = c
    return cases


def messages_with_examples(case, version, example_ids_and_reasons, dev_cases, max_evidence=None):
    """The messages for `case`, with worked examples between the system message and the case.

    example_ids_and_reasons: a list like ICL_EXAMPLES, i.e. [(case_id, reason), ...]
    RAG will call this too, with examples chosen per case.
    """
    msgs = [{"role": "system", "content": prompt.SYSTEM}]
    for ex_id, reason in example_ids_and_reasons:
        ex = dev_cases[ex_id]
        msgs.append({"role": "user", "content": prompt.user_message(ex, version)})
        msgs.append({"role": "assistant", "content": json.dumps(build_answer(ex, reason, max_evidence))})   # the example's correct answer
    msgs.append({"role": "user", "content": prompt.user_message(case, version)}) 
    return msgs