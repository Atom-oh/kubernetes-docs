# 评估和验证 AI Agent API 调用就绪度测验

1. 等级由什么决定？
   - A) 中危问题的数量
   - B) 文档的数量
   - C) BLOCKER 和 RISK-SAFETY 项的数量
   - D) 问题总数

<details>
<summary>显示答案</summary>

**答案：C) BLOCKER 和 RISK-SAFETY 项的数量**

**解释：**
中危和低危问题不计入。

</details>

2. 添加 AGENTS.md 后，这个等级会有什么变化？
   - A) 提升一级
   - B) RISK-SAFETY 项会消失
   - C) 变成 BLOCKER
   - D) 没有问题要求提供它，因此没有理由更改等级

<details>
<summary>显示答案</summary>

**答案：D) 没有问题要求提供它，因此没有理由更改等级**

**解释：**
编码 Agent 的就绪度会单独验证。

</details>

3. 哪个中危问题应该优先修复？
   - A) 无需审批即可确认订单的输入处理逻辑
   - B) 更好听的指标名称
   - C) README 中的一句话
   - D) HTML 报告的外观

<details>
<summary>显示答案</summary>

**答案：A) 无需审批即可确认订单的输入处理逻辑**

**解释：**
实际影响比严重程度更重要。

</details>

4. 修复问题后，应该检查什么？
   - A) 只看等级是否提高
   - B) 检查重新构造的请求现在是否会产生不同的响应
   - C) 只看问题数量是否减少
   - D) 文档长度

<details>
<summary>显示答案</summary>

**答案：B) 检查重新构造的请求现在是否会产生不同的响应**

**解释**：等级不会考虑中危和低危问题。

</details>

[返回文档](../../ai-ml/14-agent-readiness-assessment.md)
