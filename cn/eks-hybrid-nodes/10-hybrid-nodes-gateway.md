# EKS Hybrid Nodes Gateway

< [上一页：裸金属 OS 设置](./09-bare-metal-os-setup.md) | [目录](./README.md) >

> **验证基线**：Gateway/chart 1.0.2；使用 EKS 支持的 Kubernetes 版本，以及满足 Gateway 前置条件的 AWS 维护版 Cilium 发布版本。
> **最后更新**：2026 年 10 月 18 日

亲自测试：[EKS Hybrid Nodes Gateway 领导者故障转移、云端突发扩展和本地 GPU 推理](https://blog.atomai.click/eks-hybrid-nodes-demos/)（韩语），在模拟本地环境的集群上运行。

---

## 概述

EKS Hybrid Nodes Gateway 是一个开源网络组件，可自动建立 Amazon VPC 与在本地或边缘环境中的 Hybrid Nodes 上运行的 Kubernetes Pod 之间的连接。该 Gateway 于 2026 年 4 月 21 日宣布正式推出，可自动管理其负责的 Pod 路由和 VXLAN 转发状态。底层网络可达性、路由所有权、防火墙/MTU 规划、部署和清理仍需明确配置。

Gateway 的工作方式是在 VPC 中专用 EC2 Gateway 实例与本地由 Cilium 管理的 Hybrid Nodes 之间建立 VXLAN 隧道。它会自动配置 VPC 路由表、管理转发数据库 (FDB) 条目，并配置 Cilium VTEP (VXLAN Tunnel Endpoint) 集成，使 VPC 中的 Pod 能够直接与 Hybrid Nodes 上的 Pod 通信。要成功转发流量，仍取决于经过审查的底层网络、CNI、IAM、安全规则和应用路径。

**主要特征：**

- **开源**：可在 [github.com/aws/eks-hybrid-nodes-gateway](https://github.com/aws/eks-hybrid-nodes-gateway) 完整获取
- **不收取 Gateway 软件费用**：EC2、存储、Auto Mode 费用（仅当 Gateway 节点运行在 Auto Mode 上时；托管或自主管理节点组也可使用）、跨 AZ 流量、连接和可观测性仍会产生费用
- **自动管理路由**：领导者配置已设置的聚合 VPC Pod 路由；每个副本分别协调每个 CiliumNode 的本地隧道状态
- **高可用性**：支持 2 副本 Deployment，并使用基于 Lease 的领导者选举进行故障转移
- **Cilium 集成**：利用 Cilium 的 VTEP 功能，在 VXLAN 隧道上实现透明的 Pod 到 Pod 路由

### 学习目标

完成本文档后，你将能够：

1. **说明 EKS Hybrid Nodes Gateway 的架构**，包括 VXLAN 隧道、领导者选举和 VPC 路由管理
2. **使用 Helm 部署和配置** Gateway，包括 IAM 角色、安全组和 Cilium VTEP 集成
3. **追踪 VPC Pod 与 Hybrid Node Pod 之间双向的流量路径**
4. **通过多副本 Gateway 部署实现高可用性**，并理解故障转移行为
5. **运维和排查 Gateway 部署**，包括监控、扩缩容和常见故障场景
6. **比较 Hybrid Nodes 网络方案**，并决定何时使用 Gateway、何时使用手动路由
7. **在生产环境的 Gateway 部署中应用安全、性能和成本优化最佳实践**

### 问题：Hybrid 环境中的手动 Pod 路由

Gateway 尚未推出时，要实现 VPC 与 Hybrid Nodes 之间的 Pod 级通信，需要投入大量手动工作：

```
Before Gateway (Manual Approach):
=================================

1. Configure BGP peering between on-prem routers and VPC (or use static routes)
2. Manually manage VPC route table entries for every hybrid Pod CIDR
3. Set up and maintain VPN tunnels or Direct Connect with proper route propagation
4. Handle route updates when nodes join/leave the cluster
5. Troubleshoot routing asymmetries and MTU issues across multiple hops
6. Maintain custom scripts or controllers to keep routes in sync

After Gateway (Automated Approach):
====================================

1. Deploy gateway via Helm chart
2. Gateway automatically:
   - Creates VXLAN tunnels to hybrid nodes
   - Programs VPC route table entries
   - Configures Cilium VTEP for transparent routing
   - Handles failover via leader election
   - Updates routes as nodes come and go
```

Gateway 将原本复杂、容易出错、需要多个团队协作的网络难题，转变为只需安装一次 Helm Chart 并设置少量配置值的工作。

---

## 架构详解

### 高层架构

EKS Hybrid Nodes Gateway 位于 VPC 与本地网络的边界，充当基于 VXLAN 的 Pod 流量桥接。下图展示了整体架构：

![云端 EC2 工作节点上的主用和备用 Gateway 维护本地隧道状态；已配置的 VPC 路由将流量导向当前主用节点。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-0.html)

### VXLAN 隧道机制

Gateway 使用 VXLAN (Virtual Extensible LAN) 在 VPC 与本地环境之间封装 Pod 流量。以下说明隧道如何建立和维护：

#### Gateway 侧 VXLAN 接口

Gateway Pod 在 EC2 实例上启动时，会创建一个名为 `hybrid_vxlan0` 的网络接口，参数如下：

| 参数 | 值 | 说明 |
|-----------|-------|-------------|
| **接口名称** | `hybrid_vxlan0` | Gateway 上的 VXLAN 隧道接口 |
| **VNI (VXLAN Network Identifier)** | 2 | Gateway 默认值，与 Cilium VTEP 路径兼容；它不是 CiliumVTEPConfig 字段 |
| **UDP 端口** | 8472 | Gateway/Cilium VXLAN 端口；VXLAN 的 IANA 分配端口是 4789 |
| **本地 IP** | Gateway EC2 实例私有 IP | VXLAN 封装数据包的源 IP |
| **学习功能** | 已禁用 | FDB 条目由 Gateway 静态配置 |

Gateway 使用 netlink 创建此接口。以下是概念示意，并非应与控制器同时运行的命令。1.0.2 版本不会为此接口分配 IP 地址；外层隧道使用 Gateway 节点的私有 IP。

```bash
# Conceptual equivalent of what the gateway does programmatically
ip link add hybrid_vxlan0 type vxlan \
    id 2 \
    local <gateway-private-ip> \
    dstport 8472 \
    nolearning

ip link set hybrid_vxlan0 up
```

#### FDB、ARP 和路由配置

节点协调器会监视带有 `eks.amazonaws.com/compute-type: hybrid` 标签的 `CiliumNode` 对象。它在每个 Gateway 副本上运行，并根据节点的内部 IP 和已分配的 Pod CIDR 配置三类本地条目：

```text
Per Hybrid Node, the gateway programs:
=======================================

1. FDB (Forwarding Database) Entry:
   deterministic node MAC → hybrid node's internal IP
   → Tells the VXLAN interface where to send encapsulated frames for this node

2. ARP Entry:
   hybrid node's internal IP → deterministic node MAC
   → Pre-populates ARP so the gateway can immediately forward packets without ARP discovery

3. Route Entry:
   hybrid node's Pod CIDR via its internal IP, dev hybrid_vxlan0, onlink
   → Directs Pod traffic for this node's CIDR through the VXLAN tunnel
```

控制器根据节点的 IPv4 地址推导远端 MAC，而不是探测 Cilium 接口 MAC。静态邻居/FDB 条目避免了此路径依赖动态学习。不过，协调错误、过期条目和底层网络故障仍可能中断转发。这些本地路由与 VPC 路由表条目是不同的。

#### Hybrid Node 侧（Cilium VTEP）

在 Hybrid Node 一侧，Cilium 的 VTEP (VXLAN Tunnel Endpoint) 功能负责终止隧道。Gateway 通过 `CiliumVTEPConfig` 自定义资源将自身注册为远端 VTEP。这样会告知 Hybrid Nodes 上的每个 Cilium agent：

1. 发往 VPC CIDR 的流量应使用 VXLAN 封装
2. 封装后的流量应发送到 Gateway 的 IP 地址
3. VXLAN 隧道使用 VNI 2 和 UDP 端口 8472

```yaml
# CiliumVTEPConfig created and managed by the gateway
apiVersion: cilium.io/v2
kind: CiliumVTEPConfig
metadata:
  name: hybrid-gateway
spec:
  endpoints:
    - name: vpc-gateway
      tunnelEndpoint: "10.0.1.5"      # Actual leader node IP
      cidr: "10.0.0.0/16"            # One VPC prefix per endpoint
      mac: "82:36:6c:89:e6:ad"       # Illustrative; read the leader's actual VXLAN MAC
```

Hybrid Node 上的 Pod 向 VPC IP 地址（例如云端 Pod 或 AWS 服务端点）发送流量时，Cilium agent 会：

1. 将目标地址与 CiliumVTEPConfig 中某个端点的 `cidr` 进行匹配
2. 使用 VNI 2 对数据包进行 VXLAN 封装
3. 将外层 UDP 数据包发送到 Gateway 的 IP 和端口 8472
4. Gateway 解封装数据包，并将内层数据包转发到 VPC

### 领导者选举与高可用性

Chart 默认使用双副本 Deployment。两个副本都会维护本地 VXLAN/FDB/邻居/路由状态。只有领导者会更新 AWS VPC 路由，以及名为 `hybrid-gateway`、由控制器管理的 `CiliumVTEPConfig`。

#### 基于 Lease 的领导者选举

领导者选举使用标准 Kubernetes Lease 资源：

```yaml
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: hybrid-gateway-leader
  namespace: eks-hybrid-nodes-gateway
spec:
  holderIdentity: "gateway-node-hostname_example-uuid"
  leaseDurationSeconds: 3
  acquireTime: "2026-06-28T10:00:00Z"
  renewTime: "2026-06-28T10:00:10Z"
  leaseTransitions: 3
```

此 Lease 是示例性观察结果，不是可直接应用的清单。持有者身份不一定是 Pod 名称；执行任何运维操作前，先找出对应的节点/Pod。以下二进制标志控制选举时间；chart 1.0.2 不提供 `leaderElection` values 对象：

| 参数 | 默认值 | 说明 |
|-----------|---------------|-------------|
| `--leader-election-lease-duration` | 3s | 选举 Lease 时长 |
| `--leader-election-renew-deadline` | 2s | 领导者续租期限 |
| `--leader-election-retry-period` | 1s | 选举重试间隔 |

#### 领导者的职责

领导者 Pod 负责：

1. **VPC 路由表管理**：在指定的 VPC 路由表中创建和更新路由，将 Hybrid Pod CIDR 指向领导者 EC2 实例的 ENI
2. **CiliumVTEPConfig 管理**：创建和更新 CiliumVTEPConfig 资源，使 Hybrid Nodes 的 VTEP 流量指向领导者 EC2 实例的 IP
3. **FDB/ARP/路由配置**：在本地 VXLAN 接口中为所有 Hybrid Nodes 配置条目
4. **监视节点**：与备用节点一样，监视 CiliumNode 对象并更新本地隧道条目。它不会因每个节点事件而创建/删除 AWS 路由。

#### 备用节点的职责

备用 Pod 会：

1. **维护 VXLAN 隧道**：保持其 `hybrid_vxlan0` 接口处于活动状态，并配置 FDB/ARP/路由条目
2. **不会配置 VPC 路由**：只有领导者会修改 VPC 路由表
3. **不会更新 CiliumVTEPConfig**：只有领导者会更新 VTEP 配置
4. **监视 Lease**：持续尝试获取 Lease，以便在领导者故障时接管

### VPC 路由表自动管理

取得领导权后，Gateway 会在每个已配置的路由表中，为已配置的聚合 `podCIDRs` 创建或替换路由。它先更新 AWS 路由，然后再更新 CiliumVTEPConfig。每个副本上的 CiliumNode 协调会独立维护各节点的本地隧道条目。

![CiliumNode 事件会更新每个副本的本地隧道条目。单独的领导者初始化流程会更新聚合 AWS 路由，然后更新 VTEP 端点；节点离开时不会逐节点删除 AWS 路由。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-1.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-1.html)

Gateway 使用 EC2 API 管理路由：

| API 调用 | 使用时机 | 用途 |
|----------|-----------|---------|
| `ec2:DescribeRouteTables` | 访问检查和领导者初始化 | 读取明确配置的路由表 |
| `ec2:CreateRoute` | 领导者初始化时，已配置的 CIDR 路由不存在 | 添加聚合 Pod CIDR 路由 |
| `ec2:ReplaceRoute` | 领导者初始化时，路由目标不一致 | 将已配置路由重定向到当前领导者的主 ENI |
| `ec2:DescribeInstances` | 启动、故障转移 | 查找 Gateway EC2 实例的 ENI ID |

Gateway 运行时不会调用 `DeleteRoute`。卸载 Helm 不会清理 AWS 路由。即使同一 CIDR 的现有路由由其他系统创建，也可能被替换：安装前应审查路由所有权以及切换/回滚计划。

这些约定已根据 [1.0.2 实现](https://github.com/aws/eks-hybrid-nodes-gateway/tree/v1.0.2/internal) 和 [AWS 运维指南](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-operations.html) 进行核对。API 读取、就绪状态或领导者指标本身都不能证明端到端转发正常。

### 组件交互摘要

下图展示了所有组件如何交互：

![云端 EC2 工作节点上的 Gateway 副本会监视 CiliumNode；领导者则配置聚合 AWS 路由和 CiliumVTEPConfig 端点。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-2.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-2.html)

---

## 前置条件

部署 EKS Hybrid Nodes Gateway 前，请确保满足以下所有前置条件。

### EKS 集群配置

| 要求 | 详情 |
|-------------|---------|
| **EKS 版本** | 当前受 EKS 和所选附加组件支持的版本 |
| **地址族** | IPv4；VPC、Service、远端节点和远端 Pod 网络不得重叠 |
| **Hybrid Nodes** | 至少配置一个 Hybrid Node 并将其加入集群 |
| **身份验证模式** | `API` 或 `API_AND_CONFIG_MAP` |
| **端点访问** | 仅公共或仅私有（不能同时选择“公共和私有”） |
| **远端 Pod 网络** | 在集群中为 Hybrid Nodes 配置 Pod CIDR |

### CNI 要求

Gateway 需要特定的 CNI 配置：

| 位置 | CNI | 版本 | VTEP 支持 |
|----------|-----|---------|--------------|
| **托管/自主管理云节点** | Amazon VPC CNI | 受支持的附加组件版本；配置 Hybrid ClusterIP SNAT 排除项 | 不需要 |
| **Auto Mode 云节点** | 内置网络 | 使用 Auto Mode 支持的配置 | 不需要 |
| **Hybrid Nodes** | AWS 维护版 Cilium | 满足 [CNI 配置](#cni-configuration) 中的分支最低版本要求 | 启用 VTEP，禁用 L7 proxy |

> 此 Gateway 实现需要 AWS Cilium VTEP 集成；它不是兼容 Calico 的控制器。如果 CNI/L7 要求不适用，请使用单独受支持的可路由 Pod 设计。[Hybrid 集群创建要求](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cluster-create.html)要求 Hybrid Nodes 使用 API/API_AND_CONFIG_MAP 身份验证、IPv4，以及仅公共或仅私有的端点连接模式。

### 网络连接

VPC 与本地环境之间必须已经建立私有连接：

| 连接类型 | 适用场景 | 备注 |
|-------------------|-------------|-------|
| **AWS Direct Connect** | 对低延迟一致性有要求的生产工作负载 | 专用连接；弹性和延迟取决于实际冗余设计 |
| **AWS Site-to-Site VPN** | 标准混合连接 | IPsec 连接；吞吐量取决于所选隧道产品、数据包组合和路由 |
| **Transit Gateway + VPN** | 多 VPC 环境 | 集中式 VPN 终止；支持 ECMP 以提高吞吐量 |
| **自定义 VPN（例如 WireGuard）** | 特殊需求 | 自主管理隧道；适用于关注 AWS VPN 限制的场景 |

> **注意**：Gateway 不会建立 VPC 与本地环境之间的基础连接。它是在现有连接上添加 VXLAN 覆盖网络，以支持 Pod 级路由。

### EC2 Gateway 实例

你至少需要在 VPC 中部署两个 EC2 实例来运行 Gateway Pod：

```yaml
# Recommended EC2 instance configuration for gateway nodes
Instance type: c6i.large (2 vCPU, 4 GiB RAM) or larger
AMI: Amazon Linux 2023 (EKS optimized)
Placement: Spread across at least 2 Availability Zones
EBS: 20 GiB gp3 (minimal storage needed)
```

Gateway 实例必须：

1. 是已注册的云端 EC2 节点；区分使用 AWS VPC CNI 的托管/自主管理节点与使用 Auto Mode 内置网络的节点
2. 具有相应的节点角色以及单独限定范围的 Gateway 工作负载角色（参见 [IAM 配置](#iam-configuration)）
3. 添加标签以供 Gateway Pod 调度（参见[安装](#installation-and-configuration)）

### 安全组配置

使用实际节点/Pod CIDR 和经过审查的端口。仅开放 UDP8472 并不能建立所有应用或控制平面路径。请分别审查以下流量：

| 流量 | 必须审查的内容 |
|---|---|
| Gateway 主 IP ↔ Hybrid Node IP | 双向外层 VXLAN UDP8472 |
| 云端工作负载 ↔ Hybrid Pod | 预期的内层应用协议/端口及其返回流量 |
| 节点 → Kubernetes API、AWS API/镜像仓库和 DNS | 实际端点/解析器、TCP443 和所需 DNS 路径 |
| 控制平面 → kubelet | 到指定节点的 TCP10250；与节点出站的 API443 流量分开审查 |
| Prometheus → Gateway | 将 TCP10080 限定到指定抓取源 |

分别考虑安全组、无状态 NACL 和本地防火墙。不要用从整个 VPC 开放入站流量的宽泛规则，来代替所需的应用流量规则。保护所有可能成为领导者的节点 IP，包括替换节点容量。

#### Terraform 安全组示例

在现有节点/网络 Terraform 堆栈中管理已批准的规则矩阵。仅包含 Gateway UDP 规则的配置片段不是完整的节点安全组。保留集群引导、DNS、API 和应用的要求，并检查最终 plan；不要创建不受限制的重复 SG，也不要认为添加 VXLAN 规则就能使其安全。

### 本地防火墙配置

使用可通过私有底层网络访问的 Gateway **私有节点 IP**，不要使用 Elastic IP。允许所有可能成为领导者或备用节点的节点通过 UDP8472 进行所需通信，并分别审查 Kubernetes API/kubelet、DNS 和应用流量。当 Auto Mode 或其他节点管理器替换 Gateway 实例时，应同步更新防火墙规则。本章和静态 SG 表都不能证明实际防火墙路径正常。

请检查指定主 ENI 上的源/目标检查设置。Auto Mode 使用 NodeClass 转发设置；托管/自主管理配置则负责执行所需的 ENI 修改。以下命令只读取当前值：

```bash
: "${AWS_REGION:?Set the reviewed Region}"
: "${GATEWAY_PRIMARY_ENI_ID:?Set the verified gateway primary ENI}"
aws ec2 describe-network-interface-attribute --region "$AWS_REGION" \
  --network-interface-id "$GATEWAY_PRIMARY_ENI_ID" --attribute sourceDestCheck
```

### MTU 注意事项

IPv4 VXLAN 通常会增加 50 字节开销，其中包括内层以太网头。应使用端到端的有效底层网络 MTU，而不是 EC2 接口的最大值。以下原始 MTU 数值仅供规划参考，不是实测路径结果，也不是适用于所有 DX/VPN 的设置：

| 组件 | 建议 MTU | 备注 |
|-----------|----------------|-------|
| Gateway EC2 实例 | 9001（巨型帧） | 大多数 VPC EC2 实例类型的默认值 |
| 本地 Hybrid Nodes | 1500 或更高 | 取决于网络基础设施 |
| VXLAN 接口（有效值） | 路径 MTU - 50 | 例如，路径 MTU 为 1500 时取 1450 |
| Direct Connect | 9001（巨型帧） | 仅在 DX 连接支持时使用 |
| VPN 隧道 | 1399-1500 | 因 VPN 配置而异 |

如果 VPC 与本地环境之间的网络路径使用标准 1500 MTU：

```
Effective Pod MTU calculation:
Physical MTU:        1500 bytes
VXLAN overhead:      - 50 bytes (outer IPv4 + outer UDP + VXLAN + inner Ethernet headers)
VPN overhead (IPsec): - 57-73 bytes (if applicable)
Effective Pod MTU:   ~1377-1450 bytes
```

可以为 Hybrid Nodes 上的 Cilium 配置适当的 MTU：

```yaml
# Cilium Helm values for hybrid nodes
mtu: 1400  # Illustrative only; replace using validated path MTU and chosen Cilium datapath.
```

---

## IAM 配置

### 所需 IAM 权限

将 Gateway 工作负载角色与 EC2 节点角色以及操作员的配置/清理权限分开。[AWS 入门指南](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-getting-started.html)建议使用 EKS Pod Identity。符合条件的托管/自主管理节点上必须有其 agent；Auto Mode 则内置 Pod Identity 支持。不要在已有安装上盲目创建重复附加组件。

Gateway 运行时使用的操作有 `ec2:DescribeRouteTables`、`ec2:DescribeInstances`、`ec2:CreateRoute` 和 `ec2:ReplaceRoute`。Describe 操作要求 `Resource: "*"`；应限制 Region。路由写入操作可以限定到确切的路由表 ARN，并使用 VPC 条件。删除已退役路由是操作员执行的操作，不是运行时权限。

### 限定范围的 IAM 策略（生产环境建议）

将以下内容保存为 `gateway-permissions.json`，并将账户、Region、VPC 和路由表 ID 替换为经过审查的清单中的值。这些只是示例标识符，本次审计不会创建这些资源。此策略不会限制角色在这些路由表中可以修改哪些目标 CIDR：应将其视为路由安全边界，并控制谁可以编辑 Gateway values 或使用其 ServiceAccount。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadGatewayRoutingMetadata",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeRouteTables",
        "ec2:DescribeInstances"
      ],
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "aws:RequestedRegion": "ap-northeast-2"
        }
      }
    },
    {
      "Sid": "ManageOnlyOwnedRouteTables",
      "Effect": "Allow",
      "Action": [
        "ec2:CreateRoute",
        "ec2:ReplaceRoute"
      ],
      "Resource": [
        "arn:aws:ec2:ap-northeast-2:111122223333:route-table/rtb-0abc123456789def0",
        "arn:aws:ec2:ap-northeast-2:111122223333:route-table/rtb-0def456789abc1230"
      ],
      "Condition": {
        "StringEquals": {
          "ec2:Vpc": "arn:aws:ec2:ap-northeast-2:111122223333:vpc/vpc-0123456789abcdef0"
        }
      }
    }
  ]
}
```

路由表 ARN 和 `ec2:Vpc` 范围限定遵循 [EC2 路由表策略示例](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ExamplePolicies_EC2.html)。Describe 请求成功并不能证明已获准执行 CreateRoute/ReplaceRoute。切换前，应在获准的环境中测试授权和路由所有权。

### Terraform IAM 配置

使用 Pod Identity 时，将此信任策略保存为 `gateway-trust.json`，并替换为确切的集群 ARN。必须保持启用会话标签，因为这些条件会绑定集群、命名空间和 ServiceAccount。除了 IAM 权限外，还要限制 Pod/ServiceAccount 创建权限以及 Pod Identity 关联管理权限。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "pods.eks.amazonaws.com"
      },
      "Action": [
        "sts:AssumeRole",
        "sts:TagSession"
      ],
      "Condition": {
        "StringEquals": {
          "aws:RequestTag/eks-cluster-arn": "arn:aws:eks:ap-northeast-2:111122223333:cluster/hybrid-production",
          "aws:RequestTag/kubernetes-namespace": "eks-hybrid-nodes-gateway",
          "aws:RequestTag/kubernetes-service-account": "eks-hybrid-nodes-gateway"
        }
      }
    }
  ]
}
```

