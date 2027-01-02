# 08. Envoy 向け Elastic Load Balancing：マネージド Envoy データプレーン

> **最終更新日**: 2026年12月28日
> **ラボの範囲**: 机上演習のみです。移行判断記録を紙に書きます。この章ではプロキシ、ロードバランサー、CloudFront ディストリビューション、セキュリティグループ、IAM ロール、Kubernetes オブジェクトを作成せず、いかなるシステムにもトラフィックを送信しません。以下の YAML は読むためのものであり、適用するためのものではありません。
> **検証状況**: 2026年12月15日に、2026年11月25日付の AWS What's New の投稿、『ELB for Envoy User Guide』（製品の概要、プロキシの仕組み、プロキシが Envoy を実行する方法、設定上限、AWS WAF、メトリクス、ログ、暗号化、クォータ、プロキシメトリクスの表示、ACM 証明書を使った TLS、Kubernetes での ELB for Envoy の使用、Kubernetes の概要と利用開始手順）、Elastic Load Balancing の FAQ と料金ページ、CloudFront VPC origins ページ、AWS 所有の `elb-envoy-remote-infra-provider` v1.0.0 のドキュメントと CRD リファレンス、Envoy Gateway v1.10.0 の API 型、Network Load Balancer の CloudWatch メトリクスページ、Envoy xDS プロトコル、ヘルスチェック、コマンドライン、Wasm、クラスタ統計、HTTP 接続マネージャー統計のページを読みました。**未検証事項**: ELB for Envoy プロキシを CloudFront VPC origin にできるかどうか（CloudFront のページには ALB、NLB、EC2 インスタンスのみが記載されているため、この章では非対応として扱います）、AWS が適用するパッチの際に各ノードがどれだけの時間ドレインするか（独自の設定更新時の60秒のドレインのみ記載されています）、既存のプロキシを新しい Envoy マイナーバージョンにどう移行するか、ターゲットグループをプロキシターゲットとしてどう使うか、AWS App Mesh のサポート終了と何らかの関係があるか。デプロイも測定も行っていません。最後にある[東京編](#measured-tokyo)は2026年12月28日に追加されたもので、シリーズ投稿で公開された測定結果を報告しており、この記述の対象外です。

この章を終えると、Envoy が Elastic Load Balancing（ELB）for Envoy プロキシとして実行される場合に AWS が運用するものと、引き続き自分たちが責任を持つもの、設定がプロキシに届く仕組み、ALB、NLB、GWLB、VPC Lattice、セルフマネージド Envoy Gateway、Istio ingress gateway と並べたときの位置づけ、Envoy Gateway のインストールでデータプレーンを移行する方法、そして現時点で移行を**見送るべき**と判断する根拠を説明できるようになります。

