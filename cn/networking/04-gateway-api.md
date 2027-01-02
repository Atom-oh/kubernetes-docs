# Kubernetes Gateway API

> **API 基线**：Gateway API v1.7 Standard（最新补丁版本 v1.7.1）；请选择控制器支持的确切 bundle。
> **最后更新**：2026年12月19日

## 概述

Gateway API 是面向 Kubernetes 的新一代入口 API，旨在克服现有 Ingress API 的局限，并提供表达能力更强、可扩展性更高的网络路由功能。它由 SIG-Network 开发，受到 Istio、Cilium、Envoy Gateway 等多种实现的支持。

### Ingress API 的局限

| 问题 | 描述 |
|---------|-------------|
| **表达能力有限** | 除 HTTP 路由外，对 TCP/UDP/gRPC 的支持较弱 |
| **职责合并** | RBAC/IngressClass 可以限制访问，但侦听器和路由相关职责的分离不够明确 |
| **注解滥用** | 通过注解处理实现特定功能，降低了可移植性 |
| **可扩展性有限** | 难以添加新协议或功能 |
| **跨命名空间** | 跨命名空间路由较复杂 |

### Gateway API 的优势

![Gateway API 的四项设计目标：表达能力、职责分离、可移植性和可扩展性。](../.gitbook/assets/en-networking-04-gateway-api-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-04-gateway-api-0.html)

表达能力、职责分离、可移植性和可扩展性是彼此独立的设计目标。实际功能支持取决于控制器和一致性配置文件；Kubernetes RBAC 和准入策略负责实施哪些主体可以更改各项资源。

## 资源模型

Gateway API 使用分层资源模型。

![典型实现中 GatewayClass、Gateway 和 Route 与后端 Service 之间的关系；具体的 Gateway 基础设施取决于控制器。](../.gitbook/assets/en-networking-04-gateway-api-1.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-04-gateway-api-1.html)

该图展示了资源之间的关系以及常见的网关部署模型。Gateway 并不一定对应一个云负载均衡器：Istio 可以配置代理 Deployment/Service，而 VPC Lattice 会将其映射到服务网络。**被引用命名空间**的所有者通过 ReferenceGrant 授予跨命名空间访问后端/Secret 的权限。

### 职责划分

| 角色 | 管理的资源 | 职责 |
|------|------------------|----------------|
| **基础设施提供方** | GatewayClass | 定义基础设施的基本配置 |
| **集群运维人员** | Gateway | 管理 Gateway 基础设施和 Route 附加策略 |
| **被引用命名空间的所有者** | ReferenceGrant | 授权对其拥有的后端/Secret 的引用 |
| **应用开发者** | HTTPRoute、GRPCRoute 等 | 定义应用路由规则 |

## GatewayClass

GatewayClass 定义创建 Gateway 时使用的控制器和配置。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: istio
spec:
  controllerName: istio.io/gateway-controller
  description: Istio Gateway Controller for production workloads
```

GatewayClass 选择一个已安装的控制器；创建该 class 并不会安装控制器。以下定义是备选方案。请使用 `Accepted` 条件为 true 的 class，并将示例 class 名称替换为集群中已接受的名称。

对 `parametersRef` 的支持及其 group/kind 取决于具体实现。对于 Istio 1.32（已根据其 release-1.32 Gateway API 文档重新核对），每个 Gateway 的 ConfigMap 应放在 Gateway 所在命名空间的 `Gateway.spec.infrastructure.parametersRef` 中。全 class 默认值则使用位于 Istio 根命名空间、带有 `gateway.istio.io/defaults-for-class` 标签的 ConfigMap。下方 ALB→Istio 示例展示了每个 Gateway 的配置方式。

### 各实现对应的 GatewayClass

```yaml
# Istio
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: istio
spec:
  controllerName: istio.io/gateway-controller
---
# Cilium
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: cilium
spec:
  controllerName: io.cilium/gateway-controller
---
# AWS Gateway API Controller
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: amazon-vpc-lattice
spec:
  controllerName: application-networking.k8s.aws/gateway-api-controller
---
# Envoy Gateway
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: envoy-gateway
spec:
  controllerName: gateway.envoyproxy.io/gatewayclass-controller
---
# Contour
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: contour
spec:
  controllerName: projectcontour.io/gateway-controller
---
# NGINX Gateway Fabric
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: nginx
spec:
  controllerName: gateway.nginx.org/nginx-gateway-controller
```

## Gateway

Gateway 描述处理流量的基础设施和侦听器。它映射到代理工作负载、托管负载均衡器还是服务网络，取决于控制器。

### 基本 Gateway 配置

以下是彼此独立的配置场景，并不是一组需要一起应用的 Routes。同一 host/listener 上存在重叠的 Routes 时，可能会改变优先级。请先安装所选控制器及其兼容的 CRD，创建 `gateway-system`，并提供指定的 Services、就绪端点和 TLS Secrets。证书必须涵盖所配置的 DNS 名称。请为平台配置数据平面 Service 的暴露方式、DNS 和网络控制；GatewayClass 或请求的 IP 地址本身不会预留外部地址。

HTTP/gRPC/TCP/TLS 示例使用 Istio 1.32。UDP 示例使用单独的 Envoy Gateway 1.10 实例，因为 Istio 会拒绝 `UDP` 侦听器协议（已在 1.32.2 源码中重新核对）。Envoy Gateway 1.10 使用 Gateway API 1.6.1 编译，列出的 Kubernetes 版本范围为 1.34–1.37。Istio 1.32 基于 Gateway API 1.7.0 构建，其文档会安装 v1.7.0 CRD，而 v1.7.1 的 `safe-upgrades` 准入策略会拒绝较旧的 CRD bundle。Gateway API CRD 的作用范围是整个集群，因此同时运行这两个控制器的集群需要一个双方文档都支持的 bundle。这里核对的版本并未记录共同支持的 bundle，因此请在单独的集群中运行 UDP 示例。更改共享 CRD 的版本/渠道前，请先检查它们。

基本示例中的 Namespace 带有 `gateway-access: "true"`。这是一个 **Namespace 标签**，更改此标签的权限应由负责控制 Gateway 访问权限的管理员掌握。`allowedRoutes` 不会对应用客户端进行身份验证。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: production
  labels:
    gateway-access: 'true'
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: production-gateway
  namespace: gateway-system
spec:
  gatewayClassName: istio
  listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
      - kind: Secret
        name: tls-cert
        namespace: gateway-system
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
```

