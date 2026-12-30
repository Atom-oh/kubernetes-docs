# 面向 AI 客户回复的逐句依据核查

> **re:Invent 2026 系列 · 第 34 篇**\
> **测试环境**：首尔和东京区域的 Amazon Bedrock、Claude Haiku 5.5（`jp`）和 Opus 5.5（首尔区域内）、Bedrock Guardrails 上下文依据核查、boto3 1.45.8、一份包含 50 个句子的合成手册和 50 个问题\
> **测量日期**：2026 年 12 月 26 日\
> **最后更新**：2026 年 12 月 28 日

不要问“这条回复是否正确”。让模型为**每个句子建立一张依据句子表**，再由**代码作出判断**。唯一的参照依据是手册；手册有误，就会放过错误回复。

```mermaid
flowchart LR
  R[Reply] --> S[Code splits sentences] --> M[Model: kind/verdict/evidence per sentence] --> D{Code decides}
  D -->|pass| H[Agent reviews and sends]
  D -->|block| F[Fix or rewrite]
  D -->|error| F
```

## 1. 构建请求

将规则和手册放在 `system` 中，并将回复放在 `messages` 中，两者用 `cachePoint` 分隔。使用结构化输出 JSON Schema 强制输出格式。

以下字符串字面量由韩文源代码翻译而来。

```python
r = client.converse(
    modelId=model, system=[{"text": RULES + listing}, {"cachePoint": {"type": "default"}}],
    messages=[{"role": "user", "content": [{"text": "Reply:\n" + "\n".join(f"A{i} {s}" for i, s in enumerate(sentences(reply), 1))}]}],
    inferenceConfig={"maxTokens": max_tokens}, additionalModelRequestFields={"output_config": {"effort": "low"}},
    outputConfig={"textFormat": {"type": "json_schema", "structure": {"jsonSchema": {"name": "rows", "schema": json.dumps(schema(manual))}}}})
```

将手册 ID 放入 `evidence` 的 `enum` 中，可以防止模型编造 ID。添加或删除手册句子会生成一个新 Schema，首次编译可能需要约 90 秒，因此请将读取超时设为 120 秒或更长，并在每次更改后进行一次预热调用。Schema 不会强制要求“每个句子恰好对应一行”，因此需要由代码检查。

判断顺序：(1) 每个句子编号都恰好出现一次；(2) 每个依据 ID 都存在；(3) “不是主张”这一标签是否合理；(4) 对不属于 `supported` 的主张进行拦截；(5) 即使句子属于 `supported`，若其中的菜单名称不在手册中，也要拦截。

```python
if not parts or sorted(r["n"] for r in rows) != list(range(1, len(parts) + 1)):
    return result("error", ["a sentence is missing or duplicated in the table"])
```

## 2. 结果

| 检查（50 条错误回复 / 50 条正确回复） | 被拦截的错误回复 | 被拦截的正确回复 |
|---|---:|---:|
| 仅代码（菜单名称、数字） | 22 | 5 |
| 逐句核查，Haiku | 48（95% 置信区间：87–99%） | 2 |
| 逐句核查，Opus | 50（93–100%） | 1 |
| Guardrails Classic | 28 | 15 |
| Guardrails Standard | 37 | 13 |

仅靠代码，十条将客户引导至现有菜单的回复中，没有一条被拦截。在 AI 根据手册撰写的 393 条正确回复中，Haiku 拦截了 94 条（另有 8 条被判定为“无法核实”），Opus 拦截了 105 条，主要原因是手册内容不全以及回复中添加了额外说明。向手册添加两个句子后，Opus 的拦截数从 105 降至 74，Haiku 从 94 降至 78，**但 Opus 也因此新拦截了 18 条之前放行的回复**。同一条回复在再次核查时，判定结果可能会改变。

在测量前固定的**原始规则**只会根据手册核查模型标记为主张的句子。看到结果后添加的**修订规则**还会拦截标记为“不了解”且既不是否定句也不是问候语的句子，以及包含手册中没有的菜单或数字、但被标记为问候语的句子。表格使用原始规则；上文 393 条回复的数字则使用修订规则（在修订规则下，Haiku 会拦截 49 条错误回复）。针对同一批 393 条回复，Guardrails Standard 拦截了 44 条，但放过了 168 条未使用手册撰写的错误回复中的 24 条，而 Haiku 将这些回复全部拦截。

## 3. 缺口与规则变更

Haiku 将一个缺乏依据的日期句子标记为“不了解”，而只检查主张的代码放过了它。模型分配的标签也不在信任边界之内。每次更改规则后，都要重新测量**被拦截的错误回复**和**被拦截的正确回复**。基于词语的规则仍然存在缺口。

## 4. 默认拒绝

```python
if check_claims(client, model, manual, reply)["status"] == "pass":
    to_reviewer(reply)
else:            # both 'block' and 'error' stop
    to_rewrite(reply)
```

检查可能会在没有报错的情况下被跳过。将回复发送给 `source="INPUT"` 的 Guardrails 后，返回了“无操作”且没有分数；缺少某个句子的表格也不会引发任何错误。必须要求**有证据表明检查确实完成**（每个句子都有对应行，或同时提供两个分数）。超时、被 `maxTokens` 截断（`stopReason` 不是 `end_turn`）以及 `AccessDeniedException` 都属于错误。应针对错误计数设置告警。

## 5. 选择 Guardrails 还是逐句核查

| | Classic | Standard |
|---|---|---|
| 韩语 | 不支持 | 支持 |
| 处理位置 | 调用所在区域 | 需要跨区域配置文件（可能使用其他亚太区域） |

分数针对整条回复，不会指出哪个句子有误。如果必须限制处理区域，或需要逐句给出理由，请使用逐句核查；如果希望无需维护提示词、获得快速响应，且可以接受跨区域处理，请使用 Standard。请根据自己的数据调整阈值。

| 检查 | p50 | p95 | 每 1,000 次（计算值） |
|---|---:|---:|---:|
| Haiku 核查 | 0.82 秒 | 3.11 秒 | 0.12 美元 |
| Opus 核查 | 1.31 秒 | 3.45 秒 | 3.69 美元 |
| Standard | 0.40 秒 | 0.47 秒 | 0.23 美元 |

这些数值假设缓存保持预热状态。如果 5 分钟内没有调用，就只需支付缓存写入费用，而这反而更贵。

## 6. 局限

测试仅使用一个合成应用和 50 个问题，未进行人工评分（600 条 AI 回复依据答案规则评分；其中 120 条抽样回复由 Claude 重新核查）。生成、核查和审阅都由 Claude 完成，因此可能存在共同的盲点。测试未涵盖篇幅较长的手册、错误手册、试图欺骗核查模型的输入以及真实客户问题。关于输入攻击检查，请参阅[提示注入检测](./10-prompt-injection-detection.md)；关于执行授权，请参阅[工具调用控制](./11-agent-tool-call-authorization.md)。

## 参考资料

- [发送 AI 回复前进行依据核查（韩语）](https://blog.atomai.click/ai-reply-grounding-check/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-reply-grounding-check)
- [上下文依据核查](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-contextual-grounding-check.html) · [结构化输出](https://docs.aws.amazon.com/bedrock/latest/userguide/structured-output.html) · [提示缓存](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html)

[测验](../quizzes/ai-ml/16-reply-grounding-check-quiz.md)
