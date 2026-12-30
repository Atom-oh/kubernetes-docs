# 第 13 部分：版本、安装/升级与 Cluster Mesh

> **审查基线**：Cilium 1.20.2（稳定版，2026-09-16）；Cilium CLI 0.20.1；Hubble CLI 1.20.2。标记为 **[1.21 预发布版]** 的内容来自 v1.21.0-pre.3，在 GA 发布前可能会有变动。
> **最后更新**：2026 年 12 月 19 日

本章回答前面各部分仅略有涉及的三个运维问题：不同 Cilium 版本具备哪些功能、成熟度如何；如何安全地安装和升级（包括 EKS 特定细节）；以及 Cluster Mesh 从控制平面开始是如何运作的。之前仓库中只有 [IPAM 和网络策略](04-ipam-policy.md) 内简短介绍 Cluster Mesh 的一节；本章是深入指南。

相关部分：[简介](01-introduction.md)、[网络](03-networking.md)、[IPAM](10-ipam-deep-dive.md)、[BGP、LB 和出口流量](11-bgp-lb-egress-edge.md)、[mTLS、加密和身份](12-mtls-encryption-identity.md)。

## 目录

1. 发布节奏与工具版本
2. 按版本划分的功能矩阵（1.17 至 1.21 预发布版）
3. 1.20.1 到 1.20.2 的变更
4. 兼容性与要求
5. 使用 Helm 安装（OCI Chart、验证）
6. EKS 安装细节
7. 升级与回滚流程
8. Day-2 配置：漂移检测、CiliumNodeConfig、身份迁移
9. Cluster Mesh 架构
10. Cluster Mesh 配置
11. 全局 Service、亲和性与 EndpointSlice 同步
12. MCS-API（多集群 Service）
13. 跨集群策略
14. 在 EKS 上运行 Cluster Mesh
15. 实验
16. 版本差异、故障排除、验证限制与来源

---

## 1. 发布节奏与工具版本

Cilium 发布三种版本彼此独立、容易混淆的制品。

| 制品 | 本次审查时的当前版本 | 备注 |
|---|---|---|
| Cilium（agent、operator、Helm Chart） | 1.20.2（2026-09-16） | v1.20.2 树中的 Chart `version` 和 `appVersion` 均为 1.20.2（`install/kubernetes/cilium/Chart.yaml`） |
| Cilium CLI（`cilium`） | 0.20.1（2026-09-24） | 0.20.1 的变更仅涉及依赖/CI，并将 Cilium 依赖升级到 v1.20.2 |
| Hubble CLI（`hubble`） | 1.20.2（2026-10-07） | 上一个标签为 1.19.4；不存在 1.20.0/1.20.1 的 Hubble CLI 标签。1.20.2 修复了使用默认字段掩码时，策略判定事件的 `compact` 输出 |
| 回移分支 | 1.19.8 和 1.18.14（均为 2026-09-16） | 也与 1.20.2 同日发布 |
| 预发布版 | 1.21.0-pre.3（2026-10-02） | 从未发布 `v1.21.0-pre.1`；pre.2 的变更日志涵盖 pre.0 到 pre.2 |

Cilium CLI 与 agent 属于不同的发布节奏；如果需要指定某个 agent 版本，请明确传入 `--version`。

本次审查前后的发布历史：

| 发布版本 | 日期 | 备注 |
|---|---|---|
| v1.20.0 | 2026-07-29 | 2660 次提交（发布说明正文） |
| v1.20.1 | 2026-08-18 | Cluster Mesh 文档全面改版；修复 agent 重启后处理 CIDR 策略时的 endpoint 问题 |
| v1.20.2 | 2026-09-16 | 稳定补丁版；见第 3 节 |
| v1.21.0-pre.0 | 2026-08-03 | |
| v1.21.0-pre.2 | 2026-09-09 | |
| v1.21.0-pre.3 | 2026-10-02 | |
| v1.21.0-pre.5 | 2026-12-03 | 最新预发布版 |
| v1.20.6 | 2026-12-17 | 最新稳定版 |

应将 1.21.0-pre.x 视为预览版本：选项名称、默认值和升级说明仍可能变动。

## 2. 按版本划分的功能矩阵（1.17 至 1.21 预发布版）

成熟度用语摘自所引用版本的发布说明或代码树内文档（`.. include:: /beta.rst` 横幅）。破折号表示该功能尚不存在。

### 2.1 主要功能

| 功能 | 1.17 | 1.18 | 1.19 | 1.20 | 1.21 pre.3 |
|---|---|---|---|---|---|
| 最低内核版本 | 5.4 | 5.10（RHEL 8.10 上为 4.18） | 5.10 | 5.10 | 5.10（原生构建需 LLVM >= 21.1） |
| 已测试 Kubernetes 版本 | 见 1.17 文档 | 最高至 1.33（Go 库 1.33） | 1.35 库 | 1.33 至 1.36 | 1.34 至 1.37 |
| Gateway API CRD | v1.2.1 | v1.3.0 | v1.4 | v1.6.1 | v1.6.1 |
| Helm OCI Chart `quay.io/cilium/charts/cilium` | 否 | 否 | 是 | 是（推荐） | 是 |
| MCS-API | beta（引入） | beta，镜像 EndpointSlice | beta，CRD `v1alpha1`，自动安装 CRD | 稳定版，`v1beta1`（仍支持 `v1alpha1`） | `v1beta1`；修复镜像 EndpointSlice 名称问题 |
| Cluster Mesh 策略默认范围 | 所有集群 | 所有集群；引入 `policy-default-local-cluster` 标志（默认 false） | 仅本地集群（默认 true） | 仅本地集群；`cluster-mesh` entity | 仅本地集群 |
| `clustermesh.apiserver.tls.authMode` | `legacy`（默认） | `legacy`（默认） | `migration`（默认） | `migration`（默认） | `cluster`（新增 `cluster-strict`） |
| KVStoreMesh | 自 1.16 起默认开启 | `kvstoremesh.enabled` 已弃用 | 默认开启 | 默认开启，该值已弃用 | 始终开启，该值已移除 |
| 双写身份分配 | 引入（beta） | beta | beta | beta | beta；`cilium-dbg preflight migrate-identity` 已弃用 |
| 多池 IPAM | beta | beta（+KVStore、IPsec、隧道） | 稳定版 | 稳定版；支持从 cluster-pool 原地迁移到 multi-pool | Azure IPAM 改为使用 multi-pool；`CiliumPodIPPool` API 为 `cilium.io/v2`，并新增 `reservedRanges` |
| ENI IPv6 IPAM | - | - | - | beta | ENI 模式下默认关闭 IPv6 伪装 |
| 相互认证（SPIFFE/SPIRE） | 存在 | 存在 | 默认禁用 | 已弃用 | 已移除（防火墙表中删除端口 4250） |
| ztunnel | - | - | beta | beta（内部 CA 或 SPIRE） | beta（1.21 树中的 `encryption-ztunnel.rst` 仍带有 `beta.rst` 横幅） |
| Kafka 感知型 L7 策略 | 支持 | 已弃用 | 已弃用 | 已移除 | 已移除 |
| Envoy Go 扩展（proxylib） | 支持 | 已弃用 | 已弃用 | 已移除 | 已移除 |
| BGPv1 `CiliumBGPPeeringPolicy` | 支持 | 已弃用 | 已移除 | - | - |
| ConfigMap 漂移检测（`configDriftDetection`） | - | 回移至 1.18.x 补丁版 | 回移至 1.19.x 补丁版 | 1.20.0 原生支持 | 相同 |
| 数据路径模式 | `veth`（默认）、`netkit`（beta）、`netkit-l2`、`lb-only` | veth、netkit | 隧道中的 BIG TCP、PLPMTUD | `bpf.datapathMode=auto`（支持时用 netkit，否则用 veth；默认仍为 veth） | 无变化 |

### 2.2 各版本亮点

**1.17**（2025-02，2761 次提交）：QoS Pod 注解（Guaranteed/Burstable/BestEffort 出口优先级）；引入 MCS-API；按协议（TCP/UDP）进行 Service 负载均衡；按 Service 设置 LB 算法（maglev/random）；`loadBalancerSourceRanges` 拒绝列表模式；通过标签配置 AWS 静态 IP 和单 IP 多池；动态 MTU；`CiliumCIDRGroup` 标签选择；针对端口范围的 HTTP 策略；Gateway API 1.2.1 支持静态 Gateway 地址；动态 Hubble 指标 ConfigMap；双写身份分配模式（在 KVStore 与 CRD 之间迁移）。

**1.18**（3298 次提交）：LB 控制平面重新设计；IPsec VXLAN-in-IPsec；多个出口网关（也支持 IPv6 范围）；带宽入口速率限制；隧道支持 IPv6 底层网络；Hubble 策略名称和 `policy log` 字段；`cluster` entity 可限制为本地集群；通过 `k8s.apiServerURLs` 实现 apiserver 故障转移；BGP CRD、`CiliumCIDRGroup` 和 `CiliumLoadBalancerIPPool` 升级为稳定版 `cilium.io/v2`；ENI 模式下的 AWS 前缀委派；Gateway API 1.3.0 和 `CiliumGatewayClassConfig`；最低内核版本提高到 5.10。行为变更：ENI 模式下，`enableIPv4Masquerade` 的默认值由 true 改为 false（1.18 以下版本可使用 `upgradeCompatibility`，或显式设置该值）；ENI 模式下 operator 需要 `ec2:DescribeRouteTables`；`io.cilium.k8s.policy.serviceaccount` 加入默认身份标签，升级时会导致身份暂时频繁变动。

