# GWLB と GENEVE：対称な検査経路と障害検証

> **レビューの根拠**：AWS Gateway Load Balancer、PrivateLink、TGW、NAT の公式ドキュメント、RFC 8926、ベンダー統合ガイド。
> **最終更新日**：2026年12月15日

GWLB は、元の IP フローを GENEVE 対応のセキュリティアプライアンスに分散します。GWLBE はコンシューマー VPC 内のルートターゲットであり、検査ポリシーはアプライアンスに配置されます。このガイドでは、[Palo Alto/Fortinet の選定](./15-ngfw-paloalto-fortinet.md)に続き、経路、セッション、障害の検証を扱います。ルートテーブルと受け入れ基準は設計例であり、完全な IaC やデプロイ結果を示すものではありません。[S24] [S27]

## 1. コンポーネントと責務

| コンポーネント | 役割 | 確認事項 |
|---|---|---|
| GWLB | IP フローをターゲットに転送する | AZ、ターゲットグループ、スティッキネス、フェイルオーバー |
| GENEVE ターゲットグループ | アプライアンスの登録、ヘルス、属性を管理する | GENEVE ポート 6081、サポートされる IP/インスタンスターゲット |
| アプライアンス | カプセル化を解除し、検査して再カプセル化する | ポリシー、セッション、ライセンス、メタデータ、MTU |
| エンドポイントサービス | プロバイダーの GWLB をコンシューマー VPC に公開する | 許可されたプリンシパル、承認、所有権 |
| GWLBE | コンシューマー VPC 内のゾーン別ルートターゲット | サブネット、AZ、状態、ルート |
| TGW アプライアンスモード | 1 つのフローの両方向で使用する、検査アタッチメントの AZ ごとの ENI 1 つ | 検査 VPC アタッチメントでの有効な設定 |

エンドポイントサービスの権限と承認が制御するのは接続の確立であり、アプリケーションの認可やアプライアンスのポリシーではありません。アカウントをまたいで物理的なゾーンを比較するときは、アカウント固有の AZ 名ではなく **AZ ID** を使います。[PrivateLink の要件][S27]を確認してください。

GWLB は ALB のようなセキュリティグループを受け取りません。**GWLBE も SG をサポートしません**。ELB API のセキュリティグループパラメーターは ALB/NLB に適用され、エンドポイントの SG パラメーターはインターフェイスエンドポイントに適用されます。アプライアンス/ワークロードの ENI、NACL、ルート、ポリシーを確認してください。[S39] [S40]

## 2. GENEVE は検査用トランスポートであり、暗号化ではない

```text
Outer IP
  └─ UDP destination port 6081
      └─ GENEVE header + options / AWS metadata
          └─ Original encapsulated traffic
```

RFC 8926 は、GENEVE ヘッダー、VNI、可変オプション、UDP トランスポートを定義しています。AWS GWLB は Option Class `0x0108` の TLV メタデータを使用します。アプライアンスは TLV ペアを処理する必要があり、GWLB はそのメタデータを使って戻り先の GWLBE を選択します。サポートされる統合方式を通じて、必要なメタデータを保持してください。一般的な GENEVE サポートだけでは、GWLB との互換性は確認できません。[S31] [S42] [S29]

GENEVE は TLS/IPsec のようにペイロードを暗号化しません。Cilium のオーバーレイと GWLB のカプセル化は、同じポートを使う場合でも目的と経路が異なります。TLS ペイロードの検査には、アプライアンスでの復号、または終端点での制御が必要です。[S31] [S24]

## 3. ゾーン単位の論理的な送信フロー

このシーケンスは、集中型送信トラフィックの**一方向**を示しています。実際の TGW、GWLBE、アプライアンス、NAT の経路は AZ によって選択されます。セッションを維持するには、応答が一貫した検査経路を通る必要があります。

```mermaid
sequenceDiagram
    participant P as Pod / Workload VPC
    participant T as TGW
    participant E as Inspection VPC GWLBE
    participant G as GWLB
    participant F as NGFW target
    participant N as NAT Gateway
    participant I as Internet
    P->>T: Selected outbound flow
    T->>E: Inspection attachment route
    E->>G: Endpoint service data path
    G->>F: GENEVE / UDP 6081
    F->>G: Inspected traffic + metadata
    G->>E: Return from appliance
    E->>N: Post-inspection route
    N->>I: Translated outbound flow
    I-->>N: Response
    Note over N,P: Return routes must traverse inspection consistently
```

