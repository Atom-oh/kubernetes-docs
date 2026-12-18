# 09. 边缘安全：WAF 和 DDoS 防御

> **最后更新**：2026年12月15日
> **实验范围**：仅限桌面演练。你将在纸上编写一份计数模式规则计划；本工作簿不会创建 Web ACL、分配、Shield 订阅、负载均衡器或 Kubernetes 对象，也不会向任何系统发送攻击流量或负载流量。
> **核验状态**：已查阅 AWS WAF、AWS Shield 和 Amazon CloudFront 开发人员指南、AWS WAF API 参考、AWS DDoS 弹性白皮书、RFC 4987 和 OWASP Top 10 2021 页面；并根据所引用的 What's New 帖子及其链接的开发人员指南页面，核验了 2026 年 12 月新增内容（自动 SDK 集成、机器人置信度级别、`LATEST` 版本、定向机器人控制、通过关联账户变现 AI 流量、安全分析）。没有部署任何规则，也没有测量任何流量；练习中的数字是一个演算场景，并非观测结果。

完成本工作簿后，你应该能够说出攻击针对的层，说明攻击在路径上的**哪个位置**被哪种控制措施阻止，制定一份从计数模式开始、包含已测量预期和回滚触发条件的 AWS WAF 规则计划，并解释为什么攻击者可以绕过所有边缘控制措施——只要源站本身仍可从互联网访问。

