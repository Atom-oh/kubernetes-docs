# Linkerd

> **最終更新日**: 2026年11月30日 · 公開CLIの例はedge-26.10.1で確認済み

上流プロジェクトはedge成果物を公開しており、安定版ディストリビューションとそのサポート期間はベンダーが提供します。Linkerd 2.20は機能面のマイルストーンであり、ダウンロードしたCLIに共通して適用されるバージョン文字列ではありません。特定のディストリビューション／リリースを選び、KubernetesおよびGateway APIとの互換性を確認してください。ここで示す現在の公開例は、2026年10月5日に公開されたedge-26.10.1（proxy v2.370.0）です。edge-26.9.1では、マルチクラスターにおけるリモート認証情報のexec-auth-provider受け入れと、再試行可能なDestination IPの競合処理が修正されました。[リリース](https://github.com/linkerd/linkerd2/releases/tag/edge-26.10.1)と[リリースモデル](https://linkerd.io/releases/)を参照してください。

以下の項目は、過去のリリース時点の情報を保持しています。edge-26.8.2でテストされたKubernetesの最大バージョンが、安定版のベンダーディストリビューションのサポートマトリクスに自動的に適用されるわけではありません。

### 2026年11月の更新：edge-26.11.3

2026年11月27日に公開されたedge-26.11.3は、メンテナンス色の強いedgeリリースです。Destinationコントローラーの修正2件（ストリーム終了時にフェデレーション済みエンドポイントを維持する修正と、Serverの削除トゥームストーンを処理する修正）を含み、形式不正なポートがアノテーションに指定された場合のKubernetesレベルの警告を追加し、ビルドをGo 1.26.11に移行して依存関係を更新します。詳細は[リリースノート](https://github.com/linkerd/linkerd2/releases/tag/edge-26.11.3)を参照してください。

### 2026年10月の更新：edge-26.10.2

2026年10月29日に公開されたedge-26.10.2では、GOAWAYを回避するためPolicyコントローラーのgRPC HTTP/2接続ウィンドウを拡大し、tap APIサーバーに接続するクライアントがTLSを使用するようにし、proxy v2.372.0を同梱しています。また、ビルドをGo 1.26.9に移行し、proxy-initをv2.4.11、CNIプラグインをv1.7.1にアップグレードしています。詳細は[リリースノート](https://github.com/linkerd/linkerd2/releases/tag/edge-26.10.2)を参照してください。

### 2026年8月の更新：edge-26.8.4

2026年8月25日に公開されたedge-26.8.4では、不透明プロトコルの処理におけるnilのExternalWorkloadを防ぐガードを追加し、PolicyコントローラーがクラスターとTLSRoute APIのバージョンをネゴシエートするようにし、Goを1.26.7に更新しています。詳細は[リリースノート](https://github.com/linkerd/linkerd2/releases/tag/edge-26.8.4)を参照してください。

### 2026年8月の更新：edge-26.8.2（Gateway API 1.5.1対応）

2026年8月14日に公開されたedge-26.8.2では、linkerd-kubert 0.27.0を通じてGateway API 1.5.1への対応を追加し、テスト済みのKubernetes最大バージョンを1.36に引き上げています。また、Destinationコントローラーの重複したJob informerを削除する修正や、Leaseの監視タスクが停止した場合にPolicyコントローラーが終了するようにする修正など、安定性に関する修正も含まれています。詳細は[リリースノート](https://github.com/linkerd/linkerd2/releases/tag/edge-26.8.2)を参照してください。

### 2026年7月の更新：edge-26.7.1（未定義のServiceポートへのリクエストを禁止）

edge-26.7.1のGitHubリリースは2026年7月21日に公開されました。このリリースには、ServiceProfileが存在する場合でも、Destination Serviceで宣言されていないポートへのリクエストを拒否する、動作変更を伴う修正が含まれています。アップグレードの前に、実際のServiceポート宣言を確認してください。また、Gateway APIのインストール確認も追加されています。[リリースノート](https://github.com/linkerd/linkerd2/releases/tag/edge-26.7.1)を参照してください。

## 概要

Linkerdは、Rust製データプレーンプロキシを備えたCNCFの卒業済みサービスメッシュです。CNCFの記録によると、最初のコミットは2016年、卒業は2021年です。「シンプル」や「軽量」という表現を保証と見なすのではなく、実際のワークロードに照らして運用モデル、プロトコル対応、リソース使用量を評価してください。

### 主な価値提案

| 機能 | 確認事項 |
|---|---|
| デフォルトのワークロードmTLS | 両方のピアがメッシュ化され、トラフィックがプロキシを迂回していないこと。メッシュ化されていない通信の平文は、明示的な認可ポリシーが必要 |
| Rust製プロキシ | 想定する接続数とトラフィックにおけるメモリ／CPUのリクエスト、制限、使用量 |
| HTTP/gRPCルーティング | 対応するGateway APIの種類、アタッチメント、プロトコル検出 |
| 運用 | 証明書のライフサイクル、高可用性、アップグレード互換性、拡張機能の管理主体 |
| パフォーマンス | ワークロード固有のレイテンシ／エラー／負荷の測定値。10MBやサブミリ秒を普遍的に保証するものではない |

## Linkerdのアーキテクチャ概要

| コンポーネント | 役割 |
|---|---|
| DestinationおよびPolicyコントローラー | エンドポイントを検出し、ルーティング／認可ポリシーをプロキシに配布する |
| Identity | ID要求を検証し、構成済みの信頼情報を使用して有効期間の短いワークロード証明書を発行する |
| Proxy Injector | 条件を満たす新規作成Podを変更してプロキシを追加する |
| linkerd-proxy | 構成されたTCPトラフィックをインターセプトし、対象となるメッシュ経路を認証／暗号化し、サポートされるL7の動作を提供する |
| オプションの拡張機能／バックエンド | Vizのメトリクス／ダッシュボード、マルチクラスター統合、個別に構成するトレース収集／保存 |

このアーキテクチャから、メモリ使用量やレイテンシのオーバーヘッドが一定だと結論づけることはできません。選択したワークロードと構成で、それらの特性を測定してください。

## サービスメッシュの比較

| 項目 | Linkerd | Istio | Cilium |
|---|---|---|---|
| データプレーン | Rust製サイドカー | Envoyサイドカー、またはztunnelとwaypoint | eBPFネットワーキング。対応するL7機能にはEnvoyを使用 |
| HTTPルーティング | Gateway APIルート。以前からのワークフローではServiceProfileも引き続きサポート | Istio API、またはサポートされるGateway APIアタッチメント | Gateway APIとCiliumのポリシー／コントローラー機能 |
| セキュリティ | 条件を満たすメッシュ化されたTCPピア間では自動mTLS。他の送信元には認可制御が必要 | 自動mTLS、インバウンド適用、認可はそれぞれ別の制御 | ピア認証とペイロード暗号化は個別に評価する必要がある |
| 可観測性 | プロキシのメトリクスと、構成済みのViz／その他のバックエンド | モードごとのテレメトリと構成済みのバックエンド | Hubbleと構成済みのL7／メトリクスバックエンド |
| マルチクラスター | ミラーリング／フェデレーションと、明示的な信頼／ネットワークの設定 | トポロジーごとにサポートされるメッシュ構成 | ClusterMeshと、そのプラットフォーム／ネットワーク要件 |
| 選定 | 必要な機能と運用をテストする | 必要な機能と運用をテストする | 必要な機能と運用をテストする |

SMI TrafficSplitはレガシーなワークフローであり、現在のLinkerdルーティング全体を説明するものではありません。LinkerdはGateway APIを通じてリクエストのプロパティに基づきHTTP/gRPCをルーティングできます。再現可能なワークロードとバージョンを明記した測定がなければ、固定のメモリ使用量、p99、要員数／複雑さの比較はできません。

## Linkerdを選ぶ場合

デフォルトのKubernetes統合、ワークロードID、サポートされるHTTP/gRPC/TCPの動作がアプリケーションの要件に合う場合、Linkerdは選択肢の一つです。現実的な負荷でリソース効率とレイテンシをベンチマークし、CAローテーション、アクセス制御、アップグレードを計画してください。転送時の自動暗号化だけでは、ゼロトラストやコンプライアンスの取り組み全体を満たしません。

メッシュを選ぶ前に、必要なルーティング／フィルター／拡張性の機能が正確に備わっていることを確認してください。HTTP以外のプロトコルもTCPとしてプロキシできますが、それによってHTTPレベルのルーティングやメトリクスが可能になるわけではありません。サーバーファースト接続やアイドル接続では、opaque-portまたはappProtocolの構成が必要になる場合があります。また、アプリケーションが開始するTLSはHTTPインスペクションでは判別できません。不透明なトラフィックもプロキシを通過しますが、スキップ対象のポートはプロキシを迂回します。

[メッシュ拡張](https://linkerd.io/docs/tasks/adding-non-kubernetes-workloads/)を利用して、VMや物理マシンを統合できます。これにはExternalWorkloadの登録と、外部ID／ブートストラップ経路が含まれます。これは一律にサポート対象外というわけではありません。ネットワーク到達性、DNS、プロキシのインストール、信頼設計には、通常のPodインジェクションを超える要件が加わります。上流チュートリアルのブートストラップ手順を簡略化した方法は、本番環境向けの設計ではありません。

## ドキュメント構成

| ドキュメント | 説明 |
|---|---|
| [インストールとセットアップ](01-installation.md) | 正確なリリース／互換性、CLI／Helm、信頼情報、高可用性、拡張機能 |
| [アーキテクチャ](02-architecture.md) | コントローラー、プロキシ、証明書階層 |
| [トラフィック管理](03-traffic-management.md) | Gateway API、レガシーなServiceProfile、再試行／タイムアウト、トラフィック分割 |
| [セキュリティ](04-security.md) | mTLSの適用範囲、認可、CAローテーション |
| [可観測性](05-observability.md) | メトリクス、Viz、外部バックエンド、トレース |
| [マルチクラスター](06-multi-cluster.md) | ミラーリング／フェデレーション、ネットワーク経路、信頼、認証情報 |
| [ベストプラクティス](07-best-practices.md) | 運用上の検証、パフォーマンス、トラブルシューティング |

## クイックスタート

### 1. CLIと前提条件を選択する

選択したOS／アーキテクチャと正確なリリースについて、[インストールガイド](01-installation.md)に従ってください。CLIの出力が意図したディストリビューションと一致することを確認してください。バージョンを固定しないインストーラーが古い安定版をインストールすると決めつけないでください。Gateway API CRDは前提条件であり、インストール済みのバンドルは、それを使用するすべてのコントローラーと互換性がなければなりません。

```bash
linkerd version --client
kubectl config current-context
kubectl get crd httproutes.gateway.networking.k8s.io   -o 'jsonpath={.metadata.annotations.gateway\.networking\.k8s\.io/bundle-version}'
linkerd check --pre
```

### 2. マニフェストを生成し、確認してインストールする

選択したCLIと前提条件を使用する、新規の管理されたラボ環境では、CLIでマニフェストを生成します。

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

デフォルトのCLIセットアップでは、有効期間が設定された信頼情報が生成されます。共有信頼を利用するマルチクラスター構成が、そのまま使える状態で用意されるわけではありません。再現性が高く長期間運用できるインストールでは、ドキュメントに記載されたHelm／CAのライフサイクル手順に従ってください。この確認ではオフラインでのマニフェスト生成とCLI構文を検証しましたが、実環境へのインストールは行っていません。

### 3. 対象のアプリケーションを追加する

既存の対象NamespaceとDeploymentに対して、`my-app`の2箇所を実際の対象に置き換えてください。

```bash
kubectl annotate namespace my-app linkerd.io/inject=enabled
kubectl -n my-app rollout restart deployment/my-app
kubectl -n my-app rollout status deployment/my-app
linkerd check --proxy -n my-app
```

既存のアノテーションと競合する場合は、自動的に上書きせず内容を確認してください。新たに作成されるPodにのみインジェクションが適用されます。また、ローリング再起動では、ワークロードのreadiness／容量を保護する仕組みが必要です。代わりに、確認済みのアプリケーションマニフェストに対して手動インジェクションを実行できます。すべての稼働中Deploymentに対して、例外なくinject/applyを一巡させる方法は避けてください。

### 4. 必要に応じてVizを追加する

```bash
linkerd viz install > linkerd-viz.yaml
# Review the extension's backend, resources and retention.
kubectl apply -f linkerd-viz.yaml
linkerd viz check
linkerd viz dashboard
```

Vizはオプションであり、独自のライフサイクル管理が必要です。デフォルトのメトリクス構成は、あらゆる本番環境に適した保存期間／高可用性の設計ではありません。

## Linkerdコンポーネントの状態を確認する

```bash
# Core installation/control-plane checks.
linkerd check
# Data-plane proxy checks in the selected namespace.
linkerd check --proxy -n my-app
# Requires the configured Viz extension.
linkerd viz stat deploy -n my-app
linkerd viz tap deploy/my-app -n my-app
```

Tapで観測できるのは、サポート対象のHTTPリクエストイベントです。すべてのTCP経路、パケット、暗号化境界を確認できるわけではありません。

## 基本概念

### データプレーンプロキシ

Rust製のlinkerd-proxyは、メッシュに参加させたワークロードと並行して動作します。構成されたTCP経路を処理しますが、スキップ対象のポート、メッシュ化されていないエンドポイント、プラットフォームの制約は個別に確認する必要があります。HTTPレベルの動作には、検出可能なHTTPトラフィックが必要です。Podあたりのリソース使用量が一定だと仮定せず、リソース使用量とレイテンシを測定してください。

### サービスディスカバリー

DestinationおよびPolicyコンポーネントはService／エンドポイントの状態を監視し、ルーティング情報を提供します。ServiceProfileとGateway APIは別個の構成経路であり、優先順位と機能サポートはバージョンによって異なります。意図するすべてのServiceポートが宣言されていることを確認してください。前述の過去の破壊的変更に関する注記も参照してください。

### 自動mTLS

ドキュメントに記載されたデフォルトのワークロード証明書の有効期間は24時間で、自動更新されます。IDはPodごとに固有ではなく、PodのServiceAccountに紐づきます。信頼アンカーと発行者の認証情報は、それぞれ別のライフサイクルを持ちます。CLIがデフォルトで生成する認証情報は1年後に期限切れとなるため、計画的なローテーションが必要です。

メッシュ化されたTCPピア間ではmTLSが使用されますが、メッシュ化されていないピアとの間のトラフィックやスキップ対象のポートは、この自動保証の対象外です。デフォルトのインバウンドポリシーは、メッシュ化されていない通信の平文を受け入れます。それを拒否する必要がある場合は、認可ポリシーを使用してください。マルチクラスター通信には、共有信頼と明示的な接続性が必要です。

## 次のステップ

1. [インストールとセットアップ](01-installation.md)
2. [アーキテクチャ](02-architecture.md)
3. [インストールクイズ](../../quizzes/service-mesh/linkerd/installation.md)、[アーキテクチャクイズ](../../quizzes/service-mesh/linkerd/architecture.md)、[トラフィッククイズ](../../quizzes/service-mesh/linkerd/traffic-management.md)
4. [セキュリティクイズ](../../quizzes/service-mesh/linkerd/security.md)、[可観測性クイズ](../../quizzes/service-mesh/linkerd/observability.md)、[マルチクラスタークイズ](../../quizzes/service-mesh/linkerd/multi-cluster.md)

## 参考資料

- [Linkerdドキュメント](https://linkerd.io/docs/overview/)
- [リリーストラック](https://linkerd.io/releases/)と[インストール](https://linkerd.io/docs/tasks/install/)
- [Gateway API](https://linkerd.io/docs/features/gateway-api/)と[リクエストルーティング](https://linkerd.io/docs/features/request-routing/)
- [自動mTLSと注意事項](https://linkerd.io/docs/features/automatic-mtls/)と[TCP／プロトコル処理](https://linkerd.io/docs/features/protocol-detection/)
- [CNCFプロジェクト記録](https://www.cncf.io/projects/linkerd/)
- [Linkerd GitHub](https://github.com/linkerd/linkerd2)、[コミュニティ](https://slack.linkerd.io/)、[Buoyantブログ](https://buoyant.io/blog)
