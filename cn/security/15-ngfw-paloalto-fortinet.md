# AWS/EKS 上 Palo Alto 和 Fortinet NGFW 的设计与运维

> **审查依据**：VM-Series/FortiGate-VM AWS GWLB 集成指南和厂商安全公告。请根据选定的受支持分支和部署模式审查示例。
> **最后更新**：2026 年 12 月 16 日

NGFW 会对经过的会话应用已配置的策略。添加一台设备并不意味着所有 VPC 或 Pod 流量都会经过检查。本章比较集成要求、管理、TLS、会话和容量，然后衔接到 [GWLB 路径验证](./16-gwlb-geneve-inspection.md)。

## 1. 选择部署模型

| 模型 | 结构 | PoC 证据 |
|---|---|---|
| 分布式检查 | 工作负载 VPC 中的路径和设备 | 本地路径、AZ 隔离，以及整个设备集群中的策略一致性 |
| 集中式检查 | 通过 TGW/检查 VPC 转发选定的多 VPC 流量 | 对称性、TGW 设备模式、NAT 和例外情况 |
| GWLB 插入 | GWLBE 将流量交付给兼容 GENEVE 的设备集群 | 封装、运行状况、流重新分配和设备策略 |
| 厂商托管服务 | 受支持的托管 NGFW 部署 | 产品专属路由、策略、日志记录和账户责任 |

集中式检查仅覆盖路由到 TGW 的流量。请单独验证 VPC 本地、节点本地及其他连接。没有设备时，GWLB 端点和 TGW 设备模式都无法提供检查能力。[S24] [S29] [S30]

VM-Series 与 Palo Alto Cloud NGFW 不同；FortiGate-VM 与 FortiWeb 不同。请根据实际产品核对支持范围、功能和安全公告。CVE-2026-0322 中对 Cloud NGFW 的排除仅适用于该公告。[S03]

### 2026 年 12 月更新：可供比较的 AWS Network Firewall 选项

通常会将厂商 PoC 与 AWS Network Firewall 进行比较。2026 年末的几项变化会影响这一比较，因此请记录基线实际采用了哪些变化。

| 变化 | AWS 的说明 | 比较说明 |
|---|---|---|
| [新一代防火墙 (NGFW) 策略][S79]（11 月 10 日） | `FirewallPolicyV2` 策略包含一个用于访问控制的**防火墙引擎**，以及一个用于托管或自定义 IPS 规则组的 **IPS 引擎**，二者各有自己的容量。嵌入式规则组按需占用容量；所有规则均为有状态规则。现有（Classic）策略继续有效，每个防火墙只能使用其中一种策略类型。适用于所有商业区域和 AWS GovCloud（美国）区域，不额外收费。[S79] [S80] | 将设备上的区域策略或安全策略加威胁配置文件，与防火墙和 IPS 部分进行比较，而不要只与单一的 Classic 规则列表比较。 |
| [主动威胁防御中的智能体式攻击框架][S81]（12 月 14 日） | 主动威胁防御托管规则组（`AttackInfrastructure`）现在包含智能体式攻击框架基础设施的指标，由 AWS 更新。在新一代策略中，它是 IPS 部分中的 IPS 类型托管规则组，因此适用 `ActionOrder` 变体。凡是运行 Network Firewall 的区域均可使用，包括 GovCloud（美国）和中国区域。[S81] [S82] | 比较拦截率之前，请记录厂商设备集群和 AWS 基线各自订阅了哪些威胁情报源。 |
| [显式代理与 NAT Gateway 关联][S83]（11 月 19 日） | 与 NAT Gateway 关联的 Network Firewall 可作为显式代理，也可作为具有原生 NAT 功能的透明防火墙，并通过一个策略统一管理。包括 CIDR 重叠 VPC 在内的 VPC 可通过 VPC 端点访问它，经过过滤的流量从 NAT Gateway 的地址发出。该功能列于 16 个区域中；**列表中不包含亚太地区（首尔）**。[S83] | 流量通过 NAT Gateway 发出，因此应将其视为出站路径。请与厂商的显式代理模式进行比较，包括客户端代理设置如何分发。 |
| [自动化互联网防火墙][S84]（**预览版**，11 月 20 日） | 对范围内 VPC（选定的 VPC、账户、组织或 OU）的 Internet Gateway 上强制执行带原生 NAT 的 Network Firewall，以检查入站和出站 IGW 流量，无需更改路由。它提供使用 Amazon 托管规则组（包括主动威胁防御）的默认策略，并可扩展到未来的 VPC 和子网。按文章原文所述，除“MXP”、AWS GovCloud 和中国区域外，所有区域均提供预览版。可从 Amazon VPC 或 Network Security Manager 控制台启动。[S84] | 为现有 IGW 提供防护栏。它不会改变本指南的暴露模型：唯一的公网入口仍是通过 VPC origin 从 CloudFront 到内部负载均衡器，计算资源上没有公网 IP。预览版条款仍然适用。 |
| [VPC IPAM 策略][S85]（11 月 20 日） | IPAM 策略可从选定的 IPAM 池（BYOIP 或 Amazon 提供的连续地址块）分配自动化互联网防火墙使用的公有 IPv4 地址，适用于所有商业区域。如果池中的地址用尽，资源会回退使用 Amazon 提供的地址。[S85] | 允许将你的出站地址加入白名单的合作伙伴，也必须获知这种回退情况。 |

