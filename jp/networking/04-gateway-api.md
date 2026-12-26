# Kubernetes Gateway API

> **APIの基準**: Gateway API v1.7 Standard（最新パッチ v1.7.1）。コントローラーがサポートする正確なバンドルを選択してください。
> **最終更新日**: 2026年12月19日

## 概要

Gateway APIは、既存のIngress APIの制約を克服し、より表現力と拡張性に優れたネットワークルーティング機能を提供するために設計された、Kubernetesの次世代Ingress APIです。SIG-Networkが開発し、Istio、Cilium、Envoy Gatewayなど、さまざまな実装でサポートされています。

### Ingress APIの制約

| 問題 | 説明 |
|---------|-------------|
| **表現力の制限** | HTTPルーティング以外のTCP/UDP/gRPCのサポートが不十分 |
| **責任の混在** | RBAC/IngressClassでアクセスを制限できますが、リスナーとRouteに関する関心事の分離が明確ではありません |
| **アノテーションの乱用** | 実装固有の機能をアノテーションで扱うため、移植性が低下します |
| **拡張性の制限** | 新しいプロトコルや機能を追加するのが困難です |
| **Namespace間のルーティング** | Namespaceをまたぐルーティングが複雑です |

### Gateway APIの利点

![Gateway APIの4つの設計目標：表現力、責任の分離、移植性、拡張性。](../.gitbook/assets/en-networking-04-gateway-api-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-04-gateway-api-0.html)

表現力、責任の分離、移植性、拡張性は、それぞれ独立した設計目標です。実際にサポートされる機能はコントローラーと適合プロファイルによって異なります。各リソースを変更できるユーザーは、Kubernetes RBACとadmissionポリシーによって制御されます。

## リソースモデル

Gateway APIは階層型のリソースモデルを使用します。

![一般的な実装におけるGatewayClass、Gateway、RouteとバックエンドServiceの関係。正確なGatewayインフラストラクチャはコントローラーによって異なります。](../.gitbook/assets/en-networking-04-gateway-api-1.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-04-gateway-api-1.html)

この図は、リソース間の関係と一般的なGatewayのデプロイモデルを示しています。Gatewayが常に1つのクラウドロードバランサーに対応するわけではありません。IstioではプロキシのDeployment/Serviceをプロビジョニングできますが、VPC Latticeではサービスネットワークにマッピングされます。**参照先Namespace**の所有者は、ReferenceGrantを使ってNamespaceをまたぐバックエンド/Secretへのアクセスを許可します。

### 役割の分担

| 役割 | 管理するリソース | 責任 |
|------|------------------|----------------|
| **インフラストラクチャプロバイダー** | GatewayClass | 基本的なインフラストラクチャ構成を定義する |
| **クラスターオペレーター** | Gateway | GatewayインフラストラクチャとRouteのアタッチポリシーを管理する |
| **参照先Namespaceの所有者** | ReferenceGrant | 所有するバックエンド/Secretへの参照を許可する |
| **アプリケーション開発者** | HTTPRoute、GRPCRouteなど | アプリケーションのルーティングルールを定義する |

## GatewayClass

GatewayClassは、Gatewayの作成時に使用するコントローラーと構成を定義します。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: istio
spec:
  controllerName: istio.io/gateway-controller
  description: Istio Gateway Controller for production workloads
