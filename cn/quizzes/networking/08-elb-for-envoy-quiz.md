# 08. Envoy 弹性负载均衡测验

> **最后更新**：2026年12月15日

返回[本章](../../networking/08-elb-for-envoy.md)。
每道题选择一个答案，并说明本章的哪个部分为该答案提供了依据。
这些是设计推理练习，并非声称已部署代理。

1. 哪种职责划分符合 ELB for Envoy 文档的说明？
   - A) AWS 为每个代理运行一个 xDS 控制平面，而你负责修补操作系统。
   - B) AWS 负责运营和扩展代理集群、应用操作系统补丁，以及你所选次要版本中的 Envoy 补丁版本；Envoy 配置及其调优由你负责，如果使用自己的 xDS 控制平面，也由你负责。
   - C) AWS 会改写你的 Envoy 配置以移除不受支持的过滤器，而你负责确定实例规格。

<details>
<summary>显示答案</summary>

**答案：B) AWS 负责运营和扩展代理集群、应用操作系统补丁，以及你所选次要版本中的 Envoy 补丁版本；Envoy 配置及其调优由你负责，如果使用自己的 xDS 控制平面，也由你负责。**

**说明**：用户指南将配置正确性、调试工具和性能调优列为你的责任，将扩展、可用性、操作系统补丁和符合条件的 Envoy 版本列为服务的责任。服务会为你应用同一版本中的补丁版本；What's New 帖子和常见问题解答中说明了会自动应用 Envoy 的 CVE 补丁。“你需要运行自己的 xDS 控制平面；ELB for Envoy 不提供控制平面。”服务会拒绝无效配置，而不会改写它；实例也无需由你确定规格。

</details>

2. 你调用 `UpdateProxyConfiguration`，提交的 bootstrap 通过了 Schema 校验，但引用了配置归档中不存在的文件。会发生什么？
   - A) 更新在 `envoy --mode validate` 阶段失败，不会应用新配置，之前的配置会继续处理流量。
   - B) Envoy 使用新配置重启，并针对缺失文件返回 503。
   - C) 服务会移除该引用，并应用配置的其余部分。

<details>
<summary>显示答案</summary>

**答案：A) 更新在 `envoy --mode validate` 阶段失败，不会应用新配置，之前的配置会继续处理流量。**

**说明**：校验分为两个阶段。API 会同步检查 Schema；在启动或重启 Envoy 之前，服务会对完整配置运行 `envoy --mode validate`，以捕获缺失文件等启动检查问题。未通过第二阶段的配置不会应用，代理可能会显示 `action-required` 和 `InvalidCustomerConfigurationContents`。

</details>

3. 课程唯一的公网入口是通过 VPC origin 连接到内部负载均衡器的 CloudFront。为本章查阅的文档对在其后面放置 ELB for Envoy proxy 有何说明？
   - A) VPC origin 支持所有 Elastic Load Balancing 类型，因此代理可以作为 origin。
   - B) CloudFront 页面列出了 ALB、NLB 和 EC2 实例作为 VPC origin；其中没有 ELB for Envoy，因此课程不会在边缘使用它，也不会为了绕开这一限制而让它面向互联网。
   - C) 让代理面向互联网，并用允许 `0.0.0.0/0` 访问 443 端口的安全组限制流量。

<details>
<summary>显示答案</summary>

**答案：B) CloudFront 页面列出了 ALB、NLB 和 EC2 实例作为 VPC origin；其中没有 ELB for Envoy，因此课程不会在边缘使用它，也不会为了绕开这一限制而让它面向互联网。**

**说明**：VPC origin 页面列出了 ALB、NLB 和 EC2 实例，并排除了 GWLB；查阅的 ELB for Envoy 页面都没有提到 CloudFront。面向互联网的代理会成为互联网可以直接访问的 origin，这会破坏 origin 隐蔽性，也违反课程中“CloudFront 是唯一公网入口”的规则。在本课程中，入站规则绝不能使用 `0.0.0.0/0`。

</details>

4. 一个 `ELBProxyConfiguration` 将 `ipv4Addressability` 设为 `internal`，而 `ingressCidrs` 和 `securityGroups` 未设置。谁可以访问监听端口？
   - A) 只有 Envoy Gateway Pod。
   - B) 在你手动添加规则之前，没人可以访问。
   - C) VPC 或已连接网络中的任何人都可以访问，因为控制器管理的前端安全组默认允许 `0.0.0.0/0`（启用 IPv6 时还包括 `::/0`）。

