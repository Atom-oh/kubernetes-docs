# 08. Envoy 的弹性负载均衡测验

> **最后更新**：2026年12月15日

返回[本章](../../networking/08-elb-for-envoy.md)。
每题选择一个答案，并说明本章的哪个部分支持该答案。
这些是设计推理练习，并非声称已部署代理。

1. 哪种职责划分符合 ELB for Envoy 文档？
   - A) AWS 为每个代理运行一个 xDS 控制平面，而你负责修补操作系统。
   - B) AWS 运营并扩展整个集群，应用操作系统补丁和你所选次要版本内的 Envoy 补丁版本；你负责 Envoy 配置及其调优，如果使用自己的 xDS 控制平面，也由你负责。
   - C) AWS 重写你的 Envoy 配置以移除不受支持的过滤器，并由你调整实例规格。

<details>
<summary>显示答案</summary>

**答案：B) AWS 运营并扩展整个集群，应用操作系统补丁和你所选次要版本内的 Envoy 补丁版本；你负责 Envoy 配置及其调优，如果使用自己的 xDS 控制平面，也由你负责。**

**解释**：用户指南将配置正确性、调试工具和性能调优列为用户的职责，将扩展、可用性、操作系统补丁和符合条件的 Envoy 版本列为服务的职责。服务会为你应用同一版本内的补丁版本；“自动应用 Envoy CVE 补丁”这一点见 What's New 帖子和常见问题解答。“你运行自己的 xDS 控制平面；ELB for Envoy 不提供控制平面。”服务会拒绝无效配置，而不会重写配置；也没有需要你调整规格的实例。

</details>

2. 你调用 `UpdateProxyConfiguration`，提交的引导配置通过了 Schema 验证，但引用了配置归档中不存在的文件。会发生什么？
   - A) 更新在 `envoy --mode validate` 阶段失败，不会应用，之前的配置会继续处理流量。
   - B) Envoy 使用新配置重启，并针对缺失文件返回 503。
   - C) 服务移除该引用，并应用配置中的其余部分。

<details>
<summary>显示答案</summary>

**答案：A) 更新在 `envoy --mode validate` 阶段失败，不会应用，之前的配置会继续处理流量。**

**解释**：验证分为两个阶段。API 会同步检查 Schema；在启动或重启 Envoy 之前，服务会针对完整配置运行 `envoy --mode validate`，从而捕获缺少文件等启动检查错误。未通过第二阶段的配置不会被应用，代理可能会显示 `action-required` 和 `InvalidCustomerConfigurationContents`。

</details>

3. 课程唯一的公网入口是通过 VPC 源站连接到内部负载均衡器的 CloudFront。供本章阅读的文档对在其后方部署 ELB for Envoy 代理有何说明？
   - A) VPC 源站支持所有 Elastic Load Balancing 类型，因此该代理可以作为源站。
   - B) CloudFront 页面列出的 VPC 源站包括 ALB、NLB 和 EC2 实例；其中没有 ELB for Envoy，因此课程不会在边缘使用它，也不会为了绕过这一限制而使其面向互联网。
   - C) 让代理面向互联网，并使用允许 `0.0.0.0/0` 访问 443 端口的安全组进行限制。

<details>
<summary>显示答案</summary>

**答案：B) CloudFront 页面列出的 VPC 源站包括 ALB、NLB 和 EC2 实例；其中没有 ELB for Envoy，因此课程不会在边缘使用它，也不会为了绕过这一限制而使其面向互联网。**

**解释**：VPC 源站页面列出了 ALB、NLB 和 EC2 实例，并排除了 GWLB；读到的 ELB for Envoy 页面没有提及 CloudFront。面向互联网的代理会成为互联网可以直接访问的源站，这会破坏源站隐藏，并违反课程规定的“CloudFront 是唯一公网入口”这一规则。在本课程中，入站规则绝不能使用 `0.0.0.0/0`。

</details>