**1.19**（2934 次提交）：启用本地集群策略默认范围；默认禁用相互认证；多池 IPAM 升级为稳定版；OCI Helm Chart；ztunnel beta；IPsec 和 WireGuard 的严格加密模式；弃用 Kafka 策略字段并移除 `FromRequires/ToRequires`；移除 BGPv1；自动安装 MCS-API CRD（`clustermesh.mcsapi.installCRDs`）；重新设计证书生成方式，CronJob 不再是 Helm hook（更适配 Argo CD 和 `--wait`）；Gateway API 1.4；GAMMA GRPCRoute。

**1.20**（2026-07-29）：Gateway API 1.6.1（ListenerSet、BackendTLSPolicy、TCPRoute/UDPRoute、ExternalAuth、CORS）；数据路径插件；`bpf.datapathMode=auto`；出口网关 IPv6 出口 IP；通过 `cilium-dbg shell -- bgp/*` 使用 BGP 和 GoBGP 4.6.1；ENI IPv6（beta）；从 cluster-pool 原地迁移到 multi-pool；`PreferSameZone`/`PreferSameNode` 流量分配；通过 `service.cilium.io/weight` 设置 Maglev 权重（0 表示排空）；MCS-API 稳定版；`cluster-mesh` 策略 entity；Kubernetes ClusterNetworkPolicy admin/baseline 层级；ConfigMap 漂移检测；`cilium-cni` 二进制文件从 77 MB 缩减至 16 MB；K8s 1.36、Envoy 1.37.x。**1.20 中移除的功能**：Envoy Go 扩展（proxylib）、Kafka 感知型 L7 策略、`CiliumNodeConfig` `v2alpha1`、`clustermesh.enableMCSAPISupport`（改用 `clustermesh.mcsapi.enabled`）、Cluster Mesh 的证书作为 values、`cilium-docker-plugin`、旧版 `encryption.strictMode.*` 标志（现在为 `encryption.strictMode.egress.*`）、`--node-port-algorithm`/`--node-port-mode`、`--ces-slice-mode`、`encryption.ipsec.interface`。**行为变更**：`bpf.tproxy=true` 与 netkit 不兼容；在集群内，若客户端 Pod 未使用 SocketLB（或设置了 `socketLB.hostNamespaceOnly=true`），其访问 NodePort 的流量现在会在客户端 Pod 进行负载均衡，因此客户端出口和后端入口策略都必须允许该流量；空的 `CiliumNetworkPolicy`/`CiliumClusterwideNetworkPolicy`（没有 `spec`/`specs`）会在准入时被拒绝；Cluster Mesh 自动生成的证书默认有效期为一年，并由每四个月运行一次的 CronJob 重新生成；certgen 强制要求 CA 有效期 >= 叶证书有效期（设置 `certgen.enforceCAValidityThroughoutLeavesDuration=false` 可禁用此检查）。

**1.21 预发布版**（v1.21.0-pre.3）：增量 xDS（`envoy.xdsMode=delta-split`）；Cilium Network Driver（DRA、SR-IOV）；Gateway API 会话持久性；策略中支持 AWS 托管前缀列表；无条件启用 KVStoreMesh；Cluster Mesh 的 `authMode` 默认值为 `cluster`；移除相互认证；弃用 `encryption.nodeEncryption`（WireGuard），计划在 1.22 移除；移除 operator 标志 `--aws-use-primary-address`（改用 `eni.nodeSpec.usePrimaryAddress`）；不再将 Gateway/GAMMA 基础设施元数据中的 `cec.cilium.io/*` 注解传播到生成的 `CiliumEnvoyConfig`；operator 自动迁移过时对象的存储版本；Kubernetes 库 1.37。pre.2 发布说明中的“默认启用 BPF 伪装”未反映在 pre.3 树中（见“验证限制”）。

## 3. 1.20.1 到 1.20.2 的变更

`gh api repos/cilium/cilium/compare/v1.20.1...v1.20.2` 报告了 204 次提交（API 会将文件列表截断到 300 项，因此变更文件数并不可靠）。尚未审核提交列表中类似功能的条目，因此在认定升级风险较低之前，请先阅读发布说明；其中有若干修复对特定配置很重要。

| 领域 | 修复内容 |
|---|---|
| AWS ENI IPAM | 即使前缀委派的 IP 仍在使用，operator 也会将其作为单个 IP 释放；子网的前缀耗尽时分配失败；ENI 模式下，当 `ipv4NativeRoutingCIDR` 是 VPC 的辅助 CIDR 时，agent 启动时崩溃；修复 IPv6 ENI 路由问题（健康检查端点、入口流量、IPsec）；伪装配置变更后恢复 ENI endpoint 路由规则；降低 EC2 IMDS 负载 |
| Cluster Mesh | 修复一种罕见竞态，避免被移除的远程集群仍保持连接；加强对从 Cluster Mesh 接收的 Service 后端的验证；clustermesh-apiserver etcd 用户管理在配置变更时未撤销过期角色（Helm Chart 用户不受影响） |
| 升级 | 使用 Cilium 1.15 或更早版本创建的集群升级失败，因为 `CiliumNodeConfig` 的 `v2alpha1` CRD 版本已被移除。将此类集群升级到 1.20 时，请使用 1.20.2 或更高版本 |
| 被忽略的选项 | 五个之前会被接受但静默忽略的选项现在可正常工作：自定义 CNI 配置下的 `vtep-sync-interval`、`enable-xt-socket-fallback`、`eni-delete-on-termination`，非 chaining 模式下的 Helm `enableIdentityMark`，以及 `lb-retry-backoff-max`；另外还修复了四个从未传递到其 sink 的 Hubble 设置 |
| 数据路径 | 修复将分片 UDP 误判为 WireGuard、SNAT LB 流量中的 ICMP 错误校验和、DSR 恢复和 PMTU ICMP 源地址、`externalTrafficPolicy: Local` 下的 L2 通告、LocalRedirectPolicy 回归问题，以及 `policy-deny-response: icmp` 出口拒绝指标 |
| 策略 | 更改 NetworkPolicy 后立即创建的 Pod，其 revision 最长可能两分钟显示为过期；使用命名端口时并发操作导致策略映射崩溃；身份保留时间是预期的两倍 |
| Gateway API | `HTTPRoute` ExternalAuth 现在会在 `backendRef` 无效时采用 fail-closed；文档说明，当 `bpf.tproxy` 为 false（默认值）时，Gateway API 需要 iptables 和 netfilter TPROXY 模块 |
| BGP | `defaultGateway` peer 自动发现选错路由表 |

1.20.2 中的镜像和 Chart 升级：certgen 从 v0.4.9 升至 v0.4.11；Envoy 从 v1.37.5 升至 v1.37.6；hubble-ui 从 v0.13.5 升至 v0.13.6；SPIRE 从 1.15.2 升至 1.15.3。`values.yaml` 差异仅包含镜像标签和一个 Schema 注解，并且现在只有在设置 `enableIdentityMark` 时才会渲染 `enable-identity-mark` ConfigMap 键。

1.20.2 的文档变更：从 `system_requirements.rst` 的内核配置要求列表中移除了两项（`CONFIG_CRYPTO_USER_API_HASH` 和 `CONFIG_INET_XFRM_MODE_TUNNEL`），并在 Cluster Mesh 简介中新增“安全”一节：Mesh 中的所有集群构成单一信任域，因此只能连接彼此信任且安全态势相当的集群。

建议：ENI 用户、Cluster Mesh 部署，以及使用 Cilium 1.15 或更早版本创建的集群，都使用 `--version 1.20.2`。

## 4. 兼容性与要求

### 4.1 版本兼容性

| 项目 | 1.20.2 | 1.21.0-pre.3 |
|---|---|---|
| Kubernetes（已测试） | 1.33、1.34、1.35、1.36 | 1.34、1.35、1.36、1.37 |
| Linux 内核 | >= 5.10（RHEL 8.10：4.18） | >= 5.10 |
| clang/LLVM（仅原生 agent 构建） | >= 18.1 | >= 21.1 |
| Gateway API CRD | 必需 v1.6.1 | v1.6.1 |
| Helm Chart `kubeVersion` | `>= 1.21.0-0`（Chart 约束，并非已测试范围） | 相同 |
| Cilium CLI | 0.20.1 | 不适用 |
| Hubble CLI | 1.20.2 | 不适用 |

1.20.2 系统要求中针对特定功能的最低内核版本：AMD64 上的多播 >= 5.10，AArch64 上 >= 6.0；IPv6 BIG TCP >= 5.19；IPv4 BIG TCP >= 6.3；netkit >= 6.8，且需设置 `CONFIG_NETKIT=y`。1.19 的说明：IPsec 与 kube-proxy 替换、BPF 伪装同时使用时会自动启用 BPF 主机路由，这要求内核包含针对 CVE-2025-37959 的修复。