### 高级 Gateway 配置

以下是名为 `multi-protocol-gateway` 的独立 Gateway。下方的 gRPC、TLS 和 TCP Routes 会附加到名称对应的侦听器。数据库和其他 TCP 示例使用不同的侦听器，因此可以同时使用，不会争用同一个 L4 侦听器。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: multi-protocol-gateway
  namespace: gateway-system
spec:
  gatewayClassName: istio
  listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
  - name: https-wildcard
    protocol: HTTPS
    port: 443
    hostname: '*.example.com'
    tls:
      mode: Terminate
      certificateRefs:
      - kind: Secret
        name: wildcard-cert
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
      kinds:
      - kind: HTTPRoute
  - name: grpc
    protocol: HTTPS
    port: 443
    hostname: grpc.example.com
    tls:
      mode: Terminate
      certificateRefs:
      - kind: Secret
        name: grpc-cert
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
      kinds:
      - kind: GRPCRoute
  - name: tcp-passthrough
    protocol: TLS
    port: 8443
    tls:
      mode: Passthrough
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
      kinds:
      - kind: TLSRoute
  - name: tcp
    protocol: TCP
    port: 9000
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
      kinds:
      - kind: TCPRoute
  - name: database
    protocol: TCP
    port: 5432
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
      kinds:
      - kind: TCPRoute
```

### TLS 模式

终止模式会在 Gateway 处结束下游 TLS 连接。后端连接需要单独配置，可以使用 HTTP 或 TLS，例如通过受支持的 BackendTLSPolicy。直通模式使用 `mode: Passthrough` 的 `TLS` 侦听器，由后端终止 TLS。仅更改 `mode`，无法将 `HTTPS` 侦听器切换为直通模式。

| 模式 | 描述 | 用例 |
|------|-------------|----------|
| **Terminate** | 在 Gateway 处终止 TLS | 标准 HTTPS |
| **Passthrough** | 将 TLS 传递到后端 | 端到端加密 |

```yaml
# TLS Terminate example
listeners:
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
        - kind: Secret
          name: server-cert
---
# TLS Passthrough example
listeners:
  - name: tls-passthrough
    protocol: TLS
    port: 443
    tls:
      mode: Passthrough
```

## HTTPRoute

HTTPRoute 定义 HTTP/HTTPS 流量的路由规则。

### 基本 HTTPRoute

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: basic-route
  namespace: production
spec:
  # Gateway to attach to
  parentRefs:
    - name: production-gateway
      namespace: gateway-system
      sectionName: https  # Target specific listener

  # Host matching
  hostnames:
    - "api.example.com"
    - "www.example.com"

  # Routing rules
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api/v1
      backendRefs:
        - name: api-v1-service
          port: 80

    - matches:
        - path:
            type: PathPrefix
            value: /api/v2
      backendRefs:
        - name: api-v2-service
          port: 80

    # Default path
    - backendRefs:
        - name: default-service
          port: 80
```

### 高级匹配规则

同一个 `matches` 项中的字段按 AND 关系组合；多个项之间按 OR 关系组合。PathPrefix 匹配的是路径元素，而不是任意字符串前缀。RegularExpression 的支持情况和语法取决于具体实现。下方的演示租户标头只是路由选择条件，任何客户端都可以提供它，并不能用于对管理应用进行身份验证。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: advanced-matching
  namespace: production
spec:
  parentRefs:
  - name: production-gateway
    namespace: gateway-system
    sectionName: https
  hostnames:
  - api.example.com
  rules:
  - matches:
    - path:
        type: Exact
        value: /health
    backendRefs:
    - name: health-service
      port: 80
  - matches:
    - path:
        type: RegularExpression
        value: /users/[0-9]+
    backendRefs:
    - name: user-service
      port: 80
  - matches:
    - headers:
      - name: X-Version
        value: v2
    backendRefs:
    - name: api-v2-service
      port: 80
  - matches:
    - queryParams:
      - name: debug
        value: 'true'
    backendRefs:
    - name: debug-service
      port: 80
  - matches:
    - method: POST
      path:
        type: PathPrefix
        value: /api/data
    backendRefs:
    - name: write-service
      port: 80
  - matches:
    - method: GET
      path:
        type: PathPrefix
        value: /api/data
    backendRefs:
    - name: read-service
      port: 80
  - matches:
    - path:
        type: PathPrefix
        value: /admin
      headers:
      - name: X-Demo-Tenant
        type: Exact
        value: operations
    backendRefs:
    - name: admin-service
      port: 80
  - matches:
    - path:
        type: PathPrefix
        value: /api
    - path:
        type: PathPrefix
        value: /v1
    backendRefs:
    - name: api-service
      port: 80
```

### 过滤器

标头修改器会设置字面值。`X-Example-Source: gateway-demo` 是静态标记，并非生成的唯一请求 ID；如需 ID，请使用代理/应用的跟踪功能。镜像示例使用自己的 `/mirror` 路径，因此不会被前面的 `/api` 规则遮蔽。它会将 GET 请求复制到影子后端，并忽略该后端的响应。请隔离副作用，并检查复制到影子 Service 的数据/凭据。只有确实适合公开缓存的内容，才适合使用公开缓存标头。

过滤器可以修改请求/响应。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: filtered-route
  namespace: production
spec:
  parentRefs:
  - name: production-gateway
    namespace: gateway-system
    sectionName: https
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api
    filters:
    - type: RequestHeaderModifier
      requestHeaderModifier:
        add:
        - name: X-Example-Source
          value: gateway-demo
        set:
        - name: X-Api-Version
          value: v1
        remove:
        - X-Internal-Header
    backendRefs:
    - name: api-service
      port: 80
  - matches:
    - path:
        type: PathPrefix
        value: /public
    filters:
    - type: ResponseHeaderModifier
      responseHeaderModifier:
        add:
        - name: Cache-Control
          value: public, max-age=3600
        set:
        - name: X-Content-Type-Options
          value: nosniff
    backendRefs:
    - name: public-service
      port: 80
  - matches:
    - path:
        type: PathPrefix
        value: /old-api
    filters:
    - type: URLRewrite
      urlRewrite:
        path:
          type: ReplacePrefixMatch
          replacePrefixMatch: /new-api
        hostname: new-api.example.com
    backendRefs:
    - name: new-api-service
      port: 80
  - matches:
    - path:
        type: PathPrefix
        value: /legacy
    filters:
    - type: RequestRedirect
      requestRedirect:
        scheme: https
        hostname: new.example.com
        port: 443
        statusCode: 301
        path:
          type: ReplacePrefixMatch
          replacePrefixMatch: /modern
  - matches:
    - method: GET
      path:
        type: PathPrefix
        value: /mirror
    filters:
    - type: RequestMirror
      requestMirror:
        backendRef:
          name: shadow-service
          port: 80
    backendRefs:
    - name: main-service
      port: 80
```

