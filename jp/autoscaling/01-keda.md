# KEDA（Kubernetes Event-driven Autoscaling）

> **バージョン例**: KEDA/Helm chart 2.21.2。以下のテスト済み Kubernetes バージョンマトリックスを参照してください。
> **最終更新日**: 2026年12月19日

## 目次
- [はじめに](#introduction)
- [アーキテクチャ](#architecture)
- [インストールと設定](#installation-and-configuration)
- [Scaler](#scalers)
- [カスタムメトリクスによるスケーリング](#custom-metric-scaling)
- [Twitter メトリクスによるスケーリング](#twitter-metric-scaling)
- [Google Calendar によるスケーリング](#google-calendar-scaling)
- [Istio メトリクスによるスケーリング](#istio-metric-scaling)
- [Cron に基づくスケーリング](#cron-based-scaling)
- [Amazon EKS との統合](#integration-with-amazon-eks)
- [ベストプラクティス](#best-practices)
- [トラブルシューティング](#troubleshooting)
- [まとめ](#conclusion)

## はじめに

KEDA（Kubernetes Event-driven Autoscaling）は、Kubernetes アプリケーションのイベント駆動型オートスケーリングを実現するオープンソースプロジェクトです。KEDA は Kubernetes 標準の Horizontal Pod Autoscaler（HPA）を拡張し、CPU やメモリの使用量以外にも、さまざまなイベントソースやメトリクスに基づいてワークロードをスケーリングできるようにします。

### KEDA の主な利点

1. **イベント駆動型スケーリング**: さまざまなイベントソース（メッセージキュー、データベース、ストリームなど）に基づくスケーリング
2. **ゼロへのスケーリング**: 対応するイベントトリガーによって、アイドル状態のワークロードを起動できます。そのワークロードの最小数、アクティベーションしきい値、クールダウンを設定してください。
3. **多様な Scaler のサポート**: 50 種類以上の組み込み Scaler と、カスタム Scaler のサポート
4. **Kubernetes ネイティブ**: 既存の Kubernetes HPA と統合
5. **クラウドに依存しない**: 必要な API、ネットワークアクセス、ID 設定を備えた互換性のある Kubernetes ディストリビューションで実行可能
6. **デプロイモデル**: 標準インストールには、Operator、メトリクス API サーバー、アドミッション Webhook が含まれます。

### 既存のスケーリング方式との比較

| 機能 | KEDA | Kubernetes HPA | クラウドプロバイダーの Autoscaler |
|---------|------|----------------|---------------------------|
| メトリクスソース | 組み込みイベント Scaler と外部 Scaler | 適切なアダプターを介したリソース、カスタム、外部メトリクス | 製品による |
| ゼロへのスケーリング | 対応するトリガーと設定 | バージョン／機能による。Kubernetes 1.37 ベータではオブジェクト／外部メトリクスによるゼロへのスケーリングをサポート | 製品による |
| イベント駆動型 | イベントソースとの統合とアクティベーション | カスタム／外部メトリクスアダプターを介して可能 | 製品による |
| クラウドに依存しない | ✅ | ✅ | ❌ |
| デプロイの複雑さ | Operator、メトリクスサーバー、Webhook、認証情報 | 組み込みコントローラー。アダプターが必要な場合あり | 製品による |
| カスタムメトリクス | Scaler との統合、または HTTP/gRPC プロデューサー | 適切なメトリクスアダプターが必要 | 製品による |

## アーキテクチャ

KEDA は Kubernetes Operator パターンに基づいており、外部メトリクスソースを監視して Kubernetes HPA を自動的に管理します。

![KEDA operator manages ScaledObject activation and HPA lifecycle, exposes scaler results to the metrics API server, and directly creates Jobs for ScaledJob. The HPA manages nonzero ScaledObject replicas; admission webhooks validate resources.](../.gitbook/assets/en-autoscaling-01-keda-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-01-keda-0.html)


### 主なコンポーネント

1. **KEDA Operator**: ScaledObject とその HPA を調整し、ゼロからのアクティベーション／停止を処理し、ScaledJob 用の Job を作成します。
2. **KEDA Metrics Server**: Operator のメトリクスサービスを介して Scaler の結果を取得し、集約 Kubernetes API を通じて外部メトリクスを提供します。
3. **ScaledObject**: Deployment、StatefulSet などのスケーリング設定を定義します。
4. **ScaledJob**: Kubernetes Job のスケーリング設定を定義します。
5. **トリガー／Scaler**: イベントソースのメトリクスを取得してアクティベーションを評価します。アドミッション Webhook は、サポート対象リソースの設定を検証します。

### 動作の仕組み

1. ScaledObject は、同じ namespace 内の互換性のあるスケーリング対象を参照します。KEDA はその対象に対して HPA を 1 つ管理します。対象ごとにスケーリングを所有するものは 1 つにしてください。
2. ワークロードがゼロの間も含め、Operator は `pollingInterval` に従ってトリガーをポーリングし、アクティベーションを確認します。
3. レプリカ数がゼロでない場合、HPA はメトリクス API サーバーと Operator を介して外部メトリクスを要求します。HPA の同期設定とメトリクスのキャッシュ設定は、クエリ頻度に影響します。
4. HPA はゼロでないレプリカ数を調整し、KEDA はアクティベーションと設定済みのゼロへのスケーリングのクールダウンを処理します。`cooldownPeriod` は、N 個から 1 個への HPA のスケールダウン安定化を置き換えるものではありません。
5. ScaledJob は別の経路をたどります。KEDA はイベントとスケーリング戦略に従ってバッチ Job を作成します。これらの Job に対して HPA は作成しません。

## インストールと設定

以下の例はそれぞれ代替案であり、1 つのマニフェスト一式ではありません。参照されているワークロード、Service、Secret、イメージを用意し、アカウント、キュー、URL、イメージのプレースホルダーを置き換えてください。同じ対象に複数の ScaledObject／HPA を関連付けないでください。オートスケーリングがレプリカ数を管理するようになったら、`spec.replicas` の GitOps／apply による管理主体を調整してください。これらの手順は、本番環境へのデプロイや測定を行っていません。

Kubernetes 1.37 では、オブジェクト／外部メトリクスによる HPA のゼロへのスケーリングがベータ機能として導入され、`HPAScaleToZero` によってデフォルトで有効になります。CPU／メモリのみのメトリクスでは、ゼロからアクティベーションすることはできません。この機能によって KEDA 2.21 の Operator／HPA の役割分担が変わるわけではなく、Kubernetes 1.37 との互換性が確認されたわけでもありません。

### 前提条件

- プロバイダーと選択した KEDA リリースがサポートする Kubernetes バージョンを選択してください。KEDA 2.21 のデプロイメントドキュメントでは、**1.34～1.36 のテスト済みマトリックス**が公開されています。このマトリックスは 1.37 との互換性を示すものではありません。その組み合わせは個別に検証してください。
- KEDA 2.20 からアップグレードする場合は、まず[2.21 移行ガイド](https://keda.sh/docs/2.21/migration/#upgrading-from-keda-220-to-221)を確認してください。CVE-2026-77524 の修正として、2.21 では Vault Kubernetes 認証と `boundServiceAccountToken` に対し、デフォルトで ServiceAccount トークンの audience を強制します（`operator.serviceAccountTokens.mode: enforce-audience`）。また、Temporal Scaler の非推奨設定が削除され、Azure Pipelines の `scaleOnInFlight` のデフォルト値が変更されます。この章の例では、これらの認証方式や Scaler は使用していません。2.21.2 はセキュリティリリースであり、MySQL の `allowAllFiles` の処理と、`KEDA_RESTRICT_SECRET_ACCESS=true` の場合の Secret 解決方法も変更されています。アップグレード前にリリースノートを確認してください（この例ではデフォルト設定の namespace 単位の TriggerAuthentication を使用しています）。独自の TLS 証明書を使用する場合、KEDA の証明書 Secret にある `ca.crt` には `tls.crt` を発行した CA を含める必要があります。システムストアにしか存在しない CA は、Operator とメトリクスサーバー間では信頼されなくなりました。両方のコンポーネントで `KEDA_SERVICE_TRUST_SYSTEM_CA_POOL=true` を設定すれば従来の動作に戻せますが、推奨されません。この例では、デフォルトの自己生成証明書を使用します。
- kubectl の設定済み環境
- Helm（任意）

### インストール方法

#### 1. Helm を使用したインストール

```bash
helm repo add kedacore https://kedacore.github.io/charts
helm repo update
helm install keda kedacore/keda --version 2.21.2 --namespace keda --create-namespace
```

#### 2. YAML マニフェストを使用したインストール

```bash
kubectl apply --server-side -f https://github.com/kedacore/keda/releases/download/v2.21.2/keda-2.21.2.yaml
```

#### 3. インストールの確認

```bash
kubectl get deployments,pods -n keda
kubectl wait --for=condition=Available deployment --all -n keda --timeout=180s
kubectl get apiservice v1beta1.external.metrics.k8s.io
```

出力例（名前／数は Chart の設定によって異なります。これは実行時に取得した出力ではありません）:
```
NAME                                      READY   STATUS    RESTARTS   AGE
keda-operator-<hash>-<id>                  1/1     Running   0          1m
keda-operator-metrics-apiserver-<hash>-<id> 1/1     Running   0          1m
keda-admission-webhooks-<hash>-<id>        1/1     Running   0          1m
```

### 基本設定

後述の IRSA の値は、アップグレードを適用する前に、固定した同じ Helm values にマージする必要があります。ID を変更するときは、ServiceAccount の annotation が反映されたことを確認し、通常のロールアウト手順で Operator の Pod を再起動してください。

以下の値は Helm chart 2.21.2 に対応しています。Operator のレプリカを 2 つにするのは、リーダー選出の待機用であり、調整を行う Operator が 2 つ同時に稼働するわけではありません。メトリクスサーバーの冗長性も API 集約ルーティングに左右され、エンドツーエンドの高可用性を完全に保証するものではありません。リソース値は開始点であり、測定に基づく値ではありません。

#### Helm values ファイルを使用したカスタム設定

```yaml
operator:
  replicaCount: 2
metricsServer:
  replicaCount: 1
resources:
  operator:
    limits:
      cpu: '1'
      memory: 1000Mi
    requests:
      cpu: 100m
      memory: 100Mi
  metricServer:
    limits:
      cpu: '1'
      memory: 1000Mi
    requests:
      cpu: 100m
      memory: 100Mi
  webhooks:
    limits:
      cpu: '1'
      memory: 1000Mi
    requests:
      cpu: 100m
      memory: 100Mi
logging:
  operator:
    level: info
  metricServer:
    level: 0
```

```bash
helm upgrade --install keda kedacore/keda --version 2.21.2 --namespace keda --create-namespace -f values.yaml
```

## Scaler

KEDA はさまざまなイベントソース向けの Scaler を提供します。それぞれの Scaler は特定のイベントソースからメトリクスを収集し、それに基づいてワークロードをスケーリングします。

### 主な Scaler

KEDA は 50 種類以上の Scaler をサポートしており、主なものは次のとおりです。

1. **メッセージキュー**:
   - Apache Kafka
   - RabbitMQ
   - AWS SQS
   - Azure Service Bus
   - Google Cloud Pub/Sub

2. **データベース**:
   - MySQL
   - PostgreSQL
   - MongoDB
   - Redis

3. **ストリーミングプラットフォーム**:
   - Apache Kafka
   - AWS Kinesis
   - Azure Event Hubs

4. **クラウドサービス**:
   - AWS CloudWatch
   - Azure Monitor
   - Google Cloud Monitoring

5. **その他**:
   - Prometheus
   - InfluxDB
   - Cron
   - CPU/Memory

### 基本的な ScaledObject の例

対象の namespace に `rabbitmq-credentials` を作成し、完全な認証済み AMQP/AMQPS 接続 URI を含む `host` キーを設定してください。参照される `rabbitmq-consumer` Deployment は、すでにそのキューからメッセージを受信するよう設定されている必要があります。ネットワークが隔離されていない環境では、信頼性を検証した TLS を優先してください。この例では、ブローカーのデプロイや認証情報の生成は行いません。

```yaml
apiVersion: keda.sh/v1alpha1
kind: TriggerAuthentication
metadata:
  name: rabbitmq-auth
  namespace: default
spec:
  secretTargetRef:
  - parameter: host
    name: rabbitmq-credentials
    key: host
---
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: rabbitmq-scaledobject
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: rabbitmq-consumer
  pollingInterval: 15
  cooldownPeriod: 30
  minReplicaCount: 0
  maxReplicaCount: 30
  triggers:
  - type: rabbitmq
    metadata:
      protocol: amqp
      queueName: hello
      mode: QueueLength
      value: '5'
    authenticationRef:
      name: rabbitmq-auth
```

### 基本的な ScaledJob の例

上記の `rabbitmq-auth` と `rabbitmq-credentials` を再利用します。処理量に上限のある作業を受信し、確認応答を返して終了する、実際に利用できる Worker イメージを指定してください。そうしないと Job は完了しません。再試行によって処理が繰り返される場合があるため、アプリケーション側で冪等性を確保し、適切な確認応答／可視性タイムアウトを設定してください。`jobTargetRef` は JobSpec であり、別の Job や PodTemplate が入れ子になるものではありません。

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledJob
metadata:
  name: rabbitmq-scaledjob
  namespace: default
spec:
  jobTargetRef:
    template:
      spec:
        containers:
        - name: rabbitmq-worker
          image: rabbitmq-worker:latest
          imagePullPolicy: Always
          env:
          - name: RABBITMQ_HOST
            valueFrom:
              secretKeyRef:
                name: rabbitmq-credentials
                key: host
        restartPolicy: Never
    backoffLimit: 4
  pollingInterval: 15
  maxReplicaCount: 30
  successfulJobsHistoryLimit: 5
  failedJobsHistoryLimit: 5
  triggers:
  - type: rabbitmq
    metadata:
      protocol: amqp
      queueName: hello
      mode: QueueLength
      value: '5'
    authenticationRef:
      name: rabbitmq-auth
```
## カスタムメトリクスによるスケーリング

KEDA では、さまざまな組み込み Scaler に加えて、カスタムメトリクスに基づくスケーリングも柔軟に行えます。これにより、ビジネス要件に合わせた独自のスケーリングロジックを実装できます。

### External Metrics API の使用

このカウンターの例では `rate(...[2m])` を使用するため、目標値は累積合計ではなく、レプリカごとのイベント数／秒です。Prometheus クエリは単一の数値を返す必要があります。`ignoreNullValues: false` にすると、系列が存在しない場合にエラーとして扱われます。空の結果がゼロを意味するのか、テレメトリーの停止を意味するのかを意図的に決めてください。

Prometheus などの外部メトリクスソースを使って、カスタムメトリクスに基づくスケーリングを実装できます。

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: custom-metrics-scaler
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: my-app
  minReplicaCount: 1
  maxReplicaCount: 10
  triggers:
  - type: prometheus
    metadata:
      serverAddress: http://prometheus-server.monitoring.svc.cluster.local
      threshold: '100'
      query: sum(rate(custom_metric_total{namespace="default",pod=~"my-app-.*"}[2m]))
      ignoreNullValues: 'false'
```

### HTTP Scaler の使用

これは数値のエンドポイントデータを扱う `metrics-api` Scaler であり、アクティベーションのためにリクエストを傍受してバッファリングする別個の KEDA HTTP アドオンではありません。特にワークロードがゼロの場合も含め、エンドポイントはスケーリング対象のワークロードとは独立して利用可能である必要があります。

スケーリング用のメトリクスは HTTP エンドポイントから取得できます。

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: http-scaler
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: my-app
  minReplicaCount: 1
  maxReplicaCount: 10
  triggers:
  - type: metrics-api
    metadata:
      targetValue: '100'
      url: https://metrics.example.com/metrics
      valueLocation: value
```

### カスタム Scaler の開発

以下の Go の例は、**組み込みの `metrics-api` Scaler 用の HTTP JSON メトリクスプロデューサー**であり、Kubernetes の external.metrics.k8s.io や KEDA の external-scaler プロトコルを実装したものではありません。KEDA の `external`／`external-push` サービスは、代わりにドキュメントで規定された gRPC メソッド `IsActive`、`GetMetricSpec`、`GetMetrics` と、プッシュによるアクティベーションの場合は `StreamIsActive` を実装します。

1. メトリクスサーバーの実装:

完全な Go サーバーは、数値の `value` と RFC3339 形式の `observed_at` を持つ、アトミックに置き換えられる JSON スナップショット `METRICS_FILE` を読み込みます。別個のビジネスメトリクスプロデューサーがこのファイルを書き込む必要があります。ファイルがない場合、内容が無効または負の値の場合、あるいはデータが 2 分より古い場合は HTTP503 を返します。以下の ScaledObject を使う前に、このサーバーをビルドして、対応する Service とともにデプロイしてください。これは集約 Kubernetes API サーバーではありません。

```go
package main

import (
    "encoding/json"
    "errors"
    "io"
    "log"
    "net/http"
    "os"
    "time"
)

type snapshot struct {
    Value *float64 `json:"value"`
    ObservedAt time.Time `json:"observed_at"`
}

func metricsHandler(path string) http.HandlerFunc {
    return func(w http.ResponseWriter, r *http.Request) {
        if r.Method != http.MethodGet {
            w.Header().Set("Allow", "GET")
            http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
            return
        }
        f, err := os.Open(path)
        if err != nil {
            http.Error(w, "metric unavailable", http.StatusServiceUnavailable)
            return
        }
        defer f.Close()
        var v snapshot
        decoder := json.NewDecoder(io.LimitReader(f, 1<<20))
        if err = decoder.Decode(&v); err == nil {
            var extra any
            if err = decoder.Decode(&extra); !errors.Is(err, io.EOF) {
                http.Error(w, "invalid snapshot", http.StatusServiceUnavailable)
                return
            }
        } else {
            http.Error(w, "invalid snapshot", http.StatusServiceUnavailable)
            return
        }
        age := time.Since(v.ObservedAt)
        if v.Value == nil || *v.Value < 0 || v.ObservedAt.IsZero() || age < -5*time.Second || age > 2*time.Minute {
            http.Error(w, "stale or invalid metric", http.StatusServiceUnavailable)
            return
        }
        w.Header().Set("Content-Type", "application/json")
        w.Header().Set("Cache-Control", "no-store")
        _ = json.NewEncoder(w).Encode(v)
    }
}

func main() {
    path := os.Getenv("METRICS_FILE")
    if path == "" { log.Fatal("METRICS_FILE is required") }
    mux := http.NewServeMux()
    mux.HandleFunc("/metrics", metricsHandler(path))
    server := &http.Server{
        Addr: ":8080", Handler: mux,
        ReadHeaderTimeout: 5 * time.Second,
        WriteTimeout: 10 * time.Second,
        IdleTimeout: 60 * time.Second,
    }
    log.Fatal(server.ListenAndServe())
}
```

2. KEDA との統合:

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: custom-scaler
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: my-app
  minReplicaCount: 1
  maxReplicaCount: 10
  triggers:
  - type: metrics-api
    metadata:
      targetValue: '100'
      url: http://custom-metrics-server:8080/metrics
      valueLocation: value
```

## Twitter メトリクスによるスケーリング

この例では、X API（旧 Twitter）v2 の recent-counts エンドポイントを使用します。収集時点の 30 秒前を終点とする 5 分間のウィンドウ内で一致した件数を数えます。これは累積件数でも、瞬間的な投稿速度でもありません。想定する用途に応じて、アカウントのアクセス権、クエリの意味、課金、レート制限を確認してください。

### 前提条件

- Recent Post の件数にアクセスできる X 開発者アプリケーションと、アプリの Bearer Token。この例は API アクセスや費用を保証するものではありません。
- メトリクスを収集して公開するサービス

### 実装手順

1. Twitter メトリクスコレクターサービスを実装する:

この単独の例を `app.py` として保存し、Flask、requests、Gunicorn の依存関係とともにコレクターイメージに含めてください。デプロイでは Gunicorn の Worker を 1 つにし、`app:create_app()` を指定することで、WSGI 環境でバックグラウンドコレクターが実際に起動するようにします。Worker／レプリカが複数あると、API のポーリング回数がその分増えます。件数の一部のみが返された場合、レート制限に達した場合、または認証エラーが発生した場合は、失敗後に HTTP503 を返します。切り詰められた検索ページをレートとして黙って使用することはありません。API の利用条件に応じてポーリング間隔を調整してください。

```python
import datetime as dt
import os
import threading
import time

import requests
from flask import Flask, jsonify

TOKEN = os.environ["X_BEARER_TOKEN"]
QUERY = os.environ.get("X_QUERY", "#kubernetes")
POLL_SECONDS = 60
MAX_AGE_SECONDS = 120
METRIC_NAME = "tweet_count"


def fetch_value():
    # Five-minute window ending 30 seconds ago; not a lifetime count or live rate.
    end = dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=30)
    start = end - dt.timedelta(minutes=5)
    response = requests.get(
        "https://api.x.com/2/tweets/counts/recent",
        headers={"Authorization": f"Bearer {TOKEN}"},
        params={"query": QUERY, "granularity": "minute",
                "start_time": start.isoformat(), "end_time": end.isoformat()},
        timeout=(3, 10),
    )
    response.raise_for_status()
    body = response.json()
    meta = body["meta"]
    # Never silently scale from a partial result or an API error payload.
    if body.get("errors") or meta.get("next_token"):
        raise ValueError("incomplete counts response")
    value = meta["total_tweet_count"]
    if type(value) is not int or value < 0:
        raise ValueError("invalid count")
    return value


def create_app():
    app = Flask(__name__)
    lock = threading.Lock()
    state = {"value": None, "updated": 0.0, "healthy": False}

    def collect():
        while True:
            try:
                value = fetch_value()
                if type(value) is not int or value < 0:
                    raise ValueError("invalid metric")
                with lock:
                    state.update(value=value, updated=time.monotonic(), healthy=True)
            except Exception as exc:
                with lock:
                    state["healthy"] = False
                app.logger.warning("Metric refresh failed: %s", type(exc).__name__)
            time.sleep(POLL_SECONDS)

    @app.get("/metrics")
    def get_metrics():
        with lock:
            current = state.copy()
        if not current["healthy"] or time.monotonic() - current["updated"] > MAX_AGE_SECONDS:
            return jsonify(error="metric unavailable or stale"), 503
        response = jsonify({METRIC_NAME: current["value"]})
        response.headers["Cache-Control"] = "no-store"
        return response

    threading.Thread(target=collect, daemon=True).start()
    return app


if __name__ == "__main__":
    # Local development only; use a WSGI server for the deployment example.
    create_app().run(host="127.0.0.1", port=8080)
```

2. メトリクスコレクターサービスをデプロイする:

デプロイ前にコレクターイメージをビルドし、タグを固定してください。トークンファイルをすでに用意しておき、値をシェル引数に含めずに Secret の入力として作成します。

```bash
kubectl create secret generic twitter-api-secrets --namespace default --from-file=bearer-token=./x-bearer-token
```

このコマンドを実行すると Kubernetes Secret が作成されます。この監査中には実行していません。元のファイルをバージョン管理に含めないでください。

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: twitter-metrics-collector
  namespace: default
spec:
  replicas: 1
  selector:
    matchLabels:
      app: twitter-metrics-collector
  template:
    metadata:
      labels:
        app: twitter-metrics-collector
    spec:
      containers:
      - name: collector
        image: twitter-metrics-collector:latest
        ports:
        - containerPort: 8080
        env:
        - name: X_BEARER_TOKEN
          valueFrom:
            secretKeyRef:
              name: twitter-api-secrets
              key: bearer-token
        command:
        - gunicorn
        args:
        - --bind
        - 0.0.0.0:8080
        - --workers
        - '1'
        - --threads
        - '4'
        - app:create_app()
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            memory: 256Mi
        readinessProbe:
          httpGet:
            path: /metrics
            port: 8080
          periodSeconds: 10
          failureThreshold: 3
      automountServiceAccountToken: false
---
apiVersion: v1
kind: Service
metadata:
  name: twitter-metrics-collector
  namespace: default
spec:
  selector:
    app: twitter-metrics-collector
  ports:
  - port: 80
    targetPort: 8080
```

3. KEDA ScaledObject を設定する:

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: twitter-scaler
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: twitter-processor
  minReplicaCount: 1
  maxReplicaCount: 20
  pollingInterval: 15
  cooldownPeriod: 30
  triggers:
  - type: metrics-api
    metadata:
      targetValue: "10"
      url: "http://twitter-metrics-collector/metrics"
      valueLocation: "tweet_count"
```

デフォルトの AverageValue では、件数と目標値の比率をもとに、設定された範囲内のレプリカ数が提案されます。これは処理スループットを直接モデル化するものではありません。コレクターは独立して 1 レプリカで動作し、利用できない場合は 503 を返します。上流の障害だけを理由に再起動させる Liveness Probe はありません。本番利用には、認証情報、制限、ライフサイクル処理、可観測性の検証も必要です。

## Google Calendar によるスケーリング

この例では、Google Calendar の**次の 1 時間に重なる**イベントインスタンス数を数えます。進行中のイベントも含まれます。`timeMin` はイベントの終了時刻、`timeMax` は開始時刻を絞り込みます。すべてのページを数え、収集が一部にとどまった場合、失敗した場合、またはデータが古い場合は、誤ってゼロを返すのではなく、メトリクスを利用不可として返します。

### 前提条件

- Calendar API を有効にし、特定の共有カレンダーへの読み取りアクセス権を持つサービスアカウントを使用します。実際のカレンダー ID を設定してください。`primary` は、そのサービスアカウントとユーザーのカレンダーを共有する代わりにはなりません。
- メトリクスを収集して公開するサービス

### 実装手順

1. Google Calendar メトリクスコレクターサービスを実装する:

この別個の例を `app.py` として保存し、Flask、requests、google-auth、Gunicorn を含む独自のイメージを作成してください。単一のコレクタースレッドがすべてのページをたどり、トークンの繰り返しやページ数の上限に達した場合は失敗を報告します。この値は重複するイベントインスタンス数であり、参加者数や必要なレプリカ数ではありません。サービスアカウントにはカレンダーへのアクセス権を付与する必要があります。OAuth スコープだけではアクセス権は付与されません。

```python
import datetime as dt
import os
import threading
import time
from urllib.parse import quote

from flask import Flask, jsonify
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

CALENDAR_ID = os.environ["CALENDAR_ID"]
SERVICE_ACCOUNT_FILE = "/etc/secrets/service-account.json"
POLL_SECONDS = 300
MAX_AGE_SECONDS = 360
METRIC_NAME = "upcoming_events"


def fetch_value():
    credentials = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE,
        scopes=["https://www.googleapis.com/auth/calendar.readonly"],
    )
    now = dt.datetime.now(dt.timezone.utc)
    params = {"timeMin": now.isoformat(),
              "timeMax": (now + dt.timedelta(hours=1)).isoformat(),
              "singleEvents": "true", "showDeleted": "false",
              "orderBy": "startTime", "maxResults": 2500}
    url = f"https://www.googleapis.com/calendar/v3/calendars/{quote(CALENDAR_ID, safe='')}/events"
    total = 0
    seen_tokens = set()
    with AuthorizedSession(credentials) as session:
        for _ in range(100):
            response = session.get(url, params=params, timeout=(3, 10))
            response.raise_for_status()
            body = response.json()
            if body.get("error") or body.get("kind") != "calendar#events" or not isinstance(body.get("items", []), list):
                raise ValueError("invalid events response")
            total += len(body.get("items", []))
            token = body.get("nextPageToken")
            if not token:
                return total
            if token in seen_tokens:
                raise ValueError("repeated page token")
            seen_tokens.add(token)
            params["pageToken"] = token
    raise ValueError("pagination limit exceeded; result is incomplete")


def create_app():
    app = Flask(__name__)
    lock = threading.Lock()
    state = {"value": None, "updated": 0.0, "healthy": False}

    def collect():
        while True:
            try:
                value = fetch_value()
                if type(value) is not int or value < 0:
                    raise ValueError("invalid metric")
                with lock:
                    state.update(value=value, updated=time.monotonic(), healthy=True)
            except Exception as exc:
                with lock:
                    state["healthy"] = False
                app.logger.warning("Metric refresh failed: %s", type(exc).__name__)
            time.sleep(POLL_SECONDS)

    @app.get("/metrics")
    def get_metrics():
        with lock:
            current = state.copy()
        if not current["healthy"] or time.monotonic() - current["updated"] > MAX_AGE_SECONDS:
            return jsonify(error="metric unavailable or stale"), 503
        response = jsonify({METRIC_NAME: current["value"]})
        response.headers["Cache-Control"] = "no-store"
        return response

    threading.Thread(target=collect, daemon=True).start()
    return app


if __name__ == "__main__":
    # Local development only; use a WSGI server for the deployment example.
    create_app().run(host="127.0.0.1", port=8080)
```

2. メトリクスコレクターサービスをデプロイする:

実際の共有カレンダー ID と、既存のサービスアカウント JSON ファイルを使用してください。以下を実行すると Secret が作成されますが、レビュー中には実行していません。

```bash
kubectl create secret generic google-calendar-secrets --namespace default --from-file=service-account.json=./service-account.json
```

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: calendar-metrics-collector
  namespace: default
spec:
  replicas: 1
  selector:
    matchLabels:
      app: calendar-metrics-collector
  template:
    metadata:
      labels:
        app: calendar-metrics-collector
    spec:
      containers:
      - name: collector
        image: calendar-metrics-collector:latest
        ports:
        - containerPort: 8080
        env:
        - name: CALENDAR_ID
          value: REPLACE_WITH_SHARED_CALENDAR_ID
        volumeMounts:
        - name: google-calendar-credentials
          mountPath: /etc/secrets
          readOnly: true
        command:
        - gunicorn
        args:
        - --bind
        - 0.0.0.0:8080
        - --workers
        - '1'
        - --threads
        - '4'
        - app:create_app()
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            memory: 256Mi
        readinessProbe:
          httpGet:
            path: /metrics
            port: 8080
          periodSeconds: 10
          failureThreshold: 3
      volumes:
      - name: google-calendar-credentials
        secret:
          secretName: google-calendar-secrets
      automountServiceAccountToken: false
---
apiVersion: v1
kind: Service
metadata:
  name: calendar-metrics-collector
  namespace: default
spec:
  selector:
    app: calendar-metrics-collector
  ports:
  - port: 80
    targetPort: 8080
```

3. KEDA ScaledObject を設定する:

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: calendar-scaler
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: calendar-processor
  minReplicaCount: 1
  maxReplicaCount: 10
  pollingInterval: 15
  cooldownPeriod: 30
  triggers:
  - type: metrics-api
    metadata:
      targetValue: "1"
      url: "http://calendar-metrics-collector/metrics"
      valueLocation: "upcoming_events"
```

デフォルトの AverageValue では、件数と目標値の比率をもとに、設定された範囲内のレプリカ数が提案されます。これは処理スループットを直接モデル化するものではありません。コレクターは独立して 1 レプリカで動作し、利用できない場合は 503 を返します。上流の障害だけを理由に再起動させる Liveness Probe はありません。本番利用には、認証情報、制限、ライフサイクル処理、可観測性の検証も必要です。
## Istio メトリクスによるスケーリング

この例では、Istio サービスメッシュから収集したメトリクスに基づいてアプリケーションをスケーリングする方法を示します。ここでは、1 秒あたりのリクエスト数（RPS）に基づくスケーリングを見ていきます。

### 前提条件

- Istio サービスメッシュがインストールされていること
- Prometheus がインストールされ、Istio と統合されていること

### 実装手順

1. 既存の Istio サイドカーのインストールとインジェクションポリシーを確認します。この例ではメッシュ内のルーティングを使用するため、実在しない Ingress Gateway リソースを作成する必要はありません。

```bash
istioctl proxy-status
kubectl get namespace default --show-labels
kubectl get pods -n default
```

2. サンプルアプリケーションをデプロイする:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sample-app
  namespace: default
spec:
  replicas: 1
  selector:
    matchLabels:
      app: sample-app
  template:
    metadata:
      labels:
        app: sample-app
    spec:
      containers:
      - name: sample-app
        image: nginx:1.30.6
        ports:
        - containerPort: 80
---
apiVersion: v1
kind: Service
metadata:
  name: sample-app
  namespace: default
spec:
  selector:
    app: sample-app
  ports:
  - port: 80
    targetPort: 80
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: sample-app
  namespace: default
spec:
  hosts:
  - sample-app.default.svc.cluster.local
  gateways:
  - mesh
  http:
  - route:
    - destination:
        host: sample-app
        port:
          number: 80
```

3. KEDA ScaledObject を設定する:

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: istio-scaler
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: sample-app
  minReplicaCount: 1
  maxReplicaCount: 10
  pollingInterval: 15
  cooldownPeriod: 30
  triggers:
  - type: prometheus
    metadata:
      serverAddress: http://prometheus.istio-system:9090
      threshold: '10'
      query: sum(rate(istio_requests_total{reporter="destination",destination_service="sample-app.default.svc.cluster.local"}[2m]))
      ignoreNullValues: 'false'
```

デフォルトの `AverageValue` メトリクスタイプでは、リクエスト数が合計 100 件／秒で、レプリカあたりの目標値が 10 件／秒の場合、HPA の許容範囲、安定化、上限を考慮する前の目安として約 10 レプリカが提案されます。このクエリは destination 側のレポートを選択し、source と destination の両方のプロキシで同じリクエストを数えないようにします。Prometheus が実際にそのトラフィックをスクレイプしている必要があります。

### 高度な設定

次の例では、**カスタムで値の範囲が限定された `request_path` テレメトリーラベル**が必要です。これは Istio のデフォルトのメトリクスディメンションではありません。まずそのラベルを設定して検証してください（URL の種類を無制限に増やさないでください）。または、前述のクエリをそのまま使用してください。これは同じ対象に対する代替の ScaledObject であり、追加のスケーリング所有者ではありません。

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: istio-path-scaler
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: sample-app
  minReplicaCount: 1
  maxReplicaCount: 10
  pollingInterval: 15
  cooldownPeriod: 30
  triggers:
  - type: prometheus
    metadata:
      serverAddress: http://prometheus.istio-system:9090
      threshold: '5'
      query: sum(rate(istio_requests_total{reporter="destination",destination_service="sample-app.default.svc.cluster.local",request_path="/api/v1/products"}[2m]))
      ignoreNullValues: 'false'
```

エラー率とレイテンシーは、スケーリングの入力よりもアラートのシグナルとして適していることがよくあります。次のオプトイン例では、サービス全体の比率に `metricType: Value` を使用し、分母がゼロになる場合を防ぎ、スケールアップ速度を制限します。診断された過負荷がレプリカの追加によって実際に軽減されることを前提としています。そうでなければ、下流のエラーやサンプル数が少ない場合のノイズが、有害なスケーリングを引き起こす可能性があります。本番環境での有効性は測定されていません。

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: istio-error-scaler
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: sample-app
  minReplicaCount: 1
  maxReplicaCount: 10
  pollingInterval: 15
  cooldownPeriod: 30
  triggers:
  - type: prometheus
    metadata:
      serverAddress: http://prometheus.istio-system:9090
      threshold: '0.05'
      query: (sum(rate(istio_requests_total{reporter="destination",destination_service="sample-app.default.svc.cluster.local",response_code=~"5.*"}[2m]))
        or vector(0)) / clamp_min(sum(rate(istio_requests_total{reporter="destination",destination_service="sample-app.default.svc.cluster.local"}[2m])),
        0.001)
      ignoreNullValues: 'false'
    metricType: Value
  advanced:
    horizontalPodAutoscalerConfig:
      behavior:
        scaleUp:
          policies:
          - type: Pods
            value: 1
            periodSeconds: 60
        scaleDown:
          stabilizationWindowSeconds: 300
```

## Cron に基づくスケーリング

KEDA は Cron 式を使用した時間ベースのスケーリングをサポートしています。これにより、予測可能なトラフィックパターンやスケジュールに合わせて、アプリケーションを事前にスケーリングできます。

### 基本的な Cron Scaler

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: cron-scaler
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: sample-app
  minReplicaCount: 0
  maxReplicaCount: 10
  pollingInterval: 15
  cooldownPeriod: 30
  triggers:
  - type: cron
    metadata:
      timezone: Asia/Seoul
      start: 30 * * * *
      end: 45 * * * *
      desiredReplicas: "5"
```

各時間の 30～45 分の間、Cron トリガーはレプリカ数を 5 以上にするよう要求します。その時間帯以外は非アクティブになり、ゼロへのスケーリングにはポーリングと設定済みのクールダウン（ここでは 30 秒）に加えて、コントローラーのスケジューリング時間が必要です。45 分ちょうどに切り替わる保証はありません。

### 営業時間と時間外

時間外の基準値として `minReplicaCount: 2` を使用し、平日の 1 つの Cron ウィンドウでレプリカ数を 5 にします。これにより、夜間／週末のウィンドウが重複するのを防げます。HPA の安定化によって、営業時間後の縮小が遅れる場合があります。

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: multi-cron-scaler
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: sample-app
  minReplicaCount: 2
  maxReplicaCount: 10
  pollingInterval: 15
  cooldownPeriod: 30
  triggers:
  - type: cron
    metadata:
      timezone: Asia/Seoul
      start: 0 9 * * 1-5
      end: 0 18 * * 1-5
      desiredReplicas: '5'
```

### Cron と他の Scaler の組み合わせ

Cron Scaler を他の Scaler と組み合わせて、基準となるスケーリング動作を設定し、実際の負荷に基づいてさらにスケーリングできます。

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: combined-scaler
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: sample-app
  minReplicaCount: 1
  maxReplicaCount: 20
  pollingInterval: 15
  cooldownPeriod: 30
  triggers:
  - type: cron
    metadata:
      timezone: Asia/Seoul
      start: 0 9 * * 1-5
      end: 0 18 * * 1-5
      desiredReplicas: '5'
  - type: prometheus
    metadata:
      serverAddress: http://prometheus.monitoring.svc.cluster.local:9090
      threshold: '10'
      query: sum(rate(http_requests_total{app="sample-app"}[1m]))
      ignoreNullValues: 'false'
```

## Amazon EKS との統合

Kubernetes との互換性、Operator の ID、権限、接続性が正しく設定されていれば、KEDA は AWS メトリクスを使用して EKS ワークロードをスケーリングできます。KEDA 自体がコンピューティング容量を増やすわけではありません。適切なノード／Fargate の容量設計とワークロードのスケーリングを組み合わせてください。

### EKS への KEDA のインストール

```bash
helm status keda -n keda
kubectl get deployment -n keda
```

### AWS サービスに基づくスケーリング

#### SQS キューに基づくスケーリング

```yaml
apiVersion: keda.sh/v1alpha1
kind: TriggerAuthentication
metadata:
  name: aws-credentials
  namespace: default
spec:
  podIdentity:
    provider: aws
    identityOwner: keda
---
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: aws-sqs-scaler
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: sqs-consumer
  minReplicaCount: 0
  maxReplicaCount: 10
  pollingInterval: 15
  cooldownPeriod: 30
  triggers:
  - type: aws-sqs-queue
    metadata:
      queueURL: https://sqs.us-west-2.amazonaws.com/123456789012/my-queue
      queueLength: '5'
      awsRegion: us-west-2
    authenticationRef:
      name: aws-credentials
```

#### CloudWatch メトリクスに基づくスケーリング

```yaml
apiVersion: keda.sh/v1alpha1
kind: TriggerAuthentication
metadata:
  name: aws-credentials
  namespace: default
spec:
  podIdentity:
    provider: aws
    identityOwner: keda
---
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: aws-cloudwatch-scaler
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: cloudwatch-app
  minReplicaCount: 1
  maxReplicaCount: 10
  pollingInterval: 15
  cooldownPeriod: 30
  triggers:
  - type: aws-cloudwatch
    metadata:
      namespace: AWS/SQS
      dimensionName: QueueName
      dimensionValue: my-queue
      metricName: ApproximateNumberOfMessagesVisible
      targetMetricValue: '5'
      minMetricValue: '0'
      awsRegion: us-west-2
      metricStat: Average
      metricStatPeriod: '60'
      metricCollectionTime: '300'
    authenticationRef:
      name: aws-credentials
```

### IRSA（ServiceAccount 用 IAM ロール）との統合

この例では、`system:serviceaccount:keda:keda-operator` 用の既存の IRSA ロールがあり、このクラスターの OIDC プロバイダーにスコープされ、`aud: sts.amazonaws.com` が設定されていることを前提とします。選択したキューに対する `sqs:GetQueueAttributes` と、必要な CloudWatch メトリクス読み取りアクション（`cloudwatch:GetMetricData` など）を許可してください。リソースレベルでのサポートがない CloudWatch アクションにはワイルドカードのリソースが必要ですが、要求するリージョンで制限できます。コンシューマーの権限は別途必要です。以下のコマンドは設定を確認するものであり、ロールのプロビジョニングはレビュー済みのインフラ設定で行ってください。

```bash
: "${KEDA_IAM_ROLE_NAME:?Set the existing IRSA role name}"
aws iam get-role --role-name "$KEDA_IAM_ROLE_NAME" --query Role.AssumeRolePolicyDocument
kubectl get serviceaccount keda-operator -n keda -o yaml
```

```yaml
serviceAccount:
  operator:
    create: true
    name: keda-operator
    annotations:
      eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/keda-operator-role
      eks.amazonaws.com/sts-regional-endpoints: 'true'
```

## ベストプラクティス

### パフォーマンスの最適化

1. **適切なポーリング間隔を設定する**: ワークロードの特性に合ったポーリング間隔を設定します。
2. **クールダウンと HPA の動作を個別に設定する**: クールダウンはゼロへのスケーリングを制御し、HPA の安定化／ポリシーはゼロでないレプリカ数間の変更を制御します。
3. **リソース要求と上限を設定する**: KEDA コンポーネントに適切なリソースを割り当てます。
4. **効率的なクエリを記述する**: メトリクスクエリを最適化します。

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: optimized-scaler
  namespace: default
spec:
  pollingInterval: 30
  cooldownPeriod: 300
  scaleTargetRef:
    name: my-app
  triggers:
  - type: prometheus
    metadata:
      serverAddress: http://prometheus.monitoring.svc.cluster.local:9090
      threshold: '100'
      query: sum(rate(http_requests_total{namespace="default",app="my-app"}[2m]))
      ignoreNullValues: 'false'
```

### 信頼性の向上

1. **複数のトリガーの動作を理解する**: 通常、HPA はレプリカ数の推奨値のうち最も大きいものを採用します。トリガーの容量は合算されず、エラーによってスケールダウンが妨げられる場合があります。
2. **適切な最小／最大レプリカ数を設定する**: ワークロードの要件に合った範囲を設定します。
3. **障害対応の方針**: KEDA 2.21 では、CPU／メモリ以外の Value および AverageValue トリガーが fallback をサポートし、ScaledObject に適用されます（ScaledJob には適用されません）。障害時の動作と認証エラーをテストしてください。
4. **監視とアラートを設定する**: KEDA の運用状態を監視します。

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: reliable-scaler
  namespace: default
spec:
  minReplicaCount: 2
  maxReplicaCount: 20
  fallback:
    failureThreshold: 3
    replicas: 5
  scaleTargetRef:
    name: my-app
  triggers:
  - type: prometheus
    metadata:
      serverAddress: http://prometheus.monitoring.svc.cluster.local:9090
      threshold: '100'
      query: sum(rate(http_requests_total{namespace="default",app="my-app"}[2m]))
      ignoreNullValues: 'false'
```

### セキュリティ強化

以下の NetworkPolicy は、Twitter コレクターへの Ingress を KEDA Operator からの TCP8080 に制限します。KEDA コントロールプレーン全体を対象とするポリシーではありません。適用には NetworkPolicy のサポートが必要です。KEDA 自体を制限する前に、メトリクス API／アドミッション Webhook への API サーバーアクセス、Operator とメトリクスサーバー間の通信、DNS、Kubernetes API、各 Scaler エンドポイントを考慮してください。EKS コントロールプレーンは、単純に `kube-system` 内の Pod とみなせるものではありません。

1. **最小権限の原則を適用する**: 必要な権限だけを付与します。
2. **Secret を管理する**: 機密情報を安全に管理します。
3. **NetworkPolicy を適用する**: KEDA コンポーネントへのアクセスを制限します。
4. **RBAC を設定する**: 適切なロールベースのアクセス制御を設定します。

```yaml
apiVersion: keda.sh/v1alpha1
kind: TriggerAuthentication
metadata:
  name: secure-auth
  namespace: default
spec:
  secretTargetRef:
  - parameter: host
    name: rabbitmq-credentials
    key: host
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: twitter-metrics-from-keda
  namespace: default
spec:
  podSelector:
    matchLabels:
      app: twitter-metrics-collector
  policyTypes:
  - Ingress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: keda
      podSelector:
        matchLabels:
          app: keda-operator
    ports:
    - protocol: TCP
      port: 8080
```

## トラブルシューティング

### よくある問題

#### 1. スケーリングが機能しない

**症状**: メトリクスがしきい値を超えているのに Pod がスケールしない

**解決策**:
- KEDA のログを確認する
- メトリクスソースへの接続を確認する
- 認証設定を確認する

```bash
# Check KEDA operator logs
kubectl logs -n keda -l app=keda-operator

# Check KEDA metrics server logs
kubectl logs -n keda -l app=keda-operator-metrics-apiserver

# Check ScaledObject status
kubectl get scaledobject -n <namespace> <name> -o yaml
```

#### 2. ゼロへのスケーリングに関する問題

**症状**: アクティビティがないのにレプリカ数が 0 まで減らない

**解決策**:
- minReplicaCount の設定を確認する
- メトリクス値を確認する
- HPA の状態を確認する

```bash
# Check HPA status
kubectl get hpa -n <namespace>

# Check metric values directly
kubectl get --raw "/apis/external.metrics.k8s.io/v1beta1/namespaces/<namespace>/<metric-name>?labelSelector=scaledobject.keda.sh%2Fname%3D<scaledobject-name>" | jq
```

#### 3. 認証に関する問題

**症状**: メトリクスソースに接続できない

**解決策**:
- TriggerAuthentication の設定を確認する
- Secret または環境変数を確認する
- 権限を確認する

```bash
# Check TriggerAuthentication
kubectl get triggerauthentication -n <namespace> <name> -o yaml

# Check secrets
kubectl get secret -n <namespace> <name> -o json | jq '{name: .metadata.name, type: .type, keys: ((.data // {}) | keys)}'
```

### デバッグツール

```bash
# Check KEDA version
kubectl get deployment -n keda keda-operator -o jsonpath="{.spec.template.spec.containers[0].image}"

# Check ScaledObject status
kubectl describe scaledobject -n <namespace> <name>

# Check HPA status
kubectl describe hpa -n <namespace> <name>

# Check metric values
kubectl get --raw "/apis/external.metrics.k8s.io/v1beta1/namespaces/<namespace>/<metric-name>?labelSelector=scaledobject.keda.sh%2Fname%3D<scaledobject-name>"

# Check KEDA logs
kubectl logs -n keda -l app=keda-operator --tail=100
```

## まとめ

KEDA（Kubernetes Event-driven Autoscaling）は、Kubernetes 環境でイベント駆動型オートスケーリングを実現する強力なツールです。Kubernetes の基本的な HPA を拡張し、さまざまなイベントソースやメトリクスに基づいてワークロードをスケーリングできます。

このドキュメントでは、KEDA の基本概念、インストール方法、さまざまな Scaler の使用方法、カスタムメトリクスによるスケーリング、Twitter や Google Calendar などの外部サービスとの統合、Istio メトリクスに基づくスケーリング、Cron に基づくスケーリング、Amazon EKS との統合、ベストプラクティス、トラブルシューティングについて説明しました。

KEDA を使用すると、アプリケーションをより効率的にスケーリングし、リソース使用を最適化してコストを削減できます。イベント駆動型アーキテクチャやサーバーレスのパターンを実装する際に、特に役立ちます。

### 次のステップ

- KEDA を使用してサーバーレスアーキテクチャを実装する
- さまざまなイベントソースとの統合を検討する
- カスタム Scaler を開発する
- マルチクラスター環境で KEDA を活用する
- KEDA を他のクラウドネイティブツールと統合する

## 参考資料

- [KEDA 公式ドキュメント](https://keda.sh/docs/)
- [KEDA GitHub リポジトリ](https://github.com/kedacore/keda)
- [KEDA Scaler 一覧](https://keda.sh/docs/latest/scalers/)
- [KEDA Operator Hub](https://operatorhub.io/operator/keda)
- [AWS IRSA の設定](https://docs.aws.amazon.com/eks/latest/userguide/associate-service-account-role.html)

## クイズ

この章で学んだ内容を確認するには、[トピック別クイズ](../quizzes/autoscaling/05-keda-quiz.md)に挑戦してください。

この改訂版で確認した参考資料: [KEDA 2.21.2 リリース](https://github.com/kedacore/keda/releases/tag/v2.21.2)（2026-12-19 閲覧）、[KEDA の互換性](https://keda.sh/docs/2.21/operate/cluster/)、[ScaledObject](https://keda.sh/docs/2.21/reference/scaledobject-spec/)、[ScaledJob](https://keda.sh/docs/2.21/reference/scaledjob-spec/)、[AWS 認証](https://keda.sh/docs/2.21/authentication-providers/aws/)、[External scaler gRPC](https://keda.sh/docs/2.21/concepts/external-scalers/)、[X 件数](https://docs.x.com/x-api/posts/counts/quickstart)、[Calendar events](https://developers.google.com/workspace/calendar/api/v3/reference/events/list)、[HPA](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)。
