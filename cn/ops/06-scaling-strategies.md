# 扩展策略

> **生产环境验证**：采用 Spot 之前，请使用 [EKS Spot 生产实验与结果评估](./17-spot-production-experiments.md) 验证回收、回退、正确性和成本。配置示例和预计节省金额并非测量结果。

> **审查基线**：Prometheus Adapter 0.12.0 / chart 5.3.0、KEDA 2.21.0、VPA 1.8.0 / 官方 chart 0.14.0、Goldilocks 4.16.2 / chart 11.2.0\
> **最后审查日期**：2026年10月16日。已检查版本化的 charts、CRD、Kubernetes OpenAPI 和本地渲染结果。未进行实时安装、负载测试、SQS/数据库访问或 Pod 调整大小。

< [上一页：GitOps 自动化](05-gitops-automation.md) | [目录](README.md) | [下一页：运维告警](07-observability-alerts.md) >

分别使用自定义指标 HPA、KEDA、VPA 和 Spot 放置。**一个自动扩缩器必须独占某个工作负载的副本数控制权**。以 `podinfo` 为目标的 HPA、RPS ScaledObject 和 Cron ScaledObject 是互斥的替代方案；不要同时应用它们。

KEDA 2.21 的官方部署文档列出的已测试 Kubernetes 版本范围为 1.34–1.36。请检查该范围，并另行验证更新的发行版。此处对原生对象的检查使用了 Kubernetes 1.36.2 OpenAPI；这不属于实时兼容性测试。