Cluster Mesh 还有一项约束：所有互连集群的 Cilium 版本相差不能超过一个次要版本（例如，1.19.x 可以加入 1.18.x 和 1.20.x，但不能加入 1.17.x）。

### 4.2 端口

节点间仅通过安全组引用或私有 CIDR 开放以下端口（绝不要使用 `0.0.0.0/0`）：

| 端口 | 用途 |
|---|---|
| UDP 8472 | VXLAN 隧道 |
| UDP 6081 | Geneve 隧道 |
| TCP 4240 加 ICMP 类型 8/0 | 健康检查 |
| TCP 4244 | Hubble server |
| TCP 4245 | Hubble Relay |
| UDP 51871 | WireGuard |
| ESP（IP 协议 50） | IPsec（除非规则允许，否则 AWS 安全组会阻止 ESP） |
| TCP 4250 | 相互认证（存在于 1.20 文档中；已从 1.21 文档中移除） |
| TCP 2379 | 集群间的 clustermesh-apiserver |

### 4.3 Gateway API CRD

Cilium 1.20 要求 Gateway API CRD v1.6.1（`Documentation/conf.py` 中的 `gateway_api_version = 'v1.6.1'`，`go.mod` 中的 `sigs.k8s.io/gateway-api v1.6.1`）。Helm Chart 不会安装这些 CRD。必需 CRD：GatewayClass、Gateway、HTTPRoute、GRPCRoute、ReferenceGrant、BackendTLSPolicy、TLSRoute。可选 CRD（缺失时功能仍保持禁用）：TCPRoute、UDPRoute、ListenerSet。前置条件：`kubeProxyReplacement=true`、`l7Proxy=true`，并且需要 iptables 和 TPROXY 模块，除非设置 `bpf.tproxy=true`（beta）。使用 `kubectl apply --server-side` 应用。

TLSRoute 注意事项：如果已经使用 TLSRoute，请安装 experimental-channel 的 TLSRoute v1.6.1，其中仍使用 `v1alpha2`。安装 standard-channel 的 v1.6 TLSRoute 会导致现有 TLSRoute 对象无法读取（实际上会消失）。请先备份这些对象（`kubectl get tlsroutes -A -o yaml`）。

## 5. 使用 Helm 安装

Helm Chart 可从两个位置获取：

| 位置 | 状态 |
|---|---|
| `oci://quay.io/cilium/charts/cilium` | 自 1.19 起文档推荐；Chart 由 cosign 签名，可按摘要固定版本 |
| `https://helm.cilium.io/`（`helm repo add cilium`） | 传统仓库，完全受支持 |

Chart 版本号不带 `v` 前缀（`--version 1.20.2`）；镜像标签带 `v` 前缀。OCI 仓库不支持 `helm search`；使用 `crane ls quay.io/cilium/charts/cilium` 列出版本。验证 Chart 签名：

```bash
cosign verify \
  --certificate-identity-regexp='https://github.com/cilium/cilium/.*' \
  --certificate-oidc-issuer=https://token.actions.githubusercontent.com \
  quay.io/cilium/charts/cilium:1.20.2
```

请将 values 保存在版本控制下的文件中，并使用 `-f values.yaml` 安装；不要依赖一大堆 `--set` 标志，因为第 7 节要求每次次要版本升级时都重新提供 values。

## 6. EKS 安装细节

### 6.1 选择哪种模式

| 模式 | Helm | 数据路径 / IPAM | 备注 |
|---|---|---|---|
| ENI（EKS 的上游默认模式） | `eni.enabled=true` | 原生路由（当 `eni.enabled` 时，Chart 默认将 `routingMode` 设为 native）、AWS ENI IPAM、Kubernetes CRD 数据存储 | Pod 获得可通过 VPC 路由的 IP；operator 需要 EC2 API 权限；Cilium 节点上不能运行 `aws-node` |
| Overlay | 不设置 `eni.enabled`（Chart 默认使用隧道/VXLAN） | VXLAN、cluster-pool IPAM | 每个节点上的 Pod 数量可超过 ENI 限制；Pod 到 VPC 的流量会 SNAT 为节点 IP；EKS API server 无法路由到 overlay Pod IP，因此 webhook 必须使用 host network，或通过 Service/Ingress 访问；清除 VPC CNI 遗留的 `AWS-SNAT-CHAIN-0/1` 和 `AWS-CONNMARK-CHAIN-0/1` iptables 链 |
| 在 VPC CNI 上进行 chaining | `cni.chainingMode=aws-cni`、`cni.exclusive=false`、`enableIPv4Masquerade=false`、`routingMode=native` | VPC CNI 负责网络，Cilium 增加策略/可见性 | 需要 VPC CNI >= 1.11.2；启用后重启现有 Pod。chaining 的限制列于上游文档（`cni-chaining-limitations.rst`）；选择此模式前请先阅读 |
| EKS Hybrid Nodes | AWS 构建的 Chart `oci://public.ecr.aws/eks/cilium/cilium` | VXLAN overlay、cluster-pool | 见 6.4 |
| EKS Auto Mode | 不支持 | 不适用 | 见 6.5 |

### 6.2 安装 ENI 模式

Cilium 会管理 ENI，因此不要让 VPC CNI 在由 Cilium 管理的节点上运行。使用不会出现在任何节点上的节点选择器，为 `aws-node` DaemonSet 打补丁（上游命令，原样引用）：

```bash
kubectl -n kube-system patch daemonset aws-node --type='strategic' \
  -p='{"spec":{"template":{"spec":{"nodeSelector":{"io.cilium/aws-node-enabled":"true"}}}}}'
```

为托管节点组添加污点，使应用 Pod 等待 Cilium 就绪（上游建议）：

```yaml
# eksctl ClusterConfig fragment
managedNodeGroups:
- name: ng-1
  taints:
  - key: "node.cilium.io/agent-not-ready"
    value: "true"
    effect: "NoExecute"
```

values 文件（所有键都存在于 1.20.2 Chart 中；`eni.enabled=true` 会设置 operator 镜像、endpoint 路由、CiliumNode 管理和 IPv4 伪装默认值；如果未设置 `eni.enabled=true` 却设置了 `ipam.mode=eni`，Chart 验证会失败）：

```yaml
# values-eks-eni.yaml  (Cilium 1.20.2)
eni:
  enabled: true
kubeProxyReplacement: true
k8sServiceHost: <EKS-API-ENDPOINT-FQDN-without-scheme>
k8sServicePort: 443
cluster:
  name: eks-a
  id: 1   # keep below 128 in ENI mode (see the cluster.id note in the Helm reference)
```

```bash
helm install cilium oci://quay.io/cilium/charts/cilium --version 1.20.2 \
  -n kube-system -f values-eks-eni.yaml
```

说明：

- 使用 kube-proxy 替换时，必须在移除 kube-proxy 之前设置 `k8sServiceHost` 和 `k8sServicePort`；否则 agent 无法连接 API server。
- operator 需要 EC2 权限（见上游的 `ec2privileges` 一节），并且从 1.18 起还需要 `ec2:DescribeRouteTables`。
- 1.18 将 ENI 模式下 `enableIPv4Masquerade` 的默认值改为 false。如果升级早于 1.18 的 ENI 集群且依赖伪装，请显式设置该值或使用 `upgradeCompatibility`。
- ENI IPv6 在 1.20 中为 beta（`eni.rst`）。一处上游页面（`requirements-eks.rst`）仍称 ENI 仅支持 IPv4；请以发布说明和 `eni.rst` 为准。
- ENI 模式请使用 1.20.2：该版本修复了前缀委派释放、子网前缀耗尽时的分配，以及辅助 VPC CIDR 下的原生路由崩溃问题。
- Pod IP 来自 `default` 池；在 ENI 模式下，不使用 `CiliumPodIPPool` 和 `ipam.cilium.io/ip-pool` 注解（`eni.rst`）。见 [IPAM](10-ipam-deep-dive.md)。

### 6.3 AMI

1.20.2 系统要求将 Amazon Linux 2 和 Bottlerocket 列为受支持（所有版本），Ubuntu >= 20.04、RHEL >= 8.6、Talos >= 1.5.0 和 Flatcar（ENI 存在 DHCP 注意事项）。未明确列出 Amazon Linux 2023；其内核版本高于 5.10 的最低要求，但这只是推断，并非上游说明。AWS 的 Hybrid Nodes 文档指出，Ubuntu 20.04 和 RHEL 8 不满足 Cilium 1.18.3 的内核要求。

### 6.4 EKS Hybrid Nodes

AWS 仅通过公共 ECR 仓库 `oci://public.ecr.aws/eks/cilium/cilium` 中由 AWS 维护的构建版本支持在混合节点上运行 Cilium（AWS 文档中列出了 `1.17.9-0` 和 `1.18.3-0` 等版本；本次审查未验证更新 AWS 构建版本的列表）。VPC CNI 与混合节点不兼容。AWS 默认配置为使用 cluster-pool IPAM 的 VXLAN overlay；池 CIDR 必须与 EKS 远程 Pod 网络相同，不得与节点、VPC 或 Service CIDR 重叠，并且部署后不得更改。通过 `eks.amazonaws.com/compute-type In hybrid` 亲和性将 agent 和 operator 固定到混合节点，并使用 BGP Control Plane 使 Pod CIDR 可路由。AWS 支持表将 Cilium Ingress 和 Cilium Gateway 列为混合节点支持的功能（默认配置；见 AWS 的 [CNI](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html) 和 [Ingress](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-ingress.html) 页面）。`envoy.enabled: false` 只出现在 AWS 基线示例 values 中；由于 Cilium Ingress/Gateway 和 L7 网络策略需要 Envoy，若使用这些功能，请按照 AWS Ingress 页面中的说明启用 Envoy。此配置不支持在 AWS 云节点上运行 Cilium。

