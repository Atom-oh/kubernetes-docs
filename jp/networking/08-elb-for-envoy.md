# 08. Envoy 向け Elastic Load Balancing: マネージド Envoy データプレーン

> **最終更新日**: 2026年12月15日
> **ラボの範囲**: 机上演習のみです。紙に移行判断記録を作成します。この章ではプロキシ、ロードバランサー、CloudFront ディストリビューション、セキュリティグループ、IAM ロール、Kubernetes オブジェクトを作成せず、どのシステムにもトラフィックを送信しません。以下の YAML は読むためのものであり、適用するためのものではありません。
> **検証状況**: 2026年12月15日に、2026年11月25日の AWS What's New の投稿、『ELB for Envoy User Guide』（製品の概要、プロキシの動作、プロキシ上での Envoy の実行方法、設定の制限、AWS WAF、メトリクス、ログ、暗号化、クォータ、プロキシメトリクスの表示、ACM 証明書を使った TLS、Kubernetes での ELB for Envoy の使用、Kubernetes の概要と利用開始）、Elastic Load Balancing の FAQ と料金ページ、CloudFront VPC origins のページ、AWS 所有の `elb-envoy-remote-infra-provider` v1.0.0 のドキュメントと CRD リファレンス、Envoy Gateway v1.10.0 の API 型、Network Load Balancer の CloudWatch メトリクスのページ、および Envoy xDS プロトコル、ヘルスチェック、コマンドライン、Wasm、クラスタ統計、HTTP connection manager 統計の各ページを確認しました。**未検証**: ELB for Envoy プロキシを CloudFront VPC origin にできるかどうか（CloudFront のページには ALB、NLB、EC2 インスタンスのみが記載されているため、この章では非対応として扱います）；AWS が適用するパッチの際に各ノードがドレインされる時間（ユーザー自身による設定更新時の60秒のドレインのみが文書化されています）；既存のプロキシが新しい Envoy マイナーバージョンに移行する方法；ターゲットグループをプロキシターゲットとして使用する方法；および AWS App Mesh のサポート終了との関係。デプロイも測定も行っていません。

この章を終えると、Envoy が Elastic Load Balancing（ELB）for Envoy プロキシ上で動作するときに AWS が運用するものと、引き続き自分で管理するもの、設定がプロキシに届く仕組み、ALB、NLB、GWLB、VPC Lattice、セルフマネージド Envoy Gateway、Istio ingress gateway と並べた場合の位置づけ、Envoy Gateway のインストールでデータプレーンを移行する方法、そして現時点で移行が**不可**となる条件を説明できるようになります。

