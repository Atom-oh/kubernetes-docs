# 理解扩缩容行为

> **支持的版本**：EKS Auto Mode GA；示例基线为 EKS 1.36
> **最后更新**：2026 年 10 月 12 日

本章将资源配置、合并、漂移和到期分别讨论。请使用[入门指南](./01-getting-started.md)中经过审查的账户和上下文。清单假定已配置 `default` NodeClass，并使用按需容量来聚焦生命周期行为。这里的限制仅供说明，即使设置了这些限制，成本仍可能相当高。

本次审计未运行任何集群、工作负载或延迟基准测试。我们在本地检查了配置和诊断转换；在生产环境使用之前，请先在受控环境中验证准入、IAM、调度和中断行为。

在 AWS 上单独进行的第一手测试（不属于本次审计）：参见[在匹配的 EKS Auto Mode 和 Karpenter 1.15 集群上测量扩容、合并（仅限 Auto Mode 上的 Balanced）和漂移](https://blog.atomai.click/eks-automode-karpenter/)（韩语）。

## 从无法调度的 Pod 到获得容量

Auto Mode 会观察调度器无法放置到现有容量上的 Pod。要成功配置资源，必须存在适用的 NodePool/NodeClass、兼容的约束、可用配额和 EC2 容量。请求、亲和性、污点、拓扑、卷放置和架构都很重要。增加副本数由 HPA/KEDA 或其他应用控制器负责；节点自动化并不是根据应用 CPU 利用率自动扩缩容的机制。

单凭 `Pending` 并不能证明节点容量不足。Pod 可能已经分配到某个节点，只是在等待镜像或初始化。该图展示了一条成功获得容量的路径，并省略了失败分支；选择到兼容的实例并不代表实现了全局最优，也不保证就绪时间。`Running` 也不代表应用已就绪。

![Pod 无法在新容量上调度时的一条概念性成功配置路径；前提是 NodePool 兼容且有可用容量。](../.gitbook/assets/en-eks-auto-mode-03-scaling-behavior-0.png)

[查看交互式图示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-auto-mode-03-scaling-behavior-0.html)

### 历史教学估算

先前的指南发布了以下数字，但没有提供原始观测数据或可复现的基准测试。这里保留这些数字，作为**未经验证的历史估算**，而非使用 EKS 1.36 测得的时间，也非 AWS SLO。各阶段的定义可能重叠；不要将它们相加并当作一条实测轨迹。

| 先前示意图中的阶段 | 发布的时长 |
|---------------------------------|--------------------|
| 检测到 Pending | 1–5 秒 |
| 选择实例 | 1–3 秒 |
| 启动 EC2 | 10–30 秒 |
| AMI 启动 | 20–40 秒 |
| kubelet 注册 | 5–10 秒 |
| 调度 Pod | 1–5 秒 |
| 声称的总时长 | 40–90 秒 |

## 合并：资格条件，而非计时器保证

合并会寻找既能节省成本又不影响调度的移除或替换方案。不要将其视为由实测 CPU 或内存利用率阈值决定的过程：资源请求和放置约束都很重要。PDB、中断预算、注解、替换容量和排空进度都可能阻止或延迟操作。

`consolidateAfter` 是稳定性/资格等待时间。Pod 增加或移除都会重置计时器。设置为 30 秒并不保证 30 秒后删除节点，也不限制替换节点的就绪时间。

### WhenEmpty

此策略会考虑符合条件的空节点。在 `kubectl get pods` 中，“空”不一定意味着 Pod 数量为零：只有 DaemonSet 的节点也可能符合条件。此策略对合并较为保守，但不会禁用漂移、到期或 Spot 中断等其他中断原因。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: when-empty-example
spec:
  template:
    spec:
      requirements:
      - key: eks.amazonaws.com/instance-category
        operator: In
        values:
        - m
        - c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
    budgets:
    - nodes: 10%
  limits:
    cpu: '100'
    memory: 400Gi
```

### WhenEmptyOrUnderutilized

此策略允许合并非空节点，前提是其工作负载可以在相关约束下以更低成本重新打包。它可能利用现有的剩余容量删除节点，也可能用成本更低的容量替换节点；并非总是需要新节点。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: when-underutilized-example
spec:
  template:
    spec:
      requirements:
      - key: eks.amazonaws.com/instance-category
        operator: In
        values:
        - m
        - c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 1m
    budgets:
    - nodes: 10%
  limits:
    cpu: '100'
    memory: 400Gi
```

### Balanced

在 EKS 1.37 上，新建的自定义 NodePool 如果未指定合并策略，默认使用 `Balanced`。内置的 `general-purpose` 和 `system` 池也使用 `Balanced`，且无法更改其策略。如果希望采用其他行为，请为自定义池显式设置策略。`Balanced` 会在考虑节省成本的同时权衡中断成本，因此可能跳过 `WhenEmptyOrUnderutilized` 会执行的边际操作；它并不保证不会发生中断。本章的示例都显式设置了策略。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: balanced-example
spec:
  template:
    spec:
      requirements:
      - key: eks.amazonaws.com/instance-category
        operator: In
        values:
        - m
        - c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
  disruption:
    consolidationPolicy: Balanced
    consolidateAfter: 1m
    budgets:
    - nodes: 10%
  limits:
    cpu: '100'
    memory: 400Gi
```

### 解读打包示意图

![将工作负载从三个容量相同的节点合并到一个节点的示意图；百分比不是测量值，也不是利用率阈值。](../.gitbook/assets/en-eks-auto-mode-03-scaling-behavior-1.png)

[查看交互式图示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-auto-mode-03-scaling-behavior-1.html)

图中的 CPU 值 20/15/10% 和内存值 30/25/20%，在容量相同的节点上分别合计为 45% 和 75%。这些数值仅用于说明如何打包，并非通用合并阈值的实测输入。实际放置还必须满足请求、拓扑、存储和可用性要求。Pod 会由工作负载控制器逐出并重新创建，不会进行实时迁移。

## 漂移检测与替换

漂移是指 NodeClaim 不再匹配相关的期望配置或解析后的配置。请检查其 `Drifted` 条件；旧的 `karpenter.sh/drift-hash` 节点注解查询并不是有效的公开漂移状态检查方式。下方将缺失条件报告为 `NotReported`，而不会擅自将其判定为确定的 false。

```bash
kubectl --context "$CLUSTER_NAME" --request-timeout=15s get nodeclaims -o json |
  jq '[.items[] | {
    claim: .metadata.name,
    node: .status.nodeName,
    pool: .metadata.labels["karpenter.sh/nodepool"],
    drift: ((.status.conditions // [] | map(select(.type == "Drifted") |
              {status, reason, lastTransitionTime, observedGeneration}) | first)
            // {status: "NotReported"})
  }]'
