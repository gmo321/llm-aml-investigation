# Results: qwen2.5-7b-16k rag on cases_dev2.json (100 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/50 = 2% [0%, 10%] | 13/50 = 26% [16%, 40%] | n/a | n/a | n/a |
| False-positive rate | 18/50 = 36% [24%, 50%] | 24/50 = 48% [35%, 61%] | n/a | n/a | n/a |
| Precision | 49/67 = 73% [61%, 82%] | 37/61 = 61% [48%, 72%] | n/a | n/a | n/a |
| Recall | 49/50 = 98% [90%, 100%] | 37/50 = 74% [60%, 84%] | n/a | n/a | n/a |
| F1 | 0.84 | 0.67 | n/a | n/a | n/a |
| Accuracy | 81/100 = 81% [72%, 87%] | 63/100 = 63% [53%, 72%] | n/a | n/a | n/a |

Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

V1 decisions forced to escalate because run 1 still failed the checks: 0 (0 laundering, 0 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 100/100 = 100% [96%, 100%] | n/a |
| Passed all checks (final answer) | 57/100 = 57% [47%, 66%] | n/a |
| Evidence fabrication rate | 2/100 = 2% [1%, 7%] | n/a |
| Key-transaction recall (laundering) | 0.80 (n=50) | n/a |
| Key-transaction precision (laundering) | 0.56 (n=49) | n/a |
| pass^5 | n/a | n/a |
| fail^5 | n/a | n/a |
| Typology accuracy (laundering) | 22/50 = 44% [31%, 58%] | n/a |
| Rule compliance rate | 88/100 = 88% [80%, 93%] | n/a |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 26 | 8 | 0.003 |
| V0 vs V1 | 0 | 0 | 1.000 |
| V1 vs V2 | 0 | 0 | 1.000 |
| V2 vs V3 | 0 | 0 | 1.000 |

## Hard cases: only RF2 present (33 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/1 = 100% [21%, 100%] | 0/1 = 0% [0%, 79%] | n/a | n/a | n/a |
| False-positive rate | 0/32 = 0% [0%, 11%] | 13/32 = 41% [26%, 58%] | n/a | n/a | n/a |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.