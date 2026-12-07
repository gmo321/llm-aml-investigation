# Results: qwen2.5-7b-aml on cases_test2.json (100 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/50 = 2% [0%, 10%] | 35/50 = 70% [56%, 81%] | 10/50 = 20% [11%, 33%] | n/a | n/a |
| False-positive rate | 14/50 = 28% [17%, 42%] | 7/50 = 14% [7%, 26%] | 18/50 = 36% [24%, 50%] | n/a | n/a |
| Precision | 49/63 = 78% [66%, 86%] | 15/22 = 68% [47%, 84%] | 40/58 = 69% [56%, 79%] | n/a | n/a |
| Recall | 49/50 = 98% [90%, 100%] | 15/50 = 30% [19%, 44%] | 40/50 = 80% [67%, 89%] | n/a | n/a |
| F1 | 0.87 | 0.42 | 0.74 | n/a | n/a |
| Accuracy | 85/100 = 85% [77%, 91%] | 58/100 = 58% [48%, 67%] | 72/100 = 72% [63%, 80%] | n/a | n/a |

Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

V1 decisions forced to escalate because run 1 still failed the checks: 33 (22 laundering, 11 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 100/100 = 100% [96%, 100%] | 100/100 = 100% [96%, 100%] |
| Passed all checks (final answer) | 31/100 = 31% [23%, 41%] | 67/100 = 67% [57%, 75%] |
| Evidence fabrication rate | 0/100 = 0% [0%, 4%] | 0/100 = 0% [0%, 4%] |
| Key-transaction recall (laundering) | 0.83 (n=50) | 0.83 (n=50) |
| Key-transaction precision (laundering) | 0.46 (n=46) | 0.46 (n=48) |
| pass^5 | n/a | n/a |
| fail^5 | n/a | n/a |
| Typology accuracy (laundering) | 9/50 = 18% [10%, 31%] | 13/50 = 26% [16%, 40%] |
| Rule compliance rate | 80/100 = 80% [71%, 87%] | 80/100 = 80% [71%, 87%] |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 36 | 9 | 0.000 |
| V0 vs V1 | 15 | 29 | 0.049 |
| V1 vs V2 | 0 | 0 | 1.000 |
| V2 vs V3 | 0 | 0 | 1.000 |

## Hard cases: only RF2 present (37 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/1 = 100% [21%, 100%] | 1/1 = 100% [21%, 100%] | 0/1 = 0% [0%, 79%] | n/a | n/a |
| False-positive rate | 0/36 = 0% [0%, 10%] | 2/36 = 6% [2%, 18%] | 6/36 = 17% [8%, 32%] | n/a | n/a |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.