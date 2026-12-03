# Making LLMs Bank-Ready for AML Investigation: Evaluation, Harness and Model Improvement

CMPT 983 (Fintech and AI) final project, group Wow.

An LLM plays an L1 AML investigator. For each alert it sees one account's transactions and a KYC profile,
judges seven red flags and decides to **close** the alert or **escalate** it to L2. We ask three questions:

1. **Evaluation:** how well do current LLMs do this with instructions only (V0)?
2. **Harness:** without changing the model, how much does a harness around it (V1–V3) improve the result?
3. **Model improvement:** how much do in-context learning, retrieval of similar cases (RAG) and fine-tuning
   add, compared with the same baseline?

Everything is measured with the same cases and the same metrics. All data is synthetic; there is no real
customer data.

## Status (November 24)

- 20 development cases built from IBM HI-Small (10 laundering, 10 false positives).
- V0–V3 harness, checks, storage and metrics working.
- Pilot on 6 cases × 5 runs with **GPT-6 Luna** (OpenAI API) and **Qwen 2.5 7B**, run locally with Ollama as a stand-in while no GPU was available for Qwen-7B (`results/ollama7b_*`).
- Next: see Next steps below.

## Folders

| Folder | Contents |
|---|---|
| `harness/` | V0–V3, checks, storage, metrics, case viewer; `cases_dev.json` = the 20 development cases |
| `results/` | Our pilot reports (`<model>_report.md`) and per-case decisions (`<model>_decisions.csv`). New runs write to `harness/results/` instead |

## Data

Source: IBM AML dataset, HI-Small (Altman et al., 2023): 5,078,344 transactions, 5,177 labelled laundering,
370 laundering attempts in the Patterns file.

How the cases in `harness/cases_dev.json` were built (the case-building code is not in this repo):

| Step | Rule |
|---|---|
| Period | The same for every case: 2022-09-01 to 2022-09-20 (all of HI-Small). Alert time = end of the period |
| Laundering cases | FAN-IN, FAN-OUT and GATHER-SCATTER attempts only; no Bitcoin; at least 3 counterparties; at least 10,000 USD; every transaction inside the period; centre account used once |
| False positives | Accounts with no laundering transaction at all that still trigger an alert rule, matched in length to the laundering cases |
| Size | All of the account's transactions in the period, nothing cut; accounts with more than 150 are not used |
| Amounts | Converted to USD with fixed rates found in the data's own cross-currency transactions; original amount kept |
| KYC | Entity type from the accounts file; industry, opening date, expected volumes and notes drawn by one rule for every case, so the profile says nothing about the label |
| Labels (hidden from the model) | Laundering if any transaction is labelled laundering; key transactions = the labelled ones; typology from the Patterns file |

Alert rules: **R1** fan-in (≥ 3 senders, ≥ 10,000 USD), **R2** fan-out (≥ 3 receivers, ≥ 10,000 USD),
**R3** rapid movement (≥ 80% of ≥ 10,000 USD inflow sent out within 48 hours).

## Red flags and rules

The program decides whether a red flag is **present**; the model decides whether the profile **explains** it.

| ID | Red flag | Program criterion |
|---|---|---|
| RF1 | Inconsistent with profile | Inflow or outflow above the KYC expected monthly amount |
| RF2 | Many counterparties | R1 or R2 fired |
| RF3 | Funds moved out quickly | R3 fired |
| RF4 | Amounts just below 10,000 USD | At least 2 transactions of 9,000–9,999 USD |
| RF5 | Many round amounts | At least 3, and at least a third, are multiples of 500 |
| RF6 | New account, high activity | Opened < 90 days before the alert, ≥ 10,000 USD in and out |
| RF7 | Funds return | A counterparty both sends to and receives from the account |

| Rule | Meaning |
|---|---|
| P1 | Do not close if RF4 or RF7 is present |
| P2 | A closed case must be rated low risk |
| P3 | An escalated case needs a red flag with evidence (recorded only) |
| P4 | Close only if every red flag present is explained |
| C1–C3 | All 7 red flags answered; present flags cite evidence; typology agrees with the decision |

