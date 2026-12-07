"""Check whether stored Qwen prompts were cut off by Ollama's context window.

For every case it compares the input tokens Ollama reported for Qwen with the input tokens
the OpenAI API reported for Luna on the same prompt (first attempt of run 1). The two
tokenizers differ a little, but a cut prompt shows up as Qwen far below Luna, with many
Qwen prompts stuck at the same ceiling (e.g. 2,048 or 4,096).

    python check_context.py --qwen results/qwen2.5-7b_p4h2.db --luna results/gpt-6-luna_p4h2.db
"""
import argparse
import sqlite3
from collections import Counter


def first_inputs(path):
    rows = sqlite3.connect(path).execute(
        "SELECT case_id, version, input_tokens FROM runs WHERE run_no=1 AND attempt=1").fetchall()
    return {(c, v): t for c, v, t in rows if t}


ap = argparse.ArgumentParser()
ap.add_argument("--qwen", required=True)
ap.add_argument("--luna", required=True)
a = ap.parse_args()
q, l = first_inputs(a.qwen), first_inputs(a.luna)
both = sorted(k for k in q if k in l)
print(f"cases compared: {len(both)}")
print(f"Qwen input tokens: max {max(q.values()):,}, most common {Counter(q.values()).most_common(3)}")
cut = [(k, q[k], l[k]) for k in both if q[k] < 0.8 * l[k]]
print(f"Qwen prompts below 80% of Luna's length (likely cut): {len(cut)} of {len(both)}")
for (c, v), tq, tl in cut[:15]:
    print(f"  {c} {v}: Qwen {tq:,}  vs  Luna {tl:,}")