```

| 变更 | 解读 |
|--------|----------------|
| 要求排除了当前实例 | 可能导致漂移 |
| 放宽要求但仍允许该实例 | 不一定导致漂移 |
| 相关 NodeClass 设置或解析出的子网/安全组选择发生变化 | 可能导致漂移；请检查实际条件 |
| AWS 选择了新的托管 Auto Mode AMI | 可能导致替换；用户不能选择 `amiFamily` |
| 已引用的安全组中的规则发生编辑 | 不等同于选择了不同的安全组；不要假定这总会导致节点漂移 |
| NodePool 权重、限制或中断行为 | 本身不会造成节点模板漂移；但可能改变允许执行哪些操作 |
| `expireAfter` 或 `terminationGracePeriod` 发生变化 | 现有 NodeClaim 字段不会被改写；替换节点会使用新值 |

典型的优雅处理路径会检查预算和调度可行性，阻止新 Pod 放置到选定节点上，**在需要时**准备替换容量，然后逐出/排空并终止旧节点。替换容量可能与旧容量同时存在并产生费用。并行度受预算约束；替换不一定按顺序进行。不得将强制中断/到期路径描述为总会先等待健康的替换节点就绪。

## 到期与终止宽限期

AWS 说明 Auto Mode 节点的最长生命周期为 21 天。默认到期时间为 336 小时；如果自定义 NodePool 中未指定 `terminationGracePeriod`，Auto Mode 会在 NodeClaim 上将其默认设为 24 小时。不要将上游通用的 720 小时默认值当作 Auto Mode 建议。

以下配置会在 168 小时后请求到期，并显式设置宽限期。到期会启动排空流程；它不保证七天后恰好有健康的替换节点就绪。节点也可能因其他原因更早发生中断。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: with-expiration
spec:
  template:
    spec:
      requirements:
      - key: eks.amazonaws.com/instance-category
        operator: In
        values:
        - m
        - c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
      expireAfter: 168h
      terminationGracePeriod: 24h
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 1m
    budgets:
    - nodes: 10%
  limits:
    cpu: '100'
    memory: 400Gi
```