[Pod Identity 信任策略](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-role.html)和[会话标签](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-abac.html)定义了这些条件。以下 HCL 是集成片段，不是完整的 provider/集群堆栈；每项资源应由 Terraform 或 CLI 路径管理，二者择一。

```hcl
# Fragment in the existing reviewed AWS provider/cluster stack.
# Declare and validate these variables; do not create duplicate CLI-managed resources.
resource "aws_iam_role" "gateway" {
  name               = var.gateway_role_name
  assume_role_policy = file("${path.module}/gateway-trust.json")
}
resource "aws_iam_role_policy" "gateway_routes" {
  name   = "GatewayOwnedRoutes"
  role   = aws_iam_role.gateway.id
  policy = file("${path.module}/gateway-permissions.json")
}
resource "aws_eks_pod_identity_association" "gateway" {
  cluster_name    = var.cluster_name
  namespace       = "eks-hybrid-nodes-gateway"
  service_account = "eks-hybrid-nodes-gateway"
  role_arn        = aws_iam_role.gateway.arn
}
```

### AWS CLI IAM 设置

请通过 IAM 所有者，使用经过审查的信任/权限 JSON 准备角色。关联中的 ServiceAccount 名称必须与渲染后的 chart 匹配；更改 Helm release/name 覆盖值可能会改变此名称。关联配置与 chart values 分开；chart 1.0.2 会忽略 `serviceAccount.annotations`。

