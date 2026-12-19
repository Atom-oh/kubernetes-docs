# GWLB 和 GENEVE：对称检查路径与故障验证

> **审查依据**：AWS Gateway Load Balancer、PrivateLink、TGW 和 NAT 官方文档、RFC 8926 及供应商集成指南。
> **最后更新**：2026 年 12 月 15 日

GWLB 将原始 IP 流分发给兼容 GENEVE 的安全设备。GWLBE 是使用方 VPC 中的路由目标；检查策略位于设备上。本指南沿用 [Palo Alto/Fortinet 选型](./15-ngfw-paloalto-fortinet.md)，介绍路径、会话和故障验证。路由表和验收标准均为设计示例，并非完整的 IaC 或已部署结果。[S24] [S27]

## 1. 组件与职责

| 组件 | 角色 | 检查项 |
|---|---|---|
| GWLB | 将 IP 流交付给目标 | AZ、目标组、粘性和故障转移 |
| GENEVE 目标组 | 设备注册、运行状况和属性 | GENEVE 端口 6081 以及受支持的 IP/实例目标 |
| 设备 | 解封装、检查并重新封装 | 策略、会话、许可证、元数据和 MTU |
| 端点服务 | 向使用方 VPC 暴露提供方 GWLB | 允许的主体、接受状态和所有权 |
| GWLBE | 使用方 VPC 中按 AZ 划分的路由目标 | 子网、AZ、状态和路由 |
| TGW appliance mode | 每个流使用一个检查连接 ENI/AZ，且两个方向都使用该 ENI/AZ | 检查 VPC 连接上的有效设置 |

端点服务权限/接受状态控制连接建立，不控制应用程序授权或设备策略。跨账户比较物理区域时，应使用 **AZ ID**，而不是特定账户的 AZ 名称。请查看 [PrivateLink 要求][S27]。

GWLB 不接收类似 ALB 的安全组。**GWLBE 也不支持 SG**。ELB API 的安全组参数适用于 ALB/NLB，而端点 SG 参数适用于接口端点。请检查设备/工作负载 ENI、NACL、路由和策略。[S39] [S40]

## 2. GENEVE 是检查传输方式，不是加密

```text
Outer IP
  └─ UDP destination port 6081
      └─ GENEVE header + options / AWS metadata
          └─ Original encapsulated traffic
```

RFC 8926 定义了 GENEVE 标头、VNI、可变选项和 UDP 传输。AWS GWLB 使用 Option Class `0x0108` 的 TLV 元数据；设备必须处理这些 TLV 对，而 GWLB 会使用该元数据选择返回路径上的 GWLBE。请通过受支持的集成保留所需元数据。仅支持通用 GENEVE 并不能证明与 GWLB 兼容。[S31] [S42] [S29]

GENEVE 不像 TLS/IPsec 那样加密有效载荷。即使使用相同端口，Cilium overlay 和 GWLB 封装的用途与路径也不同。TLS 有效载荷检查需要设备解密，或在终止点实施控制。[S31] [S24]

## 3. 按 AZ 划分的逻辑出站流

此序列展示集中式出站流的**一个方向**。实际 TGW、GWLBE、设备和 NAT 路径由 AZ 决定；响应必须经过一致的检查路径，才能维持会话。

```mermaid
sequenceDiagram
    participant P as Pod / Workload VPC
    participant T as TGW
    participant E as Inspection VPC GWLBE
    participant G as GWLB
    participant F as NGFW target
    participant N as NAT Gateway
    participant I as Internet
    P->>T: Selected outbound flow
    T->>E: Inspection attachment route
    E->>G: Endpoint service data path
    G->>F: GENEVE / UDP 6081
    F->>G: Inspected traffic + metadata
    G->>E: Return from appliance
    E->>N: Post-inspection route
    N->>I: Translated outbound flow
    I-->>N: Response
    Note over N,P: Return routes must traverse inspection consistently
```

TGW 连接、端点和 NAT 子网路由表用途各异。将每个子网的默认路由都指向 GWLBE，可能导致已检查的流量再次绕回检查链路。请结合查看 AWS TGW 检查与 NAT 集成方式。[S29] [S30]

## 4. 集中式检查路由审查

