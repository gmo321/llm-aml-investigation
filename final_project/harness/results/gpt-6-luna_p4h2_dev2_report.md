# Results: gpt-6-luna on cases_dev2.json (100 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/50 = 2% [0%, 10%] | 2/50 = 4% [1%, 13%] | n/a | n/a | n/a |
| False-positive rate | 18/50 = 36% [24%, 50%] | 16/50 = 32% [21%, 46%] | n/a | n/a | n/a |
| Precision | 49/67 = 73% [61%, 82%] | 48/64 = 75% [63%, 84%] | n/a | n/a | n/a |
| Recall | 49/50 = 98% [90%, 100%] | 48/50 = 96% [87%, 99%] | n/a | n/a | n/a |
| F1 | 0.84 | 0.84 | n/a | n/a | n/a |
| Accuracy | 81/100 = 81% [72%, 87%] | 82/100 = 82% [73%, 88%] | n/a | n/a | n/a |

Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

V1 decisions forced to escalate because run 1 still failed the checks: 0 (0 laundering, 0 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 100/100 = 100% [96%, 100%] | n/a |
| Passed all checks (final answer) | 85/100 = 85% [77%, 91%] | n/a |
| Evidence fabrication rate | 0/100 = 0% [0%, 4%] | n/a |
| Key-transaction recall (laundering) | 0.86 (n=50) | n/a |
| Key-transaction precision (laundering) | 0.83 (n=50) | n/a |
| pass^5 | n/a | n/a |
| fail^5 | n/a | n/a |
| Typology accuracy (laundering) | 38/50 = 76% [63%, 86%] | n/a |
| Rule compliance rate | 99/100 = 99% [95%, 100%] | n/a |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 6 | 7 | 1.000 |
| V0 vs V1 | 0 | 0 | 1.000 |
| V1 vs V2 | 0 | 0 | 1.000 |
| V2 vs V3 | 0 | 0 | 1.000 |

## Hard cases: only RF2 present (33 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/1 = 100% [21%, 100%] | 0/1 = 0% [0%, 79%] | n/a | n/a | n/a |
| False-positive rate | 0/32 = 0% [0%, 11%] | 4/32 = 12% [5%, 28%] | n/a | n/a | n/a |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.