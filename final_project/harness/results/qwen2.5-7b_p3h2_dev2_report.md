# Results: qwen2.5-7b on cases_dev2.json (100 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/50 = 2% [0%, 10%] | 3/50 = 6% [2%, 16%] | 0/8 = 0% [0%, 32%] | 0/8 = 0% [0%, 32%] | 0/8 = 0% [0%, 32%] |
| False-positive rate | 18/50 = 36% [24%, 50%] | 43/50 = 86% [74%, 93%] | 10/13 = 77% [50%, 92%] | 13/13 = 100% [77%, 100%] | 13/13 = 100% [77%, 100%] |
| Precision | 49/67 = 73% [61%, 82%] | 47/90 = 52% [42%, 62%] | 8/18 = 44% [25%, 66%] | 8/21 = 38% [21%, 59%] | 8/21 = 38% [21%, 59%] |
| Recall | 49/50 = 98% [90%, 100%] | 47/50 = 94% [84%, 98%] | 8/8 = 100% [68%, 100%] | 8/8 = 100% [68%, 100%] | 8/8 = 100% [68%, 100%] |
| F1 | 0.84 | 0.67 | 0.62 | 0.55 | 0.55 |
| Accuracy | 81/100 = 81% [72%, 87%] | 54/100 = 54% [44%, 63%] | 11/21 = 52% [32%, 72%] | 8/21 = 38% [21%, 59%] | 8/21 = 38% [21%, 59%] |

Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

V1 decisions forced to escalate because run 1 still failed the checks: 14 (5 laundering, 9 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 500/500 = 100% [99%, 100%] | 105/105 = 100% [96%, 100%] |
| Passed all checks (final answer) | 56/500 = 11% [9%, 14%] | 38/105 = 36% [28%, 46%] |
| Evidence fabrication rate | 25/500 = 5% [3%, 7%] | 1/105 = 1% [0%, 5%] |
| Key-transaction recall (laundering) | 0.70 (n=250) | 0.68 (n=40) |
| Key-transaction precision (laundering) | 0.61 (n=246) | 0.75 (n=40) |
| pass^5 | 40/100 = 40% [31%, 50%] | 7/21 = 33% [17%, 55%] |
| fail^5 | 35/100 = 35% [26%, 45%] | 10/21 = 48% [28%, 68%] |
| Typology accuracy (laundering) | 136/250 = 54% [48%, 60%] | 29/40 = 72% [57%, 84%] |
| Rule compliance rate | 0/500 = 0% [0%, 1%] | 0/105 = 0% [0%, 4%] |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 30 | 3 | 0.000 |
| V0 vs V1 | 1 | 2 | 1.000 |
| V1 vs V2 | 3 | 0 | 0.250 |
| V2 vs V3 | 0 | 0 | 1.000 |

## Hard cases: only RF2 present (33 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/1 = 100% [21%, 100%] | 0/1 = 0% [0%, 79%] | n/a | n/a | n/a |
| False-positive rate | 0/32 = 0% [0%, 11%] | 27/32 = 84% [68%, 93%] | 6/8 = 75% [41%, 93%] | 8/8 = 100% [68%, 100%] | 8/8 = 100% [68%, 100%] |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.