AWS 上的亲自测试经验见 [EKS 扩容信号（CPU 与进行中的请求）、数据库连接限制和搜索节点瓶颈](https://blog.atomai.click/eks-scaling-signals/)（韩语）。

## 1. HPA 和自定义指标

![抓取的指标值、适配器查询响应、API 聚合，以及 HPA 控制器对 Deployment 执行的扩缩更新。](../.gitbook/assets/en-ops-06-scaling-strategies-0.png)

[交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-ops-06-scaling-strategies-0.html)

| API | 本示例中的提供方 | 职责 |
|---|---|---|
| `metrics.k8s.io` | metrics-server | CPU 和内存资源指标 |
| `custom.metrics.k8s.io` | Prometheus Adapter | 与 Pod 等 Kubernetes 对象相关联的指标 |
| `external.metrics.k8s.io` | 选择 KEDA 时使用的 KEDA metrics API server | 外部事件指标 |

Prometheus Adapter 也可以提供资源/外部 API，但本示例仅启用自定义指标。避免让多个组件争用同一个 APIService 的所有权。仅安装 CloudWatch Exporter 并不会创建 Kubernetes 外部指标 API。

### 前提条件和演示应用

准备好 metrics-server、Prometheus Operator/Prometheus 和 cert-manager。将 values 中的 Prometheus Service 地址替换为实际端点。其 `serviceMonitorSelector` 和 `serviceMonitorNamespaceSelector` 必须能够选中 `scaling-demo` 中的 ServiceMonitor。确认采集到的时间序列包含预期的 `namespace`、`pod` 和 `service` 目标标签。

下方的 Podinfo 6.15.0 公共多平台镜像摘要已验证。改编此示例时，请替换为经过批准、能够实现实际指标、探针和关闭约定的应用。

```yaml
# fixtures/application.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: scaling-demo
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: podinfo
  template:
    metadata:
      labels:
        app: podinfo
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 45
      containers:
        - name: podinfo
          image: ghcr.io/stefanprodan/podinfo@sha256:ec73780a8425f59ea49f5bc8cdff0d598805a224fbaa1f86c67a244f250fa9da
          ports:
            - name: http
              containerPort: 9898
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
---
apiVersion: v1
kind: Service
metadata:
  name: podinfo
  namespace: scaling-demo
  labels:
    app: podinfo
spec:
  selector:
    app: podinfo
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  selector:
    matchLabels:
      app: podinfo
  namespaceSelector:
    matchNames: [scaling-demo]
  endpoints:
    - port: http
      path: /metrics
      interval: 15s
```

Podinfo 的 `http_requests_total` 是一个 HTTP 请求计数器。健康检查等运维请求也可能计入其中，因此不要假定它只测量生产业务流量。避免再添加另一条基于注解的抓取路径，以免重复采集同一目标。

### Adapter 配置

```yaml
# fixtures/adapter-values.yaml
replicas: 2
prometheus:
  url: http://prometheus.monitoring.svc
  port: 9090
certManager:
  enabled: true
podDisruptionBudget:
  enabled: true
  minAvailable: 1
  maxUnavailable: null
resources:
  requests:
    cpu: 100m
    memory: 128Mi
  limits:
    cpu: 500m
    memory: 512Mi
rules:
  default: false
  external: []
  custom:
    - seriesQuery: 'http_requests_total{namespace="scaling-demo",pod!=""}'
      resources:
        overrides:
          namespace:
            resource: namespace
          pod:
            resource: pod
      name:
        matches: "^http_requests_total$"
        as: http_requests_per_second
      metricsQuery: 'sum(rate(http_requests_total{<<.LabelMatchers>>}[2m])) by (<<.GroupBy>>)'
```

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm upgrade --install prometheus-adapter prometheus-community/prometheus-adapter \
  --version 5.3.0 --namespace monitoring --create-namespace \
  --kube-context "$TARGET_CONTEXT" --values adapter-values.yaml

kubectl --context "$TARGET_CONTEXT" get --raw \
  /apis/custom.metrics.k8s.io/v1beta1
```

cert-manager 负责管理证书和 APIService CA 注入。不要仅凭 `tls.enable=false` 之类的 Helm 选项名称推断传输是否加密；应检查渲染后的 APIService、证书和验证设置。由于此处没有外部规则，因此预期不会有由 Adapter 承载的外部 API。

Helm `rules.custom` 和 Adapter server 的原始配置结构不同。创建任意 ConfigMap 并不会使现有 chart 自动读取它。应由单一配置所有者负责管理。

### 使用每 Pod RPS 和 CPU 的 HPA

```yaml
# fixtures/hpa.yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: podinfo
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Pods
      pods:
        metric:
          name: http_requests_per_second
        target:
          type: AverageValue
          averageValue: "100"
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 15
        - type: Pods
          value: 4
          periodSeconds: 15
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 10
          periodSeconds: 60
        - type: Pods
          value: 2
          periodSeconds: 60
      selectPolicy: Min
```

多个指标并非优先级列表，也不是简单的“CPU 回退”。HPA 会计算各项建议，并选取**所需副本数最高的建议**。某个指标不可用可能会阻止缩容；如果有效指标要求扩容，仍然可以增加副本数。

假设所有目标 Pod/指标均已就绪，基本计算公式为 `ceil(currentReplicas × currentMetric / targetMetric)`。四个 Pod 的平均 RPS 为 250、目标为 100 时，计算出的目标副本数为十。最小值/最大值、未就绪的 Pod、缺失的指标、容差和行为设置都可能改变实际决策。

| 设置 | 含义 |
|---|---|
| 扩容稳定窗口 | 参考近期较低的建议值，以减缓快速扩容 |
| 缩容稳定窗口 | 参考近期较高的建议值，以减缓快速缩容 |
| `periodSeconds` | 允许变更量所适用的回溯时间窗口 |
| `selectPolicy: Max` | 允许变更多的策略 |
| 缩容 `Min` | 允许删除较少副本的策略 |

稳定窗口并不是每次观察到指标时都重新开始的一段固定等待时间。`periodSeconds` 支持 1–1,800，稳定窗口支持 0–3,600；300 秒的策略有效。增加 500% 意味着**在当前数量基础上额外增加 500%**，最多达到当前数量的六倍。

当当前副本数为二十时，此缩容示例中的 Percent 10% 和 Pods 2 策略各自最多允许删除两个副本。历史数据、建议值和其他限制仍会起作用；这并不保证某一时刻一定有十八个就绪 Pod。

通用 HPA 的 `minReplicas: 0` 取决于 Kubernetes 版本、`HPAScaleToZero` 和指标前提条件。本示例使用三个副本；通过 KEDA 单独展示了外部队列缩容至零。指标 API 响应成功并不能消除镜像拉取、节点容量或应用启动延迟。

### 外部指标和检查

队列深度是一个 gauge。将累积型 `*_total` 计数器重命名，并不会使它变成当前积压量。对于使用每 Pod 工作量目标的全局队列，`AverageValue` 通常是相关的目标类型；不要假设 `Value` 使用相同的计算方式。

CloudWatch 集成需要使用 KEDA 直接扩缩器，或完整的 Exporter → Prometheus → Adapter 外部规则链路。应使实际的 exporter 名称/标签与 HPA 保持一致，并避免 APIService 所有权冲突。不要为 `AWS/ApplicationELB RequestCount` 随意添加 TargetGroup 维度。请参阅[经过审查的 KEDA 指南](../autoscaling/01-keda.md)中的 CloudWatch 示例。

```bash
kubectl --context "$TARGET_CONTEXT" get --raw \
  '/apis/custom.metrics.k8s.io/v1beta1/namespaces/scaling-demo/pods/*/http_requests_per_second'
kubectl --context "$TARGET_CONTEXT" describe hpa podinfo -n scaling-demo
kubectl --context "$TARGET_CONTEXT" get deployment,pods -n scaling-demo
```

应在单独的测试环境中运行有边界的负载测试，不要使用过时的 BusyBox 镜像和无边界循环。确保 GitOps 对 Deployment `replicas` 的管理与自动扩缩器协调一致。

## 2. KEDA 事件驱动扩缩

KEDA Operator 管理 ScaledObject/HPA 以及激活/缩容至零的转换。HPA 参与零副本以上的水平扩缩。ScaledJob 会单独创建 Jobs；HPA 不会更改 Job 的副本数字段。

### 安装和 AWS 身份

请参阅 [KEDA 指南](../autoscaling/01-keda.md)了解常规安装、兼容性和网络配置。本 AWS 示例明确在 **KEDA Operator 上使用 IRSA**。请先准备集群 OIDC 提供方、针对确切命名空间/ServiceAccount 的信任关系，以及队列读取角色。

```yaml
# fixtures/keda-values.yaml
# This example explicitly uses IRSA on the KEDA operator.
# Prepare the cluster OIDC provider, scoped trust and queue-read role first.
podIdentity:
  aws:
    irsa:
      enabled: true
      roleArn: arn:aws:iam::123456789012:role/KedaQueueReadRole
```

```bash
helm repo add kedacore https://kedacore.github.io/charts
helm repo update
helm upgrade --install keda kedacore/keda \
  --version 2.21.0 --namespace keda --create-namespace \
  --kube-context "$TARGET_CONTEXT" --values keda-values.yaml
```

请将角色 ARN 替换为经过批准的角色。旧版 `provider: aws-eks` 选项并不表示使用 EKS Pod Identity。IRSA 和 Pod Identity 是不同的配置；如果选择其他方法，则必须配置相应的 Operator SDK 凭证链、关联关系和信任关系。

### RPS ScaledObject

移除冲突的 HPA 所有权，或遵循受支持的迁移流程后，再选择此**替代方案**。

```yaml
# fixtures/keda-rps.yaml
# Alternative to hpa.yaml. Do not let both own podinfo's replica count.
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: podinfo
  minReplicaCount: 3
  maxReplicaCount: 20
  pollingInterval: 15
  cooldownPeriod: 300
  fallback:
    failureThreshold: 3
    replicas: 5
  advanced:
    horizontalPodAutoscalerConfig:
      behavior:
        scaleDown:
          stabilizationWindowSeconds: 300
  triggers:
    - type: prometheus
      name: requests
      metricType: AverageValue
      metadata:
        serverAddress: http://prometheus.monitoring.svc:9090
        query: sum(rate(http_requests_total{namespace="scaling-demo",service="podinfo"}[2m]))
        threshold: "100"
        activationThreshold: "0"
        ignoreNullValues: "false"
    - type: cpu
      metricType: Utilization
      metadata:
        value: "70"
```

`AverageValue` 的 100 阈值是**每 Pod 100 RPS 的目标**，不是无条件触发总流量扩容的阈值。例如，总流量为 1,000 RPS 时，在其他限制生效前，意味着需要十个副本。激活阈值控制的是激活行为，与 HPA 目标不同。

`ignoreNullValues=false` 可避免将缺失的查询结果悄悄视为正常的零负载。应返回一个聚合值，并有意处理错误、NaN 和零流量。Fallback 用于应对受支持指标的反复失败；它无法恢复所有指标提供方、HPA 或节点故障。

此 HTTP 示例保留三个 Pod。如果所有 Pod 都被移除，而唯一的活动信号来自这些 Pod，新 HTTP 流量可能没有观测/激活途径。缩容至零需要外部队列或其他激活机制。

### SQS 队列

准备实际的 `sqs-worker` Deployment 及其自身的队列使用权限。KEDA 读取队列属性所需的权限，与工作进程接收/删除/更改可见性的权限不同。

```yaml
# fixtures/keda-sqs.yaml
apiVersion: keda.sh/v1alpha1
kind: TriggerAuthentication
metadata:
  name: keda-aws
  namespace: scaling-demo
spec:
  podIdentity:
    provider: aws
    identityOwner: keda
---
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: sqs-worker
  namespace: scaling-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: sqs-worker
  minReplicaCount: 0
  maxReplicaCount: 50
  pollingInterval: 15
  cooldownPeriod: 60
  triggers:
    - type: aws-sqs-queue
      authenticationRef:
        name: keda-aws
      metadata:
        queueURL: https://sqs.ap-northeast-2.amazonaws.com/REPLACE_ACCOUNT/my-queue
        queueLength: "10"
        activationQueueLength: "0"
        scaleOnInFlight: "true"
        scaleOnDelayed: "false"
        awsRegion: ap-northeast-2
```

`activationQueueLength: "0"` 表示队列长度大于零时激活。值为 `"1"` 表示**大于一**，而不是大于或等于一。请检查对进行中/延迟消息的处理方式以及可见性超时。DLQ 积压不会自动计入。

轮询间隔指 KEDA 检查的频率，不是 HPA 同步周期，也不是 Pod 启动时长。从一个副本扩到多个副本，与转换到零副本不同；`cooldownPeriod` 不是适用于所有情况的缩容等待时间。对于耗时较长的工作，必须有周全的终止、重试、去重和可见性处理机制。

### PostgreSQL 工作队列

因数据库连接增加而扩展应用，可能会加剧连接压力。本示例使用的是工作进程实际消耗的待处理工作量。

```yaml
# fixtures/keda-postgresql.yaml
apiVersion: keda.sh/v1alpha1
kind: TriggerAuthentication
metadata:
  name: queue-database
  namespace: scaling-demo
spec:
  secretTargetRef:
    - parameter: connection
      name: queue-database
      key: connection
---
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: database-worker
  namespace: scaling-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: database-worker
  minReplicaCount: 1
  maxReplicaCount: 10
  triggers:
    - type: postgresql
      authenticationRef:
        name: queue-database
      metricType: AverageValue
      metadata:
        query: SELECT count(*) FROM public.job_queue WHERE status = 'pending'
        targetQueryValue: "50"
        activationTargetQueryValue: "0"
```

`queue-database` Secret 的 `connection` 键必须包含有效的 DSN。在 KEDA Operator 环境中使用 `sslmode=verify-full` 和所需 CA 路径配置主机名/CA 验证。不要将凭证提交到 Git。应单独授予 KEDA 队列表的读取权限，不要与工作进程的写入权限混为一谈。

返回一个数值。过滤掉所有创建时间超过一小时的待处理任务可能会掩盖积压。工作进程仍然需要原子认领、去重和完成状态管理。

### Cron 和多个指标

```yaml
# fixtures/keda-cron.yaml
# Alternative to the preceding podinfo HPA/ScaledObject.
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  scaleTargetRef:
    name: podinfo
  minReplicaCount: 3
  maxReplicaCount: 50
  triggers:
    - type: cron
      metadata:
        timezone: Asia/Seoul
        start: "0 9 * * 1-5"
        end: "0 18 * * 1-5"
        desiredReplicas: "20"
    - type: cron
      metadata:
        timezone: Asia/Seoul
        start: "30 11 * * 1-5"
        end: "30 13 * * 1-5"
        desiredReplicas: "40"
    - type: prometheus
      metricType: AverageValue
      metadata:
        serverAddress: http://prometheus.monitoring.svc:9090
        query: sum(rate(http_requests_total{namespace="scaling-demo",service="podinfo"}[2m]))
        threshold: "100"
        ignoreNullValues: "false"
```

工作日营业时间内的二十个副本和午餐时段内的四十个副本，将与基于指标的需求进行比较。生效要求最高的值胜出；Cron 和 Prometheus 并不存在任意优先级。上述时间段之外的最小副本数为三。添加跨夜/周末计划时，请在配置的时区中测试时间边界和重叠时段。

当前 KEDA 支持 `advanced.scalingModifiers`。将公式描述成未来功能，或声称仅支持 OR 行为，都是错误的。此示例将一个工作进程处理的两个**相同单位的队列 gauge**组合起来：

```yaml
# fixtures/keda-composite.yaml
# Requires a worker that consumes both queues and the two named gauge series.
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: shared-queue-worker
  namespace: scaling-demo
spec:
  scaleTargetRef:
    name: shared-queue-worker
  minReplicaCount: 1
  maxReplicaCount: 30
  advanced:
    scalingModifiers:
      formula: queue_a + queue_b
      target: "50"
      activationTarget: "0"
      metricType: AverageValue
  triggers:
    - type: prometheus
      name: queue_a
      metadata:
        serverAddress: http://prometheus.monitoring.svc:9090
        query: sum(queue_messages_pending{queue="a"})
        threshold: "50"
        ignoreNullValues: "false"
    - type: prometheus
      name: queue_b
      metadata:
        serverAddress: http://prometheus.monitoring.svc:9090
        query: sum(queue_messages_pending{queue="b"})
        threshold: "50"
        ignoreNullValues: "false"
```

触发器名称必须能在表达式中使用，公式必须返回数值指标。不要随意组合资源触发器或单位不兼容的指标。要实现类似 AND 的行为，应设计条件数值结果，并测试饥饿、激活和故障处理情况。

### ScaledJob

这是一个模板，需要提供实际的工作进程镜像和 `batch-worker` ServiceAccount。

```yaml
# fixtures/keda-job.yaml
# Supply an actual bounded, idempotent SQS consumer image and worker identity.
apiVersion: keda.sh/v1alpha1
kind: ScaledJob
metadata:
  name: batch-processor
  namespace: scaling-demo
spec:
  pollingInterval: 30
  minReplicaCount: 0
  maxReplicaCount: 20
  successfulJobsHistoryLimit: 5
  failedJobsHistoryLimit: 5
  scalingStrategy:
    strategy: default
  jobTargetRef:
    parallelism: 1
    completions: 1
    activeDeadlineSeconds: 600
    backoffLimit: 2
    template:
      spec:
        serviceAccountName: batch-worker
        restartPolicy: Never
        containers:
          - name: processor
            image: REPLACE_WITH_APPROVED_WORKER_IMAGE
            env:
              - name: SQS_QUEUE_URL
                value: https://sqs.ap-northeast-2.amazonaws.com/REPLACE_ACCOUNT/batch-queue
            resources:
              requests:
                cpu: 250m
                memory: 256Mi
  triggers:
    - type: aws-sqs-queue
      authenticationRef:
        name: keda-aws
      metadata:
        queueURL: https://sqs.ap-northeast-2.amazonaws.com/REPLACE_ACCOUNT/batch-queue
        queueLength: "1"
        awsRegion: ap-northeast-2
```

历史记录限制是**数量**，不是秒数。`queueLength: "1"` 并不能将某条特定消息与一个 Job 精确绑定，确保只处理一次。工作进程必须接收/处理/删除消息，并能容忍重试。Default、accurate、custom 和 eager 策略在队列以及运行中/待处理 Jobs 如何影响创建方面各不相同。

ScaledJob Cron 触发器会在时间窗口生效期间反复创建 Jobs。若要实现“每天一次”，应使用具有明确 schedule/timeZone、并发和重试策略的 Kubernetes CronJob。不要在调优示例中意外保留启用状态的 `autoscaling.keda.sh/paused-replicas`。

## 3. VPA 和原地调整大小

VPA 主要推荐**资源 requests**。Limits 取决于 controlledValues 和现有比例；VPA 并不会一概独立计算最优 limit。

### 官方 chart 和推荐模式

使用官方 VPA chart 0.14.0 和 VPA 1.8.0。不要在现有 VPA 安装上再安装第二套 VPA；应先审查 CRD/RBAC/配置迁移。以下配置使用 cert-manager/cainjector 管理 webhook 证书。

```yaml
# fixtures/vpa-values.yaml
admissionController:
  replicas: 2
  certGen:
    enabled: false
  certManager:
    enabled: true
    createSelfSignedIssuer:
      enabled: true
recommender:
  replicas: 2
updater:
  replicas: 2
  extraArgs:
    - --in-place-skip-disruption-budget=false
```

```bash
helm upgrade --install vpa \
  https://github.com/kubernetes/autoscaler/releases/download/vertical-pod-autoscaler-chart-0.14.0/vertical-pod-autoscaler-0.14.0.tgz \
  --namespace vpa --create-namespace --kube-context "$TARGET_CONTEXT" \
  --values vpa-values.yaml
```

此 chart 使用 `replicas`；不要混入其他 chart 的 `replicaCount` 或 extraArgs 结构。它为多个 recommender/updater 副本启用了 leader election。此处明确禁用了跳过 PodDisruptionBudget 的行为。添加未文档化的 Prometheus 历史数据选项，并不会自动建立可用的历史数据管道。

```yaml
# fixtures/vpa.yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: podinfo
  updatePolicy:
    updateMode: "Off"
  resourcePolicy:
    containerPolicies:
      - containerName: podinfo
        controlledResources: [cpu, memory]
        controlledValues: RequestsOnly
        minAllowed:
          cpu: 100m
          memory: 128Mi
        maxAllowed:
          cpu: "1"
          memory: 512Mi
```

`Off` 会生成建议，但不会将其应用到 Pod。应用建议前，请检查 requests/limits、配额和节点容量。不要在同一个 Deployment 上安装多个互为替代的 VPA。

| 模式 | VPA 1.8.0 的行为 |
|---|---|
| `Off` | 仅提供建议 |
| `Initial` | 在创建 Pod 时应用 |
| `Recreate` | 必要时通过驱逐/重建应用 |
| `InPlaceOrRecreate` | 尝试原地更新，失败时回退到重建 |
| `InPlace` | 不驱逐并回退，而是重试原地更新；需要单独启用功能门控 |
| `Auto` | 已弃用，目前等同于 Recreate；请选择明确的模式 |

请检查 VPA 1.8.0 原地模式对 Kubernetes 1.33+ 的要求及其他前提条件。较早的 `InPlaceOrRecreate` VPA 功能门控已在 1.7 中移除，但 `InPlace` 需要 `--feature-gates=InPlace=true`。`minReplicas` 是 updater 的适用条件，并不保证有那么多个 Pod 可用。

### Kubernetes 调整大小

Pod 原地调整大小在 1.27 中以 alpha 形式推出，1.33 中成为 beta，1.35 中进入稳定版。这并不表示所有 1.27+ 集群默认都能无中断地更新。请检查受支持的节点/运行时、QoS 和调整大小策略。

```yaml
# Container fragment; select the restart behavior required by the application.
resizePolicy:
  - resourceName: cpu
    restartPolicy: NotRequired
  - resourceName: memory
    restartPolicy: RestartContainer
```

此补丁会更改演示 Pod 的 CPU request。使用 resize 子资源之前，请确认实际 Pod 名称。

```json
{
  "spec": {
    "containers": [
      {
        "name": "podinfo",
        "resources": {
          "requests": {"cpu": "200m"},
          "limits": {"cpu": "1"}
        }
      }
    ]
  }
}
```

```bash
kubectl --context "$TARGET_CONTEXT" patch pod "$POD_NAME" -n scaling-demo \
  --subresource=resize --type=strategic --patch-file=resize-patch.json
kubectl --context "$TARGET_CONTEXT" get pod "$POD_NAME" -n scaling-demo -o json |
  jq '.status.conditions[]? | select(.type | startswith("PodResize"))'
```

请检查 `PodResizePending` 中的 Deferred/Infeasible 原因，以及 `PodResizeInProgress`。不要只依赖已过时的 `.status.resize` 字段。采用 `RestartContainer` 策略时，Pod 可以保持不变，但其容器会重启。QoS 变化、不受支持的 init/ephemeral containers、节点策略和操作系统还会带来其他限制。

直接调整 Pod 大小不会永久更新 Deployment 模板。如果希望替换的 Pod 保留这些设置，请通过 VPA 或 Git 持久化所需配置。

### Goldilocks 与 HPA 共存

```yaml
# fixtures/goldilocks-values.yaml
vpa:
  enabled: false
controller:
  enabled: true
dashboard:
  enabled: true
  service:
    type: ClusterIP
```

```bash
helm repo add fairwinds-stable https://charts.fairwinds.com/stable
helm repo update
helm upgrade --install goldilocks fairwinds-stable/goldilocks \
  --version 11.2.0 --namespace goldilocks --create-namespace \
  --kube-context "$TARGET_CONTEXT" --values goldilocks-values.yaml
```

复用现有 VPA 安装，并让 dashboard 使用 ClusterIP。通过经过身份验证的内部路由或 localhost 端口转发进行审查。在命名空间中启用 Goldilocks 可能会创建 VPA；避免与现有的手动管理 VPA 目标发生所有权冲突。

基于 CPU 利用率的 HPA 与 VPA 对 CPU request 的更改，会通过利用率计算中的分母相互影响。`Initial` 仍会更改新 Pod 的 requests。应从查看建议开始，或者在 VPA 负责资源规格调整的同时，让 HPA 使用 RPS/积压量等工作负载指标，并验证两者的组合行为。CPU HPA 加上仅管理内存的 VPA，仍会影响重启/调度。

## 4. Pod 删除成本

此注解是 ReplicaSet 缩容时的**尽力而为偏好设置**。它不是适用于节点中断、驱逐、Jobs、StatefulSets 或不同 Deployment 之间副本比例的全局优先级。

```yaml
metadata:
  annotations:
    controller.kubernetes.io/pod-deletion-cost: "100"
```

当前的 ReplicaSet 排序会先比较分配情况、Pod 阶段和就绪状态，然后比较删除成本。之后才会考虑节点副本密度、就绪时长、重启次数和创建时间。成本较低并不总能让某个 Pod 排在所有其他候选对象之前。

值使用有符号 32 位范围，默认值为零。更改偏好之前，请确认**同一个 ReplicaSet** 中 Pod 的所有权和当前状态：

```bash
kubectl --context "$TARGET_CONTEXT" get pod "$POD_A" "$POD_B" \
  -n scaling-demo -o json |
  jq '.items[] | {name:.metadata.name,node:.spec.nodeName,
    owners:.metadata.ownerReferences,phase:.status.phase}'