AWS 托管选项免去了设备补丁管理和 GENEVE 处理，但并未免除本章要求的证据：仍需像 PoC 记录一样记录路由覆盖范围、NAT 位置、Pod 归属和日志保留情况。有关 AWS Network Firewall 和 Palo Alto Networks Software Firewalls 均可使用的 Transit Gateway 上下文共享，请参阅 [GWLB 和 GENEVE](./16-gwlb-geneve-inspection.md#tgw-network-function-attachment)。

### 连接新账户：其流量会经过检查防火墙吗？

新账户或 VPC 加入现有网络时，连接类型决定集中式检查是否能看到其流量。两个问题即可确定：此流量是否必须经过中央防火墙？它是从数据中心或办公室发起，还是从另一个 VPC 发起？

| 连接方式 | 是否经过集中式检查？ | 适用场景 |
|---|---|---|
| Transit Gateway attachment（通过 AWS RAM 共享 TGW） | 是，只要 TGW 路由表将流量发送经过检查 VPC [S91] | 流量必须接受检查，且应复用现有防火墙策略和路由表设计。每个 attachment 都会增加成本。 |
| VPC 对等连接 | 否。对等连接不具备传递性，也不支持边缘到边缘路由，因此流量无法经由检查 VPC 回转 [S91] [S92] | 仅适用于少数 VPC 之间的 VPC 到 VPC 流量，且仅由安全组和 NACL 管理可能就已足够 |
| 与新 VPC 的虚拟私有网关关联的 Direct Connect gateway | 对于基于 TGW 的检查，不会经过：本地流量通过私有虚拟接口直接到达 VPC。已与 TGW 关联的 Direct Connect gateway 不能再接入虚拟私有网关，因此这需要一个单独的 Direct Connect gateway；此外，同一个 Direct Connect gateway 下的 VPC 不能有重叠 CIDR [S95] | 延迟比集中式检查更重要，且数据中心防火墙或 VPC 内的控制措施会检查流量 |
| AWS PrivateLink（NLB endpoint service） | 对 endpoint 到 service 的跳转不经过。通过 TGW 到达接口端点的客户端，前往该端点的途中仍可经过检查 VPC。仅暴露服务的侦听器端口，连接只能从使用方一侧发起，且 CIDR 可以重叠 [S93] | 账户只提供单一服务（例如一个内部 API），没有其他资源需要可访问 |

路由通告是独立于检查的一项控制。如果 TGW 与 Direct Connect gateway 关联，本地网络收到的**仅是**该关联上配置的允许前缀，而不是所连接 VPC 的 CIDR。常见的意外情况是，现有汇总前缀（例如 `/8` 或 `/16`）已覆盖新 VPC 的地址范围，因此从第一天起，数据中心就能路由到该 VPC；流量之后是否能到达，则由 TGW 路由表的关联和传播决定。要将新地址范围隔离开来，请在共享 TGW 上为其使用独立路由表；如果需要通告更具体的前缀，则调整允许前缀。另一个通过对等连接接入的 TGW 也能隔离路由，但会增加一个跳点和另一组需要运维的路由表。[S94]

请在 PoC 计划（第 8 节）中记录所选连接方式，并进行流量测试以证明实际使用的路径：应该接受检查的流量必须出现在防火墙日志中；不应接受检查的流量则必须根据上表说明原因。

## 2. 厂商专属 GWLB 集成

| 审查项目 | Palo Alto VM-Series | Fortinet FortiGate-VM |
|---|---|---|
| 集成 | PAN-OS GWLB 集成、厂商模板或手动配置 | GENEVE 接口和单 AZ/多 AZ 部署指南 |
| 数据路径 | 解封装后进行接口/区域/安全策略处理 | 解封装后进行接口/策略处理 |
| 封装 | UDP 6081，以及受支持的版本/模式 | UDP 6081、GWLB 节点 GENEVE 配置和 AWS TLV 处理 [S42] |
| 策略前提条件 | 接口、区域、流量许可和安全配置文件 | GENEVE 接口、防火墙策略和 UTM/安全配置文件 |
| 管理 | 适用的 Panorama/管理结构和变更审计 | 适用的 FortiManager/FortiAnalyzer 结构和变更审计 |
| 故障/扩展 | GWLB 注册/注销以及设备会话/配置处理 | GWLB 注册/注销以及设备会话/配置处理 |

来源：[VM-Series 概览][S19]、[手动配置][S20]、[启用集成][S21]、[Fortinet 接口配置][S22]和 [FortiGate 部署指南][S23]。AWS 在其[目标组文档][S42]中另行定义了 GWLB GENEVE TLV 格式和 Option Class `0x0108`。所引用的 Fortinet 7.0.0 指南介绍的是部署机制；**它不是生产环境版本建议**。请根据实际选定的受支持分支，检查相应指南、PSIRT 公告和映像。

### Palo Alto：集成、接口和默认区域策略

请根据实际接口、区域、运行状况检查和策略匹配 GWLB 集成支持情况。启用指南介绍了管理/数据接口交换，以及如何启用 GWLB 检查。最低功能支持版本并不代表当前的安全补丁版本或生产版本建议。[S21]

手册指南指出不能使用 HTTP 运行状况检查，并建议使用 HTTPS/TCP，但随后又在管理配置文件步骤中加入了一句启用 HTTP 的说明。**不要根据这一处歧义自动配置**。请在选定的版本/模板中验证受支持的协议和响应，并向厂商寻求澄清。运行状况检查成功并不能证明签名、许可或检查策略正常工作。[S20]

AWS 还记录了仅支持 TLS 1.3 的目标会导致 HTTPS 运行状况检查失败；运行状况检查端点必须支持较早的版本，例如 TLS 1.2。这项运行状况要求与被检查应用的 TLS 支持是两回事。[S26]

同一指南指出，GWLB 流量会被视为同区域流量，且默认的同区域规则允许所有流量。请检查默认操作和已应用的配置文件，确保拒绝不符合预期策略的流量。仅启用接口并不能完成阻止流量的策略配置。[S20]

### Fortinet：同时验证接口和策略

Fortinet 的部署后指南使用同一 AZ 中 GWLB 接口的 IPv4 地址作为 GENEVE 对等端，并将出站流量配置为通过接收流量的 GENEVE 接口返回。不要用管理地址或应用地址替代。请根据部署文档检查所需的封装元数据以及选定模式的支持情况。[S22] [S23]

没有预期允许/拒绝策略和检查配置文件的 GENEVE 接口并不足够。独立的 FGCP HA 设计和独立的 GWLB 目标也不是同一种构造。请选择受支持的厂商 HA/会话共享模式并进行验证。

## 3. 保护设备管理平面

```mermaid
flowchart TB
    M["Approved management path + administrator authentication"] --> C["Panorama / FortiManager etc."]
    M --> F["Appliance management interface"]
    C --> F
    G["GWLB data path UDP 6081"] --> P["Appliance inspection interface"]
    F -. "Configuration changes" .-> P
    F --> L["External audit / log storage"]
    P --> L
```

这是逻辑上的职责划分；实际 ENI/子网数量取决于选定的厂商模板。

建议的管理标准：

- 将设备/管理器的 HTTPS、SSH 和 API 访问限制在经批准的管理路径和来源范围内。
- 管理独立账户、最低权限、受支持的 MFA 和单独的恢复账户。
- 对自动化令牌、SSO 和集中管理的管理/配置变更进行审计。
- 检查公网 IP、EIP、侦听器、备用端口和其他 ENI，确认实际暴露情况。
- 在外部保留日志/配置修订记录，并验证时间同步。
- 清点受支持的分支、热修复、签名和管理器兼容性。

PAN-OS 安全公告建议将管理访问限制为可信的内部地址。2026 年的远程代码执行漏洞也涉及经过身份验证的攻击者，因此请同时审查来源限制和管理员身份验证。[S03] [S04]

手动部署指南会为管理 ENI 分配 EIP。请将其视为示例设置步骤，而不是默认的暴露要求：生产环境采用前，应根据安全公告所述的可信内部来源限制，重新审视实际访问方式。[S20] [S03] [S04]

FortiCloud SSO 事件涉及跨账户登录以及管理员/VPN 变更。官方更正说明，该问题不包括第三方 SAML 身份提供商和 FortiAuthenticator；不要将其泛化到所有 SSO 机制。[S05] [S06]

## 4. TLS 可见性

| 检查点 | 默认可见内容 | 有效载荷检查审查 |
|---|---|---|
| HTTPS 终止前的 NGFW | 数据包、连接和可见的 TLS 元数据 | 受支持的解密方式、密钥/证书及客户端兼容性 |
| 与 WAF 关联的 CloudFront/ALB | 资源提供给 WAF 的请求部分 | 请求正文/gRPC/超限大小限制 |
| 重新加密的 ALB→Pod 路径上的 NGFW | 该链路上的 TLS 连接 | 单独的解密或端点层检查 |
| Mesh mTLS 链路 | 可观察到的对等端/传输元数据 | Mesh 信任、授权和受支持的检查位置 |

GWLB 使用 GENEVE 封装，而不是终止 TLS。GENEVE 本身并不提供加密。Network Firewall TLS 检查也需要单独配置策略/证书。流量经过设备和成功解密是两件不同的事。[S24] [S31] [S35]

解密 PoC 应涵盖 TLS 版本/密码套件、HTTP/2、gRPC、WebSocket、mTLS、证书固定、客户端 CA 信任和法规例外。请记录例外情况下的补偿性控制。名为“SSL 检查”的设置并不能证明所有加密的有效载荷都经过检查。

HTTPS ALB 目标组并不能证明后端证书信任验证有效。AWS 指出，ALB 不会验证目标证书；如有服务器身份检查要求，应另行设计。[S38]

### 2026 年 12 月更新：用于域名规则的解析 IP 验证

域名规则通常会匹配客户端声明的名称：TLS SNI 或 HTTP `Host` 标头。自 [2026 年 10 月 21 日][S86]起，AWS Network Firewall 还可以检查 VPC 的 Route 53 Resolver 是否确实返回了该连接的目标 IP 地址。这可以弥补以下漏洞：客户端将获准的 SNI 或 `Host` 值发送到无关的 IP 地址；此外，它也能让基于域名的规则覆盖没有域名字段的协议，例如 SFTP 和 SSH。[S86] [S87]

- **策略级别**（解析 IP 验证）：防火墙策略设置，用于检查 Resolver 是否解析了任意域名的目标，并对未通过检查的连接执行强制操作。可单独使用。
- **规则级别**（已解析域名规则）：使用 `AWS_ROUTE_53_RESOLVED_DOMAIN` 域名列表目标类型或 `aws_route_53_resolved_domain` Suricata 关键字匹配特定域名。此功能要求启用策略级别的设置。

文章列出了所有同时提供 Network Firewall 和 Route 53 Resolver DNS Firewall 的商业区域，且不额外收费。将其与厂商的 SNI 或 URL 过滤进行比较时，请在 PoC 中纳入那些通过 VPC Resolver 以外的方式解析名称的客户端（自定义解析器、DNS over HTTPS、硬编码地址），因为此检查是根据 VPC Resolver 的应答定义的。[S86] [S87]

## 5. NAT、原始地址和 Pod 归属

请针对每个会话关联以下观察结果：

| 链路 | 记录内容 |
|---|---|
| 应用/Pod | 工作负载/命名空间、请求 ID、Pod/节点地址和时间 |
| 节点/CNI | SNAT 行为/模式和生效的 NetworkPolicy |
| 设备 | 观察到的五元组、策略/配置文件、操作和解密结果 |
| NAT/外部 | 转换后的地址、目标、响应和重试 |
| TGW/GWLBE | Attachment、AZ、路由表和端点标识 |

节点 SNAT 后，设备看到的可能是节点地址，而不是 Pod 地址。对于 VPC CIDR 之外的默认 VPC CNI IPv4 出站流量，EKS 文档说明会将地址转换为节点的主地址；请验证实际外部 SNAT、操作系统和路由配置，不要认为这一情况适用于所有场景。[S44]

即使保留了 Pod 地址，Pod 被替换时地址也可能变化。请区分基于 IP 的策略与基于 Kubernetes 标签/身份的策略，并结合 CNI/IPAM 观察结果进行关联。[S33]

如果请求和响应到达不同的设备，或二者的元组不兼容，可能会破坏有状态检查。请结合验证会话粘性、NAT 位置、TGW 设备模式和选定的部署模式。TGW 设备模式要求五元组粘性；不支持二元组/三元组模式。不要在透明的 GWLB 设计中随意添加 SNAT。[S25] [S29] [S30]

### 2026 年 12 月更新：Network Firewall 中的容器属性筛选器

AWS Network Firewall 的[容器关联][S90]会维护正在运行的 Amazon EKS Pod 或 Amazon ECS 任务的动态 IP 集合，并通过生命周期事件获知这些信息；规则组引用这些关联，而不再使用硬编码地址。它们是 AWS 侧对上述 Pod 归属问题的解决方案，也有相应限制：它们匹配 IP 地址；并且**对于 Amazon EKS，必须禁用 SNAT**，否则流量会以节点 IP 到达防火墙，规则就无法匹配。[S90] [S44]

- [通配符][S88]（10 月 8 日）允许在一个筛选器中使用 `app=payments-*` 等值。[S88]
- [逻辑运算符][S89]（12 月 14 日）通过 `AttributeFilterGroups` 添加 OR 和 NOT：最多可设置 10 个组，每组包含 1 到 10 个筛选器；容器必须匹配至少一个组中的所有筛选器；`"Negated": true` 表示排除匹配项。没有筛选器所用键的容器既不匹配该筛选器，也不匹配其否定条件。监控配置使用 `AttributeFilters` 或 `AttributeFilterGroups`，不能同时使用二者。[S89] [S90]
- 每个关联最多可包含 5 个监控配置；每个配置对应同一区域和账户中的一个集群。[S90]
- 规则组只能引用常规 IP 集（最多 5 个）或容器关联（最多 30 个），不能同时引用两者。在新一代策略中，**防火墙**规则组不支持引用容器关联；**IPS**规则组支持。[S90]

```json
{
  "ClusterArn": "arn:aws:eks:REGION:ACCOUNT:cluster/CLUSTER",
  "AttributeFilterGroups": [
    { "AttributeFilters": [
        { "Key": "namespace", "Value": "payments" },
        { "Key": "tier", "Value": "debug", "Negated": true } ] },
    { "AttributeFilters": [
        { "Key": "app", "Value": "checkout" } ] }
  ]
}
```

此监控配置改编自 AWS 示例，用于跟踪 `payments` 命名空间中 `tier` 标签不是 `debug` 的 Pod，以及任何命名空间中标记为 `app=checkout` 的 Pod。没有 `tier` 标签的 `payments` Pod 不匹配第一组；只有当它也带有 `app=checkout` 标签并因此匹配第二组时，才会被跟踪。将其与厂商的 Kubernetes 标签或标记集成进行比较时，请比较各自发现新 Pod IP 的速度，以及如何处理刚被重新分配的 IP。[S90]

## 6. 会话、扩展、许可和容量

GWLB 提供目标选择、运行状况检查和流量故障转移，但不会自动在相互独立的设备之间复制状态。请在添加/移除目标、`rebalance`、重启和 AZ 故障期间测试**现有会话和新会话**。如需 HA/会话共享，请验证受支持的厂商模式及其故障条件。[S25]

建议的测量计划：

| 测量项目 | 需保持不变的条件 |
|---|---|
| 吞吐量/数据包速率 | 数据包大小、双向比例、小数据包和大请求正文 |
| 连接速率/并发会话 | TCP/UDP、keepalive 和长连接 gRPC/WebSocket |
| 启用检查后的吞吐量 | 实际使用的 IPS、恶意软件、URL、日志记录和 TLS 解密配置文件 |
| p50/p95/p99/错误 | 应用/设备/TGW/AZ 路径和基线 |
| N-1/AZ 故障 | 剩余实例/许可容量、CPU/内存和策略就绪情况 |
| 维护/扩展 | 注册就绪情况、排空、策略/签名部署和会话中断 |

数据表中的数值不是受控的跨厂商比较结果。请记录端口、CPU、加密和许可/订阅限制。总成本包括设备 EC2/EBS/许可、GWLB/GWLBE、TGW、NAT、AZ 数据传输、日志和运维费用，并应根据实际区域分别计价。本研究不包含报价或实测性能数据。

## 7. 修补与清除失陷

| 状态 | 必需的检查 |
|---|---|
| 已确认受影响 | 产品、分支、热修复、功能、暴露情况和公告修订版本 |
| 已完成修补 | 实际部署的修复版本，以及管理器/模板/签名兼容性 |
| 已清除失陷 | 管理员/VPN/系统/配置变更以及相关凭证的使用情况 |
| 已证明恢复 | 检查/业务功能、受限的管理访问、旧/新会话和外部日志 |

Fortinet 对 2025 年事件的分析说明，早期 SSL-VPN 修补后仍存在持续访问。其 2026 年 SSO 分析建议，在确认失陷时审计/恢复配置并轮换凭证。仅升级到当前版本并不能完成清除工作。[S07] [S05]

针对那个历史符号链接问题，Fortinet 指出升级到 7.6.2、7.4.7、7.2.11、7.0.17 和 6.4.16 会移除该链接，但仍需检查配置。这些是历史修复参考，不是 2026 年的版本建议。[S07]

PAN-OS 各分支的修复版本/预计发布时间表可能会变化。本章不会将静态版本转化为部署指令；请在变更时重新检查相关安全公告。[S03]

## 8. PoC 验收标准

以下是建议采用的通用标准；必须通过强制检查后，才能比较易用性、运维成本和性能。

1. 受支持的映像、许可、分支和官方集成彼此一致。
2. 可观察到受限的管理访问以及管理员/配置变更。
3. 对于允许和拒绝的会话，可以关联请求/响应元组和已应用的配置文件。
4. 能够说明解密范围/例外情况以及与合法客户端的兼容性。
5. 已针对旧/新会话测试所有目标均不健康、单一目标故障、AZ 故障、缩容和升级。
6. 已测量 N-1 容量以及应用延迟/错误 SLO。
7. 安全公告审查、修补、清除和回滚均有明确负责人和证据。

## 继续学习

- [GWLB 和 GENEVE 检查](./16-gwlb-geneve-inspection.md)
- [WAF 与源站保护](./14-waf-edge-api-security.md)
- [事件响应](./13-defense-in-depth-incident-response.md)
- [本章测验](../quizzes/security/15-ngfw-paloalto-fortinet-quiz.md)

## 参考资料与研究依据

主要来源于 2026-10-15 访问；S79 到 S90 于 2026-12-15 访问，S91 到 S95 于 2026-12-16 访问。变更前，请重新检查所选产品/分支的安全公告和限制。

- [S03：Palo Alto：CVE-2026-0322][S03]
- [S04：Palo Alto：CVE-2025-0108][S04]
- [S05：Fortinet：FortiOS 上 SSO 滥用情况分析][S05]
- [S06：CISA：已知被利用漏洞目录][S06]
- [S07：Fortinet：威胁行为者活动分析][S07]
- [S19：VM-Series：GWLB 集成][S19]
- [S20：VM-Series：手动 GWLB 集成][S20]
- [S21：VM-Series：启用 GWLB 集成][S21]
- [S22：FortiGate：GWLB 部署后配置][S22]
- [S23：FortiGate：使用 GWLB 集成进行安全检查][S23]
- [S24：AWS：Gateway Load Balancer][S24]
- [S25：AWS GWLB：目标组属性][S25]
- [S26：AWS GWLB：运行状况检查][S26]
- [S29：AWS：使用 GWLB 和 TGW 进行集中式检查][S29]
- [S30：AWS：NAT Gateway 场景][S30]
- [S31：RFC 8926：GENEVE][S31]
- [S33：EKS：网络安全][S33]
- [S35：AWS Network Firewall：TLS 检查配置][S35]
- [S38：ALB：目标组][S38]
- [S42：AWS GWLB：目标组][S42]
- [S44：EKS：出站互联网访问和 SNAT][S44]
- [S79：AWS 最新消息：Network Firewall 新一代防火墙策略（2026-11-10）][S79]
- [S80：AWS Network Firewall：新一代策略][S80]
- [S81：AWS 最新消息：Network Firewall 可检测智能体式攻击框架（2026-12-14）][S81]
- [S82：AWS Network Firewall：主动威胁防御][S82]
- [S83：AWS 最新消息：Network Firewall 显式代理与 NAT Gateway 关联（2026-11-19）][S83]
- [S84：AWS 最新消息：Network Firewall 自动化互联网防火墙，预览版（2026-11-20）][S84]
- [S85：AWS 最新消息：VPC IPAM 策略支持自动化互联网防火墙（2026-11-20）][S85]
- [S86：AWS 最新消息：Network Firewall Route 53 解析 IP 验证（2026-10-21）][S86]
- [S87：AWS Network Firewall：解析 IP 验证][S87]
- [S88：AWS 最新消息：Network Firewall 容器属性筛选器支持通配符（2026-10-08）][S88]
- [S89：AWS 最新消息：Network Firewall 容器属性筛选器支持逻辑运算符（2026-12-14）][S89]
- [S90：AWS Network Firewall：容器关联][S90]
- [S91：AWS 规范性指导：VPC 对等连接和 Transit Gateway][S91]
- [S92：AWS 知识中心：VPC 对等连接][S92]
- [S93：AWS 博客：连接具有重叠 IP 范围的网络][S93]
- [S94：AWS Direct Connect：允许前缀交互][S94]
- [S95：AWS Direct Connect：虚拟私有网关关联][S95]

[S03]: https://security.paloaltonetworks.com/CVE-2026-0322
[S04]: https://security.paloaltonetworks.com/CVE-2025-0108
[S05]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-sso-abuse-on-fortios
[S06]: https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json
[S07]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-threat-actor-activity
[S19]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer
[S20]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer/manually-integrate-the-vm-series-with-a-gateway-load-balancer
[S21]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer/enabling-vm-series-integration-with-a-gwlb
[S22]: https://docs.fortinet.com/document/fortigate-public-cloud/7.0.0/aws-administration-guide/337773/post-deployment-configuration
[S23]: https://docs.fortinet.com/document/fortigate-public-cloud/7.0.0/aws-administration-guide/571235/security-inspection-with-gateway-load-balancer-integration
[S24]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/gateway-load-balancers.html
[S25]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/edit-target-group-attributes.html
[S26]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/health-checks.html
[S29]: https://aws.amazon.com/blogs/networking-and-content-delivery/centralized-inspection-architecture-with-aws-gateway-load-balancer-and-aws-transit-gateway/
[S30]: https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-scenarios.html
[S31]: https://www.rfc-editor.org/info/rfc8926/
[S33]: https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html
[S35]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/tls-inspection-configurations.html
[S38]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html
[S42]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/target-groups.html
[S44]: https://docs.aws.amazon.com/eks/latest/userguide/external-snat.html
[S79]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-launches-ngfw-policy/
[S80]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/firewall-policies-v2.html
[S81]: https://aws.amazon.com/about-aws/whats-new/2026/12/aws-network-firewall-agentic-offensive-frameworks/
[S82]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/aws-managed-rule-groups-atd.html
[S83]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-proxy-nat-gateway/
[S84]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-automated-internet/
[S85]: https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-ipam-policies-firewall-lambda/
[S86]: https://aws.amazon.com/about-aws/whats-new/2026/10/network-firewall-route-53-ip-validation/
[S87]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation.html
[S88]: https://aws.amazon.com/about-aws/whats-new/2026/10/aws-network-firewall-container-attributes-wildcard/
[S89]: https://aws.amazon.com/about-aws/whats-new/2026/12/network-firewall-logical-operators/
[S90]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/container-associations.html
[S91]: https://docs.aws.amazon.com/prescriptive-guidance/latest/secure-outbound-network-traffic/vpc-region-communication.html
[S92]: https://repost.aws/knowledge-center/vpc-peering-connectivity
[S93]: https://aws.amazon.com/blogs/networking-and-content-delivery/connecting-networks-with-overlapping-ip-ranges/
[S94]: https://docs.aws.amazon.com/directconnect/latest/UserGuide/allowed-to-prefixes.html
[S95]: https://docs.aws.amazon.com/directconnect/latest/UserGuide/virtualgateways.html
