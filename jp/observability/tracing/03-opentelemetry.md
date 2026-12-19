# OpenTelemetry

> **レビュー時の基準**: Collector Contrib 0.160.0、Operator 0.158.0、以下に記載する各言語のバージョン  
> **最終更新日**: 2026年12月7日

## はじめに

OpenTelemetry（OTel）は、クラウドネイティブソフトウェア向けのオブザーバビリティフレームワークです。ベンダーに依存しない標準を提供し、Trace、Metrics、Logsの3つのシグナルを生成、収集、管理します。2026年7月24日付のCNCFによる振り返り記事では、コントリビューションのペースはKubernetesに次ぐと紹介されています。プロジェクト全体の成熟度と、個々のSDKやコンポーネントの安定性は別のものです。

### 2026年7月の更新: CNCFのGraduation

OpenTelemetryは**2026年5月**にCNCFの**Graduated**ステータスを獲得しました。7月24日の記事は、その振り返りです。これは財団が定める最高の成熟度レベルで、KubernetesやPrometheusなどのプロジェクトも同じステータスです。Graduationは、プロジェクトのガバナンス、セキュリティ慣行、採用状況が本番利用に向けて審査されたことを示します。振り返り記事では、GenAIのセマンティック規約、ブラウザーやモバイルのオブザーバビリティ、Schemaのガバナンス、展開ツールについて取り上げています。背景とロードマップについては、CNCFのブログ記事[「OpenTelemetry has graduated… Now what?」](https://www.cncf.io/blog/2026/07/24/opentelemetry-has-graduated-now-what/)を参照してください。

## OpenTelemetryとは？

OpenTelemetryは、OpenTracingプロジェクトとOpenCensusプロジェクトの統合によって誕生しました。

![歴史的なマイルストーンとして、OpenTracingのCNCF参加（2016年）、OpenCensus Goリポジトリ（2017年）、OpenTelemetryの統合（2019年）があり、その後、Specification、SDK、Collector、Protocolへと続きます。](../../.gitbook/assets/en-observability-tracing-03-opentelemetry-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-observability-tracing-03-opentelemetry-0.html)

## 基本概念

### 3つのシグナル

この章では、トレース、メトリクス、ログを扱います。プロファイリングも進化中のシグナルですが、実装によってサポート状況や安定性は異なります。Trace/Log IDやメトリクスのエグザンプラーを利用するには、適切な計装とバックエンドの設定が必要です。

| シグナル | 説明 | ユースケース |
|--------|-------------|-----------|
| **Traces** | 分散リクエストのトレース | レイテンシ分析、依存関係のマッピング |
| **Metrics** | 数値による測定値 | リソース使用量、SLI/SLO |
| **Logs** | イベントの記録 | デバッグ、監査 |

### 基本コンポーネント

![アプリケーションコードがOTel APIとSDKを通じてテレメトリーを出力し、受信・処理・エクスポートのパイプラインを経て、Tempo、Prometheus、Loki、X-Ray、Datadogの5つのオブザーバビリティバックエンドに分岐します。](../../.gitbook/assets/en-observability-tracing-03-opentelemetry-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-observability-tracing-03-opentelemetry-2.html)

図にはシグナルごとのバックエンドの選択肢が示されています。有効になるのは設定済みのエクスポーターだけです。以下の基本例では、すべてのベンダーが自動的に有効になるわけではありません。


## OpenTelemetry SDK

Collector、Operator、Java agent、各言語のSDKは、それぞれ独立したバージョン番号を持ちます。以下のLinuxワークロード用テンプレートは、Kubernetes 1.35のSchemaに照らして確認しています。アプリケーションイメージ、Namespace、証明書、送信先のServiceは、それぞれの所有者が用意する必要があります。Operator全体の互換性マトリクスが、ネイティブサイドカーなど、レシピ固有の要件をなくすわけではありません。ローカルでの確認だけでは、デプロイ済みのEKSアプリケーションが稼働することを立証できません。

| コンポーネント | 基準と対象範囲 |
|---|---|
| Standalone Collector Contrib | 0.160.0。実際のバイナリを使ってコンポーネントとSchemaを確認 |
| Operator | 0.158.0。互換性表ではKubernetes 1.25～1.36とcert-manager v1を記載 |
| Java agent | SDK 1.65.0を対象とする2.31.1。OperatorのJavaイメージのデフォルトバージョンとは異なる |
| Python | SDK/exporter 1.44.0、instrumentation/distro 0.65b0。Python ≥3.10 |
| Node.js CommonJSの例 | SDK-node 0.220.0、auto-instrumentations-node 0.78.0、resources 2.9.0、API 1.9.1 |

OperatorのデフォルトはCollector 0.158.0です。以下のStandalone版0.160.0のワークロードは、Operator管理下のCollectorをアップグレードするものではありません。サポートされるEKSバージョンとの共通範囲を確認してください。最新のKubernetesリリースが自動的にOperatorの互換性マトリクスに含まれるわけではありません。

### 自動計装

2026年10月12日時点で、EKSの標準サポート対象には1.34～1.37が含まれます。Kubernetes 1.35のSchema基準はこの範囲とOperatorの互換性マトリクスの両方に含まれますが、実環境のプラットフォームやアドオンの受け入れ確認に代わるものではありません。

ゼロコード計装は、サポート対象のライブラリにフックします。任意の業務処理を自動で検出するものではありません。プロセスごとに、あらかじめ用意したagent/launcherを直接使う方法か、Operatorによるインジェクションのどちらかを選んでください。すでに設定済みのproviderに対して、2つ目のSDKを初期化しないでください。以下のアプリケーションイメージは、起動コマンドや依存関係も含めて、独自にビルドするイメージのプレースホルダーです。

`ecommerce` Namespaceを用意し、その中に`ca.crt`、`tls.crt`、`tls.key`を含む`otel-client-tls` Secretを作成してください。クライアント証明書はCollectorに受け入れられる必要があり、Collectorの証明書は`otel-collector.otel.svc.cluster.local`と一致していなければなりません。Secretのファイルは読み取り専用でマウントされます。UID/GIDに応じたアクセス設定をイメージに合わせて調整してください。環境変数に設定するのは証明書の**パス**のみであり、鍵の内容やBearer tokenは設定しません。これらのテンプレートでは、TLSポート4318でOTLP HTTP/protobufを使用します。

#### Java自動計装

ピン留めしたagentをアプリケーションのビルドにダウンロードし、リリースアセットのチェックサムを確認してください。2.31.1のJARは25,107,554バイトで、KubernetesのConfigMap上限である1 MiBを超えます。JARはイメージに含めるか、Operatorによるインジェクションを使ってください。ConfigMapはagentバイナリの配布手段ではありません。


```bash
curl --fail --location --output opentelemetry-javaagent.jar \
  https://github.com/open-telemetry/opentelemetry-java-instrumentation/releases/download/v2.31.1/opentelemetry-javaagent.jar
printf '%s  %s\n' \
  bbf83c151b6400709e2f225bdd07a04f839d9d13b8b93464241333fd25d3e3ba \
  opentelemetry-javaagent.jar | sha256sum --check -
```

```dockerfile
# Add to the application's existing Dockerfile; not a complete image build.
COPY opentelemetry-javaagent.jar /opt/otel/opentelemetry-javaagent.jar
```
agentオプションを、既存の`JAVA_TOOL_OPTIONS`に統合してください。アプリケーションのJVMオプションを破棄しないでください。DeploymentのselectorとPodのラベルは一致させる必要があります。


```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: ecommerce
spec:
  replicas: 1
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      automountServiceAccountToken: false
      securityContext:
        fsGroup: 10001
      containers:
      - name: app
        image: registry.example.com/order-service:otel-demo
        env:
        - name: OTEL_SERVICE_NAME
          value: order-service
        - name: OTEL_RESOURCE_ATTRIBUTES
          value: service.namespace=ecommerce,deployment.environment.name=demo
        - name: OTEL_EXPORTER_OTLP_ENDPOINT
          value: https://otel-collector.otel.svc.cluster.local:4318
        - name: OTEL_EXPORTER_OTLP_PROTOCOL
          value: http/protobuf
        - name: OTEL_EXPORTER_OTLP_CERTIFICATE
          value: /var/run/otel-client/ca.crt
        - name: OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE
          value: /var/run/otel-client/tls.crt
        - name: OTEL_EXPORTER_OTLP_CLIENT_KEY
          value: /var/run/otel-client/tls.key
        - name: OTEL_TRACES_EXPORTER
          value: otlp
        - name: OTEL_METRICS_EXPORTER
          value: otlp
        - name: OTEL_LOGS_EXPORTER
          value: none
        - name: OTEL_TRACES_SAMPLER
          value: parentbased_always_on
        - name: OTEL_METRIC_EXPORT_INTERVAL
          value: '60000'
        - name: JAVA_TOOL_OPTIONS
          value: -javaagent:/opt/otel/opentelemetry-javaagent.jar
        volumeMounts:
        - name: otel-client-tls
          mountPath: /var/run/otel-client
          readOnly: true
      volumes:
      - name: otel-client-tls
        secret:
          secretName: otel-client-tls
          defaultMode: 288
```
#### Python自動計装

Flaskアプリケーションの場合は、ビルド環境に互換性のあるパッケージをインストールし、解決済みのアプリケーション依存関係をロックしてください。他のフレームワークでは、それぞれに対応するinstrumentationパッケージが必要です。この例ではHTTP exporterを明示的に選択し、PythonのHTTPデフォルト設定でgRPCポート4317に送信してしまうことを避けています。


```bash
python -m pip install \
  opentelemetry-api==1.44.0 opentelemetry-sdk==1.44.0 \
  opentelemetry-distro==0.65b0 \
  opentelemetry-instrumentation-flask==0.65b0 \
  opentelemetry-exporter-otlp-proto-http==1.44.0
```

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-service
  namespace: ecommerce
spec:
  replicas: 1
  selector:
    matchLabels:
      app: payment-service
  template:
    metadata:
      labels:
        app: payment-service
    spec:
      automountServiceAccountToken: false
      securityContext:
        fsGroup: 10001
      containers:
      - name: app
        image: registry.example.com/payment-service:otel-demo
        env:
        - name: OTEL_SERVICE_NAME
          value: payment-service
        - name: OTEL_RESOURCE_ATTRIBUTES
          value: service.namespace=ecommerce,deployment.environment.name=demo
        - name: OTEL_EXPORTER_OTLP_ENDPOINT
          value: https://otel-collector.otel.svc.cluster.local:4318
        - name: OTEL_EXPORTER_OTLP_PROTOCOL
          value: http/protobuf
        - name: OTEL_EXPORTER_OTLP_CERTIFICATE
          value: /var/run/otel-client/ca.crt
        - name: OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE
          value: /var/run/otel-client/tls.crt
        - name: OTEL_EXPORTER_OTLP_CLIENT_KEY
          value: /var/run/otel-client/tls.key
        - name: OTEL_TRACES_EXPORTER
          value: otlp
        - name: OTEL_METRICS_EXPORTER
          value: otlp
        - name: OTEL_LOGS_EXPORTER
          value: none
        - name: OTEL_TRACES_SAMPLER
          value: parentbased_always_on
        - name: OTEL_METRIC_EXPORT_INTERVAL
          value: '60000'
        volumeMounts:
        - name: otel-client-tls
          mountPath: /var/run/otel-client
          readOnly: true
        command:
        - opentelemetry-instrument
        - python
        - app.py
      volumes:
      - name: otel-client-tls
        secret:
          secretName: otel-client-tls
          defaultMode: 288
```
#### Node.js自動計装


```bash
npm install --save-exact \
  @opentelemetry/api@1.9.1 @opentelemetry/resources@2.9.0 \
  @opentelemetry/sdk-node@0.220.0 \
  @opentelemetry/auto-instrumentations-node@0.78.0
# Commit package-lock.json and use npm ci for subsequent application builds.
```
これを`tracing.cjs`として保存し、アプリケーションやフレームワークのモジュールより先に読み込んでください。これはCommonJSの例です。ESMで読み込む場合は、言語ガイドにある別の設定が必要です。SDKは、以下に示す明示的なOTEL exporter/TLS環境変数を読み取ります。プログラムからメトリクスリーダーを設定する場合、現在の設定では非推奨の単数形オプションに代わり`metricReaders`を使います。アプリケーション独自のリクエスト排出処理の後で`shutdownTelemetry()`を呼び出してください。


```javascript
// Load before application/framework modules in a CommonJS application.
const { NodeSDK } = require('@opentelemetry/sdk-node');
const { envDetector } = require('@opentelemetry/resources');
const { getNodeAutoInstrumentations } = require('@opentelemetry/auto-instrumentations-node');

const sdk = new NodeSDK({
  resourceDetectors: [envDetector],
  instrumentations: [
    getNodeAutoInstrumentations({
      '@opentelemetry/instrumentation-fs': { enabled: false },
      '@opentelemetry/instrumentation-http': {
        ignoreIncomingRequestHook: (request) =>
          String(request.url || '').split('?')[0] === '/health',
      },
    }),
  ],
});

// OTEL_* variables configure exporters, protocol, TLS and metric interval.
sdk.start();

// Call after the application's own request-draining step on shutdown.
module.exports = { shutdownTelemetry: () => sdk.shutdown() };
```

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: notification-service
  namespace: ecommerce
spec:
  replicas: 1
  selector:
    matchLabels:
      app: notification-service
  template:
    metadata:
      labels:
        app: notification-service
    spec:
      automountServiceAccountToken: false
      securityContext:
        fsGroup: 10001
      containers:
      - name: app
        image: registry.example.com/notification-service:otel-demo
        env:
        - name: OTEL_SERVICE_NAME
          value: notification-service
        - name: OTEL_RESOURCE_ATTRIBUTES
          value: service.namespace=ecommerce,deployment.environment.name=demo
        - name: OTEL_EXPORTER_OTLP_ENDPOINT
          value: https://otel-collector.otel.svc.cluster.local:4318
        - name: OTEL_EXPORTER_OTLP_PROTOCOL
          value: http/protobuf
        - name: OTEL_EXPORTER_OTLP_CERTIFICATE
          value: /var/run/otel-client/ca.crt
        - name: OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE
          value: /var/run/otel-client/tls.crt
        - name: OTEL_EXPORTER_OTLP_CLIENT_KEY
          value: /var/run/otel-client/tls.key
        - name: OTEL_TRACES_EXPORTER
          value: otlp
        - name: OTEL_METRICS_EXPORTER
          value: otlp
        - name: OTEL_LOGS_EXPORTER
          value: none
        - name: OTEL_TRACES_SAMPLER
          value: parentbased_always_on
        - name: OTEL_METRIC_EXPORT_INTERVAL
          value: '60000'
        volumeMounts:
        - name: otel-client-tls
          mountPath: /var/run/otel-client
          readOnly: true
        command:
        - node
        - --require
        - ./tracing.cjs
        - app.cjs
      volumes:
      - name: otel-client-tls
        secret:
          secretName: otel-client-tls
          defaultMode: 288
```
これらの例では、意図的に`OTEL_LOGS_EXPORTER=none`を設定しています。ログexporterを有効にしても、アプリケーションのstdoutを追跡することにはなりません。適切なlogging bridge/handlerまたはログコレクターをインストールし、事前にペイロードの露出を確認してください。`parentbased_always_on`サンプラーも、サンプリングされていない親の状態を尊重します。代わりに10%のhead samplingを選ぶと、tail Collectorで破棄済みのspanを復元することはできません。

### 手動計装

agentまたはアプリケーションが初期化したOpenTelemetryインスタンス/providerを再利用してください。SDK providerがなければ、API呼び出しが何も行わないことがあります。以下の業務ワークフロー用spanはINTERNALです。計装済みのHTTP/データベースクライアントは独自のCLIENT spanを作成し、コンテキストを伝播します。CLIENT spanを手動で作成しただけでは、リクエストの送信もtrace contextの挿入も行われません。

#### Javaの手動計装

在庫と支払いのcallbackはアプリケーション側で用意します。注文ID、顧客ID、金額、トランザクションID、生の例外メッセージは記録されません。以下はアプリケーションの処理であり、決済サービスの実装例でも、テスト済みのSpringデプロイ例でもありません。


```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class OrderTelemetry {
    private final Tracer tracer;

    public OrderTelemetry(OpenTelemetry telemetry) {
        this.tracer = telemetry.getTracer("example.order-workflow", "1.0.0");
    }

    public void processOrder(Runnable validateInventory, Runnable processPayment) {
        Span parent = tracer.spanBuilder("processOrder")
                .setSpanKind(SpanKind.INTERNAL).startSpan();
        try (Scope ignored = parent.makeCurrent()) {
            parent.addEvent("validation.started");
            child("checkInventory", validateInventory);
            child("processPayment", processPayment);
            parent.addEvent("processing.completed");
        } catch (RuntimeException error) {
            parent.setStatus(StatusCode.ERROR);
            parent.setAttribute("error.type", error.getClass().getName());
            throw error;
        } finally {
            parent.end();
        }
    }

    private void child(String name, Runnable operation) {
        Span span = tracer.spanBuilder(name).setSpanKind(SpanKind.INTERNAL).startSpan();
        try (Scope ignored = span.makeCurrent()) {
            operation.run();
        } catch (RuntimeException error) {
            span.setStatus(StatusCode.ERROR);
            span.setAttribute("error.type", error.getClass().getName());
            throw error;
        } finally {
            span.end();
        }
    }
}
```
#### Pythonの手動計装

同期デコレーターは、結果とエラーをそのまま返し、ネストされたspanを終了します。生の例外イベントを重複して記録しないよう、エラーの型だけを記録します。非同期関数には、非同期に対応したwrapperが必要です。パラメーター化したデータベース検索、検証、永続化、イベント発行のcallbackは独自に用意してください。ローカル検証では、合成callbackとインメモリーexporterを使用しました。


```python
"""Manual spans for synchronous application callbacks; no database is created."""
from functools import wraps
from contextlib import contextmanager
from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode

# Reuse the SDK provider initialized by auto-instrumentation or the application.
tracer = trace.get_tracer("example.user-workflow", "1.0.0")

@contextmanager
def operation(name):
    with tracer.start_as_current_span(
        name, kind=SpanKind.INTERNAL,
        record_exception=False, set_status_on_exception=False,
    ) as span:
        try:
            yield span
        except Exception as error:
            span.set_status(Status(StatusCode.ERROR))
            span.set_attribute("error.type", type(error).__name__)
            raise

def traced(name):
    def decorate(function):
        @wraps(function)
        def wrapped(*args, **kwargs):
            with operation(name):
                return function(*args, **kwargs)
        return wrapped
    return decorate

@traced("get_user")
def get_user(user_id, lookup):
    # lookup is supplied by the application, with parameterized queries.
    # The ID and SQL text are not added to telemetry.
    with operation("lookup_user"):
        result = lookup(user_id)
    trace.get_current_span().set_attribute("app.user.found", result is not None)
    return result

@traced("create_user")
def create_user(user_data, validate, save, publish):
    # These callbacks are the application's own implementations.
    with operation("validate_user_data"):
        validate(user_data)
    with operation("save_user"):
        result = save(user_data)
    with operation("publish_user_event"):
        publish(result)
    return result
```
実際のデータベースやメッセージの計装では、`db.system.name`、`db.operation.name`、`messaging.destination.name`など、実装済みの規約バージョンに従ってください。ユーザーIDをSQLのテレメトリー文字列に含めたり、生のクエリをメトリクスラベルとして使ったりしないでください。上記の業務callbackは、PostgreSQLやKafkaが実行されたことを示すものではありません。

## OTEL Collector

### アーキテクチャ


```mermaid
flowchart TD
    R["OTLP receiver / mTLS"]
    R -->|traces| P["Trace preprocessing: memory, resource, redaction, health filter"]
    P --> S["tail_sampling"]
    S --> B["batch"]
    B --> T["Tempo / OTLP gRPC mTLS"]
    P --> C["span_metrics before tail sampling"]
    C --> M["Metrics: memory, resource, batch"]
    R -->|metrics| M
    M --> W["Prometheus remote write / HTTPS"]
    R -->|logs| L["Logs: memory, resource, attribute redaction, batch"]
    L --> K["Loki native OTLP HTTP / mTLS"]
```

以下の設定におけるシグナルの経路です。トレース前処理の枠は、2つの別々のトレースパイプラインで行う同等の処理をまとめて示しています。span metricsはtail samplingの前に分岐します。受信したメトリクスとログは、それぞれ独自のパイプラインを使います。

### Collectorの設定

`otel-collector-config.yaml`として保存してください。これはラボ向けの、サンプリングと集約を行う単一のアクティブなステートフルインスタンスであり、高可用性や容量を保証するものではありません。別のトレースパイプラインが、**tail samplingの前に**メトリクスを導出します。head samplingやフィルターで除外されたspanは、そのメトリクスにも含まれません。これらのカウンターが数えるのは観測されたspanであり、エンドユーザーからの一意なリクエストではありません。リクエストSLIには適切なspan kindと、値の範囲を制限したディメンションを選んでください。0.160.0では、span metricの累積カウンターは最初にゼロをエクスポートします。初回の値をトラフィックなしと解釈する前に、以降のflushを評価してください。

OTLP対応のTempo、Prometheus互換のremote-write receiver、LokiネイティブのOTLP取り込み機能を用意し、運用者が提供するTLS/認証gatewayを使ってください。以下に示すgateway名は、このガイドで作成するServiceではありません。Prometheusを使う場合は、remote-write receiverを有効にする必要があります（Prometheus自体を使う場合は`--web.enable-remote-write-receiver`を指定します）。Loki exporterのベースURLは`/otlp`で終わります。HTTP exporterが`/v1/logs`を付加します。必要に応じてLokiの構造化メタデータと、信頼できるテナントのマッピングを設定してください。テナントヘッダーは認証ではありません。

環境変数は既存の証明書とエンドポイントを指定します。設定されているすべてのreceiverで相互TLSを使用します。ブラウザー向けのワイルドカードCORSや、公開されたプロファイリングエンドポイントは有効にしません。以下の属性削除は限定的な制御であり、ログ本文、spanイベント、Resource属性、任意のペイロードをすべて秘匿するものではありません。SDK側でもデータを最小限に抑えてください。


```yaml
# otel-collector-config.yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        max_recv_msg_size_mib: 16
        tls:
          cert_file: ${env:OTEL_SERVER_CERT}
          key_file: ${env:OTEL_SERVER_KEY}
          client_ca_file: ${env:OTEL_CLIENT_CA}
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: ${env:OTEL_SERVER_CERT}
          key_file: ${env:OTEL_SERVER_KEY}
          client_ca_file: ${env:OTEL_CLIENT_CA}

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 384
    spike_limit_mib: 96
  resource/cluster:
    attributes:
      - key: k8s.cluster.name
        value: ${env:K8S_CLUSTER_NAME}
        action: insert
  attributes/redact:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: user.email
        action: delete
      - key: user.id
        action: delete
      - key: customer.id
        action: delete
      - key: db.statement
        action: delete
      - key: db.query.text
        action: delete
  filter/health:
    error_mode: propagate
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
        - 'attributes["http.route"] == "/ready"'
        - 'attributes["http.route"] == "/metrics"'
  tail_sampling:
    decision_wait: 10s
    num_traces: 10000
    expected_new_traces_per_sec: 100
    policies:
      - name: errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: slow
        type: latency
        latency:
          threshold_ms: 1000
      - name: selected-services
        type: string_attribute
        string_attribute:
          key: service.name
          values: [payment-service, order-service]
      - name: baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 10
  batch:
    timeout: 5s
    send_batch_size: 512
    send_batch_max_size: 1024

connectors:
  span_metrics:
    histogram:
      unit: s
      explicit:
        buckets: [5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s, 5s]
    dimensions:
      - name: http.request.method
      - name: http.response.status_code
    aggregation_cardinality_limit: 1000
    metrics_flush_interval: 15s

exporters:
  otlp_grpc/tempo:
    endpoint: ${env:TEMPO_OTLP_GRPC_ENDPOINT}
    tls:
      ca_file: ${env:BACKEND_CA}
      cert_file: ${env:BACKEND_CLIENT_CERT}
      key_file: ${env:BACKEND_CLIENT_KEY}
  prometheus_remote_write:
    endpoint: ${env:PROMETHEUS_REMOTE_WRITE_ENDPOINT}
    tls:
      ca_file: ${env:BACKEND_CA}
      cert_file: ${env:BACKEND_CLIENT_CERT}
      key_file: ${env:BACKEND_CLIENT_KEY}
  otlp_http/loki:
    endpoint: ${env:LOKI_OTLP_HTTP_ENDPOINT}
    tls:
      ca_file: ${env:BACKEND_CA}
      cert_file: ${env:BACKEND_CLIENT_CERT}
      key_file: ${env:BACKEND_CLIENT_KEY}

extensions:
  health_check:
    endpoint: 0.0.0.0:13133
    path: /health

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/cluster, attributes/redact, filter/health, tail_sampling, batch]
      exporters: [otlp_grpc/tempo]
    traces/span-metrics:
      receivers: [otlp]
      processors: [memory_limiter, resource/cluster, attributes/redact, filter/health]
      exporters: [span_metrics]
    metrics:
      receivers: [otlp, span_metrics]
      processors: [memory_limiter, resource/cluster, batch]
      exporters: [prometheus_remote_write]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, resource/cluster, attributes/redact, batch]
      exporters: [otlp_http/loki]
  telemetry:
    logs:
      level: info
      encoding: json
    metrics:
      readers:
        - pull:
            exporter:
              prometheus:
                host: 127.0.0.1
                port: 8888
```
サンプリングを行う正のポリシーはOR条件であり、優先順位の段階ではありません。選択したServiceは、ベースラインの確率とは独立して保持できます。レイテンシの判定は厳密に`>1000 ms`です。タイマーによる判定は、トレースが完了したことを証明するものではありません。また、health filterはエラーを含むspanも意図的に削除します。個々のspanをフィルタリングすると、不完全なトレースが残る場合があります。

ハードメモリー上限は384 MiB、ソフト上限は288 MiBです。テンプレートのコンテナ上限512 MiBを下回るよう、余裕を設けています。それでも、拒否、再試行、キュー、バーストは測定が必要です。ここで示すbatch/trace/カーディナリティの上限はデモ用の設定であり、ベンチマーク結果ではありません。

### 単一インスタンスのワークロードと設定

`otel` Namespaceを用意し、`tls.crt`、`tls.key`、`ca.crt`を含む`otel-ingest-tls` / `otel-backend-tls` Secretを作成してください。対象のService/gateway名と一致する証明書SAN、適切な信頼バンドル、正しいサーバー/クライアント用途の証明書を使います。UID/GID 10001に合わせてファイルアクセスを調整してください。ConfigMapに含めるのはテキストの設定であり、秘密鍵ではありません。`Recreate`は、この単一インスタンスのsamplerにおいて通常のローリング更新時の一時的な重複を避けますが、その代わりに停止時間が発生します。再起動後にメモリー内のトレースが保持されるわけではありません。


```bash
: "${KUBE_CONTEXT:?Set the reviewed cluster context}"
kubectl --context "$KUBE_CONTEXT" -n otel create configmap otel-collector-config \
  --from-file=otel-collector-config.yaml --dry-run=client -o yaml > otel-collector-configmap.yaml
# Inspect the namespace, Secrets, endpoints and workloads before any real apply.
```

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: otel-collector
  namespace: otel
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-collector
  namespace: otel
spec:
  selector:
    matchLabels:
      app: otel-collector
  template:
    metadata:
      labels:
        app: otel-collector
    spec:
      serviceAccountName: otel-collector
      automountServiceAccountToken: false
      nodeSelector:
        kubernetes.io/os: linux
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
      - name: collector
        image: otel/opentelemetry-collector-contrib:0.160.0
        args:
        - --config=/conf/otel-collector-config.yaml
        env:
        - name: GOMEMLIMIT
          value: 384MiB
        - name: OTEL_SERVER_CERT
          value: /var/run/otel/ingest/tls.crt
        - name: OTEL_SERVER_KEY
          value: /var/run/otel/ingest/tls.key
        - name: OTEL_CLIENT_CA
          value: /var/run/otel/ingest/ca.crt
        - name: BACKEND_CA
          value: /var/run/otel/backend/ca.crt
        - name: BACKEND_CLIENT_CERT
          value: /var/run/otel/backend/tls.crt
        - name: BACKEND_CLIENT_KEY
          value: /var/run/otel/backend/tls.key
        - name: OTEL_UPSTREAM_ENDPOINT
          value: otel-collector.otel.svc.cluster.local:4317
        - name: K8S_CLUSTER_NAME
          value: REPLACE_WITH_CLUSTER_NAME
        - name: TEMPO_OTLP_GRPC_ENDPOINT
          value: tempo-gateway.tempo.svc.cluster.local:4317
        - name: PROMETHEUS_REMOTE_WRITE_ENDPOINT
          value: https://prometheus-gateway.monitoring.svc.cluster.local/api/v1/write
        - name: LOKI_OTLP_HTTP_ENDPOINT
          value: https://loki-gateway.loki.svc.cluster.local/otlp
        ports:
        - name: otlp-grpc
          containerPort: 4317
        - name: otlp-http
          containerPort: 4318
        resources:
          requests:
            cpu: 100m
            memory: 256Mi
          limits:
            cpu: 500m
            memory: 512Mi
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop:
            - ALL
        volumeMounts:
        - name: config
          mountPath: /conf
          readOnly: true
        - name: ingest-tls
          mountPath: /var/run/otel/ingest
          readOnly: true
        - name: backend-tls
          mountPath: /var/run/otel/backend
          readOnly: true
        readinessProbe:
          httpGet:
            path: /health
            port: 13133
        livenessProbe:
          httpGet:
            path: /health
            port: 13133
          initialDelaySeconds: 15
      volumes:
      - name: config
        configMap:
          name: otel-collector-config
      - name: ingest-tls
        secret:
          secretName: otel-ingest-tls
          defaultMode: 288
      - name: backend-tls
        secret:
          secretName: otel-backend-tls
          defaultMode: 288
  replicas: 1
  strategy:
    type: Recreate
---
apiVersion: v1
kind: Service
metadata:
  name: otel-collector
  namespace: otel
spec:
  type: ClusterIP
  selector:
    app: otel-collector
  ports:
  - name: otlp-grpc
    port: 4317
    targetPort: otlp-grpc
  - name: otlp-http
    port: 4318
    targetPort: otlp-http
```
### 任意の収集と付加情報の追加

| 要件 | 別途必要な設定 |
|---|---|
| レガシーなJaeger/Zipkinクライアント | receiverコンポーネントは引き続き利用できます。必要なプロトコル/ポートだけを有効にし、パイプライン内のreceiver IDを一致させてください。削除されたJaeger exporterではなく、OTLP経由でJaegerにエクスポートしてください。 |
| Collectorのセルフメトリクス | 現行のPrometheus readerは`service.telemetry.metrics.readers`で設定します。以前の`address`フィールドは削除されています。意図的に設計した監視経路を通じて、ループバックエンドポイントをscrapeしてください。 |
| Kubernetesクラスターメトリクス | `k8s_cluster` receiverを1つだけアクティブにするか、leader-elector extensionを設定してください。API認証情報と審査済みのRBACを用意してから、メトリクスパイプラインに接続します。上記のデフォルトのtokenなしワークロードには、必要な前提条件が用意されていません。 |
| Node/コンテナログやホストメトリクス | 適切なreceiver、mount、権限を追加してください。DaemonSetだけでは収集できません。 |
| EC2/EKS Resource detection | 必要なdetectorと、そのメタデータ/APIへのアクセスを意図的に設定してください。ワークロードアイデンティティをCollectorホストのアイデンティティに置き換えないでください。 |
| Spanから導出するメトリクス | 明示的な期間の単位と、値の範囲を制限したディメンションを指定して、`span_metrics` connectorを使用します。古いspanmetrics processorは削除されています。 |

[collectorガイド](../logging/05-collectors.md)と[Kubernetes cluster receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/v0.160.0/receiver/k8sclusterreceiver)を参照してください。未使用のreceiver/processorを宣言しただけで、それが有効になると思い込まないでください。

## EKSのデプロイパターン

これらは代替となるデプロイパターンであり、無差別にすべて適用するためのスタックではありません。ステートレスなrelayは、3つのシグナルすべてを上記の単一サンプリング層に転送します。任意にロードバランスされるnode/sidecar/HPA層には、tail samplingやspan集約を置かないでください。サンプリングインスタンスを複数使うには、trace IDを認識したルーティングと、エンドポイントの変更、処理中のトレース、再起動、ストレージに関する計画が必要です。ServiceやHPAだけでは、これらは実現できません。

`otel-relay-config.yaml`を保存し、同じクライアント側ConfigMap生成手順で`otel-relay-config`を作成してください。`OTEL_UPSTREAM_ENDPOINT`とクライアント証明書で、別途用意した上流のCollectorを指定します。relayはサンプリング判断に関してはステートレスですが、メモリー上のbatch/exportキューには障害時やシャットダウン時の限界があります。


```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        max_recv_msg_size_mib: 16
        tls:
          cert_file: ${env:OTEL_SERVER_CERT}
          key_file: ${env:OTEL_SERVER_KEY}
          client_ca_file: ${env:OTEL_CLIENT_CA}
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: ${env:OTEL_SERVER_CERT}
          key_file: ${env:OTEL_SERVER_KEY}
          client_ca_file: ${env:OTEL_CLIENT_CA}
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 384
    spike_limit_mib: 96
  batch:
    timeout: 5s
    send_batch_size: 512
    send_batch_max_size: 1024
exporters:
  otlp_grpc/upstream:
    endpoint: ${env:OTEL_UPSTREAM_ENDPOINT}
    tls:
      ca_file: ${env:BACKEND_CA}
      cert_file: ${env:BACKEND_CLIENT_CERT}
      key_file: ${env:BACKEND_CLIENT_KEY}
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
    path: /health
service:
  extensions:
  - health_check
  pipelines:
    traces:
      receivers:
      - otlp
      processors:
      - memory_limiter
      - batch
      exporters:
      - otlp_grpc/upstream
    metrics:
      receivers:
      - otlp
      processors:
      - memory_limiter
      - batch
      exporters:
      - otlp_grpc/upstream
    logs:
      receivers:
      - otlp
      processors:
      - memory_limiter
      - batch
      exporters:
      - otlp_grpc/upstream
  telemetry:
    logs:
      level: info
      encoding: json
    metrics:
      readers:
      - pull:
          exporter:
            prometheus:
              host: 127.0.0.1
              port: 8888
```
### DaemonSetパターン

DaemonSetは、対象となるLinuxノード上で動作します。EKS Fargate上では動作しません。承認済みノードに合わせてselector/tolerationを設定してください。ここでは包括的なtolerationもhostPortの予約も設定していません。`internalTrafficPolicy: Local`を設定すると、このServiceは呼び出し元のノード上にあるready状態のendpointにのみルーティングし、該当するendpointがない場合はトラフィックを破棄します。これはFargateクライアント向けのフォールバック機能ではありません。アプリケーションからこのendpointにテレメトリーを送るよう明示的に設定する必要があります。


```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: otel-agent
  namespace: otel
spec:
  selector:
    matchLabels:
      app: otel-agent
  template:
    metadata:
      labels:
        app: otel-agent
    spec:
      serviceAccountName: otel-collector
      automountServiceAccountToken: false
      nodeSelector:
        kubernetes.io/os: linux
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
      - name: collector
        image: otel/opentelemetry-collector-contrib:0.160.0
        args:
        - --config=/conf/otel-relay-config.yaml
        env:
        - name: GOMEMLIMIT
          value: 384MiB
        - name: OTEL_SERVER_CERT
          value: /var/run/otel/ingest/tls.crt
        - name: OTEL_SERVER_KEY
          value: /var/run/otel/ingest/tls.key
        - name: OTEL_CLIENT_CA
          value: /var/run/otel/ingest/ca.crt
        - name: BACKEND_CA
          value: /var/run/otel/backend/ca.crt
        - name: BACKEND_CLIENT_CERT
          value: /var/run/otel/backend/tls.crt
        - name: BACKEND_CLIENT_KEY
          value: /var/run/otel/backend/tls.key
        - name: OTEL_UPSTREAM_ENDPOINT
          value: otel-collector.otel.svc.cluster.local:4317
        ports:
        - name: otlp-grpc
          containerPort: 4317
        - name: otlp-http
          containerPort: 4318
        resources:
          requests:
            cpu: 100m
            memory: 256Mi
          limits:
            cpu: 500m
            memory: 512Mi
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop:
            - ALL
        volumeMounts:
        - name: config
          mountPath: /conf
          readOnly: true
        - name: ingest-tls
          mountPath: /var/run/otel/ingest
          readOnly: true
        - name: backend-tls
          mountPath: /var/run/otel/backend
          readOnly: true
        readinessProbe:
          httpGet:
            path: /health
            port: 13133
        livenessProbe:
          httpGet:
            path: /health
            port: 13133
          initialDelaySeconds: 15
      volumes:
      - name: config
        configMap:
          name: otel-relay-config
      - name: ingest-tls
        secret:
          secretName: otel-ingest-tls
          defaultMode: 288
      - name: backend-tls
        secret:
          secretName: otel-backend-tls
          defaultMode: 288
---
apiVersion: v1
kind: Service
metadata:
  name: otel-agent
  namespace: otel
spec:
  type: ClusterIP
  selector:
    app: otel-agent
  ports:
  - name: otlp-grpc
    port: 4317
    targetPort: otlp-grpc
  - name: otlp-http
    port: 4318
    targetPort: otlp-http
  internalTrafficPolicy: Local
```
### Sidecarパターン

以下の設定を使って、別途`otel-sidecar-config` ConfigMapを用意してください。ループバックの平文OTLP receiverを使うのは同じPod内にあるコンテナだけです。上流へのトラフィックには相互TLSを使用します。この構成では、サイドカーのメモリー上限256 MiBに対し、ハード上限を192 MiB、ソフト上限を144 MiBに設定します。アプリのイメージには、選択したSDK/agentを含める必要があります。endpointの環境変数を設定しただけでは計装は追加されません。このKubernetes 1.35のSchema例では、ネイティブサイドカー（`restartPolicy: Always`を指定した`initContainers`。1.33でGA）を使います。アプリケーションの起動前にstartup probeが実行され、通常のシャットダウンではサイドカーより先にアプリケーションコンテナが停止します。バックエンドへの配信と突然の障害からの復旧は、別途確認が必要です。


```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
      http:
        endpoint: 127.0.0.1:4318
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 192
    spike_limit_mib: 48
  batch:
    timeout: 5s
    send_batch_size: 512
    send_batch_max_size: 1024
exporters:
  otlp_grpc/upstream:
    endpoint: ${env:OTEL_UPSTREAM_ENDPOINT}
    tls:
      ca_file: ${env:BACKEND_CA}
      cert_file: ${env:BACKEND_CLIENT_CERT}
      key_file: ${env:BACKEND_CLIENT_KEY}
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
    path: /health
service:
  extensions:
  - health_check
  pipelines:
    traces:
      receivers:
      - otlp
      processors:
      - memory_limiter
      - batch
      exporters:
      - otlp_grpc/upstream
    metrics:
      receivers:
      - otlp
      processors:
      - memory_limiter
      - batch
      exporters:
      - otlp_grpc/upstream
    logs:
      receivers:
      - otlp
      processors:
      - memory_limiter
      - batch
      exporters:
      - otlp_grpc/upstream
  telemetry:
    logs:
      level: info
      encoding: json
    metrics:
      readers:
      - pull:
          exporter:
            prometheus:
              host: 127.0.0.1
              port: 8888
```

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-with-sidecar
  namespace: otel
spec:
  selector:
    matchLabels:
      app: order-with-sidecar
  template:
    metadata:
      labels:
        app: order-with-sidecar
    spec:
      serviceAccountName: otel-collector
      automountServiceAccountToken: false
      nodeSelector:
        kubernetes.io/os: linux
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
      - name: app
        image: registry.example.com/order-service:otel-demo
        env:
        - name: OTEL_SERVICE_NAME
          value: order-service
        - name: OTEL_EXPORTER_OTLP_ENDPOINT
          value: http://127.0.0.1:4318
        - name: OTEL_EXPORTER_OTLP_PROTOCOL
          value: http/protobuf
      volumes:
      - name: config
        configMap:
          name: otel-sidecar-config
      - name: backend-tls
        secret:
          secretName: otel-backend-tls
          defaultMode: 288
      initContainers:
      - name: collector
        image: otel/opentelemetry-collector-contrib:0.160.0
        args:
        - --config=/conf/otel-sidecar-config.yaml
        env:
        - name: GOMEMLIMIT
          value: 192MiB
        - name: BACKEND_CA
          value: /var/run/otel/backend/ca.crt
        - name: BACKEND_CLIENT_CERT
          value: /var/run/otel/backend/tls.crt
        - name: BACKEND_CLIENT_KEY
          value: /var/run/otel/backend/tls.key
        - name: OTEL_UPSTREAM_ENDPOINT
          value: otel-collector.otel.svc.cluster.local:4317
        ports:
        - name: otlp-grpc
          containerPort: 4317
        - name: otlp-http
          containerPort: 4318
        resources:
          requests:
            cpu: 100m
            memory: 64Mi
          limits:
            cpu: 500m
            memory: 256Mi
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop:
            - ALL
        volumeMounts:
        - name: config
          mountPath: /conf
          readOnly: true
        - name: backend-tls
          mountPath: /var/run/otel/backend
          readOnly: true
        readinessProbe:
          httpGet:
            path: /health
            port: 13133
        livenessProbe:
          httpGet:
            path: /health
            port: 13133
          initialDelaySeconds: 15
        restartPolicy: Always
        startupProbe:
          httpGet:
            path: /health
            port: 13133
          periodSeconds: 2
          failureThreshold: 30
  replicas: 1
```
### Gatewayパターン

このHPAがスケールするのはステートレスな**relay**であり、ステートフルなsamplerではありません。Metrics Serverと、適切なrequests/容量が前提条件です。レプリカ3つ、優先アンチアフィニティ、3～10の範囲は説明用の選択であり、高可用性やスループットを証明するものではありません。DeploymentベースのCollectorをFargateやAuto Modeで使う場合は、実行方法、ストレージ、ネットワーク、receiverの要件を確認してから検討してください。


```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-relay
  namespace: otel
spec:
  selector:
    matchLabels:
      app: otel-relay
  template:
    metadata:
      labels:
        app: otel-relay
    spec:
      serviceAccountName: otel-collector
      automountServiceAccountToken: false
      nodeSelector:
        kubernetes.io/os: linux
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
      - name: collector
        image: otel/opentelemetry-collector-contrib:0.160.0
        args:
        - --config=/conf/otel-relay-config.yaml
        env:
        - name: GOMEMLIMIT
          value: 384MiB
        - name: OTEL_SERVER_CERT
          value: /var/run/otel/ingest/tls.crt
        - name: OTEL_SERVER_KEY
          value: /var/run/otel/ingest/tls.key
        - name: OTEL_CLIENT_CA
          value: /var/run/otel/ingest/ca.crt
        - name: BACKEND_CA
          value: /var/run/otel/backend/ca.crt
        - name: BACKEND_CLIENT_CERT
          value: /var/run/otel/backend/tls.crt
        - name: BACKEND_CLIENT_KEY
          value: /var/run/otel/backend/tls.key
        - name: OTEL_UPSTREAM_ENDPOINT
          value: otel-collector.otel.svc.cluster.local:4317
        ports:
        - name: otlp-grpc
          containerPort: 4317
        - name: otlp-http
          containerPort: 4318
        resources:
          requests:
            cpu: 100m
            memory: 256Mi
          limits:
            cpu: 500m
            memory: 512Mi
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop:
            - ALL
        volumeMounts:
        - name: config
          mountPath: /conf
          readOnly: true
        - name: ingest-tls
          mountPath: /var/run/otel/ingest
          readOnly: true
        - name: backend-tls
          mountPath: /var/run/otel/backend
          readOnly: true
        readinessProbe:
          httpGet:
            path: /health
            port: 13133
        livenessProbe:
          httpGet:
            path: /health
            port: 13133
          initialDelaySeconds: 15
      volumes:
      - name: config
        configMap:
          name: otel-relay-config
      - name: ingest-tls
        secret:
          secretName: otel-ingest-tls
          defaultMode: 288
      - name: backend-tls
        secret:
          secretName: otel-backend-tls
          defaultMode: 288
      affinity:
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
          - weight: 100
            podAffinityTerm:
              labelSelector:
                matchLabels:
                  app: otel-relay
              topologyKey: kubernetes.io/hostname
  replicas: 3
---
apiVersion: v1
kind: Service
metadata:
  name: otel-relay
  namespace: otel
spec:
  type: ClusterIP
  selector:
    app: otel-relay
  ports:
  - name: otlp-grpc
    port: 4317
    targetPort: otlp-grpc
  - name: otlp-http
    port: 4318
    targetPort: otlp-http
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: otel-relay
  namespace: otel
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: otel-relay
  minReplicas: 3
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
```

## Kubernetes Operator

Operator 0.158.0には、独立した互換性マトリクスがあります。そのリリースマニフェストは、あらかじめcert-manager v1がインストールされていることを前提としています。古い1.13.3の例をインストールするのではなく、[cert-managerガイド](../../security/10-cert-manager.md)にある、保守が継続されている互換バージョンを使ってください。既存の所有者管理のインストールをアップグレードする前に、0.158.0のCRD変更とデフォルトのNetworkPolicyを確認してください。

### Operatorのインストール


```bash
curl --fail --location --output opentelemetry-operator.yaml \
  https://github.com/open-telemetry/opentelemetry-operator/releases/download/v0.158.0/opentelemetry-operator.yaml
printf '%s  %s\n' \
  3c258efb3d64834a857ce4ed5256af2883dc9c77a300eee465df833ab2354c8e \
  opentelemetry-operator.yaml | sha256sum --check -
# After prerequisites and ownership/upgrade review; this changes the cluster:
: "${KUBE_CONTEXT:?Set the reviewed cluster context}"
kubectl --context "$KUBE_CONTEXT" apply -f opentelemetry-operator.yaml
```
### Instrumentation CR

リソースとサンプルアプリケーションは、どちらも`ecommerce`に配置します。ピン留めしたOperatorが、バージョン指定されたデフォルトのinstrumentationイメージを提供します。インジェクションされたイメージを確認し、すべてを`latest`に置き換えないでください。OperatorのJava/Pythonデフォルトは、上記で直接インストールするバージョンとは異なります。プロセスごとに計装方法を1つ選んでください。TLS Secretのmountは引き続きアプリケーション側の責任です。


```yaml
apiVersion: opentelemetry.io/v1alpha1
kind: Instrumentation
metadata:
  name: otel-instrumentation
  namespace: ecommerce
spec:
  exporter:
    endpoint: https://otel-collector.otel.svc.cluster.local:4318
  propagators:
  - tracecontext
  - baggage
  sampler:
    type: parentbased_always_on
  env:
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: service.namespace=ecommerce,deployment.environment.name=demo
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: http/protobuf
  - name: OTEL_EXPORTER_OTLP_CERTIFICATE
    value: /var/run/otel-client/ca.crt
  - name: OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE
    value: /var/run/otel-client/tls.crt
  - name: OTEL_EXPORTER_OTLP_CLIENT_KEY
    value: /var/run/otel-client/tls.key
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_METRICS_EXPORTER
    value: otlp
  - name: OTEL_LOGS_EXPORTER
    value: none
  - name: OTEL_METRIC_EXPORT_INTERVAL
    value: '60000'
```
ここではW3C Trace Contextとbaggageを選択しています。B3は、言語のpropagatorパッケージと連携先が対応している場合に限る、任意の相互運用性の選択肢です。baggageに認証情報や個人データを入れないでください。伝播によってサービスや信頼境界を越える可能性があります。

### 自動計装のインジェクション

アノテーションはDeploymentのmetadataだけでなく、Podテンプレートに付ける必要があります。`otel-instrumentation`はPodのNamespace内でその名前のリソースを選択します。別のNamespaceを明示的に選択するには、`namespace/name`を指定できます。Namespace全体に適用するアノテーションもありますが、すべてのPodでJava、Python、Node.jsを無差別に有効化しないでください。インジェクションは新しいPodがadmitされるときに行われ、稼働中のPodには遡及的に適用されません。


```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-injected
  namespace: ecommerce
spec:
  replicas: 1
  selector:
    matchLabels:
      app: order-injected
  template:
    metadata:
      labels:
        app: order-injected
      annotations:
        instrumentation.opentelemetry.io/inject-java: otel-instrumentation
    spec:
      automountServiceAccountToken: false
      securityContext:
        fsGroup: 10001
      containers:
      - name: app
        image: registry.example.com/order-injected:otel-demo
        env:
        - name: OTEL_SERVICE_NAME
          value: order-injected
        - name: OTEL_RESOURCE_ATTRIBUTES
          value: service.namespace=ecommerce,deployment.environment.name=demo
        - name: OTEL_EXPORTER_OTLP_ENDPOINT
          value: https://otel-collector.otel.svc.cluster.local:4318
        - name: OTEL_EXPORTER_OTLP_PROTOCOL
          value: http/protobuf
        - name: OTEL_EXPORTER_OTLP_CERTIFICATE
          value: /var/run/otel-client/ca.crt
        - name: OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE
          value: /var/run/otel-client/tls.crt
        - name: OTEL_EXPORTER_OTLP_CLIENT_KEY
          value: /var/run/otel-client/tls.key
        - name: OTEL_TRACES_EXPORTER
          value: otlp
        - name: OTEL_METRICS_EXPORTER
          value: otlp
        - name: OTEL_LOGS_EXPORTER
          value: none
        - name: OTEL_TRACES_SAMPLER
          value: parentbased_always_on
        - name: OTEL_METRIC_EXPORT_INTERVAL
          value: '60000'
        volumeMounts:
        - name: otel-client-tls
          mountPath: /var/run/otel-client
          readOnly: true
      volumes:
      - name: otel-client-tls
        secret:
          secretName: otel-client-tls
          defaultMode: 288
```
Java、Python、Node.js、.NET、Go、Apache HTTPD、Nginxでは、それぞれ前提条件が異なります。このリリースでは、Goの自動計装には対象実行ファイルのパスが必要で、UID 0の特権コンポーネントがインジェクションされます。一般的なRestricted-PSS/Fargate向けの手順ではありません。Operatorの機能設定と言語ごとのガイドを確認してください。Python/.NET/GoのHTTPデフォルトを、対応するプロトコル設定なしでgRPC endpointに指定しないでください。

## 複数バックエンドの設定

この断片は、審査済みの基本設定に統合してください。単独では使えません。各バックエンドに、それぞれのendpoint、信頼設定、認証が必要です。AWS X-Rayは、設定されたRegionとワークロードアイデンティティを使用します。正確なIAM信頼設定と権限については、[X-Rayガイド](./02-xray.md)に従ってください。属性のインデックス作成を無効にしても、データの秘匿にはなりません。Datadogのapiオブジェクトは、key（引用符で囲んだ文字列）とsiteを含む、Secretで管理されたapi.yamlから読み込みます。その読み取り専用Secretをワークロードにmountしてください。基本ワークロードではmountされていません。環境変数にキーは設定しません。この監査では、AWS/Datadog/JaegerへのService呼び出しは実行していません。


```yaml
exporters:
  awsxray:
    region: ap-northeast-2
    index_all_attributes: false
    telemetry:
      enabled: false
  datadog:
    api: ${file:/var/run/secrets/datadog/api.yaml}
  otlp_grpc/jaeger:
    endpoint: ${env:JAEGER_OTLP_GRPC_ENDPOINT}
    tls:
      ca_file: ${env:BACKEND_CA}
      cert_file: ${env:BACKEND_CLIENT_CERT}
      key_file: ${env:BACKEND_CLIENT_KEY}
service:
  pipelines:
    traces:
      exporters:
      - otlp_grpc/tempo
      - awsxray
      - datadog
      - otlp_grpc/jaeger
```
複数のバックエンドへの分岐は、配信の原子性やバックエンド間で同じ保持期間を保証しません。

### 2026年7月の更新: AI agentのトラフィックに対するネットワーク境界の監視

[7月8日付のCNCF記事](https://www.cncf.io/blog/2026/07/08/network-boundary-for-ai-agents-using-nginx-and-opentelemetry/)では、NGINXとOTelを使った単一ノードのプロトタイプを紹介しています。この境界は、proxy変数を設定するだけではなく、他のegress経路をブロックするネットワークルールに依存します。spanが示すのは、設定されたproxyから見えるトラフィックです。TLSの処理、サンプリング、Collectorの保持設定、proxyのセキュリティも引き続き重要です。これはネットワーク制御の一層にすぎず、agentの判断が正しい、あるいは安全であることを立証するものではありません。

### 2026年8月の更新: 遅いSQLクエリを信頼性メトリクスに変換する

[8月21日付のCNCF記事](https://www.cncf.io/blog/2026/08/21/how-to-turn-slow-queries-into-actionable-reliability-metrics-with-opentelemetry/)と[そのラボ](https://github.com/causely-oss/slow-query-lab)では、クエリ時間、トラフィックで重み付けした影響、spanから導出するメトリクスを、異常検知のベースラインと比較しています。記事にある過去の例は例として扱い、クラスターの容量測定値として解釈しないでください。記事では、生のSQLをメトリクスラベルに含めること、機密パラメーター、カーディナリティ、ベースラインのウォームアップについても注意喚起しています。ラボの設定を採用する前に、ディメンションをサニタイズし、範囲を制限してください。レイテンシの異常は症状であり、根本原因の証明ではありません。

### 2026年10月の更新: OTelシグナルとしてのSoftware Carbon Intensity（SCI）

[10月15日付のCNCF記事](https://www.cncf.io/blog/2026/10/15/carbon-as-a-first-class-signal-bringing-software-carbon-intensity-to-opentelemetry/)で、KeplerメンテナーでありCNCF AmbassadorでもあるDiana Todea氏は、Observability Summit Europe 2026の基調講演を発展させ、Green Software FoundationのSoftware Carbon Intensity（SCI）標準をOpenTelemetryのセマンティック規約として扱い、二酸化炭素排出量とワークロードやServiceを結び付けて観測可能なシグナルにすることを提案しています。これは標準化について議論中の、方向性を示す提案です。特定のOTelリリースで提供された機能でも、完成済みのセマンティック規約でもありません。採用を計画する前に、上流での進捗を確認してください。

### 2026年10月の更新: OTelストリームを使ったインシデント検知の再構築

[9月30日付のCNCF記事](https://www.cncf.io/blog/2026/09/30/from-40-seconds-to-under-10-rebuilding-incident-detection-on-opentelemetry-apache-kafka-and-apache-flink-on-kubernetes/)で、Atlassianは、OpenTelemetry、Apache Kafka、Kubernetes上のApache Flinkを使って自動インシデント作成プラットフォームを18か月かけて再構築し、イベントからメトリクスまでのレイテンシを40秒超から10秒未満に短縮したと説明しています。記事自体が述べているように、対象範囲内のrecallは約60%から86%に上昇したものの、悪い月には64%に戻り、precisionは依然として目標を下回っています。これらの数値はその組織の測定値であり、このアーキテクチャが保証する成果ではありません。共有キュー上のノイジーネイバーの分離やコストなど、トレードオフに関する議論が記事の最も有用な点です。

### 2026年10月の更新: CollectorでのAI agentテレメトリーのフィルタリング

[10月22日付のCNCF記事](https://www.cncf.io/blog/2026/10/22/filtering-and-reducing-ai-agent-telemetry-with-the-opentelemetry-collector/)では、AIコーディングagentのOpenTelemetryネイティブなテレメトリーを、バックエンドに届く前にCollectorで整形する手順を紹介しています。著者の例では、すべてのコンテンツフラグを有効にしたClaude Codeの小規模なタスクを1回実行しただけで、181件のテレメトリーレコード（JSONで289 KB）が生成され、その大半は、どのダッシュボード、アラート、クエリも参照しないプロンプトやファイル内容のペイロードでした。提案されている方法は、まず知る必要がある情報を明確にし、実行回数、コスト、token使用量、ツール呼び出しの結果などのカウンターや短い属性を残して、残りをCollectorパイプラインで破棄することです。数値は、ある著者が1つのagentと1つのタスクを測定した結果であり、サイジングガイドではありません。どのフィールドを安全に破棄できるかは、独自のクエリと保持要件によって異なります。

### 2026年11月の更新: CloudWatchでの基本的なOpenTelemetry付加情報

[2026年11月27日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-cloudwatch-opentelemetry-enrichment/)によると、Amazon CloudWatchは**AWSサービスのメトリクスに対する基本的なOpenTelemetry付加情報を追加料金なしで提供**します。CloudWatchに発行されたAWSサービスのメトリクス（EC2の`CPUUtilization`と`InstanceId`ディメンションのように、リソースを識別するもの）を、ARNなどのResource属性を持つOpenTelemetryデータポイントに変換し、PromQLでクエリできるようにします。基本的な付加情報は、CloudWatch OpenTelemetryメトリクスがサポートされているすべてのRegionでデフォルトで有効です。より広範な有料ティア（OTel Vended Metric Enrichment）も利用可能で、メトリクスは引き続き既存のCloudWatch APIから利用できます。これによりAWS管理のメトリクスをOTelモデルで公開できますが、独自の計装やCollectorパイプラインに代わるものではありません。

### 2026年12月の更新: OTel CollectorのスケーリングとeBPFのオーバーヘッド測定

[12月2日付のCNCF記事](https://www.cncf.io/blog/2026/12/02/lessons-from-production-scaling-opentelemetry-and-measuring-ebpf-overhead/)で、STCLabのSREチームは、OTel/LGTMプラットフォームの本番運用から得た知見を報告しています。gateway Collectorを1つのServiceの背後でスケールさせたところ、レプリカが区別用のラベルなしで同じ累積カウンターの系列を書き込みました。`rate()`がインターリーブした値をリセットとして読み取り、実際には約26 req/sを処理しているAPIのservice graphに6,801 req/sと表示されました。また、tail samplingの後に生成されたspan metricsは、処理されたトラフィックではなく保持されたトレースを反映していました。チームは、gatewayを2段階に分け、trace IDでspanをルーティングし、サンプリングの前にメトリクスを生成することで、両方の問題を解決しました。さらに、計装できないdaemonにOpenTelemetry eBPF Instrumentation（OBI）を導入し、定常使用時のCPUがワークロードのCPU上限の約1%であると測定しました。また、Collectorで捕捉したクエリ文字列からセッショントークンを除去しました。数値はそのチームの測定値であり、一般的なサイジング指針ではありません。

## ベストプラクティス

### 1. Resource属性を標準化する

| 属性 | 例 / 取得元 |
|---|---|
| `service.name`、`service.version`、`service.namespace` | `order-service`、`1.2.3`、`ecommerce`。アプリケーション設定 |
| `deployment.environment.name` | `demo`。非推奨の`deployment.environment`に代わる属性 |
| `cloud.provider`、`cloud.region`、`cloud.availability_zone` | Collectorホストから推測した値ではなく、確認済みのデプロイメタデータ |
| `k8s.cluster.name`、`k8s.namespace.name`、`k8s.pod.name`、`k8s.deployment.name` | 正しく設定されたKubernetes付加情報またはワークロードメタデータ |

これは属性の一覧であり、Collector processorのYAMLではありません。Resourceはデータの生成元を識別します。すべてのResource属性をメトリクスラベルにコピーするのは避けてください。Pod名、ユーザーID、生のクエリテキストはカーディナリティを高くする可能性があります。プロファイルは進化中の追加シグナルです。このガイドはトレース、メトリクス、ログを扱い、SDKの安定性が一様であるとは主張しません。

### 2. サンプリング戦略

上級者向けの例（エラー、2秒超のレイテンシ、重要Serviceの条件50%、ベースライン5%）では、各正のルールをOR条件として扱ってください。先に一致したルールを優先する仕組みでも、予約済みの割当枠でもありません。別のルールによってトレースが保持される場合もあります。排他的なクラス分けやspanレートの予算が必要なら、そのポリシーを明示的に設計してテストしてください。head sampling、破棄されたspan、シャードの変更、遅れて到着するデータには、それぞれ別の制約があります。


```yaml
# Replace the base policies list; positive rules are OR conditions, not priorities.
processors:
  tail_sampling:
    policies:
    - name: errors
      type: status_code
      status_code:
        status_codes:
        - ERROR
    - name: slow
      type: latency
      latency:
        threshold_ms: 2000
    - name: critical-services
      type: and
      and:
        and_sub_policy:
        - name: service-name
          type: string_attribute
          string_attribute:
            key: service.name
            values:
            - payment-service
            - order-service
        - name: probabilistic
          type: probabilistic
          probabilistic:
            sampling_percentage: 50
    - name: default
      type: probabilistic
      probabilistic:
        sampling_percentage: 5
```
### 3. セキュリティ上の考慮事項

`client_ca_file`を設定しないサーバーTLSは、クライアント証明書を必須にする設定とは異なります。両方向の通信を保護し、証明書名とライフサイクルを検証して、Service/ネットワーク/バックエンドへのアクセスを制限してください。sidecarの例で同じPod内のループバックに平文を使うのは、別の信頼境界です。ブラウザーテレメトリーには独自のorigin/認証/レート制限設計が必要であり、ワイルドカードCORSでは対応できません。

attributes processorの`hash`アクションはSHA-1を使います。予測可能なIDやSQLテキストをハッシュしても匿名化にはなりません。辞書による復元や、データを関連付けられる可能性は残ります。機密値はそもそも収集しないようにし、そのうえでエクスポート前に明示したフィールドを削除してください。ログ本文、spanイベント、Resource属性はそれぞれ別に確認します。詳細なdebug exporterやプロファイリングendpointはデータを露出させる可能性があるため、一時的かつ制御された診断用途に限ってください。

### 検証と制限事項

ローカル検証では、合成OTLPトラフィックとループバックのmTLS endpointを使い、実際のCollector 0.160.0を実行しました。トレース/ログの処理とtail sampling前のspan metricsも確認しています。remote-writeの検査で確認したのは、テストsinkへのHTTPS配信であり、実際のPrometheus取り込み結果ではありません。Pythonの手動spanでは、SDK 1.44.0とインメモリーexporterを使用しました。Kubernetes/InstrumentationのSchemaとNode.jsの構文を確認しましたが、Java/Nodeアプリケーションの起動、ゼロコードインジェクション、実際のバックエンド製品、EKS、IAM、自動スケーリングは実行していません。

### 公式リファレンス

- [Collector 0.160.0のコンポーネント](https://github.com/open-telemetry/opentelemetry-collector-releases/blob/v0.160.0/distributions/otelcol-contrib/manifest.yaml)
- [Operator 0.158.0の互換性](https://github.com/open-telemetry/opentelemetry-operator/blob/v0.158.0/docs/getting-started/compatibility.md)
- [Operatorの自動計装](https://github.com/open-telemetry/opentelemetry-operator/blob/v0.158.0/docs/auto-instrumentation/README.md)
- [Java agent 2.31.1](https://github.com/open-telemetry/opentelemetry-java-instrumentation/releases/tag/v2.31.1)
- [OTLP exporterの設定](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/)
- [Collectorのスケーリング](https://opentelemetry.io/docs/collector/scaling/)
- [Tail sampling](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/v0.160.0/processor/tailsamplingprocessor)
- [Span metrics connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/v0.160.0/connector/spanmetricsconnector)
- [Memory limiter](https://github.com/open-telemetry/opentelemetry-collector/tree/v0.160.0/processor/memorylimiterprocessor)
- [LokiネイティブOTLP](https://grafana.com/docs/loki/latest/send-data/otel/)
- [W3C Trace Context](https://www.w3.org/TR/trace-context/)
- [Kubernetesネイティブサイドカー](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/)
- [EKS Kubernetesのライフサイクル](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)
- [OpenTracingのCNCFマイルストーン](https://www.cncf.io/projects/opentracing/)
- [OpenCensus Goリポジトリ](https://github.com/census-instrumentation/opencensus-go)

## クイズ

[OpenTelemetryクイズ](../../quizzes/observability/tracing/03-opentelemetry-quiz.md)で知識を確認してください。