kubectl --context "$TARGET_CONTEXT" annotate pod "$POD_A" -n scaling-demo \
  controller.kubernetes.io/pod-deletion-cost=-100 --overwrite
kubectl --context "$TARGET_CONTEXT" annotate pod "$POD_B" -n scaling-demo \
  controller.kubernetes.io/pod-deletion-cost=100 --overwrite
```

在所有 Pod 模板中设置相同成本，无法区分这些 Pod。CREATE 准入 webhook 通常无法知道未来会分配到哪个节点。`preStop` 在选择删除目标之后才运行，影响选择已经太晚。

真正的动态控制器需要在绑定后处理、精确检查控制器所有权/UID、受限的 patch 权限、处理 nil 注解、监视器重连和 API 错误处理。Pod 就绪并不能证明工作已完成；给 Job 进度添加注解也不会使 Job 终止遵循 ReplicaSet 的删除成本规则。

## 5. Spot 放置和终止

以下示例假定使用一个演示 Auto Mode 集群，且已有 `default` NodeClass。两个池提供相同的工作负载标签，因此两种容量类型都符合要求。

```yaml
# fixtures/nodepools.yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: web-spot
spec:
  weight: 100
  template:
    metadata:
      labels:
        workload-type: web
    spec:
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
      requirements:
        - key: karpenter.sh/capacity-type
          operator: In
          values: [spot]
        - key: kubernetes.io/arch
          operator: In
          values: [amd64, arm64]
        - key: node.kubernetes.io/instance-type
          operator: In
          values: [m7i.large, m7i.xlarge, m7g.large, m7g.xlarge, c7i.large, c7g.large]
  limits:
    cpu: "100"
    memory: 200Gi
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 5m
    budgets:
      - nodes: "10%"
