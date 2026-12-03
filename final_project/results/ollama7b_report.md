# Results: ollama7b on cases_dev.json (6 cases)

## Decisions

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 2/3 = 67% [21%, 94%] | 1/3 = 33% [6%, 79%] | 2/3 = 67% [21%, 94%] | 0/3 = 0% [0%, 56%] | 0/3 = 0% [0%, 56%] |
| False-positive rate | 1/3 = 33% [6%, 79%] | 3/3 = 100% [44%, 100%] | 2/3 = 67% [21%, 94%] | 2/3 = 67% [21%, 94%] | 3/3 = 100% [44%, 100%] |

V1 decisions forced to escalate because run 1 still failed the checks: 2 (1 laundering, 1 false positives). A forced escalation of a laundering case counts as right, but the model did not decide it.

## Answers (all runs)

| Metric | V0 | V1 |
|---|---|---|
| Readable JSON | 30/30 = 100% [89%, 100%] | 30/30 = 100% [89%, 100%] |
| Passed all checks (final answer) | 4/30 = 13% [5%, 30%] | 17/30 = 57% [39%, 73%] |
| Evidence fabrication rate | 2/30 = 7% [2%, 21%] | 3/30 = 10% [3%, 26%] |
| Key-transaction recall (laundering) | 0.69 (n=15) | 0.72 (n=15) |
| Key-transaction precision (laundering) | 0.93 (n=12) | 0.95 (n=12) |
| pass^5 | 2/6 = 33% [10%, 70%] | 1/6 = 17% [3%, 56%] |
| fail^5 | 2/6 = 33% [10%, 70%] | 1/6 = 17% [3%, 56%] |
| Typology accuracy (laundering) | 13/15 = 87% [62%, 96%] | 6/15 = 40% [20%, 64%] |
| Rule compliance rate | 17/30 = 57% [39%, 73%] | 12/30 = 40% [25%, 58%] |

## Paired comparisons (McNemar, exact)

| Comparison | only first right | only second right | p |
|---|---|---|---|
| Rules only vs V0 | 3 | 2 | 1.000 |
| V0 vs V1 | 1 | 1 | 1.000 |
| V1 vs V2 | 0 | 2 | 0.500 |
| V2 vs V3 | 1 | 0 | 1.000 |

## Hard cases: only RF2 present (4 cases)

| Metric | Rules only | V0 | V1 | V2 | V3 |
|---|---|---|---|---|---|
| False-negative rate | 2/2 = 100% [34%, 100%] | 0/2 = 0% [0%, 66%] | 1/2 = 50% [9%, 91%] | 0/2 = 0% [0%, 66%] | 0/2 = 0% [0%, 66%] |
| False-positive rate | 0/2 = 0% [0%, 66%] | 2/2 = 100% [34%, 100%] | 1/2 = 50% [9%, 91%] | 1/2 = 50% [9%, 91%] | 2/2 = 100% [34%, 100%] |

Rates: count/total = rate [95% Wilson interval]. An invalid V0 answer counts as wrong.