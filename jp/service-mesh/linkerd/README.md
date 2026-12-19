# Linkerd

> **最終更新日**: 2026年12月14日 · 公開CLIの例はedge-26.10.1で確認済み

上流プロジェクトはedgeアーティファクトを公開しています。安定版ディストリビューションとそのサポートライフサイクルはベンダーが提供します。Linkerd 2.20は機能上のマイルストーンであり、ダウンロードしたCLIに共通するバージョン文字列ではありません。特定のディストリビューション／リリースを選び、KubernetesおよびGateway APIとの互換性を確認してください。ここで示す現在の公開例はedge-26.10.1（proxy v2.370.0）で、2026年10月5日に公開されました。multiclusterでのリモート認証情報を使ったexec-auth-providerの受け入れと、再試行可能な宛先IP競合の処理は、edge-26.9.1で修正されました。詳細は[リリース](https://github.com/linkerd/linkerd2/releases/tag/edge-26.10.1)と[リリースモデル](https://linkerd.io/releases/)を参照してください。

以下の項目では、過去のリリースに関する情報を保持しています。edge-26.8.2でテストされたKubernetesの最大バージョンが、安定版ベンダーディストリビューションのサポート対象バージョン一覧に自動的に反映されるわけではありません。

### 2026年12月の更新: フェデレーションアンカーによるmulticlusterの信頼関係の簡素化

2026年12月10日、CNCFブログに[フェデレーションアンカー: Linkerdのmulticlusterにおける信頼関係と証明書ローテーションの簡素化](https://www.cncf.io/blog/2026/12/10/federated-anchors-simplifying-linkerd-multicluster-trust-and-certificate-rotation/)が掲載されました。一般的なmulticlusterモデルでは、共有の信頼アンカーを1つ用意し、クラスターごとにID発行者を設定します。このモデルでは、アンカーをローテーションするたびに、すべてのクラスターにある信頼バンドルのコピーを同期させる必要があります。この記事では、ID発行者のSecretも複数の証明書を保持できるバンドルである点を利用した、フェデレーションアンカーのパターンを提案しています。各クラスターに独自のクラスターアンカーとID発行者を割り当て、各クラスターのID発行者の前にクラスターアンカーを追加します。これにより、すべてのクラスターに手を加えることなく、単一クラスターの場合と同じ手順で信頼アンカーをローテーションできます。これは運用パターンについての解説であり、新しいリリースや機能フラグではありません。

### 2026年12月の更新: edge-26.12.1

2026年12月4日に公開されたedge-26.12.1リリースでは、injectパッチのメタデータ値におけるJSONエスケープの問題を修正し、宛先ストリームが終了した際にフェデレーションエンドポイントを保持するようにし、宛先コントローラーでServer削除のtombstoneを処理するようにしました。また、injectionがnamespaceのbeta版native-sidecarアノテーションを引き継ぐようにし、ビルドをGo 1.26.11に更新しています。詳細は[リリースノート](https://github.com/linkerd/linkerd2/releases/tag/edge-26.12.1)を参照してください。

### 2026年11月の更新: edge-26.11.3

2026年11月27日に公開されたedge-26.11.3リリースは、メンテナンス寄りのedgeリリースです。宛先コントローラーに関する2つの修正（ストリーム終了後もフェデレーションエンドポイントを保持すること、およびServer削除のtombstoneを処理すること）が含まれています。また、アノテーションに不正なポートが含まれている場合にKubernetesレベルの警告を追加し、ビルドをGo 1.26.11に更新するとともに、依存関係を更新しています。詳細は[リリースノート](https://github.com/linkerd/linkerd2/releases/tag/edge-26.11.3)を参照してください。

### 2026年10月の更新: edge-26.10.2

2026年10月29日に公開されたedge-26.10.2リリースでは、GOAWAYを回避するためにpolicy controllerのgRPC HTTP/2接続ウィンドウを拡大し、tap API serverに接続するクライアントがTLSを提供するようにしました。また、proxy v2.372.0を搭載し、ビルドをGo 1.26.9に更新するとともに、proxy-initをv2.4.11、CNI pluginをv1.7.1にアップグレードしています。詳細は[リリースノート](https://github.com/linkerd/linkerd2/releases/tag/edge-26.10.2)を参照してください。

### 2026年8月の更新: edge-26.8.4

2026年8月25日に公開されたedge-26.8.4リリースでは、不透明プロトコルの処理でnilのExternalWorkloadが発生するケースに対処し、policy controllerがクラスターとTLSRoute APIバージョンをネゴシエートするようにし、Goを1.26.7に更新しました。詳細は[リリースノート](https://github.com/linkerd/linkerd2/releases/tag/edge-26.8.4)を参照してください。

### 2026年8月の更新: edge-26.8.2（Gateway API 1.5.1のサポート）

2026年8月14日に公開されたedge-26.8.2リリースでは、linkerd-kubert 0.27.0を介してGateway API 1.5.1のサポートを追加し、テスト済みKubernetesの最大バージョンを1.36に引き上げました。また、宛先コントローラーで重複していたJob informerを削除し、lease watchタスクが停止した場合にpolicy controllerが終了するようにするなど、安定性に関する修正も含まれています。詳細は[リリースノート](https://github.com/linkerd/linkerd2/releases/tag/edge-26.8.2)を参照してください。

### 2026年7月の更新: edge-26.7.1（未定義のServiceポートへのリクエストを拒否）

edge-26.7.1のGitHubリリースは、2026年7月21日に公開されました。ServiceProfileが存在していても、宛先Serviceで宣言されていないポートへのリクエストを拒否する、動作変更を伴う修正が含まれています。アップグレード前に、実際のServiceポート宣言を確認してください。また、Gateway APIのインストール確認も追加されています。[リリースノート](https://github.com/linkerd/linkerd2/releases/tag/edge-26.7.1)を参照してください。

## 概要

Linkerdは、Rust製のデータプレーンプロキシを備えたCNCF卒業済みサービスメッシュです。CNCFの記録によると、最初のコミットは2016年、卒業は2021年です。「シンプル」や「軽量」という表現を保証とみなすのではなく、実際のワークロードを基準に運用モデル、プロトコルサポート、リソース使用量を評価してください。

### 中核となる価値提案

| 機能 | 確認事項 |
|---|---|
| デフォルトのワークロードmTLS | 両方のピアがメッシュに参加しており、トラフィックがプロキシを迂回していないこと。メッシュに参加していない通信の平文を許可するには、明示的な認可ポリシーが必要 |
| Rust製プロキシ | 想定される接続数とトラフィックにおけるメモリ／CPUのrequests、limits、使用量 |
| HTTP/gRPCルーティング | サポート対象のGateway APIタイプ、アタッチメント、プロトコル検出 |
| 運用 | 証明書のライフサイクル、HA、アップグレード互換性、拡張機能の管理主体 |
| パフォーマンス | ワークロード固有のレイテンシ／エラー／負荷の測定。10MBや1ミリ秒未満を普遍的に保証するものではない |

## Linkerdアーキテクチャの概要

| コンポーネント | 役割 |
|---|---|
| Destinationおよびpolicy controller | エンドポイントを検出し、ルーティング／認可ポリシーをプロキシに配布する |
| Identity | IDリクエストを検証し、設定された信頼認証情報を用いて有効期間の短いワークロード証明書を発行する |
| Proxy Injector | 新たに作成された対象Podを変更し、プロキシを追加する |
| linkerd-proxy | 設定されたTCPトラフィックをインターセプトし、対象となるメッシュ経路を認証／暗号化するとともに、サポート対象のL7動作を提供する |
| オプションの拡張機能／バックエンド | Vizのメトリクス／ダッシュボード、multicluster連携、個別に設定するトレース収集／保存 |

このアーキテクチャから、メモリ使用量やレイテンシのオーバーヘッドが一定であるとは言えません。選択したワークロードと構成で、これらの特性を測定してください。

## サービスメッシュの比較

| 観点 | Linkerd | Istio | Cilium |
|---|---|---|---|
| データプレーン | Rust製サイドカー | Envoyサイドカー、またはztunnelとwaypoint | eBPFネットワーキングと、サポート対象のL7機能向けEnvoy |
| HTTPルーティング | Gateway APIルート。従来のワークフローではServiceProfilesも引き続きサポート | Istio APIまたはサポート対象のGateway APIアタッチメント | Gateway APIとCiliumのポリシー／コントローラー機能 |
| セキュリティ | 対象となるメッシュ参加済みTCPピア間の自動mTLS。他の送信元に対する制御には認可が必要 | Auto mTLS、インバウンドの強制、認可はそれぞれ別の制御 | ピア認証とペイロード暗号化は別々に評価する必要がある |
| 可観測性 | プロキシメトリクスと、設定したViz／その他のバックエンド | モードごとのテレメトリと、設定したバックエンド | Hubbleと、設定したL7／メトリクスバックエンド |
| Multicluster | ミラーリング／フェデレーションと、明示的な信頼／ネットワーク設定 | トポロジーごとにサポートされるメッシュ構成 | ClusterMeshと、それに必要なプラットフォーム／ネットワーク要件 |
| 選定 | 必要な機能と運用をテストする | 必要な機能と運用をテストする | 必要な機能と運用をテストする |

SMI TrafficSplitは従来のワークフローであり、現在のLinkerdルーティング全体を説明するものではありません。LinkerdはGateway APIを介して、リクエストの属性に基づくHTTP/gRPCルーティングが可能です。再現可能なワークロードとバージョンを明記した測定がなければ、メモリ使用量、p99、運用要員／複雑さのランキングを比較することはできません。

## Linkerdを選ぶ場合

Linkerdは、デフォルトのKubernetes連携、ワークロードID、サポート対象のHTTP/gRPC/TCP動作がアプリケーションのニーズに合う場合に候補となります。現実的な負荷でリソース効率とレイテンシをベンチマークし、CAローテーション、アクセス制御、アップグレードを計画してください。トランスポートの自動暗号化だけでは、ゼロトラストやコンプライアンスへの取り組みとして不十分です。

メッシュを選ぶ前に、必要なルーティング／フィルター／拡張機能が正確にサポートされているか確認してください。HTTP以外のプロトコルもTCPとしてプロキシできますが、それによってHTTPレベルのルーティングやメトリクスが利用できるわけではありません。Server-first接続やアイドル接続では、opaque-portまたはappProtocolの設定が必要になる場合があります。また、アプリケーションが開始するTLSはHTTPインスペクションでは不透明です。不透明なトラフィックもプロキシを通過しますが、スキップ対象のポートはプロキシを迂回します。

VMや物理マシンとの連携は、[メッシュ拡張](https://linkerd.io/docs/tasks/adding-non-kubernetes-workloads/)で利用できます。ExternalWorkloadの登録や、外部ID／ブートストラップ経路も含まれます。これは一律にサポート対象外というわけではありません。ネットワーク到達性、DNS、プロキシのインストール、信頼設計は、通常のPod injectionに加えて要件を増やします。上流チュートリアルにある簡易なブートストラップ手順は、本番環境向けの設計ではありません。

## ドキュメント構成

| ドキュメント | 説明 |
|---|---|
| [インストールとセットアップ](01-installation.md) | 正確なリリース／互換性、CLI／Helm、信頼認証情報、HA、拡張機能 |
| [アーキテクチャ](02-architecture.md) | コントローラー、プロキシ、証明書階層 |
| [トラフィック管理](03-traffic-management.md) | Gateway API、従来のServiceProfiles、再試行／タイムアウト、トラフィック分割 |
| [セキュリティ](04-security.md) | mTLSの適用範囲、認可、CAローテーション |
| [可観測性](05-observability.md) | メトリクス、Viz、外部バックエンド、トレーシング |
| [マルチクラスター](06-multi-cluster.md) | ミラーリング／フェデレーション、ネットワーク経路、信頼、認証情報 |
| [ベストプラクティス](07-best-practices.md) | 運用検証、パフォーマンス、トラブルシューティング |

## クイックスタート

### 1. CLIと前提条件を選ぶ

選択したOS／アーキテクチャと正確なリリースに対応する[インストールガイド](01-installation.md)に従ってください。CLIの出力が意図したディストリビューションと一致することを確認してください。バージョンを固定しないインストーラーが古い安定版をインストールすると想定してはいけません。Gateway API CRDは前提条件であり、インストール済みのバンドルは、それを使用するすべてのコントローラーと互換性がなければなりません。

```bash
linkerd version --client
kubectl config current-context
kubectl get crd httproutes.gateway.networking.k8s.io   -o 'jsonpath={.metadata.annotations.gateway\.networking\.k8s\.io/bundle-version}'
linkerd check --pre
```

### 2. マニフェストを生成し、確認してインストールする

選択したCLIと前提条件を使って新規の管理されたラボ環境を構築する場合、CLIでマニフェストを生成します。

```bash
set -euo pipefail
linkerd install --crds > linkerd-crds.yaml
# Review CRD ownership/version before applying.
kubectl apply -f linkerd-crds.yaml
linkerd install > linkerd-control-plane.yaml
# Review trust credentials and deployment settings before applying.
kubectl apply -f linkerd-control-plane.yaml
linkerd check
```

デフォルトのCLIセットアップでは、有効期間が有限の信頼認証情報が生成されます。これは、すぐに利用できる共有信頼のmulticlusterセットアップではありません。再現性があり、長期利用できるインストールには、文書化されているHelm／CAライフサイクルの手順に従ってください。この確認ではオフラインでのレンダリングとCLI構文を検証しましたが、実環境へのインストールは検証していません。

### 3. 対象のアプリケーションを追加する

既存のnamespaceとDeploymentを選び、両方のmy-appを実際の対象名に置き換えてください。

```bash
kubectl annotate namespace my-app linkerd.io/inject=enabled
kubectl -n my-app rollout restart deployment/my-app
kubectl -n my-app rollout status deployment/my-app
linkerd check --proxy -n my-app
```

既存のアノテーションと競合する場合は、自動的に上書きせず、内容を確認してください。新しいPodにのみinjectionが適用され、ローリング再起動にはワークロードのreadiness／容量に関する保護策が必要です。代わりに、確認済みのアプリケーションマニフェストに対して手動でinjectionを実行することもできます。すべての稼働中Deploymentに対する一律の修正として、inject/applyを介して更新するのは避けてください。

### 4. 必要に応じてVizを追加する

```bash
linkerd viz install > linkerd-viz.yaml
# Review the extension's backend, resources and retention.
kubectl apply -f linkerd-viz.yaml
linkerd viz check
linkerd viz dashboard
```

Vizはオプションであり、独自のライフサイクルが必要です。デフォルトのメトリクス設定は、あらゆる本番環境に対応する保持期間／HA設計ではありません。

## Linkerdコンポーネントの状態確認

```bash
# Core installation/control-plane checks.
linkerd check
# Data-plane proxy checks in the selected namespace.
linkerd check --proxy -n my-app
# Requires the configured Viz extension.
linkerd viz stat deploy -n my-app
linkerd viz tap deploy/my-app -n my-app
```

Tapはサポート対象のHTTPリクエストイベントを監視するものです。すべてのTCP経路、パケット、暗号化境界を証明するものではありません。

## 中核概念

### データプレーンプロキシ

Rust製のlinkerd-proxyは、メッシュに参加したワークロードとともに実行されます。設定されたTCP経路を処理します。スキップ対象のポート、メッシュに参加していないエンドポイント、プラットフォーム上の制限は、別途確認する必要があります。HTTPレベルの動作には、可視化または検出されたHTTPが必要です。Podごとのリソース使用量が一定だと仮定せず、リソース使用量とレイテンシを測定してください。

### サービスディスカバリー

DestinationおよびpolicyコンポーネントはService／エンドポイントの状態を監視し、ルーティング情報を提供します。ServiceProfilesとGateway APIは別々の設定経路であり、優先順位や機能のサポートはバージョンによって異なります。意図したすべてのServiceポートが宣言されていることを確認してください。上記の過去の破壊的変更に関する注記も参照してください。

### 自動mTLS

文書化されているデフォルトのワークロード証明書の有効期間は24時間で、自動更新されます。IDはPodごとに固有のものではなく、PodのServiceAccountに紐づきます。信頼アンカーと発行者の認証情報には、それぞれ別のライフサイクルがあります。デフォルトでCLIが生成する認証情報は1年で期限切れになるため、計画的なローテーションが必要です。

メッシュに参加したTCPピア間ではmTLSが使用されますが、メッシュに参加していないピアとの間のトラフィックや、スキップ対象のポートは、この自動保護の対象外です。デフォルトのインバウンドポリシーでは、メッシュに参加していないピアからの平文通信が許可されます。これを拒否する必要がある場合は、認可ポリシーを使用してください。multicluster通信には、共有の信頼と明示的な接続性が必要です。

## 次のステップ

1. [インストールとセットアップ](01-installation.md)
2. [アーキテクチャ](02-architecture.md)
3. [インストールクイズ](../../quizzes/service-mesh/linkerd/installation.md)、[アーキテクチャクイズ](../../quizzes/service-mesh/linkerd/architecture.md)、[トラフィッククイズ](../../quizzes/service-mesh/linkerd/traffic-management.md)
4. [セキュリティクイズ](../../quizzes/service-mesh/linkerd/security.md)、[可観測性クイズ](../../quizzes/service-mesh/linkerd/observability.md)、[Multiclusterクイズ](../../quizzes/service-mesh/linkerd/multi-cluster.md)

## 参考資料

- [Linkerdドキュメント](https://linkerd.io/docs/overview/)
- [リリーストラック](https://linkerd.io/releases/)および[インストール](https://linkerd.io/docs/tasks/install/)
- [Gateway API](https://linkerd.io/docs/features/gateway-api/)および[リクエストルーティング](https://linkerd.io/docs/features/request-routing/)
- [自動mTLSと注意事項](https://linkerd.io/docs/features/automatic-mtls/)および[TCP／プロトコル処理](https://linkerd.io/docs/features/protocol-detection/)
- [CNCFプロジェクト記録](https://www.cncf.io/projects/linkerd/)
- [Linkerd GitHub](https://github.com/linkerd/linkerd2)、[コミュニティ](https://slack.linkerd.io/)、[Buoyantブログ](https://buoyant.io/blog)