4. 一个 `ELBProxyConfiguration` 将 `ipv4Addressability: internal` 设为内部，但未设置 `ingressCidrs` 和 `securityGroups`。谁可以访问监听端口？
   - A) 只有 Envoy Gateway Pod。
   - B) 在你手动添加规则之前，没有人可以访问。
   - C) VPC 或与其连接的网络中的任何人都可以访问，因为控制器管理的前端安全组默认允许 `0.0.0.0/0`（启用 IPv6 时还包括 `::/0`）。

<details>
<summary>显示答案</summary>

**答案：C) VPC 或与其连接的网络中的任何人都可以访问，因为控制器管理的前端安全组默认允许 `0.0.0.0/0`（启用 IPv6 时还包括 `::/0`）。**

**解释**：控制器文档说明了默认值，并明确解释了这对内部代理意味着什么。将 `ingressCidrs` 设为客户端网段（`ingressPrefixLists` 只会在这些网段之外添加来源，不会替代 `0.0.0.0/0` 默认值），或者使用你自己的安全组。你手动添加到控制器管理的前端安全组中的规则会在下一次协调时被移除。

</details>

5. 为什么控制器的迁移指南坚持要求安装第二个 Envoy Gateway，而不是将现有安装切换为远程提供程序？
   - A) `infrastructure.type: Remote` 适用于整个安装；每个 Gateway 随后都需要一个 `ELBProxyConfiguration`，否则就没有数据平面；而旧的 Envoy Service 仍会将流量发送到集群内端口，因此旧 Gateway 虽然仍显示 `Programmed`，却会停止处理流量。
   - B) 远程提供程序只能在 `default` 命名空间中运行。
   - C) 必须在新的 API 组中重写 Gateway API 资源。

<details>
<summary>显示答案</summary>

**答案：A) `infrastructure.type: Remote` 适用于整个安装；每个 Gateway 随后都需要一个 `ELBProxyConfiguration`，否则就没有数据平面；而旧的 Envoy Service 仍会将流量发送到集群内端口，因此旧 Gateway 虽然仍显示 `Programmed`，却会停止处理流量。**

**解释**：并行部署的方法会为每个 Gateway 创建一个名称和 GatewayClass 都不同的副本，将其作为第二个 `parentRef` 添加到路由中，测试新地址，再通过 DNS 权重切换流量。路由规则保持不变；这种做法避免重写的是 HTTPRoute 和策略，而不是 Gateway 对象或 DNS。

</details>

6. Envoy Gateway 的默认访问日志写入 `/dev/stdout`。如果通过 xDS 将此配置发送给 ELB for Envoy 代理，会发生什么？
   - A) 日志会自动显示在 CloudWatch Logs 中。
   - B) 资源会被拒绝，携带该配置的更新不会应用；应改用 OpenTelemetry 或 ALS 接收端，或者禁用访问日志。
   - C) 代理会将日志写入本地文件，你可以通过 API 下载该文件。

<details>
<summary>显示答案</summary>

**答案：B) 资源会被拒绝，携带该配置的更新不会应用；应改用 OpenTelemetry 或 ALS 接收端，或者禁用访问日志。**

**解释**：即使通过 xDS 提供，文件、stderr 和 stdout 访问日志记录器也不受支持。代理的 CloudWatch Logs 日志组存放的是 Envoy 应用日志（启动、配置、连接错误），而不是逐请求访问日志。官方入门示例正是出于这个原因禁用了访问日志。

</details>

7. 配置中的 Wasm 过滤器将 `vm_config.runtime` 设为非 V8 运行时。你应该如何修改？
   - A) 无需修改；Envoy 的任何 Wasm 运行时都受支持。
   - B) 将过滤器改写为 Lua，因为 Wasm 不受支持。
   - C) 使用 `envoy.wasm.runtime.v8`，或者将运行时留空；留空时默认使用 V8。

<details>
<summary>显示答案</summary>