### 流量拆分（权重）

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: canary-route
  namespace: production
spec:
  parentRefs:
  - name: production-gateway
    namespace: gateway-system
    sectionName: https
  hostnames:
  - app.example.com
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /
    backendRefs:
    - name: app-stable
      port: 80
      weight: 90
    - name: app-canary
      port: 80
      weight: 10
```

### 超时和重试

从 Gateway API v1.7.0 开始，Standard Schema 同时包含 `timeouts` 和 `HTTPRoute.rules.retry`；v1.6 Standard Schema 仅包含 `timeouts`。Retry 的支持级别为 Extended：`attempts` 默认值为 `1`，最小值为 `0`，显式设置为 `0` 会禁用该规则的重试。`codes` 接受 400–599，且实现必须支持 500、502、503 和 504。`backoff` 是实现特定的基础间隔。设置 `timeouts.request` 后，初始请求和所有重试都必须在该时限内完成。依赖此字段之前，请检查控制器的一致性报告是否将 `HTTPRouteRetryCodes` 或 `HTTPRouteRetryConnectionError` 列为受支持功能，并确认相关测试没有列在 `skippedTests` 下。下面的示例只为 GET 请求设置预算：`backendRequest` 不得超过非零的总 `request` 预算。

不填写重试字段并不能证明客户端、网关、网格代理或 SDK 永远不会重试。请配置并验证所有适用层，尤其要注意非幂等写入。v1.7 规范规定，只有在连接错误重试是安全的情况下，实现才应进行此类重试。请使用实现文档中说明的控制项，并考虑应用的幂等行为。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: resilient-route
  namespace: production
spec:
  parentRefs:
  - name: production-gateway
    namespace: gateway-system
    sectionName: https
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api
      method: GET
    timeouts:
      request: 30s
      backendRequest: 25s
    backendRefs:
    - name: api-service
      port: 80
```

## GRPCRoute

后端必须提供预期的 gRPC/HTTP2 传输方式和适当的 TLS 配置。仅指定端口号并不能配置这些行为。

定义 gRPC 流量的路由规则。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GRPCRoute
metadata:
  name: grpc-route
  namespace: production
spec:
  parentRefs:
  - name: multi-protocol-gateway
    namespace: gateway-system
    sectionName: grpc
  hostnames:
  - grpc.example.com
  rules:
  - matches:
    - method:
        service: myapp.UserService
    backendRefs:
    - name: user-grpc-service
      port: 50051
  - matches:
    - method:
        service: myapp.OrderService
        method: CreateOrder
    backendRefs:
    - name: order-grpc-service
      port: 50052
  - matches:
    - headers:
      - name: x-environment
        value: staging
    backendRefs:
    - name: staging-grpc-service
      port: 50051
  - backendRefs:
    - name: default-grpc-service
      port: 50051
```

## TCPRoute

定义 TCP 流量路由。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: TCPRoute
metadata:
  name: database-route
  namespace: production
spec:
  parentRefs:
  - name: multi-protocol-gateway
    namespace: gateway-system
    sectionName: database
  rules:
  - backendRefs:
    - name: database-service
      port: 5432
---
apiVersion: gateway.networking.k8s.io/v1
kind: TCPRoute
metadata:
  name: tcp-loadbalance
  namespace: production
spec:
  parentRefs:
  - name: multi-protocol-gateway
    namespace: gateway-system
    sectionName: tcp
  rules:
  - backendRefs:
    - name: tcp-backend-1
      port: 9000
      weight: 50
    - name: tcp-backend-2
      port: 9000
      weight: 50
```

## TLSRoute

定义 TLS 直通流量的路由。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: TLSRoute
metadata:
  name: tls-passthrough-route
  namespace: production
spec:
  parentRefs:
  - name: multi-protocol-gateway
    namespace: gateway-system
    sectionName: tcp-passthrough
  hostnames:
  - secure.example.com
  rules:
  - backendRefs:
    - name: secure-backend
      port: 8443
```

## UDPRoute

此场景需要安装 Envoy Gateway 控制器，且其 `envoy-gateway` class 已被接受，同时还需要兼容的 Gateway API bundle 和 `dns-service` UDP 后端。它会暴露 UDP 端口 5300，并将流量路由到后端端口 53。Envoy 的 UDP 代理不是透明代理：后端看到的源 IP/端口是 Gateway 的。请确保平台负载均衡器/Service 支持此 UDP 暴露方式。

定义 UDP 流量路由。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: udp-gateway
  namespace: gateway-system
spec:
  gatewayClassName: envoy-gateway
  listeners:
  - name: udp
    protocol: UDP
    port: 5300
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
      kinds:
      - kind: UDPRoute
---
apiVersion: gateway.networking.k8s.io/v1
kind: UDPRoute
metadata:
  name: dns-route
  namespace: production
spec:
  parentRefs:
  - name: udp-gateway
    namespace: gateway-system
    sectionName: udp
  rules:
  - backendRefs:
    - name: dns-service
      port: 53
```

## ReferenceGrant

