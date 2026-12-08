# OpenTelemetry

> **レビュー基準**: Collector Contrib 0.160.0、Operator 0.158.0、言語バージョンは以下を参照
> **最終更新日**: 2026年11月30日

## はじめに

OpenTelemetry（OTel）は、クラウドネイティブソフトウェア向けの可観測性フレームワークです。トレース、メトリクス、ログという3つのシグナルを生成、収集、管理するためのベンダー中立の標準を提供します。2026年7月24日付のCNCFによる振り返り記事では、コントリビューションの進む速さがKubernetesに次ぐと評されています。プロジェクト全体の成熟度と、個々のSDK／コンポーネントの安定性は別のものです。

### 2026年7月の更新：CNCFの卒業

OpenTelemetryは**2026年5月**にCNCFの**Graduated**ステータスに到達しました。7月24日の記事はその振り返りです。これは財団の最高の成熟度レベルで、KubernetesやPrometheusなどのプロジェクトも同じステータスにあります。Graduatedステータスは、プロジェクトのガバナンス、セキュリティ対策、普及状況が本番利用に向けて審査されたことを示します。振り返り記事では、GenAIのセマンティック規約、ブラウザー／モバイルの可観測性、スキーマのガバナンス、展開ツールについて論じています。背景とロードマップについては、CNCFのブログ記事[「OpenTelemetry has graduated… Now what?」](https://www.cncf.io/blog/2026/07/24/opentelemetry-has-graduated-now-what/)を参照してください。

## OpenTelemetryとは？

OpenTelemetryは、OpenTracingプロジェクトとOpenCensusプロジェクトの統合によって誕生しました。

![OpenTracingのCNCF参加（2016年）、OpenCensus Goリポジトリ（2017年）、OpenTelemetryへの統合（2019年）に続き、Specification、SDK、Collector、Protocolが登場するまでの歴史的な節目を示します。](../../.gitbook/assets/en-observability-tracing-03-opentelemetry-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-observability-tracing-03-opentelemetry-0.html)

## 基本概念

### 3つのシグナル

この章では、トレース、メトリクス、ログを扱います。プロファイリングも進化中のシグナルの1つですが、実装によってサポート状況や安定性は異なります。トレース／ログのIDやメトリクスのエグザンプラーを利用するには、適切な計装とバックエンドの設定が必要です。

| シグナル | 説明 | ユースケース |
|--------|-------------|-----------|
| **トレース** | 分散リクエストのトレーシング | レイテンシ分析、依存関係のマッピング |
| **メトリクス** | 数値による測定値 | リソース使用量、SLI/SLO |
| **ログ** | イベント記録 | デバッグ、監査 |

### 主なコンポーネント

![アプリケーションコードからOTel APIとSDKを通じてテレメトリーが送出され、受信・処理・エクスポートのパイプラインを経てTempo、Prometheus、Loki、X-Ray、Datadogの5つの可観測性バックエンドに分岐する様子を示します。](../../.gitbook/assets/en-observability-tracing-03-opentelemetry-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-observability-tracing-03-opentelemetry-2.html)

図にはシグナルごとのバックエンドの選択肢が示されています。有効になるのは設定されたエクスポーターだけです。以下の基本例ですべてのベンダーが自動的に有効になるわけではありません。


## OpenTelemetry SDK

Collector、Operator、Java agent、各言語のSDKには、それぞれ独立したバージョン番号があります。以下のLinuxワークロード用テンプレートは、Kubernetes 1.35のスキーマに照らして確認済みです。アプリケーションイメージ、Namespace、証明書、接続先Serviceは、各所有者が用意する必要があります。より広範なOperatorの互換性マトリクスを満たしていても、ネイティブサイドカーなど、個々の手順固有の要件がなくなるわけではありません。ローカルでの確認だけでは、EKSにアプリケーションがデプロイ済みであることは証明できません。

| コンポーネント | 基準と適用範囲 |
|---|---|
| 単独稼働のCollector Contrib | 0.160.0。実際のバイナリを使ってコンポーネントとスキーマを確認 |
| Operator | 0.158.0。互換性表ではKubernetes 1.25～1.36およびcert-manager v1が対象 |
| Java agent | 2.31.1、対象SDKは1.65.0。OperatorのデフォルトJavaイメージと同じバージョンではない |
| Python | SDK／exporter 1.44.0、instrumentation／distro 0.65b0。Python ≥3.10 |
| Node.js CommonJSの例 | SDK-node 0.220.0、auto-instrumentations-node 0.78.0、resources 2.9.0、API 1.9.1 |

OperatorのデフォルトはCollector 0.158.0です。以下の単独稼働版0.160.0のワークロードは、Operator管理下のCollectorをアップグレードするものではありません。サポート対象のEKSバージョンとの重複範囲を確認してください。最新のKubernetesリリースが自動的にOperatorの互換性マトリクスに含まれるわけではありません。

### 自動計装

2026年10月12日時点で、EKSの標準サポート対象には1.34～1.37が含まれます。1.35のスキーマ基準はこの範囲とOperatorの互換性マトリクスに含まれますが、実際のプラットフォームやアドオンでの受け入れ確認に代わるものではありません。

ゼロコード計装は、サポート対象ライブラリにフックします。任意のビジネス操作を検出するものではありません。プロセスごとに、あらかじめ用意したagent／launcherを直接使う方法と、Operatorによる注入のどちらかを選んでください。すでに設定済みのproviderに対して、2つ目のSDKを初期化しないでください。以下のアプリケーションイメージは、起動コマンドや依存関係も含め、各自でビルドするものを想定したプレースホルダーです。

`ecommerce` Namespaceを用意し、そこに`ca.crt`、`tls.crt`、`tls.key`を含む`otel-client-tls` Secretを作成してください。クライアント証明書はCollectorに受け入れられる必要があります。また、Collectorの証明書は`otel-collector.otel.svc.cluster.local`と一致していなければなりません。Secretのファイルは読み取り専用でマウントされます。UID/GIDへのアクセスはイメージに合わせて調整してください。環境変数に含まれるのは証明書の**パス**だけで、鍵の内容やBearer tokenは含まれません。これらのテンプレートは、TLS上のOTLP HTTP/protobufをポート4318で使用します。

#### Javaの自動計装

固定したagentをアプリケーションのビルドにダウンロードし、リリースアセットのチェックサムを検証してください。2.31.1のJARは25,107,554バイトで、KubernetesのConfigMap上限である1 MiBを超えます。イメージに含めるか、Operatorによる注入を使ってください。ConfigMapはagentバイナリの配布手段ではありません。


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
agentのオプションは、既存の`JAVA_TOOL_OPTIONS`に追加してください。アプリケーションのJVMオプションを破棄しないでください。DeploymentのselectorとPodのラベルは一致させる必要があります。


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
#### Pythonの自動計装

Flaskアプリケーションの場合、ビルド環境に互換性のあるパッケージをインストールし、解決済みのアプリケーション依存関係をロックしてください。ほかのフレームワークでは、対応するinstrumentationパッケージが必要です。この例ではHTTP exporterを明示的に選択し、PythonのHTTPデフォルトがgRPCポート4317に送信されないようにしています。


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
#### Node.jsの自動計装


```bash
npm install --save-exact \
  @opentelemetry/api@1.9.1 @opentelemetry/resources@2.9.0 \
  @opentelemetry/sdk-node@0.220.0 \
  @opentelemetry/auto-instrumentations-node@0.78.0
# Commit package-lock.json and use npm ci for subsequent application builds.
```
これを`tracing.cjs`として保存し、アプリケーション／フレームワークのモジュールより前に読み込んでください。これはCommonJSの例です。ESMで読み込む場合は言語ガイドに記載された別のセットアップが必要です。SDKは、以下で明示するOTEL exporter／TLS環境変数を読み込みます。プログラムからmetric readerを設定する場合、現在の設定では非推奨の単数形オプションに代わり`metricReaders`を使います。アプリケーション独自のリクエスト処理終了手順の後に`shutdownTelemetry()`を呼び出すよう組み込んでください。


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
これらの例では、意図的に`OTEL_LOGS_EXPORTER=none`を設定しています。log exporterを有効にしても、アプリケーションのstdoutを追跡することにはなりません。まず適切なlogging bridge／handlerまたはlog collectorを導入し、ペイロードがどのように露出するかを確認してください。`parentbased_always_on`サンプラーは、親が未サンプリングの場合にはそれを尊重します。代わりに10%のhead samplingを選ぶと、tail Collectorは破棄されたspanを復元できません。

### 手動計装

agentまたはアプリケーションによって初期化済みのOpenTelemetryインスタンス／providerを再利用してください。SDK providerがない場合、API呼び出しは何も行わないことがあります。以下のビジネスワークフローのspanはINTERNALです。計装されたHTTP／データベースクライアントが独自のCLIENT spanを作成し、コンテキストを伝播します。CLIENT spanを手動で作成しただけでは、リクエストの送信もトレースコンテキストの注入も行われません。

#### Javaの手動計装

在庫／決済のコールバックはアプリケーション側で用意します。注文／顧客ID、金額、トランザクションID、生の例外メッセージは記録しません。これはアプリケーションの操作を示すもので、決済サービスの実装や、テスト済みのSpringデプロイメントを示すものではありません。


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

同期デコレーターは、結果とエラーをそのまま扱いながら、ネストしたspanを終了します。生の例外イベントが重複しないよう、エラーの型だけを記録します。非同期関数には、非同期処理に対応したラッパーが必要です。パラメーター化されたデータベース検索、検証、永続化、イベント発行の各コールバックは、各自で用意してください。ローカルでの検証では合成コールバックとインメモリーexporterを使用しました。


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
実際のデータベース／メッセージングの計装では、`db.system.name`、`db.operation.name`、`messaging.destination.name`など、実装されている規約のバージョンに従ってください。ユーザーIDをSQLテレメトリー文字列に含めたり、生のクエリをメトリクスのラベルに使ったりしないでください。上記のビジネスコールバックは、PostgreSQLやKafkaが実際に実行されたことを証明するものではありません。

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

以下の設定におけるシグナルの経路です。トレースの前処理ボックスは、2つの別々のトレースパイプラインにある同等の処理をまとめて示しています。span metricsはtail samplingより前に分岐します。受信したメトリクスとログは、それぞれ独自のパイプラインを通ります。

### Collectorの設定

`otel-collector-config.yaml`として保存してください。これはラボ用の単一稼働インスタンスで状態を持つサンプラー／集約器であり、高可用性や処理能力を保証するものではありません。別のトレースパイプラインで、**tail samplingより前に**メトリクスを導出します。head samplingされたspanやフィルターされたspanは、これらのメトリクスにも含まれません。これらのカウンターが数えるのは観測されたspanであり、重複を除いたエンドユーザーリクエストではありません。リクエストSLIには、適切なspan kindと上限のあるディメンションを選んでください。0.160.0ではspan metricの累積カウンターは最初に0をエクスポートするため、初回の値をトラフィックなしと解釈する前に、その後のフラッシュを評価してください。

OTLP対応のTempo、Prometheus互換のremote-write receiver、LokiネイティブのOTLP取り込みを用意し、運用担当者がTLS／認証ゲートウェイを設定してください。以下のゲートウェイ名は、このガイドで作成されるServiceではありません。Prometheusを使う場合は、remote-write receiverを有効にする必要があります（Prometheus自体を使う場合は`--web.enable-remote-write-receiver`）。LokiのexporterのベースURLは`/otlp`で終わります。HTTP exporterは`/v1/logs`を追加します。必要に応じてLokiのstructured metadataと信頼されたtenantのマッピングを設定してください。tenant headerは認証ではありません。

環境変数には、既存の証明書とエンドポイントを指定します。設定されているすべてのreceiverで相互TLSを使用します。ワイルドカードのブラウザーCORSやパブリックなprofiling endpointは有効にしません。名前を指定した属性の削除は限定的な制御であり、ログ本文、span event、resource属性、任意のペイロードを完全にマスキングするものではありません。SDK側でもデータを最小限にしてください。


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
サンプリングの肯定的なポリシーはOR条件であり、順番に優先される段階ではありません。選択したサービスは、基準となる確率とは別に保持されることがあります。レイテンシ判定には、厳密な`>1000 ms`の比較を使います。タイマーによる判定はトレースの完了を証明するものではありません。また、ヘルスフィルターはエラーがあっても条件に一致するspanを意図的に削除します。個々のspanをフィルターすると、不完全なトレースが残る場合があります。

ハードメモリー上限は384 MiB、ソフト上限は288 MiBです。これにより、テンプレートのコンテナー上限512 MiBを下回る余裕が確保されます。それでも、拒否、再試行、キュー、バーストを測定する必要があります。ここで示すバッチ、トレース、カーディナリティの各上限はデモ用の設定であり、ベンチマーク結果ではありません。

### 単一インスタンスのワークロードと設定

`otel` Namespaceを用意し、`tls.crt`、`tls.key`、`ca.crt`を含む`otel-ingest-tls`／`otel-backend-tls` Secretを作成してください。該当するService／ゲートウェイ名と一致する証明書SAN、適切な信頼バンドル、正しいserver／client用途の証明書を使用します。UID/GID 10001でのファイルアクセスに合わせて調整してください。ConfigMapに含まれるのはテキスト設定であり、秘密鍵ではありません。単一インスタンスのサンプラーでは、`Recreate`により通常のローリング更新時の一時的な重複を避けられますが、ダウンタイムが発生します。再起動後にインメモリーのトレースが保持されるわけではありません。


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
### オプションの収集とエンリッチメント

| 要件 | 別途必要な設定 |
|---|---|
| レガシーなJaeger／Zipkinクライアント | それぞれのreceiverコンポーネントは引き続き利用できます。必要なプロトコル／ポートだけを有効にし、パイプライン内のreceiver IDと一致させてください。Jaeger exporterは削除されているため、OTLP経由でJaegerにエクスポートします。 |
| Collector自身のメトリクス | `service.telemetry.metrics.readers`で現在のPrometheus readerを設定します。以前の`address`フィールドは削除されています。意図的に設計した監視経路を通じて、loopback endpointをスクレイプしてください。 |
| Kubernetesクラスターメトリクス | `k8s_cluster` receiverを1つだけ稼働させるか、leader-elector extensionを設定します。API認証情報と、レビュー済みのRBACを用意し、metrics pipelineにつないでください。上記のデフォルトのtokenなしワークロードには、これらの前提条件が含まれていません。 |
| Node／コンテナログまたはホストメトリクス | 適切なreceiver、マウント、権限を追加してください。DaemonSetだけでは収集できません。 |
| EC2／EKSのリソース検出 | 必要なdetectorと、そのメタデータ／APIへのアクセスを意図的に設定してください。ワークロードIDをCollectorホストのIDに置き換えないでください。 |
| spanから導出するメトリクス | `span_metrics` connectorを使用し、時間の単位と上限のあるディメンションを明示してください。以前のspanmetrics processorは削除されています。 |

[Collectorガイド](../logging/05-collectors.md)と[Kubernetes cluster receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/v0.160.0/receiver/k8sclusterreceiver)を参照してください。使われていないreceiver／processorを宣言しただけで有効になったと思い込まないでください。

## EKSのデプロイパターン

以下は別々のデプロイパターンであり、無差別にすべて適用するためのスタックではありません。ステートレスなrelayは、3つのシグナルすべてを上記の単一サンプリング層に転送します。任意の負荷分散を行うnode／sidecar／HPA層には、tail samplingやspan集約を置かないでください。複数のサンプリングインスタンスを使うには、trace IDに基づくルーティングに加えて、endpointの変更、処理中のトレース、再起動、ストレージに関する計画が必要です。ServiceやHPAだけでは、そのいずれも実現できません。

`otel-relay-config.yaml`を保存し、同じクライアント側ConfigMap生成手順で`otel-relay-config`を作成してください。`OTEL_UPSTREAM_ENDPOINT`とクライアント証明書は、別途用意した上流Collectorを示します。relayはサンプリング判定についてはステートレスですが、インメモリーのバッチ処理／エクスポートキューには、障害時やシャットダウン時の制限があります。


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

DaemonSetは対象となるLinuxノード上で稼働し、EKS Fargate上では稼働しません。承認されたノードに合わせてselector／tolerationを設定してください。ここでは一律のtolerationもhostPortの予約も行いません。`internalTrafficPolicy: Local`を設定したこのServiceは、呼び出し元と同じノード上のreadyなendpointに限ってルーティングし、該当するendpointがなければトラフィックを破棄します。Fargateクライアントへのフォールバック機構ではありません。アプリケーションは、このendpointに明示的にテレメトリーを送信する必要があります。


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

以下の設定を含む別の`otel-sidecar-config` ConfigMapを使用してください。同じPod内からのみ、loopback上の平文OTLP receiverを使います。上流へのトラフィックには相互TLSを使用します。この構成のsidecarは256 MiBに対して、ハード上限192 MiB、ソフト上限144 MiBです。アプリのイメージには、選択したSDK／agentを含める必要があります。endpoint変数だけでは計装は追加されません。このKubernetes 1.35スキーマの例では、ネイティブsidecar（`restartPolicy: Always`を指定した`initContainers`。1.33でGA）を使用します。アプリの起動前にstartup probeが実行され、通常のシャットダウンではsidecarより先にアプリコンテナが停止します。バックエンドへの配信と、突然の障害からの復旧については、別途確認が必要です。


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
### ゲートウェイパターン

このHPAがスケールするのはステートフルなサンプラーではなく、ステートレスな**relay**です。前提条件としてMetrics Serverと、適切なrequests／処理能力が必要です。レプリカ3個、優先的なanti-affinity、3～10の範囲は説明用の選択肢であり、高可用性やスループットの証明ではありません。FargateまたはAuto ModeでDeploymentベースのCollectorを使う場合は、実行方式、ストレージ、ネットワーク、receiverの要件を確認してから検討してください。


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

Operator 0.158.0には、独立した互換性マトリクスがあります。リリースマニフェストは、cert-manager v1があらかじめインストールされていることを前提とします。古い1.13.3の例をインストールするのではなく、[cert-managerガイド](../../security/10-cert-manager.md)にある、保守が続けられている互換バージョンを使ってください。既存の所有者管理下のインストールをアップグレードする前に、0.158.0のCRD変更とデフォルトのNetworkPolicyを確認してください。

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

リソースとアプリの例は、どちらも`ecommerce`に属します。固定バージョンのOperatorは、そのバージョンに対応するデフォルトのinstrumentationイメージを使用します。注入されるイメージを確認し、すべてを`latest`に置き換えないでください。Java／Pythonのデフォルトは、上で直接インストールしたバージョンとは異なります。プロセスごとに計装方法を1つ選んでください。TLS Secretのマウントは引き続きアプリケーション側の責任です。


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
ここではW3C Trace Contextとbaggageを選択しています。B3は、言語のpropagatorパッケージと通信相手が対応している場合に限り、相互運用性のためのオプションとして選択できます。baggageに認証情報や個人データを入れないでください。伝播によって、サービスや信頼境界を越える可能性があります。

### 自動計装の注入

annotationはDeploymentのmetadataだけでなく、Pod templateに設定します。`otel-instrumentation`は、PodのNamespace内で同じ名前のリソースを選択します。`namespace/name`を指定すれば別のNamespaceを明示的に選択できます。Namespace全体を対象とするannotationもありますが、すべてのPodでJava、Python、Node.jsを一律に有効にしないでください。注入は新しいPodが受け入れられるときに実行され、稼働中のPodにさかのぼって適用されることはありません。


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
Java、Python、Node.js、.NET、Go、Apache HTTPD、Nginxには、それぞれ別の前提条件があります。このリリースでのGo自動計装には、対象実行ファイルのパスが必要で、UID 0の特権コンポーネントを注入します。Restricted-PSSやFargate向けの汎用的な手順ではありません。Operatorの機能設定と各言語のガイドを確認してください。Python／.NET／GoのHTTPデフォルトを、対応するプロトコルを設定せずにgRPC endpointへ向けないでください。

## 複数バックエンドの設定

この断片をレビュー済みの基本設定にマージしてください。単独では使用できません。各バックエンドには、それぞれのendpoint、信頼設定、認可設定が必要です。AWS X-Rayは、設定されたRegionとワークロードIDを使用します。正確なIAM信頼／権限の設定については、[X-Rayガイド](./02-xray.md)に従ってください。属性インデックスを無効にしても、データのマスキングにはなりません。Datadogの`api`オブジェクトは、`key`（引用符で囲まれた文字列）と`site`を含むSecret管理のapi.yamlから読み込みます。その読み取り専用Secretをワークロードにマウントしてください。基本のワークロードではマウントされていません。キーを環境変数に入れないでください。この監査では、AWS／Datadog／JaegerのService呼び出しは実行していません。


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
複数へのファンアウトは、バックエンド間でのアトミックな配信や同一の保持期間を保証しません。

### 2026年7月の更新：AI agentのトラフィックに対するネットワーク境界の監視

[7月8日付のCNCF記事](https://www.cncf.io/blog/2026/07/08/network-boundary-for-ai-agents-using-nginx-and-opentelemetry/)では、NGINXとOTelを使った単一ノードのプロトタイプが紹介されています。この境界を成り立たせるのは、proxy変数の設定だけではなく、代替のegress経路を遮断するネットワークルールです。spanが記述するのは、設定されたproxyから見えるトラフィックです。TLSの処理、サンプリング、Collectorによる保持、proxyのセキュリティも引き続き重要です。これはネットワーク制御の一層にすぎず、agentの判断が正しい、または安全であることを証明するものではありません。

### 2026年8月の更新：遅いSQLクエリから信頼性メトリクスを導出する

[8月21日付のCNCF記事](https://www.cncf.io/blog/2026/08/21/how-to-turn-slow-queries-into-actionable-reliability-metrics-with-opentelemetry/)と[そのラボ](https://github.com/causely-oss/slow-query-lab)では、クエリ時間、トラフィックで重み付けした影響、spanから導出したメトリクスを、異常のベースラインと比較しています。記事にある過去の例は例として扱い、自分のクラスターの処理能力測定値として使わないでください。記事自体も、メトリクスラベルに含める生SQL、機密性のあるパラメーター、カーディナリティ、ベースラインのウォームアップについて警告しています。ラボの設定を採用する前に、ディメンションをサニタイズして上限を設けてください。レイテンシの異常は症状であり、根本原因を証明するものではありません。

### 2026年10月の更新：OTelシグナルとしてのSoftware Carbon Intensity（SCI）

[10月15日付のCNCF記事](https://www.cncf.io/blog/2026/10/15/carbon-as-a-first-class-signal-bringing-software-carbon-intensity-to-opentelemetry/)で、KeplerのメンテナーでありCNCF AmbassadorのDiana Todea氏は、Observability Summit Europe 2026での基調講演を踏まえ、Green Software FoundationのSoftware Carbon Intensity（SCI）標準をOpenTelemetryのセマンティック規約として扱い、炭素排出量とワークロード／サービスを結び付けて可観測なシグナルにすることを提案しています。これは方向性を示す提案であり、標準化に関する議論が続いています。特定のOTelリリースに搭載された機能でも、完成したセマンティック規約でもありません。導入を計画する前に、上流の進捗を確認してください。

### 2026年10月の更新：OTelストリームを基盤にインシデント検出を再構築する

[9月30日付のCNCF記事](https://www.cncf.io/blog/2026/09/30/from-40-seconds-to-under-10-rebuilding-incident-detection-on-opentelemetry-apache-kafka-and-apache-flink-on-kubernetes/)で、AtlassianはOpenTelemetry、Apache Kafka、Apache FlinkをKubernetes上で活用し、自動インシデント作成プラットフォームを18か月かけて再構築した事例を紹介しています。その結果、イベントからメトリクスまでのレイテンシを40秒超から10秒未満に短縮しました。記事自体が記しているように、対象範囲内の再現率は約60%から86%に上昇したものの、悪い月には64%まで低下し、適合率も依然として目標未満です。これらの数字はその組織での測定値として扱ってください。アーキテクチャが保証する結果ではありません。この記事は、共有キューでのノイジーネイバーの隔離やコストなど、トレードオフの議論に特に役立ちます。

### 2026年10月の更新：CollectorでAI agentのテレメトリーをフィルタリングする

[10月22日付のCNCF記事](https://www.cncf.io/blog/2026/10/22/filtering-and-reducing-ai-agent-telemetry-with-the-opentelemetry-collector/)では、AIコーディングagentのOpenTelemetryネイティブなテレメトリーを、バックエンドに届く前にCollectorで整形する方法を解説しています。著者の例では、すべてのコンテンツフラグを有効にしてClaude Codeに小さなタスクを1つ実行させたところ、テレメトリーレコードが181件（JSONで289 KB）生成され、その大半を占めるプロンプトとファイル内容のペイロードは、どのダッシュボード、アラート、クエリからも読み取られていませんでした。提案されている方法は、まず必要な答えを明確にすることです。たとえば、実行回数、コスト、トークン使用量、tool callの結果といったカウンターや短い属性を使い、残りをCollector pipelineで破棄します。数字は1人の著者が1つのagentとタスクで測定した結果であり、サイジングガイドではありません。安全に破棄できるフィールドは、各自のクエリと保持要件によって異なります。

### 2026年11月の更新：CloudWatchでの基本的なOpenTelemetryエンリッチメント

[2026年11月27日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-cloudwatch-opentelemetry-enrichment/)によると、Amazon CloudWatchは**AWSサービスのメトリクスに対する基本的なOpenTelemetryエンリッチメントを追加料金なしで提供**します。CloudWatchにAWSサービスが公開するメトリクスのうち、リソースを特定するもの（たとえば`InstanceId`ディメンションを持つEC2の`CPUUtilization`）を、ARNなどのresource属性を含むOpenTelemetryデータポイントに変換し、PromQLでクエリできるようにします。基本的なエンリッチメントは、CloudWatch OpenTelemetryメトリクスがサポートされるすべてのRegionでデフォルトで有効です。さらに広範な有料プラン（OTel Vended Metric Enrichment）も利用でき、メトリクスは既存のCloudWatch API経由でも引き続きアクセスできます。これによりAWS管理のメトリクスをOTelモデルで利用できますが、独自の計装やCollector pipelineが不要になるわけではありません。

## ベストプラクティス

### 1. リソース属性を標準化する

| 属性 | 例／情報源 |
|---|---|
| `service.name`、`service.version`、`service.namespace` | `order-service`、`1.2.3`、`ecommerce`。アプリケーション設定 |
| `deployment.environment.name` | `demo`。非推奨の`deployment.environment`に代わるもの |
| `cloud.provider`、`cloud.region`、`cloud.availability_zone` | 検証済みのデプロイメントメタデータ。Collectorホストからの推測ではない |
| `k8s.cluster.name`、`k8s.namespace.name`、`k8s.pod.name`、`k8s.deployment.name` | 正しく設定したKubernetesエンリッチメントまたはワークロードメタデータ |

これは属性の一覧であり、Collector processorのYAMLではありません。Resourceはデータの生成元を識別します。すべてのresource属性をメトリクスのラベルにコピーするのは避けてください。Pod名、ユーザーID、生のクエリテキストは、カーディナリティを高くするおそれがあります。プロファイルは進化中の追加シグナルです。このガイドはトレース、メトリクス、ログに焦点を当てており、SDK全体に一律の安定性があるとは主張しません。

### 2. サンプリング戦略

高度な例（エラー、2秒超のレイテンシ、重要サービスに対する50%条件、5%の基準）では、各肯定ルールをOR条件として扱ってください。先に一致したルールを優先したり、サンプリング枠を予約したりするものではありません。別のルールによってトレースが保持されることもあります。排他的なクラス分けやspanレートの予算が必要なら、そのポリシーを明示的に設計し、テストしてください。head sampling、破棄されたspan、シャードの変更、遅延到着は、それぞれ別の制約として残ります。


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

`client_ca_file`なしのサーバーTLSは、クライアント証明書を要求する設定と同じではありません。送受信の両方向を保護し、証明書名とライフサイクルを検証して、Service／ネットワーク／バックエンドへのアクセスを制限してください。sidecarの例で同じPod内のloopbackを平文で使うのは、別の信頼境界です。ブラウザーテレメトリーには、ワイルドカードCORSではなく、独自のorigin／認証／レート制限設計が必要です。

attributes processorの`hash`アクションはSHA-1を使用します。予測可能なIDやSQLテキストのハッシュ化は匿名化ではありません。辞書攻撃による復元や関連付けの可能性は残ります。機密性のある値は収集しないことを優先し、エクスポート前に明確に特定したフィールドを削除してください。ログ本文、span event、resource属性は個別に確認してください。詳細なdebug exporterやprofiling endpointはデータを露出させる可能性があるため、一時的で管理された診断に限ってください。

### 検証と制限

ローカル検証では、実際のCollector 0.160.0を使い、合成OTLPトラフィックとloopbackのmTLS endpointを用いて、トレース／ログ処理とtail sampling前のspan metricsを確認しました。remote-writeの確認で実証したのは、テスト用sinkへのHTTPS配信であり、稼働中のPrometheusへの取り込み結果ではありません。Pythonの手動spanにはSDK 1.44.0とインメモリーexporterを使用しました。Kubernetes／InstrumentationのスキーマとNode.jsの構文は確認しましたが、Java／Nodeアプリケーションの起動、ゼロコード注入、実際のバックエンド製品、EKS、IAM、自動スケーリングは実行していません。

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
- [Kubernetesネイティブsidecar](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/)
- [EKS Kubernetesのライフサイクル](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)
- [OpenTracingのCNCFにおける節目](https://www.cncf.io/projects/opentracing/)
- [OpenCensus Goリポジトリ](https://github.com/census-instrumentation/opencensus-go)

## クイズ

[OpenTelemetryクイズ](../../quizzes/observability/tracing/03-opentelemetry-quiz.md)で知識を確認しましょう。