**答案：C) 使用 `envoy.wasm.runtime.v8`，或者将运行时留空；留空时默认使用 V8。**

**解释**：该服务仅支持 Wasm 过滤器、访问日志记录器、引导扩展和统计信息接收端使用 V8 运行时；Envoy 会拒绝其他运行时。Wasm 本身受支持；不受支持的扩展类型是动态模块。

</details>

8. 一个 Web ACL 附加到代理上，而该代理也运行你的自定义 `ext_authz` 过滤器。请求会按什么顺序经过它们？如果 AWS WAF 不可用，默认会发生什么？
   - A) 你的 `ext_authz` 过滤器先运行，因为服务会将 WAF 过滤器插入到路由器过滤器之前；WAF 不可用时默认阻止请求。
   - B) WAF 在监听器处先运行；WAF 不可用时默认放行请求。
   - C) 两者并行运行；WAF 只记录决策。

<details>
<summary>显示答案</summary>

**答案：A) 你的 `ext_authz` 过滤器先运行，因为服务会将 WAF 过滤器插入到路由器过滤器之前；WAF 不可用时默认阻止请求。**

**解释**：WAF 过滤器位于每个 `HttpConnectionManager` 链的末尾，在你自己的 HTTP 过滤器之后。`waf.fail_open.enabled` 默认为 `false`；将其设为 `true` 后，请求可以在未经检查的情况下通过。由普通 `tcp_proxy` 处理的流量完全不会经过检查。

</details>

9. 你更新了一个代理的配置文件，而该代理负责处理 HTTP/2 API 和长连接 WebSocket。文档对变更期间的连接有何说明？
   - A) 所有连接都会立即关闭。
   - B) Envoy 会热重启，旧进程会固定排空 60 秒；HTTP/1.1 会收到 `Connection: close`，HTTP/2 会收到 `GOAWAY`，但 TCP 和 WebSocket 连接不会被主动关闭，需要依靠客户端重新建立连接。
   - C) 可以通过 Envoy CLI 标志配置排空时长。

<details>
<summary>显示答案</summary>

**答案：B) Envoy 会热重启，旧进程会固定排空 60 秒；HTTP/1.1 会收到 `Connection: close`，HTTP/2 会收到 `GOAWAY`，但 TCP 和 WebSocket 连接不会被主动关闭，需要依靠客户端重新建立连接。**

**解释**：排空时长是固定的，无法设置 CLI 标志。如果在排空期间再次更新，最旧的进程会立即终止，因此两次配置更新之间至少要间隔 60 秒。仅更新归档不会导致 Envoy 重启。文档所述的 60 秒适用于你发起的配置更新，不适用于 AWS 应用的补丁。

</details>

10. Envoy Gateway（你的 xDS 控制平面）无法访问，持续了十分钟。根据本章引用的资料，正在运行的代理会怎样？
   - A) 在控制平面恢复之前，它们会关闭所有监听器。
   - B) ELB for Envoy 会将它们切换到 AWS 提供的控制平面。
   - C) 遵循 Envoy 的标准行为：在连接重新建立之前，代理会保留最后收到的已知配置。

<details>
<summary>显示答案</summary>

**答案：C) 遵循 Envoy 的标准行为：在连接重新建立之前，代理会保留最后收到的已知配置。**

**解释**：这一点来自 Envoy xDS 协议文档，而不是 AWS 页面。本章还给出了一项明确标注的推论：新启动的 Envoy 进程在连接到 xDS 之前只有引导配置，因此控制平面的可用性属于数据平面可用性的一部分。AWS 不提供控制平面。

</details>

11. 一个团队将 ALB 告警“`TargetResponseTime` 平均值高于 0.5”照搬到代理的 `UpstreamResponseTime` 上。这样做有什么问题？
   - A) 没有问题；这两个指标完全相同。
   - B) `UpstreamResponseTime` 的单位是毫秒，而 `TargetResponseTime` 的单位是秒，因此阈值应为 500，而不是 0.5。
   - C) `UpstreamResponseTime` 只能通过访问日志获取。

