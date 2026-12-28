# Choosing a Fraud Detection Threshold by Error Cost

> **re:Invent 2026 Series · Part 29**\
> **Test environment**: Arm Linux, Python 3.12.13, XGBoost 3.5.0, NumPy 2.5.5, ULB/Worldline European card transactions (two days, September 2013)\
> **Measured**: December 26, 2026\
> **Last Updated**: December 28, 2026

A classifier scores each transaction and the **threshold** decides whether to block it. Set the threshold from the cost of a missed fraud and the cost of a wrongly blocked customer, not from accuracy.

## 1. Why accuracy does not help

The scoring set has 92,198 transactions and 114 frauds. Passing everything is 99.88% accurate; a threshold that blocks 79% of fraud is 99.89% accurate. Count **missed fraud** and **false blocks** instead.

## 2. Evaluation design

| Window | Role | Transactions | Fraud |
|---|---|---:|---:|
| First 24 hours | Training | 144,236 | 272 |
| Next 12 hours | Threshold selection | 47,292 | 87 |
| Last 12 hours | Scoring | 92,198 | 114 |

```mermaid
flowchart LR
  T[Training window] --> M[XGBoost] --> P[Pick threshold on selection window] --> E[Evaluate once on scoring window]
```

```python
PARAMS = dict(objective="binary:logistic", tree_method="hist", max_depth=4,
              eta=.1, subsample=.8, colsample_bytree=.8, nthread=1)
ROUNDS = 300  # fixed; no early stopping on the selection window
```

First set a budget, "at most N legitimate transactions per 10,000", then pick the lowest threshold that respects it on the selection window. The rule is `score >= threshold`, so with `g` the legitimate selection-window scores sorted in descending order, use `np.nextafter(g[floor(N × len(g) / 10000)], inf)`, the next floating point number. For N=10 the index is 47.

## 3. Widening the budget

| Legitimate budget (per 10,000) | Fraud blocked (of 114) | False blocks (whole scoring set) | Threshold |
|---:|---:|---:|---:|
| 1 | 52 (95% interval 37–55%) | 0 | 0.996 |
| 5 | 86 (67–82%) | 24 | 0.619 |
| 10 | 90 (71–85%) | 73 | 0.105 |
| 20 | 91 (72–86%) | 162 | 0.019 |
| 100 | 95 (75–89%) | 913 | 0.0016 |

Going from 5 to 100 blocks nine more frauds and 889 more legitimate transactions. Fraud with a low score is hard to catch by lowering the threshold; it needs new features. The budget met on the selection window is not met exactly later (a budget of 10 gave 7.9), so recount after deployment.

### Base rate effect

Calculated with `precision = p × 0.789 / (p × 0.789 + (1 - p) × 0.00079)`, assuming performance carries over: at a fraud rate of 1 in 10,000 precision is 9%, at 10 it is 50%, at 100 it is 91%. Do not copy another service's precision.

## 4. Choosing by cost

```text
cost = missed_fraud × C_miss + false_block × C_block
```

Pick the minimum-cost value on the selection window. For `C_miss / C_block` of 1 it was 0.960, for 10 0.345, for 100 0.0075 and for 1,000 0.0002. It differed by up to about five times from the `1/(1+r)` formula that treats scores as probabilities, so select on past data. Only at a ratio of 1,000, out of nine ratios, could it be said to beat 0.5; a choice made on 87 frauds sets only the broad direction.

```bash
python3 threshold.py pick.csv.gz --check final.csv.gz --miss 100 --block 1 --review 0.5
```

`threshold.py` and the input files are in the [raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/fraud-threshold-cost).

### Three-way decision

Separate reject and review thresholds send only ambiguous transactions to a person. Assuming a perfect reviewer, 29.8 reviews per 10,000 gave a cost of 255 (268 with one threshold). Assuming 90% reviewer accuracy (`--human 0.9`) it became 265 and the gain almost vanished. Accuracy is an assumption that was not measured, so measure your reviewers before adopting it.

## 5. Evaluation and operating traps

- Twenty random splits each blocked between 81% and 90% of fraud, above the time-ordered split (78.9%). Scoring only the last 12 hours gave a similar 77.7% mean. Treat **next-period** evaluation as the reference.
- Training ten times with only the seed changed gave thresholds from 0.095 to 0.160 for the same budget. **Version model and threshold together** (for example in one Parameter Store value).
- SageMaker deployment guardrail rollback needs a CloudWatch alarm. Error rate and latency alone miss a model that blocks many legitimate customers, so also alarm on the **block rate** (a suggestion, not tested).
- Without a way to confirm blocked transactions, false blocks are under-counted.

## 6. Limits

With 114 frauds the 95% intervals are about ±6–9 points. The data is two days of European card transactions from 2013, and `V1`–`V28` are anonymized transforms, so temporal leakage cannot be checked. Do not apply the numbers to drift or other fraud types. The AWS items in section 5 come from the talk and documentation and were not deployed.

## References

- [The price of a fraud detection threshold (Korean)](https://blog.atomai.click/fraud-threshold-cost/) · [scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/fraud-threshold-cost)
- [Credit Card Fraud Detection dataset (ODbL)](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud)
- [SageMaker deployment guardrails](https://docs.aws.amazon.com/sagemaker/latest/dg/deployment-guardrails.html)

[Quiz](../quizzes/ai-ml/12-fraud-threshold-selection-quiz.md)
