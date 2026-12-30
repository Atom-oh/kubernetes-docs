# Kubernetes 调度、抢占与驱逐

> **支持的版本**：Kubernetes 1.35 - 1.37（Descheduler v0.37 示例）
> **最后更新**：2026年12月19日

在 Kubernetes 中，调度是将 Pod 放置到适当节点上的过程。抢占是移除低优先级 Pod，为高优先级 Pod 腾出空间的过程；驱逐则会终止一个 Pod，其工作负载控制器可能会创建替代 Pod，再由调度器单独放置它。在本章中，我们将了解 Kubernetes 调度机制、节点选择、抢占、驱逐，以及 Amazon EKS 中的调度优化方法。

## 实验环境设置

要跟随本文档中的示例操作，需要以下工具和环境：

### 所需工具
- kubectl，其版本与 API 服务器的次要版本相差不超过一个
- 可正常运行的 Kubernetes 集群（EKS、minikube、kind 等）
- 包含多个节点的集群（用于调度测试）

### 调度示例设置

```bash
# Create namespace
kubectl create namespace scheduling-demo

# Add labels to nodes (if you have multiple nodes)
kubectl label nodes <node-name> disktype=ssd
kubectl label nodes <node-name> gpu=true

# Create a pod using node affinity
kubectl -n scheduling-demo apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata:
  name: nginx-ssd
  labels:
    app: nginx
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
        - matchExpressions:
          - key: disktype
            operator: In
            values:
            - ssd
  containers:
  - name: nginx
    image: nginx
EOF

# Create priority class
kubectl apply -f - <<EOF
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: high-priority
value: 1000000
globalDefault: false
description: "This priority class should be used for critical service pods only."
EOF

# Create Pod Disruption Budget (PDB)
kubectl -n scheduling-demo apply -f - <<EOF
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: nginx-pdb
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: nginx
EOF
```

## Kubernetes 调度架构

![Kubernetes 调度架构：kube-scheduler 通过排队、筛选、评分和绑定来运行 Pod；放置策略对其进行约束，基于优先级的抢占与驱逐则会反馈到调度流程中。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-0.html)

## 调度概念对比

| 概念 | 目的 | 使用场景 | Kubernetes 版本 |
|---------|---------|-----------|-------------------|
| **Node Selector** | 将 Pod 放置到带有特定标签的节点上 | 简单的节点选择 | 所有版本 |
| **Node Affinity** | 定义复杂的节点选择规则 | 高级节点选择 | 1.6+ |
| **Pod Affinity** | 将 Pod 放置在其他 Pod 附近 | 将相关服务放置在一起 | 1.6+ |
| **Pod Anti-Affinity** | 将 Pod 放置在远离其他 Pod 的位置 | 确保高可用性 | 1.6+ |
| **污点和容忍度** | 仅允许特定 Pod 运行在节点上 | 专用节点、节点隔离 | 1.6+ |
| **拓扑分布约束** | 将 Pod 分散到不同拓扑域 | 在可用区之间分布 | 1.16+（1.19 中 GA） |
| **优先级与抢占** | 提升重要工作负载的优先级 | 保障关键服务 | 1.8+（1.14 中 GA） |
| **Pod 中断预算** | 限制同时中断的 Pod 数量 | 确保高可用性 | 1.4+（1.21 中 GA） |

## 基本调度概念

> **关键概念**：Kubernetes 调度器是控制平面组件，它通过筛选和评分两个阶段，选择运行 Pod 的最优节点。

### 调度流程

1. **筛选阶段（谓词）**
   - 确定一组适合运行 Pod 的节点
   - 考虑资源需求、节点选择器、亲和性规则、污点/容忍度等
   - 如果任何条件不满足，则排除该节点

2. **评分阶段（优先级）**
   - 为通过筛选的节点评分
   - 考虑资源利用率、Pod 分布、亲和性偏好等
   - 选择得分最高的节点

3. **绑定阶段**
   - 将 Pod 分配到选定的节点
   - 将绑定信息更新到 API 服务器

