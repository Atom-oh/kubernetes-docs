# 验证 Pod 在无 SNAT 和 PrivateLink 下的连通性

> **支持的版本**：EKS 1.36、Cilium 1.18.13-1（AWS 构建版）、CoreDNS 附加组件 v1.14.7-eksbuild.10、默认 VPC CNI 配置
> **最后更新**：2026 年 12 月 19 日

有些防火墙必须通过 **Pod IP** 而不是节点 IP 来识别本地部署的 Pod。本页记录了对此要求的一次测试：将 Cilium 切换为原生路由并禁用地址伪装，然后在集群内外执行了 38 项连通性检查。本页还介绍了让本地部署的 Pod 无需经过互联网即可调用 AWS API（STS、S3）的 PrivateLink 路径，以及链路中断时 DNS 的行为。

测试环境**模拟本地部署环境**。通过 Transit Gateway（TGW）连接了第二个 VPC，并将其中的 EC2 实例注册为混合节点。在 EC2 上运行混合节点不受支持，且按混合节点费率计费。本文数据来自 2026 年 10 月 19 日的一次运行。在真实的本地网络中通过 Direct Connect 或 VPN 重新验证这些结果。

## 首先了解支持范围

在 [Configure CNI for hybrid nodes](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html) 的“支持的功能”表格中，AWS **仅支持“VXLAN 封装”这一 Cilium 网络模式**。同一页面还说明，可以禁用地址伪装；在这种情况下，Pod CIDR 必须能在本地网络上路由，并建议使用 Cilium BGP Control Plane 使其可路由。

| 配置 | Pod IP 可见的位置 | AWS 支持情况 | Hybrid Nodes Gateway |
|---|---|---|---|
| VXLAN + 地址伪装（默认） | 集群外不可见：显示为节点 IP | 支持 | 可用 |
| VXLAN + 关闭地址伪装 + BGP | 云到本地、本地服务器 | 支持 | 可用 |
| **原生路由 + 关闭地址伪装**（本页） | 上述位置，**以及混合节点到混合节点的网段** | **不在支持范围内** | 不可用（需要 VTEP，即 VXLAN） |

使用 VXLAN 时，混合节点之间的流量会在外层报头中携带节点 IP，因此该网段上的防火墙看不到 Pod IP。具体选择取决于你是否也需要在该网段上看到 Pod IP。第二行仍在支持范围内，足以满足大多数情况。只有在你拥有 Cilium 商业支持或内部专业知识、而不是依赖 AWS 支持时，才考虑第三行。

## 配置

### 地址范围

| 范围 | 值 | 备注 |
|---|---|---|
| 云 VPC | `10.0.0.0/16` | 云节点和 Pod（VPC CNI） |
| 远端节点网络 | `172.18.0.0/16` | 模拟的本地 VPC（混合节点主机） |
| 远端 Pod 网络 | `172.17.0.0/16` | Cilium 集群池，每个节点 `/25` |
| Service | `172.16.0.0/16` | |

### Cilium Values（叠加在基础 values 之上）

```yaml
routingMode: native
ipv4NativeRoutingCIDR: "172.17.0.0/16"   # remote pod network
autoDirectNodeRoutes: false              # hosts are in different subnets; the on-prem router forwards
enableIPv4Masquerade: false              # no SNAT
vtep:
  enabled: false                         # no gateway
```

Cilium Chart 在 ConfigMap 更改时不会重启代理（`rollOutCiliumPods` 默认为 `false`），因此更改 values 后运行 `kubectl -n kube-system rollout restart ds/cilium`。之后，检查 `cilium-dbg status` 是否显示 `Routing: Network: Native`。ConfigMap 中仍包含 `tunnel-protocol: vxlan`，但这没有产生影响：在主机 NIC 上抓包显示没有 VXLAN 数据包（UDP 8472 和 4789）。

### 路由和 SNAT 例外