### 6.5 EKS Auto Mode

EKS Auto Mode 无法与 Cilium 配合使用。AWS 文档说明 Auto Mode 不支持备用 CNI 插件或网络策略插件（EKS 用户指南中的“alternate CNI plugins”和“auto networking”页面），上游 Cilium 文档也没有 Auto Mode 页面。若要使用 Cilium，请采用标准托管节点组或自我管理的节点。

### 6.6 本仓库的对外暴露规则

本章中的内容都不需要公共监听器。如果 VPC 外部的客户端必须访问应用，请使用 CloudFront，通过 VPC origin 连接到内部 ALB/NLB。clustermesh-apiserver Service 也必须为内部 Service（第 14 节）。

## 7. 升级与回滚流程

### 7.1 规则

1. 只测试相邻次要版本之间的升级和回滚（1.19 到 1.20，再回到 1.19）。不要跳过次要版本。
2. 先升级到当前次要版本的最新补丁版，以确保有一个包含所有修复的回滚目标。
3. 将所有组件（agent、operator、Hubble Relay、clustermesh-apiserver）升级到相同版本；不要只升级 agent。
4. L3/L4 流量几乎不受影响或完全不受影响；经由用户空间代理（L7 策略、Ingress、Gateway API、Envoy）的连接会中断，客户端必须重新连接。新策略规则会在节点的 agent 恢复运行后才应用到该节点。
5. 不要在跨次要版本升级时使用 `helm upgrade --reuse-values`：它会忽略新的 Chart 默认值，并可能渲染出错误的清单。只有在 Chart 版本不变时（例如本章后面的 Cluster Mesh 配置升级）才可使用 `--reuse-values`。
6. 将 `upgradeCompatibility` 设置为最初安装时使用的次要版本（而不是正在升级的版本）。它会在渲染后的 ConfigMap 中固定旧默认值；例如，它会恢复 1.18 之前 ENI 伪装的默认值。
7. 使用 1.15 或更早版本创建的集群，请升级到 1.20.2 或更高版本，不要升级到 1.20.0/1.20.1。

### 7.2 流程

```bash
# 0. Save and review current values for renamed/removed keys
helm get values cilium -n kube-system -o yaml > old-values.yaml

# 1. Pre-flight: pre-pulls the new image on every node and validates existing CNPs
helm install cilium-preflight oci://quay.io/cilium/charts/cilium --version 1.20.2 \
  -n kube-system \
  --set preflight.enabled=true --set agent=false --set operator.enabled=false
#   (add k8sServiceHost/k8sServicePort when kube-proxy replacement is on)
kubectl -n kube-system get ds cilium-pre-flight-check   # READY must equal the node count
kubectl -n kube-system get deploy cilium-pre-flight-check   # must be 1/1
kubectl -n kube-system logs deployment/cilium-pre-flight-check -c cnp-validator --previous
helm delete cilium-preflight -n kube-system

# 2. Upgrade (NO --reuse-values); 1.19 is the minor you installed originally in this example
helm upgrade cilium oci://quay.io/cilium/charts/cilium --version 1.20.2 \
  -n kube-system -f old-values.yaml --set upgradeCompatibility=1.19

# 3. Watch
kubectl -n kube-system rollout status ds/cilium
kubectl -n kube-system rollout status deploy/cilium-operator
cilium status --wait
```

如果预检 Deployment 持续显示 `READY 0/1`，表示至少有一个现有 CiliumNetworkPolicy 在新版本下未通过验证；请在升级前修复该策略。

### 7.3 回滚

```bash
helm history cilium -n kube-system
helm rollback cilium <REVISION> -n kube-system
# or, for the DaemonSet only:
kubectl -n kube-system rollout undo daemonset/cilium
```

如果已经使用新次要版本的功能（新的 CR、ConfigMap opt-in），请在回滚前阅读该版本的升级说明；回滚会恢复旧清单，但不会移除新版本创建的对象。

### 7.4 CRD 处理

| CRD 系列 | 安装/更新者 | 操作 |
|---|---|---|
| Cilium CRD（`cilium.io`） | operator/agent 启动时注册并更新 | 无需操作，但升级后请使用 `kubectl get crd \| grep cilium.io` 验证。1.20 移除了 `CiliumNodeConfig` `v2alpha1`；请使用 `cilium.io/v2` |
| Gateway API | 由你手动执行（`kubectl apply --server-side`） | 与第 4.3 节中的版本一致；先备份 TLSRoute |
| MCS-API（`multicluster.x-k8s.io`） | 设置 `clustermesh.mcsapi.enabled=true` 时由 Chart 安装；除非设置 `clustermesh.mcsapi.installCRDs=false`（自 1.19 起） | 如果由其他控制器管理，请设置 `installCRDs=false` |
| 过时的已存储版本 | **[1.21 预发布版]** operator 自动迁移存储版本 | `CiliumPodIPPool` `v2` 成为存储版本 |

### 7.5 各次要版本升级时需要检查的事项

务必阅读目标次要版本的“升级说明”。上文列出的常见问题包括：ENI 伪装默认值和 `ec2:DescribeRouteTables`（1.18）；新增 ServiceAccount 标签导致身份标签变动（1.18）；`policy-default-local-cluster` 改为 true（1.19，见第 13 节）；默认禁用相互认证（1.19）；移除选项以及 Kafka/proxylib 的移除（1.20）；`bpf.tproxy` 与 netkit 的兼容性以及 NodePort 在客户端侧进行负载均衡（1.20）；默认 `authMode=cluster` 和移除 `kvstoremesh.enabled` value（1.21 预发布版）。

## 8. Day-2 配置

### 8.1 ConfigMap 漂移检测

许多选项只有在 agent 重启后才会生效。编辑 `cilium-config` ConfigMap（通过 `helm upgrade` 或 `cilium config set`）后，运行中的 agent 可能与 ConfigMap 不一致。漂移检测可以让这种差异变得可观测。该功能在 1.20.0 中原生支持，并已回移至 1.18.x 和 1.19.x 补丁版（v1.18.14 和 v1.19.8 Chart 中有此功能，但 v1.18.0 和 v1.19.0 Chart 中没有）。

```yaml
configDriftDetection:
  enabled: true        # enable-dynamic-config: watch the ConfigMap
  driftChecker: true   # enable-drift-checker: compare desired vs active
  ignoredKeys: []      # for example ["devices"] for keys that are intentionally different
```

agent 会针对每个不匹配的键记录警告，并暴露 gauge 指标 `cilium_drift_checker_config_delta`。`0` 表示同步；大于 0 表示 agent 尚未应用当前 ConfigMap，需要重启。若 `cilium_drift_checker_config_delta > 0` 的持续时间超过你的发布窗口，请触发告警。

默认情况下，`cilium config set <key> <value>` 会编辑 ConfigMap 并重启 agent；传入 `--restart=false` 可推迟重启，让漂移 gauge 显示待应用的变更。

### 8.2 CiliumNodeConfig（逐节点覆盖）

`CiliumNodeConfig`（`apiVersion: cilium.io/v2`，位于 `kube-system` 命名空间）会覆盖与 `spec.nodeSelector` 匹配的节点上的 ConfigMap/agent 键（空选择器 `{}` 匹配所有节点）。只有在 agent Pod 重新创建或节点重启后，变更才会生效。`v2alpha1` 已在 1.20 中移除。

```yaml
apiVersion: cilium.io/v2
kind: CiliumNodeConfig
metadata:
  namespace: kube-system
  name: enable-xdp
spec:
  nodeSelector:
    matchLabels:
      io.cilium.xdp-offload: "true"
  defaults:
    bpf-lb-acceleration: native
```

常见用途：仅在具有合适硬件的节点上启用 XDP 或 IPv6 BIG TCP，以及逐步推出 kube-proxy 替换（为已迁移节点添加标签 `io.cilium.migration/kube-proxy-replacement=true`，为 kube-proxy DaemonSet 打补丁，使其对该标签使用 `NotIn` 亲和性，在 CiliumNodeConfig 中设置 `kube-proxy-replacement: "true"`，然后逐节点删除 agent Pod）。必须在 kube-proxy 停止运行之前设置 `k8sServiceHost` 和 `k8sServicePort`。

### 8.3 从 KVStore 迁移到 CRD 身份（“双写”，beta）

此功能在 1.17 中引入，在 1.20.2 和 1.21 pre.3 中仍标记为 beta。分配模式是 agent 选项 `--identity-allocation-mode`，通过 Helm value `identityAllocationMode` 设置（该 value 会在 Chart 中渲染为 ConfigMap 键 `identity-allocation-mode`）。