```bash
: "${AWS_REGION:?Set the reviewed Region}"
: "${CLUSTER_NAME:?Set the reviewed cluster}"
: "${GATEWAY_ROLE_ARN:?Set the prepared, scoped Pod Identity role ARN}"
# Inspect existing associations; do not create a duplicate or replace another owner.
aws eks list-pod-identity-associations --region "$AWS_REGION" \
  --cluster-name "$CLUSTER_NAME" --namespace eks-hybrid-nodes-gateway \
  --service-account eks-hybrid-nodes-gateway
# Run only for the reviewed new association; keep session tags enabled:
aws eks create-pod-identity-association --region "$AWS_REGION" \
  --cluster-name "$CLUSTER_NAME" --namespace eks-hybrid-nodes-gateway \
  --service-account eks-hybrid-nodes-gateway --role-arn "$GATEWAY_ROLE_ARN" \
  --no-disable-session-tags
```

IRSA 仍是可选方案，但必须使用实际的 OIDC 信任策略，并通过经过审查的补丁/覆盖文件为渲染后的 ServiceAccount 添加注释；Helm 忽略的 value 无法建立 IRSA。避免将路由写入权限广泛授予所有节点工作负载。二进制程序用于查找节点身份的 EC2 元数据请求，与其 SDK 凭证链是两个独立问题；不要在未提供并验证所需节点身份输入的情况下盲目禁用元数据。

Auto Mode 转发使用 `NodeClass.spec.advancedNetworking.sourceDestCheck: DisabledPrimaryENI`。托管/自主管理节点引导流程必须使用单独限定范围的节点/操作员权限，在指定主 ENI 上禁用源/目标检查。上面的 Gateway 工作负载策略不包含 `ModifyNetworkInterfaceAttribute`，也不包含集群/角色/附加组件创建权限。

---

## 安装和配置

### 步骤 1：为 Gateway 节点添加标签

先配置符合条件的云端 EC2 节点。托管/自主管理节点使用 `autoMode.enabled=false`；Auto Mode 需要预先准备 NodeClass/NodePool，并设置 `autoMode.enabled=true`。只有在确认转发、安全组和 IAM 前置条件均满足后，才为节点添加标签。不要伪造由云服务提供商管理的实例类型或 AZ 标签。最好选择位于不同 AZ 的两个符合条件的节点。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${GW_NODE_A:?Set the first eligible gateway node}"
: "${GW_NODE_B:?Set the second eligible gateway node}"
kubectl --context "$KUBE_CONTEXT" get node "$GW_NODE_A" "$GW_NODE_B" \
  -L topology.kubernetes.io/zone,eks.amazonaws.com/compute-type
# Apply only after source/destination check, IAM and network prerequisites are met:
kubectl --context "$KUBE_CONTEXT" label node "$GW_NODE_A" "$GW_NODE_B"   hybrid-gateway-node=true
```

### 步骤 2：收集配置值

确认 AWS 账户、集群 VPC、远端 Pod CIDR、实际 Gateway ENI，以及受影响的子网/控制平面路由表。只选择由此路由设计负责的路由表；列出 VPC 中的所有路由表，并不意味着获准修改所有路由表。`remoteNetworkConfig` 直接位于 `cluster` 下，不在 `kubernetesNetworkConfig` 下。

```bash
: "${AWS_REGION:?Set the reviewed AWS Region}"
: "${CLUSTER_NAME:?Set the reviewed EKS cluster}"
: "${VPC_ID:?Set the cluster VPC ID}"
aws sts get-caller-identity --query Account --output text
aws eks describe-cluster --region "$AWS_REGION" --name "$CLUSTER_NAME" \
  --query 'cluster.{VpcId:resourcesVpcConfig.vpcId,RemotePodCIDRs:remoteNetworkConfig.remotePodNetworks[].cidrs[]}' \
  --output json
aws ec2 describe-vpcs --region "$AWS_REGION" --vpc-ids "$VPC_ID" \
  --query 'Vpcs[].CidrBlockAssociationSet[].{CIDR:CidrBlock,State:CidrBlockState.State}' \
  --output json
aws ec2 describe-route-tables --region "$AWS_REGION" \
  --filters "Name=vpc-id,Values=$VPC_ID" \
  --query 'RouteTables[].{ID:RouteTableId,Associations:Associations,Routes:Routes}' \
  --output json
```

### 步骤 3：使用 Helm 安装

安装前完成 CNI、节点和工作负载 IAM 步骤。领导者可能会立即替换已配置 CIDR 对应的现有路由。检查路由所有权、反向路由和回滚方案后，再使用以下 values 文件。此处的安装步骤已在本地检查；它们并不代表曾成功完成过实际安装。下文另行标明日期的实验观察和演示视频描述的是模拟环境，并不能验证你的部署。

### 完整 Helm Values 参考

已发布的 1.0.2 chart 要求 `podCIDRs` 和 `routeTableIDs` 使用 **CSV 字符串**，而不是 YAML 数组。请使用 values 文件，避免 Helm 对 `--set` 中的逗号/列表进行解析时改变它们的类型。

```yaml
# values.yaml: replace CIDRs/table IDs from the reviewed network inventory.
vpcCIDR: "10.0.0.0/16"
podCIDRs: "10.85.0.0/16"
routeTableIDs: "rtb-0abc123456789def0,rtb-0def456789abc1230"
replicas: 2
nodeLabel: hybrid-gateway-node
autoMode:
  enabled: false  # MNG/self-managed. Set true only for prepared Auto Mode nodes.
```

此 chart 还支持 `image.repository`、`image.tag`、`image.pullPolicy` 和命名辅助项。其模板**不会**接入 `replicaCount`、`nodeSelector`、`resources`、`affinity`、`topologySpreadConstraints`、`serviceAccount.annotations`、`leaderElection`、`logLevel`、`metrics`、`extraEnv` 或自定义卷 values。不要把 YAML 中接受了某个值误认为该设置已生效。应单独配置工作负载身份；如果其他设置需要使用维护中的 post-renderer，请明确审查生成的 Deployment 及其升级行为。

两种模式都会使用 host networking、NET_ADMIN、必需的主机反亲和性和首选的 AZ 反亲和性。此 chart 不会创建 Service、ServiceMonitor 或 PDB。Auto Mode 使用 maxSurge=1/maxUnavailable=0；其他节点使用 0/1。两种策略都不感知领导者，也不能保证转发不中断。由于主机反亲和性，Auto Mode 的 surge 需要另一个符合条件的节点。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
# Local rendering first; it does not prove API admission, IAM or network readiness.
helm template eks-hybrid-nodes-gateway \
  oci://public.ecr.aws/eks/eks-hybrid-nodes-gateway \
  --version 1.0.2 --namespace eks-hybrid-nodes-gateway \
  --values values.yaml > gateway-rendered.yaml
# Creates/changes cluster resources and can redirect existing VPC routes:
helm upgrade --install eks-hybrid-nodes-gateway \
  oci://public.ecr.aws/eks/eks-hybrid-nodes-gateway \
  --version 1.0.2 --namespace eks-hybrid-nodes-gateway --create-namespace \
  --kube-context "$KUBE_CONTEXT" --values values.yaml
```

### 步骤 4：验证安装

