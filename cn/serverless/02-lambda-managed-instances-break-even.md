# Lambda Managed Instances 的盈亏平衡点

> **re:Invent 2026 系列 · 第 24 篇**\
> **测试环境**：首尔区域，三台 `m8g.large`，2,048 MB 函数，Node.js 24，arm64\
> **测量时间**：2026 年 12 月 26 日\
> **最后更新**：2026 年 12 月 28 日

[Lambda Managed Instances](https://docs.aws.amazon.com/lambda/latest/dg/lambda-managed-instances.html) 在您账户中的 EC2 实例上运行函数；您需要支付实例运行时间费用，外加 15% 的管理费。请按**平均并发数**（每秒调用次数 × 持续时间）比较，而不是按利用率百分比。所有费用均根据公开的按需价格**计算**，并非账单金额。

## 1. 盈亏平衡点

```text
3 instances $0.3807/h ÷ one 2,048 MB function $0.0960/h ≈ 3.97 concurrent executions
```

- 如果目前 512 MB 就够用，盈亏平衡点会升至 **15.9**（Managed Instances 的最低规格为 2 GB）。
- 默认最小容量为 3 个实例和 3 个执行环境。可以缩至零，但扩缩回去需要几分钟，在此期间会返回 429。
- 在实例数量不变的情况下，每个执行环境增加槽位数不会改变盈亏平衡并发数，只会改变显示的利用率。

## 2. 配置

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

`MaxVCpuCount` 限制容量提供程序占用的 EC2 配额。CloudFormation 会在部署时发布一个版本（`$LATEST.PUBLISHED`），因此在模板中添加 `AWS::Lambda::Version` 会启动第二组执行环境（测试中为 6 个实例）。

## 3. 结果（4 ms CPU 时间，加上 195 ms 等待）

一个槽位代表一个并发请求位置：3 个执行环境 × 16 = 48 个槽位。

| 槽位利用率 | 结果 |
|---|---|
| 5% | 标准 Lambda 更便宜 |
| 13%、30%、60% | Managed Instances 更便宜（与 2,048 MB 相比） |
| 30% | 标准 512 MB（每百万次调用 1.54 美元）比 Managed（1.66 美元）更便宜 |

p50 为 213–216 ms，p99 为 223–229 ms，未显示出差异。允许扩缩后，60% 的利用率无法维持：从全新启动开始时降至 45%（4 个实例），突发流量过后则降至 30%（6 个实例，达到 `MaxVCpuCount: 12` 上限）。估算时请使用 **45% 或更低**（每种情况各观察一次）。扩缩时，启动 EC2 需要 13–16 秒，新执行环境就绪则需要约一分钟。

## 4. CPU 密集型函数

在 CPU 工作时间为 46 ms、处理程序利用率目标为 30%（实测 33.8%）时，**27.7% 的请求返回了 429**，处理程序外的时间 p50 为 285 ms：CPU 首先耗尽。CloudWatch 将 934 个 429 归因于 CPU，将 1,285 个归因于并发（2,401 个中有 182 个未注明原因）。所需 vCPU 数 ≈ 每秒调用次数 × CPU 秒数（72 × 0.046 = 3.3；三个执行环境共有 3 个）。请测量调用方延迟，因为处理程序内部的耗时不会反映排队时间。

## 5. 429 和溢出

```js
try {
  return await invoke(managed, event);
} catch (e) {
  if (e.name !== 'TooManyRequestsException') throw e;  // spill only on 429
  return await invoke(standard, event);
}
```

在持续过载时，**立即溢出**比先重试三次带来的延迟更低（+10.6 ms 对比 +186.9 ms），而溢出率相近（31.3% 对比 30.0%）。超时或其他错误时不要溢出，因为请求可能已经执行。使用 `maxAttempts: 1` 控制 SDK 重试。溢出的请求会占用账户并发额度，因此请检查可用余量。

## 6. 迁移前须知

- 一个执行环境会处理多个请求，因此在 Node.js 等多线程运行时中，全局变量里的请求值会相互混杂（Python 使用独立进程）：20 名用户发出的 200 次调用中，有 170 次拿到了其他用户的数据（标准 Lambda 为 0 次）。所有运行时都会共享 `/tmp`。
- 超出超时时间的代码不会被强制停止；请检查 `context` 中的剩余时间（文档说明，未测试）。
- 请将 VPC 网络路径（NAT 或 VPC 端点）计入成本。EC2 折扣不适用于管理费。
- 计算器：[`breakeven.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-managed-instances-break-even/scripts)。示例：每月 8,000 万次调用、200 ms、2 GB、峰值为 2 倍时，Managed 估算费用为 305.37 美元，标准版为 442.67 美元（估算已包含 11.49 美元的实例磁盘费用，参数为 `--ebs-gb 42`）。上文的 3.97 和 15.9 未计入磁盘费用。如果峰值为 6 倍的实例集群整月运行（假设槽位利用率为 45%），则不存在盈亏平衡点；如果每天仅有一小时运行 6 倍峰值，估算费用约为 317 美元，低于标准版的约 443 美元。

## 限制

仅测试了一个函数、三台实例和一天时间。未测试其他实例类型和语言、真实数据库、可用区故障以及 Savings Plans 账单。

## 参考资料

- [源文章（韩语）](https://blog.atomai.click/lambda-managed-instances-break-even/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-managed-instances-break-even)
- [扩缩](https://docs.aws.amazon.com/lambda/latest/dg/lambda-managed-instances-scaling.html) · [定价](https://aws.amazon.com/lambda/pricing/) · [测验](../quizzes/serverless/02-lambda-managed-instances-break-even-quiz.md)
