# Results: qwen2.5-7b on cases_test.json (100 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 18/50 = 36% [24%, 50%] | 3/50 = 6% [2%, 16%] | n/a | n/a | n/a |
| False-positive rate | 29/50 = 58% [44%, 71%] | 43/50 = 86% [74%, 93%] | n/a | n/a | n/a |
| Precision | 32/61 = 52% [40%, 64%] | 47/90 = 52% [42%, 62%] | n/a | n/a | n/a |
| Recall | 32/50 = 64% [50%, 76%] | 47/50 = 94% [84%, 98%] | n/a | n/a | n/a |
| F1 | 0.58 | 0.67 | n/a | n/a | n/a |
| Accuracy | 53/100 = 53% [43%, 62%] | 54/100 = 54% [44%, 63%] | n/a | n/a | n/a |

Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

V1 decisions forced to escalate because run 1 still failed the checks: 0 (0 laundering, 0 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 254/254 = 100% [99%, 100%] | n/a |
| Passed all checks (final answer) | 33/254 = 13% [9%, 18%] | n/a |
| Evidence fabrication rate | 13/254 = 5% [3%, 9%] | n/a |
| Key-transaction recall (laundering) | 0.73 (n=124) | n/a |
| Key-transaction precision (laundering) | 0.71 (n=122) | n/a |
| pass^5 | 17/38 = 45% [30%, 60%] | n/a |
| fail^5 | 15/38 = 39% [26%, 55%] | n/a |
| Typology accuracy (laundering) | 72/124 = 58% [49%, 66%] | n/a |
| Rule compliance rate | 106/254 = 42% [36%, 48%] | n/a |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 21 | 22 | 1.000 |
| V0 vs V1 | 0 | 0 | 1.000 |
| V1 vs V2 | 0 | 0 | 1.000 |
| V2 vs V3 | 0 | 0 | 1.000 |

## Hard cases: only RF2 present (39 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 18/18 = 100% [82%, 100%] | 0/18 = 0% [0%, 18%] | n/a | n/a | n/a |
| False-positive rate | 0/21 = 0% [0%, 15%] | 18/21 = 86% [65%, 95%] | n/a | n/a | n/a |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.