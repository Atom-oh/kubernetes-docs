# 评估和验证 AI 智能体 API 调用就绪情况

> **re:Invent 2026 系列 · 第 31 篇**\
> **来源**：已发布的评分标准、AWS 文档以及系列文章中描述的配置\
> **范围**：AWS 文档将 `agentic-readiness-analysis` 定义标记为**抢先体验**，因此本文不复述系列文章中的运行结果（评分、发现数量、时间和成本测量值）。\
> **最后更新**：2026年12月28日

AWS Transform CLI（`atx ct`）检查给出的评分关注的是**智能体调用正在运行的系统时的安全性**。编码智能体能否在代码库中良好工作，是另一个问题。

## 1. 评分规则

标准问题的发现项会显示为 High/Medium/Low，评分**仅取决于 High 级别下 BLOCKER 和 RISK-SAFETY 项的数量**。Medium 或 Low 级别的发现项无论有多少都不计入评分。

| 评分 | BLOCKER | RISK-SAFETY |
|---|---:|---:|
| 智能体就绪 | 0 | 0 |
| 试点就绪 | 0 | 1–2 |
| 试点就绪（存在安全问题） | 0 | 3+ |
| 需要修复 | 1–2 | 任意数量 |
| 无法与智能体集成 | 3+ | 任意数量 |

不同来源的问题数量不同：公开评分标准中有 43 个，AWS 用户指南中有 56 个。

## 2. 运行检查

```bash
atx ct source add --name shop --provider local --path /work
atx ct discovery scan --source shop
atx ct analysis run --type agentic-readiness --source shop --repo shop::orders-api --wait --json
```

命令在本地运行，但模型位于 AWS 上，因此**它读取的代码会发送到 AWS**。运行过程可能会执行代码库的测试和检查脚本，因此请将其隔离：

```mermaid
flowchart LR
  R[Mount only the repository under test] --> C[Non-root, capabilities dropped, IMDS blocked container]
  K[2-hour temporary credentials, least-privilege role] --> C
  C --> A[AWS Transform]
```

请先查看跨区域推理和服务改进条款（选择退出需使用 AWS Organizations AI 退出策略）。`ATXCT_DO_NOT_LEARN=1` 不能替代该退出策略。

## 3. 评分无法回答的问题

- Medium 和 Low 级别的发现项不计入评分。如果未经批准就会改变状态的输入处理被归类为 Medium，评分不会因此改变。
- 已发布的标准中没有关于运行或测试说明、或 AGENTS.md 的问题。请单独检查编码智能体的就绪情况：在空环境中，仅使用文档记录的命令运行测试。
- 没有发现问题，不代表没有问题。

例如，对于以下代码，发送 `"draft": "true"`（字符串）会导致 `is True` 为 false，因此数量不超过审批限额的订单无需等待审批就会被确认。对于类型错误的值，应返回 422。

```python
waits = data.get("draft") is True or data["quantity"] > APPROVAL_ABOVE["orders:write"]
```

## 4. 验证发现项

不要仅凭报告文本就进行修复；**请通过请求复现每个发现项**。将请求保留为测试，修复后检查其响应是否改变，而不是看评分是否改变。

```mermaid
flowchart LR
  F[Finding] --> R[Reproduce with a request] --> T[Failing test] --> X[Fix] --> V[Replay the request]
```

## 5. 修复顺序

1. 至少运行检查两次，并合并发现项。
2. 用一个请求复现每个发现项，并将其保留为测试。
3. 缺少审批或授权的任何问题（无论严重程度如何）
4. 无法停止或撤销的任何操作：速率限制、密钥吊销、取消
5. 规范与实际行为之间的差异
6. 指标、事件、文档

无需使用该工具的检查：读取密钥在写入时会收到 403；可以禁用单个密钥；重复请求具有幂等性；返回 429 时附有重试指引；审批者可以查看自己审批的内容；拒绝自我审批；拒绝用字符串 `"true"` 替代布尔值 `true`；接受规范允许的值；撤销操作会留下审计记录。

## 6. 成本和限制

按智能体运行分钟数计费；费率请参阅[定价页面](https://aws.amazon.com/transform/pricing/)。并发智能体的运行时间会累加，因此请先查看单次运行的用量，再决定运行多少个。该定义处于抢先体验阶段，因此问题和规则可能会变化。

## 参考资料

- [AI 智能体就绪评分的衡量内容（韩语）](https://blog.atomai.click/ai-agent-readiness-grade/) · [脚本和报告](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-readiness-grade)
- [AWS Transform 持续现代化](https://docs.aws.amazon.com/transform/latest/userguide/continuous-modernization.html)
- [已发布的评分标准](https://github.com/aws-samples/sample-agentic-readiness-analysis-orchestrator)

[测验](../quizzes/ai-ml/14-agent-readiness-assessment-quiz.md)
