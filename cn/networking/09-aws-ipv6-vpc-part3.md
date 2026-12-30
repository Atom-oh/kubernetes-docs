# AWS IPv6 与 VPC 连接（第 3 部分）：VPC、混合连接和服务连接

> **最后更新**：2026 年 12 月 30 日

本页记录 VPC 到 VPC 和本地网络连接、私有端点、负载均衡器及 DNS 的 IPv6 支持情况和限制。不重复介绍 IPv4 设计；请参阅[跨组织 VPC 连接](05-cross-org-vpc-connectivity.md)和 [WAN 与混合连接设计](expert/07-wan-hybrid-connectivity.md)。支持情况会发生变化，请查看 [IPv6 支持列表](https://docs.aws.amazon.com/vpc/latest/userguide/aws-ipv6-support.html)及其链接的文档。CLI 命令均为**未经运行的示例**。

![从双栈 VPC 到其他 VPC（对等连接、Transit Gateway、Cloud WAN）、本地网络（VPN、Direct Connect）、服务（VPC 端点、PrivateLink）和客户端（ELB、Route 53）的 IPv6 路径。](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part3-0.svg)

## 1. 概要

| 连接 | IPv6 | 主要限制 |
|---|---|---|
| VPC 对等连接 | 支持（同一区域和跨区域） | 两端都需要配置路由；CIDR 不能重叠 |
| Transit Gateway | 支持 | VPC 附件的 IPv6 支持默认设置为 `disable` |
| Cloud WAN | 支持 | VPC 附件上的 `Ipv6Support` 选项 |
| Site-to-Site VPN | 支持 | 仅支持 Transit Gateway 和 Cloud WAN，不支持虚拟私有网关 |
| Direct Connect | 支持 | 在 VIF 上添加 IPv6 BGP 会话；对等地址由 AWS 分配 |
| 接口端点 | 取决于服务是否支持 | 选择端点 IP 地址类型 |
| 网关端点（S3、DynamoDB） | 支持 | 只有 IP 地址类型为 `ipv6` 或 `dualstack` 时才使用 IPv6 前缀列表 |
| ALB / NLB / GWLB | 双栈 | Classic Load Balancer 在 VPC 中不支持 IPv6 |
| Route 53 | AAAA、PTR、别名、运行状况检查 | DNS 解析与网络可达性是两回事 |

## 2. VPC 对等连接

一个对等连接可以同时承载 IPv4 和 IPv6。为两个 VPC 关联 IPv6 CIDR，并添加指向对等连接的路由，以路由到对等端的 IPv6 CIDR。只添加 IPv6 路由即可实现仅 IPv6 连通性。

- IPv4 或 IPv6 CIDR 重叠都会导致无法建立对等连接。**即使只需要 IPv6，IPv4 CIDR 重叠也会导致无法建立对等连接。**
- 不支持传递式对等连接。
- 无法查询对等 VPC 中的 Amazon DNS 服务器。

([VPC 对等连接限制](https://docs.aws.amazon.com/vpc/latest/peering/vpc-peering-basics.html))

## 3. Transit Gateway

[VPC 附件上的 IPv6 支持](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-vpc-attachments.html)默认设置为 `disable`。启用后，附件子网中的 Transit Gateway ENI 会获得 IPv6 地址；配置路由传播后，VPC IPv6 CIDR 会传播到 Transit Gateway 路由表。

此设置**不是数据包过滤器**。即使禁用该设置，仍然可以创建静态 IPv6 路由；如果 VPC 路由表将 IPv6 流量发送到 Transit Gateway，流量也可以进入。请通过路由、NACL 和 SG 阻止流量。

```bash
# Example, not run
aws ec2 modify-transit-gateway-vpc-attachment \
  --transit-gateway-attachment-id tgw-attach-EXAMPLE --options Ipv6Support=enable
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block 2001:db8:2000::/56 --transit-gateway-id tgw-EXAMPLE
```

- 附件子网需要有 IPv6 CIDR，且不能使用仅含 IPv6 的子网创建附件（[VPC 附件](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-vpc-attachments.html)）。
- 为现有附件添加 IPv6 后，请检查 IPv6 支持设置，并确认 Transit Gateway ENI 确实获得了 IPv6 地址。我们尚未确认该地址是否始终会自动分配。
- Transit Gateway 对等连接支持 IPv6 路由，可通过对等连接配置静态路由。
- 对于进入 VPC 和 Connect 附件的流量，Transit Gateway 会生成 Packet Too Big 消息。它不支持在 VPN、Direct Connect 或对等附件上使用 PMTUD（[配额](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html)）。

## 4. AWS Cloud WAN

Cloud WAN 支持 IPv4 和 IPv6。VPC 附件不能只使用 IPv6 子网（[VPC 附件](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cloudwan-vpc-attachment.html)）。创建 VPC 附件时设置 [`Ipv6Support` 选项](https://docs.aws.amazon.com/networkmanager/latest/APIReference/API_CreateVpcAttachment.html)，并检查网段和 VPC 路由表中的 IPv6 路由。有关 Connect 附件内部 CIDR 等详细信息，请参阅 [Cloud WAN 文档](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cloudwan-create-policy-version.html)。我们尚未确认省略此选项时的默认值。

```bash
# Example, not run (you supply the variables)
aws networkmanager create-vpc-attachment --core-network-id core-network-EXAMPLE \
  --vpc-arn "$VPC_ARN" --subnet-arns "$SUBNET_ARN_A" "$SUBNET_ARN_C" \
  --options Ipv6Support=true
```

## 5. Site-to-Site VPN

VPN 会分别选择隧道外层地址和内层数据包所使用的 IP 版本（[IPv4 和 IPv6 流量](https://docs.aws.amazon.com/vpn/latest/s2svpn/ipv4-ipv6.html)）。

| 外层 / 内层 | 虚拟私有网关 | Transit Gateway、Cloud WAN |
|---|---|---|
| IPv4 / IPv4 | 是 | 是 |
| IPv4 / IPv6 | 否 | 是 |
| IPv6 / IPv6 | 否 | 是 |
| IPv6 / IPv4 | 否 | 是 |

- 一个 VPN 连接**不能同时承载**内层 IPv4 和 IPv6。如果两者都需要，请创建两个连接。
- 不能将现有连接改为 IPv6；请创建新连接。
- 使用 IPv6 外层地址时，客户网关需要在两个隧道上都配置 IPv6。私有 IP VPN 不支持 IPv6 外层地址。
- Site-to-Site VPN 不支持 PMTUD（[限制](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPC_VPN.html)）；请通过 MSS 钳制或类似方式处理 MTU。
- [VPN 常见问题](https://aws.amazon.com/vpn/faqs/)中仍保留着一条较早的说明，称隧道端点仅支持 IPv4。本表依据《用户指南》。

## 6. Direct Connect

一个虚拟接口可以有一个 IPv4 BGP 会话和一个 IPv6 BGP 会话。不能指定 IPv6 对等地址；AWS 会分配一个 `/125`。不支持多协议 BGP，因此每个地址族都需要独立的会话（[添加 BGP 对等体](https://docs.aws.amazon.com/directconnect/latest/UserGuide/add-peer-to-vif.html)）。

```bash
# Example, not run: no addresses are given for an IPv6 peer
aws directconnect create-bgp-peer --virtual-interface-id dxvif-EXAMPLE \
  --new-bgp-peer asn=65010,addressFamily=ipv6
```

有关前缀配额和 VIF 设计，请参阅 [WAN 章节](expert/07-wan-hybrid-connectivity.md)。请留意一种常见错误：在创建 IPv6 BGP 会话时只配置一条路径，却让 IPv4 具备冗余。

## 7. VPC 端点和 PrivateLink

[接口端点](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-access-aws-services.html)的 IP 地址类型必须符合服务支持情况和子网配置。

| IP 地址类型 | 允许使用的条件 |
|---|---|
| `ipv4` | 所有选定子网都有 IPv4 |
| `ipv6` | 所有选定子网都仅有 IPv6 |
| `dualstack` | 所有选定子网都有 IPv4 和 IPv6 |

- 某项服务可能在其 PrivateLink 端点上支持 IPv6，但不支持其公有端点，反之亦然。请逐项检查服务。
- 端点 ENI 的 IPv6 地址无法从互联网访问（`denyAllIgwTraffic`）。
- DNS 记录的 IP 类型决定返回 A 记录、AAAA 记录还是两者都返回。
- [网关端点](https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-endpoints.html)会根据其 IP 地址类型添加前缀列表路由。选择 `ipv6`（所有选定子网都仅有 IPv6）或 `dualstack`（所有选定子网都有 IPv4 和 IPv6）时，才会添加 IPv6 路由。若要获取 IPv6 记录，请使用双栈端点，例如 `s3.dualstack.<region>.amazonaws.com`，或设置 DNS 记录 IP 类型。使用仅支持 IPv4 的网关端点时，发往 AAAA 地址的流量不会经过该端点。DynamoDB 的 DNS 记录 IP 类型无法更改。
- 若要让你**提供的**端点服务接受 IPv6，其 NLB 必须为双栈；目标可以继续使用 IPv4（[配置端点服务](https://docs.aws.amazon.com/vpc/latest/privatelink/configure-endpoint-service.html)）。

## 8. Elastic Load Balancing

客户端到负载均衡器（负载均衡器 IP 地址类型）以及负载均衡器到目标（目标组 IP 地址类型）使用的 IP 地址类型分别选择（[ELB 的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html)）。

| 负载均衡器 | `ipv4` | `dualstack` | `dualstack-without-public-ipv4` |
|---|---|---|---|
| ALB | 是 | 是 | 是（内部方案除外） |
| NLB | 是 | 是 | 否 |
| GWLB | 是 | 是 | 否 |
| Classic | 是 | 在 VPC 中不支持 | 否 |

- `ipv6` 目标组要求负载均衡器为双栈，且目标使用 IPv6。保留 IPv4 目标组，可以在不更改后端的情况下让客户端使用 IPv6。不过，双栈负载均衡器上的 UDP 监听器不能使用 IPv4 目标组（[NLB 目标组](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-target-groups.html)）；而且，当 NLB 将 IPv6 客户端的流量转发到 IPv4 目标时，目标看到的是 NLB 私有 IP，而不是客户端地址（[属性](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/edit-target-group-attributes.html)）。
- 双栈 NLB 要使用 UDP 监听器，必须设置 IPv6 源 NAT 前缀（[创建 NLB](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/create-network-load-balancer.html)）。
- 如果负载均衡器安全组没有 IPv6 入站规则，只有 IPv6 客户端会连接失败。对于内部负载均衡器，请将 VPC 或本地网络的 IPv6 前缀用作来源。
- 互联网网关无法访问内部双栈负载均衡器；对等连接、Transit Gateway、Direct Connect 和 VPN 路径则不受此限制。
- 在 `X-Forwarded-For` 中，客户端地址会显示为 IPv6，因此请检查应用程序中的 IP 解析和速率限制键。

```bash
# Example, not run: make an internal ALB dualstack
aws elbv2 set-ip-address-type --load-balancer-arn "$INTERNAL_ALB_ARN" \
  --ip-address-type dualstack
```

## 9. Route 53

- 同时提供 IPv4 和 IPv6 的目标需要 `A` 和 `AAAA` 两种记录。对于 ELB，请创建别名 `A` 记录和别名 `AAAA` 记录。
- 在 `ip6.arpa` 下按每个十六进制位创建反向 `PTR` 记录。运行状况检查可以测试通过 IP 地址指定的 IPv6 端点；通过域名指定的检查则仅使用 IPv4（[Route 53 常见问题](https://aws.amazon.com/route53/faqs/)）。
- [Route 53 Resolver 端点](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-dual-stack-and-ipv6-only-support-for-amazon-route-53-resolver-endpoints/)支持双栈和仅 IPv6。对于仅支持 IPv6 的本地网络，请检查端点的 IP 版本和防火墙配置。
- DNS64 是[第 2 部分](09-aws-ipv6-vpc-part2.md)中的子网设置。返回 AAAA 记录并不意味着网络路径畅通：如果客户端优先选择 AAAA，缺少 IPv6 路由或 SG 规则就会导致延迟或连接失败，而 IPv4 不会出现这种情况。

## 复习问题

[第 3 部分测验](../quizzes/networking/09-aws-ipv6-vpc-part3-quiz.md)

上一部分：[第 2 部分](09-aws-ipv6-vpc-part2.md) · 下一部分：[第 4 部分：EKS IPv6](09-aws-ipv6-vpc-part4.md)