读取实际的 Lease 持有者、Gateway Pod 节点/IP、VTEP 端点/MAC 和路由 ENI，并验证它们指向同一个领导者。holderIdentity 可能是节点主机名加 UUID，因此不要直接将其传递给 `kubectl logs` 或 `kubectl delete pod`。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${AWS_REGION:?Set the reviewed AWS Region}"
: "${ROUTE_TABLE_ID:?Set one reviewed route table ID}"
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway \
  rollout status deployment/eks-hybrid-nodes-gateway --timeout=180s
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway get pods -o wide
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway   get lease hybrid-gateway-leader -o yaml
kubectl --context "$KUBE_CONTEXT" get ciliumvtepconfig hybrid-gateway -o yaml
aws ec2 describe-route-tables --region "$AWS_REGION" \
  --route-table-ids "$ROUTE_TABLE_ID" --query 'RouteTables[].Routes' --output json
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway logs \
  -l app.kubernetes.io/name=eks-hybrid-nodes-gateway --all-containers=true --tail=50
```

Pod 处于 Running 状态、就绪响应和领导者指标都不能证明转发成功。应从明确选定的云端和 Hybrid 工作负载测试双向通信、直接 Pod IP、带有 Hybrid 端点的 ClusterIP Service、实际 webhook 调用，以及返回流量。服务器必须确实在受测端口上侦听。日志应妥善保密，并在分享前对敏感工作负载数据进行去敏处理。

---

## CNI 配置

### 在 Hybrid Nodes 上配置 Cilium VTEP

使用 AWS 维护版 Cilium 构建。[Gateway CNI 前置条件](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-cni.html)指定的分支最低版本为 **1.17.13-1、1.18.8-1 或 1.19.2-1**；这些是功能最低要求，并不意味着建议降级或忽略分支支持状态。保留现有节点选择器、IPAM 范围和其他经过审查的发布配置。

必须更改为 `vtep.enabled=true` 和 **`l7Proxy=false`**。[运维](./08-operations.md)中的 Cilium Ingress/Gateway API L7 配置文件不能在同一 Cilium 安装中启用。这并不禁止普通 HTTP 应用使用路由路径。不要因为 VXLAN 就推断流量已加密，也不要仅仅因为某个无关示例提到了 WireGuard 就启用它；请验证具体受支持的数据平面/加密组合。

#### 验证 Hybrid Nodes 上的 Cilium VTEP

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${CILIUM_VERSION:?Choose an AWS-maintained Cilium version meeting the gateway minimum}"
# Apply to the existing reviewed Hybrid Cilium release during a maintenance window.
helm upgrade cilium oci://public.ecr.aws/eks/cilium/cilium \
  --version "$CILIUM_VERSION" --namespace kube-system \
  --kube-context "$KUBE_CONTEXT" --reuse-values \
  --set vtep.enabled=true --set l7Proxy=false
kubectl --context "$KUBE_CONTEXT" -n kube-system rollout restart daemonset/cilium
kubectl --context "$KUBE_CONTEXT" -n kube-system   rollout status daemonset/cilium --timeout=300s
kubectl --context "$KUBE_CONTEXT" -n kube-system get configmap cilium-config \
  -o jsonpath='{.data.enable-vtep}{"\n"}{.data.enable-l7-proxy}{"\n"}'
```

输出的两个 ConfigMap 值必须依次为 `true` 和 `false`。还应检查每个 Hybrid Node 上的 Cilium 健康状态，以及由控制器管理的 VTEP 对象。使用所选 Cilium 镜像中提供的 CLI，并先检查其帮助信息，再依赖特定的 `bpf vtep` 命令；DaemonSet 选择的单个 Pod 并不能代表所有节点。

### 配置云节点上的 VPC CNI

对于运行 AWS VPC CNI 的云节点，必须将 Hybrid Pod CIDR 从 **发往 Hybrid 端点的 ClusterIP 流量**的 SNAT 中排除。即使缺少此设置，直接 Pod IP 流量也可能正常，因此仅测试直接 IP 并不足够。保留其他排除项，并与附加组件配置的所有者协调此变更。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
# MNG/self-managed cloud nodes using the aws-node DaemonSet:
kubectl --context "$KUBE_CONTEXT" -n kube-system get daemonset aws-node
# Preserve existing exclusions; use the complete reviewed CSV union, not just a new CIDR.
: "${SNAT_EXCLUDE_CIDRS:?Set existing exclusions plus all Hybrid Pod CIDRs}"
kubectl --context "$KUBE_CONTEXT" -n kube-system set env daemonset/aws-node \
  AWS_VPC_K8S_CNI_EXCLUDE_SNAT_CIDRS="$SNAT_EXCLUDE_CIDRS"
```

Auto Mode 提供的是内置网络，而不是供配置的 `aws-node` DaemonSet。不要安装此 DaemonSet 配方，也不要用它替换 Auto Mode 的网络。应单独验证 Auto Mode 支持的 Hybrid Service 路径；在混合型集群中，将 aws-node 设置应用于实际由该组件管理的云节点。前缀委派/自定义网络是独立的设计选项，并非 Gateway 前置条件。

### CiliumVTEPConfig CRD 详情

控制器的 [1.0.2 upsert 代码](https://github.com/aws/eks-hybrid-nodes-gateway/blob/v1.0.2/internal/cilium/vtep.go)使用以下 API 结构。Gateway 拥有名为 `hybrid-gateway` 的对象；这并不意味着 Kubernetes 只允许集群中存在一个 CiliumVTEPConfig 对象。

```yaml
# Illustrative controller-owned observation; do not apply over the running controller.
apiVersion: cilium.io/v2
kind: CiliumVTEPConfig
metadata:
  name: hybrid-gateway
spec:
  endpoints:
  - name: vpc-gateway
    tunnelEndpoint: "10.0.1.5"
    cidr: "10.0.0.0/16"
    mac: "82:36:6c:89:e6:ad"  # Read the actual leader VXLAN MAC.
```

领导者切换时，它会更新 `tunnelEndpoint` 和 `mac`。每个端点只有一个 `cidr`；配置多个 VPC 前缀会产生多个条目。MAC 必须是实际领导者 VXLAN 接口的 MAC，而不能是任意的虚设常量。应观察 Cilium 收敛和应用恢复情况，不要假设存在普遍适用的 1–5 秒传播保证。这个旧范围未经验证，只是示意，并非实测结果。

---

## 流量路径模式

了解流量如何经过 Gateway，对于故障排查和容量规划至关重要。本节将追踪各种主要通信模式的数据包路径。历史图示使用单独的示例 Pod 地址范围 10.100.0.0/20；未核对所有实际 CIDR 前，不要将该地址规划与安装示例合并使用。

### 模式 1：VPC Pod 到 Hybrid Pod

这是最常见的模式：运行在 VPC 云节点上的 Pod 需要与运行在本地 Hybrid Node 上的 Pod 通信。

![VPC 数据包沿已配置的聚合路由到达领导者，然后通过 hybrid_vxlan0 上的逐节点本地路由到达 Hybrid Pod。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-3.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-3.html)

**数据包逐步流转过程：**

1. 云端 Pod (`10.0.64.15`) 向 Hybrid Pod (`10.100.0.42`) 发送数据包
2. 数据包进入 VPC 网络；VPC 路由表匹配已配置的聚合路由 `10.100.0.0/20 -> gateway ENI`
3. 数据包到达 Gateway EC2 实例的主 ENI
4. Gateway 的 Linux 路由表匹配路由：`10.100.0.0/24 via <hybrid-node-internal-ip> dev hybrid_vxlan0 onlink`
5. Gateway 使用 VXLAN 封装数据包（外层源地址：Gateway IP，外层目标地址：Hybrid Node IP，VNI：2，外层 UDP 目标端口：8472）
6. 封装后的数据包经 Direct Connect/VPN 穿过本地网络
7. Hybrid Node 上的 Cilium agent 在端口 8472 接收 UDP 数据包
8. Cilium 解封装 VXLAN 数据包，并将内层数据包交付给目标 Pod

### 模式 2：Hybrid Pod 到 VPC Pod

Hybrid Node 上的 Pod 需要访问 VPC 中的 Pod（或任意 IP）时，会使用此模式。

![Cilium 匹配端点 cidr，朝领导者的隧道端点封装数据包，Gateway 再将解封装后的数据包转发到 VPC。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-4.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-4.html)

**数据包逐步流转过程：**

1. Hybrid Pod (`10.100.0.42`) 向云端 Pod (`10.0.64.15`) 发送数据包
2. Hybrid Node 上的 Cilium agent 执行 BPF 查找，发现 `10.0.64.15` 与 VTEP 端点 `10.0.0.0/16` 的 `cidr` 匹配
3. Cilium 使用 VXLAN 封装数据包（外层目标地址：Gateway IP `10.0.1.100`，VNI：2，外层 UDP 目标端口：8472）
4. 封装后的数据包经 Direct Connect/VPN 穿过到 VPC
5. Gateway EC2 实例在端口 8472 接收 UDP 数据包
6. Gateway 解封装 VXLAN 数据包，取出内层数据包（目标地址：`10.0.64.15`）
7. 内层数据包经过 Gateway EC2 实例的 ENI 转发到 VPC
8. VPC 标准路由将数据包交付给云端 Pod

> 必须由节点配置所有者在实际 Gateway 主 ENI 上禁用源/目标检查。请参见上文关于 Auto Mode 与托管/自主管理节点的要求；仅查看路由并不能验证此设置。

### 模式 3：控制平面到 Hybrid Node 上的 Webhook

变更型或验证型 webhook 在 Hybrid Node 上运行时，EKS 控制平面需要能够访问它。

```text
Webhook invocation → resolved remote Pod endpoint
  → control-plane VPC network path / matching route table
  → gateway primary ENI → VXLAN → Hybrid node → webhook listener
  → verified reverse path for the response
