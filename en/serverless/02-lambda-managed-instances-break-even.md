# Break-Even for Lambda Managed Instances

> **re:Invent 2026 Series · Part 24**\
> **Test environment**: Seoul Region, three `m8g.large`, 2,048 MB function, Node.js 24, arm64\
> **Measured**: December 26, 2026\
> **Last Updated**: December 28, 2026

[Lambda Managed Instances](https://docs.aws.amazon.com/lambda/latest/dg/lambda-managed-instances.html) run functions on EC2 instances in your account; you pay instance time plus a 15% management fee. Compare by **average concurrency** (calls per second × duration), not by a utilization percentage. All costs are **calculated** from public On-Demand prices, not bills.

## 1. Break-even

```text
3 instances $0.3807/h ÷ one 2,048 MB function $0.0960/h ≈ 3.97 concurrent executions
```

- If 512 MB is enough today, break-even moves to **15.9** (the Managed Instances minimum is 2 GB).
- Minimum capacity is by default 3 instances and 3 environments. Scaling to zero is possible but returns 429 for the minutes it takes to scale back.
- More slots per environment with the same instance count keeps the same break-even concurrency and only changes the displayed utilization.

## 2. Configuration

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

`MaxVCpuCount` bounds how much of your EC2 quota the provider consumes. CloudFormation publishes a version (`$LATEST.PUBLISHED`) at deploy, so adding `AWS::Lambda::Version` to the template starts a second set of environments (6 instances in the test).

## 3. Results (4 ms CPU plus 195 ms wait)

A slot is one concurrent request position: 3 environments × 16 = 48 slots.

| Slot utilization | Result |
|---|---|
| 5% | Standard Lambda cheaper |
| 13%, 30%, 60% | Managed Instances cheaper (against 2,048 MB) |
| 30% | Standard 512 MB (USD 1.54 per million) beats Managed (1.66) |

p50 213–216 ms and p99 223–229 ms showed no difference. Once scaling was allowed, 60% did not hold: it fell to 45% (4 instances) from a fresh start and to 30% right after a burst (6 instances, the `MaxVCpuCount: 12` cap). Use **45% or lower** in estimates (one observation each). Scaling took 13–16 s to start EC2 and about a minute to ready a new environment.

## 4. CPU-bound functions

With 46 ms of CPU work, at a 30% handler utilization target (33.8% measured) **27.7% of requests got 429** and time outside the handler had a p50 of 285 ms: CPU ran out first. CloudWatch attributed 934 of the 429s to CPU and 1,285 to concurrency (182 of 2,401 had no reason). Required vCPUs ≈ calls per second × CPU seconds (72 × 0.046 = 3.3; three environments have 3). Measure caller latency, since in-handler time misses the queueing.

## 5. 429 and spillover

```js
try {
  return await invoke(managed, event);
} catch (e) {
  if (e.name !== 'TooManyRequestsException') throw e;  // spill only on 429
  return await invoke(standard, event);
}
```

Under sustained overload, **spilling immediately** added less latency than retrying three times first (+10.6 ms versus +186.9 ms) with a similar spill rate (31.3% versus 30.0%). Do not spill on timeouts or other errors, which may already have executed. Control SDK retries with `maxAttempts: 1`. Spilled requests use account concurrency, so check the headroom.

## 6. Before migrating

- One environment serves several requests, so on Node.js and other threaded runtimes, request values in globals mix (Python uses separate processes): 170 of 200 calls by 20 users got another user (standard Lambda 0). `/tmp` is shared on every runtime.
- Code that exceeds the timeout is not force-stopped; check the remaining time in `context` (documentation, not tested).
- Include the VPC path (NAT or VPC endpoints) in cost. EC2 discounts do not apply to the management fee.
- Calculator: [`breakeven.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-managed-instances-break-even/scripts). Example: 80 million calls a month, 200 ms, 2 GB, 2× peak gives USD 305.37 managed versus 442.67 standard (estimate, including USD 11.49 of instance disk, `--ebs-gb 42`). The 3.97 and 15.9 above exclude disk. If a 6× peak fleet runs all month (45% slot use assumed) there is no break-even; with a 6× peak for one hour a day the estimate is about USD 317, below standard at about 443.

## Limits

One function, three instances, one day. Other instance types and languages, a real database, AZ failure and Savings Plans bills were not checked.

## References

- [Source article (Korean)](https://blog.atomai.click/lambda-managed-instances-break-even/) · [Scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-managed-instances-break-even)
- [Scaling](https://docs.aws.amazon.com/lambda/latest/dg/lambda-managed-instances-scaling.html) · [Pricing](https://aws.amazon.com/lambda/pricing/) · [Quiz](../quizzes/serverless/02-lambda-managed-instances-break-even-quiz.md)
