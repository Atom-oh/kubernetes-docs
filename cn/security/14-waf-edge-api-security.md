# WAF、边缘与 API 安全及源站保护

> **审查依据**：AWS WAF、CloudFront 和 ALB 官方文档。根据关联的资源区分功能和检查限制。
> **最后更新**：2026年12月16日

目标是证明受保护的请求确实经过 WAF，检查限制和例外情况已得到理解，并且应用会安全地处理请求。下文中的应用、源站和运维标准均为设计建议。

## 1. 区分 WAF、NGFW 和应用授权

AWS WAF 只检查与 Web ACL 关联的资源的请求（控制台现称其为保护包）。《开发人员指南》列出了 Amazon CloudFront 分配以及以下区域资源类型：API Gateway **REST API**、ALB、用于 Envoy 代理的 Elastic Load Balancing、AppSync GraphQL API、Cognito 用户池、App Runner 服务、Bedrock AgentCore Gateway、Verified Access 实例、AWS Amplify Hosting 应用和 AWS Amplify Gen 3 应用。不要假设相同的直接关联方式也适用于 API Gateway HTTP/WebSocket API 或 NLB。CloudFront ACL 使用 `CLOUDFRONT` 范围和 `us-east-1` API 端点；ALB 和其他区域资源则在资源所在区域使用 `REGIONAL` 范围。**Amplify 是例外**：尽管它被列为区域资源，但 Amplify Hosting 或 Amplify Gen 3 应用的 Web ACL 必须在 Global（CloudFront）范围内创建，现有的区域 Web ACL 与之不兼容。[S09] [S44]

应区分 VM-Series/FortiGate NGFW 的功能与 Palo Alto/Fortinet 单独提供的 WAF 产品。应用授权仍是另一层控制。在应用中检查跨客户的对象访问、业务限制、重复支付处理以及 LLM 工具权限。

| 流量 | 主要控制 | 仍需验证的事项 |
|---|---|---|
| 公共 HTTP(S) | 与 CloudFront/ALB 关联的 WAF | 直接访问源站、正文限制、例外情况和应用授权 |
| 保持 TLS 的 IP 会话 | NGFW 路径和选定的解密 | 实际有效载荷可见性和豁免项 |
| 内部准入 Webhook | 访问限制、准入控制和 RBAC | Pod 可达性和控制器权限 |
| 上传/gRPC/WebSocket | 受支持的路径和应用专属处理 | 初始请求之后的覆盖范围和文件处理 |

ingress-nginx 准入 CVE 涉及可从 Pod 网络访问的 Webhook；应将其与公共 URL 的 WAF 覆盖范围分开测试。[S01]

### 2026年11月更新：简化 AWS WAF 定价

根据[2026年11月23日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/)，AWS WAF 正在简化定价方式，费用将依据受保护的对象，而不是配置方式计算（此前会分别对每个 Web ACL、规则、规则组订阅和容量层收费）。新账单将根据三个维度计算：受保护的资源、WAF 检查的流量，以及应用的保护级别；增加或更改规则将不再改变费率。新定价将于 **2027年2月1日**在商业区域（公告列出了首尔）以及 GovCloud、中国和 AWS Isolated 区域生效；在此之前仍适用现有定价模式。切换后，请重新审视任何基于规则数量的成本估算。

### 2026年11月更新：自动发现并保护 AI 端点（LLM、MCP、A2A）

