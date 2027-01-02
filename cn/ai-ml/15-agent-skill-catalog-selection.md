# Agent 技能目录规模与选择准确率

> **re:Invent 2026 系列 · 第 32 篇**\
> **测试环境**：东京区域的 Amazon Bedrock Converse、Claude Haiku 5.5 和 Sonnet 5.5（`jp` 推理配置，effort `low`）、Cohere Embed v4、1,000 项合成技能和 200 个问题（150 个有答案，50 个为 `NONE`）\
> **测量日期**：2026 年 12 月 26 日\
> **最后更新**：2026 年 12 月 28 日

每次请求都会将技能名称和描述列表放入提示中。这里每行约为 73 个 token，1,000 项技能约为 73,000 个 token。缩小列表可以节省 token，但也可能漏掉所需技能，因此要分别统计失败情况：**不在列表中**和**在列表中但选择错误**。

```mermaid
flowchart LR
  Q[Request] --> A{Narrowing}
  A -->|All| L[1,000]
  A -->|Role| R[200 in the department]
  A -->|Search| S[top-k]
  L --> M[Model: one name or NONE]
  R --> M
  S --> M
  M --> V{Is the name in the shown list?}
  V -->|No| N[Treat as NONE]
```

## 1. 结果

| 列表 | Haiku 答对数（共 150 个） | Sonnet 答对数（共 150 个） |
|---|---:|---:|
| 10 项技能 | 150 | 149 |
| 全部 1,000 项 | 148 | 150 |
| 搜索前 5 项 | 129 | 132 |
| 搜索前 20 项 | 140 | 140 |
| 角色（正确部门） | 150 | 150 |
| 角色（其他部门） | 0 | 0 |

Haiku 的数据是 3 次运行的多数票结果（完整列表运行了 5 次）；Sonnet 每个问题只询问一次。每次调用中，使用完整列表时 Haiku 750 次调用有 22 次出错（2.9%），使用正确部门的列表时，450 次调用中没有出错。

搜索失败几乎全是“**不在列表中**”。前 20 项搜索漏掉的 9 项中，有 8 项只找到了**对象正确但动作错误的同类技能**（创建而非取消）。更换模型无法选中列表中没有的技能。

对于 50 个 `NONE` 问题，Sonnet 得分为 50，Haiku 为 38。Haiku 选了相似的同类技能，或凭空编造了一个名称（使用完整列表时，250 次调用中有 17 次编造名称，另有 35 次选错了列表中的技能）。请在代码中验证名称：

```python
picked = answer if answer in shown_names else "NONE"
```

这行代码使 Haiku 的得分从 38 提升到 43（事后计算）。代码无法捕获**选中了列表中的同类技能**这种情况，因此执行仍需经过批准和授权（[工具调用控制](./11-agent-tool-call-authorization.md)）。另一种做法是在同类技能的描述中说明它不会做什么，例如“不会取消”；其效果尚未测量。

## 2. 角色列表与“回退到全部”

对于来自其他部门的 150 个请求，Sonnet 有 143 个回答为 `NONE`。用完整列表重新询问后，找回了 143 个；用前 20 项搜索重新询问后，找回了 133 个（通过串联记录计算得出）。如果 `NONE` 答案会触发使用完整列表重新询问，那么其他部门请求占 10% 时，Sonnet 的准确率约为 99.5%（仅使用角色列表时为 90%）；占 30% 时，准确率约为 98.6%（仅使用角色列表时为 70%）。**首先要统计的就是这一比例。**

## 3. 成本与提示缓存

1,000 个问题的输入成本（Sonnet 5.5，东京价格，缓存保持预热）：全部列表为 8.06 美元，角色列表为 1.63 美元，前 20 项为 3.68 美元，前 5 项为 1.26 美元。角色列表的字节内容完全相同，可以缓存；搜索列表会因问题而异，无法缓存。角色列表的 1.63 美元未计入 `NONE` 时的第二次调用；若计入使用完整列表重试的成本，其他部门请求占 10% 时约为 2.44 美元，占 30% 时约为 4.05 美元。30% 时的数字高于前 20 项搜索（3.68 美元）。

```python
system = [{"text": skill_list}, {"cachePoint": {"type": "default"}}]
```

- TTL 为 5 分钟，并会在读取时刷新。两种模型的最小长度均为 512 个 token。
- `usage.inputTokens` 只统计未缓存的部分；要得出总量，请加上 `cacheReadInputTokens` 和 `cacheWriteInputTokens`。
- 首次调用完成前并行发送调用的情况尚未测量；脚本会等待首次调用完成。
- 计入缓存写入后，对于 Sonnet，角色列表要在约 20 次调用后才比前 20 项搜索更划算；对于 Haiku，则要在约 90 次调用后才更划算。
- 请求超过 100k 个 token 时，Haiku 5.5 的成本会增加到五倍（文档说明）。

## 4. 如何应用

1. 先用完整列表进行测量。
2. 如果成本很重要，则按角色缩小列表，并在回答为 `NONE` 时用全部列表重新询问。
3. 如果无法按角色拆分，或缓存不适用，则使用搜索，并先测量 k 值。
4. 无论采用哪种方式，都要验证返回的名称是否在展示的列表中。

```bash
python3 scripts/skillcheck.py --skills skills.jsonl --questions example-questions.tsv --dry-run
```

脚本位于[原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-skill-count)中。它需要 `bedrock:InvokeModel` 和 `bedrock:InvokeModelWithResponseStream` 权限，并会将技能描述和问题发送到 Bedrock。

## 5. 局限性

合成技能的描述整洁，比真实目录更容易处理。本次未测量选择技能后的任务成功率、多轮对话、需要多个技能的请求以及工具使用 API。答案仅由作者审阅，且 Sonnet 每个问题只询问了一次。

## 参考资料

- [向 Agent 展示多少项技能（韩文）](https://blog.atomai.click/agent-skill-count/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-skill-count)
- [Amazon Bedrock 提示缓存](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html)
- [Agent Skills 概览](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)

[测验](../quizzes/ai-ml/15-agent-skill-catalog-selection-quiz.md)
