# Lambda Managed Instances의 손익분기

> **re:Invent 2026 시리즈 · 24편**\
> **측정 환경**: 서울 리전, `m8g.large` 3대, 함수 2,048 MB, Node.js 24, arm64\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

[Lambda Managed Instances](https://docs.aws.amazon.com/lambda/latest/dg/lambda-managed-instances.html)는 계정의 EC2 instance에서 함수를 실행하며 instance 시간과 15% 관리비를 냅니다. 비교 기준은 "사용률 %"가 아니라 **평균 동시 실행**(초당 호출 × 실행 시간)입니다. 모든 비용은 공개 온디맨드 단가로 **계산한 값**이며 청구액이 아닙니다.

## 1. 손익분기

```text
instance 3대 $0.3807/h ÷ 2,048 MB 함수 1개 $0.0960/h ≈ 3.97 동시 실행
```

- 현재 512 MB로 충분한 함수라면 손익분기가 **15.9**로 멀어집니다(Managed Instances 최소 메모리 2 GB).
- 최소 capacity는 기본적으로 instance 3대·환경 3개입니다. 0으로 줄일 수 있지만 다시 늘어나는 몇 분 동안 429가 납니다.
- 환경당 slot을 늘려도 대수가 같으면 손익분기 동시 실행은 같고, 표시되는 사용률만 바뀝니다.

## 2. 설정

```yaml
InstanceRequirements: { Architectures: [arm64], AllowedInstanceTypes: [m8g.large] }
CapacityProviderScalingConfig: { ScalingMode: Auto, MaxVCpuCount: 12 }
---
MemorySize: 2048
CapacityProviderConfig:
  LambdaManagedInstancesCapacityProviderConfig:
    CapacityProviderArn: !GetAtt Provider.Arn
    PerExecutionEnvironmentMaxConcurrency: 16
    ExecutionEnvironmentMemoryGiBPerVCpu: 2
FunctionScalingConfig: { MinExecutionEnvironments: 3, MaxExecutionEnvironments: 3 }
```

`MaxVCpuCount`로 계정의 EC2 quota 사용을 제한합니다. CloudFormation은 배포 때 실행용 version(`$LATEST.PUBLISHED`)을 만들므로 template에 `AWS::Lambda::Version`을 추가하면 실행 환경이 한 벌 더 생깁니다(측정에서는 instance 6대).

## 3. 측정 결과(4 ms CPU + 195 ms 대기)

여기서 slot은 환경 하나가 동시에 처리하는 요청 자리이며, 3개 환경 × 16 = 48개입니다.

| Slot 사용률 | 결과 |
|---|---|
| 5% | 일반 Lambda가 저렴 |
| 13%, 30%, 60% | Managed Instances가 저렴(2,048 MB 비교) |
| 30% | 일반 512 MB(100만 회 USD 1.54)가 Managed(1.66)보다 저렴 |

p50 213~216 ms, p99 223~229 ms로 차이가 없었습니다. 그러나 서버를 늘릴 수 있게 하면 60%가 유지되지 않고 처음 시작한 상태에서는 45%(4대), 몰리는 부하 직후(`MaxVCpuCount: 12`로 6대가 상한)에는 30%로 내려갔습니다. 계산에는 **45% 이하**를 씁니다(관찰 1회씩). 증설은 EC2 시작까지 13~16초, 새 환경 준비까지 약 1분이 걸렸습니다.

## 4. CPU bound 함수

46 ms CPU 작업에서 handler 사용률 목표 30%(실측 33.8%)에서 **429가 27.7%**였고 handler 밖 p50이 285 ms였습니다. CPU가 먼저 소진됩니다. CloudWatch에 남은 429 이유는 CPU 부족 934건, concurrency 부족 1,285건이었습니다(전체 2,401건 중 182건은 이유 없음). 필요한 vCPU ≈ 초당 호출 × CPU 초(72 × 0.046 = 3.3, 환경 3개는 3 vCPU). Handler 안 시간만 기록하면 대기를 놓치므로 호출자 지연도 측정합니다.

## 5. 429와 spillover

```js
try {
  return await invoke(managed, event);
} catch (e) {
  if (e.name !== 'TooManyRequestsException') throw e;  // 429만 넘긴다
  return await invoke(standard, event);
}
```

지속 overload에서는 **바로 넘기기**가 3회 재시도 후보다 지연이 적었고(+10.6 ms 대 +186.9 ms) 넘긴 비율은 비슷했습니다(31.3% 대 30.0%). Timeout이나 다른 오류는 이미 실행됐을 수 있어 넘기지 않습니다. SDK 자동 재시도는 `maxAttempts: 1`로 제어합니다. 넘긴 요청은 계정 concurrency를 쓰므로 한도 여유를 확인합니다.

## 6. 이관 전 확인

- 여러 요청이 한 환경을 쓰므로 Node.js처럼 thread를 쓰는 runtime에서는 전역 변수에 요청 값을 두면 섞입니다(Python은 동시 요청을 별도 process가 처리). 20명 동시 200회 호출에서 170회가 다른 사용자였습니다(일반 Lambda 0). `/tmp`는 모든 runtime에서 공유합니다.
- 제한 시간을 넘긴 code는 강제 종료되지 않으므로 `context`의 남은 시간을 확인합니다(문서, 미시험).
- VPC 경로(NAT 또는 VPC endpoint)를 비용에 포함합니다. 관리비에는 EC2 할인이 적용되지 않습니다.
- 계산기: [`breakeven.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-managed-instances-break-even/scripts). 예: 월 8,000만 회·200 ms·2 GB·peak 2배는 Managed USD 305.37, 일반 442.67(추정, instance disk `--ebs-gb 42`의 USD 11.49 포함). 위의 3.97과 15.9는 disk를 뺀 값입니다. Peak 6배 fleet을 한 달 내내 유지하면(slot 사용률 45% 가정) 손익분기가 없고, 하루 1시간만 6배면 약 USD 317로 일반(약 443)보다 낮게 추정됩니다.

## 한계

함수 하나, 3대, 하루의 측정입니다. 다른 instance type·언어, 실제 DB, AZ 장애, Savings Plans 청구액은 확인하지 않았습니다.

## 참고 자료

- [원문](https://blog.atomai.click/lambda-managed-instances-break-even/) · [script와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-managed-instances-break-even)
- [확장](https://docs.aws.amazon.com/lambda/latest/dg/lambda-managed-instances-scaling.html) · [요금](https://aws.amazon.com/lambda/pricing/) · [퀴즈](../quizzes/serverless/02-lambda-managed-instances-break-even-quiz.md)
