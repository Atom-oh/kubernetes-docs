# 网络基础知识第 5 部分：网络设备、LAN 和 WAN 基础

> **最后更新**：2026年11月19日

::: tip 这是一个由五部分组成的系列
[第 1 部分：分层模型、链路层和路由层](./06-network-fundamentals-part1.md) ·
[第 2 部分：传输层和 TLS](./06-network-fundamentals-part2.md) ·
[第 3 部分：应用层协议](./06-network-fundamentals-part3.md) ·
[第 4 部分：请求的旅程与云](./06-network-fundamentals-part4.md) ·
**第 5 部分：网络设备、LAN 和 WAN** *(本文档)*
:::

第 1 至第 4 部分逐层介绍了协议。本部分介绍处理这些协议的**设备**，以及连接这些设备的 **LAN 和 WAN 设计**。以太网帧、ARP、最长前缀匹配和 NAT 的基本定义已在[第 1 部分](./06-network-fundamentals-part1.md)中说明，这里不再重复。本部分将重点讲解每种设备会查看什么、会做出什么决策，以及冗余和地址转换会在何处出问题。

本部分内容对应 CCNA（200-301）的网络基础知识、网络接入和 IP 服务领域，以及 CompTIA Network+（N10-009）的领域 1。考试大纲仅用于确定目录结构。文末“参考资料”中的标准、厂商文档和 AWS 文档用于核对数字和协议行为；集线器和 AP 等设备的基本行为则作为一般定义介绍。

与第 1 部分类似，每个条目都遵循**定义 → 工作原理 → 实际应用中的问题**这一结构。

---

<a id="device-roles"></a>

## 1. 设备角色：谁会查看什么

区分不同设备最清晰的方法是：当设备决定如何转发从端口收到的内容时，**它会查询哪张表**？

| 设备 | 主要输入 | 查询的表 | 决策 |
|---|---|---|---|
| 集线器（中继器） | 无（比特信号） | 无 | 将信号从其他所有端口转发出去 |
| L2 交换机 | 目标 MAC + VLAN | MAC 地址表 | 已知单播帧发往一个端口；广播帧和目标未知的帧在 VLAN 内泛洪 |
| L3 交换机 | VLAN 内的 MAC、跨子网的目标 IP | MAC 表 + 路由表（FIB） | 在 VLAN 内进行交换；通过充当网关的每 VLAN 虚拟接口（SVI）在 VLAN 之间进行路由 |
| 路由器 | 目标 IP | 根据路由表构建的 FIB | 按最长前缀匹配路由转发到下一跳，将 TTL 减 1，并写入新的 L2 标头 |
| 有状态防火墙 / NGFW | 五元组和连接状态；NGFW 还会识别应用 | 策略规则 + 状态（连接）表 | 根据规则检查新连接；后续返回数据包如果匹配状态表，则允许通过 |
| 负载均衡器 | L4 的五元组；L7 的 HTTP 主机名、路径和标头 | 侦听器规则、目标组运行状况 | 选择一个运行正常的目标并转发给它 |
| 无线 AP | 终端 MAC、SSID | 已关联终端列表、SSID 到 VLAN 的映射 | 将 802.11 帧桥接到有线分发网络 |

各设备值得注意的要点：

- **集线器**是 L1 设备，从不查看地址。所有连接到集线器的设备共用一个半双工介质，因此同时发送时会发生冲突。
- **L2 交换机**根据帧的**源 MAC**、入端口和 VLAN 学习信息，并根据**目标 MAC**选择出端口。它不会修改帧（例外情况是在 Trunk 上添加或移除 802.1Q 标签）。
- **L3 交换机**是内置路由功能的交换硬件。以 Cisco 的示例为例，每个 VLAN 创建一个 SVI，并将其地址用作该 VLAN 的默认网关。
- **路由器**不会将其在 L2 广播中收到的数据包转发到其他接口（IP 多播目标除外；参见 RFC 1812 §5.3.4），也不会转发有限广播 `255.255.255.255`（§5.3.5.1），因此路由器接口（或 SVI）就是广播域的边界。经路由转发的数据包 TTL 会减小，并会获得新的源和目标 MAC；除非涉及 NAT，否则其 IP 地址保持不变。
- **有状态防火墙**会跟踪连接，因此返回数据包无需单独编写规则。NIST SP 800-41 区分了数据包过滤器、有状态检查（为每个连接保留状态表条目）以及应用防火墙和代理网关，并将捆绑恶意软件检测等功能的防火墙称为 UTM。“NGFW”不是 NIST 术语，而是厂商对捆绑了应用识别、用户识别、入侵防御等功能的产品所使用的称呼。
- **负载均衡器**的决策方式取决于其所在层。在 AWS 上，ALB 按优先级顺序评估侦听器规则，然后从规则的目标组中选择目标；NLB 根据协议、源/目标 IP 和端口以及 TCP 序列号计算流哈希来选择目标，并在每条 TCP 连接的整个生命周期内将其固定到一个目标上。
- **AP**是无线和有线网络之间的桥接设备。将不同 SSID 映射到不同 VLAN 很常见，因此无线终端会经过上文所述的相同交换机和路由器决策。

