# AWS IPv6 和 VPC 连接，第 2 部分测验：VPC 中的 IPv6

> **最后更新**：2026年12月30日

返回[章节](../../networking/09-aws-ipv6-vpc-part2.md)。每题选择一个答案。

1. 关于 VPC 和 IPv6，哪项说法正确？
   - A) VPC 可以仅使用 IPv6
   - B) 关联 IPv6 CIDR 后，IPv4 路由也会应用于 IPv6
   - C) VPC 必须具有 IPv4 CIDR，但子网可以仅使用 IPv6
   - D) 每个子网都必须是双栈

<details>
<summary>显示答案</summary>

**答案：C) VPC 必须具有 IPv4 CIDR，但子网可以仅使用 IPv6**

**解释**：VPC 无法禁用 IPv4，但每个子网可以仅使用 IPv4、双栈或仅使用 IPv6。

</details>

2. 要让私有子网仅出站访问 IPv6 互联网，`::/0` 的目标应是什么？
   - A) 仅出站互联网网关
   - B) 互联网网关
   - C) NAT 网关
   - D) 虚拟私有网关

<details>
<summary>显示答案</summary>

**答案：A) 仅出站互联网网关**

**解释**：仅出站互联网网关是有状态的，并会阻止由互联网发起的连接。NAT 网关用于处理 `64:ff9b::/96`（NAT64）。

</details>

3. 仅 IPv6 子网中的工作负载如何访问只有 A 记录的目标？
   - A) 只添加一个仅出站互联网网关
   - B) 子网启用 DNS64，并添加一条指向 NAT 网关的 `64:ff9b::/96` 路由
   - C) 添加一条指向互联网网关的 IPv4 路由
   - D) 分配私有 IPv6（ULA）

<details>
<summary>显示答案</summary>

**答案：B) 子网启用 DNS64，并添加一条指向 NAT 网关的 `64:ff9b::/96` 路由**

**解释**：DNS64 会合成 AAAA 记录，NAT 网关则执行 NAT64。两者缺一不可。

</details>

4. 关于私有 IPv6（ULA 或私有 GUA）地址，哪项说法正确？
   - A) 它们通过仅出站互联网网关访问互联网
   - B) Amazon 提供的 `/56` 地址块属于其中一种
   - C) 创建 VPC 时可以随意输入它们
   - D) 它们来自 IPAM，会在 IGW 边缘被丢弃，绝不会路由到互联网

<details>
<summary>显示答案</summary>

**答案：D) 它们来自 IPAM，会在 IGW 边缘被丢弃，绝不会路由到互联网**

**解释**：私有 IPv6 只能通过 IPAM 获取，而且 AWS 不会对其进行通告。

</details>

5. 你将 IPv6 CIDR 关联到一个默认 NACL 规则已编辑过的 VPC，会发生什么？
   - A) 一定会添加一条允许所有流量的 IPv6 规则
   - B) IPv4 规则会应用于 IPv6
   - C) 可能不会添加 IPv6 允许规则，因此必须检查
   - D) NACL 会被删除

<details>
<summary>显示答案</summary>

**答案：C) 可能不会添加 IPv6 允许规则，因此必须检查**

**解释**：如果默认 NACL 的入站（或出站）规则已修改，相应方向就不会添加 IPv6 允许规则。

</details>

6. 在 VPC Flow Logs 中，哪个 `protocol` 值表示 ICMPv6 记录？
   - A) 1
   - B) 58
   - C) 41
   - D) 6

<details>
<summary>显示答案</summary>

**答案：B) 58**

**解释**：ICMPv6 的协议编号是 58；1 表示 ICMPv4。

</details>

7. 哪个自定义格式字段会记录发送到辅助地址的流量的原始目标地址？
   - A) `pkt-dstaddr`
   - B) `dstport`
   - C) `az-id`
   - D) `log-status`

<details>
<summary>显示答案</summary>

**答案：A) `pkt-dstaddr`**

**解释：**`pkt-dstaddr` 是原始数据包的目标地址。在默认格式中，`dstaddr` 可能会显示主地址（当前文档对此的说明适用于 IPv4）。

</details>

8. 安全组审计查询只检查 `0.0.0.0/0`。有什么问题？
   - A) 它会将 IPv4 规则计算两次
   - B) 它只检查出站规则
   - C) 安全组没有 IPv6 CIDR
   - D) 它会漏掉 `::/0` 入站规则

<details>
<summary>显示答案</summary>

**答案：D) 它会漏掉 `::/0` 入站规则**

**解释**：IPv4 和 IPv6 规则是分开的条目，因此也必须检查 `CidrIpv6`。

</details>
