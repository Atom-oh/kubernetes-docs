# 08. CDN 与边缘交付设计

> **最后更新**：2026 年 12 月 15 日
> **实验范围**：只读观察。本练习会向一个由公共 CloudFront 提供服务的资源发送少量 `curl` 请求；本练习册不会创建分配、源站、VPC 或负载均衡器。
> **验证状态**：已核查 Amazon CloudFront 开发人员指南、AWS Knowledge Center 页面以及 RFC 9111/5861。撰写本文时，观察了一个由公共 CloudFront 提供服务的资源的响应头，**只看到 Hit 响应**（没有捕获到 Miss）；没有**配置或测量**任何分配。对于 2026 年 12 月的更新，已阅读源站设置（Origin HTTP version）、源站相互 TLS、Lambda Web Function OAC、CloudFront Functions 网络调用以及标准日志相关页面；查看器请求头内容仅根据其 What's New 公告进行了概述。

完成本练习册后，你应该能够判断**请求由何处响应**（边缘 POP、区域边缘缓存、Origin Shield 或源站），根据响应头解释请求为何由该处响应，并绘制从边缘到源站的路径，使源站只能通过 CloudFront 访问。

本章假设你已掌握基础知识。DNS 缓存和 TTL 行为见[网络基础知识第 3 部分](../../basics/06-network-fundamentals-part3.md)，其中包括[HTTP/1.1 消息的结构](../../basics/06-network-fundamentals-part3.md#http11-message-structure)；TLS 握手、SNI 和终止点见[第 2 部分](../../basics/06-network-fundamentals-part2.md)；CloudFront、ALB 和 ACM 的作用见[第 4 部分](../../basics/06-network-fundamentals-part4.md)。第 3 部分介绍了 DNS 缓存，但没有介绍 HTTP 缓存，因此第 6 节会定义本章需要用到的 HTTP 缓存术语。BGP Anycast 路由知识建立在[练习册 02](02-routing-policy-convergence.md)之上，源站背后的私有连接知识则建立在[练习册 07](07-wan-hybrid-connectivity.md)之上。

**准备工作**：准备一个装有 `curl` 且可连接互联网的 shell。无需 AWS 账户。自行构建参考设计会产生 CloudFront 请求和数据传输费用、超出免费额度的失效路径费用、Origin Shield 请求费用、负载均衡器运行时长费用和实例运行时长费用；**这些费用以及资源清理责任由学习者自行承担**。不要在现有且已获批准的实验账户之外创建资源。

## 1. 带着问题阅读

考试范围只决定阅读内容。具体数值和行为以第一列中的官方文档为准。

| 阅读内容 | 对应的考试范围 | 用自己的话回答 |
|---|---|---|
| [CloudFront 如何交付内容](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/HowCloudFrontWorks.html)、[Origin Shield](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-shield.html) | ANS-C01 域 1 网络设计，任务 1.1（边缘网络服务） | 哪些请求会跳过区域边缘缓存，哪些请求会跳过 Origin Shield？ |
| [了解缓存键](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/understanding-the-cache-key.html)、[使用策略控制源站请求](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/controlling-origin-requests.html) | ANS-C01 域 1 和域 2（网络实施） | 源站需要收到哪些内容，但这些内容**不应**包含在缓存键中？ |
| [管理内容在缓存中的保留时长](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Expiration.html)、[RFC 9111](https://www.rfc-editor.org/rfc/rfc9111.html)、[RFC 5861](https://www.rfc-editor.org/rfc/rfc5861.html) | ANS-C01 域 2；协议原则 | 源站的 `s-maxage` 与缓存策略的最大 TTL 不一致时，以哪个为准？ |
| [使用 VPC origins 限制访问](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)、[限制对 Amazon S3 源站的访问](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html) | ANS-C01 域 4 网络安全、合规与治理 | 如何才能确保源站只能通过 CloudFront 访问？ |
| [查看 CloudFront 指标](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/viewing-cloudfront-metrics.html)、[标准日志字段](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logs-reference.html) | ANS-C01 域 3 网络管理与运维 | 哪个字段能区分 POP 命中和 Origin Shield 命中？ |

阅读后，绘制查看器、POP、区域边缘缓存、Origin Shield（如果使用）和源站，并用不同线型表示**缓存层级**和**连接链路**。每条链路都有自己的 TCP 或 QUIC 连接以及自己的 TLS 会话，因此，“端到端 HTTPS”描述的是每条链路，而不是单条连接。

## 2. 为什么要用 CDN

CDN 会改变三方面，设计时应说明要获得哪方面的收益。

| 目标 | 机制 | 设计中应说明的限制 |
|---|---|---|
| **降低延迟（RTT）** | 查看器的 TCP/QUIC 和 TLS 握手在附近的 POP 结束，而不是远端源站；缓存命中则完全省去往返源站的过程 | 未命中时仍需经过 POP 到源站的链路。第 2 部分介绍过，完整的 TLS 1.3 握手大约需要 1 个 RTT；此处变成较短的查看器到 POP 的 RTT |
| **减轻源站负载** | 命中时请求不会到达源站；区域边缘缓存、Origin Shield 和请求合并则会减少未命中请求 | 命中率取决于你选择的缓存键和 TTL（第 5、6 节），不能只靠 CDN |
| **吸收流量** | 流量到达大型分布式边缘网络，而不是集中到单个源站 | 只有在无法绕过 CDN 访问源站的情况下，吸收流量才能保护源站（第 9 节）。下一本练习册[边缘安全](./09-edge-security-waf-ddos.md)将介绍针对容量型和 L7 攻击的防护 |

CloudFront 会将每个请求路由到最适合为其提供服务的边缘站点，通常是延迟最低的站点，并通过 AWS 网络传输源站流量。

## 3. 请求导向：基于 DNS 和 Anycast

必须有机制决定查看器与**哪个 POP**通信。常见的方法有两种。

| 方法 | 如何选择 POP | 故障转移与粒度 | 体现方式 |
|---|---|---|---|
| **基于 DNS** | CDN 的权威 DNS 向查看器使用的递归解析器返回合适 POP 的地址 | 更改要等到解析器重新查询后才生效，且受缓存答案影响（第 3 部分：现在降低 TTL 并不会缩短已经缓存的答案）。除非解析器传递客户端子网信息（[RFC 7871](https://www.rfc-editor.org/rfc/rfc7871.html)），否则权威服务器看到的是**解析器**的地址，而不是查看器的地址 | CloudFront 默认行为：“DNS 会将请求路由到最适合为该请求提供服务的 CloudFront POP（边缘站点）” |
| **Anycast** | 多个站点通过 BGP 宣告**同一**前缀；常规路由会将每个数据包送到拓扑距离最近的宣告站点（[RFC 4786](https://www.rfc-editor.org/rfc/rfc4786.html)） | 故障转移依靠 BGP 撤回和收敛（练习册 02）。RFC 4786 警告说，节点选择必须在一笔事务期间保持稳定，因为路由更改可能会将会话剩余部分发送到不同节点 | CloudFront **Anycast 静态 IP**：可选择启用的专用静态 IPv4（或 IPv4 和 IPv6）地址列表，可用于加入允许列表，或为使用 A 记录的顶点域名指向这些地址；支持 SNI |

**实际情况**：使用基于 DNS 的导向时，位于远端解析器之后的查看器可能会连接到距离自己较远的 POP。使用 Anycast 时，“最近”指 BGP 跳数最少或路由优先级最高，并不意味着延迟最低。无论使用哪种方法，都不能保证连续两次请求到达同一个 POP 或同一台服务器，这一点对第 11 节的练习很重要。

## 4. 缓存层级：POP、区域边缘缓存、Origin Shield、源站

**GET 请求的处理方式：**

1. DNS 将查看器导向一个 POP。如果对象已缓存在该 POP 且仍有效，POP 就会返回该对象。
2. POP 未命中时，通常会向最近的**区域边缘缓存**请求。区域边缘缓存的容量大于单个 POP，因此，不再热门到足以留在 POP 中的对象，可以在此处缓存更长时间。
3. 区域缓存未命中时，CloudFront 会将请求转发到源站（如果启用了 Origin Shield，则经由 Origin Shield 转发）。响应会经区域边缘缓存返回 POP，**两者**都会存储副本。CloudFront 收到第一个字节后就会开始转发。

![CDN 缓存 MISS 后 HIT 的动画。① 客户端 A 解析分配域名；DNS 返回延迟最低的边缘 POP，A 发送 GET /img/logo.png。② 边缘 POP 中没有对应缓存键的对象，因此发生 MISS；它向区域边缘缓存请求，区域边缘缓存也未命中。③ 源站（通过 CloudFront VPC origin 访问的内部 ALB）返回 200 和 Cache-Control: max-age=3600。④ 响应返回时，区域边缘缓存和 POP 各存储一份副本，客户端 A 收到 x-cache: Miss from cloudfront。⑤ 客户端 B 向同一 POP 请求同一对象：请求命中，POP 从缓存中返回对象，带有 Age: 42 和 x-cache: Hit from cloudfront，且没有请求到达源站。](../../.gitbook/assets/en-networking-expert-08-cdn-edge-delivery-anim-0.svg)

**会跳过区域边缘缓存的请求**（开发人员指南）：

- 代理 HTTP 方法 `PUT`、`POST`、`PATCH`、`OPTIONS` 和 `DELETE` 会从 POP 直接到源站。
- 根据请求到达时的情况判定为动态的请求会直接到源站。
- 当源站是 S3 存储桶，且请求对应的最佳区域边缘缓存与存储桶位于同一区域时，POP 会直接访问存储桶。

区域边缘缓存与 POP 具有相同的功能：失效操作会从两者中移除对象。

**Origin Shield** 是区域边缘缓存和源站之间的可选额外层。来自 CloudFront 所有缓存层的所有源站请求都会经过它，因此每个对象只需一次源站请求即可获取；在与源站相同区域发出的请求会绕过它。选择与源站延迟最低的 Origin Shield 区域（仅在 CloudFront 设有区域边缘缓存的区域提供）。Origin Shield 按请求收费，是一层**额外**费用：动态请求（`PUT`、`POST`、`PATCH`、`DELETE`，以及 TTL 低于 3600 秒或禁用缓存的 `GET`/`HEAD`）始终计费；可缓存请求只有在从不同区域的区域边缘缓存到达时才计费。AWS 指出，动态代理内容、可缓存性低的内容以及很少被请求的内容都不适合使用它。

**请求合并**：当首个未命中请求仍在等待源站响应时，如果又有更多相同缓存键的请求到达，CloudFront 会暂停这些请求，并用首个响应答复所有请求。只有缓存键相同的请求才会合并。在日志中，首个请求显示为 `Miss`，合并的请求显示为 `Hit`。

## 5. 缓存键设计与命中率

**缓存键**是缓存中对象的唯一标识符。当请求生成的缓存键与之前的请求相同，且对象已缓存并仍有效时，就会命中。RFC 9111 将请求方法和目标 URI 定义为最小缓存键，`Vary` 则可添加请求头。

**CloudFront 默认行为**：分配的域名和 URL 路径。查询字符串、请求头和 Cookie 默认**不**包含在缓存键中。开发人员指南展示了对 `/content/stories/example-story.html` 的两个请求，它们的查询字符串、`User-Agent`、`Referer` 和 `session_id` Cookie 各不相同，但第二个请求仍然命中。`OPTIONS` 响应与 `GET` 和 `HEAD` 响应分开缓存。

**两种策略，各司其职：**

| 策略 | 控制内容 | 规则 |
|---|---|---|
| **缓存策略** | 缓存键包含的内容，以及最小/默认/最大 TTL | 只有会改变响应的值才应包含在内 |
| **源站请求策略** | 未命中时源站收到的内容，**但不**将这些内容添加到缓存键中 | 缓存键中的所有内容都会自动转发；源站需要、但缓存键不应因此拆分的值（分析数据、遥测数据）应使用此策略 |

源站请求始终包含 URL 路径、任何请求体，以及 CloudFront 自动添加的 `Host`、`User-Agent` 和 `X-Amz-Cf-Id` 等请求头。

**哪些内容会拆分缓存键，以及替代做法：**

| 候选项 | 问题 | 替代方案 |
|---|---|---|
| `Accept-Language` | `en-US,en`、`en,en-US`、`en-US, en` 和 `en-US` 都表示英语，却会创建不同的对象 | 将语言放入 URL（`/en-US/...`） |
| `User-Agent` | 变体有数千种 | 不要将其放入缓存键 |
| 会话 Cookie | 每个用户都不同，因此每个用户都会得到一份私有副本 | 不要将其放入缓存键，或将响应标记为不可缓存 |
| 源站会忽略的查询字符串 | 产生重复对象 | 排除这些参数，或只包含指定名称的参数 |

**命中率**是查看器请求中命中请求所占的比例。只将必要的最少值加入缓存键，在新鲜度允许时使用较长 TTL，并在查看器分布于多个区域时使用 Origin Shield，都可以提高命中率。

## 6. TTL、Cache-Control 和失效

**本节使用的 HTTP 缓存术语**（RFC 9111）：存储的响应在新鲜度生存期结束前是**新鲜**的，之后则是**陈旧**的。共享缓存（CDN）按 `s-maxage`、`max-age`、`Expires` 减去 `Date` 的顺序，使用第一个适用值计算生存期。通常，使用陈旧响应前必须向源站进行**验证**（发送条件请求，源站可返回 `304 Not Modified`）。`Age` 请求头是发送方估算的响应自源站生成或验证以来经过的秒数；该请求头存在意味着源站并非为本次请求生成响应。只要响应的新鲜度生存期大于当前年龄，响应就保持新鲜，因此剩余时间为生存期减去 `Age`。`no-cache` 表示未经成功验证不得重用存储的响应；`no-store` 表示不要存储响应。

**CloudFront 如何将源站请求头与缓存策略 TTL 结合：**

| 源站发送的内容 | 最小 TTL = 0 | 最小 TTL > 0 |
|---|---|---|
| `Cache-Control: max-age` | CloudFront 缓存时间取 `max-age` 和最大 TTL 中较小者 | 进行限幅：低于最小 TTL 时使用最小 TTL；高于最大 TTL 时使用最大 TTL |
| `max-age` **和** `s-maxage` | CloudFront 使用 `s-maxage`（受最大 TTL 限制）；浏览器使用 `max-age` | `s-maxage` 被限制在最小和最大 TTL 之间 |
| 没有 `max-age` | 默认 TTL | 使用最小 TTL 和默认 TTL 中较大的值 |
| `Expires` | 缓存到指定日期或最大 TTL 为止，取较早者 | 限制在最小和最大 TTL 之间 |
| `no-cache`、`no-store` 和/或 `private` | CloudFront 和浏览器遵守这些请求头 | CloudFront 仍会按**最小 TTL**缓存 |

其他规则：

- 如果 `max-age` 和 `Expires` 同时存在，CloudFront 只使用 `max-age`。
- GET 请求中的查看器 `Cache-Control` 或 `Pragma` 无法强制 CloudFront 返回源站；CloudFront 会忽略它们。
- 未使用缓存策略（旧版设置）时，默认 TTL 为 24 小时。
- **易错点**：当最小 TTL 大于 0 时，即使源站发送 `no-cache`，CloudFront 仍会按最小 TTL 缓存。如果源站之后变得无法访问，且最小**或**最大 TTL 大于 0，CloudFront 会提供之前获取的对象，因此只降低最小 TTL 并不能阻止这种情况。可在源站响应中添加 `Cache-Control: stale-if-error=0`，让 CloudFront 改为返回错误。

**有意提供陈旧内容**：CloudFront 支持 [RFC 5861](https://www.rfc-editor.org/rfc/rfc5861.html) 扩展。

- `max-age=3600, stale-while-revalidate=600`：一小时后，CloudFront 最多再提供陈旧副本 10 分钟，同时在后台获取新副本。
- `max-age=3600, stale-if-error=86400`：一小时后，如果源站无法访问或返回 5xx 错误，CloudFront 会继续提供陈旧副本，最长 24 小时。
- 无论哪种情况，陈旧内容的提供时间都不会超过指令值和**最大 TTL**中的较小者。

**失效与版本化文件名：**

| | 失效 | 版本化名称（`app.3f9c.js`） |
|---|---|---|
| 效果 | 从 POP 和区域边缘缓存中移除对象；下一个请求会到达源站 | 新 URL 会生成新的缓存键；新旧版本可以共存 |
| 浏览器和企业代理缓存 | 不受影响：用户可能会继续使用旧副本，直到副本在这些缓存中到期 | 页面引用新名称，因此每个缓存都会获取新文件 |
| 费用 | 每个账户每月前 1,000 条失效路径免费，之后按路径收费；`*` 通配符路径无论删除多少文件都只算一条路径 | 不收取失效费用；将新版本传到边缘仍需付费 |
| 速率配额 | 每秒 150 条路径或标签，以及每秒 1 条通配符失效（见开发人员指南配额页面） | 无 |
| 回滚 | 再次执行失效 | 将页面改回旧名称 |

AWS 建议对经常更新的文件使用版本化文件名。CloudFront FAQ 和一篇 Knowledge Center 文章仍描述较早的“同时进行中”限制（每个分配 3,000 个单独文件和 15 条通配符路径）；当前应以开发人员指南的配额页面为准，因此在设计当天请核查该页面。

## 7. 边缘端和源站端的 TLS

查看器链路和源站链路是两个独立的 TLS 会话（第 2 部分：TLS 终止并不会加密下一跳）。

**查看器到 CloudFront：**

- 查看器协议策略可以允许 HTTP 和 HTTPS、将 HTTP 重定向到 HTTPS，或仅要求 HTTPS。
- CloudFront 分配的 ACM 证书必须在**美国东部**（弗吉尼亚北部）申请或导入；CloudFront 会将证书分发到各个站点。
- HTTP/2 要求查看器支持 TLS 1.2 或更高版本以及 SNI；HTTP/3 要求 TLS 1.3 和 SNI。

**CloudFront 到源站：**

- 源站协议策略可以是仅 HTTP、仅 HTTPS 或与查看器协议匹配（只有当查看器策略为重定向到 HTTPS 或仅 HTTPS 时，才应选择与查看器协议匹配）。
- 源站证书必须与分配中配置的源站域名相匹配，或者在转发 `Host` 请求头时与该请求头相匹配。CloudFront 也会将该名称用作 SNI。不匹配受信任 CA、证书链不完整或证书过期时，CloudFront 会断开连接并向查看器返回 `502`。
- 对于 ALB 源站，ALB 上的证书位于 **ALB 所在的区域**，与 us-east-1 的查看器证书分开。
- 使用 **VPC origin** 时，CloudFront 通过 ARN 而非公共 DNS 查询访问内部 ALB；配置的主机名仅用于 SNI 和证书匹配，因此不需要公共 DNS 记录指向内部 ALB（AWS Networking 博客，2026 年）。

**实际操作**：针对每条链路记录其协议、证书及其所在区域、最低 TLS 版本，以及由谁续订证书。在设计评审中说“HTTPS”，意味着两行都已填写。

### 2026 年 12 月更新：WebSocket 和 gRPC 的源站 mTLS，以及查看器 TLS 详情

**源站相互 TLS**。启用[源站 mTLS](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-mtls-authentication.html)后，CloudFront 会在与源站进行 TLS 握手时出示一个客户端证书（导入 ACM），源站则会根据自身的信任存储验证该证书。CloudFront 只负责出示证书；检查有效性、过期时间和吊销状态（CRL 或 OCSP）是源站的工作。根据[2026 年 11 月 18 日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-cloudfront-origin-mtls-websockets-grpc/)，源站 mTLS 现在也适用于 **WebSocket 和 gRPC** 流量，因此，对于 HTTP、WebSocket 和 gRPC，可以使用一次基于证书的检查来替代共享密钥请求头和 IP 允许列表。此功能不额外收费，支持按需付费，以及 Business 和 Premium 固定费率套餐。

本章的参考设计中是否适用：AWS 声明，[源站 mTLS 不能与 VPC origins 一起使用](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-enable-mtls-distributions.html)（也不能用于嵌入式 POP，或与 Lambda@Edge 源站请求和源站响应触发器一起使用）。在参考路径中，CloudFront 通过 VPC origin 连接内部 ALB，因此保护措施仍由 VPC origin 本身提供：只有 CloudFront 可以访问内部 ALB。源站 mTLS 只适用于 CloudFront 通过自有路径访问的自定义源站，例如本地部署或非 AWS 服务器（[2026 年 11 月 18 日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-cloudfront-origin-mtls-websockets-grpc/)还提到通过各自端点访问的 ALB 和 API Gateway 源站；本课程不使用面向互联网的 ALB，因此不适用该选项）。VPC origins 页面还注明 **VPC origins 不支持 gRPC**（第 9 节），因此，支持源站 mTLS 的 gRPC 同样属于这些自定义源站。

**查看器 TLS 详情请求头**。根据[2026 年 10 月 30 日公告](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-viewer-isp-post-quantum-visbility/)，源站请求策略可以转发 `CloudFront-Viewer-TLS-Details`。该请求头描述每条查看器连接使用的密钥交换、签名方案和签名公钥类型，因此源站可以统计实际协商了后量子密钥交换的查看器数量。这只能证明**查看器链路**的情况；上表中的源站链路是另一个独立 TLS 会话，有自己的协商过程。

## 8. 动态加速、HTTP/2 和 HTTP/3

并非所有内容都能缓存，但 CDN 仍然有助于加速不可缓存的流量：

- **查看器握手时间短**：TCP/QUIC 和 TLS 握手与附近的 POP 进行。
- **持久源站连接**：响应后，CloudFront 会将源站连接保持打开数秒（自定义源站和 VPC origins 的保活超时可配置），使下一个请求无需重新进行 TCP 和 TLS 握手。
- **AWS 网络**：边缘与 AWS 区域内源站之间的流量会留在 AWS 网络中。
- **动态请求会跳过区域边缘缓存**（第 4 节），因此不会因为额外的缓存查找而变慢。

**各链路的协议版本：**

| 链路 | 版本 | 说明 |
|---|---|---|
| 查看器 ↔ CloudFront | 默认启用 HTTP/1.0 和 1.1；可启用 HTTP/2 和 HTTP/3 | HTTP/3 基于 UDP 通过 QUIC 运行；CloudFront 支持连接迁移，因此查看器可以切换网络而不中断连接 |
| CloudFront → 自定义源站或 VPC origin | 默认 HTTP/1.1；自 2026 年 11 月起，将 **Origin HTTP version** 设置为 HTTP/2 后可使用 HTTP/2 | 使用 HTTP/1.1 时，查看器端的 HTTP/2 多路复用不会延伸到源站，因此要规划源站连接容量；使用 HTTP/2 时，源站处理的连接和 TLS 握手会减少 |

HTTP/2 和 HTTP/3 保留 HTTP 语义，只改变帧格式（第 3 部分），因此所有版本的缓存键和 TTL 行为都相同。

**到源站使用 HTTP/2**（依据[2026 年 11 月 23 日公告](https://aws.amazon.com/about-aws/whats-new/2026/01/amazon-cloudfront-http2-origins/)和 [Origin HTTP version](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesOrigin.html#DownloadDistValuesOriginHttpVersion)）：这取代了此前源站链路“仅支持 HTTP/1.1”的情况。可在 `CustomOriginConfig` 和 `VpcOriginConfig` 中设置 `OriginHttpVersion`（`http1.1` 或 `http2`）；即使多个分配共用一个 VPC origin，也可以按分配单独选择。HTTP/1.1 仍是默认值，更新时如果省略此字段，则会回退到 HTTP/1.1。CloudFront 仅在 HTTPS 且最低源站 SSL 协议为 TLSv1.2 或更高版本时提供 HTTP/2；在以下情况下会使用 HTTP/1.1：协议为仅 HTTP；“与查看器协议匹配”遇到 HTTP 查看器请求；最低源站协议早于 TLSv1.2；以及可能启用了 Lambda@Edge 源站请求或源站响应函数的缓存行为。若源站不接受 HTTP/2，则会自动使用 HTTP/1.1。HTTP/2 上的 WebSocket 需要扩展 CONNECT 支持。不额外收费。

## 9. CloudFront 功能映射与边缘到源站的路径

| 概念 | CloudFront 功能 | 设计说明 |
|---|---|---|
| 缓存键和 TTL | 缓存策略 | 只将最少必要值纳入缓存键；按行为设置 TTL |
| 转发但不拆分缓存 | 源站请求策略 | 源站需要、但缓存键不应随之变化的值 |
| 按路径设置行为 | 缓存行为（路径模式） | 例如 `/assets/*` 使用较长 TTL 和版本化名称，`/api/*` 禁用缓存 |
| 私有 S3 源站 | 源站访问控制（OAC） | 推荐优先于旧版 OAI |
| 私有 ALB、NLB 或 EC2 源站 | VPC origin | 本文下面的参考设计 |
| Lambda Web Function 源站（自 2026 年 10 月起） | 源站类型为 `lambda` 的 OAC | 仅在使用 `IamAuth`、OAC 以及由 `aws:SourceArn` 限定范围的策略时允许；参见本节末尾的更新 |

**S3 的 OAC**：CloudFront 会对源站请求签名，存储桶策略则只允许该分配访问。AWS 推荐使用 OAC 而不是 OAI，因为 OAC 支持所有区域中的 S3 存储桶（包括 2022 年 12 月之后推出的选择加入区域）、SSE-KMS 和动态请求（`PUT`、`DELETE`）。使用 OAC 时，S3 对象所有权必须设为 **Bucket owner enforced**（新存储桶的默认设置）。S3 **网站端点**属于自定义源站，不能使用 OAC。

<a id="edge-origin-path"></a>

### 边缘到源站的路径：VPC origin 到内部 ALB

**参考设计**：CloudFront → **VPC origin** → 私有子网中的**内部** ALB → 目标组。源站没有公共地址，且唯一入站流量来自 CloudFront。不要在 CloudFront 后面放置面向互联网的负载均衡器，也绝不要添加允许公共 CIDR 访问源站的入站规则。

![边缘到源站路径动画。① 查看器通过 HTTPS 发送一个可缓存的 GET /menu.json；TLS 在边缘 POP 终止，请求在 POP 和区域边缘缓存均未命中。② CloudFront 通过 VPC origin 连接源站：服务托管的 ENI 在私有子网中（例如 10.0.11.25），并向内部 ALB（10.0.12.40）发起连接。③ ALB 安全组只允许来自 CloudFront-VPCOrigins-Service-SG（或 CloudFront 源站侧托管前缀列表）的流量。④ ALB 侦听器将流量转发到目标组，其中的目标只接受来自 ALB 安全组的流量。⑤ 互联网客户端尝试直接访问 ALB，但失败：内部 ALB 只有私有地址，因此互联网上没有任何路由会到达它，请求也不会进入 VPC。VPC 已附加互联网网关，但此路径的路由不经过该网关。](../../.gitbook/assets/en-networking-expert-08-cdn-edge-delivery-anim-1.svg)

**VPC origins 的要求**（开发人员指南）：

- **源站类型**：已完成部署且处于 Active 状态、位于私有子网中的 ALB、NLB 或 EC2 实例。Gateway Load Balancer 不能用作源站，NLB 必须附加安全组。带 TLS 侦听器的 NLB 最初不能用作源站，但根据[2026 年 12 月 10 日公告](https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-cloudfront-vpc-origins-nlb-tls/)，现在已支持；NLB 会在保持私有子网部署的同时终止 TLS。
- **VPC**：VPC 必须**附加互联网网关**；这表示 VPC 可以接收来自互联网的流量，但此网关**不用于为源站路由**，也无需更改路由表。
- **子网**：CloudFront 会在私有子网中创建服务托管的 ENI，该子网至少需要一个空闲 IPv4 地址（双栈配置还需要一个 IPv6 地址）。
- **安全组**：源站必须附加安全组。入站流量可以允许来自 **CloudFront 托管前缀列表**（`com.amazonaws.global.cloudfront.origin-facing`；双栈配置还需添加 IPv6 列表）的流量，该列表可以预先添加；也可以允许来自服务托管的 **`CloudFront-VPCOrigins-Service-SG`** 的流量，该安全组在创建 VPC origin 后可用，限制更严格，因为只允许你的分配访问。不要修改该安全组，也不要创建名称以该前缀开头的自定义安全组。
- **不支持**：gRPC、Lambda@Edge 源站请求触发器和源站响应触发器。CloudFront 到源站的流量不会评估入站 NACL 规则，但会在返回路径评估**出站** NACL 规则；规则必须允许向 CloudFront 源站侧地址范围开放临时 TCP 端口 1024–65535。
- **配额**：每个账户 25 个 VPC origins（可调整），每个 VPC origin 可供 50 个分配使用。

**为什么内部 ALB 无法绕过 CloudFront 访问**：内部负载均衡器的节点只有私有 IP 地址。其 DNS 名称可通过公共 DNS 解析，但解析结果是这些私有地址，因此只有能够访问 VPC 的客户端才能到达它。这是路由属性，不是过滤规则；即使之后放宽安全组规则，这一属性也不会改变。如果 ALB 来自 Kubernetes Ingress，则 [AWS Load Balancer Controller](../03-aws-lb-controller.md) 会通过 `alb.ingress.kubernetes.io/scheme: internal` 将其设置为内部 ALB。

**前缀列表还是服务安全组**：托管前缀列表包含所有 CloudFront 源站侧服务器，因此会允许**任何**分配访问；VPC origin 服务安全组则只允许你的分配访问。作为入站规则时，前缀列表按 55 条规则的权重计入安全组规则配额。[WAF、边缘和 API 安全](../../security/14-waf-edge-api-security.md)介绍 WAF 的部署位置，并将此设计与较弱的公共 ALB 源站设计（前缀列表加秘密请求头）进行比较；本文参考设计不采用后者。下一本练习册[边缘安全](./09-edge-security-waf-ddos.md)将在此路径基础上介绍攻击防护视角。

### 2026 年 12 月更新：Lambda Web Function 源站与 CloudFront Functions 网络调用

**将 Lambda Web Functions 用作源站**。根据[2026 年 10 月 12 日公告](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-lambda-web-functions-origin/)，Lambda Web Function 可以用作 CloudFront 源站（除 CloudFront 中国区域外，全球均可用，不额外收费）。Lambda Web Function 有自己的 AWS 托管 HTTPS 端点，因此它是本章唯一不位于 VPC origin 后面的源站类型。本课程只允许按 [OAC 指南](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-lambda-web.html)要求的方式使用：

- **端点身份验证类型为 `IamAuth`。CloudFront** 会对每个请求进行签名（区域端点使用 SigV4，端点域名以 `.lambda-web.<Region>.on.aws` 结尾；全局端点使用 SigV4a，端点域名以 `.lambda-web.global.on.aws` 结尾），端点会验证签名。未启用 IAM 身份验证的端点不能作为本课程认可的源站。
- **使用 OAC**，源站类型为 `lambda`，签名行为为 `always-amz-auth`（“始终签名，保留查看器授权”；这是此源站类型唯一支持的行为）。
- **资源型策略**允许 `cloudfront.amazonaws.com` 对端点 ARN 执行 `lambda:InvokeWebFunctionEndpoint` 操作，并通过 `StringEquals` 条件将 `aws:SourceArn` 限定为**你的分配 ARN**。
- **应用层身份验证**仍须保留：OAC 会原样透传查看器的原始凭证；如果函数使用 `Authorization` 请求头，缓存策略必须包含该请求头。

同一指南中的其他限制：使用排除查看器 `Host` 请求头的源站请求策略（例如 `AllViewerExceptHostHeader`，否则端点会返回 404）；启用了 Lambda@Edge 源站请求和源站响应触发器的缓存行为会被拒绝；OAC 不支持包含选择加入区域的全局端点（CloudFront 无法为其签名，源站会返回 403）。

**CloudFront Functions 网络调用**。根据[2026 年 11 月 18 日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/cloudfront-functions-network-calls/)，查看器请求和查看器响应函数（JavaScript 运行时 2.0）可以调用 `cf.fetch()` 并读取响应，也可以通过 `cf.beacon()` 发送后台事件。根据[网络调用辅助函数页面](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/helper-functions-network-calls.html)：

- 目标必须是**同一分配中已经配置的源站**，并通过源站 ID 指定；不接受使用主机名的 URL。因此，调用会复用该源站已配置的任何功能：OAC 签名、VPC origin 路径（使函数无需公共端点即可访问私有子网中的服务）、自定义源站请求头，或自定义源站上的源站 mTLS。
- 每次调用**只能进行一次网络调用**（`fetch()` 和 `beacon()` 合计计算），调用会在 **1 秒**后超时，不受源站响应超时设置影响。
- 免费固定费率套餐中的分配、使用**持续部署**的分配、多租户分配和分配租户，以及 Connection Functions 均不支持此功能。调用必须在处理程序内执行，不能从全局作用域调用。
- `TestFunction` 或控制台的 Test 选项卡不支持此功能：在这些环境中调用会抛出 `TypeError`。因此，如果希望函数的其余部分仍可测试，请使用 `try`/`catch` 包裹调用。
- **AWS WAF 不会检查网络调用**（Web ACL 评估的是查看器请求，而不是函数发出的请求），并且 **CloudFront 不会缓存网络调用的响应**：每次执行到该调用的函数都会发起一次调用。
- 价格：每百万次调用 $0.10，另加函数调用费用；Pro 固定费率套餐及更高级别套餐已包含此费用。

设计方面的影响：如果边缘授权检查依赖网络调用，就必须决定超时或出错时如何处理（指南中的示例采用失败时默认拒绝）。在缓存行为旁记录该决定，因为每个执行该调用的查看器请求都受 1 秒时间预算影响。由于使用持续部署的分配不支持网络调用，调用 `cf.fetch()` 的函数无法通过暂存分配推出，而且第 10 节中的 `primary-distribution-id` 日志字段不适用于该函数；应改在单独的非生产分配上测试。

## 10. 可观测性：每种信号能证明什么

| 信号 | 位置 | 含义 |
|---|---|---|
| `x-cache` 响应头 | 查看器响应 | `Hit from cloudfront`、`RefreshHit from cloudfront`（已过期副本经源站重新验证）或 `Miss from cloudfront` |
| `Age` | 查看器响应 | 自副本在源站生成或验证以来经过的秒数；命中时，`Date` 加上 `Age` 大致等于当前时间 |
| `x-amz-cf-pop` | 查看器响应 | 响应该请求的 POP；如果第二次仍未命中，在下结论前先比较此字段 |
| `Via` | 查看器响应 | 处理过该消息的中间节点（[RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html)）；即使两个请求到达同一 POP，服务器标识符也可能不同 |
| `x-edge-result-type` | 标准日志 | `Hit`、`RefreshHit`、`Miss`、`LimitExceeded`、`CapacityExceeded`、`Error`、`Redirect`；WebSocket 和 gRPC 始终为 `Miss` |
| `x-edge-detailed-result-type` | 标准日志 | 除列出的情况外，与 `x-edge-result-type` 的值相同；由 Origin Shield 提供服务时为 `OriginShieldHit`（路由到充当 Origin Shield 的区域边缘缓存的请求会记录为 `Hit`） |
| `time-to-first-byte` | 标准日志 | 从收到请求到写出第一个字节所经过的秒数，在服务器端测量 |
| 缓存命中率、源站延迟 | CloudWatch 附加指标（收费；每个分配最多 8 个，在 us-east-1 发布） | 命中率只统计可缓存请求（排除 `POST`、`PUT` 和错误）；源站延迟是由源站提供服务的请求的首字节延迟 |

**为什么第二个请求仍可能未命中**（AWS Knowledge Center）：每个边缘站点只缓存自己收到的内容，因此到达另一个 POP 的请求会未命中；很少请求的对象可能会在过期前被驱逐；缓存键中的请求头、Cookie 或查询字符串会拆分请求；源站的 `Cache-Control` 或 `Expires` 也可能缩短缓存期限。

### 2026 年 12 月更新：新的标准日志字段和查看器请求头

根据[2026 年 11 月 18 日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/cloudfront-standard-logging-cmcd-fields/)，标准日志（发送到 S3、CloudWatch Logs 或 Data Firehose）现在提供了此前仅实时日志才有的字段。[标准日志页面](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logging.html)列出了这些字段：

| 字段 | 为上表增加的信息 |
|---|---|
| `s-ip` | 为请求提供服务的 CloudFront 服务器 IP 地址；如果同一个 POP 的两个请求行为不同，此字段比 `x-amz-cf-pop` 提供更细粒度的信息 |
| `primary-distribution-id`、`primary-distribution-dns-name` | 在持续部署中指出哪个分配是主分配，从而可以区分暂存流量和生产流量 |
| `x-edge-mqcs` | 对于从启用了 MQAR 的源站组中的 MediaPackage v2 通过 CMSD 请求头检索的片段，提供媒体质量置信度分数（0 到 100） |
| `cmcd-*`（例如 `cmcd-session-id`、`cmcd-buffer-length`、`cmcd-encoded-bitrate`） | 记录视频播放器发送的通用媒体客户端数据（CTA-5004），使查看器的重新缓冲情况可以与 CloudFront 交付数据关联起来 |

适用标准日志定价。根据[2026 年 10 月 30 日公告](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-viewer-isp-post-quantum-visbility/)，还可以通过源站请求策略向源站转发两个可选请求头：`CloudFront-Viewer-ISP`（查看器的互联网服务提供商，可用于按网络细分流量和性能）和 `CloudFront-Viewer-TLS-Details`（见第 7 节）。在源站请求策略中转发请求头并不会将其加入缓存键，因此不会降低命中率。

## 11. 练习：从响应头读取未命中与命中

这是一次只读观察。请将结果标注为**对第三方分配的观察**：你看不到其缓存策略，因此所有结论都是根据请求头推断得出。

**选择目标**：任选一个公共静态资源（图像、CSS 或 JavaScript 文件），其响应包含 `x-cache: ... from cloudfront` 和 `x-amz-cf-pop`。不要假设某个站点的行为一定如何；先检查响应头。如果你有自己获批的分配，请使用它，这样你就可以与已知策略进行对比。

```bash
URL='https://<cloudfront-served-host>/<path-to-static-asset>'
curl -sI "$URL" | grep -iE '^(HTTP|date|age|cache-control|x-cache|via|x-amz-cf-pop)'
sleep 5
curl -sI "$URL" | grep -iE '^(HTTP|date|age|cache-control|x-cache|via|x-amz-cf-pop)'
```

`curl -I` 会发送 `HEAD`。开发人员指南指出，只有 `OPTIONS` 响应会与 `GET` 和 `HEAD` 响应分开缓存，因此这些请求头描述的是 `GET` 会使用的同一个缓存对象。若要改用实际的 `GET` 请求但丢弃响应体，可使用 `curl -s -o /dev/null -D - "$URL"`。

**示例输出**（仅供参考，不是从某个特定站点捕获的；实际值会不同）：

```text
HTTP/2 200
date: Thu, 19 Nov 2026 09:00:00 GMT
cache-control: max-age=86400
x-cache: Miss from cloudfront
via: 1.1 <edge-server-id-1>.cloudfront.net (CloudFront)
x-amz-cf-pop: <POP-code>

HTTP/2 200
date: Thu, 19 Nov 2026 09:00:00 GMT
cache-control: max-age=86400
x-cache: Hit from cloudfront
via: 1.1 <edge-server-id-2>.cloudfront.net (CloudFront)
x-amz-cf-pop: <POP-code>
age: 5
```

**结果解释规则：**

| 观察结果 | 结论 | 下一步检查 |
|---|---|---|
| 先 Miss 后 Hit，且 `x-amz-cf-pop` 相同 | 第一个请求填充了此 POP 的缓存（或它随后读取的区域缓存）；第二个请求由缓存响应，没有访问源站 | `age` 大约等于两次请求的间隔；`date` 保持不变 |
| 第一个请求就是 Hit | 另一个查看器已经填充了缓存 | `date` 加上 `age` 大约等于当前时间；`age` 接近 `max-age` 意味着它即将过期 |
| 先 Miss 后 Miss | 请求到达不同 POP、对象被驱逐、缓存键包含了不同值，或响应不可缓存 | 比较 `x-amz-cf-pop`；检查 `cache-control` 是否包含 `no-store`、`private` 或 `max-age=0` |
| `RefreshHit` | 副本已过期，并通过源站重新验证 | 预计 `age` 会重新从接近 0 开始 |
| `via` 服务器标识符变化，但 POP 相同 | 同一 POP 中的另一台服务器响应了请求；仍找到了缓存对象 | 无需处理 |

**任务：**

1. 运行两次请求，分别记录 `x-amz-cf-pop`、`x-cache`、`age`、`date` 和 `cache-control`。
2. 计算 `date` + `age`，并与当前时间比较。解释其中的差异。
3. 根据 `cache-control` 说明共享缓存可以将副本视为新鲜内容多长时间，以及 CDN 会使用哪个值（`s-maxage` 还是 `max-age`）。根据第 6 节中的表格，说明分配的最小和最大 TTL 可能会如何改变结果。
4. 如果第一个请求已经命中，请解释原因。添加用于绕过缓存的查询字符串并不能可靠地强制发生 Miss：如果缓存策略未将查询字符串纳入缓存键（CloudFront 默认如此），`?x=1` 仍会命中同一对象。如果要尝试，对别人的站点最多发送一个此类请求，并用缓存键解释结果。
5. **设计部分（桌面检查**）：针对包含 `/assets/*`（版本化文件名）、`/index.html` 和 `/api/*` 的站点，编写缓存行为表：缓存键内容、TTL、源站请求策略、失效方案，以及 Origin Shield 是否值得其每请求成本。然后按第 9 节绘制源站路径并列出其安全组规则。

**评审标准：**

- 每个结论都引用第 4–6 节或第 10 节中的一个请求头和一条规则。
- 在比较 POP 代码之前，不得将第二次 Miss 报告为“缓存损坏”。
- 设计部分不得包含面向互联网的负载均衡器或任何入站规则中的公共 CIDR；`/api/*` 必须完全不缓存，或者其缓存键包含所有会改变响应的值。

## 12. 观察故障与恢复

使用此表判断**哪些证据可以确定每项结论**。如果之后在获批的现有环境中重现某种情况，请收集相应证据。

| 故障 | 预期行为 | 证据 | 仅凭该证据无法确定的事项 |
|---|---|---|---|
| 源站宕机，但对象仍新鲜 | 命中继续成功；未命中失败 | `x-cache: Hit` 且 `age` 持续增加；日志中未命中的结果为 `Error` | 所有对象都已缓存 |
| 源站宕机，对象已陈旧，且已设置 `stale-if-error` | 在指令值和最大 TTL 中较小者的时间范围内提供陈旧副本 | `age` 超过 `max-age`；日志中有源站错误 | 服务中断持续了多久 |
| 源站宕机，最小或最大 TTL > 0，且设置了 `no-cache`，但没有 `stale-if-error=0` | 可以提供之前获取的副本（第 6 节中的易错点） | 原本预期返回错误的响应 | 对于相应内容，这种行为是否可以接受 |
| 缓存键变长（添加请求头或 Cookie） | 命中率下降，源站延迟和负载上升 | CloudWatch 缓存命中率、源站请求数 | 是哪个值拆分了缓存键（比较策略） |
| 源站证书不匹配或过期 | 未命中请求会向查看器返回 `502` | 查看器收到 `502`；源站 TLS 错误 | 命中请求是否受到影响（不会） |
| 安全组更改移除了 CloudFront 来源 | 未命中请求连接失败；命中请求继续成功 | 未命中时返回 `504`（阻止 CloudFront 流量的源站防火墙或安全规则会返回 504）；安全组规则历史记录 | 内部 ALB 是否因此可以从互联网访问（不可能：它没有公共地址） |
| 通过失效修复错误部署 | 边缘会重新获取内容；浏览器和代理可能仍保留旧副本 | 失效状态；先出现 `x-cache: Miss`，随后为 `Hit` | 用户的浏览器是否已更新（只有版本化名称才能保证这一点） |

**恢复过程会产生流量负载**。失效或源站中断后，许多 POP 会同时未命中。区域边缘缓存、Origin Shield 和请求合并会减少源站请求数量，但仍需为缓存重新填充预留源站容量。没有观察到错误，只表示采样没有捕获到错误。

## 13. 交付成果与完成标准

| 交付成果 | 完成标准 |
|---|---|
| 路径图 | 绘出查看器、POP、区域边缘缓存、Origin Shield（如果使用）和源站，区分缓存层级与连接链路，并标出会跳过区域边缘缓存的请求 |
| 请求头观察记录 | 记录两次请求的 POP、`x-cache`、`age`、`date` 和 `cache-control`，并为每个结论关联一条规则 |
| 缓存行为表 | 按路径列出缓存键、TTL、源站请求策略、失效或版本控制方案，并说明是否使用 Origin Shield |
| 源站路径和规则 | 绘制 VPC origin 到内部 ALB 的路径，标明安全组规则来源（服务安全组或前缀列表）和各链路的 TLS 表 |
| 故障表 | 每一行都包含预期行为、证据及其局限 |

当你能够根据资料解释请求如何被导向 POP、由哪个层级响应以及原因、缓存键和 TTL 规则如何决定命中率、失效与版本化名称的区别，以及为何源站只能通过 CloudFront 访问时，本练习册就完成了。接下来学习[边缘安全](./09-edge-security-waf-ddos.md)练习册，了解同一路径上的攻击防护视角；查看[WAF、边缘和 API 安全](../../security/14-waf-edge-api-security.md)中的 WAF 部署位置；并完成[测验](../../quizzes/networking/expert/08-cdn-edge-delivery-quiz.md)。

## 参考资料

Amazon CloudFront 开发人员指南

- [什么是 Amazon CloudFront？](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Introduction.html)（最低延迟路由、AWS 网络）
- [CloudFront 如何交付内容](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/HowCloudFrontWorks.html)（通过 DNS 将请求路由到 POP、区域边缘缓存、会跳过区域边缘缓存的请求）
- [使用 Amazon CloudFront Origin Shield](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-shield.html)（绕过行为、区域、计费依据、`OriginShieldHit`）
- [了解缓存键](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/understanding-the-cache-key.html)、[使用策略控制源站请求](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/controlling-origin-requests.html)
- [管理内容在缓存中的保留时长（过期）](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Expiration.html)（TTL 表、`stale-while-revalidate`、`stale-if-error`、最小 TTL 警告）
- [通过失效移除文件内容](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Invalidation.html)、[文件失效费用](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/PayingForInvalidation.html)
- [配额](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cloudfront-limits.html)（失效率、VPC origins、源站访问控制）
- [自定义源站的请求和响应行为](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/RequestAndResponseBehaviorCustomOrigin.html)（持久连接、请求合并、`Via`、源站协议；其中仅支持 HTTP/1.1 的说明早于 2026 年 11 月的 Origin HTTP version 设置）
- [分配设置参考](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesGeneral.html)（支持的 HTTP 版本、HTTP/2 和 HTTP/3 要求）
- [要求 CloudFront 与自定义源站之间使用 HTTPS](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-https-cloudfront-to-custom-origin.html)（源站协议策略、源站证书名称）
- [限制对 Amazon S3 源站的访问](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html)（OAC）
- [使用 VPC origins 限制访问](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)（要求、安全组、限制）
- [源站设置：Origin HTTP version](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesOrigin.html#DownloadDistValuesOriginHttpVersion)（`OriginHttpVersion`、回退到 HTTP/1.1 的情况）
- [CloudFront 的源站相互 TLS](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-mtls-authentication.html)、[启用源站相互 TLS](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-enable-mtls-distributions.html)（不能与 VPC origins 一起使用）
- [限制对 AWS Lambda Web Function 源站的访问](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-lambda-web.html)（`IamAuth`、OAC、`aws:SourceArn` 策略）
- [网络调用的辅助方法](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/helper-functions-network-calls.html)（`cf.fetch()`、`cf.beacon()`、每次调用只允许一次网络调用、1 秒超时）
- [标准日志记录](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logging.html)（`s-ip`、持续部署字段、`x-edge-mqcs`、CMCD 字段）、[添加 CloudFront 请求头](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/adding-cloudfront-headers.html)
- [CloudFront 边缘服务器的位置和 IP 地址范围](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/LocationsOfEdgeServers.html)（托管前缀列表）
- [申请 Anycast 静态 IP](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/request-static-ips.html)
- [查看 CloudFront 和边缘函数指标](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/viewing-cloudfront-metrics.html)（缓存命中率、源站延迟）、[标准日志文件字段](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logs-reference.html)
- [限制对 Application Load Balancer 的访问](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/restrict-access-to-load-balancer.html)（ALB 证书所在区域与 us-east-1 查看器证书的区别）
- [HTTP 504 状态码（网关超时）](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/http-504-gateway-timeout.html)（源站防火墙阻止 CloudFront）

AWS 其他资料

- [Elastic Load Balancing 的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html)（内部负载均衡器方案）
- [AWS 白皮书：源站 HTTPS 配置](https://docs.aws.amazon.com/whitepapers/latest/secure-content-delivery-amazon-cloudfront/origin-https-configuration.html)（源站证书条件、SNI、`502`）
- [AWS Knowledge Center：CloudFront 支持哪些协议？](https://repost.aws/knowledge-center/cloudfront-supported-protocols)（默认启用 HTTP/1.0 和 1.1；其中关于到源站使用 HTTP/1.1 的说明早于 Origin HTTP version 设置）
- [AWS Knowledge Center：X-Cache: Miss from CloudFront](https://repost.aws/knowledge-center/cloudfront-x-cachemiss-error)、[自定义对象缓存与源站请求头](https://repost.aws/knowledge-center/cloudfront-custom-object-caching)（`x-cache` 值、`x-amz-cf-pop`）
- [AWS Knowledge Center：在美国东部（弗吉尼亚北部）关联证书](https://repost.aws/knowledge-center/migrate-ssl-cert-us-east)
- [Amazon CloudFront 常见问题](https://aws.amazon.com/cloudfront/faqs/)（较早的并发失效限制）、[Amazon CloudFront 定价](https://aws.amazon.com/cloudfront/pricing/)
- [AWS Networking 博客：通过 CloudFront VPC Origins 访问私有 AI 智能体](https://aws.amazon.com/blogs/networking-and-content-delivery/private-ai-agent-with-websocket-streaming-over-cloudfront-vpc-origins-and-the-next-generation-of-opensearch-serverless-for-knowledge-retrieval/)（VPC origin 按 ARN 路由、源站证书）
- [AWS Networking 博客：CloudFront 托管前缀列表](https://aws.amazon.com/blogs/networking-and-content-delivery/limit-access-to-your-origins-using-the-aws-managed-prefix-list-for-amazon-cloudfront/)（规则权重为 55）

标准

- [RFC 9111：HTTP 缓存](https://www.rfc-editor.org/rfc/rfc9111.html)（缓存键、新鲜度、`Age`、`no-cache`、`s-maxage`）
- [RFC 5861：陈旧内容的 HTTP Cache-Control 扩展](https://www.rfc-editor.org/rfc/rfc5861.html)
- [RFC 9110：HTTP 语义](https://www.rfc-editor.org/rfc/rfc9110.html)（`Via`）
- [RFC 4786：Anycast 服务的运行](https://www.rfc-editor.org/rfc/rfc4786.html)、[RFC 7871：DNS 查询中的客户端子网](https://www.rfc-editor.org/rfc/rfc7871.html)
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html)（示例地址）

考试范围（仅用于选择主题）

- [AWS Certified Advanced Networking - Specialty (ANS-C01) 考试指南](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01.html)
