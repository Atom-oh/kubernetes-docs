# Karpenter

> **支持的版本**：Karpenter 1.14 LTS（例如：1.14.1）；请根据兼容性和 Provider 支持表选择 Kubernetes/EKS 版本。
> **最后更新**：2026年12月14日

## 目录
- [简介](#introduction)
- [架构](#architecture)
- [安装和配置](#installation-and-configuration)
- [NodePool](#nodepool)
- [节点类](#node-classes)
- [中断处理](#interruption-handling)
- [集成](#integration)
- [与 Amazon EKS 集成](#integration-with-amazon-eks)
- [最佳实践](#best-practices)
- [故障排查](#troubleshooting)
- [结论](#conclusion)

## 简介

Karpenter 是一款开源节点自动扩缩器。本章使用其 AWS Provider，为兼容的 Kubernetes 工作负载配置 EC2 容量。其可用性和效率取决于约束、云容量、节点初始化和应用设计。

### Karpenter 的主要优势

1. **响应式扩缩**：在工作负载因无法调度而产生需求时开始配置资源；节点和应用就绪时间没有固定的延迟保证。
2. **成本优化**：为工作负载选择最合适的实例类型
3. **配置简单**：通过声明式 API 轻松配置
4. **以工作负载为中心的设计**：根据 Pod 要求配置节点
5. **云集成**：利用云 Provider 的能力
6. **高效装箱**：优化资源利用率
7. **灵活的节点管理**：管理节点生命周期并集成中断处理

### 与现有自动扩缩器的比较

| 功能 | Karpenter | Cluster Autoscaler | 云 Provider 托管节点组 |
|---------|-----------|-------------------|---------------------------|
| 扩缩速度 | 取决于调度、EC2 容量和初始化 | 取决于节点组扩缩和初始化 | 取决于扩缩策略、容量和初始化 |
| 实例类型选择 | 动态 | 基于节点组 | 基于节点组 |
| 装箱效率 | 取决于工作负载/约束 | 取决于工作负载/节点组 | 取决于调度器和扩缩控制器 |
| 配置复杂度 | 低 | 中 | 低 |
| 云集成 | Provider 特定实现 | 多种云 Provider 集成 | 云 Provider 原生 |
| 节点组管理 | 不需要 | 需要 | 需要 |
| 中断处理 | 配置事件处理和节点生命周期 | 取决于平台/集成 | 平台特定处理 |

> **注意**：EKS 于2026年4月8日添加了 Managed Node Group 预热池支持。预初始化实例可以减少重复初始化工作；Stopped 和 Running 模式的转换时间和成本各不相同，缩容时是否复用为可选项。据 AWS 称，Cluster Autoscaler 集成无需额外配置。恢复实例、节点就绪和应用启动仍需要时间。这是 EKS Managed Node Group/Auto Scaling 功能，不是由 Karpenter 管理的池。

一手测试：[EKS Auto Mode 与 Karpenter 1.15 的扩容、整合和漂移，以及 Karpenter 上的 Spot 中断](https://blog.atomai.click/eks-automode-karpenter/)（韩语）。

## 架构

Karpenter 以 Kubernetes 控制器的形式运行，检测无法调度的 Pod 并配置合适的节点。

![架构图：Kubernetes 集群中的 Karpenter 控制器监视无法调度的 Pod，使用经 CEL 验证的 NodePool 和 EC2NodeClass CRD，并调用 Kubernetes API 和云 Provider Instance API 来配置计算实例。](../.gitbook/assets/en-autoscaling-02-karpenter-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-0.html)

### Karpenter 工作流

下图展示 Karpenter 在 EKS 集群中的工作方式：

![时序图：无法调度的 Pod 通过 Kubernetes API 到达 Karpenter 控制器，Karpenter 查询 AWS EC2 API 并请求节点，新节点注册后，Pod 最终得到调度。](../.gitbook/assets/en-autoscaling-02-karpenter-1.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-1.html)

### 主要组件

1. **Karpenter 控制器**：模拟调度需求、创建 NodeClaim 并管理节点生命周期；实际的 Pod 绑定由 Kubernetes 调度器执行。
2. **CRD CEL 验证**：NodePool 和 EC2NodeClass 由 CRD 中的 CEL 规则验证（Karpenter 1.1 移除了准入/转换 Webhook）
3. **NodePool 和 NodeClaim CRD**：NodePool 定义策略；NodeClaim 记录单个已配置节点的要求和生命周期。
4. **EC2NodeClass CRD**：定义待配置节点的配置
5. **云 Provider 集成**：与云 Provider API 集成，以管理计算资源

### 工作原理

1. Karpenter 控制器检测无法调度的 Pod
2. 分析 Pod 的要求（资源、节点选择器、容忍度等）
3. 根据 NodePool 和 EC2NodeClass 配置确定合适的节点类型
4. 调用云 Provider API 配置节点
5. 节点注册并就绪；随后 Kubernetes 调度器可以绑定符合条件的 Pod。Karpenter 不会取代 kube-scheduler。
6. 整合、漂移、过期、手动删除和云中断分别由不同的触发条件和防护机制处理；它们并非全都是 SQS 中断事件。

## 安装和配置

不包含 apiVersion/kind 的 YAML 代码块是本文所述 NodePool 或 EC2NodeClass spec 的配置片段，并非可独立通过 kubectl apply 应用的文档。

这些是面向现有集群的独立学习示例，不是可用于生产的完整部署包。重复的对象名称代表不同的备选方案。安装前，请准备并验证 IAM/OIDC、节点访问权限、已批准的子网/安全组、引导容量和中断队列。所有 YAML 都使用 `my-cluster` 这类字面示例名称；kubectl 不会在已保存的 YAML 文件中展开 `${CLUSTER_NAME}`。本次审计未配置 AWS 资源、安装 Karpenter 或测量扩缩表现。如果相应版本已发布，首次安装命令会失败；现有安装必须遵循对应版本的升级/CRD 迁移指南。

### 前提条件

- 使用平台和 Karpenter 兼容性矩阵支持的 Kubernetes 版本。已发布的矩阵列出：Kubernetes 1.34 最低需要 Karpenter 1.6，1.35 最低需要 1.9，1.36 最低需要 1.13；这些最低版本并不意味着所有旧版 Karpenter 次版本仍在维护。v1.14 矩阵不包含 1.37，而 v1.15 矩阵要求 Kubernetes 1.37 使用 Karpenter 1.15.x。EKS 版本的可用性/支持情况必须单独检查。
- 已配置 kubectl
- 云 Provider 凭证和权限
- Helm（可选）

### 在 AWS EKS 上安装

#### 1. IAM 角色和策略设置

这些命令假设已有控制器角色、节点角色和基于 API 的 EKS 身份验证（API 或 API_AND_CONFIG_MAP）。仅使用 CONFIG_MAP 的集群应检查现有的 aws-auth 节点映射，而不是运行 list-access-entries；不要把更改身份验证模式作为顺带的设置步骤。节点角色信任 EC2，并需要工作节点/ECR 拉取权限（例如 AmazonEKSWorkerNodePolicy 和 AmazonEC2ContainerRegistryPullOnly）。在支持的情况下，为 VPC CNI 配置独立身份；SSM 权限为可选项，并且需要已配置的代理。AmazonEKSClusterPolicy 不能替代 Karpenter 控制器策略。

```bash
# Set the existing cluster and Region; these commands only inspect AWS/Kubernetes.
export CLUSTER_NAME="my-cluster"
export AWS_REGION="us-west-2"
export KARPENTER_VERSION="1.14.1"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
CLUSTER_ENDPOINT=$(aws eks describe-cluster --region "$AWS_REGION" --name "$CLUSTER_NAME" --query cluster.endpoint --output text)
export ACCOUNT_ID CLUSTER_ENDPOINT
kubectl config current-context
aws iam get-role --role-name "KarpenterControllerRole-${CLUSTER_NAME}" --query Role.AssumeRolePolicyDocument
aws iam get-role --role-name "KarpenterNodeRole-${CLUSTER_NAME}" --query Role.AssumeRolePolicyDocument
aws eks list-access-entries --region "$AWS_REGION" --cluster-name "$CLUSTER_NAME"
```

#### 2. 使用 Helm 安装

准备好所引用的队列和引导容量后，执行一次首次安装示例。升级时，请查阅对应版本的迁移指南，并更新匹配的 CRD（例如通过单独管理的 karpenter-crd chart）；单独升级控制器 chart 通常不会升级 CRD。迁移现有 CRD 安装之前，请验证其所有权。

```bash
# Run only after the prerequisites and the current kubectl context are verified.
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${ACCOUNT_ID:?Set the AWS account ID}"
: "${CLUSTER_ENDPOINT:?Set the matching EKS endpoint}"
KARPENTER_VERSION="1.14.1"
helm install karpenter oci://public.ecr.aws/karpenter/karpenter \
  --version "$KARPENTER_VERSION" \
  --namespace karpenter --create-namespace \
  --set-string 'serviceAccount.annotations.eks\.amazonaws\.com/role-arn'="arn:aws:iam::${ACCOUNT_ID}:role/KarpenterControllerRole-${CLUSTER_NAME}" \
  --set-string settings.clusterName="$CLUSTER_NAME" \
  --set-string settings.clusterEndpoint="$CLUSTER_ENDPOINT" \
  --set-string settings.interruptionQueue="$CLUSTER_NAME" \
  --wait --timeout 5m
```

#### 3. 验证安装

```bash
kubectl get deployments,pods -n karpenter
kubectl rollout status deployment/karpenter -n karpenter --timeout=180s
kubectl get nodepools,ec2nodeclasses,nodeclaims
```

默认情况下控制器有两个副本时的示例输出（不是本次审计中捕获的执行结果）：
```
NAME                         READY   STATUS    RESTARTS   AGE
karpenter-<hash>-<id-1>      1/1     Running   0          1m
karpenter-<hash>-<id-2>      1/1     Running   0          1m
```

### NodePool 和 EC2NodeClass 基本配置

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
  limits:
    cpu: '1000'
    memory: 1000Gi
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      - key: kubernetes.io/arch
        operator: In
        values:
        - amd64
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
        - m5.2xlarge
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default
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
  tags:
    karpenter.sh/discovery: my-cluster
  blockDeviceMappings:
  - deviceName: /dev/xvda
    ebs:
      volumeSize: 100Gi
      volumeType: gp3
      deleteOnTermination: true
      encrypted: true
```

## NodePool

NodePool 是一种 Kubernetes 自定义资源，用于定义 Karpenter 如何配置节点。它取代了早期的 Provisioner。

### NodePool 基本配置

下面的特殊污点会有意要求工作负载配置匹配的容忍度。只有在你有经过验证、能够移除所配置污点的初始化程序之后，才配置 startupTaints；如果没有负责移除污点的组件，却随意添加启动污点，节点可能会无法使用。限额、初始化和中断示例是备选方案，不应作为叠加改动应用于正在运行的生产 NodePool。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  template:
    metadata:
      labels:
        environment: training
        app: web
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      - key: kubernetes.io/arch
        operator: In
        values:
        - amd64
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
        - m5.2xlarge
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 720h
      taints:
      - key: example.com/special-taint
        value: 'true'
        effect: NoSchedule
      startupTaints: []
  limits:
    cpu: '1000'
    memory: 1000Gi
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### 要求配置

各项要求彼此取交集，同时也与 EC2NodeClass 及 Pod 约束取交集。允许 amd64 和 arm64 只有在符合条件的实例类型、AMI 和容器镜像都支持两种架构时才有用。列出符合条件的可用区/容量类型并不能保证均匀分布；若要实现这一点，请使用工作负载拓扑约束。

要求定义 Karpenter 将要配置节点的特征：

```yaml
template:
  spec:
    requirements:
    - key: karpenter.sh/capacity-type
      operator: In
      values:
      - on-demand
      - spot
    - key: kubernetes.io/arch
      operator: In
      values:
      - amd64
      - arm64
    - key: node.kubernetes.io/instance-type
      operator: In
      values:
      - m5.large
      - m5.xlarge
      - c5.large
      - m6g.large
      - c6g.large
    - key: topology.kubernetes.io/zone
      operator: In
      values:
      - us-west-2a
      - us-west-2b
      - us-west-2c
    - key: kubernetes.io/os
      operator: In
      values:
      - linux
```

### 限额配置

`spec.limits` 限制已配置资源的总量，但并行配置会使用最终一致性检查，因此可能暂时超过限额。它不是严格的账单上限。使用字符串数量可以避免 API/GitOps 类型差异。

```yaml
limits:
  cpu: '1000'
  memory: 1000Gi
  nvidia.com/gpu: '10'
```

### 实验性 DRA 分配跟踪（v1.13）

Karpenter 核心 v1.13 添加了 DRA 设备分配跟踪。这并不意味着生产环境中的 DRA 配置已得到全面保证：AWS 1.14.1 chart 默认将 `settings.ignoreDRARequests: true`，上游也标明 DRA 正式支持尚未达到 GA。Kubernetes 1.29 的最低版本要求不足以证明兼容性。请验证具体的 Kubernetes 资源 API、DRA 驱动程序、ResourceClaims/ResourceSlices 和 Karpenter 配置；不要把 DRA 声明视为与下方设备插件扩展资源示例可互换。

### 节点过期配置

`expireAfter` 定义因过期而开始排空的时间，并不保证替换节点何时完成就绪。下面的可选 `terminationGracePeriod` 会限制排空时长，但可能强制删除剩余 Pod，包括被 PDB 阻止的 Pod。只有在验证应用关闭和恢复要求后，才应选择此期限。

```yaml
spec:
  template:
    spec:
      expireAfter: 720h
      terminationGracePeriod: 30m
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### 识别 NodeReadinessController 污点（v1.13）

在对尚未初始化的受管节点进行调度模拟时，Karpenter 核心 v1.13 会将独立 NodeReadinessController 的 `readiness.k8s.io/` 污点识别为临时污点。在将初始化标记为完成之前，它仍会等待这些污点消失；它不会删除这些污点，也不会让 Kubernetes 调度器绕过它们。其他初始化程序的污点仍需要准确配置 `startupTaints`，并由负责移除污点的控制器处理。

### 2026年7月更新：v1.14 已发布

Karpenter v1.14 于2026年7月11日发布，带来了以下内容：

- **支持 CapacityBuffers API**：一种 alpha 容量缓冲区集成；`CapacityBuffer` 默认禁用，需要匹配的 CRD/控制器配置。预留余量并非免费容量，也不提供延迟保证。
- **支持预览版实例类型**：识别符合条件的预览版产品；实际配置仍需要账户/区域访问权限和可用容量。
- **支持 Nitro Enclaves**：当 NodeClaim 资源请求包含 `eks.amazonaws.com/nip-slots` 时，Provider 会在生成的启动模板中设置 `EnclaveOptions.Enabled`。仍需具备兼容的实例、AMI 和设备插件设置；1.14.1 中没有 `EC2NodeClass.spec.enclaveOptions` 字段。
- Bug 修复：将辅助 ENI 上的主 IP 纳入计算、确保 Zonal Shift 缓存完成填充、将 AWS SDK 客户端超时接入 Operator 配置等

详情请参阅 [v1.14.0 发布说明](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.0)。

2026年7月17日，旧分支获得了包括 1.3.8 和 1.11.3 在内的补丁。此次历史性回移植并不能证明所有中间次版本会持续得到支持。当前支持策略列明：LTS 1.9 支持至2027年2月，LTS 1.14 支持至2027年7月；常规次版本仅支持至下一个次版本发布为止。请选择受支持的版本线并遵循其迁移指南，不要假设旧版本线仍在维护。

AWS 于2026年7月22日宣布为 Karpenter/EKS Auto Mode 添加 EFA 网络接口和置放群组配置。在 AWS Karpenter 1.14.1 中，具体字段为 `EC2NodeClass.spec.networkInterfaces` 和 `spec.placementGroupSelector`（不是 NodePool 字段）。仅包含 EFA 的接口不消耗 VPC IP 地址，但仍需要在设备/卡索引 0 处配置主 `interface`。按名称或 ID 选择现有置放群组；其集群/分散/分区策略以及支持的实例会限制置放范围。本文示例不会配置或验证 HPC 工作负载。

### 2026年8月更新：发布 v1.14.1 补丁版本

[v1.14.1](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.1) 是 v1.14 版本线上的首个补丁版本，于2026年8月21日发布。这是一个维护版本，升级了上游 `sigs.k8s.io/karpenter` 版本，并挑选回移植了自 v1.14.0 以来的修复。

### 2026年10月更新：发布 v1.15.0 常规版本

[v1.15.0](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.0) 是常规（非 LTS）次版本，于2026年10月10日发布。主要变更：

- **节点修复改为自愿中断**：节点修复纳入中断处理机制；当容量受限的 NodePool 无法先准备好替换节点时，会先终止原节点再修复。新增通过 `ec2:RebootInstances` 重启作为修复操作（受 `RebootForRepair` AWS 功能门控控制），并通过 `--legacy-node-repair` 标志保留此前的修复控制器。
- **在 KubeletConfiguration 中支持 CEL**：`maxPodsExpression`、`kubeReserved` 和 `systemReserved` 接受 CEL 表达式，并扩展了 EC2NodeClass 的 KubeletConfiguration 字段。
- **更广泛的 DRA 支持**：支持优先级备选项，以及 NVIDIA 和 EFA 驱动程序 DRA 支持。
- 其他内容：新增 `--aws-feature-gates` 标志、默认感知 Pod 拓扑分布、在配置时考虑实例类型卷数限制、新增 `karpenter_pods_disrupted_total` 等中断指标，以及一个由功能门控控制的 Pod 删除成本管理控制器。

根据支持策略，常规次版本仅支持至下一个次版本发布为止；随着 v1.15.0 发布，v1.14 将仅作为 LTS 版本线继续支持（至2027年7月）。因此，本章示例继续使用 1.14 LTS（1.14.1）。Kubernetes 1.37 需要 Karpenter 1.15.x；如果需要 Kubernetes 1.37 或要升级到 1.15，请先查看 [v1.15 兼容性矩阵](https://karpenter.sh/v1.15/upgrading/compatibility/)和升级指南。详情请参阅 [v1.15.0 发布说明](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.0)。

### 2026年10月更新：v1.15.1 和 LTS 补丁版本

2026年10月20日至23日期间，受支持的版本线均发布了补丁版本：[v1.15.1](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.1)（1.15 版本线上的首个补丁——修复内容包括：所有兼容的容量预留都已满时放宽偏好而不是推迟处理，以及创建后标签完成同步时将节点修复加入队列）、[v1.14.2](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.2) 和 [v1.14.3](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.3)（1.14 LTS 版本线上的版本，包括将 `SpotMaxPriceTooLow` 归类为 ICE 错误，以及将正在回收的可中断容量预留视为不可用容量等），以及 [v1.9.3](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.9.3)（1.9 LTS 版本线上的版本）。三个版本线都将 Go 工具链升级到 1.26.10；该 Go 补丁版本不再信任已遭入侵的 eMudhra 中间 CA 证书（CVE-2026-111943）。

### 2026年11月更新：宣布 EKS Auto Mode 和 Karpenter 支持 DRA

2026年11月9日，AWS 宣布 EKS Auto Mode 和 Karpenter 支持 Kubernetes 动态资源分配（DRA），适用于 NVIDIA GPU 和 Elastic Fabric Adapter（EFA）网络设备。工作负载通过 DRA 声明所需的设备属性，并可在 Pod 之间共享 GPU 设备。Karpenter 支持所有 Kubernetes 版本上的 DRA；EKS Auto Mode 支持 Kubernetes 1.36 及更高版本，但 AWS GovCloud（美国）和中国区域除外。详情请参阅[公告](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-auto-mode-karpenter-dra/)。

### 2026年11月更新：发布 v1.15.2 补丁版本

[v1.15.2](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.2) 于2026年11月12日发布，仅更新 DRA 实例类型元数据；只有在启用 alpha `settings.awsFeatureGates.draNVIDIAGPU` 或 `settings.awsFeatureGates.draEFA` 功能门控（或启用 `settings.enableDRA`）时才会产生影响。此版本为 `g7` 和 `g7e` 添加了 NVIDIA GPU DRA 元数据，并更新现有 GPU 实例类型的 GPU 内存属性；而分数 GPU 类型 `g6f` 和 `gr6f` 不再包含 NVIDIA DRA 元数据，因此 Karpenter 不会为 `gpu.nvidia.com` 声明选择它们。EFA DRA 元数据现在覆盖 302 种实例类型，高于此前的 29 种；新增条目仅设置 `dra.net/pciDevice`、`dra.net/pciVendor` 和 `dra.net/rdma`。现在从源代码构建需要 Go 1.26.11 或更高版本。

### 2026年12月更新：v1.15.4 和 LTS 补丁版本

2026年12月7日，三个受支持的版本线均发布了补丁版本：[v1.15.4](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.4)、1.14 LTS 版本线上的 [v1.14.5](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.5)，以及 1.9 LTS 版本线上的 [v1.9.5](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.9.5)。三个版本共同修复的问题是：将 Karpenter 控制器限制为**只能从其自身创建的启动模板启动节点**；每条版本线也都升级了上游 `sigs.k8s.io/karpenter` 版本。

### 2026年12月更新：Kueue CapacityBuffer 准入检查

2026年12月8日，Kubernetes 博客发布了文章 [Kueue 现在可与 Karpenter 配合使用：通过 CapacityBuffers 实现容量感知准入](https://kubernetes.io/blog/2026/12/08/kueue-karpenter-capacitybuffers/)。Karpenter 未实现 ProvisioningRequest，因此 Kueue 无法请求 Karpenter 提供容量并等待；Kueue v0.21 中的 alpha CapacityBuffer 准入检查弥补了这一缺口。Kueue 会创建与工作负载 Pod 规格相匹配的 CapacityBuffer，Karpenter 为这些 Pod 腾出空间（必要时添加节点），只有在缓冲区报告有可用空间后，Kueue 才会准入工作负载。此功能要求使用启用了 alpha `CapacityBuffer` 支持的 Karpenter v1.14 或更高版本（参见 7 月更新；默认禁用），且准入检查本身为 alpha 版，并有已记录的限制。

## 节点类

节点类定义 Karpenter 所配置节点的配置。在 AWS 上，Karpenter 使用 EC2NodeClass CRD。

### AWS EC2NodeClass 配置

```yaml
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default
spec:
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  tags:
    karpenter.sh/discovery: my-cluster
    environment: training
  blockDeviceMappings:
  - deviceName: /dev/xvda
    ebs:
      volumeSize: 100Gi
      volumeType: gp3
      deleteOnTermination: true
      encrypted: true
  role: KarpenterNodeRole-my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  userData: '#!/bin/bash

    echo "Hello from Karpenter node!"

    '
  metadataOptions:
    httpEndpoint: enabled
    httpProtocolIPv6: disabled
    httpPutResponseHopLimit: 1
    httpTokens: required
```

### 子网和安全组选择

使用选择器条件选择子网和安全组（多个条件之间为 OR 关系；单个条件中的标签之间为 AND 关系）：

```yaml
subnetSelectorTerms:
- tags:
    karpenter.sh/discovery: my-cluster
    Name: private-*
securityGroupSelectorTerms:
- tags:
    karpenter.sh/discovery: my-cluster
```

### AMI 配置

Karpenter 通过 `amiSelectorTerms` 选择 AMI。别名用于选择系列/版本；**`@latest` 不是版本固定值**，解析出的 AMI 可能会改变并触发漂移。使用 `@latest` 的示例仅用于学习。生产环境中，正式推出前应解析并测试明确且受支持的 AMI 版本（使用带有真实发布日期的 `al2023@vYYYYMMDD`）或经批准的 AMI ID。对于 Kubernetes 1.33 及更高版本，不再发布 AL2 EKS AMI。以下变体是备选方案；使用 Custom AMI 时，必须确保引导、注册污点、kubelet、CNI/运行时和身份配置均可正常工作。

```yaml
# Amazon Linux 2023
amiSelectorTerms:
  - alias: al2023@latest
---
# Bottlerocket
amiSelectorTerms:
  - alias: bottlerocket@latest
---
# Custom AMI (by ID): amiFamily is required when no alias term is used
amiFamily: Custom
amiSelectorTerms:
  - id: "ami-0123456789abcdef0"
# Ubuntu: no v1 alias; use amiFamily: Custom with an id/tags/name term
```

### 块储存设备配置

设备映射因 AMI 系列而异。这些 AL2023 示例使用 /dev/xvda 作为根设备；其他 AMI 的实际布局请自行检查。额外卷需要明确的文件系统/挂载或应用存储方案。客户管理的 KMS 密钥也需要相应的密钥/IAM 权限。

你可以定义节点的存储配置：

```yaml
blockDeviceMappings:
- deviceName: /dev/xvda
  ebs:
    volumeSize: 100Gi
    volumeType: gp3
    iops: 3000
    throughput: 125
    deleteOnTermination: true
    encrypted: true
    kmsKeyID: arn:aws:kms:us-west-2:111122223333:key/1234abcd-12ab-34cd-56ef-1234567890ab
- deviceName: /dev/xvdb
  ebs:
    volumeSize: 500Gi
    volumeType: gp3
    deleteOnTermination: true
    encrypted: true
```

### 用户数据配置

这些 shell 用户数据片段假设使用 AL2023；Karpenter 会将其生成的 bootstrap/nodeadm 配置与自定义数据合并。这些片段不适用于通用的 Bottlerocket/Windows 引导。与其在每次启动时不受限制地更新软件包，不如将软件包预先打包进 AMI 并进行测试。仅安装/启动 CloudWatch Agent，而没有为其配置、IAM 权限和网络路径，并不能证明遥测数据已被采集。

```yaml
userData: |
  #!/bin/bash
  set -euo pipefail
  # Only for a workload that requires this setting; keep node packages in a tested AMI.
  cat > /etc/sysctl.d/99-workload-map-count.conf <<'EOF'
  vm.max_map_count=262144
  EOF
  sysctl -p /etc/sysctl.d/99-workload-map-count.conf
```

### 节点整合流程

下图展示 Karpenter 的节点整合流程。此功能有助于提升集群效率并降低成本：

![概念性整合流程：模拟工作负载能否适配现有容量或替换容量，准备好所需替换容量，然后驱逐并重新创建 Pod，最后终止符合条件的旧节点。这不是实时 Pod 迁移，也不保证达到三比一的结果。](../.gitbook/assets/en-autoscaling-02-karpenter-2.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-2.html)

## 中断处理

已配置的中断处理会尝试在容量丢失之前作出响应。通知、替换容量、关闭期限和应用恢复共同决定最终结果；不能保证服务始终可用。

### 集成中断处理

云中断处理与整合/过期处理相互独立。它涵盖以下信号：

1. **Spot 中断警告**：在可能的情况下开始排空并请求替换容量；通知时限并非恢复 SLA 的保证。
2. **计划内的运行状况/维护事件**：对受影响的实例作出响应。
3. **实例停止/终止事件**：协调即将退出服务的容量。
4. **EC2 实例状态故障**：使用所需的 EC2 API 权限检查运行状况。Rebalance 建议本身只会作为事件发布，不会自动执行污点标记/排空/终止操作。

### 中断处理配置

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
          values: ["on-demand"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default

      # Node expiration settings
      expireAfter: 720h  # 30 days
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### 排空配置

Karpenter 在正常的优雅排空过程中通常使用驱逐操作。Helm 设置用于配置控制器；NodePool 中断预算限制自愿整合/漂移的启动数量，但不限制同时丢失的所有节点。30% 的预算会向上取整，然后减去正在删除或未就绪的节点；它不是严格的 30% 上限。过期、中断和修复可能采用不同的强制处理方式。启用 `interruptionQueue` 之前，请配置指定的 SQS 队列、EventBridge 规则/目标、队列策略和控制器权限；仅设置 Helm 字段并不会创建这些资源。

```yaml
settings:
  clusterName: my-cluster
  interruptionQueue: my-cluster
  batchMaxDuration: 10s
  batchIdleDuration: 1s
  featureGates:
    spotToSpotConsolidation: false
controller:
  resources:
    requests:
      cpu: 1
      memory: 1Gi
    limits:
      cpu: '1'
      memory: 1Gi
logLevel: info
```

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
          values: ["on-demand"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 720h
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
    budgets:
      - nodes: "30%"   # Voluntary budget: round up, then subtract deleting/not-ready nodes
```

### PDB（PodDisruptionBudget）集成

PDB 根据健康副本数限制自愿驱逐；它不会创建副本，也不保证应用可用。下面的 `minAvailable: 2` 表示只有在有足够多匹配的健康 Pod 时才允许驱逐。实例丢失和强制终止期限仍可能导致这些 Pod 中断。

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: app-pdb
  namespace: default
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: my-app
```

## 集成

Karpenter 可与各种 Kubernetes 和云服务集成。

### Kubernetes 集成

#### 1. Pod 拓扑分布约束

配置节点时，Karpenter 会考虑 Pod 拓扑分布约束：

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-server
  namespace: default
spec:
  replicas: 10
  template:
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: web-server
      containers:
      - name: web-server
        image: nginx:1.30.6
        ports:
        - containerPort: 80
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            memory: 256Mi
    metadata:
      labels:
        app: web-server
  selector:
    matchLabels:
      app: web-server
```

#### 2. Pod 亲和性/反亲和性

Karpenter 会考虑 Pod 亲和性和反亲和性规则：

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-server
  namespace: default
spec:
  replicas: 10
  template:
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
          - labelSelector:
              matchExpressions:
              - key: app
                operator: In
                values:
                - web-server
            topologyKey: kubernetes.io/hostname
      containers:
      - name: web-server
        image: nginx:1.30.6
        ports:
        - containerPort: 80
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            memory: 256Mi
    metadata:
      labels:
        app: web-server
  selector:
    matchLabels:
      app: web-server
```

#### 3. 污点和容忍度

GPU 示例要求使用兼容的加速 AMI、NVIDIA 驱动程序，以及一个能够容忍 GPU 污点并通告 nvidia.com/gpu 的设备插件 DaemonSet。BusyBox Pod 仅演示 GPU 预留，不会运行或测试 CUDA 性能。请另外使用实际的 GPU 应用镜像进行验证。

配置节点时，Karpenter 会考虑污点和容忍度：

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: gpu
spec:
  template:
    spec:
      requirements:
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - g4dn.xlarge
        - g4dn.2xlarge
      taints:
      - key: nvidia.com/gpu
        value: 'true'
        effect: NoSchedule
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: gpu-app
  namespace: default
spec:
  replicas: 3
  template:
    spec:
      tolerations:
      - key: nvidia.com/gpu
        operator: Exists
        effect: NoSchedule
      nodeSelector:
        karpenter.sh/nodepool: gpu
      containers:
      - name: gpu-allocation-demo
        image: busybox:1.38.0
        command:
        - sh
        - -c
        - sleep 3600
        resources:
          requests:
            cpu: 100m
            memory: 64Mi
          limits:
            memory: 128Mi
            nvidia.com/gpu: 1
    metadata:
      labels:
        app: gpu-app
  selector:
    matchLabels:
      app: gpu-app
```

### AWS 集成

#### 1. EC2 Spot 实例

Karpenter 支持使用 EC2 Spot 实例来优化成本：

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: spot
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - spot
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: spot
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: spot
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

#### 2. EC2 实例配置文件

role 和 instanceProfile 不能同时使用。使用 role 时，Karpenter 会管理实例配置文件，并需要相应的 IAM API 权限/连接能力。如果集群无法访问 IAM 端点，请使用预先配置的 instanceProfile；IAM 没有 PrivateLink 端点。控制器仍需对其节点角色拥有 PassRole 权限；EKS 节点访问与是否拥有 EC2 凭证是两回事。

Karpenter 使用 EC2 实例配置文件向节点授予 IAM 权限：

```yaml
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default
spec:
  instanceProfile: KarpenterNodeInstanceProfile-my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
```

#### 3. 替换启动模板（EC2NodeClass）

Karpenter v1 不接受用户提供的 EC2 启动模板（旧版 `launchTemplate` 字段已移除）。Karpenter 会根据 EC2NodeClass 自行生成并管理启动模板，因此原本会放在启动模板中的设置应直接在 EC2NodeClass 中表达：

```yaml
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: node-config
spec:
  role: KarpenterNodeRole-my-cluster
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  userData: '#!/bin/bash

    echo "Hello from Karpenter node!"

    '
  blockDeviceMappings:
  - deviceName: /dev/xvda
    ebs:
      volumeSize: 100Gi
      volumeType: gp3
      deleteOnTermination: true
      encrypted: true
  metadataOptions:
    httpEndpoint: enabled
    httpProtocolIPv6: disabled
    httpPutResponseHopLimit: 1
    httpTokens: required
```
## 与 Amazon EKS 集成

配置好身份、网络、节点访问和引导后，Karpenter 的 AWS Provider 可以与 EKS 托管的计算资源并行配置 EC2 容量。

![架构图：Amazon EKS 集群中的 Karpenter 控制器使用 IAM 角色直接调用 EC2 API，绕过 Auto Scaling Groups 和 Managed Node Groups 来创建 EC2 实例。](../.gitbook/assets/en-autoscaling-02-karpenter-3.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-3.html)

### 准备 EKS 集群

请一致地替换所有示例名称。只选择适用于工作节点的子网/安全组；给每个控制平面子网都添加标签并不是安全的发现策略。允许节点启动之前，请验证子网路由、安全规则、CNI IP 容量和任何所需的私有端点。

#### 1. 配置集群标签

请在基础设施配置中仅为已批准的工作节点子网和安全组添加标签。选择这些资源的并不是 VPC 标签。发现值必须与示例相匹配（此处为 `my-cluster`）；仅有标签并不能证明私有路由、安全规则合适或有足够的空闲地址。应用 NodePool 前，请检查实际资源及其路由。

```bash
# Inspect resources that your infrastructure configuration has tagged for this cluster.
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${AWS_REGION:?Set the cluster Region}"
aws ec2 describe-subnets --region "$AWS_REGION" \
  --filters "Name=tag:karpenter.sh/discovery,Values=${CLUSTER_NAME}" \
  --query 'Subnets[].{ID:SubnetId,AZ:AvailabilityZone,FreeIPs:AvailableIpAddressCount,PublicIPOnLaunch:MapPublicIpOnLaunch,VPC:VpcId}'
aws ec2 describe-security-groups --region "$AWS_REGION" \
  --filters "Name=tag:karpenter.sh/discovery,Values=${CLUSTER_NAME}" \
  --query 'SecurityGroups[].{ID:GroupId,VPC:VpcId,Name:GroupName}'
# Inspect explicit and main route-table associations for the intended subnets.
aws ec2 describe-route-tables --region "$AWS_REGION" \
  --filters "Name=vpc-id,Values=$(aws eks describe-cluster --region "$AWS_REGION" --name "$CLUSTER_NAME" --query cluster.resourcesVpcConfig.vpcId --output text)"
```

#### 2. 设置 IAM 角色

请使用下方对应版本的控制器策略和基础设施参考，而不要使用前文不完整的手写全放行策略。控制器凭证（此处为 IRSA）与节点凭证、VPC CNI/工作负载身份相互独立。控制器信任关系必须匹配集群的 OIDC Provider、`system:serviceaccount:karpenter:karpenter` 和 `aud: sts.amazonaws.com`；仅授予此版本和所选功能所需的操作/资源/条件。必须允许节点角色加入 EKS；启用基于 API 的身份验证时，通常通过 `EC2_LINUX` 访问条目实现。这些检查命令不会创建 IAM 角色或访问条目。

```bash
# Download a versioned reference for review; this does not create a CloudFormation stack.
KARPENTER_VERSION="1.14.1"
curl --fail --show-error --location \
  "https://raw.githubusercontent.com/aws/karpenter-provider-aws/v${KARPENTER_VERSION}/website/content/en/preview/getting-started/getting-started-with-karpenter/cloudformation.yaml" \
  --output karpenter-cloudformation-reference.yaml
# Inspect the existing role's attached and inline policies.
: "${CLUSTER_NAME:?Set the existing cluster name}"
aws iam list-attached-role-policies --role-name "KarpenterControllerRole-${CLUSTER_NAME}"
aws iam list-role-policies --role-name "KarpenterControllerRole-${CLUSTER_NAME}"
```

### 在 EKS 集群上安装 Karpenter

```bash
# Run only after the prerequisites and the current kubectl context are verified.
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${ACCOUNT_ID:?Set the AWS account ID}"
: "${CLUSTER_ENDPOINT:?Set the matching EKS endpoint}"
KARPENTER_VERSION="1.14.1"
helm install karpenter oci://public.ecr.aws/karpenter/karpenter \
  --version "$KARPENTER_VERSION" \
  --namespace karpenter --create-namespace \
  --set-string 'serviceAccount.annotations.eks\.amazonaws\.com/role-arn'="arn:aws:iam::${ACCOUNT_ID}:role/KarpenterControllerRole-${CLUSTER_NAME}" \
  --set-string settings.clusterName="$CLUSTER_NAME" \
  --set-string settings.clusterEndpoint="$CLUSTER_ENDPOINT" \
  --set-string settings.interruptionQueue="$CLUSTER_NAME" \
  --wait --timeout 5m
```

### 与 EKS Managed Node Groups 配合使用

Karpenter 可以与 EKS Managed Node Groups 并存。以下 NodePool 会配置独立的 EC2 节点，不会管理 Managed Node Group。请让控制器运行在可靠的引导容量上（默认 chart 会排除 Karpenter 节点，并要求两个副本运行在不同的主机上）。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: managed-ng
spec:
  template:
    metadata:
      labels:
        managed-by: karpenter
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
      taints:
      - key: managed-by
        value: karpenter
        effect: NoSchedule
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: managed-ng
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: managed-ng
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
  tags:
    karpenter.sh/discovery: my-cluster
```

### 与 EKS Fargate 配合使用

Fargate 不实现 Kubernetes 的 topologySpreadConstraints，Kubernetes 亲和性/反亲和性规则在 Fargate 上也不适用。不要假设默认 chart 的 EC2 置放约束能保证 Fargate 在可用区间分布；请单独设计并验证配置文件/子网置放。

选择范围较窄的 Fargate profile 可以承载控制器 Pod，而 Karpenter 配置 EC2 工作节点。Karpenter 不会创建 Fargate 容量或管理其 profile。请准备一个选择 `karpenter` 命名空间和控制器标签的 profile，而不是选择整个 `default`/`kube-system`；JSON 选择器的结构为 `[{"namespace":"karpenter","labels":{"app.kubernetes.io/name":"karpenter"}}]`。该 profile 需要自己的 Pod 执行角色/私有子网；控制器的 AWS 权限仍需通过 IRSA 提供（EKS Pod Identity 不支持在 Fargate 上使用）。以下命令只检查现有 profile。

```bash
# Inspect an existing, narrowly selected controller Fargate profile.
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${AWS_REGION:?Set the cluster Region}"
aws eks describe-fargate-profile --region "$AWS_REGION" \
  --cluster-name "$CLUSTER_NAME" --fargate-profile-name karpenter-controller
```

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: ec2
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: ec2
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: ec2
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

### AZ 故障响应：集成 Amazon ARC Zonal Shift（2026年5月）

Karpenter 可以与已启用的 EKS ARC zonal-shift 资源集成。手动 zonal shift 或已配置的 autoshift 启动后，Karpenter 会避免在发生切换的 AZ 中配置新容量。这并不意味着它能独立检测所有 AZ 故障，也不会覆盖将工作负载固定到该 AZ 的 Pod/PV 要求。

切换期间，发生切换的 AZ 中的自愿中断会暂停；依赖将 Pod 移入该 AZ 的健康区域中断也会受到阻止。这并不意味着所有健康 AZ 中的所有自愿中断都会无条件暂停。请配置 EKS/ARC 前提条件、`eks:DescribeCluster`/ARC 权限以及 `settings.enableZonalShift: true`（环境变量选项 `ENABLE_ZONAL_SHIFT`）；autoshift 还需要单独选择加入并配置演练。无需自定义 ARC CRD；切换结束后，操作会恢复。

### 优化 EKS 成本

你可以使用 Karpenter 优化 EKS 集群成本：

![概念性对比：节点组扩缩与 Karpenter 的动态容量选择、整合和 Spot 选项。没有依据证明扩缩速度或成本节省方面存在实测结果或普遍适用的排名。](../.gitbook/assets/en-autoscaling-02-karpenter-4.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-4.html)

#### 1. 使用 Spot 实例

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: spot
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - spot
      - key: kubernetes.io/arch
        operator: In
        values:
        - amd64
        - arm64
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: spot
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: spot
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

#### 2. 使用多种实例类型

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: flexible
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
        - spot
      - key: kubernetes.io/arch
        operator: In
        values:
        - amd64
        - arm64
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
        - m5.2xlarge
        - m6g.large
        - m6g.xlarge
        - m6g.2xlarge
        - c5.large
        - c5.xlarge
        - c5.2xlarge
        - c6g.large
        - c6g.xlarge
        - c6g.2xlarge
        - r5.large
        - r5.xlarge
        - r5.2xlarge
        - r6g.large
        - r6g.xlarge
        - r6g.2xlarge
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

#### 3. 启用节点整合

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
          values: ["on-demand"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 1m
```

## 最佳实践

![四组并列列表，按类别列出 Karpenter 最佳实践：性能优化、成本优化、提高可用性和加强安全性。](../.gitbook/assets/en-autoscaling-02-karpenter-5.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-5.html)

### 性能优化

1. **选择合适的实例类型**：选择适合工作负载的实例类型
2. **允许使用多种实例类型**：允许使用多种实例类型，以提升可用性并优化成本
3. **设置合适的 TTL**：设置与工作负载模式相匹配的 TTL
4. **启用节点整合**：启用节点整合以优化资源利用率

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: optimized
spec:
  template:
    spec:
      requirements:
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
        - m5.2xlarge
        - c5.large
        - c5.xlarge
        - c5.2xlarge
        - r5.large
        - r5.xlarge
        - r5.2xlarge
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 720h
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### 成本优化

1. **利用 Spot 实例**：使用 Spot 实例节省成本
2. **选择合适的实例规格**：选择适合工作负载的实例规格
3. **评估移除空节点的效果**：符合条件的工作节点 NodePool 可以缩至零；控制器/引导计算资源及集群中无关的成本仍然存在。
4. **规划节点刷新**：过期处理会根据当前约束轮换符合条件的容量；它不会自动选择更新的实例类型，也不会为固定版本的 AMI 安装补丁。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: cost-optimized
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - spot
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 168h
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### 提高可用性

1. **使用多个可用区**：在多个可用区部署节点
2. **混合使用按需实例和 Spot 实例**：平衡可用性和成本
3. **设置合适的 PDB**：根据实际健康副本数限制自愿驱逐，并结合冗余和恢复设计。
4. **配置并测试中断处理**：在不假设服务始终可用的前提下，验证通知路径、关闭期限和替换容量。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: high-availability
spec:
  template:
    spec:
      requirements:
      - key: topology.kubernetes.io/zone
        operator: In
        values:
        - us-west-2a
        - us-west-2b
        - us-west-2c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
        - spot
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 720h
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 60s
```

## 故障排查

### 常见问题

#### 1. 节点配置失败

**症状**：Pod 一直处于 Pending 状态，且未配置节点

**解决方法**：
- 检查 Karpenter 日志
- 验证 IAM 权限
- 检查 NodePool 配置

```bash
# Check Karpenter logs
kubectl logs -n karpenter -l app.kubernetes.io/name=karpenter -c controller

# Check NodePool status
kubectl describe nodepool <name>

# Check pod events
kubectl describe pod <name>
```

#### 2. 节点移除问题

**症状**：节点未按预期移除

**解决方法**：
- 检查 TTL 设置
- 验证节点整合设置
- 检查 Pod 排空状态

```bash
# Check node status
kubectl describe node <name>

# Check node labels
kubectl get node <name> --show-labels

# Check Karpenter logs
kubectl logs -n karpenter -l app.kubernetes.io/name=karpenter -c controller --since=30m
```

#### 3. 实例类型选择问题

**症状**：配置了意料之外的实例类型

**解决方法**：
- 检查 NodePool 要求
- 验证 Pod 资源请求
- 检查可用区约束

```bash
# Check NodePool requirements
kubectl get nodepool <name> -o yaml

# Check pod resource requests
kubectl describe pod <name>

# Check node information
kubectl describe node <name>
```

### 调试工具

```bash
# Check Karpenter version
kubectl get deployment -n karpenter karpenter -o jsonpath="{.spec.template.spec.containers[0].image}"

# Check Karpenter logs
kubectl logs -n karpenter -l app.kubernetes.io/name=karpenter -c controller

# Check NodePool list
kubectl get nodepools

# Check EC2NodeClass list
kubectl get ec2nodeclasses

# Check events
kubectl get events --sort-by='.lastTimestamp'

# Inspect the installed chart version and values before any optional log-level change.
helm list --namespace karpenter --filter '^karpenter$'
helm get values karpenter --namespace karpenter
kubectl get nodeclaims -o wide
```

## 结论

Karpenter 会根据工作负载和基础设施约束自动配置节点并管理节点生命周期。它可以改善容量管理，但可用性、性能和成本方面的效果仍需针对具体工作负载进行验证。

本文介绍了 Karpenter 的基本概念、安装方法、NodePool 和 EC2NodeClass 配置、中断处理、各类集成、与 Amazon EKS 的集成、最佳实践和故障排查。

使用 Karpenter 可以简化集群管理、优化资源利用率并降低成本。尤其是在 Amazon EKS 这类云托管 Kubernetes 环境中，可以充分发挥 Karpenter 的优势。

### 后续步骤

- 使用 Karpenter 实施成本优化策略
- 为各种工作负载类型配置 NodePool
- 设计混合式集群架构
- 将 Karpenter 与其他 Kubernetes 工具集成
- 制定高级节点生命周期管理策略

## 参考资料

- [Karpenter 官方文档](https://karpenter.sh/)
- [Karpenter AWS Provider 仓库](https://github.com/aws/karpenter-provider-aws)
- [Amazon EKS Workshop - Karpenter](https://www.eksworkshop.com/docs/autoscaling/compute/karpenter/)
- [AWS 博客 - Karpenter](https://aws.amazon.com/blogs/aws/introducing-karpenter-an-open-source-high-performance-kubernetes-cluster-autoscaler/)
- [Karpenter 最佳实践](https://aws.github.io/aws-eks-best-practices/karpenter/)
- [Karpenter GitHub 发布版本](https://github.com/aws/karpenter-provider-aws/releases)
- [AWS 最新消息 - Karpenter 支持 ARC Zonal Shift](https://aws.amazon.com/about-aws/whats-new/2026/05/karpenter-arc-zonal-shift/)
- [AWS 最新消息 - Amazon EKS Managed Node Group 支持预热池](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-eks-managed-node-groups-ec2-warm-pools/)

## 测验

要检验你在本章中学到的内容，请尝试[主题测验](../quizzes/autoscaling/06-karpenter-quiz.md)。

本次修订经核实的主要参考资料：[兼容性](https://karpenter.sh/v1.14/upgrading/compatibility/)、[NodePool](https://karpenter.sh/v1.14/concepts/nodepools/)、[EC2NodeClass](https://karpenter.sh/v1.14/concepts/nodeclasses/)、[中断处理](https://karpenter.sh/v1.14/concepts/disruption/)、[支持策略](https://github.com/aws/karpenter-provider-aws/blob/main/SUPPORT.md)、[固定版本的 Helm values](https://github.com/aws/karpenter-provider-aws/blob/v1.14.1/charts/karpenter/values.yaml)、[就绪污点](https://github.com/kubernetes-sigs/karpenter/commit/05431485c90c76a3a662b678a46c1a8da330038d)、[固定版本的 DRA 选项](https://github.com/kubernetes-sigs/karpenter/blob/6e7eab7a0f48/pkg/operator/options/options.go)、[EKS 节点 IAM](https://docs.aws.amazon.com/eks/latest/userguide/create-node-role.html)、[Fargate profile](https://docs.aws.amazon.com/eks/latest/userguide/fargate-profile.html)。
