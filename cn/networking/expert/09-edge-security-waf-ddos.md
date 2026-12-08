# 09. 边缘安全：WAF 与 DDoS 防御

> **最后更新**：2026年11月30日
> **实验边界**：仅限桌面演练。你只需在纸上编写一份计数模式规则计划；本工作簿不会创建 Web ACL、分配、Shield 订阅、负载均衡器或 Kubernetes 对象，也不会向任何系统发送攻击流量或负载流量。
> **验证状态**：已核查 AWS WAF、AWS Shield 和 Amazon CloudFront 开发人员指南、AWS WAF API 参考、AWS 关于 DDoS 弹性的白皮书、RFC 4987 和 OWASP Top 10 2021 页面。没有部署任何规则，也没有测量任何流量；演练中的数字是一个演算示例，并非观测结果。

完成本工作簿后，你应该能够说出攻击针对的层、指出攻击会在路径上的**哪个位置**以及由哪种控制措施拦截，制定一份从计数模式开始、包含经过测量的预期结果和回滚触发条件的 AWS WAF 规则计划，并解释为什么攻击者只要能自行通过互联网访问源站，就可以选择不经过任何边缘控制。

本章基于[工作簿 08](./08-cdn-edge-delivery.md#edge-origin-path)中的边缘到源站路径（CloudFront → VPC 源站 → 内部 ALB），不再重新讲解该路径。服务器本身的主机防火墙见[初学者 06](../beginner/06-firewalls-host-security.md)。WAF 的放置位置、规则排序陷阱、请求正文检查限制、转发的客户端 IP 和完整日志字段列表见 [WAF、边缘与 API 安全](../../security/14-waf-edge-api-security.md)；本工作簿会链接到这些章节，而不重复其内容。Pod 级规则见[网络策略](../../security/04-network-policies.md)，Ingress 相关内容见 [AWS Load Balancer Controller](../03-aws-lb-controller.md)。控制器文档中的示例使用 `alb.ingress.kubernetes.io/scheme: internet-facing`；**本课程的边缘设计中，ALB 是内部的**（`alb.ingress.kubernetes.io/scheme: internal`），并位于 CloudFront VPC 源站之后，因此阅读这些示例时，请将这一项替换为相应值。使用 BGP 的 Anycast 路由见[工作簿 02](./02-routing-policy-convergence.md)，TCP 握手见[网络基础知识第 2 部分](../../basics/06-network-fundamentals-part2.md)。

**准备情况**：需要文本编辑器和 AWS 文档。不需要 AWS 账户。自行构建设计会产生 AWS WAF 费用（按 Web ACL、规则和每百万个请求计费，此外还包括 Bot Control、账户接管防护、Anti-DDoS 规则组（Shield Advanced 未覆盖时）、CAPTCHA 和 Challenge、超过 1,500 WCU 的容量以及日志记录的额外费用）、CloudFront 和负载均衡器费用；如果订阅，还会产生 AWS Shield Advanced 费用（定价页面列出的月费起价为 3,000 美元，订阅期限为一年）。**这些费用和资源清理均由学习者自行负责**。除非有书面且经过批准的测试计划，否则绝不要使用攻击流量进行测试，包括针对你自己的资源进行测试。

## 1. 带着问题阅读

考试范围只用于选择阅读内容。数字和行为以第一列中的官方页面为准。

| 阅读内容 | 对应的考试范围 | 用自己的话回答 |
|---|---|---|
| [AWS Shield Standard 概述](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-standard-summary.html)、[Shield 对 CloudFront 和 Route 53 的缓解逻辑](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-event-mitigation-logic-continuous-inspection.html) | ANS-C01 域 4 网络安全、合规与治理，任务 4.1（使用 AWS WAF 和 AWS Shield 保护入站流量） | 针对 CloudFront 分配的 SYN 泛洪为什么不会演变成源站上的 SYN 泛洪？ |
| [使用规则操作](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html)、[基于速率的规则设置](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html)、[Web 请求标签](https://docs.aws.amazon.com/waf/latest/developerguide/waf-labels.html) | 域 4，任务 4.1（威胁模型、缓解策略） | 哪些操作会结束请求的评估，哪些操作会让后续规则继续检查请求？ |
| [AWS Shield Advanced 功能](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-capabilities.html)、[Anti-DDoS 托管规则组](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-anti-ddos.html) | 域 4，任务 4.1 | Shield Advanced 比 Shield Standard 多提供了什么，使用前又需要满足什么条件？ |
| [测试和调优防护措施](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing.html)、[记录 Web ACL 流量](https://docs.aws.amazon.com/waf/latest/developerguide/logging.html)、[查看采样请求](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-view-sample.html) | 域 4，任务 4.2（使用监控和日志验证并审计安全性） | 哪个日志字段可以表明计数模式中的规则本来会匹配？ |
| [OWASP Top 10 2021](https://owasp.org/Top10/2021/) | 域 4，任务 4.1（常见安全威胁） | 边缘 WAF 可以降低哪几类风险？哪些问题只能由应用程序解决？ |

阅读后，画出从客户端到 Pod 的路径，并在图上标出第 2 节中的每种攻击会在哪里停止。如果设计评审无法指出某种攻击的拦截位置，就说明评审尚未覆盖该攻击。

## 2. 威胁层：每种攻击会耗尽什么资源

判断攻击作用在哪一层时，可以先问它试图耗尽哪种资源：链路带宽、连接状态、TLS 处理所需的 CPU，还是应用程序的处理能力。

| 层 | 攻击 | 机制 | 耗尽的资源 |
|---|---|---|---|
| L3 | **UDP 反射** | 攻击者将受害者地址伪装成源地址，向第三方服务器（DNS、NTP、SSDP、CLDAP、Memcached、CharGen、QOTD）发送较小的 UDP 请求，服务器再向受害者发送大得多的响应。AWS 白皮书指出，DNS 的放大倍数为 28 至 54 倍 | 链路和网络容量 |
| L4 | **SYN 泛洪** | 大量 SYN 无法完成三次握手（[第 2 部分](../../basics/06-network-fundamentals-part2.md)） | 监听端半开连接的积压队列（[RFC 4987](https://www.rfc-editor.org/rfc/rfc4987.html) §2.2）；攻击不需要占满链路 |
| L6 | **TLS 滥用** | 将无法读取的数据伪装成握手、无限重新协商，或快速建立并关闭会话 | 终止 TLS 的一方所需的 CPU |
| L7 | **HTTP 泛洪** | 发送看似来自有效用户的请求，有时还会模仿人类浏览行为 | 应用容量；较低的流量也可能足以造成影响 |
| L7 | **缓存破坏** | 通过改变查询字符串发起 HTTP 泛洪，迫使 CDN 转发每个请求（[工作簿 08](./08-cdn-edge-delivery.md)第 5 节） | 缓存后方的源站容量 |
| L7 | **漏洞利用尝试** | 针对已知漏洞类别的有效载荷（第 4 节） | 机密性和完整性，而非容量 |
| L7 | **机器人、爬虫、凭证填充** | 自动窃取内容，并使用泄露的用户名和密码组合尝试登录 | 业务逻辑和账户；白皮书指出，这些行为严格来说并非 DDoS，但外观类似 |

由此可以得出两点。第一，反射攻击需要能够伪造源地址；实施源地址验证的网络（[BCP 38](https://www.rfc-editor.org/info/bcp38)）可以消除此能力。第二，L7 攻击使用格式正确的流量，因此只检查数据包有效性的措施无法阻止它：必须使用能够读取请求内容的控制措施。

## 3. 每种攻击会在哪里被拦截

| 攻击 | 拦截位置 | 机制 | 负责人 |
|---|---|---|---|
| UDP 反射 | CloudFront 边缘 | Shield 缓解措施只放行对 Web 应用有效的流量；CloudFront 只接受格式正确的连接 | AWS（自动） |
| SYN 泛洪 | CloudFront 边缘 | Shield TCP SYN 代理会在连接到达服务之前验证握手（无状态 SYN Cookie） | AWS（自动） |
| TLS 滥用 | CloudFront 边缘 | TLS 在边缘终止，因此源站只会看到格式正确的请求（[工作簿 08](./08-cdn-edge-delivery.md)第 7 节） | AWS（自动） |
| HTTP 泛洪、缓存破坏 | 边缘的 WAF Web ACL | 基于速率的规则、Anti-DDoS 托管规则组、Challenge | 你 |
| 漏洞利用尝试 | WAF Web ACL，然后是应用程序 | 将托管规则组作为第一层过滤；在应用程序中进行输入验证和授权 | 你 |
| 凭证填充 | WAF（账户接管防护），然后是应用程序 | 被盗凭证检查和登录次数限制；在应用程序中实施 MFA 和账户锁定策略 | 你 |
| 任何直接针对源站的攻击 | **无处可拦截**，除非源站没有公共访问路径 | 隐藏源站（第 8 节） | 你 |

**SYN Cookie** 让监听端在 SYN-RECEIVED 状态下无需为连接保留状态：服务器将所需信息编码到 SYN-ACK 的序列号中，并在收到有效 ACK 后重建状态（[RFC 4987](https://www.rfc-editor.org/rfc/rfc4987.html) §3.6）。AWS 白皮书将边缘服务的无状态 SYN 泛洪缓解描述为：先用 SYN Cookie 验证入站连接，再将其转发，并指出现代操作系统默认启用 SYN Cookie。CloudFront 还会与源站保持持久连接，因此查看者建立的新连接并不意味着源站连接也是新的。AWS WAF 和安全组都不能替代这种机制：AWS WAF 检查的是 HTTP 请求，因此只有连接建立后它才能发挥作用；安全组根据来源、协议和端口允许或拒绝流量，但不限制速率。

**吸收攻击流量**需要具备比泛洪流量更大的容量。AWS 关于 CloudFront Shield 缓解机制的页面指出，CloudFront 会结合 DNS 流量引导和 Anycast 路由，在靠近攻击源的位置缓解攻击并隔离故障。这与工作簿 08 中的说明一致：DNS 将每个查看者引导到某个 POP，攻击流量会落到多个 POP，而不是单个源站。Shield 缓解机制与边缘服务集成；白皮书指出，这会将缓解时间从几分钟缩短到不到一秒。

**被拒绝流量的费用**：白皮书指出，对于 CloudFront 或 AWS WAF 拒绝的请求，你无需支付 HTTP 请求费用或数据传出费用。WAF 阻止的请求会产生 WAF 请求检查费用，但不会占用源站容量。

**实践要点**：边缘可以拦截流量规模，但不会决定谁可以执行什么操作。AWS WAF 可以缩小漏洞利用和滥用的攻击面，但[授权仍由应用程序负责](../../security/14-waf-edge-api-security.md)（该章第 1 节）。如果某个业务操作只由 WAF 检查，就存在单点故障。

## 4. OWASP Top 10 2021 以及边缘 WAF 的作用

[OWASP Top 10 2021](https://owasp.org/Top10/2021/) 列出了十类 Web 应用风险，从 A01 到 A10。OWASP 此后已发布 2025 版；本工作簿使用 2021 年版本。AWS 将其核心规则集描述为可防护 OWASP Top 10 等 OWASP 出版物中所述的“一些高风险且常见的漏洞”。应将托管规则视为过滤已知请求模式的工具，而不是覆盖整个风险类别的解决方案。

| 2021 类别 | 边缘 WAF 的作用（AWS 托管规则组示例） | 只能由应用程序或平台完成的工作 |
|---|---|---|
| A01 访问控制失效 | 作用有限：请求看起来合法 | 对每个请求进行对象级授权 |
| A02 加密失败 | WAF 无法解决 | 在每一段链路上使用 TLS（[工作簿 08](./08-cdn-edge-delivery.md)第 7 节），妥善处理密钥和数据 |
| A03 注入 | SQL 注入规则（`AWSManagedRulesSQLiRuleSet`，200 WCU）、核心规则集中的跨站脚本规则 | 使用参数化查询、对输出进行编码 |
| A04 不安全设计 | 无 | 威胁建模、业务限制 |
| A05 安全配置错误 | 间接作用 | 配置评审；源站可通过公共网络访问属于边缘设计配置错误（第 8 节） |
| A06 易受攻击且过时的组件 | 已知恶意输入（`AWSManagedRulesKnownBadInputsRuleSet`，200 WCU），例如 Log4j 和 Java 反序列化模式 | 安装补丁；WAF 规则只能争取时间 |
| A07 身份识别和身份验证失败 | 账户接管防护（`AWSManagedRulesATPRuleSet`，50 WCU，收费） | MFA、账户锁定、会话处理 |
| A08 软件和数据完整性失败 | 无 | 签名工件、供应链控制 |
| A09 安全日志记录和监控失败 | WAF 日志和指标是其中一个数据源（第 9 节） | 跨层关联和告警 |
| A10 服务端请求伪造（SSRF） | 核心规则集中的规则会检查尝试窃取 EC2 元数据的行为（`EC2MetaDataSSRF_*`） | 在应用程序中控制出站流量并验证 URL |

核心规则集（`AWSManagedRulesCommonRuleSet`）消耗 700 WCU。它还会强制执行大小限制，例如，`SizeRestrictions_BODY` 会阻止超过 8 KB 的请求正文；对于上传路径，这通常会造成误报（第 10 节）。

## 5. AWS WAF 模型

**Web ACL**。AWS WAF 控制台现在将 Web ACL 称为**保护包（Web ACL）**；本工作簿统一使用“Web ACL”。Web ACL 包含规则和规则组，以及针对未被任何规则终止处理的请求的**默认操作**（Allow 或 Block）。每个资源最多关联一个 Web ACL，而一个 Web ACL 可以保护多个资源。

**范围**。用于 CloudFront 的 Web ACL 是**全局**的：其区域被硬编码为美国东部（弗吉尼亚北部）。通过 CLI 时，传入 `--scope=CLOUDFRONT --region=us-east-1`；通过 API 和 SDK 时，使用 `us-east-1` 端点。与 CloudFront 分配关联的 Web ACL 不能再关联其他类型的资源；ALB 等区域性资源需要在自身所在区域配置单独的 `REGIONAL` Web ACL。

**规则、规则组和顺序**。规则由语句和操作组成。规则组是一组可重复使用的规则，可以是你自己的规则，也可以是**托管规则组**（AWS Managed Rules、AWS Marketplace 卖家提供的规则组）。AWS WAF 从数字优先级最低的规则开始评估，直到某条规则终止评估或所有规则均已执行完毕；在规则组内部，则使用该规则组自己的优先级。规则排序陷阱（例如，前置过宽的 Allow 规则、豁免整个规则组）见 [security/14 第 3 节](../../security/14-waf-edge-api-security.md)。

**操作：**

| 操作 | 是否结束评估？ | 行为 |
|---|---|---|
| Allow | 是 | 将请求转发到受保护资源；你自己的规则可以插入自定义请求标头 |
| Block | 是 | 默认情况下，受保护资源会返回 `403 (Forbidden)`；你自己的规则可以定义自定义响应 |
| Count | 否 | 统计匹配次数并继续执行下一条规则；可以添加标签和自定义请求标头 |
| CAPTCHA | 取决于令牌 | 令牌有效且未过期：行为如同 Count。令牌缺失、无效或已过期：阻止请求；如果客户端能够显示 CAPTCHA，则发送验证码谜题 |
| Challenge | 取决于令牌 | 令牌处理逻辑相同，但发送静默的浏览器质询，而不是谜题 |

CAPTCHA 和 Challenge 仅在浏览器通过安全上下文访问 HTTPS 终端节点时运行，而且两者都会产生额外费用。非浏览器 API 客户端无法应答，因此应分别测试机器 API；AWS WAF 还提供应用程序集成 SDK，可向应用发出的请求添加令牌。AWS 还新增了 **Monetize** 操作（HTTP `402 Payment Required`，仅适用于 CloudFront Web ACL，会终止评估，不允许用于基于速率的规则）；本工作簿不讨论此操作。

**基于速率的规则**。基于速率的规则会在一个**评估窗口**内（60、120、300 或 600 秒；默认值为 300 秒）统计每个**聚合实例**（例如每个源 IP）的请求，并对超过**限制值**（最低为 10）的实例后续匹配的请求应用相应操作。除 Allow 之外，任何操作都可以使用。**范围缩小语句**用于限定要统计并处理的请求，例如仅匹配对 `/login` 的 `POST` 请求。设计时需考虑以下行为：

- AWS WAF 使用一种会对近期请求赋予更高权重的算法估算速率，因此限制会在配置值附近生效，而不会精确地在该值触发。
- 指南指出，速率检查频率很高，且独立于窗口；API 参考指出检查间隔约为每 10 秒一次。在开始限制之前，请求可能会以过快的速率持续到几分钟；速率降低后，限制仍可能继续，通常不到 30 秒。
- 更改限制值、窗口、聚合方式、转发 IP 配置或范围会**重置计数**，并可能导致速率限制暂停最长一分钟。
- 基于速率的语句不能嵌套在另一条语句中（例如 `NotStatement`），但其范围缩小语句中可以包含其他语句。
- 如果只按 IP 聚合，`GetRateBasedStatementManagedKeys` 会列出当前受到限制的地址。

沿 CloudFront → ALB → Ingress 聚合时应使用哪个客户端地址，见 [security/14 第 5 节](../../security/14-waf-edge-api-security.md)。

**标签**。标签是匹配规则添加到请求上的元数据；在该 Web ACL 的剩余评估过程中，标签会一直保留，后续规则可以通过**标签匹配语句**读取标签。你自己的标签格式为 `awswaf:<account id>:<rulegroup or webacl>:<name>:<namespace>:...:<label name>`，托管规则组标签格式为 `awswaf:managed:<vendor>:<rule group name>:...`，例如 `awswaf:managed:aws:core-rule-set:NoUserAgent_Header`。所有 AWS Managed Rules 规则组都会添加标签。常用模式是：将规则设为 Count，使其只添加标签，然后添加后续规则，根据标签组合做出判断。标签还会生成 CloudWatch 标签指标。

**覆盖托管规则**。有两种不同的开关：

| 覆盖方式 | 效果 | 用于测试？ |
|---|---|---|
| **规则操作覆盖**（`RuleActionOverrides`，针对规则组内的每条规则） | 匹配的请求会按照覆盖操作处理，就像该规则的操作已设为覆盖值（例如 Count）；规则组会继续评估其他规则 | 是，这是文档规定的测试规则组的方法 |
| **将规则组返回操作覆盖为 Count** | 规则组正常评估，并在首次匹配到终止操作时停止；只有返回给 Web ACL 的结果会变为 Count | 否：指南指出，这不会改变规则组的评估方式，因此对于该请求，规则组内后续规则不会运行 |

`RuleActionOverrides` 于 2022 年 10 月取代了旧的 `ExcludedRules` 设置。

**容量（WCU**）。Web ACL 容量单位用于衡量规则需要的运行资源；它们不会改变流量检查方式。与正则表达式模式集或 JSON 正文检查相比，简单语句的成本较低。规则组在创建时会设置**不可变容量**（最多 5,000 WCU）；在 Web ACL 中使用规则组时，按其容量计费，而不是按其当前内容计费。Web ACL 最多可使用 5,000 WCU；基础价格包含 1,500 WCU，超过该容量的部分会按阶梯额外收费。`CheckCapacity` API 会在部署前返回规则列表所需的容量。

**传播**。变更需要几秒到几分钟才能传播到所有位置，因此短时间内，一个位置可能已应用新操作，而另一个位置仍在应用旧操作。

### 2026 年 11 月更新：宣布简化 WAF 定价

根据[2026 年 11 月 23 日的公告](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/)，自 **2027 年 2 月 1 日**起，AWS WAF 定价将简化为三个维度：受保护的资源、WAF 检查的流量以及所应用的保护级别。单独按 Web ACL、规则、规则组订阅和容量阶梯收取的费用将取消，添加或更改规则也不再改变费率。本工作簿中的定价说明（准备说明中的费用清单，以及上文所述超过 1,500 WCU 后按阶梯收费的内容）反映的是当前模式，该模式会持续到切换日；对于 2027 年 2 月之后的费用估算，请根据[新定价页面](https://aws.amazon.com/waf/pricing/)重新计算。

## 6. AWS Shield Standard 和 Shield Advanced

| | Shield Standard | Shield Advanced |
|---|---|---|
| 费用和启用方式 | 所有 AWS 客户均自动获得，无需额外付费 | 订阅服务；定价页面列出的月费起价为 3,000 美元，订阅期限为一年并自动续订。只保护你明确添加的资源（或通过 AWS Firewall Manager Shield Advanced 策略添加的资源） |
| 覆盖范围 | 最常见、频繁发生的网络层和传输层攻击；CloudFront 分配、Route 53 托管区和 Global Accelerator 标准加速器可防御所有已知的网络层和传输层攻击 | CloudFront、Route 53 托管区、Global Accelerator 标准加速器、弹性 IP 地址（以及其后方的 EC2 实例和 NLB）、ALB 和 Classic Load Balancer |
| 应用层（L7） | 本身不提供；L7 防护由 WAF 负责 | 使用 AWS WAF Web ACL；受保护资源的标准 WAF 费用由其覆盖，最高包括 1,500 WCU 和默认正文大小。Bot Control、CAPTCHA、超过 1,500 WCU 的容量和更大的正文检查不在覆盖范围内。订阅还包含无需额外付费的 Anti-DDoS 规则组，并为每个付费方每月最多 500 亿个请求承担 AWS WAF 请求费用（超过后每百万个请求收取 0.15 美元） |
| 自动 L7 缓解 | 无 | 见下一段 |
| 响应团队 | 无 | **Shield Response Team**（SRT）可在攻击期间提供帮助并实施自定义缓解措施；需要 Business Support 或 Enterprise Support 计划（DDoS 弹性白皮书将其表述为 Business Support+ 或 Enterprise Support） |
| 检测 | 自动 | 基于 Route 53 运行状况检查的运行状况检测；**主动参与**（由 SRT 联系你）需要此检测 |
| 费用保护 | 无 | 针对攻击导致的部分扩展费用提供 Shield Advanced 服务抵扣 |
| 可见性 | 仅服务指标 | 通过控制台、API 和 CloudWatch 指标查看事件详情；保护组 |

**2026 年的自动 L7 缓解**。自 2026 年 3 月 26 日起，**Anti-DDoS 托管规则组**（`AWSManagedRulesAntiDDoSRuleSet`，50 WCU；使用普通 AWS WAF 时需额外付费，订阅 Shield Advanced 后无需额外付费）已成为 AWS 针对 HTTP 请求泛洪的默认解决方案，并取代了 Shield Advanced 的第 7 层自动缓解功能；现有客户可以继续使用旧功能。规则组会将流量与资源的基线进行比较，在事件期间为每个请求添加标签（`awswaf:managed:aws:anti-ddos:event-detected`），并根据置信度为疑似来源添加标签（`low-`、`medium-`、`high-suspicion-ddos-request`）；它会发送静默 Challenge 作为软缓解措施（只有 `GET` 请求可以被标记为可接受 Challenge），并通过阻止请求实施硬缓解。旧版 Shield Advanced 功能会添加一个 150 WCU 的规则组，需要 24 小时到 30 天来学习基线，可以计数或阻止；如果 ALB 位于 CDN 之后，其效果会较差，因为 CDN 可能不会转发原始客户端属性。AWS 建议改为在 CloudFront 分配上启用该功能。

## 7. 参考路径上的纵深防御

![边缘安全动画。① 僵尸网络向 CloudFront 边缘发起 L3/L4 泛洪（UDP 反射和 SYN 泛洪）；Shield 在边缘吸收攻击流量，不会有任何流量到达源站。② 机器人在 /login 上发起格式正确的 HTTPS 泛洪；流量通过 L3/L4 检查，但 WAF Web ACL 中名为 rate-login 的基于速率的示例规则会将其阻止，客户端收到 403 Forbidden。③ 合法的 GET 请求通过 Shield；由于没有 WAF 规则终止其评估，Web ACL 的默认操作 Allow 会将其转发。④ CloudFront 通过 VPC 源站建立连接：私有子网中的服务托管 ENI（10.0.11.25）连接到内部 ALB（10.0.12.40）；ALB 的安全组只允许 CloudFront-VPCOrigins-Service-SG 或面向源站的前缀列表。⑤ 由 scheme internal 的 Ingress 创建的 ALB 将请求转发到 Pod IP（10.0.13.31），其 NetworkPolicy 只允许来自 ALB 子网的流量，Pod 返回 200。没有面向互联网的负载均衡器，也没有允许公共 CIDR 入站的规则。](../../.gitbook/assets/en-networking-expert-09-edge-security-waf-ddos-anim-0.svg)

| 层 | 控制措施 | 允许的流量 | 生效证据 |
|---|---|---|---|
| 边缘网络 | Shield Standard、CloudFront（DNS 引导、Anycast、SYN 代理、在边缘终止 TLS） | 格式正确的 HTTP(S) 连接 | 网络层事件期间源站负载未变化；如果已订阅，则可查看 Shield Advanced 事件数据 |
| 边缘应用 | 全局 Web ACL（`CLOUDFRONT` 范围，us-east-1） | 未被任何规则终止的请求，随后由默认操作处理 | WAF 日志中的 `terminatingRuleId`、`action`、标签 |
| 源站路径 | VPC 源站到内部 ALB（[工作簿 08](./08-cdn-edge-delivery.md#edge-origin-path)） | 仅 CloudFront；ALB 只有私有地址 | 不存在可供测试的互联网路由 |
| ALB 安全组 | 仅允许来自 `CloudFront-VPCOrigins-Service-SG`（你的分配）或托管前缀列表 `com.amazonaws.global.cloudfront.origin-facing`（任何分配）的入站流量 | CloudFront 的 VPC 源站 ENI | 安全组规则；ALB 访问日志中应仅显示来自 VPC 源站子网的地址 |
| Ingress | AWS Load Balancer Controller，使用 `alb.ingress.kubernetes.io/scheme: internal` 和 `target-type: ip`（[AWS Load Balancer Controller](../03-aws-lb-controller.md)） | 你定义的监听器规则 | Ingress 事件、目标运行状况 |
| Pod | NetworkPolicy 通过包含 ALB 子网的 `ipBlock` 允许入站流量（[网络策略](../../security/04-network-policies.md#kubernetes-networkpolicy-spec)） | 来自 ALB 节点的连接 | 如果已启用，可查看 CNI 策略日志中的被拒绝连接 |
| 主机 | 主机防火墙（[初学者 06](../beginner/06-firewalls-host-security.md)） | 节点必须提供服务的端口 | 防火墙计数器 |
| 应用程序 | 身份验证和授权 | 用户获准执行的操作 | 应用程序审计日志 |

**Pod 看到的源地址**。ALB 是代理：ELB 指南指出，服务器访问日志中只包含负载均衡器的 IP 地址；客户端地址则通过 `X-Forwarded-For` 传递，只有在由安全性得到妥善保障的系统添加该标头时，它才可信。因此，以 Pod IP 为目标时，Pod 看到的是 ALB 节点的私有地址，这就是上面的 NetworkPolicy 指定 ALB 子网的原因。Kubernetes 文档警告，地址重写发生在 NetworkPolicy 处理之前还是之后，取决于网络插件、云提供商和 Service 实现。因此，在依赖该规则之前，请先在你的 CNI 上确认实际观察到的源地址；还要记住，如果没有能够实施策略的插件，NetworkPolicy 不会产生任何效果。

**一个 Web ACL 还是两个**。CloudFront Web ACL 不能同时关联 ALB。如果你在 ALB 上添加区域性 Web ACL，它将作为第二次独立检查，拥有自己的日志和费用；有关何时值得这么做，请参阅 [security/14 第 2 节](../../security/14-waf-edge-api-security.md)。

## 8. 隐藏源站：为什么可访问的源站会绕过边缘

上表中边缘部分的每项控制措施都**只适用于经过分配的请求**。如果攻击者发现了一个可从互联网访问并能响应请求的源站地址或 DNS 名称，他们就可以直接向该地址发送请求，一次性绕过 Shield 的边缘流量吸收、全局 Web ACL、基于速率的规则以及 CloudFront 的 TLS 终止。此时源站只能依靠自身容量应对原始 SYN 泛洪和 HTTP 泛洪，WAF 日志中也不会留下任何记录。

**隐藏源站**是指源站完全没有通往互联网的路径。在参考设计中，这是路由属性，而不是过滤措施：内部 ALB 只有私有地址，因此即使之后安全组配置得较宽松，源站仍无法从互联网访问（[工作簿 08](./08-cdn-edge-delivery.md#edge-origin-path)）。对比一下 [security/14 方案 A](../../security/14-waf-edge-api-security.md)中描述的较弱设计：使用公共 ALB，允许 CloudFront 前缀列表流量，再检查一个密钥标头。该前缀列表允许来自**任何** CloudFront 分配的流量，包括攻击者创建的分配；而标头是共享密钥，一旦泄露就不再有效。本课程不采用这种设计。

**评审时的绕过路径清单**：仍指向旧公共源站的旧 DNS 记录、同一集群中的其他负载均衡器或 `LoadBalancer` 类型的 Service、NodePort、管理终端节点，以及提供相同应用的测试环境。某条路径上的私有源站标记，并不能证明不存在其他路径。

## 9. 日志和指标：每种信号能证明什么

| 信号 | 位置 | 能说明什么 | 局限 |
|---|---|---|---|
| WAF 日志 | 名称以 `aws-waf-logs-` 开头的 CloudWatch Logs 日志组、S3 存储桶或 Amazon Data Firehose 流 | 每个请求的 `terminatingRuleId` 和 `action`、`nonTerminatingMatchingRules` 中的 Count 匹配、`ruleGroupId`、`labels` | 单独收费；你可以筛选要保留的请求并对字段进行数据遮盖（显示为 `xxx`） |
| CloudWatch 指标 | AWS WAF 指标 | 按操作分组的匹配情况（Count 规则的匹配会显示为 Count 指标）、每个标签的标签指标 | 规则组内部使用 Count 操作的规则不会生成 Web ACL 维度指标，只会生成 Rule、RuleGroup 和 Region 维度的指标 |
| 采样请求 | Web ACL 控制台选项卡或 `GetSampledRequests` | 显示过去三小时内最多 100 个匹配规则的请求和 100 个采用默认操作的请求，并附带规则、操作和 URI | 需要启用采样；规则组内部 Count 规则的样本不会显示在 Web ACL 视图中；日志中的数据遮盖不适用于采样 |
| 流量概览控制面板 | WAF 控制台 | CloudWatch 指标的近实时摘要 | 仅为摘要，不是请求证据 |
| Shield Advanced 事件 | Shield 控制台、API、CloudWatch | 受保护资源上检测到的事件和缓解措施 | 仅订阅用户可用 |
| CloudFront 日志 | [工作簿 08 第 10 节](./08-cdn-edge-delivery.md) | 边缘上每个请求的状态码和结果类型 | 匹配规则记录在 WAF 日志中，因此需要关联两者 |

WAF 日志字段的完整列表见 [security/14 第 6 节](../../security/14-waf-edge-api-security.md)。对于计数模式的规则，**日志和标签指标**是可靠的证据，因为采样请求和 Web ACL 指标可能会隐藏托管规则组内部的 Count 匹配。

## 10. 演练：包含回滚触发条件的计数模式规则计划

桌面演练。你要编写一份日后可以由他人在经批准的账户中执行的计划；不要进行部署。请将结果标记为**演算示例，未经测量**。

**场景**。某商店通过第 7 节中的参考路径提供 `/assets/*`、`/login`（`POST`，浏览器表单）、`/api/*`（移动应用，非浏览器）和 `/api/upload`（最大 5 MB 的图片）。连续七天的 CloudFront 日志给出以下基线：

| 路径 | 流量 | 任意 5 分钟内的每 IP 峰值 | 备注 |
|---|---|---|---|
| `POST /login` | 每天 120 万次，成功率 96% | p99 为 18 个请求；地址 `198.51.100.20` 的峰值为 640 | `198.51.100.20` 是合作伙伴的办公室 NAT，许多员工共用该地址 |
| `/api/upload` | 每天 40,000 次 | p99 为 6 | 每个请求正文都大于 8 KB |
| `/api/*`（其他） | 每天 900 万次 | p99 为 120 | 移动应用，无法运行 Challenge 或 CAPTCHA |

Web ACL 的默认操作是 Allow。

**计划（填写或检查每一行）：**

| 优先级 | 规则 | 试运行操作 | 试运行期间的预期匹配 | 切换到 Block 前的决定 |
|---|---|---|---|---|
| 10 | `AWSManagedRulesCommonRuleSet`，通过 `RuleActionOverrides` 将每条规则都覆盖为 Count | Count（逐条规则） | `SizeRestrictions_BODY` 几乎会匹配每天全部 40,000 个 `/api/upload` 请求（正文超过 8 KB）；真实用户的其他规则匹配接近于零 | 使用范围缩小语句，将 `/api/upload` 排除在规则组之外；或者让 `SizeRestrictions_BODY` 保持 Count，并为其他路径添加标签匹配规则 |
| 20 | `AWSManagedRulesSQLiRuleSet`，将规则覆盖为 Count | Count（逐条规则） | 真实用户的匹配接近于零 | 对已知客户端的每次匹配进行调查后再启用规则 |
| 30 | `rate-login`：基于速率，按 IP 聚合，窗口 300 秒，限制值 100，范围缩小到 `POST` 且路径以 `/login` 开头 | Count | 普通用户不会匹配（p99 为 18，远低于 100）；`198.51.100.20` 超过 100 后就会匹配：在安静期之后发生一次独立的 5 分钟突发且峰值为 640 时，约有 540 个请求被计数（超过限制值的请求）；如果该地址持续超过 100 个请求，之后几乎所有请求都会被计数，因为该规则会持续生效，直到估算速率降到限制值以下 | 误报：在范围缩小语句中加入 `NOT`（包含 `198.51.100.20` 的 IP 集），或为该地址单独设置更高的限制值 |

以下是第 30 行的片段。它展示了误报处理后的规则，其中已加入 `PartnerNat` 排除项；在表格所述的试运行期间，不包含 `NotStatement`。它是**一个 Web ACL 内的单条规则**，并非完整的 Web ACL 或部署命令；`PartnerNat` 是你需要创建的 IP 集。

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

1. 完成计划：针对每一行写明你要查看的证据（日志字段、指标或标签）、试运行时长以及决策负责人。
2. 解释第 10 行为什么使用逐条规则的 `RuleActionOverrides`，而不使用规则组返回操作覆盖（第 5 节）。
3. 计算 `rate-login` 在有和没有 `PartnerNat` 排除项时，于一次独立突发和持续峰值情况下预期产生的 Count 匹配数，并说明实际数字为什么会有所不同（计数为近似值、检测有延迟，以及速率下降后限制仍会短暂持续）。
4. 为每条要启用 Block 的规则编写一个**回滚触发条件**。条件中必须包含可测量的阈值、时间窗口、负责人和确切操作。示例：“`rate-login` 切换为 Block 后，如果 `/login` 成功率连续 10 分钟低于 96% 基线 2 个百分点以上，或者合成登录检查的任何请求被阻止，值班工程师就将 `rate-login` 恢复为 Count 并记录变更。”请注意，回滚操作本身需要几秒到几分钟才能传播；对于基于速率的规则，回滚还会重置计数。
5. 决定移动端 `/api/*` 流量使用什么措施来替代 Challenge 或 CAPTCHA，并说明原因。
6. 决定是否应将 Anti-DDoS 托管规则组加入计划，以及它相对于第 30 行的位置。

**评审标准：**

- 每个预期数字都根据基线表推导，并列出计算过程。
- 每条启用 Block 的规则都有一个证据来源，能够查看托管规则组内部的 Count 匹配（日志或标签，而不只是采样请求）。
- 计划一次只更改一条规则，并为传播留出时间，然后再判断结果。
- 计划中的任何内容都不会暴露源站、添加面向互联网的负载均衡器或允许公共 CIDR。

## 11. 观察故障和恢复

本表用于演练**哪些证据能够确认每项诊断**。如果你之后在经过批准的环境中重现某种场景，请准确收集这些证据。

| 故障 | 预期行为 | 证据 | 该证据无法证明什么 |
|---|---|---|---|
| 托管规则阻止了合法上传 | 启用规则后，`/api/upload` 立即返回 `403` | WAF 日志中的 `terminatingRuleId` = 规则组，规则为 `SizeRestrictions_BODY`；CloudFront 的 `403` 速率上升 | 该规则组中的其他规则也安全 |
| 攻击期间更改了速率限制 | 限制暂停最长一分钟 | 变更记录；Count 或 Block 指标先下降后恢复 | 新限制值正确 |
| 从 Block 回滚到 Count | 部分位置仍会短暂阻止请求 | Block 指标在几秒到几分钟内下降 | 每个位置在某一时刻都已应用新设置 |
| 直接请求暴露的源站 | WAF 指标保持平稳，但源站过载 | 源站访问日志显示来源并非 CloudFront ENI | 攻击者发现了哪条路径（查看第 8 节中的清单） |
| 针对分配的 L3/L4 泛洪 | 源站不受影响 | 源站指标保持平稳；如果已订阅，则可查看 Shield Advanced 事件 | 应用层是安全的 |
| Anti-DDoS 事件 | 每个请求，无论是否合法，都会得到 `event-detected` 标签 | 标签指标 | 带标签的请求一定是恶意的（只有疑似程度标签才表示这一点） |
| 对移动 API 启用了 Challenge | 应用请求失败 | WAF 日志显示 Challenge 规则是应用流量的终止规则；应用错误率上升 | 客户端是机器人 |

**恢复也是一次变更**。每次回滚都是一次 Web ACL 更新，其传播行为与导致事件的变更相同。在启用 Block 之前，就应将回滚命令和负责人写入计划，而不是等到事件发生时再写。

## 12. 交付成果和完成标准

| 交付成果 | 完成标准 |
|---|---|
| 威胁图 | 将第 2 节中的每种攻击放到路径上，并标明其拦截控制措施和负责人 |
| Shield 决策 | 仅使用 Standard，或使用 Advanced 并列出要用的功能、前提条件（支持计划、运行状况检查）和费用 |
| 规则计划 | 列出优先级、试运行操作、带计算过程的预期匹配数、误报处理决定以及逐条规则的回滚触发条件 |
| 源站路径评审 | 确认参考路径已隐藏源站，检查绕过路径清单，且没有面向互联网的负载均衡器或允许公共 CIDR 入站的规则 |
| 证据计划 | 针对每条规则，列出能够证明其匹配的日志字段或指标，以及已知盲点 |

当你能够根据资料说明每种攻击针对哪一层、在哪里停止，说明 AWS WAF 如何评估规则和操作、为什么计数模式测试要使用逐条规则覆盖、Shield Advanced 比 Standard 多提供了什么，以及为什么源站不能有公共访问路径时，本工作簿就完成了。复习 [WAF、边缘与 API 安全](../../security/14-waf-edge-api-security.md)中的 WAF 放置方式，重新查看[工作簿 08](./08-cdn-edge-delivery.md#edge-origin-path)中的源站路径，并完成[测验](../../quizzes/networking/expert/09-edge-security-waf-ddos-quiz.md)。

## 参考资料

AWS WAF 开发人员指南

- [在 AWS WAF 中使用规则操作](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html)（Allow、Block 及其默认响应 `403`、Count、CAPTCHA、Challenge、Monetize）
- [设置规则优先级](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-processing-order.html)
- [基于速率的规则高级设置](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html)、[基于速率的规则注意事项](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-caveats.html)
- [Web 请求标签](https://docs.aws.amazon.com/waf/latest/developerguide/waf-labels.html)、[标签语法和命名要求](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-label-requirements.html)
- [覆盖规则组操作](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-rule-group-override-options.html)
- [Web ACL 容量单位（WCU）](https://docs.aws.amazon.com/waf/latest/developerguide/aws-waf-capacity-units.html)
- [为 AWS 资源关联或取消关联保护](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html)（美国东部（弗吉尼亚北部）的全局 Web ACL、每个资源关联一个 Web ACL）
- [基线规则组](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-baseline.html)（核心规则集、已知恶意输入）、[特定用途规则组](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-use-case.html)（SQL 数据库）、[账户接管防护规则组](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-atp.html)、[Anti-DDoS 规则组](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-anti-ddos.html)
- [测试和调优 AWS WAF 防护措施](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing.html)、[监控和调优](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html)（计数模式、误报缓解、传播）
- [记录 Web ACL 流量](https://docs.aws.amazon.com/waf/latest/developerguide/logging.html)、[日志目标](https://docs.aws.amazon.com/waf/latest/developerguide/logging-destinations.html)、[配置日志记录](https://docs.aws.amazon.com/waf/latest/developerguide/logging-management-configure.html)（`aws-waf-logs-` 前缀、数据遮盖、筛选器）
- [查看 Web 请求样本](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-view-sample.html)

AWS Shield（同一指南中的内容）

- [AWS Shield](https://docs.aws.amazon.com/waf/latest/developerguide/shield-chapter.html)、[Shield Standard 概述](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-standard-summary.html)
- [Shield 对 CloudFront 和 Route 53 的缓解逻辑](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-event-mitigation-logic-continuous-inspection.html)（仅允许有效 Web 流量、TCP SYN 代理、在边缘终止 TLS、DNS 和 Anycast）
- [Shield Advanced 概述](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary.html)、[功能和选项](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-capabilities.html)、[受保护资源](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-protected-resources.html)
- [使用 Shield Advanced 自动缓解应用层 DDoS](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-automatic-app-layer-response.html)（自 2026 年 3 月 26 日起默认使用 Anti-DDoS 规则组；150 WCU；基线学习时间为 24 小时到 30 天；ALB 位于 CDN 之后）
- [AWS Shield 定价](https://aws.amazon.com/shield/pricing/)

其他 AWS 资料

- [AWS WAF API 参考：CreateWebACL](https://docs.aws.amazon.com/waf/latest/APIReference/API_CreateWebACL.html)（`CLOUDFRONT` 范围和 `us-east-1`、默认操作）、[RateBasedStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_RateBasedStatement.html)（限制范围、窗口、约每 10 秒检查一次速率、嵌套限制）
- [AWS DDoS 弹性最佳实践：基础设施层攻击](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/infrastructure-layer-attacks.html)、[UDP 反射攻击](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/udp-reflection-attacks.html)、[SYN 泛洪攻击](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/syn-flood-attacks.html)、[应用层攻击](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/application-layer-attacks.html)、[缓解技术](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/mitigation-techniques.html)、[边缘 Web 应用交付（BP1）](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/web-application-delivery-at-the-edge-bp1.html)
- [Amazon CloudFront 开发人员指南：使用 AWS WAF 防护](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/distribution-web-awswaf.html)、[使用 VPC 源站限制访问](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)
- [Elastic Load Balancing：HTTP 标头和 Application Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/x-forwarded-headers.html)（服务器日志中的负载均衡器地址、`X-Forwarded-For`）

标准和其他一手资料

- [RFC 4987：TCP SYN 泛洪攻击及常见缓解措施](https://www.rfc-editor.org/rfc/rfc4987.html)（§2.2、§3.6）
- [BCP 38](https://www.rfc-editor.org/info/bcp38)（源地址验证）
- [OWASP Top 10 2021](https://owasp.org/Top10/2021/)
- [Kubernetes：网络策略](https://kubernetes.io/docs/concepts/services-networking/network-policies/)（`ipBlock`、源地址重写、插件要求）
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html)、[RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)（示例地址）

考试范围（仅用于选择主题）

- [AWS Certified Advanced Networking - Specialty (ANS-C01)：域 4](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01-domain4.html)
