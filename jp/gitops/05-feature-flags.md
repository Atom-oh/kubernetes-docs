# フィーチャーフラグと OpenFeature

> **レビュー基準**: flagd 0.16.3、OpenFeature Operator 0.9.4、Flagger 1.45.0。SDK のバージョンは各例で固定しています。
> **最終更新日**: 2026年12月19日

フィーチャーフラグを使うと、コードのデプロイと実行時の機能公開を切り離せます。このガイドでは、OpenFeature、flagd、Kubernetes Operator の設定、SDK の統合、GitOps ワークフローについて説明します。変更の反映は同期やコンシューマーの状態に依存するため、瞬時のロールバックが保証されるわけではありません。

検証範囲: 4つの SDK の例は、ローカルファイルモードでコンパイル／実行しました。ネイティブの flagd HTTP 評価と Prometheus メトリクスは、隔離されたテストネットワークで確認しました。Helm、Kustomize、スキーマ、スクリプトも確認しています。実際の EKS デプロイ、アプリケーションイメージ、すべての RPC/TLS 経路、本番環境の負荷を検証したものではありません。デプロイ URL、イメージ、ポリシーは実環境に合わせて調整してください。

---

## 目次

- [概要と学習目標](#overview-and-learning-objectives)
- [OpenFeature アーキテクチャ](#openfeature-architecture)
- [Kubernetes 上の flagd](#flagd-on-kubernetes)
- [OpenFeature Operator](#openfeature-operator)
- [アプリケーションへの統合](#application-integration)
- [カナリアリリースとフィーチャーフラグの組み合わせ](#canary-release-and-feature-flag-combination)
- [GitOps との統合](#gitops-integration)
- [オブザーバビリティ](#observability)
- [本番環境でのベストプラクティス](#production-best-practices)
- [参考資料](#references)

---

## 概要と学習目標

### 学習目標

このセクションを読み終えると、次のことができるようになります。

- プログレッシブデリバリーと継続的デプロイにおけるフィーチャーフラグの役割を説明する
- フィーチャーフラグのプラットフォームを比較し、環境に適したツールを選ぶ
- OpenFeature Operator を使って Kubernetes に flagd をデプロイする
- Go、Java、Python、Node.js アプリケーションに OpenFeature SDK を統合する
- フィーチャーフラグとカナリアリリースを組み合わせて、高度なロールアウト戦略を実現する
- GitOps ワークフローを通じて、フィーチャーフラグの設定をコードとして管理する
- Prometheus と Grafana でフラグ評価を監視する

### フィーチャーフラグとは

フィーチャーフラグ（フィーチャートグルまたはフィーチャースイッチとも呼ばれます）は、新しいコードをデプロイせずに、実行時に機能を有効または無効にできる仕組みです。基本的な考え方はシンプルです。コードパスをフラグ値の判定条件で囲み、その値を外部から制御します。

```
if featureEnabled("new-checkout"):
    renderNewCheckout()
else:
    renderLegacyCheckout()
```

フィーチャーフラグは、ソフトウェアデリバリーにおいて、次のような異なる目的に使われます。

| カテゴリ | 目的 | 期間 | 例 |
|----------|------|------|----|
| **リリースフラグ** | デプロイとリリースを切り離す | 数日から数週間 | 開発中の未完成機能をフラグの背後に隠す |
| **実験フラグ** | A/B テストとデータに基づく意思決定 | 数週間から数か月 | 料金ページのバリアント B をユーザーの10%に表示する |
| **運用フラグ** | 運用制御とサーキットブレーカー | 恒久的 | 重要度の低い下流依存先を停止するキルスイッチ |
| **権限フラグ** | 利用資格とアクセス制御 | 恒久的 | 有料顧客だけにプレミアム機能を有効にする |

機能の公開制御は、認証や認可の代わりにはなりません。無効化したコードもイメージ内に含まれている場合があります。フラグはシークレットストアでも、アクセス制御の境界でもありません。

### プログレッシブデリバリーにおけるフィーチャーフラグ

プログレッシブデリバリーは、どのユーザーに、いつ新機能を見せるかをきめ細かく制御することで、継続的デリバリーを拡張します。フィーチャーフラグは、このモデルを構成する重要な要素です。

![ワークロードのロールアウトと実行時の機能公開は、別々に制御されます。](../.gitbook/assets/en-gitops-05-feature-flags-0.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-0.html)

コードは引き続き、ローリングアップデートなどのワークロードデプロイ戦略に従います。フィーチャーフラグは、アプリケーションでどの動作を選択するかを別途制御します。これは、リクエストがどのバージョンの Pod に到達するかを制御するトラフィック分割方式（カナリアデプロイなど）とは根本的に異なります。この2つの手法は相互補完的であり、[カナリアリリースとフィーチャーフラグの組み合わせ](#canary-release-and-feature-flag-combination)のセクションで説明します。

### フィーチャーフラグツールの比較

管理機能、実行時評価、言語ごとのプロバイダーサポートをあわせて評価してください。プロバイダーが利用できるからといって、言語間でフック、イベント、ターゲティングのセマンティクスが同一とは限りません。料金や契約に関する機能は、各ベンダーの最新ドキュメントを確認してください。この比較では、統合と運用上の責任範囲に焦点を当てています。

| ツール | 役割 | 統合と運用上の確認事項 |
|------|------|-------------------------|
| flagd | 自己管理型の評価とルール同期 | ソース、RPC／プロセス内モード、Operator、可用性、オブザーバビリティを設定する |
| [LaunchDarkly](https://launchdarkly.com/docs/sdk/openfeature) | マネージド型フィーチャーフラグサービス | 各言語のプロバイダー、コンテキスト／イベントのマッピング、基盤 SDK の機能を確認する |
| [Flagsmith](https://docs.flagsmith.com/integrating-with-flagsmith/openfeature) | マネージド型またはセルフホスト型フラグプラットフォーム | サーバー／Web プロバイダーの違いと言語の対応範囲を確認する |
| [Harness FME](https://github.com/harness/developer-hub/tree/main/docs/feature-management-experimentation) | フィーチャー管理と実験 | 既存の Split 構成からの移行、プロバイダー、実験データの統合を確認する |
| [Unleash](https://github.com/Unleash/unleash-openfeature-node-provider) | Unleash SDK を基盤とするプロバイダーエコシステム | コンテキスト変換、スティッキネス、オプション機能を確認する。Node プロバイダーは tracking API を実装していない |

このガイドでは、flagd の経路を直接検証しています。商用アカウントへの接続や、すべてのプロバイダー間での機能の同等性はテストしていません。

### OpenFeature 標準

OpenFeature は、フィーチャーフラグ評価のためのベンダー中立でコミュニティ主導の API を提供する、CNCF のインキュベーティングプロジェクトです。あらゆるバックエンドプロバイダーで使える標準インターフェースを定義し、ベンダーロックインの問題を解決します。

OpenFeature の主な利点:

- **ベンダー中立の API**: プロバイダー設定とルールの移行時に、評価呼び出しの変更を減らせる
- **一貫した評価モデル**: Boolean、文字列、数値、オブジェクトのフラグ型に、統一された評価 API を提供する
- **フック**: ロギング、メトリクス、検証、トレースのためのライフサイクルフック
- **評価コンテキスト**: 構造化コンテキスト（ユーザー属性、環境情報）をすべての評価に渡す
- **マルチ言語対応**: Go、Java、Python、Node.js、.NET、PHP などの公式 SDK

---

## OpenFeature アーキテクチャ

### SDK の構造

OpenFeature SDK は、評価 API とフラグ管理バックエンドを分離する階層型アーキテクチャに従います。

![RPC 評価はアプリケーション、SDK、プロバイダー、バックエンドを接続します。キーとルールは別途移行が必要です。](../.gitbook/assets/en-gitops-05-feature-flags-1.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-1.html)

### コアコンポーネント

**評価 API**: アプリケーションコードが利用する主要インターフェースです。型付き評価メソッド（`getBooleanValue`、`getStringValue`、`getNumberValue`、`getObjectValue`）と、評価のスコープを設定する `Client` 抽象化を提供します。

**プロバイダー**: OpenFeature SDK を特定のフラグ管理バックエンドに接続する、具体的な実装です（プロバイダー）。一度に有効になるプロバイダーは1つだけ（ドメインごと）であり、SDK はすべてのフラグ解決をそのプロバイダーに委譲します。

**評価コンテキスト**: フラグ評価にコンテキストを提供する、キーと値の属性セットです。よく使われる属性には、`targetingKey`（ユーザー ID）、`email`、`region`、`environment`、カスタムプロパティがあります。コンテキストは評価パイプライン全体を通じて渡されます。

**フック**: フックは、次の4つの段階でフラグ評価のライフサイクルに介入します。

| 段階 | タイミング | 主な用途 |
|------|------------|----------|
| `before` | 評価前 | コンテキストの拡張、入力の検証 |
| `after` | 評価成功後 | メトリクスの記録、判断のログ出力 |
| `error` | 評価失敗時 | エラー報告、フォールバックロジック |
| `finally` | 常に実行（try/finally と同様） | クリーンアップ、スパンの完了 |

### プロバイダーモデル

プロバイダー抽象化によって、バックエンドとの結合を減らせます。以下は概念図のインターフェースであり、特定の言語での実装契約ではありません。初期化、イベント、コンテキスト変更のサポートは SDK によって異なります。

```
Provider Interface:
  - resolveBooleanValue(flagKey, defaultValue, context) -> ResolutionDetails
  - resolveStringValue(flagKey, defaultValue, context) -> ResolutionDetails
  - resolveNumberValue(flagKey, defaultValue, context) -> ResolutionDetails
  - resolveObjectValue(flagKey, defaultValue, context) -> ResolutionDetails
  - initialize(context) -> void
  - shutdown() -> void
```

サポートされている場合、プロバイダーを切り替えても評価 API は維持されますが、フラグキー、バリアント、ターゲティング、認証情報、コンテキストのセマンティクス、運用動作については、引き続き移行とテストが必要です。各プロバイダーのコンストラクターを確認し、クライアントを再利用する前に準備完了を待ってください。以下の[Go SDK](#go-sdk)の完全な例を参照してください。この図はプロバイダー選択の一例であり、flagd を開発環境に限定するルールではありません。

![プロバイダーの選択と初期化の例。登録だけでは設定や運用動作は移行されません。](../.gitbook/assets/en-gitops-05-feature-flags-2.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-2.html)

### 評価フロー

成功経路では、Before、プロバイダーによる解決、After、Finally の順に実行されます。Before、プロバイダーによる解決、After でエラーが発生すると、最終処理の前に Error 経路に進みます。現在の Go インターフェースでは、Finally に評価の詳細が渡されます。

![Before、プロバイダー、After、Error、Finally フックを通る成功経路とエラー経路。](../.gitbook/assets/en-gitops-05-feature-flags-11.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-11.html)

---

## Kubernetes 上の flagd

### flagd とは

flagd は、軽量なオープンソースのフィーチャーフラグデーモンであり、OpenFeature に準拠したフラグ評価エンジンのリファレンス実装です。クラウドネイティブ環境向けに設計されており、Kubernetes 上でネイティブに動作します。

主な特徴:

- **軽量**: Go のサービスであり、CPU とメモリの必要量はフラグ数、ソース、トラフィック、有効化されたテレメトリによって変わる
- **Kubernetes ネイティブ**: FeatureFlag CRD、ConfigMap、またはファイルからフラグ設定を読み込む
- **gRPC と HTTP**: 評価サービスはポート 8013 を使用します。独立した OFREP HTTP エンドポイントは 8016 を使用します。管理／メトリクスは 8014、定義の同期はデフォルトで 8015 を使用します
- **リアルタイム同期**: 設定されたソースから定義を同期する。更新は非同期であり、コンシューマーの最新性を確認する必要がある
- **割合ベースの評価**: 一貫性のあるハッシュを使った割合ベースのロールアウトを標準でサポートする
- **ターゲティングルール**: 複雑なオーディエンスのセグメント化に対応する JSON Logic ベースのターゲティング

### flagd のアーキテクチャ

![ソースの同期はアプリケーションからの RPC 呼び出しとは別の処理です。サイドカー構成と共有 flagd 構成を示します。](../.gitbook/assets/en-gitops-05-feature-flags-3.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-3.html)

### Helm によるインストール

公式リポジトリでは `open-feature-operator` Chart が公開されています。別個の `openfeature/flagd` Chart が存在すると想定しないでください。Operator のインストール後、Pod へのインジェクションまたは `Flagd` リソースを設定して評価サービスを作成します。まず、Webhook 証明書用に [cert-manager](../security/10-cert-manager.md) を準備してください。

`openfeature-values.yaml` を保存します。Operator `v0.9.4` のデフォルトは flagd `v0.16.2` です。この例では、サイドカーと共有 Deployment のイメージを両方 `v0.16.3` に固定します。リソース値はラボでの出発点であり、本番環境での測定に基づくサイジングではありません。

```yaml
sidecarConfiguration:
  image:
    repository: ghcr.io/open-feature/flagd
    tag: v0.16.3
  resources:
    requests:
      cpu: 50m
      memory: 64Mi
    limits:
      cpu: 200m
      memory: 256Mi
flagdConfiguration:
  image:
    repository: ghcr.io/open-feature/flagd
    tag: v0.16.3
```

```bash
helm repo add openfeature https://open-feature.github.io/open-feature-operator/
helm repo update
helm upgrade --install open-feature-operator openfeature/open-feature-operator \
  --version v0.9.4 \
  --namespace open-feature-operator-system --create-namespace \
  -f openfeature-values.yaml --wait --timeout 5m
```

`sidecarConfiguration` と `flagdConfiguration` は、それぞれ異なる配置を設定します。以前の `sidecarConfig`、`flagdProxyConfig`、`controllerManager.manager.env` を使った例は、この Chart の設定パスに対応していません。Webhook のデフォルトは `failurePolicy: Ignore` であるため、Webhook が利用できない場合、Pod にサイドカーが追加されないことがあります。`Fail` を選ぶ前に、影響を受けるワークロードの範囲と障害の影響を評価し、アプリケーションのプロバイダー初期化とフォールバックの動作を定義してください。

### FeatureFlag CRD

OpenFeature Operator では、フィーチャーフラグを Kubernetes リソースとして宣言できる `FeatureFlag` Custom Resource Definition が導入されます。これは、Kubernetes ネイティブな方法でフラグ設定を管理するための主要な仕組みです。

以下は、主要なフラグ型とターゲティングルールをすべて示す、完全な `FeatureFlag` CR の例です。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: flag-demo
---
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: product-flags
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      new-checkout:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'off'
        targeting:
          if:
          - ==:
            - var: tier
            - internal
          - 'on'
          - fractional:
            - - 'on'
              - 10
            - - 'off'
              - 90
      banner-color:
        state: ENABLED
        variants:
          blue: '#0055ff'
          green: '#008855'
        defaultVariant: blue
        targeting:
          if:
          - ==:
            - var: tier
            - enterprise
          - green
          - blue
      rate-limit:
        state: ENABLED
        variants:
          standard: 100
          premium: 500
        defaultVariant: standard
        targeting:
          if:
          - in:
            - var: tier
            - - premium
              - enterprise
          - premium
          - standard
      feature-config:
        state: ENABLED
        variants:
          default:
            maxUploadBytes: 10485760
            enableOCR: false
          enhanced:
            maxUploadBytes: 52428800
            enableOCR: true
        defaultVariant: default
        targeting:
          if:
          - and:
            - ==:
              - var: environment
              - production
            - in:
              - var: tier
              - - premium
                - enterprise
          - enhanced
          - default
```

### サイドカーインジェクションと単独 Deployment の比較

flagd は Kubernetes 上で2つのモードで実行できます。選択は、レイテンシ要件、運用モデル、リソース予算によって決まります。

**サイドカーモード**（OpenFeature Operator によってインジェクション）:

![アプリケーションは flagd サイドカーを呼び出し、サイドカーは投影された ConfigMap のファイルソースを読み込みます。](../.gitbook/assets/en-gitops-05-feature-flags-4.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-4.html)

**単独モード**（集中管理型 Deployment）:

![アプリケーションは共有 Service を使い、Operator が管理する Flagd Deployment は投影されたファイルを読み込みます。](../.gitbook/assets/en-gitops-05-feature-flags-5.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-5.html)

| 項目 | サイドカー | 単独 |
|------|------------|------|
| **RPC 経路** | localhost への呼び出し | 共有 Service への呼び出し。実際のレイテンシを測定する |
| **リソース使用量** | Pod ごとに flagd が1つ | 複数の Pod で共有 |
| **障害範囲** | ローカルデーモンの障害は Pod ごと。共有設定は多数の Pod に影響する場合がある | 共有サービスの障害は複数のコンシューマーに影響する場合がある |
| **スケーリング** | アプリケーション Pod に合わせてスケール | 独立してスケール |
| **設定** | Operator による Pod admission とソース参照 | Operator 管理の Flagd CR、または別途管理する Deployment |
| **トレードオフ** | Pod ごとの実行時・運用オーバーヘッド | 共有キャパシティと Service への依存 |

この共有 `Flagd` を適用する前に、以下で説明する FeatureFlag と FeatureFlagSource を作成してください。Operator が Deployment と ClusterIP Service を管理します。ファイルソースでは、flagd Pod に API トークンをマウントする必要はありません。Service は `flagd.flag-demo.svc.cluster.local` で、RPC はポート 8013 を使用します。

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: flagd-demo
  namespace: flag-demo
automountServiceAccountToken: false
---
apiVersion: core.openfeature.dev/v1beta1
kind: Flagd
metadata:
  name: flagd
  namespace: flag-demo
spec:
  replicas: 2
  serviceType: ClusterIP
  serviceAccountName: flagd-demo
  featureFlagSource: product-flags-source
```

---

## OpenFeature Operator

OpenFeature Operator は、flagd インスタンスのライフサイクルを管理し、フィーチャーフラグ設定を同期する Kubernetes Operator です。本番環境の Kubernetes で flagd を実行する際に推奨される方法です。

### インストール

[Helm によるインストール](#helm-installation)に記載されている、バージョンを固定した Operator のインストールとイメージの上書き設定を使ってください。Operator をインストールしても、すべてのアプリケーション用に共有 flagd Service が自動でデプロイされるわけではありません。

### Operator が導入する CRD

Operator では、フィーチャーフラグを管理するために複数の CRD が導入されます。

| CRD | 目的 |
|-----|------|
| `FeatureFlag` | フィーチャーフラグ定義をインラインで宣言する（フラグキー、バリアント、ターゲティングルール） |
| `FeatureFlagSource` | ワークロード用のフラグ設定ソース（CRD、ファイル、HTTP）を指定する |

### FeatureFlagSource CRD

`FeatureFlagSource` は、インジェクションされた、または共有された flagd インスタンスのソースと設定を指定します。この基準構成では、`file` ソースで `flag-demo/product-flags` を参照します。Operator が ConfigMap ボリュームを提供するため、flagd コンテナが Kubernetes を直接監視する必要はありません。最初にその FeatureFlag を作成してください。

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlagSource
metadata:
  name: product-flags-source
  namespace: flag-demo
spec:
  sources:
  - source: flag-demo/product-flags
    provider: file
  port: 8013
  managementPort: 8014
  evaluator: json
  logFormat: json
  probesEnabled: true
```

| ソース | `source` の形式 | 前提条件 |
|--------|-----------------|----------|
| `file` | `namespace/FeatureFlag-name` | Operator が提供する ConfigMap ボリューム |
| `kubernetes` | `namespace/FeatureFlag-name` | flagd 用の Kubernetes API 権限と認証情報 |
| `flagd-proxy` | Operator のドキュメントに記載されたプロキシソース設定 | プロキシサービスとアクセス境界 |
| `http` | 実在する HTTPS JSON エンドポイント | 接続性、認証、サーバーの信頼性 |
| `grpc` | 実在する `host:port` | 同期サーバー、TLS、必要な認証 |

設定したすべてのソースが実際に存在する必要があります。これらは FeatureFlagSource の値であり、flagd CLI の自動検出 URI ではありません。CLI は Kubernetes の自動検出に `core.openfeature.dev/flag-demo/product-flags` を受け付けます。認証トークンを CR にコミットしないでください。`evaluator: json` は評価エンジンを選択する設定であり、キャッシュやすべてのフラグ評価のログを有効にするものではありません。

別の FeatureFlag CR を追加する場合は、それを FeatureFlagSource で参照するか、その定義を既存の `product-flags` マップに統合してください。CR を作成しただけでは、すべての flagd インスタンスや SDK がその CR を使うようにはなりません。

### Pod への自動インジェクション

Deployment の Pod テンプレートに両方のアノテーションを設定してください。Namespace ラベルだけではインジェクションは有効になりません。以下の統合テンプレートでは、SDK を使い、ポート 8080 で HTTP を提供する実際のアプリケーションイメージが必要です。ファイルソースでは、サイドカーに Kubernetes API トークンは不要です。

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-service
  namespace: flag-demo
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: flag-demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
      annotations:
        # This annotation triggers flagd sidecar injection
        openfeature.dev/enabled: "true"
        # Reference the FeatureFlagSource to use
        openfeature.dev/featureflagsource: "product-flags-source"
    spec:
      serviceAccountName: order-service
      automountServiceAccountToken: false
      containers:
        - name: order-service
          image: YOUR_REGISTRY/order-service:YOUR_VERSION
          ports:
            - containerPort: 8080
              name: http
          env:
            # The flagd provider connects to localhost because the sidecar
            # runs in the same pod
            - name: FLAGD_HOST
              value: "localhost"
            - name: FLAGD_PORT
              value: "8013"
```

admission 後の Pod を調べて、インジェクションが成功したことと、イメージ、引数、ボリュームが意図した FeatureFlagSource に一致していることを確認してください。Webhook の障害ポリシーが Ignore の場合、Pod が起動しているだけではインジェクションの成功を証明できません。

### ConfigMap と CRD の同期

ここで使うファイルソースでは、Operator が ConfigMap ボリュームを通じて FeatureFlag 定義を提供します。Kubernetes 直接参照ソースとプロキシソースは別の経路をたどります。次の図はファイルソースの経路を示しています。

![ファイルソースの ConfigMap 管理と Pod admission の経路。Namespace ラベルだけではインジェクションは有効になりません。](../.gitbook/assets/en-gitops-05-feature-flags-6.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-6.html)

ファイルソースの定義変更は Pod を再起動せずに反映できますが、ConfigMap の投影とファイルの読み込みは非同期です。イメージまたはソース設定を変更する場合は、デプロイ済み Pod の設定を確認し、必要なロールアウトも別途実施してください。初期 Ready 状態であっても、すべてのコンシューマーが最新の定義を取得した証拠にはなりません。

---

## アプリケーションへの統合

### Go SDK

この例では Go 1.25 以降、OpenFeature Go SDK `v1.18.0`、flagd Provider `v0.6.0` を使用します。`NewProvider` はプロバイダーとエラーの両方を返します。`WithFileResolver` と `WithOfflineFilePath` を使ってローカルファイル解決を選択してください。`WithResolverType` や `flagd.GRPC` を使う以前の例は、このプロバイダー API に対応していません。

`spec.flagSpec` 内の JSON オブジェクトを `flags.json` として保存します。Kubernetes リソース全体を保存しないでください。以下で読み込む4つのフラグキーが含まれている必要があります。既存リソースを書き出す場合は、実際の Namespace を指定してください。

```bash
kubectl get featureflag product-flags -n flag-demo -o json | jq '.spec.flagSpec' > flags.json
mkdir go-flag-demo
cp flags.json go-flag-demo/
cd go-flag-demo
go mod init example.com/go-flag-demo
go get github.com/open-feature/go-sdk@v1.18.0
go get github.com/open-feature/go-sdk-contrib/providers/flagd@v0.6.0
# Save the code below as main.go, then run it.
go run . flags.json
```

ファイルモードはローカル検証用の経路であり、Kubernetes や flagd サーバーには接続しません。本番環境では、`tier` などの属性を認証済みのサーバー状態から取得してください。信頼できないリクエストヘッダーによって利用資格や認可を決定しないでください。

```go
package main

import (
    "context"
    "encoding/json"
    "errors"
    "log"
    "os"
    "time"

    "github.com/open-feature/go-sdk/openfeature"
    flagd "github.com/open-feature/go-sdk-contrib/providers/flagd/pkg"
)

func run(flagFile string) error {
    provider, err := flagd.NewProvider(
        flagd.WithFileResolver(),
        flagd.WithOfflineFilePath(flagFile),
    )
    if err != nil {
        return err
    }
    if err := openfeature.SetProviderAndWait(provider); err != nil {
        return err
    }
    defer openfeature.Shutdown()

    client := openfeature.NewClient("docs-demo")
    ctx, cancel := context.WithTimeout(context.Background(), time.Second)
    defer cancel()
    evaluation := openfeature.NewEvaluationContext("synthetic-user", map[string]interface{}{
        "tier": "internal",
        "region": "ap-northeast-2",
        "environment": "development",
    })

    enabled, errBool := client.BooleanValue(ctx, "new-checkout", false, evaluation)
    color, errString := client.StringValue(ctx, "banner-color", "#000000", evaluation)
    limit, errInteger := client.IntValue(ctx, "rate-limit", 10, evaluation)
    config, errObject := client.ObjectValue(ctx, "feature-config", map[string]interface{}{}, evaluation)
    if err := errors.Join(errBool, errString, errInteger, errObject); err != nil {
        return err
    }
    return json.NewEncoder(os.Stdout).Encode(map[string]interface{}{
        "enabled": enabled,
        "color": color,
        "limit": limit,
        "config": config,
    })
}

func main() {
    if len(os.Args) != 2 {
        log.Fatal("usage: go run . flags.json")
    }
    if err := run(os.Args[1]); err != nil {
        log.Fatal(err)
    }
}
```

サイドカーの flagd で RPC を使うには、コンストラクターだけを次のように置き換えてください。プロバイダーの準備完了確認、評価エラー処理、終了処理は維持します。共有 `Flagd` Deployment の場合は、ループバックではなく Service の DNS 名を使い、その Deployment のネットワークと TLS 設定に合わせてください。

```go
provider, err := flagd.NewProvider(
    flagd.WithHost("127.0.0.1"),
    flagd.WithPort(8013),
)
```

### Java SDK

この例では JDK 21、Maven 3.9、OpenFeature Java SDK `1.22.1`、flagd Provider `0.14.1` を使います。リゾルバーは `FlagdOptions.ResolverType` ではなく、`Config.Resolver` で選択してください。`MutableContext.add` には、文字列、整数、Boolean、その他のサポートされるコンテキスト値用のオーバーロードがあります。

新しいプロジェクトにこの `pom.xml` を保存します。

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.docs</groupId><artifactId>flag-demo</artifactId><version>1.0.0</version>
  <properties><maven.compiler.release>21</maven.compiler.release><project.build.sourceEncoding>UTF-8</project.build.sourceEncoding></properties>
  <dependencies>
    <dependency><groupId>dev.openfeature</groupId><artifactId>sdk</artifactId><version>1.22.1</version></dependency>
    <dependency><groupId>dev.openfeature.contrib.providers</groupId><artifactId>flagd</artifactId><version>0.14.1</version></dependency>
  </dependencies>
  <build><plugins><plugin><groupId>org.apache.maven.plugins</groupId><artifactId>maven-compiler-plugin</artifactId><version>3.14.1</version></plugin></plugins></build>
</project>
```

次のコードを `src/main/java/FlagDemo.java` として保存し、同じ `flags.json` をプロジェクトのルートに置きます。ファイルモードでは、サーバーに接続せずにフラグを評価します。

```java
import dev.openfeature.contrib.providers.flagd.Config;
import dev.openfeature.contrib.providers.flagd.FlagdOptions;
import dev.openfeature.contrib.providers.flagd.FlagdProvider;
import dev.openfeature.sdk.Client;
import dev.openfeature.sdk.FlagEvaluationDetails;
import dev.openfeature.sdk.MutableContext;
import dev.openfeature.sdk.MutableStructure;
import dev.openfeature.sdk.OpenFeatureAPI;
import dev.openfeature.sdk.Value;
import java.nio.file.Path;
import java.util.List;

public class FlagDemo {
    public static void main(String[] args) {
        if (args.length != 1) throw new IllegalArgumentException("usage: FlagDemo flags.json");
        OpenFeatureAPI api = OpenFeatureAPI.getInstance();
        FlagdOptions options = FlagdOptions.builder()
                .resolverType(Config.Resolver.FILE)
                .offlineFlagSourcePath(Path.of(args[0]).toAbsolutePath().toString())
                .build();
        try {
            api.setProviderAndWait(new FlagdProvider(options));
            Client client = api.getClient("docs-demo");
            MutableContext context = new MutableContext("synthetic-user");
            context.add("tier", "internal");
            FlagEvaluationDetails<Boolean> enabled = client.getBooleanDetails("new-checkout", false, context);
            FlagEvaluationDetails<String> color = client.getStringDetails("banner-color", "#000000", context);
            FlagEvaluationDetails<Integer> limit = client.getIntegerDetails("rate-limit", 10, context);
            Value fallback = new Value(new MutableStructure().add("maxUploadBytes", 0).add("enableOCR", false));
            FlagEvaluationDetails<Value> config = client.getObjectDetails("feature-config", fallback, context);
            for (FlagEvaluationDetails<?> result : List.of(enabled, color, limit, config)) {
                if (result.getErrorCode() != null) throw new IllegalStateException(result.getErrorCode().toString());
            }
            System.out.printf("enabled=%s color=%s limit=%d config=%s%n", enabled.getValue(), color.getValue(), limit.getValue(), config.getValue().asStructure().asObjectMap());
        } finally {
            api.shutdown();
        }
    }
}
```

```bash
mvn compile org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath \
  -Dmdep.outputFile=classpath.txt
java -cp "target/classes:$(cat classpath.txt)" FlagDemo flags.json
```

RPC を使うには、`Config.Resolver.RPC` を選び、`host`、`port`、`deadline` を設定して、`offlineFlagSourcePath` を削除します。準備完了したサーバーに対して `setProviderAndWait` を使い、アプリケーション終了時に `shutdown` を呼び出してください。この単独の例ではロギング実装を追加していないため、SLF4J から NOP ロガーに関する警告が出る場合があります。実際のサービスでは、アプリケーションで既に使っている SLF4J ロギング設定を使用してください。

### Python SDK

この完全なローカルファイルの例では、Python 3.10 以降、`openfeature-sdk==0.10.0`、`openfeature-provider-flagd==0.5.2` を使います。同じ `flags.json` を再利用してください。公開コンストラクターパラメーターは `resolver_type` で、`ResolverType.FILE` などの列挙値を指定します。`ResolverType.GRPC` や単なる `"rpc"` 文字列は、この設定 API に対応していません。

```bash
python -m venv python-flag-demo/.venv
python-flag-demo/.venv/bin/python -m pip install \
  openfeature-sdk==0.10.0 openfeature-provider-flagd==0.5.2
# Save the code below as python-flag-demo/main.py.
python-flag-demo/.venv/bin/python python-flag-demo/main.py flags.json
```

```python
import json
import sys
from pathlib import Path

from openfeature import api
from openfeature.contrib.provider.flagd import FlagdProvider
from openfeature.contrib.provider.flagd.config import ResolverType
from openfeature.evaluation_context import EvaluationContext

if len(sys.argv) != 2:
    raise SystemExit("usage: python main.py flags.json")

provider = FlagdProvider(
    resolver_type=ResolverType.FILE,
    offline_flag_source_path=str(Path(sys.argv[1]).resolve()),
)
try:
    api.set_provider_and_wait(provider)
    client = api.get_client("docs-demo")
    context = EvaluationContext(targeting_key="synthetic-user", attributes={"tier": "internal"})
    results = {
        "enabled": client.get_boolean_details("new-checkout", False, context),
        "color": client.get_string_details("banner-color", "#000000", context),
        "limit": client.get_integer_details("rate-limit", 10, context),
        "config": client.get_object_details("feature-config", {"maxUploadBytes": 0, "enableOCR": False}, context),
    }
    for name, result in results.items():
        if result.error_code is not None:
            raise RuntimeError(f"{name}: {result.error_code}")
    print(json.dumps({name: result.value for name, result in results.items()}))
finally:
    api.shutdown()
```

RPC では、代わりに `FlagdProvider(host="127.0.0.1", port=8013,
resolver_type=ResolverType.RPC, deadline_ms=500)` を使います。オフラインファイルのオプションを削除し、準備完了した flagd サーバーに対して初期化してください。`set_provider_and_wait` と `shutdown` は維持します。フォールバックと評価成功を区別する必要がある場合は、上記のように詳細結果の `error_code` を確認してください。

### Node.js SDK

この TypeScript の例では、Node.js 22、`@openfeature/server-sdk@1.23.0`、`@openfeature/flagd-provider@0.16.1` を使います。`resolverType` が受け付ける値は `rpc` または `in-process` であり、`grpc` ではありません。この SDK では、in-process リゾルバーに `offlineFlagSourcePath` を追加すると、ネットワーク同期の代わりにローカルファイルが使われます。

```bash
mkdir node-flag-demo
cp flags.json node-flag-demo/
cd node-flag-demo
npm init -y
npm pkg set type=module
npm install @openfeature/server-sdk@1.23.0 @openfeature/flagd-provider@0.16.1
npm install --save-dev typescript@5.9.3 @types/node@22.19.0
# Save the code below as main.ts.
npx tsc main.ts --target ES2022 --module NodeNext --moduleResolution NodeNext \
  --strict --skipLibCheck --outDir dist
node dist/main.js flags.json
```

```typescript
import { OpenFeature, type EvaluationContext } from '@openfeature/server-sdk';
import { FlagdProvider } from '@openfeature/flagd-provider';

const flagFile = process.argv[2];
if (!flagFile) throw new Error('usage: node dist/main.js flags.json');
const provider = new FlagdProvider({
  resolverType: 'in-process',
  offlineFlagSourcePath: flagFile,
});
try {
  await OpenFeature.setProviderAndWait(provider);
  const client = OpenFeature.getClient('docs-demo');
  const context: EvaluationContext = {targetingKey: 'synthetic-user', tier: 'internal'};
  const results = {
    enabled: await client.getBooleanDetails('new-checkout', false, context),
    color: await client.getStringDetails('banner-color', '#000000', context),
    limit: await client.getNumberDetails('rate-limit', 10, context),
    config: await client.getObjectDetails('feature-config', {maxUploadBytes: 0, enableOCR: false}, context),
  };
  for (const [name, result] of Object.entries(results)) {
    if (result.errorCode) throw new Error(`${name}: ${result.errorCode}`);
  }
  console.log(JSON.stringify(Object.fromEntries(Object.entries(results).map(([name, result]) => [name, result.value]))));
} finally {
  await OpenFeature.clearProviders();
}
```

RPC を使うには、`resolverType: 'rpc'` とサーバーの `host`、`port: 8013` を設定し、`offlineFlagSourcePath` を削除します。リクエストの受付を始める前に `setProviderAndWait` を待機し、アプリケーション終了時には `clearProviders` を待機してください。リクエストごとにプロバイダーを生成しないでください。このローカルファイルテストでは、実際の RPC 接続は検証されません。

### ターゲティングルールの詳細

`targeting` は最終的に、`variants` に含まれる**バリアント名**を返す必要があります。`fractional` が返すのはバリアント名であり、ユーザーリストではありません。その結果にユーザーキーが `in` かどうかを判定しないでください。基準構成のように、内部ユーザーのルールとロールアウトを組み合わせます。つまり、`if: [内部条件, on, fractional ルール]` とします。

この追加の CR はソース内で参照するか、定義を基準の `flags` マップに統合してください。信頼できる属性を使い、`app_version` を SemVer として正規化してください。

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: targeting-examples
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      premium-feature:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'off'
        targeting:
          if:
          - and:
            - ==:
              - var: tier
              - enterprise
            - '>=':
              - var: account_age_days
              - 30
          - 'on'
          - 'off'
      new-search-algo:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'off'
        targeting:
          fractional:
          - - 'on'
            - 20
          - - 'off'
            - 80
      api-v2:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'off'
        targeting:
          if:
          - sem_ver:
            - var: app_version
            - '>='
            - 2.0.0
          - 'on'
          - 'off'
```

分数の整数ウェイトは相対値です。この例ではハッシュ空間を 20/80 に分けており、実際のユーザーやリクエストのちょうど20%になることを保証するものではありません。デフォルトのバケットキーは、フラグキーと `targetingKey` を組み合わせたものです。安定した空でないキーを使い、匿名の訪問者全員に同じキーを割り当てないでください。同じルールとキーで評価を繰り返せば割り当ては安定しますが、ウェイト、キー、評価器の実装が変わると割り当ても変わる可能性があります。

ターゲティングで結果が得られない場合に使われるフラグの `defaultVariant` は、SDK 呼び出し側のデフォルトとは異なります。テスト済みの Go flagd Provider では、`DISABLED` はエラーを返さずに呼び出し側のデフォルトを返し、reason として `DISABLED` を報告します。フラグを無効にしても、必ずしも false になるとは限りません。`ENABLED` のまま明示的な off バリアントを選択するキルスイッチを設計し、値、エラー、reason、コンシューマーへの反映を確認してください。

---

## カナリアリリースとフィーチャーフラグの組み合わせ

この手順では、正常で初期化済みの v1 primary を前提としています。初回の Canary 初期化と、後続のワークロードリビジョンの分析を区別してください。ターゲティングも含め、実際の評価で初期状態が OFF であることを確認してください。デフォルトが off であるだけでは不十分です。

フィーチャーフラグとカナリアリリースは、相互補完的な戦略です。カナリアリリースはインフラストラクチャレベルでトラフィックを制御し（リクエストをどの Pod バージョンが処理するか）、フィーチャーフラグはアプリケーションレベルで動作を制御します（どのコードパスを実行するか）。両者を組み合わせることで、リリースの安全性を最大限に高められます。

### アーキテクチャ: Flagger + フィーチャーフラグ

![ワークロードの昇格と復旧は、フィーチャーフラグの公開や復元の判断とは別です。](../.gitbook/assets/en-gitops-05-feature-flags-7.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-7.html)

これは [Flagger](./04-flagger.md) 1.45 向けの Istio 統合テンプレートです。コントローラーは `flag-demo` を監視している必要があり、Deployment、Istio、Prometheus メトリクスがすでに存在していなければなりません。アプリケーションイメージは実際に SDK と統合されている必要があります。`threshold: 5` は分析における累積失敗チェックの上限であり、成功が必須となる回数ではありません。これらの数値は説明用のポリシーであり、実際の SLO に合わせて調整してください。

アプリケーションから提供する信頼できる `release_id` を使うと、新しい動作の適用対象を限定できます。Pod のカナリアとしての役割と、アプリケーションのリリース ID を混同しないでください。ワークロードの昇格によって、フィーチャーフラグが自動的に100%に開放されるわけではありません。フラグの拡大と復元には、別途の承認、Git 変更、または実装済みの自動化が必要です。

### Flagger + フィーチャーフラグのワークフロー

次のワークフローでは、トラフィック管理に Flagger を使い、カナリア Pod 内でのきめ細かな制御にフィーチャーフラグを使います。

**フェーズ 1 -- フラグをオフにしてデプロイ**: 新機能をフラグの背後に置いたまま v2 をリリースします（デフォルト: off）。Flagger はトラフィックの少量を v2 に振り向け始めます。

**フェーズ 2 -- 限定したコホートを有効化**: `tier: internal` などの信頼できる属性と、対象のリリース ID を使います。拡大する前に、実際のコンシューマーリビジョンと公開範囲を確認してください。

**フェーズ 3 -- コホートの拡大**: 承認されたフラグウェイトを別途変更し、ワークロード分析とあわせてアプリケーションの結果を監視します。

**フェーズ 4 -- 昇格の判断を分離**: Flagger は分析後にワークロードを昇格できます。機能を100%に開放するには、独自の検証を伴う別の設定変更が必要です。

Flagger Canary リソースの例:

```yaml
apiVersion: flagger.app/v1beta1
kind: Canary
metadata:
  name: order-service
  namespace: flag-demo
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-service
  progressDeadlineSeconds: 600
  service:
    port: 8080
    targetPort: 8080
  analysis:
    interval: 1m
    threshold: 5
    maxWeight: 50
    stepWeight: 10
    metrics:
    - name: request-success-rate
      thresholdRange:
        min: 99
      interval: 1m
    - name: request-duration
      thresholdRange:
        max: 500
      interval: 1m
```

Webhook 統合には、実在する受信先、認証、再試行処理、リビジョン確認が必要です。成功した `rollback` フックはロールバックを要求するものであり、ロールバック後の通知ではありません。`post-rollout` は成功時にも失敗時にも実行される可能性があるため、結果を調べてください。メタデータの文字列はリテラルであり、Go テンプレート式ではありません。この例では外部のフラグコントローラーサービスをインストールしません。

### フィーチャーフラグによる A/B テスト

安定したターゲティングキーと変更されていないルールを使うと、バリアントの割り当ては安定します。この CR をソースに追加するか、既存のフラグマップに統合してください。34/33/33 のウェイトは、ユーザー数を正確に保証する割り当てではありません。

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: ab-test-checkout
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      checkout-variant:
        state: ENABLED
        variants:
          control: classic
          variant-a: streamlined
          variant-b: one-click
        defaultVariant: control
        targeting:
          fractional:
          - - control
            - 34
          - - variant-a
            - 33
          - - variant-b
            - 33
```

文字列評価の詳細を使って、値、バリアント、エラーを調べてください。選択された体験が実際に提供された時点で公開を記録してください。評価されたというだけでは、ユーザーに公開されたことやコンバージョンが発生したことの証明にはなりません。コンバージョンイベント、サンプル数、実験期間、結果のメトリクスは別途定義してください。バケット分けが安定していても、旧版／新版のアプリケーションや古いルールセット間で同じ体験になるとは限りません。

### ダークローンチパターン

ダークローンチでは、新機能を本番環境にデプロイしつつ、内部ユーザーまたはシャドーパイプラインだけに公開します。フィーチャーフラグを使えば、簡単に実現できます。

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: dark-launch-quote-v2
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      shadow-quote-v2:
        state: ENABLED
        variants:
          "on": true
          "off": false
        defaultVariant: "off"
        targeting:
          # Only enable for specific internal test accounts
          if:
            - in:
              - var: targetingKey
              - - "test-user-001"
                - "test-user-002"
                - "qa-bot-001"
            - "on"
            - "off"
```

シャドー実行によって、業務処理を2回実行してはなりません。特に、同じ注文に対して2つの決済処理サービスを呼び出してはいけません。読み取り専用の計算結果を比較するか、決済、業務レコードの書き込み、通知送信ができない隔離環境で、サニタイズ済みの入力を再生してください。呼び出し元には、引き続き既存の実装の結果を返します。

以下は統合コードの一部です。`calculateLegacyQuote`、`calculateCandidateQuote`、`compareQuotes` はアプリケーションの関数です。両方の計算関数は副作用がなく、コンテキストのキャンセルに対応している必要があります。この同期例では候補側のタイムアウト分だけリクエストが遅れる可能性があります。非同期実装では、上限のあるキューと独自のタイムアウトが必要です。

```go
func quoteOrder(ctx context.Context, order Order,
    evalCtx openfeature.EvaluationContext) (Quote, error) {
    original, err := calculateLegacyQuote(ctx, order)
    if err != nil {
        return original, err
    }

    shadowEnabled, flagErr := client.BooleanValue(
        ctx, "shadow-quote-v2", false, evalCtx,
    )
    if flagErr == nil && shadowEnabled {
        shadowCtx, cancel := context.WithTimeout(ctx, 50*time.Millisecond)
        defer cancel()
        candidate, err := calculateCandidateQuote(shadowCtx, order)
        if err == nil {
            compareQuotes(original, candidate)
        }
    }
    return original, nil
}
```

### メトリクスベースの自動ロールアウト

以下のテンプレートを使うには、[オブザーバビリティ](#observability)に記載されているアプリケーションの計装と PodMonitor が必要です。`app` ラベルは対象の Deployment を識別し、primary を除外する必要があります。Prometheus URL は実際の Service アドレスに置き換えてください。共有 flagd サーバーのメトリクスでは、特定のカナリアにおける評価失敗を確実に識別できません。

```yaml
apiVersion: flagger.app/v1beta1
kind: MetricTemplate
metadata:
  name: app-flag-errors
  namespace: flag-demo
spec:
  provider:
    type: prometheus
    address: http://prometheus.monitoring.svc:9090
  query: |-
    100 * (
      sum(rate(app_feature_flag_evaluations_total{namespace="{{ namespace }}",app="{{ target }}",flag_key="new-checkout",reason="ERROR"}[{{ interval }}]))
      or vector(0)
    ) / sum(rate(app_feature_flag_evaluations_total{namespace="{{ namespace }}",app="{{ target }}",flag_key="new-checkout"}[{{ interval }}]))
---
apiVersion: flagger.app/v1beta1
kind: MetricTemplate
metadata:
  name: app-flag-samples
  namespace: flag-demo
spec:
  provider:
    type: prometheus
    address: http://prometheus.monitoring.svc:9090
  query: sum(increase(app_feature_flag_evaluations_total{namespace="{{ namespace }}",app="{{
    target }}",flag_key="new-checkout"}[{{ interval }}]))
```

時系列データの存在を確認してから、これらの項目を Canary の既存の `spec.analysis.metrics` リストに追加します。ここで示すポリシー例は、1分間に少なくとも100回の SDK 評価があり、エラーが最大1%であることを条件とします。これは個別のユーザー数を数えるものでも、業務上の正しさを証明するものでもありません。DISABLED／デフォルトの結果は別途監視する必要があります。

```yaml
- name: app-flag-error-rate
  templateRef:
    name: app-flag-errors
  thresholdRange:
    max: 1
  interval: 1m
- name: app-flag-evaluation-count
  templateRef:
    name: app-flag-samples
  thresholdRange:
    min: 100
  interval: 1m
```

Flagger の分析が成功しても、許可されるのはワークロードの昇格だけです。フィーチャーフラグの変更は別の判断として扱います。観測値がない場合や NaN を成功とみなしてはなりません。

---

## GitOps との統合

### コードとしてのフィーチャーフラグ

ここまでで検証したリソースを使います。`product-flags.yaml` には Namespace と FeatureFlag、`feature-source.yaml` にはファイルモードの FeatureFlagSource、`flagd.yaml` には共有サービスの ServiceAccount と Flagd を含めます。先に Operator と cert-manager をインストールしてください。リポジトリ URL を置き換え、必要に応じてリポジトリ認証を設定してください。

```text
gitops-config/
├── base/feature-flags/
│   ├── kustomization.yaml
│   ├── product-flags.yaml
│   ├── feature-source.yaml
│   └── flagd.yaml
├── overlays/dev/feature-flags/kustomization.yaml
├── overlays/production/feature-flags/kustomization.yaml
├── validate-flags.py
└── .github/workflows/feature-flags.yml
```

`base/feature-flags/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
- product-flags.yaml
- feature-source.yaml
- flagd.yaml
```

### Kustomize による環境固有の上書き

これらは **Kustomization 内のパッチ**であり、直接適用する未完成の FeatureFlag ではありません。開発環境のすべてのユーザーを有効にするには、デフォルトバリアントを on にするだけでなく、既存のターゲティングルールも削除してください。デフォルトを変更しても、ターゲティングが優先される場合があります。他の3つのフラグはそのまま残ります。

`overlays/dev/feature-flags/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
- ../../../base/feature-flags
patches:
- target:
    group: core.openfeature.dev
    version: v1beta1
    kind: FeatureFlag
    name: product-flags
  patch: |
    - op: remove
      path: /spec/flagSpec/flags/new-checkout/targeting
    - op: replace
      path: /spec/flagSpec/flags/new-checkout/defaultVariant
      value: 'on'
```

`overlays/production/feature-flags/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
- ../../../base/feature-flags
patches:
- target:
    group: core.openfeature.dev
    version: v1beta1
    kind: FeatureFlag
    name: product-flags
  patch: |
    - op: replace
      path: /spec/flagSpec/flags/new-checkout/targeting
      value:
        if:
        - ==:
          - var: tier
          - internal
        - 'on'
        - fractional:
          - - 'on'
            - 5
          - - 'off'
            - 95
```

Kustomize 5.8.3 で両方の設定をレンダリングし、デプロイ前に出力全体を確認してください。

```bash
kustomize build overlays/dev/feature-flags
kustomize build overlays/production/feature-flags
```

### ArgoCD による FeatureFlag CR のデプロイ

既存の `platform` AppProject では、実際のリポジトリ、`flag-demo` の宛先、この構成で使う Namespace、ServiceAccount、OpenFeature リソースの種類が許可されている必要があります。同期が成功しても、Operator が作成した Deployment やすべての SDK が最新のフラグ定義を取得した証明にはなりません。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: feature-flags
  namespace: argocd
spec:
  project: platform
  source:
    repoURL: https://github.com/YOUR_ORG/gitops-config.git
    targetRevision: main
    path: overlays/production/feature-flags
  destination:
    server: https://kubernetes.default.svc
    namespace: flag-demo
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    retry:
      limit: 3
      backoff:
        duration: 5s
        factor: 2
        maxDuration: 1m
```

### Flux による FeatureFlag CR のデプロイ

ここでは Operator がすでにインストールされているため、`dependsOn` で存在しない Kustomization を参照しません。Flux で Operator も管理している場合は、実際の依存先名を使ってください。ヘルスチェックで確認できるのは、Operator が作成した `flagd` Deployment の初期 Ready 状態です。フラグが継続して最新であることを証明するものではありません。

```yaml
apiVersion: source.toolkit.fluxcd.io/v1
kind: GitRepository
metadata:
  name: feature-flags
  namespace: flux-system
spec:
  interval: 1m
  url: https://github.com/YOUR_ORG/gitops-config.git
  ref:
    branch: main
---
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: feature-flags-production
  namespace: flux-system
spec:
  interval: 5m
  sourceRef:
    kind: GitRepository
    name: feature-flags
  path: ./overlays/production/feature-flags
  prune: true
  timeout: 3m
  healthChecks:
  - apiVersion: apps/v1
    kind: Deployment
    name: flagd
    namespace: flag-demo
```

### PR ベースのフラグ変更ワークフロー

![PR、レンダリング／スキーマ／ポリシーのチェック、レビュー、reconciliation、コンシューマー確認の流れ。通知は別途設定します。](../.gitbook/assets/en-gitops-05-feature-flags-8.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-8.html)

次の `.github/workflows/feature-flags.yml` は、レンダリング済みの定義を検証します。ツールとスキーマのバージョンを固定し、チェックサムを検証します。クラスターへのアクセス、シークレット、PR コメントを書き込む権限は使いません。CODEOWNERS と必須レビューは、リポジトリ保護を通じて別途設定してください。

```yaml
name: Validate Feature Flags
'on':
  pull_request:
    paths:
    - base/feature-flags/**
    - overlays/**/feature-flags/**
    - validate-flags.py
    - .github/workflows/feature-flags.yml
permissions:
  contents: read
jobs:
  validate:
    runs-on: ubuntu-24.04
    steps:
    - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
    - uses: actions/setup-python@ece7cb06caefa5fff74198d8649806c4678c61a1
      with:
        python-version: '3.12'
    - name: Install pinned tools and schemas
      run: |
        curl -fsSL https://github.com/kubernetes-sigs/kustomize/releases/download/kustomize%2Fv5.8.3/kustomize_v5.8.3_linux_amd64.tar.gz -o kustomize.tgz
        echo 'cb9e31198d3f63b44848bd0afc4c8efc56e6cfef9c93a4a39a211940e6decd61  kustomize.tgz' | sha256sum --check
        tar -xzf kustomize.tgz kustomize
        mkdir -p .flag-schemas rendered
        curl -fsSL https://raw.githubusercontent.com/open-feature/flagd-schemas/58d732724359b272001ee6a5b8b7a96c549397e4/json/flags.json -o .flag-schemas/flags.json
        curl -fsSL https://raw.githubusercontent.com/open-feature/flagd-schemas/58d732724359b272001ee6a5b8b7a96c549397e4/json/targeting.json -o .flag-schemas/targeting.json
        echo 'a9b065cc3e140d10a5e139a3f2bbd2f24d4fe8a728ce824a5f2a1231ed60680b  .flag-schemas/flags.json' | sha256sum --check
        echo 'fb94d3d24f0edab22b28d1895ee045c698eed0ff8d4c151c791a92a07738a605  .flag-schemas/targeting.json' | sha256sum --check
        python -m pip install PyYAML==6.0.3 jsonschema==4.26.0
    - name: Validate rendered definitions
      run: |
        for environment in dev production; do
          ./kustomize build "overlays/${environment}/feature-flags" > "rendered/${environment}.yaml"
        done
        python validate-flags.py rendered .flag-schemas
```

この完全な `validate-flags.py` をリポジトリのルートに保存してください。重複した YAML キー、デフォルトバリアントの欠落、不正な定義、チェック対象リソースの空集合を検出します。kebab-case はこの例のチームポリシーであり、OpenFeature 全体の要件ではありません。このスクリプトは Kubernetes admission／CEL、参照チェック、業務上の意図のテストに代わるものではありません。代表的なコンテキストでの SDK 評価を追加し、デプロイ後にコンシューマーを確認してください。

```python
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

import jsonschema
import yaml
from referencing import Registry, Resource


class UniqueKeys(yaml.SafeLoader):
    pass


def unique_mapping(loader, node, deep=False):
    loader.flatten_mapping(node)
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise ValueError(f"duplicate YAML key: {key}")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueKeys.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)
rendered, schema_dir = map(Path, sys.argv[1:3])
registry, schemas = Registry(), {}
for name in ("flags.json", "targeting.json"):
    uri = f"https://flagd.dev/schema/v0/{name}"
    schema = json.loads((schema_dir / name).read_text())
    schema["$id"] = uri

    def normalize_refs(value):
        if isinstance(value, dict):
            for key, item in list(value.items()):
                if key == "$ref" and isinstance(item, str) and not item.startswith("#"):
                    value[key] = urljoin(uri, item)
                else:
                    normalize_refs(item)
        elif isinstance(value, list):
            for item in value:
                normalize_refs(item)

    normalize_refs(schema)
    schemas[name] = schema
    registry = registry.with_resource(uri, Resource.from_contents(schema))
validator = jsonschema.Draft7Validator(schemas["flags.json"], registry=registry)
checked = 0
for path in sorted(rendered.glob("*.yaml")):
    for resource in yaml.load_all(path.read_text(), Loader=UniqueKeys):
        if not isinstance(resource, dict) or resource.get("kind") != "FeatureFlag":
            continue
        definition = resource["spec"]["flagSpec"]
        validator.validate(definition)
        for key, flag in definition["flags"].items():
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key):
                raise ValueError(f"example naming policy failed: {key}")
            if flag["defaultVariant"] not in flag["variants"]:
                raise ValueError(f"default variant missing: {key}")
        checked += 1
if checked == 0:
    raise ValueError("no rendered FeatureFlag resources were checked")
print(f"validated {checked} rendered FeatureFlag resources")
```
---

## オブザーバビリティ

### フラグ評価メトリクス（Prometheus）

これらの名前は、flagd 0.16.3 のデフォルト Prometheus exporter（ポート 8014、`/metrics`）に合成リクエストを送って確認しました。OTLP の名前と Prometheus の名前を混同しないでください。

| メトリクス | 意味と制限 |
|--------|------------|
| `feature_flag_flagd_impression_total` | 成功したフラグ／バリアント評価。すべてのエラーの分母ではない |
| `feature_flag_flagd_result_reason_total` | エラーを含む評価 reason。エラーサンプルには `feature_flag_key` が含まれない場合がある |
| `http_server_request_duration_seconds` | HTTP 処理のヒストグラム。すべての SDK／転送方式におけるエンドツーエンドのレイテンシではない |

調査時に、存在しないフラグへのリクエストは HTTP 404 を返しましたが、HTTP 時間のステータスラベルには 200 が記録されました。このバージョンでは、フラグ評価の成否判定にそのラベルを使わないでください。成功したバリアント情報とエラー reason は、別々のカウンターに現れる場合があります。

共有 Flagd Service は `app: flagd` を使用し、ポート名 `metrics` の Service ポートを持ちます。Prometheus Operator がすでに存在し、そのリリースラベル／Namespace セレクターにこの ServiceMonitor が含まれている必要があります。

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: flagd
  namespace: flag-demo
  labels:
    release: prometheus
spec:
  selector:
    matchLabels:
      app: flagd
  namespaceSelector:
    matchNames:
    - flag-demo
  endpoints:
  - port: metrics
    path: /metrics
    interval: 15s
```

サイドカーの PodMonitor では、admission 後の Pod を調べ、名前が `management` のポートを指定してください。文字列 `"8014"` は数値ポートではなくポート名として解釈される場合があります。プロセス内 SDK の評価では、リモートの flagd サーバーの評価カウンターは自動的に増加しません。

### アプリケーション評価メトリクス

このコードは Go SDK 1.18.0 と `github.com/prometheus/client_golang@v1.24.1` で検証しました。このラッパーを通じて呼び出し、そのレジストリをアプリケーションの HTTP サーバーから公開してください。SDK をインストールしたりカウンターを宣言したりするだけでは、評価が自動的に計装されるわけではありません。ユーザー ID やフラグ値をラベルに使わず、アプリケーションが使用するフラグキーの集合を制御してください。

```go
package main

import (
    "context"
    "time"
    "github.com/open-feature/go-sdk/openfeature"
    "github.com/prometheus/client_golang/prometheus"
)

type FlagMetrics struct {
    evaluations *prometheus.CounterVec
    duration *prometheus.HistogramVec
}

func NewFlagMetrics(reg prometheus.Registerer) *FlagMetrics {
    m := &FlagMetrics{
        evaluations: prometheus.NewCounterVec(prometheus.CounterOpts{
            Name: "app_feature_flag_evaluations_total",
            Help: "SDK evaluations, including explicit fallback reasons.",
        }, []string{"flag_key", "variant", "reason"}),
        duration: prometheus.NewHistogramVec(prometheus.HistogramOpts{
            Name: "app_feature_flag_evaluation_duration_seconds",
            Help: "SDK evaluation duration including local or remote resolution.",
            Buckets: prometheus.DefBuckets,
        }, []string{"flag_key"}),
    }
    reg.MustRegister(m.evaluations, m.duration)
    return m
}

func (m *FlagMetrics) Boolean(ctx context.Context, client *openfeature.Client,
    key string, fallback bool, evaluation openfeature.EvaluationContext) (bool, error) {
    start := time.Now()
    result, err := client.BooleanValueDetails(ctx, key, fallback, evaluation)
    reason, variant := string(result.Reason), result.Variant
    if err != nil { reason = "ERROR" }
    if variant == "" { variant = "fallback" }
    m.evaluations.WithLabelValues(key, variant, reason).Inc()
    m.duration.WithLabelValues(key).Observe(time.Since(start).Seconds())
    return result.Value, err
}
```

次のコード片をアプリケーションの初期化処理と評価処理に組み込んでください。`promhttp` は同じ Prometheus クライアントモジュールに含まれています。HTTP サーバーの既存のライフサイクルは、アプリケーションが管理します。

```go
registry := prometheus.NewRegistry()
flagMetrics := NewFlagMetrics(registry)
http.Handle("/metrics", promhttp.HandlerFor(registry, promhttp.HandlerOpts{}))
value, err := flagMetrics.Boolean(ctx, client, "new-checkout", false, evaluation)
```

成功、ERROR、DISABLED を分けて追跡してください。DISABLED は、エラーなしで SDK 呼び出し側のデフォルトを使う場合があります。ヒストグラムが測定するのは SDK 呼び出しの所要時間であり、ユーザーリクエスト全体の所要時間ではありません。

この PodMonitor は、アプリケーションがポート名 `http` でメトリクスを公開することを前提としています。Pod の `app` ラベルをコピーして、Flagger の対象と primary を区別します。クエリを使う前に、実際の Prometheus 時系列に `namespace` と `app` のラベルがあることを確認してください。

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: order-service-flags
  namespace: flag-demo
  labels:
    release: prometheus
spec:
  namespaceSelector:
    matchNames:
    - flag-demo
  selector:
    matchExpressions:
    - key: app
      operator: In
      values:
      - order-service
      - order-service-primary
  podTargetLabels:
  - app
  podMetricsEndpoints:
  - port: http
    path: /metrics
    interval: 15s
```

### Grafana ダッシュボード

以下のクエリを使ってパネルを作成し、時間範囲、単位、データソースを設定してください。共有 flagd サーバーのエラー率は、特定のカナリアアプリケーションのエラー率を示すものではありません。プロビジョニングに使うには、Grafana で検証したダッシュボードをエクスポートしてください。API リクエストの `{"dashboard": ...}` エンベロープを、ダッシュボードファイルそのものとして使わないでください。

サーバー全体の評価エラー率（%）:

```promql
100 * (
  sum(rate(feature_flag_flagd_result_reason_total{namespace="flag-demo",feature_flag_reason="ERROR"}[5m]))
  or vector(0)
) / sum(rate(feature_flag_flagd_result_reason_total{namespace="flag-demo"}[5m]))
```

成功した評価におけるバリアントの割合（%）。公開率／コンバージョン率とは異なります。

```promql
100 * sum by (feature_flag_result_variant) (
  rate(feature_flag_flagd_impression_total{namespace="flag-demo",feature_flag_key="new-checkout"}[5m])
) / scalar(sum(rate(feature_flag_flagd_impression_total{namespace="flag-demo",feature_flag_key="new-checkout"}[5m])))
```

アプリケーション対象のフラグエラー率（%）:

```promql
100 * (
  sum(rate(app_feature_flag_evaluations_total{namespace="flag-demo",app="order-service",flag_key="new-checkout",reason="ERROR"}[5m]))
  or vector(0)
) / sum(rate(app_feature_flag_evaluations_total{namespace="flag-demo",app="order-service",flag_key="new-checkout"}[5m]))
```

アプリケーション SDK 評価の P99（秒）:

```promql
histogram_quantile(0.99, sum by (le) (
  rate(app_feature_flag_evaluation_duration_seconds_bucket{namespace="flag-demo",app="order-service",flag_key="new-checkout"}[5m])
))
```

観測値の欠落や評価回数のゼロによって、結果が得られなかったり NaN になったりする場合があります。それを健全なエラー率0%として扱わないでください。デプロイの判断には、十分なサンプル数、実際の公開状況、業務上の結果も必要です。

### 変更履歴の追跡

Git の作成者、Kubernetes API の実行者、ArgoCD／Flux の reconciler は、異なる ID の場合があります。Git の履歴、デプロイ済みのリビジョン、API 監査ログを関連付けてください。仕様に記載のない `FlagConfigurationUpdated` イベントが必ず発行されると想定しないでください。

```bash
kubectl get events -n flag-demo --sort-by='.metadata.creationTimestamp'
```

Kubernetes Events は短期間の運用シグナルであり、永続的な監査証跡ではありません。`/readyz` はすべてのソースが一度同期した後も 200 を返しますが、その後も最新であることを証明するものではありません。メタデータのリビジョン、実際の SDK レスポンス、ソース／プロバイダーの状態を別々に確認してください。

### 監査ログ

自己管理型の Kubernetes 監査ポリシーファイルは API サーバーを設定するものであり、通常の適用対象リソースではありません。EKS では、サポートされているコントロールプレーン監査ログを使ってください。保持期間とアクセス権はチームポリシーで決めてください。`evaluator: json` または `logFormat: json` によって、すべての評価の監査記録が保証されるわけではありません。

[ArgoCD の通知](./argocd/08-notifications.md)に記載された、検証済みのサービス、トリガー、テンプレートを使ってください。既存の notifications ConfigMap を、別の簡略版の例で上書きしないでください。

---

## 本番環境でのベストプラクティス

### フラグのライフサイクル管理

リリース／実験フラグには所有者とレビュー日を設定し、長期にわたって使う運用スイッチとは区別してください。ブランチと定義を削除する前に、すべてのアプリケーションバージョン、他のコンシューマー、ロールバック期間を確認してください。コードがそのキーに依存している間は、定義を削除しないでください。

![一時的なリリースフラグは、コンシューマーとロールバックを確認した後に廃止し、選択した最終動作は維持します。](../.gitbook/assets/en-gitops-05-feature-flags-9.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-9.html)

### 技術的負債の防止

これは既存の FeatureFlag に追加する**メタデータの断片**です。1つの CR に複数のフラグが含まれる場合、これらのアノテーションはリソース全体に適用されます。レビュー日はチームポリシーであり、その日になっても Operator がフラグを自動的に削除または無効化することはありません。

```yaml
metadata:
  annotations:
    example.com/owner: checkout-team
    example.com/review-on: "2026-12-31"
```

この読み取り専用 CronJob は、UTC で今日までにレビュー期限を迎えるリソースと、無効な日付を報告します。自身の Namespace 内の FeatureFlag だけを一覧表示し、ページネーションにも対応します。ServiceAccount トークンで API リクエストを認証します。フラグを変更または削除することはなく、Job が成功してもレビューが完了した証拠にはなりません。ログのレビュー／アラート設定は別途必要です。

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: flag-review
  namespace: flag-demo
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: flag-review
  namespace: flag-demo
rules:
- apiGroups:
  - core.openfeature.dev
  resources:
  - featureflags
  verbs:
  - list
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: flag-review
  namespace: flag-demo
subjects:
- kind: ServiceAccount
  name: flag-review
  namespace: flag-demo
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: flag-review
---
apiVersion: batch/v1
kind: CronJob
metadata:
  name: flag-review
  namespace: flag-demo
spec:
  schedule: 0 9 * * 1
  timeZone: Etc/UTC
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 1
  failedJobsHistoryLimit: 1
  jobTemplate:
    spec:
      backoffLimit: 1
      activeDeadlineSeconds: 60
      template:
        spec:
          serviceAccountName: flag-review
          restartPolicy: Never
          securityContext:
            runAsNonRoot: true
            runAsUser: 65532
            seccompProfile:
              type: RuntimeDefault
          containers:
          - name: review
            image: python:3.12.13-slim@sha256:229a2c5bfa27522db7815ea81f9bed70af17ccb9de9fc7ad142b1877b5830d36
            command:
            - python
            - -I
            - -B
            - -c
            - |
              import datetime
              import json
              import re
              import ssl
              import urllib.parse
              import urllib.request
              from pathlib import Path

              ANNOTATION = "example.com/review-on"


              def review_dates(items, today):
                  results = []
                  for item in items:
                      metadata = item.get("metadata", {})
                      value = metadata.get("annotations", {}).get(ANNOTATION)
                      if value is None:
                          continue
                      identity = {"namespace": metadata.get("namespace"), "name": metadata.get("name")}
                      try:
                          if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                              raise ValueError("expected YYYY-MM-DD")
                          due = datetime.date.fromisoformat(value)
                      except (ValueError, TypeError):
                          results.append({**identity, "status": "invalid-review-date"})
                          continue
                      if due <= today:
                          results.append({**identity, "status": "review-due", "reviewOn": due.isoformat()})
                  return results


              def fetch_flags(namespace, token, tls_context, open_url=urllib.request.urlopen):
                  endpoint = (
                      "https://kubernetes.default.svc/apis/core.openfeature.dev/v1beta1/namespaces/"
                      + urllib.parse.quote(namespace, safe="") + "/featureflags"
                  )
                  items, cursor = [], ""
                  while True:
                      query = urllib.parse.urlencode({"limit": 500, "continue": cursor})
                      request = urllib.request.Request(endpoint + "?" + query, headers={
                          "Authorization": "Bearer " + token, "Accept": "application/json"
                      })
                      with open_url(request, context=tls_context, timeout=10) as response:
                          page = json.load(response)
                      items.extend(page.get("items", []))
                      cursor = page.get("metadata", {}).get("continue", "")
                      if not cursor:
                          return items


              if __name__ == "__main__":
                  service_account = Path("/var/run/secrets/kubernetes.io/serviceaccount")
                  namespace = (service_account / "namespace").read_text().strip()
                  token = (service_account / "token").read_text().strip()
                  tls_context = ssl.create_default_context(cafile=str(service_account / "ca.crt"))
                  today = datetime.datetime.now(datetime.timezone.utc).date()
                  for result in review_dates(fetch_flags(namespace, token, tls_context), today):
                      print(json.dumps(result))
            resources:
              requests:
                cpu: 50m
                memory: 64Mi
              limits:
                cpu: 200m
                memory: 128Mi
            securityContext:
              allowPrivilegeEscalation: false
              readOnlyRootFilesystem: true
              capabilities:
                drop:
                - ALL
        metadata:
          annotations:
            sidecar.istio.io/inject: 'false'
```

### 緊急キルスイッチ

明示的な Boolean 値を選択するスイッチを設計してください。この例では `ENABLED` のまま、ターゲティングを設定せずに `defaultVariant` を on/off の間で変更します。`DISABLED` は SDK 呼び出し側のデフォルトを返す場合があるため、false を保証する方法ではありません。

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: kill-switches
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      external-payment-enabled:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'on'
      recommendation-enabled:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'on'
      notification-enabled:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'on'
```

この追加の CR は FeatureFlagSource で参照するか、既存のマップにフラグを統合してください。手動で変更する前に、そのリソースに対する GitOps の所有権／自己修復の設定を調整し、対応する Git 更新を準備してください。無関係なアプリケーションを一括で停止しないでください。

この Bash/jq スクリプトは、無効なアクション、ターゲティングされたフラグ、不正な Boolean バリアントを拒否します。同じ JSON Patch 内の resourceVersion テストによって、同時変更の上書きを防ぎます。競合が発生したら状態を再取得し、意図した変更であることを確認してください。

```bash
#!/usr/bin/env bash
set -euo pipefail
FLAG_NAME="${1:?usage: emergency-kill-switch.sh FLAG on|off}"
FLAG_ACTION="${2:?usage: emergency-kill-switch.sh FLAG on|off}"
case "$FLAG_ACTION" in on|off) ;; *) echo 'action must be on or off' >&2; exit 2 ;; esac
[[ "$FLAG_NAME" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]] || { echo 'invalid flag name' >&2; exit 2; }
FLAG_OBJECT_JSON="$(kubectl get featureflag kill-switches -n flag-demo -o json)"
jq -e --arg flag "$FLAG_NAME" '
  .spec.flagSpec.flags[$flag] as $f |
  ($f != null) and ($f.state == "ENABLED") and
  ($f.variants.on == true) and ($f.variants.off == false) and
  (($f | has("targeting")) | not)
' <<< "$FLAG_OBJECT_JSON" >/dev/null || { echo 'expected an ENABLED boolean kill switch without targeting' >&2; exit 2; }
FLAG_RESOURCE_VERSION="$(jq -er '.metadata.resourceVersion' <<< "$FLAG_OBJECT_JSON")"
FLAG_PATCH="$(jq -nc --arg version "$FLAG_RESOURCE_VERSION" --arg flag "$FLAG_NAME" --arg action "$FLAG_ACTION" '
  [ {op:"test", path:"/metadata/resourceVersion", value:$version},
    {op:"replace", path:("/spec/flagSpec/flags/" + $flag + "/defaultVariant"), value:$action} ]
')"
kubectl patch featureflag kill-switches -n flag-demo --type=json -p "$FLAG_PATCH"
echo 'Configuration updated; verify GitOps reconciliation and actual consumer behavior.'
```

Kubernetes からの成功応答で確認できるのは、設定の更新です。同期やキャッシュの反映が遅れることや、一部のプロバイダーが古いルールを保持することがあるため、コンシューマーの動作とリビジョンも確認してください。フラグ変更とワークロードのロールバックが、自動的に1つのトランザクションになるわけではありません。

### 段階的ロールアウト戦略

SLO とサンプル数を基に、対象オーディエンス、観測期間、昇格基準を選んでください。以下は例示的な手順であり、普遍的な期間や割合の要件ではありません。

| 段階 | 主な確認事項 |
|------|--------------|
| 内部オーディエンス | 動作、互換性、SDK の準備状態／デフォルトポリシー |
| 限定コホート | エラー、レイテンシ、実際の公開状況とコンバージョン |
| 拡大 | 十分なサンプル数、キャパシティ、業務上の結果 |
| 全体公開 | フラグ／ワークロードの実際の反映とロールバック計画 |
| クリーンアップ | コード／定義を削除する前の残存コンシューマーとロールバック期間 |

検証済みの Kustomize／Git の経路を通じてウェイトを変更してください。ハッシュによる割り当ては正確なトラフィック割合ではなく、評価回数もユニークユーザー数ではありません。

### パフォーマンス影響の最小化

- 実環境で RPC／プロセス内のレイテンシ、CPU、メモリ、同期の遅延を測定してください。メモリ 20MB やレイテンシ 5ms を普遍的に保証するものはありません。
- ドキュメントに記載されたプロバイダーのキャッシュ／無効化の動作に従ってください。コンテキストが変わらないリクエスト内では結果を再利用してください。フラグとユーザー ID だけをキーにした長期キャッシュでは、他の属性、ルール更新、プロバイダー変更、フォールバック値を見落とす可能性があります。
- プロセス内評価ではローカルルールを使います。接続が切れたときに古いルールを保持するか、エラー／デフォルトを返すかは、プロバイダーの状態や設定によって異なります。スイッチに最新のルールが反映されていることを確認してください。
- デッドラインとアプリケーションのデフォルトポリシーを設定してください。エラーだけでなく、DISABLED／DEFAULT などの reason も監視してください。初期 Ready 状態は、ルールが最新である証拠にはなりません。
- 一括評価やネットワークの最適化は、製品／プロバイダーの機能であり、すべての OpenFeature SDK に共通してサポートされる単一の API ではありません。
---

## 参考資料

### 公式ドキュメント

- [flagd の定義とターゲティング](https://flagd.dev/reference/flag-definitions/)
- [flagd の監視と初期 Ready 状態](https://flagd.dev/reference/monitoring/)
- [Operator 0.9.4 の設定と CRD](https://github.com/open-feature/open-feature-operator/tree/v0.9.4/docs)

- [OpenFeature 仕様](https://openfeature.dev/specification/)
- [OpenFeature SDK ドキュメント](https://openfeature.dev/docs/reference/intro/)
- [flagd ドキュメント](https://flagd.dev/)
- [OpenFeature Operator](https://github.com/open-feature/open-feature-operator)
- [CNCF OpenFeature プロジェクト](https://www.cncf.io/projects/openfeature/)

### プロバイダーのドキュメント

- [flagd Provider（Go）](https://github.com/open-feature/go-sdk-contrib/tree/main/providers/flagd)
- [flagd Provider（Java）](https://github.com/open-feature/java-sdk-contrib/tree/main/providers/flagd)
- [flagd Provider（Python）](https://github.com/open-feature/python-sdk-contrib/tree/main/providers/openfeature-provider-flagd)
- [flagd Provider（Node.js）](https://github.com/open-feature/js-sdk-contrib/tree/main/libs/providers/flagd)
- [LaunchDarkly OpenFeature Providers](https://launchdarkly.com/docs/sdk/openfeature)
- [Flagsmith OpenFeature Providers](https://docs.flagsmith.com/integrating-with-flagsmith/openfeature)

### 関連する内部ドキュメント

- [GitOps の概要](./README.md) -- GitOps の原則とツールの選択
- [ArgoCD](./argocd/README.md) -- ArgoCD のインストール、アプリケーション、同期戦略
- [FluxCD](./02-fluxcd.md) -- FluxCD コントローラーとイメージ自動化
- [ArgoCD のトラフィック管理](./argocd/05-traffic-management.md) -- Argo Rollouts とプログレッシブデリバリー
- [Istio のトラフィック分割](../service-mesh/istio/traffic-management/04-traffic-splitting.md) -- Service Mesh のトラフィック管理
- [Prometheus](../observability/metrics/01-prometheus.md) -- メトリクス収集とアラート
- [Grafana](../observability/grafana/README.md) -- ダッシュボードの作成と可視化

### コミュニティリソース

- [OpenFeature GitHub Organization](https://github.com/open-feature)
- [OpenFeature エコシステム](https://openfeature.dev/ecosystem/) -- プロバイダー、フック、統合の全リスト
- [フィーチャーフラグのベストプラクティス（Martin Fowler）](https://martinfowler.com/articles/feature-toggles.html)
