# AWS/EKS における Palo Alto および Fortinet NGFW の設計と運用

> **レビューの根拠**: VM-Series/FortiGate-VM の AWS GWLB 統合に関する公式ガイドおよびベンダーのセキュリティ勧告。選択したサポート対象ブランチとデプロイモードに照らして、例を確認してください。
> **最終更新日**: 2026年12月16日

NGFW は、通過するセッションに設定済みのポリシーを適用します。アプライアンスを追加しても、すべての VPC や Pod のフローが検査されるとは限りません。この章では、統合要件、管理、TLS、セッション、容量を比較し、[GWLB パスの検証](./16-gwlb-geneve-inspection.md)につなげます。

## 1. デプロイモデルを選択する

| モデル | 構成 | PoC で確認する内容 |
|---|---|---|
| 分散検査 | ワークロード VPC 内のパスとアプライアンス | フリート全体でのローカルパス、AZ の分離、ポリシーの一貫性 |
| 集中検査 | TGW/検査 VPC を経由する、選択された複数 VPC のトラフィック | 経路の対称性、TGW appliance mode、NAT、例外 |
| GWLB 挿入 | GWLBE から GENEVE 対応フリートへ転送 | カプセル化、ヘルス、フローの再割り当て、アプライアンスのポリシー |
| ベンダー管理サービス | サポート対象のマネージド NGFW デプロイ | 製品固有のルーティング、ポリシー、ログ記録、アカウントの責任範囲 |

集中検査の対象となるのは、TGW にルーティングされたトラフィックです。VPC 内、ノード内、その他の接続は個別に確認してください。GWLB エンドポイントや TGW appliance mode だけでは、アプライアンスがなければ検査は行われません。[S24] [S29] [S30]

VM-Series は Palo Alto Cloud NGFW とは異なり、FortiGate-VM は FortiWeb とは異なります。サポート状況、機能、勧告は実際に使用する製品に合わせてください。CVE-2026-0322 の対象外とされているのは Cloud NGFW です。[S03]

### 2026年12月更新: 比較対象となる AWS Network Firewall の選択肢

ベンダー製品の PoC は、通常 AWS Network Firewall と比較されます。2026年後半の複数の変更により比較内容が変わるため、ベースラインで実際にどの変更を使用しているかを記録してください。

| 変更 | AWS の説明 | 比較時の注意点 |
|---|---|---|
| [次世代ファイアウォール (NGFW) ポリシー][S79] (11月10日) | アクセス制御用の**ファイアウォールエンジン**と、マネージドまたはカスタム IPS ルールグループ用の**IPS エンジン**を備える `FirewallPolicyV2` ポリシー。それぞれ独自の容量を持ちます。組み込みルールグループは必要に応じて容量を使用し、すべてのルールはステートフルです。既存の (Classic) ポリシーは引き続き動作し、ファイアウォールはどちらか一方のポリシータイプを使用します。すべての商用リージョンおよび AWS GovCloud (US) リージョンで追加料金なしで利用できます。[S79] [S80] | アプライアンスのゾーンまたはセキュリティポリシーと脅威プロファイルを、単一の Classic ルールリストではなく、ファイアウォールセクションと IPS セクションに対比して比較してください。 |
| [アクティブ脅威防御におけるエージェント型攻撃フレームワーク][S81] (12月14日) | アクティブ脅威防御のマネージドルールグループ (`AttackInfrastructure`) に、エージェント型攻撃フレームワークのインフラストラクチャを示すインジケーターが追加され、AWS により更新されるようになりました。次世代ポリシーでは、IPS セクションにある IPS タイプのマネージドルールグループとなるため、`ActionOrder` バリアントが適用されます。GovCloud (US) と中国を含む、Network Firewall が稼働するすべてのリージョンで利用できます。[S81] [S82] | ブロック率を比較する前に、ベンダーのフリートと AWS のベースラインがそれぞれどの脅威インテリジェンスフィードを利用しているかを記録してください。 |
| [明示的プロキシと NAT Gateway の関連付け][S83] (11月19日) | NAT Gateway に関連付けられた Network Firewall は、1つのポリシーで明示的プロキシとして、またネイティブ NAT を備えた透過型ファイアウォールとして動作します。CIDR が重複する VPC も含め、VPC エンドポイント経由で到達でき、フィルタリングされたトラフィックは NAT Gateway のアドレスから送信されます。16リージョンで提供されますが、**Asia Pacific (Seoul) は記載されていません**。[S83] | トラフィックは NAT Gateway 経由で送信されるため、アウトバウンドパスとして扱ってください。クライアントのプロキシ設定をどのように配布するかなど、ベンダーの明示的プロキシモードと比較してください。 |
| [自動インターネットファイアウォール][S84] (**プレビュー**、11月20日) | 対象範囲内の VPC (選択した VPC、アカウント、組織、OU) の Internet Gateway でネイティブ NAT を適用します。ルーティングを変更せずに、IGW のインバウンドおよびアウトバウンドトラフィックを対象とします。アクティブ脅威防御を含む Amazon マネージドルールグループを使用するデフォルトポリシーが提供され、将来の VPC やサブネットにも適用できます。投稿によると、「MXP」、AWS GovCloud、中国を除くすべてのリージョンでプレビュー提供されています。Amazon VPC または Network Security Manager のコンソールから開始します。[S84] | 既存の IGW に対するガードレールです。このガイドの公開範囲モデルは変更しません。唯一のパブリックエントリーポイントは、VPC origin を経由して CloudFront から内部ロードバランサーへ接続する経路のままであり、コンピューティングリソースにパブリック IP はありません。プレビューの条件が適用されます。 |
| [VPC IPAM ポリシー][S85] (11月20日) | IPAM ポリシーにより、自動インターネットファイアウォールで使用するパブリック IPv4 アドレスを、選択した IPAM プール (BYOIP または Amazon が提供する連続ブロック) から割り当てられます。すべての商用リージョンで利用できます。プールが枯渇すると、リソースは Amazon 提供のアドレスにフォールバックします。[S85] | 送信元 IP アドレスを許可リストに登録しているパートナーには、フォールバックが発生する場合も伝えてください。 |

