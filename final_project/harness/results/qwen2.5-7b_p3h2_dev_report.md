# Results: qwen2.5-7b on cases_dev.json (6 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 2/3 = 67% [21%, 94%] | 0/3 = 0% [0%, 56%] | 1/3 = 33% [6%, 79%] | 0/3 = 0% [0%, 56%] | 0/3 = 0% [0%, 56%] |
| False-positive rate | 1/3 = 33% [6%, 79%] | 3/3 = 100% [44%, 100%] | 3/3 = 100% [44%, 100%] | 3/3 = 100% [44%, 100%] | 3/3 = 100% [44%, 100%] |
| Precision | 1/2 = 50% [9%, 91%] | 3/6 = 50% [19%, 81%] | 2/5 = 40% [12%, 77%] | 3/6 = 50% [19%, 81%] | 3/6 = 50% [19%, 81%] |
| Recall | 1/3 = 33% [6%, 79%] | 3/3 = 100% [44%, 100%] | 2/3 = 67% [21%, 94%] | 3/3 = 100% [44%, 100%] | 3/3 = 100% [44%, 100%] |
| F1 | 0.40 | 0.67 | 0.50 | 0.67 | 0.67 |
| Accuracy | 3/6 = 50% [19%, 81%] | 3/6 = 50% [19%, 81%] | 2/6 = 33% [10%, 70%] | 3/6 = 50% [19%, 81%] | 3/6 = 50% [19%, 81%] |

Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

V1 decisions forced to escalate because run 1 still failed the checks: 1 (1 laundering, 0 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 30/30 = 100% [89%, 100%] | 30/30 = 100% [89%, 100%] |
| Passed all checks (final answer) | 6/30 = 20% [10%, 37%] | 16/30 = 53% [36%, 70%] |
| Evidence fabrication rate | 0/30 = 0% [0%, 11%] | 2/30 = 7% [2%, 21%] |
| Key-transaction recall (laundering) | 0.72 (n=15) | 0.95 (n=15) |
| Key-transaction precision (laundering) | 0.95 (n=13) | 0.96 (n=15) |
| pass^5 | 3/6 = 50% [19%, 81%] | 2/6 = 33% [10%, 70%] |
| fail^5 | 3/6 = 50% [19%, 81%] | 1/6 = 17% [3%, 56%] |
| Typology accuracy (laundering) | 14/15 = 93% [70%, 99%] | 13/15 = 87% [62%, 96%] |
| Rule compliance rate | 18/30 = 60% [42%, 75%] | 21/30 = 70% [52%, 83%] |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 2 | 2 | 1.000 |
| V0 vs V1 | 1 | 0 | 1.000 |
| V1 vs V2 | 0 | 1 | 1.000 |
| V2 vs V3 | 0 | 0 | 1.000 |

## Hard cases: only RF2 present (4 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 2/2 = 100% [34%, 100%] | 0/2 = 0% [0%, 66%] | 1/2 = 50% [9%, 91%] | 0/2 = 0% [0%, 66%] | 0/2 = 0% [0%, 66%] |
| False-positive rate | 0/2 = 0% [0%, 66%] | 2/2 = 100% [34%, 100%] | 2/2 = 100% [34%, 100%] | 2/2 = 100% [34%, 100%] | 2/2 = 100% [34%, 100%] |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.