<details>
<summary>显示答案</summary>

**答案：B) `UpstreamResponseTime` 的单位是毫秒，而 `TargetResponseTime` 的单位是秒，因此阈值应为 500，而不是 0.5。**

**解释**：代理指标页面特别指出了这一区别，还说明不存在 `HTTPCode_ELB_4XX_Count` 和 `HTTPCode_ELB_5XX_Count`；应改用 `HTTPCode_Downstream_*` 总数。只有在请求流动时才会发布指标。

</details>

12. 代理的流量保持不变，但你为每个请求都添加了一个 `ext_authz` 调用。根据定价页面，哪个 LCU 维度最可能增长？
   - A) 计算，因为自定义过滤器、外部授权和 Wasm 会增加每个请求所需的 vCPU。
   - B) 流，因为每次授权调用都会形成一个新的客户端流。
   - C) 都不会；扩展只会通过授权服务的 EC2 费用计费。

<details>
<summary>显示答案</summary>

**答案：A) 计算，因为自定义过滤器、外部授权和 Wasm 会增加每个请求所需的 vCPU。**

**解释**：ELB for Envoy 每分钟按已处理字节数、流、计算（每个 LCU 为 0.05 vCPU）和内存（每个 LCU 为 0.1 GiB）衡量 LCU；你需要支付数值最高的维度费用以及每小时费用。定价页面指出，外部授权可能使计算成为最高维度。授权服务自身的计算资源也会单独计费。

</details>

13. 首尔的一个平台团队想在 `ap-northeast-2` 的 EKS 集群旁运行 ELB for Envoy。GA 公告对此有何说明？
   - A) 首尔是 14 个 GA 区域之一。
   - B) 亚太地区（首尔）不在 14 个 GA 区域之列；列出的亚太区域包括东京、香港和新加坡。
   - C) 该产品是全球性的，没有区域之分。

<details>
<summary>显示答案</summary>

**答案：B) 亚太地区（首尔）不在 14 个 GA 区域之列；列出的亚太区域包括东京、香港和新加坡。**

**解释**：What's New 帖子列出了 14 个区域，其中不包括首尔。代理运行在其所在区域的单个 VPC 子网中，并直接将流量发送到 Pod IP，因此首尔集群目前无法在同一区域使用该服务。规划之前请重新核对区域列表。

</details>

14. 在桌面演练中，`ext_authz` 服务还会检查调用方的源 IP 是否在合作伙伴允许列表中。为什么这会成为迁移到 ELB for Envoy 的阻碍项？
   - A) `ext_authz` 无法读取 ELB for Envoy 上的标头。
   - B) 控制器的迁移指南指出，后端在 `X-Forwarded-For` 和 `X-Envoy-External-Address` 中看到的是 AWS 所有的地址，而非客户端地址，因此 IP 允许列表将无法匹配真实调用方。
   - C) 合作伙伴允许列表需要 AWS PrivateLink，而 ELB for Envoy 会取代它。

<details>
<summary>显示答案</summary>

**答案：B) 控制器的迁移指南指出，后端在 `X-Forwarded-For` 和 `X-Envoy-External-Address` 中看到的是 AWS 所有的地址，而非客户端地址，因此 IP 允许列表将无法匹配真实调用方。**

**解释**：迁移之前，基于客户端 IP 的逻辑必须改用代理能够保留的信息（例如令牌声明），或者移到更前面的层。该指南还将静态 IP 地址、PrivateLink 和 Global Accelerator 列为目前尚不支持的功能；对于会将负载均衡器地址加入允许列表的合作伙伴而言，这一点也很重要。

</details>

完成要求：使用本章的某个部分解释每个答案；使用任何数字时，请标明其为**来源于所引页面**或**演算场景，并非测量值**。