| 先前指南中讨论的策略值 | 当前解读 |
|---------------------------------------------|------------------------|
| 24–72 小时 | 可选的短生命周期策略，会带来更多变动；这并不能证明每个周期都会有新补丁 |
| 168 小时 | 上述七天示例；请评估可用性和替换开销 |
| 336 小时 | 文档所述的 Auto Mode 默认到期时间 |
| 720 小时 / 30 天 | 超出 Auto Mode 文档所述的 21 天最长生命周期；不要将其视为节点可复用时间的保证 |

NodePool 中断预算会对优雅处理方式进行速率限制；它们并不能普遍防止到期、中断或修复。PDB 和 `do-not-disrupt` 会影响排空/中断决策，但不能保证节点无限期保留。达到配置的终止宽限期后，剩余 Pod 可能会被强制移除。制定策略时，应考虑有状态工作负载、存储分离、应用宽限期和故障场景。

## 诊断延迟时不要捏造基准测试

以下命令仅捕获选定的元数据和状态，并非完整的 Pod 规格。请妥善保护这些证据。快照中条件的最后转换时间可能对应较晚的一次转换或状态抖动，而不是启动过程中的第一个里程碑。

```bash
umask 077
: "${WORK_DIR:?Use the private evidence directory from the getting-started guide}"
kubectl --context "$CLUSTER_NAME" --request-timeout=15s get nodeclaims -o json |
  jq '[.items[] | {
    claim: .metadata.name, uid: .metadata.uid,
    node: .status.nodeName, createdAt: .metadata.creationTimestamp,
    pool: .metadata.labels["karpenter.sh/nodepool"],
    expireAfter: .spec.expireAfter,
    terminationGracePeriod: .spec.terminationGracePeriod,
    conditions: [.status.conditions[]? |
      select(.type == "Launched" or .type == "Registered" or .type == "Initialized" or .type == "Ready") |
      {type, status, reason, lastTransitionTime}]
  }]' > "$WORK_DIR/nodeclaims-summary.json"
```

```bash
: "${WORKLOAD_NAMESPACE:?Set the controlled test namespace}"
: "${POD_NAME:?Set the controlled test Pod name}"
kubectl --context "$CLUSTER_NAME" --request-timeout=15s -n "$WORKLOAD_NAMESPACE" \
  get pod "$POD_NAME" -o json |
  jq '{name: .metadata.name, uid: .metadata.uid,
       createdAt: .metadata.creationTimestamp, node: .spec.nodeName, phase: .status.phase,
       conditions: [.status.conditions[]? |
         select(.type == "PodScheduled" or .type == "Ready") |
         {type, status, reason, lastTransitionTime}]}' > "$WORK_DIR/pod-summary.json"
```

如需进行实际基准测试，请在创建工作负载时开始受控观测，关联对象 UID 与 NodeClaim/节点分配，并分别记录首次调度、节点就绪和应用就绪时间。纳入失败尝试/超时情况，以及环境、镜像和工作负载配置。仅凭快照数据和保留的 Kubernetes 事件，无法得出完整的延迟分布。

### 支持的存储调优

Auto Mode 会选择其 Bottlerocket 变体。不要设置 `amiFamily` 或 `blockDeviceMappings` 来追求声称的启动时间改善。以下是有效的存储模板，使用 `ephemeralStorage`；请将配置规格和选择器替换为经过审查的资源，并在目标池中引用此 NodeClass。

```yaml
apiVersion: eks.amazonaws.com/v1
kind: NodeClass
metadata:
  name: image-storage-example
spec:
  instanceProfile: eks-node-instance-profile
  subnetSelectorTerms:
  - tags:
      Name: private-subnet
  securityGroupSelectorTerms:
  - tags:
      Name: eks-cluster-sg
  advancedNetworking:
    associatePublicIPAddress: false
  ephemeralStorage:
    size: 50Gi
    iops: 3000
    throughput: 125
```

在更改设置之前，请先分析实际的镜像传输、解包、CPU、网络和存储瓶颈。先前“Bottlerocket 可节省 10–20 秒”“较小的 EBS 可节省 5–10 秒”以及“更高的 IOPS 可节省 5–10 秒”等说法都没有经过验证的测量数据，并非当前调优保证。容量更小反而可能造成镜像/临时存储压力。