<details>
<summary>显示答案</summary>

**答案：C) VPC 或已连接网络中的任何人都可以访问，因为控制器管理的前端安全组默认允许 `0.0.0.0/0`（启用 IPv6 时还包括 `::/0`）。**

**说明**：控制器文档说明了默认值，并明确解释了它对内部代理意味着什么。将 `ingressCidrs` 设为客户端网段（`ingressPrefixLists` 只会在这些网段之外增加来源，不会取代 `0.0.0.0/0` 默认值），或者使用你自己的安全组。你手动添加到控制器管理的前端组中的规则，会在下一次协调时被移除。

</details>

5. 为什么控制器的迁移指南坚持要求安装第二个 Envoy Gateway，而不是把现有安装切换到 remote provider？
   - A) `infrastructure.type: Remote` 适用于整个安装；每个 Gateway 都需要 `ELBProxyConfiguration`，否则就没有数据平面；旧的 Envoy Service 仍会向集群内端口发送流量，因此旧 Gateway 会停止处理流量，但状态仍显示为 `Programmed`。
   - B) remote provider 只能在 `default` 命名空间中运行。
   - C) 必须将 Gateway API 资源改写到新的 API 组。

<details>
<summary>显示答案</summary>

**答案：A) `infrastructure.type: Remote` 适用于整个安装；每个 Gateway 都需要 `ELBProxyConfiguration`，否则就没有数据平面；旧的 Envoy Service 仍会向集群内端口发送流量，因此旧 Gateway 会停止处理流量，但状态仍显示为 `Programmed`。**

**说明**：并行部署的方法是：用新名称和 GatewayClass 复制每个 Gateway，将其作为第二个 `parentRef` 添加到路由中，测试新地址，再通过 DNS 权重迁移流量。路由保留原有规则；要避免改写的是 HTTPRoute 和策略，而不是 Gateway 对象或 DNS。

</details>

6. Envoy Gateway 的默认访问日志会写入 `/dev/stdout`。如果该配置通过 xDS 到达 ELB for Envoy proxy，会发生什么？
   - A) 日志会自动显示在 CloudWatch Logs 中。
   - B) 资源会被拒绝，包含该资源的更新也不会应用；应使用 OpenTelemetry 或 ALS 接收端，或者禁用访问日志。
   - C) 代理会将日志写入本地文件，你可以通过 API 下载该文件。

<details>
<summary>显示答案</summary>

**答案：B) 资源会被拒绝，包含该资源的更新也不会应用；应使用 OpenTelemetry 或 ALS 接收端，或者禁用访问日志。**

**说明**：即使通过 xDS 传送，文件、stderr 和 stdout 访问日志记录器也不受支持。代理的 CloudWatch Logs 日志组保存的是 Envoy 应用日志（启动、配置和连接错误），而不是逐请求的访问日志。官方入门示例正是出于这个原因而禁用访问日志。

</details>

7. 配置中的 Wasm 过滤器将 `vm_config.runtime` 设为非 V8 运行时。你应该如何修改？
   - A) 无需修改；任何 Envoy Wasm 运行时都受支持。
   - B) 因为不支持 Wasm，所以要用 Lua 重写该过滤器。
   - C) 使用 `envoy.wasm.runtime.v8`，或者将运行时留空（默认使用 V8）。

<details>
<summary>显示答案</summary>

**答案：C) 使用 `envoy.wasm.runtime.v8`，或者将运行时留空（默认使用 V8）。**

**说明**：该服务仅支持将 V8 运行时用于 Wasm 过滤器、访问日志记录器、bootstrap 扩展和统计信息接收端；Envoy 会拒绝其他运行时。Wasm 本身受支持；不受支持的扩展类型是动态模块。

</details>

8. 一个 Web ACL 附加到同时运行自定义 `ext_authz` 过滤器的代理上。请求会按什么顺序经过它们？如果 AWS WAF 不可用，默认会发生什么？
   - A) 你的 `ext_authz` 过滤器先运行，因为服务会将 WAF 过滤器插入 router 过滤器之前；WAF 不可用时，默认会阻止请求。
   - B) WAF 在 listener 处先运行；WAF 不可用时，默认会放行请求。
   - C) 两者并行运行；WAF 只记录决策。

