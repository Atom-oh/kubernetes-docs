# 08. Envoy 的弹性负载均衡：托管式 Envoy 数据平面

> **上次更新**：2026 年 12 月 28 日
> **实验范围**：仅限桌面练习。你要在纸上写一份迁移决策记录；本章不会创建代理、负载均衡器、CloudFront 分配、安全组、IAM 角色或 Kubernetes 对象，也不会向任何系统发送流量。下面的 YAML 仅供阅读，不要应用。
> **验证状态**：已于 2026 年 12 月 15 日阅读 2026 年 11 月 25 日的 AWS What's New 帖子、*ELB for Envoy 用户指南*（产品介绍、代理的工作方式、代理如何运行 Envoy、配置限制、AWS WAF、指标、日志、加密、配额、查看代理指标、使用 ACM 证书配置 TLS、在 Kubernetes 中使用 ELB for Envoy、Kubernetes 概述和入门指南）、Elastic Load Balancing 常见问题与定价页面、CloudFront VPC 源站页面、AWS 所有的 `elb-envoy-remote-infra-provider` v1.0.0 文档和 CRD 参考、Envoy Gateway v1.10.0 API 类型、Network Load Balancer CloudWatch 指标页面，以及 Envoy xDS 协议、健康检查、命令行、Wasm、集群统计信息和 HTTP 连接管理器统计信息页面。**未验证**：ELB for Envoy 代理能否作为 CloudFront VPC 源站（CloudFront 页面只列出 ALB、NLB 和 EC2 实例，因此本章将其视为不支持）；AWS 应用补丁时每个节点排空连接需要多久（文档只说明你自行更新配置时会排空 60 秒）；现有代理如何迁移到较新的 Envoy 次要版本；目标组如何用作代理目标；以及这与 AWS App Mesh 结束支持是否有关。本章未部署任何内容，也未进行任何测量。文末新增于 2026 年 12 月 28 日的[东京附录](#measured-tokyo)报告了一篇系列文章中发布的测量结果，不在此声明范围内。

读完本章后，你应该能够说明 Envoy 作为 Elastic Load Balancing (ELB) for Envoy 代理运行时，AWS 负责运营什么、你仍需负责什么；配置如何传递给代理；它与 ALB、NLB、GWLB、VPC Lattice、自行管理的 Envoy Gateway 和 Istio ingress gateway 如何搭配；Envoy Gateway 安装如何将其数据平面迁移到该服务；以及目前哪些事实会让迁移成为**不应进行**的选择。

