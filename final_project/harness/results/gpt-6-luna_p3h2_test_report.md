# Results: gpt-6-luna on cases_test.json (100 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 18/50 = 36% [24%, 50%] | 18/50 = 36% [24%, 50%] | 15/50 = 30% [19%, 44%] | 10/50 = 20% [11%, 33%] | 10/50 = 20% [11%, 33%] |
| False-positive rate | 29/50 = 58% [44%, 71%] | 40/50 = 80% [67%, 89%] | 43/50 = 86% [74%, 93%] | 50/50 = 100% [93%, 100%] | 50/50 = 100% [93%, 100%] |
| Precision | 32/61 = 52% [40%, 64%] | 32/72 = 44% [34%, 56%] | 35/78 = 45% [34%, 56%] | 40/90 = 44% [35%, 55%] | 40/90 = 44% [35%, 55%] |
| Recall | 32/50 = 64% [50%, 76%] | 32/50 = 64% [50%, 76%] | 35/50 = 70% [56%, 81%] | 40/50 = 80% [67%, 89%] | 40/50 = 80% [67%, 89%] |
| F1 | 0.58 | 0.52 | 0.55 | 0.57 | 0.57 |
| Accuracy | 53/100 = 53% [43%, 62%] | 42/100 = 42% [33%, 52%] | 42/100 = 42% [33%, 52%] | 40/100 = 40% [31%, 50%] | 40/100 = 40% [31%, 50%] |

Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

V1 decisions forced to escalate because run 1 still failed the checks: 0 (0 laundering, 0 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 500/500 = 100% [99%, 100%] | 500/500 = 100% [99%, 100%] |
| Passed all checks (final answer) | 423/500 = 85% [81%, 87%] | 500/500 = 100% [99%, 100%] |
| Evidence fabrication rate | 0/500 = 0% [0%, 1%] | 0/500 = 0% [0%, 1%] |
| Key-transaction recall (laundering) | 0.68 (n=250) | 0.75 (n=250) |
| Key-transaction precision (laundering) | 0.70 (n=250) | 0.73 (n=250) |
| pass^5 | 30/100 = 30% [22%, 40%] | 30/100 = 30% [22%, 40%] |
| fail^5 | 44/100 = 44% [35%, 54%] | 46/100 = 46% [37%, 56%] |
| Typology accuracy (laundering) | 107/250 = 43% [37%, 49%] | 130/250 = 52% [46%, 58%] |
| Rule compliance rate | 500/500 = 100% [99%, 100%] | 500/500 = 100% [99%, 100%] |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 19 | 8 | 0.052 |
| V0 vs V1 | 7 | 7 | 1.000 |
| V1 vs V2 | 7 | 5 | 0.774 |
| V2 vs V3 | 0 | 0 | 1.000 |

## Hard cases: only RF2 present (39 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 18/18 = 100% [82%, 100%] | 13/18 = 72% [49%, 88%] | 14/18 = 78% [55%, 91%] | 9/18 = 50% [29%, 71%] | 9/18 = 50% [29%, 71%] |
| False-positive rate | 0/21 = 0% [0%, 15%] | 14/21 = 67% [45%, 83%] | 16/21 = 76% [55%, 89%] | 21/21 = 100% [85%, 100%] | 21/21 = 100% [85%, 100%] |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.