<details>
<summary>显示答案</summary>

**答案：A) 你的 `ext_authz` 过滤器先运行，因为服务会将 WAF 过滤器插入 router 过滤器之前；WAF 不可用时，默认会阻止请求。**

**说明**：WAF 过滤器位于每个 `HttpConnectionManager` 链的末尾，在你自己的 HTTP 过滤器之后。`waf.fail_open.enabled` 默认值为 `false`；设为 `true` 后，请求会在未经检查的情况下通过。由普通 `tcp_proxy` 处理的流量完全不会接受检查。

</details>

9. 你更新了一个为 HTTP/2 API 和长连接 WebSocket 提供服务的代理配置文件。文档对配置变更期间的连接有何说明？
   - A) 所有连接都会立即关闭。
   - B) Envoy 会热重启，旧进程会固定排空 60 秒；HTTP/1.1 会收到 `Connection: close`，HTTP/2 会收到 `GOAWAY`，但 TCP 和 WebSocket 连接不会被主动关闭，而是依赖客户端回收连接。
   - C) 排空时长可以通过 Envoy CLI 标志配置。

<details>
<summary>显示答案</summary>

**答案：B) Envoy 会热重启，旧进程会固定排空 60 秒；HTTP/1.1 会收到 `Connection: close`，HTTP/2 会收到 `GOAWAY`，但 TCP 和 WebSocket 连接不会被主动关闭，而是依赖客户端回收连接。**

**说明**：排空时长是固定的，不能设置 CLI 标志。在排空期间再次更新会立即终止最旧的进程，因此两次配置更新至少应间隔 60 秒。只更新归档不会重启 Envoy。文档中说明的 60 秒适用于你的配置更新，不适用于 AWS 应用的补丁。

</details>

10. Envoy Gateway（你的 xDS 控制平面）无法访问十分钟。根据本章引用的资料，正在运行的代理会怎样？
   - A) 在控制平面恢复之前，代理会移除所有监听器。
   - B) ELB for Envoy 会将代理切换到 AWS 提供的控制平面。
   - C) 遵循 Envoy 的标准行为：代理会保留最后收到的已知配置，直到连接重新建立。

<details>
<summary>显示答案</summary>

**答案：C) 遵循 Envoy 的标准行为：代理会保留最后收到的已知配置，直到连接重新建立。**

**说明**：这来自 Envoy xDS 协议文档，而不是 AWS 页面。本章还给出了一项带有明确标注的推论：新启动的 Envoy 进程在连接到 xDS 之前只有 bootstrap，因此控制平面的可用性也是数据平面可用性的一部分。AWS 不提供控制平面。

</details>

11. 某团队把 ALB 警报“`TargetResponseTime` 平均值高于 0.5”照搬到代理的 `UpstreamResponseTime` 上。问题在哪里？
   - A) 没有问题；这两个指标完全相同。
   - B) `UpstreamResponseTime` 以毫秒为单位报告，而 `TargetResponseTime` 以秒为单位，因此阈值应为 500，而不是 0.5。
   - C) `UpstreamResponseTime` 只能在访问日志中获取。

<details>
<summary>显示答案</summary>

**答案：B) `UpstreamResponseTime` 以毫秒为单位报告，而 `TargetResponseTime` 以秒为单位，因此阈值应为 500，而不是 0.5。**

**说明**：代理指标页面特别指出了这一单位差异，还说明不存在 `HTTPCode_ELB_4XX_Count` 和 `HTTPCode_ELB_5XX_Count`；应改用 `HTTPCode_Downstream_*` 总计。只有在请求流动时才会发布指标。

</details>

12. 代理的流量保持不变，但你为每个请求都增加了一次 `ext_authz` 调用。根据定价页面，哪个 LCU 维度最有可能增加？
   - A) 计算，因为自定义过滤器、外部授权和 Wasm 会增加每个请求使用的 vCPU。
   - B) 流，因为每次授权调用都会创建一条新的客户端流。
   - C) 都不会；扩展只通过授权服务的 EC2 费用计费。