```

GatewayClassは、すでにインストールされているコントローラーを選択します。クラスを作成してもコントローラーはインストールされません。以下の定義はそれぞれ別の選択肢です。`Accepted`条件がtrueのクラスを使用し、例にあるクラス名はクラスターで受け入れられている名前に置き換えてください。

`parametersRef`のサポート状況と、そのgroup/kindは実装によって異なります。Istio 1.32（release-1.32のGateway APIドキュメントを再確認）では、GatewayごとのConfigMapはGatewayのNamespace内にある`Gateway.spec.infrastructure.parametersRef`で指定します。クラス全体のデフォルト値には、Istioのroot Namespace内にある`gateway.istio.io/defaults-for-class`ラベル付きConfigMapを使用します。以下のALB→Istioの例は、Gatewayごとの設定方法を示しています。

### 実装ごとのGatewayClass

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

Gatewayは、トラフィックを処理するインフラストラクチャとリスナーを記述します。プロキシのワークロード、管理対象ロードバランサー、サービスネットワークのいずれに対応するかは、コントローラーによって異なります。

### 基本的なGateway構成

以下は別々の構成シナリオであり、すべてのRouteをまとめて適用するものではありません。同じホスト/リスナー上でRouteが重複すると、優先順位が変わる場合があります。最初に、選択したコントローラーと互換性のあるCRDをインストールし、`gateway-system`を作成して、指定されたService、Ready状態のエンドポイント、TLS Secretを用意してください。証明書は、構成されたDNS名をカバーしている必要があります。プラットフォームに合わせて、データプレーンのService公開、DNS、ネットワーク制御を構成してください。GatewayClassや要求されたIPアドレスだけでは、外部アドレスは確保されません。

HTTP/gRPC/TCP/TLSの例ではIstio 1.32を使用します。UDPの例では別のEnvoy Gateway 1.10インスタンスを使用します。Istioは`UDP`リスナープロトコルを拒否するためです（1.32.2のソースを再確認済み）。Envoy Gateway 1.10はGateway API 1.6.1を基にビルドされており、Kubernetes 1.34～1.37を挙げています。Istio 1.32はGateway API 1.7.0を基にビルドされ、そのドキュメントではv1.7.0のCRDをインストールします。また、v1.7.1の`safe-upgrades` admissionポリシーは、より古いCRDバンドルを拒否します。Gateway APIのCRDはクラスター全体に適用されるため、両方のコントローラーを稼働させるクラスターには、両方のドキュメントが記載するバンドルが必要です。ここで確認したバージョンには共通のバンドルが記載されていないため、UDPの例は別のクラスターで実行してください。共用CRDのバージョン/チャネルを変更する前に、内容を確認してください。

基本例のNamespaceには`gateway-access: "true"`があります。これは**Namespaceラベル**であり、これを変更する権限はGatewayアクセスを管理する管理者が保持してください。`allowedRoutes`はアプリケーションクライアントを認証しません。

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

### 高度なGateway構成

以下は`multi-protocol-gateway`という名前の別のGatewayです。後述するgRPC、TLS、TCPのRouteは、それぞれ対応するリスナー名にアタッチされます。データベースとその他のTCPの例には個別のリスナーがあるため、どちらも同じL4リスナーを奪い合うことなく使用できます。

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

### TLSモード

Terminateでは、GatewayでダウンストリームTLS接続を終了します。バックエンドへの接続は別途構成し、サポートされているBackendTLSPolicyなどを介してHTTPまたはTLSを使用できます。Passthroughでは`mode: Passthrough`を指定した`TLS`リスナーを使用し、バックエンドでTLSを終了します。`HTTPS`リスナーは、`mode`を変更するだけではPassthroughに切り替えられません。

| モード | 説明 | ユースケース |
|------|-------------|----------|
| **Terminate** | GatewayでTLSを終了 | 標準的なHTTPS |
| **Passthrough** | TLSをバックエンドに転送 | エンドツーエンド暗号化 |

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

HTTPRouteは、HTTP/HTTPSトラフィックのルーティングルールを定義します。

### 基本的なHTTPRoute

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

### 高度なマッチングルール

1つの`matches`項目内のフィールドはAND条件で評価され、複数の項目はOR条件で評価されます。PathPrefixは任意の文字列プレフィックスではなく、パス要素に対してマッチします。RegularExpressionのサポート状況と構文は実装によって異なります。以下のデモ用テナントヘッダーは、どのクライアントでも指定できるルーティングセレクターであり、管理アプリケーションの認証には使えません。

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

### フィルター

ヘッダー変更フィルターは、指定したリテラル値を設定します。`X-Example-Source: gateway-demo`は静的な目印であり、一意なリクエストIDを生成するものではありません。IDにはプロキシ/アプリケーションのトレース機能を使用してください。ミラーリングの例では独自の`/mirror`パスを使用するため、先行する`/api`ルールに遮られません。GETリクエストをシャドウバックエンドにコピーし、そのバックエンドからの応答は無視します。副作用を分離し、シャドウサービスにコピーされるデータ/認証情報を確認してください。公開キャッシュヘッダーは、実際に公開キャッシュしても安全なコンテンツに限って使用してください。

フィルターを使うと、リクエスト/レスポンスを変更できます。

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

### トラフィック分割（重み）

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

### タイムアウトと再試行

Gateway API v1.7.0以降、Standardスキーマには`timeouts`と`HTTPRoute.rules.retry`の両方が含まれます。v1.6 Standardスキーマに含まれていたのは`timeouts`のみです。RetryのサポートレベルはExtendedです。`attempts`のデフォルト値は`1`、最小値は`0`で、明示的に`0`を指定すると、そのルールでは再試行が無効になります。`codes`には400～599を指定でき、実装は500、502、503、504をサポートする必要があります。`backoff`は実装固有の基本間隔です。`timeouts.request`を設定した場合、初回リクエストとすべての再試行は、その範囲内に収まる必要があります。このフィールドに依存する前に、コントローラーの適合性レポートで`HTTPRouteRetryCodes`または`HTTPRouteRetryConnectionError`がサポート機能として記載され、関連テストが`skippedTests`に記載されていないことを確認してください。以下の例ではGETリクエストにのみ予算を設定しています。`backendRequest`は、0以外の合計`request`予算を超えてはなりません。

再試行フィールドを省略しても、クライアント、Gateway、メッシュプロキシ、SDKが決して再試行しないことの証明にはなりません。特に冪等でない書き込みについては、該当する各レイヤーを構成し、動作を確認してください。v1.7仕様では、安全に実行できる場合に限り、実装は接続エラー時に再試行すべきとされています。実装のドキュメントにある制御方法と、アプリケーションの冪等性に関する動作を使用してください。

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

バックエンドは、期待されるgRPC/HTTP2トランスポートと適切なTLS構成に対応している必要があります。ポート番号だけでは、その動作は構成されません。

gRPCトラフィックのルーティングルールを定義します。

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

TCPトラフィックのルーティングを定義します。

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

TLSパススルーのトラフィックルーティングを定義します。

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

このシナリオには、`envoy-gateway`クラスが受け入れられた状態でインストール済みのEnvoy Gatewayコントローラー、そのコントローラーと互換性のあるGateway APIバンドル、および`dns-service` UDPバックエンドが必要です。UDPポート5300を公開し、バックエンドポート53へルーティングします。EnvoyのUDPプロキシは透過型ではないため、バックエンドからはGatewayの送信元IP/ポートが見えます。プラットフォームのロードバランサー/Serviceが、このUDP公開に対応していることを確認してください。

UDPトラフィックのルーティングを定義します。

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

ReferenceGrantは、**参照先のServiceまたはSecretを含むNamespace**で、そのNamespaceの所有者が作成します。`from`では参照元のgroup/kind/namespaceを選択し、`to.name`では参照先の名前を限定できます。Grantは追加で適用され、参照を許可するものであり、アプリケーションの呼び出し元を許可するものではありません。

NamespaceをまたぐRoute→Gatewayのアタッチには、ReferenceGrantではなく、`parentRefs`とGatewayリスナーの`allowedRoutes`によるハンドシェイクを使用します。以下に示すように、バックエンドと証明書への参照にはReferenceGrantを使用します。指定された`shared-api` Serviceと`shared-tls` Secretは、すでに存在している必要があります。Grantを作成しても、これらは作成されません。

ReferenceGrantは、Namespaceをまたぐ参照を許可します。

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

## 実装の比較

### 主な実装

| 実装 | コントローラー | 機能 |
|----------------|------------|----------|
| **Istio** | istio.io/gateway-controller | Service Meshとの統合、高度なトラフィック管理 |
| **Cilium** | io.cilium/gateway-controller | L7処理にEnvoyを使用するCiliumネットワーキング |
| **Envoy Gateway** | gateway.envoyproxy.io/gatewayclass-controller | Envoyベース、標準準拠 |
| **AWS Gateway API Controller** | application-networking.k8s.aws/gateway-api-controller | VPC Latticeとの統合 |
| **Contour** | projectcontour.io/gateway-controller | Envoyベース、シンプルな構成 |
| **NGINX Gateway Fabric** | gateway.nginx.org/nginx-gateway-controller | NGINXベース |
| **Traefik** | traefik.io/gateway-controller | 動的な構成 |

### バージョン別の実装メモ

APIのリリースチャネル、機能のCore/Extended/実装固有のサポートレベル、コントローラーの適合プロファイルは、それぞれ別の概念です。CRDがフィールドを受け付けても、コントローラーがそれを実装しているとは限りません。該当する場合は`Accepted`、`ResolvedRefs`、`Programmed`など、公開済みの適合性結果とリソース条件を確認してください。

| 確認した実装 | 検証済みの範囲と主な制約 |
|---|---|
| Istio **1.32.2** | Gateway API **1.7.0**を基にビルド。1.32はKubernetes **1.33～1.37**でサポートされています。HTTP/gRPCとv1 TCP/TLS Routeに対応。IstioのソースにはUDPRouteをサポートしないと記載されており、v1.7のリスナーフィルター、アドレス到達可能性、ClusterTrustBundle機能もスキップします。v1.7の適合性レポート（1.32.1、Experimentalチャネル）には`HTTPRouteRetryCodes`と`ListenerSet`が記載されています。1.32.0ではExperimentalの`XBackend`サポートが追加されました。Envoyデータプレーンを構成できますが、すべてのGateway API拡張機能がサポートされる保証はありません |
| Cilium **1.20.6** | Gateway API **1.6.3**。TCPRoute/UDPRouteを含みます。CiliumネットワーキングとEnvoyによるL7処理を組み合わせます |
| Envoy Gateway **1.10.1** | Gateway API **1.6.1**。v1.10で公開されているKubernetes対応バージョンは**1.34～1.37**です。ドキュメントに記載されたトランスポート動作で、UDPルーティングとTLSパススルーをサポートします |
| AWS Load Balancer Controller **3.8.0** | Gateway API CRD **1.6.0**を基にビルド（v3.6.0以降変更なし）。ALBはHTTP/gRPCを、NLBはL4 Routeを処理します。各NLBリスナーでアタッチできるL4 Routeは、最も古いものだけです。コントローラーはTLSRouteにも同じルールを適用するため、リスナーごとにRouteを1つだけ使用してください |
| AWS Gateway API Controller **2.4.0** | VPC Latticeとの統合。Gateway API **1.5** CRDバンドルをサポートします。HTTPRoute、GRPCRoute、TLSRouteをサポートし、v2.3.0以降、Namespaceをまたぐ`backendRefs`にはReferenceGrantが必要です。TCPリソースへのアクセスは独立したLatticeリソース構成モデルであり、一般的なTCPRoute/UDPRouteのサポートではありません |
| Contour **1.33.8** | Gateway API **1.3.0**とともにビルドされ、Kubernetes **1.35～1.37**でリリーステストされています。HTTP/gRPC/TCP/TLS Routeに関するドキュメントがあります。新しいバンドルをそのまま適用するのではなく、対応するチャネル/プロビジョニング設定を使用してください |
| NGINX Gateway Fabric **2.9.2** | Gateway API **1.7.0**（2.9.0以降）、公開されているKubernetesの最小バージョンは**1.32**。v1 TCPRoute/UDPRouteをサポート（2.7.0で追加）。v1.7の適合性レポート（2.9.0、Experimentalチャネル）にはUDPプロファイルが含まれます。保守終了したcommunity ingress-nginxとは別の製品です |

これらのメモは、バージョンを特定しない単純な対応/非対応の機能表に代わるものです。個々のフィルター、TLSポリシー、拡張機能、サポート対象バージョン、運用要件については、各実装のドキュメントを参照してください。Contour 1.33.8のAPI依存関係は同リリースの`go.mod`に、Kubernetesの範囲はリリースノートに基づいています。適合性レポートが保証するのは、レポートで指定された実装バージョンとチャネルです。後続のパッチが自動的に認定されるわけではありません。

## AWS Load Balancer ControllerのGateway APIサポート

Gateway APIは、**2026-01-23のLBC v3.0.0**でGAになりました。既存のIngressおよびService APIも引き続きサポートされるため、Gatewayへの移行はコントローラーのアップグレードとは切り離して計画できます。現在のv3.8.0もGateway API CRD v1.6.0を基にビルドされており、Gatewayガイドではv1.6.0 Standardバンドルをインストールします。また、[LBCインストールガイド](./03-aws-lb-controller.md)に記載された、互換性のあるLBC Gateway CRDも必要です。EKS Auto Modeには独立したマネージド実装があります。セルフマネージドLBCの機能が、そのままAuto Modeにも当てはまるわけではありません。

保守終了となったコントローラーは、Kubernetesコミュニティの**ingress-nginx**プロジェクトです。2026年3月に保守が終了し、GitHubリポジトリは現在アーカイブ（読み取り専用）されています。これは、Kubernetes Ingress APIやF5の他のNGINX製品が廃止されたことを意味するものではありません。

v3.0のリリースノートにある`keepTLSSecret=false`の回避策は、cert-managerの所有権バグの影響を受ける**旧バージョンを使い続けるユーザー**向けでした。v3.0にアップグレードするユーザーにはこの修正が含まれており、追加作業は不要でした。過去の緩和策をすべてのアップグレードに適用するのではなく、現在のChartにおける証明書管理オプションに従ってください。

### 2026年12月の更新：LBC v3.7およびv3.8

- **CRDとIAM**：v3.7.0とv3.8.0はいずれもLBC CRDを更新するため、アップグレード時にAWS提供のCRD定義を適用してください。v3.7.0では`ec2:ValidateSecurityGroupQuotasForInterface`権限が追加され、v3.8.0ではNLB QUIC接続ID暗号化用の`elasticloadbalancing-nlb*` Secretを対象に、`secretsmanager:CreateSecret`権限が追加されました。
- **v3.7.0の既知の問題**：v3.7.0では、Gatewayコントローラーのデフォルトである`EnhancedDefaultBehavior`が有効な場合、ALBのmTLSリスナーの作成と更新に失敗します。v3.7.1以降を使用してください。
- **v3.7.0のNLB機能**：クライアント証明書IDフィルターによるNLB相互TLSと、送信元IPリスナールールによるデュアルスタックNLBルーティング用の新しいアノテーション。リリースノートでは、これらをGateway APIの機能として説明していません。
- **v3.8.0のマネージドセキュリティグループの変更**：v3.8.0より前は、`sourceRanges`を設定せずに`securityGroupPrefixes`を設定した`LoadBalancerConfiguration`を使うと、各リスナーポートで`0.0.0.0/0`と`::/0`も開放されていました。v3.8.0以降は、再調整時にこれらのルールが取り消されます。v3.8.0の`LoadBalancerConfiguration`ドキュメントによると、`sourceRanges`を設定するか、`securityGroupPrefixes`を空でない値にしない限り、マネージドセキュリティグループはすべてのインバウンドトラフィック（`0.0.0.0/0`、デュアルスタックロードバランサーでは`::/0`も）を許可します。空の`sourceRanges`リストも「設定済み」とみなされ、どのCIDRも許可しません。以前のバージョンで同じ制限を設定するには、`securityGroupPrefixes`と並べて`sourceRanges: []`を設定してください。すべてのGatewayで、`sourceRanges`にプライベートCIDRを指定するか、空ではない`securityGroupPrefixes`を設定してください。たとえば、CloudFrontのオリジン向けマネージドプレフィックスリスト`com.amazonaws.global.cloudfront.origin-facing`を使用できます。`0.0.0.0/0`は決して指定しないでください。このプレフィックスリストは、単一のルールとは異なる形でVPCセキュリティグループのクォータに算入されるため、事前にクォータを確認してください。
- **v3.8.0のQUIC CID暗号化**：`TargetGroupConfiguration`に`quicCidEncryption`と`quicCidEncryptionKeyDelivery`が追加されました。暗号化はターゲットグループ作成時に固定されるため、変更するとターゲットグループが置き換えられます。

### LBC v3.4.0の移行ツール

**2026-06-03**のリリースで、実際に利用できる`lbc-migrate` CLIとMigration Consoleが導入されました。対象は稼働中の**LBC Ingress**リソースであり、あらゆるIngress実装に対応する汎用コンバーターではありません。

- `lbc-migrate`はファイルを読み取ります。また、`--from-cluster`を指定すると、クラスターのリソース一覧を取得したり、リソースを読み出したりできます。サポートされるアノテーションを変換し、Gateway APIリソースを出力します。デフォルトの出力には、LBC Gatewayのdry-runアノテーションが含まれます。
- Migration Consoleは、コントローラーが生成するリソースプランを比較します。適切なプラン用アノテーション、機能構成、読み取りアクセスが必要です。プランはアクセス制限や機密情報のマスキングが必要になる可能性のある構成データとして扱ってください。
- レビュー済みのライブGatewayマニフェストを適用すると、既存のALBと並行して**新しいALBが作成されます**。それらを検証し、フロントエンドトラフィックは別途切り替えてください。1つのHTTPRoute内のバックエンド重みでは、このフロントエンド移行は実行できません。

選択したLBCリリースからビルドしたバイナリで、ファイルベースの変換を次のように開始できます。

```bash
lbc-migrate -f ingress.yaml --output-dir ./gateway-output/
```

コンバーターは、既存のDeployments/Servicesを生成せず、すべてのIngressアノテーションを再検証するわけでもありません。サポートされないアノテーション、Service/IngressClassParamsの上書き、NamespaceをまたぐIngressGroupのメンバーシップ、ルールの優先順位、TLS設定を確認してください。旧ALBに関連付けられている外部ターゲットグループは、新しいALBに同時に単純移行できません。互換性のある複製/切り替え方法を計画してください。

これらのツールは移行のワークフローを提供するものであり、ダウンタイムが発生しない保証ではありません。[バージョン別の移行ガイド](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.8.0/docs/guide/ingress2gateway/migrate_from_ingress.md)と[CLIリファレンス](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.8.0/docs/guide/ingress2gateway/lbc_migrate_reference.md)を参照してください。

## IngressからGateway APIへの移行

### 段階的な移行ガイド

#### ステップ1：既存のIngressを分析する

以下は、Istio Gateway APIへの手動設定変換を説明するために使用する、**過去のcommunity ingress-nginxの入力例**です。新しいingress-nginxのインストールを推奨するものでも、前述のLBC専用コンバーターへの入力例でもありません。設定名だけでなく、実際のリクエスト動作を維持してください。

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

#### ステップ2：GatewayとGatewayClassを作成する

新しいGatewayの名前は`migration-gateway`です。既存の`api-tls` Secretは`default`に残します。このNamespaceにReferenceGrantを作成し、GatewayのNamespaceが参照できるよう明示的に許可します。`api.example.com`に対して有効な証明書を用意してください。`default` Namespaceには組み込みの名前ラベルがあるため、これをRouteアタッチメントのセレクターに使用します。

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

#### ステップ3：HTTPRouteを作成する

リダイレクト用RouteはHTTPリスナーにのみアタッチします。HTTPS Routeはアプリケーションのリクエストを転送します。旧`rewrite-target: /`の例では、マッチしたリクエストパス全体を`/`に置き換えるため、変換後の例では**ReplaceFullPath**を使用します。ReplacePrefixMatchではサフィックスが保持され（`/api/v1/users` → `/users`）、動作が変わります。切り替え前に、ルートパス、サブパス、クエリ文字列、リダイレクトを旧アプリケーションと比較してテストしてください。

以下のリダイレクトは、ingress-nginxのデフォルトである**308**（リクエストメソッド/ボディを維持）を想定しています。`http-redirect-code`が上書きされていないか確認してください。また、rewriteアノテーションは、そのホストに対して大文字小文字を区別しない正規表現ロケーションも有効にしますが、Gateway APIのPathPrefixは大文字小文字を区別し、パス要素とマッチします。そのため、`/API/V1`や`/api/v10`の動作が異なる場合があります。この例は、より厳格なPathPrefixポリシーを示すものであり、マッチング動作の完全な同等性を示すものではありません。クライアントが旧動作に依存する場合は、切り替える前に、サポートされる正規表現マッチまたは別の明示的な互換ルールを設計し、テストしてください。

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

#### ステップ4：フロントエンドのトラフィックを切り替える

クライアントを移行する前に、新しいGatewayのアドレス、証明書、HTTPリダイレクト、Routeのマッチング、バックエンドの動作、可観測性を検証してください。レビュー済みのDNS/ロードバランサールーティングなど、フロントエンドに適した方法を使ってトラフィックを切り替え、その後、障害とレイテンシーを監視してください。DNSキャッシュ、持続的接続、セッションも考慮します。旧フロントエンドにトラフィックを戻すための、テスト済みの手段を維持してください。

HTTPRouteのバックエンド重みは、**選択済みのGateway内**のトラフィックを制御します。その動作については、専用のトラフィック分割のセクションで説明しています。フロントエンドの移行では、クライアントの移行が完了し、必要なドレイン/ロールバック確認が済むまで、旧Ingress/コントローラーを残してください。

### 移行チェックリスト

- [ ] 既存のIngressアノテーションを分析する
- [ ] 実装を選択し、GatewayClassを作成する
- [ ] Gatewayリソースを作成し、リスナーを構成する
- [ ] ルーティングルールをHTTPRouteに変換する
- [ ] アタッチメント用にallowedRoutesを、バックエンド/Secret参照用にReferenceGrantを構成する
- [ ] TLS証明書を移行する
- [ ] ロールバック手順をテストしたうえで、フロントエンドのトラフィックを検証して切り替える
- [ ] 監視とロギングを設定する
- [ ] 切り替えとドレイン/ロールバック確認が完了してから、旧Ingressリソースを削除する

## EKSのパターン

### AWS Gateway API Controller（VPC Lattice）

インストール済みのコントローラー、レビュー済みの`AWS_IAM`ポリシーを設定した`my-network`サービスネットワーク、呼び出し元の権限、および[ VPC Latticeガイド](./02-vpc-lattice.md)に記載された`service-stable:8080`バックエンドを使用します。Gateway名はネットワークを選択するものであり、ネットワークを作成するものではありません。このRouteは独立したLatticeサービスとドメインを持ちます。以下のIAMAuthPolicyがこのサービスを保護します。再調整中も、ネットワークレベルのポリシーを維持してください。割り当てられたRouteドメインを取得し、ガイドに記載された署名付きHTTPSクライアントを使用してください。`unused`証明書参照は、このコントローラーのドキュメントにあるAWS管理証明書の動作に基づくものであり、一般的なKubernetes Secretの読み込みではありません。ここでのバックエンドはRouteと同じNamespaceにあります。コントローラーv2.3.0以降、HTTPRoute、GRPCRoute、TLSRouteのNamespaceをまたぐ`backendRef`にはReferenceGrantが必要です。Grantがない場合、Routeは`ResolvedRefs=False`（`RefNotPermitted`）となり、そのバックエンドにはトラフィックが送信されません。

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

### ALB Controllerとの併用

このトポロジーでは、アプリケーションにIstioのGateway動作が必要な場合に、Istio Gatewayの手前にALBを配置します。ConfigMapでは、Istioのドキュメントに記載されたインフラストラクチャパラメーターを使って、生成されるServiceをClusterIPに設定します。ALB Ingressは、そのServiceと**同じNamespace**に作成し、生成された名前`internal-gateway-istio`を参照します。

アプリケーションのHTTPRouteは、ラベルを付けた`production` Namespaceにあり、同じNamespace内に既存の`api-service:80`を指定します。ACM ARNを置き換え、LBC/ネットワークの前提条件を構成してください。この例では、TLSはALBで終了し、Istioへの接続はHTTPです。実際のGatewayトラフィックとヘルスチェック用ポートを、セキュリティ制御で許可してください。15021上の`/healthz/ready`はGatewayのReady状態を確認するものであり、すべてのアプリケーションのヘルスを確認するものではありません。Routeの条件とアプリケーションの応答は別々に検証してください。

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

## APIチャネルと成熟度

### チャネルとAPIバージョンは別のもの

| Gateway API v1.7.1バンドル | 含まれるリソース/フィールド |
|---|---|
| Standard | GatewayClass、Gateway、HTTPRoute（v1.7.0以降の`retry`を含む）、GRPCRoute、TLSRoute、TCPRoute、UDPRoute、ReferenceGrant、BackendTLSPolicy、ListenerSet |
| Experimental | Standardの内容に加え、HTTPRouteのセッション永続化、Gatewayリスナーの`filters`とアドレスの`routability`などの試験的フィールド、およびXBackend、XBackendTrafficPolicy、XMesh、XTelemetryPolicy |

現在のStandardの例では、Routeの種類に`v1`を使用しています。v1.6.0とv1.7.1のStandardバンドルでは、旧バージョンのTLSRoute/TCPRoute/UDPRoute alpha APIは**提供されません**。Experimentalバンドルでは、非推奨となった一部のバージョンが引き続き提供されます。そのため、Experimentalでマニフェストが動作しても、Standardで動作する証明にはなりません。

ReferenceGrantは、「Standardは常にv1のみ」という考え方への反例です。v1.7.1のバンドルはv1.6.0と同様に`v1`と`v1beta1`の両方を提供し、ストレージバージョンには`v1beta1`を使用します。ここでのReferenceGrantの例では、提供中のbetaバージョンを引き続き使用します。

新しいExperimental Xリソースは`gateway.networking.x-k8s.io`を使用します。既存のリソースに追加されたExperimentalフィールドは、引き続き`gateway.networking.k8s.io`に含まれる場合があります。Experimentalチャネル全体が別のgroupに移動したわけではありません。互換性の保証はStandardとは異なり、admissionポリシーがチャネル/フィールドの境界を保護します。変更を強制するために共用CRDやadmissionポリシーを削除するのではなく、公開済みのアップグレード手順を確認してください。

### v1.6リリースの背景

Gateway API v1.6.0は**2026-06-29 UTC / 2026-06-30 KST**に公開されました。TCPRouteとUDPRouteはStandard `v1`に昇格しました。GRPCRouteとTLSRouteも現在のStandardバンドルに含まれています。カタログ上の最新バージョンを互換性と同一視せず、選択した実装がサポートするバンドル/チャネルを選んでください。

### 2026年12月の更新：Gateway API v1.7

Gateway API v1.7.0は**2026-10-29 UTC**、v1.7.1は**2026-12-18 UTC**に公開されました。v1.7.1ではBackendTLSPolicy適合性テストの誤記が修正され、ExternalAuthのセキュリティ修正がリリースブランチにバックポートされました。リリースノートでは、これらの修正について詳細には説明されていません。

- **v1.7.0でStandardに移行した機能**：`HTTPRouteRetryCodes`および`HTTPRouteRetryConnectionError`機能を伴うHTTPRouteの再試行設定（`codes`、`attempts`、実装固有の`backoff`）、HTTPRouteとGRPCRouteにおけるルール名の一意性検証、BackendTLSPolicyのSANとTLSオプション、`TLSRouteMixedMode`機能。
- **新しいExperimentalのフィールドとAPI**：Gatewayアドレスごとの`routability`、GatewayとListenerSetのリスナーに対するルーティング前の`filters`、BackendTLSPolicyの`caCertificateRefs`によるClusterTrustBundle参照とフロントエンドTLS検証、分散トレーシング用の`XTelemetryPolicy`。セッション永続化は現在`XBackend`で設定し、Route内設定とBackendTrafficPolicyのアタッチ箇所は非推奨になりました。
- **Experimentalにおける破壊的変更**：SessionPersistenceの`sessionName`は`cookie.name`または`header.name`に移動し、cookieのパスのデフォルト値は`/`になりました。`XBackend`の`spec.port.port`は`spec.port.number`に変更されました。Standardチャネルには影響しません。
- **適合性機能**：`HTTPRouteRetry`と`HTTPRouteRetryBackendTimeout`が削除され、`HTTPRouteRetryCodes`が追加されました。
- **ダウングレード防止策**：v1.7.1バンドルの`safe-upgrades.gateway.networking.k8s.io` ValidatingAdmissionPolicyは、バンドルバージョンがv1.7.0より古いCRDを拒否します。クラスター内のコントローラーより先に共用CRDをアップグレードしないでください。たとえば、LBC v3.8.0では引き続きv1.6.0バンドルが記載されています。
- **2026-12-19時点の実装への採用状況**：Istio 1.32とNGINX Gateway Fabric 2.9はv1.7.0を基にビルドされています。Envoy Gateway 1.10（v1.6.1）、Cilium 1.20.6（v1.6.3）、LBC v3.8.0（v1.6.0）、AWS Gateway API Controller 2.4.0（v1.5バンドル）、Contour 1.33.8（v1.3.0）は、まだ移行していません。

## Ingress APIとの比較

| 項目 | Ingress | Gateway API |
|---|---|---|
| リソースモデル | IngressとIngressClass。リスナー/ルーティングに関する関心事は大部分が一体化 | GatewayClass、Gateway、個別のRouteの種類 |
| 認可 | Kubernetes RBAC/admissionで所有者を制限可能 | RBAC/admissionに加え、明示的なアタッチメントと参照のハンドシェイク |
| HTTPルーティング | 標準HTTPルーティング | 標準HTTPRouteフィールド。個々の機能にはサポートレベルが設定される |
| TCP/UDP/gRPC | Ingress API以外の、コントローラー固有の拡張機能 | 専用のAPI型。実際のサポート状況はコントローラー/バージョンによって異なる |
| TLSパススルー / トラフィック分割 / 書き換え | コントローラー固有の構成 | 関連するRoute/フィールドとフィルター、および実装側のサポート要件 |
| Namespaceをまたぐ参照 | 実装によって動作が異なる | バックエンド/SecretにはReferenceGrant、GatewayアタッチメントにはallowedRoutes |
| 移植性 | アノテーションの意味の違いによって低下 | 標準フィールドと適合性によって向上。ただし拡張機能には依然として差異がある |

## ベストプラクティス

### 1. 役割の分担に従う

```yaml
# Infrastructure team: Manage GatewayClass
# Platform team: Manage Gateway
# App team: Manage HTTPRoute
```

### 2. ReferenceGrantは最小権限にする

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

### 3. Gatewayを分ける

```yaml
# Separate Gateway by environment
# production-gateway, staging-gateway

