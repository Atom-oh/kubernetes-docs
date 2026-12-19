# 使用 Kyverno 管理策略

> **验证基线**：Kyverno/CLI 1.19.1、Helm Chart 3.9.1。当前版本指南列出的已测试 Kubernetes 版本为 1.33–1.35；Chart 更宽泛的安装约束并不构成兼容性保证。
> **最后更新**：2026年12月7日

Kyverno 会评估 Kubernetes 策略，并执行明确配置的变更、生成和删除操作。这些示例已使用真实 CLI 和已发布的 Schema/Chart 在本地检查。未执行实时集群安装、准入、网络隔离、清理或 AWS 集成。

原有的 `ClusterPolicy` 示例已更新为 `policies.kyverno.io/v1` CEL 策略。官方 1.19 迁移指南将 ClusterPolicy/Policy、CleanupPolicy 和旧版 `kyverno.io` PolicyException 列为弃用资源，并计划在 1.20 中移除。它们并非在 1.19 中就已不存在；升级前应迁移并测试，而不是只替换 apiVersion 字符串。

## 实验环境设置

### 所需工具

本地测试请使用版本偏差符合目标 API 服务器支持范围的 kubectl、受支持且具备 OCI 能力的 Helm 版本，以及已验证的 Kyverno 1.19.1 CLI。获取与 CLI 匹配的操作系统/架构归档，并验证已发布的校验和/签名。不要重复使用 1.10.0 归档，也不要将未经验证的下载内容通过管道传入 root 安装命令。

从本地文件开始。以下策略是彼此独立的示例，不是可以整体套用的一组策略。Pod 示例的目标是 `policy-lab`；生成策略还要求显式标签。限制可更改这些策略、命名空间标签、Role 和 PolicyException 的人员。仅靠这些选择器并不能构成 RBAC 安全边界。

### 安装 Kyverno

准备专用的 `kyverno` 命名空间。更改共享集群前，请检查所选的 EKS/Kubernetes 版本、API 服务器到 webhook 的连通性、DNS、准入失败/超时行为以及 CRD 升级流程。Kubernetes ServiceAccount/RBAC 用于授权控制器；安装 Kyverno 本身不需要 AWS 管理员角色。

## Kyverno 简介

### Kyverno 架构及其工作方式

| 组件 | 职责 |
|---|---|
| 准入控制器 | 匹配准入请求并执行策略验证/变更/镜像检查；并非处理每个 GET/list 请求 |
| 后台控制器 | 执行生成操作和显式启用的现有资源变更任务 |
| 报告控制器 | 汇总/报告策略结果 |
| 清理控制器 | 执行定时删除策略和获准的清理操作 |

验证策略不会删除或修复现有的不合规资源。后台报告、现有资源变更、生成现有资源和定时删除是权限要求各不相同的独立机制。生成操作可能是异步的；命名空间创建和生成的 NetworkPolicy 生效并非原子操作。

### Kyverno 与 OPA Gatekeeper 对比

Kyverno 当前的策略使用 CEL 编写在 YAML/JSON 清单中；旧版策略也使用模式和 JMESPath。采用 Kubernetes 原生打包方式并不意味着无需学习策略表达式。Gatekeeper 使用 ConstraintTemplate/Constraint，以及其版本支持的策略引擎，并分别提供准入/审计/变更能力。请根据所需功能、表达式语言、策略测试、控制器可用性和测得的工作负载影响进行比较。过去“简单/复杂”和“性能良好/非常好”的评级缺乏依据，并非基准测试结果。

### 2026年10月更新：将运行时强制执行扩展到准入之外