---
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: web-ondemand
spec:
  weight: 10
  template:
    metadata:
      labels:
        workload-type: web
    spec:
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
      requirements:
        - key: karpenter.sh/capacity-type
          operator: In
          values: [on-demand]
        - key: kubernetes.io/arch
          operator: In
          values: [amd64, arm64]
        - key: node.kubernetes.io/instance-type
          operator: In
          values: [m7i.large, m7i.xlarge, m7g.large, m7g.xlarge, c7i.large, c7g.large]
  limits:
    cpu: "50"
    memory: 100Gi
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 10m
    budgets:
      - nodes: "10%"
```

更高的权重表示优先选择该池进行置备。它不保证只有在所有 Spot 容量耗尽后才使用 On-Demand，也不保证固定比例的 Spot 用量或预留回退容量。现有节点、调度限制、可用区/实例类型可用情况、配额和容量都会影响结果。

Auto Mode/Karpenter 使用 `karpenter.sh/capacity-type`，值为 `spot`/`on-demand`。请将其与托管节点组的 `eks.amazonaws.com/capacityType` 及自定义污点区分开来。`kubernetes.io/capacity-type` 不是本示例使用的标签。

### 放置补丁和 PDB

```yaml
# fixtures/placement-patch.yaml
# Kustomize strategic-merge patch for application.yaml; not standalone.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  template:
    spec:
      nodeSelector:
        workload-type: web
      affinity:
        nodeAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 80
              preference:
                matchExpressions:
                  - key: karpenter.sh/capacity-type
                    operator: In
                    values: [spot]
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: podinfo
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: podinfo
```

```yaml
# fixtures/pdb.yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: podinfo
```

```yaml
# fixtures/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - application.yaml
  - hpa.yaml
  - nodepools.yaml
  - pdb.yaml