```

已配置的远端 Pod 网络、控制平面子网路由、webhook Service/端点/TLS、安全规则和返回路径必须彼此一致。不要假设托管控制平面内部使用 kube-proxy/iptables 实现。可路由的原生 Pod 设计也可支持 Hybrid webhook；此能力并非 Gateway 独有。

### 模式 4：AWS 服务到 Hybrid Pod

| 路径 | 所需配置 |
|---|---|
| ALB/NLB IP 目标 | 通过预期的控制器注册符合条件的 Pod IP；验证 LB 子网路由、运行状况检查、应用端口、源身份和返回流量 |
| AMP 托管采集器 | 抓取器通过 VPC/远端 Pod 路由和开放的防火墙端口访问指标端点；Hybrid 附加组件指南还要求访问私有集群端点 |
| Prometheus remote_write | Prometheus/ADOT 收集器向 AMP 工作区的摄取端点推送样本；工作区本身不是入站抓取器 |
| CloudWatch/跟踪数据导出 | 经过适当配置的 agent/收集器将数据发送到服务端点；所需 IAM/API/DNS/出站路径与 Pod 入站路由彼此独立 |
| PrivateLink | 消费者端点 → 提供方服务/LB → 目标，具体取决于该服务的设计；通用 AWS 服务不会通过端点任意发起到 Hybrid Pod 的连接 |

[Hybrid 附加组件指南](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html)明确支持在满足这些端点和网络前置条件时使用 AMP 托管采集。应将该抓取器与自主管理的 remote_write 区分开来；安装 Gateway 本身不会自动启用任何一种方式。

#### 实测：Hybrid Pod 上的 ALB IP 目标（2026-10-18）

提供的运行记录描述了模拟环境中的观察结果（用 TGW 上的独立 VPC 模拟本地环境，Gateway 1.0.2、AWS Load Balancer Controller chart 3.6.0、内部 ALB）。这不是受支持的生产配置，相关数值也不是保证值。

本文档未附上与 20/20、54 秒、0/276 和 1/191 这些观察结果对应的原始请求日志和数据包捕获。应将其视为提供的实验记录中的示例，而不是可独立复现的验收证据。[38 项原生路由测试](12-connectivity-validation.md)是另一个独立实验，不能佐证这些 Gateway 测试结果。对于你自己的部署，应使用[网络配置](02-network-configuration.md)中的诊断方法，并从云端和 Hybrid 客户端测试正向和返回应用路径。保留带时间戳的客户端结果、源地址、目标运行状况以及路由/Lease 变更记录。

| 检查项 | 结果 |
|---|---|
| 目标注册 | LBC 将 Hybrid Pod IP（`172.17.0.202`、`172.17.0.48`）注册为 `ip` 目标。它们位于 VPC 之外，因此 `AvailabilityZone` 为 `all`；通过 Gateway 路径的运行状况检查成功 |
| 请求 | VPC 客户端 → 内部 ALB → VPC 路由 `172.17.0.0/16`（领导者 ENI）→ VXLAN → Hybrid Pod，20/20 |
| Pod 替换 | 负载下执行 rollout restart；目标在 54 秒内收敛到新 Pod IP，276 个请求中 0 个失败（preStop 15 秒，注销延迟 10 秒） |
| 领导者切换 | 负载下删除领导者 Pod；交接耗时 4 秒，191 个请求中 1 个失败（客户端未启用重试） |

更新 Pod IP 后的目标由 **AWS Load Balancer Controller** 更新，而不是 Gateway。Gateway 只提供到 VPC 外 Pod IP 的路径，因此 Pod CIDR 必须能从 VPC 路由到达。安装时，LBC 3.6.0 chart 的 `kind: List` 对象（IngressClassParams 和 IngressClass）未通过客户端 OpenAPI 验证，报错 `the server is currently unable to handle the request`；使用 `--disable-openapi-validation` 绕过了该问题。如果将运行状况检查间隔缩短到 5 秒，还必须将超时设置为低于 5 秒，否则目标组创建会失败。

### 模式 5：本地客户端到 Region Pod（反向方向）

本地客户端通过负载均衡器进入，并访问 Region（VPC）节点上的 Pod。此方向的默认路径是 VPC 自身的路由，而不是 Gateway。

| 路径 | 行为 | 实测（2026-10-18） |
|---|---|---|
| 本地 → 内部 ALB → VPC CNI Pod | 本地 DNS 将 ALB 名称解析为私有 IP（Route 53 Resolver 入站端点）；流量通过 DX/VPN/TGW 进入 VPC，再由 ALB 转发到 VPC CNI Pod IP。无需经过 Gateway | 20/20 |
| 本地 → 内部 ALB → Hybrid Pod | 在相同路径上增加一次经 Gateway 返回本地的绕行，私有连接需双向通过。此次模拟使用 TGW；生产环境中的 DX 或 VPN 路径必须单独评估其延迟和数据传输成本 | 20/20 |
| 本地 → Hybrid NodePort → VPC CNI Pod | 报告的实验路径使用节点 IP SNAT 和底层网络路由，不经过 Gateway (VTEP)。该行为取决于 Service 流量策略、kube-proxy/Cilium 数据平面和伪装配置。应检查实际源 IP 和返回路由；如果应用了节点 IP SNAT，Region 节点安全组必须允许来自远端节点 CIDR 的应用端口流量 | 失败（所报告的实验集群 SG 只允许来自远端节点 CIDR 的 443） |

[AWS Ingress 指南](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-ingress.html)建议：对于源自 Region 的流量，使用 ALB 和 Load Balancer Controller；对于源自本地的流量，使用本地 Ingress。由于 Gateway 要求 Cilium `l7Proxy=false`，同一安装中不能使用 Cilium Ingress 和 Gateway API；对于本地入站流量，可考虑使用 L4 `LoadBalancer` Service（Cilium LB IPAM/BGP），或使用现有硬件 LB 和 NodePort。

#### 演示视频：ALB IP 目标和反向路径

[![V3 演示视频：Hybrid Pod 上的 ALB IP 目标及来自本地环境的反向路径（无声，3 分 12 秒）](../.gitbook/assets/en-eks-hybrid-nodes-demo-v3-alb-reverse.jpg)](https://presentation.atomai.click/eks-hybrid-nodes-1h/media/v3-alb-reverse.mp4)

这段无声视频展示了在负载下对 Hybrid Pod 执行 rollout restart，使 ALB `ip` 目标切换到新的 Pod IP，然后测试从本地宿主机发起的三条路径。录制于 2026 年 10 月 18 日的模拟环境（通过 TGW 使用 EC2 主机模拟本地环境；不是受支持的生产配置）。在录制的运行中，rollout restart 后 50 秒仅新 Pod IP 保持健康，174 个请求中 0 个失败；从本地环境发起的 `/cloud` 返回 3/3，`/hybrid` 返回 3/3，NodePort 路径的 3 次尝试全部失败。上表中的 54 秒、276 个请求、4 秒和 1/191 数据来自同一天较早的一次测量（02:11 UTC）。完整演示请参见 [1 小时会话演示文稿](https://presentation.atomai.click/eks-hybrid-nodes-1h/index.html)。

### 模式 6：比较——使用 Gateway 与不使用 Gateway

原生/BGP/静态路由与此 Gateway 属于不同的路由数据平面，各自有其所有者。Gateway 增加了一跳主用-备用 VXLAN 转发，并自动管理聚合路由，但底层网络、CIDR、防火墙、IAM 和应用职责仍然存在。下文的比较和迁移部分将说明各自的边界；两种方案都不会自动保证 webhook/LB 可用性。

---

## 高可用性和故障转移

### 部署架构

建议在生产环境中部署 2 个 Gateway 副本，并将其分散到不同的可用区：

![领导者控制 AWS 路由和 VTEP 端点，而备用节点已在协调本地隧道状态；必须验证 AZ 放置情况。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-5.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-5.html)

### 故障转移顺序

领导者 Gateway Pod 无法使用时（节点故障、Pod 崩溃、网络分区），将按以下顺序进行故障转移：

![领导权切换后，先更新聚合 AWS 路由，再更新 VTEP 端点。选举设置不保证固定的恢复时长。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-6.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-6.html)

### 故障转移时间线

**历史示意，非实测证据**：原表没有可复现的测试跟踪记录。应将其数值视为背景信息，而不是 SLO。当前 AWS 指南估计约为 3–5 秒，而带标签的项目 README 给出了不同估计；必须测试实际路由/API/Cilium/应用收敛情况。领导者初始化时会先更新 VPC 路由，再更新 VTEP 对象，而非并行执行。节点、AZ 或控制平面发生故障时，这两个时间间隔都不能保证恢复。

| 阶段 | 时长 | 说明 |
|-------|----------|-------------|
| **检测** | 0-3s | 当前领导者续租失败；Lease 在 `leaseDuration` 后过期 |
| **选举** | 0-1s | 备用节点在下一个 `retryPeriod` 计时点获取 Lease |
| **路由更新** | 1-3s | 新领导者调用 `ec2:ReplaceRoute` 更新 VPC 路由 |
| **VTEP 更新** | 1-5s | 新领导者更新 `CiliumVTEPConfig`；Cilium agent 重新加载 BPF map |
| **总计** | **约 5-10s** | 端到端故障转移时间 |

故障转移期间：

- **VPC 到 Hybrid 的流量**：在 VPC 路由更新前会丢失（数据包会发往故障 Gateway 的 ENI）
- **Hybrid 到 VPC 的流量**：在 CiliumVTEPConfig 更新前会丢失（Cilium 仍会将流量发送到旧 Gateway IP）
- **Hybrid 内部以及节点/控制平面路径**：不经过 Gateway 的路径，只有在其自身底层网络、CNI、DNS 和依赖项保持健康时才可继续工作；共享 AZ/网络故障也可能影响这些路径。

#### 演示视频：Gateway 领导者故障转移

[![V1 演示视频：Gateway 领导者故障转移（无声，2 分 58 秒）](../.gitbook/assets/en-eks-hybrid-nodes-demo-v1-gateway-failover.jpg)](https://presentation.atomai.click/eks-hybrid-nodes-1h/media/v1-gateway-failover.mp4)

这段无声视频删除了领导者 Gateway Pod，并展示 Lease 交接、VPC 路由 ENI 切换以及 1 秒间隔的探测结果。这是 2026 年 10 月 18 日在模拟环境中录制的真实终端操作（通过 TGW 使用 EC2 主机模拟本地环境；不是受支持的生产配置）。录制的运行中，Lease 交接耗时 5 秒，60 次探测中有 2 次失败。视频结尾展示的此前三次运行（2026 年 10 月 15 日）交接耗时分别为 3 秒、5 秒和 5 秒，探测结果分别为 60 次中 1 次失败、60 次中 1 次失败和 45 次中 2 次失败。与 AWS 文档中约 3 至 5 秒的估计一样，这些都不是保证值。完整演示请参见 [1 小时会话演示文稿](https://presentation.atomai.click/eks-hybrid-nodes-1h/index.html)。

### 单个 Gateway 故障和多个数据中心

Gateway (1.0.2) 在每个集群中部署为一组，只有一个主用领导者。对于 `podCIDRs`（CSV）中的**每个 CIDR**，领导者都会在每个已配置路由表中创建一条路由；隧道条目则按 Hybrid `CiliumNode` 管理。只要每个 CIDR 都列在集群的 `remotePodNetworks` 和 Gateway 的 `podCIDRs` 中，一个 Gateway 就可以服务于具有不同 Pod CIDR 的多个数据中心（例如，DC A `10.85.0.0/16`、DC B `10.86.0.0/16`）。这些范围不必连续。

| 项目 | 详情 |
|---|---|
| CIDR 数量 | 最多 15 个远端 Pod 网络 CIDR（EKS 限制）。每个 CIDR 都会在每个路由表中增加一条路由，因此还需检查每个路由表的路由配额（默认 50） |
| 吞吐量 | 来自所有数据中心的 VPC↔Hybrid Pod 流量都会经过一个领导者。主用/备用不会横向扩展；应调整实例及其网络性能 |
| 防火墙 | 每个数据中心的 Hybrid Nodes 都必须能通过 UDP 8472 访问主用和备用节点 IP |
| 按数据中心拆分 | 文档未说明如何在一个集群中为每个数据中心分别运行 Gateway。1.0.2 中的 Lease（`hybrid-gateway-leader`）和 CiliumVTEPConfig（`hybrid-gateway`）名称固定，因此多个 release 可能会发生冲突（尚未验证） |

如果唯一的 Gateway Pod 故障，或两个副本都故障，那么所有数据中心与 VPC 之间的 Pod 流量都会同时中断。一个健康的领导者仍可转发流量，但没有备用节点时就没有 Gateway 冗余。运行时不会调用 `DeleteRoute`，因此 VPC 路由会继续指向故障 ENI，直到操作员或恢复的领导者更改它们。

| 中断的路径 | 仍可使用的路径（前提是其自身网络和 DNS 健康） |
|---|---|
| 双向 VPC Pod ↔ Hybrid Pod、Hybrid Pod 上的 webhook、Hybrid Pod 上的 ALB/NLB 目标、AMP 抓取器 → Hybrid 端点 | 控制平面 ↔ kubelet（节点 CIDR 路径）、单个数据中心内的 Hybrid 到 Hybrid 流量、经本地网络路由的数据中心间 Hybrid 流量、节点 IP 路径（NodePort、hostNetwork） |

因此，实际上需要在不同 AZ 中的符合条件节点上运行两个副本。如果同一个 Service 也有 VPC 中的 Pod，则目标组也会包含云端目标；Hybrid 目标在运行状况检查中被判定为不可用后，负载均衡器仍可通过云端目标响应（此组合未实测）。

### 多 AZ 部署建议

Chart 1.0.2 要求使用不同主机，但只优先选择不同 AZ。应选择/配置分布在不同 AZ 的符合条件节点，并检查实际放置情况；不要设置虚假的拓扑标签。旧示例中的 `affinity` 和 `topologySpreadConstraints` values 并未由此 chart 接入。如果需要严格的 AZ 约束，请维护经过审查的部署覆盖配置，并考虑 AZ/容量不可用时 Pod 可能处于 Pending 状态。

### Pod Disruption Budget

此可选 PDB 会通过驱逐 API 限制自愿驱逐。它不会阻止直接删除 Pod、Deployment 滚动更新或意外故障，也不会根据身份保留当前主用领导者：

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: eks-hybrid-nodes-gateway
  namespace: eks-hybrid-nodes-gateway
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: eks-hybrid-nodes-gateway
```

