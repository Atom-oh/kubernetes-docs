# 扩展 Kubernetes

> **已审阅的上游 Kubernetes 版本**：Kubernetes 1.35、1.36、1.37
> **最后更新**：2026年12月19日

Kubernetes 平台从设计之初就考虑了可扩展性，因此可以通过多种方式扩展其功能。本章将探讨扩展 Kubernetes 的各种方法，以及如何利用 Amazon EKS 中的扩展功能。

## 目录
1. [Kubernetes 扩展概述](#kubernetes-extension-overview)
2. [自定义资源](#custom-resources)
3. [Operator 模式](#operator-pattern)
4. [准入控制器](#admission-controllers)
5. [API Server 扩展](#api-server-extensions)
6. [调度器扩展](#scheduler-extensions)
7. [云控制器管理器](#cloud-controller-manager)
8. [CSI（容器存储接口）](#csi-container-storage-interface)
9. [CNI（容器网络接口）](#cni-container-network-interface)
10. [设备插件](#device-plugins)
11. [Amazon EKS 中的扩展功能](#extension-features-in-amazon-eks)
12. [最佳实践](#best-practices)
13. [结论](#conclusion)

## Kubernetes 扩展概述

Kubernetes 提供了各种扩展点，用于扩展和自定义其基础功能。主要扩展点包括：

1. **自定义资源**：定义新的 API 对象类型
2. **Operator**：结合自定义资源和控制器来管理复杂应用
3. **准入控制器**：拦截、修改或验证 API 请求
4. **API Server 扩展**：向 API Server 添加新的端点
5. **调度器扩展**：自定义 Pod 调度逻辑
6. **云控制器管理器**：集成特定于云提供商的功能
7. **CSI（容器存储接口）**：集成存储系统
8. **CNI（容器网络接口）**：集成网络解决方案
9. **设备插件**：集成专用硬件

下图展示了 Kubernetes 中的主要扩展点：

![架构图展示了 API Server 如何作为中心连接自定义资源、准入控制器、API Server 扩展、Operator、云控制器管理器和调度器扩展；节点则通过 CSI 驱动程序、CNI 插件和设备插件扩展。](../.gitbook/assets/en-core-11-extending-kubernetes-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-0.html)

### 选择扩展方法

选择合适的扩展方法时，请考虑以下因素：

1. **用例**：要扩展的功能类型
2. **复杂性**：实现和维护的复杂程度
3. **性能影响**：扩展对集群性能的影响
4. **升级兼容性**：与 Kubernetes 版本升级的兼容性
5. **社区支持**：该扩展方法获得的社区支持程度

## 自定义资源

自定义资源是一种扩展 Kubernetes API 的方式，可用于定义新的对象类型。

下图展示了自定义资源的工作方式：

![架构图展示了用户创建 CustomResourceDefinition 和自定义资源实例的过程：CRD 定义并注册数据模式，API Server 验证生成的实例并将其存储到 etcd。](../.gitbook/assets/en-core-11-extending-kubernetes-1.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-1.html)

### 自定义资源定义（CRD）

CRD 是定义新资源类型最简单的方式：

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: backups.example.com
spec:
  group: example.com
  names:
    kind: Backup
    listKind: BackupList
    plural: backups
    singular: backup
    shortNames:
    - bk
  scope: Namespaced
  versions:
  - name: v1
    served: true
    storage: true
    schema:
      openAPIV3Schema:
        type: object
        properties:
          spec:
            type: object
            properties:
              source:
                type: string
              destination:
                type: string
              schedule:
                type: string
            required:
            - source
            - destination
          status:
            type: object
            properties:
              phase:
                type: string
              lastBackupTime:
                type: string
                format: date-time
    subresources:
      status: {}
    additionalPrinterColumns:
    - name: Status
      type: string
      jsonPath: .status.phase
    - name: Age
      type: date
      jsonPath: .metadata.creationTimestamp
```

在上面的示例中，我们定义了一个名为 `Backup` 的新资源类型，并指定了该资源的数据模式和额外的打印列。

### 创建自定义资源实例

CRD 的 Established 条件变为 true 后，即可创建实例。CRD 用于存储和验证数据；如果没有控制器，它不会执行备份。

```yaml
apiVersion: example.com/v1
kind: Backup
metadata:
  name: daily-backup
spec:
  source: /data
  destination: s3://my-bucket/backups
  schedule: "0 0 * * *"
```

### 自定义资源验证

可以使用 CRD 中的 OpenAPI v3 数据模式验证自定义资源：

```yaml
openAPIV3Schema:
  type: object
  properties:
    spec:
      type: object
      properties:
        replicas:
          type: integer
          minimum: 1
          maximum: 10
        image:
          type: string
          minLength: 1
      required:
      - replicas
      - image
```

在上面的示例中，`replicas` 字段必须是介于 1 和 10 之间的整数，`image` 字段必须非空；镜像可用性和签名检查则需要单独的策略。

### 版本管理

CRD 支持多个版本，以便演进 API：

```yaml
versions:
- name: v1alpha1
  served: true
  storage: false
- name: v1beta1
  served: true
  storage: false
- name: v1
  served: true
  storage: true
```

在上面的示例中，`v1alpha1`、`v1beta1` 和 `v1` 三个版本都提供服务，但新的写入会使用 `v1`。这只是一个版本片段：每个版本都必须包含结构化数据模式。现有对象不会自动重写；删除旧的 storedVersions 条目之前，请先迁移存储数据。

### 转换 Webhook

可以使用转换 Webhook 处理不同版本之间的转换：

```yaml
# Merge this spec fragment into the complete CRD above.
spec:
  conversion:
    strategy: Webhook
    webhook:
      clientConfig:
        service:
          namespace: default
          name: example-conversion-webhook
          path: /convert
        caBundle: <base64-encoded-ca-cert>
      conversionReviewVersions:
      - v1
```

## Operator 模式

Operator 模式将自定义资源与控制器结合起来，自动化复杂应用的运维知识。

下图展示了 Operator 模式的工作方式：

![Operator 模式架构图：用户创建一个自定义资源，该资源经 Kubernetes API Server 存储到 etcd；Operator 的控制器监视该资源并检查其状态，确定要执行的操作，在 Kubernetes 资源上执行操作，并更新自定义资源的状态。](../.gitbook/assets/en-core-11-extending-kubernetes-2.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-2.html)

### Operator 概念

Operator 由以下组件组成：

1. **自定义资源定义（CRD）**：定义要管理的资源的数据模式
2. **控制器**：监视自定义资源并协调资源，使其达到期望状态的逻辑
3. **Kubernetes API 客户端**：用于与 Kubernetes API 交互的客户端

### Operator 示例

数据库 Operator 示例：

```yaml
# Custom Resource Definition
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: databases.example.com
spec:
  group: example.com
  names:
    kind: Database
    listKind: DatabaseList
    plural: databases
    singular: database
    shortNames:
    - db
  scope: Namespaced
  versions:
  - name: v1
    served: true
    storage: true
    schema:
      openAPIV3Schema:
        type: object
        properties:
          spec:
            type: object
            properties:
              engine:
                type: string
                enum:
                - mysql
                - postgresql
              version:
                type: string
              storageSize:
                type: string
              replicas:
                type: integer
                minimum: 1
            required:
            - engine
            - version
            - storageSize
          status:
            type: object
            properties:
              phase:
                type: string
              endpoint:
                type: string
    subresources:
      status: {}
```

```yaml
# Database Instance
apiVersion: example.com/v1
kind: Database
metadata:
  name: my-db
spec:
  engine: postgresql
  version: "17"
  storageSize: 10Gi
  replicas: 3
```

### Operator 开发工具

用于开发 Operator 的工具：

1. **Operator SDK**：使用 Go、Ansible 或 Helm 开发 Operator
2. **KUDO（Kubernetes Universal Declarative Operator）**：以声明式方式开发 Operator
3. **Kubebuilder**：基于 Go 的 Operator 开发框架
4. **Metacontroller**：基于 Webhook 的 Operator 开发工具

#### Operator SDK 示例

使用 Operator SDK 创建 Operator：

```bash
: "${OPERATOR_IMAGE:?Set a registry image tag or digest you control}"
# Install a reviewed supported Operator SDK release and verify its checksum first.

# Create new operator project
operator-sdk init --domain example.com --repo github.com/example/database-operator

# Create API
operator-sdk create api --group database --version v1 --kind Database --resource --controller

# Implement controller (main.go, controllers/database_controller.go, etc.)

# Build and deploy operator
make docker-build docker-push IMG="$OPERATOR_IMAGE"
make deploy IMG="$OPERATOR_IMAGE"
```

### 常见 Operator

常见的开源 Operator：

1. **Prometheus Operator**：管理 Prometheus 监控栈
2. **Elasticsearch Operator**：管理 Elasticsearch 集群
3. **CoreOS etcd Operator（已归档）**：历史上的 etcd 自动化示例；不建议将其作为当前安装方案。
4. **PostgreSQL Operator**：管理 PostgreSQL 数据库
5. **OpenTelemetry Operator**：部署 Jaeger v2；旧版 Jaeger Operator 仅支持已退役的 Jaeger v1。
6. **Strimzi Kafka Operator**：管理 Apache Kafka 集群
7. **Istio 集群内 Operator（在 1.24 中移除）**：历史示例；请使用受支持的 Helm/istioctl 安装流程。

亲自构建并测试：[CRD 控制器在中途被终止后，是否会根据状态恢复工作](https://blog.atomai.click/eks-crd-controller/)（韩语）比较了将进度保存在内存中与优先将其写入状态的做法。

## 准入控制器

准入控制器是拦截发往 Kubernetes API Server 的请求并对其进行修改或验证的插件。

下图展示了准入控制器的工作方式：

![时序图展示了 API 请求在 API Server 将经过验证的请求持久化到 etcd 之前，依次经过身份验证和授权、变更 Webhook 以及验证 Webhook。](../.gitbook/assets/en-core-11-extending-kubernetes-3.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-3.html)

### 准入控制器类型

Kubernetes 有两种准入控制器：

1. **变更准入控制器**：可以修改资源
2. **验证准入控制器**：只能验证资源

### 内置准入控制器

Kubernetes 内置了多个准入控制器：

1. **NamespaceLifecycle**：阻止在正在删除的命名空间中创建资源
2. **LimitRanger**：为 Pod 和容器设置默认资源限制
3. **ServiceAccount**：为 Pod 设置默认服务账号并验证服务账号；除非禁用了自动挂载，否则还会注入投射令牌卷。默认账号由其他控制器创建。
4. **DefaultStorageClass**：为 PVC 分配默认存储类
5. **ResourceQuota**：限制每个命名空间的资源使用量
6. **PodSecurity**：强制执行命名空间的 Pod 安全标准；PodSecurityPolicy 已在 1.25 中移除。
7. **NodeRestriction**：限制节点可以修改的资源

### Webhook 准入控制器

可以使用 Webhook 准入控制器实现自定义逻辑：

```yaml
# Mutating Webhook Configuration
apiVersion: admissionregistration.k8s.io/v1
kind: MutatingWebhookConfiguration
metadata:
  name: pod-mutating-webhook
webhooks:
- name: pod-mutator.example.com
  clientConfig:
    service:
      namespace: default
      name: pod-mutating-webhook
      path: "/mutate"
    caBundle: <base64-encoded-ca-cert>
  rules:
  - apiGroups: [""]
    apiVersions: ["v1"]
    resources: ["pods"]
    operations: ["CREATE"]
    scope: "Namespaced"
  admissionReviewVersions: ["v1"]
  sideEffects: None
  timeoutSeconds: 5
```

```yaml
# Validating Webhook Configuration
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: pod-validating-webhook
webhooks:
- name: pod-validator.example.com
  clientConfig:
    service:
      namespace: default
      name: pod-validating-webhook
      path: "/validate"
    caBundle: <base64-encoded-ca-cert>
  rules:
  - apiGroups: [""]
    apiVersions: ["v1"]
    resources: ["pods"]
    operations: ["CREATE", "UPDATE"]
    scope: "Namespaced"
  admissionReviewVersions: ["v1"]
  sideEffects: None
  timeoutSeconds: 5
```

### Webhook 服务器实现

以下 Go 代码片段属于同一个文件，并实现 v1 AdmissionReview 处理程序。将 /mutate 和 /validate 通过 HTTPS 接入，并配置与 Service 匹配的证书和 CA bundle。它们不会产生外部副作用，适用于 dry-run；请将 Webhook 配置限定到预期的命名空间。标签检查只是策略示例，并不构成完整的镜像引用或签名验证。

```go
package main

import (
    "encoding/json"
    "net/http"
    "strings"
    admissionv1 "k8s.io/api/admission/v1"
    corev1 "k8s.io/api/core/v1"
    metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
)

func readPodReview(w http.ResponseWriter, r *http.Request) (*admissionv1.AdmissionRequest, *corev1.Pod, bool) {
    if r.Method != http.MethodPost || r.Body == nil {
        http.Error(w, "POST body required", http.StatusBadRequest)
        return nil, nil, false
    }
    var review admissionv1.AdmissionReview
    if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 2<<20)).Decode(&review); err != nil {
        http.Error(w, "Invalid AdmissionReview JSON", http.StatusBadRequest)
        return nil, nil, false
    }
    req := review.Request
    if review.APIVersion != "admission.k8s.io/v1" || review.Kind != "AdmissionReview" || req == nil || req.UID == "" {
        http.Error(w, "AdmissionReview v1 request and UID required", http.StatusBadRequest)
        return nil, nil, false
    }
    if req.Kind.Group != "" || req.Kind.Version != "v1" || req.Kind.Kind != "Pod" ||
        (req.Operation != admissionv1.Create && req.Operation != admissionv1.Update) {
        http.Error(w, "Only Pod CREATE/UPDATE is supported", http.StatusBadRequest)
        return nil, nil, false
    }
    var pod corev1.Pod
    if err := json.Unmarshal(req.Object.Raw, &pod); err != nil {
        http.Error(w, "Invalid Pod JSON", http.StatusBadRequest)
        return nil, nil, false
    }
    return req, &pod, true
}

func writeReview(w http.ResponseWriter, response admissionv1.AdmissionResponse) {
    review := admissionv1.AdmissionReview{
        TypeMeta: metav1.TypeMeta{APIVersion: "admission.k8s.io/v1", Kind: "AdmissionReview"},
        Response: &response,
    }
    data, err := json.Marshal(review)
    if err != nil {
        http.Error(w, "Response encoding failed", http.StatusInternalServerError)
        return
    }
    w.Header().Set("Content-Type", "application/json")
    _, _ = w.Write(data)
}

func writePatch(w http.ResponseWriter, req *admissionv1.AdmissionRequest, patches []map[string]interface{}) {
    response := admissionv1.AdmissionResponse{UID: req.UID, Allowed: true}
    if len(patches) > 0 {
        data, err := json.Marshal(patches)
        if err != nil {
            http.Error(w, "Patch encoding failed", http.StatusInternalServerError)
            return
        }
        patchType := admissionv1.PatchTypeJSONPatch
        response.PatchType, response.Patch = &patchType, data
    }
    writeReview(w, response)
}

func deny(w http.ResponseWriter, req *admissionv1.AdmissionRequest, message string) {
    writeReview(w, admissionv1.AdmissionResponse{
        UID: req.UID, Allowed: false,
        Result: &metav1.Status{Status: "Failure", Reason: metav1.StatusReasonForbidden, Code: 403, Message: message},
    })
}
func mutateHandler(w http.ResponseWriter, r *http.Request) {
    req, pod, ok := readPodReview(w, r)
    if !ok { return }
    if pod.Labels["injected-by"] == "mutating-webhook" {
        writePatch(w, req, nil)
        return
    }
    if pod.Labels == nil { pod.Labels = map[string]string{} }
    pod.Labels["injected-by"] = "mutating-webhook"
    // Add the whole map, preserving existing labels. Works when labels was absent.
    writePatch(w, req, []map[string]interface{}{{"op": "add", "path": "/metadata/labels", "value": pod.Labels}})
}
```

```go
func validateHandler(w http.ResponseWriter, r *http.Request) {
    req, pod, ok := readPodReview(w, r)
    if !ok { return }
    images := []string{}
    for _, c := range pod.Spec.Containers { images = append(images, c.Image) }
    for _, c := range pod.Spec.InitContainers { images = append(images, c.Image) }
    for _, c := range pod.Spec.EphemeralContainers { images = append(images, c.Image) }
    for _, image := range images {
        if strings.Contains(image, "@") { continue } // Digest references have no implicit latest tag.
        last := image[strings.LastIndex(image, "/")+1:]
        if !strings.Contains(last, ":") || strings.HasSuffix(last, ":latest") {
            deny(w, req, "Use an explicit non-latest tag or digest for every container")
            return
        }
    }
    writeReview(w, admissionv1.AdmissionResponse{UID: req.UID, Allowed: true})
}
```

### 常见准入控制器项目

1. **OPA Gatekeeper**：使用 Open Policy Agent 强制执行策略
2. **Kyverno**：基于 YAML 的策略引擎
3. **Istio**：Service Mesh Sidecar 注入
4. **cert-manager**：TLS 证书管理

## API Server 扩展

API Server 扩展是一种向 Kubernetes API Server 添加新端点的方式。

### 扩展 API Server

扩展 API Server 是独立于 Kubernetes API Server 运行并提供自定义 API 的服务器：

```yaml
# APIService Definition
apiVersion: apiregistration.k8s.io/v1
kind: APIService
metadata:
  name: v1.example.com
spec:
  group: example.com
  version: v1
  groupPriorityMinimum: 1000
  versionPriority: 15
  service:
    name: example-api
    namespace: default
  caBundle: <base64-encoded-ca-cert>
```

### 扩展 API Server 实现

扩展 API Server 由以下组件组成：

1. **API Server**：提供类似 Kubernetes API Server 的接口
2. **资源处理程序**：处理特定资源类型的请求
3. **存储后端**：存储资源数据

以下是实现概要，并非独立的可运行程序。请从与 k8s.io 依赖项版本匹配的官方 sample-apiserver 版本开始；配置安全服务、委托式身份验证和授权、实际的 example.com/v1 类型、存储以及关闭上下文。APIService 的组和版本必须与服务器匹配。

```go
// Extension API Server Example
func main() {
    // Server configuration
    config := genericapiserver.NewRecommendedConfig(apiserver.Codecs)
    config.OpenAPIConfig = genericapiserver.DefaultOpenAPIConfig(
        sampleopenapi.GetOpenAPIDefinitions,
        openapi.NewDefinitionNamer(apiserver.Scheme),
    )
    config.EnableIndex = true
    config.EnableDiscovery = true

    // Create server
    server, err := config.Complete().New("sample-apiserver", genericapiserver.NewEmptyDelegate())
    if err != nil {
        log.Fatalf("Error creating server: %v", err)
    }

    // Set API group info
    apiGroupInfo := genericapiserver.NewDefaultAPIGroupInfo(
        samplev1.GroupName,
        apiserver.Scheme,
        metav1.ParameterCodec,
        apiserver.Codecs,
    )

    // Set storage
    apiGroupInfo.VersionedResourcesStorageMap["v1"] = map[string]rest.Storage{
        "widgets": NewWidgetStorage(),
    }

    // Install API group
    if err := server.InstallAPIGroup(&apiGroupInfo); err != nil {
        log.Fatalf("Error installing API group: %v", err)
    }

    // Run server
    if err := server.PrepareRun().Run(stopCh); err != nil {
        log.Fatalf("Error running server: %v", err)
    }
}
```

### 聚合层

聚合层使多个 API Server 看起来像一个 API Server：

```
                                   +-----------------+
                                   |                 |
                                   |  kube-apiserver |
                                   |                 |
                                   +-------+---------+
                                           |
                                           v
                      +--------------------+--------------------+
                      |                                         |
                      |                                         |
          +-----------v-----------+               +------------v------------+
          |                       |               |                         |
          |  metrics-server       |               |  example-apiserver      |
          |                       |               |                         |
          +-----------------------+               +-------------------------+
```

## 调度器扩展

调度器扩展是一种自定义 Kubernetes 调度器行为的方式。

### 调度器框架

Kubernetes 1.15 引入的调度器框架允许通过插件扩展调度流程的各个阶段：

1. **队列排序**：对调度队列中的 Pod 排序
2. **预筛选**：在筛选前检查 Pod 和集群状态
3. **筛选**：筛除无法运行该 Pod 的节点
4. **筛选后处理**：筛选后执行操作
5. **预评分**：计算分数前执行操作
6. **评分**：为节点分配分数
7. **分数归一化**：对分数进行归一化
8. **预留**：为 Pod 预留资源
9. **许可**：允许、拒绝或延迟 Pod 调度
10. **绑定前处理**：绑定前执行操作
11. **绑定**：将 Pod 绑定到节点
12. **绑定后处理**：绑定后执行操作

### 调度器配置

调度器配置示例：

```yaml
apiVersion: kubescheduler.config.k8s.io/v1
kind: KubeSchedulerConfiguration
leaderElection:
  leaderElect: true
profiles:
- schedulerName: custom-scheduler
  pluginConfig:
  - name: NodeResourcesFit
    args:
      scoringStrategy:
        type: MostAllocated
        resources:
        - name: cpu
          weight: 1
        - name: memory
          weight: 1
```

### 自定义调度器

以下 Deployment 需要一个已构建的 custom-scheduler 镜像、一个名为 custom-scheduler-config 且包含前述 config.yaml 的 ConfigMap，以及一个配置了经过审核的调度/Lease RBAC 权限的 ServiceAccount。请使用集群内身份验证；工作节点无法挂载由托管控制平面管理的 scheduler.conf。schedulerName 必须与 Pod 中指定的名称一致。

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: custom-scheduler
  namespace: kube-system
spec:
  replicas: 1
  selector:
    matchLabels:
      app: custom-scheduler
  template:
    metadata:
      labels:
        app: custom-scheduler
    spec:
      serviceAccountName: custom-scheduler
      nodeSelector:
        kubernetes.io/os: linux
      containers:
      - name: custom-scheduler
        image: example/custom-scheduler:REPLACE_WITH_TESTED_RELEASE
        command: [/custom-scheduler, --config=/etc/scheduler/config.yaml]
        volumeMounts:
        - name: config
          mountPath: /etc/scheduler
          readOnly: true
      volumes:
      - name: config
        configMap:
          name: custom-scheduler-config
```

为 Pod 指定自定义调度器：

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: custom-scheduled-pod
spec:
  schedulerName: custom-scheduler
  containers:
  - name: container
    image: nginx:1.30.6
```

## 云控制器管理器

云控制器管理器在 Kubernetes 与云提供商之间提供接口。

### 云控制器管理器组件

云控制器管理器由以下控制器组成：

1. **节点控制器**：通过云提供商 API 更新节点信息
2. **路由控制器**：在云网络中配置路由
3. **Service 控制器**：创建、更新和删除云负载均衡器

### AWS Cloud Controller Manager

外部 AWS CCM 面向**在 AWS 上自我管理的 Kubernetes**。请选择与 Kubernetes 兼容的 cloud-provider-aws 版本，并按照其现有集群流程处理 ServiceAccount/RBAC、IAM、集群标签、节点命名以及迁移到 `--cloud-provider=external` 的前置要求。其镜像仓库为 `registry.k8s.io/provider-aws/cloud-controller-manager`。随意添加 cloud.conf 条目不能替代 VPC/子网标签。

不能将此 DaemonSet 安装到 AWS 托管的 EKS 控制平面中，也不能挂载其 scheduler.conf。在 EKS 上，请使用由服务管理的云集成以及受支持的 AWS Load Balancer Controller 或 Auto Mode 功能，并确保每个资源只由一个控制器负责。

## CSI（容器存储接口）

CSI 为 Kubernetes 与存储系统之间提供标准接口。

下图展示了 CSI 的架构和运行方式：

![架构图展示了用户创建的 PersistentVolumeClaim 引用一个 StorageClass 和 CSI 外部制备器；外部制备器向 CSI 驱动程序请求卷，驱动程序的控制器和节点服务在存储系统上创建并挂载该卷，随后将其绑定为 PersistentVolume 并挂载到 Pod 中。](../.gitbook/assets/en-core-11-extending-kubernetes-4.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-4.html)

### CSI 架构

CSI 由以下组件组成：

1. **CSI 控制器插件**：处理卷的创建、删除、快照等操作
2. **CSI 节点插件**：处理卷的挂载、卸载等操作
3. **CSI 驱动程序**：与特定存储系统集成的实现

```
+-------------------+
|                   |
|  Kubernetes       |
|  (External        |
|   Provisioner)    |
|                   |
+--------+----------+
         |
         | gRPC
         v
+--------+----------+
|                   |
|  CSI Driver       |
|                   |
+--------+----------+
         |
         | Storage Protocol
         v
+--------+----------+
|                   |
|  Storage System   |
|                   |
+-------------------+
```

### CSI 驱动程序部署

以下是驱动程序作者的模板，并非完整安装方案。请根据供应商提供的信息补充驱动程序镜像和参数、兼容的 Sidecar 版本、ServiceAccount/RBAC 以及 CSIDriver 注册配置。NodePlugin 在 Linux 上运行，并且需要文档中说明的主机路径和权限。

```yaml
# CSI Controller Service
apiVersion: apps/v1
kind: Deployment
metadata:
  name: csi-controller
spec:
  replicas: 1
  selector:
    matchLabels:
      app: csi-controller
  template:
    metadata:
      labels:
        app: csi-controller
    spec:
      serviceAccountName: csi-controller
      nodeSelector:
        kubernetes.io/os: linux
      containers:
      - name: csi-provisioner
        image: registry.k8s.io/sig-storage/csi-provisioner:REPLACE_WITH_COMPATIBLE_RELEASE
        args:
        - "--csi-address=$(ADDRESS)"
        - "--v=5"
        env:
        - name: ADDRESS
          value: /var/lib/csi/sockets/pluginproxy/csi.sock
        volumeMounts:
        - name: socket-dir
          mountPath: /var/lib/csi/sockets/pluginproxy/
      - name: csi-attacher
        image: registry.k8s.io/sig-storage/csi-attacher:REPLACE_WITH_COMPATIBLE_RELEASE
        args:
        - "--csi-address=$(ADDRESS)"
        - "--v=5"
        env:
        - name: ADDRESS
          value: /var/lib/csi/sockets/pluginproxy/csi.sock
        volumeMounts:
        - name: socket-dir
          mountPath: /var/lib/csi/sockets/pluginproxy/
      - name: csi-driver
        image: example/csi-driver:v1.0.0
        args:
        - "--endpoint=$(CSI_ENDPOINT)"
        - "--nodeid=$(NODE_ID)"
        env:
        - name: CSI_ENDPOINT
          value: unix:///var/lib/csi/sockets/pluginproxy/csi.sock
        - name: NODE_ID
          valueFrom:
            fieldRef:
              fieldPath: spec.nodeName
        volumeMounts:
        - name: socket-dir
          mountPath: /var/lib/csi/sockets/pluginproxy/
      volumes:
      - name: socket-dir
        emptyDir: {}

---
# CSI Node Service
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: csi-node
spec:
  selector:
    matchLabels:
      app: csi-node
  template:
    metadata:
      labels:
        app: csi-node
    spec:
      serviceAccountName: csi-node
      nodeSelector:
        kubernetes.io/os: linux
      hostNetwork: true
      containers:
      - name: csi-node-driver-registrar
        image: registry.k8s.io/sig-storage/csi-node-driver-registrar:REPLACE_WITH_COMPATIBLE_RELEASE
        args:
        - "--csi-address=$(ADDRESS)"
        - "--kubelet-registration-path=$(DRIVER_REG_SOCK_PATH)"
        - "--v=5"
        env:
        - name: ADDRESS
          value: /csi/csi.sock
        - name: DRIVER_REG_SOCK_PATH
          value: /var/lib/kubelet/plugins/example.csi.k8s.io/csi.sock
        volumeMounts:
        - name: plugin-dir
          mountPath: /csi
        - name: registration-dir
          mountPath: /registration
      - name: csi-driver
        image: example/csi-driver:v1.0.0
        args:
        - "--endpoint=$(CSI_ENDPOINT)"
        - "--nodeid=$(NODE_ID)"
        env:
        - name: CSI_ENDPOINT
          value: unix:///csi/csi.sock
        - name: NODE_ID
          valueFrom:
            fieldRef:
              fieldPath: spec.nodeName
        securityContext:
          privileged: true
        volumeMounts:
        - name: plugin-dir
          mountPath: /csi
        - name: pods-mount-dir
          mountPath: /var/lib/kubelet/pods
          mountPropagation: "Bidirectional"
      volumes:
      - name: plugin-dir
        hostPath:
          path: /var/lib/kubelet/plugins/example.csi.k8s.io
          type: DirectoryOrCreate
      - name: registration-dir
        hostPath:
          path: /var/lib/kubelet/plugins_registry
          type: Directory
      - name: pods-mount-dir
        hostPath:
          path: /var/lib/kubelet/pods
          type: Directory
```

### StorageClass 和 PVC

使用 CSI 驱动程序的 StorageClass 和 PVC 示例：

```yaml
# Storage Class
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: example-csi
provisioner: example.csi.k8s.io
parameters:
  type: ssd
  csi.storage.k8s.io/fstype: ext4
reclaimPolicy: Delete
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer

---
# PVC
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: example-pvc
spec:
  accessModes:
  - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
  storageClassName: example-csi
```

### 常见 CSI 驱动程序

1. **AWS EBS CSI Driver**：AWS EBS 卷管理
2. **AWS EFS CSI Driver**：AWS EFS 文件系统管理
3. **GCE PD CSI Driver**：Google Compute Engine 持久磁盘管理
4. **Azure Disk CSI Driver**：Azure 磁盘管理
5. **Ceph RBD CSI Driver**：Ceph RBD 卷管理
6. **NFS CSI Driver**：NFS 卷管理

## CNI（容器网络接口）

CNI 为 Kubernetes 与网络解决方案之间提供标准接口。

下图展示了 CNI 的架构和运行方式：

![架构图展示了 kubelet 请求容器运行时创建容器；容器运行时请求 CNI 插件配置网络；CNI 插件再从 IPAM 插件的池中分配 IP，并为 Pod 网络应用网络配置。](../.gitbook/assets/en-core-11-extending-kubernetes-5.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-5.html)

### CNI 架构

CNI 由以下组件组成：

1. **CNI 插件**：配置容器网络接口
2. **IPAM 插件**：分配和管理 IP 地址
3. **元插件**：组合多个插件

```
+-------------------+
|                   |
|  Kubernetes       |
|  CRI runtime      |
|  (via kubelet)    |
+--------+----------+
         |
         | CNI Spec
         v
+--------+----------+
|                   |
|  CNI Plugin       |
|                   |
+--------+----------+
         |
         | Network Configuration
         v
+--------+----------+
|                   |
|  Network          |
|                   |
+-------------------+
```

### CNI 插件配置

这个单节点 bridge/host-local 示例展示了 CNI 约定；集群需要为每个节点配置唯一子网，并具备跨节点路由。现代 kubelet 不会直接调用 CNI，而是由 CRI 运行时调用。

```json
{
  "cniVersion": "0.4.0",
  "name": "example-network",
  "type": "bridge",
  "bridge": "cni0",
  "isGateway": true,
  "ipMasq": true,
  "ipam": {
    "type": "host-local",
    "subnet": "10.244.0.0/24",
    "routes": [
      { "dst": "0.0.0.0/0" }
    ]
  }
}
```

### 常见 CNI 插件

1. **Calico**：具备增强型网络策略和安全功能的 CNI
2. **Flannel**：提供简单的覆盖网络
3. **Cilium**：基于 eBPF 的网络和安全解决方案
4. **Weave Net（已归档）**：历史上的多主机网络项目；请评估仍在维护的替代方案。
5. **AWS VPC CNI**：与 AWS VPC 集成的 CNI
6. **Azure CNI**：与 Azure 虚拟网络集成的 CNI
7. **Antrea**：基于 Open vSwitch 的网络解决方案

### CNI 插件安装

Calico CNI 插件安装示例：

```bash
# Use the official Calico installation guide for your distribution.
# Select a supported release and inspect the operator/custom-resources manifests.
# Do not install a second primary CNI over an existing cluster network.
kubectl get nodes -o wide
kubectl -n kube-system get daemonsets
```

## 设备插件

设备插件为 Kubernetes 与专用硬件之间提供接口。

### 设备插件架构

设备插件由以下组件组成：

1. **设备插件服务器**：处理设备发现、分配、初始化等操作
2. **kubelet**：与设备插件通信，为 Pod 分配设备

```
+-------------------+
|                   |
|  Kubernetes       |
|  (kubelet)        |
|                   |
+--------+----------+
         |
         | Device Plugin API
         v
+--------+----------+
|                   |
|  Device Plugin    |
|                   |
+--------+----------+
         |
         | Device Management
         v
+--------+----------+
|                   |
|  Hardware Device  |
|                   |
+-------------------+
```

### NVIDIA GPU 设备插件

NVIDIA GPU 设备插件部署示例：

首先配置兼容的 NVIDIA 驱动程序、Container Toolkit 和容器运行时。固定使用经过测试的官方 NVIDIA 设备插件 Helm Chart 版本，并选择 Linux GPU 节点。如果 GPU Operator 或 Auto Mode 已经负责管理该插件，请避免重复安装。

### GPU 请求 Pod

请求 GPU 的 Pod 示例：

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-pod
spec:
  restartPolicy: Never
  nodeSelector:
    kubernetes.io/os: linux
  containers:
  - name: cuda-container
    image: nvidia/cuda:REPLACE_WITH_DRIVER_COMPATIBLE_TAG
    command: ["nvidia-smi"]
    resources:
      limits:
        nvidia.com/gpu: 1
```

### 常见设备插件

1. **NVIDIA GPU Device Plugin**：NVIDIA GPU 管理
2. **AMD GPU Device Plugin**：AMD GPU 管理
3. **FPGA Device Plugin**：FPGA 设备管理
4. **InfiniBand Device Plugin**：InfiniBand 设备管理
5. **SR-IOV Network Device Plugin**：SR-IOV 网络设备管理

## Amazon EKS 中的扩展功能

EKS 的版本支持情况与上游不同。截至 2026年12月19日，EKS 标准支持涵盖 1.35–1.37（1.34 于 2026年12月2日进入延长支持阶段）；同时也请检查每个附加组件/控制器的兼容性矩阵。

Amazon EKS 支持多种扩展功能，可扩展 Kubernetes 集群的功能。

下图展示了 Amazon EKS 中扩展功能的架构：

![EKS 管理控制平面；附加组件工作负载运行在兼容的工作节点计算资源上。IRSA 向使用 ServiceAccount 的 Pod 授予权限，而节点 IAM 角色则彼此独立。ACK 通过 AWS API 协调 AWS 资源。](../.gitbook/assets/en-core-11-extending-kubernetes-6.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-6.html)

### EKS 附加组件

Amazon EKS 提供以下附加组件：

1. **Amazon VPC CNI**：与 AWS VPC 集成的网络
2. **CoreDNS**：集群内的 DNS 服务
3. **kube-proxy**：网络代理
4. **Amazon EBS CSI Driver**：EBS 卷管理
5. **AWS Load Balancer Controller**：通过受支持的 Helm/manifests 单独安装；不要假定所有扩展都是 EKS 托管附加组件。

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set cluster name}"
KUBERNETES_VERSION=$(aws eks describe-cluster --name "$CLUSTER_NAME" --query cluster.version --output text)
aws eks list-addons --cluster-name "$CLUSTER_NAME"
aws eks describe-addon-versions --addon-name amazon-ebs-csi-driver --kubernetes-version "$KUBERNETES_VERSION"
# Choose a compatible version and prepare the controller's scoped IAM role first.
: "${ADDON_VERSION:?Set reviewed compatible add-on version}"
: "${EBS_ROLE_ARN:?Set EBS CSI IRSA role ARN}"
aws eks create-addon --cluster-name "$CLUSTER_NAME" --addon-name amazon-ebs-csi-driver \
  --addon-version "$ADDON_VERSION" --service-account-role-arn "$EBS_ROLE_ARN"
# For an existing installation, use update-addon instead of create-addon.
# To stop EKS management while retaining the workload (not uninstall it):
# aws eks delete-addon --cluster-name "$CLUSTER_NAME" --addon-name amazon-ebs-csi-driver --preserve
```

### Kubernetes 的 AWS 控制器（ACK）

ACK 是一个 Operator 集合，可用于从 Kubernetes 管理 AWS 资源：

```bash
set -euo pipefail
: "${ACK_VERSION:?Set a reviewed S3 controller chart version}"
: "${AWS_REGION:?Set target service region}"
# First prepare ack-s3-controller ServiceAccount with scoped IRSA/Pod Identity permissions.
helm upgrade --install ack-s3-controller oci://public.ecr.aws/aws-controllers-k8s/s3-chart \
  --version "$ACK_VERSION" --namespace ack-system --create-namespace \
  --set aws.region="$AWS_REGION" --set serviceAccount.create=false \
  --set serviceAccount.name=ack-s3-controller
# Creating a Bucket CR provisions a real AWS resource: review IAM, naming and retention first.
```

当控制器和 IAM 权限配置完成后，以下 Bucket 示例会创建一个实际的 AWS 资源。请将名称替换为全局唯一的值，并检查生命周期/保留设置。删除 Kubernetes 对象可能会删除存储桶；请根据数据保留要求配置控制器的删除策略。

```yaml
apiVersion: s3.services.k8s.aws/v1alpha1
kind: Bucket
metadata:
  name: example-bucket
spec:
  name: replace-with-your-globally-unique-bucket-name
```

### AWS Load Balancer Controller

AWS Load Balancer Controller 将 Kubernetes Service 和 Ingress 与 AWS 负载均衡器集成：

```yaml
# ALB Ingress example
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: example-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
spec:
  ingressClassName: alb
  rules:
  - host: example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: example-service
            port:
              number: 80
```

### ServiceAccount 的 IAM 角色（IRSA）

IRSA 通过将 AWS IAM 角色关联到 Kubernetes 服务账号，使 Pod 能够安全地访问 AWS 服务：

```bash
# Create OIDC provider
: "${S3_READ_POLICY_ARN:?Set a customer-managed policy restricted to your bucket/prefix}"
eksctl utils associate-iam-oidc-provider \
  --cluster my-cluster \
  --approve

# Create IAM role and service account
eksctl create iamserviceaccount \
  --cluster my-cluster \
  --namespace default \
  --name my-service-account \
  --attach-policy-arn "$S3_READ_POLICY_ARN" \
  --approve

# Pod using service account
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: Pod
metadata:
  name: s3-reader
spec:
  serviceAccountName: my-service-account
  restartPolicy: Never
  containers:
  - name: aws-cli
    image: public.ecr.aws/aws-cli/aws-cli:REPLACE_WITH_TESTED_RELEASE
    command: [aws]
    args: [sts, get-caller-identity]
EOF
```

## 最佳实践

下面介绍实现 Kubernetes 扩展功能时值得考虑的最佳实践。

### 设计最佳实践

1. **使用标准接口**：尽可能使用 CSI、CNI 等标准接口
2. **声明式 API 设计**：设计声明式 API，而不是命令式 API
3. **遵循 Kubernetes 设计原则**：遵循控制器模式、水平触发等原则
4. **版本管理**：管理 API 版本并保持兼容性
5. **最小权限原则**：仅授予最低限度的必要权限

### 实施最佳实践

1. **利用可复用库**：使用 client-go、controller-runtime 等库
2. **妥善处理错误**：正确处理并记录错误情况
3. **指数退避**：重试时使用指数退避
4. **设置资源限制**：设置内存和 CPU 限制
5. **状态报告**：准确报告资源状态

### 部署最佳实践

1. **逐步推出**：逐步推出更改，而不是一次性全部更改
2. **版本管理**：避免为镜像使用 latest 标签
3. **健康检查**：配置适当的存活探针和就绪探针
4. **日志和监控**：配置全面的日志和监控
5. **文档**：记录 API 和使用方法

### 安全最佳实践

1. **最小权限原则**：仅授予最低限度的必要权限
2. **使用 RBAC**：配置适当的 RBAC 策略
3. **网络策略**：配置适当的网络策略
4. **镜像扫描**：扫描容器镜像中的漏洞
5. **Secret 管理**：安全地管理 Secret

### EKS 专属最佳实践

1. **使用托管附加组件**：尽可能使用 EKS 托管附加组件
2. **使用 IRSA**：使用 IRSA 管理每个 Pod 的 IAM 权限
3. **VPC CNI 配置**：根据网络要求配置 VPC CNI
4. **安全组**：配置适当的安全组
5. **成本优化**：选择合适的实例类型和大小

## 结论

Kubernetes 提供了多种扩展点，可用于扩展和自定义其基础功能。自定义资源、Operator、准入控制器、API Server 扩展、调度器扩展、CSI、CNI 和设备插件使你能够根据各种环境和需求调整 Kubernetes。

Amazon EKS 支持这些扩展功能，还提供 EKS 附加组件、ACK、AWS Load Balancer Controller 和 IRSA 等 AWS 专属功能，以简化 Kubernetes 与 AWS 服务的集成。

实现 Kubernetes 扩展功能时，遵循最佳实践非常重要，例如使用标准接口、采用声明式 API 设计以及遵循最小权限原则。这样可以构建稳定且可扩展的 Kubernetes 环境。

## 测验

要检验你对本章内容的掌握情况，请尝试[扩展 Kubernetes 测验](../quizzes/core/11-extending-kubernetes-quiz.md)。

## 验证参考资料

- https://kubernetes.io/releases/
- https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/
- https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/
- https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/
- https://kubernetes.io/docs/tasks/extend-kubernetes/configure-aggregation-layer/
- https://kubernetes.io/docs/concepts/scheduling-eviction/scheduling-framework/
- https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/scheduler/apis/config/types.go
- https://github.com/kubernetes/cloud-provider-aws/blob/master/docs/prerequisites.md
- https://github.com/kubernetes/cloud-provider-aws/blob/master/examples/existing-cluster/base/aws-cloud-controller-manager-daemonset.yaml
- https://github.com/kubernetes-sigs/kubebuilder/blob/master/README.md
- https://github.com/operator-framework/operator-sdk/blob/master/README.md
- https://github.com/NVIDIA/k8s-device-plugin/blob/main/README.md
- https://github.com/jaegertracing/jaeger-operator/blob/main/README.md
- https://istio.io/latest/blog/2024/in-cluster-operator-deprecation-announcement/
- https://docs.aws.amazon.com/eks/latest/userguide/eks-add-ons.html
- https://docs.aws.amazon.com/eks/latest/userguide/lbc-helm.html
- https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions-standard.html
- https://github.com/aws-controllers-k8s/community/blob/main/docs/content/docs/user-docs/install.md
- https://github.com/aws-controllers-k8s/s3-controller/blob/main/helm/values.yaml
