# 07. WAN 与混合连接设计

> **最后更新**：2026年12月15日
> **实验边界**：仅进行设计评审（桌面检查）。本工作簿不会创建线路、VPN、Direct Connect 连接或 Transit Gateway。
> **验证状态**：已查阅 AWS Direct Connect、Site-to-Site VPN 和 Transit Gateway 用户指南，以及引用的 RFC；撰写本章时未**配置或测量**任何连接。对于 2026 年 12 月的更新，已阅读 Transit Gateway 策略表、1:1 NAT、网络功能连接以及 Site-to-Site VPN 数据保护页面；AWS Interconnect、Cloud WAN、Multipath Resilience 和 Route 53 相关内容仅根据其 What's New 公告进行概述，因此公告未提及的限制和行为尚未验证。

完成本工作簿后，你应该能够**预测本地站点与 AWS 区域之间两个方向的路径**，并能够用证据说明：某条链路故障时，哪条规则会选择下一条路径、切换需要多长时间，以及哪些指标会降低（带宽、MTU）。

请先完成[路由策略与收敛时间测量](02-routing-policy-convergence.md)。该章介绍 LOCAL_PREF、AS_PATH、MED 和社区的含义；本章只探讨 AWS 在**多大程度上**遵循这些属性。请在[网络基础知识第 5 部分：WAN 类型](../../basics/06-network-fundamentals-part5.md#wan-types)中复习线路类型，并在[第 5 部分：NAT、PAT 和 CGNAT](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat)中复习 NAT/CGNAT。

**准备情况**：不需要账户或线路。所有任务都依据本章的表格和官方文档进行评判。实际搭建相同设计会产生 Direct Connect 端口、VPN 连接、Transit Gateway 连接和数据传输费用；**这些费用以及资源清理工作均由学习者自行承担**。不要在现有且已获批准的实验账户之外创建资源。

## 1. 带着问题阅读

考试范围只决定阅读哪些内容。具体数值和行为以第一列中的官方文档为准。

| 阅读材料 | 对应的考试范围 | 用自己的话回答的问题 |
|---|---|---|
| [MEF 70.2](https://www.mplify.net/resources/mef-70-2-sd-wan-service-attributes-and-service-framework/)、[Cisco Catalyst SD-WAN 高可用性指南](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/ha-scaling/ios-xe-17/high-availability-book-xe/m-high-availability-and-scaling.html) | ENCOR 350-401 架构：SD-WAN 控制平面和数据平面元素 | 当覆盖网络的控制平面无法访问时，数据隧道会发生什么？ |
| [Site-to-Site VPN 隧道选项](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNTunnels.html)、[路由选项](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNRoutingTypes.html) | ANS-C01 领域 1 网络设计、领域 2 网络实施 | AWS 会通过两条隧道中的哪一条发送流量？什么因素会改变这一选择？ |
| [Direct Connect 路由策略和 BGP 社区](https://docs.aws.amazon.com/directconnect/latest/UserGuide/routing-and-bgp.html) | ANS-C01 领域 1 和 2 | 同一个前缀通过两个 VIF 通告时，AWS 按什么顺序进行比较？ |
| [Transit Gateway 的工作原理](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html) | ANS-C01 领域 1 和 2 | 同一个 CIDR 分别通过 DX 和 VPN 到达时，哪条路由优先？AS_PATH 是否会影响结果？ |
| [Direct Connect 配额](https://docs.aws.amazon.com/directconnect/latest/UserGuide/limits.html)、[VPN 配额](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-limits.html)、[TGW 配额](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html) | ANS-C01 领域 1 | 设计最先触及哪个限制：带宽、路由数量还是 MTU？ |
| [RFC 5880（BFD）](https://www.rfc-editor.org/rfc/rfc5880.html)、[RFC 7296（IKEv2）](https://www.rfc-editor.org/rfc/rfc7296.html) | 协议原理 | 哪两个值相乘后得到故障检测时间？ |

阅读后，画出站点、线路和 AWS 组件，并用**不同的线型**分别表示 **BGP 会话**和**数据包实际经过的链路**。正如[工作簿 02](02-routing-policy-convergence.md)所示，会话并不意味着数据会经过该会话；下文的 Direct Connect 网关就是一个典型例子。

## 2. 底层网络与覆盖网络

请分两个层次记录 WAN 设计。**底层网络**是实际承载数据包的线路（MPLS、互联网接入、Direct Connect）；**覆盖网络**是在其上构建的隧道和策略（IPsec VPN、SD-WAN）。覆盖网络无法改变底层网络的延迟、丢包或共享的物理路径：如果两条隧道经过同一根管道上的两条线路，它们仍共享一个故障点。

| 模型 | 控制平面（由谁决定路径） | 数据平面（数据包经过什么） | 设计中需要检查的内容 |
|---|---|---|---|
| MPLS L3VPN | 服务提供商的 PE 将不同客户的路由隔离到 VRF 中，并通过 BGP 交换路由；CE–PE 之间使用静态路由、OSPF、BGP 等 | 服务提供商的 MPLS 网络；客户看不到标签 | CE–PE 协议、服务提供商 SLA、与其他运营商的物理隔离 |
| 互联网 + IPsec | 两个端点使用静态路由或隧道内的 BGP | 通过公共互联网传输的 ESP，尽力而为 | 隧道数量、NAT 穿越、取决于算法的 MTU |
| SD-WAN | 中央控制器分发策略和路由 | WAN 边缘之间的 IPsec 隧道，可同时使用多个底层网络 | 控制器不可达时的行为、逐隧道路径测量、逐应用策略 |

**从控制平面和数据平面的角度理解 SD-WAN**：MEF 70.2 将 SD-WAN 服务与其下方的底层连接服务分开定义，并将站点到站点隧道（TVC）和逐应用流策略定义为不同的属性（相关术语见[第 5 部分](../../basics/06-network-fundamentals-part5.md#wan-types)）。在 Cisco Catalyst SD-WAN 中，SD-WAN Controllers 编排控制平面，并通过 OMP 对等会话交换控制信息；Validator 对设备进行身份验证，并编排 Controllers 与路由器之间的控制连接。数据通过路由器之间的 IPsec 连接传输，BFD 会在这些连接上自动运行以检测故障。因此，“SD-WAN 能快速检测故障”指的是**数据隧道上的 BFD**；控制器冗余是另一项独立的设计内容。

在 AWS 上，VPC 中的 SD-WAN 设备通过 Connect 连接使用 BGP 与 Transit Gateway 建立对等关系。一个 Connect 对等体（GRE 隧道）最多承载 5 Gbps，一个连接最多可以有 4 个对等体。本章的练习不使用 Connect，但第 8 节会在带宽比较中纳入它。

## 3. IPsec Site-to-Site VPN

**定义**：每个 AWS Site-to-Site VPN 连接都有**两条隧道**，每条隧道都有唯一的公有 IP 地址，并分别终止于不同的可用区。应配置两条隧道以实现冗余；当一条隧道不可用时（例如在维护期间），流量会自动切换到该连接的另一条隧道。

**行为：**

- **IKE 版本**：隧道可以允许 IKEv1 和 IKEv2。AWS 强烈建议使用 IKEv2；仅当设备不支持 IKEv2 时才使用 IKEv1。
- **各方向的隧道使用情况**：从本地到 AWS 的流量会同时使用两条隧道。从 AWS 到本地的流量会优先使用一条隧道，并在 AWS 侧发生故障时切换到另一条，因此客户网关必须**允许非对称路由**。在虚拟私有网关（VGW）上，该网关所有 VPN 连接中的一条隧道会被选为出站路径，并且不支持 ECMP。
- **静态路由与 BGP**：如果设备支持 BGP，应选择动态路由。AWS 建议使用支持 BGP 的设备，因为 BGP 存活性检查有助于故障时切换到第二条隧道。选择 BGP 后，不能同时指定静态路由。
- **ECMP**：Transit Gateway 上的 VPN 只有在使用**动态路由**时才能通过 ECMP 聚合隧道；使用静态路由的 VPN 不支持 ECMP。
- **带宽**：标准隧道最多承载 1.25 Gbps（最多 140,000 PPS）。大带宽隧道最多承载 5 Gbps，但仅适用于连接到 Transit Gateway 或 Cloud WAN 的 VPN；两条隧道必须使用相同的带宽设置，并且不能与加速 VPN 一起使用。
- **存活性**：死对等体检测超时时间为 30 秒或更长，超时操作可以是 `Clear`（结束 IKE 会话、停止隧道并清除路由）、`None` 或 `Restart`。AWS Knowledge Center 给出的 VPN 默认 BGP 保持时间为 30 秒。
- **NAT 后面的客户网关**：位于 NAT 后面的网关会使用 NAT 穿越（NAT-T，RFC 3948），将 ESP 封装在 UDP 中。第 7 节的 MTU 表显示，对于相同算法，启用 NAT-T 会降低 MTU。位于 CGNAT 后面的分支无法首先接受入站会话（见[第 5 部分](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat)），因此应将该分支设计为主动发起隧道。

**实践中**：不要仅仅因为“有两条隧道，所以冗余就做好了”而下结论。两条隧道能让 AWS 端点具备冗余；如果它们共用一个客户网关和一条互联网线路，那么这两者仍是单点故障。要实现客户侧冗余，请添加第二个客户网关和第二个 VPN 连接。

### 2026 年 12 月更新：后量子密钥交换

根据[2026年11月19日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/site-to-site-vpn-post-quantum/)，现在可以通过 `CreateVpnConnection` 和 `ModifyVpnTunnelOptions` API 在隧道选项中配置 Site-to-Site VPN 隧道使用后量子密钥交换方法。此功能不收取额外费用，并且在提供 Site-to-Site VPN 的所有商业区域和 AWS GovCloud（美国）区域均可用。

[VPN 数据保护页面](https://docs.aws.amazon.com/vpn/latest/s2svpn/data-protection.html)介绍了其机制：

- 该机制**仅适用于 IKEv2 隧道**。初始 Diffie-Hellman 交换之后，可以根据 RFC 9370 添加最多七轮额外的密钥交换。
- 使用 ML-KEM（NIST FIPS 203）的一轮交换会通过 **Diffie-Hellman 和 ML-KEM 两种交换**共同派生隧道密钥（混合密钥交换）。
- 要启用该功能，请分别为阶段 1 和阶段 2 添加额外的密钥交换轮次，并允许方法 35（ML-KEM-512）、36（ML-KEM-768）或 37（ML-KEM-1024）。在配置这些选项之前，现有隧道不会发生变化。

**设计影响**：客户网关必须支持 RFC 9370 和所选方法。如果将该轮次标记为 `required`，而设备不支持它，**隧道将无法建立**。在第 6 节的故障切换设计中，这意味着备用路径可能悄无声息地失效：每次只更改一条隧道或一个连接，之后确认两条隧道的 `TunnelState`，并让 IKEv1 隧道保持当前设置（此功能不适用于 IKEv1 隧道）。

## 4. Direct Connect

**定义**：Direct Connect 通过标准以太网光纤线缆，将你的网络连接到 Direct Connect 位置的 AWS 路由器。你可以在其上创建**虚拟接口（VIF）**，以访问 VPC 或 AWS 公共服务，并绕过路径上的互联网服务提供商。你的设备必须支持 802.1Q VLAN、BGP 和 BGP MD5 身份验证。

**连接类型：**

| 类型 | 速度 | VIF | 说明 |
|---|---|---|---|
| 专用连接 | 1、10、100、400 Gbps | 最多 50 个公有/私有 VIF，另加最多 4 个中转 VIF；总计 51 个（不能增加） | 单模光纤，每个端口速度对应固定的收发器标准 |
| 托管连接 | 合作伙伴提供的速率，从 50 Mbps 到 25 Gbps | 1 个（不能增加） | 只有符合条件的合作伙伴提供 1 Gbps 及以上速率；仅在有 100 Gbps 端口的地方提供 25 Gbps。AWS 会监管流量并丢弃超额流量 |

**VIF 类型：**

- **私有 VIF**：使用私有 IP 访问 VPC。直接连接到 VGW 时，可以访问同一区域中的一个 VPC；连接到 Direct Connect 网关时，可以跨账户和区域访问 VGW。
- **公有 VIF**：使用公有 IP 访问 AWS 公共服务。你通告的公有前缀必须属于你，AWS 会过滤入站流量，检查源地址是否属于你通告的前缀。
- **中转 VIF**：通过与 Direct Connect 网关关联的 Transit Gateway 进行访问，可用于任何速度的专用或托管连接。

**Direct Connect 网关**：这是一个全局资源，可与 VGW、Transit Gateway 或 Cloud WAN 核心网络关联。AWS 将其描述为**分布式 BGP 路由反射器集合**，位于数据流量路径之外，因此它不会造成单点故障。与工作簿 02 中的路由反射器类似，它反射路由，但不传输数据包。一个网关最多支持 20 个 VGW、6 个 Transit Gateway 和 30 个私有或中转 VIF。

**路由限制**：这些限制可能直接导致服务中断，因此应将其列入设计表。

- 对于从本地通过私有或中转 VIF 到 AWS 的流量，每个 BGP 会话默认分别接受 100 条 IPv4 和 IPv6 路由；通过前缀控制可分别提高到 1,000 条。**通告的路由数超过配额时，BGP 会话会进入空闲状态，并报告为 DOWN。**
- 公有 VIF 的 BGP 会话接受 1,000 条路由。
- 对于从 AWS 通过中转 VIF 到本地的流量，每个 Transit Gateway 最多通告 200 个前缀，IPv4 和 IPv6 合计。

**允许前缀**：对于 Transit Gateway 关联，Direct Connect 网关会**精确地**通告你输入的允许前缀。如果 VPC CIDR 为 `10.20.0.0/16`，允许前缀为 `10.0.0.0/8`，那么本地只会收到 `10.0.0.0/8`。相比之下，对于 VGW 关联，允许前缀充当过滤器，会放行相同或更小的 CIDR。第 6 节的陷阱就始于此处。

<a id="dx-lag"></a>

**LAG**：链路聚合组使用 LACP，将同一 Direct Connect 端点上的多个连接捆绑为一个逻辑连接。其规则如下：

- 所有连接都必须是专用连接，并且使用相同带宽。
- 低于 100 Gbps 时，一个 LAG 最多包含 4 个连接；在 100 或 400 Gbps 时，最多包含 2 个连接。
- 所有连接都必须终止于同一 Direct Connect 端点；不支持多机箱 LAG（MLAG）。
- 所有连接都以主动/主动方式运行。LAG 有一个最少链路数属性（默认值为 0）；设置该属性后，如果运行中的连接数量低于设定值，整个 LAG 就会关闭，以防剩余链路过载。

LAG 增加的是**容量**，但它在同一位置终止于同一设备，因此无法抵御位置故障。正如第 5 部分所述，单个流仍无法超过一条成员链路的带宽。使用 Resiliency Toolkit 模型设计位置冗余：**最大弹性**以 99.99% SLA 为目标，**高弹性**以 99.9% 为目标，但前提都是满足 Direct Connect SLA 的每一项要求；**开发和测试**则将连接分布在同一位置的不同设备上。

**MACsec**：选定位置的 10、100 和 400 Gbps **专用**连接支持 MACsec；1 Gbps 专用连接和任何托管连接均不支持。MACsec 是逐跳的 L2 加密，因此你的设备需要与 AWS 设备直接建立 L2 邻接关系，且任何最后一公里链路都必须对 L2 透明。仅支持 256 位密钥，100/400 Gbps 连接还必须使用扩展分组编号（XPN）。在 LAG 上，同一时间所有链路共用一个 MACsec 密钥。

### 2026 年 12 月更新：AWS Interconnect、最后一公里和多云

**Interconnect - last mile** 是一种托管私有连接，可将数据中心、分支机构或托管机房连接到 AWS；通过 AWS 控制台或合作伙伴门户订购，无需订购交叉连接或配置路由器。根据[2026年12月4日 Megaport 正式发布公告](https://aws.amazon.com/about-aws/whats-new/2026/12/interconnect-last-mile-ga-megaport/)和[2026年11月30日 AT&T 正式发布公告](https://aws.amazon.com/about-aws/whats-new/2026/11/interconnect-last-mile-ga-att/)：

- 默认情况下，每个连接都通过**两个物理隔离的位置和四条冗余链路**进行配置；其 99.99% 可用性 SLA **覆盖至 Direct Connect 端口**，并支持零停机维护。
- AWS 与合作伙伴边缘设备之间的流量默认使用 MACsec 加密。
- 可在控制台按需将带宽从 1 Gbps 扩展至 100 Gbps。
- 在预览公告中（[Megaport，2026年10月22日](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-announces-AWS-interconnect-last-mile-megaport-preview/)；[Equinix，2026年11月4日](https://aws.amazon.com/about-aws/whats-new/2026/11/interconnect-last-mile-preview-equinix/)），你可以选择一个区域、带宽和一个 **Direct Connect 网关**。AWS 和合作伙伴会预先配置容量，并为你配置 BGP 对等关系、VLAN 和 ASN。

| 合作伙伴 | 截至最新公告的状态 | AWS 提及的都会区 |
|---|---|---|
| Lumen | 正式发布 | 纽约，随后是北弗吉尼亚州（[2026年11月5日](https://aws.amazon.com/about-aws/whats-new/2026/11/interconnect-last-mile-northern-virginia/)） |
| AT&T | 正式发布（2026年11月30日） | 北弗吉尼亚州；公告称圣何塞将于 2026 年 12 月底提供 |
| Megaport | 正式发布（2026年12月4日） | 圣何塞和北弗吉尼亚州 |
| Equinix | 预览版：1 Gbps 连接免费 | 圣何塞（连接到美国西部（加利福尼亚北部））和北弗吉尼亚州（连接到美国东部（弗吉尼亚北部）） |

所有提及的都会区都在美国，**没有列出亚太地区的都会区**。区域可达范围是另一个问题：Lumen 表示，其北弗吉尼亚州连接可以访问除中国区域之外的所有 AWS 公共区域，以及 Local Zones；Equinix 预览版仅限美国西部（加利福尼亚北部）和美国东部（弗吉尼亚北部）；其他公告提及了都会区，但未说明连接可访问哪些区域。由于连接终止于 Direct Connect 网关，本章中的允许前缀和 Transit Gateway 规则同样适用于此处；这些连接如何提供 BFD 和第 6 节中的 BGP 社区，公告并未说明，因此这里尚未验证。

**Interconnect - multicloud** 可在 AWS 与其他云服务提供商之间配置私有连接。根据[2026年11月17日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-announces-AWS-interconnect-multicloud-azure-ga/)，该服务现已与 Microsoft Azure 一起正式推出，同时支持 Google Cloud 和 Oracle Cloud Infrastructure。Azure 仅在美国东部（弗吉尼亚北部）、亚太地区（悉尼）和欧洲（法兰克福）提供；**未列出亚太地区（首尔）**。

## 5. Transit Gateway

**定义**：Transit Gateway 是一个区域级虚拟路由器，用于在 VPC 和本地网络之间传输流量。一个连接既是数据包的源，也是数据包的目的地；你可以连接 VPC、VPN 连接、VPN Concentrator、Direct Connect 网关、Connect 连接、对等连接和网络功能连接（AWS Network Firewall 或 Gateway Load Balancer 端点服务，参见本节末尾的更新）。

**路由表规则：**

- 一个连接只能与**一个**路由表关联（或者改为与一个策略表关联；见下文更新），但可以向**多个**路由表传播路由。传播的路由无法过滤。
- 动态路由 VPN 会通过 BGP 将其关联路由表中的路由通告给客户网关。Direct Connect 网关连接会通告其允许前缀。
- 对于相同目的地，静态路由优先于传播路由，且传播路由不会显示在路由表中。
- Transit Gateway 只显示优选路由。同一路由通过 DX 和 VPN 到达时，表中会显示 DX 路由；只有在 DX 路由不再通告后，VPN 路由才会出现。
- 对等连接仅支持静态路由。

**路由评估顺序**：首先选择最长前缀。对于来自不同连接类型的相同 CIDR，优先级如下：

1. 静态路由（例如 Site-to-Site VPN 静态路由）
2. 系统路由（用于 1:1 NAT）
3. 引用前缀列表的路由
4. VPC 传播路由
5. Direct Connect 网关传播路由
6. Transit Gateway Connect 传播路由
7. 通过私有 Direct Connect 传播的 Site-to-Site VPN 路由
8. Site-to-Site VPN 传播路由
9. Site-to-Site VPN Concentrator 传播路由
10. Client VPN 传播路由
11. Transit Gateway 对等连接（Cloud WAN）传播路由

只有当相同 CIDR 来自**同一种连接类型**时，才会比较 BGP 属性：较短的 AS_PATH 优先，其次是较低的 MED，然后是在支持的情况下 eBGP 优先于 iBGP。未通告 MED 的路由，在 Direct Connect 连接上默认值为 0，在 VPN 和 Connect 连接上默认值为 100。不同连接类型之间不支持 ECMP（例如 VPN 与 VPC 之间）；此时由上述评估顺序选出一条路由。

**MTU 和带宽**：VPC、Direct Connect、Connect 和对等连接之间的流量 MTU 为 8500 字节；通过 VPN 的流量 MTU 为 1500。Transit Gateway 会对所有数据包进行 MSS 夹紧。仅对从 VPC 和 Connect 连接进入的流量支持路径 MTU 发现；VPN、Direct Connect 和对等连接进入的流量不支持。VPC 连接和 Direct Connect 网关的带宽上限均为每个方向、每个可用区 100 Gbps。

<a id="tgw-2026-updates"></a>

### 2026 年 12 月更新：策略表、1:1 NAT 和网络功能连接

**基于策略的路由（PBR**）。根据[2026年7月30日公告](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-transit-gateway-policy-based-routing/)，PBR 已在提供 Transit Gateway 的所有商业区域正式推出；[2026年12月14日公告](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-transit-gateway-policy-based-routing/)则将其扩展到 AWS GovCloud（美国东部）和 AWS GovCloud（美国西部）。除标准 Transit Gateway 费用外不收取额外费用。根据[策略表概念](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-policy-tables-concepts.html)和[限制](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-policy-tables-limitations.html)页面：

- 一个连接**只能关联策略表或路由表，不能同时关联两者**。
- 策略规则可以匹配源 CIDR、目标 CIDR、协议、源端口和目标端口的任意组合（省略的字段可匹配任意值；端口范围仅适用于 TCP `6` 和 UDP `17`），并指定一个**目标路由表**。客户规则（编号 1 至 50,000）按编号升序评估，**第一个匹配项优先**；系统管理的条目（例如对等连接上的 Cloud WAN 网段隔离）会先于客户规则评估，并以规则编号 `*` 显示。
- **如果没有规则匹配，数据包就会被丢弃**（隐式拒绝）。如果未匹配流量仍应到达路由表，请添加一个编号较大的全匹配规则。

PBR 不会取代上述评估顺序；它决定的是**使用哪个路由表**。被选中的路由表仍会按照最长前缀和连接类型顺序转发流量。

**第 6 节故障切换设计中的陷阱**：将策略表关联到 **Site-to-Site VPN 或 Connect** 连接后，会停止向该对等端通告**所有 BGP 路由**。Direct Connect 网关连接仍会通告其允许前缀。应让备用 VPN 与路由表关联，正如 [AWS Networking 博客](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-policy-based-routing-for-aws-transit-gateway/)中的参考架构所示。同一篇文章还补充了两条运维规则：每条正向规则都应有一条反向规则，确保回复流量经过同一个有状态防火墙；协议或端口规则可能不适用于分片数据包。

**1:1 NAT**。根据[2026年10月23日公告](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-transit-gateway-cloud-wan-1-1-nat/)，Transit Gateway 和 Cloud WAN 可通过区域级私有 NAT 网关集成，在连接本身上转换地址；所有提供相关服务的商业区域均可使用；价格请参阅 Amazon VPC 定价页面。[1:1 NAT 页面](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat.html)对其进行了定义：

- 一条规则将**一个连接**上的一个原始 CIDR 映射到一个前缀长度**相同**的 NAT CIDR；主机位保持不变（`10.0.0.5` 变为 `100.64.1.5`），端口不变。
- 转换是**无状态的**，并且双向生效，因此任一侧都可以发起连接。该功能**仅适用于 IPv4**；IPv6 会未经转换直接通过。
- 支持 VPC、Direct Connect 网关、Site-to-Site VPN、Connect、对等连接和 VPN Concentrator 连接；不支持 Cloud WAN 对等连接或路由表连接、网络功能连接或 Client VPN。启用了**设备模式**的 VPC 连接不能启用 NAT；Connect 连接及其传输连接也不能同时启用 NAT。
- 如果有两个相同的 CIDR，必须分别转换**两侧**；只转换一侧会失败，因为未转换的 VPC 会将回复流量本地发送到自己的 CIDR。

路由评估顺序第 2 步中的“系统路由（用于 1:1 NAT）”就是这些 NAT 路由。根据[路由行为页面](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat-routing.html)，对于 `NatSystemRouteSupport` 设置为 `enable`（默认值）的 Direct Connect 网关或 BGP VPN 连接，只有在你的网络通告了与原始 CIDR 重叠的路由时，NAT CIDR 的系统路由才会保持活动状态；否则该路由会变成**黑洞路由**。规则是按连接设置的，因此 DX 网关连接上的转换不会随流量转移到备用 VPN：应在两条路径上配置匹配的规则，否则故障切换路径上的地址会不同。AWS 还指出，修改 NAT 规则时会短暂丢失流量，因此应在维护时段安排更改。

**Gateway Load Balancer 类型的网络功能连接**。根据[2026年11月17日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/transit-gateway-gwlb-integration/)，Transit Gateway 可以直接连接到 Gateway Load Balancer 端点服务（也可以位于另一个账户中）。Transit Gateway 会在你选择的每个可用区中创建并管理一个 GWLB 端点（最多 16 个，见[连接指南](https://docs.aws.amazon.com/vpc/latest/tgw/manage-nf-attachment-gwlb.html)），因此检查 VPC 不需要自己的端点子网或路由表。[网络功能连接](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nf-fw.html)支持路由表关联，且**仅支持静态路由**，不支持路由传播。[配套公告](https://aws.amazon.com/about-aws/whats-new/2026/11/transit-gateway-firewall-context-sharing/)新增了上下文共享：Transit Gateway 会将源连接、VPC、子网和安全组嵌入发送给防火墙的流量中。除中东（巴林）和中东（阿联酋）外，所有提供相关服务的商业区域以及 AWS GovCloud（美国）区域均可使用这两项功能。检查路径设计及其限制见 [GWLB 和 GENEVE 检查](../../security/16-gwlb-geneve-inspection.md#tgw-network-function-attachment)；本章只记录路由表中的另一种连接类型。

### 2026 年 12 月更新：Cloud WAN 与跨区域弹性

- **Direct Connect 连接上的 BGP 社区**（[2026年11月12日](https://aws.amazon.com/about-aws/whats-new/2026/11/cloud-wan-bgp-community-directconnect/)）：此前，Cloud WAN 路由策略只会评估 Site-to-Site VPN 和 Connect 连接上的 BGP 社区。现在也会评估 Direct Connect 连接上的 BGP 社区，因此你可以在本地为路由打标签，在 Cloud WAN 内进行过滤或优先级选择（例如区分生产和灾难恢复），并通过 Direct Connect 传播社区。这些是 Cloud WAN 策略匹配项，与第 6 节中 Direct Connect 本身遵循的 `7224:7xxx` 本地优先级社区不同。
- **Flow Logs**（[2026年11月11日](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-cloud-wan-flow-logs/)）：可以为整个核心网络、单个核心网络边缘或各个连接启用 VPC Flow Logs。记录包含地址、端口、协议、流量量和数据包丢失计数器，以及 Cloud WAN 元数据（网段、区域、服务插入跃点、连接），并发送到 CloudWatch Logs、S3 或 Data Firehose。Cloud WAN 不收取额外费用；目标服务费用另计。
- **策略试运行**（[2026年12月2日](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-cloud-wan-policy-dry-run/)）：它会比较新版本核心网络策略将生成的路由与当前生效的路由，并覆盖每个网段、网络功能组和边缘位置；为每条路由标记新增、删除、修改或未修改，并标记重叠路由。该功能是只读的，不会阻止部署，因此应将其输出附在变更评审中，而不是将其视为审批关卡。
- **Multipath Resilience**（[2026年11月17日](https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-tgw-cloudwan-99999-sla/)）：对于跨区域 VPC 对等连接、跨区域 Transit Gateway 对等连接以及跨区域 Cloud WAN 流量，网络会通过物理隔离的多条路径发送每个数据包的副本，并交付最先到达的副本，提供 99.999% 可用性 SLA。该功能已在美国东部（弗吉尼亚北部）、美国东部（俄亥俄）、美国西部（加利福尼亚北部）、美国西部（俄勒冈）和欧洲（爱尔兰）正式推出；**未列出亚太地区（首尔）**。公告将其范围限定为这些 AWS 骨干网路径，未提及 Direct Connect 或 VPN 段，因此应将第 4 节中的混合网络 SLA 作为独立条目保留。

<a id="failover-design"></a>

## 6. 故障切换设计：DX 主用，VPN 备用

请按**每个方向**阅读本节。从本地到 AWS 的路径由**你的路由器策略**选择；从 AWS 到本地的路径由 **AWS 的评估顺序**选择。只更改一侧会导致路径不对称，有状态防火墙可能会丢弃回复流量。

![混合网络故障切换动画。① 本地路由器（AS 65010，10.10.0.0/16）通过 DX 和 VPN 学到两条通往 VPC 10.20.0.0/16 的 BGP 路径，根据 LOCAL_PREF 200 选择 DX 路径，并通过 DX 连接的 802.1Q VLAN 101（中转 VIF）向 10.20.1.10 发送数据包。② 数据包经过 DX 位置后到达 Transit Gateway，目的地址保持不变，TGW 路由表将其转发到 VPC 连接。DX 网关只反射 BGP 路由，不在数据路径上。③ DX 链路被切断。BFD 在 300 毫秒间隔内连续三次收不到响应后，BGP 会话变为 DOWN，DX 路由在两端都被撤销，本地的最佳路径切换到 LOCAL_PREF 为 100 的 VPN 隧道。④ 下一个数据包沿 VPN 路径传输：IPsec 添加 ESP 和外层 IP 标头（源地址 203.0.113.10，目标地址 198.51.100.10），数据包穿过互联网。⑤ 在 Transit Gateway 的 VPN 连接上移除 ESP，并将目标为 10.20.1.10 的原始数据包转发到 VPC。由于 DX 路由已消失，返回流量也使用 VPN 传播的路由。](../../.gitbook/assets/en-networking-expert-07-wan-hybrid-connectivity-anim-0.svg)

### AWS 到本地：AWS 选择的路径

**在 Transit Gateway 上**，第 5 节的评估顺序按原样适用：

1. **首先选择最长前缀**。如果本地通过 VPN 通告 `10.10.1.0/24`，通过 DX 通告 `10.10.0.0/16`，那么发往 `10.10.1.0/24` 的流量会通过 VPN。要让 DX 保持主用，请在两条路径上通告**完全相同的前缀**。
2. **对于相同 CIDR，连接类型优先于 AS_PATH**。DX 网关传播的路由总是优先于 VPN 传播的路由，因此在 VPN 通告中添加 AS_PATH 前置并不能影响 DX 与 VPN 之间的选择。反过来，VPN 上的**静态路由**优先于 DX 传播的路由，会让 VPN 在不易察觉的情况下成为主用路径。应使用 BGP 构建备用 VPN。
3. **仅在同一种类型内比较 BGP 属性**，例如在多个 DX VIF 之间，或在多个 VPN 连接之间进行比较。

**在 VGW 上**，优先级顺序不同：对于相同前缀，Direct Connect BGP 路由优先于 VPN 静态路由，VPN 静态路由优先于 VPN BGP 路由；在 VPN BGP 路由之间，较短的 AS_PATH 优先，其次是在第一个 AS 相同时选择较低的 MED。不要将这两种优先级顺序混为一谈。

**在多个 DX VIF 之间**，AWS 按以下顺序比较私有和中转 VIF 路由：

| 顺序 | 标准 | 设计中的用法 |
|---|---|---|
| 1 | 最长前缀 | 使用更具体的路由表示主动/备用关系 |
| 2 | 本地优先级社区 | `7224:7300`（高）、`7224:7200`（中）、`7224:7100`（低）；标准社区，在 AS_PATH 之前评估。扩展社区（如路由目标）不用于优先级评估，并且可能会被移除 |
| 3 | AS_PATH 长度 | 在前缀和本地优先级相同时使用前置 |
| 4 | MED | 优先级最低；AWS 不建议依赖 MED |
| 平局 | ECMP | AS_PATH 长度和属性相同时，在 VIF 之间进行负载分担 |

如果不使用社区，AWS 会优先选择**与该 AWS 区域关联**的 Direct Connect 位置。要实现主动/主动，请对所有 VIF 设置相同的社区（例如 `7224:7200`）；要实现主动/备用，请对主用 VIF 设置 `7224:7300`，对备用 VIF 设置 `7224:7100`。这些社区设置的是**返回本地**流量的优先级。

**环路预防**：如果路由的 AS_PATH 中包含两次或更多 Direct Connect ASN `7224`，AWS 会将其视为环路，不会安装该路由。当从一个 VIF 学到的 AWS 路由通过另一个 VIF 重新通告时，就会发生这种情况；请将从 AWS 学到的路由过滤掉，不要再通告给 AWS。

### 本地到 AWS：你的路由器选择的路径

AWS 会通过 DX（允许前缀）和 VPN（TGW 路由表中的路由）通告相同的 VPC 路由。你的路由器会按照工作簿 02 中的 BGP 选择规则比较这些路由，因此，为从 DX 学到的路由设置更高的 LOCAL_PREF，就能让 DX 成为主用路径。动画中的 LOCAL_PREF 200/100 就是该策略的体现。

**允许前缀陷阱**：如果允许前缀汇总为 `10.0.0.0/8`，而 VPN 从 TGW 路由表通告 `10.20.0.0/16`，你的路由器就会选择**更长的 VPN 前缀**。LOCAL_PREF 只会比较相同前缀的路径，无法解决这个问题。应使允许前缀长度与 VPN 侧一致，或者在你的路由器上以相同方式汇总从 VPN 学到的路由。

### 检测时间预算

| 机制 | 数值 | 信息来源类型 |
|---|---|---|
| DX 上的 BFD | AWS 侧会自动启用异步 BFD，但只有在你的路由器上配置后才会生效；最小间隔为 300 毫秒，乘数为 3 | Direct Connect FAQ 和用户指南 |
| 不使用 BFD 时的 DX BGP | 90 秒内未收到 keepalive 后，会话会在保持时间到期时断开 | AWS Knowledge Center |
| VPN BGP | 默认保持时间为 30 秒 | AWS Knowledge Center |
| VPN DPD | 30 秒或更长；超时操作为 `Clear`、`None` 或 `Restart` | VPN 用户指南 |

BFD 检测到故障后，BGP 邻居关系会快速拆除，不必等待保持时间到期。根据 RFC 5880，BFD 检测时间等于远端乘数乘以协商间隔，因此 300 毫秒 × 3 约为 0.9 秒。但是，**检测时间并不等于恢复时间**。恢复时间还包括路由撤销与传播、两台路由器上的 FIB 编程，以及反方向路径切换；AWS 没有公布这些步骤的固定数值。在设计文档中，应引用检测数值，并将其余部分标注为**测量之前的假设**，使用工作簿 02 中的测量节点（操作时间、首次变化、FIB 变化、持续恢复）。

### 2026 年 12 月更新：通过 BGP 社区发送维护信号

根据[2026年12月9日公告](https://aws.amazon.com/about-aws/whats-new/2026/12/direct-connect-maintenance-bgp/)，现在对于来自正在维护的端点的路由，Direct Connect 会附加两个 BGP 社区：`7224:2200` 和 RFC 8326 的 GRACEFUL_SHUTDOWN 众所周知社区（`65535:0`）。这是一个明确的触发信号，可在路由撤销前将流量切换出去。现有的维护前 AS_PATH 前置仍会继续使用，但仅靠前置并不总是足以转移流量，尤其是客户在自己的网络中使用不同长度的 AS_PATH 前置时。在路由器上设置匹配这些社区并降低对应路由优先级的策略，即可将上述故障切换设计扩展到计划内维护。

### 2026 年 12 月更新：混合路径上的 DNS 故障切换与解析

BGP 会在路径之间切换数据包；DNS 会在端点之间切换客户端。Route 53 的两项变更为混合网络设计增加了第二层：

- **私有端点运行状况检查**（[2026年11月19日](https://aws.amazon.com/about-aws/whats-new/2026/11/route-53-private-endpoint-health-checks/)）：Route 53 可以通过 HTTP、HTTPS 或 TCP，按 IP 地址、域名或端口对私有目标进行运行状况检查，包括通过 Direct Connect 或 Site-to-Site VPN 从 VPC 可达的本地端点；检查结果可用于私有托管区的记录，因此故障切换不再需要 CloudWatch 告警和 Lambda 循环。AWS 表示，检测和 DNS 故障切换旨在数秒内而非数分钟内完成，但公告没有公布固定数值；应将其作为**测量之前的假设**填入上方的时间预算。所有商业区域均可使用。
- **通过 Cloud WAN 使用 Global Resolver**（[2026年11月17日](https://aws.amazon.com/about-aws/whats-new/2026/11/route-53-global-resolver-cloud-wan/)）：本地客户端通过现有 Direct Connect 或 VPN 连接，将 DNS 查询转发到可通过私有网络路由的任播地址（IPv4 或 IPv6；选择时需避免与 Cloud WAN 中的地址冲突），并可在启用的两个或更多区域之间自动故障切换。DNS 视图会根据 Cloud WAN 网段选择适用的私有托管区和 DNS Firewall 规则。在 Global Resolver 和 Cloud WAN 均可用的区域中提供。

**设计检查**：如果 DNS 运行状况检查和 BGP 故障切换会对同一故障作出反应，请在场景表中同时记录两者，并检查它们的行为是否一致。如果 DNS 响应将客户端切换到 DR 站点，而 BGP 仍优先选择主用路径（或反过来），就会造成新的非对称故障。

## 7. 隧道两端的 MTU 和 MSS

| 网段 | MTU | 说明 |
|---|---|---|
| Site-to-Site VPN | 最大 1446 字节，MSS 为 1406 | 不支持巨型帧和路径 MTU 发现；某些算法和 NAT-T 会使数值更小 |
| 私有 VIF | 1500 或 9001 | 链路层帧为 1522 或 9023 字节 |
| 中转 VIF | 1500 或 8500 | Transit Gateway 上的巨型帧仅支持 8500 |
| Transit Gateway | VPC、DX、Connect、对等连接之间为 8500；通过 VPN 为 1500 | 对所有数据包进行 MSS 夹紧；仅支持 VPC 和 Connect 入站流量的 PMTUD |

AWS 推荐的 VPN MTU/MSS 值示例（IPv4 MSS）：

| 加密算法 | 完整性算法 | NAT-T | MTU | MSS |
|---|---|---|---|---|
| AES-GCM-16 | 不适用 | 已禁用 | 1446 | 1406 |
| AES-GCM-16 | 不适用 | 已启用 | 1438 | 1398 |
| AES-CBC | SHA1/SHA2-256 | 已禁用 | 1438 | 1398 |
| AES-CBC | SHA2-512 | 已启用 | 1406 | 1366 |

**行为：**

- AWS 建议客户网关在**加密之前**进行分片。VPN 会在转发之前重新组装分片，因此还要检查重新组装后的数据包是否符合下一网段的限制（例如 Direct Connect）。
- 将 VIF 改为巨型 MTU 可能会更新底层连接，从而导致该连接上的每个 VIF 中断最多 30 秒；请在维护时段进行更改。
- 如果两个私有 VIF 通告相同路由但 MTU 不同，或者 Site-to-Site VPN 通告了相同路由，则使用 MTU 1500。

**设计要点**：在故障切换设计中，**重要的是备用路径的 MTU**。如果一个 TCP 连接通过 DX 建立，使用了较大的 MSS，随后切换到 VPN，那么在不支持 PMTUD 的网段上，设置了 DF 位的大数据包可能会被悄悄丢弃。本练习中，请比较两种方案：在路由器上将混合流量的 MSS 夹紧到所选算法的 VPN 值；或者在 VPN 作为备用路径时，将 VIF 保持在 1500 MTU。

## 8. 带宽、延迟和成本权衡

| 连接 | 带宽（官方限制） | 延迟和质量 | 冗余单位 | 成本项目 |
|---|---|---|---|---|
| 专用 DX | 1/10/100/400 Gbps，可通过 LAG 捆绑 | 专用路径，绕过互联网服务提供商 | 连接、设备、位置（Resiliency Toolkit 模型） | 端口时长、出站数据传输 |
| 托管 DX | 50 Mbps 至 25 Gbps | 流量经过合作伙伴网络；AWS 会将流量限制在合同速率以内 | 每个托管连接、合作伙伴网络 | 相同的 AWS 费用项目，以及合作伙伴费用 |
| 标准 VPN 隧道 | 每条隧道最多 1.25 Gbps、140,000 PPS | 互联网路径，尽力而为 | 两条隧道（AWS 侧）；客户网关和线路需单独考虑 | 连接时长、出站数据传输、每条隧道的公有 IPv4 地址 |
| VPN 大带宽隧道 | 每条隧道最多 5 Gbps（仅限 TGW 和 Cloud WAN） | 与标准隧道相同；MTU 限制相同 | 同上 | 单独的连接小时费用 |
| TGW 上的 VPN ECMP | 多条动态路由隧道的带宽总和 | 按流分配；单个流受单条隧道的上限约束 | 每条隧道和每个连接 | VPN 费用，以及 TGW 连接小时费用和每 GB 处理费 |
| Connect（SD-WAN） | 每个对等体 5 Gbps，每个连接 4 个对等体 | 取决于底层传输（VPC 或 DX） | 每个对等体和连接 | TGW 连接小时费用，以及传输连接的处理费 |

Transit Gateway 按连接小时数收费，并针对来自 VPC、Direct Connect 和 VPN 连接的已处理流量按 GB 收费。单位价格会因区域和时间而异，因此设计中只记录**成本项目**；请在检查当天根据定价页面计算费用。

## 9. 设计练习：两个站点和一个区域

这是一个不创建任何资源的桌面检查。将结果标注为**设计评审**。

**输入：**

| 位置 | 地址和 ASN | 连接方式 |
|---|---|---|
| 站点 A（总部数据中心） | `10.10.0.0/16`，AS 65010 | 在两个不同的 DX 位置（DX-1、DX-2）各有一个 10 Gbps 专用连接，每个连接上有一个中转 VIF；一条互联网线路，配一个客户网关 |
| 站点 B（分支机构） | `10.30.0.0/16`，AS 65030 | 来自不同运营商的两条互联网线路，每条线路配一个客户网关和一个 VPN 连接；没有 DX |
| 区域 | VPC `10.20.0.0/16`、一个 Transit Gateway（示例 Amazon ASN 64512）、一个 Direct Connect 网关（示例 ASN 64513） | DX 网关和三个 VPN 都连接到同一个 TGW |

站点 A 到站点 B 的流量使用现有 MPLS 服务，不在本练习范围内。假设所有 VPN 都使用 BGP、IKEv2 和禁用 NAT-T 的 AES-GCM。

**服务级目标**：这些是学习者设定的设计目标，不是 AWS SLA。

- 站点 A → VPC：任何一个 DX 连接、设备或位置发生故障时，仍保持至少 5 Gbps 带宽；目标是在检测到故障后的 5 秒内恢复双向数据路径。如果两个 DX 连接都故障，则允许通过 VPN 降级运行。
- 站点 B → VPC：一条线路或一个客户网关发生故障时仍保持连接；在 BGP 保持时间内完成切换即可接受。

**任务：**

1. **通告表**：记录每条路径上是谁通告哪些前缀：DX 网关的允许前缀、每个 VPN 从 TGW 路由表收到的路由，以及站点 A 和 B 通告给 AWS 的内容。并与配额进行比较（每个 DX BGP 会话默认 100 条，每个 TGW 200 条）。
2. **策略表**：设置站点 A 的 LOCAL_PREF（DX-1、DX-2、VPN）、DX VIF 上的本地优先级社区，以及 TGW 路由表的关联和传播。根据 5 Gbps 目标决定两个 DX 连接采用主动/主动还是主动/备用。
3. **路径预测**：对于下列每种场景，记录站点 A → VPC、VPC → 站点 A、站点 B → VPC 和 VPC → 站点 B 的路径，并标出**决定该路径的规则步骤**（例如，“TGW 评估顺序第 5 步，DX 网关传播路由”）。
4. **时间预算**：对于每种场景，记录检测机制及其数值，列出在测量之前暂时作为假设的项目，并判断是否达到目标。
5. **MTU 决策**：选择中转 VIF MTU 和站点 A 的 MSS 夹紧值，并说明理由。

| 场景 | 站点 A → VPC | VPC → 站点 A | 应用的规则 | 检测 | 剩余带宽 | 结论 |
|---|---|---|---|---|---|---|
| 正常 | | | | | | |
| DX-1 连接故障 | | | | | | |
| DX 位置 1 完全故障 | | | | | | |
| DX-1 和 DX-2 同时故障 | | | | | | |
| DX-1 故障，且站点 A 路由器未配置 BFD | | | | | | |
| 站点 B 一条线路故障 | | | | | | |
| DX-1 恢复 | | | | | | |

**评审标准**：每个单元格都至少引用一条源文档中的规则。请自查：

- 是否使用 TGW 评估顺序解释了正常情况下 VPC → 站点 A 为什么使用 DX，而不是笼统地说“DX 更快”？
- 是否避免了在 VPN 上使用静态路由？如果使用了，是否发现即使在正常情况下 VPN 也会优先？
- 允许前缀和 VPN 通告的前缀长度是否相同？如果不同，哪个方向的流量会转到 VPN？
- 是否发现缺少 BFD 的场景无法达到 5 秒目标（BGP 保持时间为 90 秒）？
- 如果两个 DX 连接都故障，是否记录了带宽会降低到 VPN 限制（每条标准隧道 1.25 Gbps；使用 ECMP 时为隧道带宽总和），并且单个流不能超过一条隧道的上限？
- 是否根据备用路径确定了 MTU？

## 10. 观察故障与恢复

如果没有真实环境，本节的练习就是判断**哪些证据可以确定每项结论**。以后如果你能在获准使用的现有环境中重现某种场景，请收集这些证据。

| 层 | 检查内容 | 单靠这些证据无法证明的内容 |
|---|---|---|
| 你的路由器 BGP 表 | 两条候选路径、LOCAL_PREF、最佳路径标记 | AWS 侧的返回路径 |
| 你的路由器 FIB 和数据包抓取 | 实际出接口、隧道接口上的 ESP | 每个应用流都成功 |
| TGW 路由表 | 单条优选路由；只有 DX 路由被撤销后才会显示备用 VPN 路由 | 数据包实际经过的路径 |
| CloudWatch | VPN `TunnelState`、DX VIF `VirtualInterfaceBgpStatus` | 数据平面丢包何时开始和结束 |
| 源端探测 | 丢包时段、持续恢复开始时间 | 大数据包或所有端口 |

**故障切回也是一次故障**。DX 恢复且 BGP 重新建立后，TGW 上 DX 网关传播的路由会再次胜出，你的路由器上 LOCAL_PREF 更高的 DX 路由也会再次胜出，因此流量会**自动**切回，造成又一次路径变化和 MTU 变化。不稳定的链路可能导致路径反复切换；应预先定义持续恢复标准（例如连续收到回复并设定观察窗口）。与工作簿 02 中一样，未观察到丢包只说明采样分辨率没有捕捉到中断。

## 11. 交付物和完成标准

| 交付物 | 完成条件 |
|---|---|
| 拓扑图 | 会话和数据链路清晰区分，且 DX 网关位于数据路径之外 |
| 通告表和策略表 | 记录并根据配额检查允许前缀、VPN 通告、LOCAL_PREF、社区以及 TGW 关联/传播设置 |
| 场景表 | 七种场景均记录了两个方向的路径、应用的规则、检测数值、剩余带宽和结论 |
| MTU 决策 | 根据备用路径确定 MSS 值，并附上其来源表 |
| 未知项清单 | 对于未公布固定数值的项目（例如路由传播和 FIB 编程时间），标注为测量前的假设 |

当你能够结合来源解释各方向的选择规则、连接类型顺序与 AS_PATH 的关系、允许前缀陷阱、检测时间与恢复时间的区别，以及为什么备用路径决定 MTU 时，就算完成了。将结果表纳入[自动化综合项目](06-automation-capstone.md)的变更评审，并在[云内路径和 CNI 设计](05-cloud-cni-design.md)中继续学习云内路径。跨组织 VPC 选项请参阅[跨组织 VPC 连接](../05-cross-org-vpc-connectivity.md)，EKS Hybrid Nodes 的网络要求请参阅[Hybrid Nodes 网络配置](../../eks-hybrid-nodes/02-network-configuration.md)。最后完成[测验](../../quizzes/networking/expert/07-wan-hybrid-connectivity-quiz.md)。

## 参考资料

AWS Direct Connect

- [什么是 Direct Connect？](https://docs.aws.amazon.com/directconnect/latest/UserGuide/Welcome.html)（VIF 类型、网络要求、BFD、定价项目）
- [Direct Connect 配额](https://docs.aws.amazon.com/directconnect/latest/UserGuide/limits.html)
- [托管连接](https://docs.aws.amazon.com/directconnect/latest/UserGuide/hosted_connection.html)
- [虚拟接口和 MTU](https://docs.aws.amazon.com/directconnect/latest/UserGuide/WorkingWithVirtualInterfaces.html)
- [路由策略和 BGP 社区](https://docs.aws.amazon.com/directconnect/latest/UserGuide/routing-and-bgp.html)
- [Direct Connect 网关](https://docs.aws.amazon.com/directconnect/latest/UserGuide/direct-connect-gateways-intro.html)、[允许前缀交互](https://docs.aws.amazon.com/directconnect/latest/UserGuide/allowed-to-prefixes.html)
- [链路聚合组](https://docs.aws.amazon.com/directconnect/latest/UserGuide/lags.html)、[MAC 安全](https://docs.aws.amazon.com/directconnect/latest/UserGuide/MACsec.html)、[Resiliency Toolkit](https://docs.aws.amazon.com/directconnect/latest/UserGuide/resiliency_toolkit.html)
- [Direct Connect 常见问题](https://aws.amazon.com/directconnect/faqs/)（BFD 默认值、支持 MACsec 的连接）
- [AWS Knowledge Center：为 Direct Connect 启用 BFD](https://repost.aws/knowledge-center/enable-bfd-direct-connect)（未启用 BFD 时 90 秒的 BGP 保持时间）
- [Direct Connect 虚拟接口 BGP 运行状况的 CloudWatch 指标](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-cloudwatch-metrics-for-aws-direct-connect-virtual-interface-bgp-health-and-prefix-count/)

AWS Site-to-Site VPN

- [隧道选项](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNTunnels.html)、[配置隧道选项](https://docs.aws.amazon.com/vpn/latest/s2svpn/tunnel-configure.html)
- [路由选项](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNRoutingTypes.html)、[静态路由和动态路由](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-static-dynamic.html)、[路由表和路由优先级](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-route-priority.html)
- [Site-to-Site VPN 配额](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-limits.html)（带宽、PPS、MTU、路由数量）
- [Site-to-Site VPN 中的数据保护](https://docs.aws.amazon.com/vpn/latest/s2svpn/data-protection.html)（混合后量子密钥交换、ML-KEM 方法 35 至 37）
- [客户网关设备的最佳实践](https://docs.aws.amazon.com/vpn/latest/s2svpn/cgw-best-practice.html)（IKEv2、加密前分片、逐算法 MTU/MSS）
- [使用 CloudWatch 监控 VPN 隧道](https://docs.aws.amazon.com/vpn/latest/s2svpn/monitoring-cloudwatch-vpn.html)
- [AWS Knowledge Center：使用 BGP 日志排查 VPN 隧道问题](https://repost.aws/knowledge-center/vpn-bgp-logs-troubleshoot-tunnel)（默认保持时间为 30 秒）
- [AWS VPN 定价](https://aws.amazon.com/vpn/pricing/)

AWS Transit Gateway

- [AWS Transit Gateway 的工作原理](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html)（连接、关联和传播、路由评估顺序、ECMP）
- [Transit Gateway 配额](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html)（带宽、MTU、MSS 夹紧、PMTUD）
- [AWS Transit Gateway 定价](https://aws.amazon.com/transit-gateway/pricing/)
- [策略表概念](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-policy-tables-concepts.html)、[策略表限制](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-policy-tables-limitations.html)、[AWS Transit Gateway 基于策略的路由介绍](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-policy-based-routing-for-aws-transit-gateway/)
- [AWS Transit Gateway 中的 1:1 NAT](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat.html)、[1:1 NAT 的路由行为](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat-routing.html)
- [网络功能连接](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nf-fw.html)、[管理 Gateway Load Balancer 类型的网络功能连接](https://docs.aws.amazon.com/vpc/latest/tgw/manage-nf-attachment-gwlb.html)

AWS Interconnect、Cloud WAN 和 Route 53（2026 年 12 月更新中引用的 What's New 公告）

- [AWS Interconnect 用户指南](https://docs.aws.amazon.com/interconnect/latest/userguide/what-is-interconnect.html)
- [Cloud WAN Flow Logs](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cwan-flow-logs)、[Cloud WAN 路由策略](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cloudwan-routing-policies.html)
- [Route 53 私有端点运行状况检查](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/health-checks-private-endpoints.html)、[Route 53 Global Resolver](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/gr-what-is-global-resolver.html)

标准和供应商文档

- [RFC 5880：双向转发检测](https://www.rfc-editor.org/rfc/rfc5880.html)
- [RFC 7296：IKEv2](https://www.rfc-editor.org/rfc/rfc7296.html)、[RFC 9370：IKEv2 中的多重密钥交换](https://www.rfc-editor.org/rfc/rfc9370.html)、[RFC 4303：ESP](https://www.rfc-editor.org/rfc/rfc4303.html)、[RFC 3948：IPsec ESP 数据包的 UDP 封装](https://www.rfc-editor.org/rfc/rfc3948.html)
- [RFC 4271：BGP-4](https://www.rfc-editor.org/rfc/rfc4271.html)、[RFC 1997：BGP 社区](https://www.rfc-editor.org/rfc/rfc1997.html)、[RFC 6996：保留用于私有用途的自治系统](https://www.rfc-editor.org/rfc/rfc6996.html)
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html)、[RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)（示例地址）
- [MEF 70.2：SD-WAN 服务属性和服务框架](https://www.mplify.net/resources/mef-70-2-sd-wan-service-attributes-and-service-framework/)
- [Cisco Catalyst SD-WAN 高可用性配置指南](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/ha-scaling/ios-xe-17/high-availability-book-xe/m-high-availability-and-scaling.html)

考试范围（仅用于选择主题）

- [AWS Certified Advanced Networking - Specialty（ANS-C01）考试指南](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01.html)
- [Cisco 350-401 ENCOR](https://www.cisco.com/site/us/en/learn/training-certifications/exams/encor.html)