### Gateway 全部故障后的恢复

检查两个 Gateway Pod、符合条件的云节点、Lease、路由目标和 VTEP 状态。区分 Gateway 故障与更广泛的底层网络/API/Cilium 故障。节点 IP 与控制平面之间的现有连接属于另一条路径；不要假设所有工作负载仍能使用 DNS 或云端依赖项。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway get pods -o wide
kubectl --context "$KUBE_CONTEXT" get nodes -l hybrid-gateway-node=true -o wide
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway   get lease hybrid-gateway-leader -o yaml
kubectl --context "$KUBE_CONTEXT" get ciliumvtepconfig hybrid-gateway -o yaml
```

替换节点必须在添加标签前满足 IAM、主 ENI 转发、网络和 chart 放置要求。恢复领导权后，应重新检查 VPC 路由 ENI，并执行双向应用探测。就绪状态/领导者指标本身不是验收标准。破坏性故障转移演练应在获准的维护窗口内进行，并确认 Pod/节点身份、流量探测和恢复责任人；不要根据 holderIdentity 盲目推断要删除的 Pod。

---

## 运维

### 监控

#### 需要关注的关键指标

1.0.2 版本在端口 **10080** 上提供 `/metrics`，并在 8088 上提供 `/healthz` 和 `/readyz`。[带标签的指标定义](https://github.com/aws/eks-hybrid-nodes-gateway/blob/v1.0.2/internal/metrics/metrics.go)和[收集器](https://github.com/aws/eks-hybrid-nodes-gateway/blob/v1.0.2/internal/metrics/collector.go)定义了以下名称/类型：

| 指标 | 类型 | 解释 |
|---|---|---|
| `hybrid_gateway_leader_is_active` | Gauge | 此副本的领导者状态；不能证明路由配置成功 |
| `hybrid_gateway_hybrid_nodes_configured` | Gauge | 此副本本地已配置的节点数 |
| `hybrid_gateway_vxlan_tx_bytes_total`、`hybrid_gateway_vxlan_rx_bytes_total` | Counter | 内核接口字节计数器；应使用速率，并考虑计数器重置 |
| `hybrid_gateway_vxlan_tx_packets_total`、`hybrid_gateway_vxlan_rx_packets_total` | Counter | 数据包计数器，不代表应用成功 |
| `hybrid_gateway_vxlan_interface_up` | Gauge | 接口状态，不代表端到端可达性 |
| `hybrid_gateway_vxlan_fdb_entries`、`hybrid_gateway_vxlan_route_count` | Gauge | 本地观察到的表项数量 |
| `hybrid_gateway_aws_route_table_update_total`、`hybrid_gateway_aws_route_table_update_errors_total` | Counter | 路由操作成功/错误事件 |
| `hybrid_gateway_aws_route_table_update_duration_seconds`、`hybrid_gateway_leader_setup_duration_seconds` | Histogram | 时长观察值；若没有事件，就无法得出有用的延迟估计 |

代码将网络 `_total` 指标作为计数器发出，即使某些文字表格将它们标为 gauge 也是如此。`LeaderIsActive` 会在路由/VTEP 设置完成前设置，而且就绪状态不是应用探测。应结合抓取健康状况和 API 错误，调查领导者持续缺失/数量异常的情况；单个瞬时样本并不能证明发生了脑裂。

#### Prometheus ServiceMonitor

此 chart 不会创建 Service。以下独立示例会创建一个 Service，并将 ServiceMonitor 绑定到它的**命名 Service 端口**。Prometheus Operator/CRD、命名空间选择以及实际的 `serviceMonitorSelector` 必须已经配置。请将示例中的 `release` 标签替换为与该堆栈匹配的值。使用节点/网络控制限制对 host-network 指标端口的访问。

```yaml
apiVersion: v1
kind: Service
metadata:
  name: hybrid-gateway-metrics
  namespace: eks-hybrid-nodes-gateway
  labels:
    app.kubernetes.io/name: eks-hybrid-nodes-gateway
    app.kubernetes.io/instance: eks-hybrid-nodes-gateway
spec:
  selector:
    app.kubernetes.io/name: eks-hybrid-nodes-gateway
    app.kubernetes.io/instance: eks-hybrid-nodes-gateway
  ports:
  - name: metrics
    port: 10080
    targetPort: metrics
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: hybrid-gateway-metrics
  namespace: eks-hybrid-nodes-gateway
  labels:
    release: kube-prom  # Must match the existing Prometheus serviceMonitorSelector.
spec:
  namespaceSelector:
    matchNames: [eks-hybrid-nodes-gateway]
  selector:
    matchLabels:
      app.kubernetes.io/name: eks-hybrid-nodes-gateway
      app.kubernetes.io/instance: eks-hybrid-nodes-gateway
  endpoints:
  - port: metrics
    interval: 30s
    scrapeTimeout: 10s
    path: /metrics
```

#### Grafana 仪表板查询示例

```promql
# Expected steady-state leader count, scoped to this one Service scrape job.
sum(hybrid_gateway_leader_is_active{namespace="eks-hybrid-nodes-gateway",service="hybrid-gateway-metrics"})

# Per-target VXLAN TX/RX byte rates; do not sum duplicate scrape jobs.
rate(hybrid_gateway_vxlan_tx_bytes_total{namespace="eks-hybrid-nodes-gateway",service="hybrid-gateway-metrics"}[5m])
rate(hybrid_gateway_vxlan_rx_bytes_total{namespace="eks-hybrid-nodes-gateway",service="hybrid-gateway-metrics"}[5m])

# Failures in the observation window, not a cumulative nonzero counter alert.
increase(hybrid_gateway_aws_route_table_update_errors_total{namespace="eks-hybrid-nodes-gateway",service="hybrid-gateway-metrics"}[5m])

# Per-replica local configuration counts; summing leader and standby double-counts nodes.
hybrid_gateway_hybrid_nodes_configured{namespace="eks-hybrid-nodes-gateway",service="hybrid-gateway-metrics"}

# Target scrape health is separate from leader/traffic metrics.
up{namespace="eks-hybrid-nodes-gateway",service="hybrid-gateway-metrics"}
```

时序缺失时，需要设置目标缺失/抓取失败告警；对空时序求和并不会自动返回零。应根据实际部署确定告警窗口和预期节点数。流量下降可能表示应用空闲，而非故障；历史错误计数器在旧事件发生后也会继续保持非零。

#### CloudWatch 集成

EC2 `NetworkIn`/`NetworkOut` 是实例级计数器，并非仅针对 VXLAN 的 ENI 指标。要在 CloudWatch 中使用自定义 Gateway 指标，应先配置收集器，明确指定命名空间、维度、单位和累计计数器处理方式，然后验证发布的样本。`put-metric-alarm` 命令不会创建该指标，也不能证明流量故障。设计告警时应考虑导出器中断、空闲时段和计数器重置。

### 日志记录

私下收集有界日志，并将 API/权限失败保留为失败。标签选择器会选择两个副本，而不只是领导者。`holderIdentity` 不一定是 Pod 名称。1.0.2 中有用的日志消息包括 `Processing CiliumNode`、`Adding hybrid node to gateway`、`Remote VTEP added` 和 `Reconciling CiliumVTEPConfig`；对运行时从不执行的 AWS DeleteRoute 操作，不要臆测其日志措辞，而应查看实际结构化日志。

#### 启用调试日志

Chart 1.0.2 不会接入 `logLevel=debug`；该 Helm value 无法启用调试。请检查所选二进制文件支持的日志标志，并明确维护所需的任何部署覆盖。提高日志详细程度时，避免暴露凭证或工作负载有效载荷。

### 故障排查

#### 问题：Pod 无法通过 Gateway 通信

此收集脚本遇到 API/日志查询失败时会停止，不会把身份验证/传输错误标记为资源不存在。分享前应审查并对私有诊断文件去敏。

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${AWS_REGION:?Set the reviewed AWS Region}"
: "${ROUTE_TABLE_ID:?Set one reviewed route table ID}"
OUT_DIR=$(mktemp -d "${TMPDIR:-/tmp}/gateway-diagnose.XXXXXX")
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway get pods -o json > "$OUT_DIR/pods.json"
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway \
  get lease hybrid-gateway-leader -o json > "$OUT_DIR/lease.json"
kubectl --context "$KUBE_CONTEXT" get ciliumvtepconfig hybrid-gateway -o json > "$OUT_DIR/vtep.json"
kubectl --context "$KUBE_CONTEXT" get ciliumnodes -o json > "$OUT_DIR/ciliumnodes.json"
aws ec2 describe-route-tables --region "$AWS_REGION" \
  --route-table-ids "$ROUTE_TABLE_ID" --output json > "$OUT_DIR/routes.json"
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway logs \
  -l app.kubernetes.io/name=eks-hybrid-nodes-gateway \
  --all-containers=true --prefix=true --tail=100 > "$OUT_DIR/gateway.log"
printf 'Private diagnostic files: %s\n' "$OUT_DIR"
```

比较实际领导者的 Pod 节点/IP、VTEP IP/MAC、主 ENI 路由和 CiliumNode CIDR。检查完整的返回路径，并确认 VTEP=true/L7=false 配置。不要因为 map 缺失就盲目重启 Cilium；应先检查版本、配置和协调错误。

#### 问题：安全组配置错误

