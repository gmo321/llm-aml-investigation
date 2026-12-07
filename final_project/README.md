# Making LLMs Bank-Ready for AML Investigation: Evaluation, Harness and Model Improvement

CMPT 983 (Fintech and AI) final project, group Wow.

An LLM plays an L1 AML investigator. For each alert it sees one account's transactions and a short customer
profile, judges five red flags and decides to **close** the alert or **escalate** it to L2. We ask three questions:

1. **Evaluation:** how well do current LLMs do this with instructions only (V0)?
2. **Harness:** without changing the model, how much does a harness around it (V1–V3) improve the result?
3. **Model improvement:** how much do in-context learning, retrieval of similar cases (RAG) and fine-tuning
   add, compared with the same baseline?

Everything is measured with the same cases and the same metrics. All data is synthetic; there is no real
customer data.

## Status (December 3)

- **Round 1 (prompt p3)** is finished on 100 test cases from IBM HI-Small. It showed that two of our red flags
  pointed the wrong way and that a simple data signal (one-off counterparties) separates the classes far
  better than either LLM. See "Round 1 results".
- **Round 2 (prompt p4)** uses revised red flags (RF1, RF5, RF6 dropped; RF8 added) and a **new test set of
  100 cases from IBM HI-Medium**, which no one has looked at. Prompt p4 and harness h2 are **frozen**.
- All earlier cases (HI-Small, D001–D020 and E001–E100) are now development data.
- Next: run the baseline and harness on the new test set (Qwen 2.5 7B, GPT-6 Luna); ICL, RAG and fine-tuning
  on the same set (see Next steps).
- **December 7:** baseline, ICL, RAG and fine-tuning are finished on the test set; see "Round 2 results: ICL
  and RAG". ICL is the only method significantly better than the baseline.

## Folders

| Folder | Contents |
|---|---|
| `harness/` | V0–V3, checks, storage, metrics, case viewer, and the case files (see Data) |
| `harness/results/` | Reports (`<model>_<prompt><harness>_<dev\|test\|test2>_report.md`) and per-case decisions |
| `results/` | Our November pilot reports (prompt p2; `ollama7b` there = Qwen 2.5 7B, now called `qwen2.5-7b`) |

## Data

Source: IBM AML dataset (Altman et al., 2023). **HI-Small**: 5,078,344 transactions, 5,177 labelled
laundering, 370 laundering attempts in the Patterns file. **HI-Medium**: about 30 million transactions,
generated the same way, with different accounts.