| 步骤 | 模式 | 推出顺序 | 数据源 |
|---|---|---|---|
| 0 | `kvstore` | | KVStore |
| 1 | `doublewrite-readkvstore` | operator，然后是 agent | KVStore（身份也会写入 CRD，但不会使用） |
| 2 | `doublewrite-readcrd` | operator，然后是 agent | CRD（仍写入 KVStore，以便快速回滚） |
| 3 | `crd` | agent，然后是 operator | 仅 CRD；可以停用 KVStore |

每个步骤之间都要等待状态收敛。operator 会在 `cilium_operator` 命名空间中暴露 gauge 指标。上游升级页面仍列出旧名称 `cilium_operator_identity_*_count`，但 v1.20.2 中 `operator/doublewrite/metrics.go` 的代码注册了 `doublewrite_crd_identities`、`doublewrite_kvstore_identities`、`doublewrite_crd_only_identities` 和 `doublewrite_kvstore_only_identities`，它们显示为 `cilium_operator_doublewrite_*`。请在你的版本中检查 operator 指标端口上的 `curl` 输出，以确认确切名称。由于 KVStore 和 CRD 垃圾回收在不同时间运行（`--identity-gc-interval`、`--identity-heartbeat-timeout`），短暂的差异是正常的。反向迁移（从 CRD 到 KVStore）可通过反向重复这些步骤完成。全新状态恢复：在没有 agent 以 `crd` 模式运行时，执行 `kubectl delete ciliumid --all`。

一次性工具 `cilium-dbg preflight migrate-identity` 在 1.20.2 文档中有说明，但存在限制（不允许身份频繁变动，且不容易回滚）；该工具已在 1.21 预发布版中弃用，请改用双写。

## 9. Cluster Mesh 架构

Cluster Mesh 将多个 Kubernetes 集群的控制平面连接起来，以共享身份、endpoint、节点和 Service；Pod 流量则直接在节点之间传输，不经过网关或代理。

```
 Cluster 1                                         Cluster 2
 ┌──────────────────────────────┐                  ┌──────────────────────────────┐
 │ clustermesh-apiserver (Deploy)│                 │ clustermesh-apiserver (Deploy)│
 │  ┌────────┐ ┌──────────────┐ │  mTLS etcd 2379  │  ┌────────┐ ┌──────────────┐ │
 │  │ etcd   │◄┤ apiserver    │ │◄────────────────►│  │ etcd   │◄┤ apiserver    │ │
 │  │(local  │ │ (sync local  │ │  (via internal LB│  │        │ │              │ │
 │  │ state) │ │  state -> etcd)│ │   / NodePort)   │  │        │ │              │ │
 │  └───▲────┘ └──────────────┘ │                  │  └───▲────┘ └──────────────┘ │
 │      │      ┌──────────────┐ │                  │      │      ┌──────────────┐ │
 │      └──────┤ kvstoremesh  │─┼─ pulls remote ──►│      └──────┤ kvstoremesh  │ │
 │             └──────▲───────┘ │   cluster state  │             └──────▲───────┘ │
 │   agents read ONLY │ local   │                  │   agents read ONLY │ local   │
 │   ┌────────────────┴─┐       │                  │   ┌────────────────┴─┐       │
 │   │ cilium-agent (DS)│       │                  │   │ cilium-agent (DS)│       │
 │   └─────────┬────────┘       │                  │   └─────────┬────────┘       │
 └─────────────┼────────────────┘                  └─────────────┼────────────────┘
               └──────── Pod -> Pod, node to node (VXLAN/Geneve or native) ───────┘
```

组件（v1.20.2 `intro.rst`、`values.yaml`）：

- **clustermesh-apiserver** 是一个包含三个容器的 Deployment。`etcd` 是一个不带持久化存储的嵌入式单实例；启动时会从 Kubernetes API server 重建其状态，并通过 mTLS 暴露。`apiserver` 会将本地 Cilium 和 Kubernetes 状态（节点、endpoint、身份、Service）同步到该 etcd（`etcdQPS: 50`）。`kvstoremesh` 会将每个远程集群的状态拉取到本地 etcd 缓存（`etcdQPS: 100`）。
- **KVStoreMesh**：agent 只从本地缓存读取远程状态，因此每个 agent 不必分别与每个远程 etcd 建立连接。自 1.16 起默认启用；`clustermesh.apiserver.kvstoremesh.enabled` value 在 1.18 中已弃用；在 **[1.21 预发布版]** 中无条件启用，并移除了该 value。
- **副本**：`clustermesh.apiserver.replicas` 默认值为 1。每个副本运行自己的 etcd 集群；远程客户端通过 Service 选择其中一个副本。`service.enableSessionAffinity`（默认 `HAOnly`，还可选 `Always`、`Never`）可减少重新连接后的完整同步。默认禁用 `podDisruptionBudget`。
- **KVStore 模式**：如果 Cilium 已经使用外部 etcd 作为身份/状态存储，Cluster Mesh 可以复用它（`clustermesh.apiserver.kvstoremesh.kvstoreMode: external`）；`external` 不能与 `crd` 身份分配模式同时使用。
- **单一信任域**（1.20.2 `intro.rst`）：被攻陷的集群可能污染其他集群，因此只能连接彼此信任且安全态势相当的集群。

### 9.1 数据路径

远程 Pod 会在本地 ipcache 中显示，远程节点被用作隧道端点（overlay），或者通过底层网络路由（原生路由）。由于身份中包含集群 ID，集群 1 对来自集群 2 中某个 Pod 的流量进行策略判定时，会使用该远程 Pod 的数字身份，因此无需任何网关即可正常工作。这就是为什么 Pod CIDR 不得重叠、节点 IP 必须互通的原因。

## 10. Cluster Mesh 配置

### 10.1 前置条件

| 要求 | 详情 |
|---|---|
| 相同的数据路径模式 | 所有集群均使用 overlay，或均使用原生路由 |
| Cilium 次要版本差异 | 最多相差一个次要版本 |
| Pod CIDR 唯一且不重叠 | 所有集群中的所有节点之间都不能重叠 |
| 节点间可达 | 使用各节点的 InternalIP（peering、TGW 或 VPN） |
| 防火墙 | TCP 2379（clustermesh-apiserver）、TCP 4240 和 ICMP（健康检查）、UDP 8472/6081（隧道）、UDP 51871（WireGuard） |
| 仅原生路由模式 | `ipv4NativeRoutingCIDR` 必须覆盖每个集群的 Pod CIDR（例如 `10.0.0.0/8`），并且 Pod 的所有端口都必须能在集群间路由 |

### 10.2 集群名称和 ID

| 设置 | 规则 |
|---|---|
| `cluster.name` | 最多 32 个字符，正则表达式 `^([a-z0-9][-a-z0-9]*)?[a-z0-9]$`（`pkg/clustermesh/types/types.go`）；每个集群必须唯一。ID 非零时不能使用 `default` |
| `cluster.id` | 默认范围为 1 到 255；0 表示未设置且为保留值。设置 `maxConnectedClusters: 511` 时，范围扩展到 511。**ENI 模式和 aws-cni chaining**：除非设置 `extraConfig.allow-unsafe-policy-skb-usage=true`，否则 Chart 会拒绝 128-255（以及 `maxConnectedClusters: 511` 时的 384-511）（`templates/validate.yaml:160-168`、cilium/cilium#21330）；在 ENI 模式的 EKS 上，请使用小于 128 的 ID |
| `clustermesh.maxConnectedClusters` | `255`（默认）或 `511`；所有集群中的值必须相同；只能在安装时设置 |

权衡：集群 ID 会占用数字身份中的若干位。集群数量为 255 时，每个集群最多可有 65535 个本地身份；集群数量为 511 时，最多降至 32767。在运行中的集群上更改 `maxConnectedClusters` 可能会中断连接并导致策略执行错误。`values.yaml` 中关于 `cluster.id` 的注释仍写着 1 到 255；对于 511 的情况，该注释已过时。在运行中的集群上更改集群名称或 ID 需要重启所有工作负载，因为身份中包含集群 ID。

### 10.3 TLS 和 authMode

| 值 | 含义 |
|---|---|
| `clustermesh.apiserver.tls.auto.method` | `helm`（证书只会在 `helm upgrade` 时续期，因此至少每年升级一次）、`cronJob`（默认计划为 `0 0 1 */4 *`，每四个月运行一次）、`certmanager` |
| `tls.auto.certValidityDuration` | `365` 天 |
| 共享 CA | 所有集群必须共享同一个 CA：启用前将 `cilium-ca` Secret 复制到其他集群，或设置 `tls.caBundle` |
| 用户提供的证书 | Secret：`clustermesh-apiserver-{server,admin,remote,local}-cert`；CN：server 为 `clustermesh-apiserver.<ns>.svc`（SAN 包括 `*.mesh.cilium.io`、`127.0.0.1`、`::1`、额外 DNS 名称），admin 为 `admin-<cluster>`，local 为 `local-<cluster>`，remote 在 1.20 中为 `remote`，在 `cluster` 模式中为 `remote-<cluster-name>` |

`authMode` 控制每个集群连接远程 clustermesh-apiserver 时使用哪个 etcd 用户：

