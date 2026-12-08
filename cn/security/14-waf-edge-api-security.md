# 通过源站保护实现 WAF、边缘和 API 安全

> **审查依据**：AWS WAF、CloudFront 和 ALB 官方文档。根据关联资源区分功能和检查限制。
> **最后更新**：2026 年 11 月 30 日

目标是证明受保护的请求确实经过 WAF，确认已了解检查限制和例外情况，并确保应用能够安全地处理请求。以下应用、源站和运维标准均为设计提案。

## 1. 区分 WAF、NGFW 和应用授权

AWS WAF 会检查发往关联支持资源的请求，包括 CloudFront、ALB 和 API Gateway **REST API**。不要假设同样的直接关联方式也适用于 API Gateway HTTP/WebSocket API 或 NLB。CloudFront ACL 使用 `CLOUDFRONT` 范围和 `us-east-1` API 端点；ALB 和其他区域资源则在资源所在区域使用 `REGIONAL` 范围。[S09]

应区分 VM-Series/FortiGate NGFW 的功能与 Palo Alto/Fortinet 单独提供的 WAF 产品。应用授权仍是另一个独立层。在应用中检查跨客户对象访问、业务限制、重复支付处理和 LLM 工具权限。

| 流量 | 主要控制 | 仍需验证的事项 |
|---|---|---|
| 公共 HTTP(S) | 与 CloudFront/ALB 关联的 WAF | 直接访问源站、请求体限制、例外和应用授权 |
| 保留 TLS 的 IP 会话 | NGFW 路径及选定的解密方式 | 实际有效载荷可见性和豁免项 |
| 内部准入 Webhook | 访问限制、准入控制和 RBAC | Pod 可达性和控制器权限 |
| 上传/gRPC/WebSocket | 受支持的路径和应用专属处理 | 初始请求之后的覆盖范围以及文件处理 |

ingress-nginx 的准入 CVE 涉及可从 Pod 网络访问的 Webhook；应将其与公共 URL 的 WAF 覆盖范围分开测试。[S01]

### 2026 年 11 月更新：简化 AWS WAF 定价

根据 [2026 年 11 月 23 日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/)，AWS WAF 正在简化定价方式，计费依据将从配置方式转为所保护的对象（此前会分别对每个 Web ACL、规则、规则组订阅和容量层级收费）。新账单将依据三个维度：受保护的资源、WAF 检查的流量以及所应用的保护级别；添加或更改规则不再影响费率。新定价将于 **2027 年 2 月 1 日** 在商业区域以及 GovCloud 和中国区域生效；在此之前仍采用现有定价模式。切换后，请重新审视任何基于规则数量的成本估算。

### 2026 年 11 月更新：自动发现并保护 AI 端点（LLM、MCP、A2A）