| 位置 | 设置 | 原因 |
|---|---|---|
| 本地路由器 | 将每个节点的 Pod 网段（`/25`）路由到该节点 | 在生产环境中，使用 Cilium BGP Control Plane 进行通告。测试在本地 VPC 路由表中使用了静态路由；节点重新加入并获得不同的 Pod 网段后，这些路由会过时。 |
| 云路由表、TGW | 将 `172.17.0.0/16` 指向本地网络 | 返回流量可直接到达 Pod IP |
| VPC CNI | `AWS_VPC_K8S_CNI_EXCLUDE_SNAT_CIDRS=172.17.0.0/16,172.18.0.0/16` | 云 Pod 发往本地网络时也保留其 IP。**如果不包含节点范围（172.18），本地服务器看到的将是云节点 IP。** |
| 集群安全组 | 允许来自 `172.17.0.0/16` 的所有流量，以及来自 `172.18.0.0/16` 的 UDP/TCP 53 | Pod 流量，以及来自 hostNetwork Pod 的 DNS 流量（它们使用节点 IP 调用 CoreDNS） |

## 连通性矩阵测试结果

每项检查不仅验证了 HTTP 响应，还验证了**服务器记录的源地址**：nginx 访问日志中的（`$remote_addr`），或者在 Kubernetes 外部的服务器上，由回显对端地址的 `socat` 监听器记录。结果：38 项通过，0 项失败。

| 网段 | 检查数 | 检查内容 | 结果 |
|---|---|---|---|
| Pod 到 Pod，直连 | 7 | 同一混合节点上、混合节点之间、混合节点与云节点双向、云节点到云节点 | 服务器看到的源地址 = 客户端 Pod IP |
| ClusterIP Service | 3 | 混合节点到混合节点后端、混合节点到云后端、云节点到混合节点后端 | kube-proxy 只改写目标地址；源 Pod IP 保持不变 |
| DNS | 4 | 来自两个混合 Pod 和一个 hostNetwork Pod 的 Service 名称，以及一个公共名称 | 通过 CoreDNS（云节点）和 VPC 解析器解析 |
| Kubernetes API | 2 | `kubernetes.default.svc/livez`、ServiceAccount 令牌 | 返回 200 和 403（已认证，但没有 RBAC 授权） |
| 控制平面到混合节点 | 3 | API Server 代理（webhook 路径）、`exec` 和 `logs`、metrics-server | 代理请求来自云 VPC 中由 EKS 管理的 ENI |
| Kubernetes 外部的本地服务器 | 2 | 混合 Pod 和云 Pod 访问混合主机上的 `socat` | 服务器收到 172.17.x 和 10.0.x 的 Pod IP |
| 互联网 | 3 | 两个混合 Pod、一个云 Pod | 所有流量都经由单个云 NAT 网关离开，这是路径上唯一的地址转换 |
| Cilium 策略 | 3 | 对混合 Pod 设置 `fromCIDR: 10.0.0.0/16` | 混合 Pod 被阻止，云 Pod 获准，删除策略后恢复 |
| MTU、大容量传输 | 2 | 两个方向各传输 32 MiB，比较 sha256 | 一致。Pod MTU 为 9001，DF ping 发送 8500 字节数据包成功 |
| ALB IP 目标 | 1 | 两个混合 Pod | 健康 |
| PrivateLink | 8 | 见下文 | 全部通过 |

`fromCIDR` 策略正常工作也证明没有 SNAT。云 Pod 使用 VPC CNI，没有 Cilium 身份，因此策略只能通过 IP 范围匹配它们；只有 Pod IP 未发生变化时，这种匹配才会有效。

Pod MTU 为 9001，TGW 限制为 8500。TCP 没有问题，因为 TGW 会调整 MSS。对于没有 MSS 调整的协议（例如 UDP），以及 DX 或 VPN 路径，请单独检查路径 MTU。

### 首次运行时的三个失败项

| 症状 | 原因 | 修复方法 |
|---|---|---|
| hostNetwork Pod 无法解析 Service 名称 | hostNetwork Pod 使用节点 IP（172.18.x）调用 CoreDNS，而集群 SG 没有针对该范围的 53 端口规则 | 在集群 SG 中允许来自 `172.18.0.0/16` 的 UDP 和 TCP 53 |
| 本地服务器看到云 Pod 的节点 IP | VPC CNI 的 SNAT 排除列表包含 Pod 范围，但不包含本地节点范围 | 将 `172.18.0.0/16` 添加到 `AWS_VPC_K8S_CNI_EXCLUDE_SNAT_CIDRS` |
| 匿名 `GET /version` 返回 401 | EKS 1.36 只允许匿名请求访问健康检查端点 | 使用 `/livez` 或 `/readyz` 检查连通性 |

