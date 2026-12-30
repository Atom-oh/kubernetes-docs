# AI 客户回复的句子级依据核验测验

1. 在句子级核验中，由谁做出通过判定？
   - A) 模型整体意见
   - B) 撰写回复的模型
   - C) 仅由 Guardrails 评分决定
   - D) 读取模型生成表格的代码

<details>
<summary>显示答案</summary>

**答案：D) 读取模型生成表格的代码**

**说明：**
模型负责查找证据；代码负责做出判定。

</details>

2. 如何发现某项核验被悄悄跳过了？
   - A) 要求提供核验已运行的证明
   - B) 只用 try/except 包装
   - C) 延长超时时间
   - D) 降低温度

<details>
<summary>显示答案</summary>

**答案：A) 要求提供核验已运行的证明**

**说明：**
`source="INPUT"` 没有报错，也没有返回评分。

</details>

3. 修改手册后要检查什么？
   - A) 无需重新测量
   - B) 重新测量误拦截数量和拦截到的错误回复数量
   - C) 只测量拦截到的错误回复数量
   - D) 只测量延迟

<details>
<summary>显示答案</summary>

**答案：B) 重新测量误拦截数量和拦截到的错误回复数量**

**说明：**
拦截数从 105 降到了 74，但使用 Opus 18 时，新出现了一些被拦截的内容。

</details>

4. 必须限制处理区域时，什么因素很重要？
   - A) Classic 针对韩语进行了优化
   - B) 结构化输出需要跨区域处理
   - C) Guardrails Standard 需要跨区域配置文件
   - D) Standard 会留在调用方所在的区域

<details>
<summary>显示答案</summary>

**答案：C) Guardrails Standard 需要跨区域配置文件**

**说明：**
Standard 请求可能会在另一个 APAC 区域处理。

</details>

[返回文档](../../ai-ml/16-reply-grounding-check.md)
