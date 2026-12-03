"""Checks on one model answer, and the investigation rules.

check(answer_text, case) -> (parsed or None, errors)
    errors is a list of short strings. They are recorded in every version; in V1 they are
    also sent back to the model. They name what is wrong, never the right answer.
    They include the decision rules P1, P2 and P4, checked against the model's own red flags.
rule_breaks(parsed, case) -> list of broken rules among P1-P4 and C1-C3
"""
import json
import re

import config


def parse(text):
    """The first JSON object in the text that holds "decision" (else the first one), or None."""
    if not text:
        return None
    text = re.sub(r"```(?:json)?", "", text)
    found = []
    start = text.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(text[start:i + 1])
                        if isinstance(obj, dict):
                            if _find_answer(obj) is not None:
                                return obj
                            found.append(obj)
                    except json.JSONDecodeError:
                        pass
                    break
        start = text.find("{", start + 1)
    return found[0] if found else None


TRUE = {"true", "yes", "y", "1"}
FALSE = {"false", "no", "n", "0"}


def _bool(x):
    if isinstance(x, bool) or x is None:
        return x
    s = str(x).strip().lower()
    return True if s in TRUE else False if s in FALSE else x


def _find_answer(obj):
    """The dict that holds "decision", even if the model wrapped it in another object."""
    if isinstance(obj, dict):
        if "decision" in obj:
            return obj
        for v in obj.values():
            hit = _find_answer(v)
            if hit is not None:
                return hit
    if isinstance(obj, list):
        for v in obj:
            hit = _find_answer(v)
            if hit is not None:
                return hit
    return None


def normalize(p):
    """Accept harmless variants (wrapped object, red flags as a dict, "yes"/"no", missing
    evidence on an absent red flag) so the checks judge content, not punctuation."""
    p = _find_answer(p) or p
    for k in ("decision", "risk_level", "typology"):
        if isinstance(p.get(k), str):
            p[k] = p[k].strip().lower()
    flags = p.get("red_flags")
    if isinstance(flags, dict):
        flags = [dict(v, id=k) if isinstance(v, dict) else {"id": k, "present": v} for k, v in flags.items()]
    if isinstance(flags, list):
        for f in flags:
            if not isinstance(f, dict):
                continue
            if isinstance(f.get("id"), str):
                f["id"] = f["id"].strip().upper()
            f["present"] = _bool(f.get("present"))
            f["explained"] = _bool(f.get("explained"))
            ev = f.get("evidence")
            if ev is None or ev == "":
                f["evidence"] = []
            elif isinstance(ev, str):
                f["evidence"] = [x.strip() for x in ev.replace(";", ",").split(",") if x.strip()]
            if f.get("present") is False:
                f["explained"] = None
        p["red_flags"] = flags
    return p


def check_format(p):
    """C1 is part of the format: every red flag answered once."""
    e = []
    if p.get("decision") not in ("close", "escalate"):
        e.append('"decision" must be "close" or "escalate".')
    if p.get("risk_level") not in ("low", "medium", "high"):
        e.append('"risk_level" must be "low", "medium" or "high".')
    if p.get("typology") not in config.TYPOLOGIES:
        e.append(f'"typology" must be one of {", ".join(config.TYPOLOGIES)}.')
    flags = p.get("red_flags")
    if not isinstance(flags, list):
        e.append(f'"red_flags" must be a list with one entry for each of {config.RED_FLAGS[0]} to {config.RED_FLAGS[-1]}.')
        return e
    seen = [f.get("id") for f in flags if isinstance(f, dict)]
    missing = [r for r in config.RED_FLAGS if r not in seen]
    extra = sorted({s for s in seen if s not in config.RED_FLAGS or seen.count(s) > 1}, key=str)
    if missing:
        e.append(f"Red flags missing: {', '.join(missing)} (C1).")
    if extra:
        e.append(f"Red flags unknown or repeated: {', '.join(map(str, extra))}.")
    for f in flags:
        if not isinstance(f, dict):
            e.append("Each red flag must be an object.")
            continue
        rid = f.get("id")
        if not isinstance(f.get("present"), bool):
            e.append(f'{rid}: "present" must be true or false.')
        if not isinstance(f.get("evidence"), list):
            e.append(f'{rid}: "evidence" must be a list of transaction IDs.')
        if f.get("present") is True and not isinstance(f.get("explained"), bool):
            e.append(f'{rid}: "explained" must be true or false when the red flag is present.')
    return e