| authMode | 行为 | 默认版本 |
|---|---|---|
| `legacy` | 所有集群都使用用户 `remote` | 1.17、1.18（`values.yaml`：v1.17.18 第 3416 行，v1.18.14 第 3634 行） |
| `migration` | 创建每集群独立的用户，但身份验证仍使用 `remote`；在不中断的情况下从 legacy 切换到 cluster 或反向切换时必须使用 | 1.19、1.20 |
| `cluster` | 每个集群都以 `remote-<cluster-name>` 身份进行身份验证；只有在共享同一个 CA 时才有意义 | **[1.21 预发布版]** |
| `cluster-strict` | **[1.21 预发布版]** 类似 `cluster`，但不保留共享的 `remote` 用户；只有在所有集群都使用 `cluster` 后才启用 | - |

1.21 操作：如果设置了 `clustermesh.useAPIServer=true` 和 `tls.auto.enabled=false`，请使用 CN `remote-<cluster-name>` 重新签发远程证书，或将 `authMode` 设回 `migration` 或 `legacy`。使用自动证书时，预计迁移过程对用户透明。当 `clustermesh.config.enabled=false` 时，必须自行创建 `clustermesh-remote-users` ConfigMap（1.19 说明）。证书有效期变更：1.19 重新设计了证书生成方式（CronJob 不再是 Helm hook）；1.20 默认有效期为一年，每四个月重新生成，并强制要求 CA 有效期 >= 叶证书有效期；1.20 中的键 `clustermesh.apiserver.tls.server.{extraDnsNames,extraIpAddresses}` 已移至 `clustermesh.apiserver.tls.auto.server.*`。

### 10.4 Helm 配置

每个集群的 values（结构参照上游配置指南；内部 LB 注解采用 AWS Load Balancer Controller 的标准 scheme 注解；未验证 Chart 注释中是否给出了这一注解）：

```yaml
# cluster1.yaml
cluster:
  name: cluster1
  id: 1
clustermesh:
  useAPIServer: true
  config:
    enabled: true
  apiserver:
    service:
      type: LoadBalancer
      annotations:
        service.beta.kubernetes.io/aws-load-balancer-scheme: internal
    tls:
      auto:
        enabled: true
        method: cronJob
        server:
          extraDnsNames:
            - cluster1.example.com
```

```yaml
# clusters.yaml  (shared; the local cluster entry is ignored by each cluster)
clustermesh:
  config:
    clusters:
      cluster1:
        address: cluster1.example.com
        port: 2379
      cluster2:
        address: cluster2.example.com
        port: 2379
```

先复制 CA，再使用已安装的相同 Chart 版本应用配置（这是唯一可以使用 `--reuse-values` 的情况，上游指南也是这样做的）：

```bash
helm upgrade cilium oci://quay.io/cilium/charts/cilium --version 1.20.2 -n kube-system \
  --kube-context $CLUSTER1 --reuse-values -f clusters.yaml -f cluster1.yaml

kubectl --context $CLUSTER1 get secret -n kube-system cilium-ca -o yaml | \
  kubectl --context $CLUSTER2 create -f -

helm upgrade cilium oci://quay.io/cilium/charts/cilium --version 1.20.2 -n kube-system \
  --kube-context $CLUSTER2 --reuse-values -f clusters.yaml -f cluster2.yaml
```

Service 暴露方式：`clustermesh.apiserver.service.type` 默认值为 `NodePort`（`nodePort: 32379`）。上游推荐使用 `LoadBalancer` 以获得稳定地址；`NodePort` 需要稳定的节点 IP；`ClusterIP` 需要在集群间路由 ClusterIP。在 AWS 上，始终使用 `service.beta.kubernetes.io/aws-load-balancer-scheme: internal`（并将 `loadBalancerSourceRanges` 限制为对等 VPC CIDR），或者通过 peering/TGW 使用 NodePort/ClusterIP；面向互联网的 LB 违反本仓库的策略，并会暴露 Mesh 信任域。还应配合安全组，只允许来自对等集群节点安全组或私有 CIDR 的 TCP 2379 流量。

部分 Mesh：为每个集群提供只包含其应连接集群的 `clusters` 映射。也支持为每个集群配置静态 `ips`；**[1.21 预发布版]** 更改静态 IP 不再触发 Pod 重启，并且可以配置 `clustermesh.apiserver.service.port`。

CLI 替代方式（对 Helm 的封装，适合实验）：

```bash
cilium install --set cluster.name=$CLUSTER1 --set cluster.id=1 --context $CLUSTER1
cilium install --set cluster.name=$CLUSTER2 --set cluster.id=2 --context $CLUSTER2
cilium clustermesh enable --context $CLUSTER1
cilium clustermesh enable --context $CLUSTER2
cilium clustermesh connect --context $CLUSTER1 --destination-context $CLUSTER2   # one direction is enough
cilium clustermesh status --context $CLUSTER1 --wait
cilium connectivity test --context $CLUSTER1 --multi-cluster $CLUSTER2
```

### 10.5 命名空间：`defaultGlobalNamespace`

`clustermesh.defaultGlobalNamespace`（默认 `true`；存在于 1.20.2 Chart 中，不存在于 1.19.8 Chart 中）控制是否导出某命名空间的 CiliumEndpoints、CiliumIdentities 和 Service。可使用 `clustermesh.cilium.io/global: "true"` 或 `"false"` 注解命名空间，以覆盖默认值。源命名空间和目标命名空间都必须是 global，才能实现跨集群连接和策略；Global Service 必须位于 global 命名空间中，并带有 Service 注解。将默认值设为 `false` 可限制集群间同步的状态量，有助于提升可扩展性。

### 10.6 过期状态：`cacheTTL`

`clustermesh.cacheTTL` 默认值为 `"0s"`：远程集群断连后，其缓存数据永远不会被撤销。可设置一个时长（例如 `"15m"`），如果在这段时间内未恢复连接，就丢弃过期的远程数据。

## 11. 全局 Service、亲和性与 EndpointSlice 同步

Global Service 在每个集群中使用相同的 Service 名称和命名空间，并带有注解 `service.cilium.io/global: "true"`。所有集群的后端会合并。

| 注解 | 效果 |
|---|---|
| `service.cilium.io/global: "true"` | 将 Service 设为全局。如果任何一个集群未设置此注解或将其设为 false，该集群的 Service 就仍是本地 Service |
| `service.cilium.io/shared: "false"` | 不导出此集群的后端，但仍使用远程后端。如果两侧都设置为 global 且都启用了 shared，每个集群都会看到本地和远程后端；设置 `shared: "false"` 的集群不会导出任何后端 |
| `service.cilium.io/affinity: none\|local\|remote` | `local`：使用健康的本地后端；只有所有本地后端都不可用时才回退到远程后端；`remote` 行为相反；`none`（默认）不偏好任何一方 |
| `service.cilium.io/global-sync-endpoint-slices: "true"` | **Beta。** 还会为远程后端创建 EndpointSlice，使第三方控制器能够看到这些后端；需要设置 Helm `clustermesh.enableEndpointSliceSynchronization=true`，并重启 operator。Headless Global Service 默认启用此功能 |

```yaml
apiVersion: v1
kind: Service
metadata:
  name: rebel-base
  annotations:
    service.cilium.io/global: "true"
    service.cilium.io/affinity: "local"
spec:
  type: ClusterIP
  ports:
  - port: 80
  selector:
    name: rebel-base
```

使用 `cilium-dbg service list --clustermesh-affinity` 检查亲和性（首选后端会显示 `(preferred)`）。限制：只有在使用 kube-proxy 替换（或设置 `socketLB.enabled=true` 和 `socketLB.hostNamespaceOnly=true`）时，Global NodePort 和 host-network 客户端才会将流量负载均衡到远程后端。即使未同步 EndpointSlice，Cilium ingress controller 也能在 Mesh 中工作；其他 ingress controller 可能需要 EndpointSlice 同步。1.19 新增指标：`cilium_agent_clustermesh_remote_cluster_endpoints`。

## 12. MCS-API（多集群 Service）

MCS-API 是 Kubernetes SIG-Multicluster API：`ServiceExport` 发布一个 Service，每个集群都会获得一个 `ServiceImport`，其 DNS 名称为 `<svc>.<ns>.svc.clusterset.local`。Cilium 会将导入项实现为一个名为 `derived-<hash>` 的派生 Service，该 Service 会复用 Global Service 机制，因此这两种机制可以兼容使用。

| 项目 | 值 |
|---|---|
| 成熟度 | 1.19 中为 beta（CRD `multicluster.x-k8s.io/v1alpha1`）；1.20 中为稳定版（`v1beta1`，仍支持 `v1alpha1`） |
| 启用 | `clustermesh.mcsapi.enabled=true`（替代已移除的 `clustermesh.enableMCSAPISupport`） |
| CRD | 由 Chart 安装（`clustermesh.mcsapi.installCRDs`，默认 true） |
| CoreDNS | `clustermesh.mcsapi.corednsAutoConfigure.enabled`（需要 CoreDNS >= 1.12.2，这是 Kubernetes >= 1.35 中的默认版本）。手动配置方式：ClusterRole `coredns-mcsapi`（对 `serviceimports` 执行 list/watch），以及 CoreDNS 的 `multicluster clusterset.local` 插件 |
| 命名空间 | Service 所在的命名空间必须存在于每个集群中 |

