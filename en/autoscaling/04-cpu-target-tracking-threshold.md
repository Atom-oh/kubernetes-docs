# Setting a CPU Target Tracking Threshold by Measurement

> **re:Invent 2026 Series · Part 25**\
> **Test environment**: Seoul Region, `m7g`, `m8g`, `m9g`, `m7i` xlarge (5 new servers per type), PostgreSQL 18.7 reads and a Go web load\
> **Measured**: December 26, 2026\
> **Last Updated**: December 28, 2026

A CPU target is not a fixed constant; it follows from a **latency limit**, the **time until new capacity answers** and the **request growth rate**. This page uses EC2 Auto Scaling groups; for Kubernetes scaling signals see [KEDA](./01-keda.md) and [Karpenter](./02-karpenter.md).

## 1. vCPUs and utilization

An Intel `m7i` vCPU is an SMT thread; a Graviton vCPU is a physical core (`lscpu | grep 'Thread(s) per core'`). Two threads of one core delivered 1.26–1.29× in a `taskset` test. At 50% CPU on PostgreSQL, `m7i` already used 57% of its maximum throughput and `m9g` 50% (web 52% and 47%). **Measure in requests rather than reading CPU% as remaining capacity.**

## 2. Throughput and latency

| Maximum throughput | m8g → m9g | Per dollar |
|---|---|---|
| Web | +33% | +22% |
| PostgreSQL reads | +35% | +24% |

| Web p99 (median of 3) | CPU 50% | 70% | 85% | 90% |
|---|---|---|---|---|
| `m7i` | 4.6 ms | 8.4 ms | 16.7 ms | 24.2 ms |
| `m9g` | 2.6 ms | 5.9 ms | 11.0 ms | 13.4 ms |

`m9g` had lower latency up to 80% CPU; at 85% and above the two ranges overlapped. The highest CPU meeting a 10 ms web p99 was 80% (`m9g`) and 61–69% (`m7i`); at 5 ms, 60–61% and 48–49%. These are read-only, CPU-bound loads, not a product ranking.

## 3. Time until a new server answers

```mermaid
flowchart LR
    M[3 one-minute<br/>or 3 ten-second points] --> A[Alarm] --> E[Instance starts] --> R[First response]
```

| Metric (3 runs each) | Median from load to first response |
|---|---|
| 1 minute | 5 min 4 s |
| [10-second CPU](https://aws.amazon.com/about-aws/whats-new/2026/11/ec2-performance-status-checks/) | 1 min 12 s |

Most of it was detection; alarm to first response took 12–20 s (a single-binary app). Add your application's start time. Conditions: target 50%, one `m9g`, load around low-80s percent CPU (estimated); detection can take longer when load barely exceeds the target. Starting at 85% CPU with requests growing 5% per minute, `m9g` p99 doubled at 90–150 s and reached 0.4–1.9 s after five minutes.

```bash
aws ec2 create-metric-category --metrics CPUUtilization10Sec   # returns mc-...
# launch template: "Monitoring": {"Enabled": true, "MetricCategoryIds": ["mc-..."]}
# Attach to instances already running (documented method; not run in the post)
aws ec2 monitor-instances --instance-ids i-... --metric-category-ids mc-...
aws autoscaling put-scaling-policy --auto-scaling-group-name my-asg \
  --policy-name cpu --policy-type TargetTrackingScaling \
  --target-tracking-configuration '{"PredefinedMetricSpecification":
    {"PredefinedMetricType":"ASGAverageCPUUtilizationHighResolution"},"TargetValue":75}'
aws cloudwatch describe-alarms --alarm-name-prefix TargetTracking-my-asg \
  --query 'MetricAlarms[].[MetricName,StateValue]' --output text
```

`instance.cpu.utilization` is the OpenTelemetry name; choosing it left the alarm in `INSUFFICIENT_DATA` and nothing scaled. Check alarm state after creating a policy. Detailed monitoring and high-resolution alarms add [CloudWatch charges](https://aws.amazon.com/cloudwatch/pricing/). [Instance warmup](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-scaling-target-tracking.html) is not enabled by default.

## 4. Choosing the threshold

1. Set a p99 limit.
2. Measure CPU 50–95% with an open loop (Poisson arrivals, latency from the scheduled time) and find the highest **request rate** within the limit.
3. Compute `min(R ÷ (1 + g×t), R × (N−1)/N)`: R is the highest request rate within the limit, g growth per minute, t minutes of waiting, and the second term covers losing one of N servers.
4. The CPU at that rate is your target.

Example (a single request lighter than the §2 web load, on one `m9g`): of seven steps (50–95%), the highest within a 10 ms p99 was 13,754 req/s (85% CPU); with 5 minutes at 5% per minute that is 11,003 req/s, a **69%** target. With the 10-second metric (1.3 min) it was 80%, and with a 5 ms limit 49%. For the §2 web load (`m9g`, 10 ms p99) it was 65% with the 1-minute metric and 75% with the 10-second metric.

Verify the load generator too. A Go generator sent requests 1.8–2.3 ms late at p99 until `GOMAXPROCS` was raised, which looked like server latency. Record **on-schedule delivery**, not just generator CPU headroom. Do not run maximum-load tests on production servers.

## 5. When not to use 85%

At re:Invent 2026, AWS [CMP358](https://youtu.be/vXMzY7Bjr34) suggested that Graviton fleets can wait until 85–90% CPU to scale. Do not apply that as is with:

- tight latency limits
- slow starts or sudden spikes
- very few servers
- disk, network or connections saturating before CPU
- single-threaded load
- groups mixing SMT and physical-core servers

The first three rest on measurement and calculation, the last three on principle.

## References

- [Source article (Korean)](https://blog.atomai.click/graviton5-cpu-threshold/) · [Scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/graviton5-cpu-threshold)
- [M9g availability](https://aws.amazon.com/about-aws/whats-new/2026/06/ec2-m9g-m9gd-instances-graviton5-processors-available/) · [High-resolution scaling](https://docs.aws.amazon.com/autoscaling/ec2/userguide/policy-creating-high-resolution-metrics.html)
- [Quiz](../quizzes/autoscaling/04-cpu-target-tracking-threshold-quiz.md)