patches:
  - path: placement-patch.yaml
```

将文件放在一起，并检查 `kustomize build .`。该补丁不是独立的 Deployment。`ScheduleAnyway` 是软约束，`DoNotSchedule` 仍然取决于符合条件的拓扑域。拓扑分布约束不会创建任意的 80/20 比例或备用节点。

PDB 对受支持的主动驱逐构成限制。它不会阻止 HPA/ReplicaSet 缩减副本数，也无法阻止 Spot 节点实际丢失。`minAvailable: 2` 并不保证始终有两个 Pod 在运行。

### 中断和优雅关闭

不要在 Auto Mode 已管理的中断处理机制之上再添加另一套节点清空控制器。自行管理的 Karpenter 需要配置中断队列/EventBridge 和相应权限。只有在明确节点模式并满足所有前提条件时，才使用 Node Termination Handler。

不要将 Spot 通知解读为应用仍保证有 120 秒运行时间。请考虑休眠例外、检测/清空/终止延迟和实际截止时间。

`terminationGracePeriodSeconds` 属于 **Pod spec**，而 preStop 会占用这段时间。应实现实际的 SIGTERM/清空行为，并在移除就绪状态后验证连接、消息和重试处理。修改 `/tmp/unhealthy` 不会自动导致 HTTP 探针失败，输出“关闭连接”也不会关闭数据库连接池。

外部通知/Pushgateway 调用不得无限期阻塞终止。Priority class 和删除成本都无法阻止 Spot 资源回收。

### 成本和容量

CPU request gauge 的 `increase()` 不是节点运行时长。应使用实际运行时间以及相应的时间/可用区/平台/购买类型成本数据。缺失的价格不得视为免费。

将实际支出与明确定义、用量相当的 On-Demand 基线进行比较。说明是否计入 Savings Plans/RI、EKS/Auto Mode、存储、网络、重试和闲置容量。无论是固定的“70% 折扣”，还是“80/20 混合至少节省 50%”，都没有保证。

创建针对特定资源的 Capacity Reservation 并不意味着 NodePool 会自动使用它。请检查受支持的 NodeClass 选择器、可用区/实例类型匹配、定价和未使用容量。应通过符合可用性要求的负载和故障测试验证回退设计。

## 参考资料

- [HPA 行为](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)
- [KEDA 2.21 ScaledObject](https://keda.sh/docs/2.21/reference/scaledobject-spec/)
- [KEDA 2.21 ScaledJob](https://keda.sh/docs/2.21/reference/scaledjob-spec/)
- [VPA 1.8.0 功能](https://github.com/kubernetes/autoscaler/blob/vertical-pod-autoscaler-1.8.0/vertical-pod-autoscaler/docs/features.md)
- [Pod 调整大小](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)
- [ReplicaSet 删除成本](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/#pod-deletion-cost)
- [本章测验](../quizzes/ops/06-scaling-strategies-quiz.md)

< [上一页：GitOps 自动化](05-gitops-automation.md) | [目录](README.md) | [下一页：运维告警](07-observability-alerts.md) >