UDP 没有连接握手。`nc -uz` 报告成功并不能证明 VXLAN 流量已到达或已解封装。请使用有界且获准的数据包捕获/计数器，检查安全组、无状态 NACL、本地防火墙以及底层网络的双向流量。在物理接口上使用捕获过滤器会看到外层 UDP8472；在 `hybrid_vxlan0` 上捕获则会看到内层流量，因此在该接口上过滤外层 UDP8472 可能会漏掉正在诊断的流量。

#### 问题：缺少 VPC 路由

确认已配置的路由表 ID、确切 Pod 前缀、Gateway 主 ENI 和工作负载 IAM 身份。操作员运行的 `sts get-caller-identity` 并不能证明 Gateway SDK 使用的是哪个角色。DryRun 测试会分别返回 `DryRunOperation`/`UnauthorizedOperation`，并且必须使用预期的主体/参数；它并不等于成功修改路由。应检查实际主 ENI 上的源/目标检查，而不是仅检查假定的节点属性。

#### 问题：领导者频繁切换

检查指定 Lease、API 延迟/可达性、Gateway 节点健康状况和资源压力。领导权丢失并不能证明另一个副本已经完成路由配置。就绪处理程序只执行本地布尔值检查。对 API 服务器执行未通过身份验证的 wget 可能因 TLS/身份验证问题失败，不能据此认定网络已断开。

#### 问题：MTU 问题

使用实际包含 iproute2/iputils 的诊断镜像/环境。BusyBox ping 并不一定支持 iputils 的 `-M do` 选项。应限制数据包数量和超时时间，明确选择两个端点，并记住在封装前，IPv4 ICMP 载荷还需要 28 字节的 IP/ICMP 头部空间。ICMP 回复被阻止不能作为 MTU 测量的确凿证据。端到端最小底层网络 MTU（包括 VPN/DX 封装）的重要性高于仅从 EC2 NIC MTU 中减去 50。

#### 故障排查决策树

1. 确认两个控制平面对象以及实际云端/Hybrid 节点身份；保留 API 错误信息。
2. 分别验证聚合路由的所有权/目标，以及逐节点本地 FDB/邻居/路由。
3. 验证外层 UDP 可达性，并检查主 ENI 上的源/目标检查。
4. 验证 AWS Cilium 版本、VTEP/L7 设置以及当前 VTEP 端点。
5. 分别测试直接 Pod IP 和 ClusterIP，然后测试真实的 webhook/LB 路径。
6. 使用有界诊断手段调查 MTU、丢包、应用侦听器/TLS 和返回路由。

### 扩缩容

#### 添加更多 Hybrid Nodes

每个 Gateway 副本都会将带标签的 CiliumNode 对象协调为本地隧道条目。领导者取得领导权时会管理已配置的聚合 Pod CIDR 路由；它不会为每个新节点添加 AWS 路由。请验证新节点地址/CIDR，以及两个副本上的本地计数。节点数量增加本身不能决定吞吐量；额外副本提供的是备用容量，而不是主动-主动负载分配。

#### Gateway 实例规格

应根据峰值字节速率、每秒数据包数、并发连接/隧道数、CPU、内存和故障余量选择规格。任何时刻只有一个副本会转发 Gateway 管理的流量。

**历史规格示意**：下表保留了原始估计，并非经过测试的节点数量限制或验证过的吞吐量。请检查当前 EC2 规格；尤其是其中 c6in.2xlarge 的 50 Gbps 条目，并非经过验证的持续性能规格。

| 实例类型 | vCPU | 内存 | 网络带宽 | 建议用途 |
|---------------|------|--------|-------------------|-----------------|
| c6i.large | 2 | 4 GiB | 最高 12.5 Gbps | 开发/测试，< 10 个 Hybrid Node |
| c6i.xlarge | 4 | 8 GiB | 最高 12.5 Gbps | 小型生产环境，10-50 个节点 |
| c6i.2xlarge | 8 | 16 GiB | 最高 12.5 Gbps | 中型生产环境，50-100 个节点 |
| c6i.4xlarge | 16 | 32 GiB | 最高 12.5 Gbps | 大型生产环境，100 个以上节点 |
| c6in.2xlarge | 8 | 16 GiB | 最高 50 Gbps | 高吞吐量工作负载 |
| c6in.4xlarge | 16 | 32 GiB | 最高 50 Gbps | 极高吞吐量 |

> 此表不构成容量保证。VXLAN 处理会消耗 CPU 和内存，EC2 突发/基准带宽、PPS 和流量路径限制也仍然适用。应针对实际实例和数据包组合进行验证，不要仅根据标称网络带宽上限进行选择。

#### Gateway 容量规划

以下原始计算保留为**未经测量的规划示例**。其中 800 Mbps 的计算使用十进制 KB/MB，并假设每个请求在每个方向上均为 10 KB。如果 10 KB 已经包含请求和响应，再乘以 2 就会重复计算。数据包大小、标头、峰值并发数和重试需要单独计算。此示例不能证明指定实例有足够的持续余量：

```
Throughput estimation:
======================
Number of hybrid Pods with cross-boundary traffic:   100
Average request/response size:                        10 KB
Average requests per second per Pod:                  50
VXLAN overhead per packet:                            ~3% (50 bytes / ~1500 bytes)

Required throughput:
  100 Pods × 50 req/s × 10 KB × 2 (bidirectional) = ~100 MB/s = ~800 Mbps

Recommendation: c6i.xlarge (12.5 Gbps) with comfortable headroom
```

### 升级 Gateway

应审查实际发布版本及其 chart/应用约定。本次审计验证了 1.0.2；此前的 1.1.0 命令未经验证，只是一个示例，并未实际执行升级。私下备份自有 values/清单和路由清单，检查 Helm 历史，并选择确切的回滚版本；不要假设版本 1 适合回滚。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${GATEWAY_VERSION:?Set an existing, reviewed release version}"
helm history eks-hybrid-nodes-gateway -n eks-hybrid-nodes-gateway   --kube-context "$KUBE_CONTEXT"
# OCI charts are inspected/pulled by an explicit version, not helm search repo.
helm show chart oci://public.ecr.aws/eks/eks-hybrid-nodes-gateway   --version "$GATEWAY_VERSION"
helm template eks-hybrid-nodes-gateway \
  oci://public.ecr.aws/eks/eks-hybrid-nodes-gateway \
  --version "$GATEWAY_VERSION" --namespace eks-hybrid-nodes-gateway \
  --values values.yaml > gateway-upgrade-rendered.yaml
# Run only after reviewing the rendered diff, IAM, routes and rollback plan:
helm upgrade eks-hybrid-nodes-gateway \
  oci://public.ecr.aws/eks/eks-hybrid-nodes-gateway \
  --version "$GATEWAY_VERSION" --namespace eks-hybrid-nodes-gateway \
  --kube-context "$KUBE_CONTEXT" --values values.yaml
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway \
  rollout status deployment/eks-hybrid-nodes-gateway --timeout=300s
```

Deployment 滚动更新并不感知领导者：不能保证先替换备用节点。Chart 1.0.2 不会接入自定义 `strategy` value。主机反亲和性/容量、Lease 变更以及路由/VTEP 收敛都可能中断流量。历史上的 5–10 秒和 40–55 秒示例不是升级 SLO。Helm 回滚还要求 CRD/配置兼容，并且需要验证应用/路由；它不会自动恢复所有外部 AWS 路由。

### 清理

**卸载 Helm 会将 AWS 路由留在原处**。安装前和移除前记录路由表、CIDR、先前目标和当前 Gateway ENI。先迁移/排空依赖 Gateway 的流量。更改由控制器拥有的 VTEP 对象前，先停止控制器，以免它重新创建该对象。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${AWS_REGION:?Set the reviewed AWS Region}"
: "${ROUTE_TABLE_ID:?Set one route table whose ownership was confirmed}"
# Snapshot/read current targets before deciding which routes to restore or delete.
aws ec2 describe-route-tables --region "$AWS_REGION"   --route-table-ids "$ROUTE_TABLE_ID" --output json
kubectl --context "$KUBE_CONTEXT" get ciliumvtepconfig hybrid-gateway -o yaml
# Disruptive: retire/migrate traffic and record the current leader/ENI before running.
helm uninstall eks-hybrid-nodes-gateway -n eks-hybrid-nodes-gateway   --kube-context "$KUBE_CONTEXT" --wait --timeout=180s
```

Gateway Pod 全部移除后，按照迁移计划恢复先前的路由目标；只有当路由表/CIDR/当前目标与退役计划及所有权相符时，才删除路由。绝不要盲目删除所有已配置的 CIDR：其他所有者可能已经更改了目标。每次获准的变更后都要重新查询 AWS 状态，并区分访问/传输错误与资源不存在。

确认不再有任何使用者/控制器拥有 `ciliumvtepconfig/hybrid-gateway` 后，再将其移除。通过记录在案的基础设施所有者，移除此 release 的 Pod Identity 关联/角色、指标资源和专用容量；Helm release 已卸载并不能证明这些计费资源已被删除。只有在命名空间或节点标签由此 release 独占，且其中没有其他无关工作负载时，才能将其删除。验证应用路径、路由、关联和容量的最终状态。

---

## 比较：使用 Gateway 与不使用 Gateway

### 功能比较

| 关注点 | 不使用此 Gateway 的可路由 Pod | Hybrid Nodes Gateway |
|---|---|---|
| 路由 | BGP/静态路由或其他由指定所有者管理的自动化路径 | 聚合 VPC 路由，加上 Cilium VTEP/本地隧道协调 |
| 设置 | 底层网络/路由器/CNI/地址规划 | 同样需要规划底层网络，另需符合条件的 Gateway 节点、IAM、AWS Cilium VTEP/L7 配置和路由所有权 |
| Webhook 和 ALB/NLB IP 目标 | 在路由、远端 Pod 网络、返回路径和安全规则均有效时可以使用 | 同样需要这些应用/控制平面前置条件；仅安装 Helm 并不能建立这些条件 |
| CNI | 选择受支持的可路由 Pod 设计 | 需要 AWS 维护版 Cilium VTEP 集成，并禁用 L7 proxy |
| 容量 | 实际路由器/链路/CNI/主机限制 | 一个主用 Gateway 的容量以及所有底层链路/路径限制 |
| 高可用性 | 由所有者管理的网络/收敛设计 | 基于 Lease 的主用-备用机制和路由/VTEP 收敛；可能发生临时中断 |
| 成本 | 集群/Hybrid Nodes、连接、基础设施和运维成本 | 上述成本，加上 Gateway EC2/存储、Gateway 节点使用 Auto Mode 时的 Auto Mode 费用，以及可能增加的跨 AZ 流量 |
| 移除 | 协调自有路由/资源 | Helm 不会删除外部 AWS 路由、IAM 关联或专用容量 |

### 何时使用 Gateway

如果其 AWS Cilium/VTEP 配置和主用-备用转发路径适合工作负载，并且可以简化 Pod 路由所有权，则可使用它。它不会免除网络团队对私有节点可达性、MTU、CIDR、安全规则和故障恢复的责任。现有原生路由、不兼容的 CNI/L7 要求或不同的容量/故障域需求，都可能更适合其他设计。任何一种方案都没有普遍适用的延迟、可用性或成本优势。

