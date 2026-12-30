# スケーリング戦略

> **本番環境での検証**: Spotを採用する前に、[EKS Spotの本番環境実験と結果評価](./17-spot-production-experiments.md)を使用して、中断、フォールバック、正確性、コストを検証してください。設定例と予測される節約額は測定値ではありません。

> **レビュー時の基準バージョン**: Prometheus Adapter 0.12.0 / chart 5.3.0、KEDA 2.21.0、VPA 1.8.0 / official chart 0.14.0、Goldilocks 4.16.2 / chart 11.2.0\
> **最終レビュー日**: 2026年10月16日。バージョン指定されたチャート、CRD、Kubernetes OpenAPI、ローカルでのレンダリングを確認しました。実環境へのインストール、負荷テスト、SQS／データベースへのアクセス、Podのリサイズは実施していません。

< [前へ: GitOpsの自動化](05-gitops-automation.md) | [目次](README.md) | [次へ: 運用アラート](07-observability-alerts.md) >

カスタムメトリクスHPA、KEDA、VPA、Spotへの配置はそれぞれ分けてください。**ワークロードのレプリカ数を管理するオートスケーラーは1つだけにしてください。** `podinfo`を対象とするHPA、RPS ScaledObject、Cron ScaledObjectは選択肢であり、同時に適用しないでください。

KEDA 2.21の公式デプロイメントドキュメントには、テスト済みのKubernetesバージョン範囲として1.34～1.36が記載されています。この範囲を確認し、それより新しいディストリビューションについては別途検証してください。ここでのネイティブオブジェクトの確認にはKubernetes 1.36.2 OpenAPIを使用しましたが、これは実環境での互換性テストではありません。

