# 使用 Route 53 解析 IP 验证来阻止 SNI 欺骗测验

1. 仅使用 SNI 允许列表时，如果 SNI 名称属于允许的域名，但 IP 却是另一台服务器的 IP，会怎样？
   - A) 防火墙无法看到它
   - B) 连接会通过
   - C) 一律阻止
   - D) DNS 会拒绝

<details>
<summary>显示答案</summary>

**答案：B) 连接会通过**

**解释：**
客户端选择 SNI；SNI 与 IP 并不绑定。

</details>

2. 仅进行策略检查有什么漏洞？
   - A) 所有 UDP 流量都会通过
   - B) 日志会消失
   - C) 任何以任意名称解析过的 IP 都会通过
   - D) 从未解析过的 IP 会通过

<details>
<summary>显示答案</summary>

**答案：C) 任何以任意名称解析过的 IP 都会通过**

**解释：**
只有规则条件会检查名称。

</details>

3. 为什么与防火墙位于不同 AZ 的服务器会被阻止？
   - A) 路由表会忽略 AZ
   - B) SNI 按 AZ 区分
   - C) CloudWatch 延迟
   - D) 查找记录按 AZ 区分

<details>
<summary>显示答案</summary>

**答案：D) 查找记录按 AZ 区分**

**解释：**
在每个 AZ 中都放置一个端点。

</details>

4. 在策略为 `ALERT` 时添加名称条件规则会怎样？
   - A) 不匹配的连接会立即被阻止
   - B) 所有内容都只会被记录
   - C) 策略会变为 REJECT
   - D) 不会产生任何影响

<details>
<summary>显示答案</summary>

**答案：A) 不匹配的连接会立即被阻止**

**解释：**
`ALERT` 仅适用于策略检查。

</details>

5. 以下哪项不会被阻止？
   - A) 向从未查询过的外部 DNS IP 发送 UDP 53 查询
   - B) 通过允许的 S3 端点访问另一个租户的存储桶
   - C) 未进行查询就直接连接 IP
   - D) 使用另一个名称进行 SNI 欺骗（带有名称条件时）

<details>
<summary>显示答案</summary>

**答案：B) 通过允许的 S3 端点访问另一个租户的存储桶**

**解释：**
名称和 IP 都是真实的，因此需要端点策略。

</details>

[返回文档](../../security/27-sni-egress-control.md)