扩大兼容的实例/AZ 选择范围可以改善容量选择，但必须遵守工作负载和卷约束。占位 Pod 可以预留容量，但会产生闲置成本；它们不能保证近乎即时的镜像拉取或应用就绪。

## 观察正确的信号

请明确检查被报告为无法调度的 Pod，而不是把每个 Pending Pod 都视作容量请求：

```bash
kubectl --context "$CLUSTER_NAME" --request-timeout=15s \
  get pods -A --field-selector=status.phase=Pending -o json |
  jq '[.items[] | select(any(.status.conditions[]?;
    .type == "PodScheduled" and .status == "False" and .reason == "Unschedulable")) |
    {namespace: .metadata.namespace, name: .metadata.name, uid: .metadata.uid,
     createdAt: .metadata.creationTimestamp}]'
```

事件可以解释决策，但可能会被聚合、重复或过期。此查询使用显式的 `events.k8s.io` 资源，并选择状态标识符，而不是倾倒工作负载数据：

```bash
kubectl --context "$CLUSTER_NAME" --request-timeout=15s \
  get events.events.k8s.io -A -o json |
  jq '[.items[] |
    select(.regarding.kind == "NodeClaim" or .regarding.kind == "Node" or .regarding.kind == "Pod") |
    {time: (.eventTime // .deprecatedLastTimestamp // .metadata.creationTimestamp),
     reason, regarding: {kind: .regarding.kind, name: .regarding.name, uid: .regarding.uid},
     count: (.series.count // .deprecatedCount // 1)}] | sort_by(.time)'
```

| 信号 | 证据与告警设计注意事项 |
|--------|----------------------------------------|
| 持续存在的无法调度 Pod | Kubernetes 条件以及已配置的采集器；先前“超过 10 个且持续 5 分钟”的阈值仅为示例 |
| NodeClaim 创建/失败率 | 持久化事件/日志或检测工具；当前对象快照不包括已删除的尝试 |
| 配置资源/应用延迟 | 包含失败情况的关联观测；先前 p99 >120 秒的阈值并非 AWS SLO |
| 池资源接近限制 | NodePool 状态、配额和容量检查；区分请求/预留资源与实际利用率 |

不要假定先前的 `karpenter_*` 表名是 Auto Mode 内置的 CloudWatch 指标。自行管理的 Karpenter Prometheus 指标、EKS 控制平面指标和你自己的采集器属于不同接口；请根据实际配置的发布方选择指标名称和维度。

### AWS 托管组件日志

Auto Mode 通过 CloudWatch Vended Logs 传送机制公开托管组件日志。此配置与常规 EKS 控制平面日志记录分开：

- `AUTO_MODE_COMPUTE_LOGS`，用于托管 Karpenter 决策
- `AUTO_MODE_BLOCK_STORAGE_LOGS`
- `AUTO_MODE_LOAD_BALANCING_LOGS`
- `AUTO_MODE_IPAM_LOGS`

文档所述的设置流程使用 delivery source、delivery destination 和 delivery。启用之前，请检查目标权限以及传送/存储费用。现有控制平面审计日志也可以显示 `DisruptionBlocked`、`Unconsolidatable`、`FailedScheduling`、`NodeClassNotReady` 和终止失败等 Kubernetes 事件；请使用 AWS 故障排查参考资料并限定时间范围。这些是诊断事件，并不会自动形成已发布的延迟直方图。

## 参考资料

- [EKS Auto Mode 行为与节点最长生命周期](https://docs.aws.amazon.com/eks/latest/userguide/automode.html)
- [Auto Mode NodePool 策略与宽限期](https://docs.aws.amazon.com/eks/latest/userguide/create-node-pool.html)
- [Karpenter v1.14 中断与漂移](https://karpenter.sh/v1.14/concepts/disruption/)
- [Auto Mode NodeClass 字段](https://docs.aws.amazon.com/eks/latest/userguide/create-node-class.html)
- [Auto Mode 故障排查](https://docs.aws.amazon.com/eks/latest/userguide/auto-troubleshoot.html)
- [AWS 托管组件日志传送](https://docs.aws.amazon.com/eks/latest/userguide/auto-managed-component-logs.html)

< [上一章：NodePool 配置](./02-nodepool-configuration.md) | [目录](./README.md) | [下一章：Spot 策略](./04-spot-strategies.md) >