本章基于[工作簿 08](./08-cdn-edge-delivery.md#edge-origin-path) 中从边缘到源站的路径（CloudFront → VPC 源站 → 内部 ALB），不会重新讲解该内容。服务器本身的主机防火墙见[入门 06](../beginner/06-firewalls-host-security.md)。WAF 的放置位置、规则排序陷阱、请求正文检查限制、转发的客户端 IP 和完整日志字段列表见 [WAF、边缘和 API 安全](../../security/14-waf-edge-api-security.md)；本工作簿链接到这些章节，而不是重复其内容。Pod 级规则见[网络策略](../../security/04-network-policies.md)，Ingress 侧见[AWS Load Balancer Controller](../03-aws-lb-controller.md)。控制器文档中的示例使用 `alb.ingress.kubernetes.io/scheme: internet-facing`；**本课程的边缘设计中，ALB 是内部的**（`alb.ingress.kubernetes.io/scheme: internal`），并位于 CloudFront VPC 源站之后，因此阅读这些示例时，请将该值改为 `internal`。使用 BGP 的 Anycast 路由见[工作簿 02](./02-routing-policy-convergence.md)，TCP 握手见[网络基础知识第 2 部分](../../basics/06-network-fundamentals-part2.md)。

**准备情况**：文本编辑器和 AWS 文档。无需 AWS 账户。自行构建设计会产生 AWS WAF 费用（按 Web ACL、规则和每百万个请求收费；Bot Control、账户接管防护、Anti-DDoS 规则组〔除非由 Shield Advanced 覆盖〕、CAPTCHA 和 Challenge、超过 1,500 WCU 的容量以及日志记录还会产生额外费用）、CloudFront 和负载均衡器费用；如果订阅，还会产生 AWS Shield Advanced 费用（定价页面列出的月费起价为 3,000 美元，需签订一年期合约）。**这些费用和清理工作由学习者自行承担**。除非有书面批准的测试计划，否则切勿使用攻击流量进行测试，包括针对自己的资源进行测试。

## 1. 带着问题阅读

考试范围仅用于决定阅读内容。数字和行为依据第一列中的官方页面。

| 阅读内容 | 对应的考试范围 | 用自己的话回答的问题 |
|---|---|---|
| [AWS Shield Standard 概览](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-standard-summary.html)、[Shield 针对 CloudFront 和 Route 53 的缓解逻辑](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-event-mitigation-logic-continuous-inspection.html) | ANS-C01 领域 4：网络安全、合规与治理，任务 4.1（使用 AWS WAF 和 AWS Shield 保护入站流量） | 针对 CloudFront 分配的 SYN flood 攻击为什么不会变成源站上的 SYN flood？ |
| [使用规则操作](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html)、[基于速率的规则设置](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html)、[Web 请求标记](https://docs.aws.amazon.com/waf/latest/developerguide/waf-labels.html) | 领域 4，任务 4.1（威胁模型、缓解策略） | 哪些操作会结束请求评估，哪些操作会让后续规则继续检查该请求？ |
| [AWS Shield Advanced 功能](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-capabilities.html)、[Anti-DDoS 托管规则组](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-anti-ddos.html) | 领域 4，任务 4.1 | Shield Advanced 增加了哪些 Shield Standard 不具备的功能？使用前需要满足什么条件？ |
| [测试和调优防护措施](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing.html)、[记录 Web ACL 流量](https://docs.aws.amazon.com/waf/latest/developerguide/logging.html)、[查看采样请求](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-view-sample.html) | 领域 4，任务 4.2（通过监控和日志记录验证并审计安全性） | 哪个日志字段表明计数模式中的规则本来会匹配？ |
| [OWASP Top 10 2021](https://owasp.org/Top10/2021/) | 领域 4，任务 4.1（常见安全威胁） | 边缘 WAF 可以降低哪几类风险？哪些问题只能由应用程序修复？ |

阅读后，画出从客户端到 Pod 的路径，并标出第 2 节中每种攻击在哪个位置被阻止。设计评审如果无法指出某种攻击的阻止位置，就说明尚未覆盖该攻击。

## 2. 威胁层：每种攻击会耗尽什么资源

只要问攻击试图耗尽哪种资源，就更容易确定其位置：链路带宽、连接状态、TLS 处理 CPU，还是应用程序处理能力。

| 层 | 攻击 | 机制 | 耗尽的资源 |
|---|---|---|---|
| L3 | **UDP 反射** | 攻击者将受害者地址伪造成小型 UDP 请求的源地址，向第三方服务器（DNS、NTP、SSDP、CLDAP、Memcached、CharGen、QOTD）发送请求；这些服务器随后向受害者发送大得多的响应。AWS 白皮书给出的 DNS 放大倍数为 28 至 54 倍 | 链路和网络容量 |
| L4 | **SYN flood** | 大量 SYN 未能完成三次握手（[第 2 部分](../../basics/06-network-fundamentals-part2.md)） | 监听端的半开连接队列（[RFC 4987](https://www.rfc-editor.org/rfc/rfc4987.html) §2.2）；攻击不必填满链路 |
| L6 | **TLS 滥用** | 将无法读取的数据作为握手数据发送、无休止地重新协商，或快速建立并关闭会话 | 终止 TLS 一侧的 CPU |
| L7 | **HTTP flood** | 发送看起来像合法用户请求的请求，有时还会模仿人类浏览行为 | 应用程序容量；少量流量也可能足够 |
| L7 | **破坏缓存** | 通过改变查询字符串发起 HTTP flood，迫使 CDN 转发每个请求（[工作簿 08](./08-cdn-edge-delivery.md) 第 5 节） | 缓存之后的源站容量 |
| L7 | **漏洞利用尝试** | 发送针对已知漏洞类别（第 4 节）的有效载荷 | 机密性和完整性，而非容量 |
| L7 | **机器人、抓取程序、凭证填充** | 自动窃取内容，并使用泄露的用户名和密码组合尝试登录 | 业务逻辑和账户；白皮书指出，这些严格来说并非 DDoS，但看起来很像 |

由此可得出两点。第一，反射攻击需要具备伪造源地址的能力；实施源地址验证的网络（[BCP 38](https://www.rfc-editor.org/info/bcp38)）可以消除这种能力。第二，L7 攻击使用格式正确的流量，因此只检查数据包有效性的控制措施无法阻止它：必须使用能够读取请求的控制措施。

## 3. 每种攻击会在哪里被阻止

| 攻击 | 阻止位置 | 机制 | 负责人 |
|---|---|---|---|
| UDP 反射 | CloudFront 边缘 | Shield 缓解措施只允许对 Web 应用有效的流量通过；CloudFront 只接受格式正确的连接 | AWS（自动） |
| SYN flood | CloudFront 边缘 | Shield TCP SYN 代理在连接到达服务前验证握手（无状态 SYN cookie） | AWS（自动） |
| TLS 滥用 | CloudFront 边缘 | TLS 在边缘终止，因此源站只会看到格式正确的请求（[工作簿 08](./08-cdn-edge-delivery.md) 第 7 节） | AWS（自动） |
| HTTP flood、破坏缓存 | 边缘的 WAF Web ACL | 基于速率的规则、Anti-DDoS 托管规则组、Challenge | 你 |
| 漏洞利用尝试 | WAF Web ACL，然后是应用程序 | 托管规则组用作第一道过滤；应用程序负责输入验证和授权 | 你 |
| 凭证填充 | WAF（账户接管防护），然后是应用程序 | 被盗凭证检查和登录频率限制；应用程序负责 MFA 和锁定策略 | 你 |
| 直接针对源站的任何攻击 | **无处阻止**，除非源站没有公共访问路径 | 隐藏源站（第 8 节） | 你 |

**SYN cookie** 让监听端在 SYN-RECEIVED 状态下无需为连接保留状态：服务器将所需信息编码到 SYN-ACK 的序列号中，并在收到有效 ACK 时重建状态（[RFC 4987](https://www.rfc-editor.org/rfc/rfc4987.html) §3.6）。AWS 白皮书将边缘服务的无状态 SYN flood 缓解描述为：使用 SYN cookie 验证入站连接后再转发，并指出现代操作系统默认启用 SYN cookie。CloudFront 还会与源站保持持久连接，因此查看者建立新连接并不意味着源站也建立新连接。AWS WAF 和安全组都无法替代这一机制：AWS WAF 检查 HTTP 请求，因此只有在连接建立后才会起作用；安全组则根据源地址、协议和端口允许或拒绝流量，不会限制速率。

**吸收攻击流量**需要具备超过洪泛流量的容量。AWS 关于 Shield 缓解 CloudFront 攻击的页面指出，CloudFront 结合使用 DNS 流量导向和 Anycast 路由，在靠近攻击源的位置缓解攻击并隔离故障。这与工作簿 08 的说明一致：DNS 会将每个查看者导向一个 POP，攻击流量会落到多个 POP，而不是单个源站。Shield 缓解功能与边缘服务集成；白皮书指出，这会将缓解时间从数分钟缩短到不到一秒。

**被拒绝流量的费用**：白皮书指出，对于被 CloudFront 或 AWS WAF 拒绝的请求，HTTP 请求和数据传出均不收费。WAF 阻止请求时，会产生 WAF 请求检查费用，但不会占用源站容量。

**实用要点**：边缘可以阻止流量规模，但不能决定谁可以执行什么操作。AWS WAF 可以缩小漏洞利用和滥用的攻击面，但[授权仍由应用程序负责](../../security/14-waf-edge-api-security.md)（该章节第 1 节）。如果设计中 WAF 是业务操作的唯一检查点，就存在单点故障。

## 4. OWASP Top 10 2021 以及边缘 WAF 能做什么

[OWASP Top 10 2021](https://owasp.org/Top10/2021/) 包含十类 Web 应用程序风险，即 A01 至 A10。OWASP 此后发布了 2025 版；本工作簿使用 2021 年列表。AWS 将其核心规则集描述为针对 OWASP 出版物（例如 Top 10）中所述的“某些高风险且经常出现的漏洞”提供防护。应将托管规则视为对已知请求模式的过滤器，而不是对某个类别的全面覆盖。

| 2021 年类别 | 边缘 WAF 能发挥的作用（AWS 托管规则组示例） | 只有应用程序或平台才能采取的措施 |
|---|---|---|
| A01 访问控制失效 | 作用有限：请求看起来合法 | 对每个请求进行对象级授权 |
| A02 加密失败 | WAF 无法提供 | 为每段链路启用 TLS（[工作簿 08](./08-cdn-edge-delivery.md) 第 7 节），处理好密钥和数据 |
| A03 注入 | SQL 注入规则（`AWSManagedRulesSQLiRuleSet`，200 WCU）、核心规则集中的跨站脚本规则 | 参数化查询、输出编码 |
| A04 不安全设计 | 无 | 威胁建模、业务限制 |
| A05 安全配置错误 | 间接发挥作用 | 配置审查；源站可从公网访问属于边缘设计的配置错误（第 8 节） |
| A06 易受攻击和过时的组件 | 已知恶意输入（`AWSManagedRulesKnownBadInputsRuleSet`，200 WCU），例如 Log4j 和 Java 反序列化模式 | 应用补丁；WAF 规则只能争取时间 |
| A07 身份识别和身份验证失败 | 账户接管防护（`AWSManagedRulesATPRuleSet`，50 WCU，收费） | MFA、账户锁定、会话处理 |
| A08 软件和数据完整性失效 | 无 | 签名构件、供应链控制 |
| A09 安全日志记录和监控失效 | WAF 日志和指标是其中一项输入（第 9 节） | 跨层关联和告警 |
| A10 服务器端请求伪造（SSRF） | 核心规则集中的规则会查找尝试窃取 EC2 元数据的行为（`EC2MetaDataSSRF_*`） | 出站流量控制和应用程序中的 URL 验证 |

核心规则集（`AWSManagedRulesCommonRuleSet`）需要 700 WCU。它还会强制执行大小限制，例如 `SizeRestrictions_BODY` 会阻止正文超过 8 KB 的请求，这是上传路径中常见的误报来源（第 10 节）。

## 5. AWS WAF 模型

**Web ACL**。AWS WAF 控制台现在将 Web ACL 称为**防护包（Web ACL）**；本工作簿沿用“Web ACL”这一称呼。Web ACL 保存规则和规则组，并为没有任何规则终止处理的请求设置**默认操作**（Allow 或 Block）。每个资源最多只能关联一个 Web ACL，而一个 Web ACL 可以保护多个资源。

**范围**。CloudFront 的 Web ACL 是**全局**的：其区域固定为美国东部（弗吉尼亚北部）。通过 CLI 时需要传入 `--scope=CLOUDFRONT --region=us-east-1`；通过 API 和 SDK 时则使用 `us-east-1` 终端节点。与 CloudFront 分配关联的 Web ACL 不能再关联其他资源类型；ALB 等区域资源需要在自身所在区域另设一个 `REGIONAL` Web ACL。Amplify 应用是这一模式的例外：指南将其列为区域资源，但其 Web ACL 必须在全局 CloudFront 范围内创建（完整资源列表见 [security/14 第 1 节](../../security/14-waf-edge-api-security.md)）。

**规则、规则组和优先级**。规则由语句和操作组成。规则组是可重用的规则集合，可以是你自己的规则，也可以是**托管规则组**（AWS Managed Rules、AWS Marketplace 卖家提供的规则）。AWS WAF 按数值从低到高的优先级评估规则，直到某条规则终止评估或所有规则均处理完毕；在规则组内部，则使用该规则组自身的优先级。有关排序陷阱（过早使用宽泛的 Allow、豁免整个规则组），请参阅 [security/14 第 3 节](../../security/14-waf-edge-api-security.md)。

**操作：**

| 操作 | 是否结束评估？ | 行为 |
|---|---|---|
| Allow | 是 | 将请求转发到受保护资源；你自己的规则可以插入自定义请求标头 |
| Block | 是 | 默认情况下，受保护资源返回 `403 (Forbidden)`；你自己的规则可以定义自定义响应 |
| Count | 否 | 统计匹配次数，然后继续评估下一条规则；可以添加标记和自定义请求标头 |
| CAPTCHA | 取决于令牌 | 令牌有效且未过期时，行为与 Count 相同。令牌缺失、无效或已过期时，会阻止请求；如果客户端能够显示 CAPTCHA，则发送 CAPTCHA 谜题 |
| Challenge | 取决于令牌 | 令牌逻辑相同，但使用静默的浏览器质询，而非谜题 |

只有浏览器在安全上下文中访问 HTTPS 终端节点时，CAPTCHA 和 Challenge 才会运行，而且两者都会产生额外费用。非浏览器的 API 客户端无法完成这些操作，因此应单独测试机器 API；AWS WAF 还提供应用程序集成 SDK，可向应用发出的请求添加令牌。AWS 还增加了 **Monetize** 操作（HTTP `402 Payment Required`，仅适用于 CloudFront Web ACL，会终止评估，不能用于基于速率的规则）；它不属于本工作簿的练习范围，其 2026 年 11 月的付款变更将在本节末尾说明。

**基于速率的规则**。基于速率的规则会在一个**评估窗口**（60、120、300 或 600 秒；默认值为 300 秒）内，按每个**聚合实例**（例如每个源 IP）统计请求，并对超过**限制**（最小值为 10）的实例后续匹配请求应用相应操作。除 Allow 之外，任何操作都可以使用。**范围缩小语句**会限制计数和操作所针对的请求，例如只处理对 `/login` 的 `POST` 请求。设计时需要考虑以下行为：

- AWS WAF 使用一种对近期请求赋予更高权重的算法估算速率，因此限制会接近配置值，而不是精确等于该值。
- 指南称系统会频繁检查速率，且检查频率独立于窗口；API 参考称大约每 10 秒检查一次。开始限流前，过快的请求可能会持续到达数分钟；速率下降后，限流也可能继续一段时间，通常不到 30 秒。
- 更改限制、窗口、聚合方式、转发 IP 配置或范围会**重置计数**，并可能导致限流暂停最多一分钟。
- 基于速率的语句不能嵌套在另一个语句中（例如 `NotStatement`），但其范围缩小语句可以包含嵌套语句。
- 如果只按 IP 聚合，`GetRateBasedStatementManagedKeys` 会列出当前正被限流的地址。

有关 CloudFront → ALB → Ingress 路径上应按哪个客户端地址聚合，请参阅 [security/14 第 5 节](../../security/14-waf-edge-api-security.md)。

**标记**。标记是匹配规则添加到请求上的元数据；在该 Web ACL 的剩余评估过程中，标记会保留，后续规则可通过**标记匹配语句**读取标记。你定义的标记格式为 `awswaf:<account id>:<rulegroup or webacl>:<name>:<namespace>:...:<label name>`；托管规则组的标记格式为 `awswaf:managed:<vendor>:<rule group name>:...`，例如 `awswaf:managed:aws:core-rule-set:NoUserAgent_Header`。所有 AWS Managed Rules 规则组都会添加标记。主要模式是：将规则设为 Count，使其只添加标记，然后添加一条后续规则，根据标记组合做出决定。标记还会生成 CloudWatch 标记指标；自 2026 年起，规则可以通过动态标记插值，将标记值复制到发往源站的自定义请求标头中（[工作簿 11 第 7 节](./11-waf-rule-engineering.md#label-interpolation)）。

**覆盖托管规则**。有两种不同的开关：

| 覆盖方式 | 会发生什么 | 是否用于测试？ |
|---|---|---|
| **规则操作覆盖**（`RuleActionOverrides`，针对规则组内部的每条规则设置） | 匹配请求会完全按照该规则的覆盖操作处理，例如 Count；规则组继续评估其他规则 | 是，这是文档指定的测试规则组的方法 |
| **将规则组返回操作覆盖为 Count** | 规则组正常评估，并在第一次匹配到终止操作时停止；只有返回给 Web ACL 的结果会变成 Count | 否：指南指出这不会改变规则组的评估方式，因此该请求不会继续评估组内后续规则 |

`RuleActionOverrides` 于 2022 年 10 月取代了旧的 `ExcludedRules` 设置。

**容量（WCU**）。Web ACL 容量单位用于衡量规则运行所需的资源；它们不会改变流量检查方式。简单语句所需容量低于正则表达式模式集或 JSON 正文检查等操作。规则组的**容量在创建时确定且不可更改**（最多 5,000 WCU）；在 Web ACL 中使用规则组时，按其容量计费，而非按其当前内容计费。Web ACL 最多可使用 5,000 WCU；基础价格包含 1,500 WCU，超出部分按分级价格额外收费。`CheckCapacity` API 可在部署前返回规则列表的容量。

**传播**。更改需要几秒到几分钟才能传播到所有位置，因此在短时间内，某个位置可能已应用新操作，另一个位置仍在应用旧操作。

### 2026 年 11 月更新：宣布简化 WAF 定价

根据[2026 年 11 月 23 日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/)，自 **2027 年 2 月 1 日**起，AWS WAF 定价将简化为三个维度：你保护的资源、WAF 检查的流量，以及你采用的防护级别。按 Web ACL、规则、规则组订阅和容量级别分别收费的项目将取消；添加或更改规则也不再改变费率。本工作簿中的定价说明（准备说明中的费用列表，以及上文所述超过 1,500 WCU 后的分级费用）反映的是现行模式，该模式适用于定价切换之前；估算 2027 年 2 月之后的费用时，请根据[新定价页面](https://aws.amazon.com/waf/pricing/)重新计算。公告还指出，每个 Web ACL 将包含最多 2,500 WCU，无需额外付费（原来为 1,500 WCU）；可免费添加 Bot Control 常见防护和 Anti-DDoS 规则组；只有由 Bot Control 定向防护、Fraud Control、API Security 和 AI Security 等高级防护评估的流量才会收取高级请求费用。首尔也在列出的区域中。

### 2026 年 10 月和 11 月更新：定向 Bot Control 入门及自动 SDK 集成

定向 Bot Control 和 Fraud Control 组依赖 AWS WAF JavaScript SDK 提供的浏览器信号。两项公告改变了启用这些功能的方式。

**自动 SDK 集成**（[2026 年 10 月 30 日](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-waf-automatic-sdk-integration-amazon-cloudfront/)）。对于包含定向级别 Bot Control、账户接管防护（ATP）或账户创建欺诈防护（ACFP）的 CloudFront 范围 Web ACL，CloudFront 会将 SDK 脚本标签插入所提供的 HTML 中，无需更改应用程序，也无需支付额外费用。在 API 中，此设置位于 Web ACL 的 `AssociationConfig` 中，键为 `CLOUDFRONT`，配置项为 `ChallengeJavascriptSdkInjection`。开发人员指南列出了规划时需要考虑的副作用：

- **默认状态**。在控制台中创建且包含符合条件规则组的新 Web ACL 默认启用；通过 API 创建 Web ACL 时默认关闭；向现有 Web ACL 添加符合条件的规则组时也默认关闭。不含该设置的 `UpdateWebACL` 请求会将其关闭，即使之前已在控制台中启用。
- **所有允许的对象都会改变**。CloudFront 会以未压缩形式向源站请求对象（若要继续压缩交付，请在缓存行为中启用压缩），并移除 `Range` 和 `If-Range`，对所有内容类型都返回完整对象和 `200`。此设置适用于整个 Web ACL，不能限制到特定路径；页面可以使用 `Cache-Control: no-transform` 选择退出。
- **不会添加标签的页面**。只有靠近顶部包含 `head` 元素的 `200` `text/html` 响应会被修改。不支持 Origin Shield；未缓存请求速率较高时、某些 Lambda@Edge 场景下，以及嵌入式 POP 中，可能无法添加标签。内容安全策略必须允许 `https://*.awswaf.com`；不支持搭配 nonce 或哈希值使用的 `'strict-dynamic'`。
- **这不是移动 SDK**。只会插入 JavaScript SDK，不会插入 CAPTCHA JavaScript API 或移动 SDK。插入失败时会默认放行；没有指标或日志字段记录响应是否收到标签，因此对缺少令牌的请求采取操作的规则应先设为 Count。

**机器人置信度级别、`LATEST` 和定向机器人控制设置**（[2026 年 11 月 17 日](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-bot-control-onboarding/)）。`AWSManagedRulesBotControlRuleSet` 的 8.0 版会将针对请求的定向检测汇总为一个标记：`awswaf:managed:aws:bot-control:targeted:signal:bot_signal:high`、`:medium` 或 `:low`。可通过 `TGT_SignalBotHigh`、`TGT_SignalBotMedium` 和 `TGT_SignalBotLow` 匹配这些标记；这些规则默认使用 Count。AWS 建议对 High 和 Medium 使用 CAPTCHA，对 Low 使用 Challenge。新的 `LATEST` 版本始终指向最新的 Bot Control 静态版本。仅适用于 CloudFront 范围防护包且不适用于 CloudFront 固定费率套餐的控制台设置 **Targeted bot control**，会在现有规则之后添加定向级别的规则组，启用机器学习，按级别应用建议操作，设置 `LATEST` 并提供自动 SDK 集成。对于区域 Web ACL，需要手动添加规则组并覆盖各级规则。

对本工作簿设计的影响：

- 与默认版本不同，`LATEST` 不会提前通知，也没有发布候选阶段，因此检测行为可能在没有变更工单的情况下改变。决定是否允许 Bot Control 自动切换版本，并在每次发布后监控置信度级别的标记指标。如果之后固定到其他版本，控制台设置将关闭，并停止管理各级操作。
- 建议的 CAPTCHA 和 Challenge 操作只适用于浏览器。第 10 节中的移动 `/api/*` 流量仍然无法完成这些操作；自动集成也不会插入移动 SDK。应集成移动 SDK，或使用范围缩小语句排除该路径；指南也建议对合法的自动化客户端采用此做法。在审查各级规则期间，应继续将其设为 Count。

### 2026 年 11 月更新：AI 流量变现的 Stripe 付款

根据[2026 年 11 月 5 日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-stripe-fiat-payouts/)，Monetize 付款现在可以通过 Stripe 结算，也可以结算到自行管理的稳定币钱包。智能体收到 `402` 响应后仍使用稳定币凭证付款；使用 Stripe 时，款项会以当地货币结算到你的 Stripe 余额，因此你无需持有稳定币或运行钱包。在 Web ACL 的 `MonetizationConfig` 中，此配置是引用关联账户 ARN 的 `ConnectedAccountConfigs` 条目。你应在 Billing and Cost Management 控制台的 **Payment preferences** 下创建该关联账户，而不是直接向支付提供商创建；引用该账户需要 `payments:GetConnectedAccount` 权限。公告描述了在 AWS WAF 控制台中通过 Stripe Connect 关联 Stripe 账户，而开发人员指南描述的是 Billing 控制台路径。关联账户仅在商业分区中可用；这些账户不支持 `TEST` 货币模式；同一支付网络链只能由 `CryptoConfig` 或关联账户二者之一使用，不能同时用于两者。该集成面向通过 CloudFront 使用 AWS WAF 的客户开放，不额外收费；AWS WAF 标准费用和 Stripe 处理费仍适用。Monetize 仍不属于本工作簿的练习范围。

## 6. AWS Shield Standard 和 Shield Advanced

| | Shield Standard | Shield Advanced |
|---|---|---|
| 费用和启用 | 所有 AWS 客户均自动获得，无额外费用 | 订阅服务；定价页面列出的月费起价为 3,000 美元，需签订一年期合约并自动续订。只保护你明确添加的资源（或通过 AWS Firewall Manager Shield Advanced 策略添加的资源） |
| 覆盖范围 | 最常见、频繁发生的网络层和传输层攻击；CloudFront 分配、Route 53 托管区域和 Global Accelerator 标准加速器均可获得针对所有已知网络层和传输层攻击的防护 | CloudFront、Route 53 托管区域、Global Accelerator 标准加速器、弹性 IP 地址（以及其后的 EC2 实例和 NLB）、ALB 和 Classic Load Balancer |
| 应用层（L7） | 本身不提供；L7 防护由 WAF 负责 | 使用 AWS WAF Web ACL；受保护资源的标准 WAF 费用在 1,500 WCU 和默认正文大小范围内由其覆盖。Bot Control、CAPTCHA、超过 1,500 WCU 的容量和更大正文的检查不在覆盖范围内。订阅还包含 Anti-DDoS 规则组，无需额外费用；每个付款方每月最多 500 亿个 AWS WAF 请求的费用也包含在内（超出后每百万个请求收费 0.15 美元） |
| 自动 L7 缓解 | 无 | 见下一段 |
| 响应团队 | 无 | **Shield 响应团队（SRT）**，在攻击期间提供帮助并实施自定义缓解措施；需要 Business Support 或 Enterprise Support 支持计划（DDoS 弹性白皮书将其表述为 Business Support+ 或 Enterprise Support） |
| 检测 | 自动 | 基于 Route 53 运行状况检查的运行状况检测；**主动介入**（由 SRT 联系你）需要启用此功能 |
| 费用保护 | 无 | 针对攻击导致的部分扩展费用提供 Shield Advanced 服务抵扣额 |
| 可见性 | 除服务指标外没有其他信息 | 通过控制台、API 和 CloudWatch 指标查看事件详情；支持保护组 |

**2026 年的自动 L7 缓解**。自 2026 年 3 月 26 日起，**Anti-DDoS 托管规则组**（`AWSManagedRulesAntiDDoSRuleSet`，50 WCU；使用普通 AWS WAF 时会产生额外费用，订阅 Shield Advanced 后则包含在内，无需额外费用）成为 AWS 针对 HTTP 请求洪泛的默认解决方案，并取代 Shield Advanced 的第 7 层自动缓解功能；现有客户仍可继续使用旧功能。该规则组会将流量与资源基线进行比较，在事件期间为每个请求添加标记（`awswaf:managed:aws:anti-ddos:event-detected`），并按置信度为疑似来源添加标记（`low-`、`medium-`、`high-suspicion-ddos-request`）；它会发送静默 Challenge 作为软缓解措施（只有 `GET` 请求可以标记为可接受质询的请求），并通过 Block 进行硬性缓解。旧版 Shield Advanced 功能会添加一个 150 WCU 规则组，需要 24 小时至 30 天来学习基线，可以采用 Count 或 Block；如果 ALB 位于 CDN 后方，其效果会较差，因为 CDN 可能不会转发原始客户端属性。AWS 建议改为在 CloudFront 分配上启用该功能。

## 7. 参考路径上的纵深防御

![边缘安全动画。① 僵尸网络向 CloudFront 边缘发起 L3/L4 洪泛攻击（UDP 反射和 SYN flood）；Shield 在那里吸收攻击流量，没有任何流量到达源站。② 机器人在 /login 上发起格式正确的 HTTPS 洪泛攻击；流量通过 L3/L4 检查，但 WAF Web ACL 中名为 rate-login 的基于速率规则会将其阻止，客户端收到 403 Forbidden。③ 合法的 GET 请求通过 Shield；由于没有 WAF 规则终止其评估，Web ACL 的默认操作 Allow 会将其转发。④ CloudFront 通过 VPC 源站建立连接：私有子网中的服务托管 ENI（10.0.11.25）向内部 ALB（10.0.12.40）发起连接；其安全组只允许 CloudFront-VPCOrigins-Service-SG 或面向源站的前缀列表通过。⑤ ALB 由 scheme 为 internal 的 Ingress 创建，并将请求转发到 Pod IP（10.0.13.31）；该 Pod 的 NetworkPolicy 只允许 ALB 子网通过，随后 Pod 返回 200。没有面向互联网的负载均衡器，也没有允许公共 CIDR 入站的规则。](../../.gitbook/assets/en-networking-expert-09-edge-security-waf-ddos-anim-0.svg)

| 层 | 控制措施 | 允许通过的流量 | 有效性的证据 |
|---|---|---|---|
| 边缘网络 | Shield Standard、CloudFront（DNS 导向、Anycast、SYN 代理、在边缘终止 TLS） | 格式正确的 HTTP(S) 连接 | 网络层事件期间源站负载未变化；订阅后可查看 Shield Advanced 事件数据 |
| 边缘应用 | 全局 Web ACL（`CLOUDFRONT` 范围，us-east-1） | 未被任何规则终止处理的请求，随后执行默认操作 | WAF 日志中的 `terminatingRuleId`、`action`、标记 |
| 源站路径 | VPC 源站到内部 ALB（[工作簿 08](./08-cdn-edge-delivery.md#edge-origin-path)） | 仅允许 CloudFront；ALB 只有私有地址 | 不存在可供测试的互联网路由 |
| ALB 安全组 | 只允许来自 `CloudFront-VPCOrigins-Service-SG`（你的分配）或托管前缀列表 `com.amazonaws.global.cloudfront.origin-facing`（任何分配）的入站流量 | 来自 CloudFront VPC 源站 ENI 的流量 | 安全组规则；预期 ALB 访问日志中只会出现来自 VPC 源站子网的地址 |
| Ingress | AWS Load Balancer Controller，使用 `alb.ingress.kubernetes.io/scheme: internal` 和 `target-type: ip`（[AWS Load Balancer Controller](../03-aws-lb-controller.md)） | 你定义的侦听器规则 | Ingress 事件、目标运行状况 |
| Pod | 来自包含 ALB 子网的 `ipBlock` 的 NetworkPolicy 入站规则（[网络策略](../../security/04-network-policies.md#kubernetes-networkpolicy-spec)） | 来自 ALB 节点的连接 | 如果已启用，可查看 CNI 策略日志中的拒绝连接记录 |
| 主机 | 主机防火墙（[入门 06](../beginner/06-firewalls-host-security.md)） | 节点必须提供服务的端口 | 防火墙计数器 |
| 应用程序 | 身份验证和授权 | 用户获准执行的操作 | 应用程序审计日志 |

**Pod 看到的源地址**。ALB 是代理：ELB 指南指出，服务器访问日志中只包含负载均衡器的 IP 地址；客户端地址则通过 `X-Forwarded-For` 传递，只有在安全系统正确添加该字段时，它才可信。因此，使用 Pod IP 作为目标时，Pod 会看到 ALB 节点的私有地址，这正是上方 NetworkPolicy 指定 ALB 子网的原因。Kubernetes 文档提醒，地址重写是在 NetworkPolicy 处理之前还是之后发生，取决于网络插件、云提供商和 Service 的实现。因此，依赖该规则之前，请先在自己的 CNI 上确认实际观察到的源地址；同时还要记住，如果没有能够执行策略的插件，NetworkPolicy 不会产生任何效果。

**一个还是两个 Web ACL**。CloudFront Web ACL 不能同时关联 ALB。如果你在 ALB 上添加区域 Web ACL，它会作为另一次独立检查，并有自己的日志和费用；[security/14 第 2 节](../../security/14-waf-edge-api-security.md)讨论了何时值得这么做。

## 8. 隐藏源站：可访问的源站为何能绕过边缘

上表中边缘各行的控制措施**只适用于经由分配发送的请求**。如果攻击者找到一个源站可从互联网响应的地址或 DNS 名称，就可以直接向该地址发送请求，一次性绕过 Shield 的边缘流量吸收、全局 Web ACL、基于速率的规则和 CloudFront 的 TLS 终止。此时源站只能依靠自身容量承受原始 SYN flood 和 HTTP flood，而 WAF 日志中不会留下任何记录。

**隐藏源站**意味着源站完全没有通往互联网的路径。在参考设计中，这是一种路由属性，而不是过滤器：内部 ALB 只有私有地址，因此即使后来放宽安全组设置，源站仍无法从互联网访问（[工作簿 08](./08-cdn-edge-delivery.md#edge-origin-path)）。对比 [security/14 选项 A](../../security/14-waf-edge-api-security.md) 描述的较弱设计：使用一个允许 CloudFront 前缀列表流量并检查机密标头的公共 ALB。前缀列表允许**任何** CloudFront 分配通过，包括攻击者自行创建的分配；标头则是共享密钥，一旦泄露便不再有效。本课程不使用这种设计。

**评审时的绕过路径清单**：仍指向早期公共源站的旧 DNS 记录、同一集群中的其他负载均衡器或类型为 `LoadBalancer` 的 Service、NodePort、管理端点，以及提供相同应用程序的测试环境。某一条路径上的私有源站标签，并不能证明不存在其他路径。

## 9. 日志和指标：每种信号能证明什么

| 信号 | 位置 | 可说明的内容 | 局限 |
|---|---|---|---|
| WAF 日志 | 名称以 `aws-waf-logs-` 开头的 CloudWatch Logs 日志组、S3 存储桶或 Amazon Data Firehose 流 | 按请求记录：`terminatingRuleId` 和 `action`；`nonTerminatingMatchingRules` 中的 Count 匹配；`ruleGroupId`；`labels` | 单独计费；可以筛选要保留的请求，并隐藏字段（显示为 `xxx`） |
| CloudWatch 指标 | AWS WAF 指标 | 按操作分组的匹配次数（Count 规则的匹配会显示为 Count 指标），以及每个标记对应的标记指标 | 规则组内部采用 Count 操作的规则不会生成带 Web ACL 维度的指标，只会生成 Rule、RuleGroup 和 Region 维度的指标 |
| 采样请求 | Web ACL 控制台标签页或 `GetSampledRequests` | 最近三小时内，最多提供 100 个匹配某条规则的请求和 100 个采用默认操作的请求，并显示规则、操作和 URI | 需要启用采样；规则组内部 Count 规则的采样请求不会显示在 Web ACL 视图中；日志记录中的数据隐藏不适用于采样 |
| 流量概览控制面板 | WAF 控制台 | CloudWatch 指标的近实时摘要 | 只有汇总数据，不是请求级证据 |
| 安全分析控制面板（2026 年 11 月） | WAF 控制台中的 **Security analytics** | 在一个视图中查看多个区域和 CloudFront 中防护包的请求日志数据，并使用请求搜索和标记筛选器查看 Count 规则本来会阻止什么请求 | 根据定价计划保留 7 至 30 天的数据，不支持导出；区域防护包默认关闭；启用后会在区域之外存储完整请求日志（[security/14 第 6 节](../../security/14-waf-edge-api-security.md)） |
| Shield Advanced 事件 | Shield 控制台、API、CloudWatch | 受保护资源上检测到的事件及其缓解措施 | 仅限订阅用户 |
| CloudFront 日志 | [工作簿 08 第 10 节](./08-cdn-edge-delivery.md) | 边缘每个请求的状态码和结果类型 | 匹配规则记录在 WAF 日志中，因此应关联这两类日志 |

WAF 日志字段的完整列表见 [security/14 第 6 节](../../security/14-waf-edge-api-security.md)。对于采用 Count 操作的规则，**日志和标记指标**是可靠的证据，因为采样请求和 Web ACL 指标可能隐藏托管规则组内部 Count 规则的匹配情况。

## 10. 练习：带回滚触发条件的计数模式规则计划

桌面演练。编写一份计划，以便有人之后能在获批账户中执行；不要部署规则。将结果标记为**演算场景，并非实测**。

**场景**。一家商店通过第 7 节中的参考路径提供 `/assets/*`、`/login`（`POST`，浏览器表单）、`/api/*`（移动应用，非浏览器）和 `/api/upload`（最大 5 MB 的图像）。连续七天的 CloudFront 日志得出以下基线：

| 路径 | 流量量 | 任意 5 分钟内的每 IP 峰值 | 备注 |
|---|---|---|---|
| `POST /login` | 每天 120 万次，成功率 96% | 每个 IP 的请求数第 99 百分位为 18；一个地址 `198.51.100.20` 的峰值为 640 | `198.51.100.20` 是合作伙伴的办公室 NAT 地址，许多员工共用该地址 |
| `/api/upload` | 每天 40,000 次 | 第 99 百分位为 6 | 每个请求正文都大于 8 KB |
| `/api/*`（其他请求） | 每天 900 万次 | 第 99 百分位为 120 | 移动应用无法运行 Challenge 或 CAPTCHA |

Web ACL 的默认操作为 Allow。

**计划（填写或检查每一行）：**

| 优先级 | 规则 | 试用操作 | 试用期间的预期匹配情况 | 切换到 Block 前的决策 |
|---|---|---|---|---|
| 10 | `AWSManagedRulesCommonRuleSet`，通过 `RuleActionOverrides` 将每条规则都覆盖为 Count | Count（逐条规则） | `SizeRestrictions_BODY` 会匹配几乎所有每天 40,000 个 `/api/upload` 请求（正文超过 8 KB）；其他规则对真实用户的匹配接近于零 | 使用范围缩小语句将 `/api/upload` 排除在规则组之外，或让 `SizeRestrictions_BODY` 保持 Count，并为其他路径添加标记匹配规则 |
| 20 | `AWSManagedRulesSQLiRuleSet`，将规则覆盖为 Count | Count（逐条规则） | 对真实用户的匹配接近于零 | 在提升规则之前，调查已知客户端产生的每次匹配 |
| 30 | `rate-login`：基于速率，按 IP 聚合，窗口为 300 秒，限制为 100；范围缩小为 `POST` 且路径以 `/login` 开头 | Count | 普通用户不会匹配（第 99 百分位为 18，远低于 100）；`198.51.100.20` 在超过 100 时会匹配：如果安静一段时间后出现一次持续 5 分钟的孤立流量突发，共 640 个请求，则大约有 540 个请求计入匹配（超出限制的请求）；如果该地址持续更长时间都高于 100，之后几乎所有请求都会被计入，因为规则会一直生效，直到估算速率降至限制以下 | 误报：在范围缩小语句中添加 `NOT`（包含 `198.51.100.20` 的 IP 集），或为该地址另设较高限制 |

以下是第 30 行的片段。它展示的是作出误报决策**之后**的规则，已经加入 `PartnerNat` 排除项；表中描述的试用阶段不包含 `NotStatement`。它是**Web ACL 内的一条规则**，不是完整的 Web ACL，也不是部署命令；`PartnerNat` 是你需要创建的 IP 集。

```json
{
  "Name": "rate-login",
  "Priority": 30,
  "Statement": {
    "RateBasedStatement": {
      "Limit": 100,
      "EvaluationWindowSec": 300,
      "AggregateKeyType": "IP",
      "ScopeDownStatement": {
        "AndStatement": {
          "Statements": [
            { "ByteMatchStatement": { "SearchString": "POST", "FieldToMatch": { "Method": {} },
                "TextTransformations": [{ "Priority": 0, "Type": "NONE" }], "PositionalConstraint": "EXACTLY" } },
            { "ByteMatchStatement": { "SearchString": "/login", "FieldToMatch": { "UriPath": {} },
                "TextTransformations": [{ "Priority": 0, "Type": "NONE" }], "PositionalConstraint": "STARTS_WITH" } },
            { "NotStatement": { "Statement": { "IPSetReferenceStatement": {
                "ARN": "arn:aws:wafv2:us-east-1:111122223333:global/ipset/PartnerNat/<id>" } } } }
          ]
        }
      }
    }
  },
  "Action": { "Count": {} },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "rate-login" }
}
```

**任务：**

1. 完成计划：为每一行写出你要查看的证据（日志字段、指标或标记）、试用时长，以及决策负责人。
2. 解释第 10 行为何使用逐条规则的 `RuleActionOverrides`，而非规则组返回操作覆盖（第 5 节）。
3. 计算在有和没有 `PartnerNat` 排除项时，孤立流量突发和持续峰值下 `rate-login` 的预期 Count 匹配次数，并说明实际数字为何会不同（近似计数、检测延迟，以及速率下降后限流仍会短暂持续）。
4. 为每条你提升为 Block 的规则编写一个**回滚触发条件**。其中必须包含可测量的阈值、时间窗口、负责人和确切操作。例如：“`rate-login` 切换到 Block 后，如果 `/login` 成功率连续 10 分钟低于 96% 基线超过 2 个百分点，或合成登录检查发出的任何请求被阻止，则值班工程师将 `rate-login` 改回 Count 并记录此更改。”请注意，回滚本身需要数秒至数分钟才能传播；对于基于速率的规则，它还会重置计数。
5. 决定移动 `/api/*` 流量应使用什么操作，而不是 Challenge 或 CAPTCHA，并说明原因。
6. 决定是否应将 Anti-DDoS 托管规则组纳入计划；如果纳入，应将其放在第 30 行的什么位置。

**评审标准：**

- 每个预期数字都根据基线表推导，并展示计算过程。
- 每次提升到 Block 都有证据来源，能够查看托管规则组内部的 Count 匹配（日志或标记，而不仅是采样请求）。
- 计划一次只更改一条规则，并留出等待传播的时间，然后再判断结果。
- 计划中不得暴露源站、添加面向互联网的负载均衡器或允许公共 CIDR 入站。

## 11. 观察故障和恢复

本表旨在练习**哪项证据可以确认每项诊断**。如果之后在获批环境中重现某个场景，请准确收集这些证据。

| 故障 | 预期行为 | 证据 | 该证据不能证明什么 |
|---|---|---|---|
| 托管规则阻止合法上传 | 提升规则后，`/api/upload` 返回 `403` | WAF 日志中的 `terminatingRuleId` = 规则组、规则 `SizeRestrictions_BODY`；CloudFront `403` 比率上升 | 规则组中的其他规则都安全 |
| 攻击期间更改了速率限制 | 限流暂停最多一分钟 | 更改记录；Count 或 Block 指标下降后恢复 | 新限制是正确的 |
| 从 Block 回滚为 Count | 某些位置短时间内仍会阻止请求 | Block 指标在数秒至数分钟内下降 | 在某个时间点，所有位置都已应用新设置 |
| 直接请求暴露的源站 | WAF 指标保持平稳，但源站过载 | 源站访问日志显示请求源不是 CloudFront ENI | 攻击者找到的是哪条路径（参见第 8 节清单） |
| 针对分配的 L3/L4 洪泛 | 源站不受影响 | 源站指标保持平稳；如果已订阅，则可查看 Shield Advanced 事件 | 应用层是安全的 |
| Anti-DDoS 事件 | 每个请求，无论是否合法，都会获得 `event-detected` 标记 | 标记指标 | 带标记的请求是恶意请求（只有可疑程度标记能说明这一点） |
| 对移动 API 应用 Challenge | 应用请求失败 | WAF 日志显示应用流量的终止规则为 Challenge 规则；应用程序错误率上升 | 客户端是机器人 |

**恢复也是一次变更**。每次回滚都是一次 Web ACL 更新，其传播行为与导致事件的更改相同。应在切换到 Block 之前，将回滚命令及负责人写入计划，而不是等到事件发生时再写。

## 12. 交付内容和完成标准

| 交付内容 | 完成标准 |
|---|---|
| 威胁地图 | 将第 2 节中的每种攻击放到路径上的相应位置，并标出阻止措施和负责人 |
| Shield 决策 | 仅使用 Standard，或使用 Advanced 并列出将使用的功能、前提条件（支持计划、运行状况检查）和费用 |
| 规则计划 | 优先级、试用操作、带计算过程的预期匹配数、误报决策和逐条规则的回滚触发条件 |
| 源站路径评审 | 确认参考路径已隐藏源站、已检查绕过路径清单，并且没有面向互联网的负载均衡器或允许公共 CIDR 入站的规则 |
| 证据计划 | 对每条规则，列出能够证明其匹配的日志字段或指标，以及已知的盲点 |

当你能够根据来源解释每种攻击针对的层以及被阻止的位置、AWS WAF 如何评估规则和操作、计数模式测试为何使用逐条规则覆盖、Shield Advanced 比 Standard 多了什么，以及源站为何必须没有公共访问路径时，就完成了本工作簿。请复习 [WAF、边缘和 API 安全](../../security/14-waf-edge-api-security.md)中的 WAF 放置方式，重新查看[工作簿 08](./08-cdn-edge-delivery.md#edge-origin-path)中的源站路径，并完成[测验](../../quizzes/networking/expert/09-edge-security-waf-ddos-quiz.md)。

## 参考资料

AWS WAF 开发人员指南

- [在 AWS WAF 中使用规则操作](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html)（Allow、Block 及其默认的 `403`、Count、CAPTCHA、Challenge、Monetize）
- [设置规则优先级](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-processing-order.html)
- [基于速率的规则高级设置](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html)、[基于速率的规则注意事项](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-caveats.html)
- [Web 请求标记](https://docs.aws.amazon.com/waf/latest/developerguide/waf-labels.html)、[标记语法和命名要求](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-label-requirements.html)
- [覆盖规则组操作](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-rule-group-override-options.html)
- [Web ACL 容量单位（WCU）](https://docs.aws.amazon.com/waf/latest/developerguide/aws-waf-capacity-units.html)
- [将防护与 AWS 资源关联或取消关联](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html)（位于美国东部〔弗吉尼亚北部〕的全局 Web ACL；每个资源一个 Web ACL）
- [基准规则组](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-baseline.html)（核心规则集、已知恶意输入）、[特定使用场景的规则组](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-use-case.html)（SQL 数据库）、[账户接管防护规则组](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-atp.html)、[Anti-DDoS 规则组](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-anti-ddos.html)
- [测试和调优 AWS WAF 防护](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing.html)、[监控和调优](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html)（计数模式、误报缓解、传播）
- [记录 Web ACL 流量](https://docs.aws.amazon.com/waf/latest/developerguide/logging.html)、[日志记录目标](https://docs.aws.amazon.com/waf/latest/developerguide/logging-destinations.html)、[配置日志记录](https://docs.aws.amazon.com/waf/latest/developerguide/logging-management-configure.html)（`aws-waf-logs-` 前缀、字段隐藏、筛选器）
- [查看 Web 请求样本](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-view-sample.html)
- [可以使用 AWS WAF 保护的资源](https://docs.aws.amazon.com/waf/latest/developerguide/how-aws-waf-works-resources.html)（Amplify Web ACL 位于全局 CloudFront 范围内）
- [CloudFront 分配的自动 SDK 集成](https://docs.aws.amazon.com/waf/latest/developerguide/waf-challenge-javascript-sdk-injection.html)、[机器人置信度级别](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-bot-confidence.html)、[Bot Control 托管规则组的 LATEST 版本](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning-latest.html)、[在控制台中启用定向机器人控制](https://docs.aws.amazon.com/waf/latest/developerguide/waf-bot-control-targeted-console.html)
- [开始使用 AI 流量变现](https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-traffic-monetization-getting-started.html)（`MonetizationConfig`、关联账户）
- [防护包（Web ACL）的安全分析](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-security-analytics.html)

AWS Shield（同一指南中的内容）

- [AWS Shield](https://docs.aws.amazon.com/waf/latest/developerguide/shield-chapter.html)、[Shield Standard 概览](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-standard-summary.html)
- [Shield 针对 CloudFront 和 Route 53 的缓解逻辑](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-event-mitigation-logic-continuous-inspection.html)（只允许有效 Web 流量通过、TCP SYN 代理、在边缘终止 TLS、DNS 和 Anycast）
- [Shield Advanced 概览](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary.html)、[功能和选项](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-capabilities.html)、[受保护资源](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-protected-resources.html)
- [使用 Shield Advanced 自动缓解应用层 DDoS 攻击](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-automatic-app-layer-response.html)（自 2026 年 3 月 26 日起默认使用 Anti-DDoS 规则组；150 WCU；基线学习时间为 24 小时至 30 天；CDN 后方的 ALB）
- [AWS Shield 定价](https://aws.amazon.com/shield/pricing/)

其他 AWS 资料

- [AWS WAF API 参考：CreateWebACL](https://docs.aws.amazon.com/waf/latest/APIReference/API_CreateWebACL.html)（`CLOUDFRONT` 范围和 `us-east-1`、默认操作）、[RateBasedStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_RateBasedStatement.html)（限制范围、窗口、约每 10 秒检查一次速率、嵌套）
- [AWS DDoS 弹性最佳实践：基础设施层攻击](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/infrastructure-layer-attacks.html)、[UDP 反射攻击](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/udp-reflection-attacks.html)、[SYN flood 攻击](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/syn-flood-attacks.html)、[应用层攻击](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/application-layer-attacks.html)、[缓解技术](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/mitigation-techniques.html)、[在边缘交付 Web 应用（BP1）](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/web-application-delivery-at-the-edge-bp1.html)
- [Amazon CloudFront 开发人员指南：使用 AWS WAF 防护](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/distribution-web-awswaf.html)、[使用 VPC 源站限制访问](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)
- [Elastic Load Balancing：HTTP 标头和 Application Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/x-forwarded-headers.html)（服务器日志中的负载均衡器地址、`X-Forwarded-For`）

标准和其他一手资料

- [RFC 4987：TCP SYN 洪泛攻击及常见缓解措施](https://www.rfc-editor.org/rfc/rfc4987.html)（§2.2、§3.6）
- [BCP 38](https://www.rfc-editor.org/info/bcp38)（源地址验证）
- [OWASP Top 10 2021](https://owasp.org/Top10/2021/)
- [Kubernetes：网络策略](https://kubernetes.io/docs/concepts/services-networking/network-policies/)（`ipBlock`、源地址重写、插件要求）
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html)、[RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)（示例地址）

考试范围（仅用于选择主题）

- [AWS Certified Advanced Networking - Specialty (ANS-C01)：领域 4](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01-domain4.html)
