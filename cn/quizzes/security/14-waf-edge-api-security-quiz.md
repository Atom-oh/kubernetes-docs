# WAF 与源站保护测验

> **最后更新**：2026 年 12 月 19 日

[阅读本章和主要资料](../../security/14-waf-edge-api-security.md)

### 1. 哪种 API Gateway 资源支持文档中所述的 WAF 直接关联？

- A) REST API
- B) 所有 HTTP API
- C) 所有 WebSocket API
- D) 任意 NLB 侦听器

<details>
<summary>显示答案</summary>

**答案：A) REST API**

**说明**：请使用受支持资源列表。将 CloudFront 放在资源前面进行保护，与直接关联不同。

</details>

### 2. 提前匹配到一条宽泛的 Allow 规则后会发生什么？

- A) 后续规则始终会继续执行
- B) 评估会终止，可能跳过后续保护
- C) 只有 Count 规则会停止
- D) 默认 Block 始终会覆盖它

<details>
<summary>显示答案</summary>

**答案：B) 评估会终止，可能跳过后续保护**

**说明**：Allow 和 Block 会终止评估；Count 会继续评估。请检查规则优先级，并将例外规则的范围限定得足够窄。

</details>

### 3. 哪种请求体大小限制的比较正确？

- A) ALB 始终检查 64 KB
- B) 所有资源的限制都相同
- C) ALB 默认限制为 8 KB，AppSync 固定为 8 KB；CloudFront 默认限制为 16 KB；ALB 和 CloudFront 都可以提高到 64 KB
- D) 请求体大小限制等同于上传限制

<details>
<summary>显示答案</summary>

**答案：C) ALB 默认限制为 8 KB，AppSync 固定为 8 KB；CloudFront 默认限制为 16 KB；ALB 和 CloudFront 都可以提高到 64 KB**

**说明**：根据 AWS WAF 请求体检查页面，ALB 默认限制为 8 KB，可设置为 16、32、48 或 64 KB，而 AppSync 固定为 8 KB。检查大小与应用程序上传限制不同；AWS 文档还指出，不检查 gRPC 请求体。

</details>

### 4. 超大内容的 MATCH 处理方式是否总会阻止请求？

- A) 是，无论操作是什么
- B) 是，即使在 NOT 内也是如此
- C) 是，即使之前有 Allow 也是如此
- D) 否；它会匹配该语句，最终行为取决于操作和组合方式

<details>
<summary>显示答案</summary>

**答案：D) 否；它会匹配该语句，最终行为取决于操作和组合方式**

**说明**：请检查操作、逻辑组合方式以及先前是否有终止评估的规则。MATCH 本身并不是独立的 Block 操作。

</details>

### 5. 为什么仅凭 CloudFront 地址范围不足以识别你的分配？

- A) 其他 CloudFront 路径可能使用相同的基础设施
- B) CloudFront 不能使用 HTTPS
- C) ALB 没有侦听器规则
- D) 所有源站标头都是加密签名

<details>
<summary>显示答案</summary>

**答案：A) 其他 CloudFront 路径可能使用相同的基础设施**

**说明**：将网络限制与受保护的源站标头/侦听器条件或受支持的 VPC 源站设计结合起来，并测试绕过防护的情形。

</details>

### 6. 如果标头缺失，且没有用 NOT 包裹，直接转发 IP 语句会怎样处理？

- A) 回退行为始终会阻止请求
- B) 该语句不匹配；标头缺失与回退处理格式错误的标头不同
- C) 标头会自动通过身份验证
- D) 始终使用最后一个地址

<details>
<summary>显示答案</summary>

**答案：B) 该语句不匹配；标头缺失与回退处理格式错误的标头不同**

**说明**：标头缺失不会触发格式错误时的回退处理。外层的 NOT 可以将不匹配结果反转为匹配。Geo/ASN/速率规则使用第一个地址；IP 集则使用其配置的 FIRST/LAST/ANY 选择方式。

</details>

### 7. 关于速率规则，哪项说法正确？

- A) 它们是精确到每秒的配额
- B) 更改时间窗口后会保留每个计数器
- C) 跟踪是近似的，相关设置变更会重置计数器
- D) 使用客户端可控的聚合键可以防止规避

<details>
<summary>显示答案</summary>

**答案：C) 跟踪是近似的，相关设置变更会重置计数器**

**说明**：请测试时间窗口、聚合方式、重置、共享 NAT，以及攻击者控制键值的变化；业务配额应在应用程序中实施。

</details>

### 8. WAF 日志脱敏会自动确保什么？

- A) 所有采样请求都经过脱敏
- B) 任何地方都不会出现敏感数据
- C) 不可能发生日志丢失
- D) 仅处理已配置的日志字段；采样和数据保护需要单独审查

<details>
<summary>显示答案</summary>

**答案：D) 仅处理已配置的日志字段；采样和数据保护需要单独审查**

