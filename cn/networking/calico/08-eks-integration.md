# 第 8 部分：EKS 集成

> **已审核基线**：Calico 3.32.2 / Tigera Operator 1.42.6 / Calico 已测试 Kubernetes 1.34–1.36。**最后更新**：2026 年 12 月 19 日

## 概述

本指南使用 Calico，在搭载 Amazon VPC CNI 的**普通 Linux EC2 工作节点**上实施策略。VPC CNI 分配 Pod IP 并配置 VPC 网络；Calico 则在节点的数据平面中编程配置策略。以下安装方式保留 Iptables 数据平面和 kube-proxy。Calico 网络和 eBPF 是另外的部署选项，并且各自有额外的前置条件。

截至本次审核，EKS 将 1.35–1.37 列为标准支持版本，将 1.32–1.34 列为扩展支持版本（[EKS Kubernetes 版本生命周期](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)）。Calico 3.32 公布的 Kubernetes 测试范围为 1.34–1.36。EKS 是否提供某个版本、上游 Kubernetes 是否发布某个版本，以及 Calico 是否兼容，是需要分别检查的事项；EKS 提供 1.37，并不意味着 1.37 已纳入 Calico 3.32 的测试矩阵。安装前，请确认目标 Region 提供的 EKS 版本和插件版本。

## VPC CNI + Calico 架构

![VPC CNI 管理 Pod 接口和 VPC IP 分配，Felix 则在节点上编程配置策略数据平面；这些是控制和配置关系，并不表示数据包会经过这些进程转发。](../../.gitbook/assets/en-networking-calico-08-eks-integration-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-calico-08-eks-integration-0.html)

该图概述了各组件的职责。数据包不会经过 pause 容器或 Felix 进程，由它们充当转发代理。Felix 编程配置由 Linux 内核评估的规则。图中的 `iptables / eBPF` 标签表示可选的数据平面；本指南安装的是 Iptables。Typha 和 kube-controllers 运行在客户的工作节点资源上，而不是 AWS 管理的 EKS 控制平面内。

| 组件 | 在此配置中的职责 |
| --- | --- |
| `aws-node` / IPAMD 和 VPC CNI 插件 | 管理 ENI/IP 分配并配置 Pod 连通性 |
| `calico-node` 中的 Felix | 为本地端点编程配置策略规则 |
| Typha | 将数据存储更新分发给 Felix；Operator 管理扩缩 |
| kube-controllers | 将 Calico 数据与 Kubernetes 资源进行协调 |
| kube-proxy | 在此基线配置中提供 Kubernetes Service 转发 |

对于跨节点流量，内核会评估适用的策略并使用 VPC 路径。同一节点上的流量可以留在主机内。被丢弃的数据包会被丢弃；策略丢弃不会将数据包返回给发送方。适用的源端出站控制和目标端入站控制都必须允许该连接。

## 选择策略引擎和安装方式

| 选项 | 安装内容 | 生命周期和范围 |
| --- | --- | --- |
| Amazon VPC CNI 网络策略 | AWS 的策略实现 | 配置兼容的 `vpc-cni` 插件；此操作不会安装 Calico |
| Tigera Operator 清单 | Operator 和 Calico 自定义资源 | 固定版本、管理 CRD，然后协调 Installation |
| Tigera Operator Helm Chart | 同一个 Operator，配置由 Helm 管理 | 渲染并审核 values；升级时使用现有 release |
| 直接应用 Calico 清单 | 不含 Operator 的 Calico 组件 | 保留平台自定义配置，并自行负责升级流程 |

发布新的插件版本或集群次要版本发生变化时，EKS 插件不会自动更新。AWS、Marketplace 和社区插件的支持方也各不相同。不要假设存在名为 `calico` 的插件，也不要假设 Marketplace 产品与此 OSS 安装相同；请检查实际目录、发布方、版本、许可和计算类型兼容性。

