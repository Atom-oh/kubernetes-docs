# AWS IPv6 和 VPC 连接性第 2 部分：VPC 中的 IPv6

> **最近更新**：2026 年 12 月 30 日

本页介绍在 VPC 中添加 IPv6 时涉及的子网类型、地址来源、路由、访问仅支持 IPv4 的目标以及访问控制。最后一节是安全团队的检查清单。协议基础知识见[第 1 部分](09-aws-ipv6-vpc-part1.md)。CLI 命令均为**未运行的示例**。

## 1. 子网类型

VPC 必须具有 IPv4 CIDR，且不能在 VPC 层级关闭 IPv4；IPv6 是在此基础上添加的。VPC 中的每个子网都属于以下三种类型之一。

| 类型 | 地址 | 要求 |
|---|---|---|
| 仅 IPv4 | IPv4 | 传统配置 |
| 双栈 | IPv4 + IPv6 | 两种协议彼此独立；需分别配置路由、SG 和 NACL |
| 仅 IPv6 | IPv6 | 仅适用于 EC2 Nitro 实例；操作系统和 AMI 必须能够在没有 VPC IPv4 地址的情况下运行 |

CIDR 大小规则（[VPC CIDR 块](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-cidr-blocks.html)，[子网 CIDR 块](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html)）：

- VPC：最多五个 IPv6 CIDR，大小为 `/44`–`/60`，以 4 位为步长。
- 子网：`/44`–`/64`，以 4 位为步长。
- 子网 CIDR 的**前四个和最后一个**地址不可用。`<subnet prefix>::1`（例如 `2001:db8:1234:1a00::1`）是 VPC 路由器；该路由器也可通过 EUI-64 链路本地地址和 `fe80:ec2::1` 访问。

仅 IPv6 子网中的实例仍会获得 IPv4 链路本地地址（`169.254.0.0/16`），并且可以使用 VPC 内服务的 IPv4 链路本地端点（[子网](https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html)）。Nitro 实例还可以使用下面的 ULA 端点。

| 服务 | IPv6 地址 | 说明 |
|---|---|---|
| 实例元数据服务 | `fd00:ec2::254` | 在实例上启用 IMDS IPv6 端点（运行中的实例使用 `--http-protocol-ipv6 enabled`，启动时使用 `HttpProtocolIpv6=enabled`）（[新实例](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-new-instances.html)，[现有实例](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-existing-instances.html)） |
| Route 53 Resolver | `fd00:ec2::253` | Nitro 实例 |
| Amazon 时间同步服务 | `fd00:ec2::123` | Nitro 实例（[文档](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configure-ec2-ntp.html)） |

要接收 IPv6，VPC 和子网都需要 IPv6 CIDR，并且子网必须自动分配地址，或者在启动时或 ENI 上指定地址。该地址在停止/启动后仍会保留，并在终止实例时释放（[EC2 IP 寻址](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-instance-addressing.html)）。

## 2. 地址来源：Amazon 提供、BYOIP、IPAM

如果 AWS 可以将某个地址通告到互联网，AWS 就称其为**公有 IPv6**；如果不能通告，也无法通告，则称其为**私有 IPv6**（[IP 寻址](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-ip-addressing.html)）。这与 RFC 中 GUA/ULA 的划分并不相同：GUA 也可以是私有地址。

