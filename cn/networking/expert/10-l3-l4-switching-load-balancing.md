# 10. L3 交换机和 L4 交换机：转发硬件与负载均衡

> **最后更新**：2026 年 12 月 15 日
> **实验边界**：仅进行桌面练习。你将在纸上填写映射表并制定迁移计划；本工作簿不会配置任何交换机或负载均衡器，不会创建任何 AWS 资源或 Kubernetes 对象，也不会向任何系统发送流量。
> **验证状态**：
>
> - **已核查：**
>   - AWS：Network、Application 和 Gateway Load Balancer 用户指南、ELB API 参考、Amazon VPC 用户指南（源/目标检查）、AWS Transit Gateway 指南，以及 AWS Load Balancer Controller 文档（Service 注解和 NLB 指南，从控制器在 GitHub 上的文档源 `main` 分支查阅）。
>   - 标准：RFC 2991、RFC 2992、RFC 9568、RFC 7239 和 PROXY 协议规范。
>   - Linux 和 HAProxy：Linux Virtual Server 页面、`ipvsadm(8)`、Linux 内核的 `ip-sysctl` 和 `ipvs-sysctl` 文档、DPVS 文档，以及 HAProxy 3.0 配置手册。
>   - 厂商：Cisco NX-OS 指南（交换模式、ACL TCAM 区域、CoPP、vPC）、Cisco CEF 交换路径、CEF 极化和 Nexus 9000 CRC 跟踪说明、Cisco Catalyst 4500 TCAM 说明、Junos 架构概述和 Junos 防火墙过滤器故障排查页面，以及 F5 SNAT 资料（一份认证学习指南和 BIG-IP 11.6 手册章节，并非当前产品指南）。
> - **未验证：**
>   - 任何平台上的缓冲区大小和微突发行为。
>   - 某个平台是否将其路由表保存在 TCAM 中。
>   - 任何厂商产品在故障转移时对 L7 或 TLS 会话进行镜像的情况。
>   - 默认 MAC 老化计时器（未给出具体数值）。
>   - 将仅针对目标地址的 NAT 称为“half NAT”这一名称。
>   - 未附厂商引文的一般性解释：TCAM 如何比较条目及其成本为何高、L3 交换机与路由器的表、机箱和堆叠的定义、第 7 节演练中的 MAC 和 TTL 栏、使用各设备自身 MAC 移动 VIP 的产品所采用的无故 ARP 行为，以及故障转移表中的 DSR 行。
>   - 任何测量结果：没有配置或测量任何内容，练习中的数字只是一个演示场景。

完成本工作簿后，你应该能够：

- 说明 L3 交换机内部的 ASIC 和 CPU 各自负责什么；
- 跟踪一个经过路由的帧如何经过 MAC 表、TCAM、FIB 和邻接重写；
- 跟踪三种经典负载均衡器转发模式中的源地址和目标地址；
- 说明负载均衡器故障转移后哪些客户端会话能够继续；
- 将本地部署环境中的“L4 交换机”VIP 映射到 EKS 前方的内部 NLB 或 ALB，并列出其中的变化。

