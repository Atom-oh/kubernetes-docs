# AWS IPv6 和 VPC 连接（第 1 部分）：IPv6 寻址与协议

> **最后更新**：2026 年 12 月 30 日

本页介绍在 AWS VPC 中应用 IPv6 之前需要了解的地址架构和链路本地行为。协议行为基于 RFC，AWS 行为基于 AWS 官方文档。本系列中的 CLI 命令仅用于演示语法，**并未实际运行**。未创建任何 AWS 资源。

| 部分 | 主题 |
|---|---|
| **第 1 部分** | 地址格式和类型、前缀与子网划分、ICMPv6、NDP、SLAAC、DHCPv6、PMTUD |
| [第 2 部分](09-aws-ipv6-vpc-part2.md) | 双栈和仅 IPv6 子网、地址来源、路由、NAT64 和 DNS64、安全组和 NACL、安全检查 |
| [第 3 部分](09-aws-ipv6-vpc-part3.md) | 对等连接、Transit Gateway、Cloud WAN、VPN、Direct Connect、PrivateLink、ELB、Route 53 |
| [第 4 部分](09-aws-ipv6-vpc-part4.md) | EKS IPv6 集群 |

[网络基础知识第 1 部分](../basics/06-network-fundamentals-part1.md)简要介绍了 IPv6，将其列为 25 种协议之一。

## 1. IPv6 地址格式

