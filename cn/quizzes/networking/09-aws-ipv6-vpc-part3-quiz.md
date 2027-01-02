# AWS IPv6 和 VPC 连接（第 3 部分）测验：VPC、混合连接和服务连接

> **最后更新**：2026 年 12 月 30 日

返回[本章](../../networking/09-aws-ipv6-vpc-part3.md)。每题选择一个答案。

1. 两个 VPC 的 IPv4 CIDR 重叠，但 IPv6 CIDR 各不相同。能否仅针对 IPv6 对它们进行对等连接？
   - A) 可以，只添加 IPv6 路由
   - B) 不可以，无法创建对等连接，因此需要采用其他方案
   - C) 可以，启用 DNS64 后即可
   - D) 可以，只要是跨区域连接

<details>
<summary>显示答案</summary>

**答案：B) 不可以，无法创建对等连接，因此需要采用其他方案**

**解释：** 只要有任何 CIDR 重叠，就无法建立对等连接，即使你只打算使用 IPv6 也是如此。

</details>

2. Transit Gateway VPC 附件上的 IPv6 支持设为 `disable` 时会发生什么？
   - A) 所有 IPv6 数据包都会被阻止
   - B) 无法创建静态 IPv6 路由
   - C) IPv4 也会停止工作
   - D) 不会分配 ENI IPv6 地址，也不会传播路由，但这并不是数据包过滤器

<details>
<summary>显示答案</summary>

**答案：D) 不会分配 ENI IPv6 地址，也不会传播路由，但这并不是数据包过滤器**

**解释：** 此设置只控制 ENI 地址分配和路由传播。应使用路由、NACL 和安全组来阻止流量。

</details>

3. 关于使用 IPv6 内层数据包的 Site-to-Site VPN，哪项说法正确？
   - A) 必须终止于 Transit Gateway 或 Cloud WAN
   - B) 可以在虚拟私有网关上运行
   - C) 一个连接可同时承载 IPv4 和 IPv6 内层数据包
   - D) 只需修改现有的 IPv4 连接

<details>
<summary>显示答案</summary>

**答案：A) 必须终止于 Transit Gateway 或 Cloud WAN**

**解释：** 虚拟私有网关不支持 IPv6，而且两种地址族需要使用两个连接。

</details>

4. Direct Connect VIF 上的 IPv6 BGP 对等地址是什么？
   - A) 客户自行选择 ULA
   - B) 根据 IPv4 对等地址推导得出
   - C) AWS 自动分配一个 `/125`
   - D) 客户配置链路本地地址

<details>
<summary>显示答案</summary>

**答案：C) AWS 自动分配一个 `/125`**

**解释：** 你无法指定 IPv6 对等地址。IPv4 和 IPv6 使用独立的 BGP 会话。

</details>

5. 什么时候可以为接口端点选择 IP 地址类型 `ipv6`？
   - A) 只要 VPC 有 IPv6 CIDR 就可以
   - B) 所有选定的子网都仅支持 IPv6 时
   - C) 存在一个双栈子网时
   - D) 无论服务是否支持都可以

<details>
<summary>显示答案</summary>

**答案：B) 所有选定的子网都仅支持 IPv6 时**

**解释：** `ipv6` 需要仅支持 IPv6 的子网，`dualstack` 需要同时支持 IPv4 和 IPv6 的子网，而且服务必须支持 IPv6。

</details>

6. 如果要让客户端使用 IPv6，而后端仍使用 IPv4，最简单的 ELB 配置是什么？
   - A) 将 Classic Load Balancer 切换为双栈
   - B) 将 IPv6 目标组附加到 `ipv4` 负载均衡器
   - C) 对负载均衡器应用 DNS64
   - D) 使用双栈 ALB，或使用带 TCP/TLS 侦听器的 NLB，并配置 IPv4 目标组

<details>
<summary>显示答案</summary>

**答案：D) 使用双栈 ALB，或使用带 TCP/TLS 侦听器的 NLB，并配置 IPv4 目标组**

**解释：** 客户端侧的 IP 类型与目标组的 IP 类型彼此独立。双栈 NLB 上的 UDP 侦听器不能使用 IPv4 目标组。`ipv6` 目标组需要使用双栈负载均衡器。

</details>

7. 对于哪些入站附件，Transit Gateway 会生成 Packet Too Big？
   - A) VPC 和 Connect 附件
   - B) VPN 附件
   - C) Direct Connect 附件
   - D) 对等连接附件

<details>
<summary>显示答案</summary>

**答案：A) VPC 和 Connect 附件**

**解释：** VPN、Direct Connect 和对等连接附件不支持 PMTUD。

</details>

8. 如何通过 Route 53 发布 ELB，以便 IPv6 客户端也能访问？
   - A) 在区域顶点创建 CNAME
   - B) 添加 `PTR` 记录
   - C) 同时创建别名 `A` 记录和别名 `AAAA` 记录
   - D) 将 IPv4 地址放入 `AAAA` 记录

<details>
<summary>显示答案</summary>

**答案：C) 同时创建别名 `A` 记录和别名 `AAAA` 记录**

**解释：** 即使负载均衡器是双栈的，IPv6 客户端仍需要 `AAAA` 记录。

</details>
