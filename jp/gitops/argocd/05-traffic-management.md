# ArgoCD トラフィック管理

> **レビュー対象**: Argo CD 3.5.2、Argo Rollouts 1.10.2、Helm chart 2.43.12（Rollouts と chart は 1.10.0 と 2.43.6 から更新。例は再実行していません）
> **最終更新日**: 2026年12月19日

## 目次
- [Argo Rollouts の概要](#argo-rollouts-overview)
- [インストール](#installation)
- [Blue-Green デプロイ](#blue-green-deployments)
- [Canary デプロイ](#canary-deployments)
- [分析と検証](#analysis-and-verification)
- [Ingress との統合](#ingress-integration)
- [ロールバック戦略](#rollback-strategies)
- [Experiment](#experiments)
- [通知](#notifications)

## Argo Rollouts の概要

Argo Rollouts は、Blue-Green デプロイ、Canary デプロイ、段階的デリバリー機能など、高度なデプロイ機能を提供する Kubernetes コントローラーです。

### Argo Rollouts を使う理由

Kubernetes Deployment がサポートするのは RollingUpdate と Recreate、および一時停止／再開です。この表では、組み込みコントローラーの動作を比較しています。追加のコントローラーや複数の Deployment を使えば、ほかのパターンも実装できます。

| 機能 | K8s Deployment | Argo Rollouts |
|---------|----------------|---------------|
| ローリングアップデート | 対応 | 対応 |
| Blue-Green | 非対応 | 対応 |
| Canary | 非対応 | 対応 |
| トラフィック分割 | 非対応 | 対応 |
| 自動ロールバック | 非対応 | 対応 |
| 分析／検証 | 非対応 | 対応 |
| 一時停止／再開 | 対応 | 対応 |
| Experiment | 非対応 | 対応 |

### アーキテクチャ

![Argo Rollouts コントローラーが Blue-Green、Canary、Experiment の各戦略を実行し、Ingress コントローラーとサービスメッシュを通じてトラフィックを切り替え、分析プロバイダーに問い合わせる。分析結果に基づいてロールアウトを進める、中止する、または一時停止する。](../../.gitbook/assets/en-gitops-argocd-05-traffic-management-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-05-traffic-management-0.html)

## インストール

### Argo Rollouts コントローラーをインストールする

```bash
set -euo pipefail
ROLLOUTS_VERSION=v1.10.2
kubectl create namespace argo-rollouts --dry-run=client -o yaml | kubectl apply -f -
kubectl apply --server-side -n argo-rollouts \
  -f "https://github.com/argoproj/argo-rollouts/releases/download/${ROLLOUTS_VERSION}/install.yaml"
kubectl rollout status deployment/argo-rollouts -n argo-rollouts --timeout=180s
```

### kubectl プラグインをインストールする

```bash
set -euo pipefail
ROLLOUTS_VERSION=v1.10.2
case "$(uname -s)" in
  Linux) plugin_os=linux ;;
  Darwin) plugin_os=darwin ;;
  *) echo "Use the Windows release asset for Windows" >&2; exit 1 ;;
esac
case "$(uname -m)" in
  x86_64) plugin_arch=amd64 ;;
  aarch64|arm64) plugin_arch=arm64 ;;
  *) echo "Unsupported architecture" >&2; exit 1 ;;
esac
plugin_asset="kubectl-argo-rollouts-${plugin_os}-${plugin_arch}"
plugin_dir="$(mktemp -d)"
trap 'rm -rf "$plugin_dir"' EXIT
plugin_base="https://github.com/argoproj/argo-rollouts/releases/download/${ROLLOUTS_VERSION}"
curl --fail --location --retry 3 "$plugin_base/$plugin_asset" -o "$plugin_dir/$plugin_asset"
curl --fail --location --retry 3 "$plugin_base/argo-rollouts-checksums.txt" -o "$plugin_dir/checksums.txt"
awk -v artifact="$plugin_asset" '$2 == artifact { print }' "$plugin_dir/checksums.txt" > "$plugin_dir/selected.sha256"
test -s "$plugin_dir/selected.sha256"
(
  cd "$plugin_dir"
  if [ "$plugin_os" = darwin ]; then
    shasum -a 256 -c selected.sha256
  else
    sha256sum -c selected.sha256
  fi
)
install -d "$HOME/.local/bin"
install -m 0755 "$plugin_dir/$plugin_asset" "$HOME/.local/bin/kubectl-argo-rollouts"
export PATH="$HOME/.local/bin:$PATH"
kubectl argo rollouts version
```

### Helm を使ってインストールする

コントローラーの所有権を管理する方法として、上記のマニフェストによるインストールか Helm のどちらかを選択してください。これらの設定を `rollouts-values.yaml` として保存します。`AWS_REGION` は CloudWatch に問い合わせる **Rollouts コントローラー**に設定します。このプロバイダーを使わない場合は省略できます。

```yaml
controller:
  replicas: 2
  metrics:
    enabled: true
    serviceMonitor:
      enabled: false  # Enable after installing/configuring Prometheus Operator
  pdb:
    enabled: true
    minAvailable: 1
  extraEnv:
    - name: AWS_REGION
      value: ap-northeast-2

dashboard:
  enabled: false
```

```bash
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update argo
helm upgrade --install argo-rollouts argo/argo-rollouts \
  --version 2.43.12 --namespace argo-rollouts --create-namespace \
  --values rollouts-values.yaml --wait --timeout 5m
```

ServiceMonitor を有効にするのは、その CRD と Prometheus のセレクターを設定してからにしてください。Dashboard を共有する場合は、別途認証／認可レイヤーが必要です。1.10.0 の CLI `dashboard` コマンド（1.10.2 では再確認していません）は、すべてのインターフェイスにバインドし、kubeconfig の権限を使います。表示される localhost の URL によってアクセスが制限されるわけではありません。

### Dashboard へのアクセス（Helm インストール）

Helm でインストールする場合は、読み取り専用の ClusterIP Dashboard を有効にし、ループバックアドレスにポートフォワードします。

```bash
helm upgrade --install argo-rollouts argo/argo-rollouts \
  --version 2.43.12 --namespace argo-rollouts --create-namespace \
  --values rollouts-values.yaml \
  --set dashboard.enabled=true --set dashboard.readonly=true \
  --set dashboard.service.type=ClusterIP --set dashboard.ingress.enabled=false \
  --wait --timeout 5m
kubectl port-forward --address 127.0.0.1 -n argo-rollouts \
  service/argo-rollouts-dashboard 3100:3100
```

`http://127.0.0.1:3100/rollouts` を開きます。アクセスを共有するには、別途、認証と認可を備えたプロキシが必要です。

## Blue-Green デプロイ

例にある `myapp`／レジストリのイメージ、ECR アカウント／タグ、メトリクス名は、アプリケーションの設定に置き換えてください。Namespace、イメージへのアクセス、Readiness の応答、メトリクス収集、AnalysisTemplate を準備し、各シナリオを個別に実行します。初回デプロイには以前の安定版 ReplicaSet がありません。まず v1 を正常にデプロイし、その後 Git でイメージを v2 に変更してロールアウトを確認してください。

Argo CD は Git から Rollout の仕様を適用し、別の Rollouts コントローラーが ReplicaSet とトラフィックを管理します。ロールアウトを中止してトラフィックを安定版に戻しても、Git のコミットやデータベースのマイグレーションは元に戻りません。

Blue-Green では、Rollout の以前の ReplicaSet と新しい ReplicaSet を保持した後、active Service のセレクターを切り替えます。クラスター環境全体を複製するわけではありません。データプレーンへの反映と接続のドレインには時間がかかります。

### 基本的な Blue-Green Rollout

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp
  namespace: myapp
spec:
  replicas: 5
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: myapp
        image: myregistry/myapp:v1.0.0
        ports:
        - containerPort: 8080
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 5
          periodSeconds: 10
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 512Mi
  strategy:
    blueGreen:
      activeService: myapp-active
      previewService: myapp-preview
      autoPromotionEnabled: false
      previewReplicaCount: 2
      prePromotionAnalysis:
        templates:
        - templateName: smoke-tests
        args:
        - name: service-name
          value: myapp-preview
      postPromotionAnalysis:
        templates:
        - templateName: success-rate
        args:
        - name: service-name
          value: myapp-active
---
apiVersion: v1
kind: Service
metadata:
  name: myapp-active
  namespace: myapp
spec:
  selector:
    app: myapp
  ports:
  - port: 80
    targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: myapp-preview
  namespace: myapp
spec:
  selector:
    app: myapp
  ports:
  - port: 80
    targetPort: 8080
```

`previewReplicaCount` はプレビュー用の容量を制限します。昇格前に新しい ReplicaSet は `spec.replicas` までスケールします。`autoPromotionEnabled` が false の場合、`autoPromotionSeconds` は無視されます。必須の昇格前分析の例でも `autoPromotionSeconds` を省略し、時間指定による自動昇格の例とは分けています。この例では `scaleDownDelaySeconds` を省略しているため、固定のスケールダウン期限によって昇格後の分析がキャンセルされることはありません。ALB ターゲットの登録／登録解除や接続のドレインによって、依然としてサービスが中断する可能性があります。実際のデータプレーンを確認してください。

### Blue-Green の流れ

![Blue-Green の切り替え前は、ロードバランサーが Blue v1.0.0 にトラフィックを送り、Green v2.0.0 はプレビューとして待機する。切り替え後は、active Service のセレクターが Green v2.0.0 に切り替わり、以前の Blue v1.0.0 は分析と遅延の設定に従ってスケールダウンされる。](../../.gitbook/assets/en-gitops-argocd-05-traffic-management-1.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-05-traffic-management-1.html)

### 自動昇格を使う Blue-Green

```yaml
strategy:
  blueGreen:
    activeService: myapp-active
    previewService: myapp-preview
    autoPromotionEnabled: true
    autoPromotionSeconds: 60  # Wait 60s before auto-promoting
    previewReplicaCount: 3
```

## Canary デプロイ

`trafficRouting` を設定すると、`setWeight` によってルーターの相対ウェイトが変わります。ルーターがない場合、ReplicaSet の数を使って比率を近似しますが、リクエストの正確な割合は保証されません。ルーターを使う場合、安定版のレプリカ容量はトラフィックウェイトと独立しています。

Canary デプロイでは、新しいバージョンへトラフィックを段階的に切り替えます。

トラフィックルーティングを使う Canary は、既定で安定版の容量を 100% 保持するため、安定版と Canary の容量を合わせて計画してください。`maxSurge` は、`trafficRouting` を使わない基本的な Canary で必要レプリカ数の計算を制御します。トラフィックルーティングモードにおける Pod の総数上限ではありません。`maxUnavailable` によって、古い ReplicaSet のスケールダウンが制限される場合はあります。

### 基本的な Canary Rollout

この例には Gateway API plugin 0.17.0、`myapp-route` HTTPRoute、準備完了状態の Gateway、および後述の対応する stable／canary Service が必要です。HTTPRoute の Accepted／ResolvedRefs とデータプレーンの準備状況を確認してください。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp-canary
  namespace: myapp
spec:
  replicas: 10
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: myapp
        image: myregistry/myapp:v1.0.0
        ports:
        - containerPort: 8080
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
  strategy:
    canary:
      canaryService: myapp-canary
      stableService: myapp-stable
      trafficRouting:
        plugins:
          argoproj-labs/gatewayAPI:
            httpRoute: myapp-route
            namespace: myapp
      steps:
      - setWeight: 5
      - pause:
          duration: 2m
      - setWeight: 10
      - analysis:
          templates:
          - templateName: success-rate
          args:
          - name: service-name
            value: myapp-canary
      - setWeight: 25
      - pause:
          duration: 5m
      - setWeight: 50
      - pause:
          duration: 5m
      - setWeight: 75
      - analysis:
          templates:
          - templateName: success-rate
          - templateName: latency-check
          args:
          - name: service-name
            value: myapp-canary
      - setWeight: 100
---
apiVersion: v1
kind: Service
metadata:
  name: myapp-stable
  namespace: myapp
spec:
  selector:
    app: myapp
  ports:
  - port: 80
    targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: myapp-canary
  namespace: myapp
spec:
  selector:
    app: myapp
  ports:
  - port: 80
    targetPort: 8080
```

### Canary の各ステップの説明

| ステップの種類 | 説明 |
|-----------|-------------|
| `setWeight` | Canary へのトラフィック割合を設定する |
| `pause` | 指定した時間、または手動承認まで待機する |
| `analysis` | AnalysisTemplate を実行する |
| `setCanaryScale` | Canary のレプリカ数を設定する |
| `setHeaderRoute` | ヘッダーに基づいてルーティングする（トラフィックルーター向け） |

### 手動ゲートを使う Canary

```yaml
strategy:
  canary:
    steps:
      - setWeight: 10
      - pause: {}  # Indefinite pause - requires manual promotion

      - setWeight: 50
      - pause: {duration: 10m}

      - setWeight: 100
```

手動で昇格するには、次のコマンドを実行します。

```bash
# Promote to next step
kubectl argo rollouts promote myapp-canary -n myapp

# Promote fully (skip remaining steps)
# Deliberate override only: skips remaining steps and analysis gates
# kubectl argo rollouts promote myapp-canary -n myapp --full
```

### Canary のトラフィックフロー

![ロードバランサーでクライアントリクエストを分割する図。既定のトラフィックルーティング容量ポリシーに基づく例の 10% ステップでは、相対ウェイト 90 が 10 個の Pod を持つ stable Service を指し、ウェイト 10 が 1 個の Pod を持つ canary Service を指す。](../../.gitbook/assets/en-gitops-argocd-05-traffic-management-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-05-traffic-management-2.html)

## 分析と検証

AnalysisTemplate では、デプロイの健全性を検証する方法を定義します。

`http_requests_total`／`http_request_duration_seconds_bucket` メトリクスと service／version ラベルには、アプリケーションへの計装とスクレイプ設定が必要です。`prometheus.monitoring.svc.cluster.local:9090` は実際の Service に置き換えてください。しきい値や時間枠は説明用の例です。最小トラフィック量と SLO 要件も定義してください。

`failureLimit` は許容される**測定失敗の回数**を数えます。値が 3 の場合、4 回目の測定失敗で上限を超えます。プロバイダーのエラーには `consecutiveErrorLimit`、判定不能な結果には `inconclusiveLimit` を使います。以下の条件では、値の欠落、空のベクトル、NaN、Infinity がゲートを通過しないようにしています。`count` が数えるのは測定回数であり、HTTP リクエスト数ではありません。重複するクエリ時間枠は、独立したサンプルではありません。

### Prometheus による分析

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: success-rate
  namespace: myapp
spec:
  args:
  - name: service-name
  metrics:
  - name: success-rate
    interval: 1m
    count: 5
    successCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      0 && result[0] <= 1 && result[0] >= 0.95
    failureLimit: 3
    provider:
      prometheus:
        address: http://prometheus.monitoring.svc.cluster.local:9090
        query: |
          (sum(rate(
            http_requests_total{
              service="{{args.service-name}}",
              status=~"2.."
            }[5m]
          )) or vector(0)) /
          sum(rate(
            http_requests_total{
              service="{{args.service-name}}"
            }[5m]
          ))
    failureCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      0 && result[0] <= 1 && result[0] < 0.95
    inconclusiveLimit: 0
```

### レイテンシ分析

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: latency-check
  namespace: myapp
spec:
  args:
  - name: service-name
  metrics:
  - name: p99-latency
    interval: 2m
    count: 3
    successCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] <
      500
    failureLimit: 2
    provider:
      prometheus:
        address: http://prometheus.monitoring.svc.cluster.local:9090
        query: |
          histogram_quantile(0.99,
            sum(rate(
              http_request_duration_seconds_bucket{
                service="{{args.service-name}}"
              }[5m]
            )) by (le)
          ) * 1000
    failureCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      500
    inconclusiveLimit: 0
```

### Web 分析（HTTP エンドポイント）

Service は JSON `{"status":"OK"}` を含む成功 HTTP 応答を返す必要があります。jsonPath は status 文字列を抽出するため、`result.status` ではなく `result` 自体を比較してください。条件は実際の応答仕様に合わせて調整します。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: smoke-tests
  namespace: myapp
spec:
  args:
  - name: service-name
  metrics:
  - name: smoke-test
    interval: 30s
    count: 3
    successCondition: result == "OK"
    failureLimit: 1
    provider:
      web:
        url: http://{{ args.service-name }}.myapp.svc.cluster.local/health
        jsonPath: '{$.status}'
        timeoutSeconds: 10
    failureCondition: result != nil && result != "OK"
```

### Datadog による分析

Datadog v2 の式では、クエリと式のフィールドを分けて指定します。この AnalysisTemplate と同じ Namespace に、address／api-key／app-key を含む Datadog Secret を用意してください。`asFloat(default(result, -1))` を使うことで、欠落データと有効なゼロのエラー率を区別し、型付き関数に nil が渡されるのを防ぎます。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: datadog-success-rate
  namespace: myapp
spec:
  args:
  - name: service-name
  metrics:
  - name: error-rate
    interval: 5m
    count: 3
    successCondition: |
      let rate = asFloat(default(result, -1));
      !isNaN(rate) && !isInf(rate) && rate >= 0 && rate <= 1 && rate < 0.05
    failureLimit: 2
    provider:
      datadog:
        apiVersion: v2
        interval: 5m
        aggregator: sum
        secretRef:
          name: datadog
          namespaced: true
        queries:
          a: sum:http.requests{service:{{args.service-name}},status:5xx}.as_count()
          b: sum:http.requests{service:{{args.service-name}}}.as_count()
        formula: a / b
    failureCondition: |
      let rate = asFloat(default(result, -1));
      !isNaN(rate) && !isInf(rate) && rate >= 0 && rate <= 1 && rate >= 0.05
    inconclusiveLimit: 0
```

### Job による分析

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: integration-tests
  namespace: myapp
spec:
  args:
  - name: service-url
  metrics:
  - name: integration-tests
    provider:
      job:
        spec:
          backoffLimit: 1
          template:
            spec:
              restartPolicy: Never
              containers:
              - name: test-runner
                image: myregistry/integration-tests:v1.0.0
                env:
                - name: TARGET_URL
                  value: '{{args.service-url}}'
                command:
                - /bin/sh
                - -ec
                - exec npm run test:integration
              automountServiceAccountToken: false
          activeDeadlineSeconds: 300
```

### ClusterAnalysisTemplate

AnalysisTemplate を複数の Namespace で共有します。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ClusterAnalysisTemplate
metadata:
  name: global-success-rate
spec:
  args:
  - name: service-name
  - name: namespace
  metrics:
  - name: success-rate
    interval: 1m
    count: 5
    successCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      0 && result[0] <= 1 && result[0] >= 0.95
    provider:
      prometheus:
        address: http://prometheus.monitoring.svc.cluster.local:9090
        query: |
          (sum(rate(
            http_requests_total{
              namespace="{{args.namespace}}",
              service="{{args.service-name}}",
              status=~"2.."
            }[5m]
          )) or vector(0)) /
          sum(rate(
            http_requests_total{
              namespace="{{args.namespace}}",
              service="{{args.service-name}}"
            }[5m]
          ))
    failureCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      0 && result[0] <= 1 && result[0] < 0.95
    inconclusiveLimit: 0
```

## Ingress との統合

Argo Rollouts は、組み込みのトラフィックプロバイダーとプラグイン拡張をサポートしています。Kong など、組み込みの統合機能がないプロバイダーは、代わりに **Gateway API plugin** を使ってサポートされます。

| プロバイダー | 統合方法 | 備考 |
|---|---|---|
| NGINX Ingress | 組み込み（`trafficRouting.nginx`） | `canary-weight` アノテーションを直接操作する |
| AWS ALB | 組み込み（`trafficRouting.alb`） | Ingress のバックエンドポートは `use-annotation` にする必要があります。[検証結果](#verification-results-on-eks)を参照してください |
| Istio | 組み込み（`trafficRouting.istio`） | VirtualService／DestinationRule を直接操作する |
| SMI | 組み込み（`trafficRouting.smi`） | SMI プロジェクト自体は事実上メンテナンスされていません。新規採用には推奨されません |
| Ambassador、Apache APISIX、Traefik | 組み込み | このドキュメントでは扱いません。[公式ドキュメント](https://argo-rollouts.readthedocs.io/en/stable/features/traffic-management/)を参照してください |
| **Kong** およびその他の Gateway API 準拠実装（kgateway など） | **Gateway API plugin**（`trafficRouting.plugins`） | 組み込みの `trafficRouting.kong` フィールドはありません |

### NGINX Ingress（既存のインストール）

コミュニティ版 ingress-nginx は 2026年3月に廃止されました。この節は既存インストールの移行用リファレンスです。新しい例では Gateway API の方法を使います。各ルーティング例には、同じ Namespace に対応する stable／canary Service が必要です。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp
  namespace: myapp
spec:
  strategy:
    canary:
      stableService: myapp-stable
      canaryService: myapp-canary
      trafficRouting:
        nginx:
          stableIngress: myapp-ingress
          additionalIngressAnnotations:
            canary-by-header: X-Canary
            canary-by-header-value: 'true'
      steps:
      - setWeight: 10
      - pause:
          duration: 5m
      - setWeight: 50
      - pause:
          duration: 5m
      - setWeight: 100
  replicas: 5
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: app
        image: myregistry/myapp:v2.0.0
        ports:
        - containerPort: 8080
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 512Mi
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: myapp-ingress
  namespace: myapp
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
spec:
  ingressClassName: nginx
  rules:
  - host: myapp.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: myapp-stable
            port:
              number: 80
```

### AWS ALB Ingress

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp
  namespace: myapp
spec:
  strategy:
    canary:
      stableService: myapp-stable
      canaryService: myapp-canary
      trafficRouting:
        alb:
          ingress: myapp-ingress
          rootService: myapp-root
          servicePort: 80
      steps:
      - setWeight: 10
      - pause:
          duration: 5m
      - setWeight: 50
      - pause:
          duration: 5m
      - setWeight: 100
  replicas: 5
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: app
        image: myregistry/myapp:v2.0.0
        ports:
        - containerPort: 8080
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 512Mi
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: myapp-ingress
  namespace: myapp
  annotations:
    alb.ingress.kubernetes.io/scheme: internal
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/actions.myapp-root: |
      {
        "type": "forward",
        "forwardConfig": {
          "targetGroups": [
            {
              "serviceName": "myapp-stable",
              "servicePort": 80,
              "weight": 100
            },
            {
              "serviceName": "myapp-canary",
              "servicePort": 80,
              "weight": 0
            }
          ]
        }
      }
spec:
  rules:
  - host: myapp.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: myapp-root
            port:
              name: use-annotation
  ingressClassName: alb
```

> **ALB 設定の確認**: Rollout の rootService（省略時は stableService）、アクションのアノテーション名、Ingress のバックエンド名は一致させる必要があります。バックエンドポートを `name: use-annotation` にすると、重み付きアクションが選択されます。数値のポートを指定すると、通常の Service バックエンドが選択されます。その Service によっては、調整に失敗したり、異なるルーティングになったりする場合があります。コントローラーのイベントと実際の ForwardConfig を `aws elbv2 describe-rules` で確認してください。

### Istio のトラフィック分割

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp
  namespace: myapp
spec:
  strategy:
    canary:
      stableService: myapp-stable
      canaryService: myapp-canary
      trafficRouting:
        istio:
          virtualService:
            name: myapp-vsvc
            routes:
            - primary
      steps:
      - setWeight: 10
      - pause:
          duration: 5m
      - setWeight: 50
      - pause:
          duration: 5m
      - setWeight: 100
  replicas: 5
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: app
        image: myregistry/myapp:v2.0.0
        ports:
        - containerPort: 8080
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 512Mi
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: myapp-vsvc
  namespace: myapp
spec:
  hosts:
  - myapp.example.com
  gateways:
  - myapp-gateway
  http:
  - name: primary
    route:
    - destination:
        host: myapp-stable
        port:
          number: 80
      weight: 100
    - destination:
        host: myapp-canary
        port:
          number: 80
      weight: 0
```

### Gateway API plugin（HTTPRoute）

Kong、kgateway、その他の互換実装で Gateway API を使う場合は、argoproj-labs がメンテナンスする [Gateway API plugin](https://github.com/argoproj-labs/rollouts-plugin-trafficrouter-gatewayapi) を使用します。Traefik には組み込みの TraefikService 統合もあり、Gateway API 経由ではこのプラグインを使用できます。この章では、2026-09-01 にリリースされた plugin 0.17.0 を使用します。このプラグインは HTTPRoute のバックエンドウェイトを更新します。その他の Route タイプやヘッダールーティングの利用可否は、インストール済みの CRD と実装の機能によって異なります。Route の状態と実際のリクエスト分布を確認してください。

以下のバイナリは、**コントローラー Pod を実行する Linux amd64 ノード**向けです。arm64 の場合は gatewayapi-plugin-linux-arm64 と SHA256 `5221279f7bf2c9b2c0ff6ed7ff12718ecce1d4892f1ff5e5224bb723cfd0fd92` を使用してください。Helm の場合は、同じ設定項目を `controller.trafficRouterPlugins` の下で管理します。マニフェストでインストールした場合は、既存の ConfigMap データに設定をマージし、コントローラーを再起動します。以下の Role は、HTTPRoute のウェイト更新を 1 つの Namespace に限定します。その他の Route タイプやヘッダールートの作成に必要な権限は、別途確認してください。

コントローラーが起動時にバイナリをダウンロードするよう、`argo-rollouts-config` ConfigMap にプラグインを登録してインストールします。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argo-rollouts-config
  namespace: argo-rollouts
data:
  trafficRouterPlugins: |
    - name: argoproj-labs/gatewayAPI
      location: https://github.com/argoproj-labs/rollouts-plugin-trafficrouter-gatewayapi/releases/download/v0.17.0/gatewayapi-plugin-linux-amd64
      sha256: 1904ca787d33107c140521899d61fff030ee75d99908bd175fca5a4647759061
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: argo-rollouts-gateway-api-plugin
  namespace: myapp
rules:
- apiGroups:
  - ''
  resources:
  - services
  verbs:
  - get
- apiGroups:
  - gateway.networking.k8s.io
  resources:
  - httproutes
  verbs:
  - get
  - list
  - update
  - patch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: argo-rollouts-gateway-api-plugin
  namespace: myapp
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: argo-rollouts-gateway-api-plugin
subjects:
- kind: ServiceAccount
  name: argo-rollouts
  namespace: argo-rollouts
```

Rollout から `trafficRouting.plugins` を通じて HTTPRoute を参照します。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp
  namespace: myapp
spec:
  replicas: 5
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: app
        image: myapp:v2.0.0
        ports:
        - containerPort: 8080
  strategy:
    canary:
      stableService: myapp-stable
      canaryService: myapp-canary
      trafficRouting:
        plugins:
          argoproj-labs/gatewayAPI:
            httpRoute: myapp-route
            namespace: myapp
      steps:
      - setWeight: 20
      - pause:
          duration: 1m
      - setWeight: 50
      - pause:
          duration: 1m
      - setWeight: 100
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: myapp-route
  namespace: myapp
spec:
  parentRefs:
  - name: myapp-gateway
  rules:
  - backendRefs:
    - name: myapp-stable
      kind: Service
      port: 80
      weight: 100
    - name: myapp-canary
      kind: Service
      port: 80
      weight: 0
```

各 `setWeight` ステップで、プラグインはこの 2 つの `backendRefs[].weight` 値を直接更新します。

### Kong（Gateway API plugin 経由）

Kong Ingress Controller（KIC）には Argo Rollouts の組み込み統合機能がないため、前述の Gateway API plugin を使用します。以下の設定は、Kong Operator を使わず、既存の Kong Gateway データプレーンを管理するスタンドアロンの KIC 向けです。この構成では unmanaged アノテーションを使用します。Kong Operator が管理する Gateway のライフサイクルは異なります。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: kong
  annotations:
    konghq.com/gatewayclass-unmanaged: "true"   # required: without it the Gateway stays stuck on "Waiting for controller"
spec:
  controllerName: konghq.com/kic-gateway-controller   # note: different from KIC's IngressClass controller string
```

ここからは、前述の [Gateway API plugin](#gateway-api-plugin-httproute) の設定をそのまま適用してください。Rollout と HTTPRoute の YAML は同じです。

### EKS での検証結果

以前のドキュメントでは、EKS 1.36、Rollouts 1.9.0、AWS Load Balancer Controller 3.2.1、Istio 1.30、KIC 3.5、plugin 0.16.0 での検証結果が報告されていました。生ログ、リクエスト数、測定時間、実行したマニフェストが添付されていないため、この静的レビューでは報告内容を再現できませんでした。以下は過去の観測結果であり、新たに測定した 1.10.0／0.17.0 の結果でも、即時かつダウンタイムなしの切り替えを保証するものでもありません。

| プロバイダー | 確認した内容 | 結果 |
|---|---|---|
| NGINX | `canary-weight` アノテーションが 20→50→100% と遷移すること | ✅ 確認済み: 実際の curl トラフィック比率がアノテーションの値と一致 |
| Istio | VirtualService のウェイトが 20→50→100% と遷移すること、および `abort` 時に 0% へ即時に戻ること | ✅ 確認済み: curl の比率がウェイトと一致し、abort の直後にトラフィックが以前の安定版へ戻った |
| AWS ALB | リスナールールの Forward ウェイトの遷移を、`aws elbv2 describe-rules` で実際の AWS の状態と照合 | ✅ 確認済み（ただし、上記の [`use-annotation` に関する注意点](#aws-alb-ingress)が必要） |
| Kong（Gateway API plugin） | `HTTPRoute.backendRefs[].weight` の遷移、および Kong のデータプレーンを通る実トラフィック | ✅ 確認済み。ただし `gatewayclass-unmanaged` アノテーションと正確な `controllerName` は間違えやすい（上記参照） |

Argo CD でルーティングリソースを管理する場合は、Rollouts が所有するフィールドについて、対象を絞った差分除外を確認してください。対象には、ALB アクションのアノテーション、Istio ルートのウェイト、HTTPRoute バックエンドのウェイト、Service の `rollouts-pod-template-hash` セレクターが含まれます。spec 全体やマネージャー全体を無視しないでください。同期中に値を保持するには `RespectIgnoreDifferences=true` の設定も必要です。また、既存リソースに関する既知の制限があります。

## ロールバック戦略

### 分析失敗時の自動ロールバック

```yaml
strategy:
  canary:
    steps:
      - setWeight: 10
      - analysis:
          templates:
            - templateName: success-rate
          args:
            - name: service-name
              value: myapp-canary
    # Analysis failure automatically triggers rollback
```

### 手動ロールバック

```bash
# Abort current rollout and rollback
kubectl argo rollouts abort myapp -n myapp

# Undo to previous version
kubectl argo rollouts undo myapp -n myapp

# Undo to specific revision
kubectl argo rollouts undo myapp -n myapp --to-revision=2
```

abort はトラフィックを安定版に戻しますが、Pod テンプレートの望ましい状態は変更しません。undo は稼働中の Pod テンプレートを変更します。Argo CD が管理するワークロードでは、不正なリビジョンがセルフヒールで復元されないよう、レビュー済みの Git 変更も必要です。どちらの操作もデータベースへの影響は元に戻しません。分析が判定不能の場合は調査のため一時停止します。Failed／Error とは異なります。

### ロールバックの設定

これは、`trafficRouting` を使う既存 Rollout の仕様の一部です。`dynamicStableScale` を有効にすると安定版の容量が削減され、中止時に再びスケールアップが必要になる場合があります。これはリソース使用量と復旧用の容量とのトレードオフです。インライン分析ブロックはこのステップだけを対象にします。バックグラウンド分析は `strategy.canary.analysis` の下で設定します。

```yaml
spec:
  strategy:
    canary:
      abortScaleDownDelaySeconds: 30
      dynamicStableScale: true
      steps:
      - setWeight: 10
      - analysis:
          templates:
          - templateName: success-rate
          args:
          - name: service-name
            value: myapp-canary
```

## Experiment

1.10.0 では、`requiredForCompletion: true` に設定したすべての分析が成功すると、`duration` より前に Experiment が終了することがあります。`duration` を検証期間の最小値とみなさないでください。Experiment のトラフィック分離について、Service／ルーターのセレクターを明示的に確認してください。状態遷移とクリーンアップの遅延については、[詳しい解説](10-rollouts-experiment.md)を参照してください。

複数のバージョンを同時に使って A/B テストを実施します。

> リソース作成の連鎖、命名規則、トラフィック分離、AnalysisRun の判定に関する詳しい動作については、[Rollouts Experiments の詳細解説](10-rollouts-experiment.md)を参照してください。

**前提条件:** Experiment 自体はユーザートラフィックを生成しません。テストトラフィックとスクレイピングを用意し、Pod の `rollouts-pod-template-hash` をメトリクスラベル `rollouts_pod_template_hash` として公開してください。以下の比較例で使うのは、エラー率が 1 パーセントポイント増加するという説明用のしきい値です。統計的有意性の検定や最小サンプル数の検証に代わるものではありません。データが欠落した場合は Inconclusive のままです。`progressDeadlineSeconds` が制限するのは ReplicaSet の可用性であり、分析開始までの遅延ではありません。

参照先の AnalysisTemplate を同じ Namespace に作成します。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: compare-analysis
  namespace: myapp
spec:
  args:
  - name: baseline-hash
  - name: canary-hash
  metrics:
  - name: canary-error-rate-increase
    interval: 30s
    count: 5
    failureLimit: 0
    inconclusiveLimit: 0
    successCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] <=
      0.01
    failureCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >
      0.01
    provider:
      prometheus:
        address: http://prometheus.monitoring.svc.cluster.local:9090
        query: |
          (
            sum(rate(http_requests_total{rollouts_pod_template_hash="{{ args.canary-hash }}",status=~"5.."}[5m]))
            or vector(0)
          ) / sum(rate(http_requests_total{rollouts_pod_template_hash="{{ args.canary-hash }}"}[5m]))
          -
          (
            sum(rate(http_requests_total{rollouts_pod_template_hash="{{ args.baseline-hash }}",status=~"5.."}[5m]))
            or vector(0)
          ) / sum(rate(http_requests_total{rollouts_pod_template_hash="{{ args.baseline-hash }}"}[5m]))
  - name: canary-absolute-error-rate
    interval: 30s
    count: 5
    failureLimit: 0
    inconclusiveLimit: 0
    successCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      0 && result[0] < 0.05
    failureCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      0.05
    provider:
      prometheus:
        address: http://prometheus.monitoring.svc.cluster.local:9090
        query: |
          (
            sum(rate(http_requests_total{rollouts_pod_template_hash="{{ args.canary-hash }}",status=~"5.."}[5m]))
            or vector(0)
          ) / sum(rate(http_requests_total{rollouts_pod_template_hash="{{ args.canary-hash }}"}[5m]))
```

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Experiment
metadata:
  name: myapp-experiment
  namespace: myapp
spec:
  duration: 1h
  progressDeadlineSeconds: 300
  templates:
  - name: baseline
    replicas: 2
    selector:
      matchLabels:
        app: myapp-experiment
        variant: baseline
    template:
      metadata:
        labels:
          app: myapp-experiment
          variant: baseline
      spec:
        containers:
        - name: myapp
          image: myregistry/myapp:v1.0.0
          ports:
          - containerPort: 8080
  - name: canary
    replicas: 2
    selector:
      matchLabels:
        app: myapp-experiment
        variant: canary
    template:
      metadata:
        labels:
          app: myapp-experiment
          variant: canary
      spec:
        containers:
        - name: myapp
          image: myregistry/myapp:v2.0.0
          ports:
          - containerPort: 8080
  analyses:
  - name: compare-metrics
    templateName: compare-analysis
    args:
    - name: baseline-hash
      value: '{{templates.baseline.podTemplateHash}}'
    - name: canary-hash
      value: '{{templates.canary.podTemplateHash}}'
    requiredForCompletion: true
```

## 通知

ロールアウトのイベントを通知システムと統合します。

### 既存 Rollout で通知を設定する

以下は既存 Rollout にマージするメタデータの一部であり、リソースマニフェスト全体ではありません。

```yaml
metadata:
  annotations:
    notifications.argoproj.io/subscribe.on-rollout-completed.slack: deployments
    notifications.argoproj.io/subscribe.on-rollout-aborted.slack: deployments
    notifications.argoproj.io/subscribe.on-analysis-run-failed.slack: alerts
```

### 通知のトリガーとテンプレート

シークレット管理プロセスを通じて、コントローラーの Namespace に `slack-token` を含む `argo-rollouts-notification-secret` を設定してください。組み込みの Rollout イベントでは、これらのトリガー名を指定します。Degraded であることだけでは、ロールアウトが中止されたとは判断できません。分析失敗を含め、参照されているすべてのトリガー／テンプレートを設定してください。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argo-rollouts-notification-configmap
  namespace: argo-rollouts
data:
  service.slack: |
    token: $slack-token
  trigger.on-rollout-completed: |
    - send: [rollout-completed]
  trigger.on-rollout-aborted: |
    - send: [rollout-aborted]
  template.rollout-completed: |
    message: |
      Rollout {{.rollout.metadata.name}} completed successfully!
      Revision: {{.rollout.status.currentPodHash}}
      Image: {{(index .rollout.spec.template.spec.containers 0).image}}
  template.rollout-aborted: |
    message: |
      Rollout {{.rollout.metadata.name}} was aborted!
      Reason: {{.rollout.status.message}}
  trigger.on-analysis-run-failed: |
    - send: [analysis-run-failed]
  template.analysis-run-failed: |
    message: |
      Analysis failed for Rollout {{.rollout.metadata.name}}. Inspect its AnalysisRun.
```

## 参考資料

- [Argo Rollouts 1.10.2](https://github.com/argoproj/argo-rollouts/releases/tag/v1.10.2)
- [分析の意味](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/docs/features/analysis.md)
- [分析コントローラーのしきい値](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/analysis/analysis.go)
- [CloudWatch プロバイダーの実装](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/metricproviders/cloudwatch/cloudwatch.go)
- [Gateway API plugin 0.17.0](https://github.com/argoproj-labs/rollouts-plugin-trafficrouter-gatewayapi/releases/tag/v0.17.0)

## クイズ

学んだ内容を確認するには、[ArgoCD トラフィック管理クイズ](../../quizzes/gitops/argocd/05-traffic-management-quiz.md)に挑戦してください。