# Separate Gateway by protocol
# http-gateway, grpc-gateway
```

### 4. 監視を構成する

```yaml
# Prometheus metrics collection (varies by implementation)
# - Request count, latency, error rate
# - Backend status
# - TLS certificate expiry
```

---

## 参考資料

- [Gateway API公式ドキュメント](https://gateway-api.sigs.k8s.io/)
- [Gateway API GitHub](https://github.com/kubernetes-sigs/gateway-api)
- [Istio Gateway APIサポート](https://istio.io/latest/docs/tasks/traffic-management/ingress/gateway-api/)
- [Cilium Gateway API](https://github.com/cilium/cilium/blob/v1.20.6/Documentation/network/servicemesh/gateway-api/gateway-api.rst)（2026-12-19閲覧）
- [AWS Gateway API Controller](https://github.com/aws/aws-application-networking-k8s/tree/v2.4.0/docs)（2026-12-19閲覧）
- [Envoy Gateway](https://gateway.envoyproxy.io/)

- [Gateway API 1.7のバージョニング](https://github.com/kubernetes-sigs/gateway-api/blob/v1.7.1/site/content/en/docs/concepts/versioning.md)（2026-12-19閲覧）
- [ReferenceGrantとアタッチメントの例外](https://github.com/kubernetes-sigs/gateway-api/blob/v1.7.1/site/content/en/reference/api-types/referencegrant.md)（2026-12-19閲覧）
- [Gateway API v1.7.0リリースノート](https://github.com/kubernetes-sigs/gateway-api/releases/tag/v1.7.0)（2026-12-19閲覧）
- [Gateway API v1.7.1リリースノート](https://github.com/kubernetes-sigs/gateway-api/releases/tag/v1.7.1)（2026-12-19閲覧）
- [Gateway API v1.7適合性レポート](https://github.com/kubernetes-sigs/gateway-api/tree/main/conformance/reports/v1.7)（2026-12-19閲覧）
- [Istio 1.32の告知](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/)（2026-12-19閲覧）
- [Istio 1.32.0の変更ノート](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/change-notes/)（2026-12-19閲覧）
- [Istio 1.32.2でスキップされるGateway API機能](https://github.com/istio/istio/blob/1.32.2/pilot/pkg/config/kube/gateway/supported_features.go)（2026-12-19閲覧）
- [Envoy Gatewayの互換性](https://github.com/envoyproxy/gateway/blob/v1.10.1/site/content/en/news/releases/matrix.md)（2026-12-19閲覧）
- [NGINX Gateway Fabric 2.9のリリース](https://github.com/nginx/nginx-gateway-fabric/blob/v2.9.2/CHANGELOG.md)（2026-12-19閲覧）
- [Contour 1.33.8のリリース](https://github.com/projectcontour/contour/releases/tag/v1.33.8)（2026-12-19閲覧）
- [AWS Load Balancer Controller v3.8.0のリリース](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.8.0)（2026-12-19閲覧）
- [AWS Load Balancer Controller v3.7.0のリリース](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.7.0)（2026-12-19閲覧）
- [AWS Load Balancer Controller v3.7.1のリリース](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.7.1)（2026-12-19閲覧）
- [LBC Gateway LoadBalancerConfiguration（v3.8.0）](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.8.0/docs/guide/gateway/loadbalancerconfig.md)（2026-12-19閲覧）
- [AWS Gateway API Controller v2.3.0のリリース](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.3.0)（2026-12-19閲覧）
- [CloudFrontマネージドプレフィックスリスト](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/LocationsOfEdgeServers.html)（2026-12-19閲覧）
- [アーカイブされたkubernetes/ingress-nginxリポジトリ](https://github.com/kubernetes/ingress-nginx)（2026-12-19閲覧）
- [community ingress-nginxの保守終了](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)

- [従来のingress-nginxにおけるリダイレクトと書き換えの動作](https://github.com/kubernetes/ingress-nginx/blob/main/docs/user-guide/nginx-configuration/annotations.md)
- [従来のingress-nginxにおけるリダイレクトコードの構成](https://github.com/kubernetes/ingress-nginx/blob/main/docs/user-guide/nginx-configuration/configmap.md)