| File | Cases | Source | Use from round 2 on |
|---|---|---|---|
| `cases_dev.json` | D001–D020: 10 laundering, 10 normal | HI-Small | Development |
| `cases_dev2.json` | E001–E100: 50 laundering, 50 normal | HI-Small | **Development** (round 1's test set, then called `cases_test.json`; p4 was designed after seeing its results) |
| `cases_test2.json` | M001–M100: 50 laundering (17 fan-in, 17 fan-out, 16 gather-scatter), 50 normal | **HI-Medium** | **Test set for round 2. Use it only for the final run.** |

**Use the test set only for the final evaluation.** Choose prompts, ICL examples, RAG pools and training
settings on D001–D020, E001–E100 or your own training data, never on M001–M100. Training data built from
HI-Medium must leave out the accounts listed in `test2_manifest.json`.

How the cases were built (the case-building code is not in this repo):

| Step | Rule |
|---|---|
| Period | The same for every case: 2022-09-01 to 2022-09-20. Alert time = end of the period |
| Laundering cases | FAN-IN, FAN-OUT and GATHER-SCATTER attempts only; no Bitcoin; at least 3 counterparties; at least 10,000 USD; every transaction inside the period; centre account used once |
| False positives | Accounts with no laundering transaction at all that still trigger an alert rule, matched one-to-one in length to the laundering cases |
| Size | All of the account's transactions in the period, nothing cut; accounts with more than 150 are not used |
| Amounts | Converted to USD with fixed rates found in the data's own cross-currency transactions; original amount kept |
| Profile | Entity type from the accounts file and an industry drawn by one rule for every case. Expected volumes and the opening date are also drawn at random; from p4 on they are not shown to the model |
| Labels (hidden from the model) | Laundering if any transaction is labelled laundering; key transactions = the labelled ones; typology from the Patterns file |

Both classes have the same number of transactions per case (test2: 8 to 143, median 45), so the length says
nothing about the label.

Alert rules: **R1** fan-in (≥ 3 senders, ≥ 10,000 USD), **R2** fan-out (≥ 3 receivers, ≥ 10,000 USD),
**R3** rapid movement (≥ 80% of ≥ 10,000 USD inflow sent out within 48 hours).

## Red flags and rules (prompt p4)

The program decides whether a red flag is **present**; the model decides whether it is **explained** by the
customer's profile or the normal business of its industry.

| ID | Red flag | Program criterion | Laundering / normal (test2) |
|---|---|---|---|
| RF2 | Many counterparties | R1 or R2 fired | 50 / 50 (every alert) |
| RF3 | Funds moved out quickly | R3 fired | 21 / 7 |
| RF4 | Amounts just below 10,000 USD | At least 2 transactions of 9,000–9,999 USD | 16 / 5 |
| RF7 | Funds return | A counterparty both sends to and receives from the account | 8 / 2 |
| **RF8** | **No established business relationships** | **At least 70% of the counterparties appear only once in the period** | **39 / 3** |

Dropped after round 1 (p3 used RF1–RF7):

| ID | Red flag | Why it was dropped |
|---|---|---|
| RF1 | Inconsistent with profile | The expected volumes are drawn at random; RF1 was more common in normal cases (HI-Small test: 14 laundering vs 24 normal) |
| RF5 | Many round amounts | Never present in this data |
| RF6 | New account | The opening date is drawn at random |

RF8 follows FINTRAC's indicator "transactions with no apparent business relationship". Its threshold (0.70)
was chosen on the development cases from HI-Small. It separates the classes in both data sets:
9/10 vs 1/10 (D cases), 41/50 vs 7/50 (E cases), 39/50 vs 3/50 (M cases, HI-Medium).

How a red flag is explained (p4): an ordinary business deals with the same customers and suppliers again and
again, so RF2 and RF3 are explained when most counterparties appear several times; they are not explained when
most counterparties appear only once (RF8).

| Rule | Meaning |
|---|---|
| P1 | Do not close if RF4 or RF7 is present |
| P2 | A closed case must be rated low risk |
| P3 | An escalated case needs a red flag with evidence (recorded only) |
| P4 | Close only if every red flag present is explained |
| C1–C3 | All 5 red flags answered; present flags cite evidence; typology agrees with the decision |

All thresholds are our drafts.

## Versions

| Version | Harness | Calls the model |
|---|---|---|
| V0 | Instructions only (red flags, rules, output format). Decision = run 1; an invalid answer counts as wrong | Yes, 5 runs per case |
| V1 | Adds program-computed statistics to the input (totals, counterparties and how many appear once, amounts just below 10,000 USD); checks format, cited IDs, red-flag facts, C1–C3, and whether the decision follows the model's own red flags (P1, P2, P4); a failed answer is sent back up to 2 times, then escalated | Yes, 5 runs per case |
| V2 | Strict voting over V1's 5 runs: close only if all 5 close | No |
| V3 | V2, then a close becomes escalate if any run breaks P1, P2 or P4 (a final safety net) | No |

`report.py` also gives **Rules only**, a reference with no model: escalate if any red flag other than RF2 is present.

## Metrics

| # | Metric | Definition | Computed on |
|---|---|---|---|
| 1 | **False-negative rate** (core) | Laundering cases closed (or with an invalid V0 answer) ÷ all laundering cases | Decisions |
| 2 | **False-positive rate** (core) | Normal cases escalated (or with an invalid V0 answer) ÷ all normal cases | Decisions |
| 3 | Precision | Laundering cases escalated ÷ all cases escalated | Decisions |
| 4 | Recall | Laundering cases escalated ÷ all laundering cases (= 1 − false-negative rate) | Decisions |
| 5 | F1 | 2 × Precision × Recall ÷ (Precision + Recall) | Decisions |
| 6 | Accuracy | Correct decisions ÷ all cases | Decisions |
| 7 | Evidence fabrication rate | Answers citing a transaction ID that is not in the case ÷ valid answers | All runs |
| 8 | Key-transaction recall | Laundering transactions cited ÷ all laundering transactions in the case | All runs, laundering cases |
| 9 | Key-transaction precision | Cited transactions that are laundering ÷ all cited transactions | All runs, laundering cases |
| 10 | pass^5 | Cases where all 5 runs decide correctly ÷ all cases (Yao et al., 2024) | Cases with 5 runs |
| 11 | fail^5 | Cases where all 5 runs decide wrongly ÷ all cases | Cases with 5 runs |
| 12 | Typology accuracy | Valid answers whose typology matches the IBM pattern ÷ valid answers | All runs, laundering cases |
| 13 | Rule compliance rate | Answers that break none of P1, P2, P4 and C1–C3 ÷ valid answers | All runs |

Decision metrics use run 1 of each case, because a bank asks the model once per alert. Every rate has a 95%
Wilson interval. For metrics 3–6 the positive class is laundering (escalate). The false-negative and
false-positive rates are the core metrics: in AML a missed laundering case costs much more than an extra L2
review, and F1 weighs the two errors equally. Precision is measured on a 1:1 sample, so it is higher than it
would be in a real alert queue, where most alerts are false positives.

## Experiment plan

A bank can improve an LLM for AML investigation in four ways. Each is compared with the same baseline, on the
same cases (`cases_test2.json`) and with the same metrics (paired McNemar tests).

**Main model: Qwen 2.5 7B (Instruct).** It is open, so all four methods can be run on it (fine-tuning needs
open weights); it is small enough to run on a Mac. Every method runs through the same program and the same
Ollama model, so all of them share one baseline. **GPT-6 Luna** (OpenAI API) is a strong closed model for
reference; it cannot be fine-tuned.

**All Qwen models run through Ollama, including the fine-tuned one.** Do not run them through Hugging Face
or another backend: a different backend changes the precision and the outputs, and the results would no
longer be comparable with the baseline.

| # | Method | Compared with the baseline to show | Status |
|---|---|---|---|
| 0 | **Baseline:** instructions only (V0) | — | Frozen (p4); test runs next |
| 1 | **+ Harness** | What the harness adds without changing the model: V1, V2, V3 | Frozen (h2); test runs next |
| 2 | **+ ICL** | What two fixed examples add (one laundering, one normal, with correct answers) | Required |
| 3 | **+ RAG** | Whether examples chosen for each case (the two most similar labelled cases) beat fixed examples | Required |
| 4 | **AML fine-tuning (Qwen 2.5 7B)** | What training adds: a LoRA on Qwen 2.5 7B trained on 200–300 cases | Required |
| 5 | **Best combination:** best of 2–4 + Harness | Whether improving the model and the harness add up; needs only a new V1 run | Optional |

The 120 labelled HI-Small cases (D001–D020, E001–E100) may be used as ICL examples, as the RAG pool and as
training data.

## Round 1 results (prompt p3, 100 test cases from HI-Small, now `cases_dev2.json`)

Decisions on run 1 of each case:

| | False negatives | False positives | F1 | Accuracy |
|---|---|---|---|---|
| Rules only (RF1–RF7 except RF2) | 36% | 58% | 0.58 | 53% |
| Qwen 2.5 7B, V0 | 6% | 86% | 0.67 | 54% |
| GPT-6 Luna, V0 | 36% | 80% | 0.52 | 42% |
| GPT-6 Luna, V1 | 30% | 86% | 0.55 | 42% |
| GPT-6 Luna, V2 = V3 | 20% | 100% | 0.57 | 40% |
| One-feature rule: escalate if > 71% of counterparties appear once (threshold set on D cases) | 20% | 14% | 0.82 | 83% |

What we learned:

1. **Qwen escalates almost everything** (90 of 100 cases). Its decisions are no better than chance
   (precision 52% on a 50% sample).
2. **Luna's process is perfect but its judgment is not.** With the harness, 100% of its answers pass the
   checks, follow every rule and cite no invented transaction, yet its accuracy stays at 40–42%, below
   chance. On cases where RF2 is the only red flag it was right on only 12 of 39.
3. **Our own guidance misled the strong model.** p3 described "many counterparties, the customer's usual
   payment format" as ordinary trade. In this data that is exactly what laundering accounts look like: many
   one-off counterparties, large amounts, a single payment format. Luna followed the guidance and closed them.
4. **The signal is in the data.** Laundering accounts have mostly one-off counterparties (median 87% vs 25% in
   normal accounts; 1.5 vs 7.3 transactions per counterparty). A one-feature rule with a threshold set on 20
   development cases reaches 83% accuracy. This rule was found after looking at round 1, so it is a
   development finding; round 2 tests it on new data.
5. **Red flags that trigger an alert do not separate alerted cases.** RF2 is present in every alert by
   design, and RF1 pointed the wrong way. Round 2 drops them from the decision and adds RF8.

Development history (Qwen 2.5 7B, 6 D cases × 5 runs): fixing the explanation rule (p3) let the model close
some normal cases, and checking the decision rules in V1 (h2) raised rule compliance from 30% to 70%,
key-transaction recall to 0.95 and typology accuracy to 87%.

## Round 2 results: ICL and RAG (prompt p4, `cases_test2.json`)

Both run on `qwen2.5-7b-16k` (Qwen 2.5 7B with a 16k context, see Run), V0, one run per case. Reports:
`harness/results/qwen2.5-7b-16k_p4h2_{icl,rag}_test2_report.md`.

**ICL** (`--method icl`, `harness/examples.py`): two fixed worked examples before the case, D003 (laundering,
fan-out with one-off counterparties) and E007 (normal, repeat customer payments). Each example's answer is
built from the case's own facts and label, with a hand-written reason, and passes every check.

**RAG** (`--method rag`, `harness/rag.py`): for each case, the two most similar labelled dev cases. Similarity
is the Euclidean distance between z-scored features computed by the program, never the label: share of
one-off counterparties, transactions per counterparty, number of transactions, share of inflows, alert rules
R1–R3, and RF3, RF4, RF7, RF8. The pool is D001–D020 and E001–E100 without normal cases that have RF4 or RF7
(P1 forbids closing them, so they would be confusing examples) and without cases of more than 15 transactions
(so the prompt fits the 16k context). Reasons are written from a template; the evidence
in each example answer is cut to 5 transactions, because long evidence lists taught the model to cite every
transaction of a 143-transaction case and run out of output tokens.

| Test set, 100 cases | False negatives | False positives | F1 | Accuracy | Passed all checks | Rule compliance | Key-tx recall |
|---|---|---|---|---|---|---|---|
| Rules only | 2% | 28% | 0.87 | 85% | — | — | — |
| ICL, V0 | 32% | 22% | 0.72 | 73% | 25% | 60% | 0.82 |
| ICL, V1 (best method + harness) | 6% | 54% | 0.76 | 70% | 78% | 96% | 0.90 |
| RAG, V0 | 28% | 32% | 0.71 | 70% | 48% | 77% | 0.71 |
| Fine-tuned (`qwen2.5-7b-aml`), V0 | 70% | 14% | 0.42 | 58% | 31% | 80% | 0.83 |
| Fine-tuned (`qwen2.5-7b-aml`), V1 | 20% | 36% | 0.74 | 72% | 67% | 80% | 0.83 |
| Baseline (`qwen2.5-7b`), V0 | 34% | 44% | 0.63 | 61% | 8% | 65% | 0.64 |
| Baseline (`qwen2.5-7b`), V1 | 8% | 54% | 0.75 | 69% | 68% | 88% | 0.83 |

Decisions are run 1 of each case. The baseline's answer metrics are over its 5 runs per case. Fine-tuned
results are from `harness/results/ctx16k_out4096/`.

Paired with the baseline (V0, run 1), exact McNemar:

| Method | Only baseline right | Only method right | p |
|---|---|---|---|
| Baseline V1 | 12 | 20 | 0.215 |
| ICL V0 | 9 | 21 | **0.043** |
| ICL V1 | 13 | 22 | 0.175 |
| RAG V0 | 13 | 22 | 0.175 |
| Fine-tuned V0 | 21 | 18 | 0.749 |
| Fine-tuned V1 | 14 | 25 | 0.108 |

**ICL is the only method that beats the baseline significantly** (73% vs 61%). Worked examples also nearly
remove invented evidence: 29% of baseline answers cite a transaction that is not in the table, 0% with ICL and
1% with RAG. `python harness/compare.py` prints this table.

**Best method + harness (ICL V1) does not add up in accuracy** (70% vs 73% for ICL V0, p = 0.72). The harness
turns misses into false alarms (false negatives 32% → 6%, false positives 22% → 54%; 22 forced escalations,
17 of them laundering), the same pattern as baseline V1 and fine-tuned V1. It does give the best answers:
96% rule compliance, 78% passing every check, no invented evidence and the highest F1 of any LLM setup (0.76).

ICL compared with RAG:

1. **ICL and RAG are about equal.** Both right on 57 cases, both wrong on 14; ICL alone right on 16, RAG alone
   on 13 (McNemar p ≈ 0.71). They miss different cases.
2. **RAG trades misses for false alarms:** fewer false negatives (14 vs 16) but more false positives (16 vs 11).
   12 of the 16 cases only ICL got right are normal cases RAG escalated.
3. **RAG's answers follow the rules better** (passed all checks 48% vs 25%, rule compliance 77% vs 60%). ICL's
   most common problem was a typology on a closed case.
4. **RAG's key-transaction recall is lower** (0.71 vs 0.82), the cost of the 5-transaction evidence cap.
5. **No LLM setup beats "Rules only"** (85%) on this test set.
6. Examples are copied: in a RAG answer for E021 the model repeated an example's reason word for word,
   including a number (2.67 transactions per counterparty) that belongs to neither the case nor the examples.

On the development cases (E001–E100, each case never retrieves itself) RAG reached 63% accuracy with 48%
false positives.

## Next steps

| # | Task | Depends on | Output | Status |
|---|---|---|---|---|
| 1 | Fix the explanation rule (p3); V1 checks P1, P2, P4 (h2) | — | Prompt p3, harness h2 | Done (Dec 3) |
| 2 | Round 1: 100 test cases from HI-Small; Qwen 2.5 7B (V0) and GPT-6 Luna (V0–V3) | 1 | Round 1 results | Done (Dec 3) |
| 3 | Revise the red flags (p4: drop RF1, RF5, RF6; add RF8); build 100 new test cases from HI-Medium | 2 | Prompt p4, `cases_test2.json` | Done (Dec 3) |
| 4 | **Run baseline and harness (V0–V3) on `cases_test2.json`**: Qwen 2.5 7B (Ollama) and GPT-6 Luna (API); Qwen 2.5 14B if time allows | 3 | `<model>_p4h2_test2_report.md` | Next (Tracy) |
| 5 | Build 200–300 training cases (HI-Small cases, HI-Medium without the accounts in `test2_manifest.json`, or AI-generated), with correct answers | 3 | `cases_train.json`, `train.jsonl` | Next (Kerla) |
| 6 | Fine-tuning on Qwen 2.5 7B: train a LoRA, load it into Ollama as `qwen2.5-7b-aml` (see below), run it on `cases_test2.json` | 5 | Fine-tuned model results | Kerla |
| 7 | ICL on `qwen2.5-7b`: two fixed examples (one laundering, one normal) from the HI-Small cases; run on `cases_test2.json` | 3 | `qwen2.5-7b-16k_p4h2_icl_test2_report.md` | Done (Dec 6, Gloria) |
| 8 | RAG on `qwen2.5-7b`: for each case, add the two most similar labelled HI-Small cases; run on `cases_test2.json` | 3 | `qwen2.5-7b-16k_p4h2_rag_test2_report.md` | Done (Dec 7, Gloria) |
| 9 | Optional: best model-side method + harness (ICL + V1) | 6–8 | `qwen2.5-7b-16k_p4h2_icl_test2_report.md` (V1 column) | Done (Dec 7, Gloria) |
| 10 | Compare all methods with the baseline; prepare the presentation (December 9; slides by December 7 evening) | 4–8 | Slides | All |

The prompt (p4) and the harness (h2) must not change from now on.

## Known issues

- **False-positive floor in test2:** 7 normal cases have RF4 or RF7. P1 forbids closing them, so a model that
  follows the rules has a false-positive rate of at least 14%.
- Some differences between the classes come from how IBM generated the data (laundering accounts use only ACH
  and several currencies). We did not turn these into red flags; a fine-tuned model may still learn them.
- HI-Medium's normal activity runs to 2022-09-16 and HI-Small's to 2022-09-10, so M cases are longer than
  E cases (median 45 vs 28 transactions).
- V1's retry message names the red flag that is wrong, so part of V1's gain comes from the program's facts.
- RF4 can fire only because of the USD conversion (for example, euro amounts of 7,700–8,300).
- **Output limit:** until commit d28e10e, `llm.py` sent `max_completion_tokens`, which Ollama ignores, so the
  baseline and ICL runs had no output limit (some ICL answers were 2,000–2,500 tokens). Since then
  `max_tokens` is sent and enforced. `qwen2.5-7b-16k` and `qwen2.5-7b-aml` therefore set `max_tokens: 4096`
  in `config.py`; with the default 1,200, long answers are cut off and count as unreadable.

## Run

Install [Ollama](https://ollama.com) and pull the models first (`ollama pull qwen2.5:7b`, `ollama pull qwen2.5:14b`).
Every Qwen model, including the fine-tuned one, must run through Ollama.

**New Qwen runs use `qwen2.5-7b-16k`: Qwen 2.5 7B with an explicit 16,384-token context.** Ollama's default
context can be as small as 4,096 tokens, and a longer prompt is cut without any error (our longest prompts are
about 10,800 tokens, 13,600 with ICL examples). After pulling, create the variant once:

```bash
printf 'FROM qwen2.5:7b\nPARAMETER num_ctx 16384\n' > ~/Modelfile.qwen16k
ollama create qwen2.5-7b-16k -f ~/Modelfile.qwen16k
```

Then use `--model qwen2.5-7b-16k`. To check: during a run, `ollama ps` should show CONTEXT 16384. The round-2
baseline was run as `qwen2.5-7b` before this setting existed; its Ollama's default context was large enough
(largest input 12,844 tokens, no prompt cut), so it stays the baseline.

```bash
cd harness
pip install -r ../requirements.txt

# 1. Development cases: debug and make choices here; run as often as needed
python run.py --model qwen2.5-7b --version V0 --ids D003,D005,D007,D012,D013,D018   # 6 cases, or leave out --ids for all 20
python run.py --model qwen2.5-7b --version V1 --ids D003,D005,D007,D012,D013,D018
python report.py --model qwen2.5-7b --ids D003,D005,D007,D012,D013,D018
python show.py --model qwen2.5-7b --id D005                          # one case: facts next to every answer
python run.py --model qwen2.5-7b --version V0 --cases cases_dev2.json --runs 1   # the 100 E cases, also development

# 2. Test cases (round 2): only once the method is final; the numbers we report
python run.py --model qwen2.5-7b --version V0 --cases cases_test2.json
python run.py --model qwen2.5-7b --version V1 --cases cases_test2.json
python report.py --model qwen2.5-7b --cases cases_test2.json
python show.py --model qwen2.5-7b --id M001 --cases cases_test2.json

# 3. ICL and RAG: --method icl or rag; results go to <model>_p4h2_<method>.db, separate from the baseline
python run.py --model qwen2.5-7b-16k --version V0 --method rag --cases cases_test2.json --runs 1
python report.py --model qwen2.5-7b-16k --method rag --cases cases_test2.json
python show.py --model qwen2.5-7b-16k --method rag --id M001 --cases cases_test2.json
```

Qwen 2.5 7B (`qwen2.5-7b`) is the main model: the baseline for ICL and RAG. Fine-tuning runs `qwen2.5-7b-aml`
with the same commands. For another model, change `--model` (names in the table below). Luna also needs
`export OPENAI_API_KEY=...` in the terminal first; never put the key in code.

**If time is short, run once first and fill in later.** The decision metrics use only run 1, so
`--runs 1` gives FNR, FPR, F1 and the McNemar tests in a fifth of the time. Running the same command later with
`--runs 5` adds runs 2–5 (for pass^5 and V2/V3) and skips what is already done. On a Mac with an Apple chip,
Qwen 2.5 7B takes about 10–20 seconds per call.

`--cases` defaults to `cases_dev.json`. All runs of one model share one results database, but `report.py`
reads only the cases in the file given by `--cases` and names its output after it
(`qwen2.5-7b_p4h2_dev_report.md`, `qwen2.5-7b_p4h2_test2_report.md`), so they do not mix.

Every case file needs the RF8 facts. The files in this repo already have them; for a new case file run
`python add_rf8.py <file>` once.

| Model name | Model | Where it runs |
|---|---|---|
| `qwen2.5-7b` | **Qwen 2.5 7B Instruct (main model)** | Ollama on a Mac (`ollama pull qwen2.5:7b`), 4-bit |
| `qwen2.5-7b-16k` | Qwen 2.5 7B Instruct with a 16,384-token context (**use for new runs**) | Ollama, after creating the variant (see above) |
| `qwen2.5-7b-aml` | Qwen 2.5 7B Instruct + our AML LoRA | Ollama, after the LoRA is loaded (see below) |
| `qwen2.5-14b` | Qwen 2.5 14B | Ollama on a Mac (`ollama pull qwen2.5:14b`) |
| `gpt-6-luna` | GPT-6 Luna (reasoning model; no temperature; reasoning effort low) | OpenAI API |

FinGPT has no LoRA for Qwen 2.5 (its only Qwen LoRA is on the first-generation Qwen-7B), so we did not include it.

**Fine-tuning deliverables.** The AML model was trained with 4-bit QLoRA on 240 AI-authored
synthetic cases. `harness/finetune.py export` merges the adapter into the original BF16 base,
converts and quantizes it to GGUF, and imports `qwen2.5-7b-aml` into Ollama with a 16k context.
The generated AML Modelfile explicitly includes `PARAMETER num_ctx 16384`, matching the
context setting of the `qwen2.5-7b-16k` variant above.
See [FINETUNING.md](FINETUNING.md) for the recorded settings, reproduction commands and final
test2 results. Final evaluation used one run per case for both V0 and V1.

Settings are in `harness/config.py`: 5 runs, 2 retries, temperature 0.7 where the model accepts it.
Every answer is saved to `harness/results/<model>_<prompt><harness>.db` (for example `qwen2.5-7b_p4h2.db`) at
once, so a stopped run continues where it left off. `PROMPT_VERSION` (p4) and `HARNESS_VERSION` (h2) are
frozen; changing either starts a new results file. Round 1 results are in the `_p3h2` files (reports named
`_p3h2_test_report.md`, from before the file was renamed).
