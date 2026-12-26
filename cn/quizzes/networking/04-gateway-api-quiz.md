# Gateway API 测验

基于 v1.7 API 基线以及指南中针对具体实现的前提条件。每个代码示例都是一个独立场景。

## 1. 以下哪项不是 Gateway API 的设计目标？

- A. 更明确地划分基础设施/运维方/应用方的资源所有权
- B. 为多种流量协议提供 API 类型
- C. 提供具有明确定义的功能支持级别的标准字段
- D. 将所有网络功能合并到一个对象中

<details>
<summary>显示答案</summary>

D. GatewayClass、Gateway 和 Route 资源分别承担不同职责。控制器仍需实现相关的 API 版本、配置方案和功能，而 RBAC/准入控制负责执行所有权规则。标准字段提高了可移植性，但不会消除针对具体实现的扩展。

</details>

## 2. 在按角色划分的模型中，通常由谁管理 GatewayClass？

- A. 每位应用开发者各自管理
- B. 只有后端 Service 的所有者管理
- C. 基础设施提供方或平台/网络团队管理
- D. 未经身份验证的应用客户端管理

<details>
<summary>显示答案</summary>

C. GatewayClass 用于选择已安装的控制器以及其支持的、针对具体实现的参数。平台运维人员管理 Gateway 和附加策略；开发者管理 Route。被引用命名空间的所有者管理其 ReferenceGrant。这些是运维角色，不会自动转化为 Kubernetes 权限。

</details>

## 3. TLS 终止与透传有什么区别？

- A. 终止会原样传递加密字节
- B. 终止会在网关处结束下游 TLS；透传则由后端终止 TLS
- C. 两者都要求使用可互换模式的 HTTPS listener
- D. 终止总会强制后端使用明文

<details>
<summary>显示答案</summary>

B. HTTPS 终止和 TLS 透传使用不同的 listener 配置。终止后是否对后端加密是另一项决策，可通过受支持的 BackendTLSPolicy 或实现配置来完成。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: quiz-tls
  namespace: gateway-system
spec:
  gatewayClassName: istio
  listeners:
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
      - name: tls-cert
  - name: tls-passthrough
    protocol: TLS
    port: 8443
    tls:
      mode: Passthrough
```

被引用的 TLS Secret 以及适当的 Route/后端都必须存在。不能仅通过更改模式，就在 HTTPS listener 上启用透传。

</details>

## 4. HTTPRoute 如何表示加权后端流量分配？

- A. 使用 trafficSplit 字段
- B. 在多个 backendRefs 上设置 weight
- C. 必须使用 canary 注解
- D. 使用另一个 API 提供的 TrafficSplit CRD

<details>
<summary>显示答案</summary>

B. 配合指南中的 Gateway/Namespace 设置以及已有的后端 Service：

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: quiz-split
  namespace: production
spec:
  parentRefs:
  - name: production-gateway
    namespace: gateway-system
    sectionName: https
  hostnames:
  - api.example.com
  rules:
  - backendRefs:
    - name: app-stable
      port: 80
      weight: 90
    - name: app-canary
      port: 80
      weight: 10
```

权重表示相对流量分配比例，总和不必为 100。少量样本的实际分配不必完全吻合。权重用于在此 Gateway 后选择后端；它们不会在旧 Ingress 前端和新 Gateway 前端之间切换客户端流量。

</details>

## 5. 跨命名空间后端的 ReferenceGrant 应创建在哪里？

- A. 始终创建在 Route 所在的命名空间
- B. 创建在被引用后端所在的命名空间，由该后端的所有者创建
- C. 只能创建在 kube-system 中
- D. 创建在客户端的工作站上

<details>
<summary>显示答案</summary>

B. 由接收方授权引用。例如：

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-shared-api
  namespace: backend-services
spec:
  from:
  - group: gateway.networking.k8s.io
    kind: HTTPRoute
    namespace: production
  to:
  - group: ''
    kind: Service
    name: shared-api
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: shared-api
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
        type: PathPrefix
        value: /shared
    backendRefs:
    - name: shared-api
      namespace: backend-services
      port: 80
```

backend-services 中必须存在 shared-api Service。to.name 将授权范围限制为该 Service。Route→Gateway 的附加则使用 parentRefs 和 allowedRoutes；该附加无需 ReferenceGrant。授权不会对应用用户进行身份验证。

</details>

## 6. 以下哪项资源不属于 Gateway API v1.7 Standard bundle？

- A. GatewayClass
- B. GRPCRoute
- C. TCPRoute
- D. Istio VirtualService

<details>
<summary>显示答案</summary>

D. VirtualService 是 Istio API。v1.7 Standard bundle 包含 HTTPRoute、GRPCRoute、TCPRoute、TLSRoute 和 UDPRoute 等资源。认为 TCPRoute 属于 Experimental 的旧答案已不再正确。Channel 和 API 版本并不相同：ReferenceGrant v1beta1 仍与 v1 一同在 Standard 中提供，而 Experimental bundle 中的 v1 资源也可能包含实验性字段。

</details>

## 7. 哪个过滤器会重写上游请求，而不会向客户端返回重定向？

- A. RequestHeaderModifier
- B. ResponseHeaderModifier
- C. URLRewrite
- D. RequestMirror

<details>
<summary>显示答案</summary>

C. URLRewrite 会更改上游路径/Host；目标由 backendRefs 选择。RequestRedirect 则会向客户端返回 3xx 响应。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: quiz-rewrite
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
```