**说明**：请检查实际收集的数据。日志脱敏不会自动保护请求采样或 Security Lake 收集的数据。

</details>

### 9. 数据中心源站位于 CloudFront 后方。其边界防火墙应如何构建允许列表？

- A) 直接引用托管前缀列表 `com.amazonaws.global.cloudfront.origin-facing`
- B) 允许 `ip-ranges.json` 中服务为 `CLOUDFRONT` 的所有范围，包括 IPv4 和 IPv6
- C) 根据 `ip-ranges.json` 中的 `CLOUDFRONT_ORIGIN_FACING` 条目构建地址对象，并自动更新
- D) 只允许 `X-Forwarded-For` 中的客户端 IP

<details>
<summary>显示答案</summary>

**答案：C) 根据 `ip-ranges.json` 中的 `CLOUDFRONT_ORIGIN_FACING` 条目构建地址对象，并自动更新**

**说明**：托管前缀列表是 VPC 资源，部署在本地的防火墙无法引用它。应同时获取 `prefixes` 和 `ipv6_prefixes`；每当 AWS 的任何范围发生变化时，`AmazonIpSpaceChanged` SNS 主题都会触发，因此自动化流程必须筛选此服务，并在更改防火墙之前进行差异比较。还应配合使用机密源站标头或源站 mTLS，因为这些地址范围允许所有分配访问（第 2 节，选项 C）。

</details>

### 10. 默认规则操作下，调用 Amazon Bedrock 的 AI Security 失败。消息会怎样处理？

- A) 消息会被阻止，因为 `Guardrails_CallFailed` 默认会阻止（故障关闭）
- B) 消息会未经评估地通过，并标记为 `guardrails:call_failed`（故障开放）
- C) AWS WAF 会暂存消息并重试，直到 Amazon Bedrock 响应
- D) AWS WAF 会将消息排入队列，直到 Bedrock 配额重置

<details>
<summary>显示答案</summary>

**答案：B) 消息会未经评估地通过，并标记为 `guardrails:call_failed`（故障开放）**

**说明**：调用失败时会添加 `guardrails:call_failed` 标签以及一个原因标签；由于 `Guardrails_CallFailed` 默认采用 Count 操作，消息会通过。将其覆盖为 Block 后，只要调用失败，消息就会被阻止，包括发生限流以及多次失败后最长一分钟的暂停期间。无论采用哪种设置，都应针对 `call_failed` 标签指标设置警报（第 8 节）。

</details>

### 11. 托管规则以 `403` 阻止了 WebSocket 握手。哪种修复方案可以让其他所有规则（包括该规则组中的其他规则）继续检查握手？

- A) 像 AWS 示例中那样，在托管规则组之前添加一条针对 `Upgrade: websocket` 的 Allow 规则
- B) 移除包含阻止规则的托管规则组
- C) 提高 Web ACL 请求体检查大小限制，使握手内容不再超限
- D) 仅将阻止规则覆盖为 Count，然后在该规则组之后阻止携带其标签但不是握手的请求

<details>
<summary>显示答案</summary>

**答案：D) 仅将阻止规则覆盖为 Count，然后在该规则组之后阻止携带其标签但不是握手的请求**

**说明**：从日志中的 `terminatingRuleId` 找到阻止请求的规则。新增规则会阻止携带该标签的请求，除非它们符合 WebSocket 路径、`GET` 方法和 `Upgrade: websocket` 条件。这样，评估不会因合法握手而终止，其他托管规则和基于速率的规则仍可检查该请求。升级标头由客户端控制，而且 Allow 会终止评估，因此选项 A 会跳过所有后续托管规则和基于速率的规则，任何携带该标头的请求都不例外（第 8 节）。

</details>

### 12. 针对新 CVE 的 KnownBadInputs 新规则随新的静态版本发布。安全地启用 Block 的步骤是什么？

- A) 使用默认版本，因为紧急规则发布时采用 Block 操作
- B) 固定到包含该 CVE 所有规则的最新静态版本，先以 Count 进行审查，再覆盖为 Block，并修补
- C) 固定到最早添加该 CVE 规则的静态版本，然后将其覆盖为 Block
- D) 用一条针对该 CVE 的宽泛正则表达式 Block 规则替换托管规则

<details>
<summary>显示答案</summary>

**答案：B) 固定到包含该 CVE 所有规则的最新静态版本，先以 Count 进行审查，再覆盖为 Block，并修补**

**说明**：针对新 CVE 的近期规则会以 Count 操作随新的静态版本发布，有时还会分布在多个版本中：1.28 版为 CVE-2026-114938 添加了三条规则，1.29 版又添加了第四条，因此应根据变更日志固定到包含所有规则的最新静态版本。公告指出这些规则只能提供部分覆盖，因此完整的修复方案是打补丁（第 8 节）。

</details>
