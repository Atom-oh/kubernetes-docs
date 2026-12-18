# 08. Envoy 弹性负载均衡：托管式 Envoy 数据平面

> **最后更新**：2026 年 12 月 15 日
> **实验边界**：仅为桌面演练。你将在纸上编写迁移决策记录；本章不会创建代理、负载均衡器、CloudFront 分配、安全组、IAM 角色或 Kubernetes 对象，也不会向任何系统发送流量。以下 YAML 仅供阅读，不要应用。
> **验证状态**：已于 2026 年 12 月 15 日阅读 AWS 2026 年 11 月 25 日的 What's New 公告、*ELB for Envoy 用户指南*（产品介绍、代理工作方式、代理如何运行 Envoy、配置限制、AWS WAF、指标、日志、加密、配额、查看代理指标、使用 ACM 证书配置 TLS、在 Kubernetes 中使用 ELB for Envoy、Kubernetes 概述和入门指南）、Elastic Load Balancing 常见问题与定价页面、CloudFront VPC 源站页面、AWS 所有的 `elb-envoy-remote-infra-provider` v1.0.0 文档和 CRD 参考、Envoy Gateway v1.10.0 API 类型、Network Load Balancer CloudWatch 指标页面，以及 Envoy xDS 协议、运行状况检查、命令行、Wasm、集群统计信息和 HTTP 连接管理器统计信息页面。**未验证**：ELB for Envoy 代理能否作为 CloudFront VPC 源站（CloudFront 页面仅列出 ALB、NLB 和 EC2 实例，因此本章将其视为不支持）；AWS 应用补丁时每个节点会排空多久（文档只说明你自己的配置更新会排空 60 秒）；现有代理如何迁移到较新的 Envoy 次要版本；目标组如何用作代理目标；以及这与 AWS App Mesh 终止支持有何关系。没有部署任何内容，也没有进行测量。

读完本章后，你应该能够说明 Envoy 作为 Elastic Load Balancing（ELB）for Envoy 代理运行时，AWS 负责运营什么、你仍然负责什么；配置如何到达代理；它与 ALB、NLB、GWLB、VPC Lattice、自行管理的 Envoy Gateway 和 Istio ingress gateway 的定位关系；Envoy Gateway 安装如何将其数据平面迁移到该服务；以及哪些事实会使迁移在当前成为**不可行**。