| 来源 | 公有/私有 | 特性 |
|---|---|---|
| Amazon 提供 | 公有 | 在 VPC 上请求时分配 `/56`。你不能选择地址范围，解除关联后也不应指望再次获得相同范围 |
| IPAM 中 Amazon 自有的池 | 公有 | 池中包含供多个 VPC 共享的连续 CIDR。[VPC 常见问题](https://aws.amazon.com/vpc/faqs/)指出，分配以 `/52` 为步长开始 |
| BYOIPv6 | 公有或私有 | 自带前缀。可公开通告的池最小为 `/48`，且需要 ROA；不可通告的池最小可到 `/60`（[EC2 BYOIP](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-byoip.html)） |
| IPAM 私有 IPv6 | 私有 | ULA 或自有 GUA，只能通过 IPAM 使用，且不收费 |

关于不可通告 BYOIP 的最小大小，不同文档说法不一：EC2 用户指南称为 `/60`，而 API 参考和（历史资料）[AWS 上的 IPv6 白皮书](https://docs.aws.amazon.com/pdfs/whitepapers/latest/ipv6-on-aws/ipv6-on-aws.pdf)称为 `/56`。配置前请先确认。

私有 IPv6 的限制：

- ULA 范围为 `fd80::/9` 中的 `/9`–`/60`。`fd00::/16` 由 Amazon 保留。
- 不能将不属于你的 GUA 用作私有地址，而且必须在 IPAM 中启用私有 GUA 配置。
- 私有地址即使配置了互联网网关或仅出站互联网网关，也无法访问互联网；流量会在 IGW 边缘被丢弃。要访问互联网，必须经过具有公有 IPv6 的资源。

## 3. 路由表和网关

将 IPv6 CIDR 与 VPC 关联后，系统会为其创建一条 `local` 路由。其余路由需要自行添加。IPv4 和 IPv6 路由彼此独立。

![公有双栈子网将 ::/0 指向互联网网关，私有双栈子网将 ::/0 指向仅出站互联网网关。仅 IPv6 子网将 ::/0 指向仅出站互联网网关，并将 64:ff9b::/96 指向公有子网中的 NAT 网关。](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part2-0.svg)

| 目标地址 | 目标 | 含义 |
|---|---|---|
| `2001:db8:1234:1a00::/56` | `local` | VPC 内部 |
| `::/0` | 互联网网关 | 双向；互联网可以发起连接 |
| `::/0` | 仅出站互联网网关 | 从 VPC 发起的连接及其响应 |
| `64:ff9b::/96` | NAT 网关 | NAT64 |

使用 IPv6 时，互联网网关不会转换地址；互联网看到的是实例地址。因此，公有子网和私有子网的区别在于**路由目标**，而非地址形式；实际访问由 SG 和 NACL 决定。

### 仅出站互联网网关

[仅出站互联网网关](https://docs.aws.amazon.com/vpc/latest/userguide/egress-only-internet-gateway.html)仅适用于 IPv6，且具备有状态特性。它会阻止从互联网发起的 IPv6 连接。你不能将安全组附加到该网关；应使用子网 NACL 控制流量。网关本身免费，但数据传输会收费。IPv4 的等效组件是 NAT 网关。

```bash
# Example, not run
aws ec2 create-egress-only-internet-gateway --vpc-id vpc-EXAMPLE
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block ::/0 \
  --egress-only-internet-gateway-id eigw-EXAMPLE
```

## 4. NAT64 和 DNS64

要让仅 IPv6 的工作负载访问仅支持 IPv4 的目标，需要配合使用两项功能（[DNS64 和 NAT64](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-nat64-dns64.html)）。

1. **DNS64**：子网设置。如果域名有 AAAA 记录，则原样返回；否则，Route 53 Resolver 会在 IPv4 地址前加上 `64:ff9b::/96` 前缀，合成一条 AAAA 记录，例如 `192.0.2.10` → `64:ff9b::c000:20a`。
2. **NAT64**：内置于 NAT 网关，无需开启。发往 `64:ff9b::/96` 的数据包会使用 NAT 网关的 IPv4 地址作为源地址，并将最后 32 位作为 IPv4 目标地址。NAT 网关所在子网不需要配置为双栈。

```bash
# Example, not run
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block 64:ff9b::/96 --nat-gateway-id nat-EXAMPLE
aws ec2 modify-subnet-attribute --subnet-id subnet-EXAMPLE --enable-dns64
```

注意事项：

- DNS64 会应用于子网中的**每个资源**。
- IPv4 字面地址（`http://192.0.2.10/`）会绕过 DNS，因此不会合成地址，连接会失败。
- 如果使用自己的 DNS 解析器，该解析器必须执行 DNS64（[RFC 6147](https://www.rfc-editor.org/rfc/rfc6147)）。
- 对于本地 IPv4 目标，请使用 Route 53 Resolver 出站端点和 NAT 网关路径（包括私有 NAT）。
- 使用 NAT64 的子网上的 SG 和 NACL 必须允许 `64:ff9b::/96` 流量（[DNS64 和 NAT64](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-nat64-dns64.html)）。
- NAT 网关会产生按小时计费和处理费用。通过仅出站互联网网关或 VPC 端点直接访问支持 IPv6 的目标，可以避免 NAT 处理费用。

## 5. 安全组和 NACL

规则按 IP 版本评估。`0.0.0.0/0` 规则不允许 IPv6，`::/0` 也不允许 IPv4。

| 对象 | 具有 IPv6 CIDR 的 VPC 中的默认设置 |
|---|---|
| 默认安全组 | 会添加针对 `::/0` 的允许所有出站流量规则；新建的安全组默认也允许所有出站流量 |
| 默认 NACL | 会添加入站和出站 `::/0` 允许规则，但如果你已修改某个方向（入站或出站）的规则，则该方向不会添加此规则 |
| 自定义 NACL | 不会添加任何规则；需要自行编写 IPv6 规则 |

（[默认安全组](https://docs.aws.amazon.com/vpc/latest/userguide/default-security-group.html)，[默认网络 ACL](https://docs.aws.amazon.com/vpc/latest/userguide/default-network-acl.html)）

### ICMPv6

- **NACL** 是无状态的，因此需要配置 ICMPv6（协议 58）规则。至少允许入站和出站的 Packet Too Big（类型 2）。限制严格的自定义 NACL 很容易漏掉此项，以及响应所需的临时端口。AWS 的 [PMTUD 和 NACL 页面](https://docs.aws.amazon.com/vpc/latest/userguide/path_mtu_discovery.html)仅通过 IPv4 示例说明了规则设置步骤。
- **安全组**：根据 [EC2 MTU 页面](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html)，如果连接由系统自动跟踪（例如 NAT 网关、负载均衡器、仅出站互联网网关等）、未被跟踪，或允许入站 ICMP，则可以接收 PMTUD 响应。如果需要显式规则，请使用范围较窄的源地址，例如 VPC CIDR 或本地前缀。不要将安全组对 `::/0` 开放。[连接跟踪页面](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-connection-tracking.html)列出了仅出站互联网网关的自动跟踪，并将 Network Load Balancers 列为负载均衡器之一。
- SG 和 NACL 不会过滤与 Amazon DNS、DHCP、实例元数据、Amazon 时间同步服务以及 VPC 路由器所用保留地址之间的流量（[安全组](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html)，[网络 ACL](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html)）。这些页面提到“DHCP”，但未提及 DHCPv6。我们尚未确认这些规则如何应用于 NDP。

## 6. 安全检查（蓝队）

一旦启用 IPv6，针对 IPv4 编写的控制措施就会留下安全缺口。以下查询命令均为只读示例，且未运行。

### 6.1 `::/0` 路由

```bash
aws ec2 describe-route-tables \
  --query "RouteTables[].{id:RouteTableId,r:Routes[?DestinationIpv6CidrBlock=='::/0']}[?length(r)>\`0\`]" \
  --output json
```

- 目标为 `igw-` 表示存在从互联网进入该子网的路径。请确认该子网确实应该是公有子网。
- 私有子网中的 `::/0` 通常应指向 `eigw-`。如果通过 Transit Gateway 或防火墙端点出站，请确认目标符合预期。
- 向一个仅使用 NAT 处理 IPv4 的私有子网添加 IPv6 时，请确保它没有关联到公有路由表。
- 指向 IGW 的其他宽泛前缀路由（例如 `2000::/3`）也有相同效果。

### 6.2 安全组中的 `::/0`

```bash
aws ec2 describe-security-group-rules \
  --query 'SecurityGroupRules[?IsEgress==`false` && CidrIpv6==`"::/0"`].[GroupId,IpProtocol,FromPort,ToPort]' \
  --output table
```

- 入站 `::/0` 属于需要调查的问题。只检查 `0.0.0.0/0` 的规则（自定义 AWS Config 规则、IaC 扫描器策略等）可能会漏掉 IPv6。
- 还要检查前缀列表中的 IPv6 CIDR，以及 `/1` 等非常宽泛的前缀。
- 出站 `::/0` 是默认设置。对于需要控制数据外泄的工作负载，应限制出站流量。

### 6.3 带有 IPv6 地址的资源

```bash
aws ec2 describe-subnets \
  --query 'Subnets[?length(Ipv6CidrBlockAssociationSet)>`0`].[SubnetId,VpcId,AssignIpv6AddressOnCreation]' --output table
aws ec2 describe-network-interfaces \
  --query 'NetworkInterfaces[?length(Ipv6Addresses)>`0` || Ipv6Prefixes].[NetworkInterfaceId,InterfaceType,SubnetId]' \
  --output table
```

- 绑定到 `[::]` 的服务也会通过 IPv6 对外开放。请检查管理端口的监听地址。
- 内部 ALB 和 NLB 上的 `ipv6.deny_all_igw_traffic` 默认值为 `true`。它不会阻止通过对等连接、Transit Gateway、Direct Connect 或 VPN 传输的流量。
- [VPC Block Public Access](https://aws.amazon.com/blogs/networking-and-content-delivery/best-practices-for-securing-your-ipv6-infrastructure-on-aws-using-vpc-block-public-access/) 无论路由和 SG 如何配置，都会阻止互联网网关和仅出站互联网网关流量；可选择双向模式或仅入站模式。

### 6.4 仅出站互联网网关

```bash
aws ec2 describe-egress-only-internet-gateways \
  --query 'EgressOnlyInternetGateways[].[EgressOnlyInternetGatewayId,Attachments[0].VpcId]' \
  --output table
```

- 仅出站网关只会阻止**由入站连接发起的连接**，不会限制出站目标。要控制出站域名，需要使用 [AWS Network Firewall](https://docs.aws.amazon.com/network-firewall/latest/developerguide/what-is-aws-network-firewall.html) 或代理。
- IPv6 地址不会隐藏在 NAT 后面，因此外部日志会记录工作负载地址。

### 6.5 VPC Flow Logs

当 ENI 有多个地址时，默认（版本 2）格式中的 `dstaddr` 可能与原始数据包地址不同。当前文档对此描述的是辅助 IPv4 地址；我们尚未确认其中关于辅助 IPv6 地址的行为。请使用自定义格式中的 `pkt-srcaddr`/`pkt-dstaddr` 保留原始地址（[流日志记录](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html)，[限制](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs-limitations.html)）。Flow Logs 不会记录发往 Amazon DNS、DHCP、默认 VPC 路由器以及其他某些目标的流量。

| 字段 | 对 IPv6 的重要性 |
|---|---|
| `type` | `IPv4` / `IPv6` / `EFA` |
| `pkt-srcaddr`, `pkt-dstaddr` | 原始数据包地址（Pod、NAT） |
| `protocol` | `58` 表示 ICMPv6 |
| `flow-direction` | 相对于接口的 `ingress` / `egress` |
| `traffic-path` | 出站路径（IGW、对等连接等） |
| `action` | `ACCEPT` / `REJECT` |
| `tcp-flags` | 发起方（SYN=2，SYN-ACK=18） |

```bash
# Example, not run
aws ec2 create-flow-logs --resource-type VPC --resource-ids vpc-EXAMPLE \
  --traffic-type ALL --log-destination-type cloud-watch-logs \
  --log-group-name /vpc/flowlogs/example --deliver-logs-permission-arn "$FLOW_LOG_ROLE_ARN" \
  --log-format '${version} ${interface-id} ${type} ${srcaddr} ${dstaddr} ${pkt-srcaddr} ${pkt-dstaddr} ${srcport} ${dstport} ${protocol} ${tcp-flags} ${flow-direction} ${traffic-path} ${action} ${start} ${end} ${log-status}'
```

以下记录是为便于说明而编写的，并非真实日志：来自外部地址的 TCP 22 SYN 被拒绝。

```text
5 eni-EXAMPLE IPv6 2001:db8:ffff::9 2001:db8:1234:1a01::15 2001:db8:ffff::9 2001:db8:1234:1a01::15 50122 22 6 2 ingress - REJECT 1798600000 1798600060 OK
```

### 6.6 其他缺口

- AWS WAF 使用独立的 IPv4 和 IPv6 IP 集；IP 集不能包含 `0.0.0.0/0` 或 `::/0`。
- 只列出 IPv4 范围的 IAM `aws:SourceIp` 条件，对 IPv6 请求的处理方式会有所不同。
- 请确认 SIEM 检测规则、允许列表和本地防火墙能够解析并规范化 IPv6 地址。

## 复习问题

[第 2 部分测验](../quizzes/networking/09-aws-ipv6-vpc-part2-quiz.md)

上一部分：[第 1 部分](09-aws-ipv6-vpc-part1.md) · 下一部分：[第 3 部分：连接性](09-aws-ipv6-vpc-part3.md)
