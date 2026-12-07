# Results: gpt-6-luna on cases_test2.json (100 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/50 = 2% [0%, 10%] | 2/50 = 4% [1%, 13%] | 1/50 = 2% [0%, 10%] | 0/50 = 0% [0%, 7%] | 0/50 = 0% [0%, 7%] |
| False-positive rate | 14/50 = 28% [17%, 42%] | 16/50 = 32% [21%, 46%] | 18/50 = 36% [24%, 50%] | 20/50 = 40% [28%, 54%] | 20/50 = 40% [28%, 54%] |
| Precision | 49/63 = 78% [66%, 86%] | 48/64 = 75% [63%, 84%] | 49/67 = 73% [61%, 82%] | 50/70 = 71% [60%, 81%] | 50/70 = 71% [60%, 81%] |
| Recall | 49/50 = 98% [90%, 100%] | 48/50 = 96% [87%, 99%] | 49/50 = 98% [90%, 100%] | 50/50 = 100% [93%, 100%] | 50/50 = 100% [93%, 100%] |
| F1 | 0.87 | 0.84 | 0.84 | 0.83 | 0.83 |
| Accuracy | 85/100 = 85% [77%, 91%] | 82/100 = 82% [73%, 88%] | 81/100 = 81% [72%, 87%] | 80/100 = 80% [71%, 87%] | 80/100 = 80% [71%, 87%] |

Positive class = laundering (escalate). Precision is measured on a 1:1 sample, so it is higher than it would be in a real alert queue, where most alerts are false positives.

V1 decisions forced to escalate because run 1 still failed the checks: 0 (0 laundering, 0 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 500/500 = 100% [99%, 100%] | 500/500 = 100% [99%, 100%] |
| Passed all checks (final answer) | 440/500 = 88% [85%, 91%] | 500/500 = 100% [99%, 100%] |
| Evidence fabrication rate | 1/500 = 0% [0%, 1%] | 0/500 = 0% [0%, 1%] |
| Key-transaction recall (laundering) | 0.86 (n=250) | 0.85 (n=250) |
| Key-transaction precision (laundering) | 0.76 (n=250) | 0.73 (n=250) |
| pass^5 | 70/100 = 70% [60%, 78%] | 78/100 = 78% [69%, 85%] |
| fail^5 | 9/100 = 9% [5%, 16%] | 12/100 = 12% [7%, 20%] |
| Typology accuracy (laundering) | 191/250 = 76% [71%, 81%] | 190/250 = 76% [70%, 81%] |
| Rule compliance rate | 498/500 = 100% [99%, 100%] | 500/500 = 100% [99%, 100%] |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 7 | 4 | 0.549 |
| V0 vs V1 | 6 | 5 | 1.000 |
| V1 vs V2 | 2 | 1 | 1.000 |
| V2 vs V3 | 0 | 0 | 1.000 |

## Hard cases: only RF2 present (37 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 1/1 = 100% [21%, 100%] | 1/1 = 100% [21%, 100%] | 1/1 = 100% [21%, 100%] | 0/1 = 0% [0%, 79%] | 0/1 = 0% [0%, 79%] |
| False-positive rate | 0/36 = 0% [0%, 10%] | 6/36 = 17% [8%, 32%] | 7/36 = 19% [10%, 35%] | 8/36 = 22% [12%, 38%] | 8/36 = 22% [12%, 38%] |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.