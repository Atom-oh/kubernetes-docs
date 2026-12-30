# AI 智能体清单与所有权管理

> **re:Invent 2026 系列 · 第 9 部分**\
> **测试环境**：东京区域（首尔不是受支持的 Agent Registry 区域）、Amazon Nova 2 Lite 和 gpt-oss-20b、AWS CLI 2.44.8、boto3 1.45.8\
> **测量日期**：2026 年 12 月 26 日\
> **最后更新**：2026 年 12 月 28 日

要回答“组织中运行着多少个 AI 智能体，以及每个智能体归谁所有”，需要对比**自动检测的注册表**与**调用记录**。本页报告这两份清单分别涵盖了哪些已知目标、遗漏了哪些目标，以及所有权管理和隔离情况。

## 1. 什么算作智能体

调用一次模型后就返回的函数不算智能体。必须存在一个**由模型选择下一步操作（工具）的循环**（re:Invent 2026 SEC398 采用相同标准）。

```python
for turn in range(4):
    r = c.converse(modelId=MODEL, messages=msgs, toolConfig=tools, inferenceConfig={"maxTokens": 300})
    m = r["output"]["message"]; msgs.append(m)
    calls = [b["toolUse"] for b in m["content"] if "toolUse" in b]
    if not calls:
        return {"model_calls": turn + 1, "tool_calls": used}
    used += len(calls)
    msgs.append(...)   # append tool results and call again
```

在 CloudTrail 中，智能体和一次性函数都会显示为 `Converse`，因此**仅凭记录无法区分两者**。

## 2. 两份清单的覆盖范围