```yaml
apiVersion: multicluster.x-k8s.io/v1beta1
kind: ServiceExport
metadata:
  name: rebel-base
spec:
  exportedLabels:
    app.kubernetes.io/name: rebel-base
  exportedAnnotations:
    service.cilium.io/affinity: local
```

跨多个 export 协调的属性：SessionAffinity、Ports（并集）、Type（ClusterSetIP 或 Headless）、InternalTrafficPolicy、TrafficDistribution，以及标签/注解。发生冲突时，Cilium 会在 `ServiceExport` 状态中设置冲突条件，并按创建时间解决冲突，先创建的优先；请修复冲突，不要依赖此解决机制。不支持按集群设置 DNS 名称；请分别导出 `mysvc-eu` 和 `mysvc-us`。StatefulSet Pod 的主机名解析为 `<hostname>.<cluster>.<svc>.<ns>.svc.clusterset.local`。Gateway API 可以将 `ServiceImport` 用作 `backendRef`。**[1.21 预发布版]** 移除前缀后长度超过 40 个字符的镜像 EndpointSlice 名称可能会在升级时重新创建，造成短暂中断。

## 13. 跨集群策略

- **默认范围（1.19+）**：选择器仅匹配本地集群的 endpoint（`policy-default-local-cluster`，Helm `clustermesh.policyDefaultLocalCluster: true`）。在 1.18 及之前，默认范围为所有集群。从 1.18 升级前，请使用 `cilium clustermesh inspect-policy-default-local-cluster --all-namespaces`（或 `-p <namespace>`）进行审查；此前有一则说明称此命令中的 CLI bug 已在 1.21 pre.3 树中修复，但尚未验证，因此请确认你的 CLI 版本输出正确。
- **选择远程集群**：使用标签 `io.cilium.k8s.policy.cluster`：

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-cross-cluster
spec:
  endpointSelector:
    matchLabels:
      name: x-wing
  egress:
  - toEndpoints:
    - matchLabels:
        name: rebel-base
        io.cilium.k8s.policy.cluster: cluster2