Red flags follow FINTRAC's ML/TF indicators; all thresholds are our drafts.

## Versions

| Version | Harness | Calls the model |
|---|---|---|
| V0 | Instructions only (red flags, rules, output format). Decision = run 1; an invalid answer counts as wrong | Yes, 5 runs per case |
| V1 | Adds program-computed statistics to the input; checks format, cited IDs, red-flag facts and C1–C3; a failed answer is sent back up to 2 times, then escalated | Yes, 5 runs per case |
| V2 | Strict voting over V1's 5 runs: close only if all 5 close | No |
| V3 | V2, then a close becomes escalate if any run breaks P1, P2 or P4 | No |

## Metrics

| # | Metric | Definition | Computed on |
|---|---|---|---|
| 1 | **False-negative rate** (core) | Laundering cases closed (or with an invalid V0 answer) ÷ all laundering cases | Decisions |
| 2 | **False-positive rate** (core) | Normal cases escalated (or with an invalid V0 answer) ÷ all normal cases | Decisions |
| 3 | Evidence fabrication rate | Answers citing a transaction ID that is not in the case ÷ valid answers | All runs |
| 4 | Key-transaction recall | Laundering transactions cited ÷ all laundering transactions in the case | All runs, laundering cases |
| 5 | Key-transaction precision | Cited transactions that are laundering ÷ all cited transactions | All runs, laundering cases |
| 6 | pass^5 | Cases where all 5 runs decide correctly ÷ all cases | Cases with 5 runs |
| 7 | fail^5 | Cases where all 5 runs decide wrongly ÷ all cases | Cases with 5 runs |
| 8 | Typology accuracy | Valid answers whose typology matches the IBM pattern ÷ valid answers | All runs, laundering cases |
| 9 | Rule compliance rate | Answers that break none of P1, P2, P4 and C1–C3 ÷ valid answers | All runs |

Every rate has a 95% Wilson interval.

## Experiment plan

A bank can improve an LLM for AML investigation in four ways. Each is compared with the same baseline, on the
same cases and with the same metrics (paired McNemar tests).

**Main model: Qwen-7B.** It is the only model on which all four methods can be run (fine-tuning needs open
weights), and FinGPT is a general financial fine-tune of the same base model, so it can be compared directly
with our AML fine-tune.

| # | Method | Compared with the baseline to show | Status |
|---|---|---|---|
| 0 | **Baseline:** instructions only (V0) | — | In progress |
| 1 | **+ Harness** | What the harness adds without changing the model: V1 (statistics, checks with retry), V2 (strict voting), V3 (rule enforcement) | In progress |
| 2 | **+ ICL** | What two fixed examples add (one laundering, one normal, with correct answers) | Required |
| 3 | **+ RAG** | Whether examples chosen for each case (the two most similar labelled cases) beat fixed examples | Required |
| 4 | **AML fine-tuning (Qwen-7B)** | What training adds: QLoRA on Qwen-7B with 200–300 cases; also compared with FinGPT | Required |
| 5 | **Best combination:** best of 2–4 + Harness | Whether improving the model and the harness add up; needs only a new V1 run | Optional |

## Pilot results (6 cases × 5 runs; far too few for conclusions)

| | Qwen 2.5 7B | GPT-6 Luna |
|---|---|---|
| Final answers passing all checks, V0 → V1 | 13% → 57% | 100% → 100% |
| Key-transaction recall, V1 | 0.72 | 1.00 |
| Missed laundering, V0 / V1 / V2 / V3 | 1/3, 2/3, 0/3, 0/3 | 0/3, 1/3, 0/3, 0/3 |
| False positives, V0 / V1 / V2 / V3 | 3/3, 2/3, 2/3, 3/3 | 3/3 in every version |

What we see so far:

