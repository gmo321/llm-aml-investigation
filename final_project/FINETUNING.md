# AML fine-tuning

This submission contains the AML fine-tuning experiment. The frozen p4 prompt and h2
verification rules were reused. Final test2 evaluation used the already trained adapter;
the final test results were not used to select another checkpoint or retrain the model.

## Files

- `training_data/train.jsonl`: the exact 240 training conversations, with assistant answers.
- `training_data/cases_train.json`: the corresponding cases, labels and transaction facts.
- `training_data/manifest.json`: authorship, checksums, validation and limitations.
- `harness/prepare_training.py`: data preparation and transaction-fact auditing utilities.
  Its optional synthetic builder creates a different dataset; do not run it over the
  submitted data when reproducing this experiment. Use the committed JSONL directly.
- `harness/finetune.py` and `requirements-finetune.txt`: training and export code/dependencies.
- `harness/results/ctx16k_out4096/qwen2.5-7b-aml_run_metadata.json`: recorded run settings,
  training package versions, final training step, export hash and evaluation settings.
- The same results folder contains the final `test2_report.md` and `test2_decisions.csv`.
  Raw SQLite responses and model weights remain local and are excluded from Git.

## Recorded experiment

The dataset has 120 laundering and 120 normal cases. It contains AI-authored synthetic
scenarios, not expert annotations or natural bank records. Its provenance and validation
limitations are recorded in the manifest; there is no claim that the base model never saw
similar data during pretraining. The JSONL SHA-256 is
`458130a42dd9e2fac1527610ac0ebd10d5d6eba6c677dcf78d21502189c20a3a`.
`.gitattributes` preserves the submitted training files byte-for-byte, including line
endings, so their recorded hashes survive a checkout. Raw hashes of shared source/test
files in metadata describe the original Windows checkout and can differ on platforms
that normalize text line endings; this does not change the parsed case contents.

The base is `Qwen/Qwen2.5-7B-Instruct`, revision
`a09a35458c702b33eeacc393d103063234e8bc28`. Training used 4-bit QLoRA,
2 epochs, rank 8, alpha 16, dropout 0.05, q/k/v/o projections, micro-batch size 1,
gradient accumulation 8, learning rate 0.0001, seed 983 and max length 9728.
Loss covers assistant completions only; training samples are not truncated.
Training finished after 60 optimizer steps. The final logged batch loss is a training
diagnostic, not a validation score or evidence of classification improvement.

Export merged the adapter into the original BF16 weights on CPU, then produced a
Q4_K_M GGUF and reused the baseline Ollama chat template. The evaluated model had
`num_ctx 16384`; subsequent exports now set that parameter explicitly.
Evaluation used temperature 0.7, a 4096-token output cap via Ollama's `max_tokens`,
and `--runs 1`. V1 allows at most two corrective retries and can force escalation.
The shared default output budget remains unchanged; the 4096 limit is scoped to the
AML model. Comparisons need the baseline's actual context/output settings recorded too.

## Reproduce training and export

Run from `harness/` in a CUDA-enabled training environment. Install a compatible CUDA
PyTorch build separately, then `python -m pip install -r ../requirements-finetune.txt`.
The recorded training package versions are in the metadata file. llama.cpp conversion
dependencies can change Transformers versions; the recorded export environment is
also listed in metadata. Save model caches and weights outside the repository.

```powershell
python finetune.py inspect --work-dir D:\CMPT983_models --max-length 9728
python finetune.py download --work-dir D:\CMPT983_models
python finetune.py train --work-dir D:\CMPT983_models --run aml_ai_v1 --max-length 9728 --epochs 2 --rank 8 --accumulation 8 --lr 0.0001 --seed 983
python finetune.py export --work-dir D:\CMPT983_models --run aml_ai_v1 --llama-cpp <llama.cpp-directory> --quantizer <llama-quantize.exe>
```

The export also requires Ollama running and the `qwen2.5:7b` baseline installed, since
its chat template is reused. Supply `--ollama <ollama.exe>` if Ollama is not on PATH.
The original completed run should not be overwritten. Use a new run name if independently
reproducing training; metadata records the original base revision and input checksum.

## Final evaluation and results

These commands document the completed final run; rerunning with the original local database
skips completed calls. A fresh checkout has no raw database and will perform new calls, whose
stochastic outputs may differ. Do not tune against test2 or replace the reported results
with the best of repeated test runs.

```powershell
$env:CMPT983_RESULTS_DIR = "results/ctx16k_out4096"
python run.py --model qwen2.5-7b-aml --version V0 --cases cases_test2.json --runs 1
python run.py --model qwen2.5-7b-aml --version V1 --cases cases_test2.json --runs 1
python report.py --model qwen2.5-7b-aml --cases cases_test2.json
```

| Metric | AML V0 | AML V1 |
|---|---:|---:|
| Accuracy | 58% | 72% |
| Laundering recall | 30% | 80% |
| False-positive rate | 14% | 36% |
| F1 | 0.42 | 0.74 |
| Passed all checks | 31% | 67% |
| Invalid cited transaction IDs | 0% | 0% |

V1 forced 33 cases to escalate after failed checks: 22 laundering and 11 normal cases.
Its recall includes this fallback, not just model decisions. Three V1 final responses
did not contain a valid decision object. A parseable nested JSON fragment does not mean
the complete required answer was valid, even though the current report's Readable JSON
metric accepts such fragments. No response reached the 4096-token output cap.

V1 improved recall at the cost of more false positives. The rules-only reference reached
85% accuracy and F1 0.87; it is not an untrained-Qwen baseline. No matching untrained-Qwen
test2 run is included here, so these results do not establish a fine-tuning improvement.
The local development comparison used 20 cases, one run per case, 16k context and a
4096-token output cap for both models. It also did not show a classification improvement:

| Development metric | Base V0 | AML V0 | Base V1 | AML V1 |
|---|---:|---:|---:|---:|
| Accuracy | 60% | 50% | 70% | 55% |
| Laundering recall | 80% | 40% | 100% | 60% |
| F1 | 0.67 | 0.44 | 0.77 | 0.57 |

One run per case does not provide pass^5, fail^5, V2 or V3 results.
