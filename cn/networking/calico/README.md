# Calico 深入解析：Kubernetes 网络与策略

> **示例基准版本**：Calico Open Source 3.32.2
>
> **最后审核日期**：2026 年 12 月 19 日
>
> **最新版本**：Calico 3.33.1 于 2026 年 11 月 16 日发布，是最新的 Open Source 版本，经过 Kubernetes 1.35–1.37 测试。
>
> 本系列中的命令仍固定使用 3.32.2，其测试范围为 1.34–1.36。这些示例尚未针对 3.33.1 验证。选择版本前，请查阅 [3.33.1 发行说明](https://github.com/projectcalico/calico/releases/tag/v3.33.1)和[当前要求](https://docs.tigera.io/calico/latest/getting-started/kubernetes/requirements)。这并不意味着我们保证 `3.29+ / Kubernetes 1.28+` 能够无限期兼容。

## 概述

Calico 为 Kubernetes 提供网络和网络策略，并根据部署方式及产品版本提供额外的主机和 VM 功能。本系列涵盖架构、封装与路由、BGP、策略、eBPF、EKS 集成和运维。请依据[当前要求](https://docs.tigera.io/calico/latest/getting-started/kubernetes/requirements)选择配置，而不要采用没有注明日期的成熟度或资源使用排名。

### 2026 年 7 月：面向 Kubernetes 上 VM 的 Calico

Tigera 的[官方公告](https://www.tigera.io/news/tigera-launches-ebpf-powered-calico-for-vms-on-kubernetes-vm-migration-that-doesnt-require-rebuilding-the-network/)日期为 **2026 年 7 月 23 日**。公告介绍了 VMware 迁移所需的 VM/容器网络、IP 连续性、L2 网桥扩展、策略和可观测性。这是产品公告，并不意味着所有宣传的功能都包含在 Calico Open Source 中。请核实具体版本、拓扑和功能状态：[Enterprise 3.23 发行说明](https://docs.tigera.io/calico-enterprise/latest/release-notes/)仍将 KubeVirt 实时迁移标记为技术预览。营销宣传中的可用性不会消除这项特定功能的限制。

## 兼容性与功能边界

- Calico 3.32.2 于 2026 年 8 月 30 日发布，经过 Kubernetes 1.34–1.36 测试。较新的 3.33.1 版本经过 Kubernetes 1.35–1.37 测试；仅凭 Kubernetes 1.37 可用，并不能证明本文固定使用 3.32.2 的示例与之兼容。
- 一般的 Linux 要求为内核 5.10 或更高版本，并包含所需模块。有关受支持的架构、供应商回移补丁和个别功能的更高要求，请参阅 eBPF 指南。
- Linux 数据平面包括 iptables、nftables 和 eBPF。默认设置取决于安装程序和平台；目前自行管理的 kubeadm Operator 安装可能默认使用 eBPF。我们不保证所有功能都完全等同。
- [Calico for Windows](https://docs.tigera.io/calico/latest/getting-started/kubernetes/windows-calico/limitations) 支持指定的 IPv4 VXLAN 和 BGP 配置，但不支持 Linux eBPF、IPIP、IPv6/双栈、WireGuard 或所有 Linux 策略功能。
- Open Source 包含分层策略、Goldmane 流聚合和 Whisker UI。DNS/FQDN 策略、应用层策略及其他高级功能的版本边界，请参阅[产品对比](https://docs.tigera.io/calico/latest/about/calico-product-editions)。

## Calico 与 Cilium

| 需求 | Calico | Cilium |
|---|---|---|
| Linux 数据平面 | 根据配置使用 iptables / nftables / eBPF | 使用 eBPF；适用的 L7 功能使用 Envoy |
| Kubernetes NetworkPolicy | 支持，另有 Calico 策略和策略层 | 支持，另有 Cilium 策略 |
| L7 / DNS 策略 | 请核实 Enterprise/Cloud 许可和功能状态 | 提供 HTTP 和 DNS 策略；存在特定协议的限制 |
| BGP | 在适用的网络模式中使用基于 BIRD 的路由 | 通过 BGP 控制平面通告；评估所需路由和拓扑 |
| 可观测性 | Open Source Goldmane/Whisker 和指标；付费功能会增加能力 | Hubble 和指标 |
| Windows | 支持部分配置，但限制较多 | Cilium 1.20 Agent 需要 Linux；并非 Windows 测试版数据平面 |
| kube-proxy 替代 | 可使用 eBPF 数据平面实现 | 配置后可用 |
| 多集群 / 网格 | 独立功能和集成；取决于版本 | Cluster Mesh 和可选的服务网格功能；安装后并非全部启用 |

两者都可以用于生产环境。资源使用和运维复杂度取决于规则、流量、平台和调优情况。请在目标环境中验证所需功能。不要仅仅因为两个主要 CNI 分别能在不同环境中运行，就在同一个集群安装它们。Cilium 的[版本化要求](https://github.com/cilium/cilium/blob/v1.20.1/Documentation/operations/system_requirements.rst)和本站的 [Cilium 服务网格指南](../../service-mesh/cilium-service-mesh/README.md)介绍了它的平台和网格边界。

## 架构

![Calico BGP 部署示意图，包含 Kubernetes 数据存储、可选的 Typha、Felix、confd 和 BIRD。](../../.gitbook/assets/en-networking-calico-readme-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-calico-readme-0.html)

该图展示的是 BGP 部署示意图，并非强制要求的组件布局。下方的 EKS 仅策略示例使用 Kubernetes 数据存储，并省略 BIRD/confd。“控制平面”描述的是逻辑角色，并不表示这些组件部署在 EKS 托管控制平面机器上。Typha 是独立的 Deployment，而不是每个节点上运行的进程。

| 组件 | 作用与范围 |
|---|---|
| Felix | 在工作负载节点上配置策略和适用的路由 |
| BIRD / confd | 在启用相应后端时负责 BGP 及其配置；仅策略模式下不存在 |
| Typha | 可选的数据存储更新缓存/扇出组件；Operator 会根据安装情况调整副本数，不一定是三个 |
| kube-controllers | Kubernetes 资源协调、同步和清理 |
| Calico CNI / IPAM | Calico 负责网络时管理接口和 Pod 地址；在 EKS 示例中，这些角色仍由 Amazon VPC CNI/IPAM 承担 |
| Calico API server | 在默认模型中，通过内部 CRD 提供聚合的 `projectcalico.org/v3` API；原生 v3 CRD 是单独的技术预览 |

请参阅[架构参考](https://docs.tigera.io/calico/latest/reference/architecture/overview)，并检查实际渲染出的工作负载，以确认启用了哪些组件。本指南使用 Kubernetes API 数据存储；基于 etcd 的设计有独立的安装要求和功能限制。

## 网络模式与 MTU

| 模式 | 封装与路由 | IPv4 底层网络 MTU 为 1500 字节时的 Pod MTU 示例 |
|---|---|---|
| IPIP | IPv4-in-IPv4，通常通过 BGP 分发路由 | 1480 |
| VXLAN | 默认使用 UDP 4789；VXLAN Pod 路由不需要 BGP | 1450 |
| 不封装 | 底层网络必须能够路由 Pod 地址；BGP 是一种分发路由的方式 | 1500 |
| CrossSubnet | 一种 IPIP 或 VXLAN 设置，仅在跨节点子网时进行封装 | 对于需要隧道的路径，仍须预留所需的隧道开销 |

这些 MTU 数值仅为示例，并非通用常量。IPv6 VXLAN 开销、巨型帧底层网络、WireGuard 和云网络路径限制都会改变计算结果。IPIP 仅支持 IPv4；在不适合使用 IPIP 的情况下，也可以使用 IPv4 VXLAN。请查阅 [MTU 配置](https://docs.tigera.io/calico/latest/networking/configuring/mtu)和[覆盖网络要求](https://docs.tigera.io/calico/latest/networking/configuring/vxlan-ipip)。仅仅支持 BGP，并不能证明底层网络上的每一跳都能路由 Pod CIDR；对于不封装的路由网络，处于同一 L2 邻接并非普遍的前提条件。选择模式前，请规划好底层网络、端口、地址族和平台。

## EKS：保留 Amazon VPC CNI 并添加 Calico 策略

本示例适用于已有受支持 Amazon VPC CNI 安装的 Linux EC2 节点。它不会替换 Pod 网络，也不是适用于 Auto Mode 或 Fargate 的安装指南。[官方 EKS 指南](https://docs.tigera.io/calico/latest/getting-started/kubernetes/managed-public-cloud/eks)要求：

1. 选择 Calico 作为策略引擎前，先禁用 Amazon VPC CNI 的原生网络策略强制执行功能；同时运行两者会导致冲突。对于已有保护措施的集群，应规划并验证策略移交过程，而不是创建一个没有保护的过渡阶段。
2. 设置 VPC CNI 的 `ANNOTATE_POD_IP=true`，并授予其 `aws-node` ServiceAccount 对 Pod 的 `patch` 权限。通过已安装附加组件/配置的管理方来维护这些设置，以免协调操作将其还原。应用下方的增补 RBAC 示例前，请核实实际的 ServiceAccount 名称。
3. 如果设置了 `ENABLE_V4_EGRESS=true`，不要声称覆盖 IPv6 Pod：Calico EKS 指南明确指出，这种组合不支持策略强制执行。
4. 从下方选择**一种**安装方法。这些是全新安装示例，不适用于接管现有 Operator 或迁移正在运行的 CNI。

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: calico-vpc-cni-pod-ip-patch
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: calico-vpc-cni-pod-ip-patch
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: calico-vpc-cni-pod-ip-patch
subjects:
  - kind: ServiceAccount
    name: aws-node
    namespace: kube-system
```

### 方法 A：固定版本的 Operator 清单

```bash
set -euo pipefail
CALICO_VERSION=v3.32.2
kubectl create -f "https://raw.githubusercontent.com/projectcalico/calico/$CALICO_VERSION/manifests/v1_crd_projectcalico_org.yaml"
kubectl create -f "https://raw.githubusercontent.com/projectcalico/calico/$CALICO_VERSION/manifests/tigera-operator.yaml"
kubectl -n tigera-operator rollout status deployment/tigera-operator --timeout=300s
kubectl apply -f - <<'YAML'
apiVersion: operator.tigera.io/v1
kind: Installation
metadata:
  name: default
spec:
  kubernetesProvider: EKS
  cni:
    type: AmazonVPC
  calicoNetwork:
    bgp: Disabled
    linuxDataplane: Iptables
---
apiVersion: operator.tigera.io/v1
kind: APIServer
metadata:
  name: default
spec: {}
YAML
```

### 方法 B：固定版本的 Helm 安装

完成相同的 VPC CNI 前提步骤。Calico 3.32 将 CRD 安装与 Operator Chart 分开；在全新集群中，仅安装小型 Operator Chart 并不足够。将以下内容保存为 `calico-eks-values.yaml`：

```yaml
installation:
  kubernetesProvider: EKS
  cni:
    type: AmazonVPC
  calicoNetwork:
    bgp: Disabled
    linuxDataplane: Iptables
apiServer:
  enabled: true
```

```bash
set -euo pipefail
helm repo add projectcalico https://docs.tigera.io/calico/charts
helm repo update projectcalico
helm template calico-crds projectcalico/crd.projectcalico.org.v1 --version v3.32.2   | kubectl apply --server-side -f -
helm install calico projectcalico/tigera-operator --version v3.32.2   --namespace tigera-operator --create-namespace -f calico-eks-values.yaml
```

固定版本的 Chart 默认也会启用 Goldmane 和 Whisker。请检查渲染出的清单中的这些组件及其访问控制。原生 `projectcalico.org/v3` CRD 是单独的技术预览；本文示例使用常规内部 CRD 和聚合 API server。

### 验证，然后测试策略行为

```bash
kubectl get tigerastatus
kubectl -n calico-system get pods -o wide
kubectl -n calico-system rollout status daemonset/calico-node --timeout=300s
kubectl wait --for=condition=Available apiservice/v3.projectcalico.org --timeout=300s
kubectl get felixconfigurations.projectcalico.org
```

检查处于降级/进行中状态的项目，并使用临时工作负载测试允许和拒绝的流量，然后再依赖策略强制执行。DaemonSet 处于 Ready 状态并不能证明策略有效。在 AmazonVPC 仅策略模式中，Calico IPPool 为空或缺少 BIRD 会话不一定是故障：AWS 仍负责提供 Pod IPAM 和网络。

### 完整 Calico 网络与其他安装方法

在 EKS 上使用完整 Calico 网络是针对新集群的另一种设计。官方流程从没有工作负载节点的环境开始，并在添加节点前更改 CNI；不要将 `cni.type: Calico` 片段应用到正在运行 VPC CNI 的集群。请参阅 [EKS 集成](08-eks-integration.md)和官方 EKS 流程。对于没有现有 CNI 的自行管理集群，请使用[本地部署指南](https://docs.tigera.io/calico/latest/getting-started/kubernetes/self-managed-onprem/onpremises)。直接使用清单仍是一种选择，但其命名空间、Typha 配置和生命周期与 Operator 安装不同。请选定一个管理方，不要叠加使用 Helm、Operator 和 `calico.yaml` 安装。

## 指定明确范围的策略示例

请使用专用的 `calico-demo` 命名空间。以下入站和出站示例仅选择该命名空间；它们不是适用于整个集群的零信任部署。现有的 Calico 策略层和更早应用的策略仍可能影响结果。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: calico-demo
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
  namespace: calico-demo
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

对等端中的 `podSelector` 表示**同一命名空间**内的 frontend Pod。它不会对用户进行身份验证，不会允许同一命名空间中的所有流量，也不会设置出站策略。下一个独立示例将 demo 命名空间中的出站流量限制为通过 UDP/TCP 53 访问指定的 CoreDNS Pod，并拒绝其他出站流量：

```yaml
apiVersion: projectcalico.org/v3
kind: GlobalNetworkPolicy
metadata:
  name: calico-demo-dns-only
spec:
  namespaceSelector: kubernetes.io/metadata.name == 'calico-demo'
  selector: all()
  order: 100
  types: [Egress]
  egress:
    - action: Allow
      protocol: UDP
      destination:
        namespaceSelector: kubernetes.io/metadata.name == 'kube-system'
        selector: k8s-app == 'kube-dns'
        ports: [53]
    - action: Allow
      protocol: TCP
      destination:
        namespaceSelector: kubernetes.io/metadata.name == 'kube-system'
        selector: k8s-app == 'kube-dns'
        ports: [53]
    - action: Deny
```

请先确认实际的 DNS 端点和标签。这个基于选择器的示例针对普通 CoreDNS Pod；它不是适用于 NodeLocal DNSCache 或 Auto Mode 系统解析器的策略。仅凭端口 53 无法识别经过授权的 DNS 服务器。如果还需要应用出站流量，请在启用最终拒绝规则前，设计并测试明确的允许规则。之后单独添加的允许规则无法覆盖匹配的较早 Calico Deny 规则。

### FQDN 策略取决于产品版本

Calico Enterprise/Cloud DNS 策略中使用的 `destination.domains` 字段**不属于 Open Source 3.32.2 NetworkPolicy 数据模式**。请勿将它应用于此 Open Source 安装。对于拥有相应授权的部署，请使用[基于域名的策略指南](https://docs.tigera.io/calico-enterprise/latest/network-policy/domain-based-policy)，配置可信 DNS 服务器并允许 DNS 流量。请谨慎限制域名：`*.amazonaws.com` 是范围很广的放行规则，并不等同于对某个 AWS 账户或服务进行授权。将 DNS 解析结果映射到 IP 进行授权，并不等同于验证 HTTP Host 或 TLS 身份。

## 监控与健康状态

```yaml
apiVersion: projectcalico.org/v3
kind: FelixConfiguration
metadata:
  name: default
spec:
  prometheusMetricsEnabled: true
  prometheusMetricsPort: 9091
```

Felix 默认禁用指标。启用这个监听器并不会创建 Prometheus 抓取任务，也不会自动确保其可安全地公开访问；请参照[指标指南](https://docs.tigera.io/calico/latest/operations/monitor/monitor-component-metrics)配置私有服务发现和访问控制。`flowLogsFileEnabled` 不是 Open Source FelixConfiguration 字段。请使用受支持的 [Goldmane/Whisker 流日志路径](https://docs.tigera.io/calico/latest/observability/view-flow-logs)，而不要照搬 Enterprise 文件日志设置。

| 指标 | 含义 |
|---|---|
| `felix_active_local_endpoints` | 活跃的本地工作负载端点和主机端点 |
| `felix_active_local_policies` | 在此节点上对端点生效的策略 |
| `felix_iptables_rules` | 活跃的 iptables 规则；与数据平面有关 |
| `felix_int_dataplane_failures` | 失败后将重试的数据平面更新 |
| `felix_cluster_num_hosts` | Felix 统计的整个集群主机数；不要将每个 Felix 实例的数值相加 |
| `typha_connections_accepted` | 累计接受的连接数，而不是当前连接数 |
| `typha_connections_active` | 当前打开的客户端连接数 |

请参阅 [Felix](https://docs.tigera.io/calico/latest/reference/felix/prometheus)和 [Typha](https://docs.tigera.io/calico/latest/reference/typha/prometheus)指标参考。这些指标反映的是组件健康状态和配置，并非通用的拒绝数据包计数器。Felix 健康检查默认使用 localhost:9099；启用 Typha 时，其健康检查通常使用 9098。请先查看已部署的探针，再检查这些地址：在笔记本电脑上运行 `curl localhost` 并不会检查节点的健康服务器。

## 故障排查

```bash
kubectl -n calico-system get pods -o wide
kubectl -n calico-system logs -l k8s-app=calico-node -c calico-node --tail=100
kubectl get installations.operator.tigera.io default -o yaml
kubectl get networkpolicies.networking.k8s.io -A
kubectl get networkpolicies.projectcalico.org -A
kubectl get globalnetworkpolicies.projectcalico.org
kubectl get ippools.projectcalico.org -o wide
```

Operator 安装通常使用 `calico-system`；直接应用清单时可能使用 `kube-system`。使用完整限定的 API 资源名称，以区分 Kubernetes 和 Calico NetworkPolicy。`kubectl get nodes ...status.conditions` 不是检查 Calico 路由状态的命令。BIRD 状态命令仅适用于已启用 BGP 的情况；`calicoctl node status` 需要正确的 Calico 节点环境，不能在任意管理员笔记本电脑上运行。

| 症状 | 更改配置前的排查方向 |
|---|---|
| Pod 没有 IP | 先确定 IPAM 的管理方：在 EKS 仅策略模式下检查 VPC CNI 日志/容量，其他情况下检查 Calico IPAM |
| 跨节点通信失败 | 检查路由、底层网络/防火墙权限、MTU 和所选封装方式；盲目启用隧道可能会加重故障 |
| 策略不匹配 | 检查端点标签、命名空间、方向、策略层/顺序、现有策略和实际数据平面 |
| CPU 使用率高 | 检查流量/规则规模以及指标/性能分析证据；迁移到 eBPF 属于计划中的变更，不是通用的即时修复 |

仅在需要时使用版本匹配的 [calicoctl](https://docs.tigera.io/calico/latest/reference/calicoctl/)，并选择实际的操作系统/CPU 架构，核实对应的发行构件。不要仅凭缺少 BGP 或 Calico IPAM 状态，就认定仅策略模式出现故障。

## 深入解析系列目录

| 部分 | 主题 |
|---|---|
| [1](01-introduction.md) | 简介、项目历史和实验环境设置 |
| [2](02-architecture.md) | 组件、数据存储和数据包流 |
| [3](03-networking-modes.md) | 封装、直接路由和 MTU |
| [4](04-bgp-deep-dive.md) | BGP、路由反射器和外部集成 |
| [5](05-network-policy.md) | NetworkPolicy、策略层和策略设计 |
| [6](06-ebpf-dataplane.md) | eBPF 设置、限制和故障排查 |
| [7](07-advanced-topics.md) | 高级网络/安全主题 |
| [8](08-eks-integration.md) | EKS 和 VPC CNI 集成 |
| [9](09-operations.md) | 运维与诊断 |
| [术语表](glossary.md) | 术语 |

[Calico 简介测验](../../quizzes/networking/calico/01-introduction-quiz.md) · [官方文档](https://docs.tigera.io/calico/latest/about/) · [最新版本 3.33.1](https://github.com/projectcalico/calico/releases/tag/v3.33.1) · [示例基准版本 3.32.2](https://github.com/projectcalico/calico/releases/tag/v3.32.2)
