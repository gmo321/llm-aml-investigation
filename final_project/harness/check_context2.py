"""Check all stored Qwen prompts for Ollama's silent cut, without needing Luna.

A cut prompt shows up as input tokens stuck at a fixed ceiling (about 2,048 or 4,096),
however many transactions the case has. An uncut prompt grows with the case size.

    python check_context2.py --qwen results/qwen2.5-7b_p4h2.db --cases cases_test2.json
"""
import argparse, json, sqlite3
from collections import Counter

ap = argparse.ArgumentParser()
ap.add_argument("--qwen", required=True)
ap.add_argument("--cases", required=True)
a = ap.parse_args()
ntx = {c["case_id"]: len(c["transactions"]) for c in json.load(open(a.cases))}
rows = sqlite3.connect(a.qwen).execute(
    "SELECT case_id, version, input_tokens FROM runs WHERE run_no=1 AND attempt=1").fetchall()
rows = [(c, v, t) for c, v, t in rows if c in ntx and t]
print(f"Qwen first prompts in {a.cases}: {len(rows)}")
if not rows:
    raise SystemExit("no matching cases: check the --cases file")
toks = [t for _, _, t in rows]
print(f"input tokens: min {min(toks):,}  max {max(toks):,}")
near = [r for r in rows if 2000 <= r[2] <= 2100 or 4000 <= r[2] <= 4100]
print(f"prompts sitting at a 2k/4k ceiling: {len(near)}")
print("biggest cases (transactions -> tokens):")
for c, v, t in sorted(rows, key=lambda r: -ntx[r[0]])[:8]:
    print(f"  {c} {v}: {ntx[c]} tx -> {t:,} tokens")
print("most common token counts:", Counter(toks).most_common(5))
