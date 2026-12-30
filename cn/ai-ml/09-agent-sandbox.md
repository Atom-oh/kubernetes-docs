# EKS 上的 Agent Sandbox：面向 AI Agent 的隔离、有状态运行时

> **支持的版本**：Agent Sandbox v1.0.6（API `v1beta1`）、Python SDK `k8s-agent-sandbox` 1.0.6、支持 `cpuOptions.nestedVirtualization` 的 Karpenter v1.13.0+
> **最后更新**：2026 年 12 月 19 日

[Agent Sandbox](https://github.com/kubernetes-sigs/agent-sandbox)（`kubernetes-sigs/agent-sandbox`）是 Kubernetes SIG Apps 的一个子项目，增加了一个 `Sandbox` 自定义资源和控制器，用于管理**隔离的、有状态的单例工作负载**。Sandbox 是一个 Pod，具有稳定的标识、可选的持久化存储和生命周期控制（过期、暂停和恢复）；这些特性并非 Deployment 和 StatefulSet 能直接建模的。典型使用者包括执行 LLM 生成代码的 AI Agent、强化学习（RL）rollout、Notebook 和按用户隔离的开发环境。

本章说明截至标签 `v1.0.6` 的 API，以及在 Amazon EKS 上运行时有哪些变化：运行时隔离选项、Amazon VPC CNI 下默认 NetworkPolicy 的行为、路由器的私有访问方式，以及 IAM。

> 本章中的事实来自上游 `v1.0.6` 标签的源代码（CRD 类型、控制器、发行说明、威胁模型）、AWS 文档和 Karpenter 源代码。本章中的清单并未在 EKS 集群上实际运行；请将其视为起点，并在自己的节点和网络配置上进行测试。

---

## 1. 为什么需要新的工作负载 API

| 需求 | Deployment | StatefulSet（replicas: 1）+ Service + PVC | Sandbox |
|------|------------|------------------------------------------|---------|
| 恰好一个具有稳定名称的 Pod | 否（名称带随机后缀） | 是（`name-0`） | 是（Pod 名称 = Sandbox 名称） |
| 实例级存储，在 Pod 重启后仍保留 | 否 | 是 | 是（`volumeClaimTemplates`） |
| 停止计算但保留对象和卷 | 缩放到 0（所有副本） | 缩放到 0 | `operatingMode: Suspended` |
| 绝对过期时间 | 否 | 否 | `shutdownTime` + `shutdownPolicy` |
| 按需分配预热实例 | 否 | 否 | `SandboxWarmPool` + `SandboxClaim` |
| 对不可信代码采用安全默认设置 | 否 | 否 | `SandboxTemplate`（不挂载 SA token、托管 NetworkPolicy） |

Agent 平台通常需要数千个短期存在或大部分时间处于闲置状态的环境，每个环境由一个会话或用户拥有。将每个环境建模为大小为 1 的 StatefulSet，再加上 Service 和 PVC 虽然可行，但过期、预热池、认领延迟和隔离默认设置都需要自定义代码处理。

### 项目状态（2026 年 10 月 16 日）

| 项目 | 值 |
|------|-------|
| 仓库创建时间 | 2025 年 8 月 12 日 |
| v1.0.0 | 2026 年 8 月 28 日：移除了 `v1alpha1` 和转换 webhook；所有 CRD 仅提供 `v1beta1` |
| 最新发行版 | v1.0.15（2026 年 12 月 17 日）；自 v1.0.0 起每周发布补丁版本。本章基于 v1.0.6 |
| API 组 | `agents.x-k8s.io/v1beta1`（核心）、`extensions.agents.x-k8s.io/v1beta1`（扩展） |
| 控制器命名空间 | `agent-sandbox-system` |
| SDK | Python（`k8s-agent-sandbox`，Python ≥ 3.11）、Go（`sigs.k8s.io/agent-sandbox/clients/go/sandbox`）、TypeScript |
| 隔离 | 委托给 Pod 的 `RuntimeClass`（例如 gVisor 或 Kata Containers） |

该项目的版本为 1.0，但其 API 版本仍是 `v1beta1`。请固定发行版版本，并阅读每个发行版的“Breaking Changes / Action Required”部分；多个补丁版本（v1.0.2、v1.0.5、v1.0.6、v1.0.7）都包含需要采取的操作。

---

## 2. 架构

```mermaid
flowchart LR
    Agent[Agent / SDK client]
    Router[sandbox-router<br/>agent-sandbox-system]
    subgraph Ext[Extensions controller]
      Claim[SandboxClaim]
      Template[SandboxTemplate]
      Pool[SandboxWarmPool]
    end
    Sandbox[Sandbox]
    Pod["Pod<br/>runtimeClassName: gvisor | kata-*"]
    NP[NetworkPolicy<br/>one per template]
    PVC[PVC]

    Agent -->|create| Claim
    Claim -->|warmPoolRef| Pool
    Pool -->|sandboxTemplateRef| Template
    Pool -->|pre-creates| Sandbox
    Claim -->|adopts or cold-creates| Sandbox
    Template -->|Managed mode| NP
    Sandbox --> Pod
    Sandbox --> PVC
    Agent -->|HTTP / gRPC| Router --> Pod
```

| Kind | Group | 简称 | 作用 |
|------|-------|-----------|------|
| `Sandbox` | `agents.x-k8s.io` | `sandbox` | 一个具有稳定标识的 Pod，可选 PVC 和无头 Service，并支持生命周期管理和暂停 |
| `SandboxTemplate` | `extensions.agents.x-k8s.io` | `sandboxtemplate` | 可复用蓝图及平台策略（NetworkPolicy、环境变量和卷注入规则） |
| `SandboxWarmPool` | `extensions.agents.x-k8s.io` | `swp` | 根据模板保留 N 个未认领且就绪的 Sandbox；提供供 HPA 使用的 scale 子资源 |
| `SandboxClaim` | `extensions.agents.x-k8s.io` | `sandboxclaim` | 从预热池请求一个 Sandbox；认领后拥有该 Sandbox |

支持组件：

- **sandbox-router**（可选）：Go HTTP 反向代理（`registry.k8s.io/agent-sandbox/sandbox-router-go`），根据 `X-Sandbox-ID` 标头进行路由，或在使用 `--path-routing-prefix` 时根据 URL 路径进行路由。从 v1.0.2 起，其清单位于 `agent-sandbox-system` 中，并支持 Ed25519 作用域令牌（v2），令牌绑定到 Sandbox UID、端口、方法和路径。
- **sandboxd**：Sandbox 内部的运行时守护进程（在 `:8080` 提供 REST 文件系统服务，在 `:9090` 提供 gRPC `ProcessService`），SDK 可用它执行命令、操作文件和运行交互式进程。

---

## 3. 核心 `Sandbox` 资源

```yaml
apiVersion: agents.x-k8s.io/v1beta1
kind: Sandbox
metadata:
  name: py-session-42           # also the Pod name; ≤ 63 chars when spec.service is true
  namespace: agents
spec:
  podTemplate:
    metadata:
      labels:
        team.example.com/owner: data-science
    spec:
      runtimeClassName: gvisor   # isolation comes from the runtime, not from Agent Sandbox
      automountServiceAccountToken: false
      containers:
      - name: runtime
        image: <your-registry>/python-runtime:<tag>
        ports:
        - containerPort: 8888
        resources:
          requests: { cpu: 250m, memory: 512Mi }
          limits:   { cpu: "1",  memory: 1Gi }
  volumeClaimTemplates:          # immutable after creation
  - metadata:
      name: workspace
    spec:
      accessModes: [ReadWriteOnce]
      storageClassName: gp3
      resources:
        requests:
          storage: 5Gi
  service: true                  # create a headless Service named after the Sandbox
  operatingMode: Running         # or Suspended
  shutdownTime: "2026-10-14T00:00:00Z"
  shutdownPolicy: Delete         # default Retain
```

`v1beta1` 中的字段行为：

| 字段 | 行为 |
|-------|----------|
| `podTemplate` | 必填。标签和注解会传递给 Pod，但 `agents.x-k8s.io/` 和 `extensions.agents.x-k8s.io/` 下由系统保留的键除外；控制器会过滤这些键。 |
| `volumeClaimTemplates` | 为每个 Sandbox 创建 PVC。创建后不可变（CEL 规则）。 |
| `service` | 未设置：不创建新 Service（为保持向后兼容而保留现有 Service）。`true`：创建一个以 Sandbox 命名的无头 Service。`false`：移除 Service。 |
| `operatingMode` | `Running`（默认值）会保留 Pod；`Suspended` 会删除 Pod，但保留 Sandbox 对象及其 PVC。 |
| `shutdownTime` | 绝对过期时间。到达该时间后，Pod 和 Service 会被删除。 |
| `shutdownPolicy` | `Retain`（默认值）会保留 Sandbox 对象，并将其状态设为 `Ready=False, reason=SandboxExpired`；`Delete` 会将其删除。 |

状态条件遵循 Gateway API 约定：

| 条件 | 含义 |
|-----------|---------|
| `Ready` | 仅当 Pod 正在运行且就绪并具有 IP 时为 True（如果需要 Service，还要求 Service 存在）。False 的原因包括 `DependenciesNotReady`、`SandboxSuspended`、`SandboxExpired`、`InvalidConfiguration`、`ReconcilerError`。 |
| `Suspended` | 表示暂停进度：先为 `PodTerminating`，然后为 `PodTerminated`；恢复运行后为 `NotSuspended`。 |
| `PodScheduled` | 镜像 Pod 的 `PodScheduled` 条件（例如 `Unschedulable`），因此无需读取 Pod。 |
| `Finished` | Pod 达到 `Succeeded` 或 `Failed` 时设置。 |

`status` 还包含 `serviceFQDN`、`podIPs` 和 `nodeName`。

> **v1.0.6 需要采取的操作**：现在新增的 CEL 规则会拒绝名称超过 63 个字符且 `spec.service` 为 `true` 的 Sandbox（Service 名称必须是 DNS-1035 标签）。现有对象也不例外，因此此类 Sandbox 的每次更新（包括状态更新）都会失败，直到你取消设置 `spec.service`，或使用较短名称重新创建它。

---

## 4. 扩展：模板、预热池和认领

### SandboxTemplate：平台策略所在之处

```yaml
apiVersion: extensions.agents.x-k8s.io/v1beta1
kind: SandboxTemplate
metadata:
  name: python-gvisor
  namespace: agents
spec:
  podTemplate:
    metadata:
      annotations:
        karpenter.sh/do-not-disrupt: "true"   # optional: keep consolidation away from live sessions
    spec:
      runtimeClassName: gvisor
      containers:
      - name: python-runtime
        image: <your-registry>/python-runtime-sandbox:<tag>
        ports:
        - containerPort: 8888
        readinessProbe:
          httpGet: { path: "/", port: 8888 }
          periodSeconds: 1
        resources:
          requests: { cpu: 250m, memory: 512Mi, ephemeral-storage: 512Mi }
          limits:   { cpu: "1",  memory: 1Gi }
  networkPolicyManagement: Managed      # default
  # networkPolicy: omitted -> controller applies its secure default (section 6)
  envVarsInjectionPolicy: Disallowed    # default; Allowed | Overrides
  volumeClaimTemplatesPolicy: Disallowed  # default; Allowed | Overrides
```

通过模板创建的 Sandbox（由预热池或认领创建）会应用以下安全默认设置：

- 如果 PodSpec 未设置 `automountServiceAccountToken`，控制器会将其设为 `false`。
- 在 `networkPolicyManagement: Managed`（默认值）模式下，控制器会为每个模板创建**一个共享的 NetworkPolicy**。编辑其规则会改变该模板下所有现有和未来 Sandbox 的策略执行效果。
- 除非模板允许，否则 Claim 不能注入环境变量或卷模板。

直接创建的 `Sandbox` 不会获得这些默认设置。如果用户可能直接创建 `Sandbox` 对象，请使用准入控制（ValidatingAdmissionPolicy、Kyverno 或 Gatekeeper）；或者只授予用户针对 `SandboxClaim` 的 RBAC 权限。

### SandboxWarmPool：预创建容量

```yaml
apiVersion: extensions.agents.x-k8s.io/v1beta1
kind: SandboxWarmPool
metadata:
  name: python-gvisor-pool
  namespace: agents
spec:
  replicas: 10                 # default 1; scale subresource, so an HPA can own it
  sandboxTemplateRef:
    name: python-gvisor
  updateStrategy:
    type: OnReplenish          # default; Recreate replaces stale unclaimed Sandboxes at once
```

当模板的蓝图发生变化时，未认领的 Sandbox 会变为过时状态。`OnReplenish` 只会在这些 Sandbox 被认领或删除时替换它们；`Recreate` 会立即删除它们。已经认领的 Sandbox 不会受到影响，因为其所有权已经转移给 Claim。

### SandboxClaim：Agent 会话请求的内容

```yaml
apiVersion: extensions.agents.x-k8s.io/v1beta1
kind: SandboxClaim
metadata:
  name: session-7f3a
  namespace: agents
spec:
  warmPoolRef:
    name: python-gvisor-pool
  lifecycle:
    shutdownTime: "2026-10-13T12:00:00Z"
    shutdownPolicy: Delete       # Delete | DeleteForeground | Retain (default)
    ttlSecondsAfterFinished: 600
```

- Claim 会从预热池认领一个就绪的 Sandbox。如果没有预热候选项在 `--sandbox-claim-warm-candidate-grace-period`（默认值为 `2s`，在 v1.0.6 中新增）指定的时间内报告 Pod IP，系统就会改为冷启动创建一个 Sandbox。
- 设置 `spec.env` 或 `spec.volumeClaimTemplates` 会始终触发冷启动，因为这些值必须在创建 Pod 之前就已存在。
- `additionalPodMetadata` 标签必须使用允许的域名（默认值为 `sandbox.users.io`，可通过 `agent-sandbox-config` ConfigMap 配置）。
- `status.sandbox` 会报告已绑定 Sandbox 的 `name`、`podIPs` 和 `serviceFQDN`。

---

## 5. 在 EKS 上进行隔离：选择 RuntimeClass

Agent Sandbox 是一个编排器。其威胁模型指出，应通过使用 `runtimeClassName` 在更强的运行时下运行 Pod 来缓解容器逃逸风险；最好在 `SandboxTemplate` 中设置该字段，避免用户将其移除。使用默认的 `runc` 时，LLM 生成的代码与节点上的所有其他 Pod 共享节点内核。

| EKS 上的选项 | 隔离边界 | 节点要求 | 说明 |
|---------------|-------------------|-------------------|-------|
| `runc`（默认值） | Linux 命名空间和 cgroups | 任意 | 不足以保护共享节点上的不可信代码 |
| gVisor（`runsc`） | 用户空间应用内核 | 安装 `runsc` 和 `containerd-shim-runsc-v1`，并在 containerd 中注册处理程序 `runsc` | 可在普通虚拟化实例上运行；部分系统调用和工作负载的行为有所不同，因此请进行测试 |
| Kata Containers | 每个 Pod 一个轻量级 VM | 硬件虚拟化：裸金属（`*.metal`）实例或启用了嵌套虚拟化的实例 | 这些选项中隔离边界最强；每个 Pod 的开销较高 |
| 每个租户使用专用节点 | EC2 实例 | 污点、容忍度和节点选择器 | 可与 gVisor 或 Kata 结合使用 |

EKS 特定要点：

- **EKS Auto Mode**：AWS 选择 AMI 并负责容器运行时；实例无法通过 SSH 访问，因此无法在其中添加 `runsc` 或 Kata。对于 Sandbox 节点池，请使用托管节点组、自管理节点，或使用自定义 AMI 或用户数据的 Karpenter。
- **gVisor**：在自定义 AMI 中或启动时安装二进制文件，并注册运行时处理程序。在 AL2023 上，nodeadm 的 `NodeConfig` 支持在 `spec.containerd.config` 中内联 TOML。containerd 1.x 使用配置版本 2（`plugins."io.containerd.grpc.v1.cri"`），而 2.x 使用版本 3（`plugins."io.containerd.cri.v1.runtime"`），因此编写运行时配置段之前，请先检查 AMI 上的 `containerd --version`。
- **Kata 和嵌套虚拟化**：EC2 在 M7i、M7i-flex、M8i、M8id、M8i-flex、C7i、C7i-flex、C8i、C8id、C8i-flex、R7i、R7iz、R8i、R8id、R8i-flex、X8i、I7i 和 I7ie 上支持嵌套虚拟化（以 KVM 或 Hyper-V 作为 L1），通过 CPU 选项 `NestedVirtualization=enabled` 启用。
  - Karpenter v1.13.0 及更高版本在 `EC2NodeClass` 上提供 `spec.cpuOptions.nestedVirtualization: enabled`，并会筛选出报告支持 `nested-virtualization` 的实例类型。
  - 对于托管节点组，在用户报告启动模板设置已生效后，containers-roadmap 请求（[#2784](https://github.com/aws/containers-roadmap/issues/2784)）于 2026 年 10 月 12 日以已完成状态关闭。依赖此功能之前，请在测试节点上确认它生效（`grep -cE 'vmx|svm' /proc/cpuinfo`）。
- **Fargate** 会在各自独立的 VM 中运行每个 Pod，但 VPC CNI 无法为 Fargate Pod 应用网络策略，因此模板托管的 NetworkPolicy 在那里不会生效。选择 Fargate 前，请查看其注意事项。

将 RuntimeClass 绑定到准备好的节点，确保 Sandbox Pod 绝不会调度到缺少相应处理程序的节点：

```yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: gvisor
handler: runsc
scheduling:
  nodeSelector:
    sandbox.example.com/runtime: gvisor
  tolerations:
  - key: sandbox.example.com/untrusted
    operator: Exists
    effect: NoSchedule
---
# Karpenter: a NodeClass for Kata nodes on nested-virtualization instances
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: kata-nested
spec:
  cpuOptions:
    nestedVirtualization: enabled   # Karpenter >= v1.13.0
  # amiSelectorTerms, role, subnetSelectorTerms, securityGroupSelectorTerms,
  # and user data that installs Kata are omitted here.
```

---

## 6. EKS 上的网络

### 托管默认策略的作用

当模板未设置 `networkPolicy` 且保留 `Managed` 模式时，控制器会生成以下策略（来自 v1.0.6 中的 `buildDefaultNetworkPolicySpec`）：

| 方向 | 规则 |
|-----------|------|
| 入站 | 仅允许来自 `agent-sandbox-system` 命名空间中带有 `app: sandbox-router` 标签的 Pod |
| 出站（IPv4） | `0.0.0.0/0`，排除 `10.0.0.0/8`、`172.16.0.0/12`、`192.168.0.0/16`、`169.254.0.0/16` |
| 出站（IPv6） | `::/0`，排除 `fc00::/7`、`fe80::/10` |
| DNS | 不允许：CoreDNS 使用私有 IP，代码注释说明这是有意为之，用于阻止内部服务发现 |

对 EKS 的影响：

1. **执行策略需要策略引擎。** 在 Amazon VPC CNI 插件中启用网络策略（版本 1.21.0 或更高版本，`enableNetworkPolicy: "true"`）。在 Auto Mode 下，在 `kube-system` 中的 `amazon-vpc-cni` ConfigMap 里设置 `enable-network-policy-controller: "true"`；NodeClass 的 `networkPolicy` 设置为可选。未启用策略执行时，NetworkPolicy 对象虽然存在，但不会阻止任何流量。
2. **默认情况下无法解析公共主机名。** Agent 在执行 `pip install` 或按名称调用公共 API 时会失败，除非允许 DNS，或为 Pod 配置其他解析器。
3. **私有地址范围列表并不等同于你的 VPC 地址规划。** 请检查默认规则允许访问哪些地址：
   - 不属于 RFC1918 的 VPC CIDR（例如用于 VPC CNI 自定义网络的 `100.64.0.0/10` 辅助 CIDR）**不会**被排除。
   - 在 IPv4 集群中，IMDS（`169.254.169.254`）和 Route 53 Resolver（`169.254.169.253`）会被阻止，这是有意为之。EKS Pod Identity Agent（`169.254.170.23`）也会被阻止，因此默认策略下无法使用 Pod Identity 凭证。
   - 在 **IPv6 集群**中，VPC CNI 会忽略 IPv4 规则，只执行 IPv6 规则。IMDS、Resolver 和 Pod Identity Agent 的 IPv6 地址（`fd00:ec2::254`、`fd00:ec2::253`、`fd00:ec2::23`）属于 `fc00::/7`，因此会被阻止。不过，Pod 和节点地址是来自 VPC IPv6 CIDR 的全局单播地址，而 `::/0` 规则允许这些地址。
   - 同样在 IPv6 集群中，VPC CNI 仅对 Pod 的主接口（`eth0`）应用策略。如果启用了 IPv4 出站（`ENABLE_V4_EGRESS=true`），IPv4 流量会通过一个额外接口发出，该接口不受任何策略过滤，包括发往 `169.254.169.254` 和 RFC1918 地址的流量。如果 Sandbox 节点不需要 IPv4 出站，请将其禁用，并将 IMDS 跳数限制保持为 1。
   - VPC 接口端点使用私有 IP，因此会被阻止。任何 AWS API 调用都会经由 NAT 发往公共端点。
4. **集群内直连会被阻止。** 入站仅允许路由器，因此在集群内模式下使用 SDK（Service DNS 或 Pod IP）的 Agent Pod 需要显式配置针对其命名空间的入站规则。

对于 VPC 使用 `10.0.0.0/16` 以及 `100.64.0.0/16` Pod CIDR 的 IPv4 集群，自定义策略可能如下所示。该策略仅允许访问 CoreDNS 进行 DNS 查询，允许 Agent 命名空间直接连接，并从公共出站流量中排除所有 VPC 地址范围：

```yaml
spec:
  networkPolicyManagement: Managed
  networkPolicy:
    ingress:
    - from:
      - namespaceSelector:
          matchLabels: { kubernetes.io/metadata.name: agent-sandbox-system }
        podSelector:
          matchLabels: { app: sandbox-router }
      - namespaceSelector:
          matchLabels: { kubernetes.io/metadata.name: agent-orchestrator }
      ports:
      - { protocol: TCP, port: 8888 }
    egress:
    - to:
      - namespaceSelector:
          matchLabels: { kubernetes.io/metadata.name: kube-system }
        podSelector:
          matchLabels: { k8s-app: kube-dns }
      ports:
      - { protocol: UDP, port: 53 }
      - { protocol: TCP, port: 53 }
    - to:
      - ipBlock:
          cidr: 0.0.0.0/0
          except: [10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 169.254.0.0/16, 100.64.0.0/10]
```

允许 CoreDNS 后，Sandbox 可以解析内部 Service 名称。如果这会带来问题，请继续阻止 DNS，并为 Pod 指定一个明确的解析器（设置 `dnsPolicy: None`，并将 `dnsConfig.nameservers` 指向一个在出站规则允许范围内可访问、由你控制的解析器）。如果要按 FQDN 设置出站允许列表，请使用支持此功能的 CNI 或代理；Kubernetes NetworkPolicy 仅匹配 IP 地址块和选择器。VPC CNI 在所有策略中对每个 CIDR 最多计数 24 种端口/协议组合。

### 暴露路由器

上游 SDK 示例包含一种“Gateway mode”，通过公共云负载均衡器转发流量。在 EKS 上，应保持数据平面私有：

| 调用方 | 路径 |
|--------|------|
| 同一集群中的 Agent | 通过 SDK 集群内模式直接访问 Pod（添加上述入站规则），或通过端口 8080 上的 `sandbox-router-svc` ClusterIP Service |
| 开发者笔记本电脑或 CI | SDK 隧道模式（使用 `kubectl port-forward` 转发到路由器 Service） |
| 浏览器或外部客户端 | CloudFront → CloudFront VPC origin → **内部** ALB → 路由器 Service。内部 ALB 的安全组仅允许 CloudFront VPC origin 安全组或 CloudFront 托管前缀列表；除了 CloudFront，路径中的任何组件都不会面向互联网。 |

路由器的默认授权器是 `AllowAll`。其威胁模型指出，如果未配置授权器，拒绝 `X-Sandbox-Pod-IP` 中指向本地和元数据 IP 的字面量是唯一的 SSRF 防护措施。在集群外暴露路由器之前，请启用作用域令牌 v2 授权（Ed25519，绑定到 Sandbox UID、端口、方法和路径；v2 会拒绝 Pod IP 覆盖），并在 ALB 或 Envoy 层强制执行速率和连接限制；路由器本身不会对 WebSocket 执行这些限制。

---

## 7. IAM 和凭证

- 保持 `automountServiceAccountToken: false`（模板默认值）。能够使用令牌访问 Kubernetes API 的 Agent 可能会尝试提升权限。
- 默认情况下，不要向 Sandbox Pod 提供 AWS 凭证。在 IPv4 集群中，托管策略会阻止访问 IMDS 和 Pod Identity Agent，但 IPv6 集群的 IPv4 出站路径不适用此规则（第 6 节）；请在 Sandbox 节点上要求使用 IMDSv2，并将跳数限制设为 1，作为第二道防线。
- 如果 Sandbox 必须调用 AWS，请使用专用的 ServiceAccount，为其分配尽可能精简的角色，将其限制在一个命名空间内，并有意修改 NetworkPolicy（Pod Identity 需要访问 `169.254.170.23/32` 上的 80 端口，IPv6 集群则需要访问 `fd00:ec2::23/128`；IRSA 需要区域 STS 端点）。请将此项记录为策略例外。
- 仅授予最终用户在其命名空间中使用 `SandboxClaim` 的 RBAC 权限。`SandboxTemplate` 和 `SandboxWarmPool` 由平台团队管理。

---

## 8. 安装和升级

```bash
export VERSION=v1.0.6
# Core + extensions (recommended; works with Argo CD / Flux as plain manifests)
kubectl apply -f "https://github.com/kubernetes-sigs/agent-sandbox/releases/download/${VERSION}/sandbox-with-extensions.yaml"

kubectl get crd sandboxes.agents.x-k8s.io \
  sandboxclaims.extensions.agents.x-k8s.io \
  sandboxtemplates.extensions.agents.x-k8s.io \
  sandboxwarmpools.extensions.agents.x-k8s.io
kubectl -n agent-sandbox-system get deploy agent-sandbox-controller

# Optional router: apply the manifests from sandbox-router/deploy/ at the same tag,
# and pin the image to registry.k8s.io/agent-sandbox/sandbox-router-go:${VERSION}
```

- 每个标签对应的发行资产：`sandbox.yaml`（核心）、`extensions.yaml`、`sandbox-with-extensions.yaml`。控制器和路由器镜像会以对应的 `v1.0.x` 标签发布到 `registry.k8s.io/agent-sandbox/`。
- 仓库中提供 Helm Chart（`helm/`，v1.0.6 对应的 Chart 版本为 0.1.2），可从检出目录安装（`helm install agent-sandbox ./helm/`）。没有发布 Chart 仓库。
- **从早于 v0.5.0 的版本升级**：不支持直接升级到 v1.x。请先升级到 v0.5.2 或更高版本，将已存储对象迁移到 `v1beta1`，确认每个 CRD 的 `status.storedVersions` 只列出 `v1beta1`，然后再升级。Helm 用户应在执行 `helm upgrade` 前应用 `helm/crds/`。
- 自 v1.0.0 起的其他需采取的操作：
  - v1.0.0 停止写入 `agents.x-k8s.io/pod-name` 注解；请改用 `.metadata.name`。
  - v1.0.2 将路由器清单从 `default` 移至 `agent-sandbox-system`，并更改了 Go `Authorizer` 接口。
  - v1.0.6 新增了 63 个字符的名称规则，并更改了作用域令牌 v2 和 `proxy.Lookup` 的契约。
- 卸载：删除 CRD 会级联删除集群中的每个 Sandbox、Claim、模板和预热池。请先列出这些资源。

---

## 9. 使用 Python SDK

```bash
pip install k8s-agent-sandbox==1.0.6
```

```python
from k8s_agent_sandbox import SandboxClient
from k8s_agent_sandbox.models import SandboxLocalTunnelConnectionConfig

# Tunnel mode: port-forward to sandbox-router-svc in agent-sandbox-system
client = SandboxClient(connection_config=SandboxLocalTunnelConnectionConfig())

sandbox = client.create_sandbox(warmpool="python-gvisor-pool", namespace="agents")
try:
    result = sandbox.commands.run("python -c 'print(2 + 2)'")
    print(result.stdout)
finally:
    sandbox.terminate()
```

- `create_sandbox` 会针对指定的预热池创建 `SandboxClaim`。传入 `env=` 会触发冷启动。
- 对于可安全重试的工作流，请传入稳定的 `claim_name` 并设置 `adopt_existing=True`；此时遇到 `409 Conflict` 会认领现有 Claim。`shutdown_after_seconds` 会设置过期时间，避免客户端崩溃后残留 Sandbox。
- 其他连接配置：`SandboxInClusterConnectionConfig`（旧版运行时；优先使用 Pod IP，其次使用集群 DNS）、`SandboxdInClusterConnectionConfig`（自 v1.0.6 起支持 `in-cluster-service` 和 `in-cluster-pod-ip` 模式）、`SandboxDirectConnectionConfig`（显式 URL，可选 mTLS），以及用于 asyncio 的 `AsyncSandboxClient`。
- 仓库中的集成包括 LangChain、OpenAI Agents、Deep Agents、NVIDIA NeMo Gym、Gymnasium 和 Ray RLlib 示例，以及一个 MCP 服务器。

---

## 10. 大规模运行

| 关注事项 | 建议 |
|---------|-----------|
| Claim 延迟 | 根据需求确定预热池规模；按 `launch_type`（预热或冷启动）监控 `agent_sandbox_claim_controller_startup_latency_ms`。如果 IPAM 较慢的集群中冷启动回退次数激增，请调高 `--sandbox-claim-warm-candidate-grace-period`。 |
| 预热池规模 | 监控 `agent_sandbox_warmpool_size`（按预热池和就绪状态划分）及 `agent_sandboxes` 指标。预热池的 scale 子资源允许 HPA 或 KEDA 控制 `replicas`。 |
| API server 负载 | 批量补充预热池会与 Claim 争用资源。项目文档提供了 APF `FlowSchema`/`PriorityLevelConfiguration` 清单，以及 Helm Chart 中 `controller.*` 下提供的控制器标志（`--api-connections`、`--sandbox-warm-pool-replenish-delay`、写入后延窗口）。 |
| 节点整合 | Karpenter 可能会整合承载闲置预热 Pod 或活动会话的节点。在模板的 Pod 元数据中为会话 Pod 添加 `karpenter.sh/do-not-disrupt: "true"`，并为 Sandbox 节点使用独立的 NodePool。 |
| 暂停和恢复 | `Suspended` 会删除 Pod 并保留 PVC。EBS 卷属于特定可用区，因此恢复后的 Pod 必须调度到该卷所在的 AZ；请确保那里有足够容量，或使用符合恢复模式的存储类。 |
| 清理 | 始终为 Claim 设置 `shutdownTime`（或在 SDK 中设置 `shutdown_after_seconds`）和 `ttlSecondsAfterFinished`；`Retain` 会留下对象供检查。 |
| 资源滥用 | 在模板中设置 requests 和 limits，并在每个租户命名空间中配置 `LimitRange` 和 `ResourceQuota`。 |

---

## 11. 适用场景

| 场景 | 建议 |
|-----------|----------------|
| 在 EKS 上自托管、为每个会话运行不可信代码的 Agent 平台 | 使用 Agent Sandbox 和模板、gVisor 或 Kata 节点，以及私有路由器 |
| 需要数千个短期隔离环境的 RL 或评估 rollout | 使用 Agent Sandbox 预热池；遵循项目的性能调优和 APF 指南 |
| 少量长期运行且具有稳定名称的单 Pod 服务 | StatefulSet 可能更简单；需要过期或暂停功能时，Agent Sandbox 会更有帮助 |
| 不想负责代码执行运行时和节点的运维 | 考虑托管代码执行服务（例如 Amazon Bedrock AgentCore Code Interpreter），并根据需求比较其隔离、网络和数据驻留模型 |

### 生产前检查清单

- [ ] 已固定发行版（`v1.0.6`），并在升级前审阅每个发行版的需采取操作
- [ ] 每个模板都设置了 `runtimeClassName`；RuntimeClass 为准备好的节点配置了 `scheduling`
- [ ] 用户仅拥有 `SandboxClaim` 的 RBAC 权限；已限制直接创建 `Sandbox`，或通过准入策略进行校验
- [ ] 已启用 VPC CNI 网络策略执行，并使用探测 Pod 进行测试（DNS、IMDS、VPC CIDR、其他 Sandbox）；在 IPv6 集群中也已检查 IPv4 出站路径
- [ ] 出站例外涵盖每个 VPC CIDR，包括非 RFC1918 地址范围和 IPv6 地址范围
- [ ] 仅能通过私有方式访问路由器；已启用作用域令牌 v2 授权
- [ ] 每个 Claim 都设置了 `shutdownTime` 或 SDK 过期时间；每个命名空间都配置了配额
- [ ] 已抓取控制器和预热池指标并配置告警

---

## 参考资料

- [kubernetes-sigs/agent-sandbox](https://github.com/kubernetes-sigs/agent-sandbox) 和[文档站点](https://agent-sandbox.sigs.k8s.io/docs/)
- [v1.0.6 发行版](https://github.com/kubernetes-sigs/agent-sandbox/releases/tag/v1.0.6) · [v1.0.0 发行版](https://github.com/kubernetes-sigs/agent-sandbox/releases/tag/v1.0.0) · [路线图](https://github.com/kubernetes-sigs/agent-sandbox/blob/main/roadmap.md)
- [威胁模型（v1.0.6）](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.6/docs/security/threat_model.md)
- [CRD 类型：Sandbox](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.6/api/v1beta1/sandbox_types.go) · [扩展](https://github.com/kubernetes-sigs/agent-sandbox/tree/v1.0.6/extensions/api/v1beta1) · [默认 NetworkPolicy](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.6/extensions/controllers/sandboxtemplate_controller.go)
- [Python SDK README（v1.0.6）](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.6/clients/python/agentic-sandbox-client/README.md) · [指标](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.6/docs/metrics.md)
- [Amazon EC2 嵌套虚拟化](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/amazon-ec2-nested-virtualization.html)
- [使用 Kubernetes 网络策略限制 Pod 流量（Amazon EKS）](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
- [gVisor 安装](https://gvisor.dev/docs/user_guide/install/) · [Kata Containers](https://katacontainers.io/)
- 相关章节：[EKS 上的 Agentic AI 平台](03-agentic-ai-platform.md) · [LLM Gateway](08-llm-gateway.md) · [Pod 安全标准](../security/03-pod-security-standards.md)