ReferenceGrant 由命名空间 **中包含被引用 Service 或 Secret 的所有者**在该命名空间中创建。`from` 选择来源 group/kind/namespace；`to.name` 可以限制目标名称。Grant 可以叠加，授权的是引用行为，而不是应用调用方。

跨命名空间将 Route 附加到 Gateway 时，使用 `parentRefs` 和 Gateway 侦听器的 `allowedRoutes` 握手，而不是 ReferenceGrant。如下所示，后端和证书引用使用 ReferenceGrant。名为 `shared-api` 的 Service 和 `shared-tls` 的 Secret 必须已经存在；仅创建 grant 不会创建它们。

ReferenceGrant 允许跨命名空间引用。

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-routes-to-backend
  namespace: backend-services
spec:
  from:
  - group: gateway.networking.k8s.io
    kind: HTTPRoute
    namespace: production
  - group: gateway.networking.k8s.io
    kind: HTTPRoute
    namespace: staging
  to:
  - group: ''
    kind: Service
    name: shared-api
---
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-gateway-to-secrets
  namespace: cert-management
spec:
  from:
  - group: gateway.networking.k8s.io
    kind: Gateway
    namespace: gateway-system
  to:
  - group: ''
    kind: Secret
    name: shared-tls
```

## 实现对比

### 主要实现

| 实现 | 控制器 | 功能 |
|----------------|------------|----------|
| **Istio** | istio.io/gateway-controller | 集成 Service Mesh、高级流量管理 |
| **Cilium** | io.cilium/gateway-controller | 使用 Envoy 进行 L7 处理的 Cilium 网络 |
| **Envoy Gateway** | gateway.envoyproxy.io/gatewayclass-controller | 基于 Envoy，符合标准 |
| **AWS Gateway API Controller** | application-networking.k8s.aws/gateway-api-controller | 集成 VPC Lattice |
| **Contour** | projectcontour.io/gateway-controller | 基于 Envoy，配置简单 |
| **NGINX Gateway Fabric** | gateway.nginx.org/nginx-gateway-controller | 基于 NGINX |
| **Traefik** | traefik.io/gateway-controller | 动态配置 |

### 按版本划分的实现说明

API 的发布渠道、某项功能的 Core/Extended/实现特定支持级别，以及控制器的一致性配置文件是不同的概念。CRD 接受某个字段，并不能证明控制器实现了该字段。请查看已发布的一致性测试结果和资源条件，包括适用时的 `Accepted`、`ResolvedRefs` 和 `Programmed`。

| 已核对的实现 | 已验证范围及重要限制 |
|---|---|
| Istio **1.32.2** | 基于 Gateway API **1.7.0** 构建；1.32 支持 Kubernetes **1.33–1.37**。支持 HTTP/gRPC 和 v1 TCP/TLS Routes；Istio 源码指出它不支持 UDPRoute，也会跳过 v1.7 的侦听器过滤器、地址可路由性和 ClusterTrustBundle 功能。v1.7 一致性报告（1.32.1，Experimental 渠道）列出了 `HTTPRouteRetryCodes` 和 `ListenerSet`。1.32.0 增加了实验性的 `XBackend` 支持。提供可配置的 Envoy 数据平面，但不保证支持每项 Gateway API 扩展 |
| Cilium **1.20.6** | Gateway API **1.6.3**，包括 TCPRoute/UDPRoute；结合 Cilium 网络和 Envoy 进行 L7 处理 |
| Envoy Gateway **1.10.1** | Gateway API **1.6.1**；v1.10 发布的 Kubernetes 版本矩阵为 **1.34–1.37**。支持 UDP 路由和 TLS 直通，具体传输行为以其文档为准 |
| AWS Load Balancer Controller **3.8.0** | 基于 Gateway API CRD **1.6.0** 构建（自 v3.6.0 起未变）；ALB 处理 HTTP/gRPC，NLB 处理 L4 Routes。每个 NLB 侦听器仅允许最早附加的 L4 Route；控制器对 TLSRoutes 也应用相同规则；每个侦听器使用一个 Route |
| AWS Gateway API Controller **2.4.0** | 集成 VPC Lattice；支持 Gateway API **1.5** CRD bundle。支持 HTTPRoute、GRPCRoute 和 TLSRoute；自 v2.3.0 起，跨命名空间的 `backendRefs` 需要 ReferenceGrant。TCP 资源访问使用独立的 Lattice 资源配置模型，并不代表支持通用 TCPRoute/UDPRoute |
| Contour **1.33.8** | 使用 Gateway API **1.3.0** 构建，并在 Kubernetes **1.35–1.37** 上通过发布测试。文档说明支持 HTTP/gRPC/TCP/TLS Routes；请使用与之匹配的渠道/配置方式，不要盲目应用更新的 bundle |
| NGINX Gateway Fabric **2.9.2** | Gateway API **1.7.0**（自 2.9.0 起），发布的 Kubernetes 最低版本为 **1.32**；支持 v1 TCPRoute/UDPRoute（在 2.7.0 中添加）。其 v1.7 一致性报告（2.9.0，Experimental 渠道）包含 UDP 配置文件。它与已退役的社区 ingress-nginx 是不同的产品 |

这些说明取代了不区分版本、仅以是/否表示功能支持情况的表格。各项过滤器、TLS 策略、扩展、支持版本和运行要求，请查阅各实现的文档。对于 Contour 1.33.8，API 依赖项来自该版本的 `go.mod`，Kubernetes 版本范围来自其发布说明。一致性报告仅覆盖其中指定的实现版本和渠道；它不会自动认证后续补丁版本。

## AWS Load Balancer Controller 对 Gateway API 的支持

Gateway API 在 **LBC v3.0.0（2026-01-23）** 中正式 GA。现有 Ingress 和 Service API 仍受支持，因此 Gateway 迁移可以独立于控制器升级进行规划。当前 v3.8.0 仍基于 Gateway API CRD v1.6.0 构建，其 Gateway 指南会安装 v1.6.0 Standard bundle。此外，还需要 [LBC 安装指南](./03-aws-lb-controller.md)中说明的兼容 LBC Gateway CRD。EKS Auto Mode 使用单独的托管实现；自主管理的 LBC 功能不一定适用于 Auto Mode。

退役的控制器是 Kubernetes 社区项目 **ingress-nginx**，该项目于 2026 年 3 月停止维护；其 GitHub 仓库现已归档（只读）。这并不意味着 Kubernetes Ingress API 或 F5 的其他 NGINX 产品也已退役。

v3.0 发布说明中的 `keepTLSSecret=false` 解决方法适用于**继续使用较旧版本**且受到 cert-manager 所有权 bug 影响的用户。升级到 v3.0 的用户无需额外操作即可获得修复。请遵循当前 Helm Chart 的证书管理选项，不要在每次升级时都套用历史上的缓解措施。

### 2026年12月更新：LBC v3.7 和 v3.8

- **CRD 和 IAM**：v3.7.0 和 v3.8.0 都会更新 LBC CRD，因此升级时应应用 AWS 提供的 CRD 定义。v3.7.0 增加了 `ec2:ValidateSecurityGroupQuotasForInterface` 权限；v3.8.0 则新增了对作用范围为 `elasticloadbalancing-nlb*` Secret 的 `secretsmanager:CreateSecret` 权限，用于 NLB QUIC connection ID 加密。
- **v3.7.0 已知问题**：启用 `EnhancedDefaultBehavior` 时，v3.7.0 无法创建和更新 ALB mTLS 侦听器，而 Gateway 控制器默认会启用该设置。请使用 v3.7.1 或更高版本。
- **v3.7.0 NLB 功能**：NLB 双向 TLS 支持客户端证书身份过滤器；新增注解，可通过源 IP 侦听器规则实现双栈 NLB 路由。发布说明并未将这些功能描述为 Gateway API 功能。
- **v3.8.0 托管安全组变更**：在 v3.8.0 之前，`LoadBalancerConfiguration` 如果设置了 `securityGroupPrefixes` 但没有设置 `sourceRanges`，每个侦听器端口也会开放 `0.0.0.0/0` 和 `::/0`；从 v3.8.0 起，这些规则会在 reconcile 时撤销。根据 v3.8.0 的 `LoadBalancerConfiguration` 文档，除非设置了 `sourceRanges` 或 `securityGroupPrefixes` 非空，否则托管安全组会允许所有入站流量（`0.0.0.0/0`；双栈负载均衡器还包括 `::/0`）。空的 `sourceRanges` 列表也算已设置，因此不允许任何 CIDR。在较早版本中，请在 `securityGroupPrefixes` 旁设置 `sourceRanges: []`，以实现相同的限制。对于每个 Gateway，请将 `sourceRanges` 设置为私有 CIDR，或将 `securityGroupPrefixes` 设置为非空值，例如 CloudFront 面向源站的托管前缀列表 `com.amazonaws.global.cloudfront.origin-facing`，绝不要设置为 `0.0.0.0/0`。该前缀列表占用 VPC 安全组配额的方式不同于单条规则，因此请先检查配额。
- **v3.8.0 QUIC CID 加密**：`TargetGroupConfiguration` 上的 `quicCidEncryption` 和 `quicCidEncryptionKeyDelivery`。加密设置在创建目标组时固定，因此更改它会替换目标组。

### LBC v3.4.0 迁移工具

**2026-06-03** 发布的版本引入了真正的 `lbc-migrate` CLI 和 Migration Console。它们针对正在使用的 **LBC Ingress** 资源；并不是适用于所有 Ingress 实现的通用转换器。

- `lbc-migrate` 可读取文件，或使用 `--from-cluster` 列出/获取集群资源。它会转换受支持的注解并生成 Gateway API 资源。默认输出包含 LBC Gateway 的 dry-run 注解。
- Migration Console 会比较控制器生成的资源计划。它需要相应的计划注解、功能配置和读取权限。请将这些计划视为可能需要限制访问并隐藏敏感信息的配置数据。
- 应用经过审核的线上 Gateway 清单时，会在现有 ALB **旁边创建新的 ALB**。请先验证新 ALB，再单独切换前端流量。单个 HTTPRoute 中的后端权重无法完成这种前端迁移。

对于使用选定 LBC 版本构建的二进制文件，可从基于文件的转换开始：

```bash
lbc-migrate -f ingress.yaml --output-dir ./gateway-output/
```

转换器不会生成现有的 Deployments/Services，也不会重新验证所有 Ingress 注解。请检查不受支持的注解、Service/IngressClassParams 覆盖项、跨命名空间的 IngressGroup 成员关系、规则优先级和 TLS 设置。已关联旧 ALB 的外部目标组不能直接同时附加到新 ALB；请规划兼容的重复部署/切换策略。

这些工具提供的是迁移工作流，并不保证零停机。请参阅[版本化迁移指南](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.8.0/docs/guide/ingress2gateway/migrate_from_ingress.md)和[CLI 参考](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.8.0/docs/guide/ingress2gateway/lbc_migrate_reference.md)。

## 从 Ingress 迁移到 Gateway API

### 分步迁移指南

#### 第 1 步：分析现有 Ingress

以下是一个**历史上的社区 ingress-nginx 输入示例**，用于说明如何手动将配置转换为 Istio Gateway API。它不是新的 ingress-nginx 安装建议，也不是上面 LBC 专用转换器的输入。请保留实际请求行为，而不只是保留设置名称。

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-ingress
  annotations:
    kubernetes.io/ingress.class: nginx
    nginx.ingress.kubernetes.io/rewrite-target: /
    nginx.ingress.kubernetes.io/ssl-redirect: 'true'
  namespace: default
spec:
  tls:
  - hosts:
    - api.example.com
    secretName: api-tls
  rules:
  - host: api.example.com
    http:
      paths:
      - path: /api/v1
        pathType: Prefix
        backend:
          service:
            name: api-v1
            port:
              number: 80
      - path: /api/v2
        pathType: Prefix
        backend:
          service:
            name: api-v2
            port:
              number: 80
```

