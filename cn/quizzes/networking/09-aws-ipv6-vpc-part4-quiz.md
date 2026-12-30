# AWS IPv6 和 VPC 连接性第 4 部分测验：EKS IPv6 集群

> **最后更新**：2026 年 12 月 30 日

返回[本章](../../networking/09-aws-ipv6-vpc-part4.md)。每题选择一个答案。

1. 如何将现有的 IPv4 EKS 集群迁移到 IPv6？
   - A) 更改 VPC CNI 设置
   - B) 升级附加组件
   - C) 使用 IPv6 地址族创建新集群并迁移
   - D) 将 `ipFamilyPolicy` 添加到 Services

<details>
<summary>显示答案</summary>

**答案：C) 使用 IPv6 地址族创建新集群并迁移**

**说明**：IP 地址族在创建集群时就已固定。

</details>

2. IPv6 集群中的 ClusterIP 地址来自哪里？
   - A) EKS 从 `fc00::/7` 中选取一个范围
   - B) 从子网的 `/64` 中选择一个范围
   - C) 来自 `serviceIpv4Cidr`
   - D) 指定 `2001:db8::/32`

<details>
<summary>显示答案</summary>

**答案：A) EKS 从 `fc00::/7` 中选取一个范围**

**说明**：Services 使用无法由你指定的 ULA 地址范围。

</details>

3. IPv6 集群中的 Pod 调用仅支持 IPv4 的互联网 API 时，流量会经过什么路径？
   - A) 必须使用 DNS64 和 NAT64
   - B) 仅出站互联网网关
   - C) Pod 上的公有 IPv4 地址
   - D) 主机本地 IPv4、SNAT 到节点主 ENI 的 IPv4 地址，然后经过子网 IPv4 路由

<details>
<summary>显示答案</summary>

**答案：D) 主机本地 IPv4、SNAT 到节点主 ENI 的 IPv4 地址，然后经过子网 IPv4 路由**

**说明**：节点 SNAT 使 DNS64 和 NAT64 不再必需；节点子网仍需要 IPv4 路由。

</details>

4. 关于 IPv6 集群中的 NetworkPolicy，哪项说法正确？
   - A) 它也适用于 IPv4 辅助接口
   - B) 它不适用于 IPv4 辅助接口上的流量
   - C) IPv6 集群中无法使用策略
   - D) 它适用于节点 SNAT 后的地址

<details>
<summary>显示答案</summary>

**答案：B) 它不适用于 IPv4 辅助接口上的流量**

**说明**：如果不需要它，请将 `ENABLE_V4_EGRESS`（在 Auto Mode 中为 `enableV4Egress`）设为 `false`。

</details>

5. AWS Load Balancer Controller 如何注册 IPv6 Pod？
   - A) 实例目标模式
   - B) 固定 NodePort
   - C) IP 目标模式
   - D) Classic Load Balancer

<details>
<summary>显示答案</summary>

**答案：C) IP 目标模式**

**说明**：只有 IP 模式适用于 IPv6 Pod；需要使用 2.3.1 或更高版本的 Controller。

</details>

6. 在 IPv6 集群中，VPC CNI 会向 ENI 关联多大的 Pod 前缀？
   - A) `/80`
   - B) `/64`
   - C) `/108`
   - D) `/28`

<details>
<summary>显示答案</summary>

**答案：A) `/80`**

**说明**：IPv6 使用 `/80`；IPv4 前缀委派使用 `/28`。

</details>

7. 以下哪项不受 IPv6 集群支持？
   - A) Fargate
   - B) Pod 的安全组
   - C) 基于 Nitro 的 Linux 节点
   - D) 自定义网络

<details>
<summary>显示答案</summary>

**答案：D) 自定义网络**

**说明**：IPv6 不支持自定义网络和 Windows 等功能。

</details>

8. 在 IPv6 集群中部署后，Readiness 探针失败。首先应检查什么？
   - A) Service 的 `externalName`
   - B) 应用是否在 `::` 上监听
   - C) 节点上的 DNS64
   - D) Pod 是否具有公有 IPv4 地址

<details>
<summary>显示答案</summary>

**答案：B) 应用是否在 `::` 上监听**

**说明**：如果应用仅绑定到 `0.0.0.0`，就无法响应发往 IPv6 地址的探针。

</details>