根据 [2026 年 11 月 23 日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/waf-ai-endpoint-discovery-protection/)，AWS WAF 新增了 **AI Security** 托管规则组，用于保护 LLM、MCP 和 A2A 端点。该规则组会识别协议并检查合规性，以阻止格式错误的 MCP 和 A2A 消息；启用内容检查后，它会调用 Amazon Bedrock Guardrails 检查提示和响应（需支付额外费用，Bedrock 也会单独对检查调用收费）。系统通过新的 [API Gateway API Portal](https://aws.amazon.com/about-aws/whats-new/2026/11/api-security-with-waf/) 进行发现；该门户会根据流量日志和服务配置自动识别 AI 端点；未记录在案的公共 MCP 服务器会显示为影子 API。AI Security 在美国东部（弗吉尼亚北部、俄亥俄）、美国西部（俄勒冈）、欧洲（伦敦、斯德哥尔摩）和亚太地区（东京、悉尼）提供。这增加了一层边缘级 AI 协议检查，与第 1 节中保留在应用层的 LLM 工具权限不同。

## 2. 根据请求路径设计源站保护

```mermaid
flowchart LR
    U["User"] --> C["CloudFront + Web ACL"]
    C --> O["Restricted ALB origin"]
    O --> K["Ingress / Gateway"]
    K --> A["Application authentication / authorization"]
    D["Direct-origin test"] -. "Verify rejection" .-> O
```

这是一个逻辑设计。请记录仅使用 CloudFront WAF，还是 ALB 也关联区域 ACL。选择双重检查之前，应评估日志记录、误报和成本。

### 选项 A：公共 ALB 源站

结合使用多项控制措施，参考 AWS 的 CloudFront 到 ALB 限制示例。[S16]

1. 在 ALB 安全组中检查面向 CloudFront 源站的托管前缀列表。
2. 将 CloudFront 源站自定义标头与 ALB 监听器标头条件结合使用。
3. 将监听器默认操作设计为拒绝批准路径之外的请求。
4. 管理源站 HTTPS、标头密钥轮换和配置读取权限。
5. 测试 ALB DNS 名称、备用域名、地址、监听器、其他负载均衡器和 NodePort。

**CloudFront 地址范围无法标识你的分配。** 标头可用于区分其他 CloudFront 路径，但其值是共享密钥，一旦泄露就会失去效用。不要将真实值放入源代码、屏幕截图和普通日志中。应用信任转发标头，与监听器限制源站访问，是两种不同的做法。[S16]

### 选项 B：CloudFront VPC 源站

CloudFront VPC 源站可将流量发送到 VPC 私有子网中受支持的源站。需要连接 Internet Gateway，并不意味着源站必须拥有公共 IP。请检查当前区域、资源和协议限制、子网地址以及由服务管理的安全组配置。NLB 源站支持与直接将 WAF 关联到 NLB 是两回事。[S17]

#### 2026 年 10 月更新：VPC 源站支持双栈

根据 [2026 年 10 月 15 日公告](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-vpc-origin-dualstack/)，CloudFront VPC 源站现已支持双栈。此前，VPC 源站连接仅支持 IPv4，因此若要提供 IPv6 服务，就必须将源站移至公共子网；现在可以将源站保留在私有子网中，并配置通过 IPv6 向其传送流量。该功能适用于支持 VPC 源站的商业区域；即使迁移到双栈后，上述源站绕过检查仍然适用。

无论选择哪种方案，都应检查是否有其他公共 Service、NodePort 和管理端点暴露了同一应用。仅标注为私有源站，并不代表已完成入口路径清单。

## 3. 规则顺序和终止操作

AWS WAF 按数值优先级从低到高的顺序评估规则。`Allow` 和 `Block` 会终止评估；`Count` 会继续评估。对于带有有效令牌的请求，`CAPTCHA` 和 `Challenge` 不会终止评估；对于没有可接受令牌的请求，则会终止评估。如果没有任何终止规则对请求作出处理，则采用 ACL 默认操作。[S10]

| 易犯错误 | 后果 | 设计提案 |
|---|---|---|
| 过早设置宽泛的 `Allow` | 后续托管规则/速率规则不会被评估 | 缩小允许范围并检查规则顺序 |
| 豁免整个规则组 | 其他保护措施可能被移除 | 记录具体规则、路径、方法、负责人和到期时间 |
| 把 `Count` 当作阻止操作 | 请求只会被监控 | 检查操作、覆盖设置和实际生效结果 |
| 对所有 API 使用 Challenge | 可能影响自动化客户端的兼容性 | 分别测试浏览器 API 和机器 API |

托管规则的选择和更新需要变更控制。应针对合法流量评估相关的基线、已知恶意输入和 SQLi 规则组，并检查是否支持固定版本及变更通知。规则组名称并不能证明其能完整检测攻击。

## 4. 请求体和超大请求限制

| 关联资源 | AWS WAF 请求体检查大小 |
|---|---|
| ALB、AppSync | 固定为 8 KB |
| CloudFront、API Gateway、Cognito、App Runner、Verified Access、Bedrock AgentCore Gateway | 默认 16 KB；在支持的情况下可配置为最高 64 KB |
| gRPC 请求 | AWS 说明请求体检查规则不适用 |

这些是检查限制，不是上传许可或整个请求的大小限制。提高限制前需要检查支持情况和成本。托管规则自身的大小条件，与 ACL 检查大小配置是两个不同的设置。[S11]

当请求体、标头或 Cookie 超过检查限制时，语句的超大请求处理方式就很重要。[S12]

- `CONTINUE`：评估可检查的部分。
- `MATCH`：将超大请求视为符合该语句。
- `NO_MATCH`：将超大请求视为不符合该语句。

**`MATCH` 不是 Block 命令。** 最终行为取决于操作以及 `NOT` 等周围语句。较早执行的终止性允许操作也可能导致后续阻止超大请求的规则无法运行。[S10] [S12]

应在应用中验证完整请求体大小、数据模式、内容类型、解压缩、文件处理和授权。可考虑使用独立的大文件上传路径，并在上传后通过存储检查进行后续验证。应比较临近阈值的正常 JSON/multipart 请求，以及检查前缀之后的数据。无需使用攻击载荷即可确定限制和路径。

## 5. 客户端 IP 和基于速率的规则

CloudFront→ALB→Ingress→应用链路中的连接对端地址和转发的客户端地址可能不同。在使用转发 IP 配置之前，应定义可信代理和源站路径。Geo match、ASN match 和基于速率的语句使用第一个地址。IP set match 使用配置的 `FIRST`、`LAST` 或 `ANY` 位置；`ANY` 最多检查 10 个地址，如果地址超过 10 个，则使用最后 10 个。[S13]

标头缺失时，直接语句不会匹配，也不会触发格式错误值回退。外围的 `NOT` 可能会将不匹配反转为匹配，因此除了转发 IP 设置之外，也要测试完整的语句树。[S13]

建议的 API 滥用控制措施：

| 请求 | 聚合/应用检查 | 测试用例 |
|---|---|---|
| 登录/密码重置 | 客户端 IP、应用账号策略、路径/方法范围 | 共享 NAT、合法重试和未知账号 |
| 搜索/高成本 API | 受支持的自定义聚合和应用配额 | 查询成本、令牌签发/轮换和客户端类型 |
| 爬取/机器人 | 浏览器令牌、受支持的机器人规则和应用检查 | SDK、移动端和无障碍客户端 |
| 上传/支付 | 授权、大小、幂等性和业务限制 | 重复提交及失败后的重试 |

速率规则采用近似跟踪，而不是精确的每秒请求配额。受支持的评估窗口为 60、120、300 和 600 秒。更改限制、窗口、聚合方式或范围会重置计数器，并可能导致执行暂停长达一分钟。将令牌或任意标头用作键时，应测试攻击者控制的键变化和缺失值。[S14] [S37] [S43]

## 6. 验证日志记录和故障策略

检查 `terminatingRuleId`、`action`、`nonTerminatingMatchingRules`、内部托管规则结果、标签、`ruleMatchDetails`、`oversizeFields`、路径、方法和请求 ID。不能仅通过终止规则找到 Count 匹配项。请使用[官方字段定义][S36]。

限制个人数据、令牌和身份验证标头的记录。**日志脱敏不会自动保护请求采样或 Security Lake 数据收集。** 应分别检查采样/数据保护，并检查收集到的数据。监控延迟或缺失事件，同时检查应用日志，是一项运维提案。[S15]

ALB 的 `waf.fail_open.enabled` 用于控制无法将请求发送到 WAF 时是否转发请求至目标；该设置默认为 `false`。读取实际生效的属性，并记录预期的允许/拒绝行为。仅有关联关系，并不能证明所有 WAF 故障都会导致请求被阻止。验证其他建议的故障设置前，应先根据资源当前的官方属性进行检查。[S18]

## 7. 安全验证和推出

此 JSON 是 Web ACL 中的**一个规则**，不是完整 ACL、关联配置或部署命令。它会对获准测试请求中的唯一标头进行计数，以确认路径和日志记录情况。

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

请使优先级和指标名称与现有 ACL 保持一致。此规则无法验证恶意请求检测或误报情况。在预发布环境中，接下来应使用范围严格限定的正常 Block 金丝雀规则，并确认请求不会到达应用；使用业务流量回放评估实际保护规则。记录从 Count 改为 Block 的变更、例外到期时间和回滚负责人。

| 验证项目 | 预期结果及留存证据 |
|---|---|
| 合法的业务/API 自动化客户端 | 成功情况、错误率、p95 以及令牌/Challenge 结果 |
| Count/Block 金丝雀规则 | 非终止性与终止性结果；WAF/应用关联记录 |
| 直接访问源站/其他分配 | 在配置的源站边界处被拒绝 |
| 临近请求体阈值的请求/大型上传 | 超大请求行为和应用完整输入验证 |
| 缺失/伪造的转发标头 | 信任边界和规则适用性 |
| 共享 NAT/分布式键/速率规则更新 | 对合法用户的影响、近似限制和重置情况 |
| 移除 ACL/例外/WAF 故障 | 变更检测和已记录的故障行为 |

本文档更新并未部署 WAF/设备、复现攻击或测量流量性能。

## 继续学习

- [纵深防御和事件响应](./13-defense-in-depth-incident-response.md)
- [Palo Alto 和 Fortinet NGFW](./15-ngfw-paloalto-fortinet.md)
- [GWLB 和 GENEVE](./16-gwlb-geneve-inspection.md)
- [本章测验](../quizzes/security/14-waf-edge-api-security-quiz.md)

## 参考资料和研究依据

主要资料于 2026-10-15 查阅。变更前，请重新检查所选产品/分支的公告和限制。

- [S01：Kubernetes：CVE-2025-1974][S01]
- [S09：AWS WAF：关联 Web ACL][S09]
- [S10：AWS WAF：规则操作][S10]
- [S11：AWS WAF：请求体检查大小][S11]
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
