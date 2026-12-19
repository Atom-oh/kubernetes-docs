# Linkerd

> **最后更新**：2026年12月14日 · 已使用 edge-26.10.1 检查公开 CLI 示例

上游项目发布 edge 构建版本；稳定版发行版及其支持生命周期由供应商提供。Linkerd 2.20 是一个功能里程碑，并非下载的 CLI 所使用的通用版本字符串。请选择确切的发行版/版本，并检查其与 Kubernetes 和 Gateway API 的兼容性。此处当前的公开示例为 edge-26.10.1（proxy v2.370.0），于2026年10月5日发布。edge-26.9.1 修复了多集群环境中对远程凭证 exec-auth-provider 的接受问题，以及可重试的目标 IP 冲突处理问题。请参阅[发行说明](https://github.com/linkerd/linkerd2/releases/tag/edge-26.10.1)和[发布模型](https://linkerd.io/releases/)。

以下条目保留了历史版本背景。edge-26.8.2 测试过的最高 Kubernetes 版本，并不会自动扩展稳定版供应商发行版的支持矩阵。

### 2026年12月更新：联邦信任锚简化多集群信任

2026年12月10日，CNCF 博客发布了[联邦信任锚：简化 Linkerd 多集群信任和证书轮换](https://www.cncf.io/blog/2026/12/10/federated-anchors-simplifying-linkerd-multicluster-trust-and-certificate-rotation/)。常见的多集群模型使用一个共享信任锚和每个集群各自的身份签发者；每当信任锚轮换时，就必须让每个集群中的信任包副本保持同步。该文章提出了联邦信任锚模式，利用身份签发者 Secret 本身也是一个可以容纳多个证书的证书包这一特点：每个集群都有自己的集群信任锚和身份签发者，并在身份签发者之前加入该集群的信任锚。这样，信任锚轮换就可以按照单集群轮换流程进行，而无需逐一操作每个集群。这是一篇介绍运维模式的文章，并非新版本或功能标志。

### 2026年12月更新：edge-26.12.1

edge-26.12.1 于2026年12月4日发布，修复了注入补丁元数据值的 JSON 转义问题；在目标流被拆除时保留联邦端点；在目标控制器中处理 Server 删除墓碑；使注入过程继承命名空间中的 beta 原生 sidecar 注解；并将构建使用的 Go 版本升级到 Go 1.26.11。详情请参阅[发行说明](https://github.com/linkerd/linkerd2/releases/tag/edge-26.12.1)。

### 2026年11月更新：edge-26.11.3

edge-26.11.3 于2026年11月27日发布，是一个偏维护性质的 edge 版本。它包含两项目标控制器修复（在流被拆除时保留联邦端点，以及处理 Server 删除墓碑），为注解中的格式错误端口添加了 Kubernetes 级别的警告，将构建使用的 Go 版本升级到 Go 1.26.11，并更新了依赖项。详情请参阅[发行说明](https://github.com/linkerd/linkerd2/releases/tag/edge-26.11.3)。

### 2026年10月更新：edge-26.10.2

edge-26.10.2 于2026年10月29日发布。此版本增大了策略控制器的 gRPC HTTP/2 连接窗口，以避免出现 GOAWAY；确保连接 tap API 服务器的客户端提供 TLS；随附 proxy v2.372.0；将构建使用的 Go 版本升级到 Go 1.26.9；并将 proxy-init 升级到 v2.4.11、将 CNI 插件升级到 v1.7.1。详情请参阅[发行说明](https://github.com/linkerd/linkerd2/releases/tag/edge-26.10.2)。

### 2026年8月更新：edge-26.8.4

edge-26.8.4 于2026年8月25日发布。此版本在不透明协议处理过程中增加了对 nil ExternalWorkload 的保护，使策略控制器与集群协商 TLSRoute API 版本，并将 Go 版本升级到 1.26.7。详情请参阅[发行说明](https://github.com/linkerd/linkerd2/releases/tag/edge-26.8.4)。

### 2026年8月更新：edge-26.8.2（支持 Gateway API 1.5.1）

edge-26.8.2 于2026年8月14日发布，新增对 Gateway API 1.5.1 的支持（通过 linkerd-kubert 0.27.0），并将测试过的最高 Kubernetes 版本提升到 1.36。此版本还包含稳定性修复：移除了目标控制器中重复的 Job informer，并使策略控制器在其租约监视任务终止时退出。详情请参阅[发行说明](https://github.com/linkerd/linkerd2/releases/tag/edge-26.8.2)。

### 2026年7月更新：edge-26.7.1（禁止向未定义的 Service 端口发送请求）

edge-26.7.1 的 GitHub 发行版于2026年7月21日发布。此版本包含一项会改变行为的修复：即使存在 ServiceProfile，也会拒绝发往目标 Service 未声明端口的请求。升级前请检查实际的 Service 端口声明。此版本还新增了 Gateway API 安装检查。请参阅[发行说明](https://github.com/linkerd/linkerd2/releases/tag/edge-26.7.1)。

## 概述

Linkerd 是一个已从 CNCF 毕业、采用 Rust 数据平面代理的服务网格。CNCF 记录显示，该项目于2016年首次提交代码，并于2021年毕业。请根据实际工作负载评估其运维模式、协议支持和资源使用情况，而不要把“简单”或“轻量”当作保证。

### 核心价值主张

| 能力 | 需要验证的内容 |
|---|---|
| 默认工作负载 mTLS | 两端都已加入网格，且流量没有绕过代理；未加入网格的明文流量需要明确的授权策略 |
| Rust 代理 | 在预期连接数和流量下的内存/CPU requests、limits 和使用量 |
| HTTP/gRPC 路由 | 支持的 Gateway API 类型、挂载方式和协议检测 |
| 运维 | 证书生命周期、高可用、升级兼容性和扩展归属 |
| 性能 | 针对特定工作负载测量延迟/错误/负载；不存在通用的 10MB 或亚毫秒级承诺 |

## Linkerd 架构概述

| 组件 | 作用 |
|---|---|
| Destination 和策略控制器 | 发现端点，并向代理分发路由/授权策略 |
| Identity | 验证身份请求，并使用配置的信任凭证签发短期工作负载证书 |
| Proxy Injector | 修改符合条件的新建 Pod，以添加代理 |
| linkerd-proxy | 拦截已配置的 TCP 流量，对符合条件的网格路径进行身份验证/加密，并提供受支持的 L7 行为 |
| 可选扩展/后端 | Viz 指标/仪表板、多集群集成，以及单独配置的跟踪数据收集/存储 |

此架构并不意味着内存占用或延迟开销固定不变。请针对所选工作负载和配置测量这些属性。

## 服务网格对比

| 方面 | Linkerd | Istio | Cilium |
|---|---|---|---|
| 数据平面 | Rust sidecar | Envoy sidecar，或 ztunnel 加 waypoints | 使用 eBPF 网络，并通过 Envoy 提供受支持的 L7 功能 |
| HTTP 路由 | Gateway API 路由；仍支持用于早期工作流的 ServiceProfiles | Istio API 或受支持的 Gateway API 挂载方式 | Gateway API 以及 Cilium 策略/控制器功能 |
| 安全 | 符合条件且已加入网格的 TCP 对等端之间自动使用 mTLS；其他来源由授权控制 | 自动 mTLS、入站强制执行和授权是不同的控制机制 | 必须分别评估对等身份验证和有效载荷加密 |
| 可观测性 | 代理指标以及已配置的 Viz/其他后端 | 按模式提供遥测数据，并搭配已配置的后端 | Hubble 以及已配置的 L7/指标后端 |
| 多集群 | 镜像/联邦，以及明确配置的信任/网络 | 受支持的、因拓扑而异的网格配置 | ClusterMesh 及其平台/网络要求 |
| 选择 | 测试所需功能和运维要求 | 测试所需功能和运维要求 | 测试所需功能和运维要求 |

SMI TrafficSplit 是一种旧版工作流，并不能完整描述当前 Linkerd 的路由能力。Linkerd 可以通过 Gateway API 根据请求属性路由 HTTP/gRPC 流量。如果没有可复现的工作负载和带版本信息的测量结果，就无法对固定内存占用、p99 延迟和人员配置/复杂度排名进行比较。

## 何时选择 Linkerd

如果 Linkerd 的默认 Kubernetes 集成、工作负载身份以及受支持的 HTTP/gRPC/TCP 行为符合应用需求，那么它值得考虑。请在真实负载下对资源效率和延迟进行基准测试，并规划 CA 轮换、访问策略和升级。仅有自动传输加密，并不构成完整的零信任或合规计划。

选择网格之前，请验证其是否具备所需的路由/过滤/可扩展性功能。非 HTTP 协议可以通过 TCP 代理；但这不会为它们提供 HTTP 级别的路由或指标。服务器优先/空闲连接可能需要配置不透明端口或 appProtocol；应用发起的 TLS 对 HTTP 检查仍然是不透明的。不透明流量仍会经过代理；跳过的端口则会绕过代理。

可通过[网格扩展](https://linkerd.io/docs/tasks/adding-non-kubernetes-workloads/)集成 VM 和物理机，包括注册 ExternalWorkload 以及外部身份/引导流程。这并非绝对不受支持。网络连通性、DNS、代理安装和信任设计都会带来普通 Pod 注入之外的额外要求；上游教程中的引导捷径并非生产环境设计。

## 文档结构

| 文档 | 说明 |
|---|---|
| [安装和设置](01-installation.md) | 确切的发行版/兼容性、CLI/Helm、信任凭证、高可用和扩展 |
| [架构](02-architecture.md) | 控制器、代理和证书层级 |
| [流量管理](03-traffic-management.md) | Gateway API、旧版 ServiceProfiles、重试/超时和流量拆分 |
| [安全](04-security.md) | mTLS 边界、授权和 CA 轮换 |
| [可观测性](05-observability.md) | 指标、Viz、外部后端和跟踪 |
| [多集群](06-multi-cluster.md) | 镜像/联邦、网络路径、信任和凭证 |
| [最佳实践](07-best-practices.md) | 运维验证、性能和故障排查 |

## 快速入门

### 1. 选择 CLI 和先决条件

根据所选的操作系统/架构和确切发行版，遵循[安装指南](01-installation.md)。确认 CLI 输出与预期发行版一致；不要假定未固定版本的安装程序会生成较旧的稳定版本。Gateway API CRD 是先决条件，安装的 CRD 包必须与所有使用它的控制器兼容。

```bash
linkerd version --client
kubectl config current-context
kubectl get crd httproutes.gateway.networking.k8s.io   -o 'jsonpath={.metadata.annotations.gateway\.networking\.k8s\.io/bundle-version}'
linkerd check --pre
```

### 2. 渲染、审核并安装

对于使用所选 CLI 和先决条件搭建的新受控实验环境，CLI 会渲染清单：

```bash
set -euo pipefail
linkerd install --crds > linkerd-crds.yaml
# Review CRD ownership/version before applying.
kubectl apply -f linkerd-crds.yaml
linkerd install > linkerd-control-plane.yaml
# Review trust credentials and deployment settings before applying.
kubectl apply -f linkerd-control-plane.yaml
linkerd check
```

默认 CLI 设置会生成有效期有限的信任凭证。这并不是现成的共享信任多集群设置。对于可重复的长期安装，请遵循文档说明的 Helm/CA 生命周期流程。本次审核检查了离线渲染和 CLI 语法，并未进行实际安装。

### 3. 添加目标应用

对于现有的目标命名空间和 Deployment，请将 my-app 的两个名称都替换为实际目标：

```bash
kubectl annotate namespace my-app linkerd.io/inject=enabled
kubectl -n my-app rollout restart deployment/my-app
kubectl -n my-app rollout status deployment/my-app
linkerd check --proxy -n my-app
```

如果现有注解与目标值冲突，请先审核，不要自动覆盖。只有新建的 Pod 才会注入代理；滚动重启需要遵循工作负载的就绪性/容量保护措施。也可以对经过审核的应用清单执行手动注入；不要一概将每个运行中的 Deployment 都导出后再通过 inject/apply 流程重新部署。

### 4. 按需添加 Viz

```bash
linkerd viz install > linkerd-viz.yaml
# Review the extension's backend, resources and retention.
kubectl apply -f linkerd-viz.yaml
linkerd viz check
linkerd viz dashboard
```

Viz 是可选组件，需要单独管理其生命周期。其默认指标设置并不是适用于所有生产环境的保留策略/高可用设计。

## 检查 Linkerd 组件状态

```bash
# Core installation/control-plane checks.
linkerd check
# Data-plane proxy checks in the selected namespace.
linkerd check --proxy -n my-app
# Requires the configured Viz extension.
linkerd viz stat deploy -n my-app
linkerd viz tap deploy/my-app -n my-app
```

Tap 可以观察受支持的 HTTP 请求事件；它不能证明每条 TCP 路径、每个数据包或每个加密边界的情况。

## 核心概念

### 数据平面代理

Rust 编写的 linkerd-proxy 与已加入网格的工作负载并行运行。它处理已配置的 TCP 路径；跳过的端口、未加入网格的端点和平台限制都必须另行检查。L7 行为需要可见/可检测的 HTTP。请测量资源使用量和延迟，不要假定每个 Pod 的占用恒定不变。

### 服务发现

Destination 和策略组件会监视 Service/端点状态并提供路由信息。ServiceProfiles 和 Gateway API 是不同的配置路径，其优先级和功能支持因版本而异。请确保每个目标 Service 端口都已声明；请参阅上文的历史重大变更说明。

### 自动 mTLS

文档说明的默认工作负载证书有效期为24小时，并会自动续期。身份与 Pod 的 ServiceAccount 绑定，而不是为每个 Pod 分配唯一身份。信任锚和签发者凭证有各自的生命周期；默认情况下，CLI 生成的凭证会在一年后过期，因此需要提前规划轮换。

已加入网格的 TCP 对等端之间使用 mTLS，但与未加入网格的对等端之间的流量以及跳过的端口不在此自动保护范围内。默认入站策略允许未加入网格的明文流量；如果必须拒绝这类流量，请使用授权策略。多集群通信需要共享信任和明确的连通性配置。

## 后续步骤

1. [安装和设置](01-installation.md)
2. [架构](02-architecture.md)
3. [安装测验](../../quizzes/service-mesh/linkerd/installation.md)、[架构测验](../../quizzes/service-mesh/linkerd/architecture.md)、[流量测验](../../quizzes/service-mesh/linkerd/traffic-management.md)
4. [安全测验](../../quizzes/service-mesh/linkerd/security.md)、[可观测性测验](../../quizzes/service-mesh/linkerd/observability.md)、[多集群测验](../../quizzes/service-mesh/linkerd/multi-cluster.md)

## 参考资料

- [Linkerd 文档](https://linkerd.io/docs/overview/)
- [发布渠道](https://linkerd.io/releases/)和[安装](https://linkerd.io/docs/tasks/install/)
- [Gateway API](https://linkerd.io/docs/features/gateway-api/)和[请求路由](https://linkerd.io/docs/features/request-routing/)
- [自动 mTLS 及注意事项](https://linkerd.io/docs/features/automatic-mtls/)和[TCP/协议处理](https://linkerd.io/docs/features/protocol-detection/)
- [CNCF 项目记录](https://www.cncf.io/projects/linkerd/)
- [Linkerd GitHub](https://github.com/linkerd/linkerd2)、[社区](https://slack.linkerd.io/)、[Buoyant 博客](https://buoyant.io/blog)
