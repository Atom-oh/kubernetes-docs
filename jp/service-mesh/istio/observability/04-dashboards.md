# Istio ダッシュボード

> **レビューの基準**: Istio 1.31。Kiali の互換性は以下で確認しています。
> **最終更新日**: 2026年12月19日

Grafana、Kiali、Prometheus を使用して、設定済みのテレメトリーを調査します。以下の例は、公式リファレンスとの照合とオフライン検証を行ったラボ用の設定パターンです。デプロイや本番負荷でのテストは実施していません。バックエンドの利用可能性、認証、名前空間の権限、ストレージ、バージョンの互換性は、明示的な前提条件です。

## 目次

1. [ダッシュボードの概要](#dashboard-overview)
2. [Kiali](#kiali)
3. [Grafana ダッシュボード](#grafana-dashboards)
4. [Prometheus](#prometheus)
5. [カスタムダッシュボードの作成](#creating-custom-dashboards)
6. [ダッシュボードの連携](#dashboard-integration)
7. [ベストプラクティス](#best-practices)

## ダッシュボードの概要

### オブザーバビリティスタックのアーキテクチャ

Kiali は Kubernetes API から Istio リソースを読み取り、Prometheus にクエリを送信します。istiod はプロキシを設定するのであり、Kiali に設定をプッシュするわけではありません。Grafana は設定済みのメトリクス／ログ／トレースのバックエンドにクエリを送信します。Prometheus はプロキシのメトリクスをスクレイプし、コレクターはアクセスログ／スパンを配信し、トレーシングアプリケーションはコンテキストを伝播する必要があります。

### ツールごとの目的

| ツール | 主な用途 | データソース |
|------|-------------|-------------|
| **Kiali** | サービストポロジー、トラフィック分析、設定の検証 | Prometheus、Istio Config |
| **Grafana** | メトリクスの可視化、アラート、ログ分析 | Prometheus、Loki、Tempo |
| **Prometheus** | メトリクスの収集とクエリ | Envoy、istiod |
| **Jaeger** | 分散トレースの分析 | Envoy スパン |

## Kiali

<p align="center">
  <img src="https://istio.io/latest/docs/tasks/observability/kiali/kiali-graph.png" alt="Kiali Service Graph" width="900">
</p>

Kiali は Istio サービスメッシュ用の**オブザーバビリティコンソール**です。サービストポロジーをリアルタイムで可視化し、トラフィックフローを分析して、Istio の設定を検証します。

### Kiali の主な価値

1. **サービングラフの可視化**: マイクロサービス間の関係とトラフィックフローを直感的に表示
2. **リアルタイム監視**: リクエストレート、エラーレート、応答時間をリアルタイムで表示
3. **設定の検証**: VirtualService、DestinationRule などの Istio CRD のエラーを検出
4. **mTLS 状態の確認**: サービス間の mTLS 適用状況を視覚的に確認
5. **分散トレーシングとの連携**: Jaeger と連携し、サービングラフからトレースを直接表示

### インストール例と互換性

Kiali 2.36.1 は2026年12月14日にリリースされました。[Kiali の前提条件ページ](https://kiali.io/docs/installation/installation-guide/prerequisites/)（2026年12月19日参照）には、Istio 1.31 では Kiali 2.31 以降、Istio 1.32 では Kiali 2.34 以降が記載されています。したがって、この章で使用する Istio 1.31 を基準とした構成は、記載された範囲に含まれます。バージョン番号が一致することも、「latest」であることも、互換性の証明にはなりません。この例に従うためだけに、既存のメッシュをダウングレードしないでください。

#### 1. Kiali Operator をインストールする

```bash
helm repo add kiali https://kiali.org/helm-charts
helm repo update kiali
helm install kiali-operator kiali/kiali-operator \
  --namespace kiali-operator --create-namespace --version 2.36.1
kubectl get pods -n kiali-operator
```

#### 2. スコープを限定した読み取り専用の Kiali CR を作成する

Istio メトリクスを含む、到達可能な Prometheus がすでに必要です。Service 名が異なる場合は URL を調整してください。後述の Prometheus Operator の例では、`istio-system` に `prometheus` を定義します。Operator は、Kiali 自身の名前空間と、検出セレクターに一致する名前空間へのアクセス権を Kiali に付与します。`cluster_wide_access: false` の場合、サーバーにクラスタ全体へのアクセス権を付与するのではなく、名前空間単位のアクセス権を作成します。エンドユーザーの RBAC によって、表示可能な名前空間をさらに制限できます。

```yaml
apiVersion: kiali.io/v1alpha1
kind: Kiali
metadata:
  name: kiali
  namespace: istio-system
spec:
  deployment:
    cluster_wide_access: false
    discovery_selectors:
      default:
      - matchExpressions:
        - key: kubernetes.io/metadata.name
          operator: In
          values:
          - default
          - app
          - production
    view_only_mode: true
    replicas: 1
    resources:
      requests:
        cpu: 100m
        memory: 256Mi
      limits:
        cpu: 500m
        memory: 1Gi
  auth:
    strategy: token
  external_services:
    prometheus:
      url: http://prometheus.istio-system.svc.cluster.local:9090
    grafana:
      enabled: false
    tracing:
      enabled: false
```

この内容を `kiali-cr.yaml` として保存し、適用します。調整が行われる前に、対象のアプリケーション名前空間を作成してください。Kiali は Istio の検出セレクターを自動的に継承しません。以前の `accessible_namespaces` フィールドは Kiali 2.0 で削除されました。エンドポイント、認証情報、互換性を設定するまでは、Grafana／トレーシングバックエンドとの連携は無効になっています。

```bash
kubectl apply -f kiali-cr.yaml
kubectl get kiali,pods -n istio-system
kubectl port-forward -n istio-system svc/kiali 20001:20001
```

外部からアクセスする場合は、保守されている ingress／gateway、TLS 証明書、認証、ブラウザーから到達可能な URL を個別に設定してください。この例では、ingress controller、cert-manager issuer、パブリックエンドポイントはインストールしません。プロキシのステータス機能は istiod のデバッグ API に依存する場合があります。この API を意図的に無効にしている場合は、すべてのビューが利用可能だと決めつけず、機能上の制限を受け入れたうえで `external_services.istio.istio_api_enabled: false` を設定してください。

### Kiali へのアクセス

ポートフォワードを設定した後、`http://localhost:20001` を開きます。トークン認証では Kubernetes ServiceAccount トークンを使用し、そのアカウントの名前空間権限が適用されます。必要な RBAC を設定した専用の閲覧者 ID を使用してください。Kiali サーバー／Operator の ServiceAccount を、手軽な管理者ログインとして使わないでください。作成済みで適切にバインドされたアカウントがある場合は、次のようにします。

```bash
kubectl create token kiali-viewer -n default --duration=1h
```

実際のトークン有効期間は API サーバーが決定します。トークン方式がサポートするのは単一クラスタです。マルチクラスタ／OIDC のデプロイでは、ドキュメントに記載された認証設定、登録済みのリダイレクト URI、名前空間の認可が必要です。クライアント ID と issuer URL だけでは、本番環境向けの設定として不十分です。[Kiali の前提条件](https://kiali.io/docs/installation/installation-guide/prerequisites/)と[名前空間の管理](https://kiali.io/docs/configuration/namespace-management/)を参照してください。

### Kiali の主な機能

#### 1. サービングラフ（Graph）

**概要**:
- 名前空間ごとのサービストポロジーを可視化
- トラフィックフローとリクエストレート（RPS）を表示
- エラーレートと応答時間を可視化
- バージョン別のトラフィック分配を確認

トラフィックのアニメーションは、選択した時間枠と更新間隔で集計したトラフィックを表します。パケットキャプチャでも、リクエストごとに1つの点を表示するものでもありません。定量分析にはエッジのメトリクスを使用してください。

**グラフの表示タイプ**:

| 表示タイプ | 説明 | 用途 |
|-----------|-------------|--------------|
| **App Graph** | アプリケーションレベル | サービス依存関係の把握 |
| **Versioned App Graph** | バージョン別アプリケーション | カナリアデプロイの監視 |
| **Workload Graph** | Workload レベル | Deployment／StatefulSet レベルの分析 |
| **Service Graph** | Service レベル | Kubernetes Service を中心とした表示 |

**グラフのフィルターオプション**:

```yaml
# Edge label display
- Request percentage: Traffic distribution rate (%)
- Request rate: Request rate (RPS)
- Response time: Selected latency statistic
- Throughput: Throughput (bytes/sec)

# Display options
- Traffic Animation: Real-time traffic flow
- Service Nodes: Show service nodes
- Traffic Distribution: Version-based traffic distribution
- Security: mTLS lock icon
- Circuit Breakers: Circuit breaker status
- Virtual Services: VirtualService icon
```

**検索／非表示機能**:
```
# Find slow edges
Find: response time > 1s
Expression: rt > 1000

# Find unhealthy nodes
Find: unhealthy nodes
Expression: ! healthy

# Hide specific services
Hide: kube-system namespace
```

#### 2. Applications ビュー

各アプリケーションの詳細情報:

- **概要**: 全体的なステータスの要約
- **トラフィック**: インバウンド／アウトバウンドのトラフィックメトリクス
  - リクエスト量（RPS）
  - リクエスト所要時間（P50、P95、P99）
  - リクエストサイズ／応答サイズ
- **インバウンドメトリクス**: 着信トラフィックの分析
  - 送信元 Workload
  - リクエストプロトコル（HTTP／gRPC／TCP）
  - 応答コード
- **アウトバウンドメトリクス**: 送信トラフィックの分析
  - 宛先 Service
  - 応答時間
  - エラーレート

#### 3. Workloads ビュー

Workload（Deployment、StatefulSet など）ごとの詳細情報:

- **Pods**: Pod の一覧とステータス
- **Services**: 接続されている Service の一覧
- **Logs**: Pod のリアルタイムログ（Envoy + アプリケーション）
- **Metrics**: Workload のメトリクス
  - リクエスト量
  - 所要時間（P50／P95／P99）
  - エラーレート
- **Traces**: Jaeger との連携による分散トレーシング
- **Envoy**: Envoy 設定の確認
  - クラスタ
  - リスナー
  - ルート
  - Bootstrap 設定

#### 4. Services ビュー

Kubernetes Service ごとの詳細情報:

- **概要**: Service のメタデータ
- **トラフィック**: トラフィックメトリクス
- **インバウンドメトリクス**: クライアント別のリクエスト分析
- **トレース**: Service 呼び出しのトレーシング

#### 5. Istio 設定の検証（Istio Config）

Kiali は、利用可能なクラスタ状態を使用して、サポート対象の Istio リソースを検証します。読み取り専用の例では設定を検査できます。編集には別途、認可された権限が必要です。緑色のチェックマークは実装済みのチェックに合格したことを示しますが、実行時の正しさを証明するものではありません。

**検証対象**:
- VirtualService
- DestinationRule
- Gateway
- ServiceEntry
- Sidecar
- PeerAuthentication
- RequestAuthentication
- AuthorizationPolicy
- Telemetry

**検証レベル**:

| アイコン | レベル | 説明 |
|------|-------|-------------|
| ✅ | 有効 | 利用可能なチェックに合格 |
| ⚠️ | 警告 | 潜在的な問題（ベストプラクティスへの違反） |
| ❌ | エラー | 設定エラーを検出。API の受付自体は成功する場合がある |

**検証例: KIA1107、Subset が見つからない**

名前空間 `default` では、短縮ホスト名 `reviews` は `reviews.default.svc.cluster.local` に解決されます。この2つの形式を単独で使用しても、ホスト名の不一致にはなりません。KIA0101 は、AuthorizationPolicy で参照された名前空間が見つからなかったことを意味します。次の例は、`v1` だけを定義しながら `v2` にルーティングする、意図的に誤った構成です。

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: reviews
  namespace: default
spec:
  hosts:
  - reviews.default.svc.cluster.local
  http:
  - route:
    - destination:
        host: reviews.default.svc.cluster.local
        subset: v2
---
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: reviews
  namespace: default
spec:
  host: reviews.default.svc.cluster.local
  subsets:
  - name: v1
    labels:
      version: v1
```

参照する subset を定義して一致する Service エンドポイントをデプロイするか、既存の意図した subset にルーティングしてください。Bookinfo の両方のバージョンが存在することを前提にすると、次の DestinationRule で両方のラベルを指定できます。

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: reviews
  namespace: default
spec:
  host: reviews.default.svc.cluster.local
  subsets:
  - name: v1
    labels:
      version: v1
  - name: v2
    labels:
      version: v2
```

Kubernetes は意味的に誤ったルーティングを含むマニフェストを受け付ける場合があるため、設定の警告／エラーと API 受付の失敗は同じではありません。

#### 6. セキュリティ

**mTLS 状態の確認**

グラフのセキュリティインジケーターを、選択したトラフィック時間枠および実効的な PeerAuthentication と併せて使用してください。mTLS トラフィックが観測されたからといって、平文通信が禁止されているとは限りません。観測期間中、PERMISSIVE であってもすべての通信が暗号化されている可能性があります。トラフィック／テレメトリーがないことは、Service が安全である証拠にはなりません。また、ポリシーのラベルだけでは、認可が有効に働いていることは確認できません。設定を確認し、許可／拒否されるトラフィックをテストしてください。

**セキュリティダッシュボード**:
- 名前空間ごとの mTLS 状態
- PeerAuthentication ポリシーの適用状況
- AuthorizationPolicy の効果

#### 7. 分散トレーシングとの連携

Kiali は Jaeger と連携し、サービングラフから直接トレースを表示します。

**使用方法**:
1. グラフの Service ノードをクリック
2. 「View Traces」リンクをクリック
3. Jaeger UI に自動的に移動し、その Service のトレースを表示

**トレースの詳細**:
- スパンの所要時間（各 Service の処理時間）
- 計装されたスパンの属性／イベント（ヘッダーは自動では取得されません）
- エラーの詳細
- Service の依存関係マップ

### Kiali の高度な機能

#### トラフィックシフトの可視化

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: reviews-canary
  namespace: default
spec:
  hosts:
  - reviews.default.svc.cluster.local
  http:
  - route:
    - destination:
        host: reviews.default.svc.cluster.local
        subset: v1
      weight: 90
    - destination:
        host: reviews.default.svc.cluster.local
        subset: v2
      weight: 10
---
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: reviews
  namespace: default
spec:
  host: reviews.default.svc.cluster.local
  subsets:
  - name: v1
    labels:
      version: v1
  - name: v2
    labels:
      version: v2
```

設定された重みは 90/10 です。Kiali は選択した時間枠の観測リクエストレートを表示します。サンプリングのばらつき、エラー、ルーティング条件によって、観測される比率が異なることがあります。この例では、両方の subset に一致するエンドポイントがあることを前提としています。

**カナリアデプロイの監視**:
- バージョン別の観測リクエストレートと設定済みの 90/10 の重みを比較
- バージョン別のエラーレートを比較
- バージョン別の応答時間（P50、P95、P99）
- リアルタイムのトラフィックアニメーションで分配を確認

#### 名前空間の分離とアクセス制御

これは同じ Kiali インスタンスに対する代替セレクター設定であり、追加の重複デプロイではありません。クラスタ全体へのアクセスを無効にすると、サーバーのアクセスは `team-a` と自身のコントロールプレーン名前空間に制限されます。ユーザー RBAC も引き続き適用されます。OpenID の設定は別途必要な認証作業です。また、カスタムの `/auth` プレフィックスを設定しない限り、最近の Keycloak では `/realms/...` がデフォルトです。

```yaml
apiVersion: kiali.io/v1alpha1
kind: Kiali
metadata:
  name: kiali
  namespace: istio-system
spec:
  deployment:
    cluster_wide_access: false
    discovery_selectors:
      default:
      - matchLabels:
          kubernetes.io/metadata.name: team-a
    view_only_mode: true
    replicas: 1
    resources:
      requests:
        cpu: 100m
        memory: 256Mi
      limits:
        cpu: 500m
        memory: 1Gi
  auth:
    strategy: token
```

## Grafana ダッシュボード

### Istio 公式ダッシュボード

以下のカタログは、ダッシュボード名だけでなく、ダウンロードした **Istio 1.31.0 の各リビジョン**と照合しています。インストール済みの Istio リリースに対応するリビジョンを選び、インポート時に Prometheus データソースを割り当ててください。ダッシュボードの最新リビジョンが古いメッシュと自動的に互換になるわけではありません。

| ダッシュボード | ID | 検証済みリビジョン | 対象範囲 |
|---|---:|---:|---|
| Istio Mesh | 7639 | 330 | 全体のトラフィック、成功／4xx／5xx、Workload の概要、コンポーネントのバージョン |
| Istio Service | 7636 | 329 | クライアント／サーバーの量、所要時間、サイズ、TCP トラフィック、送信元／宛先 Workload |
| Istio Workload | 7630 | 330 | Workload のインバウンド／アウトバウンド HTTP および TCP メトリクス |
| Istio Performance | 11829 | 329 | プロキシ／istiod の vCPU、メモリ、ディスク、データレート、goroutine |
| Istio Control Plane | 7645 | 329 | リソース、xDS のプッシュ／エラー／所要時間、検証、インジェクション Webhook |
| Istio Wasm Extension | 13277 | 287 | Wasm VM／ランタイム／キャッシュ／リモート読み込みの状態 |
| Istio Ztunnel | 21306 | 97 | Ambient の L4 接続、バイト数、DNS、xDS、プロセスリソース |

Service ダッシュボードの `service` 変数は Service のホスト名です。また、リビジョン 1.31 では汎用の `namespace` 変数ではなく、`srcns`／`dstns` フィルターが使われます。Workload ダッシュボードには `namespace` と `workload` があります。ディープリンクを設定する前に、ダウンロードしたリビジョンの変数を確認してください。ID 7636、11829、13277 は、それぞれ **Service、Performance、Wasm** であり、Workload、汎用 Mesh、Gateway ではありません。

Grafana のダッシュボード UI からインポートし、データソースを選択してください。新規のテスト環境では、Istio の固定バージョン指定された `samples/addons/grafana.yaml` にダッシュボードが含まれています。このサンプルは本番向けに強化されたものではありません。既存のデプロイでは、2つ目の Grafana をインストールせず、ドキュメントに記載されたプロビジョニング方式を使用してください。

### コミュニティ版 Loki ダッシュボード 14876

確認済みカタログのエントリーは、リビジョン 3 の **Grafana Loki Dashboard for Istio Service Mesh** です。特定の Envoy テキスト形式に対する `pattern` パーサーを使用し、`status_code` と `req_id`、およびデータソース／ラベル／job／instance の変数を備えています。パネルには、リクエスト／ステータスの数、バイト数、最近のリクエスト、所要時間、訪問者／パス／ユーザーエージェントの概要が含まれます。mTLS セキュリティを証明するものではなく、以前ここで主張されていたすべてのパネルを提供するものでもありません。

```bash
curl -fL -o istio-loki-dashboard.json \
  https://grafana.com/api/dashboards/14876/revisions/3/download
```

ファイルを確認してから、UI でインポートし、Loki データソースを割り当ててください。ラベル付き ConfigMap を作成しても、データソースの入力は解決されず、ダッシュボードローダーもインストールされません。このコミュニティ版リビジョンは、このガイドの JSON プロバイダー／Alloy ラベルとは直接互換性がありません。その形式には[ロギングの章で検証済みのダッシュボードとクエリ](03-logging.md)を使用するか、パーサー、フィールド、ラベルを明示的に調整してください。ログから導出した統計値は、保持されているログの内容を示すものであり、フィルタリング／サンプリングによる偏りが生じることがあります。

### メトリクスのアラートルール

以下は Grafana で管理するアラート設定ではなく、**Prometheus Operator の PrometheusRule** です。Grafana 管理のルールでは、query-data／condition／UID フィールドを使用します。その方式を選ぶ場合は、Grafana で設定し、サポートされている形式をエクスポートしてください。以下の Operator は `istio-system` 内のルールを選択します。しきい値は SLO とトラフィック量に合わせて調整する例です。HTTP 5xx は gRPC／アプリケーションの障害を定義するすべての条件を網羅するものではありません。

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: istio-alerts
  namespace: istio-system
spec:
  groups:
  - name: istio-service-alerts
    rules:
    - alert: HighErrorRate
      expr: sum by (destination_service_name, destination_service_namespace) (rate(istio_requests_total{reporter="destination",response_code=~"5.."}[5m]))
        / sum by (destination_service_name, destination_service_namespace) (rate(istio_requests_total{reporter="destination"}[5m]))
        > 0.05
      for: 2m
      labels:
        severity: warning
      annotations:
        summary: High HTTP error fraction for {{ $labels.destination_service_name }}
        description: Error fraction is {{ $value | humanizePercentage }}
    - alert: HighLatency
      expr: histogram_quantile(0.95, sum by (destination_service_name, destination_service_namespace,
        le) (rate(istio_request_duration_milliseconds_bucket{reporter="destination"}[5m]))) > 1000
      for: 5m
      labels:
        severity: warning
      annotations:
        summary: P95 HTTP duration exceeds1000ms
    - alert: UpstreamOverflow
      expr: sum by (destination_service_name, destination_service_namespace) (rate(istio_requests_total{response_flags=~".*UO.*",reporter="source"}[5m]))
        > 0
      for: 1m
      labels:
        severity: warning
      annotations:
        summary: Source proxy reports upstream overflow
    - alert: PlaintextMeshTraffic
      expr: sum by (source_workload, source_workload_namespace, destination_workload, destination_workload_namespace)
        (rate(istio_requests_total{connection_security_policy="none",reporter="destination"}[5m])) > 0
      for: 5m
      labels:
        severity: warning
      annotations:
        summary: Observed plaintext traffic; inspect intended PeerAuthentication
```

エラー式は引き続き比率なので、`humanizePercentage` で正しくパーセント表示されます。宛先に到達しない可能性のある上流のオーバーフローには、送信元側のレポートを使用します。平文のメトリクスがないことは、STRICT による強制の証拠にはなりません。

## Prometheus

### Prometheus Operator のラボ用設定

この例では、互換性のある Prometheus Operator／CRD が別途インストール済みであり、EKS の EC2 ノードに使用可能な `gp3` StorageClass があること（別のプラットフォームでは適切なクラスがあること）を前提としています。Operator のインストール、EBS のプロビジョニング、本番用のストレージ／HA 設計の設定は行いません。メモリ／CPU／ストレージの値は説明用です。これか既存の Prometheus デプロイのいずれかを使用し、スクレイプスタックを重複させないでください。

以下の ServiceMonitor、PodMonitor、PrometheusRule セレクターは、デフォルトではこの CR の名前空間にある対応するリソースすべてに一致します。そのため、古い例でラベルが一致していなかった[メトリクスの章](01-metrics.md)のモニターも含まれます。モニターリソースの選択と、各モニターが検出する Workload の名前空間は別々の設定です。以下の RBAC は Kubernetes のターゲット検出用です。追加のスクレイプ方式では異なる権限が必要になる場合があります。

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus-istio
  namespace: istio-system
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: prometheus-istio-discovery
rules:
- apiGroups:
  - ''
  resources:
  - services
  - endpoints
  - pods
  verbs:
  - get
  - list
  - watch
- apiGroups:
  - discovery.k8s.io
  resources:
  - endpointslices
  verbs:
  - get
  - list
  - watch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: prometheus-istio-discovery
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: prometheus-istio-discovery
subjects:
- kind: ServiceAccount
  name: prometheus-istio
  namespace: istio-system
---
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: istio
  namespace: istio-system
spec:
  replicas: 1
  retention: 15d
  retentionSize: 50GB
  serviceAccountName: prometheus-istio
  podMetadata:
    labels:
      monitoring-stack: istio
  serviceMonitorSelector: {}
  podMonitorSelector: {}
  ruleSelector: {}
  resources:
    requests:
      cpu: 1000m
      memory: 4Gi
    limits:
      cpu: 2000m
      memory: 8Gi
  storage:
    volumeClaimTemplate:
      spec:
        accessModes:
        - ReadWriteOnce
        resources:
          requests:
            storage: 100Gi
        storageClassName: gp3
---
apiVersion: v1
kind: Service
metadata:
  name: prometheus
  namespace: istio-system
spec:
  selector:
    monitoring-stack: istio
  ports:
  - name: http
    port: 9090
    targetPort: 9090
  type: ClusterIP
```

長期ストレージには、保存先をデプロイしてセキュリティを確保した後で、remote-write ブロックをマージしてください。以下の URL は `observability` 内の VictoriaMetrics Service を前提としています。実際のバックエンドに合わせて調整してください。Prometheus のレプリカを2つにすると、同じターゲットをスクレイプするため、リモートストレージには意図的な HA／重複排除の設計とレプリカラベルが必要です。単に `replicas` を 2 に変更しても、リモートのメトリクスを正しく合算できるわけではありません。対象環境で永続性、障害時の動作、容量を検証してください。

```yaml
spec:
  remoteWrite:
  - url: http://victoria-metrics.observability.svc.cluster.local:8428/api/v1/write
    queueConfig:
      capacity: 10000
      maxShards: 5
      minShards: 1
      maxSamplesPerSend: 5000
```

### Prometheus のクエリ例

#### ゴールデンシグナル

レイテンシの単位はミリ秒です。飽和度の例では、アクティブな接続数とサーキットブレーカーの状態を示すゲージを使用しています。利用率を自動的に算出する分母となる標準の `cx_max` メトリクスはありません。

```promql
# 1. Latency
histogram_quantile(0.95,
  sum(rate(istio_request_duration_milliseconds_bucket{
    reporter="destination"
  }[5m])) by (destination_service_name, destination_service_namespace, le)
)

# 2. Traffic
sum(rate(istio_requests_total{reporter="destination"}[1m])) by (destination_service_name, destination_service_namespace)

# 3. Errors (error rate)
sum(rate(istio_requests_total{response_code=~"5..", reporter="destination"}[5m])) by (destination_service_name, destination_service_namespace)
/
sum(rate(istio_requests_total{reporter="destination"}[5m])) by (destination_service_name, destination_service_namespace)
* 100

# 4. Saturation
envoy_cluster_upstream_cx_active
envoy_cluster_circuit_breakers_default_cx_open
```

## カスタムダッシュボードの作成

### Grafana ダッシュボード JSON テンプレート

これは、インポート／ファイルプロビジョニング用の従来形式のダッシュボードオブジェクトです。既存の `prometheus` データソース UID を指定してください。各パネルは名前空間と Service でフィルターします。送信元別のテーブルでは、送信元の名前空間も維持します。

```json
{
  "title": "Custom Istio Service Dashboard",
  "tags": [
    "istio",
    "custom"
  ],
  "timezone": "browser",
  "version": 1,
  "panels": [
    {
      "id": 1,
      "title": "Request Rate",
      "type": "timeseries",
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 0
      },
      "targets": [
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\"}[5m])) by (response_code)",
          "legendFormat": "{{ response_code }}",
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "palette-classic"
          },
          "custom": {
            "drawStyle": "line",
            "lineInterpolation": "linear",
            "fillOpacity": 10
          },
          "unit": "reqps"
        }
      },
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    },
    {
      "id": 2,
      "title": "P95 Latency",
      "type": "gauge",
      "gridPos": {
        "h": 8,
        "w": 6,
        "x": 12,
        "y": 0
      },
      "targets": [
        {
          "expr": "histogram_quantile(0.95, sum(rate(istio_request_duration_milliseconds_bucket{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\"}[5m])) by (le))",
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "ms",
          "thresholds": {
            "mode": "absolute",
            "steps": [
              {
                "value": 0,
                "color": "green"
              },
              {
                "value": 500,
                "color": "yellow"
              },
              {
                "value": 1000,
                "color": "red"
              }
            ]
          },
          "max": 2000
        }
      },
      "options": {
        "showThresholdLabels": true,
        "showThresholdMarkers": true
      },
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    },
    {
      "id": 3,
      "title": "Error Rate",
      "type": "stat",
      "gridPos": {
        "h": 8,
        "w": 6,
        "x": 18,
        "y": 0
      },
      "targets": [
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\", response_code=~\"5..\"}[5m])) / sum(rate(istio_requests_total{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\"}[5m])) * 100",
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "percent",
          "thresholds": {
            "mode": "absolute",
            "steps": [
              {
                "value": 0,
                "color": "green"
              },
              {
                "value": 1,
                "color": "yellow"
              },
              {
                "value": 5,
                "color": "red"
              }
            ]
          }
        }
      },
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    },
    {
      "id": 4,
      "title": "Request by Source",
      "type": "table",
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 8
      },
      "targets": [
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\"}[5m])) by (source_workload, source_workload_namespace, response_code)",
          "format": "table",
          "instant": true,
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "transformations": [
        {
          "id": "organize",
          "options": {
            "excludeByName": {
              "Time": true
            },
            "indexByName": {
              "source_workload": 0,
              "response_code": 1,
              "Value": 2
            },
            "renameByName": {
              "source_workload": "Source",
              "response_code": "Code",
              "Value": "RPS"
            }
          }
        }
      ],
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    },
    {
      "id": 5,
      "title": "Upstream Overflow and Retry Exhaustion",
      "type": "timeseries",
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 12,
        "y": 8
      },
      "targets": [
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"source\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\", response_flags=~\".*UO.*\"}[5m]))",
          "legendFormat": "Upstream overflow",
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        },
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"source\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\", response_flags=~\".*URX.*\"}[5m]))",
          "legendFormat": "Retry/connect attempts exhausted",
          "refId": "B",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    }
  ],
  "templating": {
    "list": [
      {
        "name": "namespace",
        "type": "query",
        "query": "label_values(istio_requests_total, destination_service_namespace)",
        "datasource": {
          "type": "prometheus",
          "uid": "prometheus"
        },
        "current": {
          "selected": true,
          "text": "default",
          "value": "default"
        },
        "multi": false
      },
      {
        "name": "service",
        "type": "query",
        "query": "label_values(istio_requests_total{destination_service_namespace=\"$namespace\"}, destination_service_name)",
        "datasource": {
          "type": "prometheus",
          "uid": "prometheus"
        },
        "current": {},
        "multi": false
      }
    ]
  },
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "refresh": "30s",
  "uid": "custom-istio-service"
}
```

### ダッシュボードファイルのプロビジョニング

上記の JSON オブジェクト全体を `custom-istio-service.json` として保存してください。プロビジョニングするダッシュボードファイルに、省略記号や HTTP API 用の `{ "dashboard": ... }` ラッパーを含めないでください。

```bash
kubectl create configmap grafana-dashboard-custom-istio \
  --from-file=custom-istio-service.json -n observability \
  --dry-run=client -o yaml | kubectl apply -f -
```

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-istio-provider
  namespace: observability
data:
  istio.yaml: |
    apiVersion: 1
    providers:
    - name: istio
      orgId: 1
      folder: Istio
      type: file
      disableDeletion: false
      editable: false
      options:
        path: /var/lib/grafana/istio-dashboards
```

既存の Grafana Deployment／Helm values にこれらのマウントを追加し、イメージ、認証情報、ストレージ、プローブ、その他のコンテナを維持してください。コンテナ名は実際の Deployment と一致させる必要があります。`subPath` でマウントされたプロバイダーファイルを変更する場合は、制御された Pod のロールアウトが必要です。すでに設定済みのダッシュボードサイドカーを使用している場合は、チャートの設定に従ってください。`grafana_dashboard` ラベルだけでは、ローダーはインストールも設定もされません。

```yaml
spec:
  template:
    spec:
      containers:
      - name: grafana
        volumeMounts:
        - name: istio-dashboards
          mountPath: /var/lib/grafana/istio-dashboards
          readOnly: true
        - name: istio-provider
          mountPath: /etc/grafana/provisioning/dashboards/istio.yaml
          subPath: istio.yaml
          readOnly: true
      volumes:
      - name: istio-dashboards
        configMap:
          name: grafana-dashboard-custom-istio
      - name: istio-provider
        configMap:
          name: grafana-istio-provider
```

## ダッシュボードの連携

### Kiali → Grafana およびトレースへのリンク

以下は、前述の例に追加する任意の Kiali CR フラグメントです。`internal_url` は Kiali サーバーから到達可能である必要があります。`external_url` はユーザーのブラウザーから到達可能である必要があります。Kiali は Grafana の API に認証し、正確なダッシュボード名を見つけられなければなりません。Kiali がサポートする Secret 参照を使用して認証情報を設定し、該当する場合はプライベート CA を信頼するようにしてください。このフラグメントでは、認証情報もパブリックエンドポイントも作成しません。

```yaml
spec:
  external_services:
    grafana:
      enabled: true
      internal_url: http://grafana.observability.svc.cluster.local:3000
      external_url: https://grafana.example.com
      datasource_uid: prometheus
      dashboards:
      - name: Istio Service Dashboard
        variables:
          datasource: var-datasource
          service: var-service
      - name: Istio Workload Dashboard
        variables:
          datasource: var-datasource
          namespace: var-namespace
          workload: var-workload
```

トレーシングの章で説明した Jaeger HTTP クエリエンドポイントでは、現在の設定は `external_services.tracing` の下に置き、ポート 16686 には `use_grpc: false` を指定します。有効にする前に、バックエンド／API の互換性と認証を検証してください。OAuth2 の注入がサポートされるのは HTTP トランスポートのみです。Jaeger と Tempo の連携は、任意の個別設定です。Kiali のカスタムダッシュボードには専用のスキーマがあります。Grafana JSON を `external_services.custom_dashboards` リストに挿入することはできません。

```yaml
spec:
  external_services:
    tracing:
      enabled: true
      provider: jaeger
      internal_url: http://jaeger-query.observability.svc.cluster.local:16686
      external_url: https://jaeger.example.com
      use_grpc: false
```

### Grafana → Jaeger のリンク

既存の Prometheus データソースに exemplar のマッピングを追加します。名前は実際の exemplar ラベル（通常は `trace_id`）と一致している必要があります。また、`jaeger` は既存のデータソース UID でなければなりません。この設定によって exemplar が生成されるわけではありません。

```yaml
# Prometheus datasource configuration
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-datasources
data:
  prometheus.yaml: |
    apiVersion: 1
    datasources:
    - name: Prometheus
      type: prometheus
      jsonData:
        exemplarTraceIdDestinations:
        - datasourceUid: jaeger
          name: trace_id
```

### Loki → Tempo の連携

以下のフィールドを既存の Loki データソースに追加します。実際の `trace_id` ログフィールド、トレーシングの有効化、Tempo 内での同一トレースの保持が必要です。`request_id` はトレース ID ではありません。

```yaml
# Loki datasource configuration
apiVersion: 1
datasources:
- name: Loki
  type: loki
  jsonData:
    derivedFields:
    - datasourceUid: tempo
      matcherRegex: '"trace_id"\s*:\s*"([0-9a-fA-F]{32})"'
      name: TraceID
      url: '$${__value.raw}'
      urlDisplayLabel: 'View Trace'
```

## ベストプラクティス

### 1. ダッシュボードの整理

```
Grafana Folder Structure:
├── Istio/
│   ├── Overview/
│   │   ├── Istio Mesh Dashboard
│   │   └── Istio Control Plane Dashboard
│   ├── Services/
│   │   ├── Istio Service Dashboard
│   │   └── Custom Service Dashboards
│   ├── Workloads/
│   │   └── Istio Workload Dashboard
│   ├── Gateways/
│   │   └── Istio Gateway Dashboard
│   └── Logs/
│       ├── Loki Istio Dashboard (#14876)
│       └── Access Log Analysis
```

### 2. 変数の使用

すべてのダッシュボードで一貫した変数を使用します。

```json
{
  "templating": {
    "list": [
      {"name": "datasource", "type": "datasource"},
      {"name": "namespace", "type": "query"},
      {"name": "service", "type": "query"},
      {"name": "workload", "type": "query"},
      {"name": "interval", "type": "interval", "auto": true}
    ]
  }
}
```

### 3. アラート管理

- **段階的なアラート**: 重大（PagerDuty）→ 警告（Slack）→ 情報（メール）
- **アラートのグループ化**: Service、名前空間ごとにグループ化
- **抑制ルール**: メンテナンス中はアラートをミュート

### 4. パフォーマンスの最適化

```ini
# Grafana configuration
[dashboards]
min_refresh_interval = 10s

[panels]
disable_sanitize_html = false

[dataproxy]
timeout = 30
```

**クエリの最適化**:
- Recording Rules を使用して、頻繁に使うクエリを事前計算する
- Prometheus の rate の時間枠には `$__rate_interval` を使用する。`$__interval` はクエリのステップ／バケット化を制御する
- 1秒あたりのレートには `rate()`、期間内の合計には `increase()` を使用する。どちらもカウンターのリセットを考慮する

### 5. アクセス制御

これらの設定は匿名アクセス／サインアップを無効にし、デフォルトの Viewer 組織ロールを割り当てます。リソースごとの RBAC ポリシー全体を定義するものではありません。公開する前に、既存のデプロイの管理者認証情報を Kubernetes Secret と Grafana のドキュメントに記載された Secret の仕組みを使って設定してください。この ConfigMap だけではパスワードは設定されません。

```yaml
# Grafana authentication and default organization role
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-config
data:
  grafana.ini: |
    [auth]
    disable_login_form = false

    [auth.anonymous]
    enabled = false

    [auth.basic]
    enabled = true

    [users]
    allow_sign_up = false
    auto_assign_org = true
    auto_assign_org_role = Viewer

    [security]
    admin_user = admin
```

### 6. バックアップと復旧

プロビジョニングしたダッシュボード／データソースのファイルをバックアップし、UI で管理するダッシュボードは Grafana がサポートする UI／API を使ってエクスポートしてください。完全な復旧には、アプリケーション整合性を保つバックアップ手順で Grafana のデータベース、設定、プラグインも必要です。`grafana-cli admin export-dashboard` というコマンドはありません。

Prometheus のスナップショットには `promtool tsdb snapshot` ではなく、管理用 HTTP API を使用します。この API は、保護されたメンテナンス用エンドポイントで意図的に有効化する必要があります。対象の Prometheus Pod を localhost にポートフォワードした後、メンテナンス時には次のように実行できます。

```bash
curl -fsS -X POST http://localhost:9090/api/v1/admin/tsdb/snapshot
```

レスポンスには、サーバーのデータディレクトリ内にあるスナップショットのディレクトリが示されます。完成したスナップショットをバックアップ先にコピーしてください。同じディスク上のスナップショットは独立したバックアップではありません。復元、保持、remote-write からの復旧は、それぞれ別途検証してください。このドキュメントの監査では、バックアップ／デプロイ操作は実行していません。

## 参考資料

### 公式ドキュメント
- [Kiali ドキュメント](https://kiali.io/docs/)
- [Kiali の前提条件と Istio との互換性](https://kiali.io/docs/installation/installation-guide/prerequisites/)（2026年12月19日参照）
- [Istio オブザーバビリティ](https://istio.io/latest/docs/tasks/observability/)
- [Grafana ダッシュボード](https://grafana.com/grafana/dashboards/)
- [Prometheus Operator](https://prometheus-operator.dev/)

### コミュニティダッシュボード
- [Grafana Loki Dashboard for Istio（#14876）](https://grafana.com/grafana/dashboards/14876)
- [Istio Workload Dashboard（#7630）](https://grafana.com/grafana/dashboards/7630)
- [Istio Performance Dashboard（#11829）](https://grafana.com/grafana/dashboards/11829)
- [Istio Wasm Extension Dashboard（#13277）](https://grafana.com/grafana/dashboards/13277)

### 参考資料
- [Kiali のアーキテクチャ](https://kiali.io/docs/architecture/architecture/)
- [Grafana のベストプラクティス](https://grafana.com/docs/grafana/latest/best-practices/)
- [Prometheus のクエリ例](https://prometheus.io/docs/prometheus/latest/querying/examples/)