本章不会重新讲解 Gateway API 对象（参见 [Kubernetes Gateway API](./04-gateway-api.md)）或 AWS Load Balancer Controller（参见 [AWS Load Balancer Controller](./03-aws-lb-controller.md)）。课程的边缘流量路径（CloudFront → VPC 源站 → 内部 ALB 或 NLB）见[专家练习册 08](./expert/08-cdn-edge-delivery.md#edge-origin-path)，边缘 WAF 设计见[专家练习册 09](./expert/09-edge-security-waf-ddos.md)和[WAF、边缘与 API 安全](../security/14-waf-edge-api-security.md)。云中的 L4 和 L7 负载均衡位置总结在[网络基础知识第 4 部分](../basics/06-network-fundamentals-part4.md)。关于 L4 负载均衡器内部机制（[专家练习册 10](./expert/10-l3-l4-switching-load-balancing.md)）和 WAF 规则编写（[专家练习册 11](./expert/11-waf-rule-engineering.md)）的相关章节会深入介绍这些层面。

**准备情况**：需要文本编辑器以及 AWS 和 Envoy Gateway 文档。无需 AWS 账户。自行构建会产生 ELB for Envoy 按小时计费和负载均衡器容量单位（LCU）费用、目标和控制平面的 EC2 或 EKS 费用、数据传输费用以及 CloudWatch 费用；**这些成本和资源清理均由学习者自行承担**。GA 阶段尚未在亚太地区（首尔）推出（第 11 节）。

## 1. 带着问题阅读

本章中的数字和行为来自第一列所列页面。阅读时，请回答最后一列中的问题。

| 阅读材料 | 重要性 | 用自己的话回答 |
|---|---|---|
| [什么是 ELB for Envoy？](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)，[What's New：正式推出](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) | 范围和责任划分 | 用户指南将哪三项列为你的责任，将哪四项列为服务的责任？ |
| [代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)，[Envoy 配置](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) | 配置交付 | 接受哪些 bootstrap 字段？如果配置通过 API 检查，但未通过 `envoy --mode validate`，会发生什么？ |
| [配置限制和不支持的功能](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) | 扩展兼容性 | 迁移前必须移除哪些 Envoy 功能？唯一接受的 Wasm 运行时是什么？ |
| [代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)，[使用 VPC 源站限制访问](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) | 网络部署位置 | 代理能否设为 `internal`？它是否在 CloudFront VPC 源站可指向的资源列表中？ |
| [Kubernetes 概述](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)，[控制器迁移指南](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md) | EKS 路径 | 为什么迁移要并行进行，而不是切换现有的 Envoy Gateway 安装？ |
| [代理指标](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html)，[代理日志](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html) | 证据 | 哪个 ALB 指标没有同名对应项？`UpstreamResponseTime` 以什么单位报告？ |
| [ELB 定价：ELB for Envoy](https://aws.amazon.com/elasticloadbalancing/pricing/)，[配额](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html) | 成本和限制 | 添加 Wasm 或外部授权后，哪个 LCU 维度会增加？ |

阅读之后，为一个 Gateway 画出请求路径，并在每个方框上标明负责人：AWS、平台团队或应用团队。第 4 节提供了答案供你对照。

## 2. 为什么选择托管式 Envoy

自行将 Envoy 作为 Kubernetes ingress 运行的团队（使用 Envoy Gateway、Contour、Istio ingress gateway 或纯 Envoy）需要承担四类与路由无关的工作：

| 工作 | 对自行管理的集群意味着什么 |
|---|---|
| **补丁节奏** | 每个 Envoy 安全版本都必须滚动更新到每个代理，底层操作系统或节点映像也必须更新。仓库中的 [Istio 概述](../service-mesh/istio/README.md)展示了这种模式：一份 Istio 安全公告涵盖了一批 Envoy 漏洞，而修复办法是安排升级 |
| **CVE 暴露窗口** | 从漏洞披露到你完成部署之间，边缘代理运行的都是已知存在漏洞的二进制文件 |
| **扩缩容** | 副本数、HPA、PodDisruptionBudgets、跨可用区的节点容量，以及前置的 NLB |
| **影响范围** | 与工作负载共用节点的代理也共用它们的内核；代理中的零日漏洞会成为节点级问题 |

通常的替代方案是 ALB，由 AWS 运营并打补丁。代价是失去 Envoy 的可编程性：ALB 会评估自身的规则和操作，但你不能向其中加载 Lua 脚本、Wasm 过滤器或外部处理服务。

ELB for Envoy 的定位介于两者之间。AWS 将其描述为：每个负载均衡器都在采用 Nitro 硬件隔离的**专用 EC2 实例**上运行开源 Envoy，因此“Envoy 中的零日漏洞会被限制在你的负载均衡器内”；同时，你可以**带上现有的 Envoy 配置、扩展和控制平面**（[What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)）。产品页面补充说，它采用“与 Application Load Balancer 相同的单租户架构”，并且默认启用 VPC 加密（[产品页面](https://aws.amazon.com/elasticloadbalancing/elbproxy/)）。用户指南的表述更谨慎，值得保留：对于“大多数标准负载均衡需求”，ALB 和 NLB“是正确的选择”；ELB for Envoy 面向需要以托管服务形式使用 Envoy 全部功能的客户（[产品介绍](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)）。

## 3. 交给服务的内容

**代理**是你创建的资源。它是客户端的单一联系点，并使用你的配置运行 Envoy。创建时，你需要提供以下内容（[产品介绍](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)）：

| 输入 | 用户指南中的说明 |
|---|---|
| 配置文件 | 你的 Envoy **bootstrap YAML**（`configurationFile`） |
| 配置归档（可选） | 一个 ZIP 文件，其中包含 bootstrap 引用的文件；这些文件会解压到 Envoy 所见的文件系统根目录。归档中的根目录 `envoy.yaml` 会被忽略 |
| 代理版本 | Envoy 主版本.次要版本（`proxyVersion`）。发布时只接受 `1.40`；AWS 会在此版本内应用补丁版本和操作系统更新 |
| 代理角色 | 代理用于发布日志和调用 AWS 服务的 IAM 角色（例如通过 `aws_lambda` 过滤器调用 Lambda） |
| 子网 | 至少两个，且位于同一 VPC 的不同可用区 |
| 安全组 | 至少一个 |
| IP 寻址 | IPv4 和 IPv6 分别设置（第 5 节） |

随后，配置会通过以下三种方式之一到达 Envoy，且都运行在同一组代理上（[代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)）：

1. **静态 bootstrap**，通过控制台、AWS CLI（`aws elb-proxy`）或 CloudFormation（`AWS::ElasticLoadBalancingProxy::Proxy`）提供。要更改配置，请更新代理。
2. **你自己的 xDS 控制平面**。Bootstrap 在 `static_resources` 中声明控制平面集群，并将 `dynamic_resources`（LDS、CDS 或 ADS）指向它。“你需要运行自己的 xDS 控制平面；ELB for Envoy 不提供控制平面”（[Envoy 配置](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html)）。
3. **Amazon EKS 上的 Envoy Gateway**，由远程基础设施提供程序创建代理，Envoy Gateway 提供 xDS（第 8 节）。

Bootstrap 有严格限制。只接受以下顶层字段，其他任何字段都会导致调用失败：`static_resources`、`dynamic_resources`、`hds_config`、`stats_sinks`、`stats_config`、`admin`、`application_log_config`、`cluster_manager` 和 `node.cluster`（不接受其他 `node` 字段）。Envoy 命令行由服务管理：它会将 `--service-node` 设为实例 ID，将 `--service-cluster` 设为代理名称（除非设置了 `node.cluster`），将 `--service-zone` 设为可用区，并设置排空计时器和日志级别；**你不能设置 Envoy CLI 标志**（[代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)）。

验证分为**两个阶段**。`CreateProxy` 和 `UpdateProxyConfiguration` 会根据所选版本的 Schema 同步检查 YAML（未知字段、`typed_config` 类型、proto 约束），如果失败，会返回标明字段的 `ValidationException`。在启动或重启 Envoy 之前，服务还会对完整配置运行 `envoy --mode validate`；未通过此阶段的配置不会应用，更新时，**先前的配置会继续处理流量**。第二阶段还包括 Envoy 启动时执行的检查，例如检查被引用的文件是否存在：如果 bootstrap 指向配置归档中缺少的文件，API 调用会成功，但此阶段会失败（[代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)）。Schema 接受配置，并不能证明扩展已编译进服务使用的 Envoy 构建版本；如果缺少扩展，会在第二阶段失败（[限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)）。

**使用 ACM 配置 TLS**。你需要在控制台中或通过 `aws elb-proxy associate-certificate` 将 ACM 证书（同一账户和区域）关联到代理，而不是通过 CloudFormation 操作，然后等待 `aws elb-proxy list-certificate-associations` 显示其状态为 `active`。监听器的 `DownstreamTlsContext` 随后会在 `common_tls_context.tls_certificate_sds_secret_configs` 中通过 ARN 指定证书，且不设置 `sds_config`；代理会在运行时提供证书，因此配置中不会保存私钥（[使用 ACM 证书终止 TLS](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)）。

### 示例：迁移前对 bootstrap 分类

边缘 Envoy 的自行管理 bootstrap 包含以下五项。请根据上述页面逐项标记。

| 现有 bootstrap 中的项目 | 结论 | 原因 |
|---|---|---|
| 包含 `xds_cluster` 的 `static_resources` 和 `dynamic_resources.ads_config` | 保留 | 两个字段都被接受；支持 xDS，且不限制更新类型 |
| `node.id: edge-1` | 移除 | 只接受 `node.cluster`；服务会将节点 ID 设为实例 ID |
| HTTP 连接管理器上的 `envoy.access_loggers.file` | 替换 | 文件、stderr 和 stdout 日志记录器都会被拒绝，即使通过 xDS 下发也一样；请使用 OpenTelemetry、HTTP 或 TCP gRPC，或 Fluentd 日志记录器 |
| 容器参数中的 `--concurrency 4` | 删除 | CLI 标志由服务管理 |
| 使用 `vm_config.runtime: envoy.wasm.runtime.wamr` 的 Wasm 过滤器 | 更改 | 只接受 V8（`envoy.wasm.runtime.v8`）；运行时为空时默认使用 V8 |

## 4. 责任划分和请求路径

<a id="responsibility-split"></a>

| 事项 | AWS | 你 | 来源 |
|---|---|---|---|
| 代理计算和集群 | 在“ELB for Envoy 账户内”运行并运营采用 Nitro 隔离的专用 EC2 实例集群 | 无需规划容量；无需管理副本或 HPA | [在 Kubernetes 中使用 ELB for Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html)，[What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) |
| 扩缩容和可用性 | 测量负载、扩缩容，并跨至少两个可用区运行 | 选择子网；确保子网中有空闲 IP 地址 | [产品介绍](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)，[代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| 操作系统补丁 | 应用常规操作系统补丁 | 无 | [产品介绍](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html) |
| Envoy 补丁和 CVE | 监控 CVE，并在你所选的次要版本内应用 Envoy 补丁版本；验证新的开源版本；在可用区之间滚动更新，并在流量性能下降时自动回滚（常见问题） | 选择次要版本；当 AWS Health Dashboard 警告版本即将终止支持时规划升级 | [代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)，[常见问题](https://aws.amazon.com/elasticloadbalancing/faqs/)，[产品页面](https://aws.amazon.com/elasticloadbalancing/elbproxy/) |
| 版本生命周期 | 每个 Envoy 版本在服务中支持两年（常见问题将其与上游的一年支持周期作比较） | 在终止支持前迁移 | [常见问题](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| Envoy 配置 | 分两个阶段进行验证；注入具有 JA3/JA4 的 TLS 检查器、运行状况和管理扩展，以及（如果关联了 Web ACL）AWS WAF 过滤器 | 配置正确性、性能调优、调试和可见性工具 | [产品介绍](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)，[代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| 控制平面 | 不提供 | 你的 xDS 服务器（例如 Envoy Gateway）：其可用性、证书和升级 | [Envoy 配置](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) |
| 扩展及其服务 | 运行 Envoy 构建版本 | Lua 脚本、Wasm 模块、`ext_proc` 和 `ext_authz` 服务及其容量 | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 网络 | 在你的子网中放置数据平面 ENI | 子网、安全组、到目标的路由、代理角色、ACM 证书、Web ACL、可选 KMS 密钥 | [代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)，[加密](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html) |

请注意责任归属。用户指南的责任清单写明“应用常规操作系统补丁”和“验证新的开源 Envoy 版本”；自动应用 **Envoy** CVE 补丁的说法来自 What's New 公告、常见问题，以及“在一个版本内应用补丁版本”的说明。请将常见问题中承诺的回滚视为需要在自己的变更记录中验证的服务行为，而不是替代你自己的金丝雀发布。

<a id="request-path"></a>

下图对比了课程中已经验证的自行管理 Envoy Gateway 边缘路径，以及 ELB for Envoy 当前支持的路径。虚线表示第 5 节讨论的缺口。

```mermaid
flowchart LR
  subgraph today["Today: self-managed Envoy Gateway (course edge pattern)"]
    CF1["CloudFront"] --> VO1["VPC origin"] --> NLB1["internal NLB<br/>security group attached"] --> EP1["Envoy proxy pods<br/>you patch and scale"] --> BP1["Backend pods"]
  end
  subgraph managed["ELB for Envoy: VPC-internal clients"]
    CL2["Clients in the VPC<br/>or connected networks"] --> PX2["internal proxy ENIs<br/>your subnets, your SGs"]
    PX2 -->|"pod IPs from EDS"| BP2["Backend pods"]
    PX2 -->|"xDS, mTLS, TCP 18000"| EG2["Envoy Gateway pod<br/>plus provider sidecar"]
    EG2 -->|"ELB for Envoy and EC2 APIs"| API2["ELB for Envoy API"]
  end
  CF2["CloudFront"] -.->|"not a documented VPC origin type"| PX2
```

从左到右阅读托管路径：客户端解析代理的 DNS 名称；流量进入你子网中的数据平面 ENI，并受安全组和可选 Web ACL 约束；Envoy 运行你的配置，然后连接到目标（[代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)）。使用 Envoy Gateway 时，代理通过 TCP 18000 使用双向 TLS 从 Envoy Gateway Pod IP 获取配置，通过 TCP 18002 下载 Wasm 模块，并将流量**直接发送到 Pod IP**；这要求 Pod IP 能在 VPC 中路由，例如使用 Amazon VPC CNI（[控制器：工作原理](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)）。

## 5. 网络部署位置：方案、安全组和 CloudFront 缺口

<a id="edge-gap"></a>

**方案**。每个代理都分别设置 IPv4 和 IPv6，每种设置可为 `off`、`internal` 或 `internet-facing`。两者不能同时为 `off`，并且不能在两种地址族中混用 `internal` 和 `internet-facing`。此设置**不可变**：要更改设置，必须创建具有新 DNS 名称的新代理。内部代理的主机名以 `internal-<dnsName>` 开头；内部 IPv4 地址来自子网的主 CIDR（[代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)）。因此，可以使用仅限 VPC 内部的方案，这也是本课程的要求。

**安全组**。至少需要一个安全组，且必须位于代理的 VPC 中，用于控制哪些流量可以到达代理，以及代理可以发送哪些流量。用户指南中的 IPv6 示例提到，面向互联网的代理可以使用 `::/0` 作为来源；本课程不使用面向互联网的代理，因此入站来源只能是私有 CIDR、前缀列表或安全组引用。Envoy Gateway 控制器还有一个容易踩的坑：在它管理前端安全组时，**未设置 `ingressCidrs` 会默认使用 `0.0.0.0/0`（启用 IPv6 时还包括 `::/0`），这意味着内部代理允许 VPC 或连接网络中的任何人访问**（[控制器：安全组](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md)）。务必将 `ingressCidrs` 设为客户端网段，或自行提供安全组。`ingressPrefixLists` 会在 CIDR 之外添加托管前缀列表作为来源；如果未设置 `ingressCidrs`，它不会取代 `0.0.0.0/0` 默认值。控制器会使前端安全组的入站规则与监听器及这些来源完全保持同步，并且**会在下一次协调时移除任何手动添加的规则**，因此额外端口（例如 Prometheus 使用的 `19001`）需要使用你自己的安全组。

**连接跟踪**。需要安全组连接跟踪的流量受固定超时限制，Envoy 设置无法延长这些超时：已建立 TCP 连接空闲 4,000 秒；单次 UDP 请求-响应流为 30 秒；UDP 流为 60 秒。

**客户端地址**。控制器迁移指南说明，后端在 `X-Forwarded-For` 和 `X-Envoy-External-Address` 中看到的是 **AWS 所有的地址**，而不是客户端地址。任何依赖客户端 IP 的授权、速率限制或审计逻辑，都必须在迁移前重新设计。

**尚未提供的地址和集成**。同一指南列出**不支持静态 IP 地址（例如 Elastic IP）、AWS PrivateLink 端点服务和 AWS Global Accelerator 端点**，并建议依赖这些功能的 NLB 用户暂时不要迁移（[迁移指南](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#nlb-features-that-arent-supported-yet)）。

**CloudFront 缺口**。课程中唯一的公共入口是通过 VPC 源站连接到内部负载均衡器的 CloudFront。CloudFront 页面列出的 VPC 源站包括 **Application Load Balancer、Network Load Balancer 和 EC2 实例**，并明确排除 Gateway Load Balancer（[VPC 源站](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)）。ELB for Envoy 不在此列表中，本章阅读的 ELB for Envoy 页面也没有提及 CloudFront。因此：

- **不要**将 ELB for Envoy 代理设为 `internet-facing`，再把 CloudFront 放在它前面。这样会违反课程中“只有 CloudFront 是公共入口”的规则，并让源站可以被互联网直接访问（[专家练习册 09，源站隐藏](./expert/09-edge-security-waf-ddos.md)）。
- 在代理前面串联内部 ALB 或 NLB（例如使用指向代理 ENI 的 IP 目标）**没有文档说明**。服务会扩缩代理并管理其地址，因此这类目标可能会过期。应将其视为未经验证的方案，并排除在本章范围之外。
- 对于边缘流量，目前受支持的设计仍然是 CloudFront → VPC 源站 → 内部 ALB 或 NLB，Envoy 数据平面可以自行管理并置于其后，也可以不使用。ELB for Envoy 适用于 **VPC 内部**流量：内部 API、VPC 连接网络之间的东西向入口，以及客户端通过私有方式访问的平台 ingress。

每次设计审查前都要重新检查 VPC 源站页面；只有 AWS 提供相关文档后，结论才会改变。

## 6. 可扩展性：哪些功能可以沿用，哪些不行

| 功能 | 在 ELB for Envoy 上的状态 | 来源 |
|---|---|---|
| Lua（`envoy.filters.http.lua`、Lua 集群指定器、Lua 字符串匹配器） | 支持，但标准库受限：无法使用 `io`、`debug`、`package`、`ffi`、`jit`；无法使用 `load`、`require`、`collectgarbage` 等；`os` 仅限 `clock`、`date`、`difftime`、`time`；仅支持源文本，不支持字节码 | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| WebAssembly | 仅支持 V8 运行时，用于过滤器、访问日志记录器、bootstrap 扩展和统计信息接收器 | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 外部处理（`ext_proc`） | 列为受支持的自定义功能 | [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)，[常见问题](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| 外部授权（`ext_authz`） | 不在不支持列表中；定价页面将“外部授权”列为计算密集型配置，Envoy Gateway 控制器也会为 `SecurityPolicy` 的 `ext_authz` 服务开放节点安全组规则。请在 `envoy --mode validate` 阶段针对每种配置进行验证 | [定价](https://aws.amazon.com/elasticloadbalancing/pricing/)，[控制器：工作原理](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md) |
| 调用 Lambda（`envoy.filters.http.aws_lambda`） | 有文档说明；使用代理角色签名 | [调用 Lambda](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html) |
| 动态模块（`envoy.*.dynamic_modules`） | **不支持** | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 文件、stderr、stdout 访问日志记录器和 `admin.access_log_path` | **拒绝**，包括通过 xDS 下发的情况；携带这些设置的更新不会应用 | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 网络命名空间字段、Envoy CLI 标志 | **不支持** | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Admin 接口 | 不公开；如果启用，只能使用服务文档说明的访问控制、路径和方法 | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 全局速率限制（Envoy Gateway） | **不支持**远程提供程序；使用 `type: Local`（按每个代理实例分别计数） | [控制器：兼容性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |

**上游和目标**。没有类似 ALB 的目标组或目标类型供你选择：上游是配置中的 Envoy 集群，或通过 xDS 提供的 Envoy 集群。架构章节将 EKS Pod、EC2 实例“或目标组”列为目标示例；阅读过的页面没有说明如何引用目标组，因此这里不作介绍。目标运行状况检查由 Envoy 自己负责（对集群执行主动检查、异常值检测，或通过接受的 `hds_config` 字段使用运行状况发现服务），并由你进行配置（[Envoy 运行状况检查](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)）。

**AWS WAF**。可选功能，需使用你自己的区域 Web ACL。服务会在每个 `HttpConnectionManager` 的路由器过滤器之前立即插入 WAF 过滤器，因此它会在你自己的 HTTP 过滤器运行**之后**检查请求；它会发送请求头和最多前 64 KB 的请求体（AWS WAF 实际检查的请求体大小仍受保护包的请求体检查限制控制，默认 16 KB，可按 [AWS WAF 开发人员指南](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-setting-body-inspection-limit.html)配置为最多 64 KB）；经过其他网络过滤器（例如纯 `tcp_proxy`）的流量不会被检查；HTTP/3 不能使用 JA3/JA4 指纹；并且**默认情况下，AWS WAF 不可用时会阻止请求**（`waf.fail_open.enabled` 为 `false`）（[AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)）。过滤器顺序很重要：对于自定义 `ext_authz`，你的授权过滤器会先于 WAF 看到请求。

## 7. 决策矩阵

<a id="decision-matrix"></a>

ALB、NLB、GWLB、VPC Lattice 和 Istio 对应的单元格保持定性描述，并指向课程中的相关页面；ELB for Envoy 列的信息来自第 3 至第 6 节和第 11 节。

| 选项 | 层 | 可扩展性 | 控制平面 | 谁为数据平面打补丁 | 成本模型 | Kubernetes 集成 | 是否可置于 CloudFront VPC 源站之后 |
|---|---|---|---|---|---|---|---|
| **ALB** | L7 HTTP/HTTPS | 监听器规则和操作、内置身份验证；不支持自定义过滤器 | AWS（ELB API） | AWS | 按小时计费加 LCU（[定价](https://aws.amazon.com/elasticloadbalancing/pricing/)） | 通过 [AWS Load Balancer Controller](./03-aws-lb-controller.md) 支持 Ingress 和 Gateway API | 可以 |
| **NLB** | L4 TCP/UDP/TLS | L7 层不提供 | AWS | AWS | 按小时计费加 NLCU（Network Load Balancer Capacity Unit） | 通过控制器使用 `Service` 类型 `LoadBalancer`（[内部 NLB](./03-aws-lb-controller.md)） | 可以，需附加安全组 |
| **GWLB** | 将流量引导至第三方虚拟设备（[常见问题](https://aws.amazon.com/elasticloadbalancing/faqs/)） | 取决于设备的功能 | AWS 和设备供应商 | AWS（负载均衡器）；你或供应商（设备） | 按小时计费加 GLCU（Gateway Load Balancer Capacity Unit），端点另行计费 | 不是 ingress 控制器目标 | 不可以（明确排除） |
| **ELB for Envoy** | L4 和 L7，取决于你定义的 Envoy 监听器 | Lua（受限）、Wasm（V8）、`ext_proc`、`ext_authz`（需针对构建版本验证）；不支持动态模块、文件日志记录器或 CLI 标志 | **由你管理**：静态 bootstrap 或你自己的 xDS 服务器 | AWS：在你所选的次要版本内应用操作系统和 Envoy 补丁版本 | 按小时计费，加上按处理字节数、流量、计算和内存计量的 LCU | Envoy Gateway 远程基础设施提供程序（`v1alpha1`） | **无文档说明**（第 5 节） |
| **自行管理的 Envoy Gateway** | L4 和 L7 | 提供 Envoy Gateway 的完整功能集，包括全局速率限制和文件访问日志 | 集群中的 Envoy Gateway | **由你负责**（Envoy Gateway 和 Envoy 版本、节点操作系统） | 节点计算资源，加前置 NLB 或 ALB 的费用 | 原生 Gateway API（[Gateway API](./04-gateway-api.md)） | 可以，通过前置 NLB |
| **Istio ingress gateway** | L4 和 L7 | `EnvoyFilter`、`WasmPlugin` 和 Istio 策略（[EnvoyFilter](../service-mesh/istio/advanced/03-envoy-filter.md)） | istiod | **由你负责**，通过 Istio 版本升级（[Istio 概述](../service-mesh/istio/README.md)） | 节点计算资源，加前置负载均衡器的费用 | Istio API 和 Gateway API | 可以，通过前置 NLB 或 ALB |
| **VPC Lattice** | 服务到服务的应用网络；支持 HTTP/HTTPS/gRPC 服务和单独的 TCP 资源访问 | 路由规则和 IAM 身份验证策略；不支持自定义过滤器 | AWS | AWS | 请求、数据和资源费用（参见 [VPC Lattice](./02-vpc-lattice.md)） | AWS Gateway API Controller | 不在 VPC 源站列表中；不是互联网入口 |

阅读方法：如果**不需要**自定义 Envoy 代码，ALB 或 NLB 仍然是默认选择，正如用户指南本身所说。如果需要 Envoy 扩展**并且**需要公共边缘入口，目前课程的模式仍是 CloudFront → VPC 源站 → 内部 NLB → 自行管理的 Envoy 数据平面，且补丁仍由你负责。对于主要希望减轻补丁和扩缩容负担、且每个扩展都能通过验证的**私有** Envoy 入口，ELB for Envoy 是最合适的选择。

## 8. EKS 路径：迁移 Envoy Gateway 数据平面

<a id="eks-migration"></a>

**哪些内容保留，哪些内容改变**。开源控制器 `elb-envoy-remote-infra-provider` 实现了 Envoy Gateway 的远程基础设施提供程序 API。它作为 sidecar 在 Envoy Gateway Pod 中运行，并通过 Unix 域套接字与 Envoy Gateway 通信。对于每个关联了 `ELBProxyConfiguration` 的 Gateway，它都会创建一个代理（在合并 Gateway 模式下，每个 GatewayClass 创建一个代理）、生成指回 Envoy Gateway xDS 服务器的 bootstrap、管理子网和安全组，并将代理 DNS 名称发布为 Gateway 地址。Envoy Gateway 继续转换你的 Gateway API 资源，并继续通过 xDS 推送路由（[Kubernetes 概述](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)）。**该集成仍处于早期开发阶段；API 版本为 `v1alpha1`。**

“无需重写 Gateway API 资源”这句话需要结合迁移指南中的详细说明来理解：

| 公告所暗示的内容 | 控制器迁移指南的说明 |
|---|---|
| “与 Envoy Gateway 并行”安装提供程序 | `infrastructure.type: Remote` 适用于**整个 Envoy Gateway 安装**。此安装管理的每个 Gateway 都会经过该提供程序；没有 `ELBProxyConfiguration` 的 Gateway 则**完全没有数据平面** |
| 无需重写 | HTTPRoute 和策略保持不变，但你需要为每个 Gateway **创建副本**（新名称、新 GatewayClass），并在迁移期间为每个路由**添加第二个 `parentRef`** |
| 迁移代理 | 代理拥有**新的 DNS 名称**；通过 DNS 权重进行切换和回滚，而不是原地迁移 |
| （未说明） | **不要原地切换现有安装**：旧 Envoy Service 会继续向集群内端口发送流量（例如监听器端口为 80 时使用 `10080`），而远程 Envoy 会监听监听器本身的端口，因此旧 Gateway 会停止处理流量，但状态仍显示为 `Programmed` |

常见问题中关于 Envoy Gateway 用户“安装 ELB for Envoy Extension Server……无需迁移”的说法，与用户指南中的控制器名称和并行迁移流程不一致；请根据用户指南和控制器文档进行规划。

**版本锁定**。控制器 v1.0.0 经测试适配 Envoy Gateway **v1.10**、Envoy **1.40**、Gateway API **v1.6.1** 和 Kubernetes **v1.34 至 v1.37**；它会使用其所构建适配的 Envoy Gateway 版本对应的 Envoy 版本创建每个代理，并且不会更改现有代理的版本。请同时升级 Envoy Gateway 和控制器（[控制器：兼容性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)）。课程中的 [Gateway API 章节](./04-gateway-api.md)示例固定使用 Envoy Gateway 1.9.2，因此迁移首先要将 Envoy Gateway 升级到控制器兼容性列表中的版本。

**同一组页面中的其他前提条件**：EKS 节点位于代理的 VPC 中；Pod IP 可在 VPC 中路由（VXLAN 等覆盖网络不符合要求）；远程安装中的 Envoy Gateway 必须**禁用自身的领导者选举**（sidecar 会自行选出领导者）；通过 IRSA 或 EKS Pod Identity 授予控制器 IAM 权限；安装所有标准频道 Gateway API CRD；对于内部代理，子网必须带有 `kubernetes.io/role/internal-elb` 标签；访问日志不能使用文件接收器。Envoy Gateway 默认将访问日志写入 `/dev/stdout`，而控制器会拒绝这种文件接收器（Gateway 会收到 `FailedDeployModel` 事件，且不会创建代理），因此新 GatewayClass 的 `EnvoyProxy` 必须使用 OpenTelemetry 或 ALS 接收器，或者设置 `telemetry.accessLog.disable: true`，如入门教程所示（[控制器：兼容性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)，[可观测性：文件接收器](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md#file-sinks)，[入门指南，第 3 步](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)）。

**远程安装的 Envoy Gateway 配置**（迁移指南第 1 步中的 Helm values `config.envoyGateway` 部分；字段名称已根据 Envoy Gateway v1.10.0 API 类型核对，其中 `infrastructure.type` 接受 `Host` 或 `Remote`，`remote.service` 是扩展服务）：

```yaml
# Envoy Gateway configuration for the SECOND, remote install (side by side)
gateway:
  controllerName: gateway.envoyproxy.io/elb-gatewayclass-controller   # must differ from the existing install
provider:
  type: Custom
  custom:
    resource:
      type: Kubernetes
      kubernetes:
        leaderElection:
          disable: true          # required: the provider sidecars elect the writer
    infrastructure:
      type: Remote
      remote:
        service:
          unix:
            path: /var/run/elb-envoy-remote-infra-provider/server.sock
```

在**新命名空间**（指南中为 `envoy-gateway-elb`）中安装第二个 Envoy Gateway，并使用 `--skip-crds`，因为现有安装已经拥有这些 CRD；然后将控制器 IAM 策略授予该命名空间中的 `envoy-gateway` ServiceAccount。接着创建新的 GatewayClass（指南中为 `elb-proxy-aws`），并设置 `spec.controllerName: gateway.envoyproxy.io/elb-gatewayclass-controller`。现有安装保留自己的控制器名称（Envoy Gateway 默认值为 `gateway.envoyproxy.io/gatewayclass-controller`），这样每个安装就只会管理自己的 GatewayClass（[迁移指南，第 1 步和第 2 步](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#step-1-install-a-second-envoy-gateway)）。

**符合课程规则的内部 `ELBProxyConfiguration`。官方示例将其设为** `internet-facing`，以便笔记本电脑能够访问；这里的示例设为内部代理，并使用私有地址范围替换控制器默认的开放式入站规则。此处的地址范围来自 [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) 地址空间中的 VPC CIDR。以下每个字段都在 CRD 参考中列出（[控制器：规范](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)）。

```yaml
apiVersion: gateway.elbproxy.aws/v1alpha1
kind: ELBProxyConfiguration
metadata:
  name: orders-gateway-elb
  namespace: orders                  # same namespace as the Gateway it targets
spec:
  targetRefs:
    - group: gateway.networking.k8s.io
      kind: Gateway
      name: orders-gateway-elb       # the NEW copy of the Gateway
  roleArn: arn:aws:iam::111122223333:role/orders-proxy-role   # treat any change as a replacement with a new address (sources differ, section 10)
  networkConfiguration:
    ipConfiguration:                 # immutable: changing it replaces the proxy and its DNS name
      ipAddressingConfiguration:
        ipv4Addressability: internal
        ipv6Addressability: "off"    # quote "off" so YAML does not read it as false
  ingressCidrs:
    - 10.0.0.0/16                    # VPC CIDR is the widest acceptable source; prefer the client subnets. Never leave unset: the default is 0.0.0.0/0
  attributes:
    # set at creation only: to change it, run aws wafv2 associate-web-acl on the proxy ARN first, then update this value
    - key: waf.web_acl_arn           # optional, regional web ACL in the same Region
      value: arn:aws:wafv2:us-east-1:111122223333:regional/webacl/orders-acl/EXAMPLE
```

除非你在 `networkConfiguration.vpcConfiguration.subnets` 中至少列出两个子网，否则子网将通过 `kubernetes.io/role/internal-elb` 标签自动发现。如果你列出自己的 `securityGroups`，控制器会忽略 `ingressCidrs`，也不会添加节点规则；此时你需要自行允许代理通过 TCP 18000（以及 Wasm 使用的 TCP 18002）访问 Envoy Gateway、访问后端 Pod 和镜像目标，以及访问 `ext_authz` 和 `ext_proc` 服务。即使使用控制器管理的安全组，节点规则也只适用于节点安全组：拥有自身安全组的 Pod（例如使用 Pod 安全组或 VPC CNI 自定义网络的 Pod）需要在 Envoy Gateway Pod 的安全组上开放 TCP 18000（和 18002），并在后端 Pod 的安全组上开放后端端口，来源设为后端安全组。缺少这些规则时，代理无法获取配置，或者向后端发送请求会失败，而且**集群中不会报告任何错误**（[控制器：安全组](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md#node-security-group-rules)）。

**之后更改 Web ACL**。服务不会通过属性更新更改 `waf.web_acl_arn`。要切换到另一个 Web ACL，请使用你自己的凭证运行 `aws wafv2 associate-web-acl --web-acl-arn <new-arn> --resource-arn <proxy-arn>`（或者运行 `disassociate-web-acl` 将其移除），然后将属性设置为新 ARN，或移除该条目，使规范与代理保持一致（[控制器：AWS 集成](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl)）。相比之下，`waf.fail_open.enabled` 可以随时更改。

**迁移期间的路由**。每个 HTTPRoute 都保留其规则，并像迁移指南所示的那样，将新 Gateway 添加为第二个父对象：

```yaml
spec:
  parentRefs:
    - name: orders-gateway           # existing in-cluster Envoy Gateway
    - name: orders-gateway-elb       # new Gateway on the remote install
```

**与 AWS Load Balancer Controller 的关系**。远程提供程序通过 ELB for Envoy 和 EC2 API 自行创建代理，而不是通过 [AWS Load Balancer Controller](./03-aws-lb-controller.md)。它还会创建“承载代理地址的 Kubernetes Service”，并将代理 DNS 名称写入该 Service 的负载均衡器状态，Envoy Gateway 正是通过这种方式获知 Gateway 地址（[控制器：工作原理](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)）。已阅读的页面没有说明该 Service 的类型，也没有说明 AWS Load Balancer Controller 如何处理它；请在同时运行两个控制器的非生产集群中检查是否存在冲突（尚未验证）。对于旧路径，AWS Load Balancer Controller 仍然相关：位于集群内 Envoy 前面的 NLB 通常由 Service 注解创建；你需要将它映射到 `ELBProxyConfiguration` 字段（方案对应 `ipAddressingConfiguration`，子网对应 `vpcConfiguration.subnets`，`loadBalancerSourceRanges` 对应 `ingressCidrs`），并在切换后将其移除。

## 9. 可观测性：每种信号能证明什么

| 信号 | 位置 | 能证明什么 | 不能证明什么 |
|---|---|---|---|
| CloudWatch 指标，命名空间 `AWS/ProxyELB`，维度 `LoadBalancer` = 代理 ARN（[查看代理指标](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html)） | 你的账户 | 请求量、下游和上游 HTTP 分类、上游连接和 TLS 错误、`UpstreamResponseTime` | 空闲期间的任何情况：只有在有请求流经时才会报告指标 |
| `HTTPCode_Downstream_*` 与 `HTTPCode_Upstream_*` | CloudWatch | 大致判断状态码来自代理还是目标 | 精确归属；分类计数相加后不等于 `RequestCount`，并且没有 1XX 计数 |
| Envoy 进程（应用程序）日志，日志组 `/aws/elb-proxy/<proxy-name>`，每个 ENI 一个日志流 | CloudWatch Logs，通过代理角色发布 | 每个代理接口的启动、配置和连接错误 | 每请求访问日志 |
| 访问日志 | 通过 OpenTelemetry、HTTP/TCP gRPC（ALS）或 Fluentd 日志记录器发送到你的收集器 | 每请求记录 | 如果代理无法访问收集器，则无法证明任何事情；缺少安全组规则会静默失败 |
| Envoy 统计信息 | 你配置的 `stats_sinks`（例如 OpenTelemetry），或通过你自己的安全组在端口 19001 上使用 Prometheus 拉取（控制器文档） | Envoy 自身的计数器 | 除非你建立相应路径，否则无法证明任何事情 |

[代理指标](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html)中有两个迁移陷阱：没有 `HTTPCode_ELB_4XX_Count` 或 `HTTPCode_ELB_5XX_Count`，而 `UpstreamResponseTime` 的单位是**毫秒**，ALB 的 `TargetResponseTime` 单位则是秒。将 ALB 告警原样复制并保留相同阈值，会产生 1,000 倍的误差。应用程序日志默认级别为 `warn`；应通过代理属性 `envoy.log_level` 或 `envoy.component_log_level` 提高日志级别，而不是使用 CLI 标志（[代理日志](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html)）。VPC 必须能够访问 CloudWatch Logs（在本课程的私有子网设计中，通过 VPC 端点访问）。

## 10. 故障模式和运维

<a id="failure-modes"></a>

| 事件 | 文档说明的行为 | 你的证据 | 来源 |
|---|---|---|---|
| 你更新配置文件 | Envoy 热重启：新进程接管监听器，旧进程排空**固定 60 秒**；HTTP/1.1 会收到 `Connection: close`，HTTP/2 会收到 `GOAWAY`。TCP 和 WebSocket 连接**不会**主动关闭；排空依赖客户端回收连接 | 变更记录、`HTTPCode_Downstream_5XX_Count`、客户端重新连接错误 | [代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| 在 60 秒内连续进行两次更新 | 最早的 Envoy 进程会立即终止，可能强制关闭其连接；更新间隔应至少达到排空时长 | 更新的时间戳 | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 你只更新归档 | 文件会在不重启的情况下就位；`watched_directory` 数据源会加载它们（证书轮换、基于文件的 xDS） | 未重启，新文件已提供服务 | [代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| 配置未通过 `envoy --mode validate` | 不会应用；旧配置会继续处理流量；状态可能变为 `action-required`，并显示 `InvalidCustomerConfigurationContents` | `aws elb-proxy get-proxy` 的 `status.reasons`、应用程序日志 | [代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| AWS 为 Envoy 或操作系统打补丁 | 跨可用区滚动更新，流量性能下降时自动回滚（常见问题）。**文档未说明打补丁时每个节点的排空时间**；不要假定适用 60 秒的数值 | AWS Health 通知、事件前后的错误率图表 | [常见问题](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| xDS 控制平面无法访问 | 标准 Envoy 行为：“Envoy 收到的最后一份已知配置会一直保留，直到连接重新建立。” | Envoy Gateway 可用性、应用程序日志中的 xDS 连接错误 | [Envoy xDS 协议](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol) |
| 代理扩缩容或重启时控制平面不可用 | **推断，AWS 文档未说明**：新的 Envoy 进程只会从 bootstrap 启动，因此在连接到 xDS 之前没有路由；应运行多个控制平面副本，并将其可用性视为数据平面可用性的一部分 | 依赖该行为之前，先在非生产环境中测试 | 根据 Envoy bootstrap 和 xDS 模型推断 |
| AWS WAF 无法访问 | 默认会阻止请求；设置 `waf.fail_open.enabled: true` 后，请求会未经检查直接通过 | 与 WAF 故障同时出现的下游错误激增（未说明 fail-closed 阻断时使用的状态码；被规则阻止的请求会得到 `403 Forbidden`） | [AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)，[控制器：AWS 集成](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md) |
| 子网地址耗尽、安全组被删除、KMS 密钥被禁用 | 状态变为 `action-required`，并显示类似 `InsufficientFreeAddressesInSubnet`、`InvalidSecurityGroupID.NotFound` 或 `CustomerKmsKeyInaccessible` 的原因；修复问题后状态会清除 | `status.reasons` | [代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| `BackendTrafficPolicy` 中仍保留全局速率限制 | Envoy Gateway 仍会将代理指向集群内的速率限制服务，而代理无法解析该服务。`failClosed: false`（默认值）时，请求会通过，**速率限制会静默地失效**；设为 `true` 时，受影响路由上的每个请求都会收到 **HTTP 500**，其他路由仍正常工作。控制器不会报告此问题 | 设为 `false` 时，没有可用信号（测试速率限制）；设为 `true` 时，只有受影响的路由出现 500 | [控制器：故障排查](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md#global-rate-limiting-doesnt-work)，[兼容性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |
| CRD 中的 `name`、`roleArn` 或 IP 配置发生变化 | 控制器 v1.0.0 文档和 CRD 参考说明，控制器会删除并重新创建代理，Gateway 会获得**新地址**。对于 `roleArn`，来源之间存在冲突：用户指南的 Kubernetes 概述称，创建后 CRD 会拒绝更改代理角色。应将任何更改都视为替换代理并获得新地址，并按切换进行规划 | Gateway 状态中的地址发生变化，或 `kubectl apply` 被拒绝 | [控制器：工作原理](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)，[API 参考](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)，[Kubernetes 概述](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html) |
| 仅在规范中更改 `waf.web_acl_arn` | 控制器会因 `attribute "waf.web_acl_arn" is read-only` 而停止；在规范再次与代理的 Web ACL 匹配之前，**不会应用代理的任何其他更改**（网络或 Envoy 配置）；控制器每秒约重试两次，每次重试都会调用 ELB for Envoy API | Gateway 上的 `FailedDeployModel` Warning 事件 | [控制器：AWS 集成](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl) |

**运行状况检查**分为两类。服务通过注入的管理扩展检查自己的节点，而这些扩展无法由你配置。目标运行状况取决于 Envoy 配置（或 Envoy Gateway 策略）的定义；如果没有配置主动检查，Envoy 只能通过 xDS 更新和异常值检测（如果启用）获知端点故障。

## 11. 区域、定价和配额

<a id="regions-pricing-quotas"></a>

**GA 时可用的区域（14 个**）：美国东部（弗吉尼亚北部）、美国东部（俄亥俄）、美国西部（俄勒冈）、欧洲（爱尔兰）、欧洲（法兰克福）、欧洲（斯德哥尔摩）、欧洲（西班牙）、亚太地区（悉尼）、亚太地区（香港）、亚太地区（东京）、亚太地区（新加坡）、亚太地区（孟买）、亚太地区（马来西亚）和亚太地区（泰国）（[What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)）。**亚太地区（首尔），`ap-northeast-2`，不在列表中**；截至 2026 年 12 月 15 日，AWS 区域可用性数据也显示，CloudFormation 资源 `AWS::ElasticLoadBalancingProxy::Proxy` 在 `ap-northeast-2` 中不可用。如今，位于首尔的 EKS 集群无法在同一区域使用该服务。

**定价模型**（[ELB 定价](https://aws.amazon.com/elasticloadbalancing/pricing/)）：每个代理按小时收费（不足一小时按一小时计费，从代理状态变为 `active` 开始，直到你请求删除），另外还要支付按**每分钟**计量的 LCU 费用；计费依据是四个维度中最高的一个：

| 维度 | 1 LCU |
|---|---|
| 处理的字节数 | 每小时 1 GB |
| 流量 | 每分钟 3,000 个流（已建立的 TCP 连接，或过去 60 秒内使用过的不同会话） |
| 计算 | 0.05 vCPU，按标准 vCPU 归一化 |
| 内存 | 0.1 GiB |

定价页面指出，自定义过滤器、外部授权和 Wasm 会消耗更多 vCPU/请求，因此计算维度可能成为最高维度。页面示例使用美国东部（俄亥俄）费率：**每小时 $0.0275**，每 LCU **$0.01**；请查看页面了解你所在区域的费率。

### 示例：`ext_authz` 过滤器对账单的影响

假设在美国东部（俄亥俄）有一个代理，添加授权功能之前，每小时处理 1.5 GB 数据，每分钟 2,400 个流，使用 0.08 vCPU 和 0.09 GiB；添加后，每个请求都会调用一次 `ext_authz`，vCPU 使用量变为 0.16（这是示例情景，不是实测数据）：

| | 字节数 | 流量 | 计算 | 内存 | 计费 LCU | 每小时总计 |
|---|---|---|---|---|---|---|
| 之前 | 1.5 | 0.8 | 1.6 | 0.9 | 1.6（计算） | $0.0275 + 1.6 × $0.01 = $0.0435 |
| 之后 | 1.5 | 0.8 | 3.2 | 0.9 | 3.2（计算） | $0.0275 + 3.2 × $0.01 = $0.0595 |

按 30 天（720 小时）计算，该代理的费用约为 $31.32，而不是 $42.84。重点在于计费维度，而不是金额：一旦扩展成为主要负载，每个请求的 CPU 消耗而非流量大小就会决定成本；`ext_authz` 服务自身的计算资源还要另行计费。

**配额**（[配额](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)）：

| 配额 | 默认值 | 可调整 |
|---|---|---|
| 每个账户每个区域的代理数 | 25 | 是 |
| 每个代理的可用区数 | 至少 2 个 | 否 |
| 配置文件大小 | 128 KB | 否 |
| 配置归档大小 | 压缩后 10 MB，解压后 50 MB | 否 |
| 配置归档条目数 | 50 | 否 |
| 每个代理的 ACM 证书数 | 25 | 是 |
| 每个 ACM 证书的代理数 | 100 | 否 |
| 每个 AWS WAF Web ACL 的代理数 | 100 | 是 |

使用 Envoy Gateway 提供程序时，每个未合并的 Gateway 都对应一个代理，因此，在多团队集群中，规划时要考虑每个区域 25 个代理的限制；合并 Gateway 模式则以每个 GatewayClass 共用一个代理作为交换。

## 12. 桌面演练：迁移决策记录

<a id="desk-exercise"></a>

**场景。**`us-east-1` 中的一个 EKS 团队运行自行管理的 Envoy Gateway，为 orders API 提供 ingress。自定义 gRPC `ext_authz` 服务会验证合作伙伴令牌，并检查调用方的源 IP 是否在合作伙伴允许列表中。服务仅供内部访问，位于 CloudFront 之后：CloudFront → VPC 源站 → 内部 NLB（由 AWS Load Balancer Controller 创建）→ Envoy Pod。访问日志写入 stdout，并由节点代理采集。一个 `BackendTrafficPolicy` 使用全局速率限制。平台团队希望停止为 Envoy 打补丁，并请你决定是否应迁移到 ELB for Envoy。

**编写一份决策记录**，包括以下部分：

1. **背景**：当前路径，以及团队希望停止做什么。
2. **准入/拒绝标准**：每项均为是/否问题，并注明回答问题的页面。
3. **验证证据**：在生产流量迁移之前，你会从何处收集哪些证据。
4. **回滚触发条件**：可测量的条件和采取的操作。
5. **决策和复查日期**。

### 示例答案（一种可接受的记录）

| # | 标准 | 结论 | 是否阻止 |
|---|---|---|---|
| 1 | 代理能否保持为内部代理，同时通过 VPC 源站置于 CloudFront 之后？ | 无文档说明：VPC 源站只列出 ALB、NLB 和 EC2（第 5 节） | **是**，会阻止边缘路径迁移 |
| 2 | 该区域是否提供此服务？ | `us-east-1` 属于 14 个 GA 区域之一 | 否 |
| 3 | 所有扩展是否都能通过两个验证阶段？ | `ext_authz` 不在不支持列表中，但构建版本可能未包含该扩展；必须在非生产代理上通过 `envoy --mode validate` 验证 | 验证前尚未确定 |
| 4 | 授权逻辑是否依赖客户端 IP？ | 是（合作伙伴允许列表）；后端在 `X-Forwarded-For` 中看到的是 AWS 所有的地址 | **是**，在允许列表改用令牌声明或移至边缘之前会阻止迁移 |
| 5 | 是否使用文件或 stdout 访问日志？ | 是；必须改用 OpenTelemetry 或 ALS 接收器，并确保到收集器的安全组路径畅通 | 更改后不阻止 |
| 6 | 是否使用全局速率限制？ | 是；必须改用 `type: Local`，并接受按实例计数 | 更改后不阻止 |
| 7 | Pod IP 是否可在 VPC 中路由？新安装是否禁用了 EG 领导者选举？ | 使用 VPC CNI，满足路由要求；第二个安装需要禁用领导者选举 | 否 |
| 8 | Envoy Gateway 版本是否在控制器兼容性列表中？ | 课程示例使用 1.9.2；控制器 v1.0.0 需要 v1.10 | 升级后不阻止 |
| 9 | NLB 是否使用静态 IP、PrivateLink 或 Global Accelerator？ | 否 | 否 |

**决策**：对于边缘路径，**不予准入**（标准 1 和 4）。对于由内部调用方使用的独立 VPC 内部 Gateway，可以**有条件地准入试点**，以收集以下证据。每季度或 AWS 宣布支持 VPC 源站时，重新检查 CloudFront VPC 源站页面和 ELB for Envoy 用户指南。

**试点验证证据**（收集证据，不要凭假设作判断）：

- 对 Envoy Gateway 生成的确切 bootstrap（包括 `ext_authz` 过滤器）执行 `CreateProxy` 或 `UpdateProxyConfiguration` 的结果，以及代理状态 `active`；不得出现 `InvalidCustomerConfigurationContents` 原因。
- 应用程序日志行显示，每个代理 ENI 都已通过 TCP 18000 建立到 Envoy Gateway 的 xDS 流。
- 收集 7 天的 `HTTPCode_Downstream_*` 和 `HTTPCode_Upstream_*` 基线，以及以毫秒为单位的 `UpstreamResponseTime`；再与旧路径的 Envoy 统计信息比较：HTTP 连接管理器中的 `downstream_rq_5xx` 和 `downstream_rq_total`，以及集群的 `upstream_rq_time`，后者也以毫秒为单位。两侧使用相同的统计量（例如平均值）。内部 NLB 报告流量、字节数、连接和目标运行状况指标，不报告 HTTP 状态分类或响应时间，因此无法提供 HTTP 基线；无需单位换算（只有旧路径使用 ALB 且其 `TargetResponseTime` 以秒为单位时才需要换算）。
- 检查 `ext_authz` 服务自身日志中的授权决策，确认固定测试集中允许和拒绝的令牌得到符合预期的处理。
- 安全组审查结果：前端来源仅包含内部客户端 CIDR（不含 `0.0.0.0/0`），未使用面向互联网的寻址方式，也没有公共 IP。
- 端到端观察一次计划内的配置更新（60 秒排空），并检查长连接 gRPC 流的重新连接行为。

**回滚触发条件**：在任意 DNS 权重调整阶段，如果代理的 5XX 比率（`HTTPCode_Downstream_5XX_Count` / `RequestCount`）连续 10 分钟高于旧路径 Envoy 统计信息中的 5XX 比率（`downstream_rq_5xx` / `downstream_rq_total`）超过双方约定的幅度（例如 0.5 个百分点），或者授权决策与预期测试集中的任意结果不一致，则将新记录的权重设为 0，并保持旧 Gateway 不变。在首次调整权重之前，将命令和执行负责人写入记录。

## 13. 交付成果和完成标准

| 交付成果 | 完成标准 |
|---|---|
| 责任图 | 请求路径中的每个方框都标明由 AWS、平台团队或应用团队负责，并附上说明依据的页面；Envoy CVE 补丁归因于 What's New 公告和常见问题，操作系统补丁归因于用户指南 |
| 配置审计 | 根据第 3 节和第 6 节，将现有 bootstrap 或 Envoy Gateway 设置中的每一项标记为保留、更改或移除 |
| 网络审查 | 使用内部寻址，显式设置 `ingressCidrs` 或使用仅允许私有来源的自有安全组，不使用公共 IP，并说明 CloudFront VPC 源站缺口 |
| 决策记录 | 包含来源的准入/拒绝表、证据清单、注明负责人的回滚触发条件、决策和复查日期 |
| 成本说明 | 说明预计占主导地位的 LCU 维度及原因，并使用定价页面中的维度 |

当你能够结合来源解释 AWS 会为哪些内容打补丁、你仍需负责什么、配置如何到达代理、配置无效或控制平面不可用时会发生什么、为什么 Envoy Gateway 迁移要并行进行、为什么课程中的 CloudFront 边缘路径目前不能将流量转发至该产品，以及哪些区域提供此服务，就算完成了本章。然后完成[测验](../quizzes/networking/08-elb-for-envoy-quiz.md)。

## 参考资料

AWS：ELB for Envoy

- [What's New：Elastic Load Balancing for Envoy 正式推出](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)（2026 年 11 月 25 日；Nitro 隔离、CVE 补丁、14 个区域）
- [ELB for Envoy 产品页面](https://aws.amazon.com/elasticloadbalancing/elbproxy/)（单租户架构、默认启用 VPC 加密、Health Dashboard 版本通知）
- [什么是 ELB for Envoy？](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)（输入、责任、功能）
- [代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)（架构、子网、安全组、状态、`action-required` 原因、IP 地址类型、DNS 名称、连接跟踪超时）
- [Envoy 配置](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html)，[代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)（版本、bootstrap 字段、验证、归档、热重启和排空、xDS、注入的元素）
- [Envoy 配置限制和不支持的功能](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)
- [从代理调用 Lambda 函数](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html)
- [使用 AWS WAF 保护代理](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)
- [使用客户管理的密钥加密代理配置](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html)
- [使用 ACM 证书终止 TLS](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)
- [代理指标](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html)，[查看代理指标](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html)（`AWS/ProxyELB` 命名空间、`LoadBalancer` 维度），[代理日志](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html)，[排查 ELB for Envoy 问题](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/troubleshooting.html)
- [ELB for Envoy 配额](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)
- [在 Kubernetes 中使用 ELB for Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html)，[概述](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)，[入门指南](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)
- [Elastic Load Balancing 常见问题](https://aws.amazon.com/elasticloadbalancing/faqs/)（ELB for Envoy 部分：版本支持两年、滚动更新并支持回滚）
- [Elastic Load Balancing 定价](https://aws.amazon.com/elasticloadbalancing/pricing/)（ELB for Envoy LCU 维度和示例）

AWS：Envoy Gateway 控制器（aws/elb-envoy-remote-infra-provider，v1.0.0 文档）

- [代码仓库](https://github.com/aws/elb-envoy-remote-infra-provider)，[在线文档](https://aws.github.io/elb-envoy-remote-infra-provider/)
- [工作原理](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)，[兼容性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)，[从集群内 Envoy 迁移](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md)，[安全组](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md)，[API 参考](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)，[可观测性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md)，[AWS 集成](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md)，[故障排查](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md)

AWS：相关服务

- [Amazon CloudFront 开发人员指南：使用 VPC 源站限制访问](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)（受支持的源站资源、排除 GWLB、NLB 安全组要求）
- [Network Load Balancer 的 CloudWatch 指标](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-cloudwatch-metrics.html)（流量、吞吐量、连接、TLS 和目标运行状况指标；不包含 HTTP 状态分类）

Envoy 和 Envoy Gateway

- [Envoy：xDS REST 和 gRPC 协议](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol)（管理服务器无法访问时，最后一份已知配置会继续保留）
- [Envoy：运行状况检查](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)（按上游集群执行主动检查，通过异常值检测执行被动检查），[命令行选项](https://www.envoyproxy.io/docs/envoy/latest/operations/cli)（`--concurrency`），[Wasm 配置](https://www.envoyproxy.io/docs/envoy/latest/api-v3/extensions/wasm/v3/wasm.proto)（运行时名称），[集群统计信息](https://www.envoyproxy.io/docs/envoy/latest/configuration/upstream/cluster_manager/cluster_stats)（`upstream_rq_time`，单位为毫秒），[HTTP 连接管理器统计信息](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_conn_man/stats)（`downstream_rq_5xx`、`downstream_rq_total`）
- 延伸阅读；未用作本章具体说法的依据：[Envoy 热重启](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/hot_restart)、[排空](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/draining)、[外部授权过滤器](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_authz_filter)
- [Envoy Gateway v1.10.0 API 类型](https://github.com/envoyproxy/gateway/tree/v1.10.0/api/v1alpha1)（`infrastructure.type: Remote`、`SecurityPolicy.extAuth`），[外部授权任务](https://gateway.envoyproxy.io/docs/tasks/security/ext-auth/)，[兼容性矩阵](https://gateway.envoyproxy.io/news/releases/matrix/)

标准

- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html)（示例中使用的私有地址空间）