| | AWS Agent Registry | CloudTrail |
|---|---|---|
| 内容 | 已注册和[自动检测](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection-resource-types.html)的资源（2026 年 8 月 31 日正式发布） | 调用过模型的角色（对于 Lambda，还包括函数） |
| 范围 | 仅支持的资源类型 | 无需设置即可查询 [90 天](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html)内 `bedrock-runtime` 上的 `Converse`、`ConverseStream`、`InvokeModel`、`InvokeModelWithResponseStream` |
| 遗漏项 | 不受支持的 Lambda、服务器 cron 作业等 | [双向流式传输和异步调用](https://docs.aws.amazon.com/bedrock/latest/userguide/logging-using-cloudtrail.html)、[`bedrock-mantle`](https://docs.aws.amazon.com/bedrock/latest/userguide/logging-cloudtrail-mantle.html)（数据事件）、外部模型 |

```mermaid
flowchart LR
    R[Agent Registry] --> J{compare}
    T[CloudTrail records] --> J
    J --> A[calls only: unregistered]
    J --> B[both: registered]
    J --> C[registry only: never called or other path]
    J --> D[neither: ask people]
```

## 3. 结果

我们依据[预先确定的判定标准](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/ai-agent-inventory/plan.md)，构建了 10 个智能体和 3 个非智能体（一个翻译函数、一个 MCP 工具服务器、一个 Gateway）。

- Registry 显示了 10 个智能体中的 3 个，CloudTrail 显示了 6 个，合计显示 7 个。仅在 CloudTrail 中找到的 4 个尚未注册；另有 3 个在两份清单中都未出现。
- Registry 中仅出现了 AgentCore Runtime 和 Gateway，其中包括一个从未被调用过的 Runtime。
- **每条自动创建记录的所有者字段都是空的。** 写在标签或描述中的所有权信息没有被带过来。
- MCP 工具服务器显示为 `recordType: AGENT`、`serverProtocol: MCP`（文档有说明；用户可以将其改为 `MCP`）。
- 仅按角色对 CloudTrail 记录分组，会把 6 个智能体归并成 5 行（两个函数共用一个角色）。还应按会话和函数分组。

| 指标（中位数，最小值–最大值） | 时间 |
|---|---|
| Runtime 创建到在 Registry 中可见（5 次运行） | 77s（35–145） |
| Runtime 删除到从 Registry 中移除（5 次运行） | 93s（23–134） |
| 模型调用到在 CloudTrail 中可见（7 个目标，3 轮） | 85s（30–110） |

在启用自动检测之前就已存在的 3 个资源，**直到 22 分钟后才同时出现**（仅观察到一次）。刚启用后看到空列表，并不代表“一个也没有”。

## 4. 查明是谁创建了资源

从 `Converse` 事件中读取 `userIdentity.sessionContext.sessionIssuer.userName`（角色）和 `userIdentity.inScopeOf.credentialsIssuedTo`（函数 ARN）。

```bash
aws cloudtrail lookup-events --region ap-northeast-1 --no-paginate --max-results 1 \
  --lookup-attributes AttributeKey=EventName,AttributeValue=Converse \
  --query 'Events[0].CloudTrailEvent' --output text |
jq '{eventTime, eventName,
     role: .userIdentity.sessionContext.sessionIssuer.userName,
     function: .userIdentity.inScopeOf.credentialsIssuedTo,
     model: .requestParameters.modelId}'
```

不要仅仅因为 AgentCore Runtime 会话名称以 `AgentCore-` 开头，就相信它确实来自 AgentCore Runtime（这个名称可以被仿冒）。只有当 `invokedBy == "bedrock-agentcore.amazonaws.com"` 的 `AssumeRole` 记录中的角色、会话名称和签发时间都匹配时，才将其计为 Runtime 调用。创建者信息来自保留 90 天的 `CreateFunction*` 事件，部署工具会显示工具名称。**创建者是应该首先询问的人，但不一定是所有者。**

## 5. 所有者管理

在 Registry 的 `customMetadataSchemaConfiguration` `defaultSchema` 中将所有者设为必填字段，就可以只列出缺少所有者信息的记录。

```json
{"type": "object",
 "properties": {"owner": {"type": "string"}, "source_arn": {"type": "string"}},
 "required": ["owner"]}
```

```bash
aws agent-registry-control update-registry-record --region ap-northeast-1 \
  --registry-id $REGISTRY_ID --record-id $RECORD_ID \
  --custom-metadata '{"optionalValue": {"owner": "audit-team"}}'

aws agent-registry-control list-registry-records --region ap-northeast-1 --registry-id $REGISTRY_ID \
  --query "registryRecords[?customMetadataSchemaComplianceStatus=='NON_COMPLIANT']"
```

对于未被自动检测的 Lambda 函数，使用 `create_registry_record`（`recordType="CUSTOM"`）进行注册，再调用 `submit_registry_record_for_approval` 和 `update_registry_record_status(status="APPROVED")`；登记人和审批人的权限可以分开（未经测试）。只有 AWS 会写入 `provenance`。`find-agents.py` 会优先采用 AWS 写入的值，而不是人工填写的 `source_arn`（Registry 本身不会强制执行这一规则）。Lambda 没有这类保护，因此审批人应核实 ARN 和所有者。

## 6. 在自己的账户中运行

[find-agents.py](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-inventory) 是只读脚本，无需 Registry 即可运行。

```bash
python3 find-agents.py --region ap-northeast-1 --hours 24 --role-prefix re-09- \
  --registry-id $REGISTRY_ID --leavers leavers.txt
```

`--role-prefix` 会将运行范围限制为本实验的资源；实际使用时可将其去掉。`LookupEvents` 每页最多返回 50 条记录，[每秒允许 2 次调用](https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_LookupEvents.html)，因此查询 100,000 条事件，仅等待时间就约需 18 分钟（计算所得）。

建议按以下顺序操作：(1) 先按区域运行，不使用 Registry（季度任务使用 `--hours 2160`）；(2) 对每一行询问“模型是否会选择下一步操作”；(3) 创建 Registry 并启用[自动检测](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection.html)（这会创建 Config 记录器和服务相关角色）；(4) 为尚未注册的条目指定所有者并完成审批；(5) 每月再次进行对比。

### 两份清单都未显示的内容

| 情况 | 查找方法（文档或建议，未经测试） |
|---|---|
| 尚未调用的季度作业 | 扩大时间范围；检查获准调用模型的角色 |
| `bedrock-mantle` 调用 | 启用 CloudTrail 数据事件（需付费） |
| AWS 之外的模型 | 外部 API 密钥台账、发票、出站流量 |

其他账户、区域、云环境或笔记本电脑上的智能体也不在范围内。对于 EKS，只有在 Deployment 本身带有标签的情况下才会被[自动检测](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection-resource-types.html)（文档有说明，未经测试）。

```yaml
metadata:
  labels:
    agent-registry.amazonaws.com/workload-type: AGENT
```

## 7. 隔离没有所有者的智能体

不要立即删除；应先以可逆的方式将其停止。AgentCore Runtime 支持[隔离](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-quarantining-records.html)。

```bash
aws agent-registry-control quarantine-registered-workload --region ap-northeast-1 \
  --registry-id $REGISTRY_ID --record-id $RECORD_ID --reason "owner lookup" \
  --query quarantineStatus --output text
```

| 命令返回后（运行 3 次） | 观察结果 |
|---|---|
| 立即 | `QUARANTINING`；调用仍然成功 |
| 6.8–7.2s | 新调用被拒绝（`ValidationException: The agent runtime endpoint is not available for invocation.`） |
| 82–84s | 最后一个流式数据块和最后一次工作线程写入 |
| 263–266s | 状态为 `QUARANTINED` |

- **进行中的工作持续了 80 多秒。** 文档称完全生效可能需要 5 分钟以上；请检查状态和输出。
- 使用 boto3 时，被中断的流**看起来像正常完成，没有任何错误**，而且拒绝调用的消息不会提到隔离。请告知调用方。
- `StopRuntimeSession` 会在 9.6–9.8s 时中断流，但再次调用同一会话会立即得到响应（它会结束会话，但不会阻止调用）。
- **IAM 角色权限仍然保留。** 如果怀疑存在安全漏洞，请撤销这些权限。隔离仅适用于自动检测到的 AgentCore Runtime；对于 Lambda，文档给出的方法是将[预留并发数设为 0](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html)（未经测试）。

## 测量范围与局限

这是一个小规模的环境。我们没有验证组织范围的自动检测、数百个资源、数据事件及其他云环境；外部模型是代码中的一个假模型，cron 作业则是通过在工作站上借用该角色来模拟的。`find-agents.py` 是为本实验编写的，不保证在其他环境中也能做到完整覆盖。[面向智能体的 AWS Continuum](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/)（受限预览，首尔和东京均不可用）未经过测试。

## 参考资料

- [原文（韩语）](https://blog.atomai.click/ai-agent-inventory/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-inventory)
- [Agent Registry 正式发布](https://aws.amazon.com/about-aws/whats-new/2026/08/aws-agent-registry-generally-available/) · [自定义元数据](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-agent-registry-custom-metadata-registry-records/) · [受支持的区域](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html)
- [IAM 策略自动审批](./23-iam-policy-auto-approval.md) · [测验](../quizzes/security/24-ai-agent-inventory-quiz.md)