def cited(p):
    out = []
    for f in p.get("red_flags") or []:
        if isinstance(f, dict) and isinstance(f.get("evidence"), list):
            out += [str(x) for x in f["evidence"]]
    return out


def check(text, case):
    p = parse(text)
    if p is None:
        return None, ["The answer is not a valid JSON object. Return only one JSON object in the required format."]
    p = normalize(p)
    errors = check_format(p)
    valid_ids = {t["tx_id"] for t in case["transactions"]}
    bad = sorted({x for x in cited(p) if x not in valid_ids})
    if bad:
        errors.append(f"Cited transaction IDs that do not exist in this case: {', '.join(bad[:5])}"
                      f"{' ...' if len(bad) > 5 else ''}. Evidence must use the tx_id column (T0001, T0002, ...), "
                      "not account numbers.")
    facts = case["redflag_facts"]
    for f in p.get("red_flags") or []:
        if isinstance(f, dict) and f.get("id") in facts and isinstance(f.get("present"), bool):
            if f["present"] != facts[f["id"]]["present"]:
                errors.append(f'{f["id"]}: "present" does not match the case data; check this red flag again.')
            if f["present"] and not f.get("evidence"):
                errors.append(f'{f["id"]}: a red flag marked present must cite evidence (C2).')
    if p.get("decision") == "escalate" and p.get("typology") == "none":
        errors.append('An escalated case must have a typology other than "none" (C3).')
    if p.get("decision") == "close" and p.get("typology") not in (None, "none"):
        errors.append('A closed case must have typology "none" (C3).')
    errors += decision_errors(p)
    return p, errors


def decision_errors(p):
    """The decision must follow the model's own red flag answers (P1, P2, P4).
    The message names the conflict but does not say which way to fix it."""
    if p.get("decision") != "close":
        return []
    e = []
    flags = [f for f in p.get("red_flags") or [] if isinstance(f, dict)]
    p1 = [f.get("id") for f in flags if f.get("id") in ("RF4", "RF7") and f.get("present") is True]
    if p1:
        e.append(f"You closed the case, but {', '.join(p1)} is marked present. "
                 "A case with RF4 or RF7 present cannot be closed (P1).")
    if p.get("risk_level") != "low":
        e.append("You closed the case, but the risk level is not low. A closed case must be low risk (P2).")
    p4 = [str(f.get("id")) for f in flags if f.get("present") is True and f.get("explained") is not True]
    if p4:
        e.append(f"You closed the case, but {', '.join(p4)} is marked present and not explained (P4). "
                 "Either escalate the case, or, if the red flag is in fact explained, set \"explained\" to true.")
    return e


def rule_breaks(p, case):
    """Rules broken by one valid answer. P1 uses the program's facts; P2-P4 use the answer itself."""
    if p is None:
        return ["invalid"]
    out = []
    facts = case["redflag_facts"]
    flags = {f.get("id"): f for f in p.get("red_flags") or [] if isinstance(f, dict)}
    close = p.get("decision") == "close"
    if close and (facts["RF4"]["present"] or facts["RF7"]["present"]):
        out.append("P1")
    if close and p.get("risk_level") != "low":
        out.append("P2")
    if p.get("decision") == "escalate" and not any(f.get("present") and f.get("evidence") for f in flags.values()):
        out.append("P3")
    if close and any(f.get("present") and f.get("explained") is not True for f in flags.values()):
        out.append("P4")
    if any(r not in flags for r in config.RED_FLAGS):
        out.append("C1")
    if any(f.get("present") and not f.get("evidence") for f in flags.values()):
        out.append("C2")
    if (p.get("decision") == "escalate" and p.get("typology") == "none") or \
       (close and p.get("typology") not in (None, "none")):
        out.append("C3")
    return out


def retry_message(errors):
    return ("Your answer did not pass the bank's checks:\n- " + "\n- ".join(errors) +
            "\nFix these problems and return the complete JSON object again, with no other text.")
