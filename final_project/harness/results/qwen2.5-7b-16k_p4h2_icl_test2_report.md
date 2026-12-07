# Results: qwen2.5-7b-16k icl on cases_test2.json (100 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/50 = 2% [0%, 10%] | 16/50 = 32% [21%, 46%] | 3/50 = 6% [2%, 16%] | n/a | n/a |
| False-positive rate | 14/50 = 28% [17%, 42%] | 11/50 = 22% [13%, 35%] | 27/50 = 54% [40%, 67%] | n/a | n/a |
| Precision | 49/63 = 78% [66%, 86%] | 34/45 = 76% [61%, 86%] | 47/74 = 64% [52%, 74%] | n/a | n/a |
| Recall | 49/50 = 98% [90%, 100%] | 34/50 = 68% [54%, 79%] | 47/50 = 94% [84%, 98%] | n/a | n/a |
| F1 | 0.87 | 0.72 | 0.76 | n/a | n/a |
| Accuracy | 85/100 = 85% [77%, 91%] | 73/100 = 73% [64%, 81%] | 70/100 = 70% [60%, 78%] | n/a | n/a |

Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

V1 decisions forced to escalate because run 1 still failed the checks: 22 (17 laundering, 5 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 100/100 = 100% [96%, 100%] | 100/100 = 100% [96%, 100%] |
| Passed all checks (final answer) | 25/100 = 25% [18%, 34%] | 78/100 = 78% [69%, 85%] |
| Evidence fabrication rate | 0/100 = 0% [0%, 4%] | 0/100 = 0% [0%, 4%] |
| Key-transaction recall (laundering) | 0.82 (n=50) | 0.90 (n=50) |
| Key-transaction precision (laundering) | 0.47 (n=50) | 0.45 (n=50) |
| pass^5 | n/a | n/a |
| fail^5 | n/a | n/a |
| Typology accuracy (laundering) | 17/50 = 34% [22%, 48%] | 23/50 = 46% [33%, 60%] |
| Rule compliance rate | 60/100 = 60% [50%, 69%] | 96/100 = 96% [90%, 98%] |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 19 | 7 | 0.029 |
| V0 vs V1 | 17 | 14 | 0.720 |
| V1 vs V2 | 0 | 0 | 1.000 |
| V2 vs V3 | 0 | 0 | 1.000 |

## Hard cases: only RF2 present (37 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/1 = 100% [21%, 100%] | 1/1 = 100% [21%, 100%] | 0/1 = 0% [0%, 79%] | n/a | n/a |
| False-positive rate | 0/36 = 0% [0%, 10%] | 4/36 = 11% [4%, 25%] | 15/36 = 42% [27%, 58%] | n/a | n/a |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.