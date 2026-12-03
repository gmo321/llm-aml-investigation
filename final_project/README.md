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

## Status (December 3)

- 20 development cases (D001–D020) and **100 test cases (E001–E100)** built from IBM HI-Small.
- V0–V3 harness, checks, storage and metrics working.
- Pilot on 6 development cases × 5 runs with **GPT-6 Luna** (OpenAI API) and **Qwen 2.5 7B** (run locally with Ollama).
- December 3: the explanation rule was fixed (prompt **p3**) and V1 now also checks the decision rules (harness **h2**). **Prompt and harness are frozen** for the test runs.
- December 3: the main model is **Qwen 2.5 7B** (it replaces the first-generation Qwen-7B).
- Next: run the models on the test cases; ICL, RAG and fine-tuning (see Next steps).

## Folders

| Folder | Contents |
|---|---|
| `harness/` | V0–V3, checks, storage, metrics, case viewer; `cases_dev.json` = the 20 development cases; `cases_test.json` = the 100 test cases |
| `results/` | Our November pilot reports (prompt p2: `<model>_report.md`, `<model>_decisions.csv`; `ollama7b` there = Qwen 2.5 7B, now called `qwen2.5-7b`). New runs write to `harness/results/` instead |

## Data

Source: IBM AML dataset, HI-Small (Altman et al., 2023): 5,078,344 transactions, 5,177 labelled laundering,
370 laundering attempts in the Patterns file.

How the cases were built (the case-building code is not in this repo):

| Step | Rule |
|---|---|
| Period | The same for every case: 2022-09-01 to 2022-09-20 (all of HI-Small). Alert time = end of the period |
| Laundering cases | FAN-IN, FAN-OUT and GATHER-SCATTER attempts only; no Bitcoin; at least 3 counterparties; at least 10,000 USD; every transaction inside the period; centre account used once |
| False positives | Accounts with no laundering transaction at all that still trigger an alert rule, matched in length to the laundering cases |
| Size | All of the account's transactions in the period, nothing cut; accounts with more than 150 are not used |
| Amounts | Converted to USD with fixed rates found in the data's own cross-currency transactions; original amount kept |
| KYC | Entity type from the accounts file; industry, opening date, expected volumes and notes drawn by one rule for every case, so the profile says nothing about the label |
| Labels (hidden from the model) | Laundering if any transaction is labelled laundering; key transactions = the labelled ones; typology from the Patterns file |
| Development set | 20 cases: 10 laundering (3 fan-in, 3 fan-out, 4 gather-scatter), 10 false positives |
| Test set | 100 cases: 50 laundering (17 fan-in, 17 fan-out, 16 gather-scatter), 50 false positives; no account shared with the development set; both classes have the same number of transactions per case (4 to 144, median 28) |

**Use the test set only for the final evaluation.** Choose prompts, ICL examples and training settings on the
development cases or the training data.

Alert rules: **R1** fan-in (≥ 3 senders, ≥ 10,000 USD), **R2** fan-out (≥ 3 receivers, ≥ 10,000 USD),
**R3** rapid movement (≥ 80% of ≥ 10,000 USD inflow sent out within 48 hours).

## Red flags and rules

The program decides whether a red flag is **present**; the model decides whether it is **explained**, by the
customer's profile or by the normal business of its industry (prompt p3).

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
| V1 | Adds program-computed statistics to the input; checks format, cited IDs, red-flag facts, C1–C3, and whether the decision follows the model's own red flags (P1, P2, P4); a failed answer is sent back up to 2 times, then escalated | Yes, 5 runs per case |
| V2 | Strict voting over V1's 5 runs: close only if all 5 close | No |
| V3 | V2, then a close becomes escalate if any run breaks P1, P2 or P4 (a final safety net; since h2 it rarely fires) | No |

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
| 10 | pass^5 | Cases where all 5 runs decide correctly ÷ all cases | Cases with 5 runs |
| 11 | fail^5 | Cases where all 5 runs decide wrongly ÷ all cases | Cases with 5 runs |
| 12 | Typology accuracy | Valid answers whose typology matches the IBM pattern ÷ valid answers | All runs, laundering cases |
| 13 | Rule compliance rate | Answers that break none of P1, P2, P4 and C1–C3 ÷ valid answers | All runs |

Every rate has a 95% Wilson interval. For metrics 3–6 the positive class is laundering (escalate).
The false-negative and false-positive rates are the core metrics: in AML a missed laundering case costs
much more than an extra L2 review, and F1 weighs the two errors equally. Precision is measured on a 1:1
sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

## Experiment plan

A bank can improve an LLM for AML investigation in four ways. Each is compared with the same baseline, on the
same cases and with the same metrics (paired McNemar tests).

