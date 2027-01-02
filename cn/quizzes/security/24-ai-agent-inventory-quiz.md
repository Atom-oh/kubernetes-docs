# AI 代理清单与所有权管理测验

1. 仅凭 `Converse` 记录能否区分一次性翻译函数和代理？
   - A) 按区域
   - B) 不能
   - C) 按 `modelId`
   - D) 按调用时间

<details>
<summary>显示答案</summary>

**答案：B) 不能**

**解释：**
两者都是 `Converse`；必须检查代码中是否存在循环。

</details>

2. 自动检测列出了 3 个。以下哪项报告正确？
   - A) 其余的都已删除
   - B) 不需要 CloudTrail
   - C) 受支持的类型中有 3 个；其他路径需要单独检查
   - D) 公司有 3 个代理

<details>
<summary>显示答案</summary>

**答案：C) 受支持的类型中有 3 个；其他路径需要单独检查**

**解释：**
Lambda 和服务器上的代理没有显示出来。

</details>

3. 为什么默认的 CloudTrail 历史记录中没有 `bedrock-mantle` 调用？
   - A) 调用失败了
   - B) 区域不同
   - C) 时间早于 90 天
   - D) 它们是需要配置的数据事件

<details>
<summary>显示答案</summary>

**答案：D) 它们是需要配置的数据事件**

**解释：**
根据文档，它们被记录为数据事件。

</details>

4. 隔离后，新调用立即遭到拒绝。以下哪项正确？
   - A) 正在运行的工作可能会继续；请检查状态和输出
   - B) 所有工作都已停止
   - C) 角色权限已被撤销
   - D) 记录已被删除

<details>
<summary>显示答案</summary>

**答案：A) 正在运行的工作可能会继续；请检查状态和输出**

**解释：**
工作持续到了 82–84 秒，角色权限仍然保留。

</details>

5. 为什么不能只凭 AgentCore 会话名称前缀来判断？
   - A) Registry 会覆盖它
   - B) 任何能承担该角色的人都可以仿冒它
   - C) 会话名称为空
   - D) CloudTrail 不会记录它

<details>
<summary>显示答案</summary>

**答案：B) 任何能承担该角色的人都可以仿冒它**

**解释：**
应与携带 `invokedBy` 的 `AssumeRole` 记录进行匹配。

</details>

[返回文档](../../security/24-ai-agent-inventory.md)
