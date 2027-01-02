# GuardDuty 从检测到告警：延迟、聚合与缺口检查测验

1. 一个角色禁用了 5 个存储桶的日志记录。对于告警，你不能假设什么？
   - A) CloudTrail 会记录此操作
   - B) 严重性为 Low
   - C) 列出的存储桶就是全部受影响的存储桶
   - D) 会创建一条发现

<details>
<summary>显示答案</summary>

**答案：C) 列出的存储桶就是全部受影响的存储桶**

**说明：**
聚合发现的更新只会显示部分信息。

</details>

2. 如果只设置 `severity >= 4`，Public Access Block 发现会怎样？
   - A) 严重性会升为 High
   - B) 会立即到达
   - C) 不会创建发现
   - D) 严重性为 Low，因此不会到达

<details>
<summary>显示答案</summary>

**答案：D) 严重性为 Low，因此不会到达**

**说明：**
测得的存储桶发现的严重性为 2.0。

</details>

3. 如何发现一个从未启用过日志记录的存储桶？
   - A) 进行状态检查，例如使用 Security Hub CSPM 或 Config
   - B) 等待 GuardDuty 发现
   - C) 创建一条示例发现
   - D) 添加 EventBridge 规则

<details>
<summary>显示答案</summary>

**答案：A) 进行状态检查，例如使用 Security Hub CSPM 或 Config**

**说明：**
GuardDuty 发现描述的是变化。

</details>

4. 示例发现无法验证什么？
   - A) EventBridge 路径
   - B) 更新延迟以及是否扫描了存储桶
   - C) 规则与接收器之间的连接
   - D) 告警措辞

<details>
<summary>显示答案</summary>

**答案：B) 更新延迟以及是否扫描了存储桶**

**说明：**
重复的示例会立即到达。

</details>

5. 某项操作没有产生发现。正确的结论是什么？
   - A) 操作失败了
   - B) GuardDuty 可能已禁用
   - C) 只能说明在这些条件下未观察到该操作
   - D) GuardDuty 永远无法检测到该操作

<details>
<summary>显示答案</summary>

**答案：C) 只能说明在这些条件下未观察到该操作**

**说明：**
这取决于具体条件和已学习的基线。

</details>

[返回文档](../../security/28-guardduty-detection-alerting.md)