本章不会重新讲解 Gateway API 对象（参见 [Kubernetes Gateway API](./04-gateway-api.md)）或 AWS Load Balancer Controller（参见 [AWS Load Balancer Controller](./03-aws-lb-controller.md)）。课程中的边缘流量路径（CloudFront → VPC 源站 → 内部 ALB 或 NLB）见 [专家练习册 08](./expert/08-cdn-edge-delivery.md#edge-origin-path)，边缘 WAF 设计见[专家练习册 09](./expert/09-edge-security-waf-ddos.md)和 [WAF、边缘与 API 安全](../security/14-waf-edge-api-security.md)。云中的 L4 和 L7 负载均衡位置总结于[网络基础知识第 4 部分](../basics/06-network-fundamentals-part4.md)。关于 L4 负载均衡器内部机制（[专家练习册 10](./expert/10-l3-l4-switching-load-balancing.md)）和 WAF 规则编写（[专家练习册 11](./expert/11-waf-rule-engineering.md)）的相关章节会深入讲解这些层。

**准备情况**：需要文本编辑器以及 AWS 和 Envoy Gateway 文档。无需 AWS 账户。自行构建会产生 ELB for Envoy 按小时计费和负载均衡器容量单位 (LCU) 费用、目标和控制平面的 EC2 或 EKS 费用、数据传输费用以及 CloudWatch 费用；**这些费用和清理工作均由学习者自行承担**。正式发布时，该产品尚未在亚太地区（首尔）提供（第 11 节）。

## 1. 带着问题阅读

本章中的数字和行为均来自第一列所列的页面。阅读时，请回答最后一列中的问题。

| 阅读材料 | 重要性 | 用自己的话回答 |
|---|---|---|
| [什么是 ELB for Envoy？](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)，[What's New：正式发布](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) | 范围和责任划分 | 用户指南列出的三项用户责任和四项服务责任分别是什么？ |
| [代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)，[Envoy 配置](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) | 配置传递 | 接受哪些 bootstrap 字段？如果配置通过了 API 检查，却未通过 `envoy --mode validate`，会发生什么？ |
| [配置限制和不支持的功能](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) | 扩展兼容性 | 迁移前必须移除哪些 Envoy 功能？唯一接受的 Wasm 运行时是什么？ |
| [代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)，[使用 VPC 源站限制访问](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) | 网络部署位置 | 代理可以设为 `internal` 吗？CloudFront VPC 源站可指向的资源列表中是否包含它？ |
| [Kubernetes 概述](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)，[控制器迁移指南](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md) | EKS 路径 | 为什么迁移要并行进行，而不是切换现有的 Envoy Gateway 安装？ |
| [代理指标](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html)，[代理日志](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html) | 证据 | 哪个 ALB 指标没有同名对应指标？`UpstreamResponseTime` 使用什么单位报告？ |
| [ELB 定价：ELB for Envoy](https://aws.amazon.com/elasticloadbalancing/pricing/)，[配额](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html) | 成本和限制 | 添加 Wasm 或外部授权时，哪个 LCU 维度会增大？ |

阅读后，为一个 Gateway 画出请求路径，并在每个方框旁标明责任方：AWS、平台团队或应用团队。第 4 节提供了可供对照的答案。

## 2. 为什么使用托管式 Envoy

自行将 Envoy 作为 Kubernetes ingress 运行的团队（Envoy Gateway、Contour、Istio ingress gateway 或纯 Envoy）需要承担四类与路由毫无关系的工作：

| 工作 | 对自行管理的集群意味着什么 |
|---|---|
| **补丁节奏** | 每个 Envoy 安全版本都必须逐一部署到所有代理，底层操作系统或节点镜像也一样。仓库中的 [Istio 概述](../service-mesh/istio/README.md)展示了这种模式：一份 Istio 安全公告涵盖了一批 Envoy 漏洞，修复方式是安排升级 |
| **CVE 暴露窗口** | 从漏洞披露到你完成部署期间，边缘代理运行的是已知存在漏洞的二进制文件 |
| **扩缩容** | 副本数、HPA、PodDisruptionBudgets、跨可用区的节点容量，以及前置的 NLB |
| **影响范围** | 与工作负载共用节点的代理也共用其内核；代理中的零日漏洞会变成节点级问题 |

通常的规避方式是使用由 AWS 运营并打补丁的 ALB。代价是失去 Envoy 的可编程性：ALB 会评估自己的规则和操作，但你无法向其中加载 Lua 脚本、Wasm 过滤器或外部处理服务。

ELB for Envoy 面向两者之间的需求。AWS 将其描述为：每个负载均衡器都在**通过 Nitro 硬件隔离的专用 EC2 实例上**运行开源 Envoy，因此“Envoy 中的零日漏洞会被限制在你的负载均衡器内”；同时，你可以**带上现有的 Envoy 配置、扩展和控制平面**（[What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)）。产品页面还补充称，它采用“与 Application Load Balancer 相同的单租户架构”，且默认启用 VPC 加密（[产品页面](https://aws.amazon.com/elasticloadbalancing/elbproxy/)）。用户指南的表述更谨慎，也值得保留：ALB 和 NLB“适用于大多数标准负载均衡需求”；ELB for Envoy 面向需要以托管服务形式使用 Envoy 全部功能的客户（[产品介绍](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)）。

## 3. 交给服务的内容

**代理**是你创建的资源。它是客户端唯一的接入点，使用你的配置运行 Envoy。创建时，你需要提供以下内容（[产品介绍](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)）：

| 输入项 | 用户指南中的说明 |
|---|---|
| 配置文件 | 你的 Envoy **bootstrap YAML**（`configurationFile`） |
| 配置归档（可选） | 一个 ZIP 文件，包含 bootstrap 引用的文件；文件会解压到 Envoy 视为文件系统根目录的目录中。归档中的根目录 `envoy.yaml` 会被忽略 |
| 代理版本 | Envoy 主次版本号（`proxyVersion`）。发布时仅接受 `1.40`；AWS 会在该版本范围内应用补丁版本和操作系统更新 |
| 代理角色 | 代理用于发布日志和调用 AWS 服务的 IAM 角色（例如通过 `aws_lambda` 过滤器调用 Lambda） |
| 子网 | 至少两个，且位于同一 VPC 的不同可用区 |
| 安全组 | 至少一个 |
| IP 寻址 | IPv4 和 IPv6 设置分别配置（第 5 节） |

配置可以通过以下三种方式之一传递给 Envoy，这三种方式都运行在同一代理集群上（[代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)）：

1. **静态 bootstrap**，通过控制台、AWS CLI（`aws elb-proxy`）或 CloudFormation（`AWS::ElasticLoadBalancingProxy::Proxy`）提供。更新代理即可更改配置。
2. **你自己的 xDS 控制平面**。Bootstrap 在 `static_resources` 中声明控制平面集群，并将 `dynamic_resources`（LDS、CDS 或 ADS）指向该集群。“你要运行自己的 xDS 控制平面；ELB for Envoy 不提供控制平面”（[Envoy 配置](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html)）。
3. **Amazon EKS 上的 Envoy Gateway**，由远程基础设施提供方创建代理，Envoy Gateway 提供 xDS（第 8 节）。

Bootstrap 受到限制。仅接受以下顶层字段，其他任何字段都会导致调用失败：`static_resources`、`dynamic_resources`、`hds_config`、`stats_sinks`、`stats_config`、`admin`、`application_log_config`、`cluster_manager` 和 `node.cluster`（不接受其他 `node` 字段）。Envoy 命令行由服务管理：服务会将 `--service-node` 设为实例 ID，将 `--service-cluster` 设为代理名称（除非设置了 `node.cluster`），将 `--service-zone` 设为可用区，并设置排空计时器和日志级别；**你无法设置 Envoy CLI 标志**（[代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)）。

验证分为**两个阶段**。`CreateProxy` 和 `UpdateProxyConfiguration` 会根据所选版本的 Schema 同步检查 YAML（未知字段、`typed_config` 类型、proto 约束），若失败则返回指出字段名称的 `ValidationException`。启动或重启 Envoy 前，服务还会对完整配置运行 `envoy --mode validate`；未通过此阶段的配置不会应用，更新时则**由原有配置继续提供流量服务**。第二阶段还会执行 Envoy 启动时的检查，例如确认引用的文件存在：如果 bootstrap 指向配置归档中缺失的文件，API 调用会成功，但此阶段会失败（[代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)）。Schema 接受配置并不能证明服务的 Envoy 构建中包含某个扩展；如果缺少扩展，第二阶段会失败（[限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)）。

**使用 ACM 配置 TLS**。在控制台中或通过 `aws elb-proxy associate-certificate` 将 ACM 证书（必须属于同一账户和 Region）关联到代理，而不是通过 CloudFormation 关联；等待 `aws elb-proxy list-certificate-associations` 显示证书状态为 `active`。监听器的 `DownstreamTlsContext` 随后会在 `common_tls_context.tls_certificate_sds_secret_configs` 中通过 ARN 指定该证书，不设置 `sds_config`；代理会在运行时提供证书，因此配置中不会存放私钥（[使用 ACM 证书终止 TLS](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)）。

### 示例：迁移前对 bootstrap 进行分类

某边缘 Envoy 的自行管理 bootstrap 包含以下五项。请根据上述页面逐项判断。

| 现有 bootstrap 中的项目 | 结论 | 原因 |
|---|---|---|
| 包含 `xds_cluster` 和 `dynamic_resources.ads_config` 的 `static_resources` | 保留 | 两个字段均受支持；支持 xDS，且不会限制更新类型 |
| `node.id: edge-1` | 移除 | 仅接受 `node.cluster`；服务会将节点 ID 设为实例 ID |
| HTTP connection manager 中的 `envoy.access_loggers.file` | 替换 | 即使通过 xDS 传递，也不接受文件、stderr 和 stdout 日志记录器；请改用 OpenTelemetry、HTTP 或 TCP gRPC，或 Fluentd 日志记录器 |
| 容器参数中的 `--concurrency 4` | 移除 | CLI 标志由服务管理 |
| `vm_config.runtime: envoy.wasm.runtime.wamr` 的 Wasm 过滤器 | 更改 | 只接受 V8（`envoy.wasm.runtime.v8`）；运行时为空时默认使用 V8 |

## 4. 责任划分与请求路径

<a id="responsibility-split"></a>

| 事项 | AWS | 你 | 来源 |
|---|---|---|---|
| 代理计算资源和集群 | 在“ELB for Envoy 账户中”运行和运营集群，使用通过 Nitro 隔离的专用 EC2 实例 | 无需规划容量；不需要副本或 HPA | [在 Kubernetes 中使用 ELB for Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html)，[What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) |
| 扩缩容和可用性 | 衡量负载、扩缩容，并跨至少两个可用区运行 | 选择子网；确保子网中有空闲 IP 地址 | [产品介绍](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)，[代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| 操作系统补丁 | 应用常规操作系统补丁 | 无 | [产品介绍](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html) |
| Envoy 补丁和 CVE | 监控 CVE，并在你选择的次要版本范围内应用 Envoy 补丁版本；评估新的开源版本；跨可用区滚动更新，流量性能下降时自动回滚（常见问题） | 选择次要版本；AWS Health Dashboard 发出停止支持警告时，规划升级 | [代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)，[常见问题](https://aws.amazon.com/elasticloadbalancing/faqs/)，[产品页面](https://aws.amazon.com/elasticloadbalancing/elbproxy/) |
| 版本生命周期 | 每个 Envoy 版本在服务中支持两年（常见问题将其与上游的一年支持期进行比较） | 在停止支持前迁移 | [常见问题](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| Envoy 配置 | 分两个阶段验证；注入带 JA3/JA4 的 TLS inspector、健康和管理扩展；如果关联了 Web ACL，还会注入 AWS WAF 过滤器 | 配置正确性、性能调优、调试和可观测性工具 | [产品介绍](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)，[代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| 控制平面 | 不提供 | 你自己的 xDS 服务器（例如 Envoy Gateway）：其可用性、证书和升级 | [Envoy 配置](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) |
| 扩展及其服务 | 运行 Envoy 构建版本 | Lua 脚本、Wasm 模块、`ext_proc` 和 `ext_authz` 服务及其容量 | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 网络 | 在你的子网中放置数据平面 ENI | 子网、安全组、到目标的路由、代理角色、ACM 证书、Web ACL、可选的 KMS 密钥 | [代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)，[加密](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html) |

请注意责任的归属。用户指南的责任清单提到“应用常规操作系统补丁”和“评估新的开源 Envoy 版本”；自动应用 **Envoy** CVE 补丁的说法则来自 What's New 帖子、常见问题，以及“在一个版本范围内应用补丁版本”的说明。应将常见问题中的回滚承诺视为需要在自己的变更记录中核实的服务行为，而不是代替你自己的金丝雀发布。

<a id="request-path"></a>

下图对比了课程中已验证的自行管理 Envoy Gateway 边缘路径和 ELB for Envoy 当前支持的路径。虚线表示第 5 节讨论的差距。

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

从左到右阅读托管路径：客户端解析代理的 DNS 名称，流量进入你子网中的数据平面 ENI，并受你的安全组和可选 Web ACL 控制；Envoy 运行你的配置，然后连接到目标（[代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)）。使用 Envoy Gateway 时，代理通过带双向 TLS 的 TCP 18000 端口从 Envoy Gateway Pod IP 获取配置，通过 TCP 18002 端口下载 Wasm 模块，并且**直接向 Pod IP 发送流量**；这要求 Pod IP 可在 VPC 中路由，例如使用 Amazon VPC CNI（[控制器：工作原理](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)）。

## 5. 网络部署位置：方案、安全组和 CloudFront 差距

<a id="edge-gap"></a>

**方案**。每个代理都有独立的 IPv4 和 IPv6 设置，每项均可设为 `off`、`internal` 或 `internet-facing`。两者不能都设为 `off`，也不能在两个地址族中分别混用 `internal` 和 `internet-facing`。该设置**不可变更**：更改意味着创建新代理，并获得新的 DNS 名称。内部代理的主名称为 `internal-<dnsName>`；内部 IPv4 地址取自子网的主 CIDR（[代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)）。因此，可以使用仅限 VPC 内部的方案，这也是本课程的要求。

**安全组**。至少需要一个安全组，且必须位于代理所在的 VPC 中，用于控制哪些流量可以到达代理，以及代理可以发送哪些流量。用户指南的 IPv6 示例提到，面向互联网的代理可以将 `::/0` 设为源；本课程不使用面向互联网的代理，因此入站源只能使用私有 CIDR、前缀列表或安全组引用。Envoy Gateway 控制器还有一个容易踩的坑：当它管理前端安全组时，如果未设置 `ingressCidrs`，默认值为 `0.0.0.0/0`（使用 IPv6 时还包括 `::/0`），这意味着对于内部代理，VPC 内或连接网络中的任何人都可以访问（[控制器：安全组](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md)）。务必将 `ingressCidrs` 设为客户端网段，或使用自己的安全组。`ingressPrefixLists` 会在 CIDR 之外添加托管前缀列表作为源；如果未设置 `ingressCidrs`，它不会替代 `0.0.0.0/0` 默认值。控制器会使前端安全组的入站规则与监听器和这些源保持完全同步，并会在下一次协调时**移除手动添加的任何规则**，因此额外端口（例如 Prometheus 使用的 `19001`）需要使用自己的安全组。

**连接跟踪**。需要安全组进行连接跟踪的流量受固定超时限制，Envoy 设置无法延长这些时限：已建立 TCP 连接的空闲超时为 4,000 秒；单次 UDP 请求-响应流的超时为 30 秒；UDP 流的超时为 60 秒。

**客户端地址**。控制器迁移指南指出，后端在 `X-Forwarded-For` 和 `X-Envoy-External-Address` 中看到的是 **AWS 所有的地址**，而不是客户端地址。任何基于客户端 IP 的授权、速率限制或审计逻辑，都必须在迁移前重新设计。

**目前尚未提供的地址和集成**。同一指南列出了**不支持静态 IP 地址（例如 Elastic IP）、不支持 AWS PrivateLink 端点服务，也不支持 AWS Global Accelerator 端点**，并建议依赖这些功能的 NLB 用户暂时不要迁移（[迁移指南](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#nlb-features-that-arent-supported-yet)）。

**CloudFront 的差距**。本课程唯一的公共入口是通过 VPC 源站连接到内部负载均衡器的 CloudFront。CloudFront 页面将 **Application Load Balancer、Network Load Balancer 和 EC2 实例**列为 VPC 源站，并排除了 Gateway Load Balancer（[VPC 源站](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)）。ELB for Envoy 不在该列表中，本章阅读的 ELB for Envoy 页面也没有提及 CloudFront。因此：

- **不要**将 ELB for Envoy 代理设为 `internet-facing`，再在其前面放置 CloudFront。这样会违反课程规定的“只有 CloudFront 是公共入口”，并留下可由互联网直接访问的源站（[专家练习册 09：隐藏源站](./expert/09-edge-security-waf-ddos.md)）。
- 在代理前串联内部 ALB 或 NLB（例如将代理 ENI 设为 IP 目标）**没有文档说明**。服务会扩缩容代理并管理其地址，因此此类目标可能会过时。将这种方式视为未经验证且不在本章范围内。
- 对于边缘流量，目前受支持的设计仍是 CloudFront → VPC 源站 → 内部 ALB 或 NLB，Envoy 数据平面要么在其后自行管理，要么不使用。ELB for Envoy 适用于 **VPC 内部**流量：内部 API、VPC 连接网络之间的东西向入口，以及客户端通过私有网络访问的平台 ingress。

每次设计审查前都要重新查看 VPC 源站页面；只有 AWS 提供文档说明后，结论才会改变。

## 6. 可扩展性：哪些功能可以沿用，哪些不行

| 功能 | ELB for Envoy 上的状态 | 来源 |
|---|---|---|
| Lua（`envoy.filters.http.lua`、Lua 集群说明符、Lua 字符串匹配器） | 支持，但标准库受限：`io`、`debug`、`package`、`ffi`、`jit` 不可用；`load`、`require`、`collectgarbage` 等不可用；`os` 仅限 `clock`、`date`、`difftime`、`time`；只接受源文本，不接受字节码 | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| WebAssembly | 仅限 V8 运行时，适用于过滤器、访问日志记录器、bootstrap 扩展和统计信息接收端 | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 外部处理（`ext_proc`） | 列为受支持的自定义功能 | [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)，[常见问题](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| 外部授权（`ext_authz`） | 不在不支持列表中；定价页面将“外部授权”列为计算密集型配置，Envoy Gateway 控制器也会为 `SecurityPolicy` 的 `ext_authz` 服务开放节点安全组规则。须在 `envoy --mode validate` 阶段针对每种配置验证 | [定价](https://aws.amazon.com/elasticloadbalancing/pricing/)，[控制器：工作原理](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md) |
| 调用 Lambda（`envoy.filters.http.aws_lambda`） | 有文档说明；使用代理角色签名 | [调用 Lambda](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html) |
| 动态模块（`envoy.*.dynamic_modules`） | **不支持** | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 文件、stderr、stdout 访问日志记录器和 `admin.access_log_path` | **拒绝**，包括通过 xDS 传递的情况；携带这些配置的更新不会应用 | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 网络命名空间字段、Envoy CLI 标志 | **不支持** | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Admin 接口 | 不对外开放；如果启用，只能使用服务文档说明的访问控制、路径和方法 | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 全局速率限制（Envoy Gateway） | 不支持远程提供方；使用 `type: Local`（按每个代理实例计数） | [控制器：兼容性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |

**上游和目标**。这里没有 ALB 式的目标组或目标类型可供选择：上游是配置或 xDS 提供的 Envoy 集群。架构部分将 EKS Pod、EC2 实例“或目标组”列为目标示例；阅读过的页面没有说明如何引用目标组，因此此处不将其列入。目标健康检查由 Envoy 自身负责（集群上的主动检查、异常值检测，或通过受支持字段 `hds_config` 使用健康发现服务），由你进行配置（[Envoy 健康检查](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)）。

**AWS WAF**。可选功能，需要使用你自己的区域 Web ACL。服务会在每个 `HttpConnectionManager` 的路由器过滤器之前立即插入 WAF 过滤器，因此它会在**你的 HTTP 过滤器运行之后**检查请求；它会发送标头和最多前 64 KB 的请求正文（AWS WAF 实际检查多少内容，仍取决于保护包的正文检查限制：默认 16 KB，最高可配置为 64 KB，参见 [AWS WAF 开发人员指南](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-setting-body-inspection-limit.html)）；不会检查经由其他网络过滤器（例如纯 `tcp_proxy`）传输的流量；HTTP/3 无法使用 JA3/JA4 指纹；并且**默认情况下，AWS WAF 不可用时请求会被阻止**（`waf.fail_open.enabled` 为 `false`）（[AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)）。对于自定义 `ext_authz`，过滤器顺序很重要：你的授权过滤器会先于 WAF 看到请求。

## 7. 决策矩阵

<a id="decision-matrix"></a>

ALB、NLB、GWLB、VPC Lattice 和 Istio 的单元格保持定性描述，并指向介绍它们的课程页面；ELB for Envoy 一栏依据第 3 至 6 节和第 11 节中的资料。

| 选项 | 层 | 可扩展性 | 控制平面 | 谁为数据平面打补丁 | 成本模型 | Kubernetes 集成 | 是否可放在 CloudFront VPC 源站之后 |
|---|---|---|---|---|---|---|---|
| **ALB** | L7 HTTP/HTTPS | 监听器规则和操作、内置身份验证；不支持自定义过滤器 | AWS（ELB API） | AWS | 按小时加 LCU（[定价](https://aws.amazon.com/elasticloadbalancing/pricing/)） | 通过 [AWS Load Balancer Controller](./03-aws-lb-controller.md) 使用 Ingress 和 Gateway API | 可以 |
| **NLB** | L4 TCP/UDP/TLS | 不提供 L7 功能 | AWS | AWS | 按小时加 NLCU（Network Load Balancer Capacity Unit） | 通过控制器使用 `Service` 类型 `LoadBalancer`（[内部 NLB](./03-aws-lb-controller.md)） | 可以，但必须附加安全组 |
| **GWLB** | 通过第三方虚拟设备转发流量（[常见问题](https://aws.amazon.com/elasticloadbalancing/faqs/)） | 取决于设备功能 | AWS 和设备供应商 | AWS（负载均衡器），你或供应商（设备） | 按小时加 GLCU（Gateway Load Balancer Capacity Unit），端点另行计费 | 不是 ingress 控制器的目标 | 不可以（明确排除） |
| **ELB for Envoy** | 由 Envoy 监听器定义 L4 和 L7 功能 | Lua（受限）、Wasm（V8）、`ext_proc`、`ext_authz`（需逐个构建验证）；不支持动态模块、文件日志记录器或 CLI 标志 | **由你管理**：静态 bootstrap 或你自己的 xDS 服务器 | AWS：在你选择的次要版本范围内提供操作系统和 Envoy 补丁版本 | 按小时加 LCU，基于处理字节数、流量、计算资源和内存 | Envoy Gateway 远程基础设施提供方（`v1alpha1`） | **没有文档说明**（第 5 节） |
| **自行管理的 Envoy Gateway** | L4 和 L7 | 完整的 Envoy Gateway 功能集，包括全局速率限制和文件访问日志 | 集群中的 Envoy Gateway | **由你负责**（Envoy Gateway 和 Envoy 版本、节点操作系统） | 节点计算资源，加前置 NLB 或 ALB 的费用 | 原生 Gateway API（[Gateway API](./04-gateway-api.md)） | 可以，通过前置 NLB |
| **Istio ingress gateway** | L4 和 L7 | `EnvoyFilter`、`WasmPlugin` 和 Istio 策略（[EnvoyFilter](../service-mesh/istio/advanced/03-envoy-filter.md)） | istiod | **由你负责**，随 Istio 版本升级（[Istio 概述](../service-mesh/istio/README.md)） | 节点计算资源，加前置负载均衡器的费用 | Istio API 和 Gateway API | 可以，通过前置 NLB 或 ALB |
| **VPC Lattice** | 服务到服务的应用网络；HTTP/HTTPS/gRPC 服务和独立的 TCP 资源访问 | 路由规则和 IAM 身份验证策略，不支持自定义过滤器 | AWS | AWS | 请求、数据和资源费用（参见 [VPC Lattice](./02-vpc-lattice.md)） | AWS Gateway API Controller | 不在 VPC 源站列表中；不是面向互联网的入口 |

阅读方式：如果你**不需要**自定义 Envoy 代码，默认仍应选择 ALB 或 NLB，用户指南本身也是这样说的。如果你需要 Envoy 扩展**且**需要公共边缘入口，目前课程采用的模式仍是 CloudFront → VPC 源站 → 内部 NLB → 自行管理的 Envoy 数据平面，并由你负责打补丁。对于主要成本来自补丁和扩缩容工作，且每个扩展都通过验证的**私有** Envoy 入口，ELB for Envoy 是最合适的选择。

## 8. EKS 路径：迁移 Envoy Gateway 数据平面

<a id="eks-migration"></a>

**保留什么、变更什么**。开源控制器 `elb-envoy-remote-infra-provider` 实现了 Envoy Gateway 的远程基础设施提供方 API。它作为 sidecar 运行在 Envoy Gateway Pod 中，并通过 Unix 域套接字与 Envoy Gateway 通信。对于每个关联了 `ELBProxyConfiguration` 的 Gateway，它都会创建一个代理（在合并 Gateway 模式下，每个 GatewayClass 创建一个），生成一个指回 Envoy Gateway xDS 服务器的 bootstrap，管理子网和安全组，并将代理的 DNS 名称发布为 Gateway 地址。Envoy Gateway 继续转换你的 Gateway API 资源，并继续通过 xDS 推送路由（[Kubernetes 概述](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)）。**此集成仍处于早期开发阶段；API 版本为 `v1alpha1`。**

公告中“无需重写你的 Gateway API 资源”这句话，还需要结合迁移指南中的详细说明理解：

| 公告暗示的内容 | 控制器迁移指南的说明 |
|---|---|
| 将提供方“与 Envoy Gateway 并行安装” | `infrastructure.type: Remote` 会作用于**整个 Envoy Gateway 安装**。该安装管理的每个 Gateway 都会经过此提供方；没有 `ELBProxyConfiguration` 的 Gateway 将**完全没有数据平面** |
| 无需重写 | HTTPRoute 和策略保持不变，但你需要**复制每个 Gateway**（新名称、新 GatewayClass），并在迁移过程中为每条路由**添加第二个 `parentRef`** |
| 迁移代理 | 代理会有一个**新的 DNS 名称**；使用 DNS 权重进行切换和回滚，而不是原地迁移 |
| （未说明） | **不要原地切换现有安装**：旧 Envoy Service 仍会将流量发送到集群内端口（例如监听器 80 使用的 `10080`），而远程 Envoy 会监听监听器自身的端口，因此旧 Gateway 会停止提供流量服务，尽管状态仍显示为 `Programmed` |

常见问题中称 Envoy Gateway 用户“安装 ELB for Envoy Extension Server……无需迁移”，这与用户指南中的控制器名称及并行迁移步骤不一致；请根据用户指南和控制器文档制定计划。

**版本锁定**。控制器 v1.0.0 已针对 Envoy Gateway **v1.10**、Envoy **1.40**、Gateway API **v1.6.1** 和 Kubernetes **v1.34 至 v1.37** 进行测试；它会为每个代理使用构建时所对应的 Envoy Gateway 版本中的 Envoy 版本，并且不会更改现有代理的版本。Envoy Gateway 和控制器必须一起升级（[控制器：兼容性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)）。课程的 [Gateway API 章节](./04-gateway-api.md)示例固定使用 Envoy Gateway 1.9.2，因此迁移时必须先升级 Envoy Gateway，使其符合控制器文档中的版本组合。

**同一批页面中列出的其他先决条件**：EKS 节点位于代理所在的 VPC；Pod IP 可在 VPC 中路由（VXLAN 等覆盖网络不符合要求）；在远程安装中禁用 Envoy Gateway **自身的 leader election**（sidecar 会自行选举 leader）；通过 IRSA 或 EKS Pod Identity 为控制器授予 IAM 权限；安装所有标准频道的 Gateway API CRD；如果使用内部代理，子网必须带有 `kubernetes.io/role/internal-elb` 标签；访问日志不能写入文件。Envoy Gateway 默认会将访问日志写入 `/dev/stdout`，这属于控制器拒绝的文件接收端（Gateway 会收到 `FailedDeployModel` 事件，且不会创建代理）；因此，新 GatewayClass 的 `EnvoyProxy` 必须使用 OpenTelemetry 或 ALS 接收端，或设置 `telemetry.accessLog.disable: true`，与入门教程的做法相同（[控制器：兼容性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)，[可观测性：文件接收端](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md#file-sinks)，[入门指南，第 3 步](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)）。

**远程安装的 Envoy Gateway 配置**（迁移指南第 1 步中的 Helm values `config.envoyGateway` 部分；已根据 Envoy Gateway v1.10.0 API 类型核对字段名称，其中 `infrastructure.type` 接受 `Host` 或 `Remote`，而 `remote.service` 是扩展服务）：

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

在**新命名空间**中安装第二个 Envoy Gateway（指南中使用 `envoy-gateway-elb`），并使用 `--skip-crds`，因为现有安装已经拥有这些 CRD；同时将控制器 IAM 策略授予该命名空间中的 `envoy-gateway` ServiceAccount。然后创建新的 GatewayClass（指南中使用 `elb-proxy-aws），并设置 `spec.controllerName: gateway.envoyproxy.io/elb-gatewayclass-controller`。现有安装保留自己的控制器名称（Envoy Gateway 默认值为 `gateway.envoyproxy.io/gatewayclass-controller`），这样每个安装只会管理自己的 GatewayClass（[迁移指南，第 1 步和第 2 步](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#step-1-install-a-second-envoy-gateway)）。

**符合课程要求的内部 `ELBProxyConfiguration`。官方示例将其设为** `internet-facing`，以便笔记本电脑可以访问；此示例使用内部模式，并将控制器默认的开放入站流量替换为私有网段，这里使用 [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) 地址空间中的 VPC CIDR。以下每个字段都可在 CRD 参考中找到（[控制器：规范](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)）。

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

子网会根据 `kubernetes.io/role/internal-elb` 标签自动发现，除非你在 `networkConfiguration.vpcConfiguration.subnets` 中至少列出两个子网。如果你列出自己的 `securityGroups`，控制器就会忽略 `ingressCidrs`，也不会添加节点规则；此时你需要自行允许代理通过 TCP 18000 访问 Envoy Gateway，并在下载 Wasm 时通过 TCP 18002 访问，还要允许它访问后端 Pod、镜像目标以及 `ext_authz` 和 `ext_proc` 服务。即使由控制器管理安全组，节点规则也只会应用于节点安全组：如果 Pod 使用自己的安全组（Pod 安全组或 VPC CNI 自定义网络），就需要在 Envoy Gateway Pod 的安全组上开放 TCP 18000（以及 18002），在后端 Pod 的安全组上开放后端端口，并将后端安全组设为源。否则代理无法获取配置，或请求无法到达后端，而且**集群中不会报告任何错误**（[控制器：安全组](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md#node-security-group-rules)）。

**之后更改 Web ACL**。服务不会通过属性更新更改 `waf.web_acl_arn`。如需切换到另一个 Web ACL，请使用你自己的凭证运行 `aws wafv2 associate-web-acl --web-acl-arn <new-arn> --resource-arn <proxy-arn>`（移除时运行 `disassociate-web-acl`），然后将属性设为新的 ARN，或移除该条目，使规范与代理保持一致（[控制器：AWS 集成](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl)）。相比之下，`waf.fail_open.enabled` 可以随时更改。

**迁移期间的路由**。每个 HTTPRoute 保留原有规则，并按照迁移指南所示增加新的 Gateway 作为第二个父级：

```yaml
spec:
  parentRefs:
    - name: orders-gateway           # existing in-cluster Envoy Gateway
    - name: orders-gateway-elb       # new Gateway on the remote install
```

**与 AWS Load Balancer Controller 的关系**。远程提供方通过 ELB for Envoy 和 EC2 API 自行创建代理，而不是通过 [AWS Load Balancer Controller](./03-aws-lb-controller.md) 创建。它还会创建“承载代理地址的 Kubernetes Service”，并将代理的 DNS 名称写入该 Service 的负载均衡器状态，Envoy Gateway 通过这种方式获取 Gateway 地址（[控制器：工作原理](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)）。已阅读的页面没有说明该 Service 的类型，也没有说明 AWS Load Balancer Controller 如何处理它；请在两个控制器同时运行的非生产集群中检查是否存在冲突（未经验证）。AWS Load Balancer Controller 对旧路径仍然适用：集群内 Envoy 前面的 NLB 通常通过 Service 注解创建；你需要将其配置映射到 `ELBProxyConfiguration` 字段（方案对应 `ipAddressingConfiguration`，子网对应 `vpcConfiguration.subnets`，`loadBalancerSourceRanges` 对应 `ingressCidrs`），并在切换后移除。

## 9. 可观测性：每种信号能证明什么

| 信号 | 位置 | 能证明什么 | 不能证明什么 |
|---|---|---|---|
| CloudWatch 指标，命名空间 `AWS/ProxyELB`，维度 `LoadBalancer` = 代理 ARN（[查看代理指标](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html)） | 你的账户 | 请求量、下游和上游 HTTP 状态类别、上游连接和 TLS 错误、`UpstreamResponseTime` | 空闲期间的情况：只有请求流动时才会报告指标 |
| `HTTPCode_Downstream_*` 与 `HTTPCode_Upstream_*` | CloudWatch | 粗略判断状态码来自代理还是目标 | 精确归因；各类别总和不等于 `RequestCount`，且没有 1XX 计数 |
| Envoy 进程（应用程序）日志，日志组 `/aws/elb-proxy/<proxy-name>`，每个 ENI 一个流 | CloudWatch Logs，通过代理角色发布 | 每个代理接口的启动、配置和连接错误 | 每请求访问日志 |
| 访问日志 | 你自己的收集器，通过 OpenTelemetry、HTTP/TCP gRPC (ALS) 或 Fluentd 日志记录器传送 | 每请求记录 | 如果代理无法连接收集器，什么也证明不了；缺少安全组规则时不会明确报告失败 |
| Envoy 统计信息 | 你配置的 `stats_sinks`（例如 OpenTelemetry），或在你自己的安全组中开放端口 19001 供 Prometheus 拉取（控制器文档） | Envoy 自身的计数器 | 除非你自行搭建链路，否则没有任何数据 |

[代理指标](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html)中有两个迁移陷阱：没有 `HTTPCode_ELB_4XX_Count` 或 `HTTPCode_ELB_5XX_Count`，而 `UpstreamResponseTime` 的单位是**毫秒**，ALB 的 `TargetResponseTime` 则以秒为单位。若将 ALB 告警按原阈值照搬，数值会相差 1,000 倍。应用程序日志默认使用 `warn` 级别；应通过代理属性 `envoy.log_level` 或 `envoy.component_log_level` 提高日志级别，而不是使用 CLI 标志（[代理日志](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html)）。VPC 必须能够访问 CloudWatch Logs（在本课程的私有子网设计中，应使用 VPC 端点）。

## 10. 故障模式和运维

<a id="failure-modes"></a>

| 事件 | 文档记录的行为 | 你的证据 | 来源 |
|---|---|---|---|
| 更新配置文件 | Envoy 热重启：新进程接管监听器，旧进程按**固定 60 秒**排空；HTTP/1.1 会收到 `Connection: close`，HTTP/2 会收到 `GOAWAY`。TCP 和 WebSocket 连接**不会**被主动关闭；排空依赖客户端重新建立连接 | 变更记录、`HTTPCode_Downstream_5XX_Count`、客户端重连错误 | [代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| 60 秒内进行两次更新 | 最旧的 Envoy 进程会立即终止，其连接可能被强制关闭；更新间隔至少应为整个排空时长 | 更新时间戳 | [限制](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 只更新归档 | 文件会直接替换，不会重启；`watched_directory` 数据源会获取新文件（证书轮换、基于文件的 xDS） | 没有重启，已提供新文件 | [代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| 配置未通过 `envoy --mode validate` | 不会应用；原有配置继续提供服务；状态可能变为 `action-required`，并显示 `InvalidCustomerConfigurationContents` | `aws elb-proxy get-proxy` 返回的 `status.reasons`、应用程序日志 | [代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| AWS 为 Envoy 或操作系统打补丁 | 跨可用区滚动更新；流量性能下降时自动回滚（常见问题）。**文档没有说明打补丁期间每个节点的排空时长**；不要假定适用 60 秒的数值 | AWS Health 通知、事件发生前后的错误率图表 | [常见问题](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| 无法访问 xDS 控制平面 | 标准 Envoy 行为：“Envoy 收到的最后一份已知配置会持续生效，直到重新建立连接。” | Envoy Gateway 可用性、应用程序日志中的 xDS 连接错误 | [Envoy xDS 协议](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol) |
| 代理扩缩容或重启时控制平面宕机 | **推断，AWS 未作说明**：新的 Envoy 进程只能从 bootstrap 启动，因此在连接到 xDS 之前没有路由；应运行多个控制平面副本，并将控制平面可用性视为数据平面可用性的一部分 | 依赖此行为前，先在非生产环境中测试 | 根据 Envoy bootstrap 和 xDS 模型推断 |
| 无法访问 AWS WAF | 默认阻止请求；`waf.fail_open.enabled: true` 会允许请求通过，但不进行检查 | 与 WAF 故障同时发生的下游错误激增（未记录 fail-closed 阻断的状态码；被规则阻止的请求会收到 `403 Forbidden`） | [AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)，[控制器：AWS 集成](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md) |
| 子网地址耗尽、安全组被删除、KMS 密钥被禁用 | 状态变为 `action-required`，并显示类似 `InsufficientFreeAddressesInSubnet`、`InvalidSecurityGroupID.NotFound` 或 `CustomerKmsKeyInaccessible` 的原因；修复原因后状态会清除 | `status.reasons` | [代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| `BackendTrafficPolicy` 中仍配置了全局速率限制 | Envoy Gateway 仍会让代理连接集群内的速率限制服务，而代理无法解析该服务。若 `failClosed: false`（默认值），请求会通过，且**速率限制不会生效，系统也不会发出提示**；若设为 `true`，受影响路由上的每个请求都会收到 **HTTP 500**，其他路由仍正常工作。控制器不会报告此问题 | 设为 `false` 时没有证据（应测试限制）；设为 `true` 时，只有受影响路由出现 500 | [控制器：故障排查](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md#global-rate-limiting-doesnt-work)，[兼容性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |
| CRD 中的 `name`、`roleArn` 或 IP 配置发生变化 | 控制器 v1.0.0 文档和 CRD 参考说明，它会删除并重建代理，Gateway 会得到一个**新地址**。对于 `roleArn`，来源之间存在冲突：用户指南的 Kubernetes 概述称，代理创建后 CRD 会拒绝更改代理角色。应将任何此类更改视为会导致更换代理并获得新地址，按流量切换来规划 | Gateway 状态中的地址发生变化，或 `kubectl apply` 被拒绝 | [控制器：工作原理](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)，[API 参考](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)，[Kubernetes 概述](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html) |
| 仅在规范中更改 `waf.web_acl_arn` | 控制器会停止并报告 `attribute "waf.web_acl_arn" is read-only`；在规范重新匹配代理的 Web ACL 之前，**不会应用代理的任何其他更改**（网络或 Envoy 配置）；控制器约每秒重试两次，每次重试都会调用 ELB for Envoy API | Gateway 上的 `FailedDeployModel` Warning 事件 | [控制器：AWS 集成](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl) |

**健康检查**分为两件不同的事。服务会通过注入的管理扩展检查自己的节点，这些扩展无法由你配置。目标健康状况由你的 Envoy 配置（或 Envoy Gateway 策略）定义；如果没有配置主动检查，Envoy 只能通过 xDS 更新以及异常值检测（如果已启用）发现故障端点。

## 11. 区域、定价和配额

<a id="regions-pricing-quotas"></a>

**正式发布时提供的区域（14 个**）：美国东部（弗吉尼亚北部）、美国东部（俄亥俄）、美国西部（俄勒冈）、欧洲（爱尔兰）、欧洲（法兰克福）、欧洲（斯德哥尔摩）、欧洲（西班牙）、亚太地区（悉尼）、亚太地区（香港）、亚太地区（东京）、亚太地区（新加坡）、亚太地区（孟买）、亚太地区（马来西亚）和亚太地区（泰国）（[What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)）。**亚太地区（首尔）`ap-northeast-2` 不在列表中**；截至 2026 年 12 月 15 日，AWS 区域可用性数据也报告称，CloudFormation 资源 `AWS::ElasticLoadBalancingProxy::Proxy` 在 `ap-northeast-2` 不可用。今天，位于首尔的 EKS 集群无法在同一区域内使用该服务。

**定价模型**（[ELB 定价](https://aws.amazon.com/elasticloadbalancing/pricing/)）：每个代理按小时收费（不足一小时按一小时计费，从代理状态变为 `active` 开始，直到你请求删除代理），另收 LCU 费用，**每分钟**测量一次，并按以下四个维度中数值最高的一个计费：

| 维度 | 1 LCU |
|---|---|
| 处理字节数 | 每小时 1 GB |
| 流量数 | 每分钟 3,000 个流量（已建立的 TCP 连接，或在过去 60 秒内使用过的独立会话） |
| 计算资源 | 0.05 vCPU，标准化为标准 vCPU |
| 内存 | 0.1 GiB |

定价页面指出，自定义过滤器、外部授权和 Wasm 会增加每个请求使用的 vCPU，计算资源可能成为数值最高的维度。页面示例使用美国东部（俄亥俄）的费率：**每小时 $0.0275**，每 LCU **$0.01**；请查看你所在区域的价格。

### 示例：`ext_authz` 过滤器对账单的影响

假设在美国东部（俄亥俄）使用一个代理，添加授权前每小时处理 1.5 GB 数据、每分钟 2,400 个流量、使用 0.08 vCPU 和 0.09 GiB；每个请求添加一次 `ext_authz` 调用后使用 0.16 vCPU（这是一个演算场景，并非测量结果）：

| | 字节数 | 流量数 | 计算资源 | 内存 | 计费 LCU | 每小时总额 |
|---|---|---|---|---|---|---|
| 添加前 | 1.5 | 0.8 | 1.6 | 0.9 | 1.6（计算资源） | $0.0275 + 1.6 × $0.01 = $0.0435 |
| 添加后 | 1.5 | 0.8 | 3.2 | 0.9 | 3.2（计算资源） | $0.0275 + 3.2 × $0.01 = $0.0595 |

按 30 天（720 小时）计算，该代理的费用约为 $31.32，而不是 $42.84。重点在于计费维度，而不是金额：扩展占用资源成为主要因素后，决定成本的是每个请求消耗的 CPU，而不是流量量；`ext_authz` 服务自身的计算资源费用另行计费。

**配额**（[配额](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)）：

| 配额 | 默认值 | 可调整 |
|---|---|---|
| 每个账户每个 Region 的代理数 | 25 | 是 |
| 每个代理的可用区数 | 至少 2 个 | 否 |
| 配置文件大小 | 128 KB | 否 |
| 配置归档大小 | 压缩后 10 MB，未压缩 50 MB | 否 |
| 配置归档条目数 | 50 | 否 |
| 每个代理的 ACM 证书数 | 25 | 是 |
| 每个 ACM 证书对应的代理数 | 100 | 否 |
| 每个 AWS WAF Web ACL 对应的代理数 | 100 | 是 |

使用 Envoy Gateway 提供方时，每个未合并的 Gateway 都对应一个代理，因此，对于多团队集群，每个 Region 25 个代理是一个规划参考值；合并 Gateway 模式则以每个 GatewayClass 共用一个代理作为交换。

## 12. 桌面练习：编写迁移决策记录

<a id="desk-exercise"></a>

**场景。**`us-east-1` 中的 EKS 团队使用自行管理的 Envoy Gateway，为 orders API 提供 ingress。自定义 gRPC `ext_authz` 服务用于验证合作伙伴令牌，并检查调用方的源 IP 是否在合作伙伴允许列表中。流量仅通过 CloudFront 从内部进入：CloudFront → VPC 源站 → 内部 NLB（由 AWS Load Balancer Controller 创建）→ Envoy Pod。访问日志写入 stdout，并由节点代理抓取。一个 `BackendTrafficPolicy` 使用全局速率限制。平台团队希望停止为 Envoy 打补丁，并请你对 ELB for Envoy 作出是否可行的决定。

**编写一份决策记录**，包含以下部分：

1. **背景**：当前路径，以及团队希望停止做什么。
2. **是否可行的标准**：每项都应是可回答是或否的问题，并注明提供答案的页面。
3. **验证证据**：在生产流量迁移前，你会从哪里收集什么证据。
4. **回滚触发条件**：可测量的条件及相应操作。
5. **决定和复查日期**。

### 示例答案（一种可接受的记录）

| # | 标准 | 结论 | 是否构成阻碍？ |
|---|---|---|---|
| 1 | 代理能否在保持内部模式的同时，通过 VPC 源站放在 CloudFront 后面？ | 没有文档说明：VPC 源站只列出 ALB、NLB 和 EC2（第 5 节） | **是**，会阻碍边缘路径迁移 |
| 2 | 该 Region 是否提供此服务？ | `us-east-1` 属于 14 个正式发布区域之一 | 否 |
| 3 | 所有扩展是否都通过两个验证阶段？ | `ext_authz` 不在不支持列表中，但构建版本可能缺少扩展；必须在非生产代理上通过 `envoy --mode validate` 验证 | 验证前尚未确定 |
| 4 | 授权逻辑是否依赖客户端 IP？ | 是（合作伙伴允许列表）；后端在 `X-Forwarded-For` 中看到的是 AWS 所有的地址 | **是**，直到允许列表改用令牌声明或移至边缘 |
| 5 | 是否使用文件或 stdout 访问日志？ | 是；必须迁移到 OpenTelemetry 或 ALS 接收端，并确保安全组允许访问收集器 | 完成变更后不构成阻碍 |
| 6 | 是否使用全局速率限制？ | 是；必须改用 `type: Local` 并接受按实例计数 | 完成变更后不构成阻碍 |
| 7 | Pod IP 是否可在 VPC 中路由？新安装是否禁用了 EG leader election？ | 使用 VPC CNI，可以路由；需要在第二个安装中禁用 leader election | 否 |
| 8 | Envoy Gateway 版本是否处于控制器文档列出的版本组合中？ | 课程示例使用 1.9.2；控制器 v1.0.0 需要 v1.10 | 升级后不构成阻碍 |
| 9 | NLB 是否使用静态 IP、PrivateLink 或 Global Accelerator？ | 否 | 否 |

**决定**：对于边缘路径，**不应迁移**（标准 1 和 4）。可以有条件地**在单独的 VPC 内部 Gateway 上开展试点**，供内部调用方使用，并收集下列证据。每季度或 AWS 宣布支持 VPC 源站时，重新查看 CloudFront VPC 源站页面和 ELB for Envoy 用户指南。

**试点验证证据**（收集证据，不要凭假设）：

- 对 Envoy Gateway 生成的精确 bootstrap（包括 `ext_authz` 过滤器），记录 `CreateProxy` 或 `UpdateProxyConfiguration` 的结果和代理的 `active` 状态，并确认没有 `InvalidCustomerConfigurationContents` 原因。
- 应用程序日志显示每个代理 ENI 都通过 TCP 18000 与 Envoy Gateway 建立了 xDS 流。
- 收集 7 天的 `HTTPCode_Downstream_*` 和 `HTTPCode_Upstream_*` 基线，以及以毫秒为单位的 `UpstreamResponseTime`，并与旧路径的 Envoy 统计信息比较：HTTP connection manager 中的 `downstream_rq_5xx` 和 `downstream_rq_total`，以及集群的 `upstream_rq_time`，两者也都以毫秒为单位；两边使用相同的统计值（例如平均值）。内部 NLB 报告流量、字节数、连接和目标健康指标，不报告 HTTP 状态类别或响应时间，因此无法提供 HTTP 基线；无需进行单位转换（只有旧路径使用 ALB 且 `TargetResponseTime` 以秒为单位时才需要转换）。
- 从 `ext_authz` 服务自身的日志中检查授权判定，确认一组固定的允许和拒绝令牌均得到预期结果。
- 审查安全组：前端源只能是内部客户端 CIDR（不得包含 `0.0.0.0/0`），不得使用面向互联网的地址，也不得使用公共 IP。
- 端到端观察一次计划内的配置更新（60 秒排空），并检查长连接 gRPC 流的重连行为。

**回滚触发条件**：在任何 DNS 权重调整步骤中，如果代理的 5XX 率（`HTTPCode_Downstream_5XX_Count` / `RequestCount`）连续 10 分钟超过旧路径 Envoy 统计信息中的 5XX 率（`downstream_rq_5xx` / `downstream_rq_total`）且超出双方约定的幅度（例如 0.5 个百分点），或任何授权判定与预期测试集不符，则将新记录的权重设为 0，并保持旧 Gateway 不变。第一次调整权重前，应将执行命令及其负责人写入记录。

## 13. 交付物和完成标准

| 交付物 | 完成标准 |
|---|---|
| 责任图 | 请求路径中的每个方框都标明由 AWS、平台团队或应用团队负责，并注明对应说明页面；Envoy CVE 补丁归因于 What's New 帖子和常见问题，操作系统补丁归因于用户指南 |
| 配置审计 | 根据第 3 节和第 6 节，将现有 bootstrap 或 Envoy Gateway 配置中的每项标记为保留、更改或移除 |
| 网络审查 | 内部寻址；明确设置 `ingressCidrs`，或使用仅包含私有源的自有安全组；没有公共 IP；明确说明 CloudFront VPC 源站差距 |
| 决策记录 | 包含来源的是否可行表、证据清单、注明负责人的回滚触发条件、决定和复查日期 |
| 成本说明 | 根据定价页面所列维度，说明预计哪个维度会主导 LCU 计费及原因 |

当你能够根据资料说明 AWS 会为哪些内容打补丁、你仍需负责什么、配置如何到达代理、配置无效或控制平面不可用时会发生什么、为何 Envoy Gateway 迁移需要并行进行、为何课程中的 CloudFront 边缘路径目前无法接入该产品，以及哪些区域提供该产品时，你就完成了本章。然后完成[测验](../quizzes/networking/08-elb-for-envoy-quiz.md)。

<a id="measured-tokyo"></a>

## 附录：东京 Region 已发布的测量结果——它在多大程度上可以替代 Istio ingress gateway

> **re:Invent 2026 系列 · 第 26 部分**\
> **来源**：[ELB for Envoy 与 Istio Ingress Gateway](https://blog.atomai.click/elb-envoy-istio-gateway/)（2026 年 11 月 26 日发布，2026 年 12 月 27 日更新）及其[公开原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/elb-envoy-tokyo)\
> **范围**：此处的数字是该文章中的测量结果、翻译内容和本地复现结果。本章未重新测量这些数据，东京的结果也不能推广到其他 Region、版本或负载。

测量的入口路径为 `CloudFront → 内部 NLB → 内部 ELB for Envoy`；Envoy 1.40 分别将流量发送到 EC2 上的 HTTP 服务器、ECS Fargate 任务和 EKS 1.37 上的 Pod（Istio 1.30.2 sidecar）。正如[第 5 节](#edge-gap)所述，截至 2026 年 12 月 15 日，本章查阅的 AWS 文档没有说明可以在代理前放置 NLB。应将其视为观察到的行为，而不是受支持的设计。

### 结果和证据类型

| 项目 | 配置 | 结果 | 证据 |
|---|---|---|---|
| 路径前缀重写、标头 `add`/`set` | 路由 | 三个后端均收到相同的路径和标头值 | 已测量 |
| ingress 本地限制（每个目标 16 个请求） | `local_ratelimit` | 三个后端都收到 200 × 4 和 429 × 12 | 已测量 |
| 权重 60:30:10，120 个请求 | `weighted_clusters` | 70 / 35 / 15 | 已测量 |
| 权重 10:30:60，120 个请求 | `weighted_clusters` | 10 / 33 / 77 | 已测量 |
| 路由更新 | 只替换配置归档（ZIP） | 响应从 `v1` 变为 `v2`；唯一更改的属性是 `Proxy.ConfigurationArchive`。未测量应用时长 | 已测量 |
| 通过外部 RLS 实现共享限制 2 | HTTP ratelimit 过滤器 | 两个代理实例共处理 24 个请求：200 × 2、429 × 22 | 已测量 |
| Gateway API → xDS 转换 | Envoy Gateway 1.10 `egctl x translate` | 90:10 权重、重写、3 秒超时、直接响应和每秒 100 个令牌的积分池 | 离线转换 |
| 后端 mTLS | `BackendTLSPolicy` + `clientCertificateRef` | 权重为 95:5，且只有 Green CA 错误时，200 个请求中有 10 个发往 Green 的请求返回 503，Green 应用未收到任何请求 | **本地 Envoy 1.40.0** |

权重表示每个请求的选择比例，因此 120 个请求不会严格按 72:36:12 分配。未测量托管代理上 mTLS 的证书传递和轮换。

### 使用 `STRICT_DNS` 按 Ready Pod 数量分配流量

如果目标是让每个 Pod 平均分担流量，而不是让每个站点获得固定份额，则在一个集群中配置两个无头 Service 名称。预期份额为：`站点中 Ready Pod 数 / 所有 Ready Pod 数`。

```yaml
name: hybrid-demo
type: STRICT_DNS
lb_policy: ROUND_ROBIN
dns_lookup_family: V4_ONLY
dns_refresh_rate: 2s
connect_timeout: 2s
load_assignment:
  cluster_name: hybrid-demo
  endpoints:
    - lb_endpoints:
        - endpoint:
            address:
              socket_address: {address: fixed-site.order.svc.cluster.local, port_value: 8080}
        - endpoint:
            address:
              socket_address: {address: elastic-site.order.svc.cluster.local, port_value: 8080}
```

当固定站点有一个 ECS 任务，EKS 有一个 Pod 时，流量分配为 60:60；将 EKS 扩到三个 Pod 后，任务收到 30 个请求，每个 Pod 也各收到 30 个请求。这要求代理能够访问两侧的 Pod IP，能够解析集群 DNS 名称，并能获取每个 Ready 地址。未测量数百个 Pod 时的 DNS 响应大小和站点间延迟。若要控制站点本身的流量比例，应保留独立的上游，并使用 `weighted_clusters`。

### 不会止步于 ingress 的策略

| 需求 | 为什么仅靠 ingress 代理做不到 | 选项 |
|---|---|---|
| 原样应用 Istio CRD | 它不会读取 CRD，也不提供控制平面 | 使用 Gateway API + Envoy Gateway，或自行编写 xDS |
| 针对每个目标 Pod 单独限流 | 选择 Pod 之前就已在 ingress 消耗令牌 | 在 `SIDECAR_INBOUND` 上使用 sidecar `local_ratelimit` |
| 网格中使用 `STRICT` mTLS 的后端 | 不会自动签发工作负载证书 | 提供网格信任的证书，或通过集群内 Istio gateway |
| 使用 EKS 集成时进行全局限流 | 远程提供方不支持 | 自行配置代理并调用外部 RLS |

在针对每个 Pod 设置 100 TPS 的 `EnvoyFilter`（`max_tokens: 100`，每秒补充一次）的测试中，向两个 Pod 各发送 140 个请求，第一波中分别有 107 个和 102 个请求返回 200。令牌桶并不是一个能限制每个 1 秒区间请求数的滑动窗口，因此如果上限是硬性要求，应留出余量。

### 自有 xDS 服务器的身份验证和授权

以下设计规则来自该文章及其 [xDS 身份验证指南](https://blog.atomai.click/elb-envoy-xds-auth-guide/)。它们是在本地 Envoy 1.40.0 和 go-control-plane v0.14.0 上复现的，不是在托管代理上复现的。

- 为每个代理签发不同的客户端证书，将证书放入配置归档并使用 `watched_directory` 加载。归档中包含私钥，因此应将 `elasticloadbalancing:GetProxyConfigurationContents`（`includeConfigArchive`）权限与元数据读取权限分开。文章于 2026 年 11 月 27 日核对的 `ElasticLoadBalancingReadOnly`（v3）中的 `Get*` 权限包含此操作，因此可考虑使用客户管理的 KMS 密钥，并设置明确的 `Deny`。
- 对于**每个携带 `node` 的请求**，都要将证书 SAN 与 `node.cluster` 进行匹配。代理会自行声明 `node` 值。
- 对 SotW 和 Delta xDS 应用相同授权，并拒绝你未使用的那一种。
- 在部署管线中，拒绝引用控制平面集群（`xds_cluster`）的路由。安全组作用于整个代理，无法区分 xDS 连接和普通上游连接。
- 已打开的 ADS 流在证书轮换后仍会继续使用旧证书。在 gRPC 服务器上同时设置 `MaxConnectionAge` 和 `MaxConnectionAgeGrace`，并在重叠期间接受新旧两种证书。

## 参考资料

AWS：ELB for Envoy

- [What's New：Elastic Load Balancing for Envoy 已正式推出](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)（2026 年 11 月 25 日；Nitro 隔离、CVE 补丁、14 个 Region）
- [ELB for Envoy 产品页面](https://aws.amazon.com/elasticloadbalancing/elbproxy/)（单租户架构、默认启用 VPC 加密、Health Dashboard 版本通知）
- [什么是 ELB for Envoy？](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)（输入项、责任、功能）
- [代理的工作方式](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)（架构、子网、安全组、状态、`action-required` 原因、IP 地址类型、DNS 名称、连接跟踪超时）
- [Envoy 配置](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html)，[代理如何运行 Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)（版本、bootstrap 字段、验证、归档、热重启和排空、xDS、注入元素）
- [Envoy 配置限制和不支持的功能](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)
- [从代理调用 Lambda 函数](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html)
- [使用 AWS WAF 保护代理](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)
- [使用客户管理的密钥加密代理配置](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html)
- [使用 ACM 证书终止 TLS](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)
- [代理指标](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html)，[查看代理指标](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html)（`AWS/ProxyELB` 命名空间、`LoadBalancer` 维度），[代理日志](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html)，[排查 ELB for Envoy 问题](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/troubleshooting.html)
- [ELB for Envoy 配额](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)
- [在 Kubernetes 中使用 ELB for Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html)，[概述](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)，[入门指南](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)
- [Elastic Load Balancing 常见问题](https://aws.amazon.com/elasticloadbalancing/faqs/)（ELB for Envoy 部分：两年版本支持、带回滚的滚动更新）
- [Elastic Load Balancing 定价](https://aws.amazon.com/elasticloadbalancing/pricing/)（ELB for Envoy 的 LCU 计费维度和示例）

AWS：Envoy Gateway 控制器（aws/elb-envoy-remote-infra-provider，v1.0.0 文档）

- [仓库](https://github.com/aws/elb-envoy-remote-infra-provider)，[在线文档](https://aws.github.io/elb-envoy-remote-infra-provider/)
- [工作原理](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)，[兼容性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)，[从集群内 Envoy 迁移](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md)，[安全组](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md)，[API 参考](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)，[可观测性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md)，[AWS 集成](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md)，[故障排查](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md)

AWS：相关服务

- [Amazon CloudFront 开发人员指南：使用 VPC 源站限制访问](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)（受支持的源站资源、排除 GWLB、NLB 安全组要求）
- [Network Load Balancer 的 CloudWatch 指标](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-cloudwatch-metrics.html)（流量、吞吐量、连接、TLS 和目标健康指标；没有 HTTP 状态类别）

Envoy 和 Envoy Gateway

- [Envoy：xDS REST 和 gRPC 协议](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol)（管理服务器无法访问时，最后一份已知配置会持续生效）
- [Envoy：健康检查](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)（按上游集群进行主动检查，通过异常值检测进行被动检查），[命令行选项](https://www.envoyproxy.io/docs/envoy/latest/operations/cli)（`--concurrency`），[Wasm 配置](https://www.envoyproxy.io/docs/envoy/latest/api-v3/extensions/wasm/v3/wasm.proto)（运行时名称），[集群统计信息](https://www.envoyproxy.io/docs/envoy/latest/configuration/upstream/cluster_manager/cluster_stats)（`upstream_rq_time`，单位为毫秒），[HTTP connection manager 统计信息](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_conn_man/stats)（`downstream_rq_5xx`、`downstream_rq_total`）
- 延伸阅读；本章具体论述未将其作为来源：[Envoy 热重启](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/hot_restart)、[连接排空](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/draining)、[外部授权过滤器](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_authz_filter)
- [Envoy Gateway v1.10.0 API 类型](https://github.com/envoyproxy/gateway/tree/v1.10.0/api/v1alpha1)（`infrastructure.type: Remote`、`SecurityPolicy.extAuth`），[外部授权任务](https://gateway.envoyproxy.io/docs/tasks/security/ext-auth/)，[兼容性矩阵](https://gateway.envoyproxy.io/news/releases/matrix/)

标准

- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html)（示例中使用的私有地址空间）
