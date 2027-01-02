# Lambda Web 函数中的并发、全局状态与成本测验

1. 每个环境的 64 上限是什么意思？
   - A) 一个上限；Lambda 会设置实际限制
   - B) 始终使用 64
   - C) 至少为 64
   - D) 环境数量上限

<details>
<summary>显示答案</summary>

**答案：A) 一个上限；Lambda 会设置实际限制**

**说明：**
新函数的动态限制起初较低。

</details>

2. 全局变量错误在测试中是什么时候被掩盖的？
   - A) CPU 使用率高时
   - B) 许多运行中的环境分散了请求
   - C) 只有一个环境时
   - D) 使用 await 时

<details>
<summary>显示答案</summary>

**答案：B) 许多运行中的环境分散了请求**

**说明：**
在 200 个请求之后，40 个用户的请求分散到了 40 个环境中。

</details>

3. 请求完成后，什么仍会计费？
   - A) 请求费用
   - B) 不再产生任何费用
   - C) 环境消失前的内存
   - D) CPU 时间

<details>
<summary>显示答案</summary>

**答案：C) 环境消失前的内存**

**说明：**
内存费用按环境的存续时间计费。

</details>

4. 没有 `lambda-web-error-type` 标头的 503 表示什么？
   - A) 配置错误；绝不重试
   - B) 身份验证失败
   - C) 函数已删除
   - D) Lambda 负载削减；使用退避策略重试

<details>
<summary>显示答案</summary>

**答案：D) Lambda 负载削减；使用退避策略重试**

**说明：**
根据文档。

</details>

5. 应如何对端点进行身份验证？
   - A) 使用 IamAuth 和 CloudFront OAC，并设置分配 ARN 条件
   - B) ApplicationManaged
   - C) 不进行身份验证
   - D) 仅使用 IP 允许列表

<details>
<summary>显示答案</summary>

**答案：A) 使用 IamAuth 和 CloudFront OAC，并设置分配 ARN 条件**

**说明：**
不要创建公共端点。

</details>

[返回文档](../../serverless/01-lambda-web-functions-concurrency.md)