## 目录
1. [调度概述](#scheduling-overview)
2. [调度器的工作原理](#how-the-scheduler-works)
3. [节点选择](#node-selection)
4. [Pod 亲和性与反亲和性](#pod-affinity-and-anti-affinity)
5. [污点和容忍度](#taints-and-tolerations)
6. [节点亲和性](#node-affinity)
7. [Pod 优先级与抢占](#pod-priority-and-preemption)
8. [Pod 驱逐](#pod-eviction)
9. [Pod 中断预算（PDB）](#pod-disruption-budget-pdb)
10. [节点压力驱逐](#node-pressure-eviction)
11. [TopologySpreadConstraints](#topologyspreadconstraints)
12. [Pod 删除成本](#pod-deletion-cost)
13. [Descheduler](#descheduler)
14. [Amazon EKS 中的调度优化](#scheduling-optimization-in-amazon-eks)
15. [调度最佳实践](#scheduling-best-practices)
16. [结论](#conclusion)

## 调度概述

Kubernetes 调度器是一个将 Pod 放置到适当节点上的控制平面组件。调度器会考虑多种因素，以确定放置 Pod 的最优节点：

1. **资源需求**：Pod 请求的 CPU、内存和其他资源
2. **硬件/软件/策略约束**：节点选择器、节点亲和性、污点等
3. **亲和性/反亲和性规范**：与其他 Pod 的放置关系
4. **数据局部性**：将 Pod 放置在靠近数据的位置
5. **工作负载间干扰**：尽量减少不同工作负载之间的干扰
6. **自定义目标**：具备截止时间感知或工作负载干扰感知能力的调度需要合适的自定义逻辑；默认调度器不会推断应用程序的截止时间

### 调度流程

调度流程大致分为两个阶段：

1. **筛选**：确定一组能够运行 Pod 的节点
   - 检查是否满足资源需求
   - 检查节点选择器、亲和性、污点等约束

2. **评分**：为筛选后的节点评分，以选出最优节点
   - 平衡资源利用率
   - Pod 间亲和性/反亲和性
   - 数据局部性
   - 污点/容忍度

## 调度器的工作原理

Kubernetes 调度器按以下流程运行：

![流程图展示 Pod 创建事件依次经过调度队列、kube-scheduler、筛选插件、评分插件、最佳节点选择以及发往 API 服务器的绑定请求，最终将 Pod 放置到某个节点上。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-1.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-1.html)

1. **监视 Pod 队列**：调度器监视 API 服务器，查找尚未调度的 Pod。
2. **节点筛选**：确定一组能够运行 Pod 的节点。
3. **节点评分**：为筛选后的节点评分。
4. **节点选择**：选择得分最高的节点。
5. **绑定**：将 Pod 绑定到选定的节点。

### 调度插件

Kubernetes 调度器采用插件架构设计，支持扩展。不同插件在调度流程的不同阶段运行：

1. **筛选插件**：筛除无法运行 Pod 的节点
   - NodeResourcesFit：检查节点资源容量
   - NodeName：检查 Pod 的 nodeName 字段
   - NodeUnschedulable：检查节点是否可调度
   - TaintToleration：检查污点和容忍度

2. **评分插件**：为节点评分
   - NodeResourcesBalancedAllocation：考虑资源使用的平衡性
   - ImageLocality：考虑镜像局部性
   - InterPodAffinity：考虑 Pod 间亲和性
   - NodeAffinity：考虑节点亲和性

### NodeResourcesFit 评分策略：LeastAllocated 与 MostAllocated

`NodeResourcesFit` 既是筛选插件（节点是否有足够的可分配 CPU/内存来运行 Pod？），也是评分插件。其评分插件行为由 `KubeSchedulerConfiguration` 中配置的 `scoringStrategy.type` 控制：

- **`LeastAllocated`**（默认）：已分配资源*越少*的节点得分越高。新 Pod 会被调度到最空闲的节点，从而均匀分散负载。
- **`MostAllocated`**：已分配资源*越多*的节点得分越高（前提是 Pod 仍能放得下）。新 Pod 会优先集中到最繁忙的节点，使其他节点保持未使用或空闲状态。
- **`RequestedToCapacityRatio`**：可配置的曲线，在两种策略之间进行权衡；适用于 GPU 等扩展资源，因为你可能需要自定义曲线形状，而不是单纯选择最小值或最大值。

```yaml
apiVersion: kubescheduler.config.k8s.io/v1
kind: KubeSchedulerConfiguration
profiles:
- schedulerName: most-allocated-scheduler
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

Amazon EKS 的控制平面由 AWS 全面托管，因此你无法直接编辑默认 kube-scheduler 的 `KubeSchedulerConfiguration`。要使用 `MostAllocated`，请运行*第二个*调度器（一个运行 `kube-scheduler` 二进制文件并加载此配置的 `Deployment`，通过专用 `ServiceAccount` 绑定到 `system:kube-scheduler`/`system:volume-scheduler`），并使用 `spec.schedulerName` 将特定 Pod 指向该调度器，如下方[多个调度器](#multiple-schedulers)一节所示；这与[构建自定义调度器](../scheduling/01-custom-scheduler-part1.md)中使用的模式相同。

**已验证的测试：分散调度与装箱调度行为**。为确认实际差异，我们在一次性 3 个工作节点的 `kind` 集群中进行了测试（`kubectl version` 为 v1.37.0，集群隔离，测试结束后已拆除；未触及任何共享基础设施）。我们通过固定 `nodeName` 的填充 Pod 设置了不均匀的基线负载（每个节点可分配 16 个 CPU）：`worker`=12 个 Pod（75%），`worker2`=6 个 Pod（37%），`worker3`=0 个 Pod（0%）。随后，在相同的初始状态下，分别使用默认调度器（`LeastAllocated`）和配置了 `MostAllocated` 的第二个调度器，对六个相同的 1-CPU Pod 各进行一次调度：

| 调度器/策略 | 6 个新 Pod 的落点 | 最终 CPU 利用率（worker / worker2 / worker3） |
|---|---|---|
| 默认（`LeastAllocated`） | 全部 6 个都在 `worker3`（最空闲的节点） | 75% / 37% / 37%（现在三个节点都已被占用） |
| `MostAllocated` | 3 个在 `worker`，3 个在 `worker2`（两个最繁忙的节点） | 93% / 56% / 0%（`worker3` 仍完全空闲） |

`LeastAllocated` 会持续在 `worker3` 上调度 Pod，直到其负载达到 `worker2` 的水平，因此最终每个节点都会被部分使用，无法安全地缩减其中任何节点。`MostAllocated` 则会继续将负载集中到已繁忙的节点上，让 `worker3` 保持空闲：而这正是集群自动扩缩器或 Karpenter 整合流程随后会终止的节点。

因此，对于与 Karpenter 或 Cluster Autoscaler 配合运行的**批处理/短时作业工作负载**，通常建议使用 `MostAllocated`：将作业装箱到较少的节点上，能最大限度地增加完全空闲且符合整合条件的节点数量，从而直接降低计算成本。对于长时间运行、对延迟敏感的服务，`LeastAllocated` 仍然是更好的默认选项，因为分散负载可以让每个节点都保留余量，以应对流量突增或 `kubectl drain`，避免压力进一步集中到某个负载已满的节点上。

请在[调度器评分策略实验](../labs/core/08-scheduling-preemption-eviction-lab.md)中，按照步骤亲自复现这一完全相同的对比。

### 多个调度器

Kubernetes 可以同时运行多个调度器。这使你能够为特定工作负载实现自定义调度逻辑。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: custom-scheduled-pod
spec:
  schedulerName: my-custom-scheduler
  containers:
  - name: container
    image: nginx
```

在上面的示例中，`schedulerName` 字段指定了用于调度该 Pod 的调度器。

## 节点选择

Kubernetes 提供了多种机制，可将 Pod 放置到特定节点上。

![图示比较三种节点放置机制：nodeSelector 匹配节点标签，nodeName 固定到特定节点，nodeAffinity 则根据表达式评估候选可用区。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-2.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-2.html)

### Node Selector

Node Selector 是将 Pod 限定在带有特定标签的节点上的最简单方法。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-pod
spec:
  nodeSelector:
    gpu: "true"
  containers:
  - name: gpu-container
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    resources:
      limits:
        nvidia.com/gpu: 1
```

在上面的示例中，Pod 只会被放置到带有 `gpu=true` 标签的节点上。

这个 GPU 示例仅测试调度：节点必须实际配备 GPU，并且具有可正常工作的设备插件来通告 `nvidia.com/gpu`。仅有 `gpu=true` 标签并不会分配 GPU 资源。

### nodeName

你可以使用 `nodeName` 字段将 Pod 直接放置到特定节点上。这种方法会绕过调度器，通常不建议使用。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: specific-node-pod
spec:
  nodeName: worker-node-1
  containers:
  - name: container
    image: nginx
```

在上面的示例中，Pod 会被直接放置到名为 `worker-node-1` 的节点上。

## Pod 亲和性与反亲和性

Pod 亲和性和反亲和性提供了根据 Pod 之间的关系来放置 Pod 的方法。

![图示对比 Pod 亲和性和 Pod 反亲和性：亲和性会将 web Pod 与 cache Pod 放置在同一节点上；反亲和性则会将两个 web Pod 副本分散到不同节点上。两者都可以配置为硬性或软性要求。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-3.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-3.html)

### Pod Affinity

Pod Affinity 会将 Pod 放置到与具有特定标签的 Pod 相同的节点或拓扑域中。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: frontend
spec:
  affinity:
    podAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchExpressions:
          - key: app
            operator: In
            values:
            - cache
        topologyKey: kubernetes.io/hostname
  containers:
  - name: frontend
    image: nginx
```

在上面的示例中，`frontend` Pod 会与带有 `app=cache` 标签的 Pod 放置在同一主机上。

### Pod Anti-Affinity

Pod Anti-Affinity 会将 Pod 放置到与具有特定标签的 Pod 不同的节点或拓扑域中。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  labels:
    app: frontend
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchExpressions:
          - key: app
            operator: In
            values:
            - frontend
        topologyKey: kubernetes.io/hostname
  containers:
  - name: frontend
    image: nginx
```

在上面的示例中，`frontend` Pod 会放置到与其他带有 `app=frontend` 标签的 Pod 不同的主机上。这有助于将同一应用程序的实例分布到多个节点上，以实现高可用性。

### 亲和性类型

Pod 亲和性和反亲和性有两种类型：

1. **requiredDuringSchedulingIgnoredDuringExecution**：调度时必须满足的硬性要求
2. **preferredDuringSchedulingIgnoredDuringExecution**：优先满足但并非必须满足的软性要求

```yaml
# preferredDuringSchedulingIgnoredDuringExecution example
affinity:
  podAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
    - weight: 100
      podAffinityTerm:
        labelSelector:
          matchExpressions:
          - key: app
            operator: In
            values:
            - cache
        topologyKey: kubernetes.io/hostname
```

在上面的示例中，`weight` 字段表示此偏好的权重。如果存在多个偏好设置，权重较高的偏好会被视为更重要。

## 污点和容忍度

污点和容忍度是一种让节点拒绝特定 Pod 的机制。

![图示展示节点污点会拒绝 Pod，除非 Pod 带有匹配的容忍度；列出三种污点效果 NoSchedule、PreferNoSchedule 和 NoExecute；并通过示例说明：带有 key=gpu:NoSchedule 污点的 GPU 节点会拒绝普通 Pod，但允许带有匹配容忍度的 GPU Pod。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-4.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-4.html)

### 污点

在节点上添加污点，可以限制 Pod 被调度到该节点上。

```bash
# Add taint to node
kubectl taint nodes node1 key=value:NoSchedule
```

污点有三种效果：

1. **NoSchedule**：没有容忍度的 Pod 不会被调度到该节点上
2. **PreferNoSchedule**：尽量避免将没有容忍度的 Pod 调度到该节点上
3. **NoExecute**：没有容忍度的 Pod 会从该节点驱逐

### 容忍度

在 Pod 上设置容忍度，可以允许其被调度到带有污点的节点上。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: nginx
spec:
  tolerations:
  - key: "key"
    operator: "Equal"
    value: "value"
    effect: "NoSchedule"
  containers:
  - name: nginx
    image: nginx
```

在上面的示例中，该 Pod 可以被调度到带有 `key=value:NoSchedule` 污点的节点上。

### 使用场景

污点和容忍度的常见使用场景：

1. **专用节点**：指定仅运行特定工作负载的节点
2. **特殊硬件**：管理配备 GPU 等特殊硬件的节点
3. **节点维护**：阻止新的 Pod 被调度到正在维护的节点上
4. **节点故障**：从存在问题的节点驱逐 Pod

### 默认污点

Kubernetes 会为某些节点添加默认污点：

- **node.kubernetes.io/not-ready**：节点未就绪
- **node.kubernetes.io/unreachable**：节点不可达
- **node.kubernetes.io/memory-pressure**：节点存在内存压力
- **node.kubernetes.io/disk-pressure**：节点存在磁盘压力
- **node.kubernetes.io/pid-pressure**：节点存在 PID 压力
- **node.kubernetes.io/network-unavailable**：节点网络不可用
- **node.kubernetes.io/unschedulable**：节点不可调度

## 节点亲和性

节点亲和性提供了一种更灵活的方式，可将 Pod 放置到特定节点集合上。与 Node Selector 相比，它可以指定更复杂的条件。

### 节点亲和性类型

节点亲和性有两种类型：

1. **requiredDuringSchedulingIgnoredDuringExecution**：调度时必须满足的硬性要求
2. **preferredDuringSchedulingIgnoredDuringExecution**：优先满足但并非必须满足的软性要求

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: with-node-affinity
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
        - matchExpressions:
          - key: topology.kubernetes.io/zone
            operator: In
            values:
            - us-west-2a
            - us-west-2b
      preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 1
        preference:
          matchExpressions:
          - key: another-node-label-key
            operator: In
            values:
            - another-node-label-value
  containers:
  - name: with-node-affinity
    image: nginx
```

在上面的示例中，Pod 只会被放置到 `topology.kubernetes.io/zone` 标签值为 `us-west-2a` 或 `us-west-2b` 的节点上。此外，Pod 会优先被放置到带有 `another-node-label-key=another-node-label-value` 标签的节点上。

### 运算符

节点亲和性支持多种运算符：

- **In**：标签值与指定值之一匹配
- **NotIn**：标签值与指定值不匹配
- **Exists**：存在具有指定键的标签
- **DoesNotExist**：不存在具有指定键的标签
- **Gt**：标签值大于指定值
- **Lt**：标签值小于指定值

## Pod 优先级与抢占

Kubernetes 提供 Pod 优先级和抢占功能，确保重要工作负载能够获得集群资源。

![图示展示 PriorityClass 为 Pod 分配优先级；当资源不足时，触发对低优先级 Pod 的抢占；同时呈现从调度失败到调度高优先级 Pod 的四步抢占流程，以及内置优先级类示例。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-5.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-5.html)

### PriorityClass

PriorityClass 定义 Pod 的相对重要性。优先级值越高，Pod 就越重要。

```yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: high-priority
value: 1000000
globalDefault: false
description: "This priority class should be used for critical workloads."
```

在上面的示例中，`value` 字段表示优先级值。值越高，优先级就越高。如果将 `globalDefault` 字段设置为 `true`，则没有指定优先级类的 Pod 会应用此优先级类。

### 为 Pod 应用 PriorityClass

要为 Pod 应用优先级类，请使用 `priorityClassName` 字段。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: high-priority-pod
spec:
  priorityClassName: high-priority
  containers:
  - name: container
    image: nginx
```

### 抢占

抢占是移除低优先级 Pod，以便调度高优先级 Pod 的过程。当调度器找不到可用于调度高优先级 Pod 的节点时，会抢占低优先级 Pod，以确保获得所需资源。

抢占流程：
1. 调度器找不到可用于调度高优先级 Pod 的节点
2. 调度器选择一个节点，通过抢占移除低优先级 Pod
3. 通过 API 请求删除选定的低优先级 Pod；kubelet/运行时负责终止 Pod
4. Pod 优雅终止后，将高优先级 Pod 调度到该节点上

### 抢占注意事项

使用抢占时需要考虑以下事项：

1. **优雅终止期限**：被抢占的 Pod 会按照 `terminationGracePeriodSeconds` 中指定的时长执行优雅终止流程
2. **PodDisruptionBudget**：调度器会尽量避免违反 PDB，但如果找不到能够避免违反 PDB 的合适受害 Pod，抢占仍可能违反 PDB
3. **系统优先级类**：Kubernetes 为系统组件提供优先级类
   - `system-cluster-critical`：对集群运行至关重要的 Pod
   - `system-node-critical`：对节点运行至关重要的 Pod

## Pod 驱逐

Pod 驱逐会终止一个 Pod；其工作负载控制器可能会创建替代 Pod，再由调度器单独放置它。驱逐可能由多种原因触发。

![图示将 Pod 驱逐分为三个来源：controller manager 驱逐来自 NotReady 或 Unreachable 节点的 Pod；kubelet 在资源不足或硬件问题时驱逐 Pod，并监控 memory、nodefs、imagefs 和 pid 驱逐信号；用户则会为维护排空节点。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-6.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-6.html)

### 驱逐类型

1. **kube-controller-manager 执行的驱逐**：
   - taint-eviction-controller 处理 NoExecute 污点。Pod 通常会获得 300 秒的 not-ready/unreachable 容忍时间；驱逐会遵循其容忍度设置
   - 当节点处于 Unreachable 状态时

2. **kubelet 执行的驱逐**：
   - 节点资源不足（内存、磁盘等）
   - 硬件故障可能导致节点不可用；但它们并不是通用的 kubelet 压力驱逐信号

3. **用户执行的驱逐**：
   - 执行 `kubectl drain` 命令
   - 节点维护任务

### kubelet 驱逐信号

kubelet 会监控以下驱逐信号：

1. **memory.available**：可用内存
2. **nodefs.available**：节点文件系统的可用空间
3. **nodefs.inodesFree**：节点文件系统的可用 inode 数
4. **imagefs.available**：镜像文件系统的可用空间
5. **imagefs.inodesFree**：镜像文件系统的可用 inode 数
6. **pid.available**：可用进程 ID 数

可以为每个信号设置软阈值和硬阈值：

- **软阈值**：超过阈值后，在 `grace-period` 结束时驱逐 Pod
- **硬阈值**：超过阈值后立即驱逐 Pod

```yaml
# kubelet configuration example
evictionHard:
  memory.available: "100Mi"
  nodefs.available: "10%"
  nodefs.inodesFree: "5%"
  imagefs.available: "15%"
  imagefs.inodesFree: "5%"
evictionSoft:
  memory.available: "200Mi"
  nodefs.available: "15%"
evictionSoftGracePeriod:
  memory.available: "1m"
  nodefs.available: "2m"
evictionMaxPodGracePeriod: 30
evictionPressureTransitionPeriod: "30s"
```

### 驱逐优先级

kubelet 会依次根据用量是否超过请求值、Pod 优先级以及用量相对于请求值的比例对候选 Pod 排序。它不会简单地先驱逐所有 BestEffort Pod，再驱逐所有 Burstable Pod，最后驱逐所有 Guaranteed Pod。磁盘/PID 压力有不同的记账约束；QoS 并不是通用的驱逐顺序。

## Pod 中断预算（PDB）

Pod 中断预算（PDB）是在自愿中断期间维持应用程序可用性的一种方式。PDB 会限制能够同时中断的 Pod 数量。

![图示展示 PodDisruptionBudget 的 minAvailable、maxUnavailable 和 selector 设置如何控制自愿中断（例如节点排空），允许或拒绝驱逐；并通过一个 Deployment 示例说明等效的 minAvailable 和 maxUnavailable 设置会产生相同效果。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-7.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-7.html)

### PDB 定义

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: frontend-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: frontend
```

或者

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: frontend-pdb
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: frontend
```

在上面的示例中：
- `minAvailable`：必须始终保持可用的 Pod 最小数量
- `maxUnavailable`：同一时间允许不可用的 Pod 最大数量
- `selector`：用于选择受此 PDB 约束的 Pod 的标签选择器

### PDB 的运行方式

1. 发生节点排空等自愿中断时，Kubernetes 会检查 PDB
2. 如果满足 PDB 条件，则继续驱逐 Pod
3. 如果不满足 PDB 条件，则拒绝驱逐 Pod

PDB 会限制通过 Eviction API 发出的请求，例如常规的 drain/Descheduler 操作。直接删除 Pod、控制器滚动更新和节点压力驱逐都不会经过此限制。`minAvailable: 2` 和 `maxUnavailable: 1` 只有在工作负载期望副本数为三个时才等效；两者都不会创建替代容量。

### PDB 最佳实践

1. **为所有关键工作负载设置 PDB**：为所有需要高可用性的工作负载设置 PDB
2. **选择适当的值**：根据工作负载特征选择适当的 `minAvailable` 或 `maxUnavailable` 值
3. **考虑副本数量**：`minAvailable` 可以等于副本数，以阻止自愿驱逐，但维护工作可能因此停滞；应有意配置允许中断的数量
4. **定期测试**：通过节点排空等操作测试 PDB 的运行情况

## 节点压力驱逐

节点压力驱逐是指因节点资源不足而驱逐 Pod 的机制。

### 节点状态

kubelet 会报告以下节点状态：

1. **MemoryPressure**：节点内存不足
2. **DiskPressure**：节点磁盘空间不足
3. **PIDPressure**：节点可用进程 ID 不足

发生这些情况时，kubelet 会驱逐 Pod 以确保获得所需资源。

### 驱逐策略配置

可以在 kubelet 配置中设置驱逐策略：

```yaml
# kubelet configuration example
evictionHard:
  memory.available: "100Mi"
  nodefs.available: "10%"
  nodefs.inodesFree: "5%"
  imagefs.available: "15%"
  imagefs.inodesFree: "5%"
evictionSoft:
  memory.available: "200Mi"
  nodefs.available: "15%"
evictionSoftGracePeriod:
  memory.available: "1m"
  nodefs.available: "2m"
evictionMinimumReclaim:
  memory.available: "50Mi"
  nodefs.available: "5%"
evictionMaxPodGracePeriod: 30
evictionPressureTransitionPeriod: "30s"
```

在上面的示例中：
- `evictionMinimumReclaim`：驱逐后必须回收的最少资源量
- `evictionPressureTransitionPeriod`：压力状态转换之间的等待时间

## TopologySpreadConstraints

TopologySpreadConstraints 可以精细控制 Pod 在可用区、节点或区域等拓扑域之间的分布方式。与 Pod 反亲和性相比，此功能为实现高可用性和高效资源利用提供了更大的灵活性。

![图示展示 TopologySpreadConstraints 如何通过 maxSkew、topologyKey、whenUnsatisfiable 和常用的 labelSelector 控制 Pod 在可用区之间的分布；说明 whenUnsatisfiable 的 DoNotSchedule 和 ScheduleAnyway 选项；并展示 EKS 示例：maxSkew=1 的新 Pod 会被放置到 Pod 数量最少的 ap-northeast-2b 可用区。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-8.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-8.html)

### 关键字段

| 字段 | 说明 | 必填 |
|-------|-------------|----------|
| **maxSkew** | 对于 DoNotSchedule，表示目标域与全局最小值之间允许的差值；ScheduleAnyway 会将偏斜值作为偏好 | 是 |
| **topologyKey** | 用于定义拓扑域的节点标签键 | 是 |
| **whenUnsatisfiable** | 无法满足约束时采取的操作：`DoNotSchedule` 或 `ScheduleAnyway` | 是 |
| **labelSelector** | 选择要计数的 Pod；通常应指定此字段及匹配的 Pod 标签 | 否（null 不匹配任何 Pod） |
| **minDomains** | 用于计算偏斜值的最少符合条件域数量（自 v1.30 起稳定） | 否 |
| **matchLabelKeys** | 用于计算分布情况的 Pod 标签键（1.27+） | 否 |

### whenUnsatisfiable 选项

- **DoNotSchedule**：如果无法满足约束，调度器不会调度该 Pod（硬性约束）
- **ScheduleAnyway**：调度器仍会调度该 Pod，并优先选择能够减少偏斜值的节点（软性约束）

### EKS 可用区分布示例

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-app
spec:
  replicas: 6
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: web
      - maxSkew: 1
        topologyKey: kubernetes.io/hostname
        whenUnsatisfiable: ScheduleAnyway
        labelSelector:
          matchLabels:
            app: web
      containers:
      - name: web
        image: nginx:1.30.6
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
```

此配置可确保：
1. Pod 在各可用区之间均匀分布（硬性约束）
2. Pod 优先分布在每个可用区内的不同节点上（软性约束）

### minDomains 和 matchLabelKeys

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: app-with-min-domains
spec:
  replicas: 4
  selector:
    matchLabels:
      app: distributed-app
  template:
    metadata:
      labels:
        app: distributed-app
        version: v1
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: distributed-app
        minDomains: 3
        matchLabelKeys:
        - version
      containers:
      - name: app
        image: myapp:v1
```

- **minDomains**：如果符合条件的域少于 3 个，全局最小值将变为零。在 maxSkew 为 1 时，每个符合条件的域仍可调度一个匹配的 Pod；后续 Pod 则可能保持 Pending。它不会立即阻止所有 Pod。
- **matchLabelKeys**：自动使用 Pod 的 `version` 标签值作为选择器条件，从而无需修改选择器即可实现按修订版本分布。

### 相比 Pod Anti-Affinity 的优势

| 方面 | TopologySpreadConstraints | Pod Anti-Affinity |
|--------|---------------------------|-------------------|
| **灵活性** | 允许控制偏斜值（maxSkew > 1） | 二选一：位于相同或不同域 |
| **软性约束** | 使用 `ScheduleAnyway` 尽力满足 | 使用 `preferredDuringScheduling`，但控制能力较弱 |
| **多层级** | 支持使用不同 topologyKeys 的多个约束 | 需要复杂的嵌套规则 |
| **性能** | 大规模场景下调度器性能更好 | Pod 数量较多时可能降低调度速度 |
| **使用场景** | 在容许一定偏差的情况下实现均匀分布 | 严格隔离 |

## Pod 删除成本

Pod 删除成本是 ReplicaSet 控制器在缩容时采用的尽力而为型偏好。HPA 会更改期望副本数，但不会选择具体要删除的 Pod。此注解不会保护 Jobs/StatefulSets，不会阻止驱逐，也不保证删除顺序。

### 工作原理

当控制器（例如 HPA 或手动缩容）需要减少副本数时，会考虑以下因素：
1. 优先删除删除成本较低的 Pod
2. 默认删除成本为 0
3. 有效范围：-2147483648 到 2147483647

### 基本示例

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: worker-pod
  annotations:
    controller.kubernetes.io/pod-deletion-cost: "100"
spec:
  containers:
  - name: worker
    image: worker:latest
```

### 控制 HPA 缩容优先级

使用删除成本，在 HPA 缩容期间保护重要 Pod：

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-service
spec:
  replicas: 5
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
      # Lower cost pods are deleted first during scale-down
      annotations:
        controller.kubernetes.io/pod-deletion-cost: "0"
    spec:
      containers:
      - name: web
        image: nginx:1.30.6
```

### 保护缓存的模式

如果要使用基于 CPU 利用率的 HPA 扩缩缓存，应为其设置明确的 CPU 请求值。以下示例用于演示调度，并非完整的 Redis 生产环境配置：

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cache-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: cache
  template:
    metadata:
      labels:
        app: cache
    spec:
      automountServiceAccountToken: false
      containers:
      - name: cache
        image: redis:7
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
```

测量实际缓存热度后，经过授权的运维人员/控制器可以在缩容前，对选定的、由 ReplicaSet 管理的 Pod 添加一次注解：

```bash
kubectl -n default annotate pod "$CACHE_POD" \
  controller.kubernetes.io/pod-deletion-cost="1000" --overwrite
```

将 `CACHE_POD` 设置为实际的缓存 Pod。频繁写入注解会增加 API 负载。自定义更新程序需要 Redis 和 Kubernetes 客户端工具，以及范围严格受限的 Pod patch 权限；仅凭经过的时间并不能证明缓存处于热状态。此示例不会安装任何更新程序。

### 实际使用场景

1. **由 ReplicaSet 管理的有状态缓存**：优先保留热缓存副本
2. **领导者选举**：让 leader Pod 运行更长时间
3. **连接排空**：为长时间运行的连接留出处理时间
4. **缓存预热**：保留具有热缓存的 Pod
5. **限制**：Job 和 StatefulSet 控制器不会使用此偏好

## Descheduler

Descheduler 是一个 Kubernetes 组件，它会从节点驱逐 Pod，以便调度器将它们重新调度到更合适的节点上。与只负责放置新 Pod 的调度器不同，Descheduler 有助于长期维持最佳 Pod 放置状态。

![图示展示当新增或移除节点、或 Pod 发生变化，导致集群均衡分布被打破时，Descheduler 如何通过驱逐正在运行的 Pod 来恢复平衡，再由调度器重新放置这些 Pod；同时列出六种具有代表性的 Descheduler 策略，例如 RemoveDuplicates、LowNodeUtilization 和 PodLifeTime。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-9.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-9.html)

### 为什么需要重新调度

1. **集群变化**：添加新节点、节点标签发生变化
2. **Pod 漂移**：初始放置状态会随时间推移变得不理想
3. **亲和性违规**：集群变化后规则被违反
4. **资源不平衡**：某些节点过度利用，另一些节点利用不足
5. **故障 Pod**：Pod 陷入重启循环

### 主要策略

| 策略 | 说明 | 使用场景 |
|----------|-------------|----------|
| **RemoveDuplicates** | 从同一节点移除重复的 Pod | 确保节点故障后的 HA |
| **LowNodeUtilization** | 将 Pod 从过度利用的节点迁移到利用不足的节点 | 平衡集群资源 |
| **RemovePodsHavingTooManyRestarts** | 驱逐重启次数过多的 Pod | 清理有问题的 Pod |
| **PodLifeTime** | 驱逐运行时间超过指定时长的 Pod | 强制重新调度 |
| **RemovePodsViolatingInterPodAntiAffinity** | 驱逐违反反亲和性规则的 Pod | 恢复亲和性规则合规状态 |
| **RemovePodsViolatingNodeAffinity** | 驱逐违反节点亲和性规则的 Pod | 恢复亲和性规则合规状态 |
| **RemovePodsViolatingTopologySpreadConstraint** | 驱逐违反分布约束的 Pod | 恢复均匀分布 |

### Helm 安装

Descheduler v0.37.0 是经过验证的示例版本，目标 Kubernetes 版本为 v1.37，并覆盖其测试窗口中的前两个次要版本。在将其应用于其他版本之前，请检查兼容性矩阵。将审核过的 Helm values 保存到 `descheduler-values.yaml`，其中应包含 `schedule` 和 `deschedulerPolicy.profiles`（即下方所示的策略配置）；旧版 `strategies.*.enabled` 配置值无法配置此 API。

```bash
helm repo add descheduler https://kubernetes-sigs.github.io/descheduler/
helm upgrade --install descheduler descheduler/descheduler \
  --version 0.37.0 --namespace kube-system \
  --values descheduler-values.yaml
```

### DeschedulerPolicy 配置

```yaml
apiVersion: descheduler/v1alpha2
kind: DeschedulerPolicy
profiles:
- name: default
  pluginConfig:
  - name: DefaultEvictor
    args:
      nodeFit: true
  - name: RemoveDuplicates
    args:
      excludeOwnerKinds: [StatefulSet]
  - name: LowNodeUtilization
    args:
      thresholds:
        cpu: 20
        memory: 20
        pods: 20
      targetThresholds:
        cpu: 50
        memory: 50
        pods: 50
  - name: RemovePodsHavingTooManyRestarts
    args:
      podRestartThreshold: 100
      includingInitContainers: true
  - name: PodLifeTime
    args:
      maxPodLifeTimeSeconds: 86400
      labelSelector:
        matchLabels:
          app.kubernetes.io/lifecycle: ephemeral
  - name: RemovePodsViolatingNodeAffinity
    args:
      nodeAffinityType: [requiredDuringSchedulingIgnoredDuringExecution]
  - name: RemovePodsViolatingTopologySpreadConstraint
    args:
      constraints: [DoNotSchedule]
  plugins:
    balance:
      enabled:
      - RemoveDuplicates
      - LowNodeUtilization
      - RemovePodsViolatingTopologySpreadConstraint
    deschedule:
      enabled:
      - RemovePodsHavingTooManyRestarts
      - PodLifeTime
      - RemovePodsViolatingNodeAffinity
```

### 遵守 PDB

Descheduler 会遵守 Pod 中断预算（PDB）。如果驱逐某个 Pod 会违反 PDB，Descheduler 就不会驱逐该 Pod：

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: web
```

设置此 PDB 后，Descheduler 会确保在重新调度操作期间至少有 2 个带有 `app: web` 标签的 Pod 保持可用。

上面的策略是 Descheduler 配置文件，并不是可供 kubectl apply 使用的 API 对象。它使用 Balance 插件重新分配组内 Pod，使用 Deschedule 插件逐个 Pod 做出决策。LowNodeUtilization 通常依据资源请求而非实时 CPU 使用量进行评估；而且驱逐并不能保证替代 Pod 会落在其他节点上。启用定期驱逐之前，请检查防护措施并在 dry-run 模式下进行测试。

### Descheduler CronJob 示例

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: descheduler
  namespace: kube-system
spec:
  schedule: "*/30 * * * *"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          serviceAccountName: descheduler
          containers:
          - name: descheduler
            image: registry.k8s.io/descheduler/descheduler:v0.37.0
            args:
            - --policy-config-file=/policy/policy.yaml
            - --v=3
            volumeMounts:
            - name: policy
              mountPath: /policy
          volumes:
          - name: policy
            configMap:
              name: descheduler-policy
          restartPolicy: OnFailure
```

独立的 CronJob 是 Helm 的替代方案，而不是额外的安装方式。它需要 `descheduler` ServiceAccount/RBAC，以及一个包含 `policy.yaml` 键的 `descheduler-policy` ConfigMap；请使用官方 Chart/清单来提供这些前置条件。

> **深入了解**：有关自定义调度器的详细信息，请参阅：
> - [自定义调度器第 1 部分：基本概念](../scheduling/01-custom-scheduler-part1.md)
> - [自定义调度器第 2 部分：实现](../scheduling/02-custom-scheduler-part2.md)
> - [自定义调度器第 3 部分：高级功能](../scheduling/03-custom-scheduler-part3.md)

## Amazon EKS 中的调度优化

在 Amazon EKS 中，你可以利用 Kubernetes 调度功能优化工作负载。

![图示展示 EKS 中四种调度优化方式——节点组与实例类型选择、可用区分布、Karpenter 自动扩缩，以及资源请求和限制调优——每种方式都连接到负责实现它的机制或自动化工具：Cluster Autoscaler、多可用区 Deployment、Karpenter NodePool 和 Vertical Pod Autoscaler。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-11.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-11.html)

### 节点组和实例类型

在 EKS 中，你可以利用各种节点组和实例类型，为工作负载提供适当的资源：

1. **多种实例类型**：计算优化型、内存优化型、存储优化型等
2. **Spot 实例**：用于经济高效的工作负载
3. **GPU 实例**：用于 AI/ML 工作负载

你可以使用节点标签和污点，将特定工作负载放置到特定节点组上：

针对现有集群使用经过审核的 eksctl 配置，并确保 Region、受支持的 GPU 实例/AMI 以及所需的 IAM 权限均匹配：

```yaml
# gpu-nodegroup.yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: my-cluster
  region: us-west-2
managedNodeGroups:
- name: gpu-nodes
  instanceType: p3.2xlarge
  desiredCapacity: 1
  privateNetworking: true
  labels:
    workload-type: gpu
  taints:
  - key: gpu
    value: "true"
    effect: NoSchedule
```

```bash
eksctl create nodegroup --config-file=gpu-nodegroup.yaml
```

### 可用区分布

在 EKS 中，你可以使用 Pod 反亲和性和拓扑分布约束，将工作负载分布到多个可用区：

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-server
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: web
      containers:
      - name: web
        image: nginx
```

在上面的示例中，`topologySpreadConstraints` 会将 Pod 均匀分布到多个可用区。

### 使用 Karpenter 自动扩缩

在 Amazon EKS 中，你可以使用 Karpenter 自动预置适合工作负载的节点：

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  template:
    spec:
      requirements:
        - key: karpenter.sh/capacity-type
          operator: In
          values: ["spot", "on-demand"]
        - key: kubernetes.io/arch
          operator: In
          values: ["amd64", "arm64"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default-class
  limits:
    cpu: 1000
    memory: 1000Gi
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default-class
spec:
  role: KarpenterNodeRole-my-cluster
  amiSelectorTerms:
    - alias: al2023@latest
  subnetSelectorTerms:
    - tags:
        karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
    - tags:
        karpenter.sh/discovery: my-cluster
```

Karpenter 会根据 Pod 的资源需求选择最优实例类型，以优化成本。

### 优化资源请求和限制

在 EKS 中优化工作负载的资源请求和限制非常重要：

1. **Vertical Pod Autoscaler（VPA）**：根据工作负载的实际资源使用情况优化资源请求
2. **Goldilocks**：展示 VPA 建议，以支持资源请求优化
3. **Resource Quotas**：限制每个命名空间的资源使用量

```yaml
# VPA example
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: frontend-vpa
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: frontend
  updatePolicy:
    updateMode: "Recreate"
```

## 调度最佳实践

在 Kubernetes 和 EKS 中优化调度的最佳实践：

1. **设置适当的资源请求和限制**：
   - 根据工作负载的实际资源使用情况设置资源请求
   - 为重要工作负载设置适当的资源限制
   - 使用 VPA 自动优化资源请求

2. **工作负载分布**：
   - 使用 Pod 反亲和性，将重要工作负载分布到多个节点上
   - 使用拓扑分布约束，将工作负载分布到多个可用区
   - 使用节点亲和性，将特定工作负载放置到特定节点上

3. **节点资源优化**：
   - 使用多种实例类型，为工作负载提供适当的资源
   - 使用 Spot 实例优化成本
   - 使用 Karpenter 自动预置适合工作负载的节点

4. **PDB 配置**：
   - 为重要工作负载设置 PDB
   - 根据工作负载特征选择适当的 `minAvailable` 或 `maxUnavailable` 值
   - 定期测试 PDB 的运行情况

5. **优先级与抢占配置**：
   - 为重要工作负载设置高优先级类
   - 为系统组件使用 `system-cluster-critical` 或 `system-node-critical` 优先级类
   - 理解并测试抢占的影响

6. **节点污点和容忍度**：
   - 为专用工作负载设置专用节点
   - 为处于维护状态的节点添加污点
   - 设置适当的容忍度

## 结论

Kubernetes 调度、抢占和驱逐机制在高效管理集群资源和维持工作负载可用性方面发挥着重要作用。了解并利用这些功能，可以帮助你优化 Amazon EKS 集群中的工作负载，并确保其可靠运行。

调度优化是一项持续进行的工作，应根据工作负载特征和集群状态不断调整。使用监控工具跟踪集群资源使用情况，并根据需要调整调度策略非常重要。

## 测验

要检验你在本章学到的内容，请尝试[调度、抢占与驱逐测验](../quizzes/core/08-scheduling-preemption-eviction-quiz.md)。