TGW アタッチメント、エンドポイント、NAT のサブネットルートテーブルは、それぞれ異なる目的を担います。すべてのサブネットのデフォルトルートを GWLBE に向けると、検査済みトラフィックが検査経路に再び戻ってループする可能性があります。AWS の TGW 検査と NAT の統合を併せて確認してください。[S29] [S30]

## 4. 集中型検査ルートのレビュー

これは、集中型 IPv4 送信トラフィックと VPC 間検査のパターンの一例です。実際の CIDR、AZ、エンドポイント/アタッチメント ID、プレフィックスの優先順位、既存ルートを確認してください。コンシューマーの接続性だけでは、すべての方向で検査されていることは確認できません。

| 場所 | 選択される宛先 | 次のホップ/目的の例 |
|---|---|---|
| スポークのワークロードサブネット | 他のスポーク CIDR/外部向けデフォルト | TGW |
| スポークに関連付けられた TGW テーブル | 検査対象のスポーク/外部トラフィック | 検査 VPC アタッチメント |
| 検査 VPC の TGW アタッチメントサブネット | 検査対象の宛先 | 選択された AZ の GWLBE |
| GWLBE サブネット | スポーク CIDR | TGW |
| GWLBE サブネット | 外部向け `0.0.0.0/0` | その AZ の NAT Gateway |
| NAT サブネット | 外部向け `0.0.0.0/0` | Internet Gateway |
| NAT サブネット | 戻り先のスポーク CIDR | 検査 GWLBE |
| 検査アタッチメントに関連付けられた TGW テーブル | スポーク CIDR | 正しいスポークアタッチメント。検査アタッチメントには戻さない |

リクエストは NAT の前に検査され、応答は逆変換の後に検査を通って TGW 経由で戻ります。NAT サブネットの戻りルートを省くと、一方向しか検査されなくなったり、ステートフルセッションが壊れたりする可能性があります。NAT を移動する場合は、タプルとルートを再確認してください。[S29] [S30]

中央の検査アタッチメントで TGW アプライアンスモードが有効になっていることを確認してください。このモードは、フローの両方向で一貫して検査アタッチメントの ENI/AZ を選択し、TGW のデフォルトである送信元 AZ 優先の動作を置き換えて、クロス AZ ルーティングを可能にします。ファイアウォールのセッションを複製するものではありません。GWLB のターゲット選択とは別に検証してください。[S29] [S25] [S32]

<a id="tgw-network-function-attachment"></a>

### 2026年12月の更新：Transit Gateway のネットワーク機能アタッチメントとコンテキスト共有

[2026年11月17日][S70]以降、Transit Gateway は、アプライアンス群の前段にある GWLB VPC エンドポイントサービスに直接アタッチできるようになりました。Transit Gateway は、選択した各 Availability Zone に GWLBE を 1 つずつ作成・管理するため、検査 VPC に上表の GWLBE サブネットとそのルートテーブルは不要になります。エンドポイントサービスは別のアカウントにあってもかまいません。記事には、中東 (バーレーン) と中東 (UAE) を除く、両サービスが稼働しているすべての商用リージョンに加え、GovCloud (US) リージョンが記載されています。[S70] [S71]

上表の NAT に関する 2 行は、検査 VPC 内で NAT Gateway の隣に GWLBE があることを前提としています。この更新で参照したページには、ネットワーク機能アタッチメントの送信トラフィック向けリファレンス設計が記載されていません。そのため、このレイアウトをそのまま当てはめず、NAT の配置と戻りルートを別途設計してください。