### 性能特征

**以下原始估算只是未经测量的示意，并非当前基准测试结果**。原生路由也有处理/排队延迟；VXLAN 开销则取决于数据包大小、CPU、链路限制和卸载行为。即使使用巨型帧，多一跳仍可能产生影响。

| 指标 | 原始原生/BGP 示意 | 原始 VXLAN 示意 |
|---|---|---|
| 延迟开销 | 约 0 ms | 约 0.1–0.5 ms |
| 吞吐量 | 完整 DX/VPN 带宽 | min(Gateway 实例带宽，DX/VPN 带宽) |
| 数据包开销 | 此覆盖网络为 0 字节 | IPv4 VXLAN 约 50 字节 |
| 抖动 | 取决于 DX/VPN | DX/VPN 加 VXLAN 处理 |
| PPS | 受网络限制 | 可能受 Gateway CPU 限制 |

上述吞吐量表达式未考虑突发/基准性能、PPS、CPU 和应用限制；不要将其视为保证值。此前的 5–10 秒故障转移估计以及“复杂度低/只需安装一次”的说法，同样需要结合上述运维限定条件来理解。

### 从手动路由迁移到 Gateway

1. 私下记录确切的路由表/CIDR/当前目标所有权，以及现有 BGP/静态路由/NAT/CNI 状态。制定回滚方案，并验证底层网络、防火墙和地址范围不重叠。
2. 准备符合条件的 Gateway 节点、工作负载 IAM，以及经过审查的 AWS Cilium VTEP/L7 配置。CNI 变更本身就可能中断流量。
3. 将控制器安装视为**会更改路由的切换操作**：其领导者可能会替换同一 CIDR 的现有路由。不要假设 CreateRoute 会直接失败并保留旧目标。
4. 验证云端/Hybrid 直接 IP、ClusterIP、实际 webhook/LB 流量以及双向返回路径。与其他路由控制器协调，避免它们不断互相覆盖。
5. 仅退役已确认所有权的过时资源。Gateway 已经复用相同路由表/CIDR 后，不要删除所有手动/BGP 路由。

回滚时需要停止 Gateway 控制器、恢复记录在案的先前目标和兼容的 Cilium/网络配置，并重新验证流量。仅执行 Helm 回滚/卸载不会撤销外部路由变更。更具体的路由属于有意的路由设计，会产生最长前缀匹配效果，并不是通用的冲突规避方法。

---

## 最佳实践

### 安全

#### 最小权限 IAM

使用上述四个运行时操作和精确限定范围的自有路由表策略；将 DeleteRoute 权限保留给获准的清理负责人。控制对 Gateway values、ServiceAccount、节点标签和 Pod Identity 关联的访问。即使容器未标记为 `privileged: true`，host-network NET_ADMIN 仍属于特权基础设施访问权限。

#### 安全组最佳实践

使用实际的 Hybrid Node 私有 CIDR、预期应用端口以及特定 API/DNS/指标路径。NACL 是无状态的：单条允许入站 UDP8472 的规则并不能构成有效的双向策略。审查替换节点地址和所有必需的返回流量。

#### 网络分段

Gateway 使用 host networking。普通 Pod NetworkPolicy 对 hostNetwork 流量的处理取决于具体实现；它不能取代节点/ENI/防火墙控制。对实际工作负载端点应用受支持的 L3/L4 策略，并验证 NAT/封装后的源身份。CIDR 选择器不能标识 Kubernetes 命名空间。Cilium L7 规则与此 Gateway 所要求的 `l7Proxy=false` 配置不兼容。

### 性能

#### Gateway 实例规格

应根据持续带宽/突发额度、PPS、数据包大小、CPU/内存和故障余量选择实例。原始的“超过 60% 就升级、低于 20% 就降配、超过 25 Gbps 时选择 c6in/最高可达 100 Gbps”规则未经测量，只是经验法则，并非容量保证或当前实例系列规格。AWS 当前的 Gateway 运维表将 c6in.2xlarge 列为**最高 40 Gbps**；较早的 50 Gbps 规格仅作为未经验证的历史数据保留。

EC2 NetworkIn/NetworkOut 在某个时间间隔内的 Sum 给出字节数；除以时间间隔即可得到字节/秒。这些实例指标包含其他流量，不能单独用于测量 VXLAN/应用吞吐量。不要将 Average/Maximum 数据点视为持续比特率保证。

#### 延迟监控

准备已获准且现有、已安装 curl 的客户端工作负载；不要在启动探测时安装软件包，也不要假设 `compute-type=ec2` 会选择云端节点。目标必须确实在侦听。应在每个明确选定的位置运行此有界检查：先测试直接 Pod IP，再单独测试 ClusterIP/真实应用端点。`time_total` 包含 DNS、连接/TLS 和服务器处理时间，并非单独的网络 RTT 或开销基准测试。

```bash
#!/usr/bin/env bash
set -euo pipefail
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${PROBE_NAMESPACE:?Set the approved probe namespace}"
: "${PROBE_CLIENT_POD:?Set an existing client Pod with curl installed}"
: "${PROBE_URL:?Set the actual listening application URL}"
# Select and inspect the client node first; run separately from cloud and Hybrid clients.
kubectl --context "$KUBE_CONTEXT" -n "$PROBE_NAMESPACE" get pod "$PROBE_CLIENT_POD" -o wide
for attempt in 1 2 3; do
  kubectl --context "$KUBE_CONTEXT" -n "$PROBE_NAMESPACE" exec "$PROBE_CLIENT_POD" -- \
  curl --fail --show-error --silent --connect-timeout 3 --max-time 10 \
  --output /dev/null --write-out 'http_code=%{http_code} total_seconds=%{time_total}\n' \
  "$PROBE_URL"
done
```

### 成本

#### Gateway 成本

Gateway 软件本身不收费。除了常规的集群/Hybrid Nodes 成本，还要计算 EC2、存储、Auto Mode 管理费用（仅适用于运行在 Auto Mode 上的 Gateway 节点）、跨 AZ 数据传输、私有连接和可观测性成本。“位于同一个 VPC 内”并不意味着跨 AZ 数据传输免费。通过其他 AZ 路由可能产生额外流量费用。虽然 Gateway 节点可分布在多个 AZ，但任何时候只有一个主用领导者，因此来自其他 AZ 的 Pod、ALB 或抓取器的 Hybrid 流量都会跨入领导者所在 AZ（[AWS 运维指南](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-operations.html)）。对于高流量场景，应将 Gateway 与使用 Cilium BGP 或静态路由的其他可路由 Pod CIDR 设计进行比较。Gateway 管理已配置的 Pod CIDR 路由和 Cilium VTEP 配置；它不会按应用、webhook 或流量量选择路径。不要让原生路由和 Gateway 自动化同时管理同一目标路由。组合设计需要明确划分路由所有权，并验证正向和返回路径；两种设计都不能保证流量从客户端 Pod 所在 AZ 出口。

**历史估算，并非当前报价或实测节省金额**：以下原始价格/折扣没有可恢复的验证来源。此处保留以供参考；作出承诺前，请根据实际使用量和 [EKS 定价页面](https://aws.amazon.com/eks/pricing/)、EC2 条款及数据传输路径，重新生成注明日期的区域估算。

| 组件 | 原始未验证月度估算（us-west-2） | 备注 |
|-----------|-------------------------|-------|
| 2x c6i.large（Gateway 实例） | 约 $124（每台 $0.085/小时） | 按需定价 |
| 2x c6i.large（1 年预留） | 约 $78 | 无预付 RI |
| 2x c6i.large（1 年 Savings Plan） | 约 $81 | Compute Savings Plan |
| EBS（20 GiB gp3 x 2） | 约 $3.20 | 最小存储 |
| 数据传输（原始假设） | $0 | 不能作为普遍规则；可能产生跨 AZ 费用 |
| **总计（按需）** | **约 $127/月** | 适用于 2 台 Gateway 实例 |

#### 成本优化提示

应根据测量结果以及备用/故障需求调整规格。评估承诺折扣时，应根据稳定的使用量和实际条款进行评估，不要假设固定节省比例。根据明确的中断预算选择容量类型；不能因为有两个副本就推断 Spot 一定安全，也不能假设所有 Gateway 部署对中断的容忍度相同。

### 与现有 Hybrid Nodes 功能集成

| 功能 | 必须明确的边界 |
|---|---|
| GPU 工作负载 | 网络可达性与驱动程序、设备插件和 GPU 工作负载支持是不同的问题 |
| 放置 | 为符合条件的节点添加标签/污点；选择器不会配置容量 |
| 受限网络 | 提供所需的私有/API/镜像仓库/DNS 路径；Hybrid Nodes 并未与 AWS/控制平面依赖完全断开 |
| SSM / IAM Roles Anywhere | Hybrid Node 凭证与云端 Gateway 的工作负载角色相互独立 |
| nodeadm 生命周期 | 加入节点与协调 Gateway 隧道是不同的职责 |
| 网络策略 | 验证受支持的 L3/L4 行为和 host-network 例外；不提供通用 L7 支持 |
| Service 和 webhook | 验证 ClusterIP SNAT、路由、端点可达性和实际请求路径 |
| DNS | 混合节点类型需要适当的 DNS 配置；安装 Gateway 不会建立 DNS 可用性 |

每个 Gateway 部署都属于一个 EKS 集群。访问其他 VPC 需要单独受支持的路由/安全/地址设计；不要推断单个 Helm release 会创建多集群或 Transit Gateway 路由。配置的 VPC 前缀决定 VTEP 匹配范围，而不是自动的 Internet 默认路由。即使 Gateway 不创建底层连接，现有 DX/VPN 设置也可能需要调整 MTU、路由和防火墙。

---

## 参考资料

### AWS 文档

- [EKS Hybrid Nodes 概述](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-overview.html)
- [EKS Hybrid Nodes 网络](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-networking.html)
- [EKS Hybrid Nodes CNI 配置](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html)
- [EKS Hybrid Nodes 故障排查](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-troubleshooting.html)
- [VPC 路由表](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Route_Tables.html)
- [Gateway CNI 要求](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-cni.html)

### 开源项目

- [EKS Hybrid Nodes Gateway GitHub 仓库](https://github.com/aws/eks-hybrid-nodes-gateway)
- [Cilium VTEP 文档](https://docs.cilium.io/en/stable/network/vtep/)
- [Linux VXLAN 文档](https://www.kernel.org/doc/html/latest/networking/vxlan.html)

### 相关内部文档

- [前置条件和系统要求](./01-prerequisites.md)
- [网络配置](./02-network-configuration.md)
- [节点引导](./04-node-bootstrap.md)
- [运维和维护](./08-operations.md)
- [裸金属 OS 设置](./09-bare-metal-os-setup.md)
- [Cilium 深入解析](../networking/cilium/README.md)
- [VPC CNI](../networking/01-vpc-cni.md)

---

< [上一页：裸金属 OS 设置](./09-bare-metal-os-setup.md) | [目录](./README.md) >
