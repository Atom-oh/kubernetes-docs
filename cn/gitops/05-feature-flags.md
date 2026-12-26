# 功能标志与 OpenFeature

> **评审基线**：flagd 0.16.3、OpenFeature Operator 0.9.4、Flagger 1.45.0；SDK 版本在各自示例中固定
> **最后更新**：2026年12月19日

功能标志将代码部署与运行时功能开放分离。本指南介绍 OpenFeature、flagd、Kubernetes Operator 配置、SDK 集成和 GitOps 工作流。变更取决于同步情况和使用者状态；它们不能保证立即回滚。

验证范围：四个 SDK 示例均在本地文件模式下编译/运行。在隔离的测试网络中检查了 flagd 原生 HTTP 评估和 Prometheus 指标。也检查了 Helm、Kustomize、数据模式和脚本。这些验证不涵盖真实 EKS 部署、应用镜像、所有 RPC/TLS 路径或生产负载。请根据实际环境调整部署 URL、镜像和策略。

---

## 目录

- [概述与学习目标](#overview-and-learning-objectives)
- [OpenFeature 架构](#openfeature-architecture)
- [在 Kubernetes 上运行 flagd](#flagd-on-kubernetes)
- [OpenFeature Operator](#openfeature-operator)
- [应用集成](#application-integration)
- [金丝雀发布与功能标志组合](#canary-release-and-feature-flag-combination)
- [GitOps 集成](#gitops-integration)
- [可观测性](#observability)
- [生产环境最佳实践](#production-best-practices)
- [参考资料](#references)

---

## 概述与学习目标

### 学习目标

完成本节后，你将能够：

- 说明功能标志在渐进式交付和持续部署中的作用
- 比较功能标志平台，并为你的环境选择合适的工具
- 使用 OpenFeature Operator 在 Kubernetes 上部署 flagd
- 在 Go、Java、Python 和 Node.js 应用中集成 OpenFeature SDK
- 将功能标志与金丝雀发布结合，采用更精细的发布策略
- 通过 GitOps 工作流将功能标志配置作为代码管理
- 使用 Prometheus 和 Grafana 监控标志评估

### 什么是功能标志？

功能标志（也称为功能开关或功能切换）是一种机制，可以让你在运行时启用或禁用功能，而无需部署新代码。其核心思想很简单：用检查标志值的条件语句包裹一段代码路径，并从外部控制该值。

```
if featureEnabled("new-checkout"):
    renderNewCheckout()
else:
    renderLegacyCheckout()
```

功能标志在软件交付中有几种不同用途：

| 类别 | 用途 | 生命周期 | 示例 |
|----------|---------|----------|---------|
| **发布标志** | 将部署与发布解耦 | 数天至数周 | 开发期间用标志隐藏尚未完成的功能 |
| **实验标志** | A/B 测试和数据驱动决策 | 数周至数月 | 向 10% 的用户展示定价页面的 B 版本 |
| **运维标志** | 运维控制和熔断 | 长期 | 用于非关键下游依赖的紧急关闭开关 |
| **权限标志** | 权益和访问控制 | 长期 | 仅向付费客户启用高级功能 |

功能开放不能替代身份验证或授权。禁用的代码仍可能存在于镜像中；标志不是机密存储，也不是访问控制边界。

### 渐进式交付中的功能标志

渐进式交付通过增加对新功能向哪些用户开放、何时开放的精细控制，扩展了持续交付。功能标志是这一模式的重要构建模块：

![工作负载发布与运行时功能开放是彼此独立的控制。](../.gitbook/assets/en-gitops-05-feature-flags-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-0.html)

代码仍遵循工作负载部署策略，例如滚动更新。功能标志则单独控制选择哪种应用行为。这与流量拆分方法（如金丝雀部署）有本质区别；后者控制请求命中哪个版本的 Pod。这两种技术相辅相成，详见[金丝雀发布与功能标志组合](#canary-release-and-feature-flag-combination)一节。

### 功能标志工具比较

应综合评估管理功能、运行时评估和特定语言的 Provider 支持。某种语言有可用的 Provider，并不意味着不同语言中的钩子、事件或定向语义完全相同。有关定价和合同功能，请查阅供应商的最新文档；本比较侧重于集成和运维责任。

| 工具 | 作用 | 集成和运维检查 |
|------|------|------------------------------------|
| flagd | 自行管理的评估与规则同步 | 配置数据源、RPC/进程内模式、Operator、可用性和可观测性 |
| [LaunchDarkly](https://launchdarkly.com/docs/sdk/openfeature) | 托管功能标志服务 | 检查各语言的 Provider、上下文/事件映射以及底层 SDK 功能 |
| [Flagsmith](https://docs.flagsmith.com/integrating-with-flagsmith/openfeature) | 托管或自托管标志平台 | 检查服务器端/网页端 Provider 的差异及语言覆盖范围 |
| [Harness FME](https://github.com/harness/developer-hub/tree/main/docs/feature-management-experimentation) | 功能管理与实验 | 检查从现有 Split 配置迁移的方式、Provider 和实验数据集成 |
| [Unleash](https://github.com/Unleash/unleash-openfeature-node-provider) | 基于 Unleash SDK 的 Provider 生态系统 | 检查上下文转换、粘性和可选功能；Node Provider 未实现跟踪 API |

本指南直接验证 flagd 路径，不测试商业账户连接，也不验证所有 Provider 之间的功能等价性。

### OpenFeature 标准

OpenFeature 是 CNCF 孵化项目，提供供应商中立、由社区驱动的功能标志评估 API。它通过定义适用于任何后端 Provider 的标准接口，解决供应商锁定问题。

OpenFeature 的主要优势：

- **供应商中立的 API**：迁移 Provider 配置和规则时，减少对评估调用的改动
- **一致的评估模型**：提供布尔值、字符串、数字和对象类型的标志，并使用统一的评估 API
- **钩子**：用于日志、指标、验证和跟踪的生命周期钩子
- **评估上下文**：传递给每次评估的结构化上下文（用户属性、环境信息）
- **多语言支持**：提供 Go、Java、Python、Node.js、.NET、PHP 等语言的官方 SDK

---

## OpenFeature 架构

### SDK 结构

OpenFeature SDK 采用分层架构，将评估 API 与标志管理后端分离：

![RPC 评估连接应用、SDK、Provider 和后端；键和规则需要单独迁移。](../.gitbook/assets/en-gitops-05-feature-flags-1.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-1.html)

### 核心组件

**评估 API**：应用代码交互的主要接口。它提供类型化评估方法（`getBooleanValue`、`getStringValue`、`getNumberValue`、`getObjectValue`）以及用于限定评估范围的 `Client` 抽象。

**Provider**：Provider 是一种具体实现，用于将 OpenFeature SDK 连接到特定的标志管理后端。任意时刻（每个域内）只有一个 Provider 处于活动状态，SDK 会将所有标志解析工作委托给它。

**评估上下文**：一组为标志评估提供上下文的键值属性。常见属性包括 `targetingKey`（用户 ID）、`email`、`region`、`environment` 和自定义属性。上下文会贯穿整个评估流程。

**钩子**：钩子会在标志评估生命周期的四个阶段进行拦截：

| 阶段 | 时机 | 常见用途 |
|-------|--------|-----------------|
| `before` | 评估之前 | 丰富上下文、验证输入 |
| `after` | 成功评估之后 | 记录指标、记录决策 |
| `error` | 评估失败时 | 错误报告、回退逻辑 |
| `finally` | 始终运行（类似 try/finally） | 清理、完成 span |

### Provider 模型

Provider 抽象可减少与后端的耦合。下面是示意接口，并非针对特定语言的实现契约；初始化、事件和上下文变更支持因 SDK 而异：

```
Provider Interface:
  - resolveBooleanValue(flagKey, defaultValue, context) -> ResolutionDetails
  - resolveStringValue(flagKey, defaultValue, context) -> ResolutionDetails
  - resolveNumberValue(flagKey, defaultValue, context) -> ResolutionDetails
  - resolveObjectValue(flagKey, defaultValue, context) -> ResolutionDetails
  - initialize(context) -> void
  - shutdown() -> void
```

在支持的情况下，切换 Provider 可以保留评估 API，但标志键、变体、定向规则、凭据、上下文语义和运维行为仍需迁移和测试。重新使用客户端前，请检查各 Provider 的构造函数并等待其就绪。请参阅下文完整的 [Go SDK](#go-sdk) 示例。该图展示的是 Provider 选择示例，并不表示 flagd 只能用于开发环境。

![Provider 选择和初始化示例；注册 Provider 不会迁移配置或运维行为。](../.gitbook/assets/en-gitops-05-feature-flags-2.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-2.html)

### 评估流程

成功路径依次执行 Before、Provider 解析、After 和 Finally。Before、Provider 解析或 After 中发生错误时，会先进入 Error 路径，再执行最终处理。当前 Go 接口中的 Finally 会接收评估详情。

![成功和错误路径依次经过 Before、Provider、After、Error 和 Finally 钩子。](../.gitbook/assets/en-gitops-05-feature-flags-11.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-11.html)

---

## 在 Kubernetes 上运行 flagd

### 什么是 flagd？

flagd 是一款轻量级开源功能标志守护进程，也是符合 OpenFeature 标准的标志评估引擎参考实现。它专为云原生环境设计，可原生运行在 Kubernetes 上。

主要特点：

- **轻量级**：Go 服务，其 CPU 和内存需求取决于标志数量、数据源、流量和启用的遥测功能
- **Kubernetes 原生**：从 FeatureFlag CRD、ConfigMap 或文件读取标志配置
- **gRPC 和 HTTP**：评估服务使用端口 8013；单独的 OFREP HTTP 端点使用端口 8016。管理/指标默认使用 8014，定义同步默认使用 8015
- **实时同步**：从已配置的数据源同步定义；更新是异步的，必须检查使用者获取数据的新鲜度
- **分数评估**：内置基于一致性哈希的百分比发布支持
- **定向规则**：基于 JSON Logic 的定向规则，可用于复杂的受众细分

### flagd 架构

![Sidecar 和共享 flagd 部署中的数据源同步与应用 RPC 调用相互独立。](../.gitbook/assets/en-gitops-05-feature-flags-3.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-3.html)

### Helm 安装

官方仓库发布的是 `open-feature-operator` Chart。不要假定存在单独的 `openfeature/flagd` Chart。安装 Operator 后，配置 Pod 注入或创建 `Flagd` 资源，以建立评估服务。请先准备好用于 Webhook 证书的 [cert-manager](../security/10-cert-manager.md)。

保存为 `openfeature-values.yaml`。Operator `v0.9.4` 默认使用 flagd `v0.16.2`；本示例将 sidecar 和共享部署的镜像都固定为 `v0.16.3`。资源数值仅供实验环境起步使用，并非生产环境的实测规格。

```yaml
sidecarConfiguration:
  image:
    repository: ghcr.io/open-feature/flagd
    tag: v0.16.3
  resources:
    requests:
      cpu: 50m
      memory: 64Mi
    limits:
      cpu: 200m
      memory: 256Mi
flagdConfiguration:
  image:
    repository: ghcr.io/open-feature/flagd
    tag: v0.16.3
```

```bash
helm repo add openfeature https://open-feature.github.io/open-feature-operator/
helm repo update
helm upgrade --install open-feature-operator openfeature/open-feature-operator \
  --version v0.9.4 \
  --namespace open-feature-operator-system --create-namespace \
  -f openfeature-values.yaml --wait --timeout 5m
```

`sidecarConfiguration` 和 `flagdConfiguration` 用于配置不同的部署方式。旧示例中的 `sidecarConfig`、`flagdProxyConfig` 和 `controllerManager.manager.env` 并非此 Chart 的配置路径。Webhook 的 `failurePolicy` 默认值为 `Ignore`，因此 Webhook 不可用时，Pod 可能不会注入 sidecar。选择 `Fail` 前，请明确受影响的工作负载范围并评估故障影响，同时定义应用的 Provider 初始化和回退行为。

### FeatureFlag CRD

OpenFeature Operator 引入了 `FeatureFlag` 自定义资源定义，使你可以将功能标志声明为 Kubernetes 资源。这是在 Kubernetes 原生方式下管理标志配置的主要机制。

以下是完整的 `FeatureFlag` CR 示例，展示了所有主要标志类型和定向规则：

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: flag-demo
---
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: product-flags
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      new-checkout:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'off'
        targeting:
          if:
          - ==:
            - var: tier
            - internal
          - 'on'
          - fractional:
            - - 'on'
              - 10
            - - 'off'
              - 90
      banner-color:
        state: ENABLED
        variants:
          blue: '#0055ff'
          green: '#008855'
        defaultVariant: blue
        targeting:
          if:
          - ==:
            - var: tier
            - enterprise
          - green
          - blue
      rate-limit:
        state: ENABLED
        variants:
          standard: 100
          premium: 500
        defaultVariant: standard
        targeting:
          if:
          - in:
            - var: tier
            - - premium
              - enterprise
          - premium
          - standard
      feature-config:
        state: ENABLED
        variants:
          default:
            maxUploadBytes: 10485760
            enableOCR: false
          enhanced:
            maxUploadBytes: 52428800
            enableOCR: true
        defaultVariant: default
        targeting:
          if:
          - and:
            - ==:
              - var: environment
              - production
            - in:
              - var: tier
              - - premium
                - enterprise
          - enhanced
          - default
```

### Sidecar 注入与独立部署

flagd 可以在 Kubernetes 上以两种模式运行。具体选择取决于延迟要求、运维模式和资源预算。

**Sidecar 模式**（由 OpenFeature Operator 注入）：

![应用调用其 flagd sidecar，后者读取投射的 ConfigMap 文件数据源。](../.gitbook/assets/en-gitops-05-feature-flags-4.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-4.html)

**独立模式**（集中部署）：

![应用使用共享 Service；由 Operator 管理的 Flagd Deployment 读取投射的文件。](../.gitbook/assets/en-gitops-05-feature-flags-5.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-5.html)

| 方面 | Sidecar | 独立部署 |
|--------|---------|------------|
| **RPC 路径** | 调用 localhost | 调用共享 Service；请测量实际延迟 |
| **资源使用** | 每个 Pod 运行一个 flagd | 多个 Pod 共享一个实例 |
| **故障范围** | 本地守护进程故障仅影响单个 Pod；共享配置可能影响多个 Pod | 共享服务故障可能影响多个使用者 |
| **扩缩容** | 随应用 Pod 扩缩容 | 独立扩缩容 |
| **配置** | Operator 的 Pod 准入和数据源引用 | Operator 管理的 Flagd CR 或单独管理的 Deployment |
| **权衡** | 每个 Pod 都有运行时和运维开销 | 共享容量并依赖服务 |

应用共享的此 `Flagd` 前，请先创建下文所述的 FeatureFlag 和 FeatureFlagSource。Operator 管理其 Deployment 和 ClusterIP Service。文件数据源不需要在 flagd Pod 中挂载 API Token。其 Service 为 `flagd.flag-demo.svc.cluster.local`，RPC 使用端口 8013。

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: flagd-demo
  namespace: flag-demo
automountServiceAccountToken: false
---
apiVersion: core.openfeature.dev/v1beta1
kind: Flagd
metadata:
  name: flagd
  namespace: flag-demo
spec:
  replicas: 2
  serviceType: ClusterIP
  serviceAccountName: flagd-demo
  featureFlagSource: product-flags-source
```

---

## OpenFeature Operator

OpenFeature Operator 是一个 Kubernetes Operator，负责管理 flagd 实例的生命周期并同步功能标志配置。对于生产环境中的 Kubernetes，推荐使用它来运行 flagd。

### 安装

请使用 [Helm 安装](#helm-installation)中固定版本的 Operator 安装配置和镜像覆盖设置。安装 Operator 并不会自动为每个应用部署共享 flagd 服务。

### Operator 引入的 CRD

Operator 引入了多个用于管理功能标志的 CRD：

| CRD | 用途 |
|-----|---------|
| `FeatureFlag` | 内联声明功能标志定义（标志键、变体、定向规则） |
| `FeatureFlagSource` | 指定工作负载的标志配置数据源（CRD、文件、HTTP） |

### FeatureFlagSource CRD

`FeatureFlagSource` 为注入式或共享 flagd 实例配置数据源和设置。本基线使用 `file` 数据源引用 `flag-demo/product-flags`。Operator 会提供 ConfigMap 卷，因此 flagd 容器无需直接监视 Kubernetes。请先创建该 FeatureFlag。

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlagSource
metadata:
  name: product-flags-source
  namespace: flag-demo
spec:
  sources:
  - source: flag-demo/product-flags
    provider: file
  port: 8013
  managementPort: 8014
  evaluator: json
  logFormat: json
  probesEnabled: true
```

| 数据源 | `source` 格式 | 前置条件 |
|--------|---------------|--------------|
| `file` | `namespace/FeatureFlag-name` | 由 Operator 提供 ConfigMap 卷 |
| `kubernetes` | `namespace/FeatureFlag-name` | flagd 所需的 Kubernetes API 权限和凭据 |
| `flagd-proxy` | Operator 文档中所述的代理数据源配置 | 代理服务和访问边界 |
| `http` | 实际的 HTTPS JSON 端点 | 网络连通性、身份验证和服务器信任 |
| `grpc` | 实际的 `host:port` | 同步服务器、TLS 和所需的身份验证 |

每个已配置的数据源都必须实际存在。这些是 FeatureFlagSource 的取值，并非 flagd CLI 的自动检测 URI。CLI 接受 `core.openfeature.dev/flag-demo/product-flags` 用于 Kubernetes 自动检测。不要将身份验证 Token 提交在 CR 中。`evaluator: json` 用于选择评估引擎；它不会启用缓存或记录每次标志评估的日志。

添加另一个 FeatureFlag CR 时，请在 FeatureFlagSource 中引用它，或将其定义合并到现有的 `product-flags` 映射中。仅创建 CR 并不会让每个 flagd 实例或 SDK 都使用它。

### Pod 自动注入

在 Deployment 的 Pod 模板上设置两个注解；仅设置命名空间标签不会启用注入。以下集成模板需要使用 SDK 并在端口 8080 提供 HTTP 服务的真实应用镜像。使用文件数据源时，sidecar 不需要 Kubernetes API Token。

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-service
  namespace: flag-demo
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: flag-demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
      annotations:
        # This annotation triggers flagd sidecar injection
        openfeature.dev/enabled: "true"
        # Reference the FeatureFlagSource to use
        openfeature.dev/featureflagsource: "product-flags-source"
    spec:
      serviceAccountName: order-service
      automountServiceAccountToken: false
      containers:
        - name: order-service
          image: YOUR_REGISTRY/order-service:YOUR_VERSION
          ports:
            - containerPort: 8080
              name: http
          env:
            # The flagd provider connects to localhost because the sidecar
            # runs in the same pod
            - name: FLAGD_HOST
              value: "localhost"
            - name: FLAGD_PORT
              value: "8013"
```

检查准入后的 Pod，确认注入成功，并确认其镜像、参数和卷符合预期的 FeatureFlagSource。当 Webhook 故障策略为 Ignore 时，仅凭 Pod 正在运行，不能证明注入成功。

### ConfigMap 与 CRD 同步

对于此处使用的文件数据源，Operator 通过 ConfigMap 卷提供 FeatureFlag 定义。直接 Kubernetes 数据源和代理数据源遵循不同路径。下图说明文件数据源路径：

![文件数据源的 ConfigMap 管理和 Pod 准入路径；仅设置命名空间标签不会启用注入。](../.gitbook/assets/en-gitops-05-feature-flags-6.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-6.html)

文件数据源定义发生变更后，Pod 无需重启即可使用更新，但 ConfigMap 投射和文件读取是异步的。更改镜像或数据源配置时，请分别检查已部署的 Pod 配置，并判断是否需要滚动更新。初始就绪并不能证明每个使用者都已获取最新定义。

---

## 应用集成

### Go SDK

本示例使用 Go 1.25+、OpenFeature Go SDK `v1.18.0` 和 flagd Provider `v0.6.0`。`NewProvider` 会同时返回 Provider 和错误。通过 `WithFileResolver` 和 `WithOfflineFilePath` 选择本地文件解析；使用 `WithResolverType` 或 `flagd.GRPC` 的旧示例与此 Provider API 不匹配。

将 `spec.flagSpec` 中的 JSON 对象保存为 `flags.json`，而不是保存整个 Kubernetes 资源。该文件必须包含下文读取的四个标志键。导出现有资源时，请指定其实际命名空间。

```bash
kubectl get featureflag product-flags -n flag-demo -o json | jq '.spec.flagSpec' > flags.json
mkdir go-flag-demo
cp flags.json go-flag-demo/
cd go-flag-demo
go mod init example.com/go-flag-demo
go get github.com/open-feature/go-sdk@v1.18.0
go get github.com/open-feature/go-sdk-contrib/providers/flagd@v0.6.0
# Save the code below as main.go, then run it.
go run . flags.json
```

文件模式是本地验证路径；它不会调用 Kubernetes 或 flagd 服务器。在生产环境中，应从经过身份验证的服务器状态中获取 `tier` 等属性。不得让不可信的请求头决定权益或授权。

```go
package main

import (
    "context"
    "encoding/json"
    "errors"
    "log"
    "os"
    "time"

    "github.com/open-feature/go-sdk/openfeature"
    flagd "github.com/open-feature/go-sdk-contrib/providers/flagd/pkg"
)

func run(flagFile string) error {
    provider, err := flagd.NewProvider(
        flagd.WithFileResolver(),
        flagd.WithOfflineFilePath(flagFile),
    )
    if err != nil {
        return err
    }
    if err := openfeature.SetProviderAndWait(provider); err != nil {
        return err
    }
    defer openfeature.Shutdown()

    client := openfeature.NewClient("docs-demo")
    ctx, cancel := context.WithTimeout(context.Background(), time.Second)
    defer cancel()
    evaluation := openfeature.NewEvaluationContext("synthetic-user", map[string]interface{}{
        "tier": "internal",
        "region": "ap-northeast-2",
        "environment": "development",
    })

    enabled, errBool := client.BooleanValue(ctx, "new-checkout", false, evaluation)
    color, errString := client.StringValue(ctx, "banner-color", "#000000", evaluation)
    limit, errInteger := client.IntValue(ctx, "rate-limit", 10, evaluation)
    config, errObject := client.ObjectValue(ctx, "feature-config", map[string]interface{}{}, evaluation)
    if err := errors.Join(errBool, errString, errInteger, errObject); err != nil {
        return err
    }
    return json.NewEncoder(os.Stdout).Encode(map[string]interface{}{
        "enabled": enabled,
        "color": color,
        "limit": limit,
        "config": config,
    })
}

func main() {
    if len(os.Args) != 2 {
        log.Fatal("usage: go run . flags.json")
    }
    if err := run(os.Args[1]); err != nil {
        log.Fatal(err)
    }
}
```

要通过 RPC 使用 flagd sidecar，只需将构造函数替换为以下代码。保留 Provider 就绪等待、评估错误处理和关闭逻辑。对于共享 `Flagd` 部署，请使用其 Service DNS 名称而不是回环地址，并使网络和 TLS 设置与该部署匹配。

```go
provider, err := flagd.NewProvider(
    flagd.WithHost("127.0.0.1"),
    flagd.WithPort(8013),
)
```

### Java SDK

本示例使用 JDK 21、Maven 3.9、OpenFeature Java SDK `1.22.1` 和 flagd Provider `0.14.1`。通过 `Config.Resolver` 选择解析器，而不是使用 `FlagdOptions.ResolverType`。`MutableContext.add` 提供适用于字符串、整数、布尔值及其他受支持上下文值的重载方法。

在新项目中保存此 `pom.xml`。

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.docs</groupId><artifactId>flag-demo</artifactId><version>1.0.0</version>
  <properties><maven.compiler.release>21</maven.compiler.release><project.build.sourceEncoding>UTF-8</project.build.sourceEncoding></properties>
  <dependencies>
    <dependency><groupId>dev.openfeature</groupId><artifactId>sdk</artifactId><version>1.22.1</version></dependency>
    <dependency><groupId>dev.openfeature.contrib.providers</groupId><artifactId>flagd</artifactId><version>0.14.1</version></dependency>
  </dependencies>
  <build><plugins><plugin><groupId>org.apache.maven.plugins</groupId><artifactId>maven-compiler-plugin</artifactId><version>3.14.1</version></plugin></plugins></build>
</project>
```

将以下内容保存为 `src/main/java/FlagDemo.java`，并将同一个 `flags.json` 放在项目根目录中。文件模式评估标志时不会连接服务器。

```java
import dev.openfeature.contrib.providers.flagd.Config;
import dev.openfeature.contrib.providers.flagd.FlagdOptions;
import dev.openfeature.contrib.providers.flagd.FlagdProvider;
import dev.openfeature.sdk.Client;
import dev.openfeature.sdk.FlagEvaluationDetails;
import dev.openfeature.sdk.MutableContext;
import dev.openfeature.sdk.MutableStructure;
import dev.openfeature.sdk.OpenFeatureAPI;
import dev.openfeature.sdk.Value;
import java.nio.file.Path;
import java.util.List;

public class FlagDemo {
    public static void main(String[] args) {
        if (args.length != 1) throw new IllegalArgumentException("usage: FlagDemo flags.json");
        OpenFeatureAPI api = OpenFeatureAPI.getInstance();
        FlagdOptions options = FlagdOptions.builder()
                .resolverType(Config.Resolver.FILE)
                .offlineFlagSourcePath(Path.of(args[0]).toAbsolutePath().toString())
                .build();
        try {
            api.setProviderAndWait(new FlagdProvider(options));
            Client client = api.getClient("docs-demo");
            MutableContext context = new MutableContext("synthetic-user");
            context.add("tier", "internal");
            FlagEvaluationDetails<Boolean> enabled = client.getBooleanDetails("new-checkout", false, context);
            FlagEvaluationDetails<String> color = client.getStringDetails("banner-color", "#000000", context);
            FlagEvaluationDetails<Integer> limit = client.getIntegerDetails("rate-limit", 10, context);
            Value fallback = new Value(new MutableStructure().add("maxUploadBytes", 0).add("enableOCR", false));
            FlagEvaluationDetails<Value> config = client.getObjectDetails("feature-config", fallback, context);
            for (FlagEvaluationDetails<?> result : List.of(enabled, color, limit, config)) {
                if (result.getErrorCode() != null) throw new IllegalStateException(result.getErrorCode().toString());
            }
            System.out.printf("enabled=%s color=%s limit=%d config=%s%n", enabled.getValue(), color.getValue(), limit.getValue(), config.getValue().asStructure().asObjectMap());
        } finally {
            api.shutdown();
        }
    }
}
```

```bash
mvn compile org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath \
  -Dmdep.outputFile=classpath.txt
java -cp "target/classes:$(cat classpath.txt)" FlagDemo flags.json
```

对于 RPC，请选择 `Config.Resolver.RPC`，配置 `host`、`port` 和 `deadline`，并移除 `offlineFlagSourcePath`。针对已就绪的服务器调用 `setProviderAndWait`，并在应用退出时调用 `shutdown`。此独立示例未添加日志实现，因此 SLF4J 可能会报告 NOP logger 警告。实际服务中应使用应用现有的 SLF4J 日志配置。

### Python SDK

此完整的本地文件示例使用 Python 3.10+、`openfeature-sdk==0.10.0` 和 `openfeature-provider-flagd==0.5.2`。重复使用同一个 `flags.json`。公开的构造函数参数为 `resolver_type`，其值可使用 `ResolverType.FILE` 等枚举；`ResolverType.GRPC` 和普通字符串 `"rpc"` 均与此配置 API 不匹配。

```bash
python -m venv python-flag-demo/.venv
python-flag-demo/.venv/bin/python -m pip install \
  openfeature-sdk==0.10.0 openfeature-provider-flagd==0.5.2
# Save the code below as python-flag-demo/main.py.
python-flag-demo/.venv/bin/python python-flag-demo/main.py flags.json
```

```python
import json
import sys
from pathlib import Path

from openfeature import api
from openfeature.contrib.provider.flagd import FlagdProvider
from openfeature.contrib.provider.flagd.config import ResolverType
from openfeature.evaluation_context import EvaluationContext

if len(sys.argv) != 2:
    raise SystemExit("usage: python main.py flags.json")

provider = FlagdProvider(
    resolver_type=ResolverType.FILE,
    offline_flag_source_path=str(Path(sys.argv[1]).resolve()),
)
try:
    api.set_provider_and_wait(provider)
    client = api.get_client("docs-demo")
    context = EvaluationContext(targeting_key="synthetic-user", attributes={"tier": "internal"})
    results = {
        "enabled": client.get_boolean_details("new-checkout", False, context),
        "color": client.get_string_details("banner-color", "#000000", context),
        "limit": client.get_integer_details("rate-limit", 10, context),
        "config": client.get_object_details("feature-config", {"maxUploadBytes": 0, "enableOCR": False}, context),
    }
    for name, result in results.items():
        if result.error_code is not None:
            raise RuntimeError(f"{name}: {result.error_code}")
    print(json.dumps({name: result.value for name, result in results.items()}))
finally:
    api.shutdown()
```

对于 RPC，请改用 `FlagdProvider(host="127.0.0.1", port=8013, resolver_type=ResolverType.RPC, deadline_ms=500)`。移除离线文件选项，并针对已就绪的 flagd 服务器进行初始化。保留 `set_provider_and_wait` 和 `shutdown`。需要区分回退值和成功评估时，请像上文一样检查详细结果中的 `error_code`。

### Node.js SDK

此 TypeScript 示例使用 Node.js 22、`@openfeature/server-sdk@1.23.0` 和 `@openfeature/flagd-provider@0.16.1`。`resolverType` 接受 `rpc` 或 `in-process`，不接受 `grpc`。在此 SDK 中，将 `offlineFlagSourcePath` 添加到进程内解析器会选择本地文件，而不是网络同步。

```bash
mkdir node-flag-demo
cp flags.json node-flag-demo/
cd node-flag-demo
npm init -y
npm pkg set type=module
npm install @openfeature/server-sdk@1.23.0 @openfeature/flagd-provider@0.16.1
npm install --save-dev typescript@5.9.3 @types/node@22.19.0
# Save the code below as main.ts.
npx tsc main.ts --target ES2022 --module NodeNext --moduleResolution NodeNext \
  --strict --skipLibCheck --outDir dist
node dist/main.js flags.json
```

```typescript
import { OpenFeature, type EvaluationContext } from '@openfeature/server-sdk';
import { FlagdProvider } from '@openfeature/flagd-provider';

const flagFile = process.argv[2];
if (!flagFile) throw new Error('usage: node dist/main.js flags.json');
const provider = new FlagdProvider({
  resolverType: 'in-process',
  offlineFlagSourcePath: flagFile,
});
try {
  await OpenFeature.setProviderAndWait(provider);
  const client = OpenFeature.getClient('docs-demo');
  const context: EvaluationContext = {targetingKey: 'synthetic-user', tier: 'internal'};
  const results = {
    enabled: await client.getBooleanDetails('new-checkout', false, context),
    color: await client.getStringDetails('banner-color', '#000000', context),
    limit: await client.getNumberDetails('rate-limit', 10, context),
    config: await client.getObjectDetails('feature-config', {maxUploadBytes: 0, enableOCR: false}, context),
  };
  for (const [name, result] of Object.entries(results)) {
    if (result.errorCode) throw new Error(`${name}: ${result.errorCode}`);
  }
  console.log(JSON.stringify(Object.fromEntries(Object.entries(results).map(([name, result]) => [name, result.value]))));
} finally {
  await OpenFeature.clearProviders();
}
```

对于 RPC，请配置 `resolverType: 'rpc'`、服务器 `host` 和 `port: 8013`，并移除 `offlineFlagSourcePath`。接收请求前等待 `setProviderAndWait` 完成，并在应用关闭时等待 `clearProviders` 完成。不要为每个请求构造 Provider。此本地文件测试不能验证实际的 RPC 连接。

### 深入了解定向规则

`targeting` 最终必须返回 `variants` 中存在的**变体名称**。`fractional` 返回的是变体名称，而不是用户列表，因此不要测试用户键是否 `in` 该结果。像基线一样，将内部用户规则与逐步发布组合：`if: [internal condition, on, fractional rule]`。

将此附加 CR 引用到数据源中，或将其定义合并到基线 `flags` 映射中。使用可信属性，并将 `app_version` 规范化为 SemVer。

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: targeting-examples
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      premium-feature:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'off'
        targeting:
          if:
          - and:
            - ==:
              - var: tier
              - enterprise
            - '>=':
              - var: account_age_days
              - 30
          - 'on'
          - 'off'
      new-search-algo:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'off'
        targeting:
          fractional:
          - - 'on'
            - 20
          - - 'off'
            - 80
      api-v2:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'off'
        targeting:
          if:
          - sem_ver:
            - var: app_version
            - '>='
            - 2.0.0
          - 'on'
          - 'off'
```

分数权重整数表示相对比例。示例将哈希空间按 20/80 划分；这不保证实际用户或请求中恰好有 20% 被选中。默认存储桶键由标志键和 `targetingKey` 组合而成。应使用稳定且非空的键，不要为所有匿名访问者分配相同的键。在规则和键相同的情况下，重复评估结果稳定；更改权重、键或评估器实现可能会改变分配结果。

当定向规则未产生结果时，标志的 `defaultVariant` 与 SDK 调用方的默认值不同。在经过测试的 Go flagd Provider 中，`DISABLED` 会在不产生错误的情况下返回调用方的默认值，并报告 `DISABLED` 原因。禁用标志不一定会返回 false。设计紧急关闭开关时，应在 `ENABLED` 状态下选择明确的 off 变体，并验证值、错误、原因以及向使用者传播的情况。

---

## 金丝雀发布与功能标志组合

此流程假设健康且已初始化的 v1 主版本。首次初始化 Canary 与分析后续工作负载修订版本是两回事。请通过实际评估（包括定向规则）确认初始状态为 OFF；仅设置 off 默认值并不足够。

功能标志和金丝雀发布是互补策略。金丝雀发布在基础设施层面控制流量（由哪个版本的 Pod 处理请求），功能标志则在应用层面控制行为（执行哪条代码路径）。两者结合可最大程度保障发布安全。

### 架构：Flagger + 功能标志

![工作负载晋级和恢复，与功能标志开放及恢复决策相互独立。](../.gitbook/assets/en-gitops-05-feature-flags-7.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-7.html)

这是适用于 [Flagger](./04-flagger.md) 1.45 的 Istio 集成模板。控制器必须监视 `flag-demo`，并且 Deployment、Istio 和 Prometheus 指标必须已经存在。应用镜像必须确实集成 SDK。`threshold: 5` 是一次分析允许的累计失败检查次数上限，不是要求的成功次数。这些数字仅为示例策略，请根据实际 SLO 调整。

应用提供的可信 `release_id` 可用于限定新行为的适用范围。不要将 Pod 的金丝雀角色与应用发布 ID 混为一谈。工作负载晋级不会自动将功能标志开放到 100%；扩大标志覆盖范围和恢复标志都需要单独的审批、Git 变更或已实现的自动化。

### Flagger + 功能标志工作流

以下工作流使用 Flagger 管理流量，并使用功能标志在金丝雀 Pod 内进行精细控制：

**阶段 1 -- 以关闭标志的状态部署**：发布 v2，将新功能置于标志之后（默认关闭）。Flagger 开始将少量流量路由到 v2。

**阶段 2 -- 启用有限版本组合**：使用 `tier: internal` 等可信属性和预期的发布 ID。扩大范围前，确认实际的使用者版本和功能开放情况。

**阶段 3 -- 扩大版本组合范围**：单独更改已批准的标志权重，并在监控工作负载分析的同时监控应用结果。

**阶段 4 -- 分别作出晋级决策**：Flagger 可在分析完成后晋级工作负载。将功能开放给 100% 用户是另一项配置变更，需要单独验证。

Flagger Canary 资源示例：

```yaml
apiVersion: flagger.app/v1beta1
kind: Canary
metadata:
  name: order-service
  namespace: flag-demo
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-service
  progressDeadlineSeconds: 600
  service:
    port: 8080
    targetPort: 8080
  analysis:
    interval: 1m
    threshold: 5
    maxWeight: 50
    stepWeight: 10
    metrics:
    - name: request-success-rate
      thresholdRange:
        min: 99
      interval: 1m
    - name: request-duration
      thresholdRange:
        max: 500
      interval: 1m
```

Webhook 集成需要真实接收端、身份验证、重试处理和修订版本检查。成功的 `rollback` 钩子会发起回滚，而不是发送回滚后的通知。`post-rollout` 可能在成功或失败时运行，因此应检查结果。元数据字符串是字面值，不是 Go 模板表达式。此示例不会安装外部标志控制器服务。

### 使用功能标志进行 A/B 测试

稳定的定向键和不变的规则会产生稳定的变体分配。将此 CR 添加到数据源中，或合并到现有标志映射中。34/33/33 权重不是保证精确用户数的配额。

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: ab-test-checkout
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      checkout-variant:
        state: ENABLED
        variants:
          control: classic
          variant-a: streamlined
          variant-b: one-click
        defaultVariant: control
        targeting:
          fractional:
          - - control
            - 34
          - - variant-a
            - 33
          - - variant-b
            - 33
```

使用字符串评估详情检查值、变体和错误。只有在所选体验实际交付时才记录曝光；仅有一次评估并不能证明发生了曝光或转化。应单独定义转化事件、样本量、实验时长和结果指标。稳定的分桶并不能保证新旧应用版本或过期规则集提供完全相同的体验。

### 暗发布模式

暗发布会将新功能部署到生产环境，但只向内部用户或影子流水线开放。功能标志可以轻松实现这一点：

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: dark-launch-quote-v2
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      shadow-quote-v2:
        state: ENABLED
        variants:
          "on": true
          "off": false
        defaultVariant: "off"
        targeting:
          # Only enable for specific internal test accounts
          if:
            - in:
              - var: targetingKey
              - - "test-user-001"
                - "test-user-002"
                - "qa-bot-001"
            - "on"
            - "off"
```

影子执行不得重复执行业务操作。尤其不要针对同一订单调用两个支付处理器。应比较只读计算结果，或在隔离环境中重放经过脱敏的输入，确保不会扣款、写入业务记录或发送通知。调用方仍会收到现有实现的结果。

以下是集成代码片段：`calculateLegacyQuote`、`calculateCandidateQuote` 和 `compareQuotes` 是应用函数。两个计算函数都必须无副作用，并遵循上下文取消。此同步示例可能会给请求增加最多等于候选实现超时的延迟；异步实现需要有界队列和独立的超时。

```go
func quoteOrder(ctx context.Context, order Order,
    evalCtx openfeature.EvaluationContext) (Quote, error) {
    original, err := calculateLegacyQuote(ctx, order)
    if err != nil {
        return original, err
    }

    shadowEnabled, flagErr := client.BooleanValue(
        ctx, "shadow-quote-v2", false, evalCtx,
    )
    if flagErr == nil && shadowEnabled {
        shadowCtx, cancel := context.WithTimeout(ctx, 50*time.Millisecond)
        defer cancel()
        candidate, err := calculateCandidateQuote(shadowCtx, order)
        if err == nil {
            compareQuotes(original, candidate)
        }
    }
    return original, nil
}
```

### 基于指标的自动发布

以下模板需要使用[可观测性](#observability)中所示的应用监测配置和 PodMonitor。`app` 标签必须标识目标 Deployment，并排除 primary。请将 Prometheus URL 替换为真实服务地址。共享 flagd 服务器指标无法可靠地识别某个金丝雀的评估失败。

```yaml
apiVersion: flagger.app/v1beta1
kind: MetricTemplate
metadata:
  name: app-flag-errors
  namespace: flag-demo
spec:
  provider:
    type: prometheus
    address: http://prometheus.monitoring.svc:9090
  query: |-
    100 * (
      sum(rate(app_feature_flag_evaluations_total{namespace="{{ namespace }}",app="{{ target }}",flag_key="new-checkout",reason="ERROR"}[{{ interval }}]))
      or vector(0)
    ) / sum(rate(app_feature_flag_evaluations_total{namespace="{{ namespace }}",app="{{ target }}",flag_key="new-checkout"}[{{ interval }}]))
---
apiVersion: flagger.app/v1beta1
kind: MetricTemplate
metadata:
  name: app-flag-samples
  namespace: flag-demo
spec:
  provider:
    type: prometheus
    address: http://prometheus.monitoring.svc:9090
  query: sum(increase(app_feature_flag_evaluations_total{namespace="{{ namespace }}",app="{{
    target }}",flag_key="new-checkout"}[{{ interval }}]))
```

确认指标序列存在后，将以下项目追加到 Canary 现有的 `spec.analysis.metrics` 列表中。这些示例策略要求每分钟至少有 100 次 SDK 评估，错误率不超过 1%；它们不统计不同用户数，也不能证明业务正确性。必须单独监控 DISABLED/默认结果。

```yaml
- name: app-flag-error-rate
  templateRef:
    name: app-flag-errors
  thresholdRange:
    max: 1
  interval: 1m
- name: app-flag-evaluation-count
  templateRef:
    name: app-flag-samples
  thresholdRange:
    min: 100
  interval: 1m
```

Flagger 分析成功只表示允许晋级工作负载。功能标志变更仍是单独的决策。不得将缺失的观测数据和 NaN 视为成功。

---

## GitOps 集成

### 将功能标志作为代码管理

使用上文已验证的资源：`product-flags.yaml` 包含 Namespace 和 FeatureFlag；`feature-source.yaml` 包含文件模式 FeatureFlagSource；`flagd.yaml` 包含共享服务的 ServiceAccount 和 Flagd。请先安装 Operator 和 cert-manager。替换仓库 URL，并在需要时配置仓库身份验证。

```text
gitops-config/
├── base/feature-flags/
│   ├── kustomization.yaml
│   ├── product-flags.yaml
│   ├── feature-source.yaml
│   └── flagd.yaml
├── overlays/dev/feature-flags/kustomization.yaml
├── overlays/production/feature-flags/kustomization.yaml
├── validate-flags.py
└── .github/workflows/feature-flags.yml
```

`base/feature-flags/kustomization.yaml`：

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
- product-flags.yaml
- feature-source.yaml
- flagd.yaml
```

### 使用 Kustomize 按环境覆盖

这些是 **Kustomization 中的补丁**，不是可直接应用的不完整 FeatureFlag。要为所有开发环境用户启用功能，除了将默认变体设为 on，还必须移除现有的定向规则。定向规则可能优先于已变更的默认值。其他三个标志保持不变。

`overlays/dev/feature-flags/kustomization.yaml`：

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
- ../../../base/feature-flags
patches:
- target:
    group: core.openfeature.dev
    version: v1beta1
    kind: FeatureFlag
    name: product-flags
  patch: |
    - op: remove
      path: /spec/flagSpec/flags/new-checkout/targeting
    - op: replace
      path: /spec/flagSpec/flags/new-checkout/defaultVariant
      value: 'on'
```

`overlays/production/feature-flags/kustomization.yaml`：

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
- ../../../base/feature-flags
patches:
- target:
    group: core.openfeature.dev
    version: v1beta1
    kind: FeatureFlag
    name: product-flags
  patch: |
    - op: replace
      path: /spec/flagSpec/flags/new-checkout/targeting
      value:
        if:
        - ==:
          - var: tier
          - internal
        - 'on'
        - fractional:
          - - 'on'
            - 5
          - - 'off'
            - 95
```

使用 Kustomize 5.8.3 渲染两种配置，并在部署前检查完整输出。

```bash
kustomize build overlays/dev/feature-flags
kustomize build overlays/production/feature-flags
```

### 使用 ArgoCD 部署 FeatureFlag CR

现有的 `platform` AppProject 必须允许实际使用的仓库、`flag-demo` 目标，以及此路径中的 Namespace、ServiceAccount 和 OpenFeature 资源类型。同步成功并不能证明 Operator 创建的 Deployment 或每个 SDK 都已使用最新标志定义。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: feature-flags
  namespace: argocd
spec:
  project: platform
  source:
    repoURL: https://github.com/YOUR_ORG/gitops-config.git
    targetRevision: main
    path: overlays/production/feature-flags
  destination:
    server: https://kubernetes.default.svc
    namespace: flag-demo
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    retry:
      limit: 3
      backoff:
        duration: 5s
        factor: 2
        maxDuration: 1m
```

### 使用 Flux 部署 FeatureFlag CR

此处假设 Operator 已经安装，因此不会通过 `dependsOn` 引用不存在的 Kustomization。如果 Flux 也管理 Operator，请使用其实际依赖项名称。健康检查观察的是 Operator 创建的 `flagd` Deployment 初始就绪状态；这不能持续证明标志数据是最新的。

```yaml
apiVersion: source.toolkit.fluxcd.io/v1
kind: GitRepository
metadata:
  name: feature-flags
  namespace: flux-system
spec:
  interval: 1m
  url: https://github.com/YOUR_ORG/gitops-config.git
  ref:
    branch: main
---
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: feature-flags-production
  namespace: flux-system
spec:
  interval: 5m
  sourceRef:
    kind: GitRepository
    name: feature-flags
  path: ./overlays/production/feature-flags
  prune: true
  timeout: 3m
  healthChecks:
  - apiVersion: apps/v1
    kind: Deployment
    name: flagd
    namespace: flag-demo
```

### 基于 PR 的标志变更工作流

![PR、渲染/数据模式/策略检查、评审、协调和使用者验证；通知需单独配置。](../.gitbook/assets/en-gitops-05-feature-flags-8.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-8.html)

以下 `.github/workflows/feature-flags.yml` 用于验证渲染后的定义。它固定工具和数据模式版本，并验证校验和。它不使用集群访问权限或机密，也没有写入 PR 评论的权限。请另外通过仓库保护规则配置 CODEOWNERS 和必需的评审。

```yaml
name: Validate Feature Flags
'on':
  pull_request:
    paths:
    - base/feature-flags/**
    - overlays/**/feature-flags/**
    - validate-flags.py
    - .github/workflows/feature-flags.yml
permissions:
  contents: read
jobs:
  validate:
    runs-on: ubuntu-24.04
    steps:
    - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
    - uses: actions/setup-python@ece7cb06caefa5fff74198d8649806c4678c61a1
      with:
        python-version: '3.12'
    - name: Install pinned tools and schemas
      run: |
        curl -fsSL https://github.com/kubernetes-sigs/kustomize/releases/download/kustomize%2Fv5.8.3/kustomize_v5.8.3_linux_amd64.tar.gz -o kustomize.tgz
        echo 'cb9e31198d3f63b44848bd0afc4c8efc56e6cfef9c93a4a39a211940e6decd61  kustomize.tgz' | sha256sum --check
        tar -xzf kustomize.tgz kustomize
        mkdir -p .flag-schemas rendered
        curl -fsSL https://raw.githubusercontent.com/open-feature/flagd-schemas/58d732724359b272001ee6a5b8b7a96c549397e4/json/flags.json -o .flag-schemas/flags.json
        curl -fsSL https://raw.githubusercontent.com/open-feature/flagd-schemas/58d732724359b272001ee6a5b8b7a96c549397e4/json/targeting.json -o .flag-schemas/targeting.json
        echo 'a9b065cc3e140d10a5e139a3f2bbd2f24d4fe8a728ce824a5f2a1231ed60680b  .flag-schemas/flags.json' | sha256sum --check
        echo 'fb94d3d24f0edab22b28d1895ee045c698eed0ff8d4c151c791a92a07738a605  .flag-schemas/targeting.json' | sha256sum --check
        python -m pip install PyYAML==6.0.3 jsonschema==4.26.0
    - name: Validate rendered definitions
      run: |
        for environment in dev production; do
          ./kustomize build "overlays/${environment}/feature-flags" > "rendered/${environment}.yaml"
        done
        python validate-flags.py rendered .flag-schemas
```

将完整的 `validate-flags.py` 保存到仓库根目录。它会拒绝重复的 YAML 键、缺失的默认变体、格式错误的定义以及检查资源集为空的情况。Kebab-case 是本示例团队的策略，不是 OpenFeature 的全局要求。它不能替代 Kubernetes 准入/CEL、引用检查或业务意图测试。请添加针对代表性上下文的 SDK 评估，并在部署后验证使用者。

```python
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

import jsonschema
import yaml
from referencing import Registry, Resource


class UniqueKeys(yaml.SafeLoader):
    pass


def unique_mapping(loader, node, deep=False):
    loader.flatten_mapping(node)
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise ValueError(f"duplicate YAML key: {key}")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueKeys.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)
rendered, schema_dir = map(Path, sys.argv[1:3])
registry, schemas = Registry(), {}
for name in ("flags.json", "targeting.json"):
    uri = f"https://flagd.dev/schema/v0/{name}"
    schema = json.loads((schema_dir / name).read_text())
    schema["$id"] = uri

    def normalize_refs(value):
        if isinstance(value, dict):
            for key, item in list(value.items()):
                if key == "$ref" and isinstance(item, str) and not item.startswith("#"):
                    value[key] = urljoin(uri, item)
                else:
                    normalize_refs(item)
        elif isinstance(value, list):
            for item in value:
                normalize_refs(item)

    normalize_refs(schema)
    schemas[name] = schema
    registry = registry.with_resource(uri, Resource.from_contents(schema))
validator = jsonschema.Draft7Validator(schemas["flags.json"], registry=registry)
checked = 0
for path in sorted(rendered.glob("*.yaml")):
    for resource in yaml.load_all(path.read_text(), Loader=UniqueKeys):
        if not isinstance(resource, dict) or resource.get("kind") != "FeatureFlag":
            continue
        definition = resource["spec"]["flagSpec"]
        validator.validate(definition)
        for key, flag in definition["flags"].items():
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key):
                raise ValueError(f"example naming policy failed: {key}")
            if flag["defaultVariant"] not in flag["variants"]:
                raise ValueError(f"default variant missing: {key}")
        checked += 1
if checked == 0:
    raise ValueError("no rendered FeatureFlag resources were checked")
print(f"validated {checked} rendered FeatureFlag resources")
```
---

## 可观测性

### 标志评估指标（Prometheus）

以下名称通过对 flagd 0.16.3 默认 Prometheus 导出器的合成请求验证，导出器位于端口 8014 的 `/metrics`。不要混用 OTLP 和 Prometheus 的命名方式。

| 指标 | 含义与限制 |
|--------|-------------------|
| `feature_flag_flagd_impression_total` | 成功的标志/变体评估；不能作为所有错误的分母 |
| `feature_flag_flagd_result_reason_total` | 包括错误在内的评估原因；错误样本可能不含 `feature_flag_key` |
| `http_server_request_duration_seconds` | HTTP 处理耗时直方图，不代表每种 SDK/传输方式的端到端延迟 |

在探测中，缺失标志返回了 HTTP 404，但 HTTP 耗时状态标签记录为 200。在此版本中，不要用该标签判断标志评估是否成功。成功的变体信息和错误原因可能出现在不同的计数器中。

共享 Flagd Service 使用 `app: flagd` 标签和名为 `metrics` 的 Service 端口。Prometheus Operator 必须已安装，其发布标签/命名空间选择器必须包含此 ServiceMonitor。

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: flagd
  namespace: flag-demo
  labels:
    release: prometheus
spec:
  selector:
    matchLabels:
      app: flagd
  namespaceSelector:
    matchNames:
    - flag-demo
  endpoints:
  - port: metrics
    path: /metrics
    interval: 15s
```

对于 sidecar PodMonitor，请检查准入后的 Pod，并引用其名为 `management` 的端口。字符串 `"8014"` 可能会被解释为端口名称，而不是数字端口。进程内 SDK 评估不会自动增加远程 flagd 服务器的评估计数器。

### 应用评估指标

此代码通过 Go SDK 1.18.0 和 `github.com/prometheus/client_golang@v1.24.1` 验证。请通过此封装器调用，并通过应用的 HTTP 服务器公开其注册表。安装 SDK 或声明计数器不会自动监测评估。不要使用用户 ID 或标志值作为指标标签；应控制应用使用的标志键集合。

```go
package main

import (
    "context"
    "time"
    "github.com/open-feature/go-sdk/openfeature"
    "github.com/prometheus/client_golang/prometheus"
)

type FlagMetrics struct {
    evaluations *prometheus.CounterVec
    duration *prometheus.HistogramVec
}

func NewFlagMetrics(reg prometheus.Registerer) *FlagMetrics {
    m := &FlagMetrics{
        evaluations: prometheus.NewCounterVec(prometheus.CounterOpts{
            Name: "app_feature_flag_evaluations_total",
            Help: "SDK evaluations, including explicit fallback reasons.",
        }, []string{"flag_key", "variant", "reason"}),
        duration: prometheus.NewHistogramVec(prometheus.HistogramOpts{
            Name: "app_feature_flag_evaluation_duration_seconds",
            Help: "SDK evaluation duration including local or remote resolution.",
            Buckets: prometheus.DefBuckets,
        }, []string{"flag_key"}),
    }
    reg.MustRegister(m.evaluations, m.duration)
    return m
}

func (m *FlagMetrics) Boolean(ctx context.Context, client *openfeature.Client,
    key string, fallback bool, evaluation openfeature.EvaluationContext) (bool, error) {
    start := time.Now()
    result, err := client.BooleanValueDetails(ctx, key, fallback, evaluation)
    reason, variant := string(result.Reason), result.Variant
    if err != nil { reason = "ERROR" }
    if variant == "" { variant = "fallback" }
    m.evaluations.WithLabelValues(key, variant, reason).Inc()
    m.duration.WithLabelValues(key).Observe(time.Since(start).Seconds())
    return result.Value, err
}
```

将以下片段接入应用初始化和评估流程。`promhttp` 属于同一 Prometheus 客户端模块。应用现有的生命周期负责管理 HTTP 服务器。

```go
registry := prometheus.NewRegistry()
flagMetrics := NewFlagMetrics(registry)
http.Handle("/metrics", promhttp.HandlerFor(registry, promhttp.HandlerOpts{}))
value, err := flagMetrics.Boolean(ctx, client, "new-checkout", false, evaluation)
```

分别跟踪成功、ERROR 和 DISABLED。DISABLED 可能会在不产生错误的情况下使用 SDK 调用方的默认值。直方图测量的是 SDK 调用耗时，而不是完整的用户请求耗时。

此 PodMonitor 假设应用在名为 `http` 的端口上公开指标。它会复制 Pod 的 `app` 标签，以区分 Flagger 目标和 primary。使用查询前，请确认实际 Prometheus 指标序列中存在 `namespace` 和 `app` 标签。

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: order-service-flags
  namespace: flag-demo
  labels:
    release: prometheus
spec:
  namespaceSelector:
    matchNames:
    - flag-demo
  selector:
    matchExpressions:
    - key: app
      operator: In
      values:
      - order-service
      - order-service-primary
  podTargetLabels:
  - app
  podMetricsEndpoints:
  - port: http
    path: /metrics
    interval: 15s
```

### Grafana 仪表板

根据以下查询构建面板，并配置时间范围、单位和数据源。共享 flagd 服务器的错误率不等于某个金丝雀应用的错误率。请在 Grafana 中验证并导出仪表板以供预配置使用。不要将 API 请求中的 `{"dashboard": ...}` 信封直接用作仪表板文件。

全服务器评估错误率（%）：

```promql
100 * (
  sum(rate(feature_flag_flagd_result_reason_total{namespace="flag-demo",feature_flag_reason="ERROR"}[5m]))
  or vector(0)
) / sum(rate(feature_flag_flagd_result_reason_total{namespace="flag-demo"}[5m]))
```

成功评估中的变体占比（%），与曝光/转化不同：

```promql
100 * sum by (feature_flag_result_variant) (
  rate(feature_flag_flagd_impression_total{namespace="flag-demo",feature_flag_key="new-checkout"}[5m])
) / scalar(sum(rate(feature_flag_flagd_impression_total{namespace="flag-demo",feature_flag_key="new-checkout"}[5m])))
```

应用目标标志错误率（%）：

```promql
100 * (
  sum(rate(app_feature_flag_evaluations_total{namespace="flag-demo",app="order-service",flag_key="new-checkout",reason="ERROR"}[5m]))
  or vector(0)
) / sum(rate(app_feature_flag_evaluations_total{namespace="flag-demo",app="order-service",flag_key="new-checkout"}[5m]))
```

应用 SDK 评估 P99（秒）：

```promql
histogram_quantile(0.99, sum by (le) (
  rate(app_feature_flag_evaluation_duration_seconds_bucket{namespace="flag-demo",app="order-service",flag_key="new-checkout"}[5m])
))
```

观测数据缺失或评估次数为零时，可能不会产生结果或会得到 NaN。不要将其转换成健康的 0% 错误率。部署决策还需要足够的样本、实际曝光情况和业务结果。

### 变更历史跟踪

Git 作者、Kubernetes API 操作者和 ArgoCD/Flux 协调器可能是不同身份。请关联 Git 历史、已部署修订版本和 API 审计日志。不要假设系统总会发出未记录的 `FlagConfigurationUpdated` 事件。

```bash
kubectl get events -n flag-demo --sort-by='.metadata.creationTimestamp'
```

Kubernetes Events 是短期运维信号，不是持久审计记录。所有数据源至少同步过一次后，`/readyz` 仍会返回 200；这不能证明之后的数据仍是最新的。应分别验证元数据修订版本、实际 SDK 响应以及数据源/Provider 状态。

### 审计日志

自管 Kubernetes 审计策略文件用于配置 API 服务器，不是可直接应用的常规资源。在 EKS 上，请使用受支持的控制平面审计日志功能。应通过团队策略选择保留期限和访问权限。`evaluator: json` 或 `logFormat: json` 并不能保证记录每次评估的审计日志。

请使用[ArgoCD 通知](./argocd/08-notifications.md)中经过验证的服务、触发器和模板。不要用单独的精简示例覆盖现有的通知 ConfigMap。

---

## 生产环境最佳实践

### 标志生命周期管理

为发布/实验标志指定负责人和评审日期，并与长期存在的运维开关区分开。删除代码分支和定义前，请检查所有应用版本、其他使用者和回滚窗口。只要代码仍依赖某个键，就不要删除其定义。

![临时发布标志在检查使用者和回滚窗口后退役，同时保留选定的最终行为。](../.gitbook/assets/en-gitops-05-feature-flags-9.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-9.html)

### 防止技术债

这是要添加到现有 FeatureFlag 的**元数据片段**。一个 CR 包含多个标志时，这些注解适用于整个资源。评审日期属于团队策略；Operator 不会在该日期自动删除或禁用标志。

```yaml
metadata:
  annotations:
    example.com/owner: checkout-team
    example.com/review-on: "2026-12-31"
```

此只读 CronJob 会报告截至今天（UTC）需要评审的资源以及无效日期。它只能列出其命名空间中的 FeatureFlag，并会遵循分页机制。它使用 ServiceAccount Token 对 API 请求进行身份验证。它不会更改或删除标志，Job 执行成功也不能证明评审已经完成。日志评审/告警需单独配置。

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: flag-review
  namespace: flag-demo
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: flag-review
  namespace: flag-demo
rules:
- apiGroups:
  - core.openfeature.dev
  resources:
  - featureflags
  verbs:
  - list
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: flag-review
  namespace: flag-demo
subjects:
- kind: ServiceAccount
  name: flag-review
  namespace: flag-demo
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: flag-review
---
apiVersion: batch/v1
kind: CronJob
metadata:
  name: flag-review
  namespace: flag-demo
spec:
  schedule: 0 9 * * 1
  timeZone: Etc/UTC
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 1
  failedJobsHistoryLimit: 1
  jobTemplate:
    spec:
      backoffLimit: 1
      activeDeadlineSeconds: 60
      template:
        spec:
          serviceAccountName: flag-review
          restartPolicy: Never
          securityContext:
            runAsNonRoot: true
            runAsUser: 65532
            seccompProfile:
              type: RuntimeDefault
          containers:
          - name: review
            image: python:3.12.13-slim@sha256:229a2c5bfa27522db7815ea81f9bed70af17ccb9de9fc7ad142b1877b5830d36
            command:
            - python
            - -I
            - -B
            - -c
            - |
              import datetime
              import json
              import re
              import ssl
              import urllib.parse
              import urllib.request
              from pathlib import Path

              ANNOTATION = "example.com/review-on"


              def review_dates(items, today):
                  results = []
                  for item in items:
                      metadata = item.get("metadata", {})
                      value = metadata.get("annotations", {}).get(ANNOTATION)
                      if value is None:
                          continue
                      identity = {"namespace": metadata.get("namespace"), "name": metadata.get("name")}
                      try:
                          if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                              raise ValueError("expected YYYY-MM-DD")
                          due = datetime.date.fromisoformat(value)
                      except (ValueError, TypeError):
                          results.append({**identity, "status": "invalid-review-date"})
                          continue
                      if due <= today:
                          results.append({**identity, "status": "review-due", "reviewOn": due.isoformat()})
                  return results


              def fetch_flags(namespace, token, tls_context, open_url=urllib.request.urlopen):
                  endpoint = (
                      "https://kubernetes.default.svc/apis/core.openfeature.dev/v1beta1/namespaces/"
                      + urllib.parse.quote(namespace, safe="") + "/featureflags"
                  )
                  items, cursor = [], ""
                  while True:
                      query = urllib.parse.urlencode({"limit": 500, "continue": cursor})
                      request = urllib.request.Request(endpoint + "?" + query, headers={
                          "Authorization": "Bearer " + token, "Accept": "application/json"
                      })
                      with open_url(request, context=tls_context, timeout=10) as response:
                          page = json.load(response)
                      items.extend(page.get("items", []))
                      cursor = page.get("metadata", {}).get("continue", "")
                      if not cursor:
                          return items


              if __name__ == "__main__":
                  service_account = Path("/var/run/secrets/kubernetes.io/serviceaccount")
                  namespace = (service_account / "namespace").read_text().strip()
                  token = (service_account / "token").read_text().strip()
                  tls_context = ssl.create_default_context(cafile=str(service_account / "ca.crt"))
                  today = datetime.datetime.now(datetime.timezone.utc).date()
                  for result in review_dates(fetch_flags(namespace, token, tls_context), today):
                      print(json.dumps(result))
            resources:
              requests:
                cpu: 50m
                memory: 64Mi
              limits:
                cpu: 200m
                memory: 128Mi
            securityContext:
              allowPrivilegeEscalation: false
              readOnlyRootFilesystem: true
              capabilities:
                drop:
                - ALL
        metadata:
          annotations:
            sidecar.istio.io/inject: 'false'
```

### 紧急关闭开关

设计开关时，应选择明确的布尔值。本示例保持 `ENABLED`，并在没有定向规则的情况下将 `defaultVariant` 改为 on/off。`DISABLED` 可能返回 SDK 调用方的默认值，因此无法保证返回 false。

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: kill-switches
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      external-payment-enabled:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'on'
      recommendation-enabled:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'on'
      notification-enabled:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'on'
```

请在 FeatureFlagSource 中引用此附加 CR，或将其标志合并到现有映射中。手动更改前，请协调该资源的 GitOps 所有权/自愈行为，并准备好相应的 Git 更新。不要全局暂停无关应用。

此 Bash/jq 脚本会拒绝无效操作、带定向规则的标志以及不正确的布尔变体。在同一个 JSON Patch 中执行 `resourceVersion` 测试，可避免覆盖并发变更。发生冲突时，请重新读取状态并确认预期变更。

```bash
#!/usr/bin/env bash
set -euo pipefail
FLAG_NAME="${1:?usage: emergency-kill-switch.sh FLAG on|off}"
FLAG_ACTION="${2:?usage: emergency-kill-switch.sh FLAG on|off}"
case "$FLAG_ACTION" in on|off) ;; *) echo 'action must be on or off' >&2; exit 2 ;; esac
[[ "$FLAG_NAME" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]] || { echo 'invalid flag name' >&2; exit 2; }
FLAG_OBJECT_JSON="$(kubectl get featureflag kill-switches -n flag-demo -o json)"
jq -e --arg flag "$FLAG_NAME" '
  .spec.flagSpec.flags[$flag] as $f |
  ($f != null) and ($f.state == "ENABLED") and
  ($f.variants.on == true) and ($f.variants.off == false) and
  (($f | has("targeting")) | not)
' <<< "$FLAG_OBJECT_JSON" >/dev/null || { echo 'expected an ENABLED boolean kill switch without targeting' >&2; exit 2; }
FLAG_RESOURCE_VERSION="$(jq -er '.metadata.resourceVersion' <<< "$FLAG_OBJECT_JSON")"
FLAG_PATCH="$(jq -nc --arg version "$FLAG_RESOURCE_VERSION" --arg flag "$FLAG_NAME" --arg action "$FLAG_ACTION" '
  [ {op:"test", path:"/metadata/resourceVersion", value:$version},
    {op:"replace", path:("/spec/flagSpec/flags/" + $flag + "/defaultVariant"), value:$action} ]
')"
kubectl patch featureflag kill-switches -n flag-demo --type=json -p "$FLAG_PATCH"
echo 'Configuration updated; verify GitOps reconciliation and actual consumer behavior.'
```

Kubernetes 响应成功只能证明配置已更新。还需验证使用者行为和修订版本：同步/缓存可能存在延迟，某些 Provider 也会保留旧规则。标志变更与工作负载回滚不会自动构成单一事务。

### 渐进式发布策略

根据 SLO 和样本量选择受众、观测窗口和晋级标准。以下是示例流程，不是通用的时间或百分比要求。

| 阶段 | 主要检查 |
|-------|-------------|
| 内部受众 | 行为、兼容性、SDK 就绪情况/默认策略 |
| 有限版本组合 | 错误、延迟、实际曝光和转化 |
| 扩大范围 | 样本是否充足、容量和业务结果 |
| 全部受众 | 标志/工作负载是否实际传播，以及回滚计划 |
| 清理 | 删除代码/定义前检查剩余使用者和回滚窗口 |

通过经过验证的 Kustomize/Git 路径更改权重。哈希分配不是精确的流量百分比，评估次数也不等于独立用户数。

### 尽量降低性能影响

- 在实际环境中测量 RPC/进程内延迟、CPU、内存和同步延迟。不存在通用的 20MB 内存或 5ms 延迟保证。
- 使用文档说明的 Provider 缓存/失效行为。上下文不变时，可在同一个请求内重复使用结果。仅以标志和用户 ID 为键的长期缓存可能无法反映其他属性、规则更新、Provider 变更和回退值。
- 进程内评估使用本地规则。断连后是否保留旧规则，还是返回错误/默认值，取决于 Provider 状态/配置；请验证开关数据的新鲜度。
- 设置截止时间和应用默认策略。除错误外，还应观测 DISABLED/DEFAULT 等原因。初始就绪并不能证明规则是最新的。
- 批量评估和网络优化属于产品/Provider 功能，并非所有 OpenFeature SDK 都普遍支持的统一 API。
---

## 参考资料

### 官方文档

- [flagd 定义和定向规则](https://flagd.dev/reference/flag-definitions/)
- [flagd 监控和初始就绪状态](https://flagd.dev/reference/monitoring/)
- [Operator 0.9.4 配置和 CRD](https://github.com/open-feature/open-feature-operator/tree/v0.9.4/docs)

- [OpenFeature 规范](https://openfeature.dev/specification/)
- [OpenFeature SDK 文档](https://openfeature.dev/docs/reference/intro/)
- [flagd 文档](https://flagd.dev/)
- [OpenFeature Operator](https://github.com/open-feature/open-feature-operator)
- [CNCF OpenFeature 项目](https://www.cncf.io/projects/openfeature/)

### Provider 文档

- [flagd Provider（Go）](https://github.com/open-feature/go-sdk-contrib/tree/main/providers/flagd)
- [flagd Provider（Java）](https://github.com/open-feature/java-sdk-contrib/tree/main/providers/flagd)
- [flagd Provider（Python）](https://github.com/open-feature/python-sdk-contrib/tree/main/providers/openfeature-provider-flagd)
- [flagd Provider（Node.js）](https://github.com/open-feature/js-sdk-contrib/tree/main/libs/providers/flagd)
- [LaunchDarkly OpenFeature Provider](https://launchdarkly.com/docs/sdk/openfeature)
- [Flagsmith OpenFeature Provider](https://docs.flagsmith.com/integrating-with-flagsmith/openfeature)

### 相关内部文档

- [GitOps 概述](./README.md) -- GitOps 原则和工具选择
- [ArgoCD](./argocd/README.md) -- ArgoCD 安装、应用和同步策略
- [FluxCD](./02-fluxcd.md) -- FluxCD 控制器和镜像自动化
- [ArgoCD 流量管理](./argocd/05-traffic-management.md) -- Argo Rollouts 和渐进式交付
- [Istio 流量拆分](../service-mesh/istio/traffic-management/04-traffic-splitting.md) -- 服务网格流量管理
- [Prometheus](../observability/metrics/01-prometheus.md) -- 指标采集和告警
- [Grafana](../observability/grafana/README.md) -- 仪表板创建和可视化

### 社区资源

- [OpenFeature GitHub 组织](https://github.com/open-feature)
- [OpenFeature 生态系统](https://openfeature.dev/ecosystem/) -- Provider、钩子和集成的完整列表
- [功能标志最佳实践（Martin Fowler）](https://martinfowler.com/articles/feature-toggles.html)
