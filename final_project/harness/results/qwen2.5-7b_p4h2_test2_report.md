# Results: qwen2.5-7b on cases_test2.json (100 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/50 = 2% [0%, 10%] | 17/50 = 34% [22%, 48%] | 4/50 = 8% [3%, 19%] | 0/50 = 0% [0%, 7%] | 0/50 = 0% [0%, 7%] |
| False-positive rate | 14/50 = 28% [17%, 42%] | 22/50 = 44% [31%, 58%] | 27/50 = 54% [40%, 67%] | 43/50 = 86% [74%, 93%] | 43/50 = 86% [74%, 93%] |
| Precision | 49/63 = 78% [66%, 86%] | 33/55 = 60% [47%, 72%] | 46/73 = 63% [52%, 73%] | 50/93 = 54% [44%, 64%] | 50/93 = 54% [44%, 64%] |
| Recall | 49/50 = 98% [90%, 100%] | 33/50 = 66% [52%, 78%] | 46/50 = 92% [81%, 97%] | 50/50 = 100% [93%, 100%] | 50/50 = 100% [93%, 100%] |
| F1 | 0.87 | 0.63 | 0.75 | 0.70 | 0.70 |
| Accuracy | 85/100 = 85% [77%, 91%] | 61/100 = 61% [51%, 70%] | 69/100 = 69% [59%, 77%] | 57/100 = 57% [47%, 66%] | 57/100 = 57% [47%, 66%] |

Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

V1 decisions forced to escalate because run 1 still failed the checks: 29 (15 laundering, 14 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 500/500 = 100% [99%, 100%] | 500/500 = 100% [99%, 100%] |
| Passed all checks (final answer) | 40/500 = 8% [6%, 11%] | 340/500 = 68% [64%, 72%] |
| Evidence fabrication rate | 143/500 = 29% [25%, 33%] | 10/500 = 2% [1%, 4%] |
| Key-transaction recall (laundering) | 0.64 (n=250) | 0.83 (n=250) |
| Key-transaction precision (laundering) | 0.40 (n=236) | 0.47 (n=250) |
| pass^5 | 34/100 = 34% [25%, 44%] | 46/100 = 46% [37%, 56%] |
| fail^5 | 16/100 = 16% [10%, 24%] | 15/100 = 15% [9%, 23%] |
| Typology accuracy (laundering) | 113/250 = 45% [39%, 51%] | 99/250 = 40% [34%, 46%] |
| Rule compliance rate | 326/500 = 65% [61%, 69%] | 440/500 = 88% [85%, 91%] |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 31 | 7 | 0.000 |
| V0 vs V1 | 12 | 20 | 0.215 |
| V1 vs V2 | 16 | 4 | 0.012 |
| V2 vs V3 | 0 | 0 | 1.000 |

## Hard cases: only RF2 present (37 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/1 = 100% [21%, 100%] | 0/1 = 0% [0%, 79%] | 0/1 = 0% [0%, 79%] | 0/1 = 0% [0%, 79%] | 0/1 = 0% [0%, 79%] |
| False-positive rate | 0/36 = 0% [0%, 10%] | 14/36 = 39% [25%, 55%] | 14/36 = 39% [25%, 55%] | 29/36 = 81% [65%, 90%] | 29/36 = 81% [65%, 90%] |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.