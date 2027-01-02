# 通过测量设定 CPU 目标跟踪阈值

> **re:Invent 2026 系列 · 第 25 篇**\
> **测试环境**：首尔区域，`m7g`、`m8g`、`m9g`、`m7i` xlarge（每种类型新增 5 台服务器），PostgreSQL 18.7 读负载和 Go Web 负载\
> **测量日期**：2026 年 12 月 26 日\
> **最后更新**：2026 年 12 月 28 日

CPU 目标不是固定常数；它取决于**延迟上限**、**新容量开始响应所需的时间**以及**请求增长率**。本文使用 EC2 Auto Scaling 组；有关 Kubernetes 扩缩容信号，请参阅 [KEDA](./01-keda.md) 和 [Karpenter](./02-karpenter.md)。

## 1. vCPU 与利用率

Intel `m7i` 的一个 vCPU 是一个 SMT 线程；Graviton 的一个 vCPU 是一个物理核心（`lscpu | grep 'Thread(s) per core'`）。在 `taskset` 测试中，同一核心的两个线程达到 1.26–1.29 倍的性能。在 PostgreSQL CPU 利用率为 50% 时，`m7i` 已使用其最大吞吐量的 57%，而 `m9g` 为 50%（Web 分别为 52% 和 47%）。**应以请求量进行测量，而不要把 CPU% 当作剩余容量来解读。**

## 2. 吞吐量与延迟

| 最大吞吐量 | m8g → m9g | 每美元 |
|---|---|---|
| Web | +33% | +22% |
| PostgreSQL 读取 | +35% | +24% |

| Web p99（3 次测量的中位数） | CPU 50% | 70% | 85% | 90% |
|---|---|---|---|---|
| `m7i` | 4.6 ms | 8.4 ms | 16.7 ms | 24.2 ms |
| `m9g` | 2.6 ms | 5.9 ms | 11.0 ms | 13.4 ms |

在 CPU 利用率不超过 80% 时，`m9g` 的延迟较低；达到 85% 及以上时，两者的区间出现重叠。满足 Web p99 为 10 ms 的最高 CPU 利用率是 `m9g` 的 80% 和 `m7i` 的 61–69%；若上限为 5 ms，则分别为 60–61% 和 48–49%。这些是只读、受 CPU 限制的负载测试结果，并非产品排名。

## 3. 新服务器开始响应所需的时间

```mermaid
flowchart LR
    M[3 one-minute<br/>or 3 ten-second points] --> A[Alarm] --> E[Instance starts] --> R[First response]
```

| 指标（各运行 3 次） | 从产生负载到首次响应的中位时间 |
|---|---|
| 1 分钟 | 5 分 4 秒 |
| [10 秒 CPU](https://aws.amazon.com/about-aws/whats-new/2026/11/ec2-performance-status-checks/) | 1 分 12 秒 |

大部分时间耗在检测上；从告警触发到首次响应用了 12–20 秒（单二进制应用）。还要加上应用自身的启动时间。测试条件：目标为 50%，一台 `m9g`，负载约为 CPU 利用率 80% 出头（估算）；当负载仅略高于目标时，检测可能需要更长时间。在 CPU 利用率为 85%、请求以每分钟 5% 的速度增长时，`m9g` 的 p99 在 90–150 秒时翻倍，五分钟后达到 0.4–1.9 秒。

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

`instance.cpu.utilization` 是 OpenTelemetry 中的名称；选择它会导致告警处于 `INSUFFICIENT_DATA` 状态，且不会触发任何扩缩容。创建策略后，请检查告警状态。详细监控和高分辨率告警会产生 [CloudWatch 费用](https://aws.amazon.com/cloudwatch/pricing/)。[实例预热](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-scaling-target-tracking.html)默认未启用。

## 4. 选择阈值

1. 设定 p99 上限。
2. 使用开放环路负载（泊松到达，延迟从预定时间开始计算），测量 CPU 利用率为 50–95% 时的情况，并找出符合上限的最高**请求速率**。
3. 计算 `min(R ÷ (1 + g×t), R × (N−1)/N)`：R 是符合上限的最高请求速率，g 是每分钟的增长率，t 是等待时间（分钟）；第二项用于覆盖 N 台服务器中损失一台的情况。
4. 该请求速率对应的 CPU 利用率就是你的目标。

示例（单个请求的负载比第 §2 节中的 Web 负载更轻，在一台 `m9g` 上）：七个测试档位（50–95%）中，符合 10 ms p99 上限的最高值为 13,754 req/s（CPU 利用率 85%）；若按每分钟 5% 的速度增长，并等待 5 分钟，则该值为 11,003 req/s，对应的目标为 **69%**。使用 10 秒指标（1.3 分钟）时，目标为 80%；若上限为 5 ms，则为 49%。对于第 §2 节中的 Web 负载（`m9g`，10 ms p99），使用 1 分钟指标时目标为 65%，使用 10 秒指标时目标为 75%。

也要验证负载生成器。某个 Go 生成器的请求在 p99 时延迟了 1.8–2.3 ms，直到提高 `GOMAXPROCS` 后才恢复，这看起来像是服务器延迟。记录**按计划时间发送的请求**，而不仅仅是生成器的 CPU 余量。不要在生产服务器上运行最大负载测试。

## 5. 不宜使用 85% 的情况

在 re:Invent 2026 上，AWS 的 [CMP358](https://youtu.be/vXMzY7Bjr34) 建议 Graviton 服务器群可以等到 CPU 利用率达到 85–90% 再扩缩容。以下情况不要直接套用这一建议：

- 延迟上限严格
- 启动缓慢或负载突然飙升
- 服务器数量很少
- CPU 饱和之前，磁盘、网络或连接已达到饱和
- 单线程负载
- 服务器群混用了 SMT 和物理核心服务器

前三项依据测量和计算，后三项依据原理。

## 参考资料

- [来源文章（韩语）](https://blog.atomai.click/graviton5-cpu-threshold/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/graviton5-cpu-threshold)
- [M9g 可用性](https://aws.amazon.com/about-aws/whats-new/2026/06/ec2-m9g-m9gd-instances-graviton5-processors-available/) · [高分辨率扩缩容](https://docs.aws.amazon.com/autoscaling/ec2/userguide/policy-creating-high-resolution-metrics.html)
- [测验](../quizzes/autoscaling/04-cpu-target-tracking-threshold-quiz.md)
