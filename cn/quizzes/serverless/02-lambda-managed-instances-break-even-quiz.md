# Lambda 托管实例的盈亏平衡测验

1. 计算盈亏平衡点时应该使用哪个数值？
   - A) 仅峰值内存
   - B) 平均并发数
   - C) 仅槽位利用率
   - D) 函数数量

<details>
<summary>显示答案</summary>

**答案：B) 平均并发数**

**说明：**
每秒调用次数乘以持续时间。

</details>

2. 一个 512 MB 的函数迁移后会怎样？
   - A) 一切不变
   - B) 无管理费用
   - C) 由于最低要求为 2 GB，盈亏平衡点会变得更遥远
   - D) 成本降至四分之一

<details>
<summary>显示答案</summary>

**答案：C) 由于最低要求为 2 GB，盈亏平衡点会变得更遥远**

**说明：**
需要约 15.9 个并发执行。

</details>

3. 对于 CPU 密集型函数，最先耗尽的是什么？
   - A) 槽位
   - B) 磁盘
   - C) IP 地址
   - D) CPU

<details>
<summary>显示答案</summary>

**答案：D) CPU**

**说明：**
处理程序利用率为 34% 时就出现了 429 错误。

</details>

4. 遇到哪种错误时应该转移请求？
   - A) 仅 429 (TooManyRequestsException)
   - B) 所有错误
   - C) 超时
   - D) 权限错误

<details>
<summary>显示答案</summary>

**答案：A) 仅 429 (TooManyRequestsException)**

**说明：**
其他错误可能已经执行过。

</details>

5. 请求共享同一环境时，在哪里保存请求状态才安全？
   - A) 模块级的当前用户变量
   - B) 处理程序局部变量
   - C) 全局变量
   - D) 固定名称的 /tmp 文件

<details>
<summary>显示答案</summary>

**答案：B) 处理程序局部变量**

**说明：**
其他请求会在 await 处交错执行。

</details>

[返回文档](../../serverless/02-lambda-managed-instances-break-even.md)