| レビュー項目 | Transit Gateway ガイドの記載 |
|---|---|
| アタッチメントの種類 | **Network function**。Network Firewall タイプは Network Firewall から作成され、Gateway Load Balancer タイプは Transit Gateway の所有者が Transit Gateway で作成します。[S71] [S72] |
| 前提条件 | 正常なターゲットを持つ GWLB とエンドポイントサービス。Transit Gateway の Encryption Support は**無効**である必要があります（有効化中、または有効/無効の切り替え中は作成リクエストが拒否されます）。呼び出し元には `ec2:DescribeVpcEndpointServices` が必要です。[S72] |
| アカウント間接続 | エンドポイントサービスの所有者が `aws ec2 modify-vpc-endpoint-service-permissions --permission-type transit-gateway-attachment` を実行します。このコマンドで受け付けられるのは、アカウントのルート ARN プリンシパルのみです。サービスで承認が必要な場合、所有者が承認するまでアタッチメントは `pendingAcceptance` のままです。[S72] |
| Availability Zone | アタッチメントごとに最大 16 個で、各 AZ は Transit Gateway とエンドポイントサービスの両方でサポートされている必要があります。`use1-az3` はサポートされません。AZ の追加または削除に伴い、管理対象の GWLBE が追加または削除されます。サポートされていない AZ を指定すると、変更はロールバックされます。[S72] |
| ルーティング | ルートテーブルの関連付けと**静的ルートのみ**。アタッチメントからのルート伝播はサポートされません。[S71] [S73] |
| 削除 | まずアタッチメントをターゲットとするルートを削除または置換してください。そうしないと、ルートは `blackhole` となり、一致するトラフィックは破棄されます。Network Firewall アタッチメントの場合は、アタッチメントを削除するのではなく、Network Firewall でファイアウォールを削除してください。[S72] |
| クォータ | 個別のクォータはありません。アタッチメントは Transit Gateway アタッチメント数に含まれます。[S72] |

```bash
# Read-only checks for an existing design (no changes).
# Network function attachments appear in the list; the resource-type filter
# documented for this API does not list a network function value.
aws ec2 describe-transit-gateway-attachments \
  --filters Name=transit-gateway-id,Values=<tgw-id>
aws ec2 search-transit-gateway-routes \
  --transit-gateway-route-table-id <tgw-rtb-id> \
  --filters Name=type,Values=static
```

ガイドに記載されている作成コマンドは `aws ec2 create-transit-gateway-network-function-attachment` で、`--service-name` と `--availability-zone-ids`（または `--availability-zones`）を指定します。このアタッチメントによって変わるのは GWLBE の配置場所であり、この章で確認する内容は変わりません。セクション 6～8 のスティッキネス、ヘルス、フェイルオープン動作、戻り経路については、引き続き個別の根拠が必要です。この更新で参照したガイドのページには、ネットワーク機能アタッチメントのアプライアンスモードやフローの対称性は記載されていません。そのため、上記のアプライアンスモードの動作がそのまま適用されると想定せず、テスト環境で検証してください。[S72] [S73]

**コンテキスト共有**。Transit Gateway は、ファイアウォールに送信するトラフィックにリソースコンテキスト（Transit Gateway アタッチメント、VPC、サブネット、セキュリティグループ）を追加できます。これにより、ポリシーで IP アドレスと並べて AWS リソース ID を利用できます。AWS Network Manager でコンテキストストアを作成し、Transit Gateway を関連付けます。記事では、AWS Network Firewall と Palo Alto Networks Software Firewalls が利用先として挙げられています。Network Manager ガイドに記載されている制限は次のとおりです。[S74] [S75]

- グローバルネットワークごとにコンテキストストアは 1 つ、Transit Gateway ごとにコンテキストストアは 1 つです。Transit Gateway は、事前にグローバルネットワークに登録しておく必要があります。
- コンテキストが共有されるのは、Network Firewall または Gateway Load Balancer タイプのネットワーク機能アタッチメントを経由するトラフィックのみです。
- コンテキストに含められるセキュリティグループは最大 5 つです。セキュリティグループが 5 つを超えるリソースには、セキュリティグループのコンテキストが**一切**付与されません。そのため、そのセキュリティグループを条件とするルールは、該当リソースのトラフィックに一致しなくなります。
- 同一リージョン内のピアリングでは、両方の Transit Gateway が同じコンテキストストアを使用する場合に限り、コンテキストが維持されます。リージョン間ピアリングでは共有されず、代わりにトラフィックにはピアリングアタッチメントのコンテキストが付与されます。