#### 第 2 步：创建 Gateway 和 GatewayClass

新的 Gateway 名为 `migration-gateway`。现有的 `api-tls` Secret 保留在 `default` 中；在该命名空间创建 ReferenceGrant，明确允许此 Gateway 所在的命名空间引用它。请提供对 `api.example.com` 有效的证书。`default` Namespace 的内置名称标签可用作路由附加选择器。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: production
spec:
  controllerName: istio.io/gateway-controller
---
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: migration-tls
  namespace: default
spec:
  from:
  - group: gateway.networking.k8s.io
    kind: Gateway
    namespace: gateway-system
  to:
  - group: ''
    kind: Secret
    name: api-tls
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: migration-gateway
  namespace: gateway-system
spec:
  gatewayClassName: production
  listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            kubernetes.io/metadata.name: default
    hostname: api.example.com
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
      - kind: Secret
        name: api-tls
        namespace: default
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            kubernetes.io/metadata.name: default
    hostname: api.example.com
```

#### 第 3 步：创建 HTTPRoute

重定向 Route 只附加到 HTTP 侦听器。HTTPS Route 会转发应用请求。旧示例中的 `rewrite-target: /` 会将整个匹配的请求路径替换为 `/`，因此转换后的示例使用 **ReplaceFullPath**。ReplacePrefixMatch 会保留后缀（`/api/v1/users` → `/users`），从而改变行为。切换之前，请使用旧应用测试根路径、子路径、查询字符串和重定向。

下面的重定向假定 ingress-nginx 默认使用 **308**，并保留请求方法/请求体；请检查是否有 `http-redirect-code` 覆盖项。它的重写注解还会为该 host 启用不区分大小写的正则位置匹配，而 Gateway API PathPrefix 区分大小写，并按路径元素匹配。因此 `/API/V1` 或 `/api/v10` 的行为可能不同。此示例展示的是更严格的 PathPrefix 策略，并非完全等效的匹配行为。如果客户端依赖旧行为，请在切换前设计并测试受支持的正则匹配或其他明确的兼容规则。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api-route
  namespace: default
spec:
  parentRefs:
  - name: migration-gateway
    namespace: gateway-system
    sectionName: http
  hostnames:
  - api.example.com
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /
    filters:
    - type: RequestRedirect
      requestRedirect:
        scheme: https
        statusCode: 308
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api-route-https
  namespace: default
spec:
  parentRefs:
  - name: migration-gateway
    namespace: gateway-system
    sectionName: https
  hostnames:
  - api.example.com
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api/v1
    filters:
    - type: URLRewrite
      urlRewrite:
        path:
          type: ReplaceFullPath
          replaceFullPath: /
    backendRefs:
    - name: api-v1
      port: 80
  - matches:
    - path:
        type: PathPrefix
        value: /api/v2
    filters:
    - type: URLRewrite
      urlRewrite:
        path:
          type: ReplaceFullPath
          replaceFullPath: /
    backendRefs:
    - name: api-v2
      port: 80
```

