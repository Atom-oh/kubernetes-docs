# CPU 목표 추적의 확장 기준을 측정으로 정하는 방법

> **re:Invent 2026 시리즈 · 25편**\
> **측정 환경**: 서울 리전, `m7g`·`m8g`·`m9g`·`m7i` xlarge(종류별 새 서버 5대), PostgreSQL 18.7 읽기와 Go 웹 부하\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

CPU 목표값은 고정 상수가 아니라 **지연 한도**, **새 용량이 답하기까지의 시간**, **요청 증가율**로 정합니다. 이 문서는 EC2 Auto Scaling 그룹을 기준으로 하며 Kubernetes의 확장 신호는 [KEDA](./01-keda.md)·[Karpenter](./02-karpenter.md)를 참고합니다.

## 1. vCPU와 CPU 사용률

Intel `m7i`의 vCPU는 SMT thread이고 Graviton의 vCPU는 물리 core입니다(`lscpu | grep 'Thread(s) per core'`). 같은 core의 두 thread는 `taskset` 실험에서 1.26~1.29배였습니다. PostgreSQL에서 CPU 50%일 때 `m7i`는 최대 처리량의 57%, `m9g`는 50%였습니다(웹 52%·47%). **CPU %를 남은 용량으로 읽지 말고 요청 수로 측정합니다.**

## 2. 처리량과 지연

| 최대 처리량 | m8g → m9g | 1달러당 |
|---|---|---|
| 웹 | +33% | +22% |
| PostgreSQL 읽기 | +35% | +24% |

| 웹 p99(3대 중앙값) | CPU 50% | 70% | 85% | 90% |
|---|---|---|---|---|
| `m7i` | 4.6 ms | 8.4 ms | 16.7 ms | 24.2 ms |
| `m9g` | 2.6 ms | 5.9 ms | 11.0 ms | 13.4 ms |

`m9g`는 CPU 80%까지 `m7i`보다 낮은 지연이었지만 85% 이상에서는 두 종류 값이 겹쳤습니다. 웹 p99 한도 10 ms를 지킨 최고 CPU는 `m9g` 80%, `m7i` 61~69%였고 5 ms에서는 60~61%와 48~49%였습니다. 읽기 전용·CPU bound 부하의 결과이며 제품 순위가 아닙니다.

## 3. 새 서버까지의 시간

```mermaid
flowchart LR
    M[1분 지표 3회<br/>또는 10초 지표 3회] --> A[경보] --> E[Instance 시작] --> R[첫 응답]
```

| 지표(각 3회) | 부하 시작 → 첫 응답 중앙값 |
|---|---|
| 1분 | 5분 4초 |
| [10초 CPU](https://aws.amazon.com/about-aws/whats-new/2026/11/ec2-performance-status-checks/) | 1분 12초 |

대부분은 감지 시간이고 경보 뒤 첫 응답은 12~20초였습니다(앱이 단일 binary). 앱 기동이 길면 더합니다. 조건은 목표 50%, `m9g` 1대, 부하 CPU 80%대 초반(추정)입니다. 부하가 목표를 조금만 넘으면 감지가 더 길어질 수 있습니다. CPU 85%에서 분당 5%씩 요청이 늘자 `m9g` p99는 90~150초에 두 배가 됐고 5분 뒤 0.4~1.9초였습니다.

```bash
aws ec2 create-metric-category --metrics CPUUtilization10Sec   # mc-... 반환
# launch template: "Monitoring": {"Enabled": true, "MetricCategoryIds": ["mc-..."]}
# 이미 실행 중인 instance에도 연결 (원문에서 직접 실행하지 않은 문서 방법)
aws ec2 monitor-instances --instance-ids i-... --metric-category-ids mc-...
aws autoscaling put-scaling-policy --auto-scaling-group-name my-asg \
  --policy-name cpu --policy-type TargetTrackingScaling \
  --target-tracking-configuration '{"PredefinedMetricSpecification":
    {"PredefinedMetricType":"ASGAverageCPUUtilizationHighResolution"},"TargetValue":75}'
aws cloudwatch describe-alarms --alarm-name-prefix TargetTracking-my-asg \
  --query 'MetricAlarms[].[MetricName,StateValue]' --output text
```

`instance.cpu.utilization`은 OpenTelemetry용 이름이라, 고르면 경보가 `INSUFFICIENT_DATA`로 남아 확장되지 않았습니다. 정책을 만든 뒤 경보 상태를 확인합니다. 상세 모니터링과 고해상도 경보는 [CloudWatch 요금](https://aws.amazon.com/cloudwatch/pricing/)이 붙습니다. [Instance warmup](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-scaling-target-tracking.html)은 기본으로 켜져 있지 않습니다.

## 4. 기준 정하기

1. p99 한도를 정합니다.
2. open loop(Poisson 도착, 보내기로 한 시각 기준)로 CPU 50~95%를 측정하고 한도를 지킨 최대 **요청 수**를 찾습니다.
3. `min(R ÷ (1 + g×t), R × (N−1)/N)`을 구합니다. R은 한도를 지킨 최대 요청 수, g는 분당 증가율, t는 대기 분이며 뒤 항은 N대 중 1대를 잃는 조건입니다.
4. 그 요청 수의 CPU가 목표값입니다.

예(§2의 web 부하보다 가벼운 단일 요청, `m9g` 1대): 7개 단계(50~95%) 중 p99 10 ms를 지킨 최고 13,754 req/s(CPU 85%), 5분·분당 5%면 11,003 req/s → **69%**. 10초 지표(1.3분)면 80%, 5 ms 한도면 49%였습니다. §2의 web 부하에서는(`m9g`, p99 10 ms) 1분 지표 65%, 10초 지표 75%였습니다.

부하 생성기도 검증합니다. Go 생성기는 `GOMAXPROCS`를 늘리기 전에 요청이 p99 1.8~2.3 ms 늦게 나가 서버 지연처럼 보였습니다. CPU 여유뿐 아니라 **예정 시각 준수**를 기록합니다. 운영 서버에는 최대 부하 측정을 하지 않습니다.

## 5. 85%를 그대로 쓰면 안 되는 경우

AWS는 re:Invent 2026 [CMP358](https://youtu.be/vXMzY7Bjr34)에서 Graviton은 CPU 85~90%까지 확장을 기다려도 된다고 제안했습니다. 다음 경우에는 그대로 쓰지 않습니다.

- 지연 한도가 빠듯할 때
- 기동이 느리거나 부하가 급증할 때
- 서버가 몇 대뿐일 때
- CPU보다 disk, network, connection이 먼저 막힐 때
- single thread 부하
- SMT와 물리 core 서버를 섞은 그룹

앞의 셋은 측정·계산, 뒤의 셋은 원리에 근거한 판단입니다.

## 참고 자료

- [원문](https://blog.atomai.click/graviton5-cpu-threshold/) · [script와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/graviton5-cpu-threshold)
- [M9g 출시](https://aws.amazon.com/about-aws/whats-new/2026/06/ec2-m9g-m9gd-instances-graviton5-processors-available/) · [고해상도 지표 확장](https://docs.aws.amazon.com/autoscaling/ec2/userguide/policy-creating-high-resolution-metrics.html)
- [퀴즈](../quizzes/autoscaling/04-cpu-target-tracking-threshold-quiz.md)
