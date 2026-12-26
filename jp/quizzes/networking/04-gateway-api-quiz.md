# Gateway API クイズ

v1.7 API のベースラインと、このガイドに記載されている実装固有の前提条件に基づいています。各コード例はそれぞれ独立したシナリオです。

## 1. Gateway API の設計目標ではないものはどれですか？

- A. インフラストラクチャ、オペレーター、アプリケーション間のリソース所有権をより明確にする
- B. 複数のトラフィックプロトコルに対応する API 型
- C. サポートレベルが定義された標準フィールド
- D. あらゆるネットワーク機能を1つのオブジェクトにまとめる

<details>
<summary>回答を表示</summary>

D. GatewayClass、Gateway、Route リソースは、それぞれの責任を分離します。コントローラーは引き続き、該当する API バージョン、プロファイル、機能を実装する必要があり、RBAC／アドミッションによって所有権が適用されます。標準フィールドは移植性を高めますが、実装固有の拡張をなくすものではありません。

</details>

## 2. 役割ベースのモデルでは、通常、誰が GatewayClass を管理しますか？

- A. 各アプリケーション開発者が個別に管理する
- B. バックエンド Service の所有者だけが管理する
- C. インフラストラクチャプロバイダー、またはプラットフォーム／ネットワークチームが管理する
- D. 認証されていないアプリケーションクライアントが管理する

<details>
<summary>回答を表示</summary>

C. GatewayClass は、インストール済みのコントローラーと、サポートされる実装固有のパラメーターを選択します。プラットフォーム運用者は Gateway とアタッチメントポリシーを管理し、開発者は Route を管理します。参照先の Namespace の所有者は、その ReferenceGrant を管理します。これらは運用上の役割であり、Kubernetes の権限が自動的に付与されるわけではありません。

</details>

## 3. TLS の終端とパススルーの違いは何ですか？

- A. Terminate は暗号化されたバイト列を変更せずに通過させる
- B. Terminate は Gateway で下流側の TLS を終端し、Passthrough はバックエンドに終端させる
- C. どちらも、モードを切り替えられる HTTPS リスナーが必要である
- D. 終端すると、バックエンドへの通信は必ず平文になる

<details>
<summary>回答を表示</summary>

B. HTTPS の終端と TLS パススルーでは、異なるリスナー設定を使用します。終端後にバックエンドへの通信を暗号化するかどうかは別の判断であり、サポートされている BackendTLSPolicy または実装の設定を使用します。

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

参照先の TLS Secret と、適切な Routes／バックエンドが存在している必要があります。HTTPS リスナーでは、モードを変更するだけでパススルーを有効にすることはできません。

</details>

## 4. HTTPRoute で重み付きバックエンドの振り分けを表すにはどうしますか？

- A. `trafficSplit` フィールドを使う
- B. 複数の `backendRefs` に `weight` を設定する
- C. 必須の canary アノテーションを使う
- D. 別の API にある TrafficSplit CRD を使う

<details>
<summary>回答を表示</summary>

B. ガイドに記載されている Gateway／Namespace の設定と、既存のバックエンド Services を使う場合は、次のようになります。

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

重みは相対的な振り分け比率を表し、合計が100である必要はありません。サンプル数が少ない場合、実際の比率が正確に一致しないことがあります。重みで選択されるのは、この Gateway の背後にあるバックエンドです。古い Ingress のフロントエンドと新しい Gateway のフロントエンドの間で、クライアントを切り替えるものではありません。

</details>

## 5. Namespace をまたぐバックエンドへの ReferenceGrant は、どこに作成しますか？

- A. 常に Route の Namespace に作成する
- B. 参照先バックエンドの Namespace に、その所有者が作成する
- C. kube-system にだけ作成する
- D. クライアントのワークステーションに作成する

<details>
<summary>回答を表示</summary>

B. 参照を許可するのは、参照先の側です。たとえば、次のようになります。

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

shared-api Service は backend-services に存在している必要があります。to.name によって、この Service のみに許可を限定しています。Route から Gateway へのアタッチメントには parentRefs と allowedRoutes を使用します。そのアタッチメントに ReferenceGrant は必要ありません。ReferenceGrant は、アプリケーションユーザーを認証するものではありません。

</details>

## 6. Gateway API v1.7 の Standard バンドルに含まれないリソースはどれですか？

- A. GatewayClass
- B. GRPCRoute
- C. TCPRoute
- D. Istio VirtualService

<details>
<summary>回答を表示</summary>

D. VirtualService は Istio の API です。v1.7 の Standard バンドルには、HTTPRoute、GRPCRoute、TCPRoute、TLSRoute、UDPRoute などのリソースが含まれます。TCPRoute が Experimental だとする古い回答は、現在では正しくありません。チャネルと API バージョンは異なります。ReferenceGrant v1beta1 は v1 とともに Standard で引き続き提供される一方、Experimental バンドルでは v1 リソースに実験的なフィールドが含まれることがあります。

</details>

## 7. クライアントにリダイレクトを返さずに、上流へのリクエストを書き換えるフィルターはどれですか？

- A. RequestHeaderModifier
- B. ResponseHeaderModifier
- C. URLRewrite
- D. RequestMirror

<details>
<summary>回答を表示</summary>

