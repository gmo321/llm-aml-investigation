# Results: gpt-6-luna on cases_dev.json (6 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 0/3 = 0% [0%, 56%] | 0/3 = 0% [0%, 56%] | 0/3 = 0% [0%, 56%] | 0/3 = 0% [0%, 56%] | 0/3 = 0% [0%, 56%] |
| False-positive rate | 1/3 = 33% [6%, 79%] | 3/3 = 100% [44%, 100%] | 3/3 = 100% [44%, 100%] | 3/3 = 100% [44%, 100%] | 3/3 = 100% [44%, 100%] |
| Precision | 3/4 = 75% [30%, 95%] | 3/6 = 50% [19%, 81%] | 3/6 = 50% [19%, 81%] | 3/6 = 50% [19%, 81%] | 3/6 = 50% [19%, 81%] |
| Recall | 3/3 = 100% [44%, 100%] | 3/3 = 100% [44%, 100%] | 3/3 = 100% [44%, 100%] | 3/3 = 100% [44%, 100%] | 3/3 = 100% [44%, 100%] |
| F1 | 0.86 | 0.67 | 0.67 | 0.67 | 0.67 |
| Accuracy | 5/6 = 83% [44%, 97%] | 3/6 = 50% [19%, 81%] | 3/6 = 50% [19%, 81%] | 3/6 = 50% [19%, 81%] | 3/6 = 50% [19%, 81%] |

Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

V1 decisions forced to escalate because run 1 still failed the checks: 0 (0 laundering, 0 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 30/30 = 100% [89%, 100%] | 30/30 = 100% [89%, 100%] |
| Passed all checks (final answer) | 28/30 = 93% [79%, 98%] | 30/30 = 100% [89%, 100%] |
| Evidence fabrication rate | 0/30 = 0% [0%, 11%] | 0/30 = 0% [0%, 11%] |
| Key-transaction recall (laundering) | 1.00 (n=15) | 1.00 (n=15) |
| Key-transaction precision (laundering) | 0.92 (n=15) | 0.91 (n=15) |
| pass^5 | 3/6 = 50% [19%, 81%] | 3/6 = 50% [19%, 81%] |
| fail^5 | 3/6 = 50% [19%, 81%] | 3/6 = 50% [19%, 81%] |
| Typology accuracy (laundering) | 15/15 = 100% [80%, 100%] | 15/15 = 100% [80%, 100%] |
| Rule compliance rate | 30/30 = 100% [89%, 100%] | 30/30 = 100% [89%, 100%] |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 2 | 0 | 0.500 |
| V0 vs V1 | 0 | 0 | 1.000 |
| V1 vs V2 | 0 | 0 | 1.000 |
| V2 vs V3 | 0 | 0 | 1.000 |

## Hard cases: only RF2 present (2 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | n/a | n/a | n/a | n/a | n/a |
| False-positive rate | 0/2 = 0% [0%, 66%] | 2/2 = 100% [34%, 100%] | 2/2 = 100% [34%, 100%] | 2/2 = 100% [34%, 100%] | 2/2 = 100% [34%, 100%] |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.