#### 第 4 步：切换前端流量

在迁移客户端之前，请验证新 Gateway 的地址、证书、HTTP 重定向、路由匹配、后端行为和可观测性。使用适合前端的机制切换流量，例如经过审核的 DNS/负载均衡器路由，然后监控故障和延迟。请考虑 DNS 缓存、持久连接和会话。保留经过测试的路径，以便将流量切回旧前端。

HTTPRoute 后端权重控制的是**所选 Gateway 内部**的流量；专门的流量拆分章节说明了这一功能。对于前端迁移，请保留旧 Ingress/控制器，直到客户端完成迁移且所需的排空/回滚检查通过。

### 迁移检查清单

- [ ] 分析现有 Ingress 注解
- [ ] 选择实现并创建 GatewayClass
- [ ] 创建 Gateway 资源并配置侦听器
- [ ] 将路由规则转换为 HTTPRoute
- [ ] 配置用于附加的 allowedRoutes，以及用于后端/Secret 引用的 ReferenceGrant
- [ ] 迁移 TLS 证书
- [ ] 验证并切换前端流量，确保回滚路径已测试
- [ ] 设置监控和日志记录
- [ ] 仅在切换完成且排空/回滚检查通过后，才移除旧 Ingress 资源

## EKS 模式

### AWS Gateway API Controller（VPC Lattice）

请使用已安装的控制器、具有经过审核的 `AWS_IAM` 策略的 `my-network` 服务网络、调用方权限，以及 [VPC Lattice 指南](./02-vpc-lattice.md)中的 `service-stable:8080` 后端。Gateway 名称用于选择网络，不会创建网络。此独立 Route 有自己的 Lattice 服务和域名。下面的 IAMAuthPolicy 会保护该服务；协调期间请保留网络级策略。获取分配给 Route 的域名，并使用指南中的签名 HTTPS 客户端。`unused` 证书引用遵循此控制器文档中说明的 AWS 托管证书行为，并不代表会加载通用 Kubernetes Secret。此处的后端与 Route 位于同一命名空间。自控制器 v2.3.0 起，HTTPRoute、GRPCRoute 或 TLSRoute 中跨命名空间的 `backendRef` 需要 ReferenceGrant；如果缺少该 grant，Route 会报告 `ResolvedRefs=False`（`RefNotPermitted`），且该后端不会收到任何流量。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: amazon-vpc-lattice
spec:
  controllerName: application-networking.k8s.aws/gateway-api-controller
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: my-network
  namespace: lattice-demo
spec:
  gatewayClassName: amazon-vpc-lattice
  listeners:
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
      - name: unused
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: lattice-route
  namespace: lattice-demo
spec:
  parentRefs:
  - name: my-network
    sectionName: https
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api
    backendRefs:
    - name: service-stable
      port: 8080
---
apiVersion: application-networking.k8s.aws/v1alpha1
kind: IAMAuthPolicy
metadata:
  name: lattice-route-auth
  namespace: lattice-demo
spec:
  targetRef:
    group: gateway.networking.k8s.io
    kind: HTTPRoute
    name: lattice-route
  policy: '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"AWS":"arn:aws:iam::123456789012:role/MyAppRole"},"Action":"vpc-lattice-svcs:Invoke","Resource":"*","Condition":{"StringLike":{"vpc-lattice-svcs:RequestPath":["/api","/api/*"]}}}]}'