在一篇[10月15日的 CNCF 博文](https://www.cncf.io/blog/2026/10/15/extending-kubernetes-policy-enforcement-to-runtime-security-for-ai-workloads/)中，Kyverno 的创建者 Nirmata 描述了准入控制的局限——它只能回答“这个规范看起来是否正确”，无法捕捉运行中的工作负载偏离其规范的情况（例如启动后拉取第二阶段有效载荷、向未经批准的目标发送流量）——并介绍了 **Nirmata Runtime for Kyverno**，这是一种开源实现，使用 eBPF 和 Linux 安全模块（LSM）在内核级别强制执行策略。该方案针对 AI Agent 等非确定性工作负载的运行时安全。它是一个独立组件，拥有自己的权限，与本章中的准入/后台策略不同；而且这篇博文是供应商 Nirmata 的介绍，在采用前请确认其功能范围以及内核/平台要求。

### 2026年11月更新：使用 Falco 和 Kyverno 将运行时告警转化为合并请求

一篇[11月30日的 CNCF 博文](https://www.cncf.io/blog/2026/11/30/from-runtime-alert-to-merge-request-an-ai-agent-that-mitigates-kubernetes-threats-with-falco-and-kyverno/)介绍了一个 AI Agent，它会将 Falco 运行时告警转化为拟议的缓解措施：当 Falco 检测到运行中工作负载的可疑行为时，该 Agent 会起草相应的 Kyverno 策略，并提交合并请求供人工审查，而不是直接应用更改。这是社区作者撰写的架构介绍，并非 Kyverno 功能——无论是否使用该方案，本章中的准入和后台策略都以相同方式运行；任何生成的策略仍须像手写策略一样经过审查和测试。

## 安装 Kyverno

### 使用 Helm 安装

将以下内容保存为 `kyverno-values.yaml`。这是一个单副本的**实验环境**配置。ServiceMonitor CRD 和能够选中实际命名空间/标签的 Prometheus 安装必须已存在；请将示例中的 `release: kube-prom` 标签替换为该安装所使用的选择器，或者在准备就绪前禁用 ServiceMonitor。

```yaml
admissionController:
  replicas: 1
  serviceMonitor:
    enabled: true
    additionalLabels:
      release: kube-prom
backgroundController:
  replicas: 1
  serviceMonitor:
    enabled: true
    additionalLabels:
      release: kube-prom
cleanupController:
  replicas: 1
  serviceMonitor:
    enabled: true
    additionalLabels:
      release: kube-prom
reportsController:
  replicas: 1
  serviceMonitor:
    enabled: true
    additionalLabels:
      release: kube-prom
```

```bash
# Use an approved context; this changes real cluster resources.
: "${KUBE_CONTEXT:?Set the reviewed cluster context}"
helm repo add kyverno https://kyverno.github.io/kyverno/
helm repo update kyverno
helm template kyverno kyverno/kyverno --version 3.9.1 \
  --namespace kyverno --values kyverno-values.yaml > kyverno-rendered.yaml
# Inspect the render, CRD migration and webhook reachability before installation.
helm upgrade --install kyverno kyverno/kyverno --version 3.9.1 \
  --namespace kyverno --create-namespace --kube-context "$KUBE_CONTEXT" \
  --values kyverno-values.yaml
```

渲染结果包含四个控制器 Deployment 和四个指标 ServiceMonitor。增加副本需要规划拓扑、干扰、资源配置和 webhook 可用性；每个控制器一个副本并非高可用设计。请检查当前 Chart 的默认值和实际渲染的镜像标签，不要将 Chart 版本标签误解为应用版本。

### 使用 YAML 清单安装

如果由 GitOps 管理 YAML，请渲染固定版本的 Chart，并将其 CRD、RBAC、证书和钩子作为一组受管理资源进行审查。对渲染结果直接执行 `kubectl apply` 不会运行 Helm 钩子/升级语义。不要在较新版本之上应用旧的 1.10.0 install.yaml，也不要让多个管理方同时管理相同的控制器。

## 策略类型

### 1. 验证策略

将这个独立示例保存为 `require-limits.yaml`。它会检查**普通容器和 init 容器**是否设置了非空的 CPU/内存限制。临时容器不能声明资源请求/限制；以下安全检查会单独覆盖它们。这是针对每个容器制定的策略，并不意味着每个 Kubernetes 工作负载都必须采用这种资源策略。

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: require-container-limits
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: variables.containers.all(c, has(c.resources) && has(c.resources.limits) && ['cpu', 'memory'].all(k, k in c.resources.limits
      && string(c.resources.limits[k]) != ''))
    message: Normal and init containers need nonempty CPU and memory limits.
  variables:
  - name: containers
    expression: object.spec.containers + object.spec.?initContainers.orValue([])
```

`validationActions: [Audit]` 会记录违规情况，同时允许匹配的准入请求通过；`[Deny]` 则会在分阶段验证和影响审查后拒绝这些请求。`Warn` 可向客户端发出警告。Webhook 的 `failurePolicy` 用于控制评估/传输失败时的行为，是另一项独立设置。离线 CLI 的失败结果并不能证明 Audit 策略拒绝了实时请求。

### 2. 变更策略

保存为 `add-default-label.yaml`。已有的 `environment` 标签（包括显式设置为空值的标签）会保留。本示例使用 CEL ApplyConfiguration，而非在 Kyverno 中使用 Helm Go 模板的 `if`/`hasKey` 语法。

```yaml
apiVersion: policies.kyverno.io/v1
kind: MutatingPolicy
metadata:
  name: add-default-label
spec:
  evaluation:
    mutateExisting:
      enabled: false
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  mutations:
  - patchType: ApplyConfiguration
    applyConfiguration:
      expression: |-
        has(object.metadata.labels) && 'environment' in object.metadata.labels
        ? Object{}
        : Object{metadata: Object.metadata{labels: {"environment": object.metadata.namespace}}}
```

此示例禁用了现有资源变更。准入变更仍可影响匹配的 CREATE/UPDATE 请求。JSONPatch 替代方案必须先创建缺失的标签映射，再添加子键；在 JSON Pointer 路径中，`/` 必须转义为 `~1`。多个独立策略之间的变更顺序没有保证。

### 3. 生成策略

保存为 `generate-networkpolicy.yaml`。只有名为 `policy-lab` 且带有 `training.example.com/managed: "true"` 标签的 Namespace 才会触发此示例。对于 Namespace 对象，应匹配其**名称/标签**，而不是 `metadata.namespace` 或旧版命名空间排除列表。

```yaml
apiVersion: policies.kyverno.io/v1
kind: GeneratingPolicy
metadata:
  name: generate-lab-networkpolicy
spec:
  evaluation:
    synchronize:
      enabled: false
    generateExisting:
      enabled: false
    orphanDownstreamOnPolicyDelete:
      enabled: true
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - namespaces
  matchConditions:
  - name: approved-lab-namespace
    expression: object.metadata.name == 'policy-lab' && object.metadata.?labels['training.example.com/managed'].orValue('')
      == 'true'
  generate:
  - expression: |-
      generator.Apply(object.metadata.name, [{
        "apiVersion": dyn("networking.k8s.io/v1"),
        "kind": dyn("NetworkPolicy"),
        "metadata": dyn({"name": "lab-default-deny", "namespace": object.metadata.name}),
        "spec": dyn({"podSelector": {}, "policyTypes": ["Ingress", "Egress"]})
      }])
```

在工作负载依赖此命名空间之前，请准备好所需的 DNS/API/应用放行规则。Kubernetes NetworkPolicy 隔离要求使用强制执行策略的 CNI；其他允许策略会累加生效，而且必须考虑 host-network 行为。本地生成清单并不能证明流量已被阻止。

此处禁用了同步和 generate-existing。安装此策略时，如果 Namespace 已存在，它不会自动补齐所生成的资源：可以使用之后匹配的触发条件，或者在更改设置前明确评审是否启用 generate-existing。启用同步后，下游资源的生命周期取决于数据还是克隆源、触发对象的变更，以及 `orphanDownstreamOnPolicyDelete`；它并不是通用备份/回滚机制。共享 Secret 需要明确的源/目标允许列表，以及 RBAC/凭证生命周期审查，不能将 Secret 复制到每个新命名空间。

### 4. 定时删除

`DeletingPolicy` 使用 `spec.schedule` 和 CEL 条件；它独立于验证策略，且没有 `validationActions` 的 Audit 开关。清理控制器需要明确的删除权限。应优先使用范围狭窄的命名空间/对象标签和明确的保留期限要求（按年龄/状态判断），检查选中的对象，并在启用定时任务前测试恢复流程。可选测验示例会选中带标记的已完成 Pod；这并不表示它们“超过 24 小时”，而且此处没有执行任何定时删除。

## EKS 中的 Kyverno 使用场景

### EKS 与 Kyverno 集成架构

EKS API 服务器会通过配置的 Kubernetes 网络/RBAC 路径调用匹配的准入 webhook。CloudWatch 导出是单独配置的采集器/集成，有自己的 IAM 和保留期限；安装 Kyverno 不会自动将每个 PolicyReport 发送到 CloudWatch。避免打印可能包含 Secret 的原始准入有效载荷。

### 1. 安全加固

#### 防止使用特权容器

如果缺少 `privileged`，则按 false 处理。此检查覆盖普通、init 和临时容器；要使 `pods/ephemeralcontainers` 匹配正常工作，仍需在目标环境中进行实时准入/子资源测试。

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: disallow-privileged
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
      - pods/ephemeralcontainers
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: variables.containers.all(c, !c.?securityContext.privileged.orValue(false))
    message: Privileged normal, init and ephemeral containers are not allowed.
  variables:
  - name: containers
    expression: object.spec.containers + object.spec.?initContainers.orValue([]) + object.spec.?ephemeralContainers.orValue([])
```

#### 防止以 root 用户运行

此策略会使用每个容器的覆盖值或 Pod 级默认值，要求有效的 `runAsNonRoot`，并拒绝显式设置为有效 UID 0 的情况。这只验证声明；运行时仍需考虑 kubelet/镜像的行为。

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: require-non-root
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
      - pods/ephemeralcontainers
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: variables.containers.all(c, c.?securityContext.runAsNonRoot.orValue(object.spec.?securityContext.runAsNonRoot.orValue(false))
      && c.?securityContext.runAsUser.orValue(object.spec.?securityContext.runAsUser.orValue(-1)) != 0)
    message: Use effective runAsNonRoot=true and do not select UID 0.
  variables:
  - name: containers
    expression: object.spec.containers + object.spec.?initContainers.orValue([]) + object.spec.?ephemeralContainers.orValue([])
```

### 2. 成本优化

#### 设置资源限制

保存为 `default-resources.yaml`。这个仅适用于 CREATE 操作的示例，可避免在普通更新期间更改运行中的 Pod 资源；仅当普通容器**既没有资源请求也没有资源限制**时，才会提供默认值。它会保留已有的完整或部分资源设置，不会覆盖工作负载的资源配置，也不会生成大于已有较小限制值的请求。请单独审查部分设置；此策略不会填充每个缺失字段，也不会为 init/临时容器设置默认值。

```yaml
apiVersion: policies.kyverno.io/v1
kind: MutatingPolicy
metadata:
  name: default-unset-resources
spec:
  evaluation:
    mutateExisting:
      enabled: false
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  mutations:
  - patchType: ApplyConfiguration
    applyConfiguration:
      expression: |-
        Object{spec: Object.spec{containers: object.spec.containers.map(c,
          (!has(c.resources) || ((!has(c.resources.requests) || c.resources.requests.size() == 0) &&
            (!has(c.resources.limits) || c.resources.limits.size() == 0)))
          ? Object.spec.containers{name: c.name, resources: Object.spec.containers.resources{
              requests: {"cpu": "250m", "memory": "256Mi"},
              limits: {"cpu": "500m", "memory": "512Mi"}
            }}
          : Object.spec.containers{name: c.name}
        )}}
```

#### 强制使用指定实例类型

原有的实例名称只是一个示例允许列表，并非当前建议。显式的 nodeSelector 是强制调度约束。此准入策略仅适用于 CREATE 操作，并会拒绝提供了 nodeName 的 Pod；后台扫描已禁用，因为已调度的 Pod 会正常获得 nodeName。对节点标签的信任、调度/绑定权限以及可用容量是另外需要考虑的问题。对于有权绑定 Pod 或修改 Node 的主体，仅检查声明并不能保证 Pod 会被调度到符合要求的位置。

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: approved-node-selector
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: object.spec.?nodeName.orValue('') == '' && object.spec.?nodeSelector['node.kubernetes.io/instance-type'].orValue('')
      in ['m5.large', 'c5.large', 'r5.large']
    message: Use an approved instance-type nodeSelector and do not bypass the scheduler with nodeName.
  evaluation:
    background:
      enabled: false
```

### 3. 合规性

#### 自动生成 PodDisruptionBudget

此 Deployment 示例需显式选择启用，要求期望副本数至少为两个，并复制**完整的 `spec.selector`**（包括 matchExpressions），而不是可能不存在的顶层 app 标签。这不能证明两个副本都已 Ready。由于同步已禁用，扩缩容或选择器变更后，需要另行决定是否继续由策略管理这个静态实验环境预算。PDB 限制的是符合条件的自愿驱逐，并非所有滚动更新或非自愿故障。

```yaml
apiVersion: policies.kyverno.io/v1
kind: GeneratingPolicy
metadata:
  name: generate-lab-pdb
spec:
  evaluation:
    synchronize:
      enabled: false
    generateExisting:
      enabled: false
    orphanDownstreamOnPolicyDelete:
      enabled: true
  matchConstraints:
    resourceRules:
    - apiGroups:
      - apps
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - deployments
  matchConditions:
  - name: approved-deployment
    expression: object.metadata.namespace == 'policy-lab' && object.metadata.?labels['training.example.com/managed'].orValue('')
      == 'true' && object.spec.?replicas.orValue(1) >= 2
  generate:
  - expression: |-
      generator.Apply(object.metadata.namespace, [{
        "apiVersion": dyn("policy/v1"), "kind": dyn("PodDisruptionBudget"),
        "metadata": dyn({"name": object.metadata.name + "-pdb", "namespace": object.metadata.namespace}),
        "spec": dyn({"minAvailable": 1, "selector": object.spec.selector})
      }])
```

后台控制器需要拥有创建所生成资源的实际权限。对于渲染后的 `kyverno` release，以下额外的命名空间 Role/Binding 展示了一个范围狭窄的 PDB 授权。Chart 已包含其他控制器权限；不要将其称为控制器完整的有效 RBAC 策略。请根据渲染结果调整 ServiceAccount 名称，并在目标集群中验证授权。

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: kyverno-lab-pdb-writer
  namespace: policy-lab
rules:
- apiGroups:
  - policy
  resources:
  - poddisruptionbudgets
  verbs:
  - get
  - list
  - watch
  - create
  - update
  - patch
  - delete
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: kyverno-lab-pdb-writer
  namespace: policy-lab
subjects:
- kind: ServiceAccount
  name: kyverno-background-controller
  namespace: kyverno
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: kyverno-lab-pdb-writer
```

#### 自动生成命名空间 ResourceQuota

同样需要显式选择启用 Namespace。配额数值仅适用于实验环境策略，不代表 AWS 预算或成本上限；启用前请考虑工作负载请求、init 容器、资源限制和现有配额。

```yaml
apiVersion: policies.kyverno.io/v1
kind: GeneratingPolicy
metadata:
  name: generate-lab-quota
spec:
  evaluation:
    synchronize:
      enabled: false
    generateExisting:
      enabled: false
    orphanDownstreamOnPolicyDelete:
      enabled: true
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - namespaces
  matchConditions:
  - name: approved-lab-namespace
    expression: object.metadata.name == 'policy-lab' && object.metadata.?labels['training.example.com/managed'].orValue('')
      == 'true'
  generate:
  - expression: |-
      generator.Apply(object.metadata.name, [{
        "apiVersion": dyn("v1"), "kind": dyn("ResourceQuota"),
        "metadata": dyn({"name": "lab-resource-quota", "namespace": object.metadata.name}),
        "spec": dyn({"hard": {"requests.cpu": "10", "requests.memory": "10Gi",
          "limits.cpu": "20", "limits.memory": "20Gi", "pods": "50"}})
      }])
```

## 策略测试与验证

### 策略应用工作流

审查策略的所有权和范围，在本地测试正向/负向/跳过情形，检查生成/变更后的对象，然后分阶段验证实时准入和控制器权限。Audit 是一种验证操作；它不会让变更、生成或删除操作变得无害。Pod 控制器自动生成策略以及原生 ValidatingAdmissionPolicy/MutatingAdmissionPolicy 的生成是单独启用的功能，且受兼容性限制；请检查生成的策略状态，不要假设所有控制器模板都已覆盖。

### 策略模拟

创建 `policy-lab-tests/`，并在其中保存以下四个文件。测试有意将 `missing-label` 设为违规；测试套件通过表示测试结果符合预期，并不表示每个输入都合规。

`require-team.yaml`：

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: require-team
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: object.metadata.?labels.team.orValue('') != ''
    message: A nonempty team label is required.
```

`pod.yaml`（本地测试样本；不会拉取其中的镜像）：

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: good
  namespace: policy-lab
  labels:
    team: platform
spec:
  containers:
  - name: app
    image: registry.example.com/app:fixture
```

`pod-missing.yaml`：

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: missing-label
  namespace: policy-lab
spec:
  containers:
  - name: app
    image: registry.example.com/app:fixture
```

`kyverno-test.yaml`：

```yaml
apiVersion: cli.kyverno.io/v1alpha1
kind: Test
metadata:
  name: team-label-local-test
policies:
- require-team.yaml
resources:
- pod.yaml
- pod-missing.yaml
results:
- policy: require-team
  kind: Pod
  resources:
  - good
  result: pass
- policy: require-team
  kind: Pod
  resources:
  - missing-label
  result: fail
```

```bash
kyverno version
kyverno test ./policy-lab-tests --require-tests --warnings-as-errors
# Offline evaluation; this does not install a policy or modify cluster resources:
kyverno apply ./policy-lab-tests/require-team.yaml \
  --resource ./policy-lab-tests/pod-missing.yaml \
  --continue-on-error=false --warn-no-pass --warn-exit-code 2
# For mutation/generation, --output takes a file/directory path, not a format name:
kyverno apply add-default-label.yaml --resource ./policy-lab-tests/pod.yaml --output ./mutated/
```

### 策略验证

`kyverno test` 接收包含测试清单的目录；`kyverno apply` 会根据提供的资源评估策略。`--cluster` 会从所选集群读取资源以供评估；它不是安装策略的命令。使用 kubectl/GitOps 安装经审查的策略会更改集群。请查阅固定版本 CLI 的帮助信息：通用的 `kyverno validate` 或 `kyverno create disallow-latest-tag` 工作流并非经过测试的接口。对于受支持的 Kyverno 辅助资源，`create` 命令确实存在。

## 策略监控与报告

### 策略报告

默认配置使用 Policy WG 的 `PolicyReport`/`ClusterPolicyReport` API。PolicyReport 是命名空间级资源；ClusterPolicyReport 覆盖集群范围的资源，并非简单地合并所有命名空间的报告。报告配置和受支持的规则类型都很重要。后台扫描会报告验证结果；不会追溯拒绝、变更或删除现有对象。即使禁用了后台扫描，现有对象在更新时仍会接受匹配的准入检查。

这是一个**Schema 合成示例**，不是从集群收集的报告。结果使用 `resources` 和 `result`，而不是 `resource`/`status`；如果提供时间戳，应使用整数秒/纳秒。汇总计数必须与条目相符。

```yaml
apiVersion: wgpolicyk8s.io/v1alpha2
kind: PolicyReport
metadata:
  name: example-report
  namespace: policy-lab
summary:
  pass: 1
  fail: 1
  warn: 0
  error: 0
  skip: 0
results:
- policy: require-team
  source: kyverno
  resources:
  - apiVersion: v1
    kind: Pod
    name: good
    namespace: policy-lab
  result: pass
- policy: require-team
  source: kyverno
  resources:
  - apiVersion: v1
    kind: Pod
    name: missing-label
    namespace: policy-lab
  result: fail
  message: A nonempty team label is required.
```

使用 `kubectl get policyreports -n policy-lab` 和 `kubectl get clusterpolicyreports` 查询实际报告。Reports Server/OpenReports 是单独的可选安装/配置；在假设后端可用前，请确认相应 API 确实已安装。

### Prometheus 指标

请使用上述已测试配置创建的指标 Service 和各控制器 ServiceMonitor。它们在 8000 端口上的 Service 端口名称是 `metrics-port`，选择器使用 component/instance/part-of，而非 `app: kyverno`。渲染结果会将它们放在 `kyverno` 中，并配置 `namespaceSelector.matchNames: [kyverno]`。Prometheus 必须选中这些监视对象及其所在命名空间。资源存在并不能证明指标采集或 CloudWatch 导出已正常工作。

## 最佳实践

### 1. 渐进式发布

先用 Audit 分阶段启用新的验证策略，审查实际报告和例外，然后在适当情况下选择 Deny。检查 webhook 失败策略、超时、副本可用性和紧急恢复方案。对生成、现有资源变更和破坏性删除分别进行审查。

### 2. 例外处理

范围狭窄的 matchConstraints/matchConditions 并不等同于无限制豁免。请审查命名空间范围、名称、种类以及准入/用户信息的可用性。不能假设依赖用户/角色信息的经典规则可在后台扫描中评估。CEL PolicyException 使用 `policies.kyverno.io/v1`、显式的 policyRefs/matchConditions，并可选用 expiresAt；应限制可创建此类对象的人员，并确认安装/配置支持情况。例外是一种会影响授权的对象，不应让每个应用团队都能用它绕过准入。

### 3. 策略组织

将经过版本控制的验证、变更、生成和删除策略与测试及负责人一起维护。旧版 ClusterPolicy 的模式/JMESPath 与 CEL 不同；迁移时应逐条规则进行，并比较输出。当前 API 中的镜像签名验证使用 `ImageValidatingPolicy`；attestor/仓库/信任方面的前提条件请参阅[镜像安全指南](./07-image-security.md)。签名验证不等于漏洞扫描，也不等于全面的仓库允许列表。

## 总结

本地验证覆盖了真实 Kyverno 1.19.1 策略评估和输出保留、已发布的 API Schema 以及 Chart 渲染。实时 webhook 顺序/自动生成、控制器 RBAC、网络、镜像信任和具有破坏性的生命周期操作均未执行。这些仍需作为部署验收检查。

- [Kyverno 发布版本和已测试的 Kubernetes 版本](https://kyverno.io/docs/installation/releases/)
- [安装与控制器职责](https://kyverno.io/docs/installation/installation/)
- [迁移到 CEL](https://kyverno.io/docs/guides/migration-to-cel/)
- [ValidatingPolicy](https://kyverno.io/docs/policy-types/validating-policy/)
- [MutatingPolicy](https://kyverno.io/docs/policy-types/mutating-policy/)
- [GeneratingPolicy](https://kyverno.io/docs/policy-types/generating-policy/)
- [DeletingPolicy](https://kyverno.io/docs/policy-types/deleting-policy/)
- [Kyverno CLI](https://kyverno.io/docs/kyverno-cli/reference/kyverno/)

## 测验

尝试完成 [Kyverno 策略管理测验](../quizzes/security/01-kyverno-policy-management-quiz.md)。