根据[2026年11月23日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/waf-ai-endpoint-discovery-protection/)，AWS WAF 新增了用于保护 LLM、MCP 和 A2A 端点的 **AI Security** 托管规则组。该规则组会识别协议并执行合规性检查，以阻止格式错误的 MCP 和 A2A 消息；启用内容检查后，它会调用 Amazon Bedrock Guardrails 检查提示和响应（需支付额外费用，且 Bedrock 会单独收取检查调用费用）。新推出的 [API Gateway API Portal](https://aws.amazon.com/about-aws/whats-new/2026/11/api-security-with-waf/) 会根据流量日志和服务配置自动识别 AI 端点；未记录在文档中、但面向公众的 MCP 服务器会显示为影子 API。AI Security 在美国东部（弗吉尼亚北部、俄亥俄）、美国西部（俄勒冈）、欧洲（伦敦、斯德哥尔摩）和亚太地区（东京、悉尼）可用；**列表中不包括亚太地区（首尔）**。这增加了一层边缘级 AI 协议检查，与第 1 节中保留在应用层的 LLM 工具权限不同。同日推出的配套 API Security 规则组见第 5 节。

### 2026年11月更新：Amplify 应用和 Lightsail 分配

资源列表中的两个 Amplify 条目是两种归属模式不同的产品。

- **Amplify Hosting** 于[2025年3月26日](https://aws.amazon.com/about-aws/whats-new/2025/03/aws-amplify-hosting-web-application-firewall-protection/)正式推出防火墙支持。你可以通过 Amplify 控制台（一键保护）关联 Web ACL，也可以关联在 AWS WAF 中创建的 Web ACL；它必须位于 Global（CloudFront）范围内。Amplify Hosting 每个应用每月收费 15.00 美元，按小时折算，费用另计于 AWS WAF 用量费用之上。[S48] [S53]
- **全新 AWS Amplify** 于[2026年11月30日重新推出](https://aws.amazon.com/about-aws/whats-new/2026/11/reintroducing-aws-amplify-for-web-apps/)，在一项服务中提供托管、PostgreSQL 和登录功能；WAF 指南将其称为 Amplify Gen 3 应用，并在同一天加入了关联支持。它在九个区域推出（弗吉尼亚北部、俄亥俄、俄勒冈、爱尔兰、伦敦、斯德哥尔摩、孟买、悉尼、东京）；**列表中不包括亚太地区（首尔）**。每个应用都由**Amplify 托管防火墙**提供保护，无需额外付费：`AWSManagedRulesKnownBadInputsRuleSet`、`AWSManagedRulesAmazonIpReputationList` 和 `AWSManagedRulesCommonRuleSet`，以及 Shield Standard。它会对 `authorization`、`cookie`、`x-api-key`、`apikey` 和 `x-amplifygen3-session` 标头进行哈希处理，并在日志和样本中替换查询字符串。[S45]
- 对于托管防火墙未覆盖的规则（SQL 注入、IP 或国家/地区限制、CAPTCHA、自定义速率限制），你可以添加**自定义防火墙**：一个由你拥有的保护包，无论应用位于哪个区域，都需在 `us-east-1` 的 `CLOUDFRONT` 范围内创建，并应用于整个应用，包括所有环境和自定义域名。该功能要求 Pro 计划或更高版本；Pro 计划最多允许 5 个 Web ACL，每个最多包含 10 条规则；Pro Plus 最多允许 10 个 Web ACL，每个最多包含 20 条规则。正则表达式匹配、JavaScript challenge 和机器人控制要求使用 Pro Plus 或更高版本。由计划覆盖费用的保护包专用于单个应用。Targeted Bot Control 和 account takeover prevention 等高级规则组的费用由 AWS WAF 在计划费用之外另行收取；如果从应用中移除保护包，则会回退到标准 AWS WAF 定价，同时应用会恢复使用托管防火墙。请像第 7 节所述，先以 Count 模式推出其规则。[S46] [S47]

**Lightsail CDN 分配不在 AWS WAF 资源列表中**。根据[2026年10月22日公告](https://aws.amazon.com/about-aws/whats-new/2026/10/lightsail-cdn-waf-support/)，你可以在分配本身的 Security 选项卡中，或通过 Lightsail API（`enableWaf` [S54]）启用 WAF，并在那里切换托管规则组。此功能支持每月 10.00 美元和 35.00 美元的分配计划；自定义规则组（account takeover prevention、account creation fraud prevention 和 Bot Control）仅适用于每月 35.00 美元的计划。你可以通过分配指标监控允许和阻止的请求。应将其视为 Lightsail 托管功能，而不是由你管理的 Web ACL 关联：Lightsail 指南没有说明存在可供你编辑的 Web ACL，因此本章中的规则排序、日志记录和验证步骤不能直接套用于它。[S49]

## 2. 根据请求路径设计源站保护

```mermaid
flowchart LR
    U["User"] --> C["CloudFront + Web ACL"]
    C --> O["Restricted ALB origin"]
    O --> K["Ingress / Gateway"]
    K --> A["Application authentication / authorization"]
    D["Direct-origin test"] -. "Verify rejection" .-> O
```

这是一个逻辑设计。请记录是仅使用 CloudFront WAF，还是 ALB 也会接收区域 ACL。选择双重检查之前，应评估日志记录、误报和成本。

### 选项 A：公共 ALB 源站

根据 AWS 提供的 CloudFront 到 ALB 限制示例，组合使用相应控制措施。[S16]

1. 在 ALB 安全组中查看面向 CloudFront 源站的托管前缀列表。
2. 将 CloudFront 源站自定义标头与 ALB 侦听器标头条件结合使用。
3. 将默认侦听器操作设计为拒绝不在获准路径范围内的请求。
4. 管理源站 HTTPS、标头密钥轮换和配置读取权限。
5. 测试 ALB DNS 名称、备用域名、地址、侦听器、其他负载均衡器和 NodePort。

**CloudFront 地址范围无法识别你的分配**。标头可以区分其他 CloudFront 路径，但其值是共享密钥，一旦泄露就会失去效用。不要将真实值放入源代码、屏幕截图和普通日志中。应用信任转发标头，与侦听器限制源站访问是两回事。[S16]

### 选项 B：CloudFront VPC 源站

CloudFront VPC 源站可以将流量传送到 VPC 私有子网中受支持的源站。需要关联 Internet Gateway，但这不意味着源站需要公共 IP。请检查当前的区域、资源和协议限制、子网地址以及服务托管的安全组配置。NLB 源站支持与直接将 WAF 关联到 NLB 是两回事。[S17]

#### 2026年10月更新：VPC 源站支持双栈

根据[2026年10月15日公告](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-vpc-origin-dualstack/)，CloudFront VPC 源站现在支持双栈。此前 VPC 源站连接仅支持 IPv4，因此若要提供 IPv6 服务，就不得不将源站移至公共子网；现在你可以继续将源站保留在私有子网，并配置向其传送 IPv6 流量。此功能适用于支持 VPC 源站的商业区域；迁移到双栈后，仍须执行上述源站绕过检查。

#### 2026年12月更新：支持带 TLS 侦听器的 NLB

根据[2026年12月10日公告](https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-cloudfront-vpc-origins-nlb-tls/)，CloudFront VPC 源站现在支持带 TLS 侦听器的 NLB。此前 VPC 源站仅支持带 TCP 侦听器的 NLB，因此若要在 NLB 处终止 TLS，就必须将其放在公共子网中，并自行使用安全组、ACL 等类似控制措施限制访问。现在，你可以将带 TLS 侦听器的 NLB 保留在私有子网中，并使 CloudFront 成为唯一入口，由 NLB 负责证书管理和解密，而不是由后端目标负责。该功能在所有支持 VPC 源站的商业区域中可用，无需额外付费。

### 选项 C：AWS 之外的源站（数据中心或其他云）

VPC 源站只能连接 VPC 内的源站。对于在数据中心运行的应用，首选的最终状态仍然是选项 B：从 VPC 发布端点（CloudFront 通过 VPC 源站连接内部 ALB），并通过 Direct Connect 或 Site-to-Site VPN 从该 VPC 访问数据中心，这样数据中心防火墙就无需接受来自互联网的 Web 流量。在此之前，位于自有数据中心的源站属于**自定义源站**，CloudFront 通过互联网访问它；其前置边界防火墙承担选项 A 中 ALB 安全组的职责。请将以下层视为过渡控制措施：[S55] [S56]

1. **只允许面向 CloudFront 源站的地址**。托管前缀列表 `com.amazonaws.global.cloudfront.origin-facing`（IPv6 使用 `com.amazonaws.global.ipv6.cloudfront.origin-facing`）是 VPC 资源，可在安全组或路由表中引用；本地防火墙无法引用它。应改为从 `ip-ranges.json` 构建地址对象：取 `service` 为 `CLOUDFRONT_ORIGIN_FACING` 的条目，包括 `prefixes`（IPv4）和 `ipv6_prefixes`。列表会发生变化，因此应自动更新地址对象。位于美国东部（弗吉尼亚北部）的 `AmazonIpSpaceChanged` SNS 主题会在 AWS 地址范围发生**任何**变化时触发，因此自动化必须在更改防火墙前按此服务筛选并进行差异比较。[S56] [S66]
2. **识别你的分配，而不只是识别 CloudFront**。这些地址范围允许所有 CloudFront 分配，包括其他人的分配。在源站添加秘密自定义标头，并在源站（反向代理、源站 WAF 或应用）拒绝不带该标头的请求；使用到源站的 HTTPS 加密该标头，并按照 CloudFront 指南中的重叠流程轮换其值。对于自定义源站，源站 mTLS（由 CloudFront 出示客户端证书）是更强的替代方案；VPC 源站不支持该功能。[S55] [S69]
3. **在边缘保留客户端 IP 规则**。在 CloudFront 后方，数据中心防火墙和任何内联 IPS 看到的源地址都是 CloudFront 地址，因此在这些位置实施的单个客户端速率限制或地理位置规则会将互不相关的用户归为一组。应将这些规则放在 CloudFront Web ACL 中（第 5 节），并将转发的客户端地址标头视为数据，而不是信任边界。
4. **验证绕过路径已关闭**。从 CloudFront 之外请求源站的公共地址、解析到该地址的每个 DNS 名称以及任何备用端口。每个请求都应在防火墙处被拒绝，DNS 也不应发布源站地址。每次更新防火墙地址对象后都要重复检查。

无论采用哪种选项，都应检查是否有其他公共 Service、NodePort 和管理端点暴露同一应用。标记为私有源站并不意味着入口路径清单已完整。

## 3. 规则排序和终止操作

AWS WAF 按数值优先级从低到高进行评估。`Allow` 和 `Block` 会终止评估；`Count` 会继续评估。对有效令牌执行时，`CAPTCHA` 和 `Challenge` 不会终止评估；没有可接受的令牌时则会终止评估。如果没有规则对请求作出终止性判定，则应用 ACL 默认操作。[S10]

| 陷阱 | 后果 | 设计建议 |
|---|---|---|
| 较早出现宽泛的 `Allow` | 不再评估后续托管规则/速率规则 | 缩小允许范围并检查排序 |
| 豁免整个规则组 | 可能移除其他保护措施 | 记录具体规则、路径、方法、负责人和到期时间 |
| 将 `Count` 当作阻止 | 请求只会被监控 | 检查操作、覆盖设置和实际结果 |
| 对所有 API 使用 Challenge | 可能导致自动化客户端兼容性问题 | 分别测试浏览器 API 和机器 API |

托管规则的选择和更新需要变更控制。应针对合法流量评估相关基线、已知恶意输入和 SQLi 规则组，并检查是否支持固定版本/更改通知。规则组名称本身并不能证明其能完整检测攻击。

## 4. 请求正文和超大内容限制

| 关联资源 | AWS WAF 正文检查大小 |
|---|---|
| AppSync | 固定为 8 KB |
| ALB | 默认 8 KB，可配置为 16、32、48 或 64 KB |
| CloudFront、API Gateway、Cognito、App Runner、Verified Access、Bedrock AgentCore Gateway、用于 Envoy 的 Elastic Load Balancing | 默认 16 KB，可配置为 32、48 或 64 KB |
| gRPC 请求 | AWS 文档说明，正文检查规则不适用 |

这些是检查限制，不是上传许可，也不是整个请求的大小限制。提高限制前需要审查支持情况和成本：对于大于该资源类型默认值的请求正文，AWS WAF 会额外收取检查费用。托管规则自身的大小条件与 ACL 检查大小配置是不同的。[S11]

这里特意没有将 Amplify 列为一行：WAF 正文限制页面没有列出它。全新 Amplify 指南指出，其托管防火墙最多检查 AWS WAF 对 CloudFront 的默认值 16 KB 的请求正文，并建议使用预签名 URL 将大文件上传直接发送到 Amazon S3。[S45] 较早的 Amplify Hosting 指南仍称正文规则仅限于前 8 KB，因此应确认 Amplify Hosting 关联的实际限制，而不要假定其中任何一个值适用。[S48]

**发往 ALB 目标的 HTTP/2**。当 ALB 目标组使用 HTTP/2 协议版本时，目标组属性**WAF HTTP/2 流量检查行为**（`waf.http2.traffic_inspection_behavior`）会决定 AWS WAF 何时检查请求正文。默认值**立即检查**会使用目前可用的数据检查每个请求；它适用于服务器在客户端发送完毕前就开始响应的双向流式传输。**获得足够数据后检查**（值为 `inspect_after_sufficient_data`）会等待收到足够的 HTTP/2 数据帧；ELB 指南称这有助于防止将有效载荷拆分到多个帧中以绕过检查，WAF 指南则建议大多数请求-响应应用使用此设置。因此，对于普通 API，默认值不是推荐设置：请读取受保护 ALB 后每个 HTTP/2 目标组的属性。[S11] [S50]

当正文、标头或 Cookie 超出检查限制时，该语句的超大内容处理方式就很重要。[S12]

- `CONTINUE`：评估已检查的可用部分。
- `MATCH`：将超大内容视为与该语句匹配。
- `NO_MATCH`：将超大内容视为与该语句不匹配。

**`MATCH` 不是 Block 命令。最终行为取决于操作和周围语句**（例如 `NOT`）。较早的终止性允许规则也可能导致后续阻止超大内容的规则无法运行。[S10] [S12]

应在应用中验证完整正文大小、Schema、内容类型、解压、文件处理和授权。可以考虑采用单独的大文件上传路径，并在后续通过存储进行检查。比较接近阈值的正常 JSON/multipart 请求，以及检查前缀之后的数据。无需使用攻击有效载荷即可确定限制和路径。

## 5. 客户端 IP 和基于速率的规则

连接对端地址和转发的客户端地址可能会在 CloudFront→ALB→Ingress→应用的路径上发生变化。使用转发 IP 配置前，请先定义可信代理和源站路径。地理位置匹配、ASN 匹配和基于速率的语句使用第一个地址。IP 集匹配使用配置的 `FIRST`、`LAST` 或 `ANY` 位置；`ANY` 最多检查 10 个地址，若地址多于 10 个，则检查最后 10 个。[S13]

缺少标头时，直接语句会产生不匹配，且不会调用格式错误值回退逻辑。外层的 `NOT` 可以将不匹配反转为匹配，因此除了转发 IP 设置，还应测试完整的语句树。[S13]

建议的 API 滥用控制：

| 请求 | 聚合/应用检查 | 测试用例 |
|---|---|---|
| 登录/密码重置 | 客户端 IP、应用账户策略、路径/方法范围 | 共享 NAT、合法重试和未知账户 |
| 搜索/高成本 API | 受支持的自定义聚合和应用配额 | 查询成本、令牌签发/轮换和客户端类型 |
| 爬取/机器人 | 浏览器令牌、受支持的机器人规则和应用检查 | SDK、移动客户端和无障碍客户端 |
| 上传/支付 | 授权、大小、幂等性和业务限制 | 重复提交和失败后重试 |

速率规则使用近似跟踪，并非精确的每秒请求配额。受支持的评估窗口为 60、120、300 和 600 秒。更改限制、窗口、聚合方式或范围会重置计数器，并可能导致强制执行暂停最多一分钟。将令牌或任意标头用作键时，应测试攻击者控制键变化和缺失值的情况。[S14] [S37] [S43]

### 2026年11月更新：API 发现和 API Security 托管规则组

根据[2026年11月23日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/api-security-with-waf/)，API Gateway **API Portal** 会根据流量日志和服务配置记录，跨 AWS Organization 发现 API Gateway、ALB 和 CloudFront 后方的 API；它会对 API 进行分类、识别僵尸 API 和影子 API，并报告缺少 WAF 保护的 API。随后，新的 **API Security** 托管规则组（`AWSManagedRulesAPISecurityRuleSet`）会针对三类看起来像合法调用的 API 攻击；这些攻击与上表中的登录和搜索场景有重叠。它们包括对象级授权滥用（BOLA）、身份验证缺陷和凭证填充，以及侦察和枚举。开发人员指南中的设计要点如下：[S52]

- **两种检测类型**。确定性规则会检查 `Authorization` 标头中的 JWT 结构（未签名的令牌、空签名、嵌入的密钥或证书链、远程密钥 URL、密钥标识符中的路径遍历或注入），从第一个请求起即可生效，但**不会验证签名**。行为检测会根据客户端跨请求的活动，为每个资源对照基线进行评分：请预留大约一天的流量以建立首个基线，并预留一到两周让准确度趋于稳定。
- **置信度级别**。High 默认执行 Block；Medium 和 Low 默认执行 Count。仅通过 IP 地址识别的客户端（没有可供哈希处理的凭证）永远不会被报告为 High，因此使用默认操作时，行为规则永远不会阻止未经身份验证的客户端。
- **仍由应用负责的事项**。凭证填充检测只读取 `Authorization` 标头；对于正文中的凭证，应使用 Fraud Control account takeover prevention。单次请求访问其他用户记录本身不会被检测，因此每个请求的所有权检查仍由应用负责（第 1 节）。不会检查响应。
- **范围**。仅支持 CloudFront、ALB 和 API Gateway REST API Web ACL，也仅支持 REST API（不支持 WebSocket 或流模式）；若尝试将含有该规则组的 Web ACL 关联到其他资源类型，AWS WAF 会拒绝。Firewall Manager AWS WAF 策略不支持该功能。
- **成本**。每个被评估的请求均需支付额外费用。范围缩小语句可以降低成本，但也会将相应流量从基线中排除，因此应将范围限定在需要保护的端点，而不是限定在样本上。

除 AWS GovCloud（美国）区域、中国区域和 AWS European Sovereign Cloud 外，所有提供 AWS WAF 的区域均提供 API Security。API Portal 在 [API Gateway 常见问题](https://aws.amazon.com/api-gateway/faqs/)中列出的 32 个区域提供，包括亚太地区（首尔）；其资源为区域资源，而由 CloudFront 提供前置服务的 API 仅会在美国东部（弗吉尼亚北部）被发现。先以 Count 模式启用行为规则，再与上表中的测试用例比对其标签，然后再强制执行。

## 6. 验证日志和故障策略

检查 `terminatingRuleId`、`action`、`nonTerminatingMatchingRules`、内部托管规则结果、标签、`ruleMatchDetails`、`oversizeFields`、路径、方法和请求 ID。不能只通过终止规则来查找 Count 匹配项。请使用[官方字段定义][S36]。

限制个人数据、令牌和身份验证标头。**日志脱敏不会自动保护请求采样或 Security Lake 收集的数据**。应分别审查采样/数据保护，并检查收集的数据。结合应用日志监控延迟/缺失事件属于运维建议。[S15]

ALB 的 `waf.fail_open.enabled` 控制在无法将请求发送到 WAF 时是否将其转发到目标；其默认值为 `false`。读取有效属性，并记录预期的允许/拒绝行为。仅有关联并不能证明每次 WAF 故障都会阻止请求。验证其他建议的故障设置前，应先对照该资源当前的官方属性进行确认。[S18]

### 2026年11月更新：安全分析仪表板

根据[2026年11月19日公告](https://aws.amazon.com/about-aws/whats-new/2026/02/aws-waf-security-analytics-dashboard/)（文章发布日期为2026年11月19日，尽管 URL 路径中写着 `2026/02`），AWS WAF 控制台新增了 **Security analytics** 页面，可在一个视图中显示来自多个区域中保护包以及 CloudFront 的请求日志数据。它会按操作对请求分组，并按国家/地区、区域、Web ACL、资源、规则、标签、客户端 IP、ASN、JA4 指纹、路径和主机拆分流量；该页面还提供请求搜索功能，无需配置日志传输。你可以直接从页面阻止 IP 地址或国家/地区。本章收集证据时需注意以下几点：[S51]

- **回溯时间取决于定价**：按需付费套餐为 21 天；CloudFront 免费固定费率套餐为 7 天，筛选字段有限，且不提供请求搜索；Pro 固定费率或更高套餐为 30 天。无法导出日志数据。
- **数据位置**：默认情况下，区域保护包不会启用安全分析；启用后，为进行聚合，会将完整请求日志传输并存储在 AWS 区域之外。应像审查上文中的采样和 Security Lake 一样审查数据保护问题，并在为受监管的工作负载启用该功能前作出决定。
- **用途和限制**：按 Count 规则添加的标签进行筛选，可以在强制执行前查看规则会阻止哪些请求。如果需要超出回溯期限的保留、导出或与应用日志进行关联，该功能不能替代日志传输；从页面添加的阻止规则属于 Web ACL 变更，应纳入第 7 节中的变更记录。

AWS WAF 可用的所有商业区域均免费提供此功能；GovCloud（美国）和中国区域不提供。

## 7. 安全验证和推出

此 JSON 是 Web ACL 中的**一条规则**，不是完整的 ACL、关联或部署命令。它会对获准测试请求中的唯一标头进行计数，以确认请求路径和日志记录。

```json
{
  "Name": "DocumentedCanaryCount",
  "Priority": 0,
  "Statement": {
    "ByteMatchStatement": {
      "SearchString": "security-review",
      "FieldToMatch": { "SingleHeader": { "Name": "x-doc-waf-canary" } },
      "TextTransformations": [{ "Priority": 0, "Type": "NONE" }],
      "PositionalConstraint": "EXACTLY"
    }
  },
  "Action": { "Count": {} },
  "VisibilityConfig": {
    "SampledRequestsEnabled": false,
    "CloudWatchMetricsEnabled": true,
    "MetricName": "DocumentedCanaryCount"
  }
}
```

请协调其优先级和指标名称与现有 ACL 保持一致。此规则不能验证恶意请求检测能力或误报情况。在预发布环境中，后续可使用范围严格限定的正常 Block canary，并确认请求没有到达应用；使用业务流量回放来评估实际保护规则。记录 Count 到 Block 的变更、例外到期时间和回滚负责人。

| 验证项目 | 预期结果和保留的证据 |
|---|---|
| 合法业务/自动化 API 客户端 | 成功率、错误率、p95 以及令牌/Challenge 结果 |
| Count/Block canary | 非终止与终止结果；WAF/应用关联情况 |
| 直接访问源站/访问另一个分配 | 在配置的源站边界处被拒绝 |
| 接近正文阈值的请求/大文件上传 | 超大内容处理行为和应用完整输入验证 |
| 缺失/伪造的转发标头 | 信任边界和规则适用性 |
| 共享 NAT/分布式键/速率规则更新 | 对合法用户的影响、近似限制和重置行为 |
| 移除 ACL/例外/WAF 故障 | 变更检测和记录在案的故障行为 |

本次文档更新没有部署 WAF/设备、重现攻击或测量流量性能。

## 8. 评估 WAF 之前：与团队确认的问题

在概念验证（PoC）开始前，将 AWS WAF 与其他边缘服务提供商进行比较的团队往往会提出相同的问题。应在开始测试前解决这些问题，因为每个问题都会影响测试可以证明什么。标记为 *建议* 的文字属于设计指导；其余内容来自所引用的 AWS 资料。

| 问题 | 需要决定的事项 | 依据 |
|---|---|---|
| 如何安排服务提供商进行并排测试？ | *建议：*为每个服务提供商分配独立的测试域名，并将相同的攻击场景发送给每个服务提供商；不要串联服务提供商，因为前一个服务提供商阻止的流量会对后一个隐藏。将每个服务提供商的结果发送到同一个 SIEM，并为每个场景设置权重，评分其是否检测到该场景。 | 建议 |
| 测试阻止请求时会不会影响其他用户？ | 与生产或预发布环境共用分配或 Web ACL 的测试域名也会共用阻止规则；*建议：*为 Block 测试使用单独的分配和 Web ACL。若要在不阻止的情况下比较检测能力，可将规则操作覆盖为 Count：Count 仍会添加标签和日志条目（第 3 节和第 6 节）。 | [S10] |
| 测试时间是否足够长，能否评估基于学习的规则？ | API Security 模式规则（JWT 结构）从第一个请求起即可生效；行为检测需要大约一天建立首个基线，并需要一到两周才能趋于稳定。为期两周或更短的 PoC 可以完整评估前者，但只能部分评估后者。仅通过 IP 地址识别的客户端永远不会被报告为 High，因此不发送任何凭证标头的攻击脚本无法展示默认 Block 行为（第 5 节）。 | [S52] |
| 不同客户端类型如何获取令牌？ | HTML 页面：通过 CloudFront 自动插入 SDK，但仅适用于启用了 targeted Bot Control、ATP 或 ACFP 的 CloudFront Web ACL，且绝不会插入仅返回 JSON 的响应中。它还会使 CloudFront 以未压缩形式获取对象并丢弃 `Range` 标头，从而影响延迟或数据传输对比。单页应用和其他域名上的 API：集成 JavaScript SDK，将调用方域名添加到 Web ACL 的 **token domain** 列表（`TokenDomains`）中，并在 `x-aws-waf-token` 标头中发送令牌；缺少域名时会显示标签 `awswaf:managed:token:rejected:domain_mismatch`。原生应用：使用移动 SDK。*建议：*使用范围缩小语句将服务器到服务器的调用排除在 Targeted Bot Control 之外，并使用 API Security 和基于速率的规则保护它们。 | [S70] [S57] [S58] [workbook 09](../networking/expert/09-edge-security-waf-ddos.md) |
| WebSocket 会发生什么？ | 握手是带有 `Upgrade: websocket` 的 HTTP `GET` 请求，AWS WAF 会像检查任何请求一样检查它；托管规则组可能会阻止它（握手返回 `403`）。AWS 的示例会在托管规则组前放置一条针对升级标头的 Allow 规则，但该标头由客户端控制，而且 Allow 会终止评估，因此任何携带该标头的请求都会跳过所有后续托管规则和基于速率的规则（第 3 节中较早出现的宽泛 Allow 风险）。*建议：*在日志中通过 `terminatingRuleId` 找出阻止规则，并仅将该规则覆盖为 Count。在规则组之后添加一条规则，阻止携带该规则标签的请求，除非它们符合 WebSocket 路径、`GET` 和 `Upgrade: websocket` 的条件（将标签匹配与 `NOT` 组合）；模式与 [workbook 09](../networking/expert/09-edge-security-waf-ddos.md) 对 `SizeRestrictions_BODY` 使用的模式相同。没有规则会提前终止评估，因此其他托管规则和基于速率的规则仍会检查握手。在应用中继续验证消息。 | [S65] |
| Amazon Bedrock 故障时，AI Security 会怎样处理？ | Guardrails 调用失败时会添加 `guardrails:call_failed` 以及原因标签；默认情况下，`Guardrails_CallFailed` 规则执行 Count，消息会**未经评估而通过**（故障时开放）。如果覆盖为 Block（故障时关闭），AWS WAF 会在调用失败期间阻止消息，包括 Bedrock 限流以及 AWS WAF 在重复失败后实施的、最长一分钟的暂停。AWS WAF 因其自身的每个 Web ACL 速率限制而暂缓的调用不会计入你的 Bedrock 配额，因此更大的配额可以应对限流，但无法突破该限制。启用响应检查后，无论覆盖设置如何，响应路径发生内部故障都会向客户端返回错误。无论采用哪种方式，都应针对 `call_failed` 标签指标设置 CloudWatch 警报。该角色需要 `bedrock:InvokeGuardrailChecks` 权限，任何更新 Web ACL 的人员都需要对该角色拥有 `iam:PassRole` 权限。 | [S59] [S68] [S60] [S61] |
| AI 内容会在哪里接受评估？ | 对于 CloudFront Web ACL，你无法选择区域：每个边缘站点都会将内容发送到离其最近且提供该规则组的区域，其中可能包括观看者或源站所在国家/地区以外的区域。该列表不包括亚太地区（首尔）（第 1 节），因此韩国观看者的内容会在韩国境外进行评估；而首尔 ALB 或 API Gateway 的 Web ACL 则无法使用该规则组。位于受支持区域的 ALB 和 API Gateway Web ACL 会在各自所在区域评估内容。处理受监管数据时，启用内容检查前应先审查这一点。 | [S67] [S61] |
| 紧急托管规则要多久才能进入 Block？ | 针对新 CVE 的近期规则会以新的静态版本发布，并使用 **Count** 操作，有时会跨多个版本发布：对于 CVE-2026-114938，KnownBadInputs 1.28（2026-11-17）新增了三条 `Java4Shell` 规则，1.29（2026-11-19）新增了 `Java4Shell_AUTHORIZATION_HEADER`。安全公告 2026-189 要求客户固定版本、以 Count 模式审查匹配项并覆盖为 Block，同时指出这些规则只能提供部分覆盖，打补丁才是完整解决方案。请根据变更日志固定包含该 CVE 所有规则的最新静态版本。*建议：*维护一份运行手册，涵盖托管规则 SNS 主题、变更日志、固定版本、Count 审查、Block 覆盖和变更记录（第 7 节）。 | [S62] [S63] [workbook 11](../networking/expert/11-waf-rule-engineering.md) |
| 比较结果会发送到哪里？ | Security analytics 只能在控制台中使用，且无法导出。若要与 SIEM 进行比较，请通过 Firehose、S3 或 CloudWatch Logs 传输日志（第 6 节）。 | [S51] [S15] |
| Shield Advanced 覆盖哪些费用？ | 对于受保护的资源，Shield Advanced 会覆盖最高达 1,500 WCU 以及默认正文检查大小范围内的 AWS WAF 费用，**但不包括** Bot Control 和 Fraud Control 等高级规则集。应将这些费用与 2027年2月的定价变更一并单独估算（第 1 节）。 | [S64] |

请在 PoC 计划中将答案记录在第 7 节验证表旁。仅存在于会议记录或对话中的答案不构成证据。

## 继续学习

- [深度防御与事件响应](./13-defense-in-depth-incident-response.md)
- [Palo Alto 和 Fortinet NGFW](./15-ngfw-paloalto-fortinet.md)
- [GWLB 和 GENEVE](./16-gwlb-geneve-inspection.md)
- [章节测验](../quizzes/security/14-waf-edge-api-security-quiz.md)

## 参考资料和研究依据

主要来源访问日期为 2026-10-15；S44 至 S54 和有日期的更新链接访问日期为 2026-12-15；S55 至 S70 访问日期为 2026-12-16。进行变更前，请重新检查所选产品/分支的公告和限制。

- [S01：Kubernetes：CVE-2025-1974][S01]
- [S09：AWS WAF：关联 Web ACL][S09]
- [S10：AWS WAF：规则操作][S10]
- [S11：AWS WAF：正文检查大小][S11]
- [S12：AWS WAF：超大请求组件][S12]
- [S13：AWS WAF：转发的 IP 地址][S13]
- [S14：AWS WAF：基于速率的规则][S14]
- [S15：AWS WAF：日志记录][S15]
- [S16：CloudFront：限制对 ALB 源站的访问][S16]
- [S17：CloudFront：VPC 源站][S17]
- [S18：ALB：属性][S18]
- [S36：AWS WAF：日志字段][S36]
- [S37：AWS WAF：速率评估窗口][S37]
- [S43：AWS WAF：速率规则注意事项][S43]
- [S44：AWS WAF：可保护的资源][S44]
- [S45：AWS Amplify：防火墙（Amplify 托管防火墙）][S45]
- [S46：AWS Amplify：为应用添加自定义防火墙][S46]
- [S47：AWS Amplify：定价和支出限制][S47]
- [S48：Amplify Hosting：托管站点的防火墙支持][S48]
- [S49：Amazon Lightsail：分配安全控制][S49]
- [S50：ALB：WAF HTTP/2 流量检查行为（目标组属性）][S50]
- [S51：AWS WAF：保护包的安全分析][S51]
- [S52：AWS WAF：API Security][S52]
- [S53：Amplify Hosting：防火墙定价][S53]
- [S54：Amazon Lightsail API：UpdateDistribution][S54]
- [S55：CloudFront：限制对自定义源站上文件的访问][S55]
- [S56：AWS 博客：使用第三方防火墙保护本地 Web 服务器的 CloudFront 源站][S56]
- [S57：AWS 博客：AWS WAF JavaScript 集成和令牌域名][S57]
- [S58：AWS 知识中心：AWS WAF 移动 SDK 令牌域名不匹配][S58]
- [S59：AWS WAF：AI Security 组件（Amazon Bedrock 调用失败）][S59]
- [S60：AWS WAF：AI Security 的 IAM 角色][S60]
- [S61：AWS WAF：添加 AI Security 规则组][S61]
- [S62：AWS 安全公告 2026-189][S62]
- [S63：AWS WAF：AWS 托管规则变更日志][S63]
- [S64：AWS 博客：估算 AWS WAF 与 Shield Advanced 的组合费用][S64]
- [S65：AWS 博客：通过 CloudFront VPC 源站进行 WebSocket 流式传输][S65]
- [S66：Amazon VPC：AWS IP 地址范围通知][S66]
- [S67：AWS WAF：AI Security][S67]
- [S68：AWS WAF：测试和部署 AI Security][S68]
- [S69：CloudFront：启用源站双向 TLS][S69]
- [S70：AWS WAF：通过 CloudFront 自动集成 SDK][S70]

[S01]: https://kubernetes.io/blog/2025/03/24/ingress-nginx-cve-2025-1974/
[S09]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html
[S10]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html
[S11]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-setting-body-inspection-limit.html
[S12]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-oversize-request-components.html
[S13]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-forwarded-ip-address.html
[S14]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based.html
[S15]: https://docs.aws.amazon.com/waf/latest/developerguide/logging.html
[S16]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/restrict-access-to-load-balancer.html
[S17]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html
[S18]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/application-load-balancers.html
[S36]: https://docs.aws.amazon.com/waf/latest/developerguide/logging-fields.html
[S37]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html
[S43]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-caveats.html
[S44]: https://docs.aws.amazon.com/waf/latest/developerguide/how-aws-waf-works-resources.html
[S45]: https://docs.aws.amazon.com/amplify/latest/userguide/WAF-integration.html
[S46]: https://docs.aws.amazon.com/amplify/latest/userguide/customize-your-app-firewall-custom.html
[S47]: https://docs.aws.amazon.com/amplify/latest/userguide/pricing.html
[S48]: https://docs.aws.amazon.com/amplify/hosting/userguide/WAF-integration.html
[S49]: https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-distribution-security.html
[S50]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html
[S51]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-security-analytics.html
[S52]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-api-security.html
[S53]: https://docs.aws.amazon.com/amplify/hosting/userguide/waf-pricing.html
[S54]: https://docs.aws.amazon.com/lightsail/2016-11-28/api-reference/API_UpdateDistribution.html
[S55]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-overview.html
[S56]: https://aws.amazon.com/blogs/networking-and-content-delivery/how-to-enhance-cloudfront-origin-security-of-on-premise-web-servers-using-third-party-firewalls/
[S57]: https://aws.amazon.com/blogs/networking-and-content-delivery/optimizing-web-application-user-experiences-with-aws-waf-javascript-integrations/
[S58]: https://repost.aws/knowledge-center/waf-mobile-sdk-troubleshoot
[S59]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-components.html
[S60]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-role.html
[S61]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-rg-using.html
[S62]: https://aws.amazon.com/security/security-bulletins/2026-189-aws/
[S63]: https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-changelog.html
[S64]: https://aws.amazon.com/blogs/aws-cloud-financial-management/how-to-estimate-your-aws-waf-and-aws-shield-advanced-costs/
[S65]: https://aws.amazon.com/blogs/networking-and-content-delivery/private-ai-agent-with-websocket-streaming-over-cloudfront-vpc-origins-and-the-next-generation-of-opensearch-serverless-for-knowledge-retrieval/
[S66]: https://docs.aws.amazon.com/vpc/latest/userguide/subscribe-notifications.html
[S67]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security.html
[S68]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-deploying.html
[S69]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-enable-mtls-distributions.html
[S70]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-challenge-javascript-sdk-injection.html
