# Results: qwen2.5-7b-16k rag on cases_test2.json (100 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/50 = 2% [0%, 10%] | 14/50 = 28% [17%, 42%] | n/a | n/a | n/a |
| False-positive rate | 14/50 = 28% [17%, 42%] | 16/50 = 32% [21%, 46%] | n/a | n/a | n/a |
| Precision | 49/63 = 78% [66%, 86%] | 36/52 = 69% [56%, 80%] | n/a | n/a | n/a |
| Recall | 49/50 = 98% [90%, 100%] | 36/50 = 72% [58%, 83%] | n/a | n/a | n/a |
| F1 | 0.87 | 0.71 | n/a | n/a | n/a |
| Accuracy | 85/100 = 85% [77%, 91%] | 70/100 = 70% [60%, 78%] | n/a | n/a | n/a |

Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

V1 decisions forced to escalate because run 1 still failed the checks: 0 (0 laundering, 0 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 100/100 = 100% [96%, 100%] | n/a |
| Passed all checks (final answer) | 48/100 = 48% [38%, 58%] | n/a |
| Evidence fabrication rate | 1/100 = 1% [0%, 5%] | n/a |
| Key-transaction recall (laundering) | 0.71 (n=50) | n/a |
| Key-transaction precision (laundering) | 0.45 (n=49) | n/a |
| pass^5 | n/a | n/a |
| fail^5 | n/a | n/a |
| Typology accuracy (laundering) | 23/50 = 46% [33%, 60%] | n/a |
| Rule compliance rate | 77/100 = 77% [68%, 84%] | n/a |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 24 | 9 | 0.014 |
| V0 vs V1 | 0 | 0 | 1.000 |
| V1 vs V2 | 0 | 0 | 1.000 |
| V2 vs V3 | 0 | 0 | 1.000 |

## Hard cases: only RF2 present (37 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/1 = 100% [21%, 100%] | 0/1 = 0% [0%, 79%] | n/a | n/a | n/a |
| False-positive rate | 0/36 = 0% [0%, 10%] | 10/36 = 28% [16%, 44%] | n/a | n/a | n/a |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.