この章では Gateway API オブジェクト（[Kubernetes Gateway API](./04-gateway-api.md)を参照）や AWS Load Balancer Controller（[AWS Load Balancer Controller](./03-aws-lb-controller.md)を参照）を再解説しません。コースのエッジ経路（CloudFront → VPC origin → internal ALB または NLB）は[エキスパートワークブック08](./expert/08-cdn-edge-delivery.md#edge-origin-path)、エッジ WAF の設計は[エキスパートワークブック09](./expert/09-edge-security-waf-ddos.md)と[WAF、エッジ、API セキュリティ](../security/14-waf-edge-api-security.md)で扱います。クラウドにおける L4 と L7 のロードバランシングの位置づけは、[ネットワーク基礎 第4部](../basics/06-network-fundamentals-part4.md)にまとめています。L4 ロードバランサーの内部動作（[エキスパートワークブック10](./expert/10-l3-l4-switching-load-balancing.md)）と WAF ルール作成（[エキスパートワークブック11](./expert/11-waf-rule-engineering.md)）を扱う関連章では、それぞれのレイヤーをさらに詳しく説明します。

**準備するもの:** テキストエディターと AWS、Envoy Gateway のドキュメント。AWS アカウントは不要です。自分で構築する場合は、ELB for Envoy の時間料金と Load Balancer Capacity Unit（LCU）料金、ターゲットとコントロールプレーンの EC2 または EKS 料金、データ転送料金、CloudWatch 料金が発生します。**その費用とクリーンアップは、受講者自身の責任です**。GA 時点ではアジアパシフィック（ソウル）で提供されていません（セクション11）。

## 1. 問いを意識して読む

この章に記載した数値と動作は、左端の列にあるページに基づいています。最後の列にある問いを念頭に、それぞれを読んでください。

| 読むもの | 重要な理由 | 自分の言葉で答える問い |
|---|---|---|
| [ELB for Envoy とは？](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)、[What's New: GA](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) | 範囲と責任分担 | ユーザーガイドが利用者の責任として挙げる3項目と、サービスの責任として挙げる4項目は何ですか？ |
| [プロキシが Envoy を実行する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)、[Envoy の設定](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) | 設定の適用方法 | どの bootstrap フィールドが受け付けられますか？ API は通るものの `envoy --mode validate` に失敗する設定はどうなりますか？ |
| [設定の上限と非対応機能](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) | 拡張機能との互換性 | 移行前に削除する必要がある Envoy 機能は何ですか？受け付けられる Wasm ランタイムはどれだけですか？ |
| [プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)、[VPC origins でアクセスを制限する](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) | ネットワーク上の配置 | プロキシを `internal` にできますか？また、CloudFront VPC origin が接続可能なリソースの一覧に含まれていますか？ |
| [Kubernetes の概要](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)、[コントローラーの移行ガイド](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md) | EKS での手順 | 既存の Envoy Gateway インストールを切り替えるのではなく、並行して移行するのはなぜですか？ |
| [プロキシメトリクス](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html)、[プロキシログ](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html) | 証拠 | 対応する名前のメトリクスがない ALB メトリクスは何ですか？また、`UpstreamResponseTime` はどの単位で報告されますか？ |
| [ELB の料金: ELB for Envoy](https://aws.amazon.com/elasticloadbalancing/pricing/)、[クォータ](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html) | 費用と上限 | Wasm や外部認可を追加すると、どの LCU ディメンションが増えますか？ |

読み終えたら、1つの Gateway のリクエスト経路を描き、各ボックスの責任者（AWS、プラットフォームチーム、アプリケーションチーム）を記入してください。答え合わせはセクション4でできます。

## 2. マネージド Envoy が必要な理由

Envoy Gateway、Contour、Istio ingress gateway、または素の Envoy を Kubernetes ingress として自分たちで実行するチームは、ルーティングとは無関係な4種類の作業を担います。

| 作業 | セルフマネージドのフリートでの意味 |
|---|---|
| **パッチ適用の頻度** | Envoy のセキュリティリリースごとに、すべてのプロキシと、その下の OS またはノードイメージにも適用する必要があります。リポジトリの[Istio 概要](../service-mesh/istio/README.md)にあるのが典型例です。1つの Istio セキュリティ情報で複数の Envoy 脆弱性が扱われ、修正には計画したアップグレードが必要でした |
| **CVE にさらされる期間** | 脆弱性の公表からロールアウトまで、エッジプロキシでは既知の脆弱性があるバイナリが稼働します |
| **スケーリング** | レプリカ数、HPA、PodDisruptionBudget、Availability Zone をまたぐノード容量、手前に配置する NLB |
| **影響範囲** | ワークロードとノードを共有するプロキシは、そのカーネルも共有します。プロキシのゼロデイ脆弱性はノードレベルの問題になります |

一般的な代替策は ALB です。運用とパッチ適用を AWS が担います。その代わり、Envoy のプログラマビリティは失われます。ALB は独自のルールとアクションを評価しますが、Lua スクリプト、Wasm フィルター、外部処理サービスをロードすることはできません。

ELB for Envoy はその中間を狙います。AWS は、各ロードバランサー専用の Nitro ハードウェア分離 EC2 インスタンス上でオープンソース Envoy を実行すると説明しています。そのため、「Envoy のゼロデイ脆弱性が発生しても、自分のロードバランサー内にとどまる」一方、利用者は**既存の Envoy 設定、拡張機能、コントロールプレーンを持ち込む**ことができます（[What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)）。製品ページには、「Application Load Balancer と同じシングルテナントアーキテクチャを使用」し、VPC 暗号化がデフォルトで有効とあります（[製品ページ](https://aws.amazon.com/elasticloadbalancing/elbproxy/)）。ユーザーガイドの説明はより限定的ですが、そのまま押さえておく価値があります。ALB と NLB は「一般的なロードバランシングのニーズのほとんどに適した選択肢」であり、ELB for Envoy はマネージドサービスとして Envoy の全機能を必要とする利用者向けです（[what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)）。

## 3. サービスに渡すもの

作成するリソースは**プロキシ**です。クライアントにとっての単一の接点であり、利用者の設定で Envoy を実行します。作成時に以下を指定します（[what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)）。

| 入力 | ユーザーガイドの補足 |
|---|---|
| 設定ファイル | 利用者の Envoy **bootstrap YAML**（`configurationFile`） |
| 設定アーカイブ（任意） | bootstrap が参照するファイルの ZIP。Envoy がファイルシステムのルートとして認識するディレクトリに展開されます。アーカイブ内のルートにある `envoy.yaml` は無視されます |
| プロキシバージョン | Envoy の major.minor（`proxyVersion`）。リリース時点で受け付けられるのは `1.40` のみです。このバージョン内のパッチリリースと OS 更新は AWS が適用します |
| プロキシロール | プロキシがログを公開したり、AWS サービスを呼び出したりするために使う IAM ロール（たとえば `aws_lambda` フィルターを通じた Lambda 呼び出し） |
| サブネット | 1つの VPC 内の異なる Availability Zone に、少なくとも2つ |
| セキュリティグループ | 少なくとも1つ |
| IP アドレス設定 | IPv4 と IPv6 の個別設定（セクション5） |

設定が Envoy に届く方法は3つあり、いずれも同じフリート上で動作します（[プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)）。

1. コンソール、AWS CLI（`aws elb-proxy`）、CloudFormation（`AWS::ElasticLoadBalancingProxy::Proxy`）を使う**静的 bootstrap**。プロキシを更新して設定を変更します。
2. **独自の xDS コントロールプレーン**。bootstrap の `static_resources` でコントロールプレーンのクラスタを宣言し、`dynamic_resources`（LDS、CDS、または ADS）から接続します。「独自の xDS コントロールプレーンは自分で実行する必要があります。ELB for Envoy は提供しません」（[Envoy の設定](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html)）。
3. **Amazon EKS 上の Envoy Gateway**。remote infrastructure provider がプロキシを作成し、Envoy Gateway が xDS を提供します（セクション8）。

bootstrap で受け付けられるフィールドには制限があります。トップレベルで受け付けられるのは次のフィールドのみで、それ以外を指定すると呼び出しは失敗します。`static_resources`、`dynamic_resources`、`hds_config`、`stats_sinks`、`stats_config`、`admin`、`application_log_config`、`cluster_manager`、および `node.cluster`（ほかの `node` フィールドは不可）。Envoy のコマンドラインはサービスが管理します。サービスは `--service-node` にインスタンス ID、`--service-cluster` にプロキシ名（`node.cluster` が設定されていない場合）、`--service-zone` に AZ、ドレインタイマー、ログレベルを設定します。**Envoy CLI フラグは指定できません**（[プロキシが Envoy を実行する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)）。

検証は**2段階**で行われます。`CreateProxy` と `UpdateProxyConfiguration` は、選択したバージョンのスキーマに照らして YAML を同期的に検査し（不明なフィールド、`typed_config` の型、proto 制約）、フィールド名を示す `ValidationException` を返して失敗します。Envoy を起動または再起動する前に、サービスは完全な設定に対して `envoy --mode validate` も実行します。この段階に失敗した設定は適用されず、更新の場合は**以前の設定でトラフィックの処理が続きます**。この2段階目では、たとえば参照先のファイルが存在するかなど、Envoy が起動時に行う検査も対象になります。設定アーカイブに存在しないファイルを指す bootstrap は、API 呼び出しには通りますが、この段階で失敗します（[プロキシが Envoy を実行する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)）。スキーマに受け付けられたとしても、拡張機能がサービスの Envoy ビルドに組み込まれているとは限りません。拡張機能がなければ2段階目で失敗します（[上限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)）。

**ACM を使った TLS。** ACM 証明書（同じアカウント、同じリージョン）をコンソールまたは `aws elb-proxy associate-certificate` でプロキシに関連付けます。CloudFormation では関連付けられません。`aws elb-proxy list-certificate-associations` に `active` と表示されるまで待ちます。リスナーの `DownstreamTlsContext` では、`common_tls_context.tls_certificate_sds_secret_configs` に証明書の ARN を指定し、`sds_config` は指定しません。実行時にプロキシが証明書を提供するため、設定に秘密鍵を置く必要はありません（[ACM 証明書を使って TLS を終端する](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)）。

### 例題：移行前に bootstrap を分類する

エッジ Envoy のセルフマネージド bootstrap に、以下の5項目があるとします。上記のページを基に、それぞれ判定してください。

| 既存 bootstrap の項目 | 判定 | 理由 |
|---|---|---|
| `xds_cluster` を含む `static_resources` と `dynamic_resources.ads_config` | 維持 | どちらのフィールドも受け付けられ、更新の種類に制限なく xDS を利用できます |
| `node.id: edge-1` | 削除 | 受け付けられるのは `node.cluster` のみです。ノード ID はサービスがインスタンス ID に設定します |
| HTTP connection manager の `envoy.access_loggers.file` | 置き換え | xDS 経由で渡される場合も含め、File、stderr、stdout ロガーは拒否されます。OpenTelemetry、HTTP または TCP gRPC、Fluentd ロガーを使用してください |
| コンテナ引数内の `--concurrency 4` | 削除 | CLI フラグはサービスが管理します |
| `vm_config.runtime: envoy.wasm.runtime.wamr` の Wasm フィルター | 変更 | 受け付けられるのは V8（`envoy.wasm.runtime.v8`）のみです。ランタイムを空欄にすると V8 がデフォルトになります |

## 4. 責任分担とリクエスト経路

<a id="responsibility-split"></a>

| 対象 | AWS | 利用者 | 出典 |
|---|---|---|---|
| プロキシのコンピューティングとフリート | 「ELB for Envoy アカウント内」で、Nitro 分離の専用 EC2 インスタンスを使ってフリートを実行・運用 | サイズの検討は不要。レプリカも HPA もなし | [Kubernetes で ELB for Envoy を使用する](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html)、[What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) |
| スケーリングと可用性 | 負荷を測定し、スケーリングして、少なくとも2つの AZ で実行 | サブネットを選び、サブネット内の空き IP アドレスを確保 | [what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)、[プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| OS のパッチ | 定期的な OS パッチを適用 | なし | [what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html) |
| Envoy のパッチと CVE | CVE を監視し、選択したマイナーバージョン内の Envoy パッチリリースを適用。新しいオープンソースリリースの適格性を確認。トラフィック劣化時の自動ロールバックを伴う、AZ をまたいだローリング更新（FAQ） | マイナーバージョンを選び、AWS Health Dashboard でサポート終了の警告が出たらアップグレードを計画 | [プロキシが Envoy を実行する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)、[FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/)、[製品ページ](https://aws.amazon.com/elasticloadbalancing/elbproxy/) |
| バージョンのライフサイクル | サービス上で各 Envoy バージョンを2年間サポート（FAQ では上流の1年間と比較） | サポート終了前に移行 | [FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| Envoy の設定 | 2段階で検証し、JA3/JA4 用 TLS inspector、ヘルスおよび管理拡張機能を挿入。web ACL を関連付けると AWS WAF フィルターも挿入 | 正しさ、パフォーマンスチューニング、デバッグ、可視化ツール | [what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)、[プロキシが Envoy を実行する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| コントロールプレーン | 提供しない | 独自の xDS サーバー（たとえば Envoy Gateway）、その可用性、証明書、アップグレード | [Envoy の設定](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) |
| 拡張機能と関連サービス | Envoy ビルドを実行 | Lua スクリプト、Wasm モジュール、`ext_proc` と `ext_authz` のサービス、およびそれらの容量 | [上限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| ネットワーク | データプレーン ENI を利用者のサブネットに配置 | サブネット、セキュリティグループ、ターゲットへのルーティング、プロキシロール、ACM 証明書、web ACL、任意の KMS キー | [プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)、[暗号化](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html) |

責任の帰属先に注意してください。ユーザーガイドの責任一覧には「定期的なオペレーティングシステムパッチの適用」と「新しいオープンソース Envoy リリースの適格性確認」とあります。Envoy の CVE に対する自動パッチ適用は、What's New の投稿、FAQ、および選択したバージョン内のパッチリリースが適用されるという記述に基づいています。FAQ にあるロールバックの約束は、自分たちの変更記録で確認するサービス動作として扱い、自分たちのカナリアの代わりにはしないでください。

<a id="request-path"></a>

次の図は、セルフマネージド Envoy Gateway を使ったコースの検証済みエッジ経路と、現時点で ELB for Envoy がサポートする経路を比較しています。破線はセクション5で説明する未対応部分です。

```mermaid
flowchart LR
  subgraph today["Today: self-managed Envoy Gateway (course edge pattern)"]
    CF1["CloudFront"] --> VO1["VPC origin"] --> NLB1["internal NLB<br/>security group attached"] --> EP1["Envoy proxy pods<br/>you patch and scale"] --> BP1["Backend pods"]
  end
  subgraph managed["ELB for Envoy: VPC-internal clients"]
    CL2["Clients in the VPC<br/>or connected networks"] --> PX2["internal proxy ENIs<br/>your subnets, your SGs"]
    PX2 -->|"pod IPs from EDS"| BP2["Backend pods"]
    PX2 -->|"xDS, mTLS, TCP 18000"| EG2["Envoy Gateway pod<br/>plus provider sidecar"]
    EG2 -->|"ELB for Envoy and EC2 APIs"| API2["ELB for Envoy API"]
  end
  CF2["CloudFront"] -.->|"not a documented VPC origin type"| PX2
```

マネージド経路を左から右にたどります。クライアントがプロキシの DNS 名を解決し、利用者のセキュリティグループと任意の web ACL の設定に従ってトラフィックがデータプレーン ENI に入り、Envoy が利用者の設定を実行し、ターゲットに接続します（[プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)）。Envoy Gateway を使う場合、プロキシは相互 TLS を使って TCP 18000 で Envoy Gateway Pod の IP アドレスから設定を取得し、TCP 18002 で Wasm モジュールをダウンロードして、トラフィックを**Pod の IP アドレスに直接**送信します。そのため、Amazon VPC CNI などを使い、Pod IP が VPC 内でルーティング可能でなければなりません（[コントローラー: 仕組み](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)）。

## 5. ネットワーク上の配置：スキーム、セキュリティグループ、CloudFront とのギャップ

<a id="edge-gap"></a>

**スキーム。** 各プロキシには IPv4 と IPv6 の設定があり、それぞれ `off`、`internal`、`internet-facing` を指定できます。両方を `off` にはできません。また、2つのアドレスファミリー間で `internal` と `internet-facing` を混在させることもできません。この設定は**変更不可**です。変更するには、新しい DNS 名を持つ新しいプロキシを作成します。internal プロキシのプライマリ名は `internal-<dnsName>` です。internal IPv4 アドレスはサブネットのプライマリ CIDR から割り当てられます（[プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)）。つまり internal の VPC 限定スキームがあり、これはこのコースの要件に合致します。

**セキュリティグループ。** プロキシの VPC 内に少なくとも1つ必要です。プロキシへの通信と、プロキシから送信される通信を制御します。ユーザーガイドの IPv6 の例では、internet-facing プロキシの送信元に `::/0` を指定しています。このコースでは internet-facing プロキシを使わないため、受信元にはプライベート CIDR、プレフィックスリスト、セキュリティグループ参照のみを使います。Envoy Gateway コントローラーには独自の落とし穴があります。フロントエンドセキュリティグループを管理する場合、**`ingressCidrs` を設定しないと `0.0.0.0/0`（IPv6 の場合は `::/0` も）がデフォルトになり、internal プロキシでは VPC 内または接続ネットワーク上の誰からでもアクセスできる**ことになります（[コントローラー: セキュリティグループ](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md)）。必ず `ingressCidrs` にクライアント範囲を設定するか、独自のセキュリティグループを指定してください。`ingressPrefixLists` は CIDR に加えて管理対象プレフィックスリストを送信元として追加しますが、`ingressCidrs` を設定しない場合の `0.0.0.0/0` のデフォルトを置き換えるわけではありません。コントローラーはフロントエンドグループの受信ルールをリスナーとこれらの送信元に正確に合わせて維持し、**次回の調整時に手動で追加したルールを削除します**。そのため、追加ポート（Prometheus 用の `19001` など）が必要な場合は、独自のセキュリティグループを使ってください。

**コネクショントラッキング。** セキュリティグループのコネクショントラッキングが必要なフローは、Envoy の設定では延長できない固定タイムアウトの対象になります。確立済み TCP のアイドル時間は4,000秒、単一の UDP リクエスト／レスポンスフローは30秒、UDP ストリームは60秒です。

**クライアントアドレス。** コントローラーの移行ガイドによると、バックエンドからはクライアントのアドレスではなく、**AWS 所有のアドレス**が `X-Forwarded-For` と `X-Envoy-External-Address` に見えます。クライアント IP をキーにする認可、レート制限、監査のロジックは、移行前に再設計する必要があります。

**まだ提供されていないアドレスと連携機能。** 同じガイドには、**静的 IP アドレス（Elastic IP など）、AWS PrivateLink エンドポイントサービス、AWS Global Accelerator エンドポイントはいずれも提供されない**とあり、これらに依存する NLB の利用者には、まだ移行しないよう案内しています（[移行ガイド](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#nlb-features-that-arent-supported-yet)）。

**CloudFront とのギャップ。** コースで唯一のパブリックな入口は、VPC origin を通じて internal ロードバランサーに接続する CloudFront です。CloudFront のページでは、VPC origin として**Application Load Balancer、Network Load Balancer、EC2 インスタンス**を挙げ、Gateway Load Balancer を除外しています（[VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)）。ELB for Envoy はその一覧に含まれておらず、この章で読んだ ELB for Envoy のページにも CloudFront への言及はありません。したがって、次のように扱います。

- ELB for Envoy プロキシを `internet-facing` にして、その前段に CloudFront を置くことは**しないでください**。これは「パブリックなのは CloudFront のみ」というコースのルールを破り、インターネットから直接到達できるオリジンを残します（[エキスパートワークブック09、オリジン隠蔽](./expert/09-edge-security-waf-ddos.md)）。
- internal ALB または NLB をプロキシの前段にチェーンする方法（プロキシ ENI を指す IP ターゲットなど）は**ドキュメントに記載されていません**。サービスはプロキシをスケーリングし、そのアドレスを管理するため、そのようなターゲットは古くなる可能性があります。未検証であり、対象外として扱ってください。
- エッジトラフィックについては、現在サポートされている設計は引き続き CloudFront → VPC origin → internal ALB または NLB です。その背後で Envoy データプレーンをセルフマネージドで使うか、使わないかのどちらかです。ELB for Envoy は、internal API、VPC 接続ネットワーク間の東西トラフィックの入口、クライアントがプライベートにアクセスするプラットフォーム ingress など、**VPC 内向け**のトラフィックに適しています。

設計レビューのたびに VPC origins ページを再確認してください。AWS がこの機能を文書化したときにのみ、答えが変わります。

## 6. 拡張性：引き継げるものと引き継げないもの

| 機能 | ELB for Envoy での状況 | 出典 |
|---|---|---|
| Lua（`envoy.filters.http.lua`、Lua cluster specifier、Lua string matcher） | 標準ライブラリに制限あり。`io`、`debug`、`package`、`ffi`、`jit` は利用不可。`load`、`require`、`collectgarbage` なども利用不可。`os` は `clock`、`date`、`difftime`、`time` に限定。ソーステキストのみで、バイトコードは不可 | [上限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| WebAssembly | フィルター、アクセスロガー、bootstrap 拡張機能、統計シンクで V8 ランタイムのみ使用可能 | [上限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 外部処理（`ext_proc`） | サポートされるカスタマイズとして明記 | [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)、[FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| 外部認可（`ext_authz`） | 非対応一覧には記載されていません。料金ページでは「外部認可」をコンピューティング負荷の高い設定として挙げており、Envoy Gateway コントローラーは `SecurityPolicy` の `ext_authz` サービス向けにノードセキュリティグループのルールを開きます。構成ごとに `envoy --mode validate` の段階で検証してください | [料金](https://aws.amazon.com/elasticloadbalancing/pricing/)、[コントローラー: 仕組み](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md) |
| Lambda の呼び出し（`envoy.filters.http.aws_lambda`） | ドキュメントに記載あり。プロキシロールを使って署名 | [Lambda の呼び出し](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html) |
| 動的モジュール（`envoy.*.dynamic_modules`） | **非対応** | [上限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| File、stderr、stdout のアクセスロガーおよび `admin.access_log_path` | **拒否**。xDS 経由でも同じです。これらを含む更新は適用されません | [上限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| ネットワーク名前空間フィールド、Envoy CLI フラグ | **非対応** | [上限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Admin インターフェース | 公開されません。有効にした場合も、サービスのドキュメントにあるアクセス制御、パス、メソッドのみ適用されます | [上限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| グローバルレート制限（Envoy Gateway） | remote provider では**非対応**です。`type: Local` を使ってください（プロキシインスタンスごとにカウント） | [コントローラー: 互換性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |

**上流とターゲット。** ALB のようにターゲットグループやターゲットタイプを選択する仕組みはありません。上流は、利用者の設定または xDS から取得する Envoy クラスタです。アーキテクチャのセクションでは EKS Pod、EC2 インスタンス、または「ターゲットグループ」をターゲットの例に挙げていますが、読み込んだページにはターゲットグループの参照方法が記載されていないため、ここでは扱いません。したがって、ターゲットのヘルスチェックは Envoy 自身の機能（クラスタ上のアクティブチェック、外れ値検出、または受け付けられる `hds_config` フィールドを使ったヘルスディスカバリーサービス）となり、利用者が設定します（[Envoy のヘルスチェック](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)）。

**AWS WAF。** 任意機能であり、リージョンの web ACL は利用者が用意します。サービスはすべての `HttpConnectionManager` で router フィルターの直前に WAF フィルターを挿入するため、**利用者独自の HTTP フィルターを実行した後**にリクエストを検査します。ヘッダーと、本文の先頭最大64 KBを送信します（AWS WAF が実際に検査する量は引き続き保護パックの本文検査上限に従います。[AWS WAF Developer Guide](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-setting-body-inspection-limit.html)によると、デフォルトは16 KBで、最大64 KBまで設定できます）。通常の `tcp_proxy` など、他のネットワークフィルターを通るトラフィックは検査されません。HTTP/3 では JA3/JA4 フィンガープリントを使えません。また、**デフォルトでは AWS WAF が利用できない場合にリクエストをブロックします**（`waf.fail_open.enabled` は `false`）（[AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)）。カスタム `ext_authz` を使う場合は、フィルターの順序が重要です。認可フィルターが WAF より先にリクエストを受け取ります。

## 7. 判断マトリクス

<a id="decision-matrix"></a>

ALB、NLB、GWLB、VPC Lattice、Istio のセルは定性的な説明とし、各項目を扱うコースのページを参照しています。ELB for Envoy の列はセクション3～6と11の情報に基づいています。

| 選択肢 | レイヤー | 拡張性 | コントロールプレーン | データプレーンのパッチ適用者 | 料金モデル | Kubernetes 連携 | CloudFront VPC origin の背後 |
|---|---|---|---|---|---|---|---|
| **ALB** | L7 HTTP/HTTPS | リスナールールとアクション、組み込み認証。カスタムフィルターなし | AWS（ELB API） | AWS | 時間料金と LCU（[料金](https://aws.amazon.com/elasticloadbalancing/pricing/)） | [AWS Load Balancer Controller](./03-aws-lb-controller.md) による Ingress と Gateway API | はい |
| **NLB** | L4 TCP/UDP/TLS | L7 の拡張機能なし | AWS | AWS | 時間料金と NLCU（Network Load Balancer Capacity Unit） | コントローラー経由の `Service` type `LoadBalancer`（[internal NLB](./03-aws-lb-controller.md)） | はい。セキュリティグループの関連付けが必要 |
| **GWLB** | サードパーティの仮想アプライアンスを経由するようトラフィックを転送（[FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/)） | アプライアンスが提供する機能 | AWS とアプライアンスベンダー | AWS（LB）、利用者またはベンダー（アプライアンス） | 時間料金と GLCU（Gateway Load Balancer Capacity Unit）。エンドポイントは別料金 | Ingress コントローラーのターゲットではない | いいえ（対象外） |
| **ELB for Envoy** | Envoy のリスナー定義による L4 と L7 | Lua（制限あり）、Wasm（V8）、`ext_proc`、`ext_authz`（ビルドごとに検証）。動的モジュール、ファイルロガー、CLI フラグは不可 | **利用者**：静的 bootstrap または独自の xDS サーバー | AWS：選択したマイナーバージョン内の OS と Envoy のパッチリリース | 時間料金と、処理バイト数、フロー、コンピューティング、メモリに応じた LCU | Envoy Gateway remote infrastructure provider（`v1alpha1`） | **未文書化**（セクション5） |
| **セルフマネージド Envoy Gateway** | L4 と L7 | グローバルレート制限、ファイルアクセスログを含む Envoy Gateway の全機能 | クラスタ内の Envoy Gateway | **利用者**（Envoy Gateway と Envoy のリリース、ノード OS） | ノードのコンピューティング料金と前段の NLB または ALB | ネイティブ Gateway API（[Gateway API](./04-gateway-api.md)） | 前段の NLB 経由で可能 |
| **Istio ingress gateway** | L4 と L7 | `EnvoyFilter`、`WasmPlugin`、Istio ポリシー（[EnvoyFilter](../service-mesh/istio/advanced/03-envoy-filter.md)） | istiod | Istio リリースを通じて**利用者**（[Istio 概要](../service-mesh/istio/README.md)） | ノードのコンピューティング料金と前段のロードバランサー | Istio API と Gateway API | NLB または ALB 経由で可能 |
| **VPC Lattice** | サービス間アプリケーションネットワーキング。HTTP/HTTPS/gRPC サービスと別個の TCP リソースアクセス | ルーティングルールと IAM 認証ポリシー。カスタムフィルターなし | AWS | AWS | リクエスト、データ、リソースの料金（[VPC Lattice](./02-vpc-lattice.md)を参照） | AWS Gateway API Controller | VPC origin の一覧にはなく、インターネット向けの入口でもない |

読み方：カスタム Envoy コードが**不要**なら、ユーザーガイド自身が述べるとおり、引き続き ALB または NLB がデフォルトの選択肢です。Envoy 拡張機能**と**パブリックエッジの両方が必要なら、現時点ではコースのパターンである CloudFront → VPC origin → internal NLB → セルフマネージド Envoy データプレーンを維持し、パッチ適用も自分たちで行います。ELB for Envoy は、パッチ適用とスケーリングの負担が主なコストであり、すべての拡張機能が検証を通る場合に、**プライベート**な Envoy の入口として最も適しています。

## 8. EKS での手順：Envoy Gateway データプレーンの移行

<a id="eks-migration"></a>

**維持されるものと変更されるもの。** オープンソースのコントローラー `elb-envoy-remote-infra-provider` は Envoy Gateway の remote infrastructure provider API を実装しています。Envoy Gateway Pod のサイドカーとして実行され、Unix ドメインソケット経由で Envoy Gateway と通信します。`ELBProxyConfiguration` が関連付けられた Gateway ごとに1つのプロキシを作成し（merged-gateways モードでは GatewayClass ごとに1つ）、Envoy Gateway の xDS サーバーを指す bootstrap を生成し、サブネットとセキュリティグループを管理して、Gateway のアドレスとしてプロキシの DNS 名を公開します。Envoy Gateway は引き続き Gateway API リソースを変換し、xDS 経由でルートを送り続けます（[Kubernetes の概要](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)）。**この連携機能は開発初期段階にあり、API バージョンは `v1alpha1` です。**

「Gateway API リソースを書き換えずに」という表現には、移行ガイドの説明が必要です。

| 告知から受ける印象 | コントローラーの移行ガイドにある説明 |
|---|---|
| provider を「Envoy Gateway と並行して」インストールする | `infrastructure.type: Remote` は、**Envoy Gateway インストール全体**に適用されます。管理下の Gateway はすべて provider を経由します。`ELBProxyConfiguration` のない Gateway には**データプレーンがまったく作成されません** |
| 書き換え不要 | HTTPRoute とポリシーはそのままですが、**Gateway をそれぞれ複製して**（新しい名前、新しい GatewayClass）、移行時に各ルートへ**2つ目の `parentRef` を追加**します |
| プロキシを移動する | プロキシの DNS 名は**新しくなります**。インプレースでの移行ではなく、DNS の重みを使って切り替えとロールバックを行います |
| （記載なし） | **既存のインストールをインプレースで切り替えないでください**。古い Envoy Service はクラスタ内ポート（たとえば listener 80 用の `10080`）に送り続ける一方、リモート Envoy はリスナー固有のポートを待ち受けるため、古い Gateway は `Programmed` のままでもトラフィックを処理できなくなります |

Envoy Gateway の利用者は「ELB for Envoy Extension Server をインストールするだけで、移行は不要」とする FAQ の記述は、ユーザーガイドのコントローラー名や並行移行の手順と一致しません。ユーザーガイドとコントローラーのドキュメントに基づいて計画してください。

**バージョンの固定。** コントローラー v1.0.0 は Envoy Gateway **v1.10**、Envoy **1.40**、Gateway API **v1.6.1**、Kubernetes **v1.34～v1.37** の組み合わせでテストされています。ビルド元となった Envoy Gateway リリースの Envoy バージョンを使ってすべてのプロキシを作成し、既存プロキシのバージョンは変更しません。Envoy Gateway とコントローラーを一緒にアップグレードしてください（[コントローラー: 互換性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)）。コースの[Gateway API の章](./04-gateway-api.md)では、独自の例に Envoy Gateway 1.9.2 を固定しています。そのため、移行時にはまず Envoy Gateway をコントローラーの対応バージョンにアップグレードする必要があります。

同じページに記載されている**その他の前提条件**は次のとおりです。プロキシと同じ VPC 内の EKS ノード、VPC 内でルーティング可能な Pod IP（VXLAN などのオーバーレイは不可）、リモートインストールで Envoy Gateway 独自の**リーダー選出を無効化**（サイドカーが独自のリーダーを選出）、IRSA または EKS Pod Identity によるコントローラーの IAM 権限、standard channel の Gateway API CRD がすべてインストール済みであること、internal プロキシの場合は `kubernetes.io/role/internal-elb` タグ付きサブネット、ファイル以外を出力先とするアクセスログ。Envoy Gateway のデフォルトのアクセスログは `/dev/stdout` に書き込みますが、これはコントローラーに拒否されるファイル出力先です（Gateway に `FailedDeployModel` イベントが記録され、プロキシは作成されません）。そのため、新しい GatewayClass の `EnvoyProxy` では、getting-started の手順と同様に、OpenTelemetry または ALS シンクを使うか、`telemetry.accessLog.disable: true` を設定する必要があります（[コントローラー: 互換性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)、[オブザーバビリティ: ファイル出力先](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md#file-sinks)、[利用開始手順、ステップ3](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)）。

**リモートインストールの Envoy Gateway 設定**（移行ガイドのステップ1にある Helm values の `config.envoyGateway` セクション。フィールド名は Envoy Gateway v1.10.0 API 型と照合済みです。`infrastructure.type` には `Host` または `Remote` を設定でき、`remote.service` は拡張サービスです）。

```yaml
# Envoy Gateway configuration for the SECOND, remote install (side by side)
gateway:
  controllerName: gateway.envoyproxy.io/elb-gatewayclass-controller   # must differ from the existing install
provider:
  type: Custom
  custom:
    resource:
      type: Kubernetes
      kubernetes:
        leaderElection:
          disable: true          # required: the provider sidecars elect the writer
    infrastructure:
      type: Remote
      remote:
        service:
          unix:
            path: /var/run/elb-envoy-remote-infra-provider/server.sock
```

この2つ目の Envoy Gateway は、新しい namespace（ガイドでは `envoy-gateway-elb`）に `--skip-crds` を付けてインストールしてください。既存インストールがすでに CRD を所有しているためです。その namespace の `envoy-gateway` ServiceAccount に、コントローラーの IAM ポリシーを付与します。続いて、`spec.controllerName: gateway.envoyproxy.io/elb-gatewayclass-controller` を指定した新しい GatewayClass（ガイドでは `elb-proxy-aws`）を作成します。既存インストールは従来の controller name（Envoy Gateway のデフォルトは `gateway.envoyproxy.io/gatewayclass-controller`）を維持し、それぞれのインストールが独自の GatewayClass のみを管理するようにします（[移行ガイド、ステップ1と2](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#step-1-install-a-second-envoy-gateway)）。

**コースのルールを満たす internal の `ELBProxyConfiguration`。** 公式の例では、ノート PC からアクセスできるように `internet-facing` を設定しています。ここでは internal とし、コントローラーがデフォルトで許可する広範な ingress を、プライベート範囲に置き換えています。例では [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) の VPC CIDR を指定しています。以下の各フィールドは CRD リファレンスに記載されています（[コントローラー: spec](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)）。

```yaml
apiVersion: gateway.elbproxy.aws/v1alpha1
kind: ELBProxyConfiguration
metadata:
  name: orders-gateway-elb
  namespace: orders                  # same namespace as the Gateway it targets
spec:
  targetRefs:
    - group: gateway.networking.k8s.io
      kind: Gateway
      name: orders-gateway-elb       # the NEW copy of the Gateway
  roleArn: arn:aws:iam::111122223333:role/orders-proxy-role   # treat any change as a replacement with a new address (sources differ, section 10)
  networkConfiguration:
    ipConfiguration:                 # immutable: changing it replaces the proxy and its DNS name
      ipAddressingConfiguration:
        ipv4Addressability: internal
        ipv6Addressability: "off"    # quote "off" so YAML does not read it as false
  ingressCidrs:
    - 10.0.0.0/16                    # VPC CIDR is the widest acceptable source; prefer the client subnets. Never leave unset: the default is 0.0.0.0/0
  attributes:
    # set at creation only: to change it, run aws wafv2 associate-web-acl on the proxy ARN first, then update this value
    - key: waf.web_acl_arn           # optional, regional web ACL in the same Region
      value: arn:aws:wafv2:us-east-1:111122223333:regional/webacl/orders-acl/EXAMPLE
```

サブネットは `kubernetes.io/role/internal-elb` タグから検出されます。自分で指定する場合は、`networkConfiguration.vpcConfiguration.subnets` に少なくとも2つを指定してください。独自の `securityGroups` を指定すると、コントローラーは `ingressCidrs` を無視し、ノードルールも追加しません。その場合は、プロキシから Envoy Gateway（TCP 18000。Wasm 用には18002も）、バックエンド Pod、ミラーターゲット、`ext_authz` および `ext_proc` サービスへ到達できるよう、利用者が許可設定を行う必要があります。コントローラー管理のセキュリティグループを使う場合も、ノードルールが適用されるのはノードセキュリティグループのみです。独自のセキュリティグループを持つ Pod（Pod 用セキュリティグループ、または VPC CNI のカスタムネットワーキング）では、Envoy Gateway Pod のグループで TCP 18000（および18002）、バックエンド Pod のグループでバックエンドポートを許可し、送信元にバックエンドセキュリティグループを指定する必要があります。設定しないと、プロキシは設定を受け取れないか、バックエンドへのリクエストが失敗しますが、**クラスタ内にはエラーが報告されません**（[コントローラー: セキュリティグループ](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md#node-security-group-rules)）。

**後から web ACL を変更する。** このサービスは属性の更新で `waf.web_acl_arn` を変更しません。別の web ACL に切り替えるには、自分の認証情報で `aws wafv2 associate-web-acl --web-acl-arn <new-arn> --resource-arn <proxy-arn>`（関連付けを解除するには `disassociate-web-acl`）を実行してから、属性を新しい ARN に設定するか、エントリを削除して spec とプロキシを一致させます（[コントローラー: AWS 連携](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl)）。一方、`waf.fail_open.enabled` はいつでも変更できます。

**移行中のルート。** 各 HTTPRoute はルールを維持したまま、新しい Gateway を2つ目の親として追加します。移行ガイドにあるとおりです。

```yaml
spec:
  parentRefs:
    - name: orders-gateway           # existing in-cluster Envoy Gateway
    - name: orders-gateway-elb       # new Gateway on the remote install
```

**AWS Load Balancer Controller との関係。** remote provider は [AWS Load Balancer Controller](./03-aws-lb-controller.md) ではなく、ELB for Envoy API と EC2 API を通じてプロキシ自体を作成します。また、「プロキシのアドレスを保持する Kubernetes Service」を作成し、その Service のロードバランサー状態にプロキシの DNS 名を書き込みます。これによって Envoy Gateway は Gateway のアドレスを認識します（[コントローラー: 仕組み](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)）。読んだページには、その Service の type や AWS Load Balancer Controller がどう扱うかは記載されていません。両方のコントローラーが動作する非本番クラスタで競合を確認してください（未検証）。従来の経路では、引き続き AWS Load Balancer Controller が関係します。クラスタ内 Envoy の前段にある NLB は、通常 Service annotation から作成されます。この NLB を `ELBProxyConfiguration` のフィールドに対応付け（scheme は `ipAddressingConfiguration`、subnet は `vpcConfiguration.subnets`、`loadBalancerSourceRanges` は `ingressCidrs`）、切り替え後に削除します。

## 9. オブザーバビリティ：各シグナルから分かること

| シグナル | 場所 | 分かること | 分からないこと |
|---|---|---|---|
| CloudWatch メトリクス、namespace `AWS/ProxyELB`、dimension `LoadBalancer` = プロキシ ARN（[プロキシメトリクスを表示](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html)） | 利用者のアカウント | リクエスト数、下流と上流の HTTP クラス、上流の接続エラーと TLS エラー、`UpstreamResponseTime` | アイドル期間中の情報。メトリクスはリクエストが流れている間のみ報告されます |
| `HTTPCode_Downstream_*` と `HTTPCode_Upstream_*` の比較 | CloudWatch | ステータスコードがプロキシから返されたか、ターゲットから返されたかを大まかに判別 | 正確な帰属。クラスの合計は `RequestCount` と一致せず、1XX のカウントもありません |
| Envoy プロセス（アプリケーション）ログ、ロググループ `/aws/elb-proxy/<proxy-name>`、ENI ごとに1つのストリーム | CloudWatch Logs。プロキシロールで公開 | プロキシインターフェースごとの起動、設定、接続エラー | リクエストごとのアクセスログ |
| アクセスログ | OpenTelemetry、HTTP/TCP gRPC（ALS）、または Fluentd ロガー経由の利用者のログコレクター | リクエストごとの記録 | プロキシからコレクターへ到達できない場合の情報。セキュリティグループルールが不足していても、失敗は通知されません |
| Envoy 統計 | 利用者が設定する `stats_sinks`（たとえば OpenTelemetry）、または独自のセキュリティグループを使ったポート19001の Prometheus pull（コントローラードキュメント） | Envoy 独自のカウンター | 経路を構築しない限り何も得られません |

[プロキシメトリクス](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html)にある、移行時の落とし穴が2つあります。`HTTPCode_ELB_4XX_Count` と `HTTPCode_ELB_5XX_Count` はなく、`UpstreamResponseTime` は**ミリ秒**単位です。一方、ALB の `TargetResponseTime` は秒単位です。同じしきい値を使った ALB 用アラームをコピーすると、1,000倍ずれます。アプリケーションログのデフォルトレベルは `warn` です。ログレベルは CLI フラグではなく、プロキシ属性 `envoy.log_level` または `envoy.component_log_level` で変更します（[プロキシログ](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html)）。VPC から CloudWatch Logs への経路が必要です（このコースのプライベートサブネット設計では VPC エンドポイントを使用）。

## 10. 障害モードと運用

<a id="failure-modes"></a>

| イベント | ドキュメントに記載された動作 | 確認する証拠 | 出典 |
|---|---|---|---|
| 設定ファイルを更新する | Envoy のホットリスタート：新しいプロセスがリスナーを引き継ぎ、古いプロセスは**固定60秒**ドレインします。HTTP/1.1 には `Connection: close`、HTTP/2 には `GOAWAY` が送られます。TCP と WebSocket の接続は**能動的には閉じられず**、ドレインはクライアントが接続を再利用することに依存します | 変更記録、`HTTPCode_Downstream_5XX_Count`、クライアントの再接続エラー | [プロキシが Envoy を実行する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| 60秒以内に2回更新する | 最も古い Envoy プロセスがただちに終了し、その接続が強制的に閉じられることがあります。更新間隔は少なくともドレイン時間を空けてください | 更新時刻 | [上限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| アーカイブのみを更新する | ファイルは再起動なしで配置されます。`watched_directory` のデータソースが新しいファイルを取得します（証明書ローテーション、ファイルベースの xDS） | 再起動がなく、新しいファイルが使われていること | [プロキシが Envoy を実行する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| 設定が `envoy --mode validate` に失敗する | 適用されず、以前の設定で処理が続きます。状態が `action-required` になり、`InvalidCustomerConfigurationContents` が示されることがあります | `aws elb-proxy get-proxy` の `status.reasons`、アプリケーションログ | [プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| AWS が Envoy または OS にパッチを適用する | トラフィック劣化時に自動ロールバックする、AZ をまたいだローリング更新（FAQ）。**パッチ中のノードごとのドレイン時間は未文書化**です。60秒が適用されるとは想定しないでください | AWS Health の通知、イベント前後のエラー率グラフ | [FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| xDS コントロールプレーンに到達できない | 標準 Envoy では「Envoy が受け取った最後の既知の設定は、接続が再確立するまで保持されます」 | Envoy Gateway の可用性、アプリケーションログ内の xDS 接続エラー | [Envoy xDS プロトコル](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol) |
| プロキシのスケーリング中または再起動中にコントロールプレーンが停止する | **AWS のドキュメントに記載されていない推論**：新しい Envoy プロセスは bootstrap のみで起動するため、xDS に到達するまではルートを持ちません。コントロールプレーンを複数レプリカで実行し、その可用性をデータプレーンの一部として扱ってください | 依存する前に非本番環境でテスト | Envoy bootstrap と xDS モデルからの推論 |
| AWS WAF に到達できない | デフォルトではリクエストがブロックされます。`waf.fail_open.enabled: true` にすると、検査せずに通過します | WAF 障害と同時に発生する下流エラーの増加（フェイルクローズでブロックされた場合のステータスコードは未文書化。ルールでブロックされたリクエストは `403 Forbidden`） | [AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)、[コントローラー: AWS 連携](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md) |
| サブネットの空きアドレス切れ、SG の削除、KMS キーの無効化 | `InsufficientFreeAddressesInSubnet`、`InvalidSecurityGroupID.NotFound`、`CustomerKmsKeyInaccessible` などの理由とともに状態が `action-required` になります。原因を解消すると解除されます | `status.reasons` | [プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| `BackendTrafficPolicy` にグローバルレート制限が残っている | Envoy Gateway はプロキシをクラスタ内のレート制限サービスに向けたままにしますが、そのサービスはプロキシから名前解決できません。`failClosed: false`（デフォルト）の場合、リクエストは通り、**レート制限は通知なく適用されません**。`true` の場合は、影響するルートの全リクエストが **HTTP 500** になり、他のルートは動作し続けます。コントローラーはいずれの場合も報告しません | `false` の場合はなし（レート制限をテストしてください）。`true` の場合は、影響するルートのみ500 | [コントローラー: トラブルシューティング](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md#global-rate-limiting-doesnt-work)、[互換性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |
| CRD の `name`、`roleArn`、IP 設定を変更する | コントローラー v1.0.0 のドキュメントと CRD リファレンスによると、プロキシは削除されて再作成され、Gateway のアドレスが**新しくなります**。`roleArn` については出典間で矛盾があります。ユーザーガイドの Kubernetes の概要には、CRD は作成後のプロキシロール変更を拒否するとあります。変更はすべて、新しいアドレスを伴う置き換えとして扱い、切り替えを計画してください | Gateway の status address が変わるか、`kubectl apply` が拒否される | [コントローラー: 仕組み](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)、[API リファレンス](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)、[Kubernetes の概要](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html) |
| spec の `waf.web_acl_arn` のみを変更する | コントローラーは `attribute "waf.web_acl_arn" is read-only` として停止します。spec がプロキシの web ACL と再び一致するまで、ネットワークや Envoy の設定を含め、**ほかのプロキシ変更も一切適用しません**。約0.5秒ごとに再試行し、再試行のたびに ELB for Envoy API を呼び出します | Gateway の `FailedDeployModel` Warning イベント | [コントローラー: AWS 連携](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl) |

**ヘルスチェック**は別々の2種類です。サービスは、利用者が設定できない注入済み管理拡張機能を使って、自身のノードをヘルスチェックします。ターゲットのヘルスは、利用者の Envoy 設定（または Envoy Gateway ポリシー）で定義します。アクティブチェックが設定されていなければ、Envoy が失敗したエンドポイントを認識するのは、xDS の更新と、有効な場合は外れ値検出によるものだけです。

## 11. リージョン、料金、クォータ

<a id="regions-pricing-quotas"></a>

**GA での提供リージョン（14）:** 米国東部（バージニア北部）、米国東部（オハイオ）、米国西部（オレゴン）、欧州（アイルランド）、欧州（フランクフルト）、欧州（ストックホルム）、欧州（スペイン）、アジアパシフィック（シドニー）、アジアパシフィック（香港）、アジアパシフィック（東京）、アジアパシフィック（シンガポール）、アジアパシフィック（ムンバイ）、アジアパシフィック（マレーシア）、アジアパシフィック（タイ）（[What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)）。**アジアパシフィック（ソウル）、`ap-northeast-2` は一覧にありません**。`AWS::ElasticLoadBalancingProxy::Proxy` CloudFormation リソースに関する AWS リージョン別提供状況のデータでも、2026年12月15日時点で `ap-northeast-2` は利用不可と報告されていました。ソウルにある EKS クラスタでは、現時点で同一リージョン内で使用できません。

**料金モデル**（[ELB の料金](https://aws.amazon.com/elasticloadbalancing/pricing/)）：プロキシごとの時間料金（1時間未満も1時間分として課金。`active` になってから削除をリクエストするまで）に加え、**毎分**測定される LCU 料金が発生します。4つのディメンションのうち、最も高い1つだけで課金されます。

| ディメンション | 1 LCU |
|---|---|
| 処理バイト数 | 1時間あたり1 GB |
| フロー | 1分あたり3,000フロー（確立済み TCP 接続、または直近60秒間に使用された個別のセッション） |
| コンピューティング | 0.05 vCPU（標準 vCPU に正規化） |
| メモリ | 0.1 GiB |

料金ページによると、カスタムフィルター、外部認可、Wasm はリクエストごとの vCPU 使用量を増やし、コンピューティングのディメンションが最大になることがあります。例では米国東部（オハイオ）の料金として、1時間あたり$**0.0275**、1 LCU あたり$**0.01**を使用しています。利用するリージョンの料金をページで確認してください。

### 例題：ext_authz フィルターが料金に与える影響

米国東部（オハイオ）にあるプロキシ1台を想定します。認可追加前は1時間あたり1.5 GBの処理バイト数、1分あたり2,400フロー、0.08 vCPU、0.09 GiB のメモリを使用し、各リクエストで `ext_authz` を呼び出すと vCPU が0.16になるものとします（測定値ではなく例題のシナリオです）。

| | バイト数 | フロー | コンピューティング | メモリ | 課金 LCU | 1時間あたりの合計 |
|---|---|---|---|---|---|---|
| 追加前 | 1.5 | 0.8 | 1.6 | 0.9 | 1.6（コンピューティング） | $0.0275 + 1.6 × $0.01 = $0.0435 |
| 追加後 | 1.5 | 0.8 | 3.2 | 0.9 | 3.2（コンピューティング） | $0.0275 + 3.2 × $0.01 = $0.0595 |

30日間（720時間）では、このプロキシの料金は約$31.32から$42.84になります。ここで重要なのは金額ではなくディメンションです。拡張機能が支配的になると、トラフィック量ではなく、リクエストあたりの CPU 使用量が料金を決めます。`ext_authz` サービス自体のコンピューティング料金は別途発生します。

**クォータ**（[クォータ](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)）:

| クォータ | デフォルト | 引き上げ可能 |
|---|---|---|
| 1アカウント、1リージョンあたりのプロキシ数 | 25 | はい |
| プロキシあたりの Availability Zone 数 | 2以上 | いいえ |
| 設定ファイルのサイズ | 128 KB | いいえ |
| 設定アーカイブのサイズ | 圧縮時10 MB、展開時50 MB | いいえ |
| 設定アーカイブのエントリ数 | 50 | いいえ |
| プロキシあたりの ACM 証明書数 | 25 | はい |
| ACM 証明書あたりのプロキシ数 | 100 | いいえ |
| AWS WAF web ACL あたりのプロキシ数 | 100 | はい |

Envoy Gateway provider を使うと、マージされていない Gateway はそれぞれプロキシになるため、複数チームで使うクラスタでは、リージョンあたり25プロキシという上限を計画に含めてください。merged-gateways モードでは、GatewayClass ごとの共有プロキシにまとめられます。

## 12. 机上演習：移行判断記録

<a id="desk-exercise"></a>

**シナリオ。** `us-east-1` の EKS チームが、セルフマネージド Envoy Gateway を注文 API の ingress として運用しています。カスタム gRPC `ext_authz` サービスがパートナートークンを検証し、呼び出し元の送信元 IP がパートナー許可リストにあるかも確認します。公開範囲は CloudFront の背後にある内部向けのみです。CloudFront → VPC origin → internal NLB（AWS Load Balancer Controller が作成）→ Envoy Pod という経路を使っています。アクセスログは stdout に出力され、ノードエージェントが収集しています。1つの `BackendTrafficPolicy` でグローバルレート制限を使用しています。プラットフォームチームは Envoy へのパッチ適用をやめたいと考え、ELB for Envoy に移行すべきかどうか、あなたに判断を求めています。

次の項目を含む**判断記録**を書いてください。

1. **背景**：現在の経路と、チームがやめたい作業。
2. **Go／No-Go 基準**：それぞれ Yes／No で答えられる問いと、その問いに答えるページ。
3. **検証証拠**：本番トラフィックを移行する前に、どこから何を収集するか。
4. **ロールバック条件**：測定可能な条件と実行するアクション。
5. **判断と再確認日**。

### 回答例（許容される記録の一例）

| # | 基準 | 調査結果 | 阻害要因か |
|---|---|---|---|
| 1 | 内部向けのまま、VPC origin 経由で CloudFront の背後にプロキシを配置できますか？ | 未文書化。VPC origin の一覧には ALB、NLB、EC2 のみ（セクション5） | エッジ経路では**はい** |
| 2 | このリージョンで提供されていますか？ | `us-east-1` は GA の14リージョンに含まれます | いいえ |
| 3 | すべての拡張機能が2段階の検証を通りますか？ | `ext_authz` は非対応一覧にありませんが、ビルドに拡張機能が含まれていない可能性があります。非本番プロキシで `envoy --mode validate` を実行して確認する必要があります | 検証が済むまで未確定 |
| 4 | 認可ロジックはクライアント IP に依存しますか？ | はい（パートナー許可リスト）。バックエンドから見ると、`X-Forwarded-For` に AWS 所有のアドレスが入ります | 許可リストをトークンクレームまたはエッジへ移すまで**はい** |
| 5 | ファイルまたは stdout のアクセスログを使っていますか？ | はい。コレクターへのセキュリティグループ経路を確保したうえで、OpenTelemetry または ALS シンクに移行する必要があります | 変更後はいいえ |
| 6 | グローバルレート制限を使っていますか？ | はい。`type: Local` に変更し、インスタンスごとのカウントを受け入れる必要があります | 変更後はいいえ |
| 7 | Pod IP は VPC 内でルーティング可能で、新しいインストールでは EG のリーダー選出を無効化していますか？ | VPC CNI を使用しているため IP はルーティング可能です。2つ目のインストールではリーダー選出を無効にする必要があります | いいえ |
| 8 | Envoy Gateway のバージョンはコントローラーの対応バージョンに含まれますか？ | コースの例は1.9.2です。コントローラー v1.0.0 には v1.10 が必要です | アップグレード後はいいえ |
| 9 | NLB で静的 IP、PrivateLink、Global Accelerator を使用していますか？ | いいえ | いいえ |

**判断:** エッジ経路については**No-Go**（基準1と4）。内部の呼び出し元が使う別の VPC 内 Gateway でのパイロットについては、条件付きの**Go**とします。次に示す証拠を収集してください。CloudFront VPC origins ページと ELB for Envoy ユーザーガイドを四半期ごと、または AWS が VPC origin のサポートを発表したときに再確認します。

**パイロットで検証する証拠**（推測せず、収集すること）：

- `CreateProxy` または `UpdateProxyConfiguration` の結果、およびプロキシ状態が `active` であること。Envoy Gateway が生成した正確な bootstrap（`ext_authz` フィルターを含む）で、`InvalidCustomerConfigurationContents` が出ていないこと。
- 各プロキシ ENI から Envoy Gateway への TCP 18000 上の xDS ストリームが確立したことを示すアプリケーションログ。
- 7日分の `HTTPCode_Downstream_*` と `HTTPCode_Upstream_*` のベースライン、およびミリ秒単位の `UpstreamResponseTime`。旧経路の Envoy 統計と比較します。HTTP connection manager の `downstream_rq_5xx` と `downstream_rq_total`、クラスタの `upstream_rq_time` もミリ秒単位で使い、両方で同じ統計値（たとえば平均）を比較します。internal NLB が報告するのはフロー、バイト数、接続、ターゲットのヘルスのメトリクスであり、HTTP ステータスクラスや応答時間は報告しないため、HTTP のベースラインは得られません。単位変換も不要です（これは旧経路が秒単位の `TargetResponseTime` を持つ ALB の場合にのみ必要です）。
- 許可・拒否トークンを固定したテストセットについて、`ext_authz` サービス独自のログに記録された認可判断が期待と一致していること。
- セキュリティグループの確認：フロントエンドの送信元は内部クライアント CIDR のみ（`0.0.0.0/0` はなし）。internet-facing アドレス設定やパブリック IP はなし。
- 計画した設定更新を1回、最初から最後まで観測（60秒のドレイン）し、長時間の gRPC ストリームで再接続の動作を確認。

**ロールバック条件:** DNS の重みを変更している間に、プロキシの5XX率（`HTTPCode_Downstream_5XX_Count` / `RequestCount`）が、旧経路の Envoy 統計による5XX率（`downstream_rq_5xx` / `downstream_rq_total`）を、合意した幅（たとえば0.5パーセントポイント）を超えて10分間上回る場合、または認可判断がテストセットの期待値と異なる場合は、新しいレコードの重みを0にし、古い Gateway はそのままにします。最初の重み変更の前に、コマンドと担当者を記録に書き込んでください。

## 13. 成果物と完了基準

| 成果物 | 完了基準 |
|---|---|
| 責任分担図 | リクエスト経路のすべての要素を AWS、プラットフォーム、アプリケーションのいずれかに割り当て、根拠となるページを記載。Envoy の CVE パッチ適用は What's New の投稿と FAQ、OS のパッチ適用はユーザーガイドに帰属させる |
| 設定の監査 | 既存 bootstrap または Envoy Gateway 設定の各項目について、セクション3と6に照らして維持、変更、削除を判定 |
| ネットワークレビュー | internal アドレス設定、明示的な `ingressCidrs` またはプライベート送信元のみを許可する独自のセキュリティグループ、パブリック IP がないこと、CloudFront VPC origin とのギャップを明記 |
| 判断記録 | 出典付きの Go／No-Go 表、証拠一覧、担当者を定めたロールバック条件、判断、再確認日 |
| 料金に関するメモ | 料金ページの各ディメンションを使い、LCU を最も左右すると予測するディメンションとその理由を記載 |

AWS が何にパッチを適用し、利用者が何を引き続き担うのか、設定がプロキシにどう届くのか、設定が無効なときやコントロールプレーンが停止したとき何が起きるのか、Envoy Gateway の移行が並行して行われる理由、コースの CloudFront エッジから現時点でこの製品を使えない理由、提供リージョンを、出典を示して説明できれば完了です。その後、[クイズ](../quizzes/networking/08-elb-for-envoy-quiz.md)に取り組んでください。

<a id="measured-tokyo"></a>

## 付録：東京リージョンで公開された測定結果 — Istio ingress gateway をどこまで置き換えられるか

> **re:Invent 2026 シリーズ · 第26回**\
> **出典**: [ELB for Envoy and the Istio Ingress Gateway](https://blog.atomai.click/elb-envoy-istio-gateway/)（2026年11月26日公開、2026年12月27日更新）と[公開されている生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/elb-envoy-tokyo)\
> **範囲**: ここにある数値は、その投稿の測定結果、翻訳、およびローカル環境での再現結果です。この章では再測定していません。東京での結果を、他のリージョン、バージョン、負荷に一般化することはできません。

測定した入口経路は `CloudFront → internal NLB → internal ELB for Envoy` で、Envoy 1.40 から、EC2 上の HTTP サーバー、ECS Fargate タスク、EKS 1.37 上の Pod（Istio 1.30.2 サイドカー）へ送信しました。[セクション5](#edge-gap)の結論にあるとおり、この章で読んだ2026年12月15日時点の AWS ドキュメントには、プロキシの前段に NLB を配置する方法は記載されていません。サポートされた設計ではなく、観測された動作として扱ってください。

### 結果と証拠の種類

| 項目 | 設定 | 結果 | 証拠 |
|---|---|---|---|
| Prefix rewrite、ヘッダーの `add`／`set` | Route | 3つのバックエンドすべてが同一のパスとヘッダー値を受信 | 測定済み |
| Ingress のローカル制限（宛先ごとに16リクエスト） | `local_ratelimit` | 3つすべてで200が4件、429が12件 | 測定済み |
| 重み 60:30:10、120リクエスト | `weighted_clusters` | 70 / 35 / 15 | 測定済み |
| 重み 10:30:60、120リクエスト | `weighted_clusters` | 10 / 33 / 77 | 測定済み |
| Route の更新 | 設定アーカイブ（ZIP）のみを置き換え | 応答が `v1` から `v2` に変化。変更されたプロパティは `Proxy.ConfigurationArchive` のみ。適用時間は測定していません | 測定済み |
| 外部 RLS を通じた共有上限2 | HTTP ratelimit フィルター | 2台のプロキシで24リクエスト。200が2件、429が22件 | 測定済み |
| Gateway API → xDS 変換 | Envoy Gateway 1.10 `egctl x translate` | 重み90:10、rewrite、3秒タイムアウト、direct response、100 tokens/s のバケット | オフライン変換 |
| バックエンド mTLS | `BackendTLSPolicy` + `clientCertificateRef` | 200リクエストのうち、Green CA のみ誤っていた95:5のケースで、Green 宛ての10件が503を返し、Green アプリケーションには1件も届かなかった | **ローカル Envoy 1.40.0** |

重みはリクエストごとの選択比率なので、120リクエストを72:36:12に正確に分割できるとは限りません。マネージドプロキシにおける mTLS の証明書配布とローテーションは測定していません。

### `STRICT_DNS` を使い Ready Pod 数で分割する

サイトごとの固定比率ではなく Pod ごとに均等配分したい場合は、ヘッドレス Service の名前を2つ、1つのクラスタに入れます。予想される比率は `サイト内の Ready Pod 数 / 全 Ready Pod 数` です。

```yaml
name: hybrid-demo
type: STRICT_DNS
lb_policy: ROUND_ROBIN
dns_lookup_family: V4_ONLY
dns_refresh_rate: 2s
connect_timeout: 2s
load_assignment:
  cluster_name: hybrid-demo
  endpoints:
    - lb_endpoints:
        - endpoint:
            address:
              socket_address: {address: fixed-site.order.svc.cluster.local, port_value: 8080}
        - endpoint:
            address:
              socket_address: {address: elastic-site.order.svc.cluster.local, port_value: 8080}
```

固定サイトに ECS タスク1つ、EKS Pod が1つの場合、分割は60:60でした。EKS を3つにスケーリングすると、タスクに30、各 Pod に30ずつ送信されました。プロキシから両側の Pod IP に到達できること、クラスタの DNS 名を解決できること、Ready 状態のアドレスがすべて通知されることが必要です。数百 Pod 時の DNS 応答サイズと、サイト間レイテンシは測定していません。サイト間の比率そのものを制御するには、上流を別々にし、`weighted_clusters` を使います。

### Ingress だけでは完結しないポリシー

| 要件 | ingress プロキシだけでは実現できない理由 | 選択肢 |
|---|---|---|
| Istio CRD をそのまま適用 | CRD を読み込まず、コントロールプレーンも提供しない | Gateway API + Envoy Gateway、または独自に xDS を実装 |
| 宛先 Pod ごとの制限 | Pod を選ぶ前に ingress でトークンが消費される | `SIDECAR_INBOUND` 上のサイドカー `local_ratelimit` |
| メッシュ `STRICT` の mTLS バックエンド | ワークロード証明書を自動発行しない | メッシュが信頼する証明書を用意するか、クラスタ内の Istio gateway を経由 |
| EKS 連携でのグローバル制限 | remote provider では非対応 | プロキシを独自に設定して外部 RLS を呼び出す |

Pod ごとに100 TPS を設定する `EnvoyFilter`（`max_tokens: 100`、1秒ごとに補充）をテストしたところ、2つの Pod にそれぞれ140リクエストを送った最初のバーストで、ステータス200の応答は107件と102件でした。トークンバケットは1秒ごとのすべての期間に対して上限を保証するスライディングウィンドウではありません。上限が絶対条件であれば、余裕を持たせて設定してください。

### 独自 xDS サーバーでの認証と認可

以下は、投稿とその [xDS 認証ガイド](https://blog.atomai.click/elb-envoy-xds-auth-guide/)にある設計ルールです。マネージドプロキシではなく、ローカル Envoy 1.40.0 と go-control-plane v0.14.0 で再現しました。

- プロキシごとに異なるクライアント証明書を発行し、設定アーカイブに格納して `watched_directory` でロードします。アーカイブには秘密鍵が含まれるため、`elasticloadbalancing:GetProxyConfigurationContents`（`includeConfigArchive`）をメタデータの読み取りから分離します。投稿で2026年11月27日に確認した `ElasticLoadBalancingReadOnly`（v3）の `Get*` にはこのアクションが含まれています。そのため、カスタマー管理 KMS キーと明示的な `Deny` の併用を検討してください。
- **`node` を含むすべてのリクエストで**、証明書の SAN と `node.cluster` を照合します。`node` の値はプロキシ自身が提示します。
- SotW と Delta xDS の両方に同じ認可を適用し、使用しない方は拒否します。
- デプロイパイプラインで、コントロールプレーンクラスタ（`xds_cluster`）を参照するルートを拒否します。セキュリティグループのルールはプロキシ全体に適用され、xDS 接続と通常の上流接続を区別できません。
- 開いたままの ADS ストリームでは、ローテーション後も古い証明書が使われます。gRPC サーバーで `MaxConnectionAge` と `MaxConnectionAgeGrace` の両方を設定し、重複期間中は両方の証明書を受け付けます。

## 参考資料

AWS：ELB for Envoy

- [What's New: Elastic Load Balancing for Envoy が一般提供開始](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)（2026年11月25日。Nitro 分離、CVE パッチ適用、14リージョン）
- [ELB for Envoy 製品ページ](https://aws.amazon.com/elasticloadbalancing/elbproxy/)（シングルテナントアーキテクチャ、デフォルトの VPC 暗号化、Health Dashboard のバージョン通知）
- [ELB for Envoy とは？](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)（入力、責任、機能）
- [プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)（アーキテクチャ、サブネット、セキュリティグループ、状態、`action-required` の理由、IP アドレスタイプ、DNS 名、コネクショントラッキングのタイムアウト）
- [Envoy の設定](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html)、[プロキシが Envoy を実行する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)（バージョン、bootstrap フィールド、検証、アーカイブ、ホットリスタートとドレイン、xDS、注入される要素）
- [Envoy の設定上限と非対応機能](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)
- [プロキシから Lambda 関数を呼び出す](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html)
- [AWS WAF でプロキシを保護する](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)
- [カスタマー管理キーでプロキシ設定を暗号化する](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html)
- [ACM 証明書を使って TLS を終端する](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)
- [プロキシメトリクス](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html)、[プロキシメトリクスの表示](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html)（`AWS/ProxyELB` namespace、`LoadBalancer` dimension）、[プロキシログ](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html)、[ELB for Envoy のトラブルシューティング](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/troubleshooting.html)
- [ELB for Envoy のクォータ](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)
- [Kubernetes で ELB for Envoy を使用する](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html)、[概要](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)、[利用開始](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)
- [Elastic Load Balancing FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/)（ELB for Envoy のセクション：バージョンを2年間サポート、ロールバックを伴うローリング更新）
- [Elastic Load Balancing の料金](https://aws.amazon.com/elasticloadbalancing/pricing/)（ELB for Envoy の LCU ディメンションと例）

AWS：Envoy Gateway 用コントローラー（aws/elb-envoy-remote-infra-provider、v1.0.0 ドキュメント）

- [リポジトリ](https://github.com/aws/elb-envoy-remote-infra-provider)、[公開ドキュメント](https://aws.github.io/elb-envoy-remote-infra-provider/)
- [仕組み](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)、[互換性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)、[クラスタ内 Envoy からの移行](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md)、[セキュリティグループ](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md)、[API リファレンス](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)、[オブザーバビリティ](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md)、[AWS 連携](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md)、[トラブルシューティング](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md)

AWS：関連サービス

- [Amazon CloudFront Developer Guide: VPC origins でアクセスを制限する](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)（サポート対象のオリジンリソース、GWLB の除外、NLB で必要なセキュリティグループ）
- [Network Load Balancer の CloudWatch メトリクス](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-cloudwatch-metrics.html)（フロー、スループット、接続、TLS、ターゲットヘルスのメトリクス。HTTP ステータスクラスなし）

Envoy と Envoy Gateway

- [Envoy: xDS REST および gRPC プロトコル](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol)（管理サーバーに到達できない間も最後に確認された設定を保持）
- [Envoy: ヘルスチェック](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)（上流クラスタごとのアクティブチェック、外れ値検出によるパッシブチェック）、[コマンドラインオプション](https://www.envoyproxy.io/docs/envoy/latest/operations/cli)（`--concurrency`）、[Wasm 設定](https://www.envoyproxy.io/docs/envoy/latest/api-v3/extensions/wasm/v3/wasm.proto)（ランタイム名）、[クラスタ統計](https://www.envoyproxy.io/docs/envoy/latest/configuration/upstream/cluster_manager/cluster_stats)（`upstream_rq_time` はミリ秒単位）、[HTTP connection manager の統計](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_conn_man/stats)（`downstream_rq_5xx`、`downstream_rq_total`）
- 参考資料。ここで特定の主張の出典としては使用していません：[Envoy のホットリスタート](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/hot_restart)、[ドレイン](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/draining)、[外部認可フィルター](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_authz_filter)
- [Envoy Gateway v1.10.0 の API 型](https://github.com/envoyproxy/gateway/tree/v1.10.0/api/v1alpha1)（`infrastructure.type: Remote`、`SecurityPolicy.extAuth`）、[外部認可タスク](https://gateway.envoyproxy.io/docs/tasks/security/ext-auth/)、[互換性マトリクス](https://gateway.envoyproxy.io/news/releases/matrix/)

規格

- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html)（例で使用するプライベートアドレス空間）