本章基于 [Network Fundamentals Part 5](../../basics/06-network-fundamentals-part5.md)，不再重新讲授其中的内容：设备角色（[第 1 节](../../basics/06-network-fundamentals-part5.md#device-roles)）、VLAN、802.1Q 和单臂路由（[第 2 节](../../basics/06-network-fundamentals-part5.md#vlan-trunk)）、STP、LACP 和 VRRP/HSRP（[第 3 节](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)）、园区网分层和 Spine-Leaf（[第 4 节](../../basics/06-network-fundamentals-part5.md#lan-topologies)）、NAT、PAT 和端口耗尽（[第 5 节](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat)），以及第一个 AWS 映射表（[第 7 节](../../basics/06-network-fundamentals-part5.md#cloud-mapping)）。RIB、BGP 以及路由表与内核转发表的区别见[工作簿 02](./02-routing-policy-convergence.md)第 2 节；Fabric 上的 VXLAN/EVPN 和 IRB 见[工作簿 03](./03-datacenter-evpn.md)第 1、2 节。Transit Gateway 通过 VPN 实现的 ECMP 见[工作簿 07](./07-wan-hybrid-connectivity.md)第 3、5 节。AWS Load Balancer Controller 的 Kubernetes 侧注解见 [AWS Load Balancer Controller](../03-aws-lb-controller.md)，GENEVE 检查路径见 [GWLB and GENEVE](../../security/16-gwlb-geneve-inspection.md)。托管 Envoy 负载均衡器见 [ELB for Envoy](../08-elb-for-envoy.md)，WAF 规则编写见[工作簿 11](./11-waf-rule-engineering.md)。

**准备情况**：一款文本编辑器和上述文档。无需 AWS 账户或网络设备。自行构建 AWS 侧环境会产生负载均衡器、数据传输和 EKS 费用；**相关费用和清理工作由学习者自行承担。**

## 1. 带着问题阅读

| 阅读内容 | 用自己的话回答 |
|---|---|
| [Cisco NX-OS：配置控制平面监管](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x_chapter_010111.html)，[Junos OS 架构概述](https://networkingdocs.hpe.com/documentation/us/en/software/junos/junos-overview/topics/concept/junos-software-architecture.html) | 哪些流量会到达交换机 CPU？为什么必须对这些流量进行速率限制？ |
| [Cisco：如何为网络选择最佳路由器交换路径](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/13706-20.html) | 为什么要将可达性信息（FIB）与 MAC 重写信息（邻接）分开存储？ |
| [RFC 2991](https://www.rfc-editor.org/rfc/rfc2991.html)，[RFC 2992](https://www.rfc-editor.org/rfc/rfc2992.html)，[Cisco：CEF 极化](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/116376-technote-cef-00.html) | 移除一个 ECMP 下一跳时，会有多少流发生迁移？为什么每一层交换机都可能选择同一条链路？ |
| [LVS：VS/NAT](http://www.linuxvirtualserver.org/VS-NAT.html)，[VS/DR](http://www.linuxvirtualserver.org/VS-DRouting.html)，[ARP 问题](http://www.linuxvirtualserver.org/docs/arp.html)，[`ipvsadm(8)`](https://git.kernel.org/pub/scm/utils/kernel/ipvsadm/ipvsadm.git/plain/ipvsadm.8) | 在每种模式中，负载均衡器会重写哪些报文字段？响应会沿哪个方向返回？ |
| [NLB 目标组属性](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/edit-target-group-attributes.html)，[Elastic Load Balancing 的工作原理](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html) | NLB 目标在什么时候会看到客户端地址，什么时候会看到负载均衡器的地址？ |

阅读后，在纸上画出一台 L3 交换机和一对负载均衡器，并标注第 3、6 节每张表所在的位置（ASIC、CPU 或两者）。

<a id="switch-planes"></a>

## 2. 一个设备箱中的三个平面：控制、数据和管理

Cisco 的 NX-OS 安全指南将交换机划分为三个平面：**数据平面**“处理所有数据流量”，**控制平面**“处理所有路由协议控制流量”，**管理平面**运行用于管理设备的组件（SSH、SNMP 等）。

| 平面 | 运行位置 | 构建或使用的内容 | 故障表现 |
|---|---|---|---|
| 数据（转发） | 每块线卡上的转发 ASIC 或网络处理器，或固定式交换机内部 | 使用写入硬件的 MAC 表、TCAM 条目、FIB 和邻接表 | 条目错误或缺失；队列满时丢包 |
| 控制 | CPU（主控板或路由引擎） | 运行 OSPF、BGP、STP、LACP、ARP；构建 RIB 并将 FIB 下发到硬件 | 收敛缓慢；被送交 CPU 处理的流量导致 CPU 过载 |
| 管理 | CPU | SSH、SNMP、API、日志记录 | 失去访问能力；无法查看状态，但转发可能仍在继续 |

Juniper 描述了相同的分工：路由引擎“控制路由更新和系统管理”，而分组转发引擎执行“第 2 层和第 3 层分组交换、路由查找和分组转发”。路由引擎从路由中生成“一张称为转发表的活动路由表”，然后“将其复制到分组转发引擎”；Juniper 指出，这张表“可以在不打断路由器转发的情况下更新”。

**哪些流量会到达 CPU**。只有发往交换机自身的流量（路由协议、针对其自身地址的 ARP、SSH），以及硬件无法处理的异常流量。Cisco 的交换路径说明将后一种情况称为 **punt**：CEF“无法交换此分组”，会将其交给较慢的软件路径处理。如果交换机 CPU 忙于处理被送交 CPU 的分组，就可能丢失自身的 BGP 或 LACP keepalive；因此第 4 节会介绍控制平面监管。

**L3 交换机与路由器。**“路由器负责路由，交换机负责交换”已不再是有用的规则：两者都会使用 FIB 转发 IP 分组。实际区别在于设计侧重点，因此应查阅你实际使用的平台的数据手册。

| 属性 | 典型 L3 交换机 | 典型路由器 |
|---|---|---|
| 端口密度 | 大量同一或两种速率的以太网端口 | 端口较少，类型混合 |
| 转发 | 对受支持的功能使用固定功能 ASIC 流水线，以线速转发 | 使用网络处理器或软件路径，支持更多逐分组功能 |
| 功能集 | VLAN、SVI、ACL、QoS、ECMP；NAT、隧道或 VPN 的规模有限 | 大型路由表、NAT、IPsec、MPLS、丰富的策略功能 |
| WAN 接口 | 通常没有 | 串行、运营商以太网，有时还有光纤或蜂窝模块 |
| 缓冲区 | 通常较浅，由多个端口共享 | 通常较深，按 WAN 速率差异设计 |

本工作簿不提供缓冲区或表项数量：这些因平台和软件版本而异。如果设计依赖某个具体数值，请从对应平台的文档中获取并注明出处。

<a id="forwarding-tables"></a>

## 3. 转发表：MAC 表、TCAM、FIB 和邻接表

### MAC（CAM）表

[Part 5 第 1 节](../../basics/06-network-fundamentals-part5.md#device-roles)介绍的 L2 查找是一个以（VLAN，MAC）为键的精确匹配表。它会根据入端口**学习**每个帧的源 MAC；对于在配置的老化时间内未被看到的条目，会将其**老化**；对于目的地址未知的帧（以及广播帧），会将其**泛洪**到 VLAN 中的每个端口。精确匹配适用于普通二进制内容可寻址存储器或哈希表，这就是 MAC 表常被称为 CAM 表的原因。条目老化或拓扑变化后，短时间出现未知单播泛洪是正常现象；如果这种泛洪持续出现，则是一个症状。常见原因是路径不对称，导致某个方向从未刷新 MAC 条目。

### TCAM：用于 ACL、QoS 和策略的三态匹配

**三态** CAM 为每个位存储 0、1 或“不关心”。Cisco 的 Catalyst 4500 说明展示了一个 ACL 条目，其中源 IP 地址必须“匹配：全部 32 位”，而所有其他字段均为“不关心”；该说明还解释，平台使用“三态内容可寻址存储器（TCAM）支持线速访问控制列表（ACL）和 QoS 功能”。一次 TCAM 查找会同时将分组与所有条目比较，并返回优先级最高的匹配项，因此无论 ACL 包含一条还是许多条条目，每个分组所花的查找时间都相同。同一机制还用于 QoS 分类和基于策略的路由（PBR）；某些平台也会用它对路由表进行最长前缀匹配。

TCAM 资源有限，因为每次查找都要并行比较所有条目，这会消耗芯片面积和电力。因此，厂商会按功能将其划分为不同区域，并允许调整区域大小：

- Cisco NX-OS：“你可以更改硬件中 ACL 三态内容可寻址存储器（TCAM）区域的大小。”指南说明，在默认的原子更新方式下，如果 TCAM 资源不足，设备会报告错误，ACL 更新失败；而非原子更新会“在 ACL 更新完成之前丢弃所有流量”。
- Cisco Catalyst 4500：“如果 TCAM 耗尽，分组可能会通过 CPU 路径转发，从而降低这些分组的性能。”
- Junos（QFX）：当过滤器超出可用 TCAM 容量时，“过滤器不会应用，但防火墙过滤器配置的提交操作会在 CLI 模块中完成。”

这三个平台呈现三种不同的故障行为，教训是：配置成功提交，并不能证明配置已写入硬件。应以平台的硬件资源或 ACL 编程输出作为证据，而不是查看运行配置。

### FIB 和邻接表

控制平面会将路由选入 RIB（[工作簿 02 第 2 节](./02-routing-policy-convergence.md)区分了 BGP 表、路由表和转发表）。转发平面需要两个更小的结构。Cisco 的 CEF 说明描述了“可达性信息（Cisco Express Forwarding 表）与转发信息（邻接表）的分离”：FIB 回答“此网段应使用哪个下一跳”，邻接项保存“用于到达特定相邻主机或路由器的 MAC 首部重写字符串和出接口”。两者都是“根据路由表和 ARP 缓存中的信息预先构建的”。许多网段可以共用一个邻接项，因此下一跳的 MAC 地址变化时只需更新一个条目，而不是成千上万个条目。

<a id="worked-lookup"></a>

### 演练查找：通过 SVI 从 VLAN 10 转发到 VLAN 20

一台 L3 交换机有 SVI VLAN 10 `10.0.10.1/24` 和 SVI VLAN 20 `10.0.20.1/24`，二者都使用交换机路由器 MAC `SW-MAC`。接入端口 1 上的主机 A（`10.0.10.5`，`MAC-A`）向接入端口 7 上的主机 B（`10.0.20.7`，`MAC-B`）发送数据。A 已将其网关 `10.0.10.1` 解析为 `SW-MAC`。

| 步骤 | 查询的表 | 结果 | 完成此步骤后的帧和分组 |
|---|---|---|---|
| 1. 从端口 1 入站（接入端口，VLAN 10） | MAC 表：学习（VLAN 10，`MAC-A`）→ 端口 1 | 目的地址 `SW-MAC` 是路由器 MAC，因此帧进入 L3 阶段，而不是进行 L2 查找 | dst `SW-MAC`，src `MAC-A`，VLAN 10；IP `10.0.10.5` → `10.0.20.7`，TTL 64 |
| 2. SVI 10 的入站 ACL | TCAM | 允许（或在此处丢弃，此时还未进行任何路由处理） | 不变 |
| 3. 路由查找 | FIB，最长前缀匹配 | `10.0.20.0/24` 直连在 VLAN 20；存在指向 `10.0.20.7` 的邻接项 | 不变 |
| 4. 邻接重写 | 邻接表（根据 ARP 构建） | 重写字符串：dst `MAC-B`，src `SW-MAC`，出站 VLAN 20 | dst `MAC-B`，src `SW-MAC`，VLAN 20；IP 不变，**TTL 63**，重新计算首部校验和 |
| 5. 出站 L2 查找 | MAC 表：（VLAN 20，`MAC-B`）→ 端口 7 | 已知单播，单端口转发 | 不变 |
| 6. 出站 ACL 和队列 | TCAM，然后是端口的出站队列 | 允许；在接入端口上以无标签方式发送 | 不变 |

如果步骤 4 中找不到 `10.0.20.7` 的 ARP 条目，硬件就还没有重写字符串，因此该分组会被送交 CPU，由 CPU 发送 ARP 请求；对于期间到达的分组，各平台处理方式不同，可能会暂存，也可能会丢弃。请将它与 [Part 5 中的单臂路由](../../basics/06-network-fundamentals-part5.md#vlan-trunk)对照：TTL 和 MAC 重写相同，但这里是在交换机 ASIC 内部完成，而不是经过中继链路往返。IP 地址始终不会改变；只有 NAT 会改变它们，而 NAT 是第 7 节中负载均衡器的工作。

<a id="l3-features"></a>

## 4. L3 交换机的功能与限制

### SVI、路由端口和子接口

| 接口 | 定义 | 典型用途 |
|---|---|---|
| SVI（VLAN 接口） | 为整个 VLAN 提供的虚拟 L3 接口；VLAN 中的任何端口都可以到达它 | 接入端口上主机的默认网关、VLAN 间路由 |
| 路由端口 | 从 L2 交换中移出并配置 IP 地址的物理端口 | 路由型（Spine-Leaf）Fabric 中的点对点上行链路，链路上不运行 STP |
| 子接口 | 路由端口上每个 802.1Q 标签对应一个 L3 接口 | 单臂路由、通过一条链路与多个 VRF 或客户对等 |

<a id="ecmp-hashing"></a>

### ECMP 和哈希

存在多个等价成本下一跳时，交换机必须分散流量，同时避免对同一流的分组重新排序。它会对用于标识流的字段进行哈希（通常是五元组：协议、源 IP 和目标 IP、源端口和目标端口），再将哈希结果映射到一个下一跳，因此同一个流始终走同一条路径。[RFC 2991](https://www.rfc-editor.org/rfc/rfc2991.html) 和 [RFC 2992](https://www.rfc-editor.org/rfc/rfc2992.html) 根据添加或移除下一跳时会有多少流发生迁移，对这些映射方法进行了比较：

| 方法 | 下一跳的选择方式 | 一个 N 个下一跳中的下一跳发生变化时受影响的流 |
|---|---|---|
| Modulo-N | 哈希值 mod N | (N−1)/N，影响最大 |
| Hash-threshold | 每个下一跳拥有哈希空间中大小相同的区域 | 介于 1/4 和 1/2 之间 |
| 最高随机权重（HRW） | 根据哈希为每个下一跳分配权重；选择权重最高者 | 1/N，但每次查找的工作量约为 N 倍 |

由此可得两个结论。第一，一个大型流不能同时使用多条路径，这与一个流在 LAG 上的限制相同（[Part 5 第 3 节](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)）。第二，**极化**：Cisco 将 CEF 极化定义为“哈希算法选择特定路径时产生的效应”，其原因是在连续的层级中“使用了相同的哈希算法和相同的哈希输入”。第 1 层发往左侧上行链路的一组流，到达第 2 层时已经经过筛选；如果第 2 层使用相同的哈希算法，就会将这些流全部发往自己的左侧上行链路，让其他链路闲置。Cisco 建议在不同层级之间更改哈希输入、“在每一层交替使用奇数和偶数条 ECMP 链路”，或将每台路由器的值（“通用 ID”）添加到哈希中。AWS 对应的做法是在 VPN 隧道之间通过 Transit Gateway 实现 ECMP，详见[工作簿 07](./07-wan-hybrid-connectivity.md)第 3 节。

### 硬件 ACL

ACL 会编译为 TCAM 条目（第 3 节）。其限制包括 TCAM 容量、某些功能（端口范围、对象组）会展开为多个条目的方式，以及变更时的更新行为。无状态硬件 ACL 会单独评估每个分组，因此返回流量也需要单独配置允许规则，这与 [Part 5 第 7 节](../../basics/06-network-fundamentals-part5.md#cloud-mapping)中 VPC 网络 ACL 的教训相同。有状态防火墙或负载均衡器则会维护会话表。

### 控制平面监管（CoPP）

Cisco：“控制平面监管（CoPP）保护控制平面，并将其与数据平面隔离。”它应对的威胁“通常涉及大量发往主控模块或 CPU 的流量”；所用的两种机制是“监管和速率限制”，这样设备就能“监管分组，防止主控模块不堪重负”。在 NX-OS 上，如果设置时未选择任何选项，“软件会应用严格监管”（`copp-system-p-policy-strict` 策略）。由此带来两个运维层面的后果：CoPP 类别限制过严时，会在突发流量期间丢弃合法的 ARP 或 BGP 流量，看起来像协议反复震荡；而对交换机自身地址执行 `ping`，测量的是 CPU 路径，而非转发路径。

### 存储转发与直通转发

Cisco Nexus 9000 指南定义了这两种模式。**直通转发**（该平台的默认模式）会“在交换机读取分组首部中的目标信息后立即开始转发”；**存储转发**会“在转发之前检查每个帧的循环冗余校验（CRC）错误”，在此模式下，“带有 FCS 错误的分组会被丢弃”。当交换机发现某端口过度订阅且入站速率高于出站端口的交换能力时（例如 10G 入、1G 出），会“自动为该端口启用存储转发”。因此，损坏的帧可能会经过直通转发交换机继续传播。Cisco 关于 Nexus 9000 CRC 跟踪的说明描述了具体过程：交换机无法在转发之前检查 FCS，因此会将 CRC 替换为故意设置为无效的值（即 CRC “踩写”），继续转发帧的其余部分，并递增自身入站接口的输入错误或 CRC 错误计数器。下一个直通转发设备会再次统计这个被踩写 CRC 的帧，因此报告错误的交换机不一定就是错误来源。从 NX-OS 10.2(1) 起，单独的踩写 CRC 计数器可以区分这两种情况；应逐跳回溯，找到错误并非由 CRC 踩写造成的第一个入站端口，并检查那条链路。

### 缓冲区和微突发

多个入站端口同时向一个出站端口发送数据时，交换机会将分组排入队列。**微突发**是持续数微秒到数毫秒的过载：队列溢出并丢弃分组，而一分钟的利用率平均值可能仍显示链路负载很低。应查看该端口的出站丢弃或队列丢弃计数器作为证据，而不是看利用率图表。缓冲区架构和大小因平台而异，此处未予验证。

<a id="mlag-vpc"></a>

## 5. 机箱、固定式交换机、堆叠和 MLAG

**机箱式**交换机包含主控模块（控制平面，通常有冗余）、线卡（端口和转发 ASIC），以及连接各线卡的交换网络；**固定式**交换机则将所有组件集成在一个设备中。**堆叠**通过堆叠链路将多台固定式交换机连接起来，使其作为具有一个控制平面的单台交换机运行；这也意味着一次软件故障或升级可能影响所有成员。

**MLAG**（多机箱链路聚合；Cisco 的实现称为 vPC）保留两个独立的控制平面，但会向下游设备呈现一个 LACP 对端，这样服务器或接入交换机就可以将链路捆绑到两台交换机（[Part 5 中的 LACP](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)），而 STP 不会阻塞任何链路。在 Cisco 的 NX-OS 指南中，vPC 能让物理连接到两台 Nexus 9000 交换机的链路，在第三台设备看来像一个端口通道。**对等链路**是“用于在 vPC 对等设备之间同步状态的链路”；**对等保活链路**“用于监控 vPC 对等设备是否正常运行”，并且“不会在 vPC 对等保活链路上传输数据或同步流量”。如果对等链路故障，而保活链路仍显示对端正常，“次要 vPC 设备会禁用自身设备上的所有 vPC 端口，以防止环路以及流量消失或泛洪”。这条规则可以防止脑裂：即两台交换机在 MAC 和 ARP 状态不一致的情况下各自独立转发。

负载均衡器对（第 9 节）面临相同问题，也使用相同思路：设置单独的心跳路径，并规定双方无法达成一致时哪一侧停止工作。

<a id="slb-vocabulary"></a>

## 6. “L4 交换机”：术语

在韩国企业和金融数据中心，**L4 스위치**（L4 交换机）是服务器负载均衡器（SLB）设备的行业术语；“L7 switch”或 ADC（应用交付控制器）则指还能处理 HTTP 的设备。F5、Citrix（NetScaler）、Radware（Alteon）、A10 Networks 和 Piolink 等厂商的产品都用于此类场景。不同产品的命令语法各异，因此本工作簿使用厂商中立术语；在需要具体参考实现时，则使用 Linux IPVS（LVS）和 HAProxy，因为它们的文档是公开的。

| 术语 | 含义 | 参考实现 |
|---|---|---|
| VIP（虚拟 IP）和服务端口 | 客户端连接的地址和端口，例如 `10.0.200.100:443` | IPVS 虚拟服务 `-t host:port` |
| Real server、池或组 | VIP 后方的服务器，每台都有 IP、端口和权重 | IPVS real server；HAProxy `server` 行 |
| 健康检查 | 一种探测机制，会移除故障的 real server：**L3**（ICMP echo；只能证明主机有响应）、**L4**（TCP 连接；证明有程序在监听）、**L7**（带有预期状态或内容的 HTTP 请求；证明应用程序有响应） | HAProxy `check` 会在“能够建立连接”时将服务器视为可用；使用 `option httpchk` 时，“2xx 和 3xx 响应均被视为有效” |
| 调度 | 新连接如何选择服务器：轮询、加权轮询、最少连接、加权最少连接、源地址或目标地址哈希 | IPVS `rr`、`wrr`、`lc`、`wlc`（默认值）、`sh`、`dh`、`mh`（Maglev 哈希） |
| 持久性（粘性会话） | 将同一客户端的后续连接发送到同一台服务器：按**源 IP**（适用于任何协议，但同一 NAT 后的许多用户会受影响），或按插入的 **Cookie**（仅适用于 HTTP） | IPVS `-p [timeout]`，默认 300 秒；HAProxy `cookie <name> insert`，会在“客户端尚未携带 Cookie 时”插入 Cookie |
| 会话（连接）表 | 按连接保存的状态：客户端 IP:端口、VIP:端口、所选服务器、NAT 映射、TCP 状态、计时器 | IPVS 会维护连接哈希表，并在连接“终止或超时”时删除条目 |

**持久性表**与会话表是分开的：它会在持久性超时时间内将客户端（例如其源 IP）映射到服务器，即使客户端建立了多个连接也保持映射；而会话条目只在单个连接的生命周期内存在。

<a id="lb-forwarding-modes"></a>

## 7. 通过首部演示了解转发模式

三种经典模式的区别在于**负载均衡器重写什么内容**，因此也决定了**响应沿哪个方向返回**。IPVS 对它们有直接命名：`-m` masquerading（NAT）、`-g` gatewaying（直接路由，`ipvsadm` 默认值）和 `-i` IP-in-IP 隧道。

地址：客户端 `10.1.20.50` 位于用户 LAN 中（通过路由器访问数据中心），临时端口为 `51000`。

### 内联 NAT（仅目标地址转换，网关模式）

负载均衡器位于两个子网**之间**：前端一侧的 VIP 为 `10.0.100.10:443`，后方 real server `10.0.200.11` 和 `10.0.200.12` 在 `8443` 端口监听，其后端地址 `10.0.200.1` 是**real server 的默认网关**。LVS 页面说明了这一要求：“real server 的默认路由必须指向 virtual server”。LVS 将此模式称为 VS/NAT（`ipvsadm -m`），有些资料称其为 half NAT。它不是 DPVS 所称的 full NAT（FNAT）：在 full NAT 中，两个地址都会被重写；DPVS 文档称：“在 Fullnat 转发模式下，原始客户端地址会被 DPVS 的本地地址替换。”这就是下面介绍的单臂 SNAT 情况：“单臂”指拓扑，“full NAT”指地址转换。

| 跳点 | 源 IP:端口 | 目标 IP:端口 | 谁重写了什么 | L2 和 TTL |
|---|---|---|---|---|
| 客户端 → LB | `10.1.20.50:51000` | `10.0.100.10:443` | 尚未重写 | 源 MAC = 最后一台路由器，目标 MAC = LB 前端；途中每台路由器都已降低 TTL |
| LB → 服务器 | `10.1.20.50:51000` | `10.0.200.11:8443` | LB：重写目标地址（DNAT），创建会话条目 | 源 MAC = LB 后端，目标 MAC = 服务器；TTL −1（LB 对分组执行路由） |
| 服务器 → LB（经默认网关返回） | `10.0.200.11:8443` | `10.1.20.50:51000` | 无；服务器看到的是**真实客户端地址** | 源 MAC = 服务器，目标 MAC = LB 后端（服务器的网关）；TTL 由服务器设置 |
| LB → 客户端 | `10.0.100.10:443` | `10.1.20.50:51000` | LB：使用会话条目将源地址改回 VIP | 源 MAC = LB 前端，目标 MAC = 通往客户端的下一台路由器；TTL −1 |

### 单臂 SNAT（单臂模式）

负载均衡器连接到 L3 交换机上的一个 VLAN，与服务器位于同一网段；服务器仍将 L3 交换机 `10.0.200.1` 作为网关。VIP 为 `10.0.200.100:443`，负载均衡器的转换地址为 `10.0.200.5`。

| 跳点 | 源 IP:端口 | 目标 IP:端口 | 谁重写了什么 | L2 和 TTL |
|---|---|---|---|---|
| 客户端 → LB | `10.1.20.50:51000` | `10.0.200.100:443` | 尚未重写 | 由 L3 交换机路由：源 MAC = 交换机 SVI，目标 MAC = LB；交换机将 TTL 减 1 |
| LB → 服务器 | `10.0.200.5:40001` | `10.0.200.11:8443` | LB：重写目标地址**和**源地址（SNAT 为自身地址，使用新端口） | 同一 VLAN：源 MAC = LB，目标 MAC = 服务器；TTL 取决于产品（NAT 转发器会降低 TTL；完整代理会使用自身 TTL 发送一个新分组） |
| 服务器 → LB | `10.0.200.11:8443` | `10.0.200.5:40001` | 无；响应的目标地址是 LB，因此无论服务器的网关是什么，响应都会返回 LB | 同一子网，无需经过网关：源 MAC = 服务器，目标 MAC = LB；TTL 由服务器设置 |
| LB → 客户端 | `10.0.200.100:443` | `10.1.20.50:51000` | LB：根据会话条目还原两个地址 | 源 MAC = LB，目标 MAC = 交换机 SVI（LB 的网关）；TTL 与 LB → 服务器这一跳相同 |

F5 培训资料将 SNAT 描述为“单臂配置中的关键组件，可防止服务器直接响应客户端”；其集群指南指出，使用 SNAT Auto Map 时，“每个服务器响应都会经由发起连接的设备返回”。代价是**服务器看到的是 `10.0.200.5`，而不是客户端地址**。在 L7 上，负载均衡器可以添加 `X-Forwarded-For`；在 L4 上，除非服务器接受 PROXY 协议首部（第 8 节），否则客户端地址会丢失。转换地址也是一个具有 16 位端口的 PAT 池，因此对同一服务器端口的并发连接过多时会耗尽端口（[Part 5 第 5 节](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat)）。

<a id="dsr"></a>

### 服务器直接返回（DSR，直接路由）

负载均衡器和服务器共享同一个 L2 网段。VIP `10.0.200.100` 配置在负载均衡器**以及**每台服务器的 loopback（或 dummy 接口）上。负载均衡器选择一台服务器；LVS 的说明称，它“只需将数据帧的 MAC 地址改为所选服务器的 MAC 地址，然后在 LAN 上重新发送”。

| 跳点 | 源 IP:端口 | 目标 IP:端口 | L2 和 TTL |
|---|---|---|---|
| 客户端 → LB | `10.1.20.50:51000` | `10.0.200.100:443` | 由 L3 交换机路由：源 MAC = 交换机 SVI，目标 MAC = LB；交换机将 TTL 减 1 |
| LB → 服务器 | `10.1.20.50:51000` | `10.0.200.100:443`（不变） | LB：源 MAC = LB，目标 MAC = 服务器 1 的 MAC；IP 首部未改动，因此 TTL 不变 |
| 服务器 → 客户端（直接返回，经 `10.0.200.1`） | `10.0.200.100:443` | `10.1.20.50:51000` | 服务器以其 loopback 上的 VIP 作为源地址响应：源 MAC = 服务器，目标 MAC = 交换机 SVI；TTL 由服务器设置 |

由此可得三个要求：

- **抑制 ARP**。如果服务器对 VIP 的 ARP 请求作出响应，“发往 VIP 的分组可能有时发送给负载均衡器，有时发送给 real server”，连接就会中断。只有负载均衡器可以响应。在 Linux 上，`arp_ignore=1` 仅在“目标 IP 地址是入站接口上配置的本地地址”时才会响应，因此 `lo` 上的 VIP 不会在 `eth0` 上通告；`arp_announce=2` 会要求主机“始终为此目标使用最佳的本地地址”作为其自身 ARP 请求的源地址，因此主机不会通告 VIP（[内核 ip-sysctl](https://docs.kernel.org/networking/ip-sysctl.html)）。
- **同一个 L2 网段**。由于只有 MAC 地址会改变，LVS 页面要求负载均衡器和每台服务器“必须通过 LAN 中一个不间断的单一网段直接互连”。IPVS 隧道模式（`-i`）会将分组封装后发给服务器，从而不再受此要求限制。
- **不支持 L7**。负载均衡器看不到响应：LVS 指出，对于 DR 和 TUN，“LinuxDirector 只参与客户端到服务器这一半的连接”。TCP 握手由服务器而不是负载均衡器完成，因此负载均衡器会在 SYN 阶段选择服务器，此时还不存在 HTTP 请求。因此它无法根据请求进行路由、无法插入 Cookie 或首部、无法卸载 TLS，也无法查看响应码。DSR 的优点是响应带宽通常更大的方向可以绕过负载均衡器。

<a id="return-symmetry"></a>

### 返回路径对称性

| | 内联 NAT（仅转换目标地址） | 单臂 SNAT | DSR |
|---|---|---|---|
| LB 重写内容 | 入站时改写目标 IP（和端口），出站时还原源地址 | 双向都改写源地址和目标地址 | 仅改写目标 MAC |
| 服务器的网关必须是 | 负载均衡器 | 任意设备（响应的目标地址是 LB） | 任意路由器；无需经过 LB |
| 服务器是否能看到客户端 IP | 能 | 不能（需要 XFF 或 PROXY 协议） | 能 |
| LB 是否能看到响应 | 能 | 能 | 不能 |
| 是否可以使用 L7 功能 | 可以，前提是产品采用代理模式 | 可以，前提是产品采用代理模式 | 不可以 |

如果返回路径不对称，内联 NAT 模式就会**失效**。假设服务器通过另一台路由器获得了通往用户 LAN 的第二条路由（新增的管理默认路由、故障排除时添加的静态路由，或绕过负载均衡器的 ECMP）。此时，服务器的响应会以源地址 `10.0.200.11:8443` 离开，而且不会经过负载均衡器，因此没有设备会将其改写回 VIP。客户端的 TCP 协议栈收到一个从未联系过的地址发来的 SYN-ACK，无法将其与自身的连接匹配，于是不断重试并最终失败；与此同时，负载均衡器的会话条目始终收不到响应，最终超时。单臂 SNAT 从设计上避免了这个问题，因此当负载均衡器不能充当服务器网关时，它是常见的选择。相同的对称性规则也适用于任何有状态中间设备，包括 GWLB 后方的检查设备（[GWLB and GENEVE](../../security/16-gwlb-geneve-inspection.md)第 3 节）。

<a id="l4-vs-l7"></a>

## 8. L4 与 L7：连接拆分、TLS 和客户端 IP

采用 NAT 或 DSR 模式的 **L4** 负载均衡器会转发客户端分组：只有一条从客户端到服务器的 TCP 连接，负载均衡器只重写首部并跟踪状态。**L7** 负载均衡器是一个**代理**：它终止客户端的 TCP（通常还包括 TLS）连接，并另行与服务器建立连接，因此实际上存在两条连接，各自有不同的序列号、窗口和超时。许多 L4 交换机产品可以针对不同 VIP 使用这两种模式；具体可实现的功能取决于所选模式。

| 能力 | L4 转发 | L7 代理 |
|---|---|---|
| 决策依据 | 连接开始时的五元组 | 每个请求的主机名、路径、首部、Cookie |
| TCP 连接 | 一条，端到端 | 两条（客户端侧和服务器侧），可能由多个客户端复用 |
| TLS | 直接透传；证书由服务器持有 | 在 LB 处终止（卸载），也可以选择重新加密后发往服务器 |
| 持久性 | 源 IP（或源地址哈希） | 插入 Cookie 或使用应用程序的 Cookie，并可结合源 IP |
| 服务器是否能看到客户端 IP | 如果模式会保留该地址，则可从分组源地址看到（内联 NAT、DSR） | 分组层面不可见；通过首部传递 |

**传递客户端地址**。代理可以添加 `X-Forwarded-For`。它不是标准；[RFC 7239](https://www.rfc-editor.org/rfc/rfc7239.html)为相同用途规定了标准 `Forwarded` 首部。AWS 的 ALB 文档提醒，只有“由网络中得到妥善保护的系统添加的” `X-Forwarded-For` 条目才“可以视为可信”：客户端可以发送自己的值，因此服务器应读取最后一个可信代理添加的条目，而不是第一个条目。

对于非 HTTP 协议，或者负载均衡器不会解密的 TLS 流，可以通过 **PROXY 协议**传递地址。其规范定义了一种首部，“由连接发起方放在每个连接的开头”，其中包含源地址、目标地址和端口；版本 1 是人类可读文本，版本 2 则是二进制格式，并且“以一个包含协议签名的固定 12 字节块开头”。该协议“有意设计为无状态”：发送方不会等待接收方响应，因此不期待首部的服务器会把它当作应用程序数据读取，导致请求失败。通信两端都必须同时启用该协议，健康检查也不例外（第 10 节）。

<a id="lb-ha"></a>

## 9. 高可用对：VIP 故障转移、会话同步和故障后仍可继续的连接

L4 交换机几乎总是以**主备对**的方式部署，共享一个 VIP；其原理与第一跳冗余协议相同（[Part 5 中的 VRRP](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)）。许多产品会直接使用 VRRP，或使用厂商协议通过专用心跳链路通信。

1. **故障检测**。备用节点在检测间隔内收不到心跳。在 VRRPv3（[RFC 9568](https://www.rfc-editor.org/rfc/rfc9568.html)）中，该间隔称为 `Active_Down_Interval`；使用 Part 5 演示的默认值时约为 3.61 秒。
2. **接管地址**。新的活动节点拥有 VIP；对于 VRRP，它还拥有虚拟 MAC。RFC 9568 要求成为 Active 的路由器为每个 IPv4 地址“广播一条包含 Virtual Router MAC 地址的无故 ARP 消息”。使用 VRRP 的虚拟 MAC 时，IP 到 MAC 的映射不会变化，因此该消息主要是让学习型交换机在新端口上重新学习 MAC；RFC 9568 要求协议“在转换为 Active Router 后立即触发一条消息以更新 MAC 学习”。使用各设备自身 MAC 移动 VIP 的产品则有所不同：包括 L3 交换机在内的每个 ARP 缓存都必须接受新的映射。
3. **继续处理现有连接**。这需要**状态同步**。IPVS 有一个内核同步守护进程：“运行在主负载均衡器上的主守护进程会定期组播连接变更，备用守护进程……会创建对应的连接”，因此备用节点接管后“拥有几乎所有连接的状态”。LVS 页面列出了每条连接需要发送的内容：`<Protocol, CIP:CPort, VIP:VPort, RIP:RPort, Flags, State>`。

**故障转移后仍可继续的连接：**

| 会话类型 | 启用连接同步时 | 未启用同步时 |
|---|---|---|
| 经过内联 NAT 或单臂 SNAT 的 L4 连接 | 通常可以继续：备用节点拥有转换条目；自上次同步消息以来发生变化的连接仍可能中断（“几乎所有”） | 中断：备用节点没有中途分组所需的转换信息，因此客户端必须重新连接 |
| DSR 中的 L4 连接 | 如果备用节点会将后续分组发送到同一台服务器（有同步条目或使用确定性哈希），则可以继续 | 只有备用节点的哈希选择同一台服务器时才可能继续 |
| L7 或已终止 TLS 的连接 | 负载均衡器本身是 TCP 和 TLS 端点，因此表项不包含套接字和 TLS 状态；除非厂商文档说明支持完整镜像（此处未验证），否则应视为连接中断 | 中断 |
| 持久性记录（源 IP 到服务器） | 只有产品也同步持久性表时才能保留；应核实。IPVS 会同步：`sync_persist_mode` 0（默认值）会同步“所有类型的连接”，而模式 1 会跳过持久性服务的普通连接，并“仅同步持久性模板”（[内核 ipvs-sysctl](https://docs.kernel.org/networking/ipvs-sysctl.html)） | 丢失：下一条连接可能会落到另一台服务器 |
| HTTP Cookie 持久性 | 保留：客户端 Cookie 中包含服务器标识 | 保留 |

由此得出两个实用测试：使用长时间运行的连接（文件传输或 WebSocket）测量故障转移，而不只是测试新请求；如果产品使用各设备自身的 MAC 移动 VIP，还应检查无故 ARP 是否真的更新了 L3 交换机的 ARP 条目。ARP 条目陈旧是“备用节点已接管，但几分钟内什么都无法正常工作”这一经典问题的常见原因。

<a id="aws-mapping"></a>

## 10. 映射到 AWS 和 EKS

[Part 5 第 7 节](../../basics/06-network-fundamentals-part5.md#cloud-mapping)已经将默认网关和 SVI 映射到 VPC 路由器和路由表，将 FHRP 映射为“由你配置”，将有状态防火墙映射到安全组，并将路由器 ACL 映射到网络 ACL。下表补充本工作簿介绍的交换和负载均衡概念。本课程中的所有负载均衡器都是**内部型**：其节点“只有私有 IP 地址”。如果互联网用户必须访问该服务，唯一的公网入口是通过 VPC origin 连接到内部 ALB 的 CloudFront（[工作簿 08](./08-cdn-edge-delivery.md#edge-origin-path)）。

| 本地部署概念 | AWS 对应项 | 区别（依据 AWS 文档） |
|---|---|---|
| 子网网关形式的 SVI、硬件 FIB | VPC 路由器、子网路由表 | 没有由你管理且可通过 ARP 看到的网关；见 [Part 5 第 7 节](../../basics/06-network-fundamentals-part5.md#cloud-mapping) |
| 上行链路间的 ECMP | 通过 VPN attachment 实现的 Transit Gateway ECMP | 需要启用 VPN ECMP 支持选项和动态路由；“不同 attachment 类型之间不支持 ECMP”，也不支持 AS-path relax。详情见[工作簿 07](./07-wan-hybrid-connectivity.md) |
| L4 交换机 VIP | 内部 **NLB** | VIP 变为 DNS 名称；ELB 会“为每个可用区创建一个网络接口”，每个接口都有自己的静态私有 IP，DNS 记录的 TTL 为 60 秒 |
| L4 调度 | NLB 流哈希 | 没有可供选择的算法：根据“协议”、源 IP 和端口、目标 IP 和端口以及“TCP 序列号”计算流哈希；每条 TCP 连接在“连接的整个生命周期内”都留在同一个目标上 |
| 源 IP 持久性 | NLB `stickiness.type` = `source_ip` | TLS 或 QUIC listener 不支持；同一 NAT 后的客户端都会落到同一个目标上；当目标健康状态或成员发生变化时，负载均衡器“可能会重置粘性会话” |
| 服务器看到的客户端 IP | NLB `preserve_client_ip.enabled` | 默认值：启用 instance target；启用使用 UDP 的 IP target；对使用 TCP 或 TLS 的 IP target **禁用**。当“通过 transit gateway 到达目标”时不支持；启用后不支持 NAT 回环（目标连接自己的 NLB） |
| L4 VIP 上的 PROXY 协议 | NLB `proxy_protocol_v2.enabled` | NLB 会在前面添加 v2 首部并保留已有首部，因此目标可能收到多个首部；健康检查连接也带有该首部（但不含客户端信息） |
| L7 ADC（插入 Cookie、XFF、TLS 卸载） | 内部 **ALB** | Listener 规则按优先级执行；`X-Forwarded-For` 默认采用 `append` 处理模式；与目标建立连接复用；基于时长的 Cookie `AWSALB`（由负载均衡器生成）或基于应用程序的 Cookie；粘性会话要求启用跨区负载均衡 |
| L7 调度 | ALB `load_balancing.algorithm.type` | `round_robin`（默认值）、`least_outstanding_requests`、`weighted_random` |
| L3、L4 和 L7 健康检查 | 目标组健康检查 | NLB：默认 TCP，间隔 30 秒，健康阈值 5，非健康阈值 2，HTTP 匹配器 `200-399`。ALB：默认 HTTP `GET`，路径 `/`，超时 5 秒，间隔 30 秒，匹配器 `200`。没有 ICMP 选项。如果所有目标都故障，两者都会**故障开放**，并将请求发送给所有目标 |
| 连接排空 | 注销延迟 | 默认 300 秒（范围 0 到 3600） |
| 会话表超时 | NLB TCP 空闲超时 | 默认 350 秒（可对 TCP listener 配置；TLS listener 使用固定值） |
| 内联安全链（LB 和服务器之间的防火墙、IPS） | 带有 GWLB endpoint 的 **GWLB** | 工作在 L3，监听所有端口，按五元组（默认值）、三元组或二元组保持流粘性，并使用“端口 6081 上的 GENEVE 协议”与设备通信。见 [GWLB and GENEVE](../../security/16-gwlb-geneve-inspection.md) |
| 主备对、VIP 故障转移 | 分布在多个 AZ 中的负载均衡器节点 | 不使用无故 ARP，也不移动 VIP：对于 NLB，如果某个可用区中的目标组没有健康目标，DNS 中就会移除该可用区的 IP。ALB 至少需要两个 AZ。ALB 默认开启跨区负载均衡，NLB 默认关闭 |
| 故障转移时的会话同步 | 没有面向客户的等效功能 | 当 NLB 目标变为非健康状态时，除非发生故障开放，否则 NLB 会对其客户端连接“发送 TCP RST”（连接终止属性默认值为 `true`） |
| DSR | 无文档记载 | 本工作簿在 ELB 文档中没有找到直接服务器返回模式；VPC 也不支持广播（[Part 5 第 7 节](../../basics/06-network-fundamentals-part5.md#cloud-mapping)），因此 DSR 所依赖的共享网段 ARP 行为不可用。默认启用的 EC2 源/目标检查要求实例“必须是其发送或接收的任何流量的源或目标”，因此，如果响应的源地址是其网络接口不拥有的 VIP，除非禁用该检查，否则就无法通过检查。应规划让响应经过负载均衡器返回 |

**EKS 侧。**[AWS Load Balancer Controller](../03-aws-lb-controller.md) 会将 `Ingress` 转换为 ALB，将类型为 `LoadBalancer` 的 `Service` 转换为 NLB，但只处理由其协调的 Service。其 NLB 指南指出，默认情况下，此类 Service 由 `kube-controller-manager` 或 `cloud-controller-manager` 的树内控制器协调；当 `spec.loadBalancerClass` 为 `service.k8s.aws/nlb` 时，控制权才会交给该控制器。本课程安装控制器时设置了 `enableServiceMutatorWebhook: false`（[AWS Load Balancer Controller](../03-aws-lb-controller.md)，Helm values），因此不会自动为你添加该 class：每个 NLB Service 都必须自行设置。以下注解名称来自控制器的注解参考：`service.beta.kubernetes.io/aws-load-balancer-scheme`（默认值 `internal`）、`service.beta.kubernetes.io/aws-load-balancer-nlb-target-type`（`ip` 会直接向 Pod IP 发送流量）、`service.beta.kubernetes.io/aws-load-balancer-target-group-attributes`（例如 `stickiness.enabled=true,stickiness.type=source_ip` 或 `preserve_client_ip.enabled=true`）、`service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol` 和 `-healthcheck-path`；ALB 则使用 `alb.ingress.kubernetes.io/scheme`、`alb.ingress.kubernetes.io/target-type` 和 `alb.ingress.kubernetes.io/target-group-attributes`。

**安全陷阱**。同一参考文档指出，除非另行指定，控制器会将负载均衡器前端安全组开放给 `0.0.0.0/0`（这是 `service.beta.kubernetes.io/load-balancer-source-ranges` 和 `alb.ingress.kubernetes.io/inbound-cidrs` 的默认值）。internal scheme 会将可达范围限制为路由到 VPC 的网络，但本课程绝不接受 `0.0.0.0/0` 入站规则。应向控制器提供你自己的安全组。在下面的片段中，`sg-0aaaexample` 是你单独创建的安全组，其唯一入站规则是允许第 11 节场景中的本地部署客户端网段 `10.1.0.0/16` 和 `10.9.0.1/32` 通过 TCP 443 连接：

```yaml
# Fragment of a Service; not a complete manifest. The security group
# sg-0aaaexample admits only TCP 443 from 10.1.0.0/16 and 10.9.0.1/32
# (on-premises clients). The HTTPS health check uses the traffic port (8443).
metadata:
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internal"
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-security-groups: "sg-0aaaexample"
    service.beta.kubernetes.io/aws-load-balancer-manage-backend-security-group-rules: "true"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol: "https"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-path: "/health"
    service.beta.kubernetes.io/aws-load-balancer-target-group-attributes: "preserve_client_ip.enabled=true,stickiness.enabled=true,stickiness.type=source_ip"
spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
```

控制器参考文档说明，指定 `aws-load-balancer-security-groups` 时，也必须显式设置 `manage-backend-security-group-rules`，否则其默认值为 `false`；此时会忽略 `load-balancer-source-ranges`。未启用客户端 IP 保留时（IP target 的默认设置），也会忽略源范围；这也是应使用自有安全组的另一个理由。对于 ALB，`alb.ingress.kubernetes.io/security-groups` 同样会取代 `inbound-cidrs`。

<a id="vip-migration-exercise"></a>

## 11. 练习：将 VIP 从一对 L4 交换机迁移到 EKS

桌面练习。你将制作映射表并制定切换计划；不要构建任何东西。将结果标记为**演示场景，未经测量**。

**场景**。一款内部贷款审核应用目前由一对 L4 交换机提供服务：

| 项目 | 当前值 |
|---|---|
| VIP | `10.0.200.100:443`，DNS 名称 `loan.corp.example`（TTL 300 秒） |
| 模式 | 单臂 SNAT；转换地址 `10.0.200.5`；TLS 透传到服务器（不卸载） |
| Real server | 四台 VM，地址为 `10.0.200.11` 到 `.14`，端口 `8443` |
| 调度 | 加权最少连接 |
| 持久性 | 源 IP，超时 30 分钟 |
| 健康检查 | 在端口 `8443`（TLS 流量端口）上通过 HTTPS 执行 `GET /health`，每 5 秒检查一次，期望状态码 `200`；连续失败 3 次后将服务器标记为故障 |
| 高可用 | 主备模式，并启用连接同步 |
| 客户端 | `10.1.0.0/16` 中的 1,800 名员工（总部，经路由访问）；另有 400 名呼叫中心员工，共用一个分支 NAT 地址 `10.9.0.1` |
| 日志记录 | 应用程序日志只显示客户端地址 `10.0.200.5`；审计团队现在要求记录真实客户端 IP |

目标是现有 VPC 中的 EKS，通过当前混合连接从本地部署环境访问，并使用 Pod 作为 `ip` target。

**任务 1：填写映射表。**

| 项目 | 选项 A：内部 NLB（TCP 443，IP target） | 选项 B：内部 ALB（HTTPS，在 ALB 上终止 TLS） | 证明结论的证据 |
|---|---|---|---|
| VIP | DNS 名称，每个 AZ 一个私有 IP | DNS 名称，节点 IP 会随扩缩容而变化 | |
| 转发 | 流哈希 | Listener 规则，然后轮询或最少未完成请求 | |
| 持久性 | `source_ip` | `AWSALB` Cookie 或应用程序 Cookie | |
| 健康检查协议和端口 | | | |
| 健康检查时间和匹配器 | | | |
| Pod 上看到的客户端 IP | | | |
| 高可用和排空 | | | |
| 访问控制 | | | |

**任务 2：预测会发生哪些变化**。对于每个选项，写出以下情况：

- **客户端 IP 可见性**。目前服务器看到的是 `10.0.200.5`。对于选项 A，如果设置 `preserve_client_ip.enabled=true`，由于 NLB 和 Pod 位于同一个 VPC 中，Pod 在分组中会看到 `10.1.x.x` 或 `10.9.0.1`。文档中的限制针对的是通过 transit gateway 到达的目标；它并未说明通过 transit gateway 到达的客户端，因此在依赖该行为之前，请使用测试客户端确认实际观察到的源地址。启用客户端 IP 保留后，分组会以客户端地址到达 Pod，因此 Pod 的安全组必须允许这些地址。NLB 安全组页面指出，即使启用客户端 IP 保留，目标规则只要引用 NLB 自身的安全组，目标就能接受来自 NLB 的流量；如果 NLB 没有安全组，则必须在目标上列出客户端网段。对于选项 B，Pod 看到的是 ALB 的地址，并读取 `X-Forwarded-For`；请决定应用程序信任其中的哪一项。
- **持久性**。400 名呼叫中心用户共用 `10.9.0.1`，因此基于源 IP 的持久性会将他们全部发送到当前的一台 Pod，在 NLB 上也会如此。计算在有四个 Pod 时，这一台 Pod 会承受多少负载。ALB Cookie 可以将他们区分开，但前提是 TLS 已在 ALB 上终止，这会使证书从服务器移到 ALB。
- **健康检查**。当前检查（间隔 5 秒，失败 3 次）大约在 15 秒内检测到故障。使用默认值（间隔 30 秒，非健康阈值 2）计算 NLB 和 ALB 的检测时间，并选择能满足恢复目标的设置。请注意，NLB 默认 HTTP 匹配器（`200-399`）会接受当前检查视为失败的重定向。
- **故障转移**。不会移动 VIP。健康检查判定故障的 Pod 上，NLB 连接会被重置；没有健康目标的 NLB 可用区会从 DNS 中移除。无论哪种情况，用户正在进行的会话都会中断；请记录这是否可以接受。

**任务 3：列出切换前后要收集的证据**：L4 交换机在峰值时的当前会话和持久性表项数量、上个月的健康检查失败情况、应用程序记录的客户端地址（目前只有 `10.0.200.5`）、目标组的目标健康状态和原因代码、Pod 侧针对一个已知测试客户端观察到的源地址，以及呼叫中心 NAT 地址对应的每个 Pod 负载。

**任务 4：编写切换方案和回滚触发条件**。切换方式是将 `loan.corp.example` 的 DNS 记录从 VIP 改为负载均衡器名称；至少提前一个旧 TTL（300 秒）将记录 TTL 降到 60 秒，并在观察窗口期间保持 L4 交换机 VIP 及其服务器不变。回滚触发条件必须包含可测量的阈值、时间窗口、负责人和确切操作。例如：“如果 `loan.corp.example` 的 HTTP 5xx 速率连续 10 分钟比 7 天基线高出 1 个百分点以上，或任何目标组的健康目标少于两个，或合成登录检查连续失败两次，则值班网络工程师将 DNS 记录恢复为 `10.0.200.100` 并记录变更。”请注意，客户端会继续使用旧答案，直到其缓存的 TTL 到期。

**任务 5：作出决定**。选择选项 A 或 B，并用两句话说明原因，指出审计要求和呼叫中心 NAT。

**评审标准：**

- 表格中的每一项 AWS 行为都引用第 10 节中的一行或某个 AWS 页面。
- 持久性预测包含针对共享 NAT 地址的算术计算。
- 安全组只允许本地部署的私有网段，从不使用 `0.0.0.0/0`，并且负载均衡器 scheme 为 internal。
- 回滚触发条件应当能由未编写该条件的人执行评估。

## 12. 观察故障和恢复

本表练习的是**哪些证据能确认每项诊断**。如果之后在获批的环境中复现某个场景，应准确收集这些证据。

| 故障 | 预期行为 | 证据 | 该证据无法证明什么 |
|---|---|---|---|
| ACL 变更后 TCAM 区域已满 | 变更已提交，但没有（完全）写入硬件，或者流量转由 CPU 路径处理 | 平台 ACL 或 TCAM 资源输出；CPU 和 CoPP 丢弃计数器 | 运行配置与硬件中的配置一致 |
| ECMP 极化 | 一条上行链路利用率高，其同级链路闲置 | 两层设备上每个成员接口的计数器 | 哪些流量较大 |
| 内联 NAT 模式下服务器新增第二条路由 | 新连接失败；LB 显示存在没有响应的会话 | 客户端侧抓包：SYN-ACK 来自 `10.0.200.11`，而不是 VIP | LB 本身运行正常 |
| DSR 服务器对 VIP 的 ARP 请求作出响应 | 间歇性重置，且因客户端而异 | L3 交换机的 ARP 表显示 VIP 对应服务器的 MAC | 哪台服务器错误配置了 `arp_ignore` |
| 未启用同步时 LB 发生故障转移 | 长连接被重置；新连接可以正常工作 | 新主节点上的会话计数接近零 | 无故 ARP 是否生效（需单独测试） |
| 只在一端启用了 PROXY 协议 | 健康检查失败，或服务器返回 HTTP 400 | 目标健康原因代码；服务器错误日志中显示二进制签名 | 客户端流量是否能够正常工作 |
| NLB 健康检查接受重定向 | 目标显示健康，但用户遇到错误 | 健康检查设置显示匹配器 `200-399`；应用程序在 `/health` 返回 `302` | 应用程序是否健康 |

## 13. 交付物和完成标准

| 交付物 | 完成标准 |
|---|---|
| 交换机表映射 | 针对一台 L3 交换机，标明每张表（MAC、TCAM、FIB、邻接、ARP）位于硬件还是 CPU，并提供可证明该结论的命令或文档 |
| 演练查找 | 使用自己的地址重新完成第 3 节中的查找过程，包括 TTL 和 MAC 重写 |
| 转发模式表 | 列出内联 NAT、单臂 SNAT 和 DSR 每一跳的源地址和目标地址，并说明内联 NAT 的返回路径故障 |
| 故障转移表 | 列出你所用 L4 交换机产品中哪些会话可以在故障转移后继续，并引用厂商文档 |
| 映射表和切换计划 | 完成第 11 节的任务，包含回滚触发条件和安全组规则 |

如果你能结合来源说明以下内容，即表示已完成：为什么已提交的 ACL 可能尚未写入硬件、ECMP 下一跳消失时会有多少流发生迁移、每种负载均衡器模式下服务器会看到哪个地址、为什么 DSR 排除了 L7 功能、NLB 或 ALB 如何取代无故 ARP 故障转移，以及为什么必须覆盖控制器的默认源范围。请重温 [Part 5 的设备基础知识](../../basics/06-network-fundamentals-part5.md)、[AWS Load Balancer Controller](../03-aws-lb-controller.md) 的注解，并完成[测验](../../quizzes/networking/expert/10-l3-l4-switching-load-balancing-quiz.md)。

## 参考资料

标准和规范

- [RFC 2991：单播和多播下一跳选择中的多路径问题](https://www.rfc-editor.org/rfc/rfc2991.html)（modulo-N、hash-threshold、HRW）
- [RFC 2992：等价多路径算法分析](https://www.rfc-editor.org/rfc/rfc2992.html)（hash-threshold 的扰动范围为 1/4 到 1/2）
- [RFC 9568：虚拟路由器冗余协议（VRRP）第 3 版](https://www.rfc-editor.org/rfc/rfc9568.html)（成为 Active 时发送无故 ARP）
- [RFC 7239：HTTP Forwarded 扩展](https://www.rfc-editor.org/rfc/rfc7239.html)
- [PROXY 协议第 1、2 版](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt)
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html)（示例地址）

厂商文档（交换硬件）

- [Cisco Nexus 9000 NX-OS Security Configuration Guide 9.3(x)：配置 IP ACL](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x_chapter_01010.html)（ACL TCAM 区域、原子更新）
- [Cisco Nexus 9000 NX-OS Security Configuration Guide 9.3(x)：配置控制平面监管](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x_chapter_010111.html)（平面、CoPP、默认严格策略）
- [Cisco Nexus 9000 Layer 2 Switching Configuration Guide 9.2(x)：配置交换模式](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/92x/Layer-2_switching/configuration/guide/b-cisco-nexus-9000-nx-os-layer-2-switching-configuration-guide-92x/b-cisco-nexus-9000-nx-os-layer-2-switching-configuration-guide-92x_chapter_01000.pdf)（直通转发、存储转发、自动回退）
- [Cisco：识别和跟踪 Nexus 9000 Cloud Scale ASIC CRC](https://www.cisco.com/c/en/us/support/docs/switches/nexus-9000-series-switches/216239-nexus-9000-cloud-scale-asic-crc-identifi.html)（CRC 踩写、入站计数器、跟踪）
- [Cisco Nexus 9000 NX-OS Interfaces Configuration Guide 10.2(x)：配置 vPC](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/102x/configuration/interfaces/cisco-nexus-9000-nx-os-interfaces-configuration-guide-102x/b-cisco-nexus-9000-nx-os-interfaces-configuration-guide-93x_chapter_01000.html)
- [Cisco：如何为网络选择最佳路由器交换路径](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/13706-20.html)（CEF 表、邻接表、punt）
- [Cisco：CEF 极化](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/116376-technote-cef-00.html)
- [Cisco：避免 Catalyst 4500 交换机上的 ACL 和 QoS TCAM 耗尽](https://www.cisco.com/c/en/us/support/docs/switches/catalyst-4000-series-switches/66978-tcam-cat-4500.html)
- [Junos OS 架构概述](https://networkingdocs.hpe.com/documentation/us/en/software/junos/junos-overview/topics/concept/junos-software-architecture.html)，[防火墙过滤器故障排查（QFX）](https://networkingdocs.hpe.com/documentation/us/en/software/junos/routing-policy/topics/topic-map/firewall-filter-troubleshooting-qfx-series.html)

负载均衡器实现

- [Linux Virtual Server：VS/NAT](http://www.linuxvirtualserver.org/VS-NAT.html)、[VS/DR](http://www.linuxvirtualserver.org/VS-DRouting.html)、[VS/TUN](http://www.linuxvirtualserver.org/VS-IPTunneling.html)、[ARP 问题](http://www.linuxvirtualserver.org/docs/arp.html)、[持久性](http://www.linuxvirtualserver.org/docs/persistence.html)、[连接同步](http://www.linuxvirtualserver.org/docs/sync.html)
- [`ipvsadm(8)`](https://git.kernel.org/pub/scm/utils/kernel/ipvsadm/ipvsadm.git/plain/ipvsadm.8)（转发方式、调度器、`-p` 默认 300 秒、同步守护进程）
- [Linux 内核：IP sysctl](https://docs.kernel.org/networking/ip-sysctl.html)（`arp_ignore`、`arp_announce`），[IPVS sysctl](https://docs.kernel.org/networking/ipvs-sysctl.html)（`sync_persist_mode`）
- [DPVS：Fullnat 中的客户端地址保留](https://github.com/iqiyi/dpvs/blob/master/doc/client-address-conservation-in-fullnat.md)（FNAT 会重写客户端地址）
- [HAProxy 3.0 配置手册](https://www.haproxy.org/download/3.0/doc/configuration.txt)（`check`、`option httpchk`、`cookie ... insert`、`send-proxy-v2`）
- [F5 301a 认证学习指南（社区培训资料）：SNAT](https://clouddocs.f5.com/training/community/f5cert/html/class7/modules/module1.html)，[BIG-IP 11.6 手册，使用 ECMP 进行集群：SNAT Auto Map](https://techdocs.f5.com/kb/en-us/products/big-ip_ltm/manuals/product/bigip-system-ecmp-clustering-11-6-0/3.html)

AWS 文档

- [Elastic Load Balancing 的工作原理](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html)（AZ 节点、跨区默认设置、路由算法、NLB 流哈希、GWLB GENEVE 6081、scheme）
- [编辑 Network Load Balancer 的目标组属性](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/edit-target-group-attributes.html)（客户端 IP 保留、注销延迟、Proxy Protocol v2、粘性会话）
- [Network Load Balancer 目标组的健康检查](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/target-group-health-checks.html)，[更新 TCP 空闲超时](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/update-idle-timeout.html)
- [编辑 Application Load Balancer 的目标组属性](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html)（路由算法、粘性会话），[ALB 目标组的健康检查](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html)，[HTTP 首部和 Application Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/x-forwarded-headers.html)
- [ELB API 参考：TargetGroupAttribute](https://docs.aws.amazon.com/elasticloadbalancing/latest/APIReference/API_TargetGroupAttribute.html)（`stickiness.type` 的取值和默认值）
- [什么是 Gateway Load Balancer？](https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/introduction.html)
- [AWS Transit Gateway 的工作原理：等价多路径路由](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html)
- [Amazon VPC：NAT 实例，禁用源/目标检查](https://docs.aws.amazon.com/vpc/latest/userguide/work-with-nat-instances.html)
- [更新 Network Load Balancer 的安全组](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-security-groups.html)（引用 NLB 安全组的目标规则）
- [AWS Load Balancer Controller：Network Load Balancer](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/service/nlb/)（`loadBalancerClass`）、[Service 注解](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/service/annotations/)、[Ingress 注解](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/ingress/annotations/)（查阅控制器 GitHub 仓库 `main` 分支中的文档源）