以下是集中式 IPv4 出站和 VPC 间检查的一种模式。请核对实际 CIDR、AZ、端点/连接 ID、前缀优先级和现有路由。使用方能够连接，并不代表每个方向都经过检查。

| 位置 | 目标 | 示例下一跳/用途 |
|---|---|---|
| Spoke 工作负载子网 | 其他 Spoke CIDR/外部默认路由 | TGW |
| 与 Spoke 关联的 TGW 路由表 | 经过检查的 Spoke/外部流量 | 检查 VPC 连接 |
| 检查 VPC 的 TGW 连接子网 | 经过检查的目标 | 所选 AZ 中的 GWLBE |
| GWLBE 子网 | Spoke CIDR | TGW |
| GWLBE 子网 | 外部 `0.0.0.0/0` | 该 AZ 中的 NAT Gateway |
| NAT 子网 | 外部 `0.0.0.0/0` | Internet Gateway |
| NAT 子网 | 返回 Spoke CIDR | 检查 GWLBE |
| 与检查连接关联的 TGW 路由表 | Spoke CIDR | 正确的 Spoke 连接，而不是再次指向检查连接 |

请求先经过检查再进行 NAT；响应在反向转换后经过检查，并通过 TGW 返回。如果遗漏 NAT 子网的返回路由，可能导致只有一个方向经过检查，或破坏有状态会话。移动 NAT 时，必须重新检查流量五元组和路由。[S29] [S30]

请在中央检查连接上验证 TGW appliance mode。它会为流的两个方向一致地选择一个检查连接 ENI/AZ，取代 TGW 默认优先选择流量来源 AZ 的行为，并允许跨 AZ 路由。它不会复制防火墙会话。请将其与 GWLB 目标选择分开验证。[S29] [S25] [S32]

<a id="tgw-network-function-attachment"></a>

### 2026 年 12 月更新：Transit Gateway 网络功能连接与上下文共享

自 [2026 年 11 月 17 日][S70]起，Transit Gateway 可以直接连接到面向设备集群的 GWLB VPC 端点服务。Transit Gateway 会在你选择的每个可用区中创建并管理一个 GWLBE，因此检查 VPC 不再需要上表中的 GWLBE 子网及其路由表。端点服务可以位于另一个账户中。该文章列出了两项服务均已运行的所有商业区域，但不包括中东（巴林）和中东（阿联酋），并包括 GovCloud（美国）区域。[S70] [S71]

该表中的两条 NAT 记录假设检查 VPC 内有一个 GWLBE，且它与 NAT Gateway 相邻。本次更新所查阅的页面没有提供网络功能连接的出站参考设计，因此不要将该布局直接照搬；应单独设计 NAT 的位置及其返回路由。

| 审查项 | Transit Gateway 指南中的说明 |
|---|---|
| 连接类型 | **Network function**。Network Firewall 类型由 Network Firewall 创建；Gateway Load Balancer 类型由 Transit Gateway 所有者在 Transit Gateway 中创建。[S71] [S72] |
| 前提条件 | GWLB 具有运行正常的目标，并且存在端点服务。Transit Gateway 上的 Encryption Support 必须**禁用**（启用、正在启用或正在禁用时，创建请求都会被拒绝）。调用方需要 `ec2:DescribeVpcEndpointServices` 权限。[S72] |
| 跨账户 | 端点服务所有者运行 `aws ec2 modify-vpc-endpoint-service-permissions --permission-type transit-gateway-attachment`；该命令只接受账户根 ARN 主体。如果服务要求接受，连接会保持 `pendingAcceptance`，直到所有者接受。[S72] |
| 可用区 | 每个连接最多 16 个可用区，且每个可用区必须同时受 Transit Gateway 和端点服务支持；不支持 `use1-az3`。添加或移除 AZ 会添加或移除受管理的 GWLBE；如果 AZ 不受支持，更改会回滚。[S72] |
| 路由 | 仅支持路由表关联和**静态路由**；不支持从该连接传播路由。[S71] [S73] |
| 删除 | 先移除或替换指向该连接的路由，否则这些路由会变成 `blackhole`，匹配的流量会被丢弃。对于 Network Firewall 连接，应在 Network Firewall 中删除防火墙，而不是删除连接。[S72] |
| 配额 | 没有单独的配额；该连接计入 Transit Gateway 连接数。[S72] |