**同一组端点只使用一个网络策略引擎。** Calico 的 EKS 指南要求禁用 AWS VPC CNI 网络策略。迁移时需要经过审核的策略、节点状态和可用性移交方案；仅仅在两个引擎都运行时切换一个标志，并不构成迁移流程。AWS 警告，移除策略代理后规则可能仍会保留，并建议从第三方引擎迁移时替换受影响的节点。请参阅 [AWS 策略注意事项](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)和[禁用流程](https://docs.aws.amazon.com/eks/latest/userguide/network-policy-disable.html)。

## 准备现有的 VPC CNI 安装

以下命令用于检查现有的托管 `vpc-cni` 插件。请使用实际的 Region 和集群名称；如果 VPC CNI 是自行管理的，则必须通过其自身的清单或 Helm 管理方进行更改。

```bash
EKS_CLUSTER=my-cluster
EKS_REGION=us-east-1
EKS_VERSION=$(aws eks describe-cluster --name "$EKS_CLUSTER" \
  --region "$EKS_REGION" --query cluster.version --output text)

aws eks describe-addon-versions --addon-name vpc-cni \
  --kubernetes-version "$EKS_VERSION" --region "$EKS_REGION" \
  --query 'addons[0].addonVersions[].{version:addonVersion,compatibility:compatibilities,compute:computeTypes}'

aws eks describe-addon --cluster-name "$EKS_CLUSTER" \
  --addon-name vpc-cni --region "$EKS_REGION" > vpc-cni-current.json

VPC_CNI_VERSION=$(jq -r '.addon.addonVersion' vpc-cni-current.json)
aws eks describe-addon-configuration --addon-name vpc-cni \
  --addon-version "$VPC_CNI_VERSION" --region "$EKS_REGION" \
  --query configurationSchema --output text > vpc-cni-schema.json
```

Calico 要求设置 `ANNOTATE_POD_IP=true`，以便 VPC CNI 及时发布 `vpc.amazonaws.com/pod-ips`。`aws-node` ServiceAccount 需要具有修补 Pod 的权限。当前 VPC CNI 文档称，EKS 插件会自动更新此权限；请先验证，不要覆盖现有 ClusterRole：

```bash
kubectl auth can-i patch pods --all-namespaces \
  --as=system:serviceaccount:kube-system:aws-node
```

此授权检查要求你具有模拟该 ServiceAccount 的权限。如果缺少该权限，可以单独添加一个绑定来补充所需规则，而不必替换现有规则。对于非标准安装，请使用实际的 ServiceAccount 名称。

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: calico-vpc-pod-annotations
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: calico-vpc-pod-annotations
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: calico-vpc-pod-annotations
subjects:
  - kind: ServiceAccount
    name: aws-node
    namespace: kube-system
```

对于经过审核的**新配置或已仅启用策略的配置**，请在保留当前插件设置的前提下准备以下候选配置：

```bash
jq '(.addon.configurationValues // "") as $current
  | (if $current == "" then {} else ($current | fromjson) end)
  | .enableNetworkPolicy = "false"
  | .env.ANNOTATE_POD_IP = "true"
  | del(.env.NETWORK_POLICY_ENFORCING_MODE)' \
  vpc-cni-current.json > vpc-cni-calico.json
```

此命令要求配置值为 JSON；如果现有值为 YAML，请先解析并转换，同时确保不丢弃任何字段，再准备候选配置。遇到解析错误时请停止。根据获取到的 EKS 构建架构验证候选配置，并审核差异。`NETWORK_POLICY_ENFORCING_MODE` 变量属于 AWS 策略代理；如果该代理不存在但仍保留此变量的配置，可能会导致 Pod 创建失败。如果 AWS 策略当前处于启用状态，请先完成迁移计划，再使用此候选配置。通过插件管理方应用已批准的配置：

```bash
aws eks update-addon --cluster-name "$EKS_CLUSTER" \
  --addon-name vpc-cni --region "$EKS_REGION" \
  --configuration-values file://vpc-cni-calico.json \
  --resolve-conflicts PRESERVE
```

检查返回的更新状态和生成的 DaemonSet。冲突保留操作可能导致目标字段未生效。不要将 JSON 解析成功或更新请求已被接受，视为策略已生效的证明。

## 使用 Operator 安装 Calico

对于全新安装，请在以下清单或 Helm 路径中**选择一个**。不要在现有 release 上再安装第二个 Operator。这些示例假设使用普通 Linux EC2 工作节点，能够访问 Kubernetes API/DNS，VPC CNI 兼容，且没有其他策略引擎与之竞争。

### Operator 清单路径

Calico 3.32 将 Calico CRD 与 Operator 清单分开：

```bash
kubectl create -f https://raw.githubusercontent.com/projectcalico/calico/v3.32.2/manifests/v1_crd_projectcalico_org.yaml
kubectl create -f https://raw.githubusercontent.com/projectcalico/calico/v3.32.2/manifests/tigera-operator.yaml
```

将以下内容保存为 `calico-eks-installation.yaml`：

```yaml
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
  nodeUpdateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
---
apiVersion: operator.tigera.io/v1
kind: APIServer
metadata:
  name: default
spec: {}
---
apiVersion: operator.tigera.io/v1
kind: Goldmane
metadata:
  name: default
spec: {}
---
apiVersion: operator.tigera.io/v1
kind: Whisker
metadata:
  name: default
spec: {}
```

```bash
kubectl apply -f calico-eks-installation.yaml
kubectl get tigerastatus
kubectl get pods -n calico-system
```

OSS 中提供 API server、Goldmane 流量聚合器和 Whisker UI。请根据你的环境配置访问权限和资源容量。设置 `cni.type: AmazonVPC` 会将 IPAM/网络管理交给 VPC CNI；仅设置 `bgp: Disabled` 并不能选择 CNI。Typha 副本数应由 Operator 管理；`typhaDeployment.spec.replicas` 不是受支持的 Installation 覆盖项。请参阅[扩缩详情](07-advanced-topics.md)。

### Helm 路径

将以下内容保存为 `calico-eks-values.yaml`。`installation` 映射到 Installation API。顶层 `nodeSelector` 控制的是 Operator Pod，而不是每个 Calico 组件。Helm 可能会静默忽略不受支持的 values，因此请检查渲染后的资源。

```yaml
installation:
  enabled: true
  kubernetesProvider: EKS
  cni:
    type: AmazonVPC
  calicoNetwork:
    bgp: Disabled
    linuxDataplane: Iptables
  nodeUpdateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
apiServer:
  enabled: true
goldmane:
  enabled: true
whisker:
  enabled: true
manageCRDs: true
```

```bash
helm repo add projectcalico https://docs.tigera.io/calico/charts
helm repo update projectcalico
helm template calico projectcalico/tigera-operator \
  --version v3.32.2 --namespace tigera-operator \
  -f calico-eks-values.yaml > calico-rendered.yaml

# After reviewing the rendered configuration for the prepared cluster:
helm install calico projectcalico/tigera-operator \
  --version v3.32.2 --namespace tigera-operator --create-namespace \
  -f calico-eks-values.yaml
```

使用 `manageCRDs: true` 时，Operator 启动后会管理所需的 CRD。对于立即使用新字段的升级，请先通过现有管理方应用匹配的 CRD，并遵循 [Calico 升级流程](https://docs.tigera.io/calico/latest/operations/upgrading/kubernetes-upgrade)。仅执行 Helm 回滚，并不能保证 CRD 或已存储数据的迁移会被撤销。

## 作为替代方案的 AWS 原生网络策略

AWS VPC CNI 从 **VPC CNI 1.14** 开始支持标准 NetworkPolicy，而不是从 EKS 1.14 开始。当前 AWS 指南要求标准策略和管理员策略均使用 VPC CNI **1.21+**，并满足 EKS/平台版本兼容性要求以及 Linux 内核 5.10+ 的要求。请参考当前兼容性指南，不要使用早期发布版本的示例。

AWS 现在记录了 `networking.k8s.aws/v1alpha1` **ClusterNetworkPolicy**，其中包含 Admin 和 Baseline 层级，并支持命名空间范围的 `networking.k8s.io/v1` NetworkPolicy。这是不同于 Calico GlobalNetworkPolicy 和 Calico 可配置层级的另一套 API。不要将原生策略描述为永久局限于命名空间范围的规则。

| 能力 | AWS 原生实现 | 本指南中的 Calico OSS |
| --- | --- | --- |
| Kubernetes NetworkPolicy | 在符合条件的 EC2 Linux 节点上受支持 | 在受管理的端点上受支持 |
| 集群策略 | AWS ClusterNetworkPolicy，有其自己的规则和前置条件 | Calico GlobalNetworkPolicy 和 Tier |
| 策略可观测性 | 代理指标/事件日志；CloudWatch 交付需另行配置 | Felix/Typha 指标、Goldmane 和 Whisker 流量可观测性 |
| 应用层策略 | 不要从 L3/L4 网络策略推断出应用层策略 | 需单独集成 Dikastes/Istio；此安装不会启用 |
| Calico 中的 DNS/FQDN 策略 | 并非 Calico API 实现 | 文档所述的基于域名的策略功能需要商用版 Calico |

对于原生替代方案，请通过兼容的 VPC CNI 插件/Helm 设置配置 `enableNetworkPolicy`。在 `aws-node` 上设置一个臆造的 `ENABLE_NETWORK_POLICY` 环境变量并不足够。原生 `standard` 启动模式在策略编程期间会先允许流量；`strict` 则以拒绝流量的状态启动，因此必须配置所需路径，包括 DNS。这些 AWS 设置不会配置 Calico 的启动行为。

原生策略执行存在已记录的限制：仅支持 EC2 Linux、仅支持主要 Pod 接口、受 IP 地址族限制，且只有由控制器管理的 Pod 才能可靠运行。请查看端口/协议限制和 Service 端口要求。AWS 管理的 PolicyEndpoint 资源应继续由控制器管理。完整的设置和迁移详情请参阅[维护中的 VPC CNI 指南](../01-vpc-cni.md)。

## 节点类型和网络配置规格

| 配置规格 | 适用范围 |
| --- | --- |
| 普通托管或自管理 EC2 Linux 节点 + VPC CNI | 上述基线策略专用安装；仅凭管理模式无法判断 Calico 是否具备相应能力 |
| EC2 节点 + 完整 Calico CNI | Tigera 文档所述的独立设计；Pod 寻址、控制平面可达性、CNI 所有权和支持边界都会发生变化 |
| EKS Fargate | 这些 Pod 上既不会运行 Calico 节点代理，也不会运行 VPC CNI 原生网络策略；Pod 安全组是另一种受支持的控制方式 |
| EKS Auto Mode | 使用 AWS 内置网络/策略；不支持替代 CNI 和网络策略插件 |
| EKS Hybrid Nodes | 与 VPC CNI 不兼容；专用 CNI 指南列出了 AWS 维护的 Cilium 1.17/1.18 构建版本；支持资格说明见下文 |
| Windows 节点 | 需要使用单独的 Windows/VPC CNI 和 Calico HNS 流程；不支持 Calico eBPF 数据平面；请参阅 [Windows 限制](07-advanced-topics.md) |

专用 Hybrid CNI 指南列出了 AWS 维护的 Cilium 构建版本，并在其他位置链接了 Calico 示例；而[通用替代 CNI 页面](https://docs.aws.amazon.com/eks/latest/userguide/alternate-cni-plugins.html)仍描述了对 Hybrid Nodes 的核心 Cilium/Calico 支持。不要仅凭示例位置变更就推断 Calico 支持已终止，也不要将任意上游版本视为 AWS 支持的版本。请确认具体发行版/功能的支持边界。

EC2 端点上的 Calico 策略可以限制该端点与 Fargate 对等端之间的流量；但这并不意味着该策略在 Fargate 内部得到执行。混合计算集群需要明确的调度和执行边界，不能将每个工作节点都标记为“完整支持 Calico”。

仅将 VPC CNI 的 `enableNetworkPolicy` 设为 false，并不会启用完整 Calico CNI。Tigera 的全新集群流程要求先移除冲突的 CNI，再添加工作节点。不要将现有生产集群中的 `aws-node` 删除，作为转换捷径。文档所述的覆盖网络设计还需要特别考虑 API server 到 Pod 的流量，例如准入 Webhook；使用受信任的 `hostNetwork` 组件是一种有文档说明的变通方法。采用该配置规格前，请检查 Pod CIDR、返回路径、MTU、适用时的节点 IAM/源和目标检查，以及 AWS/Tigera 的支持边界。

对于 Auto Mode，VPC CNI 环境变量和 ENIConfig 设置无法配置托管网络服务。请使用 NodeClass。Auto Mode 将 CoreDNS 作为节点系统服务运行；纯 Auto Mode 集群不需要传统的 CoreDNS Deployment，而混合部署的非 Auto 节点仍需要它。初始 DNS 查询可能在本地完成，但上游转发仍会离开节点。

## IAM、IRSA 和 Pod Identity

基本的 Calico 策略专用安装使用 Kubernetes RBAC；`calico-node` 不需要范围宽泛的 EC2 发现或 CloudWatch IAM 角色。VPC CNI 需要其文档中规定的 AWS 权限。单独的日志导出器或商用云集成可能需要在**该组件自己的** ServiceAccount 上配置额外权限。

IRSA 使用集群 OIDC 提供方和范围适当的信任策略，为 ServiceAccount 获取 AWS 凭证。如果组件、SDK 和计算类型支持，EKS Pod Identity 也是一种选择。IAM 策略或臆造的 `Installation.spec.nodeMetadata` 值，都不会自动将凭证连接到工作负载。请遵循所属组件的配置方式，并避免与 Operator 管理的 ServiceAccount 产生冲突。请参阅 [VPC CNI IAM 配置](https://docs.aws.amazon.com/eks/latest/userguide/cni-iam-role.html)。

## 安全组和 Calico 策略

![安全组、Calico 策略和应用身份验证提供了不同层次的访问控制。](../../.gitbook/assets/en-networking-calico-08-eks-integration-3.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-calico-08-eks-integration-3.html)

该图展示的是概念性的分层关系，并非固定的评估顺序。Calico 会按 Tier、顺序和规则语义评估策略；NetworkPolicy 并不总是先于 GlobalNetworkPolicy 评估。CloudTrail 记录的是 AWS API 活动，而不是数据包决策。VPC Flow Logs 和已配置的策略日志工具提供不同类型的流量证据。应用 mTLS/授权必须单独部署。

安全组附加到 ENI 上。**Pod 安全组**可以通过 SecurityGroupPolicy 选择工作负载，因此“安全组只能选择实例”这一说法不正确。要将 Pod 安全组与 Calico 策略结合使用，AWS 要求 VPC CNI 1.11+，并将 `POD_SECURITY_GROUP_ENFORCING_MODE=standard` 设为 standard；在 strict 模式下，这些 Pod 的流量不会受到 Calico 执行策略的约束。请检查 branch ENI/实例支持情况，并在更改模式后重新创建受影响的 Pod。Windows 和 Auto Mode 不支持 Pod 安全组。

在 standard 模式下，如果启用了 VPC CNI 通常使用的外部 SNAT（`AWS_VPC_K8S_CNI_EXTERNALSNAT=false`），离开 VPC 的流量会使用节点的主要 ENI IP 和安全组。不要假设 Pod 安全组的出站规则涵盖所有路径。请参阅 [AWS 的具体条件](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)。

### 命名空间范围的应用策略

此示例仅选择已准备好的 `calico-eks-demo` 命名空间中带有 `app=frontend` 标签的 Pod。它允许同一命名空间内的**集群内网关 Pod**通过 TCP 8080 访问，并允许 frontend Pod 通过 TCP 8080 向同一命名空间内的 backend Pod 发送出站流量。此示例假设使用带有 `k8s-app=kube-dns` 标签的普通 CoreDNS Pod；如果使用 NodeLocal DNS 或其他解析器，则需要配置不同的目标。其他策略/层级可能会改变最终结果，因此请检查完整的有效策略集。

```yaml
apiVersion: projectcalico.org/v3
kind: NetworkPolicy
metadata:
  name: frontend-policy
  namespace: calico-eks-demo
spec:
  selector: app == 'frontend'
  types: [Ingress, Egress]
  ingress:
    - action: Allow
      protocol: TCP
      source:
        selector: app == 'gateway'
      destination:
        ports: [8080]
  egress:
    - action: Allow
      protocol: TCP
      destination:
        selector: app == 'backend'
        ports: [8080]
    - action: Allow
      protocol: UDP
      destination:
        namespaceSelector: projectcalico.org/name == 'kube-system'
        selector: k8s-app == 'kube-dns'
        ports: [53]
    - action: Allow
      protocol: TCP
      destination:
        namespaceSelector: projectcalico.org/name == 'kube-system'
        selector: k8s-app == 'kube-dns'
        ports: [53]
```

目标选择器和端口应保留在**同一个** `destination` 映射中。重复的 YAML 键可能会静默移除选择器，导致 TCP 8080 被意外允许访问非预期端点。ALB/NLB 并不是带有 `app=load-balancer` 标签的 Kubernetes Pod；请参照[负载均衡器指南](../03-aws-lb-controller.md)，分别处理目标模式、运行状况检查和观测到的源地址。

选择 `all()` 的空白集群范围 GlobalNetworkPolicy 可能会中断 DNS、API、监控和应用流量。请先在选定的测试命名空间内建立默认拒绝行为，并明确允许所需依赖；参阅[网络策略](05-network-policy.md)。

## 升级和恢复

1. 清点 EKS 控制平面、节点 OS/kubelet、VPC CNI、kube-proxy、Calico/Operator/CRD 和 calicoctl 的版本。导出由你管理的配置和策略。
2. 选择一个与**计划转换过程两端**都兼容的 Calico 版本。没有放之四海而皆准的“Calico 总是先升级/最后升级”规则。请遵循与安装方式对应的流程和 CRD 迁移说明。
3. 检查 EKS 升级洞察、已移除的 API 和所有插件的兼容性。每次将 EKS 控制平面升级一个次要版本，然后将节点和适用的插件更新到兼容版本。
4. 在滚动转换期间验证策略和 Service 行为，包括负向场景和新创建的 Pod。明确配置的管理权归属和回滚前提。

```bash
aws eks describe-cluster --name "$EKS_CLUSTER" --region "$EKS_REGION" \
  --query 'cluster.{version:version,platform:platformVersion,status:status}'
kubectl get nodes -o wide
kubectl get daemonset calico-node -n calico-system -o wide
kubectl get tigerastatus
helm get values calico -n tigera-operator -o yaml
```

当前 EKS 支持**在原地升级后的七天内有条件地回滚到上一个次要版本**。集群必须符合文档规定的资格和就绪要求；此窗口并不意味着可以任意降级。普通托管/自管理/混合节点和不兼容的插件都需要在控制平面升级前做好准备。Auto Mode 会处理其节点回滚；Fargate 则需要单独处理工作负载。Calico 和 EKS 插件不会自动回退；保留 etcd 数据也不代表不兼容的资源就是安全的。请遵循[当前回滚流程](https://docs.aws.amazon.com/eks/latest/userguide/rollback-cluster.html)，不要使用 `--force` 来掩盖尚未解决的兼容性问题。若超出符合条件的时间窗口，请规划迁移到另一个受支持的集群。

应用较旧的 Operator 清单或运行 `helm rollback`，并不能证明 Calico 降级是安全的。选择恢复步骤前，请检查相应 release 的支持情况以及架构/数据变更。`calicoctl node status` 报告的是节点本地 BGP 状态，并非 EKS 策略专用安装的验收测试。

## 成本和性能

| 因素 | 评估内容 |
| --- | --- |
| 工作节点资源 | 在实际策略/端点变化负载下测量 Felix、Typha、控制器和流量聚合的资源使用量；CPU requests 不是单独的 AWS 计费项目 |
| VPC IP 容量 | 前缀委派会影响地址分配和密度，不会自动降低 ENI 附加费用 |
| 日志/指标 | 保留、摄取、查询和导出器交付分别产生费用；指标不等同于流日志 |
| 跨 AZ 流量 | 根据实际源/目标路径和服务定价进行评估；本地性也会影响可用性 |
| EKS 生命周期 | 扩展支持可能增加集群费用；请使用当前支持日历 |

先前按组件给出的美元估算缺少 Region、实例定价和资源分配假设，不能作为可用的成本模型。请根据观测到的资源需求和适用的 AWS 价格进行评估，不要根据任意的资源限制声称每月可固定节省某个金额。

### 前缀委派

对于普通 VPC CNI 节点，请在插件的 **`env`** 设置或其所属 DaemonSet/Helm 配置中设置 `ENABLE_PREFIX_DELEGATION`、`WARM_PREFIX_TARGET`、`MINIMUM_IP_TARGET` 和 `WARM_IP_TARGET`。在 ConfigMap 中使用小写的 `enable-prefix-delegation` 条目无法配置 IPAMD。

先从一种有文档说明的分配策略开始。`WARM_IP_TARGET` 和 `MINIMUM_IP_TARGET` 会覆盖 `WARM_PREFIX_TARGET`；同时设置这些参数不会叠加产生效果。IPv4 前缀需要连续的 `/28` 子网空间和适用的实例。请检查子网碎片、预留地址、max-Pods/kubelet 配置和发布计划。请参阅 [AWS 前缀配置流程](https://docs.aws.amazon.com/eks/latest/userguide/cni-increase-ip-addresses-procedure.html)。

### EKS 上的 Calico eBPF

Calico 文档说明，其 eBPF 数据平面支持 EKS 和兼容的 VPC CNI 网络，但这会改变 Service 处理方式，并需要单独的迁移流程。请遵循[第 6 部分](06-ebpf-dataplane.md)：内核/平台检查、直接访问 API server FQDN 和引导 DNS、kube-proxy 管理权、健康检查端口和回滚状态都至关重要。

VPC CNI 并不要求 kube-proxy 在所有情况下都必须运行。如果 kube-proxy 必须共存，Calico 要求同时设置 `bpfKubeProxyIptablesCleanupEnabled: false` 和 `bpfKubeProxyHealthzPort: 0`，以避免文档所述的冲突。通用 DaemonSet 选择器补丁可能会被其管理方重新协调，因此不得覆盖无关的选择器。DSR 并不是 EKS 的默认优化方案：AWS 子网/源地址检查和外部负载均衡器限制需要另行验证。此基线配置保留 Iptables 和 kube-proxy。

通用 sysctl 预设、将内存降低到任意最小值，或缩短 conntrack 生命周期，都不能证明性能会更好。请针对实际工作负载进行基准测试，并确保返回路径、已建立连接和故障恢复能力不受影响。

## eksctl 集群规划示例

这是一个面向**普通托管 Linux 节点的规划示例**，不是经过生产环境测试的配方，也不是将集群转换为 Auto Mode 的方案。请通过 `describe-addon-versions` 确认受支持的插件构建版本，并在预配前将已批准的构建版本固定在配置中。省略插件版本会选择一个兼容的默认版本，但这不代表已批准今后发布的所有版本。访问私有 API 需要具备进入 VPC 的管理路径。NAT、日志、工作节点容量和地址范围都需要根据环境单独设计。

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: calico-eks-demo
  region: us-east-1
  version: "1.36"
iam:
  withOIDC: true
vpc:
  cidr: 10.0.0.0/16
  clusterEndpoints:
    publicAccess: false
    privateAccess: true
managedNodeGroups:
  - name: linux-workers
    instanceType: m5.large
    amiFamily: AmazonLinux2023
    desiredCapacity: 3
    minSize: 3
    maxSize: 6
    privateNetworking: true
    volumeType: gp3
    volumeSize: 100
addons:
  - name: vpc-cni
    attachPolicyARNs:
      - arn:aws:iam::aws:policy/AmazonEKS_CNI_Policy
    configurationValues: |
      enableNetworkPolicy: "false"
      env:
        ANNOTATE_POD_IP: "true"
  - name: coredns
  - name: kube-proxy
cloudWatch:
  clusterLogging:
    enableTypes: [api, audit, authenticator, controllerManager, scheduler]
```

IPv4 CNI 策略应附加到 VPC CNI 身份，而不是 Calico。对于其他 IP 地址族和身份验证方式，请重新检查 IAM。已批准的集群创建完成后，请执行注解/RBAC 检查，并遵循上面**其中一种** Calico 安装路径。

## 验证结果

```bash
kubectl get tigerastatus
kubectl rollout status daemonset/calico-node -n calico-system --timeout=300s
kubectl get pods -n calico-system -o wide
kubectl get pods -n calico-eks-demo -o json \
  | jq '.items[] | {name: .metadata.name, ip: .status.podIP,
      annotatedIPs: .metadata.annotations["vpc.amazonaws.com/pod-ips"]}'
kubectl get networkpolicies.projectcalico.org -n calico-eks-demo
```

使用由控制器管理的测试工作负载，检查允许和拒绝的连接，包括同一节点内、跨节点/AZ、Pod 重新创建后以及更新期间的连接。测试 DNS、应用所需的 API/身份端点、Service 流量和负载均衡器健康检查。Pod 处于 Running 状态或节点处于 Ready 状态，都无法验证预期的拒绝行为，也无法证明不存在启动时的策略空窗。请单独测试 IPv6：当前 Calico EKS 指南不支持对设置了 `ENABLE_V4_EGRESS=true` 的 IPv6 Pod 执行策略。

本文档中的示例已根据已发布的架构和渲染后的 chart 进行检查；为验证这些示例，并未创建 EKS 集群、IAM 资源或生产流量。

## 参考资料

- [EKS 上的 Calico](https://docs.tigera.io/calico/latest/getting-started/kubernetes/managed-public-cloud/eks)
- [Calico 要求](https://docs.tigera.io/calico/latest/getting-started/kubernetes/requirements)
- [Calico Helm 安装](https://docs.tigera.io/calico/latest/getting-started/kubernetes/helm)
- [Calico 升级](https://docs.tigera.io/calico/latest/operations/upgrading/kubernetes-upgrade)
- [VPC CNI 1.23 配置参考](https://github.com/aws/amazon-vpc-cni-k8s/blob/v1.23.0/README.md)
- [EKS 原生网络策略](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
- [EKS 插件更新](https://docs.aws.amazon.com/eks/latest/userguide/updating-an-add-on.html)
- [EKS 版本生命周期](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)
- [EKS Auto Mode 网络](https://docs.aws.amazon.com/eks/latest/userguide/auto-networking.html)
- [EKS Hybrid Nodes CNI](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html)

## 后续步骤和测验

继续阅读[运维](09-operations.md)，查看[高级主题](07-advanced-topics.md)或[术语表](glossary.md)，并通过 [EKS 集成测验](../../quizzes/networking/calico/08-eks-integration-quiz.md)检验你对本章内容的理解。