<details>
<summary>显示答案</summary>

**答案：A) 计算，因为自定义过滤器、外部授权和 Wasm 会增加每个请求使用的 vCPU。**

**说明**：ELB for Envoy 的 LCU 每分钟根据处理字节数、流量、计算能力（每个 LCU 为 0.05 vCPU）和内存（每个 LCU 为 0.1 GiB）进行计量；你需要为最高的维度以及每小时费用付费。定价页面指出，外部授权可能使计算成为最高维度。授权服务自身的计算费用也会单独计费。

</details>

13. 首尔的一个平台团队想在 `ap-northeast-2` 的 EKS 集群旁运行 ELB for Envoy。GA 公告对此有何说明？
   - A) 首尔是 14 个 GA 区域之一。
   - B) 亚太地区（首尔）不在 14 个 GA 区域之列；列出的亚太区域包括东京、香港和新加坡。
   - C) 该产品是全球性的，没有区域之分。

<details>
<summary>显示答案</summary>

**答案：B) 亚太地区（首尔）不在 14 个 GA 区域之列；列出的亚太区域包括东京、香港和新加坡。**

**说明**：What's New 帖子列出了这 14 个区域，首尔不在其中。代理在其所在区域的单个 VPC 子网中运行，并将流量直接发送到 Pod IP，因此首尔集群目前无法在本区域内使用它。规划前应再次核对区域列表。

</details>

14. 在桌面演练中，`ext_authz` 服务还会检查调用方的源 IP 是否在合作伙伴允许列表中。为什么这会成为迁移到 ELB for Envoy 的阻碍？
   - A) `ext_authz` 无法读取 ELB for Envoy 上的标头。
   - B) 控制器的迁移指南指出，后端在 `X-Forwarded-For` 和 `X-Envoy-External-Address` 中看到的是 AWS 拥有的地址，而不是客户端地址，因此 IP 允许列表将无法匹配真实调用方。
   - C) 合作伙伴允许列表需要 AWS PrivateLink，而 ELB for Envoy 会取代它。

<details>
<summary>显示答案</summary>

**答案：B) 控制器的迁移指南指出，后端在 `X-Forwarded-For` 和 `X-Envoy-External-Address` 中看到的是 AWS 拥有的地址，而不是客户端地址，因此 IP 允许列表将无法匹配真实调用方。**

**说明**：在迁移之前，依赖客户端 IP 的逻辑必须改用代理会保留的信息（例如令牌声明），或者移到更早的层。同一指南还列出静态 IP 地址、PrivateLink 和 Global Accelerator 为尚不受支持的功能；这对会将负载均衡器地址加入允许列表的合作伙伴很重要。

</details>

15. 在东京附录的设置中，你希望两个站点上的每个 Pod 获得相等的流量份额。附录使用哪种配置？
   - A) 在 `weighted_clusters` 中固定设置为 50:50。
   - B) 将两个无头 Service 名称放入同一个 `STRICT_DNS` 集群，并使用 `ROUND_ROBIN`。
   - C) 将每个站点的一个 ClusterIP 地址放入 `STATIC` 集群。

<details>
<summary>显示答案</summary>

**答案：B) 将两个无头 Service 名称放入同一个 `STRICT_DNS` 集群，并使用 `ROUND_ROBIN`。**

**说明**：DNS 会返回每个 Ready Pod 的地址，因此负载会分散到各个独立端点。如果每个站点只有一个地址，流量份额就不会随 Pod 数量而变化。

</details>

16. 当你的 xDS 服务器将证书 SAN 与 `node.cluster` 匹配时，哪种做法正确？
   - A) 只在收到第一条消息时检查一次。
   - B) 不必检查，因为安全组可以识别代理。
   - C) 检查每个携带 `node` 的请求，并对 SotW 和 Delta 使用相同规则。

<details>
<summary>显示答案</summary>

**答案：C) 检查每个携带 `node` 的请求，并对 SotW 和 Delta 使用相同规则。**

**说明**：代理会自行声明 `node`，并且后续消息中的值可能会变化。未进行授权的 Delta 路径会绕过 SotW 检查。

</details>

完成要求：用本章的某个部分解释每个答案，并将使用的所有数字标注为**源自所引用的页面**或**示例推算值，非实测**。