## 本地 Pod 通过 PrivateLink 调用 AWS API

为了让本地 Pod 调用 AWS API 时不经过互联网，在云 VPC 中放置接口端点，并通过 DX 或 VPN 访问它们。

```
hybrid Pod (172.17.x)
  -> CoreDNS -> VPC resolver: sts.<region>.amazonaws.com and s3.<region>.amazonaws.com resolve to endpoint ENIs (10.0.x)
  -> TGW (DX/VPN in production), source Pod IP preserved
  -> STS and S3 interface endpoints (2 AZs, private DNS)
```

混合 Pod 通过集群 DNS（CoreDNS）进行名称解析，然后查询 VPC 解析器，因此端点的私有 DNS 会直接生效。Kubernetes 外部的本地服务器需要使用 [Route 53 Resolver 入站端点](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-forwarding-inbound-queries.html)才能获得相同的解析结果。

### 组件

| 组件 | 设置 |
|---|---|
| STS 接口端点 | 已启用私有 DNS |
| S3 接口端点 | 已启用私有 DNS。**在没有 S3 网关端点的 VPC 中，设置 `DnsOptions.PrivateDnsOnlyForInboundResolverEndpoint: AllResolvers`。首次尝试未设置此项时失败**，并显示错误“要将 PrivateDnsOnlyForInboundResolverEndpoint 设置为 true，VPC 必须有网关端点”。 |
| 端点安全组 | 仅允许来自 `10.0.0.0/16`（VPC）和 `172.17.0.0/16`（混合 Pod）的 TCP 443。节点范围 `172.18.0.0/16` 刻意未包含 |
| IAM | 集群 OIDC 提供商、绑定到 ServiceAccount 的角色（IRSA） |
| 存储桶策略 | 仅当 `aws:SourceVpce` 为 S3 端点时，测试角色才获准访问 |

