# 07. WANとハイブリッド接続の設計

> **最終更新日**: 2026年12月15日
> **ラボの範囲**: 設計レビュー（机上確認）のみ。このワークブックでは、回線、VPN、Direct Connect接続、Transit Gatewayは作成しません。
> **検証状況**: AWS Direct Connect、Site-to-Site VPN、Transit Gatewayのユーザーガイド、および引用したRFCを確認しました。この章の執筆中に接続を**設定したり、測定したりはしていません**。2026年12月の更新については、Transit Gatewayのポリシーテーブル、1:1 NAT、ネットワーク機能アタッチメントのページ、およびSite-to-Site VPNのデータ保護ページを確認しました。AWS Interconnect、Cloud WAN、Multipath Resilience、Route 53の項目はWhat's Newの投稿のみを要約しているため、投稿に記載されていない制限や動作は検証していません。

このワークブックを終えると、オンプレミスのサイトとAWSリージョン間の**各方向の経路を予測**し、リンクが故障したときにどのルールが次の経路を選ぶか、切り替えにどれくらいかかるか、何が縮小するか（帯域幅、MTU）を、根拠を示して説明できるようになります。

最初に[ルーティングポリシーと収束時間の測定](02-routing-policy-convergence.md)を完了してください。この章ではLOCAL_PREF、AS_PATH、MED、コミュニティの意味を扱います。ここでは、AWSがそれらを**どこまで**考慮するかだけを取り上げます。[ネットワークの基礎 パート5：WANの種類](../../basics/06-network-fundamentals-part5.md#wan-types)で回線の種類を、[パート5：NAT、PAT、CGNAT](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat)でNAT/CGNATを確認してください。

**準備状況:** アカウントも回線も必要ありません。すべての課題は、この章の表と公式ドキュメントに照らして評価します。同じ設計を実際に構築すると、Direct Connectポート、VPN接続、Transit Gatewayアタッチメント、データ転送の料金が発生します。**その費用とリソースのクリーンアップは学習者自身の責任です**。既存の承認済みラボアカウント以外にリソースを作成しないでください。

## 1. 答える問いを念頭に置いて読む

試験範囲は、読む内容を決めるためだけに使います。数値と動作は、左端の列に記載した公式ドキュメントに基づいています。

| 読む資料 | 該当する試験範囲 | 自分の言葉で答える問い |
|---|---|---|
| [MEF 70.2](https://www.mplify.net/resources/mef-70-2-sd-wan-service-attributes-and-service-framework/)、[Cisco Catalyst SD-WAN高可用性ガイド](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/ha-scaling/ios-xe-17/high-availability-book-xe/m-high-availability-and-scaling.html) | ENCOR 350-401 アーキテクチャ: SD-WANのコントロールプレーン要素とデータプレーン要素 | オーバーレイのコントロールプレーンに到達できなくなったとき、データトンネルはどうなりますか？ |
| [Site-to-Site VPNトンネルのオプション](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNTunnels.html)、[ルーティングのオプション](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNRoutingTypes.html) | ANS-C01 ドメイン1 ネットワーク設計、ドメイン2 ネットワーク実装 | AWSは2本のトンネルのうち、どちらを使って送信しますか？その選択を変えるものは何ですか？ |
| [Direct ConnectのルーティングポリシーとBGPコミュニティ](https://docs.aws.amazon.com/directconnect/latest/UserGuide/routing-and-bgp.html) | ANS-C01 ドメイン1および2 | 2つのVIFから同じプレフィックスが広告されたとき、AWSはどの順序で比較しますか？ |
| [Transit Gatewayの仕組み](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html) | ANS-C01 ドメイン1および2 | 同じCIDRがDXとVPN経由で届いた場合、どちらが優先されますか？AS_PATHは影響しますか？ |
| [Direct Connectのクォータ](https://docs.aws.amazon.com/directconnect/latest/UserGuide/limits.html)、[VPNのクォータ](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-limits.html)、[TGWのクォータ](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html) | ANS-C01 ドメイン1 | 設計で最初に到達する制限はどれですか？帯域幅、ルート数、それともMTUですか？ |
| [RFC 5880（BFD）](https://www.rfc-editor.org/rfc/rfc5880.html)、[RFC 7296（IKEv2）](https://www.rfc-editor.org/rfc/rfc7296.html) | プロトコルの原則 | 障害検出時間を決める2つの値は何ですか？ |

読んだ後、サイト、回線、AWSコンポーネントを図に描き、**BGPセッション**と、**パケットが実際に通過するリンク**を異なる線種で表してください。[ワークブック02](02-routing-policy-convergence.md)で示したように、セッションがあるからといってデータがその上を流れるとは限りません。以下のDirect Connect gatewayがその典型例です。

## 2. アンダーレイとオーバーレイ

WAN設計を2つのレイヤーに分けて記録します。**アンダーレイ**はパケットを実際に運ぶ回線（MPLS、インターネットアクセス、Direct Connect）で、**オーバーレイ**はその上に構築されるトンネルとポリシー（IPsec VPN、SD-WAN）です。オーバーレイによって、アンダーレイの遅延、損失、共有する物理経路を変えることはできません。同じコンジット内の2回線に2つのトンネルを通しても、単一障害点は共有されたままです。

| モデル | コントロールプレーン（誰が経路を決めるか） | データプレーン（パケットが通るもの） | 設計で確認すること |
|---|---|---|---|
| MPLS L3VPN | プロバイダーのPEが顧客ルートをVRFに分けてBGPで交換する。CE–PE間ではスタティック、OSPF、BGPなどを使用 | プロバイダーのMPLSネットワーク。顧客にラベルは見えない | CE–PEプロトコル、プロバイダーのSLA、他のキャリアとの物理的分離 |
| インターネット + IPsec | 両方のエンドポイントが、トンネル内のスタティックルートまたはBGPを使って決定 | パブリックインターネット上のESP、ベストエフォート | トンネル数、NATトラバーサル、アルゴリズムに応じたMTU |
| SD-WAN | 中央コントローラーがポリシーとルートを配布 | WANエッジ間のIPsecトンネル。複数のアンダーレイを同時に使用 | コントローラーに到達できないときの動作、トンネルごとの経路測定、アプリケーションごとのポリシー |

**SD-WANをコントロールプレーンとデータプレーンの観点で読む:** MEF 70.2は、SD-WANサービスと、その下位にあるアンダーレイ接続サービスを別々に定義し、サイト間トンネル（TVC）とアプリケーションフローごとのポリシーを、それぞれ独立した属性として定義しています（用語については[パート5](../../basics/06-network-fundamentals-part5.md#wan-types)を参照）。Cisco Catalyst SD-WANでは、SD-WAN Controllerがコントロールプレーンをオーケストレーションし、OMPピアリングセッションを介して制御情報を交換します。Validatorはデバイスを認証し、Controllerとルーター間の制御接続をオーケストレーションします。データはルーター間のIPsec接続を通り、BFDがそれらの接続上で自動的に動作して障害を検出します。したがって、「SD-WANは障害をすばやく検出する」とは、**データトンネル上のBFD**について述べたものです。コントローラーの冗長化は別の設計項目です。

AWSでは、VPC内のSD-WANアプライアンスが、Connectアタッチメント経由でBGPを使ってTransit Gatewayとピアリングします。1つのConnectピア（GREトンネル）は最大5 Gbpsを運び、1つのアタッチメントには最大4つのピアを設定できます。この章の演習ではConnectを使いませんが、セクション8では帯域幅の比較に含めます。

## 3. IPsec Site-to-Site VPN

**定義:** AWS Site-to-Site VPN接続にはそれぞれ、パブリックIPアドレスが異なり、異なるAvailability Zoneで終端する**2本のトンネル**があります。冗長性のために両方を設定してください。片方のトンネルが利用できなくなると（たとえばメンテナンス中）、同じ接続のもう一方のトンネルにトラフィックが自動的に切り替わります。

**動作:**

- **IKEバージョン:** トンネルではIKEv1とIKEv2の両方を許可できます。AWSはIKEv2を強く推奨しており、デバイスがIKEv2に対応しない場合に限ってIKEv1を推奨しています。
- **方向ごとのトンネル利用:** オンプレミスからAWSへのトラフィックは両方のトンネルを使います。AWSからオンプレミスへのトラフィックは一方のトンネルを優先し、AWS側で障害が発生するともう一方に切り替わるため、カスタマーゲートウェイは**非対称ルーティングを許可する**必要があります。仮想プライベートゲートウェイ（VGW）では、ゲートウェイのすべてのVPN接続を通じて1本のトンネルが送信経路として選択され、ECMPはサポートされません。
- **スタティックとBGP:** デバイスがBGPに対応している場合は、動的ルーティングを選択してください。BGPの活性確認によって2本目のトンネルへのフェイルオーバーが容易になるため、AWSはBGP対応デバイスを推奨しています。BGPを選択した場合、スタティックルートも同時に指定することはできません。
- **ECMP:** Transit Gateway上のVPNでは、**動的ルーティングの場合に限り**、トンネルをECMPで集約できます。スタティックルーティングを使うVPNはECMPをサポートしません。
- **帯域幅:** 標準トンネルは最大1.25 Gbps（最大140,000 PPS）を運びます。大帯域幅トンネルは最大5 Gbpsを運びますが、Transit GatewayまたはCloud WANにアタッチされたVPNでのみ利用できます。また、両方のトンネルで同じ帯域幅設定を使う必要があり、Accelerated VPNとは併用できません。
- **活性確認:** Dead Peer Detectionのタイムアウトは30秒以上で、タイムアウト時のアクションは`Clear`（IKEセッションを終了し、トンネルを停止してルートを消去）、`None`、または`Restart`です。AWS Knowledge Centerでは、VPNのBGPホールドタイムのデフォルトを30秒としています。
- **NATの背後にあるカスタマーゲートウェイ:** NATの背後にあるゲートウェイではNATトラバーサル（NAT-T、RFC 3948）を使い、ESPをUDPでカプセル化します。セクション7のMTU表に示すように、NAT-Tを有効にすると同じアルゴリズムでもMTUが低下します。CGNATの背後にあるブランチは先にインバウンドセッションを受け付けられないため（[パート5](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat)を参照）、そのブランチからトンネルを開始する設計にしてください。

**実運用での注意:** 「トンネルが2本あるから冗長性は確保できている」と判断してはいけません。2本のトンネルによってAWS側のエンドポイントは冗長になりますが、同じカスタマーゲートウェイと1本のインターネット回線を共有しているなら、その2つが単一障害点です。顧客側の冗長性を確保するには、2台目のカスタマーゲートウェイと2つ目のVPN接続を追加してください。

### 2026年12月の更新: 耐量子鍵交換

[2026年11月19日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/site-to-site-vpn-post-quantum/)によると、Site-to-Site VPNトンネルで耐量子鍵交換方式を利用できるようになりました。`CreateVpnConnection` APIおよび`ModifyVpnTunnelOptions` APIを通じて、トンネルオプションで設定します。追加料金はなく、Site-to-Site VPNを提供しているすべての商用リージョンとAWS GovCloud（米国）リージョンで利用できます。

[VPNのデータ保護ページ](https://docs.aws.amazon.com/vpn/latest/s2svpn/data-protection.html)では、仕組みを次のように説明しています。

- **IKEv2トンネルのみ**が対象です。最初のDiffie-Hellman交換後、RFC 9370で定義されている追加の鍵交換ラウンドを最大7回追加できます。
- ML-KEM（NIST FIPS 203）を使用するラウンドでは、トンネル鍵はDiffie-Hellman交換とML-KEM交換の**両方**から導出されます（ハイブリッド鍵交換）。
- 有効にするには、フェーズ1とフェーズ2に追加の鍵交換ラウンドを追加し、方式35（ML-KEM-512）、36（ML-KEM-768）、または37（ML-KEM-1024）を許可します。これらのオプションを設定するまでは、既存のトンネルに変更はありません。

**設計への影響:** カスタマーゲートウェイはRFC 9370と選択した方式に対応している必要があります。ラウンドを`required`に設定し、デバイスがそれに対応していない場合、**トンネルは確立されません**。セクション6のフェイルオーバー設計では、これはバックアップ経路が気づかれないまま失われることを意味します。トンネルまたは接続を一度に1つずつ変更し、その後、両方のトンネルの`TunnelState`を確認してください。また、この機能はIKEv1トンネルには適用されないため、IKEv1トンネルの設定は現在のままにしてください。

## 4. Direct Connect

**定義:** Direct Connectは、標準のイーサネット光ファイバーケーブルを使って、ネットワークをDirect ConnectロケーションにあるAWSルーターに接続します。接続先のVPCやパブリックAWSサービスに到達するために、**仮想インターフェイス**（VIF）を作成します。これにより、経路上のインターネットサービスプロバイダーを迂回できます。デバイスは802.1Q VLAN、BGP、BGP MD5認証に対応している必要があります。

**接続の種類:**

| 種類 | 速度 | VIF | 備考 |
|---|---|---|---|
| 専用 | 1、10、100、400 Gbps | パブリック/プライベートVIFを最大50個、さらにトランジットVIFを最大4個、合計51個（上限を引き上げることはできない） | シングルモードファイバー。ポート速度ごとにトランシーバーの規格が固定 |
| ホスト型 | パートナーが提供する50 Mbps～25 Gbps | 1個（上限を引き上げることはできない） | 1 Gbps以上を提供するのは条件を満たすパートナーのみ。25 Gbpsは100 Gbpsポートがある場合のみ。AWSがトラフィックを制限し、超過分を破棄 |

**VIFの種類:**

- **プライベートVIF:** プライベートIPを使ってVPCに到達します。VGWに直接接続すると、同じリージョン内の1つのVPCに到達できます。Direct Connect gatewayに接続すると、アカウントやリージョンをまたいでVGWに到達できます。
- **パブリックVIF:** パブリックIPを使ってパブリックAWSサービスに到達します。広告するパブリックプレフィックスは自分が所有するものでなければなりません。また、AWSはインバウンドトラフィックの送信元が広告済みプレフィックスのいずれかであることを確認します。
- **トランジットVIF:** 任意の速度の専用接続またはホスト型接続上で、Direct Connect gatewayに関連付けられたTransit Gatewayに到達します。

**Direct Connect gateway:** VGW、Transit Gateway、またはCloud WANコアネットワークに関連付けるグローバルリソースです。AWSはこれを、データトラフィック経路の外部で動作する**分散型のBGPルートリフレクター群**と説明しているため、単一障害点にはなりません。ワークブック02のルートリフレクターと同様に、ルートを反映するものであり、パケットは運びません。1つのgatewayは、最大20個のVGW、6個のTransit Gateway、30個のプライベートまたはトランジットVIFをサポートします。

**ルートの上限:** これらの上限を超えると直接障害につながるため、設計表に記載してください。

- プライベートVIFまたはトランジットVIF経由のオンプレミスからAWSへの通信では、1つのBGPセッションでIPv4とIPv6のルートをそれぞれデフォルト100個受け入れます。プレフィックス制御によって、それぞれ最大1,000個に引き上げられます。**割り当てを超えて広告すると、BGPセッションはアイドル状態になり、DOWNとして報告されます。**
- パブリックVIFのBGPセッションでは1,000ルートを受け入れます。
- トランジットVIF経由のAWSからオンプレミスへの通信では、Transit GatewayごとにIPv4とIPv6を合わせて最大200個のプレフィックスを広告します。

**許可プレフィックス:** Transit Gatewayとの関連付けでは、Direct Connect gatewayは入力した許可プレフィックスを**そのまま**広告します。VPC CIDRが`10.20.0.0/16`で許可プレフィックスが`10.0.0.0/8`の場合、オンプレミスに届くのは`10.0.0.0/8`だけです。一方、VGWとの関連付けでは、許可プレフィックスは同じか、より小さいCIDRを通すフィルターとして機能します。セクション6の落とし穴はここから始まります。

<a id="dx-lag"></a>

**LAG:** リンクアグリゲーショングループは、LACPを使い、同じDirect Connectエンドポイントにある複数の接続を1つの論理接続にまとめます。ルールは次のとおりです。

- すべての接続が専用で、同じ帯域幅でなければなりません。
- LAGには、100 Gbps未満の接続を最大4つ、または100 Gbpsもしくは400 Gbpsの接続を最大2つ含められます。
- すべての接続が同じDirect Connectエンドポイントで終端しなければなりません。マルチシャーシLAG（MLAG）はサポートされません。
- すべての接続はアクティブ/アクティブで動作します。LAGには最小リンク数属性（デフォルトは0）があり、設定すると、稼働中の接続数がその数を下回ったときにLAG全体が停止します。これにより、残った接続への過負荷を防ぎます。

LAGは**容量を増やします**が、同じロケーションにある同じデバイスで終端するため、ロケーション障害には耐えられません。パート5で述べたように、1つのフローが1つのメンバーリンクの上限を超えることはできません。ロケーション冗長性の設計にはResiliency Toolkitのモデルを使ってください。**最大レジリエンシー**は99.99%のSLA、**高レジリエンシー**は99.9%のSLAを目標としますが、どちらもDirect Connect SLAのすべての要件を満たす場合に限ります。**開発およびテスト**では、1つのロケーション内の別々のデバイスに接続を分散します。

**MACsec:** 選択されたロケーションにおける、10、100、400 Gbpsの**専用**接続でサポートされます。1 Gbpsの専用接続や、ホスト型接続ではサポートされません。ホップごとのL2暗号化であるため、デバイスはAWSデバイスと直接L2隣接している必要があり、ラストマイルの各区間もL2を透過的に通す必要があります。サポートされる鍵は256ビットのみで、100/400 Gbps接続では拡張パケット番号（XPN）が必要です。LAGでは、常にすべてのリンクで同じMACsec鍵を使用します。

### 2026年12月の更新: AWS Interconnect、ラストマイル、マルチクラウド

**Interconnect - last mile**は、データセンター、ブランチ、またはコロケーション施設からAWSへのマネージドプライベート接続です。AWSコンソールまたはパートナーポータルから注文でき、クロスコネクトの注文やルーターの設定は不要です。[2026年12月4日のMegaport一般提供開始の発表](https://aws.amazon.com/about-aws/whats-new/2026/12/interconnect-last-mile-ga-megaport/)および[2026年11月30日のAT&T一般提供開始の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/interconnect-last-mile-ga-att/)によると、次のとおりです。

- すべての接続はデフォルトで、**物理的に分離された2つのロケーションにある4本の冗長リンク**を通してプロビジョニングされ、**Direct Connectポートまで**を対象とする99.99%の可用性SLAと、ダウンタイムのないメンテナンスが提供されます。
- AWSとパートナーのエッジデバイス間のトラフィックは、デフォルトでMACsecにより暗号化されます。
- コンソールからオンデマンドで、帯域幅を1 Gbpsから100 Gbpsまで拡張できます。
- プレビューの投稿（[Megaport、2026年10月22日](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-announces-AWS-interconnect-last-mile-megaport-preview/)、[Equinix、2026年11月4日](https://aws.amazon.com/about-aws/whats-new/2026/11/interconnect-last-mile-preview-equinix/)）では、リージョン、帯域幅、**Direct Connect gateway**を選択します。AWSとパートナーが事前に容量をプロビジョニングし、BGPピアリング、VLAN、ASNを代わりに設定します。

| パートナー | 最新の投稿時点でのステータス | AWSが挙げているメトロエリア |
|---|---|---|
| Lumen | 一般提供中 | ニューヨーク、その後バージニア州北部（[2026年11月5日](https://aws.amazon.com/about-aws/whats-new/2026/11/interconnect-last-mile-northern-virginia/)） |
| AT&T | 一般提供中（2026年11月30日） | バージニア州北部。サンノゼは2026年12月末に提供予定と発表 |
| Megaport | 一般提供中（2026年12月4日） | サンノゼ、バージニア州北部 |
| Equinix | プレビュー: 1 Gbps接続を無料提供 | サンノゼ（米国西部（北カリフォルニア）へ）とバージニア州北部（米国東部（北バージニア）へ） |

記載されたメトロエリアはすべて米国内にあり、**アジアパシフィックのメトロエリアは挙げられていません**。到達可能なリージョンは別の問題です。Lumenによると、バージニア州北部の接続は、中国のリージョンを除くすべてのパブリックAWSリージョンとLocal Zoneに到達します。Equinixのプレビューは米国西部（北カリフォルニア）と米国東部（北バージニア）に限られます。他の投稿ではメトロエリアは挙げられていますが、接続で到達できるリージョンは明記されていません。接続はDirect Connect gatewayで終端するため、この章の許可プレフィックスとTransit Gatewayのルールを引き続き適用してください。これらの接続でセクション6のBFDやBGPコミュニティがどのように利用できるかは投稿に記載されておらず、ここでは未検証です。

**Interconnect - multicloud**は、AWSから他のクラウドプロバイダーへのプライベート接続をプロビジョニングします。[2026年11月17日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-announces-AWS-interconnect-multicloud-azure-ga/)によると、Google CloudおよびOracle Cloud Infrastructureに加えて、Microsoft Azureとの接続が一般提供になりました。Azureとの接続は、米国東部（北バージニア）、アジアパシフィック（シドニー）、欧州（フランクフルト）でのみ利用できます。**アジアパシフィック（ソウル）は記載されていません。**

## 5. Transit Gateway

**定義:** Transit Gatewayは、VPC間およびVPCとオンプレミスネットワーク間のトラフィックを扱うリージョン単位の仮想ルーターです。アタッチメントはパケットの送信元にも宛先にもなります。VPC、VPN接続、VPN Concentrator、Direct Connect gateway、Connectアタッチメント、ピアリング接続、ネットワーク機能アタッチメント（AWS Network FirewallまたはGateway Load Balancerエンドポイントサービス。このセクション末尾の更新を参照）をアタッチできます。

**ルートテーブルのルール:**

- アタッチメントは、1つのルートテーブル（または、代わりに1つのポリシーテーブル。以下の更新を参照）に**関連付けられ**、複数のテーブルに**伝播できます**。伝播されたルートはフィルタリングできません。
- 動的ルーティングを使うVPNは、関連付けられたルートテーブルのルートをBGP経由でカスタマーゲートウェイに広告します。Direct Connect gatewayアタッチメントは許可プレフィックスを広告します。
- 同じ宛先では、スタティックルートが伝播ルートより優先され、伝播ルートはテーブルに表示されません。
- Transit Gatewayには優先ルートのみが表示されます。同じルートがDXとVPN経由で届くと、テーブルにはDXルートが表示されます。VPNルートはDXルートが広告されなくなった後にのみ表示されます。
- ピアリングアタッチメントはスタティックルートのみをサポートします。

**ルート評価の順序:** まず最長一致のルートが優先されます。異なるアタッチメント種別から同じCIDRが届いた場合の優先順位は次のとおりです。

1. スタティックルート（例: Site-to-Site VPNのスタティックルート）
2. システムルート（1:1 NAT用）
3. プレフィックスリスト参照ルート
4. VPCから伝播されたルート
5. Direct Connect gatewayから伝播されたルート
6. Transit Gateway Connectから伝播されたルート
7. プライベートDirect Connect経由のSite-to-Site VPNから伝播されたルート
8. Site-to-Site VPNから伝播されたルート
9. Site-to-Site VPN Concentratorから伝播されたルート
10. Client VPNから伝播されたルート
11. Transit Gatewayピアリング（Cloud WAN）から伝播されたルート

BGP属性を比較するのは、**同じアタッチメント種別**から同じCIDRが届いた場合に限られます。順序は、AS_PATHが短い方、次にMEDが低い方、そしてサポートされる場合はeBGPがiBGPより優先です。MEDなしで広告されたルートには、Direct Connectアタッチメントではデフォルトの0、VPNおよびConnectアタッチメントでは100が設定されます。異なるアタッチメント種別間（例: VPNとVPC）ではECMPはサポートされません。代わりに、上記の評価順序に従ってどちらかのルートが選ばれます。

**MTUと帯域幅:** VPC、Direct Connect、Connect、ピアリングの各アタッチメント間のトラフィックのMTUは8500バイトです。VPN経由のトラフィックは1500です。Transit GatewayはすべてのパケットにMSSクランプを適用します。Path MTU Discoveryは、VPCおよびConnectアタッチメントから入るトラフィックのみでサポートされ、VPN、Direct Connect、ピアリングアタッチメントではサポートされません。VPCアタッチメントおよびDirect Connect gatewayの帯域幅は、Availability Zoneごと、方向ごとに最大100 Gbpsです。

<a id="tgw-2026-updates"></a>

### 2026年12月の更新: ポリシーテーブル、1:1 NAT、ネットワーク機能アタッチメント

**ポリシーベースルーティング（PBR）。** [2026年7月30日の発表](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-transit-gateway-policy-based-routing/)によると、PBRはTransit Gatewayを利用できるすべての商用リージョンで一般提供となりました。また、[2026年12月14日の発表](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-transit-gateway-policy-based-routing/)により、AWS GovCloud（米国東部）とAWS GovCloud（米国西部）にも拡張されました。標準のTransit Gateway料金以外に追加料金はありません。[ポリシーテーブルの概念](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-policy-tables-concepts.html)および[制限事項](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-policy-tables-limitations.html)のページによると、次のとおりです。

- アタッチメントはポリシーテーブル**または**ルートテーブルのどちらか一方に関連付けられ、両方に関連付けることはできません。
- ポリシールールは、送信元CIDR、宛先CIDR、プロトコル、送信元ポート、宛先ポートを任意に組み合わせて照合し（フィールドを省略すると、すべての値に一致します。ポート範囲はTCP `6`とUDP `17`にのみ適用されます）、**転送先のルートテーブル**を指定します。顧客ルール（番号は1～50,000）は番号の昇順で評価され、**最初に一致したルールが適用されます**。ピアリングアタッチメント上のCloud WANセグメント分離など、`*`のルール番号で示されるシステム管理エントリーは、顧客ルールより先に評価されます。
- **どのルールにも一致しない場合、パケットは破棄されます**（暗黙の拒否）。一致しないトラフィックもルートテーブルに到達させる場合は、大きな番号のキャッチオールルールを追加してください。

PBRは上記の評価順序に取って代わるものではなく、**どのルートテーブルを使って評価するか**を選びます。選択されたテーブルでは、引き続き最長プレフィックスとアタッチメント種別の順序に従って転送されます。

**セクション6のフェイルオーバー設計における落とし穴:** **Site-to-Site VPNまたはConnect**アタッチメントをポリシーテーブルに関連付けると、そのピアへの**BGPルート広告はすべて停止します**。Direct Connect gatewayアタッチメントでは、許可プレフィックスの広告が継続します。バックアップVPNはルートテーブルに関連付けたままにしてください。[AWS Networkingブログ](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-policy-based-routing-for-aws-transit-gateway/)のリファレンスアーキテクチャもそうしています。同じ記事では、運用上のルールも2つ追加されています。ステートフルファイアウォールを経由して応答が戻るよう、すべての順方向ルールに対して逆方向のルールを作成すること、そして、プロトコルやポートのルールはフラグメント化されたパケットに適用されないことがある点に注意することです。

**1:1 NAT。** [2026年10月23日の発表](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-transit-gateway-cloud-wan-1-1-nat/)によると、Transit GatewayとCloud WANは、稼働しているすべての商用リージョンで、リージョン単位のプライベートNAT gateway統合を通じてアタッチメント上のアドレスを変換します。料金はAmazon VPCの料金ページに記載されています。[1:1 NATのページ](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat.html)では、次のように定義されています。

- ルールは、**1つのアタッチメント**上にある元のCIDRを、**同じプレフィックス長**を持つ1つのNAT CIDRに対応付けます。ホスト部は保持され（`10.0.0.5`は`100.64.1.5`になります）、ポートは変更されません。
- 変換は**ステートレス**で、両方向に動作するため、どちら側からでも接続を開始できます。**IPv4のみ**が対象で、IPv6は変換されずに通過します。
- VPC、Direct Connect gateway、Site-to-Site VPN、Connect、ピアリング、VPN Concentratorの各アタッチメントでサポートされます。Cloud WANピアリング、ルートテーブル、ネットワーク機能、Client VPNの各アタッチメントではサポートされません。**アプライアンスモード**を有効にしたVPCアタッチメントではNATを有効にできません。また、Connectアタッチメントとそのトランスポートアタッチメントの両方でNATを有効にすることもできません。
- 2つのCIDRが同一の場合は、**両方**を変換してください。一方だけを変換すると、変換されていないVPCが応答を自分のCIDR宛てとしてローカルに配信するため、失敗します。

評価順序のステップ2にある「システムルート（1:1 NAT用）」は、これらのNATルートです。[ルーティング動作のページ](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat-routing.html)によると、`NatSystemRouteSupport`を`enable`（デフォルト）に設定したDirect Connect gatewayまたはBGP VPNアタッチメントでは、ネットワークが元のCIDRと重複するルートを広告している間に限り、NAT CIDR用のシステムルートが有効な状態を保ちます。そうでない場合、そのルートは**ブラックホール**になります。ルールはアタッチメントごとに設定するため、DX gatewayアタッチメント上の変換は、バックアップVPNに流れるトラフィックには引き継がれません。両方の経路で対応するルールを設定しないと、フェイルオーバー経路で異なるアドレスが使われます。AWSはNATルールの変更時に短時間のトラフィック損失が発生することも示しているため、メンテナンス時間帯に変更をスケジュールしてください。

**Gateway Load Balancer型のネットワーク機能アタッチメント。** [2026年11月17日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/transit-gateway-gwlb-integration/)によると、Transit GatewayをGateway Load Balancerエンドポイントサービス（別のアカウントにあるサービスも含む）に直接アタッチできるようになりました。Transit Gatewayは、選択したAvailability ZoneごとにGWLBエンドポイントを1つ作成して管理します（[アタッチメントガイド](https://docs.aws.amazon.com/vpc/latest/tgw/manage-nf-attachment-gwlb.html)によると最大16個）。そのため、検査用VPCに専用のエンドポイントサブネットやルートテーブルは不要です。[ネットワーク機能アタッチメント](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nf-fw.html)では、ルートテーブルへの関連付けと**スタティックルートのみ**がサポートされ、ルートの伝播はありません。[関連する発表](https://aws.amazon.com/about-aws/whats-new/2026/11/transit-gateway-firewall-context-sharing/)では、コンテキスト共有も追加されています。Transit Gatewayは、ファイアウォールに送信するトラフィックに送信元アタッチメント、VPC、サブネット、セキュリティグループの情報を埋め込みます。どちらも、中東（バーレーン）と中東（UAE）を除く、サービスが稼働するすべての商用リージョンと、GovCloud（米国）リージョンで利用できます。検査経路の設計と制限については[GWLBとGENEVEによる検査](../../security/16-gwlb-geneve-inspection.md#tgw-network-function-attachment)を参照してください。この章では、ルートテーブル上の別のアタッチメント種別として記録するだけです。

### 2026年12月の更新: Cloud WANとリージョン間のレジリエンス

- **Direct Connectアタッチメント上のBGPコミュニティ**（[2026年11月12日](https://aws.amazon.com/about-aws/whats-new/2026/11/cloud-wan-bgp-community-directconnect/)）: これまでCloud WANのルーティングポリシーがBGPコミュニティを評価するのは、Site-to-Site VPNおよびConnectアタッチメントのみでした。現在はDirect Connectアタッチメント上のBGPコミュニティも評価するため、オンプレミスでルートにタグを付け、Cloud WAN内部でフィルタリングまたは優先順位付け（例: 本番とディザスタリカバリ）を行い、Direct Connect経由でコミュニティを再伝播できます。これはCloud WANのポリシー照合であり、セクション6で説明する、Direct Connect自体が優先度の判断に使う`7224:7xxx`ローカルプリファレンスコミュニティとは別のものです。
- **Flow Logs**（[2026年11月11日](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-cloud-wan-flow-logs/)）: VPC Flow Logsは、コアネットワーク全体、1つのコアネットワークエッジ、または個々のアタッチメントで有効にできます。レコードにはアドレス、ポート、プロトコル、トラフィック量、パケット損失カウンターに加えて、Cloud WANのメタデータ（セグメント、リージョン、サービス挿入ホップ、アタッチメント）が含まれ、CloudWatch Logs、S3、またはData Firehoseに配信されます。Cloud WAN自体の追加料金はありません。宛先の料金は適用されます。
- **ポリシーのドライラン**（[2026年12月2日](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-cloud-wan-policy-dry-run/)）: コアネットワークポリシーの新しいバージョンによって生成されるルートと、有効なルートを、すべてのセグメント、ネットワーク機能グループ、エッジロケーションで比較します。ルートを追加、削除、変更、未変更として分類し、重複するルートにもフラグを付けます。読み取り専用で、デプロイをブロックしないため、承認ゲートとして扱わず、出力を変更レビューに添付してください。
- **Multipath Resilience**（[2026年11月17日](https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-tgw-cloudwan-99999-sla/)）: リージョン間VPCピアリング、リージョン間Transit Gatewayピアリングアタッチメント、リージョン間Cloud WANトラフィックでは、ネットワークが各パケットのコピーを物理的に分離された経路で送信し、最初に到着したコピーを配信します。これには99.999%の可用性SLAが適用されます。米国東部（北バージニア）、米国東部（オハイオ）、米国西部（北カリフォルニア）、米国西部（オレゴン）、欧州（アイルランド）で一般提供されています。**アジアパシフィック（ソウル）は記載されていません**。投稿で対象とされているのはこれらのAWSバックボーン経路で、Direct ConnectやVPNの区間には言及されていません。そのため、セクション4のハイブリッドSLAは別の行として扱ってください。

<a id="failover-design"></a>

## 6. フェイルオーバー設計: DXをプライマリ、VPNをバックアップにする

このセクションは**方向ごとに**読んでください。オンプレミスからAWSへの経路は**自分のルーターのポリシー**が選びます。AWSからオンプレミスへの経路は**AWSの評価順序**が選びます。片側だけを変更すると経路が非対称になり、ステートフルファイアウォールが応答を破棄する可能性があります。

![ハイブリッドフェイルオーバーのアニメーション。① オンプレミスルーター（AS 65010、10.10.0.0/16）は、DX経由とVPN経由でVPC 10.20.0.0/16への2つのBGP経路を学習し、LOCAL_PREF 200のDX経路を選択して、10.20.1.10宛てのパケットをDX接続の802.1Q VLAN 101（トランジットVIF）経由で送信する。② DXロケーションを通過したパケットは、宛先を変更せずにTransit Gatewayに到達し、TGWルートテーブルによってVPCアタッチメントに転送される。DX gatewayはBGPルートを反映するだけで、データ経路には含まれない。③ DXリンクが切断される。BFDが300 ms間隔の応答を3回受信できないとBGPセッションがダウンし、両側でDXルートが取り下げられる。その後、オンプレミスの最適経路がLOCAL_PREF 100のVPNトンネルに切り替わる。④ 次のパケットはVPN経路を通る。IPsecがESPと外側IPヘッダー（送信元203.0.113.10、宛先198.51.100.10）を追加し、パケットはインターネットを横断する。⑤ Transit GatewayのVPNアタッチメントでESPが取り除かれ、元の10.20.1.10宛てのパケットがVPCに転送される。DXルートがなくなったため、戻りのトラフィックもVPNから伝播されたルートを使う。](../../.gitbook/assets/en-networking-expert-07-wan-hybrid-connectivity-anim-0.svg)

### AWSからオンプレミスへ: AWSが選ぶ経路

**Transit Gateway上では**、セクション5の評価順序がそのまま適用されます。

1. **まず最長プレフィックスが優先されます。** オンプレミスが`10.10.1.0/24`をVPN経由で、`10.10.0.0/16`をDX経由で広告した場合、`10.10.1.0/24`宛てのトラフィックはVPN経由になります。DXをプライマリにするには、両方の経路で**同じプレフィックス**を広告してください。
2. **同じCIDRでは、AS_PATHよりアタッチメント種別が優先されます。** DX gatewayから伝播されたルートは、VPNから伝播されたルートより常に優先されます。そのため、VPN広告のAS_PATHをプリペンドしても、DXとVPNの選択には影響しません。反対に、VPN上の**スタティックルート**はDXから伝播されたルートより優先され、気づかないままVPNがプライマリになります。バックアップVPNにはBGPを使ってください。
3. **BGP属性が比較されるのは同じ種別内のみです**。例として、複数のDX VIF間、または複数のVPN接続間が挙げられます。

**VGW上では**、順序が異なります。同じプレフィックスの場合、Direct ConnectのBGPルートがVPNのスタティックルートより優先され、VPNのスタティックルートはVPNのBGPルートより優先されます。VPN BGPルート間では、AS_PATHが短い方が優先され、最初のASが同じ場合はMEDが低い方が優先されます。この2つの順序を混同しないでください。

**複数のDX VIF間では**、AWSはプライベートVIFとトランジットVIFのルートを次の順序で比較します。

| 順序 | 条件 | 設計での使い方 |
|---|---|---|
| 1 | 最長プレフィックス | より具体的なルートを使ってアクティブ/パッシブを表現する |
| 2 | ローカルプリファレンスコミュニティ | `7224:7300`（高）、`7224:7200`（中）、`7224:7100`（低）。標準コミュニティであり、AS_PATHより先に評価されます。ルートターゲットなどの拡張コミュニティは優先度の判定に使われず、削除される場合があります |
| 3 | AS_PATHの長さ | プレフィックスとローカルプリファレンスが同じ場合にプリペンドする |
| 4 | MED | 最も優先度が低く、AWSはこれに依存しないことを推奨 |
| 同順位 | ECMP | AS_PATHの長さと属性が同じ場合、複数のVIFで負荷を分散 |

コミュニティを使わない場合、AWSリージョンは**そのリージョンに関連付けられた**Direct Connectロケーションを優先します。アクティブ/アクティブでは、すべてのVIFに同じコミュニティ（例: `7224:7200`）を適用します。アクティブ/パッシブでは、プライマリVIFに`7224:7300`、バックアップVIFに`7224:7100`を適用します。これらのコミュニティは、オンプレミスに**戻る**トラフィックの優先度を設定します。

**ループ防止:** AS_PATHにDirect Connect ASN `7224`が2回以上含まれるルートは、AWSによってループと見なされ、インストールされません。これは、1つのVIF経由でAWSから学習したルートを、別のVIF経由で再広告した場合に発生します。AWSから学習したルートは、AWSに広告するルートから除外してください。

### オンプレミスからAWSへ: ルーターが選ぶ経路

AWSは同じVPCルートを、DX経由（許可プレフィックス）とVPN経由（TGWルートテーブル内のルート）の両方で広告します。自分のルーターは、ワークブック02のBGP選択ルールでそれらを比較します。そのため、DX経由で学習したルートのLOCAL_PREFを高くすれば、DXがプライマリになります。アニメーションのLOCAL_PREF 200/100は、そのポリシーを表しています。

**許可プレフィックスの落とし穴:** 許可プレフィックスを`10.0.0.0/8`に集約し、VPNがTGWルートテーブルから`10.20.0.0/16`を広告している場合、ルーターは**より長いVPNプレフィックス**を選びます。LOCAL_PREFは同じプレフィックスの経路を比較する場合にのみ使われるため、この問題は解決できません。許可プレフィックスの長さをVPN側に合わせるか、ルーター上でVPNから学習したルートを同じ方法で集約してください。

### 検出時間の予算

| 方式 | 値 | 情報源の性質 |
|---|---|---|
| DX上のBFD | 非同期BFDはAWS側で自動的に有効になりますが、ルーターで設定した場合にのみ有効になります。最小間隔は300 ms、乗数は3 | Direct Connect FAQおよびユーザーガイド |
| BFDなしのDX BGP | キープアライブを受信できない状態が90秒続くとセッションが切断される | AWS Knowledge Center |
| VPN BGP | デフォルトのホールドタイムは30秒 | AWS Knowledge Center |
| VPN DPD | 30秒以上。タイムアウト時のアクションは`Clear`、`None`、`Restart` | VPNユーザーガイド |

BFDが障害を検出すると、ホールドタイムの満了を待たずにBGPネイバー関係がすばやく解消されます。RFC 5880によると、BFDの検出時間は相手側の乗数とネゴシエートされた間隔を掛け合わせた値です。そのため、300 ms × 3は約0.9秒です。ただし、**検出時間は復旧時間ではありません**。復旧には、ルートの取り下げと伝播、両方のルーターでのFIBプログラミング、逆方向の切り替えが加わりますが、AWSはこれらの固定値を公表していません。設計書には検出値を根拠とともに記載し、それ以外は**測定するまでは仮定**と明記してください。測定点にはワークブック02の項目（アクション時間、最初の変化、FIBの変化、継続的な復旧）を使います。

### 2026年12月の更新: メンテナンスを知らせるBGPコミュニティ

[2026年12月9日の発表](https://aws.amazon.com/about-aws/whats-new/2026/12/direct-connect-maintenance-bgp/)によると、Direct Connectは、メンテナンス中のエンドポイントからのルートに2つのBGPコミュニティ`7224:2200`と、RFC 8326で定義されたGRACEFUL_SHUTDOWNのウェルノウンコミュニティ（`65535:0`）を付加するようになりました。これは、ルートが取り下げられる前にトラフィックをフェイルオーバーするよう明示的に通知するものです。メンテナンス前のAS_PATHプリペンドは引き続き行われますが、特に顧客側でさまざまな長さのAS_PATHプリペンドを使っている場合には、プリペンドだけではトラフィックを切り替えるのに十分でないことがありました。これらのコミュニティに一致するルーターのポリシーを設定して該当ルートの優先度を下げると、上記のフェイルオーバー設計を計画メンテナンスにも適用できます。

### 2026年12月の更新: ハイブリッド経路でのDNSフェイルオーバーと名前解決

BGPは経路間でパケットを移動させ、DNSはエンドポイント間でクライアントを移動させます。Route 53の次の2つの変更により、ハイブリッド設計に第2のレイヤーを追加できます。

- **プライベートエンドポイントのヘルスチェック**（[2026年11月19日](https://aws.amazon.com/about-aws/whats-new/2026/11/route-53-private-endpoint-health-checks/)）: Route 53は、IPアドレス、ドメイン、ポートを指定して、HTTP、HTTPS、TCP経由でプライベートターゲットをヘルスチェックできます。Direct ConnectまたはSite-to-Site VPN経由でVPCから到達可能なオンプレミスエンドポイントも対象です。プライベートホストゾーンのレコードでその結果を使えるため、フェイルオーバーのためにCloudWatchアラームとLambdaのループを組む必要がなくなります。AWSによると、検出とDNSフェイルオーバーは数分ではなく数秒で完了するよう設計されていますが、投稿には固定値が記載されていません。上記の時間予算には**測定するまでは仮定**として記入してください。すべての商用リージョンで利用できます。
- **Cloud WAN経由のGlobal Resolver**（[2026年11月17日](https://aws.amazon.com/about-aws/whats-new/2026/11/route-53-global-resolver-cloud-wan/)）: オンプレミスのクライアントは、既存のDirect ConnectまたはVPN接続経由で、プライベートにルーティング可能なエニーキャストアドレス（IPv4またはIPv6。Cloud WAN内のアドレスと競合しないように選択）にDNSクエリを転送できます。有効化した2つ以上のリージョン間で自動フェイルオーバーが行われます。DNSビューを使うと、Cloud WANセグメントごとに適用するプライベートホストゾーンとDNS Firewallルールを選択できます。Global ResolverとCloud WANの両方を利用できるリージョンで利用できます。

**設計の確認:** DNSヘルスチェックとBGPフェイルオーバーが同じ障害に反応する場合は、シナリオ表に両方を記録し、動作が一致することを確認してください。BGPがまだプライマリ経路を優先しているのにDNS応答によってクライアントがDRサイトに移動する（またはその逆）場合、それ自体が非対称障害になります。

## 7. トンネルをまたぐMTUとMSS

| セグメント | MTU | 備考 |
|---|---|---|
| Site-to-Site VPN | 最大1446バイト、MSS 1406 | ジャンボフレームおよびPath MTU Discoveryは利用不可。一部のアルゴリズムとNAT-Tではさらに小さくなる |
| プライベートVIF | 1500または9001 | リンクレイヤーフレームは1522または9023バイト |
| トランジットVIF | 1500または8500 | Transit Gateway上でジャンボフレームをサポートするのは8500のみ |
| Transit Gateway | VPC、DX、Connect、ピアリング間は8500、VPN経由は1500 | すべてのパケットでMSSクランプ。PMTUDはVPCおよびConnectからのインバウンドのみ |

AWSが推奨するVPNのMTU/MSS値の例（IPv4 MSS）:

| 暗号化 | 完全性 | NAT-T | MTU | MSS |
|---|---|---|---|---|
| AES-GCM-16 | N/A | 無効 | 1446 | 1406 |
| AES-GCM-16 | N/A | 有効 | 1438 | 1398 |
| AES-CBC | SHA1/SHA2-256 | 無効 | 1438 | 1398 |
| AES-CBC | SHA2-512 | 有効 | 1406 | 1366 |

**動作:**

- AWSは、カスタマーゲートウェイで**暗号化する前に**パケットをフラグメント化することを推奨しています。VPNは転送前にフラグメントを再構成するため、再構成後のパケットが次のセグメント（例: Direct Connect）に収まることも確認してください。
- VIFをジャンボMTUに変更すると、その基盤となる接続が更新されることがあります。その場合、最大30秒間、その接続上のすべてのVIFが中断します。メンテナンス時間帯に変更してください。
- 2つのプライベートVIFが異なるMTUで同じルートを広告している場合、またはSite-to-Site VPNが同じルートを広告している場合は、MTU 1500が使われます。

**設計上の要点:** フェイルオーバー設計で重要なのは、**バックアップ経路のMTUです**。DX上で大きなMSSを使って確立したTCP接続がVPNに移行すると、DFビットが設定された大きなパケットが、PMTUDをサポートしないセグメントで通知なく破棄される可能性があります。この演習では、次の2つの選択肢を比較してください。選択したアルゴリズムのVPN値に合わせてルーターでハイブリッドフローのMSSをクランプする方法と、VPNをバックアップとして使う間、VIFを1500に保つ方法です。

## 8. 帯域幅、遅延、コストのトレードオフ

| 接続 | 帯域幅（公式上限） | 遅延と品質 | 冗長化の単位 | コスト要素 |
|---|---|---|---|---|
| 専用DX | 1/10/100/400 Gbps。LAGで集約可能 | インターネットサービスプロバイダーを迂回する専用経路 | 接続、デバイス、ロケーション（Resiliency Toolkitモデル） | ポートの利用時間、アウトバウンドデータ転送 |
| ホスト型DX | 50 Mbps～25 Gbps | パートナーネットワークを経由。AWSが契約速度に制限 | ホスト型接続ごと、パートナーネットワーク | AWSの同じ要素に加えてパートナー料金 |
| VPN標準トンネル | トンネルあたり最大1.25 Gbps、140,000 PPS | インターネット経路、ベストエフォート | 2本のトンネル（AWS側）。カスタマーゲートウェイと回線は別 | 接続時間、アウトバウンドデータ転送、トンネルごとのパブリックIPv4 |
| VPN大帯域幅トンネル | トンネルあたり最大5 Gbps（TGWおよびCloud WANのみ） | 標準トンネルと同様。MTUの上限も同じ | 同上 | 接続時間の別料金 |
| TGW上のVPN ECMP | 複数の動的ルーティングトンネルの合計 | フローごとに分散。1つのフローの上限は1つのトンネル | トンネルごと、接続ごと | VPN料金に加え、TGWアタッチメント時間とGB単位の処理料金 |
| Connect（SD-WAN） | ピアあたり5 Gbps、アタッチメントあたり4ピア | 下位のトランスポート（VPCまたはDX）に依存 | ピアごと、アタッチメントごと | TGWアタッチメント時間とトランスポートアタッチメントの処理料金 |

Transit Gatewayでは、VPC、Direct Connect、VPNアタッチメントからの処理データに対して、アタッチメント時間単位とGB単位で課金されます。単価はリージョンと時期によって異なるため、設計では**コスト要素**のみを記録してください。金額は確認する日の料金ページで計算します。

## 9. 設計演習: 2つのサイトと1つのリージョン

これはリソースを作成しない机上確認です。結果には**設計レビュー**と記載してください。

**入力情報:**

| ロケーション | アドレスとASN | 接続 |
|---|---|---|
| サイトA（本社データセンター） | `10.10.0.0/16`、AS 65010 | 異なる2つのDXロケーション（DX-1、DX-2）にそれぞれ10 Gbps専用接続を1つずつ設置し、それぞれにトランジットVIFを1つずつ設定。インターネット回線1本とカスタマーゲートウェイ1台 |
| サイトB（ブランチ） | `10.30.0.0/16`、AS 65030 | 異なるキャリアのインターネット回線2本。それぞれの回線にカスタマーゲートウェイ1台とVPN接続1つ。DX接続なし |
| リージョン | VPC `10.20.0.0/16`、Transit Gateway（Amazon ASNの例: 64512）、Direct Connect gateway（ASNの例: 64513） | DX gatewayと3つのVPNが同じTGWにアタッチされる |

サイトAからサイトBへのトラフィックには既存のMPLSサービスを使うため、対象外です。すべてのVPNがBGP、IKEv2、NAT-T無効のAES-GCMを使うものとします。

**サービスレベル目標:** これらは学習者が設定する設計目標であり、AWSのSLAではありません。

- サイトA → VPC: DX接続、デバイス、ロケーションのいずれか1つが故障しても、少なくとも5 Gbpsを維持し、障害検出から5秒以内に両方向のデータ経路を復旧させることを目指します。両方のDX接続が故障した場合は、VPN経由の性能低下を許容します。
- サイトB → VPC: 回線またはカスタマーゲートウェイのどちらか1つが故障しても接続を維持します。BGPホールドタイム以内の切り替えを許容します。

**課題:**

1. **広告表:** 経路ごとに、誰がどのプレフィックスを広告するかを記録します。DX gatewayの許可プレフィックス、各VPNが受け取るTGWルートテーブルのルート、サイトAとサイトBがAWSに広告する内容を記録してください。クォータ（DX BGPセッションあたりデフォルト100、TGWあたり200）と比較します。
2. **ポリシー表:** サイトAのLOCAL_PREF（DX-1、DX-2、VPN）、DX VIFのローカルプリファレンスコミュニティ、TGWルートテーブルの関連付けと伝播を設定します。5 Gbpsの目標から、2つのDX接続をアクティブ/アクティブにするか、アクティブ/パッシブにするかを決めてください。
3. **経路予測:** 以下の各シナリオについて、サイトA → VPC、VPC → サイトA、サイトB → VPC、VPC → サイトBの経路と、それぞれの経路を選ぶ**ルールのステップ**（例: 「TGW評価順序のステップ5、DX gatewayから伝播されたルート」）を記録します。
4. **時間予算:** 各シナリオについて、検出方式とその値を記録し、測定するまでは仮定として扱う項目を挙げ、目標を達成できるかどうかを判定します。
5. **MTUの判断:** トランジットVIFのMTUとサイトAのMSSクランプ値を選び、その理由を記載します。

| シナリオ | サイトA → VPC | VPC → サイトA | 適用ルール | 検出 | 残りの帯域幅 | 判定 |
|---|---|---|---|---|---|---|
| 通常時 | | | | | | |
| DX-1接続の障害 | | | | | | |
| DXロケーション1の全面障害 | | | | | | |
| DX-1とDX-2の両方が障害 | | | | | | |
| サイトAのルーターでBFDが未設定のままDX-1が障害 | | | | | | |
| サイトBの回線の1つが障害 | | | | | | |
| DX-1の復旧 | | | | | | |

**レビュー基準:** 各セルに、参照元資料のルールを少なくとも1つ引用してください。次の点を確認してください。

- 通常時にVPC → サイトAがDXを使う理由を、「DXのほうが速いから」ではなく、TGWの評価順序で説明しましたか？
- VPNでスタティックルートを使うのを避けましたか？使った場合、通常時でもVPNが優先されることを確認しましたか？
- 許可プレフィックスとVPNから広告されるプレフィックスの長さは同じですか？異なる場合、どちらの方向のトラフィックがVPNに流れますか？
- BFDがないシナリオでは、5秒の目標を達成できない（BGPホールドタイムが90秒）ことを確認しましたか？
- 両方のDX接続が停止した場合、帯域幅がVPNの上限（標準トンネルあたり1.25 Gbps、ECMP使用時はトンネル合計）に低下し、1つのフローが1つのトンネルの上限を超えられないことを記録しましたか？
- バックアップ経路を基準にMTUを決めましたか？

## 10. 障害と復旧の観測

実環境がなくても、このセクションでは、各判定を確定するために**どのような証拠が必要か**を検討します。後に承認済みの既存環境でシナリオを再現できる場合は、次の証拠を収集してください。

| レイヤー | 確認するもの | その証拠だけでは証明できないこと |
|---|---|---|
| 自分のルーターのBGPテーブル | 候補となる両方の経路、LOCAL_PREF、最適経路のマーカー | AWS側の戻り経路 |
| 自分のルーターのFIBとパケットキャプチャ | 実際の送信インターフェイス、トンネルインターフェイス上のESP | すべてのアプリケーションフローが成功したこと |
| TGWルートテーブル | 単一の優先ルート。バックアップVPNルートはDXルートが取り下げられた後にのみ表示される | パケットが実際に通った経路 |
| CloudWatch | VPNの`TunnelState`、DX VIFの`VirtualInterfaceBgpStatus` | データプレーンの損失がいつ始まり、いつ終わったか |
| 送信元を指定したプローブ | 損失の継続時間、継続的な復旧の開始 | 大きなパケットやすべてのポート |

**経路のフェイルバックも障害です。** DXが復旧してBGPが再確立されると、TGWではDX gatewayから伝播されたルートが再び優先され、ルーターでもLOCAL_PREFの高いDXルートが再び優先されます。そのため、別の経路変更とMTU変更を伴って、トラフィックは**自動的に**戻ります。不安定なリンクは経路を何度も切り替える可能性があります。連続応答の数や観測時間など、継続的な復旧の判定基準を事前に決めてください。ワークブック02と同様、損失が観測されなかったという結果が意味するのは、サンプリングの解像度では中断を捉えられなかったということだけです。

## 11. 成果物と完了基準

| 成果物 | 完了の条件 |
|---|---|
| トポロジー図 | セッションとデータリンクが区別され、DX gatewayがデータ経路の外にある |
| 広告表とポリシー表 | 許可プレフィックス、VPNの広告、LOCAL_PREF、コミュニティ、TGWの関連付け/伝播をすべて記録し、クォータと照合している |
| シナリオ表 | 7つすべてのシナリオについて、両方向の経路、適用ルール、検出値、残りの帯域幅、判定が記録されている |
| MTUの判断 | バックアップ経路を基準に決めたMSS値と、その根拠となる表がある |
| 未確定事項の一覧 | ルート伝播時間やFIBプログラミング時間など、固定値が公表されていない項目を、測定するまでは仮定と明記している |

情報源を示しながら、方向ごとの経路選択ルール、アタッチメント種別の順序とAS_PATHの関係、許可プレフィックスの落とし穴、検出時間と復旧時間の違い、バックアップ経路によってMTUが決まる理由を説明できれば完了です。結果表を[自動化の総合演習](06-automation-capstone.md)の変更レビューに入力し、[クラウド内の経路とCNIの設計](05-cloud-cni-design.md)でクラウド内の経路に進んでください。組織間のVPC接続オプションについては[組織間VPC接続](../05-cross-org-vpc-connectivity.md)、EKS Hybrid Nodesのネットワーク要件については[Hybrid Nodesのネットワーク設定](../../eks-hybrid-nodes/02-network-configuration.md)を参照してください。最後に[クイズ](../../quizzes/networking/expert/07-wan-hybrid-connectivity-quiz.md)に取り組んでください。

## 参考資料

AWS Direct Connect

- [Direct Connectとは](https://docs.aws.amazon.com/directconnect/latest/UserGuide/Welcome.html)（VIFの種類、ネットワーク要件、BFD、料金要素）
- [Direct Connectのクォータ](https://docs.aws.amazon.com/directconnect/latest/UserGuide/limits.html)
- [ホスト型接続](https://docs.aws.amazon.com/directconnect/latest/UserGuide/hosted_connection.html)
- [仮想インターフェイスとMTU](https://docs.aws.amazon.com/directconnect/latest/UserGuide/WorkingWithVirtualInterfaces.html)
- [ルーティングポリシーとBGPコミュニティ](https://docs.aws.amazon.com/directconnect/latest/UserGuide/routing-and-bgp.html)
- [Direct Connect gateway](https://docs.aws.amazon.com/directconnect/latest/UserGuide/direct-connect-gateways-intro.html)、[許可プレフィックスの相互作用](https://docs.aws.amazon.com/directconnect/latest/UserGuide/allowed-to-prefixes.html)
- [リンクアグリゲーショングループ](https://docs.aws.amazon.com/directconnect/latest/UserGuide/lags.html)、[MAC Security](https://docs.aws.amazon.com/directconnect/latest/UserGuide/MACsec.html)、[Resiliency Toolkit](https://docs.aws.amazon.com/directconnect/latest/UserGuide/resiliency_toolkit.html)
- [Direct Connect FAQ](https://aws.amazon.com/directconnect/faqs/)（BFDのデフォルト、MACsec対応接続）
- [AWS Knowledge Center: Direct ConnectでBFDを有効にする](https://repost.aws/knowledge-center/enable-bfd-direct-connect)（BFDがない場合のBGPホールドタイム90秒）
- [Direct Connect仮想インターフェイスのBGPヘルスに関するCloudWatchメトリクス](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-cloudwatch-metrics-for-aws-direct-connect-virtual-interface-bgp-health-and-prefix-count/)

AWS Site-to-Site VPN

- [トンネルのオプション](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNTunnels.html)、[トンネルオプションの設定](https://docs.aws.amazon.com/vpn/latest/s2svpn/tunnel-configure.html)
- [ルーティングのオプション](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNRoutingTypes.html)、[スタティックルーティングと動的ルーティング](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-static-dynamic.html)、[ルートテーブルとルートの優先順位](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-route-priority.html)
- [Site-to-Site VPNのクォータ](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-limits.html)（帯域幅、PPS、MTU、ルート数）
- [Site-to-Site VPNのデータ保護](https://docs.aws.amazon.com/vpn/latest/s2svpn/data-protection.html)（ハイブリッド耐量子鍵交換、ML-KEM方式35～37）
- [カスタマーゲートウェイデバイスのベストプラクティス](https://docs.aws.amazon.com/vpn/latest/s2svpn/cgw-best-practice.html)（IKEv2、暗号化前のフラグメント化、アルゴリズムごとのMTU/MSS）
- [CloudWatchを使ったVPNトンネルのモニタリング](https://docs.aws.amazon.com/vpn/latest/s2svpn/monitoring-cloudwatch-vpn.html)
- [AWS Knowledge Center: BGPログを使ったVPNトンネルのトラブルシューティング](https://repost.aws/knowledge-center/vpn-bgp-logs-troubleshoot-tunnel)（ホールドタイムのデフォルトは30秒）
- [AWS VPNの料金](https://aws.amazon.com/vpn/pricing/)

AWS Transit Gateway

- [AWS Transit Gatewayの仕組み](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html)（アタッチメント、関連付けと伝播、ルート評価順序、ECMP）
- [Transit Gatewayのクォータ](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html)（帯域幅、MTU、MSSクランプ、PMTUD）
- [AWS Transit Gatewayの料金](https://aws.amazon.com/transit-gateway/pricing/)
- [ポリシーテーブルの概念](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-policy-tables-concepts.html)、[ポリシーテーブルの制限事項](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-policy-tables-limitations.html)、[AWS Transit Gatewayのポリシーベースルーティングの紹介](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-policy-based-routing-for-aws-transit-gateway/)
- [AWS Transit Gatewayでの1:1 NAT](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat.html)、[1:1 NATのルーティング動作](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat-routing.html)
- [ネットワーク機能アタッチメント](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nf-fw.html)、[Gateway Load Balancer型のネットワーク機能アタッチメントの管理](https://docs.aws.amazon.com/vpc/latest/tgw/manage-nf-attachment-gwlb.html)

AWS Interconnect、Cloud WAN、Route 53（2026年12月の更新で引用したWhat's Newの投稿）

- [AWS Interconnectユーザーガイド](https://docs.aws.amazon.com/interconnect/latest/userguide/what-is-interconnect.html)
- [Cloud WAN Flow Logs](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cwan-flow-logs)、[Cloud WANのルーティングポリシー](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cloudwan-routing-policies.html)
- [プライベートエンドポイントのRoute 53ヘルスチェック](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/health-checks-private-endpoints.html)、[Route 53 Global Resolver](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/gr-what-is-global-resolver.html)

標準規格とベンダードキュメント

- [RFC 5880: 双方向フォワーディング検出](https://www.rfc-editor.org/rfc/rfc5880.html)
- [RFC 7296: IKEv2](https://www.rfc-editor.org/rfc/rfc7296.html)、[RFC 9370: IKEv2における複数の鍵交換](https://www.rfc-editor.org/rfc/rfc9370.html)、[RFC 4303: ESP](https://www.rfc-editor.org/rfc/rfc4303.html)、[RFC 3948: IPsec ESPパケットのUDPカプセル化](https://www.rfc-editor.org/rfc/rfc3948.html)
- [RFC 4271: BGP-4](https://www.rfc-editor.org/rfc/rfc4271.html)、[RFC 1997: BGPコミュニティ](https://www.rfc-editor.org/rfc/rfc1997.html)、[RFC 6996: プライベート用途の自律システム番号の予約](https://www.rfc-editor.org/rfc/rfc6996.html)
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html)、[RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)（アドレスの例）
- [MEF 70.2: SD-WANサービス属性とサービスフレームワーク](https://www.mplify.net/resources/mef-70-2-sd-wan-service-attributes-and-service-framework/)
- [Cisco Catalyst SD-WAN高可用性設定ガイド](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/ha-scaling/ios-xe-17/high-availability-book-xe/m-high-availability-and-scaling.html)

試験範囲（トピックの選定のみに使用）

- [AWS Certified Advanced Networking - Specialty（ANS-C01）試験ガイド](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01.html)
- [Cisco 350-401 ENCOR](https://www.cisco.com/site/us/en/learn/training-certifications/exams/encor.html)
