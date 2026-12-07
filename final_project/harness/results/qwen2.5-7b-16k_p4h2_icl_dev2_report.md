# Results: qwen2.5-7b-16k icl on cases_dev2.json (19 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 0/8 = 0% [0%, 32%] | 2/8 = 25% [7%, 59%] | n/a | n/a | n/a |
| False-positive rate | 5/11 = 45% [21%, 72%] | 1/11 = 9% [2%, 38%] | n/a | n/a | n/a |
| Precision | 8/13 = 62% [36%, 82%] | 6/7 = 86% [49%, 97%] | n/a | n/a | n/a |
| Recall | 8/8 = 100% [68%, 100%] | 6/8 = 75% [41%, 93%] | n/a | n/a | n/a |
| F1 | 0.76 | 0.80 | n/a | n/a | n/a |
| Accuracy | 14/19 = 74% [51%, 88%] | 16/19 = 84% [62%, 94%] | n/a | n/a | n/a |

Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

V1 decisions forced to escalate because run 1 still failed the checks: 0 (0 laundering, 0 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 19/19 = 100% [83%, 100%] | n/a |
| Passed all checks (final answer) | 2/19 = 11% [3%, 31%] | n/a |
| Evidence fabrication rate | 0/19 = 0% [0%, 17%] | n/a |
| Key-transaction recall (laundering) | 1.00 (n=8) | n/a |
| Key-transaction precision (laundering) | 0.62 (n=8) | n/a |
| pass^5 | n/a | n/a |
| fail^5 | n/a | n/a |
| Typology accuracy (laundering) | 5/8 = 62% [31%, 86%] | n/a |
| Rule compliance rate | 8/19 = 42% [23%, 64%] | n/a |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 2 | 4 | 0.688 |
| V0 vs V1 | 0 | 0 | 1.000 |
| V1 vs V2 | 0 | 0 | 1.000 |
| V2 vs V3 | 0 | 0 | 1.000 |

## Hard cases: only RF2 present (6 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | n/a | n/a | n/a | n/a | n/a |
| False-positive rate | 0/6 = 0% [0%, 39%] | 0/6 = 0% [0%, 39%] | n/a | n/a | n/a |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.