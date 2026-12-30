# 网络策略

> **审查基线**：Kubernetes 1.35 OpenAPI、Cilium 1.20.6、Calico 3.32.2 及当前 AWS 文档。离线检查不能证明与集群兼容。
> **最后更新**：2026年12月19日

Kubernetes NetworkPolicy 是用于控制 Pod 之间流量的防火墙规则。本文介绍基本的 NetworkPolicy 以及 Cilium/Calico 扩展。各节中的示例彼此独立；合并所有策略会改变实际权限。未执行集群/云部署，也未进行实时连通性测试。

## 目录

1. [网络策略概览](#network-policy-overview)
2. [Kubernetes NetworkPolicy 规范](#kubernetes-networkpolicy-spec)
3. [默认拒绝策略](#default-deny-policies)
4. [策略顺序与评估](#policy-order-and-evaluation)
5. [Cilium 网络策略扩展](#cilium-network-policy-extensions)
6. [Calico 网络策略扩展](#calico-network-policy-extensions)
7. [设计模式](#design-patterns)
8. [测试网络策略](#testing-network-policies)
9. [EKS 注意事项](#eks-considerations)
10. [可视化工具](#visualization-tools)

---

## 网络策略概览 {#network-policy-overview}

### 什么是网络策略？

Kubernetes NetworkPolicy 会选择其所在命名空间中的 Pod，并控制受支持的 Ingress 和 Egress 流量。对于某个方向，如果没有策略选择某个 Pod，则 NetworkPolicy 不会隔离该 Pod 在该方向的流量；但路由、安全组、NACL 和其他策略引擎仍可能阻止连通性。

**Pod 到 Pod 的连接需要两端都允许**：源 Pod 的有效 Egress 规则和目标 Pod 的有效 Ingress 规则都必须允许该连接。已允许连接的返回流量会被隐式允许。支持 NetworkPolicy 的网络插件会异步实施策略；仅有 API 对象并不能证明策略已生效。对于节点/hostNetwork 流量，以及 TCP/UDP/SCTP 以外的协议，需要根据具体实现进行审查。下图展示的是策略意图，并不保证实际可达性。

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    No Network Policy (Default State)                     │
│                                                                         │
│    ┌─────────┐        ┌─────────┐        ┌─────────┐                   │
│    │  Pod A  │◀──────▶│  Pod B  │◀──────▶│  Pod C  │                   │
│    └─────────┘        └─────────┘        └─────────┘                   │
│         ▲                  ▲                  ▲                         │
│         │                  │                  │                         │
│         └──────────────────┴──────────────────┘                         │
│              Free communication between all Pods                         │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                    With Network Policy Applied                           │
│                                                                         │
│    ┌─────────┐        ┌─────────┐        ┌─────────┐                   │
│    │  Pod A  │───────▶│  Pod B  │        │  Pod C  │                   │
│    └─────────┘        └─────────┘        └─────────┘                   │
│                            ▲                                            │
│                            │ Allowed                                    │
│                       ┌────┴────┐                                       │
│                       │Controlled│                                      │
│                       │by Policy │                                      │
│                       └─────────┘                                       │
└─────────────────────────────────────────────────────────────────────────┘
```

### 网络策略特性

| 属性 | 描述 |
|----------|-------------|
| **命名空间范围** | NetworkPolicy 适用于命名空间内的资源 |
| **累加性** | 选择 Pod 的 Kubernetes NetworkPolicy 中的允许规则会按方向取并集；Cilium 拒绝规则、Calico 层级以及 AWS 管理策略有各自独立的语义 |
| **选择性应用** | 通过 podSelector 指定目标 Pod |
| **方向控制** | 分别控制 Ingress（入站）和 Egress（出站） |
| **依赖 CNI** | CNI 插件必须支持 NetworkPolicy |

### CNI 对 NetworkPolicy 的支持

| CNI | 基本 NetworkPolicy | 扩展 | L7 策略 |
|-----|---------------------|------------|-----------|
| **Cilium** | ✓ | CiliumNetworkPolicy、CiliumClusterwideNetworkPolicy | ✓ |
| **Calico** | ✓ | GlobalNetworkPolicy、NetworkSet、Tier | 可选的 Istio/Dikastes 集成；请核实已部署的产品和版本 |
| **Weave Net（已归档项目）** | 历史上支持 | 旧版参考；新部署应评估仍在维护的实现 | ✗ |
| **仅使用 Flannel** | 自身不实施策略 | 需要单独的受支持策略引擎 | ✗ |
| **Amazon VPC CNI** | 在受支持的 EC2 Linux 节点上启用后支持 | 标准 NetworkPolicy；VPC CNI 1.21+ 支持 ClusterNetworkPolicy | EKS Auto Mode 节点上的 DNS Egress；参见 EKS 注意事项 |

---

## Kubernetes NetworkPolicy 规范 {#kubernetes-networkpolicy-spec}

### 基本结构

请显式指定 `policyTypes`。如果省略，Kubernetes 默认使用 Ingress；当至少有一条 Egress 规则时，还会添加 Egress。仅有空规则数组并不意味着两个方向都会被隔离。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: example-policy
  namespace: default
spec:
  # Select Pods to apply policy
  podSelector:
    matchLabels:
      app: web

  # Policy types (auto-inferred if omitted)
  policyTypes:
    - Ingress
    - Egress

  # Ingress rules (inbound traffic)
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
        - namespaceSelector:
            matchLabels:
              project: myproject
        - ipBlock:
            cidr: 172.17.0.0/16
            except:
              - 172.17.1.0/24
      ports:
        - protocol: TCP
          port: 80
        - protocol: TCP
          port: 443

  # Egress rules (outbound traffic)
  egress:
    - to:
        - podSelector:
            matchLabels:
              role: database
      ports:
        - protocol: TCP
          port: 5432
```

### podSelector

选择其所在命名空间中受此策略约束的 Pod。以下内容是可选的规范片段，并非独立的 API 资源。

```yaml
# Apply to Pods with specific labels
spec:
  podSelector:
    matchLabels:
      app: api
      version: v1

---
# Apply to all Pods (empty selector)
spec:
  podSelector: {}

---
# Using matchExpressions
spec:
  podSelector:
    matchExpressions:
      - key: app
        operator: In
        values:
          - api
          - web
      - key: environment
        operator: NotIn
        values:
          - development
```

### namespaceSelector

根据标签选择命名空间；如果当前命名空间符合条件，也会被选中。`name` 不是自动分配的命名空间标签。要精确匹配命名空间名称，请使用内置且不可变的 `kubernetes.io/metadata.name` 标签；应限制有权更改自定义租户标签的人员。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-from-monitoring
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        # Allow all Pods from monitoring namespace
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
        # Allow specific Pods from production namespace
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: production
          podSelector:
            matchLabels:
              role: frontend
```

**注意**：同时使用 `namespaceSelector` 和 `podSelector` 时，AND 与 OR 的区别如下：

```yaml
# OR condition (two separate peer entries)
ingress:
  - from:
      - namespaceSelector:    # Rule 1
          matchLabels:
            kubernetes.io/metadata.name: team-a
      - podSelector:          # Rule 2
          matchLabels:
            role: frontend

---
# AND condition (single rule)
ingress:
  - from:
      - namespaceSelector:    # Both conditions must be met
          matchLabels:
            kubernetes.io/metadata.name: team-a
        podSelector:
          matchLabels:
            role: frontend
```

### ipBlock

`ipBlock` 允许该规则中某个 CIDR 范围内、但不属于其 `except` 范围的流量。例外范围不是全局拒绝；其他策略仍可能允许该流量。Service/负载均衡器地址转换可能改变 CNI 实际看到的源地址或目标地址；请核实实际流量路径。以下文档用 CIDR 仅作示意，并非可访问的生产终端。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-external-traffic
  namespace: default
spec:
  podSelector:
    matchLabels:
      app: public-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        # Example private source range; not a guarantee of the load balancer source IP
        - ipBlock:
            cidr: 10.0.0.0/8
        # Allow specific external IP
        - ipBlock:
            cidr: 203.0.113.0/24
  egress:
    - to:
        # Allow external API server access
        - ipBlock:
            cidr: 0.0.0.0/0
            except:
              - 10.0.0.0/8      # Exclude internal networks
              - 172.16.0.0/12
              - 192.168.0.0/16
      ports:
        - protocol: TCP
          port: 443
```

### ports

指定允许的端口和协议。`endPort` 需要数字形式的起始端口，并且 CNI 必须支持端口范围；命名端口不能作为范围的起始端口。API 接受配置并不能证明每个插件都会实施该规则。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: port-specific-policy
  namespace: default
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress:
    - ports:
        # Specific ports
        - protocol: TCP
          port: 80
        - protocol: TCP
          port: 443
        # Port range (Kubernetes 1.25+)
        - protocol: TCP
          port: 8000
          endPort: 8080
        # Named port
        - protocol: TCP
          port: http
```

---

## 默认拒绝策略 {#default-deny-policies}

空的基线策略本身不会允许任何流量；其他选择该 Pod 的策略仍可能允许流量。更改策略后，现有连接的行为取决于具体实现，必须单独测试。

### 默认拒绝 Ingress

此 Ingress 隔离基线本身不包含任何允许规则。其他选择该 Pod 的策略仍可能允许 Ingress：

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: production
spec:
  podSelector: {}  # Apply to all Pods
  policyTypes:
    - Ingress
  # No ingress rules = block all inbound traffic
```

### 默认拒绝 Egress

此 Egress 隔离基线本身不包含任何允许规则。其他选择该 Pod 的策略仍可能允许 Egress：

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: production
spec:
  podSelector: {}
  policyTypes:
    - Egress
  # No egress rules = block all outbound traffic
```

### 完全拒绝（Ingress + Egress）

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: production
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

### 默认拒绝，但允许 DNS

此配置假定 CoreDNS 以 Pod 形式运行在 `kube-system` 中，且标签为 `k8s-app=kube-dns`。它同时允许 TCP 和 UDP 53 端口。如果 DNS 本身启用了 Ingress 隔离，其策略也必须允许客户端。NodeLocal DNSCache 和 Auto Mode 节点本地 CoreDNS 需要使用实际的解析器路径/IP 配置；不要在这些场景中原样套用此 Pod 选择器。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress-allow-dns
  namespace: production
spec:
  podSelector: {}
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
```

### 零信任架构默认策略

这里包含 frontend→API 两个方向的规则。这并不允许流量入站到 frontend，也不允许 API→database；只添加经过审查的流量路径。请采用上述基于 Pod 的 DNS 假设。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: zero-trust-default
  namespace: production
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
  ingress: []
  egress: []
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: production
spec:
  podSelector: {}
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: frontend
    ports:
    - protocol: TCP
      port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-api-egress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
  - Egress
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: api
    ports:
    - protocol: TCP
      port: 8080
```

## 策略顺序与评估 {#policy-order-and-evaluation}

### 策略评估规则

对每个端点和方向，按下文评估选择该端点的 **Kubernetes NetworkPolicy**。然后检查另一端的对应方向，以及所有其他网络控制。仅包含 Ingress 的策略不会隔离 Egress。

```
┌─────────────────────────────────────────────────────────────────┐
│                  NetworkPolicy Evaluation Flow                   │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  1. Are there policies that apply to the Pod?                   │
│     │                                                           │
│     ├─ No → Allow all traffic (default behavior)                │
│     │                                                           │
│     └─ Yes → Start policy evaluation                            │
│              │                                                  │
│              ▼                                                  │
│  2. Is there a policy for this direction (Ingress/Egress)?      │
│     │                                                           │
│     ├─ No → Allow traffic in that direction                     │
│     │                                                           │
│     └─ Yes → Start rule matching                                │
│              │                                                  │
│              ▼                                                  │
│  3. Does traffic match one or more rules?                       │
│     │                                                           │
│     ├─ Matched → Allow traffic                                  │
│     │                                                           │
│     └─ Not matched → Block traffic                              │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 合并多个策略

当多个 NetworkPolicy 适用于同一个 Pod 时，所有策略规则会合并（取并集）：

```yaml
---
# Policy 1: Allow traffic from frontend
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
---
# Policy 2: Allow traffic from monitoring
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-monitoring
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
      ports:
        - protocol: TCP
          port: 8080
        - protocol: TCP
          port: 9090
```

**结果**：API 的 Ingress 允许 frontend Pod 通过 8080 端口连接，也允许 monitoring 命名空间中的 Pod 通过 8080/9090 端口连接。它们的 Egress 规则、实际监听端口以及其他网络控制也必须允许该连接。

### 策略评估顺序

Kubernetes NetworkPolicy API 没有优先级或显式拒绝规则。其允许规则并集不能描述 Calico 策略顺序/层级操作、Cilium 显式拒绝，或 AWS 管理策略的评估过程：

```
┌─────────────────────────────────────────────────────────────────┐
│                                                                 │
│   Policy A    Policy B    Policy C                              │
│   (allow X)   (allow Y)   (allow Z)                             │
│       │           │           │                                 │
│       └───────────┼───────────┘                                 │
│                   │                                             │
│                   ▼                                             │
│           ┌───────────────┐                                     │
│           │     Union     │                                     │
│           │ (X OR Y OR Z) │                                     │
│           └───────────────┘                                     │
│                   │                                             │
│                   ▼                                             │
│           Final allowed traffic:                                │
│           X, Y, Z all allowed                                   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## Cilium 网络策略扩展 {#cilium-network-policy-extensions}

以下示例使用已发布的 Cilium 1.20.6 策略 Schema，并非要求所有集群都升级。HTTP 规则需要使用受支持的 L7 代理路径。AWS VPC CNI 链接模式存在已记录的高级功能限制，包括 L7 策略；不要假定这些 HTTP 示例在该模式下可用。Cilium 数字安全身份是为一组标签分配的标识，并非永久的应用 ID。

### CiliumNetworkPolicy

Cilium 在基本 NetworkPolicy 的基础上扩展了更强大的功能。

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: cilium-l7-policy
  namespace: production
spec:
  # Endpoint selection
  endpointSelector:
    matchLabels:
      app: api

  # L3/L4 rules (similar to basic NetworkPolicy)
  ingress:
    - fromEndpoints:
        - matchLabels:
            app: frontend
      toPorts:
        - ports:
            - port: "8080"
              protocol: TCP
          # L7 rules (Cilium extension)
          rules:
            http:
              - method: GET
                path: "/api/v1/.*"
              - method: POST
                path: "/api/v1/users"
                headers:
                  - 'Content-Type: application/json'
```

### L7 HTTP 策略

Cilium HTTP 规则会过滤其 L7 代理可见的请求；它们不会验证 API 密钥，也不会建立管理员角色。调用方可以自行提供 `X-User-Role` 标头。此示例会过滤方法、路径和精确的 `Content-Type`。请在应用程序或经过身份验证的网关中实施身份验证和授权。系统不会自动解密端到端 TLS 以进行 HTTP 检查。请审查可能在 L4 允许相同流量的其他策略。

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: http-api-policy
  namespace: production
spec:
  endpointSelector:
    matchLabels:
      app: api-server
  ingress:
  - fromEndpoints:
    - matchLabels:
        app: web-frontend
    toPorts:
    - ports:
      - port: '8080'
        protocol: TCP
      rules:
        http:
        - method: GET
          path: /api/v1/products
        - method: GET
          path: /api/v1/products/[0-9]+
        - method: POST
          path: /api/v1/orders
          headerMatches:
          - name: Content-Type
            value: application/json
```

[HTTP API（Cilium 1.20.6）](https://github.com/cilium/cilium/blob/v1.20.6/pkg/policy/api/http.go)

### L7 Kafka 策略

已发布的 Cilium 1.20.6 CNP Schema 支持 HTTP 和 DNS L7 规则，但没有 `rules.kafka`。以前使用 `role`、`topic` 和 `clientID` 的示例并不是当前可部署的 API。请使用网络策略限制到 Broker 的连通性，然后通过 Kafka 身份验证和 ACL 为 `orders` 和 `events` 实施生产者/消费者权限。客户端 ID 不是经过身份验证的主体。

此 L4 示例假定 TLS Broker 监听器已配置在 TCP 9093 端口，同一命名空间中的客户端已配置各自的 Egress/DNS 授权。它不会配置 TLS、Broker ACL 或主题权限。

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: kafka-client-network-access
  namespace: data
spec:
  endpointSelector:
    matchLabels:
      app: kafka
  ingress:
  - fromEndpoints:
    - matchLabels:
        app: producer
    - matchLabels:
        app: consumer
    toPorts:
    - ports:
      - port: '9093'
        protocol: TCP
```

[CNP Schema（Cilium 1.20.6）](https://github.com/cilium/cilium/blob/v1.20.6/pkg/k8s/apis/cilium.io/client/crds/v2/ciliumnetworkpolicies.yaml)

### L7 DNS 策略

此示例使用基于 Pod 的 CoreDNS。端口 53 上的 `ANY` 同时涵盖 UDP 和 TCP。允许 DNS 查询与允许连接到返回的 IP 是两回事：解析下面的数据库名称并不会允许建立数据库连接。请替换示例域名，考虑 DNS 搜索后缀/缓存/TTL，并核实实际的解析器配置。FQDN 规则会从 DNS 学习 IP；它不会验证 SaaS 租户身份，也不能替代 TLS/应用授权。

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: dns-policy
  namespace: production
spec:
  endpointSelector:
    matchLabels:
      app: web
  egress:
  - toEndpoints:
    - matchLabels:
        k8s:io.kubernetes.pod.namespace: kube-system
        k8s:k8s-app: kube-dns
    toPorts:
    - ports:
      - port: '53'
        protocol: ANY
      rules:
        dns:
        - matchName: api.example.com
        - matchName: database.production.svc.cluster.local
  - toFQDNs:
    - matchName: api.example.com
    toPorts:
    - ports:
      - port: '443'
        protocol: TCP
```

### CiliumClusterwideNetworkPolicy

该资源的作用范围是整个集群，但其选择器明确限定为 `production/app=api`。它允许网关 Pod 使用 TCP 8080。此策略仅控制 Ingress；Egress 隔离/DNS 和网关自身的 Egress 都需要对应的策略。先前允许所有端点/集群外部流量的示例并不是默认拒绝策略。

```yaml
apiVersion: cilium.io/v2
kind: CiliumClusterwideNetworkPolicy
metadata:
  name: production-api-from-edge
spec:
  endpointSelector:
    matchLabels:
      k8s:io.kubernetes.pod.namespace: production
      app: api
  ingress:
  - fromEndpoints:
    - matchLabels:
        k8s:io.kubernetes.pod.namespace: gateway-system
        app: edge-proxy
    toPorts:
    - ports:
      - port: '8080'
        protocol: TCP
```

### 基于 Cilium 实体的策略

`host` 包含本地节点及其 host-network 容器；`cluster` 的范围不仅限于应用 Pod。`world` 涵盖集群外部的端点，不是精细化的互联网/SaaS 允许列表。缩小外部访问范围时，请使用明确的 CIDR/FQDN 规则。此示例仅允许带标签的 Kubernetes API 客户端访问 TCP 443；API 端点、TLS 信任、凭据和 RBAC 需要单独配置。在托管控制平面的网络路径中，源身份可能改变；应检查实际流量身份，而不是将 Ingress 范围扩大到整个集群。

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: kubernetes-api-client
  namespace: production
spec:
  endpointSelector:
    matchLabels:
      app: kubernetes-api-client
  egress:
  - toEntities:
    - kube-apiserver
    toPorts:
    - ports:
      - port: '443'
        protocol: TCP
```

## Calico 网络策略扩展 {#calico-network-policy-extensions}

策略/Tier 示例遵循 Calico Open Source 3.32.2 资源定义。`projectcalico.org/v3` 需要使用受支持的 Calico API server 或匹配的 `calicoctl` 工作流；它不是原始 Kubernetes `crd.projectcalico.org/v1` 存储 API。应用前请核实已安装的数据存储/API。Calico 的有序操作和 Tier 委派与 Kubernetes NetworkPolicy API 的累加语义不同。

当前 Open Source 文档还介绍了 [Istio/Dikastes 应用层集成](https://docs.tigera.io/calico/latest/network-policy/istio/app-layer-policy)。HTTPMatch API 需要单独设置，并支持 Ingress Allow 规则。下面的 Calico 示例涵盖 L3/L4 策略；本次审查未部署或测试 L7 集成。

### Calico NetworkPolicy

```yaml
apiVersion: projectcalico.org/v3
kind: NetworkPolicy
metadata:
  name: calico-policy
  namespace: production
spec:
  # Policy order (lower = evaluated first)
  order: 100

  selector: app == 'api'

  types:
    - Ingress
    - Egress

  ingress:
    - action: Allow
      protocol: TCP
      source:
        selector: app == 'frontend'
      destination:
        ports:
          - 8080

  egress:
    - action: Allow
      protocol: TCP
      destination:
        selector: app == 'database'
        ports:
          - 5432
```

### GlobalNetworkPolicy

这两个全局资源仅选择 `production` 命名空间中的工作负载。未限定范围的 `selector: all()` 也可能影响主机端点；未明确范围和恢复路径时，不要应用集群范围的拒绝策略。在同一个 Tier 内，较小的 `order` 会先被评估。此示例允许基于 Pod 的 DNS，其他流量则使用拒绝基线；请添加经过审查的应用流量，并考虑更高层级的操作。

```yaml
apiVersion: projectcalico.org/v3
kind: GlobalNetworkPolicy
metadata:
  name: production-default-deny
spec:
  namespaceSelector: projectcalico.org/name == 'production'
  selector: all()
  order: 1000
  types:
  - Ingress
  - Egress
  ingress: []
  egress: []
---
apiVersion: projectcalico.org/v3
kind: GlobalNetworkPolicy
metadata:
  name: production-allow-dns
spec:
  namespaceSelector: projectcalico.org/name == 'production'
  selector: all()
  order: 100
  types:
  - Egress
  egress:
  - action: Allow
    protocol: UDP
    destination:
      selector: k8s-app == 'kube-dns'
      namespaceSelector: projectcalico.org/name == 'kube-system'
      ports:
      - 53
  - action: Allow
    protocol: TCP
    destination:
      selector: k8s-app == 'kube-dns'
      namespaceSelector: projectcalico.org/name == 'kube-system'
      ports:
      - 53
```

### NetworkSet

NetworkSet 选择器匹配 `metadata.labels`，而不是资源名称。第一个集合是命名空间范围；被阻止的集合是全局范围，并由下文的安全 Tier 示例使用。此处所有 CIDR 都是文档用网段，必须替换为经过审查的目标。Egress 示例允许通过 TCP 443 访问带标签的命名空间范围集合；DNS 需要单独配置规则。

```yaml
apiVersion: projectcalico.org/v3
kind: NetworkSet
metadata:
  name: external-apis
  namespace: production
  labels:
    network-role: external-api
spec:
  nets:
  - 203.0.113.0/24
  - 198.51.100.10/32
---
apiVersion: projectcalico.org/v3
kind: GlobalNetworkSet
metadata:
  name: blocked-ips
  labels:
    network-role: blocked
spec:
  nets:
  - 192.0.2.0/24
---
apiVersion: projectcalico.org/v3
kind: NetworkPolicy
metadata:
  name: allow-external-apis
  namespace: production
spec:
  selector: app == 'web'
  types:
  - Egress
  egress:
  - action: Allow
    protocol: TCP
    destination:
      selector: network-role == 'external-api'
      ports:
      - 443
```

### 基于 Tier 的策略

所引用的 Calico Open Source 版本提供 Tier，并非只有 Enterprise 版才有。若某个 Tier 被选中且没有规则生效，其默认操作为 `Deny`。因此，deny-known-threats Tier 显式使用 `defaultAction: Pass`，使无关流量可以继续进入后续策略。`Pass` 表示委派，而非允许。在 `namespaceSelector` 中使用 `global()`；单独的标签选择器用于识别 GlobalNetworkSet。请填充应用 Tier 策略，并在部署前验证任何最终配置文件/默认 Tier 行为；创建一个空 Tier 并不构成完整的应用隔离策略。

```yaml
apiVersion: projectcalico.org/v3
kind: Tier
metadata:
  name: security
spec:
  order: 100
  defaultAction: Pass
---
apiVersion: projectcalico.org/v3
kind: Tier
metadata:
  name: platform
spec:
  order: 200
  defaultAction: Pass
---
apiVersion: projectcalico.org/v3
kind: Tier
metadata:
  name: application
spec:
  order: 300
  defaultAction: Deny
---
apiVersion: projectcalico.org/v3
kind: GlobalNetworkPolicy
metadata:
  name: security.block-known-threats
spec:
  tier: security
  order: 100
  selector: all()
  namespaceSelector: projectcalico.org/name == 'production'
  types:
  - Ingress
  ingress:
  - action: Deny
    source:
      selector: network-role == 'blocked'
      namespaceSelector: global()
---
apiVersion: projectcalico.org/v3
kind: GlobalNetworkPolicy
metadata:
  name: platform.allow-dns
spec:
  tier: platform
  order: 100
  selector: all()
  namespaceSelector: projectcalico.org/name == 'production'
  types:
  - Egress
  egress:
  - action: Allow
    protocol: UDP
    destination:
      selector: k8s-app == 'kube-dns'
      namespaceSelector: projectcalico.org/name == 'kube-system'
      ports:
      - 53
  - action: Allow
    protocol: TCP
    destination:
      selector: k8s-app == 'kube-dns'
      namespaceSelector: projectcalico.org/name == 'kube-system'
      ports:
      - 53
```

## 设计模式 {#design-patterns}

以下是**可选的策略配置**，不是应一起应用的一组策略。重复使用 `production` 并不会让彼此无关的示例变得兼容：它们的允许规则会累积。请先准备命名空间、工作负载标签、监听端口和实际的 DNS 配置。本地检查过这些示例的 Schema/意图，但未在集群上进行验证。

### 微分段

此配置允许 frontend→API 的 TCP 8080 和 API→database 的 TCP 5432 双向流量，此外还允许 DNS。它有意不允许互联网 Egress 或外部 frontend Ingress。如有需要，可添加经批准的目标 CIDR/端口或经过身份验证的 Egress 网关配置；从 0.0.0.0/0 中排除 RFC1918 地址段并不等于 SaaS 允许列表。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: production
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
  ingress: []
  egress: []
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: production
spec:
  podSelector: {}
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-api-egress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
  - Egress
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: api
    ports:
    - protocol: TCP
      port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-to-api
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: frontend
    ports:
    - protocol: TCP
      port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-to-database
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
  - Egress
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: database
    ports:
    - protocol: TCP
      port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: database-from-api
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: api
    ports:
    - protocol: TCP
      port: 5432
```

### 命名空间隔离

此团队配置允许同一团队内的 Ingress **和 Egress**，此外还允许 DNS。共享服务还需要在目标端配置 Ingress，允许 team-a 访问，并确保有真正的 TLS 443 监听器。应限制命名空间标签的管理权限；团队标签本身并不是独立的信任边界。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-a
  labels:
    team: team-a
    environment: production
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-same-team
  namespace: team-a
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - &id001
      namespaceSelector:
        matchLabels:
          team: team-a
  egress:
  - to:
    - *id001
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-shared-services
  namespace: team-a
spec:
  podSelector: {}
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          shared-services: 'true'
      podSelector:
        matchLabels:
          exposed: 'true'
    ports:
    - protocol: TCP
      port: 443
```

### 数据库保护

`database` 命名空间必须存在。生产环境的调用方和 monitoring Pod 需要各自的 Egress 允许规则。TCP 5432 对等端规则仅允许假定的 PostgreSQL 复制传输；数据库身份验证/TLS 需要单独配置。TCP 9187 假设已单独安装 exporter。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: database-protection
  namespace: database
spec:
  podSelector:
    matchLabels:
      app: postgresql
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          environment: production
      podSelector:
        matchLabels:
          database-access: 'true'
    ports:
    - protocol: TCP
      port: 5432
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: monitoring
      podSelector:
        matchLabels:
          app: prometheus
    ports:
    - protocol: TCP
      port: 9187
  - from:
    - podSelector:
        matchLabels:
          app: postgresql
    ports:
    - protocol: TCP
      port: 5432
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: postgresql
    ports:
    - protocol: TCP
      port: 5432
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
```

### 三层架构策略

假设已有 `gateway-system/app=edge-proxy` 工作负载，该工作负载负责终止客户端 TLS，并可能通过 TCP 80 端口访问 web Pod。网关的 Egress 策略不在此命名空间范围内。数据层对等端的 Ingress 和 Egress 使用 TCP 5432/6379；其他复制/集群总线/备份端口取决于所选数据库，此处不作隐含许可。在实际部署中，应将 PostgreSQL 和 Redis 的选择器分开配置。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: three-tier-default-deny
  namespace: production
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
  ingress: []
  egress: []
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-tier-policy
  namespace: production
spec:
  podSelector:
    matchLabels:
      tier: web
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: gateway-system
      podSelector:
        matchLabels:
          app: edge-proxy
    ports:
    - protocol: TCP
      port: 80
  egress:
  - to:
    - podSelector:
        matchLabels:
          tier: app
    ports:
    - protocol: TCP
      port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: app-tier-policy
  namespace: production
spec:
  podSelector:
    matchLabels:
      tier: app
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          tier: web
    ports:
    - protocol: TCP
      port: 8080
  egress:
  - to:
    - podSelector:
        matchLabels:
          tier: data
    ports:
    - protocol: TCP
      port: 5432
    - protocol: TCP
      port: 6379
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: data-tier-policy
  namespace: production
spec:
  podSelector:
    matchLabels:
      tier: data
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          tier: app
    ports:
    - protocol: TCP
      port: 5432
    - protocol: TCP
      port: 6379
  - from:
    - podSelector:
        matchLabels:
          tier: data
    ports:
    - protocol: TCP
      port: 5432
    - protocol: TCP
      port: 6379
  egress:
  - to:
    - podSelector:
        matchLabels:
          tier: data
    ports:
    - protocol: TCP
      port: 5432
    - protocol: TCP
      port: 6379
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: three-tier-dns
  namespace: production
spec:
  podSelector:
    matchExpressions:
    - key: tier
      operator: In
      values:
      - web
      - app
      - data
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
```

---

## 测试网络策略 {#testing-network-policies}

### 使用 netshoot 测试

请使用已获批准且已预先配置的诊断 Pod，并固定镜像版本、审查权限。选择的源标签/命名空间/节点位置必须确实能测试该策略；通用的无标签 Pod 并不能代表应用。配置 netshoot 会创建工作负载，并可能与 Pod Security 准入发生冲突。不要在观察脚本中创建/删除固定名称的共享 `test-pod`。只对自己拥有的测试端点运行探测。

### 使用 kubectl exec 测试

请明确设置上下文、命名空间、现有 Pod 和容器。DNS 成功不等于 TCP 成功；连接被拒绝、监听器不健康、TLS 错误和策略丢弃是不同的结果。这些命令只测试连通性，不会输出响应正文。本次审查期间未在集群上运行这些命令。

```bash
# Both Pods already exist in the approved test environment.
kubectl --context="$CONTEXT" -n "$NAMESPACE" get pods --show-labels
kubectl --context="$CONTEXT" -n "$NAMESPACE" exec "$ALLOW_POD" \
  -c "$PROBE_CONTAINER" -- nslookup api-service.production.svc.cluster.local
kubectl --context="$CONTEXT" -n "$NAMESPACE" exec "$ALLOW_POD" \
  -c "$PROBE_CONTAINER" -- curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 5 http://api-service.production.svc.cluster.local:8080/health
```

### Cilium 连通性测试

`cilium connectivity test` 会创建测试资源并产生流量；它不是只读状态命令。请使用获准的隔离集群/命名空间、兼容的 CLI 和镜像、已定义的外部目标以及清理方案。请参阅 `cilium connectivity test --help`，了解已安装 CLI 的过滤器；不要假定历史测试名称仍然存在。测试套件通过并不能证明每项应用策略或 CNI 链接功能都有效。

### 自动化测试脚本

此脚本只会在两个现有 Pod 中执行有界的 curl 探测；不会创建或删除任何集群资源。请设置 `CONTEXT`、`NAMESPACE`、`ALLOW_POD`、`DENIED_POD`、`PROBE_CONTAINER` 以及以 `/health` 结尾的非机密 `TARGET_URL`。两个容器都需要有 `sh` 和 `curl`。第一个 Pod 是针对同一目标的已知允许正向对照。即使返回 HTTP 错误响应，也仍可证明网络可达，因为此测试并非应用健康验证。

退出码 1 表示原本应被阻止的对象意外连通；退出码 2 表示未知/错误；退出码 3 表示超时，需要进一步佐证。超时**绝不会**自动判定为 PASS：请将确切的源/目标/端口/时间与 CNI 策略丢弃判定关联起来，同时检查端点健康状况、路由以及 SG/NACL 控制。本地模拟测试并未声称实时实施效果。

```bash
#!/usr/bin/env bash
set -euo pipefail
: "${CONTEXT:?Set an approved kubectl context}"
: "${NAMESPACE:?Set the test namespace}"
: "${ALLOW_POD:?Set an existing positive-control Pod}"
: "${DENIED_POD:?Set a different existing policy-subject Pod}"
: "${PROBE_CONTAINER:?Set a container with sh and curl in both Pods}"
: "${TARGET_URL:?Set the same non-secret health URL for both probes}"
if [[ "$ALLOW_POD" == "$DENIED_POD" ||
      ! "$TARGET_URL" =~ ^https?://[A-Za-z0-9.-]+(:[0-9]+)?/health$ ]]; then
  echo "Invalid probe inputs: use different Pods and a plain /health URL." >&2
  exit 2
fi
work=$(mktemp -d "${TMPDIR:-/tmp}/network-policy-probe.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
probe() {
  local pod=$1 result
  if ! result=$(kubectl --context="$CONTEXT" --request-timeout=15s \
      -n "$NAMESPACE" exec "$pod" -c "$PROBE_CONTAINER" -- \
      sh -c 'rc=0
        curl --silent --output /dev/null --connect-timeout 3 --max-time 5 "$1" || rc=$?
        printf "PROBE_EXIT=%s\n" "$rc"' sh "$TARGET_URL" \
      2>"$work/transport-error"); then
    echo "UNKNOWN: kubectl exec/authorization/transport failed." >&2
    return 2
  fi
  if [[ ! "$result" =~ ^PROBE_EXIT=([0-9]+)$ ]]; then
    echo "UNKNOWN: missing or malformed remote probe result." >&2
    return 2
  fi
  printf '%s\n' "${BASH_REMATCH[1]}"
}
allowed=$(probe "$ALLOW_POD") || exit 2
if [[ "$allowed" != 0 ]]; then
  echo "UNKNOWN: positive control could not reach the target." >&2
  exit 2
fi
denied=$(probe "$DENIED_POD") || exit 2
case "$denied" in
  0) echo "FAIL: the intended blocked Pod reached the target."; exit 1 ;;
  28) echo "INCONCLUSIVE: timeout; correlate an actual policy-drop verdict."; exit 3 ;;
  *) echo "UNKNOWN: DNS/TLS/refused/tool error is not proof of a policy drop."; exit 2 ;;
esac
```

## EKS 注意事项 {#eks-considerations}

### Amazon VPC CNI 和 NetworkPolicy

启用后，Amazon VPC CNI 支持网络策略。当前 AWS 指南要求标准策略和管理策略都使用 VPC CNI 1.21+、兼容的 EKS 平台以及 Linux 内核 5.10+。策略只会在受支持的 EC2 Linux 节点上实施，不适用于 Fargate 或 Windows。请使用当前受支持的 EKS 版本，并核实兼容的插件版本；不要根据上游 Kubernetes 版本推断 EKS 支持情况。

对于 **由 EKS 管理的** VPC CNI 插件，请保留现有配置，同时设置文档规定的字符串 `"enableNetworkPolicy": "true"`。以下操作会更改所选集群，但不会升级插件版本。如果已安装的版本不兼容，请先停止操作并遵循文档中的升级流程。

```bash
# Requires AWS CLI, kubectl and jq; use an approved test cluster.
set -euo pipefail
: "${CLUSTER_NAME:?Set the approved test-cluster name}"
umask 077
aws eks describe-addon --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni   --output json > vpc-cni-before.json
jq -e '(.addon.configurationValues // "{}") | if . == "" then {} else fromjson end
  | .enableNetworkPolicy = "true"' vpc-cni-before.json > vpc-cni-network-policy.json
# Review the saved current version/configuration and the complete merged JSON first.
aws eks update-addon --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni   --configuration-values file://vpc-cni-network-policy.json --resolve-conflicts PRESERVE
```

请在推出变更之前检查更新状态和策略行为。`--resolve-conflicts PRESERVE` 不会替你合并替换用的 JSON 文档；此示例会显式保留现有值。请保留快照以便恢复。由 Helm 管理的安装应使用经过审查的 chart/values，并设置 `enableNetworkPolicy: true`；不要通过此托管插件命令接管其所有权。设置臆造的 `ENABLE_NETWORK_POLICY` 环境变量并不是启用流程。

标准启动模式最初可能会允许新 Pod 流量，直到策略编程完成。`NETWORK_POLICY_ENFORCING_MODE=strict` 会使符合条件的 Pod 从启动时起默认拒绝流量，因此需要完整的允许矩阵，包括 DNS；更改该设置可能中断工作负载。由控制器管理的 Pod 是可靠的测试目标。策略在 Pod 主接口上实施，因此需单独检查额外接口、IPv6 到 IPv4 的 Egress、主机网络和 NAT。不要安装两个引擎来管理同一组标准策略，也不要把删除 `aws-node` 当作迁移捷径。

### EKS 增强型网络安全策略（2025年12月）

> **公告日期**：2025年12月15日 · [来源](https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-eks-enhanced-network-security-policies/)

此功能确实存在，但其资源使用 **`networking.k8s.aws/v1alpha1`**。`ClusterNetworkPolicy` 的作用范围是整个集群，并且必须指定 `tier`；对于下面命名空间示例中的基于 DNS 的 Egress，应使用 `ApplicationNetworkPolicy`。VPC CNI 在 EC2 Linux 上支持标准/管理策略，并不代表所有计算模式都支持。DNS 规则仅在 **Auto Mode 启动的 EC2 实例**上实施，包括混合型集群中的这些实例。

**Auto Mode 前提条件**：应用以下策略之前，先启用其 Network Policy Controller。更新由 EKS 管理的 `vpc-cni` 插件是另一种操作路径，并不会为纯 Auto Mode 集群启用策略实施。所需设置为 ConfigMap `kube-system/amazon-vpc-cni` 中的 `data.enable-network-policy-controller: "true"`。以下工作流使用合并补丁保留 ConfigMap 中的其他数据，仅在资源不存在时才创建，并会在读取或写入失败时停止。运行前请检查集群上下文和现有配置。

```bash
set -euo pipefail
config="$(kubectl get configmap amazon-vpc-cni -n kube-system --ignore-not-found -o name)"
if [ -n "$config" ]; then
  kubectl patch configmap amazon-vpc-cni -n kube-system --type merge \
    -p '{"data":{"enable-network-policy-controller":"true"}}'
else
  kubectl create configmap amazon-vpc-cni -n kube-system \
    --from-literal=enable-network-policy-controller=true
fi
kubectl get configmap amazon-vpc-cni -n kube-system -o json \
  | jq -e '.data["enable-network-policy-controller"] == "true"'
```

启用后，请检查相应的 `PolicyEndpoints` 对象，并在选定的 Auto Mode 节点上测试允许和拒绝的流量。配置标志已存储或策略对象已被接受，都不能证明策略已经生效。请参阅 [Auto Mode 网络策略设置](https://docs.aws.amazon.com/eks/latest/userguide/auto-net-pol.html)。本次文档审查未进行集群策略实施测试。

此 Admin-tier 示例会拒绝从通过命名空间选择器选中的 Pod 发往 `isolated-demo` 的入站流量，包括来自同一命名空间 Pod 的流量。它不是完整的外部/host-network 防火墙，也不是 DNS 允许策略。Admin Deny 无法被命名空间 NetworkPolicy 覆盖。添加其他操作前，请核对实际安装的 CRD：当前上游 AWS 控制器 Schema 将允许操作命名为 `Accept`，而用户指南正文使用“Allow”。

```yaml
apiVersion: networking.k8s.aws/v1alpha1
kind: ClusterNetworkPolicy
metadata:
  name: isolate-demo-namespace
spec:
  tier: Admin
  priority: 10
  subject:
    namespaces:
      matchLabels:
        kubernetes.io/metadata.name: isolated-demo
  ingress:
  - name: deny-pod-ingress
    action: Deny
    from:
    - namespaces:
        matchLabels: {}
```

FQDN 示例会在 `production` 中选择 `app=backend`。**请将 `10.100.0.10/32` 替换为集群实际的 Auto Mode CoreDNS IP**：它是 Service CIDR 的网络地址加 10（IPv6 时为 `::a/128`）。纯 Auto Mode 的 CoreDNS 在节点上运行；它不能与传统的 CoreDNS Pod 选择器互换。请同时允许 TCP 和 UDP DNS。使用唯一资源名称，避免与该命名空间中的 NetworkPolicy 冲突。

```yaml
apiVersion: networking.k8s.aws/v1alpha1
kind: ApplicationNetworkPolicy
metadata:
  name: approved-api-egress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes:
  - Egress
  egress:
  - to:
    - ipBlock:
        cidr: 10.100.0.10/32
    ports:
    - protocol: TCP
      port: 53
    - protocol: UDP
      port: 53
  - to:
    - domainNames:
      - api.stripe.com
    ports:
    - protocol: TCP
      port: 443
```

DNS 代理会观察获准的应答及其 TTL，随后数据路径允许访问已学习到的目标 IP/端口。这不会验证 SaaS 账户身份，也不能证明对端的 HTTP 身份；必须测试共享 IP 和 DNS 行为。TLS 证书验证、应用授权、路由以及任何 Route 53 DNS Firewall 规则仍然相关。必须一并审查其他适用策略和直连后端路径。

[AWS NetworkPolicy](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html) · [配置](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html) · [Auto Mode 策略](https://docs.aws.amazon.com/eks/latest/userguide/auto-net-pol.html)

### Pod 的安全组

此绑定示例假设使用 EKS VPC Resource Controller、其**集群角色**权限、支持 trunking 的 EC2 Linux 节点，以及经过审查的 VPC CNI 配置。当前 AWS 指南不支持 Windows 和 EKS Auto Mode。Fargate 使用独立的 Pod-SG 模型；仅仅配置了安全组，并不会让它支持 VPC-CNI NetworkPolicy。应通过工作负载的所有者，将绑定应用于新建且符合条件的工作负载 Pod；现有 Pod 不会自动应用此绑定。

对于 Calico 加 Pod SG，AWS 文档要求 VPC CNI 1.11.0+ 并设置 `POD_SECURITY_GROUP_ENFORCING_MODE=standard`；同时也应遵守当前的 CNI 要求，不要把该最低版本当作推荐版本。标准模式下的外部 SNAT 可能使用节点 SG 而不是 Pod SG。请核实确切的流量路径。旧版未配置凭据/存储的 PostgreSQL Pod 并不是可正常运行的数据库部署。

```yaml
# Binding example only: use an existing reviewed security group.
apiVersion: vpcresources.k8s.aws/v1beta1
kind: SecurityGroupPolicy
metadata:
  name: database-sg-policy
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: database
  securityGroups:
    groupIds:
      - sg-0123456789abcdef0
```

此 Terraform 片段允许来自一个经过审查的应用 SG 的数据库 Ingress，但不会发起新的 Egress 连接。安全组跟踪允许有状态的返回流量；DNS、复制、备份或外部 Egress 需要另外添加且仅限必需项。相关变量是运维人员已有的输入；未执行 Terraform plan/apply。

```hcl
# Fragment for an existing reviewed Terraform configuration.
# Supply the actual VPC and application SG; this is not a standalone module.
resource "aws_security_group" "database_pods" {
  name_prefix = "database-pods-"
  vpc_id      = var.vpc_id
  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [var.application_security_group_id]
  }
  egress = []
}
```

### 将 VPC 层控制与 NetworkPolicy 结合使用

NetworkPolicy、实际应用的 SG 和 NACL 必须都允许相关流量路径。此 Ingress-only NetworkPolicy 不会限制数据库 Egress；请添加所选的 Egress 配置以及源 Pod 的 Egress 规则。多个 SG 的允许规则会合并。NACL 是**无状态的**，因此子网规则若允许入站 5432 端口，还需要一条到客户端临时端口的匹配返回路径，并且客户端所在子网也需要配置适当规则。以下片段不能替代一套完整且经过审查的 ACL 规则集。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: database-policy
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              database-access: "true"
      ports:
        - protocol: TCP
          port: 5432
```

```hcl
# Fragments for a DB subnet NACL and an explicitly reviewed client CIDR.
# Choose the client's actual ephemeral port range; also review its subnet NACL.
resource "aws_network_acl_rule" "database_inbound" {
  network_acl_id = var.database_network_acl_id
  rule_number    = 100
  egress         = false
  protocol       = "tcp"
  rule_action    = "allow"
  cidr_block     = var.application_subnet_cidr
  from_port      = 5432
  to_port        = 5432
}
resource "aws_network_acl_rule" "database_return" {
  network_acl_id = var.database_network_acl_id
  rule_number    = 100
  egress         = true
  protocol       = "tcp"
  rule_action    = "allow"
  cidr_block     = var.application_subnet_cidr
  from_port      = var.client_ephemeral_port_start
  to_port        = var.client_ephemeral_port_end
}
```

### 在 EKS 上使用 Cilium

请选择 **AWS VPC CNI 链接模式**，或单独设计完整的 CNI/IPAM 迁移。链接模式下，AWS VPC CNI 保留 ENI/IPAM 职责，由 Cilium 附加其数据路径。请保留 `aws-node`；删除它不是安装捷径。审查现有插件/Helm 的所有权，并避免多个策略实施引擎职责重叠。链接策略生效前，需要有计划地重建现有 Pod；请规划中断和回滚。

官方 1.20.6 链接指南提供了以下 values，同时也记录了 L7/IPsec 限制。指南包含旧版示例输出；这些输出不能验证当前 EKS 环境。请准备 Helm Chart 仓库/软件包，核验来源并先渲染：

```bash
# Render locally after verifying the official chart/package provenance.
# Rendering alone does not change a cluster or validate a migration.
helm template cilium cilium/cilium --version 1.20.6 \
  --namespace kube-system \
  --set cni.chainingMode=aws-cni \
  --set cni.exclusive=false \
  --set enableIPv4Masquerade=false \
  --set routingMode=native > cilium-reviewed.yaml
```

[AWS VPC CNI 链接模式（Cilium 1.20.6）](https://docs.cilium.io/en/stable/installation/cni-chaining-aws-cni/)

## 可视化工具 {#visualization-tools}

### Cilium 网络策略编辑器

策略编辑器用于编写策略；**Hubble UI 用于可视化观察到的 Service 流量**。两者是不同的工具。启用 Hubble/UI 会更改集群配置，应由安装的所有者负责。若已安装经过身份验证的 Hubble 服务，请检查现有 Service 并使用本地端口转发。不要为了调试而将 UI 公开到互联网。

```bash
kubectl --context="$CONTEXT" -n kube-system port-forward --address=127.0.0.1 svc/hubble-ui 12000:80
```

### 检查 Cilium 策略判定

请使用经过身份验证的 Hubble 连接。`DROPPED` 可能包含策略以外的原因；请检查丢弃原因、端点身份、时间和方向。在某个位置观察到 `FORWARDED` 并不能保证端到端交付。


```bash
# Inspect observed policy decisions
hubble observe --verdict DROPPED
hubble observe --verdict FORWARDED

# Check traffic for specific Pod
hubble observe --pod production/api-server

# Output in JSON format
hubble observe --output json | jq '.flow.verdict'
```

### Calico Enterprise UI

Enterprise 管理 UI 需要获得许可的产品及其实际 Service/TLS/身份验证配置；Calico Open Source 不会自动安装该 UI。转发端口之前，请检查已安装的 Service 名称/端口和访问策略。不要假定每种安装中都存在 `cnx-manager`。

### 网络策略可视化工具

使用 `kubectl get networkpolicy -n <namespace>` 和 `kubectl describe networkpolicy <name> -n <namespace>` 检查 Kubernetes 策略选择器/规则，并使用已安装引擎经过身份验证的流量工具检查策略实施情况。第三方查看器/插件是否可用及其标志，必须依据该项目当前版本进行核实。仅凭 YAML 绘制的图无法证明数据平面已实施策略。

### 使用 Kube-hunter 进行安全测试

kube-hunter 是集群暴露面/安全扫描器，不是 NetworkPolicy 允许/拒绝验证工具。扫描可能会产生侵入性流量；请使用明确获准的目标/范围以及经过审查的版本/镜像。不要在通用策略教程中将未固定版本的扫描器部署到实时命名空间。本次审查未运行扫描器。

## 最佳实践

### 1. 应用默认拒绝策略

```yaml
# Applies only to this production namespace
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: production
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

### 2. 最小权限原则

只显式允许必需的流量：

```yaml
# Explicit and specific rules
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-minimal-access
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - port: 8080
          protocol: TCP
```

### 3. 记录策略

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress
  namespace: production
  annotations:
    description: "Allow traffic from frontend to API on port 8080"
    owner: "platform-team"
    review-ticket: "REPLACE_WITH_APPROVED_CHANGE"
spec:
  podSelector:
    matchLabels:
      app: api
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

### 4. 定期审计策略

此只读清单会分别列出命名空间范围内，Ingress 和 Egress 的空允许基线。它会处理空的 `[]` 和不存在的规则数组；而规则 `{}` 会允许流量，并非拒绝基线。API/授权错误会导致操作失败，而不是显示策略数量为零。列出基线**并不能证明已实现隔离**：仍需审查其他允许规则、扩展策略、未覆盖的 Pod 以及 CNI 状态。

```bash
#!/usr/bin/env bash
set -euo pipefail
: "${CONTEXT:?Set an approved kubectl context}"
work=$(mktemp -d "${TMPDIR:-/tmp}/network-policy-inventory.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
if ! kubectl --context="$CONTEXT" --request-timeout=15s get namespaces -o json >"$work/namespaces.json"; then
  echo "UNKNOWN: namespace inventory failed." >&2
  exit 2
fi
if ! kubectl --context="$CONTEXT" --request-timeout=15s get networkpolicies -A -o json >"$work/policies.json"; then
  echo "UNKNOWN: policy inventory failed." >&2
  exit 2
fi
jq -n --slurpfile ns "$work/namespaces.json" --slurpfile np "$work/policies.json" '
  def directions:
    (.spec.policyTypes // []) as $types |
    if ($types | length) > 0 then $types
    else ["Ingress"] + (if ((.spec.egress // []) | length) > 0 then ["Egress"] else [] end)
    end;
  def selects_all:
    ((.spec.podSelector.matchLabels // {}) | length) == 0 and
    ((.spec.podSelector.matchExpressions // []) | length) == 0;
  def empty_baseline($direction; $rules):
    select(selects_all and ((directions | index($direction)) != null) and
           ((.spec[$rules] // []) | length) == 0) | .metadata.name;
  {
    note: "Inventory only: other allow rules, extension policies and CNI enforcement are not evaluated.",
    namespaces: [
      $ns[0].items[] | .metadata.name as $name |
      [$np[0].items[] | select(.metadata.namespace == $name)] as $policies |
      {
        namespace: $name,
        policyCount: ($policies | length),
        ingressBaselines: [$policies[] | empty_baseline("Ingress"; "ingress")],
        egressBaselines: [$policies[] | empty_baseline("Egress"; "egress")]
      }
    ]
  }
'
```

## 将 NetworkPolicy 与边界检查关联起来

NetworkPolicy 通过受支持的 CNI 实施 Pod 连接控制；它不会自动创建所有 WAF 或中央防火墙路径。不要假定同一节点、VPC 本地、PrivateLink、对等连接或 IPv6 流量会自动经过中央 TGW 检查。

将公共应用连接到 [WAF/源站保护](./14-waf-edge-api-security.md)，并将出站/跨 VPC 流量连接到 [Palo Alto/Fortinet](./15-ngfw-paloalto-fortinet.md) 和 [GWLB/GENEVE](./16-gwlb-geneve-inspection.md)。请核实 Pod/节点 SNAT 以及请求/响应五元组，并将策略结果与设备流量路径分开测试。Webhook 和 Secret 权限调查请参阅[纵深防御与事件响应](./13-defense-in-depth-incident-response.md)。

## 总结

Kubernetes NetworkPolicy 是控制集群内 Pod 通信的核心安全机制：

1. **基本 NetworkPolicy**：命名空间范围，支持 podSelector/namespaceSelector/ipBlock
2. **Cilium 扩展**：L7 策略、基于 DNS FQDN 的策略、集群范围策略
3. **Calico 扩展**：GlobalNetworkPolicy、NetworkSet、基于 Tier 的策略
4. **EKS 注意事项**：启用 VPC CNI NetworkPolicy、Pod 的安全组、ClusterNetworkPolicy 和基于 DNS（FQDN）的 Egress 控制

### 建议

- 对所有生产命名空间应用默认拒绝策略
- 遵循最小权限原则，只允许必需的流量
- 定期审计并测试策略
- 需要 L7 策略时，可考虑使用 Cilium

---

## 参考资料

- [Kubernetes Network Policies 官方文档](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Cilium 网络策略文档](https://docs.cilium.io/en/stable/security/policy/index.html)
- [Calico 网络策略文档](https://docs.tigera.io/calico/latest/reference/resources/networkpolicy)
- [EKS 安全最佳实践 - 网络安全](https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html)
- [Amazon EKS 增强型网络安全策略（2025-12-15）](https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-eks-enhanced-network-security-policies/)

- [EKS Pod 安全组](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)
- [Calico Tier](https://docs.tigera.io/calico/latest/reference/resources/tier)
- [Calico NetworkSet](https://docs.tigera.io/calico/latest/reference/resources/networkset)