AWSで実際にテストした結果については、[EKSのスケールアウトシグナル（CPUと処理中リクエスト）、DB接続数の上限、検索ノードのボトルネック](https://blog.atomai.click/eks-scaling-signals/)（韓国語）を参照してください。

## 1. HPAとカスタムメトリクス

![スクレイプされたメトリクス値、Adapterのクエリ応答、API集約、HPAコントローラーによるDeploymentのスケール更新。](../.gitbook/assets/en-ops-06-scaling-strategies-0.png)

[インタラクティブな図](https://www.atomai.click/kubernetes-docs/archmaps/en-ops-06-scaling-strategies-0.html)

| API | この例でのプロバイダー | 役割 |
|---|---|---|
| `metrics.k8s.io` | metrics-server | CPUとメモリのリソースメトリクス |
| `custom.metrics.k8s.io` | Prometheus Adapter | Podなど、Kubernetesオブジェクトに関連付けられたメトリクス |
| `external.metrics.k8s.io` | KEDAを選択する場合はKEDA metrics API server | 外部イベントのメトリクス |

Prometheus AdapterはリソースAPIや外部メトリクスAPIも提供できますが、この例ではカスタムメトリクスだけを有効にします。同じAPIServiceを複数のコンポーネントが競合して管理しないようにしてください。CloudWatch Exporterをインストールしただけでは、Kubernetesのexternal-metrics APIは作成されません。

### 前提条件とデモアプリケーション

metrics-server、Prometheus Operator／Prometheus、cert-managerを準備してください。values内のPrometheus Serviceアドレスを実際のエンドポイントに置き換えてください。その`serviceMonitorSelector`と`serviceMonitorNamespaceSelector`で、`scaling-demo`内のServiceMonitorが選択される必要があります。収集された時系列に、想定どおりの`namespace`、`pod`、`service`ターゲットラベルがあることを確認してください。

以下のPodinfo 6.15.0の公開マルチプラットフォームイメージダイジェストは検証済みです。この例を実際の環境に適用する際は、実際のメトリクス、プローブ、シャットダウンの契約を実装した、承認済みのアプリケーションに置き換えてください。

```yaml
# fixtures/application.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: scaling-demo
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: podinfo
  template:
    metadata:
      labels:
        app: podinfo
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 45
      containers:
        - name: podinfo
          image: ghcr.io/stefanprodan/podinfo@sha256:ec73780a8425f59ea49f5bc8cdff0d598805a224fbaa1f86c67a244f250fa9da
          ports:
            - name: http
              containerPort: 9898
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
---
apiVersion: v1
kind: Service
metadata:
  name: podinfo
  namespace: scaling-demo
  labels:
    app: podinfo
spec:
  selector:
    app: podinfo
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  selector:
    matchLabels:
      app: podinfo
  namespaceSelector:
    matchNames: [scaling-demo]
  endpoints:
    - port: http
      path: /metrics
      interval: 15s
```

Podinfoの`http_requests_total`はHTTPリクエストのカウンターです。ヘルスチェックなどの運用上のリクエストもカウントされることがあるため、本番の業務トラフィックだけを測定していると決めつけないでください。同じターゲットを再度収集する、アノテーションベースのスクレイプ経路を追加しないでください。

### Adapterの設定

```yaml
# fixtures/adapter-values.yaml
replicas: 2
prometheus:
  url: http://prometheus.monitoring.svc
  port: 9090
certManager:
  enabled: true
podDisruptionBudget:
  enabled: true
  minAvailable: 1
  maxUnavailable: null
resources:
  requests:
    cpu: 100m
    memory: 128Mi
  limits:
    cpu: 500m
    memory: 512Mi
rules:
  default: false
  external: []
  custom:
    - seriesQuery: 'http_requests_total{namespace="scaling-demo",pod!=""}'
      resources:
        overrides:
          namespace:
            resource: namespace
          pod:
            resource: pod
      name:
        matches: "^http_requests_total$"
        as: http_requests_per_second
      metricsQuery: 'sum(rate(http_requests_total{<<.LabelMatchers>>}[2m])) by (<<.GroupBy>>)'
```

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm upgrade --install prometheus-adapter prometheus-community/prometheus-adapter \
  --version 5.3.0 --namespace monitoring --create-namespace \
  --kube-context "$TARGET_CONTEXT" --values adapter-values.yaml

kubectl --context "$TARGET_CONTEXT" get --raw \
  /apis/custom.metrics.k8s.io/v1beta1
```

cert-managerは証明書とAPIServiceへのCA注入を管理します。`tls.enable=false`のようなHelmオプション名だけから、通信が暗号化されると判断しないでください。レンダリングされたAPIService、証明書、検証設定を確認してください。ここでは外部ルールを設定していないため、Adapterが管理する外部APIは想定されません。

Helmの`rules.custom`とAdapterサーバーの生の設定では、構造が異なります。任意のConfigMapを作成しても、既存のチャートがそのConfigMapを読み込むようにはなりません。設定を管理するコンポーネントは1つにしてください。

### PodごとのRPSとCPUを使用するHPA

```yaml
# fixtures/hpa.yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: podinfo
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Pods
      pods:
        metric:
          name: http_requests_per_second
        target:
          type: AverageValue
          averageValue: "100"
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 15
        - type: Pods
          value: 4
          periodSeconds: 15
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 10
          periodSeconds: 60
        - type: Pods
          value: 2
          periodSeconds: 60
      selectPolicy: Min
```

複数のメトリクスは優先順位のリストでも、単純な「CPUのフォールバック」でもありません。HPAは推奨レプリカ数を算出し、**最も多くのレプリカを必要とする値**を選択します。メトリクスが利用できないとスケールダウンできない場合がありますが、有効なメトリクスがスケールアップを要求すれば、増加できる場合があります。

対象となるすべてのPod／メトリクスが利用可能であると仮定した場合、基本比率は`ceil(currentReplicas × currentMetric / targetMetric)`です。平均250 RPSのPodが4つあり、目標が100であれば、算出される目標レプリカ数は10です。最小値／最大値、未準備のPod、欠落したメトリクス、許容誤差、動作設定によって、実際の判断は変わることがあります。

| 設定 | 意味 |
|---|---|
| スケールアップ安定化 | 急激な増加を抑えるため、最近の推奨値のうち低い値を考慮する |
| スケールダウン安定化 | 急激な減少を抑えるため、最近の推奨値のうち高い値を考慮する |
| `periodSeconds` | 許容される変更量を評価するためのルックバック期間 |
| `selectPolicy: Max` | より大きな変更を許可するポリシー |
| スケールダウンの`Min` | 削除数をより少なく許可するポリシー |

安定化は、観測のたびに新たに固定時間だけ待機するという意味ではありません。`periodSeconds`は1～1,800、安定化期間は0～3,600に対応しており、300秒のポリシーは有効です。500%の増加は、現在の数の6倍まで、**さらに500%の増加**を許可します。

レプリカが現在20個の場合、この例のスケールダウンではPercent 10%とPods 2の各ポリシーが、最大2個の削除をそれぞれ許可します。履歴、推奨値、その他の制限も適用されます。特定の時点で準備完了状態のPodが18個になると保証するものではありません。

一般的なHPAの`minReplicas: 0`は、Kubernetesのバージョン、`HPAScaleToZero`、メトリクスの前提条件によって異なります。この例では3を使用します。外部キューによるゼロへのスケールは、別途KEDAで示します。メトリクスAPIへの応答が成功しても、イメージの取得、ノード容量、アプリケーションの起動にかかる時間はなくなりません。

### 外部メトリクスと確認

キュー深度はゲージです。累積`*_total`カウンターの名前を変えても、現在のバックログになるわけではありません。グローバルキューに対してPodごとの処理目標を設定する場合、通常は`AverageValue`が適切な目標タイプです。`Value`でも同じ計算になるとは限りません。

CloudWatchとの統合には、KEDAの直接スケーラーを使うか、Exporter → Prometheus → Adapterの外部ルールという経路全体を設定する必要があります。実際のExporter名／ラベルをHPAと一致させ、APIServiceの管理者が競合しないようにしてください。`AWS/ApplicationELB RequestCount`に任意のTargetGroupディメンションを追加しないでください。[レビュー済みKEDAガイド](../autoscaling/01-keda.md)のCloudWatchの例を参照してください。

```bash
kubectl --context "$TARGET_CONTEXT" get --raw \
  '/apis/custom.metrics.k8s.io/v1beta1/namespaces/scaling-demo/pods/*/http_requests_per_second'
kubectl --context "$TARGET_CONTEXT" describe hpa podinfo -n scaling-demo
kubectl --context "$TARGET_CONTEXT" get deployment,pods -n scaling-demo
```

古いBusyBoxイメージを使用して終了しないループを実行するのではなく、別のテスト環境で範囲を限定した負荷テストを行ってください。Deploymentの`replicas`のGitOps管理とオートスケーラーの管理が一致するようにしてください。

## 2. KEDAによるイベント駆動型スケーリング

KEDA Operatorは、ScaledObject／HPAと、アクティベーション／ゼロへの遷移を管理します。ゼロを超える水平スケーリングにはHPAが関与します。ScaledJobはJobを個別に作成するため、HPAがJobのレプリカフィールドを変更することはありません。

### インストールとAWSのID

一般的なインストール、互換性、ネットワーキングについては、[KEDAガイド](../autoscaling/01-keda.md)を参照してください。AWSの例では、**KEDA OperatorでIRSAを明示的に使用します**。まずクラスターのOIDCプロバイダー、正確なNamespace／ServiceAccountの信頼設定、キュー読み取り用ロールを準備してください。

```yaml
# fixtures/keda-values.yaml
# This example explicitly uses IRSA on the KEDA operator.
# Prepare the cluster OIDC provider, scoped trust and queue-read role first.
podIdentity:
  aws:
    irsa:
      enabled: true
      roleArn: arn:aws:iam::123456789012:role/KedaQueueReadRole
```

```bash
helm repo add kedacore https://kedacore.github.io/charts
helm repo update
helm upgrade --install keda kedacore/keda \
  --version 2.21.0 --namespace keda --create-namespace \
  --kube-context "$TARGET_CONTEXT" --values keda-values.yaml
```

ロールARNは承認済みのロールに置き換えてください。古い`provider: aws-eks`オプションは、EKS Pod Identityを意味するものではありません。IRSAとPod Identityは異なる設定です。別の方式を選ぶ場合は、その方式に応じたOperator SDKの認証情報チェーン、関連付け、信頼設定が必要です。

### RPS ScaledObject

競合するHPA管理を取り除くか、サポートされている移行手順に従ってから、**代替手段**としてこれを選択してください。

```yaml
# fixtures/keda-rps.yaml
# Alternative to hpa.yaml. Do not let both own podinfo's replica count.
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: podinfo
  minReplicaCount: 3
  maxReplicaCount: 20
  pollingInterval: 15
  cooldownPeriod: 300
  fallback:
    failureThreshold: 3
    replicas: 5
  advanced:
    horizontalPodAutoscalerConfig:
      behavior:
        scaleDown:
          stabilizationWindowSeconds: 300
  triggers:
    - type: prometheus
      name: requests
      metricType: AverageValue
      metadata:
        serverAddress: http://prometheus.monitoring.svc:9090
        query: sum(rate(http_requests_total{namespace="scaling-demo",service="podinfo"}[2m]))
        threshold: "100"
        activationThreshold: "0"
        ignoreNullValues: "false"
    - type: cpu
      metricType: Utilization
      metadata:
        value: "70"
```

`AverageValue`のしきい値100は、**Podあたり100 RPSの目標**であり、総トラフィックに対して無条件にスケールアップするしきい値ではありません。たとえば、合計1,000 RPSでは、ほかの制限が適用される前の段階でレプリカが10個必要になります。アクティベーションしきい値はアクティベーションを制御するもので、HPAの目標とは異なります。

`ignoreNullValues=false`にすると、クエリ結果の欠落を負荷ゼロとして黙って扱うことを避けられます。集計済みの値を1つ返し、エラー、NaN、トラフィックゼロを意図的に処理してください。フォールバックは、サポート対象のメトリクスで繰り返しエラーが発生した場合に対処するものです。すべてのメトリクスプロバイダー、HPA、ノードの障害から復旧するわけではありません。

HTTPの例ではPodを3つ維持します。すべてのPodが削除され、唯一のアクティビティシグナルがそれらのPodから得られる場合、新しいHTTPトラフィックを観測／アクティベートする手段がなくなる可能性があります。ゼロへのスケールには、外部キューまたは別のアクティベーション機構が必要です。

### SQSキュー

実際の`sqs-worker` Deploymentと、独自のキューコンシューマー権限を準備してください。KEDAがキュー属性を読み取るために必要な権限と、ワーカーがメッセージを受信／削除／可視性を変更する権限は異なります。

```yaml
# fixtures/keda-sqs.yaml
apiVersion: keda.sh/v1alpha1
kind: TriggerAuthentication
metadata:
  name: keda-aws
  namespace: scaling-demo
spec:
  podIdentity:
    provider: aws
    identityOwner: keda
---
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: sqs-worker
  namespace: scaling-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: sqs-worker
  minReplicaCount: 0
  maxReplicaCount: 50
  pollingInterval: 15
  cooldownPeriod: 60
  triggers:
    - type: aws-sqs-queue
      authenticationRef:
        name: keda-aws
      metadata:
        queueURL: https://sqs.ap-northeast-2.amazonaws.com/REPLACE_ACCOUNT/my-queue
        queueLength: "10"
        activationQueueLength: "0"
        scaleOnInFlight: "true"
        scaleOnDelayed: "false"
        awsRegion: ap-northeast-2
```

`activationQueueLength: "0"`は、ゼロを超えた時点でアクティベートします。`"1"`は「1以上」ではなく、**1より大きい**という意味です。処理中／遅延中のメッセージと可視性タイムアウトの扱いを確認してください。DLQのバックログは自動的には含まれません。

ポーリング間隔が対象とするのはKEDAのチェックであり、HPAの同期間隔やPodの起動時間ではありません。レプリカ数を1から複数に増やすことと、ゼロから遷移させることは異なります。`cooldownPeriod`はあらゆるスケールダウンに共通する待機時間ではありません。長時間の処理には、終了、再試行、重複排除、可視性の扱いを慎重に設計する必要があります。

### PostgreSQLのワークキュー

データベース接続数の増加を理由にアプリケーションをスケールすると、接続数の圧迫が悪化することがあります。この例では、ワーカーが実際に処理する保留中の作業を使います。

```yaml
# fixtures/keda-postgresql.yaml
apiVersion: keda.sh/v1alpha1
kind: TriggerAuthentication
metadata:
  name: queue-database
  namespace: scaling-demo
spec:
  secretTargetRef:
    - parameter: connection
      name: queue-database
      key: connection
---
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: database-worker
  namespace: scaling-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: database-worker
  minReplicaCount: 1
  maxReplicaCount: 10
  triggers:
    - type: postgresql
      authenticationRef:
        name: queue-database
      metricType: AverageValue
      metadata:
        query: SELECT count(*) FROM public.job_queue WHERE status = 'pending'
        targetQueryValue: "50"
        activationTargetQueryValue: "0"
```

`queue-database` Secretの`connection`キーには、有効なDSNを指定する必要があります。KEDA Operatorの環境変数に`sslmode=verify-full`と必要なCAパスを設定し、ホスト名／CAを検証してください。認証情報をGitに含めないでください。キューテーブルへの読み取りアクセスは、ワーカーの書き込み権限とは別にKEDAに付与してください。

数値を1つ返してください。1時間より古い保留中のジョブをすべてフィルタリングすると、バックログが隠れることがあります。ワーカーには、原子的な処理対象の確保、重複排除、完了状態の管理も必要です。

### Cronと複数メトリクス

```yaml
# fixtures/keda-cron.yaml
# Alternative to the preceding podinfo HPA/ScaledObject.
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  scaleTargetRef:
    name: podinfo
  minReplicaCount: 3
  maxReplicaCount: 50
  triggers:
    - type: cron
      metadata:
        timezone: Asia/Seoul
        start: "0 9 * * 1-5"
        end: "0 18 * * 1-5"
        desiredReplicas: "20"
    - type: cron
      metadata:
        timezone: Asia/Seoul
        start: "30 11 * * 1-5"
        end: "30 13 * * 1-5"
        desiredReplicas: "40"
    - type: prometheus
      metricType: AverageValue
      metadata:
        serverAddress: http://prometheus.monitoring.svc:9090
        query: sum(rate(http_requests_total{namespace="scaling-demo",service="podinfo"}[2m]))
        threshold: "100"
        ignoreNullValues: "false"
```

営業時間中はレプリカを20個、昼休みの時間帯は40個にする設定を、メトリクスベースの需要と比較します。有効な要件のうち最も大きいものが適用されます。CronとPrometheusに任意の優先順位があるわけではありません。これらの時間帯以外の最小数は3です。夜間や週末のスケジュールを追加する際は、設定されたタイムゾーンで境界と重複をテストしてください。

現在のKEDAは`advanced.scalingModifiers`をサポートしています。数式が将来の機能であると説明したり、OR動作しかないと主張したりするのは誤りです。この例では、1つのワーカーが処理する**同じ単位のキューゲージ**を2つ組み合わせます。

```yaml
# fixtures/keda-composite.yaml
# Requires a worker that consumes both queues and the two named gauge series.
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: shared-queue-worker
  namespace: scaling-demo
spec:
  scaleTargetRef:
    name: shared-queue-worker
  minReplicaCount: 1
  maxReplicaCount: 30
  advanced:
    scalingModifiers:
      formula: queue_a + queue_b
      target: "50"
      activationTarget: "0"
      metricType: AverageValue
  triggers:
    - type: prometheus
      name: queue_a
      metadata:
        serverAddress: http://prometheus.monitoring.svc:9090
        query: sum(queue_messages_pending{queue="a"})
        threshold: "50"
        ignoreNullValues: "false"
    - type: prometheus
      name: queue_b
      metadata:
        serverAddress: http://prometheus.monitoring.svc:9090
        query: sum(queue_messages_pending{queue="b"})
        threshold: "50"
        ignoreNullValues: "false"
```

トリガー名は数式内で使用可能でなければならず、数式は数値メトリクスを返す必要があります。リソーストリガーや単位が異なるものを安易に組み合わせないでください。ANDに相当する動作が必要な場合は、条件付きの数値結果を設計し、処理の滞留、アクティベーション、障害処理をテストしてください。

### ScaledJob

これは、実際のワーカーイメージと`batch-worker` ServiceAccountが必要なテンプレートです。

```yaml
# fixtures/keda-job.yaml
# Supply an actual bounded, idempotent SQS consumer image and worker identity.
apiVersion: keda.sh/v1alpha1
kind: ScaledJob
metadata:
  name: batch-processor
  namespace: scaling-demo
spec:
  pollingInterval: 30
  minReplicaCount: 0
  maxReplicaCount: 20
  successfulJobsHistoryLimit: 5
  failedJobsHistoryLimit: 5
  scalingStrategy:
    strategy: default
  jobTargetRef:
    parallelism: 1
    completions: 1
    activeDeadlineSeconds: 600
    backoffLimit: 2
    template:
      spec:
        serviceAccountName: batch-worker
        restartPolicy: Never
        containers:
          - name: processor
            image: REPLACE_WITH_APPROVED_WORKER_IMAGE
            env:
              - name: SQS_QUEUE_URL
                value: https://sqs.ap-northeast-2.amazonaws.com/REPLACE_ACCOUNT/batch-queue
            resources:
              requests:
                cpu: 250m
                memory: 256Mi
  triggers:
    - type: aws-sqs-queue
      authenticationRef:
        name: keda-aws
      metadata:
        queueURL: https://sqs.ap-northeast-2.amazonaws.com/REPLACE_ACCOUNT/batch-queue
        queueLength: "1"
        awsRegion: ap-northeast-2
```

履歴の上限は秒数ではなく**件数**です。`queueLength: "1"`を指定しても、特定のメッセージとJobが厳密に一対一で対応するわけではありません。ワーカーはメッセージを受信、処理、削除し、再試行に耐えられる必要があります。Default、Accurate、Custom、Eagerの各戦略は、キューと実行中／保留中のJobが作成に与える影響がそれぞれ異なります。

ScaledJobのCronトリガーは、対象の時間帯にJobを繰り返し作成することがあります。「1日1回」の実行には、意図したschedule／timeZone、同時実行、再試行ポリシーを設定したKubernetes CronJobを使用してください。調整用の例で`autoscaling.keda.sh/paused-replicas`を誤って有効なままにしないでください。

## 3. VPAとインプレースリサイズ

VPAは主に**リソースrequests**を推奨します。limitsはcontrolledValuesと既存の比率によって変わり、独立した最適なlimitを常に計算するわけではありません。

### 公式チャートと推奨モード

公式のVPA chart 0.14.0とVPA 1.8.0を使用してください。既存のインストールにVPAを重ねてインストールしないでください。まずCRD／RBAC／設定の移行を確認してください。以下では、Webhook証明書にcert-manager／cainjectorを使用します。

```yaml
# fixtures/vpa-values.yaml
admissionController:
  replicas: 2
  certGen:
    enabled: false
  certManager:
    enabled: true
    createSelfSignedIssuer:
      enabled: true
recommender:
  replicas: 2
updater:
  replicas: 2
  extraArgs:
    - --in-place-skip-disruption-budget=false
```

```bash
helm upgrade --install vpa \
  https://github.com/kubernetes/autoscaler/releases/download/vertical-pod-autoscaler-chart-0.14.0/vertical-pod-autoscaler-0.14.0.tgz \
  --namespace vpa --create-namespace --kube-context "$TARGET_CONTEXT" \
  --values vpa-values.yaml
```

このチャートでは`replicas`を使用します。別のチャートの`replicaCount`やextraArgsの構造を混在させないでください。複数のrecommender／updaterレプリカに対してリーダー選出が有効になります。ここではDisruption Budgetのスキップを明示的に無効にしています。文書化されていないPrometheus履歴オプションを追加しても、機能する履歴パイプラインが自動的に構築されるわけではありません。

```yaml
# fixtures/vpa.yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: podinfo
  updatePolicy:
    updateMode: "Off"
  resourcePolicy:
    containerPolicies:
      - containerName: podinfo
        controlledResources: [cpu, memory]
        controlledValues: RequestsOnly
        minAllowed:
          cpu: 100m
          memory: 128Mi
        maxAllowed:
          cpu: "1"
          memory: 512Mi
```

`Off`はPodに推奨値を適用せず、推奨値を生成します。推奨値を適用する前に、requests／limits、クォータ、ノード容量を確認してください。同じDeploymentに対して複数の代替VPAをインストールしないでください。

| モード | VPA 1.8.0での動作 |
|---|---|
| `Off` | 推奨値のみ |
| `Initial` | Pod作成時に適用 |
| `Recreate` | 必要に応じて退去／再作成を通じて適用 |
| `InPlaceOrRecreate` | インプレース更新を試み、失敗した場合は再作成にフォールバック |
| `InPlace` | 退去へのフォールバックなしでインプレース更新を再試行。別途機能ゲートが必要 |
| `Auto` | 非推奨で、現在はRecreateと同等。明示的なモードを選択 |

VPA 1.8.0のインプレースモードに関して、Kubernetes 1.33以降であることやその他の前提条件を確認してください。古い`InPlaceOrRecreate` VPAゲートは1.7で削除されましたが、`InPlace`には`--feature-gates=InPlace=true`が必要です。`minReplicas`はupdaterの対象条件であり、その数のPodが利用可能であることを保証するものではありません。

### Kubernetesのリサイズ

インプレースPodリサイズは1.27でアルファとして始まり、1.33でベータ、1.35で安定版になりました。1.27以降のすべてのクラスターで、デフォルトで中断のない更新が可能という意味ではありません。サポートされるノード／ランタイム、QoS、リサイズポリシーを確認してください。

```yaml
# Container fragment; select the restart behavior required by the application.
resizePolicy:
  - resourceName: cpu
    restartPolicy: NotRequired
  - resourceName: memory
    restartPolicy: RestartContainer
```

このパッチはデモPodのCPU requestを変更します。resizeサブリソースを使用する前に、実際のPod名を確認してください。

```json
{
  "spec": {
    "containers": [
      {
        "name": "podinfo",
        "resources": {
          "requests": {"cpu": "200m"},
          "limits": {"cpu": "1"}
        }
      }
    ]
  }
}
```

```bash
kubectl --context "$TARGET_CONTEXT" patch pod "$POD_NAME" -n scaling-demo \
  --subresource=resize --type=strategic --patch-file=resize-patch.json
kubectl --context "$TARGET_CONTEXT" get pod "$POD_NAME" -n scaling-demo -o json |
  jq '.status.conditions[]? | select(.type | startswith("PodResize"))'
```

`PodResizePending`のDeferred／Infeasibleの理由と、`PodResizeInProgress`を確認してください。古い`.status.resize`フィールドだけに頼らないでください。`RestartContainer`ポリシーによりコンテナが再起動しても、Pod自体は残ることがあります。QoSの変更、サポート対象外のinit／ephemeralコンテナ、ノードポリシー、オペレーティングシステムによって、さらに制限が加わります。

Podを直接リサイズしても、Deploymentテンプレートは永続的には更新されません。Podの置き換え後も意図した設定を維持する場合は、VPAまたはGitを通じて設定を永続化してください。

### GoldilocksとHPAの併用

```yaml
# fixtures/goldilocks-values.yaml
vpa:
  enabled: false
controller:
  enabled: true
dashboard:
  enabled: true
  service:
    type: ClusterIP
```

```bash
helm repo add fairwinds-stable https://charts.fairwinds.com/stable
helm repo update
helm upgrade --install goldilocks fairwinds-stable/goldilocks \
  --version 11.2.0 --namespace goldilocks --create-namespace \
  --kube-context "$TARGET_CONTEXT" --values goldilocks-values.yaml
```

既存のVPAインストールを再利用し、ダッシュボードはClusterIPのままにしてください。確認には、認証された内部経路またはlocalhostへのポートフォワードを使用してください。NamespaceでGoldilocksを有効にするとVPAが作成されることがあるため、既存の手動管理VPAターゲットと管理が競合しないようにしてください。

CPU使用率を使うHPAと、VPAによるCPU requestの変更は、使用率の分母を通じて相互に影響します。`Initial`でも新しいPodのrequestは変更されます。推奨値から始めるか、VPAでサイズを調整する一方、HPAにはRPS／バックログなどのワークロードメトリクスを使用し、組み合わせた動作を検証してください。CPU HPAとメモリのみのVPAの併用でも、再起動／スケジューリングへの影響があります。

## 4. Pod削除コスト

このアノテーションは、ReplicaSetのスケールダウンにおける**ベストエフォートの選好**です。ノードの中断、退去、Job、StatefulSet、異なるDeployment間のレプリカ比率に対するグローバルな優先順位ではありません。

```yaml
metadata:
  annotations:
    controller.kubernetes.io/pod-deletion-cost: "100"
```

現在のReplicaSetの並び替えでは、まず割り当て、Podのフェーズ、準備状態を比較し、次に削除コストを比較します。その後にノード上のレプリカ密度、準備完了からの経過時間、再起動回数、作成時刻が考慮されます。コストが低くても、ほかの候補すべてより常に優先されるわけではありません。

値の範囲は符号付き32ビット整数で、デフォルトは0です。優先度を変更する前に、**同じReplicaSet**に属するPodの管理元と現在の状態を確認してください。

```bash
kubectl --context "$TARGET_CONTEXT" get pod "$POD_A" "$POD_B" \
  -n scaling-demo -o json |
  jq '.items[] | {name:.metadata.name,node:.spec.nodeName,
    owners:.metadata.ownerReferences,phase:.status.phase}'

kubectl --context "$TARGET_CONTEXT" annotate pod "$POD_A" -n scaling-demo \
  controller.kubernetes.io/pod-deletion-cost=-100 --overwrite
kubectl --context "$TARGET_CONTEXT" annotate pod "$POD_B" -n scaling-demo \
  controller.kubernetes.io/pod-deletion-cost=100 --overwrite
```

Podテンプレート内の全Podに同じコストを設定しても、Pod間に差は生まれません。通常、CREATEアドミッションWebhookは、将来割り当てられるノードを知ることができません。`preStop`が実行されるのは削除対象の選択後であり、その選択に影響するには遅すぎます。

実際に動的コントローラーを構築するには、バインド後の処理、コントローラーの所有者／UIDの正確な確認、範囲を限定したpatch権限、アノテーションがnilの場合の処理、watchの再接続、APIエラーの処理が必要です。Podの準備完了は作業の完了を意味しません。また、Jobの進捗をアノテーションに記録しても、Jobの終了がReplicaSetの削除コストのルールに従うようにはなりません。

## 5. Spotへの配置と終了処理

以下は、既存の`default` NodeClassがあるデモ用Auto Modeクラスターを前提としています。両方のプールが同じワークロードラベルを提供するため、どちらのキャパシティタイプも対象になり得ます。

```yaml
# fixtures/nodepools.yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: web-spot
spec:
  weight: 100
  template:
    metadata:
      labels:
        workload-type: web
    spec:
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
      requirements:
        - key: karpenter.sh/capacity-type
          operator: In
          values: [spot]
        - key: kubernetes.io/arch
          operator: In
          values: [amd64, arm64]
        - key: node.kubernetes.io/instance-type
          operator: In
          values: [m7i.large, m7i.xlarge, m7g.large, m7g.xlarge, c7i.large, c7g.large]
  limits:
    cpu: "100"
    memory: 200Gi
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 5m
    budgets:
      - nodes: "10%"
---
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: web-ondemand
spec:
  weight: 10
  template:
    metadata:
      labels:
        workload-type: web
    spec:
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
      requirements:
        - key: karpenter.sh/capacity-type
          operator: In
          values: [on-demand]
        - key: kubernetes.io/arch
          operator: In
          values: [amd64, arm64]
        - key: node.kubernetes.io/instance-type
          operator: In
          values: [m7i.large, m7i.xlarge, m7g.large, m7g.xlarge, c7i.large, c7g.large]
  limits:
    cpu: "50"
    memory: 100Gi
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 10m
    budgets:
      - nodes: "10%"
```

weightが大きいほど、プロビジョニング時に優先されます。ただし、Spotのキャパシティがすべて枯渇するまでOn-Demandが使用されないこと、Spotの使用割合が一定になること、フォールバック用のキャパシティが事前に予約されることを保証するものではありません。既存のノード、スケジューリング制約、AZ／インスタンスタイプの利用可能性、クォータ、キャパシティが結果に影響します。

Auto Mode／Karpenterでは、Spot／On-Demandの指定に`karpenter.sh/capacity-type`を使用します。マネージドノードグループの`eks.amazonaws.com/capacityType`やカスタムtaintとは区別してください。この例では`kubernetes.io/capacity-type`は使用しません。

### 配置パッチとPDB

```yaml
# fixtures/placement-patch.yaml
# Kustomize strategic-merge patch for application.yaml; not standalone.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  template:
    spec:
      nodeSelector:
        workload-type: web
      affinity:
        nodeAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 80
              preference:
                matchExpressions:
                  - key: karpenter.sh/capacity-type
                    operator: In
                    values: [spot]
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: podinfo
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: podinfo
```

```yaml
# fixtures/pdb.yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: podinfo
  namespace: scaling-demo
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: podinfo
```

```yaml
# fixtures/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - application.yaml
  - hpa.yaml
  - nodepools.yaml
  - pdb.yaml
patches:
  - path: placement-patch.yaml
```

ファイルを同じディレクトリに置いて、`kustomize build .`の結果を確認してください。このパッチは単独で使えるDeploymentではありません。`ScheduleAnyway`はソフトな制約であり、`DoNotSchedule`の成否も、条件を満たすトポロジードメインの有無に左右されます。トポロジー分散制約は、任意の80/20の比率や余剰ノードを作り出すものではありません。

PDBが制約するのは、サポートされている自発的な退去です。HPA／ReplicaSetによるレプリカ数の削減や、実際のSpotノード喪失を防ぐことはできません。`minAvailable: 2`を指定しても、常に2つのPodが稼働すると保証されるわけではありません。

### 中断とグレースフルシャットダウン

Auto Modeが管理する中断処理に、別のドレインコントローラーを重ねないでください。自己管理Karpenterでは、中断キュー／EventBridgeの設定と権限が必要です。Node Termination Handlerは、ノードの動作モードを明確に特定し、必要条件をすべて満たしている場合に限り使用してください。

Spotの通知を受けても、アプリケーションに120秒残されている保証があると解釈しないでください。休止の例外、検知／ドレイン／終了の遅延、実際の期限を考慮してください。

`terminationGracePeriodSeconds`は**Pod spec**に属し、preStopはその時間を消費します。実際のSIGTERM／ドレイン動作を実装し、readinessが解除された後の接続、メッセージ、再試行の処理を検証してください。`/tmp/unhealthy`に触れてもHTTPプローブが自動的に失敗するわけではありません。「close connections」と出力してもデータベースプールは閉じられません。

外部通知／Pushgatewayへの呼び出しによって終了処理が無期限にブロックされないようにしてください。PriorityClassと削除コストでSpotによる回収を防ぐことはできません。

### コストとキャパシティ

CPU requestのゲージに対する`increase()`は、ノードの稼働時間ではありません。実際の稼働時間と、それに対応する時間／AZ／プラットフォーム／購入タイプ別のコストデータを使用してください。価格データが欠落している場合に、無料として扱ってはいけません。

実際の支出を、同等の使用量を前提として明確に定義したOn-Demandの基準と比較してください。Savings Plans／RI、EKS／Auto Mode、ストレージ、ネットワーク、再試行、アイドルキャパシティをどのように含めるかを明記してください。「70%割引」や「80/20の構成で少なくとも50%節約」といった固定値は保証されません。

特定用途のCapacity Reservationを作成しても、NodePoolが自動的にそれを利用するわけではありません。サポート対象のNodeClassセレクター、AZ／インスタンスタイプの一致、料金、未使用キャパシティを確認してください。可用性要件に応じた負荷テストと障害テストを通じて、フォールバック設計を検証してください。

## 参考資料

- [HPAの動作](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)
- [KEDA 2.21 ScaledObject](https://keda.sh/docs/2.21/reference/scaledobject-spec/)
- [KEDA 2.21 ScaledJob](https://keda.sh/docs/2.21/reference/scaledjob-spec/)
- [VPA 1.8.0の機能](https://github.com/kubernetes/autoscaler/blob/vertical-pod-autoscaler-1.8.0/vertical-pod-autoscaler/docs/features.md)
- [Podのリサイズ](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)
- [ReplicaSetの削除コスト](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/#pod-deletion-cost)
- [章末クイズ](../quizzes/ops/06-scaling-strategies-quiz.md)

< [前へ: GitOpsの自動化](05-gitops-automation.md) | [目次](README.md) | [次へ: 運用アラート](07-observability-alerts.md) >