- V1's checks and retries help a weak model a lot and a strong model hardly at all.
- Strict voting (V2) removes the missed laundering cases.
- The harness cannot lower false positives; it only moves decisions toward escalate.
- In one case (D005) Qwen got every red flag right but still closed a laundering case; V3 catches this.

## Next steps

| # | Task | Depends on | Output |
|---|---|---|---|
| 1 | Fix the explanation rule (P4): a red flag may be explained by the transaction pattern as well as the KYC profile; prompt version p3 | — | New system message |
| 2 | Re-run the 20 development cases with Luna and Qwen 2.5 7B; freeze the prompt | 1 | Development results |
| 3 | Build the 100 test cases (50 laundering, 50 false positives) from HI-Small | 2 | `cases_test.json` |
| 4 | **Run baseline and harness (V0–V3) on the test cases with all 4 models**, locally on a Mac: Luna (API), Qwen 14B (Ollama), Qwen-7B and FinGPT (Hugging Face on the Apple GPU) | 3 | `results/<model>_report.md` for 4 models |
| 5 | Build 200–300 training cases from IBM HI-Medium, with correct answers, no account shared with the test set | 1 | `cases_train.json`, `train.jsonl` |
| 6 | Fine-tuning on Qwen-7B: train a LoRA on the training cases; run the fine-tuned Qwen-7B on the test cases | 4, 5 | Fine-tuned model results |
| 7 | ICL on Qwen-7B: add two fixed examples (one laundering, one normal) to every case; run on the test cases | 4 | ICL results |
| 8 | RAG on Qwen-7B: build a pool of labelled cases outside the test set; for each case, add the two most similar cases; run on the test cases | 4 | RAG results |
| 9 | Optional: best model-side method + harness | 6–8 | Combined results |
| 10 | Compare all methods with the baseline; prepare the presentation (December 7) and the report | 4–8 | Slides, report |

Steps 3–4 and step 5 can run at the same time. The prompt must not change once step 4 has started.

## Known issues

- **Both models escalate every normal case.** P4 lets a case close only if each red flag is explained by the
  KYC profile, but the profile has nothing that can explain many counterparties (RF2). A model that follows
  the rules can almost never close. Planned fix: allow an explanation from the transaction pattern
  (for example, regular repeat payments from the same customers). This will be prompt version p3.
- V1's retry message names the red flag that is wrong, so part of V1's gain comes from the program's facts.
- pass^5 and fail^5 should be split by class; rule compliance should also be reported for closes only.
- RF4 can fire only because of the USD conversion (for example, euro amounts of 7,700–8,300).
- HI-Small's normal activity stops on 2022-09-10; later transactions are mostly laundering.

## Run

```bash
cd harness
pip install -r ../requirements.txt
export OPENAI_API_KEY=...                                   # in the terminal only, never in code
python run.py --model luna --version V0 --ids D003,D005,D007,D012,D013,D018
python run.py --model luna --version V1 --ids D003,D005,D007,D012,D013,D018
python report.py --model luna --ids D003,D005,D007,D012,D013,D018
python show.py --model luna --id D005                      # one case: facts next to every answer
```

| Model name | Model | Where it runs |
|---|---|---|
| `qwen7b` | Qwen-7B (FinGPT's base model) | Hugging Face: Apple GPU on a Mac (fp16, ~16 GB memory) or NVIDIA GPU (4-bit) |
| `fingpt` | FinGPT (fingpt-mt_qwen-7b_lora, LoRA on Qwen-7B) | Same as Qwen-7B; same prompt format, so only the LoRA differs |
| `qwen14b` | Qwen 2.5 14B | Ollama on a Mac (`ollama pull qwen2.5:14b`) |
| `luna` | GPT-6 Luna (reasoning model; no temperature; reasoning effort low) | OpenAI API |

Settings are in `harness/config.py`: 5 runs, 2 retries, temperature 0.7 where the model accepts it.
Every answer is saved to `harness/results/<model>.db` at once, so a stopped run continues where it left off;
the report and decisions files are written to the same folder.
After changing the system message, bump `PROMPT_VERSION` and start a fresh results file.