```bash
# Read-only checks for an existing design (no changes).
# Network function attachments appear in the list; the resource-type filter
# documented for this API does not list a network function value.
aws ec2 describe-transit-gateway-attachments \
  --filters Name=transit-gateway-id,Values=<tgw-id>
aws ec2 search-transit-gateway-routes \
  --transit-gateway-route-table-id <tgw-rtb-id> \
  --filters Name=type,Values=static
```

该指南中的创建命令为 `aws ec2 create-transit-gateway-network-function-attachment`，并使用 `--service-name` 和 `--availability-zone-ids`（或 `--availability-zones`）。此连接改变的是 GWLBE 的所在位置，而不是本章要求证明的内容：第 6 至 8 节中的粘性、运行状况、故障开放行为和返回路径仍需各自提供证据。本次更新查阅的指南页面没有说明网络功能连接的 appliance mode 或流量对称性，因此不要假设上述 appliance mode 行为同样适用；请在测试环境中验证。[S72] [S73]

**上下文共享**。Transit Gateway 可以向发送到防火墙的流量添加资源上下文（Transit Gateway 连接、VPC、子网和安全组），让策略可以结合 AWS 资源身份和 IP 地址进行匹配。你需要在 AWS Network Manager 中创建上下文存储，并将 Transit Gateway 与其关联；该文章指出 AWS Network Firewall 和 Palo Alto Networks Software Firewalls 是上下文使用方。Network Manager 指南中的限制如下：[S74] [S75]

- 每个全局网络只能有一个上下文存储，每个 Transit Gateway 也只能有一个上下文存储。Transit Gateway 必须先注册到全局网络。
- 只有通过 Network Firewall 或 Gateway Load Balancer 类型的网络功能连接路由的流量才会共享上下文。
- 上下文最多携带五个安全组。具有五个以上安全组的资源**完全不会**获得安全组上下文，因此，以其某个安全组为匹配条件的规则将不再匹配该资源的流量。
- 对于区域内对等连接，只有在两个 Transit Gateway 使用相同上下文存储时才会保留上下文。对于跨区域对等连接，上下文不会共享；流量携带的是对等连接的上下文。

在 AWS Network Firewall 侧，[上下文感知规则][S76]会在规则源中引用 VPC、子网、安全组和 Transit Gateway 连接 ID（上下文 ID），可用于任何协议；只有基于 TCP 的规则才会在目标中引用这些 ID，因为防火墙通过返回流量获知目标。这些规则只适用于连接到 Transit Gateway 且具有上下文存储的防火墙；流量日志和告警日志会记录上下文 ID。以 VPC 或子网为匹配条件的规则也会覆盖之后创建的资源，这正是其用途，同时也是必须像审查宽泛 CIDR 一样仔细审查此类规则的原因。[S76] [S77]

