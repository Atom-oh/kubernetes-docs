# Istio 仪表板

> **评审基线**：Istio 1.31；下文说明 Kiali 的兼容性。
> **最后更新**：2026年12月19日

使用 Grafana、Kiali 和 Prometheus 检查已配置的遥测数据。示例是根据官方参考资料并通过离线验证的实验室配置模式；这些配置未经部署，也未经过生产负载测试。后端可用性、身份验证、命名空间权限、存储和版本兼容性都是明确的前置条件。

## 目录

1. [仪表板概述](#dashboard-overview)
2. [Kiali](#kiali)
3. [Grafana 仪表板](#grafana-dashboards)
4. [Prometheus](#prometheus)
5. [创建自定义仪表板](#creating-custom-dashboards)
6. [仪表板集成](#dashboard-integration)
7. [最佳实践](#best-practices)

## 仪表板概述

### 可观测性技术栈架构

Kiali 从 Kubernetes API 读取 Istio 资源并查询 Prometheus；istiod 负责配置代理，而不是向 Kiali 推送配置。Grafana 查询已配置的指标、日志和追踪后端。Prometheus 抓取代理指标，采集器传送访问日志和 span，而追踪应用必须传播上下文。

### 各工具的用途

| 工具 | 主要用途 | 数据源 |
|------|-------------|-------------|
| **Kiali** | 服务拓扑、流量分析、配置验证 | Prometheus、Istio 配置 |
| **Grafana** | 指标可视化、告警、日志分析 | Prometheus、Loki、Tempo |
| **Prometheus** | 指标采集与查询 | Envoy、istiod |
| **Jaeger** | 分布式追踪分析 | Envoy span |

## Kiali

<p align="center">
  <img src="https://istio.io/latest/docs/tasks/observability/kiali/kiali-graph.png" alt="Kiali Service Graph" width="900">
</p>

Kiali 是 Istio 服务网格的**可观测性控制台**。它实时呈现服务拓扑、分析流量流向，并验证 Istio 配置。

### Kiali 的核心价值

1. **服务图可视化**：直观呈现微服务之间的关系和流量流向
2. **实时监控**：实时查看请求速率、错误率和响应时间
3. **配置验证**：检测 VirtualService、DestinationRule 等 Istio CRD 中的错误
4. **mTLS 状态验证**：直观确认服务之间是否应用了 mTLS
5. **分布式追踪集成**：集成 Jaeger 后，可直接从服务图查看追踪

### 安装示例与兼容性

Kiali 2.36.1 于2026年12月14日发布。[Kiali 前置条件页面](https://kiali.io/docs/installation/installation-guide/prerequisites/)（访问于2026年12月19日）列出了 Istio 1.31 对应 Kiali 2.31 及更高版本，以及 Istio 1.32 对应 Kiali 2.34 及更高版本。因此，本章采用的 Istio 1.31 基线处于所列范围内。版本号相同或使用“最新”版本，都不能证明彼此兼容。不要仅为遵循此示例而降级现有网格。

#### 1. 安装 Kiali Operator

```bash
helm repo add kiali https://kiali.org/helm-charts
helm repo update kiali
helm install kiali-operator kiali/kiali-operator \
  --namespace kiali-operator --create-namespace --version 2.36.1
kubectl get pods -n kiali-operator
```

#### 2. 创建权限范围受限、仅供查看的 Kiali CR

必须预先存在一个可访问且包含 Istio 指标的 Prometheus；如果其 Service 名称不同，请相应调整 URL。后文的 Prometheus Operator 示例会在 `istio-system` 中定义 `prometheus`。Operator 会让 Kiali 访问其自身命名空间，以及与发现选择器匹配的命名空间。设置 `cluster_wide_access: false` 后，它会创建命名空间级访问权限，而不是授予服务器集群范围的访问权限。终端用户 RBAC 还可以进一步缩小可见命名空间的范围。

```yaml
apiVersion: kiali.io/v1alpha1
kind: Kiali
metadata:
  name: kiali
  namespace: istio-system
spec:
  deployment:
    cluster_wide_access: false
    discovery_selectors:
      default:
      - matchExpressions:
        - key: kubernetes.io/metadata.name
          operator: In
          values:
          - default
          - app
          - production
    view_only_mode: true
    replicas: 1
    resources:
      requests:
        cpu: 100m
        memory: 256Mi
      limits:
        cpu: 500m
        memory: 1Gi
  auth:
    strategy: token
  external_services:
    prometheus:
      url: http://prometheus.istio-system.svc.cluster.local:9090
    grafana:
      enabled: false
    tracing:
      enabled: false
```

将其保存为 `kiali-cr.yaml`，然后应用配置。在调和之前，先创建预期的应用命名空间。Kiali 不会自动继承 Istio 的发现选择器。旧的 `accessible_namespaces` 字段已在 Kiali 2.0 中移除。在配置好端点、凭据和兼容性之前，Grafana 和追踪后端集成都处于禁用状态。

```bash
kubectl apply -f kiali-cr.yaml
kubectl get kiali,pods -n istio-system
kubectl port-forward -n istio-system svc/kiali 20001:20001
```

如需外部访问，请另行配置受维护的 Ingress/Gateway、TLS 证书、身份验证，以及浏览器可访问的 URL。本示例不会安装 Ingress Controller、cert-manager 签发者或公共端点。代理状态功能可能依赖 istiod 的调试 API；如果有意禁用该 API，请设置 `external_services.istio.istio_api_enabled: false` 并接受相应的功能限制，不要假定所有视图都可用。

### 访问 Kiali

端口转发后，打开 `http://localhost:20001`。Token 身份验证使用 Kubernetes ServiceAccount token，并遵守该账户的命名空间权限。请使用权限符合预期的专用查看者身份；不要为了方便登录而使用 Kiali server/Operator 的 ServiceAccount 充当管理员账户。对于已创建并正确绑定的账户：

```bash
kubectl create token kiali-viewer -n default --duration=1h
```

实际 token 有效期由 API server 决定。Token 策略支持单个集群。多集群/OIDC 部署需要按文档配置身份验证、注册重定向 URI 并设置命名空间授权；只有客户端 ID 和签发者 URL 并不足以构成完整的生产配置。请参阅 [Kiali 前置条件](https://kiali.io/docs/installation/installation-guide/prerequisites/)和[命名空间管理](https://kiali.io/docs/configuration/namespace-management/)。

### Kiali 的主要功能

#### 1. 服务图（Graph）

**概述**：
- 按命名空间呈现服务拓扑
- 显示流量流向和请求速率（RPS）
- 呈现错误率和响应时间
- 验证按版本划分的流量分布

流量动画展示所选时间窗口和刷新间隔内汇总的流量。它既不是数据包捕获，也不是每个请求对应一个点。进行定量分析时，请使用边指标。

**图视图类型**：

| 视图类型 | 说明 | 使用场景 |
|-----------|-------------|--------------|
| **App Graph** | 应用级视图 | 了解服务依赖关系 |
| **Versioned App Graph** | 按版本划分的应用视图 | 金丝雀发布监控 |
| **Workload Graph** | 工作负载级视图 | Deployment/StatefulSet 级分析 |
| **Service Graph** | Service 级视图 | 以 Kubernetes Service 为中心的视图 |

**图筛选选项**：

```yaml
# Edge label display
- Request percentage: Traffic distribution rate (%)
- Request rate: Request rate (RPS)
- Response time: Selected latency statistic
- Throughput: Throughput (bytes/sec)

# Display options
- Traffic Animation: Real-time traffic flow
- Service Nodes: Show service nodes
- Traffic Distribution: Version-based traffic distribution
- Security: mTLS lock icon
- Circuit Breakers: Circuit breaker status
- Virtual Services: VirtualService icon
```

**查找/隐藏功能**：
```
# Find slow edges
Find: response time > 1s
Expression: rt > 1000

# Find unhealthy nodes
Find: unhealthy nodes
Expression: ! healthy

# Hide specific services
Hide: kube-system namespace
```

#### 2. Applications 视图

每个应用的详细信息：

- **概览**：总体状态摘要
- **流量**：入站/出站流量指标
  - 请求量（RPS）
  - 请求持续时间（P50、P95、P99）
  - 请求大小/响应大小
- **入站指标**：入站流量分析
  - 来源工作负载
  - 请求协议（HTTP/gRPC/TCP）
  - 响应代码
- **出站指标**：出站流量分析
  - 目标服务
  - 响应时间
  - 错误率

#### 3. Workloads 视图

每个工作负载（Deployment、StatefulSet 等）的详细信息：

- **Pods**：Pod 列表和状态
- **Services**：已连接的 Service 列表
- **日志**：Pod 实时日志（Envoy + 应用）
- **指标**：工作负载指标
  - 请求量
  - 持续时间（P50/P95/P99）
  - 错误率
- **追踪**：与 Jaeger 集成的分布式追踪
- **Envoy**：Envoy 配置验证
  - 集群
  - 监听器
  - 路由
  - 引导配置

#### 4. Services 视图

每个 Kubernetes Service 的详细信息：

- **概览**：Service 元数据
- **流量**：流量指标
- **入站指标**：按客户端分析请求
- **追踪**：Service 调用追踪

#### 5. Istio 配置验证（Istio Config）

Kiali 使用可用的集群状态验证受支持的 Istio 资源。仅供查看的示例可以检查配置；编辑配置需要另行授予相应权限。绿色勾号表示已通过已实现的检查，但不能证明运行时行为正确。

**验证目标**：
- VirtualService
- DestinationRule
- Gateway
- ServiceEntry
- Sidecar
- PeerAuthentication
- RequestAuthentication
- AuthorizationPolicy
- Telemetry

**验证级别**：

| 图标 | 级别 | 说明 |
|------|-------------|-------------|
| ✅ | 有效 | 已通过可用检查 |
| ⚠️ | 警告 | 可能存在问题（违反最佳实践） |
| ❌ | 错误 | 检测到配置错误；API 准入仍可能成功 |

**验证示例：KIA1107，未找到子集**

在命名空间 `default` 中，短主机名 `reviews` 会解析为 `reviews.default.svc.cluster.local`；仅使用这两种形式之一并不会造成主机名不匹配。KIA0101 表示 AuthorizationPolicy 中引用的命名空间未找到。以下示例特意配置为错误：路由指向 `v2`，但只定义了 `v1`：

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: reviews
  namespace: default
spec:
  hosts:
  - reviews.default.svc.cluster.local
  http:
  - route:
    - destination:
        host: reviews.default.svc.cluster.local
        subset: v2
---
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: reviews
  namespace: default
spec:
  host: reviews.default.svc.cluster.local
  subsets:
  - name: v1
    labels:
      version: v1
```

请定义引用的子集并部署匹配的 Service 端点，或改为路由到预期的现有子集。假设两个 Bookinfo 版本都存在，以下 DestinationRule 会提供这两个标签：

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: reviews
  namespace: default
spec:
  host: reviews.default.svc.cluster.local
  subsets:
  - name: v1
    labels:
      version: v1
  - name: v2
    labels:
      version: v2
```

Kubernetes 可以接受存在语义路由错误的清单，因此配置警告/错误与 API 准入失败并不相同。

#### 6. 安全性

**mTLS 状态验证**

结合图中的安全指示器、所选流量时间窗口和实际生效的 PeerAuthentication 进行检查。观察到 mTLS 流量并不能证明明文流量已被禁止：在 PERMISSIVE 模式下，整个观测窗口内的流量都可能是加密的。没有流量或遥测数据并不能证明服务安全，单凭策略标签也无法确定授权是否有效。请结合配置以及允许/拒绝流量测试进行确认。

**安全仪表板**：
- 按命名空间查看 mTLS 状态
- PeerAuthentication 策略应用状态
- AuthorizationPolicy 的效果

#### 7. 分布式追踪集成

Kiali 与 Jaeger 集成，可直接从服务图查看追踪。

**使用方法**：
1. 在图中单击服务节点
2. 单击“查看追踪”链接
3. 自动跳转到 Jaeger UI，查看该服务的追踪

**追踪详情**：
- Span 持续时间（每个服务的处理时间）
- 已插桩 span 的属性/事件（不会自动捕获请求头）
- 错误详情
- 服务依赖关系图

### Kiali 高级功能

#### 流量转移可视化

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: reviews-canary
  namespace: default
spec:
  hosts:
  - reviews.default.svc.cluster.local
  http:
  - route:
    - destination:
        host: reviews.default.svc.cluster.local
        subset: v1
      weight: 90
    - destination:
        host: reviews.default.svc.cluster.local
        subset: v2
      weight: 10
---
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: reviews
  namespace: default
spec:
  host: reviews.default.svc.cluster.local
  subsets:
  - name: v1
    labels:
      version: v1
  - name: v2
    labels:
      version: v2
```

配置的权重为 90/10；Kiali 显示所选时间窗口内观测到的请求速率。采样差异、错误和路由条件都可能使观测到的占比有所不同。本示例假设两个子集都有匹配的端点。

**金丝雀发布监控**：
- 按版本查看观测到的请求速率，并与配置的 90/10 权重对比
- 按版本比较错误率
- 按版本查看响应时间（P50、P95、P99）
- 使用实时流量动画验证流量分布

#### 命名空间隔离与访问控制

这是同一 Kiali 实例的另一种选择器配置，不是额外部署一个会造成重叠的实例。禁用集群范围访问后，服务器的访问范围仅限于 `team-a` 和其自身的控制平面命名空间；用户 RBAC 仍然适用。OpenID 设置是单独的身份验证任务；除非配置了自定义 `/auth` 前缀，否则现代 Keycloak 默认使用 `/realms/...`。

```yaml
apiVersion: kiali.io/v1alpha1
kind: Kiali
metadata:
  name: kiali
  namespace: istio-system
spec:
  deployment:
    cluster_wide_access: false
    discovery_selectors:
      default:
      - matchLabels:
          kubernetes.io/metadata.name: team-a
    view_only_mode: true
    replicas: 1
    resources:
      requests:
        cpu: 100m
        memory: 256Mi
      limits:
        cpu: 500m
        memory: 1Gi
  auth:
    strategy: token
```

## Grafana 仪表板

### Istio 官方仪表板

下表目录根据下载的 **Istio 1.31.0 各修订版本**核对过，而不只是核对仪表板标题。请选择与已安装 Istio 版本对应的修订版本，并在导入时映射其 Prometheus 数据源。仪表板的最新修订版并不自动兼容旧版网格。

| 仪表板 | ID | 已验证的修订版 | 范围 |
|---|---:|---:|---|
| Istio Mesh | 7639 | 330 | 全局流量、成功请求/4xx/5xx、工作负载概览和组件版本 |
| Istio Service | 7636 | 329 | 客户端/服务器请求量、持续时间、大小、TCP 流量及源/目标工作负载 |
| Istio Workload | 7630 | 330 | 工作负载入站/出站 HTTP 和 TCP 指标 |
| Istio Performance | 11829 | 329 | 代理/istiod vCPU、内存、磁盘、数据速率和 goroutine |
| Istio Control Plane | 7645 | 329 | 资源、xDS 推送/错误/耗时、验证和注入 webhook |
| Istio Wasm Extension | 13277 | 287 | Wasm VM/运行时/缓存/远程加载状态 |
| Istio Ztunnel | 21306 | 97 | Ambient L4 连接、字节数、DNS、xDS 和进程资源 |

Service 仪表板的 `service` 变量表示服务主机名，其 1.31 修订版使用 `srcns`/`dstns` 筛选器，而不是通用的 `namespace` 变量。Workload 仪表板使用 `namespace` 和 `workload`。配置深层链接前，请检查已下载修订版中的变量。ID 7636、11829 和 13277 分别对应 **Service、Performance 和 Wasm**，而不是 Workload、通用 Mesh 和 Gateway。

通过 Grafana 的仪表板 UI 导入并选择数据源。对于全新的测试环境，Istio 固定版本的 `samples/addons/grafana.yaml` 会捆绑其仪表板；该示例未针对生产环境进行加固。对于现有部署，请使用其文档说明的配置机制，而不是再安装一个 Grafana。

### 社区 Loki 仪表板 14876

已验证的目录条目为 **Grafana Loki Dashboard for Istio Service Mesh**，修订版为 3。它针对特定 Envoy 文本格式使用 `pattern` 解析器，包含 `status_code` 和 `req_id`，并提供数据源/标签/job/instance 变量。其面板包含请求/状态计数、字节数、近期请求、持续时间，以及访客/路径/user-agent 汇总。它不能证明 mTLS 安全，也不包含此前在此处声称的所有面板。

```bash
curl -fL -o istio-loki-dashboard.json \
  https://grafana.com/api/dashboards/14876/revisions/3/download
```

先检查文件，再通过 UI 导入并绑定其 Loki 数据源。创建带标签的 ConfigMap 并不能解决数据源输入配置，也不会安装仪表板加载器。此社区修订版不能直接兼容本指南中的 JSON provider/Alloy 标签。该格式请使用[日志章节中已核实的仪表板和查询](03-logging.md)，或明确调整解析器、字段和标签。根据日志推导的统计数据仅反映保留的日志，可能会受筛选/采样影响而产生偏差。

### 指标告警规则

以下示例是 **Prometheus Operator 的 PrometheusRule**，不是由 Grafana 管理的告警配置。Grafana 管理的规则使用 query-data/condition/UID 字段；若选择这种方式，请在 Grafana 中配置并导出受支持的格式。下面的 Operator 会选择 `istio-system` 中的规则。阈值仅供示例，应根据 SLO 和流量规模进行调整；HTTP 5xx 并不能完整定义 gRPC/应用故障。

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: istio-alerts
  namespace: istio-system
spec:
  groups:
  - name: istio-service-alerts
    rules:
    - alert: HighErrorRate
      expr: sum by (destination_service_name, destination_service_namespace) (rate(istio_requests_total{reporter="destination",response_code=~"5.."}[5m]))
        / sum by (destination_service_name, destination_service_namespace) (rate(istio_requests_total{reporter="destination"}[5m]))
        > 0.05
      for: 2m
      labels:
        severity: warning
      annotations:
        summary: High HTTP error fraction for {{ $labels.destination_service_name }}
        description: Error fraction is {{ $value | humanizePercentage }}
    - alert: HighLatency
      expr: histogram_quantile(0.95, sum by (destination_service_name, destination_service_namespace,
        le) (rate(istio_request_duration_milliseconds_bucket{reporter="destination"}[5m]))) > 1000
      for: 5m
      labels:
        severity: warning
      annotations:
        summary: P95 HTTP duration exceeds1000ms
    - alert: UpstreamOverflow
      expr: sum by (destination_service_name, destination_service_namespace) (rate(istio_requests_total{response_flags=~".*UO.*",reporter="source"}[5m]))
        > 0
      for: 1m
      labels:
        severity: warning
      annotations:
        summary: Source proxy reports upstream overflow
    - alert: PlaintextMeshTraffic
      expr: sum by (source_workload, source_workload_namespace, destination_workload, destination_workload_namespace)
        (rate(istio_requests_total{connection_security_policy="none",reporter="destination"}[5m])) > 0
      for: 5m
      labels:
        severity: warning
      annotations:
        summary: Observed plaintext traffic; inspect intended PeerAuthentication
```

错误表达式仍然是一个比例，因此 `humanizePercentage` 会正确显示它。上游溢出可能无法到达目标，因此此处使用源端报告。缺少明文流量指标并不能证明已强制执行 STRICT。

## Prometheus

### Prometheus Operator 实验室配置

本配置假设已单独安装兼容的 Prometheus Operator/CRD，并且 EKS EC2 节点上有可用的 `gp3` StorageClass（其他平台则使用适当的存储类）。它不会安装 Operator、配置 EBS，也不会配置生产环境存储/高可用方案。内存/CPU/存储数值仅供示例。请使用此部署或现有的 Prometheus 部署，不要重复搭建抓取技术栈。

默认情况下，以下 ServiceMonitor、PodMonitor 和 PrometheusRule 选择器会匹配此 CR 所在命名空间中的所有相应资源。因此，它们也会包含[指标章节](01-metrics.md)中的监视器，那些监视器没有设置旧示例中不匹配的标签。监视器资源的选择，与各监视器发现的工作负载命名空间，是两项不同的设置。以下 RBAC 用于 Kubernetes 目标发现；其他抓取类型可能需要不同权限。

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus-istio
  namespace: istio-system
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: prometheus-istio-discovery
rules:
- apiGroups:
  - ''
  resources:
  - services
  - endpoints
  - pods
  verbs:
  - get
  - list
  - watch
- apiGroups:
  - discovery.k8s.io
  resources:
  - endpointslices
  verbs:
  - get
  - list
  - watch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: prometheus-istio-discovery
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: prometheus-istio-discovery
subjects:
- kind: ServiceAccount
  name: prometheus-istio
  namespace: istio-system
---
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: istio
  namespace: istio-system
spec:
  replicas: 1
  retention: 15d
  retentionSize: 50GB
  serviceAccountName: prometheus-istio
  podMetadata:
    labels:
      monitoring-stack: istio
  serviceMonitorSelector: {}
  podMonitorSelector: {}
  ruleSelector: {}
  resources:
    requests:
      cpu: 1000m
      memory: 4Gi
    limits:
      cpu: 2000m
      memory: 8Gi
  storage:
    volumeClaimTemplate:
      spec:
        accessModes:
        - ReadWriteOnce
        resources:
          requests:
            storage: 100Gi
        storageClassName: gp3
---
apiVersion: v1
kind: Service
metadata:
  name: prometheus
  namespace: istio-system
spec:
  selector:
    monitoring-stack: istio
  ports:
  - name: http
    port: 9090
    targetPort: 9090
  type: ClusterIP
```

如需长期存储，只有在部署并保护目标后，才应合并 remote-write 配置块。以下 URL 假设 `observability` 中有一个 VictoriaMetrics Service；请按实际后端调整。两个 Prometheus 副本会抓取相同的目标，因此远程存储需要有意设计高可用/去重方案并设置副本标签。仅将 `replicas` 改为 2，并不能使汇总后的远程指标保持正确。请在目标环境中验证持久性、故障行为和容量。

```yaml
spec:
  remoteWrite:
  - url: http://victoria-metrics.observability.svc.cluster.local:8428/api/v1/write
    queueConfig:
      capacity: 10000
      maxShards: 5
      minShards: 1
      maxSamplesPerSend: 5000
```

### Prometheus 查询示例

#### 黄金信号

延迟单位为毫秒。饱和度示例展示活跃连接数和断路器状态 gauge；没有可用于自动计算利用率分母的标准 `cx_max` 指标。

```promql
# 1. Latency
histogram_quantile(0.95,
  sum(rate(istio_request_duration_milliseconds_bucket{
    reporter="destination"
  }[5m])) by (destination_service_name, destination_service_namespace, le)
)

# 2. Traffic
sum(rate(istio_requests_total{reporter="destination"}[1m])) by (destination_service_name, destination_service_namespace)

# 3. Errors (error rate)
sum(rate(istio_requests_total{response_code=~"5..", reporter="destination"}[5m])) by (destination_service_name, destination_service_namespace)
/
sum(rate(istio_requests_total{reporter="destination"}[5m])) by (destination_service_name, destination_service_namespace)
* 100

# 4. Saturation
envoy_cluster_upstream_cx_active
envoy_cluster_circuit_breakers_default_cx_open
```

## 创建自定义仪表板

### Grafana 仪表板 JSON 模板

这是一个可用于导入/文件配置的经典仪表板对象。请提供现有的 `prometheus` 数据源 UID。每个面板都会筛选命名空间和服务；按来源划分的表格还会保留来源命名空间。

```json
{
  "title": "Custom Istio Service Dashboard",
  "tags": [
    "istio",
    "custom"
  ],
  "timezone": "browser",
  "version": 1,
  "panels": [
    {
      "id": 1,
      "title": "Request Rate",
      "type": "timeseries",
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 0
      },
      "targets": [
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\"}[5m])) by (response_code)",
          "legendFormat": "{{ response_code }}",
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "palette-classic"
          },
          "custom": {
            "drawStyle": "line",
            "lineInterpolation": "linear",
            "fillOpacity": 10
          },
          "unit": "reqps"
        }
      },
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    },
    {
      "id": 2,
      "title": "P95 Latency",
      "type": "gauge",
      "gridPos": {
        "h": 8,
        "w": 6,
        "x": 12,
        "y": 0
      },
      "targets": [
        {
          "expr": "histogram_quantile(0.95, sum(rate(istio_request_duration_milliseconds_bucket{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\"}[5m])) by (le))",
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "ms",
          "thresholds": {
            "mode": "absolute",
            "steps": [
              {
                "value": 0,
                "color": "green"
              },
              {
                "value": 500,
                "color": "yellow"
              },
              {
                "value": 1000,
                "color": "red"
              }
            ]
          },
          "max": 2000
        }
      },
      "options": {
        "showThresholdLabels": true,
        "showThresholdMarkers": true
      },
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    },
    {
      "id": 3,
      "title": "Error Rate",
      "type": "stat",
      "gridPos": {
        "h": 8,
        "w": 6,
        "x": 18,
        "y": 0
      },
      "targets": [
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\", response_code=~\"5..\"}[5m])) / sum(rate(istio_requests_total{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\"}[5m])) * 100",
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "percent",
          "thresholds": {
            "mode": "absolute",
            "steps": [
              {
                "value": 0,
                "color": "green"
              },
              {
                "value": 1,
                "color": "yellow"
              },
              {
                "value": 5,
                "color": "red"
              }
            ]
          }
        }
      },
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    },
    {
      "id": 4,
      "title": "Request by Source",
      "type": "table",
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 8
      },
      "targets": [
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\"}[5m])) by (source_workload, source_workload_namespace, response_code)",
          "format": "table",
          "instant": true,
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "transformations": [
        {
          "id": "organize",
          "options": {
            "excludeByName": {
              "Time": true
            },
            "indexByName": {
              "source_workload": 0,
              "response_code": 1,
              "Value": 2
            },
            "renameByName": {
              "source_workload": "Source",
              "response_code": "Code",
              "Value": "RPS"
            }
          }
        }
      ],
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    },
    {
      "id": 5,
      "title": "Upstream Overflow and Retry Exhaustion",
      "type": "timeseries",
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 12,
        "y": 8
      },
      "targets": [
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"source\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\", response_flags=~\".*UO.*\"}[5m]))",
          "legendFormat": "Upstream overflow",
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        },
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"source\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\", response_flags=~\".*URX.*\"}[5m]))",
          "legendFormat": "Retry/connect attempts exhausted",
          "refId": "B",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    }
  ],
  "templating": {
    "list": [
      {
        "name": "namespace",
        "type": "query",
        "query": "label_values(istio_requests_total, destination_service_namespace)",
        "datasource": {
          "type": "prometheus",
          "uid": "prometheus"
        },
        "current": {
          "selected": true,
          "text": "default",
          "value": "default"
        },
        "multi": false
      },
      {
        "name": "service",
        "type": "query",
        "query": "label_values(istio_requests_total{destination_service_namespace=\"$namespace\"}, destination_service_name)",
        "datasource": {
          "type": "prometheus",
          "uid": "prometheus"
        },
        "current": {},
        "multi": false
      }
    ]
  },
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "refresh": "30s",
  "uid": "custom-istio-service"
}
```

### 仪表板文件配置

将上面的完整 JSON 对象保存为 `custom-istio-service.json`。不要在配置的仪表板文件中放入省略号或 HTTP API 的 `{ "dashboard": ... }` 包装对象。

```bash
kubectl create configmap grafana-dashboard-custom-istio \
  --from-file=custom-istio-service.json -n observability \
  --dry-run=client -o yaml | kubectl apply -f -
```

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-istio-provider
  namespace: observability
data:
  istio.yaml: |
    apiVersion: 1
    providers:
    - name: istio
      orgId: 1
      folder: Istio
      type: file
      disableDeletion: false
      editable: false
      options:
        path: /var/lib/grafana/istio-dashboards
```

将这些挂载合并到现有的 Grafana Deployment/Helm values 中，并保留其镜像、凭据、存储、探针和其他容器。容器名称必须与实际 Deployment 中的名称一致。通过 `subPath` 挂载的 provider 文件发生变化时，需要按计划滚动 Pod。如果已配置仪表板 sidecar，请遵循其 Chart 设置；仅添加 `grafana_dashboard` 标签不会安装或配置加载器。

```yaml
spec:
  template:
    spec:
      containers:
      - name: grafana
        volumeMounts:
        - name: istio-dashboards
          mountPath: /var/lib/grafana/istio-dashboards
          readOnly: true
        - name: istio-provider
          mountPath: /etc/grafana/provisioning/dashboards/istio.yaml
          subPath: istio.yaml
          readOnly: true
      volumes:
      - name: istio-dashboards
        configMap:
          name: grafana-dashboard-custom-istio
      - name: istio-provider
        configMap:
          name: grafana-istio-provider
```

## 仪表板集成

### Kiali → Grafana 和追踪链接

这些是可选的 Kiali CR 片段，可合并到前面的示例中。Kiali server 必须能够访问 `internal_url`；用户的浏览器必须能够访问 `external_url`。Kiali 必须通过身份验证访问 Grafana API，并找到完全匹配的仪表板名称。请使用 Kiali 支持的 Secret 引用配置凭据，并在适用时信任私有 CA；此片段不会创建凭据或公共端点。

```yaml
spec:
  external_services:
    grafana:
      enabled: true
      internal_url: http://grafana.observability.svc.cluster.local:3000
      external_url: https://grafana.example.com
      datasource_uid: prometheus
      dashboards:
      - name: Istio Service Dashboard
        variables:
          datasource: var-datasource
          service: var-service
      - name: Istio Workload Dashboard
        variables:
          datasource: var-datasource
          namespace: var-namespace
          workload: var-workload
```

对于追踪章节中的 Jaeger HTTP 查询端点，当前配置应放在 `external_services.tracing` 下；端口 16686 使用 `use_grpc: false`。启用之前，请验证后端/API 兼容性和身份验证；仅 HTTP 传输支持 OAuth2 注入。Jaeger 和 Tempo 集成是可选项，且需要分别配置。Kiali 自定义仪表板使用自己的数据模式；不能将 Grafana JSON 直接放入 `external_services.custom_dashboards` 列表中。

```yaml
spec:
  external_services:
    tracing:
      enabled: true
      provider: jaeger
      internal_url: http://jaeger-query.observability.svc.cluster.local:16686
      external_url: https://jaeger.example.com
      use_grpc: false
```

### Grafana → Jaeger 链接

将 exemplar 映射合并到现有的 Prometheus 数据源配置中。名称必须与实际的 exemplar 标签匹配（通常为 `trace_id`），而 `jaeger` 必须是现有数据源 UID；这不会生成 exemplars。

```yaml
# Prometheus datasource configuration
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-datasources
data:
  prometheus.yaml: |
    apiVersion: 1
    datasources:
    - name: Prometheus
      type: prometheus
      jsonData:
        exemplarTraceIdDestinations:
        - datasourceUid: jaeger
          name: trace_id
```

### Loki → Tempo 集成

将以下字段合并到现有 Loki 数据源中。它们要求日志中存在实际的 `trace_id` 字段、已启用追踪，并且相同的追踪保留在 Tempo 中；`request_id` 不是 trace ID。

```yaml
# Loki datasource configuration
apiVersion: 1
datasources:
- name: Loki
  type: loki
  jsonData:
    derivedFields:
    - datasourceUid: tempo
      matcherRegex: '"trace_id"\s*:\s*"([0-9a-fA-F]{32})"'
      name: TraceID
      url: '$${__value.raw}'
      urlDisplayLabel: 'View Trace'
```

## 最佳实践

### 1. 仪表板组织

```
Grafana Folder Structure:
├── Istio/
│   ├── Overview/
│   │   ├── Istio Mesh Dashboard
│   │   └── Istio Control Plane Dashboard
│   ├── Services/
│   │   ├── Istio Service Dashboard
│   │   └── Custom Service Dashboards
│   ├── Workloads/
│   │   └── Istio Workload Dashboard
│   ├── Gateways/
│   │   └── Istio Gateway Dashboard
│   └── Logs/
│       ├── Loki Istio Dashboard (#14876)
│       └── Access Log Analysis
```

### 2. 变量使用

在所有仪表板中使用一致的变量：

```json
{
  "templating": {
    "list": [
      {"name": "datasource", "type": "datasource"},
      {"name": "namespace", "type": "query"},
      {"name": "service", "type": "query"},
      {"name": "workload", "type": "query"},
      {"name": "interval", "type": "interval", "auto": true}
    ]
  }
}
```

### 3. 告警管理

- **分级告警**：严重（PagerDuty）→ 警告（Slack）→ 信息（电子邮件）
- **告警分组**：按服务、命名空间分组
- **静默规则**：在维护期间静默告警

### 4. 性能优化

```ini
# Grafana configuration
[dashboards]
min_refresh_interval = 10s

[panels]
disable_sanitize_html = false

[dataproxy]
timeout = 30
```

**查询优化**：
- 使用 Recording Rules 预先计算频繁使用的查询
- 使用 `$__rate_interval` 设置 Prometheus rate 窗口；`$__interval` 控制查询步长/分桶
- 使用 `rate()` 计算每秒速率，使用 `increase()` 计算区间总量；两者都会处理计数器重置

### 5. 访问控制

这些设置会禁用匿名访问/注册，并将默认 Viewer 组织角色分配给用户；它们并不是完整的逐资源 RBAC 策略。在对外开放之前，请通过 Kubernetes Secret 和 Grafana 文档说明的 Secret 机制配置现有部署的管理员凭据。此 ConfigMap 本身不会设置密码。

```yaml
# Grafana authentication and default organization role
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-config
data:
  grafana.ini: |
    [auth]
    disable_login_form = false

    [auth.anonymous]
    enabled = false

    [auth.basic]
    enabled = true

    [users]
    allow_sign_up = false
    auto_assign_org = true
    auto_assign_org_role = Viewer

    [security]
    admin_user = admin
```

### 6. 备份与恢复

备份已配置的仪表板/数据源文件，并使用 Grafana 支持的 UI/API 导出由 UI 管理的仪表板。要实现完整恢复，还需要 Grafana 数据库、配置和插件，并采用与应用状态一致的备份流程。不存在 `grafana-cli admin export-dashboard` 命令。

Prometheus 快照使用其 admin HTTP API，而不是 `promtool tsdb snapshot`。必须有意在受保护的维护端点上启用该 API。将选定的 Prometheus Pod 端口转发到 localhost 后，可使用以下维护示例：

```bash
curl -fsS -X POST http://localhost:9090/api/v1/admin/tsdb/snapshot
```

响应会给出服务器数据目录下的快照目录。请将已完成的快照复制到备份目标位置；存放在同一磁盘上的快照不构成独立备份。请分别验证恢复、保留策略和 remote-write 恢复。本文件审计期间未执行任何备份/部署操作。

## 参考资料

### 官方文档
- [Kiali 文档](https://kiali.io/docs/)
- [Kiali 前置条件与 Istio 兼容性](https://kiali.io/docs/installation/installation-guide/prerequisites/)（访问于2026年12月19日）
- [Istio 可观测性](https://istio.io/latest/docs/tasks/observability/)
- [Grafana 仪表板](https://grafana.com/grafana/dashboards/)
- [Prometheus Operator](https://prometheus-operator.dev/)

### 社区仪表板
- [Grafana Loki Dashboard for Istio（#14876）](https://grafana.com/grafana/dashboards/14876)
- [Istio Workload Dashboard（#7630）](https://grafana.com/grafana/dashboards/7630)
- [Istio Performance Dashboard（#11829）](https://grafana.com/grafana/dashboards/11829)
- [Istio Wasm Extension Dashboard（#13277）](https://grafana.com/grafana/dashboards/13277)

### 参考资料
- [Kiali 架构](https://kiali.io/docs/architecture/architecture/)
- [Grafana 最佳实践](https://grafana.com/docs/grafana/latest/best-practices/)
- [Prometheus 查询示例](https://prometheus.io/docs/prometheus/latest/querying/examples/)
