# WAF 与源站保护测验

> **最后更新**：2026年12月15日

[阅读本章和主要资料](../../security/14-waf-edge-api-security.md)

### 1. 哪种 API Gateway 资源支持文档所述的直接 WAF 关联？

- A) REST API
- B) 所有 HTTP API
- C) 所有 WebSocket API
- D) 任意 NLB 侦听器

<details>
<summary>显示答案</summary>

**答案：A) REST API**

**说明**：请使用受支持资源列表。为资源前置 CloudFront 进行保护，与直接关联并不相同。

</details>

### 2. 早期的宽泛 Allow 规则匹配后会发生什么？

- A) 后续规则始终会继续评估
- B) 评估会终止，可能跳过后续保护
- C) 只有 Count 规则会停止评估
- D) 默认 Block 始终会覆盖它

<details>
<summary>显示答案</summary>

**答案：B) 评估会终止，可能跳过后续保护**

**说明**：Allow 和 Block 会终止评估；Count 会继续评估。请检查规则优先级，并确保例外规则的范围足够窄。

</details>

### 3. 哪项请求体大小限制的比较正确？

- A) ALB 始终检查 64 KB
- B) 所有资源的限制都相同
- C) ALB 默认限制为 8 KB，AppSync 固定为 8 KB；CloudFront 默认限制为 16 KB；ALB 和 CloudFront 均可提高到 64 KB
- D) 请求体大小限制等同于上传限制

<details>
<summary>显示答案</summary>

**答案：C) ALB 默认限制为 8 KB，AppSync 固定为 8 KB；CloudFront 默认限制为 16 KB；ALB 和 CloudFront 均可提高到 64 KB**

**说明**：根据 AWS WAF 请求体检查页面，ALB 默认限制为 8 KB，可设置为 16、32、48 或 64 KB；而 AppSync 固定为 8 KB。检查大小与应用程序上传限制并不相同；AWS 文档还指出，gRPC 请求体检查不在支持范围内。

</details>

### 4. Oversize MATCH 是否总会阻止请求？

- A) 是，无论采取什么操作
- B) 是，即使处于 NOT 中也是如此
- C) 是，即使之前已有 Allow 规则也是如此
- D) 否；它只表示语句匹配，最终行为取决于操作和组合方式

<details>
<summary>显示答案</summary>

**答案：D) 否；它只表示语句匹配，最终行为取决于操作和组合方式**

**说明**：请检查操作、逻辑组合方式以及更早触发的终止规则。MATCH 本身并不是独立的 Block 操作。

</details>

### 5. 为什么仅凭 CloudFront 地址范围不足以识别你的分配？

- A) 其他 CloudFront 路径也可能使用相同的基础设施
- B) CloudFront 无法使用 HTTPS
- C) ALB 没有侦听器规则
- D) 所有源站标头都是加密签名

<details>
<summary>显示答案</summary>

**答案：A) 其他 CloudFront 路径也可能使用相同的基础设施**

**说明**：将网络限制与受保护的源站标头/侦听器条件或受支持的 VPC 源站设计结合起来，并测试是否能绕过这些限制。

</details>

### 6. 如果标头缺失，且没有用 NOT 包围，直接转发 IP 语句会发生什么？

- A) 回退处理始终会阻止请求
- B) 该语句不会匹配；标头缺失与格式错误时的回退处理不同
- C) 标头会自动通过身份验证
- D) 它始终使用最后一个地址

<details>
<summary>显示答案</summary>

**答案：B) 该语句不会匹配；标头缺失与格式错误时的回退处理不同**

**说明**：标头缺失不会触发格式错误时的回退处理。用 NOT 包围时，则可能将不匹配结果反转为匹配。Geo/ASN/速率规则使用第一个地址；IP 集合使用其配置的 FIRST/LAST/ANY 选择方式。

</details>

### 7. 关于速率规则，哪项说法正确？

- A) 它们是精确的每秒配额
- B) 更改时间窗口后，所有计数器都会保留
- C) 跟踪结果是近似值，相关设置发生变化时计数器会重置
- D) 使用客户端可控的聚合键可以防止规避

<details>
<summary>显示答案</summary>

**答案：C) 跟踪结果是近似值，相关设置发生变化时计数器会重置**

**说明**：请测试时间窗口、聚合方式、重置行为、共享 NAT 以及攻击者控制的键值变化；业务配额应在应用程序中实施。

</details>

### 8. WAF 日志脱敏会自动保证什么？

- A) 所有采样请求都会脱敏
- B) 任何地方都不会出现敏感数据
- C) 不可能发生日志丢失
- D) 只会处理已配置的日志字段；采样和数据保护需要单独检查

<details>
<summary>显示答案</summary>

**答案：D) 只会处理已配置的日志字段；采样和数据保护需要单独检查**

**说明**：请检查实际收集的数据。日志脱敏不会自动保护请求采样或 Security Lake 数据收集。

</details>
