# ネットワークポリシー

> **レビューの基準**: Kubernetes 1.35 OpenAPI、Cilium 1.20.6、Calico 3.32.2、および現在の AWS ドキュメント。オフラインでの確認では、クラスターとの互換性は確認できません。
> **最終更新日**: 2026年12月19日

Kubernetes NetworkPolicy は、Pod 間のトラフィックを制御するファイアウォールルールです。このドキュメントでは、基本的な NetworkPolicy と Cilium/Calico の拡張機能を扱います。各セクションは独立した例です。すべてのポリシーを統合すると、実効権限が変わります。クラスターやクラウドへのデプロイ、実際の接続テストは実施していません。

## 目次

1. [ネットワークポリシーの概要](#network-policy-overview)
2. [Kubernetes NetworkPolicy の仕様](#kubernetes-networkpolicy-spec)
3. [デフォルト拒否ポリシー](#default-deny-policies)
4. [ポリシーの順序と評価](#policy-order-and-evaluation)
5. [Cilium Network Policy の拡張機能](#cilium-network-policy-extensions)
6. [Calico Network Policy の拡張機能](#calico-network-policy-extensions)
7. [設計パターン](#design-patterns)
8. [ネットワークポリシーのテスト](#testing-network-policies)
9. [EKS に関する考慮事項](#eks-considerations)
10. [可視化ツール](#visualization-tools)

---

## ネットワークポリシーの概要 {#network-policy-overview}

### ネットワークポリシーとは？

Kubernetes NetworkPolicy は、自身の namespace 内の Pod を選択し、サポート対象の ingress および egress トラフィックを制御します。ある方向について、その Pod を選択するポリシーが存在しない場合、NetworkPolicy によってその方向の通信が隔離されることはありません。ただし、ルーティング、セキュリティグループ、NACL、その他のポリシーエンジンによって接続が妨げられることはあります。

**Pod 間の接続では、両方のエンドポイントが許可する必要があります**。送信元の実効 egress ルールと宛先の実効 ingress ルールの両方が接続を許可しなければなりません。許可された接続の戻りトラフィックは暗黙的に許可されます。ポリシーは対応するネットワークプラグインによって非同期に実装されます。API オブジェクトが存在するだけでは、適用されていることの証明にはなりません。Node/hostNetwork のトラフィックや、TCP/UDP/SCTP 以外のプロトコルについては、実装ごとの確認が必要です。以下の図はポリシーの意図を示すものであり、到達可能性を保証するものではありません。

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

### ネットワークポリシーの特性

| プロパティ | 説明 |
|----------|-------------|
| **Namespace スコープ** | NetworkPolicy は namespace 内のリソースに適用されます |
| **加算型** | 選択対象の Kubernetes NetworkPolicy の許可ルールは、各方向について和集合になります。Cilium の拒否、Calico の Tier、AWS の管理者ポリシーには、それぞれ異なるセマンティクスがあります |
| **選択的な適用** | podSelector で対象の Pod を指定します |
| **方向別の制御** | Ingress（受信）と Egress（送信）を個別に制御します |
| **CNI への依存** | CNI プラグインが NetworkPolicy をサポートしている必要があります |

### CNI の NetworkPolicy サポート

| CNI | 基本的な NetworkPolicy | 拡張機能 | L7 ポリシー |
|-----|---------------------|------------|-----------|
| **Cilium** | ✓ | CiliumNetworkPolicy, CiliumClusterwideNetworkPolicy | ✓ |
| **Calico** | ✓ | GlobalNetworkPolicy, NetworkSet, Tier | Istio/Dikastes との連携は任意。デプロイ済みの製品とバージョンを確認してください |
| **Weave Net（アーカイブ済みプロジェクト）** | 過去にサポート | レガシーな参照例です。新規デプロイでは、保守されている実装を評価してください | ✗ |
| **Flannel 単体** | ポリシーの適用なし | 別途、サポート対象のポリシーエンジンが必要です | ✗ |
| **Amazon VPC CNI** | サポート対象の EC2 Linux ノードで有効化した場合 ✓ | 標準の NetworkPolicy。VPC CNI 1.21 以降では ClusterNetworkPolicy | EKS Auto Mode ノードでの DNS egress。EKS に関する考慮事項を参照 |

---

## Kubernetes NetworkPolicy の仕様 {#kubernetes-networkpolicy-spec}

### 基本構造

`policyTypes` は明示的に指定してください。省略した場合、Kubernetes は Ingress をデフォルトにし、egress ルールが少なくとも1つあれば Egress も追加します。ルール配列が空であるだけでは、両方向が対象になるとは限りません。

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

自身の namespace 内で、ポリシーを適用する Pod を選択します。以下は仕様の断片であり、単独で適用する API リソースではありません。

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

ラベルによって namespace を選択します。一致する場合は現在の namespace も選択されます。`name` は自動的に割り当てられる namespace ラベルではありません。namespace 名を正確に指定するには、組み込みの変更不可ラベル `kubernetes.io/metadata.name` を使用してください。カスタムのテナントラベルを変更できるユーザーも制限してください。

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

**注意:** `namespaceSelector` と `podSelector` を同時に使う場合の AND と OR の違い：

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

`ipBlock` は、そのルール内で CIDR から `except` の範囲を除いたアドレスを許可します。例外は全体に適用される拒否ルールではなく、別のポリシーで許可される場合があります。Service/ロードバランサーによるアドレス変換で、CNI から見える送信元または宛先が変わることがあります。実際の経路を確認してください。以下のドキュメント用 CIDR は例示であり、本番環境で到達可能なエンドポイントではありません。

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

許可するポートとプロトコルを指定します。`endPort` を使うには、開始ポートを数値で指定し、CNI が範囲指定をサポートしている必要があります。範囲の開始ポートに名前付きポートは指定できません。API が受け付けたことだけでは、すべてのプラグインが適用する証明にはなりません。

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

## デフォルト拒否ポリシー {#default-deny-policies}

空のベースライン自体は許可ルールを追加しませんが、ほかの選択対象ポリシーがトラフィックを許可する場合があります。ポリシー変更後の既存接続の挙動は実装によって異なるため、別途テストする必要があります。

### Ingress のデフォルト拒否

許可ルールを含まない ingress 隔離のベースラインです。ほかの選択対象ポリシーが ingress を許可する場合があります。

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

### Egress のデフォルト拒否

許可ルールを含まない egress 隔離のベースラインです。ほかの選択対象ポリシーが egress を許可する場合があります。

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

### 全通信を拒否（Ingress + Egress）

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

### DNS を許可するデフォルト拒否

このプロファイルは、`kube-system` 内にあり、`k8s-app=kube-dns` の Pod ベース CoreDNS を前提とします。TCP と UDP の 53 番ポートの両方を許可します。DNS 自体が ingress 隔離されている場合、そのポリシーでもクライアントを許可する必要があります。NodeLocal DNSCache や Auto Mode のノードローカル CoreDNS では、実際のリゾルバー経路/IP プロファイルが必要です。ここにある Pod セレクターを変更せずに適用しないでください。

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

### ゼロトラストアーキテクチャのデフォルトポリシー

frontend→API の両方向が含まれています。frontend への着信や API→database は許可しません。確認済みの通信フローだけを追加してください。上記の Pod ベース DNS の前提を使用してください。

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

## ポリシーの順序と評価 {#policy-order-and-evaluation}

### ポリシーの評価ルール

各エンドポイントおよび方向について、以下のように、その Pod を選択する **Kubernetes NetworkPolicy** だけを評価します。その後、もう一方のエンドポイントの方向と、ほかのすべてのネットワーク制御を確認してください。Ingress だけを指定したポリシーは、egress を隔離しません。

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

### 複数のポリシーの組み合わせ

複数の NetworkPolicy が同じ Pod に適用される場合、すべてのポリシールールが結合されます（和集合）。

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

**結果:** API の ingress では、frontend の Pod からの 8080 番ポート、および monitoring namespace の Pod からの 8080/9090 番ポートを許可します。接続には、それぞれの egress ルール、実際のリスナー、その他のネットワーク制御も許可している必要があります。

### ポリシーの評価順序

Kubernetes NetworkPolicy API には優先順位も明示的な拒否ルールもありません。その許可ルールの和集合は、Calico のポリシー順序/Tier アクション、Cilium の明示的な拒否、または AWS 管理者ポリシーの評価を表すものではありません。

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

## Cilium Network Policy の拡張機能 {#cilium-network-policy-extensions}

これらの例は、リリース済みの Cilium 1.20.6 のポリシースキーマを使用しており、すべてのクラスターをアップグレードする指示ではありません。HTTP ルールには、サポート対象の L7 プロキシ経路が必要です。AWS VPC CNI chaining には、L7 ポリシーなど、ドキュメントに記載された高度な機能の制限があります。このモードで以下の HTTP 例が使えるとは想定しないでください。数値の Cilium security identity はラベルセットに割り当てられるもので、永続的なアプリケーション ID ではありません。

### CiliumNetworkPolicy

Cilium は、基本的な NetworkPolicy をより強力な機能で拡張します。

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

### L7 HTTP ポリシー

Cilium の HTTP ルールは、L7 プロキシから見えるリクエストをフィルタリングします。API キーを認証したり、管理者の役割を確立したりするものではありません。呼び出し元は `X-User-Role` ヘッダーを指定できます。この例では、メソッド、パス、完全一致の `Content-Type` をフィルタリングします。認証と認可は、アプリケーションまたは認証済みゲートウェイで実施してください。エンドツーエンド TLS が HTTP 検査のために自動的に復号されることはありません。L4 で同じトラフィックを許可する可能性のあるほかのポリシーも確認してください。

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

### L7 Kafka ポリシー

リリース済みの Cilium 1.20.6 CNP スキーマは HTTP と DNS の L7 ルールをサポートしますが、`rules.kafka` はありません。以前の `role`、`topic`、`clientID` を使ったレシピは、現在デプロイ可能な API ではありません。ネットワークポリシーでブローカーへの接続を制限し、そのうえで Kafka 認証と ACL を使って `orders` および `events` の producer/consumer 権限を適用してください。client ID は認証済みプリンシパルではありません。

以下の L4 例は、TCP 9093 で設定済みの TLS ブローカーリスナー、同一 namespace のクライアント、および別途認可されたクライアント egress/DNS を前提とします。TLS、ブローカー ACL、トピック権限は設定しません。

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

[CNP スキーマ（Cilium 1.20.6）](https://github.com/cilium/cilium/blob/v1.20.6/pkg/k8s/apis/cilium.io/client/crds/v2/ciliumnetworkpolicies.yaml)

### L7 DNS ポリシー

この例では Pod ベース CoreDNS を使用します。ポート 53 の `ANY` は UDP と TCP の両方を対象とします。DNS クエリの許可と、応答された IP への接続許可は別々です。以下のデータベース名を解決できても、データベースへの接続が許可されるわけではありません。例のドメインを置き換え、DNS 検索サフィックス、キャッシュ、TTL を考慮し、実際のリゾルバープロファイルを確認してください。FQDN ルールは DNS から IP を学習するものであり、SaaS テナントを認証したり、TLS/アプリケーション認可を置き換えたりするものではありません。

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

このリソースはクラスター全体をスコープとしますが、セレクターによって対象を `production/app=api` に明示的に限定しています。TCP 8080 で gateway の Pod を許可します。制御するのは ingress のみです。egress 隔離/DNS と gateway 自身の egress には、それぞれ対応するポリシーが必要です。以前の全エンドポイント/全 world を許可するクラスター全体の例は、デフォルト拒否ポリシーではありませんでした。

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

### Cilium の Entity ベースポリシー

`host` にはローカルノードと、その host-network コンテナが含まれます。`cluster` にはアプリケーション Pod 以外も含まれます。`world` はクラスター外のエンドポイントを対象とし、詳細なインターネット/SaaS 許可リストではありません。外部アクセスを絞り込む場合は、明示的な CIDR/FQDN ルールを使用してください。この例では、ラベル付き Kubernetes API クライアントに TCP 443 のみを許可しています。API エンドポイント、TLS の信頼設定、認証情報、RBAC は別途設定してください。マネージドコントロールプレーンのネットワーク経路では送信元の identity が変わる場合があるため、ingress をクラスター全体に拡大するのではなく、実際のフロー identity を調査してください。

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

## Calico Network Policy の拡張機能 {#calico-network-policy-extensions}

ポリシー/Tier の例は、Calico Open Source 3.32.2 のリソースに準拠しています。`projectcalico.org/v3` を使うには、サポート対象の Calico API server、または対応する `calicoctl` のワークフローが必要です。Kubernetes の生の `crd.projectcalico.org/v1` ストレージ API ではありません。適用前に、インストール済みの datastore/API を確認してください。Calico の順序付きアクションと Tier の委譲は、加算型の Kubernetes NetworkPolicy API とは異なります。

現在の Open Source ドキュメントでは、[Istio/Dikastes のアプリケーション層連携](https://docs.tigera.io/calico/latest/network-policy/istio/app-layer-policy)についても説明されています。HTTPMatch API には別途セットアップが必要で、Ingress の Allow ルールをサポートします。以下の Calico の例は L3/L4 ポリシーを扱います。このレビューでは L7 連携をデプロイもテストもしていません。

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

この2つのグローバルリソースは、`production` namespace 内のワークロードのみを選択します。制約のない `selector: all()` は host endpoint にも影響する可能性があります。明示的なスコープと復旧手順なしに、クラスター全体の拒否ポリシーを適用しないでください。Tier 内では、`order` の値が小さいものから評価されます。この例では Pod ベース DNS を許可し、それ以外には拒否のベースラインを設けています。確認済みのアプリケーション通信フローを追加し、上位 Tier のアクションを考慮してください。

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

NetworkSet のセレクターは、リソース名ではなく `metadata.labels` に一致します。最初のセットは namespace スコープです。ブロック対象のセットはグローバルで、以下の security-tier の例で使用されます。ここにあるすべての CIDR はドキュメント用の範囲であり、確認済みの宛先に置き換える必要があります。egress の例では、ラベル付きの namespace スコープのセットに対する TCP 443 を許可します。DNS は別のルールです。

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

### Tier ベースのポリシー

参照先の Calico Open Source リリースでは、Tier は Enterprise だけでなく利用可能です。選択対象の Tier では、いずれのルールも適用されない場合、デフォルトで `Deny` になります。そのため、deny-known-threats Tier では、無関係なトラフィックが後続のポリシーに進めるよう、`defaultAction: Pass` を明示的に指定しています。`Pass` は委譲であり、許可ではありません。`global()` は `namespaceSelector` に記述し、別のラベルセレクターで GlobalNetworkSet を指定します。アプリケーション Tier のポリシーを設定し、デプロイ前に最後の profile/デフォルト Tier の挙動を確認してください。空の Tier を作成するだけでは、アプリケーションの完全な隔離ポリシーにはなりません。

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

## 設計パターン {#design-patterns}

これらは**互いに代替となるポリシープロファイル**であり、すべてをまとめて適用するものではありません。namespace を `production` で統一しても、無関係な例同士の互換性が得られるわけではありません。それぞれの許可ルールが累積します。まず namespace、ワークロードのラベル、リスニングポート、実際の DNS プロファイルを準備してください。例はローカルでスキーマと意図を確認しましたが、クラスターでは実行していません。

### マイクロセグメンテーション

このプロファイルでは、frontend→API の TCP 8080 と API→database の TCP 5432 を両側で許可し、DNS も許可します。インターネットへの egress と、外部から frontend への ingress は意図的に含めていません。必要な場合は、承認済みの宛先 CIDR/ポート、または認証済み egress gateway のプロファイルを追加してください。0.0.0.0/0 から RFC1918 を除外しても、SaaS の許可リストにはなりません。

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

### Namespace の隔離

チームのプロファイルでは、同じチームからの ingress **および egress** に加えて、DNS も許可します。共有サービスではさらに、team-a を許可する宛先 ingress と、実際に待ち受ける TLS 443 リスナーが必要です。namespace ラベルの管理者を制限してください。チームラベルだけでは、独立した信頼境界になりません。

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

### データベースの保護

`database` namespace が存在している必要があります。本番環境の呼び出し元と monitoring Pod には、それぞれ独自の egress 許可が必要です。TCP 5432 のピアルールが許可するのは、前提とした PostgreSQL レプリケーションの通信経路だけです。データベース認証/TLS は別途設定してください。TCP 9187 は、別途インストールした exporter を前提とします。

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

### 3層アーキテクチャのポリシー

既存の `gateway-system/app=edge-proxy` ワークロードがクライアント TLS を終端し、TCP 80 で web Pod に接続できるものとします。gateway の egress ポリシーはこの namespace の範囲外です。data のピア ingress と egress では、TCP 5432/6379 を使用します。追加のレプリケーション/cluster-bus/バックアップ用ポートは、選択したデータベースによって異なり、ここでは指定されていません。実際のデプロイでは PostgreSQL と Redis のセレクターを分けてください。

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

## ネットワークポリシーのテスト {#testing-network-policies}

### netshoot を使ったテスト

イメージを固定し、権限を確認したうえで、すでにプロビジョニング済みの承認済み診断 Pod を使用してください。ポリシーを実際に検証できるよう、送信元のラベル、namespace、ノード配置を選びます。一般的なラベルのない Pod は、アプリケーションを代表するものではありません。netshoot のプロビジョニングはワークロードを作成し、Pod Security admission と競合する可能性があります。観測用スクリプトで、固定名 `test-pod` の共有リソースを作成・削除しないでください。所有するテストエンドポイントに対してのみプローブを実行してください。

### kubectl exec を使ったテスト

コンテキスト、namespace、既存の Pod、コンテナを明示的に設定してください。DNS の成功は TCP 接続の成功を意味しません。接続拒否、リスナーの異常、TLS エラー、ポリシーによるドロップは、それぞれ異なる結果です。これらのコマンドは接続性のみをテストし、レスポンス本文を出力しません。このレビューではクラスターに対して実行していません。

```bash
# Both Pods already exist in the approved test environment.
kubectl --context="$CONTEXT" -n "$NAMESPACE" get pods --show-labels
kubectl --context="$CONTEXT" -n "$NAMESPACE" exec "$ALLOW_POD" \
  -c "$PROBE_CONTAINER" -- nslookup api-service.production.svc.cluster.local
kubectl --context="$CONTEXT" -n "$NAMESPACE" exec "$ALLOW_POD" \
  -c "$PROBE_CONTAINER" -- curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 5 http://api-service.production.svc.cluster.local:8080/health
```

### Cilium Connectivity Test

`cilium connectivity test` はテスト用のリソースとトラフィックを生成します。読み取り専用のステータスコマンドではありません。承認済みの隔離クラスター/namespace、互換性のある CLI とイメージ、定義済みの外部宛先、クリーンアップ計画を用意してください。過去のテスト名が現在も存在すると想定せず、インストール済み CLI のフィルターは `cilium connectivity test --help` で確認してください。テストスイートに合格しても、すべてのアプリケーションポリシーや CNI chaining の機能が証明されるわけではありません。

### 自動テストスクリプト

このスクリプトは、既存の2つの Pod で範囲を限定した curl プローブを実行するだけです。クラスターリソースの作成や削除はしません。`CONTEXT`、`NAMESPACE`、`ALLOW_POD`、`DENIED_POD`、`PROBE_CONTAINER` と、末尾が `/health` のシークレットでない `TARGET_URL` を設定してください。両方のコンテナに `sh` と `curl` が必要です。最初の Pod は、同じ宛先への既知の許可済みポジティブコントロールです。このテストはアプリケーションのヘルスチェックではないため、HTTP エラーレスポンスでもネットワーク到達性が確認できます。

終了コード 1 は、遮断対象への接続が予期せず成功したことを意味します。終了コード 2 は、不明またはエラー、終了コード 3 はタイムアウトであり、裏付けが必要です。タイムアウトが自動的に PASS になることは**ありません**。エンドポイントの状態、ルート、SG/NACL の制御を確認しつつ、正確な送信元/宛先/ポート/時刻と CNI のポリシードロップ判定を照合してください。ローカルのモックテストでは、実際の適用を確認したとは主張していません。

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

## EKS に関する考慮事項 {#eks-considerations}

### Amazon VPC CNI と NetworkPolicy

Amazon VPC CNI は有効化後にネットワークポリシーをサポートします。現在の AWS ガイドでは、標準ポリシーと管理者ポリシーの両方に VPC CNI 1.21 以降、互換性のある EKS プラットフォーム、Linux カーネル 5.10 以降が必要です。適用対象はサポート対象の EC2 Linux ノードであり、Fargate や Windows ではありません。現在サポートされている EKS バージョンを使用し、互換性のあるアドオンリリースを確認してください。上流の Kubernetes リリースから EKS のサポートを推測しないでください。

**EKS 管理の** VPC CNI アドオンでは、既存の設定を保持しながら、ドキュメント記載の文字列 `"enableNetworkPolicy": "true"` を設定してください。以下は確認後に選択したクラスターを変更しますが、アドオンのバージョンはアップグレードしません。インストール済みのバージョンに互換性がない場合は中止し、まずドキュメント記載のアップグレード手順に従ってください。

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

ロールアウトの前に、更新ステータスとポリシーの挙動を確認してください。`--resolve-conflicts PRESERVE` は置き換え用の JSON ドキュメントを自動でマージするものではありません。この例では既存の値を明示的に引き継いでいます。復旧に備えてスナップショットを保管してください。Helm 管理のインストールでは、確認済みの chart/values と `enableNetworkPolicy: true` を使用してください。このマネージドアドオンコマンドで所有権を取得しないでください。作り物の環境変数 `ENABLE_NETWORK_POLICY` を設定しても、有効化の手順にはなりません。

標準の起動モードでは、ポリシーが設定されるまで、新しい Pod が一時的に許可されることがあります。`NETWORK_POLICY_ENFORCING_MODE=strict` は対象 Pod を起動時から拒否状態にし、DNS を含む完全な許可マトリクスを必要とします。変更によってワークロードが中断する可能性があります。テスト対象にはコントローラー管理の Pod が適しています。適用対象は Pod のプライマリインターフェイスです。追加のインターフェイス、IPv6 から IPv4 への egress、host networking、NAT はそれぞれ別に確認してください。同じ標準ポリシーを管理するために2つのエンジンをインストールしたり、移行の近道として `aws-node` を削除したりしないでください。

### EKS 拡張ネットワークセキュリティポリシー（2025年12月）

> **発表日**: 2025年12月15日 · [出典](https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-eks-enhanced-network-security-policies/)

この機能は実在しますが、リソースには **`networking.k8s.aws/v1alpha1`** を使用します。`ClusterNetworkPolicy` はクラスターをスコープとし、必須の `tier` を持ちます。以下の namespace の例では、DNS ベースの egress に `ApplicationNetworkPolicy` を使用します。EC2 Linux で標準/管理者向け VPC CNI ポリシーがサポートされていても、すべてのコンピュートモードで使えるわけではありません。DNS ルールが適用されるのは、混在クラスターの場合も含め、**Auto Mode で起動した EC2 インスタンス**のみです。

**Auto Mode の前提条件:** 以下のポリシーを適用する前に、Network Policy Controller を有効にしてください。EKS 管理の `vpc-cni` アドオンを更新する方法は別の経路であり、Auto Mode のみのクラスターでポリシー適用を有効にするものではありません。必要な設定は ConfigMap `kube-system/amazon-vpc-cni` の `data.enable-network-policy-controller: "true"` です。以下のワークフローは、merge patch で ConfigMap のほかのデータを保持し、存在しない場合にのみ作成し、読み取りまたは書き込みに失敗した場合は停止します。実行前にクラスターのコンテキストと既存の設定を確認してください。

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

有効化後、対応する `PolicyEndpoints` オブジェクトを調べ、選択した Auto Mode ノードで許可・拒否の両方のトラフィックをテストしてください。設定フラグが保存されたことや、ポリシーオブジェクトが受け付けられたことは、適用の証明ではありません。[Auto Mode のネットワークポリシー設定](https://docs.aws.amazon.com/eks/latest/userguide/auto-net-pol.html)を参照してください。このドキュメント監査では、クラスターでの適用テストを実施していません。

この Admin Tier の例では、namespace で選択した Pod から `isolated-demo` への着信トラフィックを拒否します。これには同じ namespace 内の Pod も含まれます。外部/host-network の完全なファイアウォールでも、DNS 許可ポリシーでもありません。Admin Deny は namespace NetworkPolicy では上書きできません。ほかのアクションを追加する前に、実際にインストールされている CRD を確認してください。現在の上流 AWS コントローラーのスキーマでは許可アクションを `Accept` と記載していますが、ユーザーガイドの説明文では「Allow」と表記されています。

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

FQDN の例では `production` 内の `app=backend` を選択します。**`10.100.0.10/32` は、クラスターで実際に使用する Auto Mode CoreDNS IP に置き換えてください**。これは Service CIDR のネットワークアドレスに 10 を加えた値です（IPv6 では `::a/128`）。Auto Mode 単独の CoreDNS はノード上で実行されるため、従来型 CoreDNS Pod のセレクターとは置き換えられません。TCP と UDP の両方で DNS を許可してください。その namespace の NetworkPolicy と名前が重複しない、一意のリソース名を使用してください。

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

DNS プロキシは許可された応答と TTL を監視し、データパスは学習した宛先 IP/ポートを許可します。これによって SaaS アカウントが認証されるわけでも、HTTP のピア identity が証明されるわけでもありません。共有 IP と DNS の挙動はテストが必要です。TLS 証明書の検証、アプリケーション認可、ルート、Route 53 DNS Firewall のルールも引き続き関係します。適用されるほかのポリシーやバックエンドへの直接経路も併せて確認してください。

[AWS NetworkPolicy](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html) · [設定](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html) · [Auto Mode のポリシー](https://docs.aws.amazon.com/eks/latest/userguide/auto-net-pol.html)

### Pod 用セキュリティグループ

このバインディング例は、EKS VPC Resource Controller、その**クラスターのロール**に付与された権限、trunking 対応のサポート対象 EC2 Linux ノード、確認済みの VPC CNI 設定を前提とします。現在の AWS ガイドでは Windows と EKS Auto Mode は対象外です。Fargate には別の Pod-SG モデルがあり、セキュリティグループがあるだけで VPC-CNI NetworkPolicy のサポートが得られるわけではありません。所有者を通じて、新規に作成する対象ワークロードの Pod にバインディングを適用してください。既存の Pod に自動で適用し直されることはありません。

Calico と Pod SG を併用する場合、AWS は VPC CNI 1.11.0 以降と `POD_SECURITY_GROUP_ENFORCING_MODE=standard` を文書化しています。この最小バージョンを推奨バージョンと見なさず、現在の CNI 要件にも従ってください。標準モードの外部 SNAT では、Pod SG の代わりにノード SG が使われることがあります。実際の経路を確認してください。以前の単純な PostgreSQL Pod には認証情報とストレージがなく、機能するデータベースデプロイではありませんでした。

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

Terraform の断片では、確認済みのアプリケーション SG 1つからの DB ingress を許可し、新たな egress 接続は開始しません。SG のステートフルな追跡によって、戻りトラフィックは許可されます。必要な DNS、レプリケーション、バックアップ、外部 egress は別途追加してください。変数は既存の運用入力であり、Terraform の plan/apply は実行していません。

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

### VPC レベルの制御と NetworkPolicy の組み合わせ

NetworkPolicy、実際に適用された SG、NACL のすべてが、該当する経路を許可する必要があります。この ingress のみの NetworkPolicy は、データベースの egress を制限しません。選択した egress プロファイルと送信元 Pod の egress を追加してください。複数の SG は、それぞれの許可ルールを組み合わせます。NACL は**ステートレス**です。そのため、受信 5432 を許可するサブネットルールには、クライアントのエフェメラルポートへの対応する戻り経路と、クライアント側サブネットの適切なルールが必要です。以下の断片は、レビュー済みの完全な ACL ルールセットの代わりにはなりません。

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

### EKS での Cilium の使用

**AWS VPC CNI chaining** か、別途設計した完全な CNI/IPAM 移行のいずれかを選択してください。chaining モードでは AWS VPC CNI が ENI/IPAM の役割を維持し、Cilium がデータパスを追加します。`aws-node` は保持してください。削除はインストールの近道ではありません。既存のアドオン/Helm の管理者を確認し、ポリシー適用エンジンが重複しないようにしてください。chaining ポリシーを適用するには、既存 Pod を管理された形で再作成する必要があります。停止とロールバックを計画してください。

公式の 1.20.6 chaining ガイドには以下の値が記載されていますが、L7/IPsec の制限についても説明されています。ガイドには古い参考出力が含まれますが、それは現在の EKS 環境の検証にはなりません。まず chart リポジトリ/パッケージを準備し、来歴を確認してからレンダリングしてください。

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

[AWS VPC CNI chaining（Cilium 1.20.6）](https://docs.cilium.io/en/stable/installation/cni-chaining-aws-cni/)

## 可視化ツール {#visualization-tools}

### Cilium Network Policy Editor

ポリシーエディターはポリシーの作成を支援し、**Hubble UI は観測されたサービスフローを可視化**します。これらは別のツールです。Hubble/UI の有効化はクラスター設定を変更するため、インストールの管理者が実施してください。認証済みの Hubble サービスがすでにインストールされている場合は、既存サービスを調べてローカルのポートフォワードを使用します。デバッグの近道として UI をインターネットに公開しないでください。

```bash
kubectl --context="$CONTEXT" -n kube-system port-forward --address=127.0.0.1 svc/hubble-ui 12000:80
```

### Cilium のポリシー判定の確認

認証済み Hubble 接続を使用してください。`DROPPED` には、ポリシー以外の理由も含まれます。ドロップ理由、エンドポイントの identity、時刻、方向を確認してください。ある地点で `FORWARDED` と観測されたことは、エンドツーエンドで配送された保証にはなりません。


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

Enterprise 管理 UI には、ライセンス対象製品と、実際のサービス/TLS/認証設定が必要です。Calico Open Source をインストールしても自動でインストールされるものではありません。ポートフォワードの前に、インストール済みのサービス名/ポートとアクセス制御を確認してください。どのインストールにも `cnx-manager` が存在するとは限りません。

### ネットワークポリシーの可視化ツール

`kubectl get networkpolicy -n <namespace>` と `kubectl describe networkpolicy <name> -n <namespace>` を使って Kubernetes ポリシーのセレクター/ルールを確認し、インストール済みエンジンの認証済みフローツールで適用状況を調べてください。サードパーティ製ビューアー/プラグインの提供状況とフラグは、そのプロジェクトの現行リリースで確認する必要があります。YAML だけから生成したグラフでは、データプレーンで適用されていることを証明できません。

### Kube-hunter によるセキュリティテスト

kube-hunter は、クラスターの露出/セキュリティを調べるスキャナーであり、NetworkPolicy の許可/拒否を検証するツールではありません。スキャンは侵襲的なトラフィックを生成する可能性があります。明示的に承認された対象/スコープと、確認済みのリリース/イメージを使用してください。一般的なポリシーチュートリアルに従って、イメージを固定していないスキャナーを稼働中の namespace にデプロイしないでください。このレビューではスキャナーを実行していません。

## ベストプラクティス

### 1. デフォルト拒否ポリシーを適用する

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

### 2. 最小権限の原則

必要なトラフィックだけを明示的に許可します。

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

### 3. ポリシーを文書化する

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

### 4. 定期的なポリシー監査

この読み取り専用インベントリでは、namespace 全体を対象とする空の許可ベースラインを ingress と egress に分けて一覧表示します。空の `[]` とルール配列の欠落の両方を処理します。一方、ルール `{}` はトラフィックを許可するため、拒否ベースラインではありません。API/認可エラーが発生した場合、ポリシー数をゼロとして扱わず処理に失敗します。ベースラインが一覧に表示されても、**隔離の証明にはなりません**。ほかの許可ルール、拡張ポリシー、対象外の Pod、CNI の状態も確認する必要があります。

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

## NetworkPolicy と境界検査の連携

NetworkPolicy はサポート対象の CNI を通じて Pod 間の接続を制御しますが、あらゆる WAF や中央ファイアウォール経由の経路を作るわけではありません。同一ノード、VPC 内、PrivateLink、ピアリング、IPv6 のトラフィックが自動的に中央の TGW 検査を通過すると想定しないでください。

パブリックアプリケーションは[WAF/オリジン保護](./14-waf-edge-api-security.md)に、アウトバウンド/VPC 間トラフィックは[Palo Alto/Fortinet](./15-ngfw-paloalto-fortinet.md)および[GWLB/GENEVE](./16-gwlb-geneve-inspection.md)に接続してください。Pod/ノードの SNAT とリクエスト/レスポンスのタプルを確認し、ポリシーの結果とアプライアンスの通過を別々にテストしてください。webhook と Secret 権限の調査については、[多層防御とインシデント対応](./13-defense-in-depth-incident-response.md)を参照してください。

## まとめ

Kubernetes NetworkPolicy は、クラスター内の Pod 間通信を制御するための中核的なセキュリティ機構です。

1. **基本的な NetworkPolicy**: namespace スコープで、podSelector/namespaceSelector/ipBlock をサポート
2. **Cilium の拡張機能**: L7 ポリシー、DNS FQDN ベースのポリシー、クラスター全体のポリシー
3. **Calico の拡張機能**: GlobalNetworkPolicy、NetworkSet、Tier ベースのポリシー
4. **EKS に関する考慮事項**: VPC CNI NetworkPolicy の有効化、Pod 用セキュリティグループ、ClusterNetworkPolicy、DNS（FQDN）ベースの egress 制御

### 推奨事項

- すべての本番 namespace にデフォルト拒否ポリシーを適用する
- 最小権限の原則に従い、必要なトラフィックだけを許可する
- ポリシーを定期的に監査し、テストする
- L7 ポリシーが必要な場合は Cilium を検討する

---

## 参考資料

- [Kubernetes Network Policies 公式ドキュメント](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Cilium Network Policy ドキュメント](https://docs.cilium.io/en/stable/security/policy/index.html)
- [Calico Network Policy ドキュメント](https://docs.tigera.io/calico/latest/reference/resources/networkpolicy)
- [EKS セキュリティのベストプラクティス - ネットワークセキュリティ](https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html)
- [Amazon EKS 拡張ネットワークセキュリティポリシー（2025-12-15）](https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-eks-enhanced-network-security-policies/)

- [EKS Pod セキュリティグループ](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)
- [Calico Tier](https://docs.tigera.io/calico/latest/reference/resources/tier)
- [Calico NetworkSet](https://docs.tigera.io/calico/latest/reference/resources/networkset)