この章では Gateway API オブジェクト（[Kubernetes Gateway API](./04-gateway-api.md) を参照）や AWS Load Balancer Controller（[AWS Load Balancer Controller](./03-aws-lb-controller.md) を参照）を再度説明しません。このコースのエッジ経路（CloudFront → VPC origin → internal ALB または NLB）は[エキスパートワークブック 08](./expert/08-cdn-edge-delivery.md#edge-origin-path)、エッジ WAF の設計は[エキスパートワークブック 09](./expert/09-edge-security-waf-ddos.md)と[WAF、エッジ、API セキュリティ](../security/14-waf-edge-api-security.md)にあります。クラウドにおける L4 および L7 ロードバランシングの位置づけは、[ネットワークの基礎 パート4](../basics/06-network-fundamentals-part4.md)にまとめられています。L4 ロードバランサーの内部構造（[エキスパートワークブック 10](./expert/10-l3-l4-switching-load-balancing.md)）と WAF ルールの作成（[エキスパートワークブック 11](./expert/11-waf-rule-engineering.md)）を扱う関連章では、これらのレイヤーをさらに詳しく説明しています。

**準備するもの:** テキストエディタと AWS および Envoy Gateway のドキュメント。AWS アカウントは不要です。自分で構築すると、ELB for Envoy の時間料金と Load Balancer Capacity Unit（LCU）料金、ターゲットとコントロールプレーン用の EC2 または EKS 料金、データ転送料金、CloudWatch 料金が発生します。**その費用と後片付けは学習者自身の責任です**。GA 時点ではアジアパシフィック（ソウル）では提供されていません（11節）。

## 1. 答えを探す問いを持って読む

この章に記載された数値と動作は、最初の列にあるページを参照しています。最後の列の問いに自分の言葉で答えながら、それぞれを読んでください。

| 読むもの | 重要な理由 | 自分の言葉で答える問い |
|---|---|---|
| [ELB for Envoy とは](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)、[What's New: GA](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) | 対象範囲と責任分担 | ユーザーガイドに記載されている、ユーザーの責任となる3項目と、サービスの責任となる4項目は何ですか？ |
| [プロキシ上で Envoy が動作する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)、[Envoy の設定](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) | 設定の配信 | どの bootstrap フィールドが受け入れられますか？API の検証は通るものの `envoy --mode validate` に失敗する設定はどうなりますか？ |
| [設定の制限と非対応機能](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) | 拡張機能との互換性 | 移行前に削除しなければならない Envoy 機能は何ですか？受け入れられる Wasm ランタイムはどれだけですか？ |
| [プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)、[VPC origins でアクセスを制限する](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) | ネットワーク上の配置 | プロキシを `internal` にできますか？CloudFront VPC origin が接続できるリソースの一覧に含まれていますか？ |
| [Kubernetes の概要](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)、[コントローラーの移行ガイド](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md) | EKS の経路 | 既存の Envoy Gateway インストールを切り替えるのではなく、並行して移行するのはなぜですか？ |
| [プロキシメトリクス](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html)、[プロキシログ](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html) | 根拠となるデータ | ALB のどのメトリクスには同等の名称がありませんか？`UpstreamResponseTime` はどの単位で報告されますか？ |
| [ELB 料金: ELB for Envoy](https://aws.amazon.com/elasticloadbalancing/pricing/)、[クォータ](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html) | 費用と制限 | Wasm または外部認可を追加すると、どの LCU ディメンションが増加しますか？ |

読んだ後、1つの Gateway のリクエスト経路を描き、各ボックスの所有者（AWS、プラットフォームチーム、アプリケーションチーム）を記入してください。答えと照合するには4節を参照してください。

## 2. マネージド Envoy を選ぶ理由

Kubernetes ingress（Envoy Gateway、Contour、Istio ingress gateway、または通常の Envoy）として Envoy を自分たちで実行するチームは、ルーティングとは無関係な4種類の作業を担います。

| 作業 | セルフマネージドのフリートにおける意味 |
|---|---|
| **パッチ適用の頻度** | Envoy のセキュリティリリースごとに、すべてのプロキシへ順次適用する必要があり、その下の OS またはノードイメージにも適用しなければなりません。このリポジトリの[Istio の概要](../service-mesh/istio/README.md)では、そのパターンを示しています。1つの Istio セキュリティ情報が複数の Envoy 脆弱性を対象としており、修正には自分で予定を立ててアップグレードする必要がありました |
| **CVE の曝露期間** | 脆弱性の公開からロールアウトまでの間、エッジプロキシでは既知の脆弱性を持つバイナリが稼働します |
| **スケーリング** | レプリカ数、HPA、PodDisruptionBudgets、アベイラビリティーゾーン間のノード容量、および手前に配置する NLB |
| **影響範囲** | ワークロードとノードを共有するプロキシは同じカーネルも共有します。プロキシのゼロデイ脆弱性はノードレベルの問題になります |

通常の代替策は、AWS が運用してパッチを適用する ALB です。その代償として Envoy のプログラマビリティを失います。ALB は独自のルールとアクションを評価しますが、Lua スクリプト、Wasm フィルター、外部処理サービスを読み込むことはできません。

ELB for Envoy はその中間を狙っています。AWS によると、ロードバランサーごとに**専用 EC2 インスタンス上で Nitro ハードウェア分離を用いて**オープンソースの Envoy を実行するため、「Envoy のゼロデイ脆弱性はロードバランサー内に封じ込められます」。一方で、ユーザーは**既存の Envoy 設定、拡張機能、コントロールプレーンを持ち込みます**（[What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)）。製品ページには、「Application Load Balancer と同じシングルテナントアーキテクチャ」を使用し、VPC 暗号化がデフォルトで有効になっているとあります（[製品ページ](https://aws.amazon.com/elasticloadbalancing/elbproxy/)）。ユーザーガイドの説明はより限定的ですが、覚えておく価値があります。ALB と NLB は「標準的なロードバランシングのニーズの大半に適した選択肢」であり、ELB for Envoy はマネージドサービスとして Envoy の全機能セットを必要とするお客様向けです（[製品概要](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)）。

## 3. サービスに渡すもの

作成するリソースは**プロキシ**です。これはクライアントとの唯一の接点となり、ユーザーの設定で Envoy を実行します。作成時には次の情報を指定します（[製品概要](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)）。

| 入力 | ユーザーガイドの補足 |
|---|---|
| 設定ファイル | Envoy の**bootstrap YAML**（`configurationFile`） |
| 設定アーカイブ（任意） | bootstrap が参照するファイルを格納した ZIP。Envoy がファイルシステムのルートとして認識するディレクトリに展開されます。アーカイブ内のルートにある `envoy.yaml` は無視されます |
| プロキシバージョン | Envoy のメジャー.マイナーバージョン（`proxyVersion`）。ローンチ時に受け入れられるのは `1.40` のみです。AWS はそのバージョン内のパッチリリースと OS 更新を適用します |
| プロキシロール | プロキシがログを発行したり、AWS サービスを呼び出したりするための IAM ロール（たとえば `aws_lambda` フィルター経由で Lambda を呼び出す場合） |
| サブネット | 1つの VPC 内にあり、異なるアベイラビリティーゾーンにあるものを少なくとも2つ |
| セキュリティグループ | 少なくとも1つ |
| IP アドレス設定 | IPv4 と IPv6 を個別に設定します（5節） |

設定が Envoy に届く方法は3つあり、すべて同じフリート上で動作します（[プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)）。

1. **静的 bootstrap**。コンソール、AWS CLI（`aws elb-proxy`）、CloudFormation（`AWS::ElasticLoadBalancingProxy::Proxy`）のいずれかを使います。設定を変更するにはプロキシを更新します。
2. **独自の xDS コントロールプレーン**。bootstrap で `static_resources` にコントロールプレーンのクラスタを宣言し、`dynamic_resources`（LDS、CDS、または ADS）をそこに接続します。「独自の xDS コントロールプレーンはユーザーが実行します。ELB for Envoy は提供しません」（[Envoy の設定](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html)）。
3. **Amazon EKS 上の Envoy Gateway**。リモートインフラストラクチャープロバイダーがプロキシを作成し、Envoy Gateway が xDS を提供します（8節）。

bootstrap には制約があります。トップレベルで受け入れられるのは次のフィールドだけで、それ以外のフィールドを指定すると呼び出しは失敗します。`static_resources`、`dynamic_resources`、`hds_config`、`stats_sinks`、`stats_config`、`admin`、`application_log_config`、`cluster_manager`、および `node.cluster`（それ以外の `node` フィールドは不可）。Envoy のコマンドラインはサービスが管理します。`--service-node` にはインスタンス ID、`--service-cluster` にはプロキシ名（`node.cluster` が設定されている場合を除く）、`--service-zone` には AZ を設定し、ドレインタイマーとログレベルも設定します。**Envoy の CLI フラグは指定できません**（[プロキシ上で Envoy が動作する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)）。

検証は**2段階**で行われます。`CreateProxy` と `UpdateProxyConfiguration` は、選択されたバージョンのスキーマに対して YAML を同期的にチェックします（不明なフィールド、`typed_config` 型、proto の制約など）。検証に失敗すると、対象フィールドを示す `ValidationException` が返ります。Envoy の起動または再起動前に、サービスは設定全体に対して `envoy --mode validate` も実行します。この段階で失敗する設定は適用されず、更新の場合は**以前の設定がトラフィックを処理し続けます**。この第2段階では、参照先のファイルが存在するかなど、Envoy が起動時に行うチェックも対象になります。たとえば、設定アーカイブにないファイルを参照する bootstrap は API 呼び出しを通過しますが、この段階で失敗します（[プロキシ上で Envoy が動作する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)）。スキーマで受け入れられても、拡張機能がサービスの Envoy ビルドに組み込まれているとは限りません。拡張機能が見つからない場合は第2段階で失敗します（[制限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)）。

**ACM を使った TLS。** ACM 証明書（同じアカウントとリージョンのもの）を、コンソールまたは `aws elb-proxy associate-certificate` でプロキシに関連付けます。CloudFormation 経由では関連付けられません。`aws elb-proxy list-certificate-associations` に `active` と表示されるまで待ちます。リスナーの `DownstreamTlsContext` では、`common_tls_context.tls_certificate_sds_secret_configs` に証明書の ARN を指定し、`sds_config` は指定しません。プロキシが実行時に証明書を提供するため、設定内に秘密鍵を置く必要はありません（[ACM 証明書を使って TLS を終端する](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)）。

### 例題: 移行前に bootstrap を分類する

エッジ Envoy 用のセルフマネージド bootstrap に、次の5項目があるとします。上記のページを参照して、それぞれを分類してください。

| 既存の bootstrap の項目 | 判定 | 理由 |
|---|---|---|
| `xds_cluster` を含む `static_resources` と `dynamic_resources.ads_config` | 維持 | 両フィールドとも受け入れられます。更新種別を制限せずに xDS を利用できます |
| `node.id: edge-1` | 削除 | 受け入れられるのは `node.cluster` のみです。ノード ID はサービスがインスタンス ID に設定します |
| HTTP connection manager 上の `envoy.access_loggers.file` | 置き換え | xDS 経由で配信する場合も、file、stderr、stdout ロガーは拒否されます。OpenTelemetry、HTTP または TCP gRPC、あるいは Fluentd ロガーを使います |
| コンテナ引数の `--concurrency 4` | 削除 | CLI フラグはサービスが管理します |
| `vm_config.runtime: envoy.wasm.runtime.wamr` を指定する Wasm フィルター | 変更 | 受け入れられるのは V8（`envoy.wasm.runtime.v8`）のみです。ランタイムを空にすると V8 がデフォルトになります |

## 4. 責任分担とリクエスト経路

<a id="responsibility-split"></a>

| 項目 | AWS | ユーザー | 出典 |
|---|---|---|---|
| プロキシのコンピューティングとフリート | Nitro 分離を備えた専用 EC2 インスタンスで、「ELB for Envoy アカウント内」のフリートを実行・運用します | サイズの選定は不要。レプリカも HPA も管理しません | [Kubernetes で ELB for Envoy を使用する](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html)、[What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) |
| スケーリングと可用性 | 負荷を測定してスケーリングし、少なくとも2つの AZ で実行します | サブネットを選び、十分な空き IP アドレスを確保します | [製品概要](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)、[プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| OS パッチ | 定期的な OS パッチを適用します | なし | [製品概要](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html) |
| Envoy のパッチと CVE | CVE を監視し、選択したマイナーバージョン内の Envoy パッチリリースを適用します。新しいオープンソースリリースを適格性評価し、トラフィック劣化時の自動ロールバックを伴う AZ 間のローリングアップデートを行います（FAQ） | マイナーバージョンを選択します。AWS Health Dashboard がサポート終了を警告したらアップグレードを計画します | [プロキシ上で Envoy が動作する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)、[FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/)、[製品ページ](https://aws.amazon.com/elasticloadbalancing/elbproxy/) |
| バージョンのライフサイクル | サービス上で各 Envoy バージョンを2年間サポートします（FAQ では、上流での1年間のサポートと比較しています） | サポート終了前に移行します | [FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| Envoy の設定 | 2段階で検証し、JA3/JA4 を備えた TLS inspector、ヘルスおよび管理用拡張機能、さらに Web ACL が関連付けられている場合は AWS WAF フィルターを挿入します | 正確性、パフォーマンス調整、デバッグ、可視化ツール | [製品概要](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)、[プロキシ上で Envoy が動作する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| コントロールプレーン | 提供しません | 独自の xDS サーバー（Envoy Gateway など）。その可用性、証明書、アップグレードも管理します | [Envoy の設定](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) |
| 拡張機能とそのサービス | Envoy ビルドを実行します | Lua スクリプト、Wasm モジュール、`ext_proc` および `ext_authz` サービスと、その容量 | [制限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| ネットワーク | データプレーン ENI をユーザーのサブネットに配置します | サブネット、セキュリティグループ、ターゲットへのルーティング、プロキシロール、ACM 証明書、Web ACL、任意の KMS キー | [プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)、[暗号化](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html) |

責任の帰属には注意してください。ユーザーガイドの責任一覧では、「定期的なオペレーティングシステムパッチの適用」と「新しいオープンソース Envoy リリースの適格性評価」が記載されています。**Envoy** の CVE パッチを AWS が自動適用するという説明は What's New の投稿、FAQ、およびバージョン内のパッチリリースを適用するという記述に基づきます。FAQ のロールバック保証は、自分の変更記録で確認すべきサービスの動作として扱い、自分自身のカナリアの代わりにはしないでください。

<a id="request-path"></a>

次の図は、セルフマネージド Envoy Gateway の場合にこのコースで確認済みのエッジ経路と、現時点で ELB for Envoy がサポートする経路を対比しています。破線は5節で説明する未解決点です。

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

マネージド経路を左から右に見てください。クライアントがプロキシの DNS 名を名前解決し、ユーザーのセキュリティグループと任意の Web ACL による制御のもとで、トラフィックがユーザーのサブネットにあるデータプレーン ENI に入ります。Envoy はユーザーの設定を実行し、ターゲットに接続します（[プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)）。Envoy Gateway を使う場合、プロキシは相互 TLS を使って TCP 18000 で Envoy Gateway Pod の IP アドレスから設定を取得し、TCP 18002 で Wasm モジュールをダウンロードし、**Pod IP に直接**トラフィックを送信します。そのため、Amazon VPC CNI などを使って Pod IP が VPC 内でルーティング可能である必要があります（[コントローラー: 仕組み](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)）。

## 5. ネットワーク上の配置: スキーム、セキュリティグループ、CloudFront の未対応点

<a id="edge-gap"></a>

**スキーム。** 各プロキシには IPv4 と IPv6 の設定があり、それぞれ `off`、`internal`、`internet-facing` のいずれかです。両方を `off` にすることはできず、2つのアドレスファミリー間で `internal` と `internet-facing` を混在させることもできません。この設定は**変更できません**。変更するには、新しい DNS 名を持つ新しいプロキシが必要です。internal プロキシのプライマリ名は `internal-<dnsName>` です。internal IPv4 アドレスはサブネットのプライマリ CIDR から割り当てられます（[プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)）。したがって VPC 内に限定した internal スキームがあり、このコースではそれを必須としています。

**セキュリティグループ。** プロキシの VPC 内に少なくとも1つ必要です。プロキシに到達する通信と、プロキシが送信できる通信を制御します。ユーザーガイドの IPv6 の例では、internet-facing プロキシの送信元として `::/0` を挙げています。このコースでは internet-facing プロキシを使用しないため、インバウンドの送信元にはプライベート CIDR、プレフィックスリスト、セキュリティグループ参照のみを指定します。Envoy Gateway コントローラーには、独自の注意点があります。フロントエンドのセキュリティグループを管理させる場合、**`ingressCidrs` を指定しないとデフォルトで `0.0.0.0/0`（IPv6 の場合は `::/0` も）が設定されます。internal プロキシの場合、これは VPC 内または接続ネットワーク上のすべてのユーザーを意味します**（[コントローラー: セキュリティグループ](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md)）。`ingressCidrs` には必ずクライアントの範囲を指定するか、独自のセキュリティグループを持ち込んでください。`ingressPrefixLists` は CIDR に加えてマネージドプレフィックスリストを送信元として追加するものであり、`ingressCidrs` を未指定にした場合の `0.0.0.0/0` というデフォルトを置き換えるものではありません。コントローラーはフロントエンドグループのインバウンドルールをリスナーとこれらの送信元に常時一致させ、**次回の reconcile 時に手動で追加したルールをすべて削除します**。そのため、追加ポート（Prometheus 用の `19001` など）には独自のセキュリティグループが必要です。

**コネクショントラッキング。** セキュリティグループのコネクショントラッキングが必要なフローには固定タイムアウトが適用され、Envoy の設定では延長できません。確立済み TCP 接続のアイドル時間は4,000秒、単一の UDP リクエスト/レスポンスフローは30秒、UDP ストリームは60秒です。

**クライアントアドレス。** コントローラーの移行ガイドによると、バックエンドが `X-Forwarded-For` と `X-Envoy-External-Address` で認識するのはクライアントの IP アドレスではなく、**AWS 所有のアドレス**です。クライアント IP アドレスを基準とする認可、レート制限、監査のロジックは、移行前に再設計する必要があります。

**まだ提供されていないアドレスと統合機能。** 同じガイドには、**静的 IP アドレス（Elastic IP など）、AWS PrivateLink エンドポイントサービス、AWS Global Accelerator エンドポイントはいずれも利用できない**と記載されており、それらに依存する NLB ユーザーにはまだ移行しないよう案内しています（[移行ガイド](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#nlb-features-that-arent-supported-yet)）。

**CloudFront の未対応点。** このコースで唯一のパブリックエントリーポイントは、VPC origin 経由で internal ロードバランサーに接続する CloudFront です。CloudFront のページでは、VPC origin として**Application Load Balancer、Network Load Balancer、EC2 インスタンス**が挙げられ、Gateway Load Balancer は除外されています（[VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)）。ELB for Envoy はその一覧に含まれておらず、この章で確認した ELB for Envoy のページにも CloudFront についての記述はありません。したがって、次のようになります。

- CloudFront を手前に配置するために、ELB for Envoy プロキシを `internet-facing` として公開**しないでください**。これでは「パブリックなのは CloudFront のみ」というコースのルールに反し、インターネットから直接到達可能なオリジンが残ります（[エキスパートワークブック 09、オリジンの隠蔽](./expert/09-edge-security-waf-ddos.md)）。
- プロキシの手前に internal ALB または NLB を連結する方法（たとえばプロキシ ENI を指す IP ターゲット）は**文書化されていません**。サービスはプロキシをスケーリングし、アドレスを管理するため、こうしたターゲットは古くなる可能性があります。未検証として扱い、対象範囲外としてください。
- 現時点でエッジトラフィックに対応する設計は、引き続き CloudFront → VPC origin → internal ALB または NLB です。Envoy データプレーンはその背後でセルフマネージドとするか、使わないかのいずれかです。ELB for Envoy は**VPC 内部**のトラフィック、つまり内部 API、VPC 接続ネットワーク間の東西方向のエントリーポイント、クライアントがプライベートにアクセスするプラットフォーム ingress に適しています。

設計レビューのたびに VPC origins のページを再確認してください。AWS が対応を文書化した場合にのみ結論が変わります。

## 6. 拡張性: 引き継げるものと引き継げないもの

| 機能 | ELB for Envoy での状況 | 出典 |
|---|---|---|
| Lua（`envoy.filters.http.lua`、Lua cluster specifier、Lua string matcher） | 標準ライブラリに制限があります。`io`、`debug`、`package`、`ffi`、`jit` は使用不可。`load`、`require`、`collectgarbage` なども使用不可。`os` は `clock`、`date`、`difftime`、`time` に限定。ソーステキストのみで、バイトコードは不可 | [制限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| WebAssembly | フィルター、アクセスログロガー、bootstrap 拡張機能、統計シンクで使用できるのは V8 ランタイムのみ | [制限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 外部処理（`ext_proc`） | 対応するカスタマイズ機能として明記されています | [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)、[FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| 外部認可（`ext_authz`） | 非対応機能の一覧には含まれていません。料金ページでは「外部認可」をコンピューティング負荷の高い設定として挙げています。また、Envoy Gateway コントローラーは `SecurityPolicy` の `ext_authz` サービス用にノードのセキュリティグループルールを開きます。各設定について `envoy --mode validate` の段階で実証してください | [料金](https://aws.amazon.com/elasticloadbalancing/pricing/)、[コントローラー: 仕組み](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md) |
| Lambda 呼び出し（`envoy.filters.http.aws_lambda`） | 文書化されており、プロキシロールで署名されます | [Lambda の呼び出し](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html) |
| 動的モジュール（`envoy.*.dynamic_modules`） | **非対応** | [制限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| file、stderr、stdout のアクセスログロガーと `admin.access_log_path` | xDS 経由を含め、**拒否されます**。これらを含む更新は適用されません | [制限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| ネットワーク名前空間フィールド、Envoy CLI フラグ | **非対応** | [制限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Admin インターフェイス | 公開されません。有効にする場合は、サービスが文書化しているアクセス制御、パス、メソッドのみが適用されます | [制限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| グローバルレート制限（Envoy Gateway） | リモートプロバイダーでは**非対応**です。`type: Local` を使用します（プロキシインスタンスごとにカウント） | [コントローラー: 互換性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |

**アップストリームとターゲット。** ALB のように選択するターゲットグループやターゲットタイプはありません。アップストリームは設定内または xDS から取得する Envoy クラスタです。アーキテクチャの節では、ターゲットの例として EKS Pod、EC2 インスタンス、または「ターゲットグループ」を挙げていますが、確認したページにはターゲットグループの参照方法が説明されていないため、ここでは扱いません。したがって、ターゲットのヘルスチェックは Envoy 独自の機能（クラスタ上のアクティブチェック、outlier detection、または受け入れられる `hds_config` フィールドを使った health discovery service）をユーザーが設定します（[Envoy のヘルスチェック](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)）。

**AWS WAF。** 任意の機能であり、ユーザー自身のリージョナル Web ACL を使います。サービスは、すべての `HttpConnectionManager` の router フィルター直前に WAF フィルターを挿入するため、ユーザー独自の HTTP フィルターの**実行後**にリクエストを検査します。ヘッダーと、リクエストボディの先頭最大64 KBを送信します（AWS WAF が実際に検査する量は、引き続き保護パックのボディ検査上限に従います。[AWS WAF Developer Guide](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-setting-body-inspection-limit.html) によると、デフォルトは16 KBで、最大64 KBまで設定可能です）。単純な `tcp_proxy` など、他のネットワークフィルターを通るトラフィックは検査されません。HTTP/3 では JA3/JA4 フィンガープリントを使用できません。また、**デフォルトでは AWS WAF が利用できない場合にリクエストがブロックされます**（`waf.fail_open.enabled` は `false`）（[AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)）。フィルターの順序はカスタム `ext_authz` に関係します。認可フィルターは WAF より先にリクエストを受け取ります。

## 7. 選択肢の比較表

<a id="decision-matrix"></a>

ALB、NLB、GWLB、VPC Lattice、Istio のセルは定性的な説明にとどめ、詳しく扱うコース内のページを参照しています。ELB for Envoy 列の根拠は3～6節と11節に記載しています。

| 選択肢 | レイヤー | 拡張性 | コントロールプレーン | データプレーンのパッチ適用者 | 料金モデル | Kubernetes 統合 | CloudFront VPC origin の背後に配置可能か |
|---|---|---|---|---|---|---|---|
| **ALB** | L7 HTTP/HTTPS | リスナールールとアクション、組み込み認証。カスタムフィルターは不可 | AWS（ELB API） | AWS | 時間料金と LCU（[料金](https://aws.amazon.com/elasticloadbalancing/pricing/)） | [AWS Load Balancer Controller](./03-aws-lb-controller.md) 経由の Ingress と Gateway API | 可能 |
| **NLB** | L4 TCP/UDP/TLS | L7 の拡張性なし | AWS | AWS | 時間料金と NLCU（Network Load Balancer Capacity Unit） | コントローラー経由の `Service` タイプ `LoadBalancer`（[internal NLB](./03-aws-lb-controller.md)） | 可能。セキュリティグループの関連付けが必要 |
| **GWLB** | サードパーティ製仮想アプライアンス経由でトラフィックを転送（[FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/)） | アプライアンスの機能による | AWS とアプライアンスベンダー | AWS（LB）、ユーザーまたはベンダー（アプライアンス） | 時間料金と GLCU（Gateway Load Balancer Capacity Unit）。エンドポイントは別料金 | Ingress コントローラーのターゲットではありません | 不可（対象外） |
| **ELB for Envoy** | Envoy リスナーの定義に応じて L4 と L7 | Lua（制限あり）、Wasm（V8）、`ext_proc`、`ext_authz`（ビルドごとに検証）。動的モジュール、file ロガー、CLI フラグは不可 | **ユーザーが管理**: 静的 bootstrap または独自の xDS サーバー | AWS: 選択したマイナーバージョン内の OS および Envoy パッチリリース | 処理バイト数、フロー、コンピューティング、メモリに基づく LCU と時間料金 | Envoy Gateway リモートインフラストラクチャープロバイダー（`v1alpha1`） | **文書化されていません**（5節） |
| **セルフマネージド Envoy Gateway** | L4 と L7 | グローバルレート制限や file アクセスログを含む、Envoy Gateway の全機能セット | クラスタ内の Envoy Gateway | **ユーザー**（Envoy Gateway と Envoy のリリース、ノード OS） | ノードのコンピューティング料金と手前の NLB または ALB | ネイティブ Gateway API（[Gateway API](./04-gateway-api.md)） | 可能。手前の NLB 経由 |
| **Istio ingress gateway** | L4 と L7 | `EnvoyFilter`、`WasmPlugin`、Istio ポリシー（[EnvoyFilter](../service-mesh/istio/advanced/03-envoy-filter.md)） | istiod | **ユーザー**が Istio リリースを通じて適用（[Istio の概要](../service-mesh/istio/README.md)） | ノードのコンピューティング料金と手前のロードバランサー | Istio API と Gateway API | 可能。手前の NLB または ALB 経由 |
| **VPC Lattice** | サービス間のアプリケーションネットワーキング。HTTP/HTTPS/gRPC サービスと、独立した TCP リソースアクセス | ルーティングルールと IAM 認証ポリシー。カスタムフィルターはありません | AWS | AWS | リクエスト、データ、リソースの料金（[VPC Lattice](./02-vpc-lattice.md) を参照） | AWS Gateway API Controller | VPC origin の一覧にはありません。インターネット向けエントリーポイントではありません |

比較表の見方: Envoy のカスタムコードが**不要**なら、ユーザーガイド自体が述べているとおり、ALB または NLB が引き続き標準の選択肢です。Envoy の拡張機能が必要で、**かつ**パブリックエッジも必要な場合、現時点でこのコースが採用するのは CloudFront → VPC origin → internal NLB → セルフマネージド Envoy データプレーンであり、パッチ適用も自分で行います。ELB for Envoy は、パッチ適用とスケーリングの負担が主なコストであり、すべての拡張機能が検証を通過するような**プライベート**の Envoy エントリーポイントに最も適しています。

## 8. EKS の経路: Envoy Gateway のデータプレーンを移行する

<a id="eks-migration"></a>

**維持するものと変更するもの。** オープンソースコントローラー `elb-envoy-remote-infra-provider` は、Envoy Gateway のリモートインフラストラクチャープロバイダー API を実装します。Envoy Gateway Pod のサイドカーとして動作し、Unix ドメインソケット経由で Envoy Gateway と通信します。`ELBProxyConfiguration` を関連付けた Gateway ごとに1つのプロキシを作成し（merged-gateways モードでは GatewayClass ごとに1つ）、プロキシから Envoy Gateway の xDS サーバーに接続する bootstrap を生成し、サブネットとセキュリティグループを管理し、Gateway アドレスとしてプロキシの DNS 名を公開します。Envoy Gateway は引き続き Gateway API リソースを変換し、xDS 経由でルートを配信します（[Kubernetes の概要](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)）。**この統合は開発初期段階にあり、API バージョンは `v1alpha1` です。**

「Gateway API リソースを書き直さなくてもよい」という説明には、移行ガイドに記された詳細があります。

| 発表から読み取れること | コントローラーの移行ガイドに記載されていること |
|---|---|
| プロバイダーを「Envoy Gateway と並行して」インストールする | `infrastructure.type: Remote` は**Envoy Gateway のインストール全体**に適用されます。管理対象のすべての Gateway がプロバイダー経由になり、`ELBProxyConfiguration` のない Gateway には**データプレーンがまったく作成されません** |
| 書き直し不要 | HTTPRoute とポリシーはそのままですが、移行中に各 Gateway の**コピーを作成**し（新しい名前、新しい GatewayClass）、各ルートに2つ目の `parentRef` を**追加**します |
| プロキシの移行 | プロキシには**新しい DNS 名**が割り当てられます。インプレースではなく、DNS の重み付けを使って切り替えとロールバックを行います |
| （記載なし） | **既存のインストールをその場で切り替えないでください**。古い Envoy Service は、クラスタ内ポート（たとえばリスナー80に対する `10080`）への転送を続ける一方、リモートの Envoy はリスナー自身のポートで待ち受けます。そのため、古い Gateway は `Programmed` のままトラフィックを処理できなくなります |

FAQ には、Envoy Gateway のユーザーは「ELB for Envoy Extension Server をインストールすれば、移行は不要」とありますが、これはユーザーガイドに記載されたコントローラー名や並行移行の手順と一致しません。ユーザーガイドとコントローラーのドキュメントに従って計画してください。

**バージョンの固定。** コントローラー v1.0.0 は、Envoy Gateway **v1.10**、Envoy **1.40**、Gateway API **v1.6.1**、Kubernetes **v1.34～v1.37** でテストされています。作成するすべてのプロキシには、コントローラーがビルドされたときに対応していた Envoy Gateway リリースの Envoy バージョンを設定し、既存プロキシのバージョンは変更しません。Envoy Gateway とコントローラーを一緒にアップグレードしてください（[コントローラー: 互換性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)）。このコースの[Gateway API の章](./04-gateway-api.md)では独自の例で Envoy Gateway 1.9.2 に固定しているため、移行ではまずコントローラーの対応表に記載されたバージョンに Envoy Gateway をアップグレードします。

同じページに記載されている**その他の前提条件**: プロキシと同じ VPC 内の EKS ノード、VPC 内でルーティング可能な Pod IP（VXLAN などのオーバーレイは不可）、リモートインストールで Envoy Gateway 自身のリーダー選出を**無効化**すること（サイドカーが独自にリーダーを選出します）、IRSA または EKS Pod Identity によるコントローラー IAM 権限、standard チャネルの Gateway API CRD がすべてインストール済みであること、internal プロキシの場合は `kubernetes.io/role/internal-elb` タグの付いたサブネット、そして file シンクではないアクセスログ。Envoy Gateway のデフォルトアクセスログは `/dev/stdout` に書き込みますが、これはコントローラーが拒否する file シンクです（Gateway には `FailedDeployModel` イベントが発生し、プロキシは作成されません）。そのため、新しい GatewayClass の `EnvoyProxy` では OpenTelemetry または ALS シンクを使うか、利用開始ガイドの例のように `telemetry.accessLog.disable: true` を設定する必要があります（[コントローラー: 互換性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)、[可観測性: file シンク](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md#file-sinks)、[利用開始、ステップ3](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)）。

**リモートインストールにおける Envoy Gateway の設定**（移行ガイドのステップ1にある Helm values の `config.envoyGateway` セクション。フィールド名は Envoy Gateway v1.10.0 の API 型に照らして確認済みです。`infrastructure.type` には `Host` または `Remote` が設定可能で、`remote.service` は拡張サービスです）。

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

この2つ目の Envoy Gateway は、移行ガイドに記載されているように**新しい名前空間**（`envoy-gateway-elb`）に `--skip-crds` を指定してインストールします。CRD は既存のインストールがすでに所有しているためです。コントローラー IAM ポリシーは、その名前空間にある `envoy-gateway` サービスアカウントに付与します。次に、新しい GatewayClass（移行ガイドでは `elb-proxy-aws`）を作成し、`spec.controllerName: gateway.envoyproxy.io/elb-gatewayclass-controller` を指定します。既存のインストールは独自のコントローラー名（Envoy Gateway のデフォルトは `gateway.envoyproxy.io/gatewayclass-controller`）を維持するため、それぞれのインストールは自分の GatewayClass のみを管理します（[移行ガイド、ステップ1と2](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#step-1-install-a-second-envoy-gateway)）。

**コースのルールを満たす internal `ELBProxyConfiguration`。** 公式の例ではラップトップからアクセスできるよう `internet-facing` に設定されています。ここでは internal とし、コントローラーのデフォルトの開放状態のインバウンド設定をプライベート範囲に置き換えます。ここでは[ RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) のアドレス空間に属する VPC CIDR を指定しています。以下のすべてのフィールドは CRD リファレンスに記載されています（[コントローラー: 仕様](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)）。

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

サブネットは、`networkConfiguration.vpcConfiguration.subnets` に2つ以上指定しない限り、`kubernetes.io/role/internal-elb` を使った検出によって選択されます。独自の `securityGroups` を指定すると、コントローラーは `ingressCidrs` を無視し、ノードルールも追加しません。その場合は、プロキシから Envoy Gateway への TCP 18000（Wasm 用の18002も）、バックエンド Pod、ミラーターゲット、`ext_authz` および `ext_proc` サービスへの通信を、ユーザー自身が許可する必要があります。コントローラー管理のグループを使う場合でも、ノードルールはノードのセキュリティグループにのみ適用されます。独自のセキュリティグループを持つ Pod（Pod 用セキュリティグループ、または VPC CNI カスタムネットワーキング）の場合、Envoy Gateway Pod のグループでは TCP 18000（および18002）、バックエンド Pod のグループではバックエンドポートを許可し、送信元にバックエンドのセキュリティグループを指定する必要があります。設定しないとプロキシが設定を取得できないか、バックエンドへのリクエストに失敗しますが、**クラスタ内ではエラーが一切報告されません**（[コントローラー: セキュリティグループ](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md#node-security-group-rules)）。

**後から Web ACL を変更する。** 属性の更新によってサービスが `waf.web_acl_arn` を変更することはありません。別の Web ACL に切り替えるには、ユーザー自身の認証情報を使って `aws wafv2 associate-web-acl --web-acl-arn <new-arn> --resource-arn <proxy-arn>` を実行します（削除するには `disassociate-web-acl` を実行します）。その後、新しい ARN に属性を設定するか、エントリを削除して、仕様をプロキシの状態に一致させます（[コントローラー: AWS 統合](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl)）。一方、`waf.fail_open.enabled` はいつでも変更できます。

**移行中のルート。** 各 HTTPRoute はルールを維持し、移行ガイドの例どおり、新しい Gateway を2つ目の親として追加します。

```yaml
spec:
  parentRefs:
    - name: orders-gateway           # existing in-cluster Envoy Gateway
    - name: orders-gateway-elb       # new Gateway on the remote install
```

**AWS Load Balancer Controller との関係。** リモートプロバイダーは、[AWS Load Balancer Controller](./03-aws-lb-controller.md) 経由ではなく、ELB for Envoy API と EC2 API を使ってプロキシ自体を作成します。また、「プロキシのアドレスを保持する Kubernetes Service」を作成し、プロキシの DNS 名をその Service のロードバランサーのステータスに書き込みます。Envoy Gateway はこの情報から Gateway アドレスを取得します（[コントローラー: 仕組み](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)）。確認したページには、その Service のタイプや AWS Load Balancer Controller がそれをどう扱うかは記載されていません。両コントローラーを実行する非本番クラスタで競合の有無を確認してください（未検証）。AWS Load Balancer Controller は旧経路でも引き続き関係します。クラスタ内 Envoy の手前に配置する NLB は、通常 Service のアノテーションから作成されます。これを `ELBProxyConfiguration` のフィールドに対応付けます（スキームは `ipAddressingConfiguration`、サブネットは `vpcConfiguration.subnets`、`loadBalancerSourceRanges` は `ingressCidrs`）。切り替え後に削除してください。

## 9. 可観測性: 各シグナルが示すこと

| シグナル | 場所 | 証明できること | 証明できないこと |
|---|---|---|---|
| CloudWatch メトリクス。名前空間 `AWS/ProxyELB`、ディメンション `LoadBalancer` = プロキシ ARN（[プロキシメトリクスの表示](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html)） | ユーザーのアカウント | リクエスト量、下流と上流の HTTP クラス、上流の接続エラーと TLS エラー、`UpstreamResponseTime` | アイドル期間中の情報。リクエストが流れている間だけメトリクスが報告されます |
| `HTTPCode_Downstream_*` と `HTTPCode_Upstream_*` | CloudWatch | ステータスがおおよそプロキシから返されたのか、ターゲットから返されたのか | 正確な帰属。クラスの合計は `RequestCount` と一致せず、1XX のカウントもありません |
| Envoy プロセス（アプリケーション）ログ。ロググループ `/aws/elb-proxy/<proxy-name>`、ENI ごとに1つのストリーム | プロキシロールで発行する CloudWatch Logs | プロキシインターフェイスごとの起動、設定、接続エラー | リクエストごとのアクセスログ |
| アクセスログ | OpenTelemetry、HTTP/TCP gRPC（ALS）、または Fluentd ロガーを通じてユーザーのコレクターに送信 | リクエストごとの記録 | プロキシがコレクターに到達できない場合の情報。セキュリティグループルールの不足はサイレントに失敗します |
| Envoy 統計情報 | ユーザーが設定する `stats_sinks`（OpenTelemetry など）、または独自のセキュリティグループを使うポート19001への Prometheus pull（コントローラーのドキュメント） | Envoy 独自のカウンター | 経路を構築しない限り何も得られません |

[プロキシメトリクス](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html)を参照すると、移行時の注意点が2つあります。`HTTPCode_ELB_4XX_Count` と `HTTPCode_ELB_5XX_Count` はなく、ALB の `TargetResponseTime` は秒単位であるのに対して、`UpstreamResponseTime` は**ミリ秒**単位です。同じしきい値を設定した ALB のアラームをそのままコピーすると、1,000倍のずれが生じます。アプリケーションログのデフォルトレベルは `warn` です。CLI フラグではなく、プロキシ属性の `envoy.log_level` または `envoy.component_log_level` でレベルを上げてください（[プロキシログ](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html)）。VPC から CloudWatch Logs に到達できる経路が必要です（このコースのプライベートサブネット設計では VPC エンドポイントを使用します）。

## 10. 障害モードと運用

<a id="failure-modes"></a>

| イベント | 文書化された動作 | 確認する根拠 | 出典 |
|---|---|---|---|
| 設定ファイルを更新する | Envoy のホットリスタート。新しいプロセスがリスナーを引き継ぎ、古いプロセスは**固定60秒間**ドレインされます。HTTP/1.1 には `Connection: close`、HTTP/2 には `GOAWAY` が返ります。TCP と WebSocket の接続は積極的には閉じられず、クライアントが再利用をやめることを前提にドレインします | 変更記録、`HTTPCode_Downstream_5XX_Count`、クライアントの再接続エラー | [プロキシ上で Envoy が動作する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| 60秒以内に2回更新する | 最も古い Envoy プロセスは直ちに終了し、その接続が強制的に閉じられる可能性があります。更新の間隔は少なくともドレイン期間分あけてください | 更新時刻 | [制限](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| アーカイブのみを更新する | 再起動せずにファイルを配置します。`watched_directory` データソースがファイルの変更を検出します（証明書のローテーション、ファイルベースの xDS など） | 再起動がないこと、新しいファイルが提供されていること | [プロキシ上で Envoy が動作する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| 設定が `envoy --mode validate` に失敗する | 適用されず、以前の設定が引き続き処理します。状態が `InvalidCustomerConfigurationContents` を伴う `action-required` になることがあります | `aws elb-proxy get-proxy` の `status.reasons`、アプリケーションログ | [プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| AWS が Envoy または OS にパッチを適用する | トラフィック劣化時の自動ロールバックを伴う AZ 間のローリングアップデート（FAQ）。**パッチ適用時のノードごとのドレイン時間は文書化されていません**。60秒という値が適用されると想定しないでください | AWS Health の通知、イベント前後のエラー率グラフ | [FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| xDS コントロールプレーンに到達できない | 通常の Envoy の動作では、「Envoy が最後に受け取った既知の設定は、接続が再確立されるまで保持されます」 | Envoy Gateway の可用性、アプリケーションログに記録される xDS 接続エラー | [Envoy xDS プロトコル](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol) |
| プロキシのスケールまたは再起動中にコントロールプレーンが停止する | **AWS の文書に記載されていない推論**: 新しい Envoy プロセスは bootstrap のみで起動するため、xDS に接続するまでルートがありません。コントロールプレーンは複数レプリカで実行し、データプレーンの可用性の一部として扱ってください | 依存する前に非本番環境でテストします | Envoy の bootstrap と xDS モデルからの推論 |
| AWS WAF に到達できない | デフォルトではリクエストがブロックされます。`waf.fail_open.enabled: true` にすると、検査されないまま通過します | WAF 障害と同時に発生した下流エラーの急増（fail-closed のブロックに使われるステータスコードは文書化されていません。ルールがブロックするリクエストには `403 Forbidden` が返ります） | [AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)、[コントローラー: AWS 統合](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md) |
| サブネットのアドレス不足、SG の削除、KMS キーの無効化 | `InsufficientFreeAddressesInSubnet`、`InvalidSecurityGroupID.NotFound`、`CustomerKmsKeyInaccessible` などの理由を伴う `action-required` 状態になります。原因を修正すると解消します | `status.reasons` | [プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| `BackendTrafficPolicy` にグローバルレート制限が残っている | Envoy Gateway は引き続きプロキシをクラスタ内レート制限サービスに接続しますが、プロキシからは名前解決できません。`failClosed: false`（デフォルト）ではリクエストが通り、**レート制限は通知されないまま適用されません**。`true` では、対象ルートのすべてのリクエストが **HTTP 500** となり、他のルートは引き続き動作します。コントローラーはいずれの場合も報告しません | `false` の場合は根拠なし（レート制限をテストしてください）。`true` の場合は対象ルートのみの 500 | [コントローラー: トラブルシューティング](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md#global-rate-limiting-doesnt-work)、[互換性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |
| CRD の `name`、`roleArn`、または IP 設定が変更される | コントローラー v1.0.0 のドキュメントと CRD リファレンスによると、プロキシは削除されて再作成され、Gateway には**新しいアドレス**が割り当てられます。`roleArn` については出典間で矛盾があります。ユーザーガイドの Kubernetes の概要では、作成後のプロキシロール変更は CRD が拒否されると記載されています。どの変更も、新しいアドレスを伴う置き換えとして扱い、切り替えのように計画してください | Gateway のステータスアドレスの変更、または拒否された `kubectl apply` | [コントローラー: 仕組み](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)、[API リファレンス](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)、[Kubernetes の概要](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html) |
| 仕様で `waf.web_acl_arn` だけを変更する | コントローラーは `attribute "waf.web_acl_arn" is read-only` で停止し、仕様がプロキシの Web ACL と一致するまで、他のプロキシ変更（ネットワークまたは Envoy 設定）も**一切適用しません**。約0.5秒ごとに再試行し、毎回 ELB for Envoy API を呼び出します | Gateway の `FailedDeployModel` Warning イベント | [コントローラー: AWS 統合](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl) |

**ヘルスチェック**には別々のものが2つあります。サービスは、ユーザーが設定できない挿入済み管理用拡張機能を通じて、自身のノードをヘルスチェックします。ターゲットのヘルスチェックは、Envoy の設定（または Envoy Gateway ポリシー）で定義されるものです。アクティブチェックを設定していない場合、Envoy が失敗したエンドポイントを知るのは、xDS 更新と、設定されている場合の outlier detection によるものだけです。

## 11. リージョン、料金、クォータ

<a id="regions-pricing-quotas"></a>

**GA 時点での提供リージョン（14）:** 米国東部（バージニア北部）、米国東部（オハイオ）、米国西部（オレゴン）、欧州（アイルランド）、欧州（フランクフルト）、欧州（ストックホルム）、欧州（スペイン）、アジアパシフィック（シドニー）、アジアパシフィック（香港）、アジアパシフィック（東京）、アジアパシフィック（シンガポール）、アジアパシフィック（ムンバイ）、アジアパシフィック（マレーシア）、アジアパシフィック（タイ）（[What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)）。**アジアパシフィック（ソウル）、`ap-northeast-2` は一覧にありません**。`AWS::ElasticLoadBalancingProxy::Proxy` CloudFormation リソースの AWS リージョン別提供状況データでも、2026年12月15日時点で `ap-northeast-2` は利用不可と報告されていました。ソウルにある EKS クラスタでは、現時点で同じリージョン内にこのサービスを利用できません。

**料金モデル**（[ELB の料金](https://aws.amazon.com/elasticloadbalancing/pricing/)）: プロキシごとの時間料金（1時間未満の利用も1時間分として課金。`active` になってから削除をリクエストするまで）に、**毎分**測定される LCU 料金が加わります。課金対象となるのは4つのディメンションのうち最も高い1つです。

| ディメンション | 1 LCU |
|---|---|
| 処理バイト数 | 1時間あたり1 GB |
| フロー | 1分あたり3,000フロー（確立済み TCP 接続、または直近60秒に使用された個別のセッション） |
| コンピューティング | 0.05 vCPU（標準 vCPU に正規化） |
| メモリ | 0.1 GiB |

料金ページによると、カスタムフィルター、外部認可、Wasm はリクエストごとに多くの vCPU を使用するため、コンピューティングが最も高いディメンションになる可能性があります。料金の例では、米国東部（オハイオ）の料金として**1時間あたり $0.0275**、**1 LCU あたり $0.01** が使われています。使用するリージョンの料金はページで確認してください。

### 例題: `ext_authz` フィルターが料金に与える影響

米国東部（オハイオ）にプロキシを1つ置くものとします。認可を追加する前の値は、処理バイト数が1時間あたり1.5 GB、1分あたり2,400フロー、0.08 vCPU、0.09 GiB であり、リクエストごとに `ext_authz` を呼び出すと vCPU が0.16になると仮定します（測定値ではなく、計算例です）。

| | バイト数 | フロー | コンピューティング | メモリ | 課金対象 LCU | 1時間あたりの合計 |
|---|---|---|---|---|---|---|
| 追加前 | 1.5 | 0.8 | 1.6 | 0.9 | 1.6（コンピューティング） | $0.0275 + 1.6 × $0.01 = $0.0435 |
| 追加後 | 1.5 | 0.8 | 3.2 | 0.9 | 3.2（コンピューティング） | $0.0275 + 3.2 × $0.01 = $0.0595 |

30日間（720時間）では、このプロキシの費用は約 $31.32 から $42.84 になります。重要なのは金額ではなく、ディメンションです。拡張機能が支配的になると、コストを決めるのはトラフィック量ではなくリクエストあたりの CPU であり、`ext_authz` サービス自体のコンピューティング料金は別途発生します。

**クォータ**（[クォータ](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)）:

| クォータ | デフォルト | 調整可能 |
|---|---|---|
| 1アカウント・1リージョンあたりのプロキシ数 | 25 | はい |
| プロキシあたりのアベイラビリティーゾーン数 | 2以上 | いいえ |
| 設定ファイルのサイズ | 128 KB | いいえ |
| 設定アーカイブのサイズ | 圧縮時10 MB、展開時50 MB | いいえ |
| 設定アーカイブ内のエントリ数 | 50 | いいえ |
| プロキシあたりの ACM 証明書数 | 25 | はい |
| ACM 証明書あたりのプロキシ数 | 100 | いいえ |
| AWS WAF Web ACL あたりのプロキシ数 | 100 | はい |

Envoy Gateway プロバイダーを使う場合、merged モードでない Gateway はそれぞれプロキシになります。そのため、複数チームが利用するクラスタでは1リージョンあたり25個という上限を計画値として考慮してください。merged-gateways モードでは、GatewayClass ごとに共有プロキシを1つ使うことでこの上限と引き換えられます。

## 12. 机上演習: 移行判断記録

<a id="desk-exercise"></a>

**シナリオ。** `us-east-1` の EKS チームが、Orders API の ingress としてセルフマネージド Envoy Gateway を実行しています。カスタム gRPC `ext_authz` サービスがパートナートークンを検証し、呼び出し元の送信元 IP アドレスがパートナー許可リストにあるかどうかも確認します。公開範囲は CloudFront の背後にある内部のみです。経路は CloudFront → VPC origin → internal NLB（AWS Load Balancer Controller が作成）→ Envoy Pod です。アクセスログは stdout に出力され、ノードエージェントが収集しています。1つの `BackendTrafficPolicy` がグローバルレート制限を使用しています。プラットフォームチームは Envoy へのパッチ適用をやめたいと考えており、ELB for Envoy の採用可否をあなたに尋ねています。

**次の項目を含む判断記録を作成してください。**

1. **背景**: 現在の経路と、チームがやめたい作業。
2. **採用可否の基準**: それぞれについて、答えとなるページを添えた yes/no の問い。
3. **検証の根拠**: 本番トラフィックを移す前に、どこから何を収集するか。
4. **ロールバックのトリガー**: 測定可能な条件と、それに対するアクション。
5. **判断と再確認日**。

### 記入例（受け入れ可能な記録の一例）

| # | 基準 | 判定 | 移行を阻むか |
|---|---|---|---|
| 1 | internal のまま、VPC origin 経由でプロキシを CloudFront の背後に配置できますか？ | 文書化されていません。VPC origins の一覧には ALB、NLB、EC2 のみが記載されています（5節） | **はい**。エッジ経路には使えません |
| 2 | 対象リージョンで利用できますか？ | `us-east-1` は GA の14リージョンに含まれます | いいえ |
| 3 | すべての拡張機能が2段階の検証を通過しますか？ | `ext_authz` は非対応機能の一覧にはありませんが、ビルドによっては拡張機能が含まれないことがあります。本番以外のプロキシで `envoy --mode validate` を実行して確認する必要があります | 確認するまでは未確定 |
| 4 | 認可ロジックはクライアント IP アドレスに依存していますか？ | はい（パートナー許可リスト）。バックエンドが `X-Forwarded-For` で認識するのは AWS 所有のアドレスです | **はい**。許可リストをトークンクレームまたはエッジに移すまでは不可 |
| 5 | file または stdout アクセスログを使用していますか？ | はい。OpenTelemetry または ALS シンクに移行し、コレクターへの経路をセキュリティグループで許可する必要があります | 変更後はいいえ |
| 6 | グローバルレート制限を使用していますか？ | はい。`type: Local` に移行し、インスタンスごとのカウントを受け入れる必要があります | 変更後はいいえ |
| 7 | Pod IP は VPC 内でルーティング可能ですか？また、新しいインストールでは EG のリーダー選出が無効ですか？ | VPC CNI を使っているため Pod IP はルーティング可能です。2つ目のインストールではリーダー選出を無効化する必要があります | いいえ |
| 8 | Envoy Gateway のバージョンはコントローラーの対応表に記載されていますか？ | このコースの例は 1.9.2 ですが、コントローラー v1.0.0 では v1.10 が必要です | アップグレード後はいいえ |
| 9 | NLB で静的 IP、PrivateLink、または Global Accelerator を使っていますか？ | いいえ | いいえ |

**判断:** **エッジ経路には採用不可**（基準1と4）。証拠を収集するために、内部の呼び出し元だけが使う別の VPC 内 Gateway でのパイロットは、条件付きで**採用可**です。四半期ごと、または AWS が VPC origin 対応を発表したときに、CloudFront VPC origins のページと ELB for Envoy ユーザーガイドを再確認してください。

**パイロットでの検証の根拠**（推測せず、収集すること）:

- Envoy Gateway が生成する実際の bootstrap（`ext_authz` フィルターを含む）について、`CreateProxy` または `UpdateProxyConfiguration` の結果と、`InvalidCustomerConfigurationContents` 理由がなくプロキシ状態が `active` であること。
- すべてのプロキシ ENI から Envoy Gateway への TCP 18000 の xDS ストリームが確立していることを示すアプリケーションログ行。
- 7日間分の `HTTPCode_Downstream_*` と `HTTPCode_Upstream_*` のベースライン、およびミリ秒単位の `UpstreamResponseTime`。これを旧経路の Envoy 統計情報（HTTP connection manager の `downstream_rq_5xx` と `downstream_rq_total`、クラスタの `upstream_rq_time`。こちらもミリ秒単位）と比較します。両方で同じ統計値（たとえば平均値）を使います。internal NLB が報告するのはフロー、バイト数、接続、ターゲットのヘルスメトリクスであり、HTTP ステータスクラスやレスポンスタイムは含まれません。そのため、HTTP のベースラインは取得できません。単位換算は不要です（これは旧経路が秒単位の `TargetResponseTime` を使う ALB の場合に限って必要です）。
- 固定の許可・拒否トークンテストセットについて、`ext_authz` サービス独自のログと認可判断が期待どおり一致していること。
- セキュリティグループのレビュー。フロントエンドの送信元が内部クライアント CIDR のみであり（`0.0.0.0/0` なし）、internet-facing アドレス設定がなく、パブリック IP もないこと。
- 計画した設定更新を最初から最後まで観測すること（60秒のドレイン）。長時間の gRPC ストリームについて再接続動作を確認します。

**ロールバックのトリガー:** DNS の重み付けを変更する各段階で、プロキシの5XX率（`HTTPCode_Downstream_5XX_Count` / `RequestCount`）が、Envoy 統計情報から得た旧経路の5XX率（`downstream_rq_5xx` / `downstream_rq_total`）を、合意済みのマージン（例: 0.5パーセントポイント）を超えて10分間上回る場合、または認可判断がテストセットの期待と1つでも異なる場合は、新しいレコードの重みを0にし、古い Gateway には手を加えません。最初に重みを変更する前に、実行するコマンドと担当者を記録に明記してください。

## 13. 成果物と完了条件

| 成果物 | 完了条件 |
|---|---|
| 責任分担図 | リクエスト経路上の各ボックスを AWS、プラットフォーム、アプリケーションのいずれかに割り当て、その根拠となるページを記載していること。Envoy の CVE パッチ適用は What's New の投稿と FAQ、OS のパッチ適用はユーザーガイドに帰属させていること |
| 設定監査 | 既存の bootstrap または Envoy Gateway 設定の各項目を、3節と6節に照らして維持、変更、削除に分類していること |
| ネットワークレビュー | internal アドレス設定、明示的な `ingressCidrs`、またはプライベート送信元のみを許可する独自セキュリティグループ、パブリック IP がないこと、CloudFront VPC origin に関する未対応点を記載していること |
| 判断記録 | 出典付きの採用可否表、根拠の一覧、担当者を記載したロールバックのトリガー、判断、再確認日があること |
| 料金メモ | 料金ページにある各ディメンションを使い、LCU のどのディメンションが主になると予想されるか、その理由を記載していること |

AWS が何にパッチを適用し、何を自分で管理し続けるのか、設定がどのようにプロキシに届くのか、設定が無効な場合やコントロールプレーンが停止した場合にどうなるのか、Envoy Gateway の移行を並行して行う理由、現時点でこのコースの CloudFront エッジをこの製品の手前に配置できない理由、そして提供されているリージョンを、出典を示しながら説明できれば完了です。その後、[クイズ](../quizzes/networking/08-elb-for-envoy-quiz.md)に取り組んでください。

## 参考資料

AWS: ELB for Envoy

- [What's New: Envoy 向け Elastic Load Balancing が一般提供開始](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)（2026年11月25日。Nitro 分離、CVE パッチ適用、14リージョン）
- [ELB for Envoy 製品ページ](https://aws.amazon.com/elasticloadbalancing/elbproxy/)（シングルテナントアーキテクチャ、デフォルトの VPC 暗号化、Health Dashboard のバージョン通知）
- [ELB for Envoy とは](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)（入力、責任、機能）
- [プロキシの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)（アーキテクチャ、サブネット、セキュリティグループ、状態、`action-required` の理由、IP アドレスタイプ、DNS 名、コネクショントラッキングのタイムアウト）
- [Envoy の設定](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html)、[プロキシ上で Envoy が動作する仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)（バージョン、bootstrap フィールド、検証、アーカイブ、ホットリスタートとドレイン、xDS、挿入される要素）
- [Envoy の設定制限と非対応機能](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)
- [プロキシから Lambda 関数を呼び出す](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html)
- [AWS WAF でプロキシを保護する](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)
- [カスタマーマネージドキーでプロキシの設定を暗号化する](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html)
- [ACM 証明書を使って TLS を終端する](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)
- [プロキシメトリクス](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html)、[プロキシメトリクスを表示する](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html)（`AWS/ProxyELB` 名前空間、`LoadBalancer` ディメンション）、[プロキシログ](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html)、[ELB for Envoy のトラブルシューティング](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/troubleshooting.html)
- [ELB for Envoy のクォータ](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)
- [Kubernetes で ELB for Envoy を使用する](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html)、[概要](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)、[利用開始](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)
- [Elastic Load Balancing FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/)（ELB for Envoy の項目: 2年間のバージョンサポート、ロールバック付きのローリングアップデート）
- [Elastic Load Balancing の料金](https://aws.amazon.com/elasticloadbalancing/pricing/)（ELB for Envoy の LCU ディメンションと料金例）

AWS: Envoy Gateway 用コントローラー（aws/elb-envoy-remote-infra-provider、v1.0.0 のドキュメント）

- [リポジトリ](https://github.com/aws/elb-envoy-remote-infra-provider)、[公開中のドキュメント](https://aws.github.io/elb-envoy-remote-infra-provider/)
- [仕組み](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)、[互換性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)、[クラスタ内 Envoy からの移行](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md)、[セキュリティグループ](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md)、[API リファレンス](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)、[可観測性](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md)、[AWS 統合](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md)、[トラブルシューティング](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md)

AWS: 関連サービス

- [Amazon CloudFront Developer Guide: VPC origins でアクセスを制限する](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)（対応するオリジンリソース、GWLB の除外、NLB に必要なセキュリティグループ）
- [Network Load Balancer の CloudWatch メトリクス](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-cloudwatch-metrics.html)（フロー、スループット、接続、TLS、ターゲットヘルスのメトリクス。HTTP ステータスクラスはありません）

Envoy と Envoy Gateway

- [Envoy: xDS REST および gRPC プロトコル](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol)（管理サーバーに到達できない間は、最後に認識された設定が保持されます）
- [Envoy: ヘルスチェック](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)（アップストリームクラスタごとのアクティブチェック、outlier detection によるパッシブチェック）、[コマンドラインオプション](https://www.envoyproxy.io/docs/envoy/latest/operations/cli)（`--concurrency`）、[Wasm の設定](https://www.envoyproxy.io/docs/envoy/latest/api-v3/extensions/wasm/v3/wasm.proto)（ランタイム名）、[クラスタ統計](https://www.envoyproxy.io/docs/envoy/latest/configuration/upstream/cluster_manager/cluster_stats)（`upstream_rq_time` はミリ秒単位）、[HTTP connection manager の統計](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_conn_man/stats)（`downstream_rq_5xx`、`downstream_rq_total`）
- 参考資料（この章の個別の記述の根拠としては使用していません）: [Envoy のホットリスタート](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/hot_restart)、[ドレイン](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/draining)、[外部認可フィルター](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_authz_filter)
- [Envoy Gateway v1.10.0 の API 型](https://github.com/envoyproxy/gateway/tree/v1.10.0/api/v1alpha1)（`infrastructure.type: Remote`、`SecurityPolicy.extAuth`）、[外部認可のタスク](https://gateway.envoyproxy.io/docs/tasks/security/ext-auth/)、[互換性マトリクス](https://gateway.envoyproxy.io/news/releases/matrix/)

標準

- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html)（例で使用するプライベートアドレス空間）
