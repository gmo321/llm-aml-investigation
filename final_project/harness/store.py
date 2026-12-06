"""SQLite storage: one database per model and prompt version (results/<model>_<prompt><harness>.db). Every answer is written as soon
as it returns, so a run can stop (Colab disconnect, Ctrl-C) and continue where it left off."""
import json
import os
import sqlite3
from datetime import datetime, timezone

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    case_id TEXT, version TEXT, run_no INTEGER, attempt INTEGER,
    prompt_version TEXT, temperature REAL, created_at TEXT,
    raw_output TEXT, parsed_output TEXT, errors TEXT, is_final INTEGER,
    input_tokens INTEGER, output_tokens INTEGER,
    UNIQUE (case_id, version, run_no, attempt)
);
"""


def name(model, method="base"):
    """File stem for a model's results, e.g. qwen2.5-7b_p4h2 (baseline) or qwen2.5-7b_p4h2_icl. A new prompt or harness version starts a new file."""
    stem = f"{model}_{config.PROMPT_VERSION}{getattr(config, 'HARNESS_VERSION', '')}"
    if method != "base":
        stem += f"_{method}"
    return stem


def connect(model, method="base"):
    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    conn = sqlite3.connect(os.path.join(config.RESULTS_DIR, f"{name(model, method)}.db"))
    conn.executescript(SCHEMA)
    return conn


def run_done(conn, case_id, version, run_no):
    r = conn.execute("SELECT 1 FROM runs WHERE case_id=? AND version=? AND run_no=? AND is_final=1",
                     (case_id, version, run_no)).fetchone()
    return r is not None


def save(conn, case_id, version, run_no, attempt, raw, parsed, errors, is_final, tin, tout):
    conn.execute("INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (case_id, version, run_no, attempt, config.PROMPT_VERSION, config.TEMPERATURE,
                  datetime.now(timezone.utc).isoformat(timespec="seconds"), raw,
                  json.dumps(parsed) if parsed is not None else None, json.dumps(errors),
                  int(is_final), tin, tout))
    conn.commit()


def final_runs(conn, version):
    """{case_id: {run_no: {"parsed", "errors", "attempts"}}} for the final attempt of every run."""
    out = {}
    q = ("SELECT case_id, run_no, attempt, parsed_output, errors FROM runs "
         "WHERE version=? AND is_final=1")
    for cid, rn, att, p, e in conn.execute(q, (version,)):
        out.setdefault(cid, {})[rn] = {"parsed": json.loads(p) if p else None,
                                       "errors": json.loads(e), "attempts": att + 1}
    return out


def usage(conn):
    return conn.execute("SELECT COUNT(*), SUM(input_tokens), SUM(output_tokens) FROM runs").fetchone()