**Main model: Qwen 2.5 7B (Instruct).** It is open, so all four methods can be run on it (fine-tuning needs
open weights); it is small enough to run on a Mac; and it is the model we tested on the development cases.
Every method runs through the same program and the same Ollama model, so all of them share one baseline.

**All Qwen models run through Ollama, including the fine-tuned one.** Do not run them through Hugging Face
or another backend: a different backend changes the precision and the outputs, and the results would no
longer be comparable with the baseline.

| # | Method | Compared with the baseline to show | Status |
|---|---|---|---|
| 0 | **Baseline:** instructions only (V0) | — | Frozen; test runs next |
| 1 | **+ Harness** | What the harness adds without changing the model: V1 (statistics, checks with retry), V2 (strict voting), V3 (rule enforcement) | Frozen; test runs next |
| 2 | **+ ICL** | What two fixed examples add (one laundering, one normal, with correct answers) | Required |
| 3 | **+ RAG** | Whether examples chosen for each case (the two most similar labelled cases) beat fixed examples | Required |
| 4 | **AML fine-tuning (Qwen 2.5 7B)** | What training adds: a LoRA on Qwen 2.5 7B trained on 200–300 cases | Required |
| 5 | **Best combination:** best of 2–4 + Harness | Whether improving the model and the harness add up; needs only a new V1 run | Optional |

## Development results (6 cases × 5 runs; far too few for conclusions)

Qwen 2.5 7B on D003, D005, D007, D012, D013, D018 (3 laundering, 3 normal), with each prompt and harness version:

| | p2 (November) | p3 | p3 + h2 (frozen) |
|---|---|---|---|
| Missed laundering, V0 / V1 / V2 / V3 | 1/3, 2/3, 0/3, 0/3 | 0/3, 1/3, 0/3, 0/3 | 0/3, 1/3, 0/3, 0/3 |
| False positives, V0 / V1 / V2 / V3 | 3/3, 2/3, 2/3, 3/3 | 3/3, 1/3, 2/3, 3/3 | 3/3, 3/3, 3/3, 3/3 |
| Final answers passing all checks, V0 → V1 | 13% → 57% | 10% → 67% | 20% → 53% |
| Rule compliance, V1 | — | 30% | 70% |
| Key-transaction recall, V1 | 0.72 | 0.80 | 0.95 |
| Typology accuracy, V1 | — | 47% | 87% |

GPT-6 Luna (p2 only): all answers passed the checks in V0 and V1; key-transaction recall 1.00; 3/3 false
positives in every version.

What we see so far:

1. **The harness makes answers reliable.** With h2, rule compliance rose from 30% to 70%, key-transaction
   recall to 0.95 and typology accuracy to 87%, and every decision follows the model's own red flags.
2. **The harness cannot make the model judge better.** In p3, Qwen closed some normal cases while writing
   that RF2 was not explained. Once h2 made it follow its own analysis, it escalated every normal case.
   The model cannot tell ordinary business with many counterparties from layering.
3. **So the model itself must improve.** That is the job of ICL, RAG and fine-tuning: lower the
   false-positive rate without raising the false-negative rate.

## Next steps

| # | Task | Depends on | Output | Status |
|---|---|---|---|---|
| 1 | Fix the explanation rule (P4): a red flag may be explained by the normal business of the industry as well as the KYC profile; prompt version p3 | — | New system message | Done (Dec 3) |
| 2 | Re-run the development cases; V1 also checks P1, P2, P4 (harness h2); freeze prompt and harness | 1 | Development results | Done (Dec 3), Qwen 2.5 7B on 6 cases |
| 3 | Build the 100 test cases (50 laundering, 50 false positives) from HI-Small | 2 | `cases_test.json` | Done (Dec 3) |
| 4 | **Run baseline and harness (V0–V3) on the test cases**, locally on a Mac: Qwen 2.5 7B and Qwen 2.5 14B (Ollama), GPT-6 Luna (API) | 3 | `<model>_p3h2_test_report.md` per model | Next |
| 5 | Build 200–300 training cases (IBM HI-Medium or AI-generated), with correct answers, no account shared with the test set | 1 | `cases_train.json`, `train.jsonl` | Next |
| 6 | Fine-tuning on Qwen 2.5 7B: train a LoRA on the training cases, load it into Ollama as `qwen2.5-7b-aml` (see below), run it on the test cases | 5 | Fine-tuned model results | |
| 7 | ICL on Qwen 2.5 7B (`qwen2.5-7b`): add two fixed examples (one laundering, one normal) to every case; run on the test cases | 4 | ICL results | |
| 8 | RAG on Qwen 2.5 7B (`qwen2.5-7b`): build a pool of labelled cases outside the test set; for each case, add the two most similar cases; run on the test cases | 4 | RAG results | |
| 9 | Optional: best model-side method + harness | 6–8 | Combined results | |
| 10 | Compare all methods with the baseline; prepare the presentation (December 7) | 4–8 | Slides | |

