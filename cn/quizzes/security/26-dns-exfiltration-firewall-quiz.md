# 通过 DNS 查询阻止和检测数据外泄测验

1. 移除所有出站安全组规则，是否会阻止 VPC 默认 DNS 查询？
   - A) 只有添加 NACL 才能阻止
   - B) 使用路由表
   - C) 不会，使用 DNS Firewall 进行过滤
   - D) 会

<details>
<summary>显示答案</summary>

**答案：C) 不会，使用 DNS Firewall 进行过滤**

**说明：**
安全组和 NACL 不会过滤 Resolver 流量。

</details>

2. 在阻止规则之前设置 `ALERT` 规则会发生什么？
   - A) 警报之后会评估阻止规则
   - B) 两者都会阻止
   - C) 规则会被拒绝
   - D) 匹配的查询会放行，只触发警报

<details>
<summary>显示答案</summary>

**答案：D) 匹配的查询会放行，只触发警报**

**说明：**
评估会在首次匹配时停止。

</details>

3. 使用宽泛的 `*.partner.example` 条目有什么风险？
   - A) 外泄数据可能通过子域名传出
   - B) 所有查询都会失败
   - C) 成本会变为 0
   - D) CNAME 会被忽略

<details>
<summary>显示答案</summary>

**答案：A) 外泄数据可能通过子域名传出**

**说明：**
允许的域名下的名称会被放行。

</details>

4. 隧道活动的 LOW 级别警报数量为 0 时，哪项说法正确？
   - A) 检测率为 100%
   - B) 这并不能说明没有数据外泄
   - C) 没有数据外泄
   - D) 可以移除该规则

<details>
<summary>显示答案</summary>

**答案：B) 这并不能说明没有数据外泄**

**说明：**
检测可能会漏报，而且较早匹配的规则可能会处理这些查询。

</details>

5. 日志分析中排名最高的域名意味着什么？
   - A) 已确认无害
   - B) 自动阻止的目标
   - C) 优先检查的候选对象
   - D) 已确认存在数据外泄

<details>
<summary>显示答案</summary>

**答案：C) 优先检查的候选对象**

**说明：**
基数较高的合法域名也可能排名靠前。

</details>

[返回文档](../../security/26-dns-exfiltration-firewall.md)