C. URLRewrite は上流への path／Host を変更します。宛先の選択には引き続き backendRefs が使われます。RequestRedirect はクライアントに 3xx レスポンスを返します。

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

この例では、/old-api/users は /new-api/users になります。ReplaceFullPath はパス全体を置き換えます。レガシーな書き換えを移行する際には、これらの動作の違いに注意してください。

</details>

## 8. Gateway API リソースを調整しないコンポーネントはどれですか？

- A. Istio の Gateway コントローラー
- B. Cilium の Gateway コントローラー
- C. kube-proxy
- D. Envoy Gateway

<details>
<summary>回答を表示</summary>

C. kube-proxy は Service の転送を処理し、バックエンドへのネットワーク経路に関与することもありますが、GatewayClass／Gateway／Route リソースを調整することはありません。Gateway API CRD をインストールしただけでは、挙げられたコントローラーはいずれもインストールされません。

</details>

## 9. レガシーな Ingress 設定から HTTP パスの書き換えを表す Gateway API の構成要素はどれですか？

- A. Gateway オブジェクト名
- B. HTTPRoute の URLRewrite フィルター
- C. 任意の Namespace からの ReferenceGrant
- D. Namespace ラベルだけ

<details>
<summary>回答を表示</summary>

B. ReplaceFullPath と ReplacePrefixMatch のどちらを選ぶか決める前に、以前の書き換え動作を確認してください。このガイドの固定値 `rewrite-target: /` では、サフィックスを保持せず、パス全体を置き換える必要があります。ほかの Ingress アノテーションは、Gateway の設定やコントローラーのポリシー CRD に対応付けられる場合がありますが、サポートされる同等の機能がないものもあります。HTTP から HTTPS へのリダイレクトは、HTTP リスナーにバインドする必要があります。

</details>

## 10. Gateway で、Route のアタッチメントを許可する Namespace を制限するにはどうしますか？

- A. `from: All` は、アタッチメントを1つの Namespace に制限する
- B. `from: Same` は、Gateway と同じ Namespace を許可する
- C. `from: Selector` は、Namespace ラベルを使って選択する
- D. B と C はどちらも有効で、適用範囲が異なる

<details>
<summary>回答を表示</summary>

D. `from` には、いずれか1つの値を選びます。Selector を使う場合は、次のようになります。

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

ラベルを付ける対象は Namespace であり、Route や Pod ではありません。Namespace ラベルを変更できるユーザーを制御してください。allowedRoutes はアタッチメントを制限するもので、Namespace をまたぐバックエンドへのアクセスを許可したり、アプリケーションへのリクエストを認可したりするものではありません。

</details>

## 11. GRPCRoute で、サービスの特定のメソッドを選択する match はどれですか？

- A. `path.service` と `path.method`
- B. `method.service` と `method.method`
- C. `grpc.service` と `grpc.method`
- D. `rpc.service` と `rpc.method`

<details>
<summary>回答を表示</summary>

B. このガイドの gRPC リスナーでは、次のようになります。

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

デフォルトの Exact マッチングでは、メソッド名の大文字と小文字が区別されます。バックエンドは、想定される gRPC トランスポートを提供し、適切な TLS 設定を備えている必要があります。ポート番号だけでは、それらを確認できません。サービスのみを指定したメソッドマッチは、そのサービスのすべてのメソッドを対象にします。

</details>

## 12. Ingress との比較で、誤っているものはどれですか？

- A. Gateway API では、リスナーと Route の所有権がより明確に分離されている
- B. Gateway API では、TCP／UDP／gRPC 専用のルーティング型が定義されている
- C. 標準のルーティングフィールドには、実装のサポート要件がある
- D. Gateway API のリソース型は Ingress より少ない

<details>
<summary>回答を表示</summary>

D. Gateway API では複数のリソース型が導入されています。Ingress にも IngressClass があり、RBAC／アドミッションを使用できます。Ingress には認可や所有権の制御がないと言うのは正確ではありません。Gateway API では、複数の責任分担や Namespace をまたぐアクセス許可のやり取りが、より明示的になっています。すべての API フィールドがどの環境でも同じように動作すると決めつけず、コントローラーとバージョンのサポート状況を確認してください。

</details>

## 13. Gateway API v1.7 Standard CRD で、HTTPRoute ルールの `retry.attempts: 0` は何を意味しますか？

- A. 最小値が1なので、API サーバーが拒否する
- B. そのルールではリトライが無効になる
- C. `timeouts.request` が期限切れになるまで Gateway はリトライを続け、その後エラーを返す
- D. Experimental バンドルをインストールした後に限り、このフィールドが受け入れられる

<details>
<summary>回答を表示</summary>

B. v1.7.0 以降、HTTPRoute の `retry` は Extended サポートで Standard チャネルに含まれます。`attempts` のデフォルト値は1で、最小値は1から0に引き下げられました。明示的に0を指定すると、リトライが無効になります。以前の Experimental v1.6 フィールドでは、最小値は1でした。CRD がフィールドを受け入れても、コントローラーがそれを実装しているとは限りません。その conformance レポートに、サポート対象として `HTTPRouteRetryCodes` または `HTTPRouteRetryConnectionError` が記載されているか確認してください。

</details>

[ガイドに戻る](../../networking/04-gateway-api.md)
