# Istio のベストプラクティス

このドキュメントでは、本番環境で Istio を正常に運用するためのベストプラクティスと推奨事項を説明します。

## 目次

1. [パフォーマンスの最適化](#performance-optimization)
2. [セキュリティの強化](#security-hardening)
3. [運用ガイド](#operations-guide)
4. [監視と可観測性](#monitoring-and-observability)
5. [本番環境チェックリスト](#production-checklist)

2026年9月11日時点で、Istio 1.31向けにレビュー済みです。カナリアアップグレードの例は、2026年12月19日に1.31.6から1.32.2へ変更されましたが、再実行されていません。`IstioOperator` の抜粋は `istioctl install -f` に渡す入力であり、kubectlで適用する Kubernetes リソースではありません。既存のインストール設定にマージしてください。Helmを使う場合は、同等のチャート値を使用してください。ほとんどの例はサイドカーを想定しています。アンビエントでは、waypoint/Gateway APIポリシーを使用してください。リソース設定とロールアウト期間は、負荷をかけて検証するための出発点です。

## パフォーマンスの最適化

### 1. コントロールプレーンのリソース最適化

```yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  components:
    pilot:
      k8s:
        resources:
          requests:
            cpu: 500m
            memory: 2Gi
          limits:
            cpu: 1000m
            memory: 4Gi
        hpaSpec:
          minReplicas: 2
          maxReplicas: 5
          metrics:
          - type: Resource
            resource:
              name: cpu
              target:
                type: Utilization
                averageUtilization: 80
```

**推奨事項**:
- Istiodは少なくとも2レプリカにする
- CPU: クラスターの規模に応じて調整する
- メモリ: サービス数／プロキシ数、設定サイズ、更新頻度を測定する。サービスごとの固定計算式はありません

### 2. データプレーンのリソース最適化

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: myapp
  labels:
    sidecar.istio.io/inject: "true"
  annotations:
    # Sidecar resource optimization
    sidecar.istio.io/proxyCPU: "100m"
    sidecar.istio.io/proxyMemory: "128Mi"
    sidecar.istio.io/proxyCPULimit: "200m"
    sidecar.istio.io/proxyMemoryLimit: "256Mi"
spec:
  containers:
  - name: myapp
    image: myapp:latest
```

**推奨事項**:
- 通常のワークロード: CPU 100m、メモリ 128Mi
- 高トラフィックのワークロード: CPU 500m、メモリ 512Mi
- サイドカーの並行処理数: 通常は未設定のままにし、IstioがCPUリクエスト／制限に基づいてワーカースレッド数を決定するようにする

### 3. コネクションプールの最適化

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: optimized-pool
spec:
  host: myapp
  trafficPolicy:
    connectionPool:
      tcp:
        maxConnections: 100
        connectTimeout: 30ms
      http:
        http1MaxPendingRequests: 50
        http2MaxRequests: 100
        maxRequestsPerConnection: 0
        idleTimeout: 300s
```

**推奨事項**:
- `maxConnections`: ワークロードの同時接続数を考慮する
- `maxRequestsPerConnection`: 0は無制限を意味する。値を小さくすると接続の入れ替わりとTLSハンドシェイクが増える
- `idleTimeout`: 長時間接続を維持する必要がある場合は値を大きくする

### 4. ローカリティ負荷分散

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: locality-lb
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            "us-east-1/us-east-1a/*": 80  # Same AZ priority
            "us-east-1/us-east-1b/*": 20
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 5s
      baseEjectionTime: 30s
```

**メリット**:
- AZ間トラフィックを削減できる可能性がある。削減額はトラフィック分布と課金方式によって異なる
- ネットワークレイテンシの低減
- 外れ値検出と他のゾーンの正常なキャパシティを使ってフェイルオーバーを検証する

### 5. サイドカーのスコープ制限

```yaml
apiVersion: networking.istio.io/v1
kind: Sidecar
metadata:
  name: default
  namespace: default
spec:
  egress:
  - hosts:
    - "default/*"
    - "istio-system/*"
```

**メリット**:
- Envoy設定サイズの縮小
- メモリ使用量の削減
- 設定プッシュの高速化

## セキュリティの強化

### 1. 厳格なmTLSを適用する

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: default
  namespace: istio-system
spec:
  mtls:
    mode: STRICT  # STRICT recommended for production
```

**チェックリスト**:
- すべてのサービスにSTRICT mTLSを適用する
- 移行期間中のみPERMISSIVEを使用する
- PeerAuthenticationは、ワークロードへのインバウンドmTLSを制御します。外部HTTPS/TLSはServiceEntryで設定し、必要に応じてDestinationRuleでも設定してください。メッシュのmTLSをグローバルに無効化しないでください。

### 2. 認可ポリシー

```yaml
# Deny by default
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: deny-all
  namespace: default
spec: {}  # Deny all requests
---
# Allow specific
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: allow-frontend
  namespace: default
spec:
  selector:
    matchLabels:
      app: backend
  action: ALLOW
  rules:
  - from:
    - source:
        principals: ["cluster.local/ns/default/sa/frontend"]
```

**ベストプラクティス**:
- デフォルト拒否のポリシーを使用する
- 最小権限の原則を適用する
- ServiceAccountベースの認証を使用する
- Namespaceを分離する

### 3. エグレストラフィックの制御

```yaml
# Detect unregistered destinations; not an egress firewall
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  meshConfig:
    outboundTrafficPolicy:
      mode: REGISTRY_ONLY  # Known Kubernetes services and ServiceEntries
```

このServiceEntryは別途kubectlで適用してください。エグレス分離はネットワーク制御で強制してください。REGISTRY_ONLYはセキュリティ境界ではありません。

```yaml
# Allowed external services
apiVersion: networking.istio.io/v1
kind: ServiceEntry
metadata:
  name: external-api
spec:
  hosts:
  - api.external.com
  ports:
  - number: 443
    name: https
    protocol: HTTPS
  location: MESH_EXTERNAL
  resolution: DNS
```

### 4. JWT認証

```yaml
apiVersion: security.istio.io/v1
kind: RequestAuthentication
metadata:
  name: jwt-auth
spec:
  selector:
    matchLabels:
      app: api-service
  jwtRules:
  - issuer: "https://auth.example.com"
    jwksUri: "https://auth.example.com/.well-known/jwks.json"
---
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: require-jwt
spec:
  selector:
    matchLabels:
      app: api-service
  action: ALLOW
  rules:
  - when:
    - key: request.auth.claims[iss]
      values: ["https://auth.example.com"]
```

## 運用ガイド

### 1. デプロイ戦略

#### Istioを段階的に導入する

![可観測性のみを目的としたサイドカー注入から始まり、PERMISSIVE、次にSTRICTの相互TLSへと進み、高度なトラフィック管理機能を経て、全面導入に至る段階的なIstio導入手順のワークフロー。](../../.gitbook/assets/en-service-mesh-istio-best-practices-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-best-practices-0.html)

**フェーズ1: 可観測性（1～2週間）**
```bash
# Enable sidecar injection only
kubectl label namespace default istio-injection=enabled --overwrite
kubectl rollout restart deployment -n default

# Verify metrics, logs, traces
# Evaluate performance impact
```

**フェーズ2: mTLS PERMISSIVE（1～2週間）**
```yaml
# Enable PERMISSIVE mode
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: default
spec:
  mtls:
    mode: PERMISSIVE
```

**フェーズ3: mTLS STRICT（1週間）**
```yaml
# Switch to STRICT mode
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: default
spec:
  mtls:
    mode: STRICT
```

**フェーズ4: 高度な機能（継続的）**
- トラフィック管理（カナリア、サーキットブレーカー）
- 認可ポリシー
- レート制限

### 2. アップグレード戦略

#### カナリアアップグレード

インストールガイドに記載された、対象バージョン1.32.2のistioctlバイナリを使用してください。revision名を設定しても、イメージのバージョンは選択されません。この例では、1.30が2026年12月17日にサポート終了となったため、1.31の最新パッチである1.31.6からアップグレードします。既存のインストール設定を保持し、各段階をすべて検証する必要があります。デフォルトプロファイルではGatewayをインプレースでアップグレードできますが、そのロールアウトを明示的に計画してください。Helmで管理されているインストールでは、Helmのアップグレード手順を使用する必要があります。

```bash
# 1. Install new version Control Plane
istioctl install --set revision=1-32-2 -f existing-install.yaml

# 2. Move test namespace
kubectl label namespace test istio-injection- istio.io/rev=1-32-2 --overwrite
kubectl rollout restart deployment -n test

# 3. Move production after verification
kubectl label namespace prod istio-injection- istio.io/rev=1-32-2 --overwrite
kubectl rollout restart deployment -n prod

# 4. Remove previous version
istioctl proxy-status
# Only after every proxy/gateway has migrated; substitute the actual old revision
istioctl uninstall --revision=1-31-6
```

### 3. 高可用性

```yaml
# Control Plane HA
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  components:
    pilot:
      k8s:
        hpaSpec:
          minReplicas: 3
          maxReplicas: 5
        affinity:
          podAntiAffinity:
            preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: istiod
                topologyKey: topology.kubernetes.io/zone
```

**推奨事項**:
- Istiod: 最低3レプリカ
- AZ間に均等に分散する
- PodDisruptionBudgetを設定する

### 4. バックアップと復旧

```bash
# Preserve the versioned installation input in source control
cp existing-install.yaml istio-install-backup.yaml
# Snapshot mesh configuration; this does not include Secrets or Gateway API resources
kubectl get virtualservices.networking.istio.io,destinationrules.networking.istio.io,gateways.networking.istio.io,serviceentries.networking.istio.io,sidecars.networking.istio.io,workloadentries.networking.istio.io,workloadgroups.networking.istio.io,peerauthentications.security.istio.io,requestauthentications.security.istio.io,authorizationpolicies.security.istio.io,telemetries.telemetry.istio.io -A -o yaml > istio-config-backup.yaml

# Restore the matching Istio version and CRDs first, then declarative resources
istioctl install -f istio-install-backup.yaml
kubectl apply -f istio-config-backup.yaml
```

Helmを使ったインストールでは、代わりにチャートのバージョンと `helm get values <release> -n <namespace> -o yaml` の結果を保持してください。CA/TLS Secretは安全にバックアップし、使用中のGateway API、EnvoyFilter、WasmPluginリソースも含めてください。必要なNamespaceを再作成し、復元前に生成されたスナップショットを確認してください。

## 監視と可観測性

### 1. ゴールデンシグナル

```promql
# 1. Latency (P50, P95, P99)
histogram_quantile(0.95,
  sum(rate(istio_request_duration_milliseconds_bucket{reporter="destination"}[5m])) by (le)
)

# 2. Traffic (Request count)
sum(rate(istio_requests_total{reporter="destination"}[5m]))

# 3. Errors (Error rate)
sum(rate(istio_requests_total{reporter="destination",response_code=~"5.."}[5m]))
/
sum(rate(istio_requests_total{reporter="destination"}[5m]))

# 4. Saturation (Resource utilization)
sum(rate(container_cpu_usage_seconds_total{container="istio-proxy"}[5m]))
```

### 2. コントロールプレーンの監視

```promql
# Pilot configuration push time
histogram_quantile(0.95, sum(rate(pilot_proxy_convergence_time_bucket[5m])) by (le))

# xDS connection count
pilot_xds

# Memory usage
process_resident_memory_bytes{job="istiod"}
```

### 3. データプレーンの監視

これらのEnvoy統計情報がプロキシの統計マッチャーで有効になっていることを確認してください。スクレイプジョブのラベルは設定によって異なります。以下の例では `job="istiod"` を想定しています。`up` アラートで検出できるのはスクレイプの可用性であり、すべてのレディネス障害ではありません。

```promql
# Envoy connection count
envoy_cluster_upstream_cx_active

# Circuit Breaker open
envoy_cluster_circuit_breakers_default_rq_open

# Outlier Detection
envoy_cluster_outlier_detection_ejections_active
```

### 4. アラートルール

```yaml
groups:
- name: istio
  rules:
  # High error rate
  - alert: HighErrorRate
    expr: |
      (sum(rate(istio_requests_total{reporter="destination",response_code=~"5.."}[5m]))
      /
      sum(rate(istio_requests_total{reporter="destination"}[5m]))) > 0.05
    for: 5m
    labels:
      severity: warning
    annotations:
      summary: "High error rate detected"

  # High latency
  - alert: HighLatency
    expr: |
      histogram_quantile(0.95,
        sum(rate(istio_request_duration_milliseconds_bucket{reporter="destination"}[5m])) by (le)
      ) > 1000
    for: 5m
    labels:
      severity: warning
    annotations:
      summary: "High latency detected (P95 > 1s)"

  # Pilot not ready
  - alert: IstiodScrapeUnavailable
    expr: up{job="istiod"} == 0 or absent(up{job="istiod"})
    for: 5m
    labels:
      severity: critical
    annotations:
      summary: "Istiod scrape target is unavailable"
```

## 本番環境チェックリスト

### インストール前

- [ ] Istio/Kubernetes/EKSのサポート期間が重なっていることを確認する（1.32の例: 2026年12月19日時点で、Istioは1.33～1.37、EKS標準サポートは1.35～1.37）
- [ ] Istioのバージョンを選択する（安定版を推奨）
- [ ] 必要なリソースを算出する
- [ ] ネットワークポリシーを確認する
- [ ] バックアップと復旧の計画を立てる

### インストール

- [ ] 本番環境向けプロファイルを使用する
- [ ] コントロールプレーンの高可用性を設定する（レプリカ >= 3）
- [ ] リソース制限を設定する
- [ ] PodDisruptionBudgetを設定する
- [ ] 監視スタックを準備する

### セキュリティ

- [ ] mTLS STRICTモードを有効にする
- [ ] 認可ポリシーを適用する
- [ ] エグレストラフィックを制御する
- [ ] JWT認証を設定する（必要な場合）
- [ ] Network Policyを統合する

### トラフィック管理

- [ ] VirtualServiceを設定する
- [ ] DestinationRuleを設定する
- [ ] サーキットブレーカーを設定する
- [ ] リトライ／タイムアウトを設定する
- [ ] レート制限を設定する

### 可観測性

- [ ] Prometheusを統合する
- [ ] Grafanaダッシュボードを設定する
- [ ] Jaeger/Zipkinトレーシングを設定する
- [ ] Kialiをインストールする
- [ ] アラートルールを設定する

### 運用

- [ ] アップグレード計画を立てる
- [ ] バックアップを自動化する
- [ ] ドキュメントを整備する
- [ ] オンコールガイドを作成する
- [ ] ランブックを準備する

### パフォーマンス

- [ ] サイドカーのリソースを最適化する
- [ ] コネクションプールを調整する
- [ ] ローカリティ負荷分散を設定する
- [ ] サイドカーのスコープを制限する
- [ ] パフォーマンステストを実施する

### テスト

- [ ] 機能テスト
- [ ] パフォーマンステスト
- [ ] 災害復旧テスト
- [ ] カオスエンジニアリング
- [ ] アップグレードシナリオのテスト

## よくあるアンチパターン

### 避けるべきこと

1. **すべてを一度に導入する**
   ```
   Don't enable all Istio features on Day 1
   Do add features gradually (Observability -> Security -> Traffic Management)
   ```

2. **リソース制限を設定しない**
   ```yaml
   Don't leave Sidecar without resource limits
   Do set appropriate requests/limits
   ```

3. **PERMISSIVEモードを長期間使用する**
   ```
   Don't keep using PERMISSIVE
   Do transition to STRICT quickly
   ```

4. **ワイルドカードマッチを乱用する**
   ```yaml
   Don't: hosts: ["*"]  # All services
   Do: hosts: ["myapp.default.svc.cluster.local"]  # Explicit
   ```

5. **監視せずにデプロイする**
   ```
   Don't deploy to production without checking metrics
   Do require Golden Signals monitoring
   ```

## コストの最適化

- 測定したサイドカーのリソースリクエストを、ztunnelと、必要な場合はwaypointのキャパシティと比較してください。Pod数だけでは、一定の削減率を示すことはできません。
- AZ間のバイト数を測定し、実際の通信経路に対する最新のAWSリージョン別料金を使用してください。ローカリティの重み付けを、普遍的な課金削減率に直接換算することはできません。
- 不要なプロキシ設定の範囲を絞り、実際の負荷を代表する条件下でメモリ使用量とプッシュ時間の変化を測定してください。

## 参考資料

### 公式ドキュメント
- [Istioのベストプラクティス](https://istio.io/latest/docs/ops/best-practices/)
- [パフォーマンスとスケーラビリティ](https://istio.io/latest/docs/ops/deployment/performance-and-scalability/)
- [セキュリティのベストプラクティス](https://istio.io/latest/docs/ops/best-practices/security/)

### コミュニティ
- [Istioコミュニティ](https://istio.io/latest/get-involved/)
- [Istio Slack](https://slack.istio.io/)
- [GitHubのIssue](https://github.com/istio/istio/issues)

### その他のリソース
- [Istioデプロイのベストプラクティス](https://istio.io/latest/docs/ops/best-practices/deployment/)
- [Istioトラフィック管理のベストプラクティス](https://istio.io/latest/docs/ops/best-practices/traffic-management/)

- [カナリアアップグレード](https://istio.io/latest/docs/setup/upgrade/canary/)
- [IstioOperatorのオプション](https://istio.io/latest/docs/reference/config/istio.operator.v1alpha1/)
- [グローバルメッシュのオプション](https://istio.io/latest/docs/reference/config/istio.mesh.v1alpha1/)
- [Istio xDSメトリクスの定義（1.32.2）](https://raw.githubusercontent.com/istio/istio/1.32.2/pilot/pkg/xds/monitoring.go)（2026年12月19日閲覧）
- [ローカリティフェイルオーバー](https://istio.io/latest/docs/tasks/traffic-management/locality-load-balancing/failover/)
- [Envoy統計情報](https://istio.io/latest/docs/ops/configuration/telemetry/envoy-stats/)
- [Sidecar](https://istio.io/latest/docs/reference/config/networking/sidecar/)
- [サポート対象リリース](https://istio.io/latest/docs/releases/supported-releases/)
