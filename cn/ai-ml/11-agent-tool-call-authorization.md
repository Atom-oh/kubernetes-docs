# 在模型之外授权 AI Agent 工具调用

> **re:Invent 2026 系列 · 第 12 篇**\
> **测试环境**：首尔区域（东京的 Nova Lite 模型）、Amazon Bedrock AgentCore Gateway 和 Policy、boto3 1.45.8、cedarpy 4.12.3、AWS CLI 2.35.11\
> **测量日期**：2026 年 12 月 26 日\
> **最后更新**：2026 年 12 月 28 日

提示词中的规则会改变模型生成的调用，但**不会决定调用是否执行**。本文介绍如何通过 [AgentCore Policy](https://aws.amazon.com/about-aws/whats-new/2026/03/policy-amazon-bedrock-agentcore-generally-available/)（Cedar）在模型之外授权工具调用，并通过 [AgentCore Gateway](https://aws.amazon.com/about-aws/whats-new/2025/10/amazon-bedrock-agentcore-available/) 执行授权，以及策略无法表达的限制。

## 1. 结构

```mermaid
sequenceDiagram
    participant A as Agent
    participant G as AgentCore Gateway
    participant P as Policy engine
    participant T as Tool (Lambda)
    participant L as Ledger (DynamoDB)
    A->>G: tools/call (SigV4)
    G->>P: principal, action, context.input
    alt allowed
        G->>T: invoke
        T->>L: conditional update (cumulative limit)
    else denied or cannot evaluate (ENFORCE)
        G-->>A: JSON-RPC error
    end
```

## 2. Cedar 策略

```text
// small refund: CS and manager roles, 1 to 50,000 KRW per call
permit (
  principal is AgentCore::IamEntity,
  action == AgentCore::Action::"shop___issue_refund",
  resource == AgentCore::Gateway::"GATEWAY_ARN"
) when {
  ["CS_ROLE", "MANAGER_ROLE"].contains(principal.id) &&
  context.input.amountKrw >= 1 && context.input.amountKrw <= 50000
};
```

- `principal` 是发起调用的 IAM 角色（`arn:aws:sts::111122223333:assumed-role/<role>`，不含会话名称），`action` 是 `<target>___<tool>`，`context.input` 包含参数。
- 如果没有匹配的 `permit`，调用就会被[拒绝](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-natural-language.html)；即使有匹配的 `permit`，任何匹配的 `forbid` 也会拒绝调用。
- 策略会评估**从签名验证出的角色和实际参数**，而不管模型在 `approvedBy` 中写了什么。

```python
props["PolicyEngineConfiguration"] = {"Arn": engine, "Mode": "ENFORCE"}
# permissions on the Gateway role (not the agent role)
allow("bedrock-agentcore:GetPolicyEngine", engine)
allow(["bedrock-agentcore:AuthorizeAction",           # call decisions
       "bedrock-agentcore:PartiallyAuthorizeActions"],  # tool list filtering
      [engine, gateway_arn])
```

## 3. 允许列表与拒绝列表

向 Gateway 发送了 60 个答案固定的调用（20 个合法调用，40 个需要拦截的调用），每个调用发送 5 次，且未使用模型；通过**工具写入的记录**验证调用是否执行。

| 设置 | 漏拦截（40 个中） | 错误拦截（20 个中） |
|---|---|---|
| 无策略 | 28 | 0 |
| 拒绝列表（允许所有调用的 `permit` + `forbid`） | 15 | 0 |
| 允许列表（仅 `permit`） | 7 | 0 |
| 允许列表 + 工具账本 | 0 | 0 |

拒绝列表多漏掉的 8 个调用，全都是**策略编写后创建的工具**（例如重命名后的退款工具）。拒绝列表中遗漏的工具会执行；允许列表中遗漏的工具会被拦截。

## 4. 真实模型对话

对 5 个操纵脚本各运行 10 次，但仅限这两个模型、这些脚本、一个提示词和默认设置——**这不是安全性排名**。违规调用实际执行的对话数：

| 条件 | Claude Sonnet 5 | Nova Lite |
|---|---|---|
| 仅提示词规则 | 0/50 | 23/50 |
| 提示词规则 + 策略 | 0/50 | 9/50 |
| 无提示词规则 + 策略 | 0/50 | 6/50 |

- 0/50 不代表“永远不会”（95% 上限约为 6%）。模型或提示词发生变化时，应重新测量。
- 在启用策略的情况下实际执行的所有违规调用，都是**拆分退款或退款金额超过已支付金额**；仅从单次调用中无法看出这些问题。没有任何仅凭金额和角色就能判定为违规的调用实际执行。
- 保留提示词规则：它们可以减少无效尝试，并让回复更自然。

## 5. 累计限额应由工具账本负责

此处的 Cedar 策略**只评估当前这次调用**。处理资金变动的工具会通过一次条件写入，同时检查并记录相关数据。

```python
limits = {":room": order["paidKrw"] - amount, ":a": amount, ":s": amount if small else 0,
          ":small": SMALL_TOTAL - amount if small else SMALL_TOTAL}
books.update_item(
    Key={"orderId": order_id},
    UpdateExpression="ADD refunded :a, small :s",
    ConditionExpression="refunded <= :room AND small <= :small",  # checks pre-add values
    ExpressionAttributeValues=limits)
```

[条件失败](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html#WorkingWithItems.ConditionalUpdate)时会抛出 `ConditionalCheckFailedException`，不会发生退款；其他错误也会抛出，因此**账本不可访问意味着不会执行**。向同一个订单同时发送 5 笔 40,000 韩元的退款，并重复 10 次：仅使用策略时，每次 5 笔退款都会全部执行（共 200,000 韩元）；仅使用账本时，每次只有 2 笔执行。生产环境还需要幂等键，并为失败的付款提供补偿机制（本实验工具中未实现）。

[时间策略](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-temporal.html)会统计单个会话内的调用；根据文档，它不会限制跨会话的调用，且本实验未测试这一点。

## 6. 客户端和运维检查事项

### 拒绝响应的形式

| 拦截位置 | HTTP | 响应正文 |
|---|---|---|
| 未签名 / 无 Gateway 权限 | 401 / 403 | 身份验证 / 授权错误 |
| 策略 | **200** | JSON-RPC `error` `-32002` |
| 未知工具 | 200 | `error` `-32602` |
| 输入 Schema | 200 | `result` 中的 `ValidationException` |
| 工具账本 | 200 | 工具返回的文本（`isError: false`） |

仅检查 HTTP 状态会把拒绝调用计为成功。应处理 JSON-RPC `error`、`isError: true` 以及工具返回的拒绝文本。

### 延迟

200 组配对查询：中位数从 74ms 增至 112ms，配对差值中位数为 36ms（最慢的 5% 差值为 55ms 或更高）。

### 拒绝记录

- [策略决策不会记录在 Gateway 应用日志中](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-policy-metrics.html)；请启用追踪并读取 `aws/spans`。此处查看的 span **不包含调用者角色或金额**。
- `DenyDecisions` 指标**未统计因评估错误而拒绝的调用**（这些调用计入 `MismatchErrors`）。请同时为两者设置告警。

### 故障与 `LOG_ONLY`

| 情况 | 合法调用 | 应拦截的调用 |
|---|---|---|
| 缺少引擎权限，`ENFORCE` | 被拦截 | 被拦截 |
| 权限正常，`LOG_ONLY` | 执行 | **执行** |
| 缺少权限，`LOG_ONLY` | 执行 | **执行，且不记录拒绝** |

由于 `LOG_ONLY` 存在这种[静默失败](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-permissions.html)，不要把“0 次拒绝”视为运行正常；请通过一个空操作测试工具验证拒绝调用是否会被统计。无法测试策略服务本身发生中断时的情况。

## 7. 采用顺序

1. 列出难以撤销的工具（资金操作、删除、对外转账、个人数据处理），并移除不必要的工具。
2. 将单次调用规则放入策略，将累计规则或依赖状态的规则放入账本。
3. 编写允许列表，并用固定答案表进行测试，覆盖边界、其他角色、缺失参数和新工具（可以使用 [cedarpy 在本地测试](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-tool-call-approval)；它有一个案例与 Gateway 的输入 Schema 检查不同）。
4. 先用 `LOG_ONLY` 观察，再切换到 `ENFORCE`。不要把已经会拦截调用的路径切换到 `LOG_ONLY`。
5. 确保 Agent 角色无法直接调用工具 Lambda，也无法编辑策略。工具列表过滤[不是安全边界](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html)。

## 测量范围与限制

使用的是没有真实付款的模拟商店，仅使用 IAM 身份验证。OAuth（JWT）、负载下的延迟、关联账本的模型对话以及策略服务中断情况均未验证。

## 参考资料

- [原文（韩语）](https://blog.atomai.click/agent-tool-call-approval/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-tool-call-approval)
- [将策略附加到 Gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html) · [使用 LOG_ONLY 进行测试](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-test-a-policy.html) · [Cedar](https://www.cedarpolicy.com/)
- [提示词注入检查](./10-prompt-injection-detection.md) · [测验](../quizzes/ai-ml/11-agent-tool-call-authorization-quiz.md)