**实际应用**：排查故障时，可以查看“该设备查询的表”。在 Linux 上，`bridge fdb show` 会显示网桥学习到的 MAC 地址，`ip route get <destination>` 会显示路由决策，而 conntrack 工具会显示连接跟踪表（状态和 NAT）。如果预期的条目不存在，原因就在该设备之前的某个步骤中。

### 冲突域和广播域

**定义：** **冲突域**是共用介质上同时发送时会发生冲突的范围；**广播域**是 L2 广播帧可以到达的范围。

**工作原理：**

- 集线器的所有端口都属于同一个冲突域。
- 交换机的每个端口都属于各自的冲突域。在全双工链路上，发送和接收相互独立，根本不会发生冲突（参见[第 1 部分的以太网](./06-network-fundamentals-part1.md#ethernet)）。
- 一个 VLAN 就是一个广播域。如果同一个 VLAN 通过 Trunk 跨越多个交换机，整个范围仍然是**一个**广播域。
- 路由器接口和 SVI 不会转发广播，因此会将广播域彼此隔开。

**通过示例计数**：一台交换机承载 VLAN 10、20 和 30，并通过一条 Trunk 连接到一台路由器（具有三个子接口）。交换机的一个端口上连接了一个带有四台 PC 的集线器。

| 问题 | 答案 | 原因 |
|---|---|---|
| 广播域数量 | 3 | 每个 VLAN 一个；路由器会阻止广播在 VLAN 之间传播 |
| 集线器上四台 PC 的冲突域数量 | 1 | 集线器是共享介质，因此四台 PC 共用一个冲突域 |
| 每个交换机端口连接一台主机 | 每个端口 1 个 | 交换机端口会隔离冲突域；全双工意味着实际不会发生冲突 |

**实际应用**：在大型广播域中，ARP 和 DHCP 等广播会唤醒每台主机的 CPU，而环路会影响更多主机。因此，VLAN 通常会保持较小，并通过路由来转发 VLAN 之间的流量。

---

<a id="vlan-trunk"></a>

## 2. VLAN 和 802.1Q Trunk

VLAN 的定义，以及 VLAN 间通信需要 L3 设备这一规则，已在[第 1 部分的 VLAN](./06-network-fundamentals-part1.md#vlan)中介绍。本节将说明标签实际包含什么，以及 Trunk 上可能出现哪些问题。

### 802.1Q 标签

**定义**：IEEE 802.1Q 会在以太网帧的源 MAC 之后插入一个 4 字节的标签，以标记该帧所属的 VLAN。

**工作原理**：该标签包含四个字段。

| 字段 | 大小 | 含义 |
|---|---|---|
| TPID | 16 位 | 值为 `0x8100`：标记该帧带有 802.1Q 标签 |
| PCP | 3 位 | 优先级 0 到 7（802.1p） |
| DEI（以前称为 CFI） | 1 位 | 标记拥塞时可能优先丢弃的帧 |
| VID | 12 位 | VLAN ID。取值范围为 0 到 4095，但 0 和 4095 已保留，因此实际 VLAN 使用 1 到 4094 |

标签会增加 4 字节，因此带标签的帧最大可达 1522 字节；插入标签的设备会重新计算 FCS。

### Access 端口、Trunk 端口和 Native VLAN

**定义：**

- **Access 端口**属于一个 VLAN，并与主机交换未标记的帧。
- **Trunk 端口**通过一条链路承载多个 VLAN，并为每个帧添加 VID 标签。
- **Native VLAN**是在 Trunk 上以**未标记**方式传输的 VLAN。

**工作原理**：根据 Cisco Catalyst 文档，Native VLAN 默认是 **VLAN 1**；设备会将从 Trunk 收到的未标记帧归入 Native VLAN，并以未标记方式发送 Native VLAN 的帧。Trunk 两端的 Native VLAN **必须一致**。如果不一致，一侧 VLAN 的未标记帧会落入另一侧的不同 VLAN，从而破坏 VLAN 隔离；Cisco 还警告这可能导致生成树环路。默认情况下，Trunk 允许 VLAN 1 到 4094。

**实际应用：**

- 将每条 Trunk 的允许 VLAN 列表精简到实际需要的范围，把 Native VLAN 改为未使用的 VLAN，并确保两端配置一致。
- Linux 可以使用 `ip link add link eth0 name eth0.10 type vlan id 10` 创建带标签的子接口。虚拟机管理程序和裸机 Kubernetes 节点就是通过这种方式连接到 Trunk 端口。

### VLAN 间路由：单臂路由

在一条 Trunk 上为每个 VLAN 配置一个路由器子接口，就能让一台路由器充当多个 VLAN 的网关。下方动画展示了 PC-A 在 VLAN 10 中向 VLAN 20 中的 PC-B 发送一个帧的过程。关键在于，帧会沿同一条线缆上行后再下行。

![VLAN 间路由动画。① VLAN 10 中的 PC-A（10.0.10.5）发现目标位于另一个子网，因此将帧发送到网关 10.0.10.1 的 MAC 地址。② L2 Access 交换机在 VLAN 10 中的端口 1 上学习源 MAC，并将带有 VLAN 10 标签的帧通过 802.1Q Trunk 向上发送。③ 路由器查找 10.0.20.0/24 的路由，选择 .20 子接口，将 TTL 从 64 减至 63，并写入新的 L2 标头（IP 地址不变）。④ 帧带着 VLAN 20 标签沿同一条 Trunk 返回。⑤ 交换机移除标签，并通过 VLAN 20 的 Access 端口转发帧，PC-B（10.0.20.7）收到该帧。](../.gitbook/assets/en-basics-06-network-fundamentals-part5-anim-0.svg)

如果由 L3 交换机完成同样的工作，它会在交换机内部通过 SVI 在 VLAN 之间进行路由，而不是沿 Trunk 上下传输。VLAN 间流量不再两次占用 Trunk 带宽，因此在 VLAN 间流量较大的场景中会使用 L3 交换机。

---

<a id="stp-lacp-fhrp"></a>

## 3. 环路预防和冗余：STP、LACP、FHRP

冗余链路和设备可以提高可用性，但也会造成 L2 环路，以及 L3 网关处“谁是默认网关？”的问题。这三种技术分别解决其中一个问题。

### STP 和 RSTP

**定义**：生成树协议（STP，IEEE 802.1D）会阻塞部分冗余交换机链路，使 L2 拓扑形成无环树。RSTP（802.1w，后来并入 802.1D-2004）是其快速收敛版本。

**为什么需要它**：IP 标头带有 TTL，但**以太网标头没有 TTL**。如果交换机之间形成环路，广播帧就不会消失：它会不断循环并复制（形成广播风暴），而且同一个源 MAC 会出现在多个端口上，导致 MAC 表不断变化。

**工作原理：**

1. **选举根桥**：网桥 ID（优先级 + MAC）最低的交换机成为根桥。默认优先级为 32768，因此如果没有配置，MAC 最低的交换机（通常是最旧的交换机）会成为根桥。
2. **端口角色**：每台非根交换机都会将朝向根桥的最佳端口设为**根端口**；在每个网段上，发送最佳 BPDU 的端口成为**指定端口**。其余端口会被阻塞（RSTP 中的替代端口和备份端口角色）。
3. **收敛**：802.1D 由计时器驱动。默认值为：Hello 2 秒、Max Age 20 秒、Forward Delay 15 秒；一个端口会在侦听和学习状态各停留一个 Forward Delay，总计约 30 秒。RSTP 将状态缩减为丢弃、学习和转发；在点对点链路上，它通过提议/同意交换进入转发状态，而不必等待计时器。主机端口会配置为边缘端口（Cisco PortFast），并立即进入转发状态。

**实际应用**：不要让根桥保持默认配置；应降低核心层或分发层交换机的优先级，将根桥固定在预期的位置。如果任意一台交换机成为根桥，流量就可能绕道经过它。还要记住，正常运行时被阻塞的链路不会承载任何流量。下文的 LACP 和第 4 节的 Spine-Leaf 会以不同方式绕过这一限制。

### LACP 和 EtherChannel

**定义**：链路聚合（IEEE 802.1AX）将两个设备之间多条并行的全双工点对点链路捆绑成一条逻辑链路（LAG）。LACP 是两端用于协商捆绑的控制协议；Cisco 将该捆绑称为 EtherChannel。

**工作原理**：STP 会将 LAG 视为一条链路，因此不会阻塞其中的捆绑链路。帧会根据地址和端口等值进行哈希，并分配到某一条成员链路上，因此**同一条流始终使用同一条链路**。Cisco 文档说明最多可捆绑八个兼容端口。

**实际应用**：捆绑四条 10 Gbps 链路，并不能让**一条** TCP 连接超过 10 Gbps；只有存在许多流时，才能利用聚合带宽。如果“一项备份作业速度很慢”，增加 LAG 成员可能无济于事。AWS Direct Connect LAG 也使用 LACP 来捆绑同一端点上的连接（不支持多机箱 LAG）；详情请参见[专家练习册 07：WAN 和混合连接](../networking/expert/07-wan-hybrid-connectivity.md#dx-lag)。

### FHRP：VRRP 和 HSRP

**定义**：第一跳冗余协议（FHRP）允许多台路由器共享一个**虚拟 IP 和虚拟 MAC**，这样即使路由器发生故障，主机也无需更改默认网关设置。

**为什么需要它**：主机只有一个默认网关地址。如果该路由器发生故障，即使同一子网上还有另一台路由器，主机也无法离开自己的子网。

**VRRPv3 的工作原理（RFC 9568，取代 RFC 5798）：**

- 在具有相同虚拟路由器 ID（VRID）的路由器中，一台会成为**活动路由器**（RFC 5798 中称为 Master），负责处理发往虚拟 IP 的流量。IPv4 虚拟 MAC 为 `00-00-5E-00-01-{VRID}`，IPv6 虚拟 MAC 为 `00-00-5E-00-02-{VRID}`。
- 活动路由器会向 IPv4 多播地址 `224.0.0.18` 发送通告，IP 协议号为 112。默认通告间隔为 100 厘秒（1 秒）。
- 实际拥有虚拟 IP 的路由器优先级为 255；备份路由器的默认优先级为 100。活动路由器的优先级为 0，表示它已停止参与 VRRP，因此备份路由器只需等待 Skew_Time 即可接管，而不必等待完整的故障间隔。默认情况下，抢占功能为 true。
- 备份路由器在未收到通告后，会在 `Active_Down_Interval = 3 × advertisement interval + Skew_Time` 后成为活动路由器，其中 `Skew_Time = ((256 − priority) × advertisement interval) / 256`。优先级为 100、间隔为 1 秒时，Skew_Time 约为 0.61 秒，因此接管约在 **3.61 秒**后发生。

**HSRP**：Cisco 的 FHRP，作为 RFC 2281（信息性 RFC）发布。默认 Hello 间隔为 3 秒，Hold 时间为 10 秒；v1 虚拟 MAC 为 `0000.0c07.acXX`（XX 是组编号）。

**实际应用**：故障切换后，虚拟 MAC 会迁移到新的活动路由器，因此邻居设备和交换机必须立即学习其新位置（参见[第 1 部分 ARP](./06-network-fundamentals-part1.md#arp)中的 Gratuitous ARP）。故障切换时间应按 FHRP 计时器、STP 收敛时间和上游路由收敛时间之和来衡量。

---

<a id="lan-topologies"></a>

## 4. LAN 拓扑：分层架构和 Spine-Leaf

### 园区网络：两层和三层架构

**定义**：园区 LAN 传统上分为接入层、分发层和核心层。

| 层 | 作用 |
|---|---|
| 接入层 | 主机连接到网络的边缘 |
| 分发层 | 汇聚接入交换机，并提供 L2/L3 边界、接入策略和冗余路径 |
| 核心层 | 连接所有网络块以及数据中心和 WAN 的骨干网络 |

**工作原理**：Cisco 的设计指南建议，小型站点（例如单栋建筑）采用**两层架构（核心层与分发层合并）**；对于包含多个分发块的大型站点，则适合采用**三层架构**，因为分层有助于隔离故障并控制变更。

### 数据中心：Spine-Leaf

**定义**：在 Spine-Leaf（Clos）网络架构中，**每个 Leaf 都连接到每个 Spine**（两层之间构成全互连），服务器连接到 Leaf。本文件假设使用基础的两层网络架构，其中 Leaf 之间不互连，Spine 之间也不互连；也存在其他变体，例如 Cisco ACI 的多层架构会在第一层 Leaf 下方再连接第二层 Leaf。

**工作原理：**

- Leaf 到 Spine 的链路是 L3 链路，ECMP 会将流量分散到所有 Spine 路径上。STP 不会阻塞任何链路，因此所有上行链路都会同时承载流量。
- 在此假设下，发往另一台 Leaf 上服务器的流量始终经过 **Leaf → Spine → Leaf**：三个交换机（两条交换机间链路）。任意一对服务器的距离都相同，这带来了 Cisco 所提到的延迟一致性优势。
- 增加 Leaf 可扩展端口数量；增加 Spine 可提升带宽。

| 比较项 | 传统三层架构（L2 + STP） | Spine-Leaf（L3 + ECMP） |
|---|---|---|
| 冗余链路 | STP 会阻塞部分链路 | ECMP 会使用所有链路 |
| 服务器间距离 | 取决于部署位置 | 固定：Leaf → Spine → Leaf |
| L2 扩展 | 大范围延伸 VLAN | 需要时使用 VXLAN/EVPN 覆盖网络 |

**实际应用**：当 Spine-Leaf 网络中的一个 VLAN 必须跨越多个 Leaf 时，应在 L3 Underlay 上运行 VXLAN/EVPN 覆盖网络。如何利用证据验证标识符、路由和数据平面，请参见[专家练习册 03：数据中心 EVPN](../networking/expert/03-datacenter-evpn.md)。

---

<a id="nat-pat-cgnat"></a>

## 5. NAT、SNAT、PAT 和 CGNAT

NAT 的基本定义，以及“L3 设备会处理 L4 端口”这一事实，已在[第 1 部分的 NAT](./06-network-fundamentals-part1.md#nat)中介绍。本节将厘清相关术语，展示转换表如何填充，以及什么时候会耗尽。

### 术语

| 术语 | 改写内容 | 示例 |
|---|---|---|
| 基本 NAT（包括静态 1:1 NAT） | 仅 IP 地址 | 一个私有 IP ↔ 一个公有 IP；AWS Internet Gateway 处理公有 IPv4 的方式 |
| NAPT / PAT | IP 地址 + 传输层标识符（TCP/UDP 端口、ICMP 查询 ID） | 多台内部主机共享一个公有 IP |
| SNAT | 源地址（和端口） | 发往互联网的流量 |
| DNAT | 目标地址（和端口） | 端口转发、负载均衡器将流量转发到目标 |

RFC 3022 将基本 NAT 和 NAPT 定义为“传统 NAT”。会话从私有网络向外发起，第一个出站数据包会创建映射。SNAT 和 DNAT 这两个名称来自 Linux netfilter 目标名称；PAT 通常以 SNAT 的一种形式实现。

### 跟踪 PAT 转换表

此示例使用 RFC 1918 私有地址空间作为内部主机地址，并使用 RFC 5737 文档专用地址范围（`203.0.113.0/24`、`198.51.100.0/24`）作为公有 IP 和服务器地址。在下方动画中，两台内部主机特意使用了**相同的源端口 50000**。只有一个公有 IP 时，NAT 设备通过公有**端口**区分它们。

![PAT 动画。① 私有网络 10.0.1.0/24 上的 Host-A（10.0.1.10）发送数据包，源地址为 10.0.1.10:50000，目标为服务器 198.51.100.20:443。② NAT 设备添加转换行 10.0.1.10:50000 → 203.0.113.10:30001，并以源地址 203.0.113.10:30001 发出数据包。③ Host-B（10.0.1.20）也使用源端口 50000，因此 NAT 在同一个公有 IP 上分配另一个端口，并添加转换行 10.0.1.20:50000 → 203.0.113.10:30002。④ 服务器的回复返回到目标地址 203.0.113.10:30002，NAT 按公有端口查询表，并匹配第 2 行。⑤ NAT 将目标地址改回 10.0.1.20:50000，并将数据包交付给 Host-B。](../.gitbook/assets/en-basics-06-network-fundamentals-part5-anim-1.svg)

返回流量经过时，NAT 会查看**目标（公有 IP:端口）**。如果没有匹配行，例如连接是从外部发起的，或者映射已过期，数据包就无法发送到任何内部主机。因此，要从外部访问 NAT 后面的服务器，需要单独配置静态映射（DNAT）。

### 端口耗尽

**工作原理**：端口字段是 16 位的，因此一个公有 IP 对同一个目标只能支持有限数量的并发连接。AWS NAT Gateway 明确公布了其限制：

- **每个公有 IPv4 地址、每个唯一目标**（目标 IP、目标端口和协议）最多支持 **55,000** 个并发连接
- 每个 NAT Gateway 最多支持 8 个 IPv4 地址（1 个主地址 + 7 个辅助地址），因此到同一目标最多可支持 440,000 个连接；公有 NAT Gateway 默认最多只能关联 2 个 Elastic IP，因此需要提高配额
- 如果无法分配源端口，CloudWatch 指标 `ErrorPortAllocation` 就会大于零
- 空闲 350 秒的连接会超时；之后在该连接上发送数据，NAT Gateway 会返回 RST

**实际应用**：数百个 Kubernetes 节点上的 Pod 调用**同一个外部 API**（同一个 IP:443）时，只有一个目标，因此会首先触及该限制。可以依次考虑复用连接（keep-alive、连接池）、添加辅助 IP、将子网分散到多个 NAT Gateway 上，以及使用 VPC Endpoint 将受支持的 AWS 服务流量移出 NAT 路径（参见[第 4 部分](./06-network-fundamentals-part4.md)中关于出站路径的讨论）。对于长时间空闲的连接，应将 TCP keepalive 设置为低于 350 秒。

### CGNAT 和 100.64.0.0/10

**定义**：CGNAT（运营商级 NAT）是一种大规模 NAT，运营商通过它让许多用户共享一个公有 IPv4 地址。流量通常先在用户的路由器上转换一次，再在运营商 CGN 上转换一次。

**工作原理：**

- RFC 6598 将**共享地址空间 `100.64.0.0/10`分配给** CGN 与用户驻地设备（CPE）之间的网段。它与 RFC 1918 私有地址范围（`10.0.0.0/8`、`172.16.0.0/12`、`192.168.0.0/16`）**相互独立**，因此不会与用户内部采用的任何 RFC 1918 地址范围冲突。
- 此范围的数据包和路由信息不得跨越运营商边界，运营商必须过滤针对该范围的入站通告。
- RFC 6888 要求 CGN 支持限制每个用户可使用的外部端口；资源耗尽时，必须丢弃新数据包，而不能删除现有映射。要根据日志识别用户，需要外部地址、外部端口和时间戳。

**实际应用：**

- 移动网络用户和部分住宅用户可能共享一个公有 IP。仅按 IP 封锁或限速可能会影响无关用户；调查事件时，除 IP 外还需要**端口和准确时间**。
- 位于 CGNAT 后方的分支机构无法接受从外部发起的连接，因此应将站点到站点 VPN 设计为由分支机构一侧发起。
- AWS 允许将 `100.64.0.0/10` 中的 CIDR 块关联到 VPC。当私有地址空间不足时，这可以作为候选方案，但首先要确认需要访问的本地网络或运营商网段没有使用相同范围。

---

<a id="wan-types"></a>

## 6. WAN 类型

**定义**：WAN 用于连接地理位置分散的站点（总部、分支机构、数据中心、云）。WAN 的大部分通常通过运营商采购，因此需要选择“要购买哪种服务”。

| 类型 | 购买的服务 | 路由和寻址 | 优势 | 注意事项 |
|---|---|---|---|---|
| 专线 | 两个站点之间带宽固定的点对点电路 | 两端路由器直接交换路由 | 带宽和延迟稳定，不与其他客户共享 | 每对站点需要一条电路，成本高 |
| MPLS L3VPN | 运营商 MPLS 网络中专供客户使用的虚拟路由 | 运营商 PE 路由器将客户接入绑定到 VRF；CE 与 PE 之间使用静态路由、RIP、OSPF 或 BGP | 站点之间可任意互通，具有运营商 SLA | 受运营商绑定，费用高于互联网电路 |
| 宽带互联网 | 光纤、线缆或类似的互联网接入 | 公有地址或 CGNAT；无法控制传输路径 | 单位带宽成本低 | 尽力而为的服务质量；机密性依靠 IPsec 等自有覆盖网络 |
| LTE/5G | 移动数据接入 | 通常位于运营商 NAT 后，难以接收入站流量 | 无需布线即可快速开通，适合作为备份 | 延迟和带宽不稳定，计费模式各异 |
| SD-WAN | 基于上述电路构建的托管覆盖网络 | 按应用流量策略选择隧道路径 | 可组合多种电路，并按应用选择路径 | 仍受 Underlay 质量限制 |

**工作原理：**

- 在 **MPLS L3VPN**（RFC 4364）中，运营商的 PE 路由器会在默认转发表旁维护称为 VRF 的路由表，并将每个客户接入电路绑定到一个 VRF。通过 BGP 传输的客户路由会添加 8 字节的 Route Distinguisher 前缀，转换为 VPN-IPv4 地址，因此使用相同私有地址范围的两个客户不会混淆。CE 和 PE 之间使用静态路由、RIP、OSPF 或 BGP 交换路由。
- **SD-WAN** 是一种服务模式，而不是电路类型。MEF 70.2 将 SD-WAN 服务与其下方的 Underlay Connectivity Services（互联网接入、MPLS 等）分别定义；将站点之间的隧道定义为 Tunnel Virtual Connections（TVC）；并将按应用流量设定的路径规则定义为 Policy。
- 云端 WAN 入口包括 AWS Site-to-Site VPN 和 Direct Connect（参见[第 4 部分](./06-network-fundamentals-part4.md)中的云端映射）。冗余设计、BGP 路径选择、隧道 MTU 和成本比较，请参见[专家练习册 07：WAN 和混合连接](../networking/expert/07-wan-hybrid-connectivity.md)。

**实际应用**：选择 WAN 时，除了带宽，还应记录延迟和抖动、故障切换方式，以及电路是否由不同运营商通过不同路径接入（物理路径多样性）。如果两条电路共用一条管道，一台挖掘机就能让它们同时中断。

---

<a id="cloud-mapping"></a>

## 7. 云中对应关系

[第 4 部分](./06-network-fundamentals-part4.md)对传统概念和 AWS 做了广泛比较。本表仅涵盖本文讨论的**设备和决策**，并说明哪些方面相同、哪些方面不同。

| 传统设备或功能 | AWS 对应项 | 差异 |
|---|---|---|
| 子网默认网关（路由器、SVI） | VPC 路由器和 VPC 路由表 | AWS 将子网的网络地址 + 1 保留给 VPC 路由器；路由表会自动包含针对 VPC CIDR 的 `local` 路由 |
| FHRP（VRRP、HSRP） | 无需由你配置 | 网关地址由 VPC 路由器提供，且 VPC 不支持广播，因此不存在虚拟 IP 和 MAC 的 L2 切换；应使用多个 AZ 和负载均衡器运行状况检查来设计冗余 |
| 互联网边缘路由器 + 静态 1:1 NAT | Internet Gateway（IGW） | 一个横向扩展且具有冗余能力的 VPC 组件，可在逻辑上为具有公有 IPv4 地址的实例提供 1:1 NAT |
| PAT 设备 | NAT Gateway | 每个 IP、每个目标最多支持 55,000 个并发连接，最多支持 8 个 IP；带宽自动从 5 Gbps 扩展到 100 Gbps；不支持关联安全组；空闲超时为 350 秒 |
| 核心路由器、WAN Hub | Transit Gateway | 一个区域级虚拟路由器；每个连接关联一个路由表，并且可以将路由传播到多个路由表 |
| 有状态防火墙 | 安全组 | 有状态；仅配置允许规则，评估所有规则；作用于实例（网络接口）级别 |
| 路由器接口上的无状态 ACL | 网络 ACL | 无状态；按规则编号升序评估允许和拒绝规则，应用第一个匹配项；作用于子网级别；必须显式允许通过临时端口返回的流量 |

**安全组与 NACL 的差异如何导致中断**：NACL 不会自动允许返回流量。当子网中的实例充当客户端时，回复会返回到该实例的操作系统选择的一个**临时端口**，因此入站 NACL 必须允许该端口范围。根据 AWS 文档，许多 Linux 内核使用 32768–61000，Windows Server 2008 及更高版本使用 49152–65535，NAT Gateway、ELB 和 Lambda 使用 1024–65535。仅使用安全组时，回复流量会自动获准，因此不会出现这个问题。

---

## 总结

归根结底，设备是通过查询某张表来做出决策的机器：交换机查看 MAC 表，路由器查看 FIB，防火墙查看状态表，负载均衡器查看侦听器规则，NAT 设备查看转换表。每一层的冗余都会带来相应的权衡：L2 环路（STP）、捆绑链路上的逐流分配（LACP），以及网关处虚拟地址所有权的切换（FHRP）。

调查故障时，应检查“最后一台正确处理该数据包的设备，其表中记录了什么”。能够直接显示表内容的证据，例如 MAC 地址的学习位置、路由查找结果、状态表或 NAT 表条目，或 NAT Gateway 的 `ErrorPortAllocation` 指标，都比猜测更有用。

---

## 后续文档

- [专家练习册 03：数据中心 EVPN](../networking/expert/03-datacenter-evpn.md)：Spine-Leaf 上的 VXLAN/EVPN 覆盖网络
- [网络专家学习路径](../networking/expert/README.md)：完整的练习册导航，包括 WAN 和混合连接、CDN 与边缘网络
- [网络学习路径](../networking/README.md#learning-path)：从容器和 Service 到 CNI 实现
- [第 4 部分：请求的旅程与云](./06-network-fundamentals-part4.md)：AWS 和 Kubernetes 的完整映射

## 参考资料

标准和 RFC

- [IEEE 802.1Q-2022：网桥和桥接网络](https://standards.ieee.org/ieee/802.1Q/10323/)
- [IEEE 802.1AX：链路聚合](https://1.ieee802.org/tsn/802-1ax-rev/)
- [RFC 9568：适用于 IPv4 和 IPv6 的 VRRP 版本 3](https://www.rfc-editor.org/rfc/rfc9568.html)（取代 RFC 5798），[RFC 5798](https://www.rfc-editor.org/rfc/rfc5798.html)
- [RFC 2281：Cisco 热备路由器协议（HSRP）](https://www.rfc-editor.org/rfc/rfc2281.html)
- [RFC 3022：传统 IP 网络地址转换器](https://www.rfc-editor.org/rfc/rfc3022.html)
- [RFC 6598：IANA 为共享地址空间保留的 IPv4 前缀](https://www.rfc-editor.org/rfc/rfc6598.html)
- [RFC 6888：运营商级 NAT 的通用要求](https://www.rfc-editor.org/rfc/rfc6888.html)
- [RFC 1918：私有互联网的地址分配](https://www.rfc-editor.org/rfc/rfc1918.html)
- [RFC 1812：IPv4 路由器要求](https://www.rfc-editor.org/rfc/rfc1812.html)
- [RFC 4364：BGP/MPLS IP 虚拟专用网络](https://www.rfc-editor.org/rfc/rfc4364.html)
- [RFC 5737：为文档用途保留的 IPv4 地址块](https://www.rfc-editor.org/rfc/rfc5737.html)
- [NIST SP 800-41 Rev. 1：防火墙与防火墙策略指南](https://csrc.nist.gov/pubs/sp/800/41/r1/final)
- [MEF 70.2：SD-WAN 服务属性和服务框架](https://www.mplify.net/resources/mef-70-2-sd-wan-service-attributes-and-service-framework/)（[PDF](https://www.mplify.net/wp-content/uploads/MEF-70.2.pdf)）

厂商文档

- [Cisco：交换机间链路与 IEEE 802.1Q 帧格式](https://www.cisco.com/c/en/us/support/docs/lan-switching/8021q/17056-741-4.html)
- [Cisco Catalyst 9300：配置 VLAN Trunk](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-12/configuration_guide/vlan/b_1712_vlan_9300_cg/configuring_vlan_trunks.html)
- [Cisco：使用 Catalyst 交换机配置 VLAN 间路由](https://www.cisco.com/c/en/us/support/docs/lan-switching/inter-vlan-routing/41260-189.html)
- [Cisco：了解快速生成树协议（802.1w）](https://www.cisco.com/c/en/us/support/docs/lan-switching/spanning-tree-protocol/24062-146.html)
- [Cisco：了解并调整生成树协议计时器](https://www.cisco.com/c/en/us/support/docs/lan-switching/spanning-tree-protocol/19120-122.html)
- [Cisco Meraki：确定 RSTP/STP 根桥](https://documentation.meraki.com/MS/Port_and_VLAN_Configuration/Determining_the_RSTP%2F%2F%2F%2FSTP_Root_Bridge_on_an_MS_Switch_network)
- [Cisco：了解 EtherChannel 负载均衡和冗余](https://www.cisco.com/c/en/us/support/docs/lan-switching/etherchannel/12023-4.html)
- [Cisco：中型企业设计配置文件，LAN 设计](https://www.cisco.com/en/US/docs/solutions/Enterprise/Medium_Enterprise_Design_Profile%28MEDP%29/chap2.html)
- [Cisco：大规模可扩展数据中心网络架构白皮书](https://www.cisco.com/c/en/us/products/collateral/switches/nexus-9000-series-switches/white-paper-c11-743245.html)，[Cisco ACI 多层架构白皮书](https://www.cisco.com/c/en/us/solutions/collateral/data-center-virtualization/application-centric-infrastructure/white-paper-c11-742214.html)
- [Linux ip-link(8)](https://man7.org/linux/man-pages/man8/ip-link.8.html)、[bridge(8)](https://man7.org/linux/man-pages/man8/bridge.8.html)、[iptables-extensions(8)：SNAT 和 DNAT 目标](https://man7.org/linux/man-pages/man8/iptables-extensions.8.html)

AWS 文档

- [NAT Gateway 基础知识](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-basics.html)，[排查 NAT Gateway 问题](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-troubleshooting.html)，[NAT Gateway CloudWatch 指标](https://docs.aws.amazon.com/vpc/latest/userguide/metrics-dimensions-nat-gateway.html)
- [Internet Gateway](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html)
- [AWS Transit Gateway 的工作原理](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html)
- [比较安全组和网络 ACL](https://docs.aws.amazon.com/vpc/latest/userguide/infrastructure-security.html#VPC_Security_Comparison)，[自定义网络 ACL 和临时端口](https://docs.aws.amazon.com/vpc/latest/userguide/custom-network-acl.html)
- [VPC CIDR 块](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-cidr-blocks.html)，[子网大小（保留地址）](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html)
- [Elastic Load Balancing 的工作原理](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html)
- [Direct Connect 链路聚合组](https://docs.aws.amazon.com/directconnect/latest/UserGuide/lags.html)