IPv6 地址为 128 位，写成由 `:` 分隔的八组 16 位十六进制数。[RFC 4291](https://www.rfc-editor.org/rfc/rfc4291) 定义了表示法，[RFC 5952](https://www.rfc-editor.org/rfc/rfc5952) 定义了推荐的规范形式。

| 规则 | 示例 |
|---|---|
| 完整形式 | `2001:0db8:1234:1a01:0000:0000:0000:0015` |
| 每组省略前导零 | `2001:db8:1234:1a01:0:0:0:15` |
| 将一段连续的零组替换为 `::`，且只能替换一次 | `2001:db8:1234:1a01::15` |
| 十六进制字母使用小写 | `fe80::1` |
| 单个零组不要使用 `::` | `2001:db8:0:1:1:1:1:1` |
| 有多个候选项时使用最长的一段；若长度相同，则使用第一段 | `2001:db8::1:0:0:1` |
| 在 URL 或端口中使用方括号 | `https://[2001:db8::15]:443/` |

同一个地址可以写成多个字符串。在日志搜索和允许列表中，应将地址作为地址类型（例如 Python 的 `ipaddress`）进行比较，而不是比较字符串。

```python
import ipaddress
a = ipaddress.ip_address("2001:0DB8:1234:1A01:0000:0000:0000:0015")
b = ipaddress.ip_address("2001:db8:1234:1a01::15")
print(a == b, a.compressed)   # True 2001:db8:1234:1a01::15
```

## 2. 地址类型

IPv6 没有广播。数据传递方式包括**单播**（一个接口）、**多播**（组内的每个接口）或**任播**（共享一个地址的接口中距离最近的接口）。任播没有自己的地址范围，而是从单播地址空间中分配。

| 类型 | 范围 | 作用域和用途 |
|---|---|---|
| 全球单播（GUA） | `2000::/3`（当前 IANA 分配） | 可在互联网上路由 |
| 唯一本地地址（ULA） | `fc00::/7`，实际使用 `fd00::/8` | 私有网络。[RFC 4193](https://www.rfc-editor.org/rfc/rfc4193) 要求使用随机的 40 位 Global ID |
| 链路本地 | `fe80::/10` | 仅在单条链路上有效；路由器不会转发 |
| 多播 | `ff00::/8` | 组播传递 |
| 环回 | `::1/128` | 主机自身 |
| 未指定 | `::/128` | 尚无地址 |
| 文档专用 | `2001:db8::/32`、`3fff::/20` | 仅用于示例（[RFC 3849](https://www.rfc-editor.org/rfc/rfc3849)、[RFC 9637](https://www.rfc-editor.org/rfc/rfc9637)） |
| NAT64 知名前缀 | `64:ff9b::/96` | 在 IPv6 中嵌入 IPv4 地址（[RFC 6052](https://www.rfc-editor.org/rfc/rfc6052)） |
| IPv4 映射地址 | `::ffff:0:0/96` | 在双栈套接字 API 中表示 IPv4 对端 |

一个接口通常有多个地址：至少有一个链路本地地址，此外还有 GUA 或 ULA 地址，以及它加入的多播组。每个接口都使用 `fe80::/64` 作为链路本地地址，因此需要使用 `fe80::1%eth0` 这样的区域 ID 来选择接口。

多播地址以 `ff` 开头，后接 4 位标志和 4 位作用域。作用域 `2` 表示链路本地，`5` 表示站点本地，`e` 表示全局。

| 多播地址 | 目标 |
|---|---|
| `ff02::1` | 链路上的所有节点 |
| `ff02::2` | 链路上的所有路由器 |
| `ff02::1:2` | DHCPv6 中继代理和服务器 |
| `ff02::1:ffXX:XXXX` | 请求节点多播地址：由单播地址的末 24 位构成的组 |

## 3. 前缀与子网划分

前缀写作 `address/length`，其中长度表示网络位的数量。LAN 网段通常使用 `/64`，因为许多链路类型上的 SLAAC 都假定接口 ID 为 64 位。与 IPv4 不同，不要通过计算主机数量来缩小子网；应根据**所需子网数量**来选择父前缀。

![将 128 位地址 2001:db8:1234:1a01::15 划分为一个 /56 VPC CIDR、一个 8 位子网 ID 和一个 64 位接口 ID。一个 /56 可产生 256 个 /64 子网。](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part1-0.svg)

一个父前缀 `/N` 包含 `2^(64-N)` 个 `/64` 子网。

| 父前缀 | `/64` 子网数量 |
|---|---|
| `/60` | 16 |
| `/56` | 256 |
| `/52` | 4,096 |
| `/48` | 65,536 |
| `/44` | 1,048,576 |

将 `2001:db8:1234:1a00::/56` 划分后，会得到从 `2001:db8:1234:1a00::/64` 到 `2001:db8:1234:1aff::/64` 的子网。按 4 位（半字节）边界划分时，每个十六进制数字都构成一个层级。如果 `1a0x` 用于公有、`1a1x` 用于私有、`1a2x` 用于数据，那么路由表和防火墙可以分别用一个 `/60` 匹配每个层级。反向 DNS（`ip6.arpa`）也按半字节委派。

扫描整个 IPv6 子网并不现实，但这并不构成访问控制：地址可能通过 DNS、日志和顺序分配而泄露。

## 4. ICMPv6

ICMPv6（[RFC 4443](https://www.rfc-editor.org/rfc/rfc4443)）使用值为 58 的下一个首部字段。它不仅承载错误消息，还用于地址解析和路由器发现，因此，采用 IPv4 风格的“阻止所有 ICMP”规则会直接破坏通信。

| 类型 | 名称 | 用途 |
|---|---|---|
| 1 | 目的地不可达 | 目的地不可达 |
| 2 | 数据包过大 | PMTUD |
| 3 | 超时 | 达到跳数限制 |
| 4 | 参数问题 | 首部错误 |
| 128 / 129 | 回显请求 / 应答 | 可达性测试 |
| 133 / 134 | 路由器请求 / 通告 | 路由器和前缀发现 |
| 135 / 136 | 邻居请求 / 通告 | 链路层地址解析 |
| 137 | 重定向 | 更好的下一跳 |

防火墙策略可从 [RFC 4890](https://www.rfc-editor.org/rfc/rfc4890) 开始制定。对于转发流量，不得丢弃类型 1、类型 2、类型 3 代码 0，以及类型 4 代码 1 和 2；同一章节也列出了回显请求/应答。NDP（133–137）仅用于单条链路。

## 5. NDP（邻居发现协议）

NDP（[RFC 4861](https://www.rfc-editor.org/rfc/rfc4861)）通过 ICMPv6 消息实现 IPv4 ARP、ICMP 路由器发现和重定向的功能。

- **地址解析**：邻居请求（NS）发送到目标的请求节点多播地址，邻居通告（NA）则返回 MAC 地址。
- **路由器发现**：主机发送路由器请求（RS），路由器的路由器通告（RA）则公布默认路由器、链路上前缀和 MTU。
- **DAD（重复地址检测）**：在使用某个地址之前，通过 NS 检查该地址是否已被占用。
- **NUD（邻居不可达检测）**：跟踪邻居是否仍有响应。

NDP 消息的跳数限制为 255，接收方会丢弃跳数限制不是 255 的消息。经过路由器的报文跳数值会降低，因此无法从链路外伪造这些消息。但这无法防止同一链路上的伪造（例如恶意 RA）；物理 LAN 需要使用交换机 RA Guard 等功能。

## 6. SLAAC 和 DHCPv6

RA 标志决定主机如何获取地址和设置。

| 方法 | RA 标志 | 地址 | 其他设置 |
|---|---|---|---|
| SLAAC（[RFC 4862](https://www.rfc-editor.org/rfc/rfc4862)） | 前缀 A=1 | 主机组合前缀和接口 ID | 可通过 RA 的 RDNSS 选项获取 DNS（[RFC 8106](https://www.rfc-editor.org/rfc/rfc8106)） |
| 无状态 DHCPv6 | A=1、O=1 | SLAAC | 从 DHCPv6 获取 DNS 等设置 |
| 有状态 DHCPv6（[RFC 9915](https://www.rfc-editor.org/rfc/rfc9915)） | M=1 | 由 DHCPv6 服务器分配 | DHCPv6 |

SLAAC 的运行过程如下：创建链路本地地址、执行 DAD、进行 RS/RA 交互、根据前缀形成全局地址、再次执行 DAD。根据 MAC 地址生成的接口 ID 可能会暴露设备的可跟踪信息，因此操作系统也会使用临时或随机 ID。

DHCPv6 通过 UDP 运行：客户端使用端口 546，服务器和中继使用端口 547，客户端向 `ff02::1:2` 发送消息。DHCPv6 没有默认路由器选项，因此**默认路由来自 RA**。

在 VPC 中，DHCPv6 会向实例提供分配给其 ENI 的 IPv6 地址（[AWS 上的 IPv6 白皮书](https://docs.aws.amazon.com/pdfs/whitepapers/latest/ipv6-on-aws/ipv6-on-aws.pdf)，仅作为历史参考保留）。DHCP 选项集可以指定 IPv6 DNS 服务器（[DHCP 选项集](https://docs.aws.amazon.com/vpc/latest/userguide/DHCPOptionSet.html)）。我们没有找到说明 VPC 支持使用 SLAAC 配置地址的 AWS 文档。地址必须是分配给 ENI 的地址；自行生成的地址无法通过 VPC 防欺骗检查。

## 7. PMTUD

IPv6 路由器不会进行分片。每条链路都必须支持至少 1280 字节的 MTU（[RFC 8200](https://www.rfc-editor.org/rfc/rfc8200)）。对于更大的数据包，请使用 [RFC 8201](https://www.rfc-editor.org/rfc/rfc8201) 中的 PMTUD。

1. 发送方从第一条链路的 MTU 开始。
2. 无法转发数据包的路由器会丢弃该数据包，并返回携带 MTU 的 ICMPv6 数据包过大消息（类型 2）。
3. 发送方会以不超过该大小的尺寸重新发送。如果需要分片，只有发送主机会添加分片首部。

如果防火墙阻止类型 2，小型请求会成功，但大型响应会停滞（形成黑洞）。PLPMTUD 不依赖 ICMP（TCP 参见 [RFC 4821](https://www.rfc-editor.org/rfc/rfc4821)，数据报传输参见 [RFC 8899](https://www.rfc-editor.org/rfc/rfc8899)）。

AWS 路径上的 MTU 各不相同：通过互联网网关和 VPN 时为 1500（[EC2 MTU](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html)）；在 VPC、Direct Connect、Connect 和对等连接附件之间通过 Transit Gateway 时为 8500。对于进入 VPC 和 Connect 附件的流量，Transit Gateway 会生成数据包过大消息；它不支持在 VPN、Direct Connect 或对等连接附件上使用 PMTUD（[Transit Gateway 配额](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html)）。

## 8. 主机命令

Linux 示例，未运行。

```bash
ip -6 address show dev eth0      # scope global / link addresses
ip -6 route show                 # default via fe80::...
ip -6 neigh show                 # NDP neighbor cache
ping -6 -c 3 2001:db8:1234:1a01::1
tracepath -6 2001:db8:1234:1a01::15   # path MTU
sudo tcpdump -ni eth0 'icmp6'    # watch NDP and Packet Too Big
```

## 复习问题

[第 1 部分测验](../quizzes/networking/09-aws-ipv6-vpc-part1-quiz.md)

下一篇：[第 2 部分：VPC 中的 IPv6](09-aws-ipv6-vpc-part2.md)