还有两项相关的 Transit Gateway 更改会影响此设计。启用 appliance mode 的 VPC 连接不能启用 TGW 1:1 NAT，因此 NAT 映射不能放在本节建议以 appliance mode 运行的中央检查连接上。基于策略的路由只能将选定的 5 元组发送到检查连接。两者均在[广域网与混合连接](../networking/expert/07-wan-hybrid-connectivity.md#tgw-2026-updates)中说明。[S78]

### Internet 入站需要单独设计

对于入站流量插入，应结合检查 IGW 边缘关联路由、受保护子网路由、GWLBE 子网路由和返回路径。缺少顺序关系的 ALB/IGW/GWLBE 示意图并不足够。AWS 记录了 IGW/VGW 的网关路由表约束。请将 ALB 代理前端和后端连接作为独立流量进行追踪。[S28]

## 5. 集中式检查之外的路径

| 路径 | 需要单独验证的原因 | 建议的补充控制 |
|---|---|---|
| 同一节点上的 Pod 流量 | 可能永远不会到达 VPC/TGW | CNI、NetworkPolicy 和服务授权 |
| VPC 本地/其他子网 | 本地前缀比默认路由更具体 | 受支持的本地路由设计或 CNI/SG 控制 |
| 对等连接/其他 TGW 连接 | 可能使用不同路由 | 有效路由和连接清单 |
| PrivateLink/网关端点 | 与公共默认出站路由不同 | IAM、端点/资源策略和应用程序授权 |
| IPv6/NAT64/代理 | 仅有 IPv4 `0.0.0.0/0` 并不能覆盖 | 服务/设备支持和 `::/0` 路径 |
| 管理/运行状况 | 用途不同于受检查的数据流 | 限制来源并保留记录 |

在指定条件下，可以将 VPC 本地路由重定向到设备；“不可能”和“自动集中处理”都不准确。请验证路由类型、受支持的目标和 CIDR 限制。[S28]

EKS Pod/节点地址、CNI SNAT 和 Security Groups for Pods 模式都会影响可见性和路径。Pod 策略与 VPC 检查路由是不同的配置。[S33] [S34] [S44]

## 6. 粘性与空闲超时

默认粘性为**五元组**：源/目标地址、源/目标端口和协议。受支持的替代模式采用**三元组**地址对/协议或**二元组**地址对，但**启用 TGW appliance mode 时不支持这些模式**。此集中式模式使用五元组粘性。较短元组的模式可能导致负载集中；请审查其部署限制和容量。[S25]

TCP 空闲超时默认为 350 秒；使用五元组粘性时，可以将其更改为 60–6000 秒。UDP 超时固定为 120 秒。不要假设 TCP 超时自定义适用于二元组/三元组模式。请分别检查设备、NAT、应用程序、TGW 和目标 ENI 的 `TcpEstablishedTimeout`；较短的 ENI 跟踪超时可能导致丢包，即使 GWLB 仍认为连接处于活动状态。[S24]

TCP 空闲超时过期后，新的 SYN 会启动一个新流，而旧连接上的数据包会被丢弃。UDP 超时过期后到达的数据包可以形成新流。延长超时与跨设备共享状态并不相同。请测试 keepalive、空闲后恢复、长连接 gRPC/WebSocket 和 UDP。[S24]

## 7. 运行状况、故障转移与故障开放

| 状态/设置 | AWS 记录的行为 | 运维检查项 |
|---|---|---|
| 一个目标运行状况不佳 | 新流使用可用的健康目标 | 现有流的配置行为 |
| `target_failover.on_unhealthy=no_rebalance` | 现有流继续分配给原目标 | 运行状况不佳的目标可能造成黑洞 |
| `target_failover.on_unhealthy=rebalance` | 现有流会重新分配 | 独立设备上的会话可能丢失 |
| 注销 | 行为取决于 `on_deregistration` | 排空、缩容和升级 |
| 所有目标均运行状况不佳 | GWLB 为每个流随机选择一个运行状况不佳的目标，并在重置/超时前保持该选择；AWS 记录流量会持续丢弃，直到该目标恢复健康 | 验证文档所述结果；仅运行状况检查出错但仍能转发流量，只是 PoC 假设 |
| 没有已注册目标 | 新流没有目标；请验证流量是否被丢弃 | 空目标集恢复；区分现有排空中的流 |

`target_failover.on_unhealthy` 和 `target_failover.on_deregistration` 必须具有相同的值。默认值为 `no_rebalance`。运行状况检查支持 TCP、HTTP 和 HTTPS；请让协议、端口和路径与设备相匹配。[S25] [S26]

当前文档还提供 `send_tcp_reset.on_unhealthy.enabled` 和 `send_tcp_reset.on_deregistration.enabled`。它们默认值为 `false`，仅适用于 TCP，并要求使用五元组粘性（`stickiness.enabled=false`）和 `no_rebalance`。启用 `rebalance` 或使用较短元组粘性时，不能启用这些功能。收到 RST 后，请测试重新连接、重试和重复业务操作；这并不意味着会话可以不间断迁移。请检查注销排空时间。[S25]

**所有目标均运行状况不佳时，GWLB 不会直接绕过设备**。AWS 记录的行为是按流随机选择目标，直到选定目标恢复健康前都会丢弃流量。各 AZ 的决策相互独立；禁用跨区域负载均衡时，请检查每个 AZ 中符合条件的目标。启用跨区域负载均衡会扩大符合条件的目标集合，同时现有流/新流的行为语义仍然适用。[S26]

较早的部署博客将现有流继续保留在故障目标上的行为称为“故障开放模式”。该术语不代表可用性保证，也不表示会直接绕过设备；请将其与设备本地的故障开放设置区分开来。仅运行状况检查出错时是否仍能转发流量，应通过实验验证，而不是将其视为文档所述的恢复预期。[S32] [S25] [S26]

跨区域负载均衡可以使用另一个 AZ 中的健康目标，但不会复制状态，也不能修复发生故障的区域性端点。请审查跨 AZ 成本、容量和会话中断情况。GWLBE/AZ 故障应与目标故障分开测试。应优先采用当前目标组属性，而不是较早部署博客中“GWLB 从不发送 RST”的说法。[S24] [S25] [S27] [S32]

## 8. MTU、分片、NACL 和运行状况路径

AWS 记录的最大数据包大小为 8500 字节，GENEVE 开销为 68 字节。GWLB 不会代表路径执行分片或路径 MTU 发现。工作负载的 MTU 较大，并不能证明同样的 MTU 受 TGW、NAT 和设备路径支持。[S24] [S32]

请检查：

- 端到端 MTU、设备 GENEVE 接口余量和 TCP MSS 处理。
- 大型数据包、UDP 数据报、TLS/HTTP2、上传和分片。
- SG、NACL 和设备策略中的外层 UDP 6081 与内层有效载荷协议。
- 运行状况检查端口的可达性/响应，以及实际的检查 canary。
- 无状态 NACL 中的请求/返回端口和实际外层流量五元组。
- 按产品确认当前的 IPv6、封装和 ICMP/ICMPv6 要求。

端口开放或目标健康本身并不能证明流量经过了检查。[S26] [S32]

## 9. 在获准环境中执行只读检查

以下 AWS CLI 示例均为只读操作。请将特定任务的变量设置为自己拥有的资源，并明确指定区域。本次研究期间未执行这些命令。

```bash
aws elbv2 describe-load-balancer-attributes \
  --region "$INSPECTION_REGION" --load-balancer-arn "$INSPECTION_GWLB_ARN"

aws elbv2 describe-target-group-attributes \
  --region "$INSPECTION_REGION" --target-group-arn "$INSPECTION_TARGET_GROUP_ARN"

aws elbv2 describe-target-health \
  --region "$INSPECTION_REGION" --target-group-arn "$INSPECTION_TARGET_GROUP_ARN"

aws ec2 describe-vpc-endpoints \
  --region "$INSPECTION_REGION" --vpc-endpoint-ids "$INSPECTION_ENDPOINT_ID"

aws ec2 describe-route-tables \
  --region "$INSPECTION_REGION" --route-table-ids "$INSPECTION_ROUTE_TABLE_ID"

aws ec2 describe-transit-gateway-vpc-attachments \
  --region "$INSPECTION_REGION" \
  --transit-gateway-attachment-ids "$INSPECTION_TGW_ATTACHMENT_ID"
```

请比较跨区域属性、目标粘性/故障转移、运行状况、端点状态/AZ、路由/关联，以及连接的 `ApplianceModeSupport`。TGW 路由表关联、传播和有效路由还需要额外查询；仅凭这六条命令无法证明路径对称。

## 10. 故障实验与验收标准

请在隔离且获准的环境中执行以下计划。

| 实验 | 必需的观测项 |
|---|---|
| 允许/拒绝的良性 canary | 请求/响应五元组、目标、策略/配置文件和应用程序结果 |
| 单个目标运行状况故障 | 旧/新会话，以及 `no_rebalance` 与 `rebalance` 的表现 |
| 所有目标均运行状况不佳 | 是否将流量发送到运行状况不佳的目标、检查/错误情况；不得假设会直接绕过设备 |
| 目标集为空 | 新流丢弃与现有流排空情况、检测和恢复 |
| TCP RST 功能 | 五元组/no-rebalance 限制、重新连接和重试 |
| AZ/端点路径故障 | 区分端点故障与目标故障，观察故障转移和恢复 |
| 缩容/滚动升级 | 排空、中断、就绪状态和策略一致性 |
| NAT/路由更改 | 转换前后情况、返回路径和环路 |
| MTU/空闲超时/IPv6 | 大型数据包、长连接和受支持的路径 |
| 集中式检查之外的路径 | 本地、端点、对等连接和 Pod 路径及其补充控制 |

验收应综合考虑**业务 SLO、实际观察到的检查/拦截情况、旧/新会话行为、N-1 容量、文档记录的绕过路径，以及回滚/恢复负责人**。本次更新未部署基础设施、注入故障或测量性能。

## 继续学习

- [Palo Alto 和 Fortinet NGFW](./15-ngfw-paloalto-fortinet.md)
- [WAF 和源站保护](./14-waf-edge-api-security.md)
- [事件驱动的纵深防御](./13-defense-in-depth-incident-response.md)
- [章节测验](../quizzes/security/16-gwlb-geneve-inspection-quiz.md)

## 参考资料与研究依据

主要资料访问日期为 2026-10-15；S70 至 S78 的访问日期为 2026-12-15。进行更改前，请重新核查所选产品/分支的公告和限制。

- [S24：AWS：Gateway Load Balancer][S24]
- [S25：AWS GWLB：目标组属性][S25]
- [S26：AWS GWLB：运行状况检查][S26]
- [S27：AWS PrivateLink：Gateway Load Balancer 端点][S27]
- [S28：AWS VPC：路由表选项][S28]
- [S29：AWS：使用 GWLB 和 TGW 进行集中式检查][S29]
- [S30：AWS：NAT Gateway 使用场景][S30]
- [S31：RFC 8926：GENEVE][S31]
- [S32：AWS：GWLB 部署最佳实践][S32]
- [S33：EKS：网络安全][S33]
- [S34：Kubernetes：网络策略][S34]
- [S39：AWS ELB API：CreateLoadBalancer 参数][S39]
- [S40：AWS EC2 API：CreateVpcEndpoint 参数][S40]
- [S42：AWS GWLB：目标组][S42]
- [S44：EKS：出站 Internet 访问与 SNAT][S44]
- [S70：AWS 最新消息：Transit Gateway 与 Gateway Load Balancer 的原生集成（2026-11-17）][S70]
- [S71：AWS Transit Gateway：网络功能连接][S71]
- [S72：AWS Transit Gateway：管理 Gateway Load Balancer 类型的网络功能连接][S72]
- [S73：AWS Transit Gateway：通过网络功能连接路由流量][S73]
- [S74：AWS 最新消息：Transit Gateway 与防火墙共享资源上下文（2026-11-17）][S74]
- [S75：AWS Network Manager：与安全服务共享上下文][S75]
- [S76：AWS 最新消息：适用于连接到 Transit Gateway 的防火墙的 Network Firewall 上下文感知规则（2026-11-16）][S76]
- [S77：AWS Network Firewall：上下文感知规则][S77]
- [S78：AWS Transit Gateway：1:1 NAT][S78]

[S24]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/gateway-load-balancers.html
[S25]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/edit-target-group-attributes.html
[S26]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/health-checks.html
[S27]: https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-load-balancer-endpoints.html
[S28]: https://docs.aws.amazon.com/vpc/latest/userguide/route-table-options.html
[S29]: https://aws.amazon.com/blogs/networking-and-content-delivery/centralized-inspection-architecture-with-aws-gateway-load-balancer-and-aws-transit-gateway/
[S30]: https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-scenarios.html
[S31]: https://www.rfc-editor.org/info/rfc8926/
[S32]: https://aws.amazon.com/blogs/networking-and-content-delivery/best-practices-for-deploying-gateway-load-balancer/
[S33]: https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html
[S34]: https://kubernetes.io/docs/concepts/services-networking/network-policies/
[S39]: https://docs.aws.amazon.com/elasticloadbalancing/latest/APIReference/API_CreateLoadBalancer.html
[S40]: https://docs.aws.amazon.com/AWSEC2/latest/APIReference/API_CreateVpcEndpoint.html
[S42]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/target-groups.html
[S44]: https://docs.aws.amazon.com/eks/latest/userguide/external-snat.html
[S70]: https://aws.amazon.com/about-aws/whats-new/2026/11/transit-gateway-gwlb-integration/
[S71]: https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nf-fw.html
[S72]: https://docs.aws.amazon.com/vpc/latest/tgw/manage-nf-attachment-gwlb.html
[S73]: https://docs.aws.amazon.com/vpc/latest/tgw/route-traffic-nf-attachment.html
[S74]: https://aws.amazon.com/about-aws/whats-new/2026/11/transit-gateway-firewall-context-sharing/
[S75]: https://docs.aws.amazon.com/network-manager/latest/tgwnm/context-stores.html
[S76]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-context-aware-rules/
[S77]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/context-aware-rules.html
[S78]: https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat.html