AWS Network Firewall 側では、[コンテキスト対応ルール][S76]は、任意のプロトコルでルールの送信元に VPC、サブネット、セキュリティグループ、Transit Gateway アタッチメント ID（コンテキスト ID）を指定できます。宛先に指定できるのは TCP ベースのルールのみです。これは、ファイアウォールが戻りトラフィックから宛先を認識するためです。これらのルールは、コンテキストストアを持つ Transit Gateway アタッチメント済みファイアウォールでのみ機能し、フローログとアラートログにはコンテキスト ID が記録されます。VPC またはサブネットを条件とするルールは、後から作成されるリソースにも適用されます。これがこの機能の利点であると同時に、広範な CIDR と同様に慎重なレビューが必要な理由でもあります。[S76] [S77]

関連する 2 つの Transit Gateway の変更もこの設計に影響します。TGW 1:1 NAT は、アプライアンスモードが有効な VPC アタッチメントでは有効化できません。そのため、このセクションでアプライアンスモードを推奨している中央検査アタッチメント上に NAT マッピングを配置することはできません。ポリシーベースルーティングでは、選択した 5 タプルだけを検査アタッチメントに送ることができます。どちらも[WAN とハイブリッド接続](../networking/expert/07-wan-hybrid-connectivity.md#tgw-2026-updates)で説明されています。[S78]

### インターネットからのインバウンドには別個の設計が必要

インバウンド挿入では、IGW のエッジ関連付けルート、保護対象サブネットのルート、GWLBE サブネットのルート、戻り経路をまとめて確認してください。ALB/IGW/GWLBE の順序を定めない図だけでは不十分です。AWS が示す IGW/VGW のゲートウェイルートテーブルの制約を確認してください。ALB のプロキシによるフロントエンド接続とバックエンド接続は、別々のフローとして追跡してください。[S28]

## 5. 集中型検査の対象外となる経路

| 経路 | 個別に検証する理由 | 補完的な制御の案 |
|---|---|---|
| 同一ノード上の Pod トラフィック | VPC/TGW に到達しない場合がある | CNI、NetworkPolicy、サービス認可 |
| VPC 内/他のサブネット | ローカルプレフィックスはデフォルトより具体的 | サポートされるローカルルート設計、または CNI/SG 制御 |
| ピアリング/他の TGW アタッチメント | 別のルートが使われる場合がある | 有効なルートと接続一覧 |
| PrivateLink/ゲートウェイエンドポイント | パブリック向けデフォルト送信とは異なる | IAM、エンドポイント/リソースポリシー、アプリケーション認可 |
| IPv6/NAT64/プロキシ | IPv4 の `0.0.0.0/0` だけでは対象にならない | サービス/アプライアンスのサポートと `::/0` の経路 |
| 管理/ヘルス | 検査対象のデータとは目的が異なる | アクセス元の制限と記録 |

特定の条件下では、VPC のローカルルートをアプライアンスに向け直すことができます。「不可能」も「自動的に一元化される」も正確ではありません。ルートの種類、サポートされるターゲット、CIDR の制約を確認してください。[S28]

EKS の Pod/ノードアドレス、CNI の SNAT、Security Groups for Pods のモードは、可視性と経路に影響します。Pod ポリシーと VPC の検査ルートは別々の設定です。[S33] [S34] [S44]

## 6. スティッキネスとアイドルタイムアウト

デフォルトのスティッキネスは**5 タプル**です。送信元/宛先アドレス、送信元/宛先ポート、プロトコルが含まれます。サポートされる代替方式は、アドレスペア/プロトコルの**3 タプル**、またはアドレスペアの**2 タプル**ですが、**これらのモードは TGW アプライアンスモードが有効な場合はサポートされません**。この集中型パターンでは 5 タプルのスティッキネスを使用します。タプルを減らすモードでは負荷が集中する可能性があります。デプロイ上の制約と容量を確認してください。[S25]

TCP のアイドルタイムアウトはデフォルトで 350 秒で、5 タプルのスティッキネスでは 60～6000 秒に変更できます。UDP のタイムアウトは 120 秒固定です。TCP のカスタマイズが 2/3 タプルモードでも機能すると想定しないでください。アプライアンス、NAT、アプリケーション、TGW、ターゲット ENI の `TcpEstablishedTimeout` をそれぞれ確認してください。ENI の追跡タイムアウトがこれより短い場合、GWLB が接続をアクティブと見なしている間にパケットが破棄されることがあります。[S24]

TCP のアイドル期限が切れると、新しい SYN によって新しいフローが開始されますが、古い接続のデータパケットは破棄されます。UDP では、期限切れ後のパケットによって新しいフローが形成される場合があります。タイムアウトを延ばすことと、アプライアンス間で状態を共有することは別のものです。キープアライブ、アイドル後の再開、長時間接続の gRPC/WebSocket、UDP をテストしてください。[S24]

## 7. ヘルス、フェイルオーバー、フェイルオープン

| 状態/設定 | AWS に記載された動作 | 運用上の確認事項 |
|---|---|---|
| 1 つのターゲットが異常 | 新しいフローには、利用可能な正常なターゲットが使われる | 既存フローに設定されている動作 |
| `target_failover.on_unhealthy=no_rebalance` | 既存フローの割り当ては維持される | 異常なターゲットでブラックホール化する可能性 |
| `target_failover.on_unhealthy=rebalance` | 既存フローは再分散される | 独立したアプライアンスでのセッション損失 |
| 登録解除 | 動作は `on_deregistration` に従う | ドレイン、スケールイン、アップグレード |
| すべてのターゲットが異常 | GWLB はフローごとに異常なターゲットをランダムに選択し、リセット/タイムアウトまでそのターゲットを使い続ける。AWS は、選択したターゲットが正常になるまでパケットが破棄されると説明している | 文書に記載された結果を確認する。転送が継続するという、ヘルスだけに関する障害仮説は PoC で検証する |
| 登録済みターゲットがない | 新しいフローに使用できるターゲットはない。パケットの破棄を確認する | ターゲットが空の状態からの復旧。既存のドレイン中フローと区別する |

`target_failover.on_unhealthy` と `target_failover.on_deregistration` は同じ値でなければなりません。デフォルトは `no_rebalance` です。ヘルスチェックでは TCP、HTTP、HTTPS がサポートされます。プロトコル、ポート、パスをアプライアンスに合わせてください。[S25] [S26]

現在のドキュメントには `send_tcp_reset.on_unhealthy.enabled` と `send_tcp_reset.on_deregistration.enabled` も記載されています。デフォルトは `false` で、TCP のみに適用されます。また、5 タプルのスティッキネス（`stickiness.enabled=false`）と `no_rebalance` が必要です。`rebalance` またはタプルを減らしたスティッキネスとは併用できません。RST 後の再接続、再試行、業務処理の重複をテストしてください。これはセッションを中断せずに移行する機能ではありません。登録解除時のドレイン時間を確認してください。[S25]

**すべてのターゲットが異常でも、GWLB がアプライアンスを直接バイパスすることはありません**。AWS が説明しているのは、フローごとにターゲットをランダムに選択し、選択されたターゲットが正常になるまでトラフィックが破棄される動作です。ゾーンごとの判断は独立して行われます。クロスゾーンが無効の場合は、各 AZ で選択対象となるターゲットを確認してください。クロスゾーンを有効にすると選択可能なターゲットが増えますが、既存/新規フローの動作も引き続き考慮する必要があります。[S26]

以前のデプロイブログでは、障害が発生したターゲットに既存フローを残す動作を「フェイルオープンモード」と表現しています。この用語は可用性を保証するものでも、直接バイパスする機能でもありません。アプライアンス内部のフェイルオープン設定とは区別してください。ヘルスだけに関する障害でトラフィックが転送され続けるかどうかは、実験で確認する事項であり、文書で示された復旧時の想定ではありません。[S32] [S25] [S26]

クロスゾーン負荷分散では別の AZ にある正常なターゲットを使える場合がありますが、状態を複製したり、ゾーン単位のエンドポイント障害を修復したりするものではありません。クロス AZ コスト、容量、セッションの中断を確認してください。GWLBE/AZ の喪失とターゲットの喪失は別々にテストしてください。GWLB は RST を送信しないとする過去のデプロイブログの記述より、現在のターゲットグループ属性を優先してください。[S24] [S25] [S27] [S32]

## 8. MTU、フラグメント、NACL、ヘルス経路

AWS が記載している最大パケットサイズは 8500 バイトで、GENEVE のオーバーヘッドは 68 バイトです。GWLB は、この経路に代わってフラグメンテーションや Path MTU Discovery を提供しません。ワークロードの MTU が大きくても、TGW、NAT、アプライアンス経由で同等にサポートされることは確認できません。[S24] [S32]

確認事項：

- エンドツーエンドの MTU、アプライアンスの GENEVE インターフェイスに必要な余裕、TCP MSS の処理。
- 大きなパケット、UDP データグラム、TLS/HTTP2、アップロード、フラグメント。
- SG、NACL、アプライアンスのポリシーにおける外側の UDP 6081 と内側のペイロードプロトコル。
- ヘルスポートへの到達性/応答と、実際の検査用カナリア。
- ステートレス NACL を通る、リクエスト/戻りのポートと実際の外側のタプル。
- 製品ごとに現在必要とされる IPv6、カプセル化、ICMP/ICMPv6 の要件。

ポートが開いていることやターゲットが正常であることだけでは、検査されているとは確認できません。[S26] [S32]

## 9. 承認された環境での読み取り専用確認

以下の AWS CLI の例は読み取り専用です。タスク固有の変数には、所有するリソースと明示的なリージョンを設定してください。これらのコマンドは、この調査中には実行していません。

```bash
aws elbv2 describe-load-balancer-attributes \
  --region "$INSPECTION_REGION" --load-balancer-arn "$INSPECTION_GWLB_ARN"

aws elbv2 describe-target-group-attributes \
  --region "$INSPECTION_REGION" --target-group-arn "$INSPECTION_TARGET_GROUP_ARN"

aws elbv2 describe-target-health \
  --region "$INSPECTION_REGION" --target-group-arn "$INSPECTION_TARGET_GROUP_ARN"

aws ec2 describe-vpc-endpoints \
  --region "$INSPECTION_REGION" --vpc-endpoint-ids "$INSPECTION_ENDPOINT_ID"

aws ec2 describe-route-tables \
  --region "$INSPECTION_REGION" --route-table-ids "$INSPECTION_ROUTE_TABLE_ID"

aws ec2 describe-transit-gateway-vpc-attachments \
  --region "$INSPECTION_REGION" \
  --transit-gateway-attachment-ids "$INSPECTION_TGW_ATTACHMENT_ID"
```

クロスゾーン属性、ターゲットのスティッキネス/フェイルオーバー、ヘルス、エンドポイントの状態/AZ、ルート/関連付け、アタッチメントの `ApplianceModeSupport` を比較してください。TGW ルートテーブルの関連付け、伝播、有効なルートを確認するには、追加のクエリが必要です。この 6 つのコマンドだけでは対称性を証明できません。

## 10. 障害実験と受け入れ基準

承認された隔離環境で、次の計画を実施してください。

| 実験 | 必要な観測事項 |
|---|---|
| 許可/拒否される無害なカナリア | リクエスト/応答の 5 タプル、ターゲット、ポリシー/プロファイル、アプリケーションの結果 |
| 単一ターゲットのヘルス障害 | `no_rebalance` と `rebalance` における既存/新規セッション |
| すべて異常な状態 | 異常ターゲットへの転送、検査/エラー。直接バイパスを想定しない |
| ターゲットなし | 新規フローの破棄と既存フローのドレインの違い、検知、復旧 |
| TCP RST 機能 | 5 タプル/no-rebalance の制約、再接続、再試行 |
| AZ/エンドポイント経路の喪失 | エンドポイント障害とターゲット障害の違い、フェイルオーバー、復旧 |
| スケールイン/ローリングアップグレード | ドレイン、中断、readiness、ポリシーの一貫性 |
| NAT/ルートの変更 | 変更前後の変換、戻り経路、ループ |
| MTU/アイドル/IPv6 | 大きなパケット、長時間接続のセッション、サポートされる経路 |
| 集中型検査の対象外となる経路 | 補完的な制御を用いたローカル、エンドポイント、ピアリング、Pod の経路 |

受け入れ判断には、**ビジネス SLO、観測された検査/ブロック動作、既存/新規セッションの動作、N-1 容量、文書化されたバイパス経路、ロールバック/復旧の責任者**を組み合わせてください。この更新ではインフラをデプロイしておらず、障害注入もパフォーマンス測定も行っていません。

## 続けて学ぶ

- [Palo Alto と Fortinet の NGFW](./15-ngfw-paloalto-fortinet.md)
- [WAF とオリジン保護](./14-waf-edge-api-security.md)
- [インシデントを起点とする多層防御](./13-defense-in-depth-incident-response.md)
- [章末クイズ](../quizzes/security/16-gwlb-geneve-inspection-quiz.md)

## 参考資料と調査の根拠

一次資料へのアクセス日は 2026年10月15日、S70～S78 へのアクセス日は 2026年12月15日です。変更を加える前に、選択した製品/ブランチに関する注意事項と制約を再確認してください。

- [S24: AWS: Gateway Load Balancer][S24]
- [S25: AWS GWLB: ターゲットグループの属性][S25]
- [S26: AWS GWLB: ヘルスチェック][S26]
- [S27: AWS PrivateLink: Gateway Load Balancer エンドポイント][S27]
- [S28: AWS VPC: ルートテーブルのオプション][S28]
- [S29: AWS: GWLB と TGW による集中型検査][S29]
- [S30: AWS: NAT Gateway のシナリオ][S30]
- [S31: RFC 8926: GENEVE][S31]
- [S32: AWS: GWLB のデプロイに関するベストプラクティス][S32]
- [S33: EKS: ネットワークセキュリティ][S33]
- [S34: Kubernetes: Network Policies][S34]
- [S39: AWS ELB API: CreateLoadBalancer のパラメーター][S39]
- [S40: AWS EC2 API: CreateVpcEndpoint のパラメーター][S40]
- [S42: AWS GWLB: ターゲットグループ][S42]
- [S44: EKS: 送信インターネットアクセスと SNAT][S44]
- [S70: AWS What's New: Transit Gateway と Gateway Load Balancer のネイティブ統合 (2026-11-17)][S70]
- [S71: AWS Transit Gateway: ネットワーク機能アタッチメント][S71]
- [S72: AWS Transit Gateway: Gateway Load Balancer タイプのネットワーク機能アタッチメントの管理][S72]
- [S73: AWS Transit Gateway: ネットワーク機能アタッチメント経由のトラフィックルーティング][S73]
- [S74: AWS What's New: Transit Gateway によるファイアウォールとのリソースコンテキスト共有 (2026-11-17)][S74]
- [S75: AWS Network Manager: セキュリティサービスとのコンテキスト共有][S75]
- [S76: AWS What's New: Transit Gateway アタッチメント済みファイアウォール向け Network Firewall コンテキスト対応ルール (2026-11-16)][S76]
- [S77: AWS Network Firewall: コンテキスト対応ルール][S77]
- [S78: AWS Transit Gateway: 1:1 NAT][S78]

[S24]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/gateway-load-balancers.html
[S25]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/edit-target-group-attributes.html
[S26]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/health-checks.html
[S27]: https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-load-balancer-endpoints.html
[S28]: https://docs.aws.amazon.com/vpc/latest/userguide/route-table-options.html
[S29]: https://aws.amazon.com/blogs/networking-and-content-delivery/centralized-inspection-architecture-with-aws-gateway-load-balancer-and-aws-transit-gateway/
[S30]: https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-scenarios.html
[S31]: https://www.rfc-editor.org/info/rfc8926/
[S32]: https://aws.amazon.com/blogs/networking-and-content-delivery/best-practices-for-deploying-gateway-load-balancer/
[S33]: https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html
[S34]: https://kubernetes.io/docs/concepts/services-networking/network-policies/
[S39]: https://docs.aws.amazon.com/elasticloadbalancing/latest/APIReference/API_CreateLoadBalancer.html
[S40]: https://docs.aws.amazon.com/AWSEC2/latest/APIReference/API_CreateVpcEndpoint.html
[S42]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/target-groups.html
[S44]: https://docs.aws.amazon.com/eks/latest/userguide/external-snat.html
[S70]: https://aws.amazon.com/about-aws/whats-new/2026/11/transit-gateway-gwlb-integration/
[S71]: https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nf-fw.html
[S72]: https://docs.aws.amazon.com/vpc/latest/tgw/manage-nf-attachment-gwlb.html
[S73]: https://docs.aws.amazon.com/vpc/latest/tgw/route-traffic-nf-attachment.html
[S74]: https://aws.amazon.com/about-aws/whats-new/2026/11/transit-gateway-firewall-context-sharing/
[S75]: https://docs.aws.amazon.com/network-manager/latest/tgwnm/context-stores.html
[S76]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-context-aware-rules/
[S77]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/context-aware-rules.html
[S78]: https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat.html