Steps 4 and 5 can run at the same time. The prompt and the harness must not change from now on.

## Known issues

- **Fixed in p3:** P4 let a case close only if each red flag was explained by the KYC profile, but the
  profile has nothing that can explain many counterparties (RF2), so a model that followed the rules could
  never close.
- **False-positive floor in the test set:** 5 normal test cases have RF4 or RF7 (E005, E020, E044, E085,
  E087). P1 forbids closing them, so a model that follows the rules has a false-positive rate of at least 10%.
- **In the test set RF1 is more common in normal cases (24) than in laundering cases (14)**, so it does not
  separate the two; RF3 does (24 vs 7).
- With h2, 2 of 30 V1 answers cited a transaction ID that does not exist, possibly while trying to pass a retry.
- V1's retry message names the red flag that is wrong, so part of V1's gain comes from the program's facts.
- pass^5 and fail^5 should be split by class; rule compliance should also be reported for closes only.
- RF4 can fire only because of the USD conversion (for example, euro amounts of 7,700–8,300).
- HI-Small's normal activity stops on 2022-09-10; later transactions are mostly laundering.

## Run

Install [Ollama](https://ollama.com) and pull the models first (`ollama pull qwen2.5:7b`, `ollama pull qwen2.5:14b`).
Every Qwen model, including the fine-tuned one, must run through Ollama.

```bash
cd harness
pip install -r ../requirements.txt

# 1. Development cases: debug and make choices here; run as often as needed
python run.py --model qwen2.5-7b --version V0 --ids D003,D005,D007,D012,D013,D018   # 6 cases, or leave out --ids for all 20
python run.py --model qwen2.5-7b --version V1 --ids D003,D005,D007,D012,D013,D018
python report.py --model qwen2.5-7b --ids D003,D005,D007,D012,D013,D018
python show.py --model qwen2.5-7b --id D005                          # one case: facts next to every answer

# 2. Test cases: only once the method is final; the numbers we report
python run.py --model qwen2.5-7b --version V0 --cases cases_test.json
python run.py --model qwen2.5-7b --version V1 --cases cases_test.json
python report.py --model qwen2.5-7b --cases cases_test.json
python show.py --model qwen2.5-7b --id E001 --cases cases_test.json
```

Qwen 2.5 7B (`qwen2.5-7b`) is the main model: the baseline for ICL and RAG. Fine-tuning runs `qwen2.5-7b-aml` with the same commands. For another model, change `--model`
(names in the table below). Luna also needs `export OPENAI_API_KEY=...` in the terminal first; never put the
key in code.

`--cases` defaults to `cases_dev.json`. Development and test runs of the same model share one results
database, but `report.py` reads only the cases in the file given by `--cases` and names its output after
it (`qwen2.5-7b_p3h2_dev_report.md`, `qwen2.5-7b_p3h2_test_report.md`), so the two do not mix.

| Model name | Model | Where it runs |
|---|---|---|
| `qwen2.5-7b` | **Qwen 2.5 7B Instruct (main model)** | Ollama on a Mac (`ollama pull qwen2.5:7b`), 4-bit |
| `qwen2.5-7b-aml` | Qwen 2.5 7B Instruct + our AML LoRA | Ollama, after the LoRA is loaded (see below) |
| `qwen2.5-14b` | Qwen 2.5 14B | Ollama on a Mac (`ollama pull qwen2.5:14b`) |
| `gpt-6-luna` | GPT-6 Luna (reasoning model; no temperature; reasoning effort low) | OpenAI API |

**Loading the fine-tuned LoRA into Ollama.** Train the LoRA on `Qwen/Qwen2.5-7B-Instruct`, preferably without
4-bit quantization (plain LoRA rather than QLoRA). Ollama cannot read a Qwen LoRA in Safetensors format
directly, so convert it to GGUF with llama.cpp, then create the model:

```bash
python llama.cpp/convert_lora_to_gguf.py <lora folder> --outfile aml-lora.gguf
printf 'FROM qwen2.5:7b\nADAPTER ./aml-lora.gguf\n' > Modelfile
ollama create qwen2.5-7b-aml -f Modelfile
```

The base in `FROM` must be the same model the LoRA was trained on (Qwen 2.5 7B Instruct).

Settings are in `harness/config.py`: 5 runs, 2 retries, temperature 0.7 where the model accepts it.
Every answer is saved to `harness/results/<model>_<prompt><harness>.db` (for example `luna_p3h2.db`) at once,
so a stopped run continues where it left off; the report and decisions files are written to the same folder.
`PROMPT_VERSION` (p3) and `HARNESS_VERSION` (h2) are frozen; changing either starts a new results file.