[S3 网关端点无法从本地网络使用](https://docs.aws.amazon.com/AmazonS3/latest/userguide/privatelink-interface-endpoints.html)；本地 Pod 需要使用接口端点。

下面的存储桶策略只会阻止测试角色通过端点以外的路径访问。其他主体（例如运维人员）不受影响。

```json
{
  "Sid": "TestRoleOnlyThroughEndpoint",
  "Effect": "Deny",
  "Principal": "*",
  "Action": "s3:*",
  "Resource": ["arn:aws:s3:::<bucket>", "arn:aws:s3:::<bucket>/*"],
  "Condition": {
    "StringNotEquals": {"aws:SourceVpce": "<s3-endpoint-id>"},
    "ArnEquals": {"aws:PrincipalArn": "<test-role-arn>"}
  }
}
```

### IRSA 和 Pod Identity

使用 IRSA 时，Pod 会通过其投射的令牌自行调用 STS `AssumeRoleWithWebIdentity`，因此令牌交换本身就会经过 STS 端点。如果集群 OIDC 提供商尚不存在，请先创建它。在 Pod 的 `env` 中设置 `AWS_STS_REGIONAL_ENDPOINTS=regional`，可使 SDK 使用区域 STS 名称，私有 DNS 会覆盖该名称。

EKS Pod Identity 在混合节点上需要[额外配置](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html)：在 nodeadm 配置中设置 `enableCredentialsFile`，并将 Pod Identity Agent 附加组件配置为 `{"daemonsets":{"hybrid":{"create":true}}}`。测试集群中的默认代理 DaemonSet 排除了混合节点，因此本次测试使用了 IRSA。

### 结果（8 项全部通过）

| 检查 | 结果 |
|---|---|
| 从混合 Pod 解析 `sts`、`s3` 和存储桶主机名 | 全部返回端点 ENI 地址（10.0.x） |
| 混合 Pod：`sts get-caller-identity`（IRSA） | 返回 Assumed-role ARN；令牌交换使用了 STS 端点 |
| 混合 Pod：`PutObject` | 成功。存储桶策略会阻止该角色通过端点以外的路径访问，因此请求经过了该端点 |
| 云 Pod：对同一对象执行 `GetObject` | 内容相同 |
| 来自同一节点上的 Pod 和 hostNetwork Pod 到 STS ENI:443 | Pod（172.17.x）收到 HTTP 302；hostNetwork（172.18.x）超时 |
| 在端点外部（工作站）使用同一角色 | 被 `aws:SourceVpce` 条件拒绝 |

Pod 的请求成功，而 hostNetwork Pod 被阻止，尽管它们都从同一个节点发出。**AWS 侧的安全组也能根据 Pod 范围区分本地 Pod**，这是没有 SNAT 最直接的证据。

## 链路中断时 DNS 会发生什么

通过在 TGW 路由表中为本地节点和 Pod 范围添加黑洞路由（`/17`），模拟了约 95 秒的 DX 或 VPN 中断。路由变更约 17 秒后生效。在每个混合节点上，一个探测 Pod 每秒解析一次本地 Service 名称和云 Service 名称，然后分别通过名称和 ClusterIP 调用本地 Service。中断期间，混合节点变为 `NotReady`，但其 Pod 仍在运行（探测日志没有间断）；在首次运行中，链路恢复后约 23 秒，节点重新变为 `Ready`。

| 配置 | 中断期间混合 Pod 的名称解析 | 对本地 Service 的调用 | 备注 |
|---|---|---|---|
| 默认配置：两个 CoreDNS 副本都在云节点上 | **每次查询都失败**（43 到 44 个样本中有 26 个失败） | ClusterIP 返回 200，按名称调用失败 | 本地网络内部的流量仍正常，名称解析失败 |
| 区域标签 + 3 个副本 + `PreferSameZone`（与文档示例不同） | 约有一半失败（76 到 80 个样本中有 38 到 44 个失败） | 按名称调用间歇性失败 | Cilium 忽略提示，仍将流量分配给无法访问的云 CoreDNS |
| 区域标签 + 4 个副本 + **`PreferClose`** + 强制区域分布 + 重启 Cilium | **0 次失败**（全部 96 到 97 个样本） | 按名称和 ClusterIP 调用均返回 200 | 云 Pod 的解析正常；只有它们对本地网络的调用失败，符合预期 |

每一步发现的原因如下：

1. **使用 AWS 文档中的值 `PreferClose`。Cilium 不会根据 `PreferSameZone` 执行相应操作。AWS** 示例使用 `trafficDistribution: PreferClose`。由于 `PreferClose` 在 Kubernetes 1.35 中已成为弃用别名，测试使用了较新的名称 `PreferSameZone`，导致约一半请求失败。在混合节点上，即使设置了 `kubeProxyReplacement: false`，ClusterIP 负载均衡也由 Cilium BPF 而不是 kube-proxy 执行。EndpointSlice 中有区域提示，但 `cilium-dbg bpf lb list` 仍列出了全部三个 CoreDNS 后端。使用 `trafficDistribution: PreferClose` 后，只剩两个本地后端。两个值对应的 EndpointSlice 提示看起来相同，因此请检查混合节点上 Cilium 中的后端列表。
2. **在节点加入时设置区域标签**。测试在稍后才添加标签，随后通过 `kubectl -n kube-system rollout restart ds/cilium` 重启了 Cilium；未检查不重启是否也能生效。在 nodeadm 配置中通过 kubelet `--node-labels=topology.kubernetes.io/zone=<name>` 加入节点，可以避免这一问题。
3. **没有 CoreDNS 的云 AZ 也会造成问题**。如果云 Pod 所在区域没有 CoreDNS，它会被分配到所有后端；中断期间，查询若落到本地 CoreDNS，就会失败。每个云 AZ 至少运行一个副本，并在本地至少运行一个副本。
4. **优选反亲和性不能保证 Pod 的放置位置**。CoreDNS 重启后，本地副本数曾一度降至一个。使用 `whenUnsatisfiable: DoNotSchedule` 的 `topologySpreadConstraints`，可以强制每个区域至少有一个副本。
5. **混合节点上的 CoreDNS 会绕过 PrivateLink**。它会转发到节点的解析器（本地 DNS），因此 `sts` 和 `s3` 会解析为公共地址。调用仍会通过 NAT 成功，表面上看起来运行正常，但 S3 请求被 `aws:SourceVpce` 存储桶策略拒绝，矩阵中有四项检查失败。解决方法是在云 VPC 中设置 Route 53 Resolver 入站端点，并在 CoreDNS 中配置 `amazonaws.com` 区块。在真实网络中，本地 DNS 服务器上的条件转发器也能实现相同效果。

最终的 CoreDNS 附加组件配置值（`aws eks update-addon --configuration-values`）：

```json
{
  "replicaCount": 4,
  "trafficDistribution": "PreferClose",
  "topologySpreadConstraints": [{
    "maxSkew": 1, "topologyKey": "topology.kubernetes.io/zone", "whenUnsatisfiable": "DoNotSchedule",
    "labelSelector": {"matchLabels": {"k8s-app": "kube-dns"}}
  }],
  "corefile": "...default .:53 block...\namazonaws.com:53 {\n    errors\n    cache 30\n    forward . <inbound endpoint IP 1> <inbound endpoint IP 2>\n}"
}
```

`corefile` 值会替换整个 Corefile，因此必须包含默认的 `.:53` 区块。更改 Corefile 后，一个混合节点上的 CoreDNS 副本延迟读取 ConfigMap，一段时间内仍使用旧配置响应；执行 `rollout restart deploy/coredns` 后问题解决。入站端点 SG 只向 VPC 范围和混合 Pod 范围开放端口 53。中断期间入站端点也无法访问，因此 AWS API 名称无法解析，不过此时端点本身也无法访问。

## 运维注意事项

- **CoreDNS 放置位置**：对于混合模式集群，AWS 建议在混合节点和云节点上至少各运行一个 CoreDNS 副本（[配置 CoreDNS 副本](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-webhooks.html)）。如上所测，要让它在中断期间发挥作用，区域标签、区域分布、`trafficDistribution` 和 Cilium `loadBalancer.serviceTopology: true` 都必须正确配置。更改后，应实际断开链路进行验证。
- **Webhook 和控制平面路径**：API Server 代理请求来自云 VPC 中由 EKS 管理的 ENI。要在混合节点上运行 webhook，Pod CIDR 必须可路由，并且本地防火墙必须允许包含这些 ENI 的 VPC 范围。
- **静态路由漂移**：重新加入的节点可能会获得不同的 Pod 网段。没有 BGP 时，需要在每次节点加入后执行路由协调步骤。
- **互联网出口**：此设置将本地默认路由指向云，因此所有流量都经由一个 NAT 网关离开。如果本地网络使用自己的互联网路径，该路径的 NAT 和防火墙策略必须识别 Pod 范围。
- **成本**：接口端点按每个 AZ 的每小时费用和处理的 GB 数计费。

## 测验

* [无 SNAT 的 Pod 连通性与 PrivateLink 测验](../quizzes/eks-hybrid-nodes/12-connectivity-validation-quiz.md)

## 参考资料

* [为混合节点配置 CNI](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html)：支持的网络模式、地址伪装、BGP 建议
* [为混合节点准备网络](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-networking.html)
* [为混合节点配置 webhook](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-webhooks.html)：CoreDNS 副本放置
* [为混合节点配置附加组件](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html)：Pod Identity Agent
* [网络断连时保持稳定的最佳实践](https://docs.aws.amazon.com/eks/latest/best-practices/hybrid-nodes-network-disconnection-best-practices.html)
* [适用于 Amazon S3 的 AWS PrivateLink](https://docs.aws.amazon.com/AmazonS3/latest/userguide/privatelink-interface-endpoints.html)
* [通过 AWS PrivateLink 访问 AWS 服务](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-access-aws-services.html)
* [Amazon ECR Public 上的 Amazon EKS Cilium Chart](https://gallery.ecr.aws/eks/cilium/cilium)：`1.18.13-1` 存在，`1.18.13-0` 不存在（通过 `helm show chart oci://public.ecr.aws/eks/cilium/cilium --version` 验证）（访问日期：2026-12-19）
* [Hybrid Nodes Gateway](10-hybrid-nodes-gateway.md)、[网络配置](02-network-configuration.md)、[网络隔离安全审查](11-network-separation-security.md)