```

### 与 ALB Controller 配合使用

当应用需要 Istio Gateway 行为时，此拓扑会在 Istio Gateway 前放置一个 ALB。ConfigMap 通过 Istio 文档说明的基础设施参数，将生成的 Service 设置为 ClusterIP。ALB Ingress 与该 Service 位于**同一命名空间**，并引用其生成名称 `internal-gateway-istio`。

应用 HTTPRoute 位于带标签的 `production` 命名空间中，并指向该命名空间内现有的 `api-service:80`。请替换 ACM ARN，并配置 LBC/网络前置条件。此示例在 ALB 处终止 TLS；ALB 到 Istio 的连接使用 HTTP。请通过安全控制允许实际的网关流量和健康检查端口。`/healthz/ready`（端口 15021）检查的是 Gateway 是否就绪，而不是每个应用的健康状态。请分别验证 Route 条件和应用响应。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: internal-gateway-options
  namespace: istio-system
data:
  service: |
    spec:
      type: ClusterIP
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: internal-gateway
  namespace: istio-system
spec:
  gatewayClassName: istio
  listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
  infrastructure:
    parametersRef:
      group: ''
      kind: ConfigMap
      name: internal-gateway-options
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: alb-internal-route
  namespace: production
spec:
  parentRefs:
  - name: internal-gateway
    namespace: istio-system
    sectionName: http
  hostnames:
  - api.example.com
  rules:
  - backendRefs:
    - name: api-service
      port: 80
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: alb-to-gateway
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTP":80},{"HTTPS":443}]'
    alb.ingress.kubernetes.io/ssl-redirect: '443'
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:us-east-1:123456789012:certificate/12345678-1234-1234-1234-123456789012
    alb.ingress.kubernetes.io/healthcheck-port: '15021'
    alb.ingress.kubernetes.io/healthcheck-path: /healthz/ready
  namespace: istio-system
spec:
  ingressClassName: alb
  rules:
  - host: api.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: internal-gateway-istio
            port:
              number: 80
```

## API 渠道和成熟度

### 渠道与 API 版本彼此独立

| Gateway API v1.7.1 bundle | 包含的资源/字段 |
|---|---|
| Standard | GatewayClass、Gateway、HTTPRoute（包括自 v1.7.0 起提供的 `retry`）、GRPCRoute、TLSRoute、TCPRoute、UDPRoute、ReferenceGrant、BackendTLSPolicy 和 ListenerSet |
| Experimental | Standard 内容，以及 HTTPRoute 会话持久性、Gateway 侦听器 `filters` 和地址 `routability` 等实验字段，以及 XBackend、XBackendTrafficPolicy、XMesh 和 XTelemetryPolicy |

当前 Standard 示例对 Route 类型使用 `v1`。v1.6.0 和 v1.7.1 Standard bundle 不会**提供**较旧的 TLSRoute/TCPRoute/UDPRoute alpha 版本。Experimental bundle 仍会提供某些已弃用版本，因此清单在该 bundle 下可用，并不能证明它在 Standard 下也可用。

ReferenceGrant 是一个有用的反例，说明“Standard 始终只表示 v1”并不成立：与 v1.6.0 一样，v1.7.1 bundle 会同时提供 `v1` 和 `v1beta1`，其中 `v1beta1` 是其存储版本。此处的 ReferenceGrant 示例保留了已提供的 beta 版本。

新的实验性 X 资源使用 `gateway.networking.x-k8s.io`。已建立资源上的实验字段仍可能位于 `gateway.networking.k8s.io`；并不是整个 Experimental 渠道都迁移到了另一个 group。其兼容性保证与 Standard 不同，准入策略会保护渠道/字段边界。请查阅已发布的升级流程，不要通过删除共享 CRD 或准入策略来强制更改。

### v1.6 发布背景

Gateway API v1.6.0 于 **2026-06-29 UTC / 2026-06-30 KST** 发布。TCPRoute 和 UDPRoute 升级为 Standard `v1`。GRPCRoute 和 TLSRoute 也包含在当前 Standard bundle 中。请选择所选实现支持的 bundle/渠道，不要将目录中的最新版本等同于兼容版本。

### 2026年12月更新：Gateway API v1.7

Gateway API v1.7.0 于 **2026-10-29 UTC** 发布，v1.7.1 于 **2026-12-18 UTC** 发布。v1.7.1 修复了 BackendTLSPolicy 一致性测试中的一处拼写错误，并将 ExternalAuth 安全修复反向移植到发布分支；其发布说明没有进一步描述这些修复。

- **在 v1.7.0 中升级为 Standard 的功能**：HTTPRoute 重试配置（`codes`、`attempts` 和实现特定的 `backoff`），以及 `HTTPRouteRetryCodes` 和 `HTTPRouteRetryConnectionError` 功能；HTTPRoute 和 GRPCRoute 的规则 `name` 唯一性验证；BackendTLSPolicy SAN 和 TLS 选项；以及 `TLSRouteMixedMode` 功能。
- **新的实验字段和 API**：按地址配置 Gateway `routability`；在 Gateway 和 ListenerSet 侦听器上配置路由前 `filters`；通过 BackendTLSPolicy 中的 `caCertificateRefs` 和前端 TLS 验证引用 ClusterTrustBundle；以及用于分布式跟踪的 `XTelemetryPolicy`。现在在 `XBackend` 上配置会话持久性，路由内联和 BackendTrafficPolicy 附加点已弃用。
- **实验功能的破坏性变更**：SessionPersistence 的 `sessionName` 移至 `cookie.name` 或 `header.name`，且 cookie 路径现在默认值为 `/`。`XBackend` 的 `spec.port.port` 更名为 `spec.port.number`。Standard 渠道不受影响。
- **一致性功能**：移除了 `HTTPRouteRetry` 和 `HTTPRouteRetryBackendTimeout`，新增了 `HTTPRouteRetryCodes`。
- **降级保护**：v1.7.1 bundle 的 `safe-upgrades.gateway.networking.k8s.io` ValidatingAdmissionPolicy 会拒绝 bundle 版本早于 v1.7.0 的 CRD。不要在集群中的控制器之前升级共享 CRD。例如，LBC v3.8.0 仍记录使用 v1.6.0 bundle。
- **截至 2026-12-19 的实现采用情况**：Istio 1.32 和 NGINX Gateway Fabric 2.9 基于 v1.7.0 构建。Envoy Gateway 1.10（v1.6.1）、Cilium 1.20.6（v1.6.3）、LBC v3.8.0（v1.6.0）、AWS Gateway API Controller 2.4.0（v1.5 bundle）和 Contour 1.33.8（v1.3.0）尚未升级。