```

任意集群：改用 `matchExpressions: [{key: io.cilium.k8s.policy.cluster, operator: Exists}]`。

- **实体**：除非被限制为本地集群（1.18 中新增的选项），否则 `cluster` 包含 Mesh 中的远程节点；1.20 新增 `cluster-mesh`，它覆盖 Mesh 集群中的所有 endpoint，以及 `cluster` 覆盖的全部对象。
- 策略不会复制：必须在每个集群中分别应用策略。
- 相互认证（SPIRE）不支持与 Cluster Mesh 同时使用，并且已在 1.21 预发布版中完全移除；根据本仓库的 service-mesh 说明，ztunnel 也不支持与 Cluster Mesh 同时使用。见 [mTLS、加密和身份](12-mtls-encryption-identity.md)。
- 主机防火墙与 Cluster Mesh 组合使用时存在限制（`host.rst`）。数据平面加密与控制平面使用的 mTLS 相互独立；WireGuard 或 IPsec 必须在所有集群中以相同方式配置，并且必须在集群间开放 UDP 51871。本次未重新验证 Cluster Mesh 与加密组合使用的具体注意事项。

## 14. 在 EKS 上运行 Cluster Mesh

上游的 `eks-clustermesh-prep.rst` 使用 `eksctl`、两个 CIDR 不重叠的 VPC（例如 `10.0.0.0/16` 和 `10.1.0.0/16`，避开 `172.17.0.0/16`）、VPC peering，以及允许来自自身和对等方流量的安全组。该指南还会使用互联网网关创建公共子网。对于本仓库，请按以下方式调整：

- 节点仅使用私有子网；节点不配置公共 IP 或 EIP。
- 对 VPC 执行 peering（或使用 Transit Gateway），并在私有路由表中添加到对等 CIDR 的路由。
- 安全组规则引用两个集群的节点安全组（或私有 CIDR）；绝不要使用 `0.0.0.0/0` 或 `::/0`。
- 通过内部 NLB（`aws-load-balancer-scheme: internal`）或 peering 链路上的 NodePort 暴露 clustermesh-apiserver，并将 `loadBalancerSourceRanges` 设置为对等 VPC CIDR。
- ENI 模式会提供可通过 VPC 路由的 Pod IP，因此原生路由只需确保 `ipv4NativeRoutingCIDR` 覆盖两个 VPC 的 Pod 范围。Overlay 模式只要求节点间可达（UDP 8472）。
- 为每个 EKS 集群使用不同的 `cluster.name`/`cluster.id`，并设置相同的 `maxConnectedClusters`。在 ENI 模式下，`cluster.id` 必须小于 128，因为除非设置 `extraConfig.allow-unsafe-policy-skb-usage=true`，否则 Chart 会拒绝 128-255（以及 `maxConnectedClusters: 511` 时的 384-511）（`validate.yaml:160-168`）。

## 15. 实验

> 本次审查中未在实时集群上运行这些实验；这里只对照上游源码和文档进行了检查。请仅在可随时销毁的集群中运行。

### 实验 1：双集群 Cluster Mesh

前置条件：两个可销毁的集群，节点之间可以互相访问（同一 Docker 主机上的两个 kind 集群，使用不同的 `networking.podSubnet`/`serviceSubnet` 并设置 `disableDefaultCNI: true`；或者两个位于互联 VPC 中的 EKS 集群），Helm 3、Cilium CLI 0.20.1，以及 `$CLUSTER1`/`$CLUSTER2` 上下文。

1. 在每个集群中安装 Cilium 1.20.2，并设置不同的 `cluster.name`、`cluster.id` 和互不重叠的 Pod CIDR（cluster-pool 列表必须不同）。
2. 复制 CA：`kubectl --context $CLUSTER1 get secret -n kube-system cilium-ca -o yaml | kubectl --context $CLUSTER2 create -f -`。
3. 应用第 10.4 节中的 values 文件。在 kind（没有负载均衡器）上，将 `service.type: NodePort` 设为 `NodePort`，并在 `clustermesh.config.clusters.<name>.ips` 中列出节点 IP，端口为 `32379`。
4. 运行 `cilium clustermesh status --context $CLUSTER1 --wait`，然后运行 `cilium connectivity test --context $CLUSTER1 --multi-cluster $CLUSTER2`。

验证：`cilium clustermesh status` 报告 clustermesh-apiserver 已就绪且远程集群已连接；`kubectl exec -n kube-system ds/cilium -c cilium-agent -- cilium-dbg status --all-clusters` 将远程集群列为已就绪，并显示其集群 ID，且 `synchronization status` 全部为 true；`cilium-dbg node list` 中包含远程节点。

清理：在两个集群中运行 `helm uninstall cilium -n kube-system`，或者删除可销毁的集群。连接失败时回滚：移除 `-f clusters.yaml` 中的条目，并使用相同的 Chart 版本再次运行 `helm upgrade`。

### 实验 2：全局 Service、`shared` 和亲和性

前置条件：实验 1。

1. 在两个集群中创建相同的命名空间，以及 Deployment 和 Service `rebel-base`，并设置 `service.cilium.io/global: "true"`；让 Pod 响应其所在集群的名称。
2. 从集群 1 中的客户端 Pod 运行 curl 循环，并观察来自两个集群的响应。
3. 为集群 1 的 Service 添加注解 `service.cilium.io/affinity=local` 并重复测试；响应只来自集群 1。将本地后端缩放到零，观察流量切换到集群 2。
4. 在集群 2 中设置 `service.cilium.io/shared: "false"`，并观察集群 1 看不到集群 2 的后端，而集群 2 仍能访问集群 1。

验证：agent 中的 `cilium-dbg service list --clustermesh-affinity` 显示首选后端；`cilium-dbg bpf lb list` 显示远程后端地址。

清理：在两个集群中删除该命名空间。

### 实验 3：MCS-API

前置条件：实验 1，并启用 `clustermesh.mcsapi.enabled=true` 和 `corednsAutoConfigure.enabled=true`（如果手动配置 CoreDNS，请重启 CoreDNS）。

1. 在两个集群中创建命名空间和 Service，然后在每个集群中创建同名的 `ServiceExport`。
2. 从 Pod 中解析 `rebel-base.<namespace>.svc.clusterset.local` 并对其执行 curl。
3. 让两个集群导出的端口不同，然后检查 `kubectl get serviceexport -o yaml` 中的冲突条件。

验证：两个集群中都存在 `ServiceImport`，并且能看到名为 `derived-<hash>` 的派生 Service；DNS 名称能够解析。

清理：删除 ServiceExport、Service 和命名空间。

### 实验 4：带漂移检测的升级演练

前置条件：一个从 values 文件安装了 1.19.8 的可销毁集群，Prometheus 指标端点可访问（或者使用 `cilium-dbg metrics list`）。

1. 保存 values：`helm get values cilium -n kube-system -o yaml > old-values.yaml`。
2. 运行 1.20.2 的预检 Chart 并确认检查通过，然后将其删除。
3. 使用 `--version 1.20.2 -f old-values.yaml --set upgradeCompatibility=1.19` 升级。
4. 使用 `cilium config set --restart=false <key> <value>` 更改一个仅在 agent 重启后生效的 ConfigMap 键，并读取漂移指标：`kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg metrics list | grep drift_checker_config_delta`。
5. 回滚：运行 `helm history cilium -n kube-system`，然后运行 `helm rollback cilium <REVISION> -n kube-system`。

验证：第 4 步之后 `cilium_drift_checker_config_delta` 非零；agent 重启后恢复为 0；升级后和回滚后 `cilium status` 均显示正常。

清理：删除可销毁的集群。回滚说明：本实验用于演练回滚流程；不要在使用了 1.20 专属功能的集群上运行。

### 实验 5：CiliumNodeConfig 逐节点覆盖

前置条件：任意 Cilium 1.20.2 集群，至少包含两个节点。

1. 为一个节点添加标签：`kubectl label node <node> io.cilium.test-override=true`。
2. 在 `kube-system` 中应用一个选择该标签的 `CiliumNodeConfig`，并使用无害的 `defaults` 键，例如 `debug: "true"`。
3. 删除该带标签节点上的 agent Pod，以及一个未带标签节点上的 agent Pod。

验证：带标签节点上重新创建的 agent 会在其有效配置中报告该覆盖值（`cilium-dbg config`）；未带标签节点上的 agent 不会报告。

清理：删除 CiliumNodeConfig，移除标签，然后再次重新创建 agent Pod。

## 版本差异

| 领域 | 1.18 | 1.19 | 1.20 | 1.21 pre.3 |
|---|---|---|---|---|
| 最低内核版本 | 5.10 | 5.10 | 5.10 | 5.10（LLVM 21.1） |
| Gateway API CRD | 1.3.0 | 1.4 | 1.6.1 | 1.6.1 |
| Helm OCI Chart | 否 | 是 | 是（推荐） | 是 |
| MCS-API | beta | beta（`v1alpha1`，自动安装 CRD） | 稳定版（`v1beta1`） | `v1beta1` |
| Cluster Mesh 策略默认范围 | 所有集群 | 仅本地集群 | 仅本地集群；`cluster-mesh` entity | 仅本地集群 |
| authMode 默认值 | `legacy` | `migration` | `migration` | `cluster`（+ `cluster-strict`） |
| KVStoreMesh | `enabled` 已弃用 | 默认开启 | 默认开启 | 始终开启 |
| 相互认证 | 存在 | 默认禁用 | 已弃用 | 已移除 |
| Kafka L7 / proxylib | 已弃用 | Kafka 已弃用 | 已移除 | 已移除 |
| BGPv1 | 已弃用 | 已移除 | - | - |
| 多池 IPAM | beta | 稳定版 | + cluster-pool 迁移 | Azure IPAM 改用 multi-pool |
| 双写 | beta | beta | beta | beta；`migrate-identity` 已弃用 |
| configDriftDetection | 回移 | 回移 | 原生支持 | 相同 |
| ENI 伪装默认值 | IPv4 改为 false | false | false | IPv6 伪装关闭 |

## 故障排除

| 症状 | 检查 |
|---|---|
| 远程集群未连接 | `cilium clustermesh status --wait`；`kubectl exec -n kube-system ds/cilium -c cilium-agent -- cilium-dbg troubleshoot clustermesh [cluster...]`（DNS、连接、TLS、etcd 授权）；使用 KVStoreMesh 时，还应运行 `kubectl exec -n kube-system deploy/clustermesh-apiserver -c kvstoremesh -- clustermesh-apiserver kvstoremesh-dbg troubleshoot` |
| 每个远程集群的状态 | `cilium-dbg status --all-clusters`（节点、endpoint、身份、Service、MCS-API export、重新连接、`has-quorum`、`cluster-id`、`kvstoremesh`、同步状态）；`... kvstoremesh-dbg status --verbose` |
| 日志 | agent：`New remote cluster configuration`、`Connection to remote cluster established`、`Unable to establish etcd connection to remote cluster`；`kubectl logs -n kube-system deployment/clustermesh-apiserver -c apiserver` |
| TLS 错误 | CA 不同（复制 `cilium-ca`）、证书过期（使用 `helm` 方法时一年后过期）、`authMode` 对应的 CN 错误；Secret `cilium-clustermesh` 和 `cilium-kvstoremesh` |
| 无法解析 `*.mesh.cilium.io` | hostAliases 会将 `cluster1.mesh.cilium.io` 映射到 LB IP；无 KVStoreMesh 时配置在 DaemonSet 上，有 KVStoreMesh 时配置在 clustermesh-apiserver Deployment 上 |
| 端口 | 安全组必须通过引用/私有 CIDR 允许 TCP 2379 |
| 跨集群流量被拒绝 | 检查 `cilium-dbg identity list`（标签 `io.cilium.k8s.policy.cluster`）、`cilium-dbg bpf ipcache list`、`cilium-dbg service list`、`cilium-health status`；注意 1.19 起策略默认仅作用于本地集群，并且两个命名空间都必须设为 global |
| CIDR 重叠或 ID 重复 | `cilium-dbg node list` 会显示冲突的节点地址范围；修复需要重新分配 IP 并重启工作负载 |
| 旧集群从 1.20 升级时卡住 | 使用 1.20.2 或更高版本（`CiliumNodeConfig v2alpha1` CRD 问题） |
| 配置变更未生效 | `cilium_drift_checker_config_delta > 0`：重启 agent |

## 验证限制与来源

本次审查未在实时集群上运行这些实验；检查依据为以下标签中的上游源码和文档。无法验证的事项列在这里，而不是作为确定事实陈述：

- Cilium 1.21 是否默认启用 BPF 伪装。pre.2 发布说明称已启用，但 pre.3 树中显示 daemon 默认值为 `false`、Chart 的 `bpf.masquerade` 默认值为 false，并且 `upgrade-next.inc` 中的“Changed Options”一节为空。
- Cluster Mesh 与 WireGuard/IPsec 配合使用时的具体注意事项：未重新检查。
- EKS 上 chaining 模式的限制；移除 EKS 管理的 kube-proxy add-on 的确切命令；Amazon Linux 2023 是否按名称列出。
- 超出 1.17.9-0 和 1.18.3-0 的 AWS 维护版 Cilium 构建版本。
- `bpf.tproxy` 和 ENI IPv6 除文中引用的“beta”之外的成熟度。
- 1.19.0 的发布日期和确切的 1.17 Kubernetes 测试矩阵。
- MCS-API 的“稳定版”标签来自 v1.20.0 发布说明正文；源码确认移除了 beta 横幅，并确认使用 `v1beta1` CRD。
- 双写指标名称：上游升级页面与代码不一致（第 8.3 节）；本文依据 v1.20.2 中的代码。
- Chart 默认 `kubeVersion` 是 Chart 约束，并非已测试的 Kubernetes 版本范围。

来源：

- [Cilium v1.20.2 文档：operations/upgrade.rst](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/operations/upgrade.rst)
- [v1.20.2 升级说明](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/operations/upgrade-current.inc)
- [v1.20.2 Cluster Mesh 文档](https://github.com/cilium/cilium/tree/v1.20.2/Documentation/network/clustermesh)
- [v1.20.2 Cluster Mesh 故障排除](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/operations/troubleshooting_clustermesh.rst)
- [v1.20.2 Helm 安装和 EKS](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/installation/k8s-install-helm.rst)、[requirements-eks.rst](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/installation/requirements-eks.rst)
- [v1.20.2 ENI IPAM](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/network/concepts/ipam/eni.rst)
- [v1.20.2 系统要求](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/operations/system_requirements.rst)
- [v1.20.2 逐节点配置](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/configuration/per-node-config.rst)、[ConfigMap 漂移检测](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/configuration/configmap-drift-detection.rst)
- [v1.20.2 Helm values](https://github.com/cilium/cilium/blob/v1.20.2/install/kubernetes/cilium/values.yaml)
- [v1.20.2 双写指标代码](https://github.com/cilium/cilium/blob/v1.20.2/operator/doublewrite/metrics.go)
- [v1.21.0-pre.3 升级说明](https://github.com/cilium/cilium/blob/v1.21.0-pre.3/Documentation/operations/upgrade-next.inc)、[values.yaml](https://github.com/cilium/cilium/blob/v1.21.0-pre.3/install/kubernetes/cilium/values.yaml)
- 发布说明：[v1.20.2](https://github.com/cilium/cilium/releases/tag/v1.20.2)、[v1.20.0](https://github.com/cilium/cilium/releases/tag/v1.20.0)、[v1.19.0](https://github.com/cilium/cilium/releases/tag/v1.19.0)、[v1.18.0](https://github.com/cilium/cilium/releases/tag/v1.18.0)、[v1.17.0](https://github.com/cilium/cilium/releases/tag/v1.17.0)、[v1.21.0-pre.3](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.3)
- AWS：EKS 用户指南中关于备用 CNI 插件、Auto Mode 网络和混合节点 CNI 的页面。
- v1.20.6、v1.20.2 和 v1.21.0-pre.5 相关行使用的 Cilium 发布列表：`gh release list -R cilium/cilium --limit 10`（访问于 2026-12-19）。

## 测验

通过[第 13 部分测验](../../quizzes/networking/cilium/13-clustermesh-install-upgrade-quiz.md)检验自己。