这里，/old-api/users 会变成 /new-api/users。ReplaceFullPath 则会替换整个路径。在转换旧版重写规则时，这两种行为并不相同。

</details>

## 8. 以下哪个组件不会协调 Gateway API 资源？

- A. Istio 的 Gateway 控制器
- B. Cilium 的 Gateway 控制器
- C. kube-proxy
- D. Envoy Gateway

<details>
<summary>显示答案</summary>

C. kube-proxy 负责 Service 转发，也可能参与后端网络路径，但它不会协调 GatewayClass/Gateway/Route 资源。仅安装 Gateway API CRD 并不会安装上述任何控制器。

</details>

## 9. 哪种 Gateway API 构造可表示从旧版 Ingress 配置迁移而来的 HTTP 路径重写？

- A. Gateway 对象名称
- B. HTTPRoute 的 URLRewrite 过滤器
- C. 任意命名空间中的 ReferenceGrant
- D. 仅使用 Namespace 标签

<details>
<summary>显示答案</summary>

B. 选择 ReplaceFullPath 或 ReplacePrefixMatch 之前，请先确认旧重写规则的语义。指南中的固定 rewrite-target: / 要求替换整个路径，而不是保留后缀。其他 Ingress 注解可能映射到 Gateway 设置或控制器策略 CRD，也有一些没有受支持的等效配置。HTTP 到 HTTPS 的重定向必须绑定到 HTTP listener。

</details>

## 10. Gateway 如何限制哪些命名空间可以附加 Route？

- A. from: All 会将附加限制在一个命名空间内
- B. from: Same 允许同一命名空间附加
- C. from: Selector 根据 Namespace 标签进行选择
- D. B 和 C 都有效，但适用范围不同

<details>
<summary>显示答案</summary>

D. from 只能选择一个值。使用 selector 时：

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: quiz-namespace-selector
  namespace: gateway-system
spec:
  gatewayClassName: istio
  listeners:
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
      - name: tls-cert
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
```

标签属于 Namespace，而不是 Route 或 Pod。应控制谁有权更改 Namespace 标签。allowedRoutes 限制的是附加行为；它不会授予跨命名空间后端访问权限，也不会授权应用请求。

</details>

## 11. 哪种 GRPCRoute 匹配规则可选择服务中的特定方法？

- A. path.service 和 path.method
- B. method.service 和 method.method
- C. grpc.service 和 grpc.method
- D. rpc.service 和 rpc.method

<details>
<summary>显示答案</summary>

B. 对于指南中的 gRPC listener：

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GRPCRoute
metadata:
  name: quiz-grpc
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
        method: GetUser
    backendRefs:
    - name: user-service
      port: 50051
```

默认的 Exact 匹配模式区分大小写。后端必须提供预期的 gRPC 传输，并具备适当的 TLS 配置；仅凭端口号无法证明这一点。仅指定服务的 method 匹配会涵盖该服务的所有方法。

</details>

## 12. 以下哪项关于 Ingress 的比较不正确？

- A. Gateway API 更明确地分离 listener 和 Route 的所有权
- B. Gateway API 定义了专用的 TCP/UDP/gRPC 路由类型
- C. 标准路由字段有实现支持要求
- D. Gateway API 的资源类型少于 Ingress

<details>
<summary>显示答案</summary>

D. Gateway API 引入了多种资源类型。Ingress 也有 IngressClass，并且可以使用 RBAC/准入控制；声称 Ingress 完全没有授权或所有权控制并不准确。Gateway API 更明确地规定了多项职责和跨命名空间握手。不要假设所有 API 字段在任何地方的行为都完全相同，应检查控制器/版本的支持情况。

</details>

## 13. 使用 Gateway API v1.7 Standard CRD 时，在 HTTPRoute 规则中设置 `retry.attempts: 0` 表示什么？

- A. API 服务器会拒绝该值，因为最小值是 1
- B. 禁用该规则的重试
- C. 网关会持续重试，直到 `timeouts.request` 超时，然后返回错误
- D. 只有安装 Experimental bundle 后才会接受该字段

<details>
<summary>显示答案</summary>

B. 从 v1.7.0 起，HTTPRoute 的 `retry` 属于 Standard channel，支持级别为 Extended。`attempts` 的默认值为 1，其最小值从 1 下调至 0，并且显式设置为 0 必须禁用重试。旧的 Experimental v1.6 字段最小值为 1。CRD 接受该字段并不能证明控制器实现了它：请检查控制器的符合性报告，确认其将 `HTTPRouteRetryCodes` 或 `HTTPRouteRetryConnectionError` 列为受支持功能。

</details>

[返回指南](../../networking/04-gateway-api.md)