## 与 Ingress API 的比较

| 方面 | Ingress | Gateway API |
|---|---|---|
| 资源模型 | Ingress 和 IngressClass；侦听器/路由职责大体合并 | GatewayClass、Gateway 和单独的 Route 类型 |
| 授权 | Kubernetes RBAC/准入可以限制资源所有权 | RBAC/准入，加上明确的附加和引用握手 |
| HTTP 路由 | 标准 HTTP 路由 | 标准 HTTPRoute 字段，各项功能分别设有支持级别 |
| TCP/UDP/gRPC | Ingress API 之外由控制器特定扩展提供 | 专用 API 类型；实际支持取决于控制器/版本 |
| TLS 直通/流量拆分/重写 | 控制器特定配置 | 相关 Route/过滤器字段及实现支持要求 |
| 跨命名空间引用 | 由实现决定行为 | 后端/Secret 使用 ReferenceGrant；Gateway 附加使用 allowedRoutes |
| 可移植性 | 因注解语义不同而降低 | 通过标准字段和一致性提高，但扩展仍各有差异 |

## 最佳实践

### 1. 遵循职责分离

```yaml
# Infrastructure team: Manage GatewayClass
# Platform team: Manage Gateway
# App team: Manage HTTPRoute
```

### 2. ReferenceGrant 遵循最小权限原则

```yaml
# Explicitly allow only required namespaces
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: minimal-access
  namespace: backend
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: frontend  # Specific namespace only
  to:
    - group: ""
      kind: Service
      name: specific-service  # Specific service only
```

### 3. 分离 Gateway

```yaml
# Separate Gateway by environment
# production-gateway, staging-gateway

# Separate Gateway by protocol
# http-gateway, grpc-gateway
```

### 4. 监控配置

```yaml
# Prometheus metrics collection (varies by implementation)
# - Request count, latency, error rate
# - Backend status
# - TLS certificate expiry
```

---

## 参考资料

- [Gateway API 官方文档](https://gateway-api.sigs.k8s.io/)
- [Gateway API GitHub](https://github.com/kubernetes-sigs/gateway-api)
- [Istio Gateway API 支持](https://istio.io/latest/docs/tasks/traffic-management/ingress/gateway-api/)
- [Cilium Gateway API](https://github.com/cilium/cilium/blob/v1.20.6/Documentation/network/servicemesh/gateway-api/gateway-api.rst)（访问于 2026-12-19）
- [AWS Gateway API Controller](https://github.com/aws/aws-application-networking-k8s/tree/v2.4.0/docs)（访问于 2026-12-19）
- [Envoy Gateway](https://gateway.envoyproxy.io/)

- [Gateway API 1.7 版本管理](https://github.com/kubernetes-sigs/gateway-api/blob/v1.7.1/site/content/en/docs/concepts/versioning.md)（访问于 2026-12-19）
- [ReferenceGrant 和附加例外](https://github.com/kubernetes-sigs/gateway-api/blob/v1.7.1/site/content/en/reference/api-types/referencegrant.md)（访问于 2026-12-19）
- [Gateway API v1.7.0 发布说明](https://github.com/kubernetes-sigs/gateway-api/releases/tag/v1.7.0)（访问于 2026-12-19）
- [Gateway API v1.7.1 发布说明](https://github.com/kubernetes-sigs/gateway-api/releases/tag/v1.7.1)（访问于 2026-12-19）
- [Gateway API v1.7 一致性报告](https://github.com/kubernetes-sigs/gateway-api/tree/main/conformance/reports/v1.7)（访问于 2026-12-19）
- [Istio 1.32 公告](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/)（访问于 2026-12-19）
- [Istio 1.32.0 变更说明](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/change-notes/)（访问于 2026-12-19）
- [Istio 1.32.2 跳过的 Gateway API 功能](https://github.com/istio/istio/blob/1.32.2/pilot/pkg/config/kube/gateway/supported_features.go)（访问于 2026-12-19）
- [Envoy Gateway 兼容性](https://github.com/envoyproxy/gateway/blob/v1.10.1/site/content/en/news/releases/matrix.md)（访问于 2026-12-19）
- [NGINX Gateway Fabric 2.9 发布说明](https://github.com/nginx/nginx-gateway-fabric/blob/v2.9.2/CHANGELOG.md)（访问于 2026-12-19）
- [Contour 1.33.8 发布说明](https://github.com/projectcontour/contour/releases/tag/v1.33.8)（访问于 2026-12-19）
- [AWS Load Balancer Controller v3.8.0 发布说明](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.8.0)（访问于 2026-12-19）
- [AWS Load Balancer Controller v3.7.0 发布说明](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.7.0)（访问于 2026-12-19）
- [AWS Load Balancer Controller v3.7.1 发布说明](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.7.1)（访问于 2026-12-19）
- [LBC Gateway LoadBalancerConfiguration（v3.8.0）](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.8.0/docs/guide/gateway/loadbalancerconfig.md)（访问于 2026-12-19）
- [AWS Gateway API Controller v2.3.0 发布说明](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.3.0)（访问于 2026-12-19）
- [CloudFront 托管前缀列表](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/LocationsOfEdgeServers.html)（访问于 2026-12-19）
- [已归档的 kubernetes/ingress-nginx 仓库](https://github.com/kubernetes/ingress-nginx)（访问于 2026-12-19）
- [社区 ingress-nginx 退役说明](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)

- [旧版 ingress-nginx 重定向和重写行为](https://github.com/kubernetes/ingress-nginx/blob/main/docs/user-guide/nginx-configuration/annotations.md)
- [旧版 ingress-nginx 重定向代码配置](https://github.com/kubernetes/ingress-nginx/blob/main/docs/user-guide/nginx-configuration/configmap.md)
