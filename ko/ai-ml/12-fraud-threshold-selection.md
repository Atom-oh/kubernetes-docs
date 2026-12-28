# 오류 비용 기반의 사기 탐지 기준값 선택

> **re:Invent 2026 시리즈 · 29편**\
> **측정 환경**: Arm Linux, Python 3.12.13, XGBoost 3.5.0, NumPy 2.5.5, ULB/Worldline 유럽 카드 거래(2013년 9월 이틀)\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

분류 모델은 거래마다 점수를 내고, **기준값(threshold)**이 차단 여부를 정합니다. 기준값은 정확도가 아니라 놓친 사기의 비용과 잘못 막은 정상의 비용으로 정합니다.

## 1. 정확도가 쓸모없는 이유

평가 거래 92,198건 중 사기는 114건입니다. 모두 통과시켜도 정확도는 99.88%이고, 사기의 79%를 막는 기준값은 99.89%입니다. **놓친 사기**와 **잘못 막은 정상**을 건수로 봅니다.

## 2. 평가 설계

| 구간 | 역할 | 거래 | 사기 |
|---|---|---:|---:|
| 첫 24시간 | 학습 | 144,236 | 272 |
| 다음 12시간 | 기준값 선택 | 47,292 | 87 |
| 마지막 12시간 | 채점 | 92,198 | 114 |

```mermaid
flowchart LR
  T[학습 구간] --> M[XGBoost] --> P[선택 구간에서 threshold 결정] --> E[채점 구간에서 1회 평가]
```

```python
PARAMS = dict(objective="binary:logistic", tree_method="hist", max_depth=4,
              eta=.1, subsample=.8, colsample_bytree=.8, nthread=1)
ROUNDS = 300  # 고정. 선택 구간으로 early stopping 하지 않음
```

"정상 1만 건 중 N건까지"라는 한도를 먼저 정하고, 선택 구간에서 그 한도를 지키는 가장 낮은 기준값을 고릅니다. 판정이 `score >= threshold`이므로 `g`를 선택 구간의 정상 점수를 높은 순으로 정렬한 배열이라 할 때 `np.nextafter(g[floor(N × len(g) / 10000)], inf)`, 즉 다음 부동소수점 수를 씁니다. N=10이면 index는 47입니다.

## 3. 한도를 넓힐 때

| 정상 한도(1만 건당) | 막은 사기(114건 중) | 잘못 막은 정상(채점 전체) | 기준값 |
|---:|---:|---:|---:|
| 1 | 52 (95% 범위 37~55%) | 0 | 0.996 |
| 5 | 86 (67~82%) | 24 | 0.619 |
| 10 | 90 (71~85%) | 73 | 0.105 |
| 20 | 91 (72~86%) | 162 | 0.019 |
| 100 | 95 (75~89%) | 913 | 0.0016 |

5건에서 100건으로 넓히면 사기 9건을 더 막는 대신 정상 889건이 더 막힙니다. 점수가 낮은 사기는 기준값을 낮춰도 잘 잡히지 않으며, 새 feature가 필요합니다. 선택 구간에서 지킨 한도는 채점 구간에서 정확히 유지되지 않으므로(10건 한도 → 7.9건) 배포 뒤에 다시 셉니다.

### 기저율 효과

`precision = p × 0.789 / (p × 0.789 + (1 - p) × 0.00079)`(성능이 그대로라는 가정의 계산)에서 사기율이 1/10,000이면 9%, 10/10,000이면 50%, 100/10,000이면 91%입니다. 다른 서비스의 precision을 그대로 옮기지 않습니다.

## 4. 비용으로 선택

```text
cost = missed_fraud × C_miss + false_block × C_block
```

선택 구간에서 cost가 최소인 값을 고릅니다. `C_miss / C_block`이 1이면 0.960, 10이면 0.345, 100이면 0.0075, 1,000이면 0.0002였습니다. 점수를 확률로 보는 `1/(1+r)` 공식과 최대 약 5배 달랐으므로 지난 데이터에서 고릅니다. 0.5보다 낫다고 말할 수 있었던 비율은 9가지 중 1,000배뿐이었고, 사기 87건의 선택은 큰 방향만 정합니다.

```bash
python3 threshold.py pick.csv.gz --check final.csv.gz --miss 100 --block 1 --review 0.5
```

`threshold.py`와 입력 파일은 [원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/fraud-threshold-cost)에 있습니다.

### 3-way 판정

거절 기준과 사람 확인 기준을 따로 두면 애매한 거래만 검토합니다. 사람이 모두 맞힌다는 가정에서 1만 건당 29.8건 확인에 cost 255(단일 기준 268)였고, 정답률 90%를 가정하면(`--human 0.9`) 265가 되어 이득이 거의 사라집니다. 정답률은 측정하지 않은 가정이므로 도입 전에 reviewer의 정답률을 잽니다.

## 5. 평가와 운영의 함정

- 무작위 분할 20회는 회차마다 81~90%의 사기를 막아 시간 순서 분할(78.9%)보다 높았습니다. 다만 마지막 12시간만 채점하면 평균 77.7%로 비슷했습니다. 운영 성능은 **다음 시간대** 평가를 기준으로 합니다.
- seed만 바꿔 10번 학습했을 때 같은 한도의 기준값이 0.095~0.160이었습니다. **model과 threshold를 한 쌍으로 versioning**합니다(예: 같은 Parameter Store 값).
- SageMaker deployment guardrail의 자동 rollback은 CloudWatch alarm이 필요합니다. 오류율·지연만 보면 정상 고객을 많이 막는 model을 놓치므로 **차단 비율** metric을 함께 alarm으로 둡니다(제안, 미시험).
- 이미 차단한 거래의 정답 확인 방법이 없으면 false block이 과소 집계됩니다.

## 6. 한계

사기 114건이라 비율의 95% 범위가 ±6~9%p입니다. 2013년 유럽 카드 이틀치이고, `V1`~`V28`은 익명 변환이라 시간 누설을 확인할 수 없습니다. 성능 저하(drift)와 다른 유형의 사기에는 적용하지 않습니다. 5절의 AWS 항목은 발표와 문서 기준이며 배포하지 않았습니다.

## 참고 자료

- [사기 탐지 기준값의 대가](https://blog.atomai.click/fraud-threshold-cost/) · [스크립트와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/fraud-threshold-cost)
- [Credit Card Fraud Detection dataset (ODbL)](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud)
- [SageMaker deployment guardrails](https://docs.aws.amazon.com/sagemaker/latest/dg/deployment-guardrails.html)

[퀴즈](../quizzes/ai-ml/12-fraud-threshold-selection-quiz.md)
