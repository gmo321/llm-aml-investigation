"""Turns a case into the two messages the model receives.

V0: system message + case (alert, KYC, transactions).
V1: the same, plus the program-computed statistics at the end of the user message.
redflag_facts and truth are never put into a message.
"""

SYSTEM = """You are an L1 AML investigator at a Canadian bank. Review the alert below and decide
whether to close it (the activity is explained) or escalate it (send it to an L2 investigator).

Red flags (answer each one):
RF1 Activity inconsistent with the customer's profile: total inflow or outflow in the period
    is above the expected monthly amount.
RF2 Many counterparties: at least 3 distinct senders, or at least 3 distinct receivers,
    and at least 10,000 USD in the period.
RF3 Funds moved out soon after they arrive: within 48 hours of an inflow, at least 10,000 USD
    comes in and at least 80% of it goes out.
RF4 Amounts just below 10,000 USD: at least 2 transactions between 9,000 and 9,999 USD.
RF5 Many round amounts: at least 3 transactions, and at least a third of all transactions,
    are multiples of 500.
RF6 New account with high activity: opened less than 90 days before the alert, and at least
    10,000 USD in and out in the period.
RF7 Funds return to where they came from: a counterparty both sends money to and receives
    money from the account in the period.
For each red flag, say whether it is present, cite the transaction IDs that show it,
and, if it is present, say whether it is explained.

When is a red flag explained?
A red flag is explained when the customer's profile or the normal business of its industry
accounts for it. A red flag alone is not proof of laundering; many alerts are false positives.
- RF1 is explained when the excess over the expected amount is small or comes from regular
  business activity, not from a few unusual transactions.
- RF2 and RF3 are explained when the counterparties and the flow of money look like ordinary
  trade for this industry: for example, a wholesaler paying several suppliers, or a business
  receiving payments from several customers, with varied amounts and the customer's usual
  payment formats.
- RF2 and RF3 are not explained when the transactions look like layering: many counterparties
  appear in a short burst, amounts are similar to each other, money passes straight through
  the account, or the pattern has no clear business purpose.

Rules:
- Do not close a case if RF4 or RF7 is present.
- Close only if every red flag that is present is explained.
- A closed case must be rated low risk.
- An escalated case must have at least one red flag present, with evidence.

Return only one JSON object, with no other text. Use exactly these keys at the top level:
- "case_id": the case ID
- "decision": "close" or "escalate"
- "risk_level": "low", "medium" or "high"
- "typology": "fan_in", "fan_out", "gather_scatter", "other" or "none" ("none" for a closed case)
- "red_flags": a list with one entry for each of RF1 to RF7, each with
    "id", "present" (true or false),
    "evidence" (a list of tx_id values from the table, such as "T0003"; never account numbers; [] if not present),
    "explained" (true or false if present; null if not present)
- "reason": one sentence on why you close or escalate

Shape of the answer (the values here are only placeholders):
{"case_id": "X001", "decision": "escalate", "risk_level": "medium", "typology": "fan_in",
 "red_flags": [{"id": "RF1", "present": false, "evidence": [], "explained": null},
               {"id": "RF2", "present": true, "evidence": ["T0002", "T0005"], "explained": false},
               ... RF3 to RF7 in the same way],
 "reason": "..."}"""


def _cp(t, acct):
    src = f"{t['from_bank']}:{t['from_account']}"
    dst = f"{t['to_bank']}:{t['to_account']}"
    return ("OUT", dst) if src == acct else ("IN", src)


CUR = {"US Dollar": "USD", "Euro": "EUR", "UK Pound": "GBP", "Yen": "JPY", "Yuan": "CNY",
       "Canadian Dollar": "CAD", "Australian Dollar": "AUD", "Swiss Franc": "CHF", "Rupee": "INR",
       "Ruble": "RUB", "Mexican Peso": "MXN", "Brazil Real": "BRL", "Shekel": "ILS", "Saudi Riyal": "SAR"}


def user_message(case, version):
    s = case["subject"]
    k = s["kyc"]
    acct = f"{s['bank_id']}:{s['account_id']}"
    a = case["alert"]
    lines = [
        f"Case {case['case_id']}",
        f"Alert: {', '.join(a['triggered_rules'])} at {a['alert_time'].replace('T', ' ')}",
        f"Customer: {k['entity_type']}, {k['industry']}, account opened {k['account_open_date']}",
        f"          Expected monthly inflow {k['expected_monthly_inflow_usd']:,.0f} USD, "
        f"outflow {k['expected_monthly_outflow_usd']:,.0f} USD",
        f"          Notes: {k['notes']}",
        "",
        "Transactions in the period:",
        "tx_id | time             | dir | counterparty       | amount_usd | original           | format",
    ]
    for t in case["transactions"]:
        d, cp = _cp(t, acct)
        orig = f"{t['amount']:,.2f} {CUR.get(t['currency'], t['currency'])}"
        lines.append(f"{t['tx_id']} | {t['timestamp'].replace('T', ' ')} | {d:<3} | {cp:<18} | "
                     f"{t['amount_usd']:>10,.2f} | {orig:>18} | {t['payment_format']}")
    if version == "V1":
        st = case["stats"]
        near = ", ".join(st["tx_9000_to_9999_usd"]) or "none"
        rnd = ", ".join(st.get("tx_round_amounts", [])) or "none"
        ratio = st["outflow_to_inflow_ratio"]
        lines += [
            "",
            "Statistics (computed by the bank's system):",
            f"Total inflow {st['total_inflow_usd']:,.2f} USD; total outflow {st['total_outflow_usd']:,.2f} USD; "
            f"outflow/inflow {ratio if ratio is not None else 'n/a'}",
            f"Distinct senders {st['distinct_senders']}; distinct receivers {st['distinct_receivers']}",
            f"Transactions between 9,000 and 9,999 USD: {near}",
            f"Transactions that are multiples of 500: {rnd}",
        ]
    return "\n".join(lines)


def messages(case, version):
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": user_message(case, version)}]