AWS のマネージドオプションにより、アプライアンスのパッチ適用と GENEVE の処理は不要になりますが、この章で求める証跡が不要になるわけではありません。ルートのカバレッジ、NAT の位置、Pod の帰属、ログの保持には、引き続き同じ PoC 記録が必要です。AWS Network Firewall と Palo Alto Networks Software Firewalls が利用できる Transit Gateway のコンテキスト共有については、[GWLB と GENEVE](./16-gwlb-geneve-inspection.md#tgw-network-function-attachment)を参照してください。

### 新しいアカウントを接続する: そのトラフィックは検査ファイアウォールを通るか？

新しいアカウントや VPC が既存のネットワークに加わる場合、接続方式によって、集中検査がそのトラフィックを認識できるかどうかが決まります。次の2つの問いで判断できます。このフローは集中ファイアウォールを通る必要があるか、また、データセンターやオフィスから始まるのか、それとも別の VPC から始まるのか、です。

| 接続 | 集中検査を通るか？ | 適している場合 |
|---|---|---|
| Transit Gateway アタッチメント (AWS RAM で共有する TGW) | TGW ルートテーブルが検査 VPC を経由するようにフローをルーティングする場合は通ります [S91] | フローの検査が必要で、既存のファイアウォールポリシーとルートテーブル設計を再利用すべき場合。アタッチメントごとにコストが加算されます。 |
| VPC ピアリング | 通りません。ピアリングは推移的ではなく、エッジ間ルーティングをサポートしないため、トラフィックを検査 VPC 経由でヘアピンさせることはできません [S91] [S92] | セキュリティグループと NACL だけで制御できる、少数の VPC 間の VPC 間トラフィックに限る場合 |
| 新しい VPC の仮想プライベートゲートウェイに関連付けた Direct Connect gateway | TGW ベースの検査は通りません。オンプレミスのトラフィックは、プライベート仮想インターフェイス経由で VPC に直接到達します。すでに TGW に関連付けられている Direct Connect gateway に仮想プライベートゲートウェイを追加で関連付けることはできないため、別の Direct Connect gateway が必要です。また、1つの Direct Connect gateway 上の VPC 同士で CIDR を重複させることはできません [S95] | 集中検査よりレイテンシーを重視し、データセンターのファイアウォールまたは VPC 内の制御でフローを検査する場合 |
| AWS PrivateLink (NLB endpoint service) | エンドポイントからサービスへのホップは通りません。TGW 経由でインターフェイスエンドポイントに到達するクライアントは、そこへ向かう途中で検査 VPC を通る場合があります。公開されるのはサービスのリスナーポートだけで、接続はコンシューマー側からのみ開始され、CIDR は重複可能です [S93] | アカウントが単一のサービス (内部 API など) を提供し、それ以外のリソースに到達する必要がない場合 |

ルートのアドバタイズメントは、検査とは別の制御です。Direct Connect gateway に関連付けられた TGW を使用する場合、オンプレミス側が受信するのは、その関連付けで設定された**許可済みプレフィックスのみ**であり、アタッチされた VPC の CIDR ではありません。よくある落とし穴は、既存のサマリープレフィックス (たとえば `/8` や `/16`) が新しい VPC の範囲をすでに含んでおり、データセンターから初日よりその VPC にルーティングできてしまうことです。その後、トラフィックが実際に到達するかどうかは、TGW ルートテーブルの関連付けと伝播によって決まります。新しい範囲を分離するには、共有 TGW 上で独自のルートテーブルを使用し、より具体的なアドバタイズメントが必要なら許可済みプレフィックスを調整してください。2つ目の TGW をピアリングで接続する方法でもルートを分離できますが、ホップが増え、運用するルートテーブルも増えます。[S94]

セクション8の PoC 計画に選択した接続方式を記録し、使用される経路を証明するフローテストを含めてください。検査されるべきフローはファイアウォールのログに現れる必要があり、検査されないフローは上の表を根拠に説明できなければなりません。

## 2. ベンダー固有の GWLB 統合

| レビュー項目 | Palo Alto VM-Series | Fortinet FortiGate-VM |
|---|---|---|
| 統合 | PAN-OS GWLB 統合、ベンダーテンプレート、または手動構成 | GENEVE インターフェイスと、単一 AZ/複数 AZ のデプロイガイド |
| データパス | デカプセル化後、インターフェイス/ゾーン/セキュリティポリシーを適用 | デカプセル化後、インターフェイス/ポリシー処理を適用 |
| カプセル化 | UDP 6081、およびサポート対象のリリース/モード | UDP 6081、GWLB ノードの GENEVE 構成、AWS TLV の処理 [S42] |
| ポリシーの前提条件 | インターフェイス、ゾーン、許可設定、セキュリティプロファイル | GENEVE インターフェイス、ファイアウォールポリシー、UTM/セキュリティプロファイル |
| 管理 | 該当する Panorama/管理構成と変更監査 | 該当する FortiManager/FortiAnalyzer 構成と変更監査 |
| 障害/スケーリング | GWLB の登録/登録解除、アプライアンスのセッション/構成処理 | GWLB の登録/登録解除、アプライアンスのセッション/構成処理 |

出典: [VM-Series の概要][S19]、[手動構成][S20]、[統合の有効化][S21]、[Fortinet のインターフェイス構成][S22]、[FortiGate デプロイガイド][S23]。AWS は GWLB の GENEVE TLV 形式と Option Class `0x0108` を、別途[ターゲットグループのドキュメント][S42]で定義しています。参照先の Fortinet 7.0.0 ガイドはデプロイの仕組みを示すものであり、**本番環境に推奨されるバージョンではありません**。実際に選択したサポート対象ブランチについて、ガイド、PSIRT、イメージを確認してください。

### Palo Alto: 統合、インターフェイス、デフォルトのゾーンポリシー

GWLB 統合のサポート状況を、実際のインターフェイス、ゾーン、ヘルスチェック、ポリシーと照合してください。有効化ガイドには、管理インターフェイスとデータインターフェイスの入れ替え、および GWLB 検査の有効化が記載されています。機能の最低サポートバージョンは、現在安全なパッチや本番バージョンの推奨を意味するものではありません。[S21]

手動ガイドには、HTTP ヘルスチェックは使用できず、HTTPS/TCP を推奨するとありますが、後の管理プロファイルの手順には HTTP を有効化する記述があります。**この曖昧さを根拠に、自動的に構成しないでください。** 選択したバージョン/テンプレートでサポートされるプロトコルと応答を確認し、ベンダーに問い合わせてください。ヘルスチェックの成功は、シグネチャ、ライセンス、検査ポリシーが機能していることを証明しません。[S20]

AWS は、TLS 1.3 のみをサポートするターゲットでは HTTPS ヘルスチェックが失敗することも記載しています。ヘルスチェックのエンドポイントは、TLS 1.2 など、それ以前のバージョンをサポートする必要があります。このヘルス要件は、検査対象のアプリケーション TLS のサポートとは別のものです。[S26]

同じガイドには、GWLB トラフィックは intrazone として扱われ、デフォルトの intrazone ルールはすべてのトラフィックを許可するとあります。意図したポリシーの対象外のトラフィックが拒否されるよう、デフォルトアクションと適用されるプロファイルを確認してください。インターフェイスを有効にするだけでは、ブロックポリシーは完成しません。[S20]

### Fortinet: インターフェイスとポリシーを一体で検証する

Fortinet のデプロイ後ガイドでは、同じ AZ にある GWLB インターフェイスの IPv4 アドレスを GENEVE ピアとして使用し、受信した GENEVE インターフェイス経由でエグレスを戻すよう設定します。管理アドレスやアプリケーションアドレスで代用しないでください。必要なカプセル化メタデータと、選択したモードのサポート状況をデプロイメントドキュメントで確認してください。[S22] [S23]

意図した許可/拒否ポリシーと検査プロファイルがない GENEVE インターフェイスでは不十分です。別個の FGCP HA 設計と、独立した GWLB ターゲットも異なる構成要素です。ベンダーがサポートする HA/セッション共有モードを選び、検証してください。

## 3. アプライアンスの管理プレーンを保護する

```mermaid
flowchart TB
    M["Approved management path + administrator authentication"] --> C["Panorama / FortiManager etc."]
    M --> F["Appliance management interface"]
    C --> F
    G["GWLB data path UDP 6081"] --> P["Appliance inspection interface"]
    F -. "Configuration changes" .-> P
    F --> L["External audit / log storage"]
    P --> L
```

これは論理的な責任分担を示しています。実際の ENI/サブネット数は、選択したベンダーテンプレートに従います。

管理に関する推奨基準:

- アプライアンス/マネージャーの HTTPS、SSH、API へのアクセスを、承認済みの管理経路と送信元に制限する。
- 個別アカウント、最小権限、サポート対象の MFA、独立した復旧用アカウントを管理する。
- 自動化トークン、SSO、集中管理に関する管理者操作/構成変更を監査する。
- パブリック IP、EIP、リスナー、代替ポート、その他の ENI が実際に公開されていないか確認する。
- ログ/構成リビジョンを外部に保持し、時刻同期を検証する。
- サポート対象ブランチ、ホットフィックス、シグネチャ、マネージャーとの互換性を一覧化する。

PAN-OS の勧告では、管理アクセスを信頼できる内部アドレスに制限することが推奨されています。2026年の RCE には認証済みの攻撃者も含まれるため、送信元制限と管理者認証の両方を確認してください。[S03] [S04]

手動デプロイガイドでは、管理 ENI に EIP を割り当てます。これは構成例の手順として扱い、デフォルトで公開する要件とはみなさないでください。本番環境に導入する前に、実際のアクセス方法を勧告の「信頼できる内部送信元に制限する」という要件に照らして調整してください。[S20] [S03] [S04]

FortiCloud SSO のインシデントでは、アカウントをまたぐログインや管理者/VPN の変更が発生しました。公式の訂正では、この問題の対象外としてサードパーティの SAML IdP と FortiAuthenticator が挙げられています。これをあらゆる SSO 方式に一般化しないでください。[S05] [S06]

## 4. TLS の可視性

| 検査ポイント | デフォルトで見える情報 | ペイロード検査の確認事項 |
|---|---|---|
| HTTPS 終端前の NGFW | パケット、接続、公開される TLS メタデータ | サポート対象の復号、鍵/証明書、クライアント互換性 |
| WAF が関連付けられた CloudFront/ALB | リソースから WAF に提供されるリクエスト部分 | ボディ/gRPC/サイズ超過の制限 |
| ALB→Pod の再暗号化経路にある NGFW | その区間の TLS 接続 | 別途の復号またはエンドポイント層での検査 |
| メッシュの mTLS 区間 | 観測可能なピア/トランスポートのメタデータ | メッシュの信頼、認可、サポートされる検査位置 |

GWLB は TLS を終端するのではなく、GENEVE でカプセル化します。GENEVE 自体は暗号化ではありません。Network Firewall の TLS 検査にも、別途ポリシーと証明書の構成が必要です。アプライアンスを通過することと、正常に復号できることは別の事実です。[S24] [S31] [S35]

復号の PoC では、TLS バージョン/暗号スイート、HTTP/2、gRPC、WebSocket、mTLS、証明書ピンニング、クライアント CA の信頼、規制上の例外を対象にしてください。例外に対する補完的な制御を記録してください。「SSL inspection」という名前の設定があっても、暗号化されたペイロードがすべて検査された証拠にはなりません。

HTTPS ALB ターゲットグループを使っていても、バックエンド証明書の信頼性が検証されるとは限りません。AWS によると、ALB はターゲット証明書を検証しません。必要なサーバー ID チェックは別途設計してください。[S38]

### 2026年12月更新: 解決済み IP 検証をドメインルールに適用する

通常、ドメインルールはクライアントが提示する名前、すなわち TLS SNI または HTTP `Host` ヘッダーに一致します。[2026年10月21日][S86]以降、AWS Network Firewall は、VPC の Route 53 Resolver が実際に接続先 IP アドレスを返したかどうかも確認できます。これにより、クライアントが許可された SNI または `Host` 値を無関係な IP アドレスに送信する場合の抜け穴を塞げます。また、SFTP や SSH のようにドメインフィールドを持たないプロトコルにも、ドメインベースのルールを適用できるようになります。[S86] [S87]

- **ポリシーレベル** (解決済み IP 検証): あらゆるドメインについて、Resolver が接続先を解決したかを確認し、条件を満たさない接続に適用する実施アクションを設定するファイアウォールポリシー設定です。単独で使用できます。
- **ルールレベル** (解決済みドメインルール): `AWS_ROUTE_53_RESOLVED_DOMAIN` ドメインリストのターゲットタイプ、または Suricata キーワード `aws_route_53_resolved_domain` を使って、特定のドメインに一致させます。ポリシーレベルの設定が必要です。

投稿によると、Network Firewall と Route 53 Resolver DNS Firewall が利用可能なすべての商用リージョンで、追加料金なしで利用できます。ベンダーの SNI または URL フィルタリングと比較する際は、VPC Resolver 以外の場所で名前を解決するクライアント (カスタムリゾルバー、DNS over HTTPS、ハードコードされたアドレス) も PoC に含めてください。この検査は VPC Resolver の応答を基準に定義されているためです。[S86] [S87]

## 5. NAT、元のアドレス、Pod の帰属

各セッションについて、次の観測情報を関連付けてください。

| セグメント | 記録内容 |
|---|---|
| アプリケーション/Pod | ワークロード/名前空間、リクエスト ID、Pod/ノードのアドレス、時刻 |
| ノード/CNI | SNAT の動作/モード、実効 NetworkPolicy |
| アプライアンス | 観測された5タプル、ポリシー/プロファイル、アクション、復号結果 |
| NAT/外部 | 変換後のアドレス、宛先、応答、再試行 |
| TGW/GWLBE | アタッチメント、AZ、ルートテーブル、エンドポイント ID |

ノード SNAT の後では、アプライアンスから Pod のアドレスではなくノードのアドレスが見える場合があります。EKS のドキュメントによると、デフォルトの VPC CNI IPv4 エグレスでは、VPC CIDR 外へのトラフィックがノードのプライマリアドレスに変換されます。これはあらゆる構成に当てはまるとは限らないため、外部 SNAT、OS、ルーティングの実際の構成を確認してください。[S44]

Pod のアドレスが維持されても、Pod の置き換え時にアドレスが変わることがあります。IP に基づくポリシーと Kubernetes のラベル/ID に基づくポリシーを区別し、CNI/IPAM の観測情報と関連付けてください。[S33]

異なるアプライアンスにリクエストと応答が到着したり、タプルに互換性がなかったりすると、ステートフル検査が破綻する可能性があります。スティッキー性、NAT の位置、TGW appliance mode、選択したデプロイモードをまとめて検証してください。TGW appliance mode では5タプルのスティッキー性が必要です。2タプル/3タプルモードはサポートされません。透過型 GWLB 設計に任意の SNAT を追加しないでください。[S25] [S29] [S30]

### 2026年12月更新: Network Firewall のコンテナ属性フィルター

AWS Network Firewall の[コンテナ関連付け][S90]は、実行中の Amazon EKS Pod または Amazon ECS タスクの IP セットを動的に保持し、ライフサイクルイベントから情報を取得します。ルールグループは、ハードコードされたアドレスの代わりにこの IP セットを参照します。これは、上で説明した Pod の帰属に対する AWS 側の解決策ですが、同じ制約もあります。IP アドレスに一致し、**Amazon EKS では SNAT を無効にする必要があります**。SNAT が有効だとトラフィックはノード IP とともにファイアウォールに到達し、ルールが一致しません。[S90] [S44]

- [ワイルドカード][S88] (10月8日) により、1つのフィルターで `app=payments-*` のような値を使用できます。[S88]
- [論理演算子][S89] (12月14日) により、`AttributeFilterGroups` を介して OR と NOT を使用できます。最大10グループ、それぞれ1～10個のフィルターを指定できます。コンテナは、少なくとも1つのグループ内のすべてのフィルターに一致する必要があり、`"Negated": true` は一致を除外します。フィルターのキーを持たないコンテナは、そのフィルターにも否定条件にも一致しません。監視構成では `AttributeFilters` と `AttributeFilterGroups` のどちらか一方を使用し、両方は使用できません。[S89] [S90]
- 各関連付けには最大5つの監視構成を設定できます。各構成は同じリージョンおよびアカウント内の1つのクラスターを対象とします。[S90]
- ルールグループが参照できるのは、通常の IP セット (最大5つ) またはコンテナ関連付け (最大30個) のどちらか一方であり、両方は指定できません。次世代ポリシーでは、**ファイアウォール**ルールグループはコンテナ関連付け参照をサポートしませんが、**IPS**ルールグループはサポートします。[S90]

```json
{
  "ClusterArn": "arn:aws:eks:REGION:ACCOUNT:cluster/CLUSTER",
  "AttributeFilterGroups": [
    { "AttributeFilters": [
        { "Key": "namespace", "Value": "payments" },
        { "Key": "tier", "Value": "debug", "Negated": true } ] },
    { "AttributeFilters": [
        { "Key": "app", "Value": "checkout" } ] }
  ]
}
```

AWS の例をもとにしたこの監視構成は、`payments` 名前空間内で `tier` ラベルが `debug` ではない Pod と、任意の名前空間で `app=checkout` のラベルが付いた Pod を追跡します。`tier` ラベルを持たない `payments` の Pod は最初のグループには一致しません。`app=checkout` も持ち、2つ目のグループに一致する場合に限り追跡されます。ベンダーの Kubernetes タグまたはラベル統合と比較する際は、新しい Pod IP を認識するまでの時間と、直前に再利用された IP をどう扱うかを比較してください。[S90]

## 6. セッション、スケーリング、ライセンス、容量

GWLB はターゲット選択、ヘルス確認、フローのフェイルオーバーを提供しますが、独立したアプライアンス間で状態を自動的に複製するわけではありません。ターゲットの追加/削除、`rebalance`、再起動、AZ 喪失の間、**既存セッションと新規セッションの両方**をテストしてください。HA/セッション共有が必要な場合は、ベンダーがサポートするモードと障害条件を確認してください。[S25]

推奨する測定計画:

| 測定項目 | 一定に保つ条件 |
|---|---|
| スループット/パケットレート | パケットサイズ、双方向の比率、小さなパケット、大きなボディ |
| 接続レート/同時セッション数 | TCP/UDP、keepalive、長時間接続の gRPC/WebSocket |
| 検査有効時のスループット | 実際の IPS、マルウェア、URL、ログ記録、TLS 復号プロファイル |
| p50/p95/p99/エラー | アプリケーション/アプライアンス/TGW/AZ の経路とベースライン |
| N-1/AZ 喪失 | 残存インスタンス/ライセンスの容量、CPU/メモリ、ポリシーの準備状況 |
| メンテナンス/スケーリング | 登録の準備状況、ドレイン、ポリシー/シグネチャのデプロイ、セッション中断 |

データシートの値は、管理された条件下でのベンダー間比較にはなりません。ポート、CPU、暗号処理、ライセンス/サブスクリプションの制限を記録してください。総コストには、アプライアンスの EC2/EBS/ライセンス、GWLB/GWLBE、TGW、NAT、AZ 間転送、ログ、運用が含まれます。実際のリージョンにおける価格を項目ごとに算出してください。この調査には、価格見積もりも実測性能も含まれていません。

## 7. パッチ適用と侵害の除去

| 状態 | 必要な確認 |
|---|---|
| 影響の有無を確認済み | 製品、ブランチ、ホットフィックス、機能、公開範囲、勧告の改訂 |
| パッチ適用済み | 修正版リリースが実際にデプロイされていること、マネージャー/テンプレート/シグネチャとの互換性 |
| 侵害を除去済み | 管理者/VPN/システム/構成の変更と、関連する認証情報の使用 |
| 復旧を実証済み | 検査/業務機能、管理アクセスの制限、旧/新セッション、外部ログ |

Fortinet の2025年の分析では、以前の SSL-VPN パッチ適用後もアクセスが持続した事例が説明されています。2026年の SSO 分析では、侵害が確認された場合に構成の監査/復元と認証情報のローテーションを推奨しています。現行バージョンにするだけでは、侵害の完全な排除にはなりません。[S07] [S05]

この過去のシンボリックリンクの問題について、Fortinet は、アップグレード時にリンクを削除するリリースとして 7.6.2、7.4.7、7.2.11、7.0.17、6.4.16 を特定しましたが、構成の確認も引き続き必要です。これらは過去の修復に関する参照情報であり、2026年のバージョン推奨ではありません。[S07]

PAN-OS の修正版リリース/提供予定日の表は、ブランチごとに変更される場合があります。この章の特定バージョンをデプロイ手順に転用するのではなく、変更時に勧告を再確認してください。[S03]

## 8. PoC の受け入れ基準

以下は共通の推奨基準です。必須確認をすべて満たした後で、使いやすさ、運用コスト、性能を比較してください。

1. サポート対象イメージ、ライセンス、ブランチ、公式統合に矛盾がない。
2. 制限された管理アクセスと管理者/構成変更を観測できる。
3. 許可/拒否されるセッションについて、リクエスト/レスポンスのタプルと適用プロファイルを関連付けられる。
4. 復号の対象範囲/例外と、正規クライアントとの互換性を説明できる。
5. 全ターゲットが異常な場合、単一ターゲット障害、AZ 喪失、スケールイン、アップグレードについて、旧/新セッションを用いてテストしている。
6. N-1 容量とアプリケーションのレイテンシー/エラー SLO を測定している。
7. 勧告の確認、パッチ適用、侵害の排除、ロールバックについて、責任者と証跡が定められている。

## 続けて学ぶ

- [GWLB と GENEVE の検査](./16-gwlb-geneve-inspection.md)
- [WAF とオリジン保護](./14-waf-edge-api-security.md)
- [インシデント対応](./13-defense-in-depth-incident-response.md)
- [章末クイズ](../quizzes/security/15-ngfw-paloalto-fortinet-quiz.md)

## 参考資料と調査の根拠

一次資料は2026年10月15日に参照しました。S79～S90は2026年12月15日、S91～S95は2026年12月16日に参照しました。変更を行う前に、選択した製品/ブランチに関する勧告と制約を再確認してください。

- [S03: Palo Alto: CVE-2026-0322][S03]
- [S04: Palo Alto: CVE-2025-0108][S04]
- [S05: Fortinet: FortiOS の SSO 悪用に関する分析][S05]
- [S06: CISA: 既知の悪用脆弱性カタログ][S06]
- [S07: Fortinet: 脅威アクターの活動に関する分析][S07]
- [S19: VM-Series: GWLB 統合][S19]
- [S20: VM-Series: GWLB の手動統合][S20]
- [S21: VM-Series: GWLB 統合の有効化][S21]
- [S22: FortiGate: GWLB のデプロイ後構成][S22]
- [S23: FortiGate: GWLB 統合によるセキュリティ検査][S23]
- [S24: AWS: Gateway Load Balancers][S24]
- [S25: AWS GWLB: ターゲットグループの属性][S25]
- [S26: AWS GWLB: ヘルスチェック][S26]
- [S29: AWS: GWLB と TGW による集中検査][S29]
- [S30: AWS: NAT Gateway のシナリオ][S30]
- [S31: RFC 8926: GENEVE][S31]
- [S33: EKS: ネットワークセキュリティ][S33]
- [S35: AWS Network Firewall: TLS 検査の構成][S35]
- [S38: ALB: ターゲットグループ][S38]
- [S42: AWS GWLB: ターゲットグループ][S42]
- [S44: EKS: アウトバウンドインターネットアクセスと SNAT][S44]
- [S79: AWS What's New: Network Firewall の次世代ファイアウォールポリシー (2026年11月10日)][S79]
- [S80: AWS Network Firewall: 次世代ポリシー][S80]
- [S81: AWS What's New: Network Firewall がエージェント型攻撃フレームワークを検出 (2026年12月14日)][S81]
- [S82: AWS Network Firewall: アクティブ脅威防御][S82]
- [S83: AWS What's New: Network Firewall の明示的プロキシと NAT Gateway の関連付け (2026年11月19日)][S83]
- [S84: AWS What's New: Network Firewall の自動インターネットファイアウォール、プレビュー (2026年11月20日)][S84]
- [S85: AWS What's New: VPC IPAM ポリシーが自動インターネットファイアウォールをサポート (2026年11月20日)][S85]
- [S86: AWS What's New: Network Firewall の Route 53 解決済み IP 検証 (2026年10月21日)][S86]
- [S87: AWS Network Firewall: 解決済み IP 検証][S87]
- [S88: AWS What's New: Network Firewall のコンテナ属性フィルターにおけるワイルドカード (2026年10月8日)][S88]
- [S89: AWS What's New: Network Firewall のコンテナ属性フィルターにおける論理演算子 (2026年12月14日)][S89]
- [S90: AWS Network Firewall: コンテナ関連付け][S90]
- [S91: AWS Prescriptive Guidance: VPC ピアリングと Transit Gateway][S91]
- [S92: AWS Knowledge Center: VPC ピアリングの接続性][S92]
- [S93: AWS ブログ: IP 範囲が重複するネットワークの接続][S93]
- [S94: AWS Direct Connect: 許可済みプレフィックスの相互作用][S94]
- [S95: AWS Direct Connect: 仮想プライベートゲートウェイの関連付け][S95]

[S03]: https://security.paloaltonetworks.com/CVE-2026-0322
[S04]: https://security.paloaltonetworks.com/CVE-2025-0108
[S05]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-sso-abuse-on-fortios
[S06]: https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json
[S07]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-threat-actor-activity
[S19]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer
[S20]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer/manually-integrate-the-vm-series-with-a-gateway-load-balancer
[S21]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer/enabling-vm-series-integration-with-a-gwlb
[S22]: https://docs.fortinet.com/document/fortigate-public-cloud/7.0.0/aws-administration-guide/337773/post-deployment-configuration
[S23]: https://docs.fortinet.com/document/fortigate-public-cloud/7.0.0/aws-administration-guide/571235/security-inspection-with-gateway-load-balancer-integration
[S24]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/gateway-load-balancers.html
[S25]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/edit-target-group-attributes.html
[S26]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/health-checks.html
[S29]: https://aws.amazon.com/blogs/networking-and-content-delivery/centralized-inspection-architecture-with-aws-gateway-load-balancer-and-aws-transit-gateway/
[S30]: https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-scenarios.html
[S31]: https://www.rfc-editor.org/info/rfc8926/
[S33]: https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html
[S35]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/tls-inspection-configurations.html
[S38]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html
[S42]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/target-groups.html
[S44]: https://docs.aws.amazon.com/eks/latest/userguide/external-snat.html
[S79]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-launches-ngfw-policy/
[S80]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/firewall-policies-v2.html
[S81]: https://aws.amazon.com/about-aws/whats-new/2026/12/aws-network-firewall-agentic-offensive-frameworks/
[S82]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/aws-managed-rule-groups-atd.html
[S83]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-proxy-nat-gateway/
[S84]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-automated-internet/
[S85]: https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-ipam-policies-firewall-lambda/
[S86]: https://aws.amazon.com/about-aws/whats-new/2026/10/network-firewall-route-53-ip-validation/
[S87]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation.html
[S88]: https://aws.amazon.com/about-aws/whats-new/2026/10/aws-network-firewall-container-attributes-wildcard/
[S89]: https://aws.amazon.com/about-aws/whats-new/2026/12/network-firewall-logical-operators/
[S90]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/container-associations.html
[S91]: https://docs.aws.amazon.com/prescriptive-guidance/latest/secure-outbound-network-traffic/vpc-region-communication.html
[S92]: https://repost.aws/knowledge-center/vpc-peering-connectivity
[S93]: https://aws.amazon.com/blogs/networking-and-content-delivery/connecting-networks-with-overlapping-ip-ranges/
[S94]: https://docs.aws.amazon.com/directconnect/latest/UserGuide/allowed-to-prefixes.html
[S95]: https://docs.aws.amazon.com/directconnect/latest/UserGuide/virtualgateways.html
