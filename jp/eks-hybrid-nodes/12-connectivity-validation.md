# SNATなしのPod接続とPrivateLinkの検証

> **サポート対象バージョン**: EKS 1.36、Cilium 1.18.13-1（AWSビルド）、CoreDNSアドオン v1.14.7-eksbuild.10、デフォルトのVPC CNI設定
> **最終更新日**: 2026年12月19日

一部のファイアウォールでは、オンプレミスのPodをノードIPではなく**Pod IP**で識別する必要があります。このページでは、その要件を検証したテストを記録します。Ciliumをネイティブルーティングに切り替えてマスカレードを無効にし、クラスター内外で38件の接続チェックを実施しました。また、オンプレミスのPodがインターネットを経由せずにAWS API（STS、S3）を呼び出すためのPrivateLink経路と、リンクがダウンしたときのDNSの動作についても扱います。

テスト環境は**オンプレミスをシミュレート**しています。2つ目のVPCをTransit Gateway（TGW）経由で接続し、そのEC2インスタンスをハイブリッドノードとして登録しています。EC2上でハイブリッドノードを実行することはサポートされておらず、ハイブリッドノード料金が適用されます。数値は、2026年10月19日に実施した1回の実行結果です。Direct ConnectまたはVPN経由の実際のオンプレミスネットワークで再検証してください。

関連するテスト記事: [EKS Hybrid Nodes tests of SNAT-free Pod connectivity, PrivateLink and CoreDNS during a link outage](https://blog.atomai.click/eks-hybrid-nodes-demos/)（韓国語）。

## まずサポート範囲を確認する

[ハイブリッドノード向けのCNIの設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html)の「サポートされている機能」表では、AWSがサポートするCiliumの**ネットワーキングモードは「VXLANカプセル化」のみ**です。同じページでは、マスカレードを無効にできること、その場合はオンプレミスネットワークでPod CIDRへのルーティングが必要になることが説明されており、ルーティングを可能にする手段としてCilium BGP Control Planeが推奨されています。

| 構成 | Pod IPが見える場所 | AWSのサポート | Hybrid Nodes Gateway |
|---|---|---|---|
| VXLAN + マスカレード（デフォルト） | クラスター外には見えない: ノードIP | サポート対象 | 使用可能 |
| VXLAN + マスカレード無効 + BGP | クラウドからオンプレミス、オンプレミスのサーバー | サポート対象 | 使用可能 |
| **ネイティブルーティング + マスカレード無効**（このページ） | 上記に加え、**ハイブリッドノード間のセグメント** | **サポート範囲外** | 使用不可（VTEP、つまりVXLANが必要） |

VXLANでは、ハイブリッドノード間のトラフィックは外側のヘッダーにノードIPを含むため、そのセグメントのファイアウォールからPod IPは見えません。そのセグメントでもPod IPが必要かどうかで選択が変わります。サポート範囲内に収まる2行目の構成で、ほとんどの場合は十分です。3行目の構成は、AWSサポートではなく、Ciliumの商用サポートまたは社内の専門知識を利用できる場合に限って検討してください。

## 構成

### アドレス範囲

| 範囲 | 値 | 備考 |
|---|---|---|
| クラウドVPC | `10.0.0.0/16` | クラウドノードとPod（VPC CNI） |
| リモートノードネットワーク | `172.18.0.0/16` | シミュレートしたオンプレミスVPC（ハイブリッドノードのホスト） |
| リモートPodネットワーク | `172.17.0.0/16` | Cilium cluster-pool、ノードごとに`/25` |
| Service | `172.16.0.0/16` | |

### Ciliumの値（ベース値への追加設定）

```yaml
routingMode: native
ipv4NativeRoutingCIDR: "172.17.0.0/16"   # remote pod network
autoDirectNodeRoutes: false              # hosts are in different subnets; the on-prem router forwards
enableIPv4Masquerade: false              # no SNAT
vtep:
  enabled: false                         # no gateway
```

Cilium ChartはConfigMapの変更時にエージェントを再起動しません（`rollOutCiliumPods`のデフォルトは`false`）。そのため、値を変更した後に`kubectl -n kube-system rollout restart ds/cilium`を実行してください。その後、`cilium-dbg status`に`Routing: Network: Native`と表示されることを確認します。ConfigMapには引き続き`tunnel-protocol: vxlan`が含まれていますが、これは影響しませんでした。ホストNICでキャプチャしたところ、VXLANパケット（UDP 8472および4789）は0件でした。

### ルーティングとSNATの例外

| 場所 | 設定 | 理由 |
|---|---|---|
| オンプレミスルーター | 各ノードのPodブロック（`/25`）をそのノードに向ける | 本番環境では、Cilium BGP Control Planeでアドバタイズします。テストではオンプレミスVPCのルートテーブルに静的ルートを設定しました。ノードが再参加して異なるPodブロックを取得すると、これらのルートは古くなります。 |
| クラウドルートテーブル、TGW | `172.17.0.0/16`をオンプレミス側に向ける | 戻りのトラフィックがPod IPに直接到達する |
| VPC CNI | `AWS_VPC_K8S_CNI_EXCLUDE_SNAT_CIDRS=172.17.0.0/16,172.18.0.0/16` | クラウドPodもオンプレミス宛てに自分のIPを維持する。**ノード範囲（172.18）を含めないと、オンプレミスサーバーにはクラウドノードIPが見えます。** |
| クラスターセキュリティグループ | `172.17.0.0/16`全体、および`172.18.0.0/16`からのUDP/TCP 53 | Podトラフィック、およびhostNetwork PodからのDNS（hostNetwork PodはノードIPからCoreDNSを呼び出す） |

## 接続マトリックスの結果

各チェックでは、HTTPレスポンスだけでなく、サーバーが記録した**送信元アドレス**も確認しました。具体的にはnginxのアクセスログ（`$remote_addr`）、またはKubernetes外部のサーバーでは、接続元アドレスを返す`socat`リスナーを確認しました。結果はPASSが38件、FAILが0件でした。

| セグメント | チェック数 | 確認内容 | 結果 |
|---|---|---|---|
| PodからPod、直接 | 7 | 同じハイブリッドノード内、ハイブリッドノード間、ハイブリッドとクラウド間の双方向、クラウド間 | サーバーから見える送信元 = クライアントPod IP |
| ClusterIP Service | 3 | ハイブリッドからハイブリッドのバックエンド、ハイブリッドからクラウドのバックエンド、クラウドからハイブリッドのバックエンド | kube-proxyは宛先のみを書き換え、送信元Pod IPは維持される |
| DNS | 4 | 2つのハイブリッドPodとhostNetwork PodからのService名、パブリック名 | CoreDNS（クラウドノード）とVPCリゾルバー経由で解決 |
| Kubernetes API | 2 | `kubernetes.default.svc/livez`、ServiceAccountトークン | 200、および403（認証済みだがRBAC許可なし） |
| コントロールプレーンからハイブリッド | 3 | APIサーバープロキシ（Webhook経路）、`exec`と`logs`、metrics-server | プロキシリクエストはクラウドVPC内のEKS管理ENIから送信される |
| Kubernetes外部のオンプレミスサーバー | 2 | ハイブリッドPodとクラウドPodから、ハイブリッドホスト上の`socat`へ接続 | サーバーは172.17.xおよび10.0.xのPod IPを受信 |
| インターネット | 3 | 2つのハイブリッドPod、1つのクラウドPod | 経路上で唯一のアドレス変換である、単一のクラウドNATゲートウェイを経由 |
| Ciliumポリシー | 3 | ハイブリッドPodに対する`fromCIDR: 10.0.0.0/16` | ハイブリッドPodはブロック、クラウドPodは許可、ポリシー削除後に復旧 |
| MTU、一括転送 | 2 | 双方向に32 MiBを転送し、sha256を比較 | 一致。Pod MTUは9001、8500バイトのパケットによるDF pingは成功 |
| ALB IPターゲット | 1 | 2つのハイブリッドPod | Healthy |
| PrivateLink | 8 | 以下を参照 | すべてPASS |

`fromCIDR`ポリシーが機能したことも、SNATがない証拠です。クラウドPodはVPC CNIを使用していてCilium identityを持たないため、ポリシーで照合できるのはIP範囲だけです。これはPod IPが変更されずに到着する場合にのみ機能します。

Pod MTUは9001、TGWの上限は8500です。TGWがMSSを調整するため、TCPには問題がありませんでした。UDPなどMSS調整が行われないプロトコルや、DXまたはVPN経路については、別途パスMTUを確認してください。

### 初回実行時の3つの失敗

| 症状 | 原因 | 修正 |
|---|---|---|
| hostNetwork PodがService名を解決できない | hostNetwork PodはノードIP（172.18.x）からCoreDNSを呼び出すが、クラスターSGにはその範囲からのポート53ルールがなかった | クラスターSGで`172.18.0.0/16`からのUDPおよびTCP 53を許可する |
| オンプレミスサーバーにクラウドPodのノードIPが見える | VPC CNIのSNAT除外リストにPod範囲はあったが、オンプレミスのノード範囲は含まれていなかった | `AWS_VPC_K8S_CNI_EXCLUDE_SNAT_CIDRS`に`172.18.0.0/16`を追加する |
| 匿名の`GET /version`が401を返す | EKS 1.36では、匿名リクエストが許可されるのはヘルスエンドポイントのみ | 到達性チェックには`/livez`または`/readyz`を使用する |

## PrivateLink経由でオンプレミスPodからAWS APIを呼び出す

AWS APIの呼び出し時にオンプレミスPodがインターネットを経由しないようにするには、クラウドVPCにインターフェイスエンドポイントを配置し、DXまたはVPN経由でアクセスします。

```
hybrid Pod (172.17.x)
  -> CoreDNS -> VPC resolver: sts.<region>.amazonaws.com and s3.<region>.amazonaws.com resolve to endpoint ENIs (10.0.x)
  -> TGW (DX/VPN in production), source Pod IP preserved
  -> STS and S3 interface endpoints (2 AZs, private DNS)
```

ハイブリッドPodはクラスターDNS（CoreDNS）を経由して名前を解決し、その後VPCリゾルバーを使うため、エンドポイントのプライベートDNSがそのまま適用されます。Kubernetes外部のオンプレミスサーバーで同じ応答を得るには、[Route 53 Resolverインバウンドエンドポイント](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-forwarding-inbound-queries.html)が必要です。

### コンポーネント

| コンポーネント | 設定 |
|---|---|
| STSインターフェイスエンドポイント | プライベートDNSを有効化 |
| S3インターフェイスエンドポイント | プライベートDNSを有効化。**S3ゲートウェイエンドポイントのないVPCでは、`DnsOptions.PrivateDnsOnlyForInboundResolverEndpoint: AllResolvers`を設定します。これを設定しなかった初回の試行は**、「To set PrivateDnsOnlyForInboundResolverEndpoint to true, the VPC must have a Gateway endpoint」というエラーで失敗しました。 |
| エンドポイントセキュリティグループ | `10.0.0.0/16`（VPC）および`172.17.0.0/16`（ハイブリッドPod）からのTCP 443のみを許可。ノード範囲`172.18.0.0/16`は意図的に除外 |
| IAM | クラスターOIDCプロバイダー、ServiceAccountに紐付けたロール（IRSA） |
| バケットポリシー | テストロールは、`aws:SourceVpce`がS3エンドポイントの場合にのみ許可 |

S3ゲートウェイエンドポイントは[オンプレミスから使用できません](https://docs.aws.amazon.com/AmazonS3/latest/userguide/privatelink-interface-endpoints.html)。オンプレミスPodにはインターフェイスエンドポイントが必要です。

以下のバケットポリシーは、エンドポイント外でテストロールのみをブロックします。オペレーターなど、その他のプリンシパルには影響しません。

```json
{
  "Sid": "TestRoleOnlyThroughEndpoint",
  "Effect": "Deny",
  "Principal": "*",
  "Action": "s3:*",
  "Resource": ["arn:aws:s3:::<bucket>", "arn:aws:s3:::<bucket>/*"],
  "Condition": {
    "StringNotEquals": {"aws:SourceVpce": "<s3-endpoint-id>"},
    "ArnEquals": {"aws:PrincipalArn": "<test-role-arn>"}
  }
}
```

### IRSAとPod Identity

IRSAでは、Podが投影されたトークンを使ってSTSの`AssumeRoleWithWebIdentity`を直接呼び出すため、トークン交換は最初からSTSエンドポイント経由になります。クラスターOIDCプロバイダーが存在しない場合は、先に作成してください。Podの`env`に`AWS_STS_REGIONAL_ENDPOINTS=regional`を設定すると、SDKはリージョナルSTS名を使い、プライベートDNSで解決されます。

EKS Pod Identityをハイブリッドノードで使用するには、[追加の設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html)が必要です。nodeadm設定の`enableCredentialsFile`と、Pod Identity Agentアドオン設定の`{"daemonsets":{"hybrid":{"create":true}}}`を設定します。テストクラスターのデフォルトのAgent DaemonSetはハイブリッドノードを除外していたため、このテストではIRSAを使用しました。

### 結果（8件すべてPASS）

| チェック | 結果 |
|---|---|
| ハイブリッドPodから`sts`、`s3`、バケットのホスト名を解決 | すべてエンドポイントENIアドレス（10.0.x）を返す |
| ハイブリッドPod: `sts get-caller-identity`（IRSA） | AssumeRole ARNが返される。トークン交換にはSTSエンドポイントを使用 |
| ハイブリッドPod: `PutObject` | 成功。バケットポリシーはエンドポイント外でこのロールをブロックするため、リクエストはエンドポイント経由だった |
| クラウドPod: 同じオブジェクトの`GetObject` | 同じ内容 |
| 同じノード上のPodおよびhostNetwork PodからSTS ENI:443へ接続 | Pod（172.17.x）はHTTP 302を受信、hostNetwork（172.18.x）はタイムアウト |
| エンドポイント外（ワークステーション）から同じロールを使用 | `aws:SourceVpce`条件により拒否 |

同じノードから出たにもかかわらず、Podの接続は成功し、hostNetwork Podの接続はブロックされました。**AWS側のセキュリティグループでも、オンプレミスPodをPod範囲で区別できます**。これがSNATされていないことを最も直接的に示す証拠です。

## リンクがダウンしたときのDNSの動作

TGWルートテーブルにブラックホールルート（オンプレミスのノード範囲とPod範囲を対象とする`/17`）を追加し、DXまたはVPNの障害を約95秒間再現しました。ルート変更が反映されるまでに約17秒かかりました。各ハイブリッドノードでは、プローブPodがオンプレミスService名とクラウドService名を毎秒解決し、その後オンプレミスServiceに名前とClusterIPの両方で接続しました。障害中、ハイブリッドノードは`NotReady`になりましたが、Podは動作を続けました（プローブログに途切れはありません）。初回実行では、リンク復旧から約23秒後に再び`Ready`になりました。

| 構成 | 障害中のハイブリッドPodでの名前解決 | オンプレミスServiceへの接続 | 備考 |
|---|---|---|---|
| デフォルト: CoreDNSレプリカ2つともクラウドノード上 | **すべての名前解決が失敗**（43～44サンプル中26件が失敗） | ClusterIPでは200、名前では失敗 | オンプレミス内のトラフィックは引き続き動作するが、名前解決はできない |
| ゾーンラベル + レプリカ3つ + `PreferSameZone`（ドキュメントの例とは異なる） | 約半数が失敗（76～80件中38～44件） | 名前による接続が断続的に失敗 | Ciliumはヒントを無視し、到達不能なクラウドCoreDNSにも引き続き負荷分散する |
| ゾーンラベル + レプリカ4つ + **`PreferClose`** + ゾーン分散を強制 + Ciliumの再起動 | **失敗0件**（96～97サンプルすべて） | 名前とClusterIPの両方で200 | クラウドPodの名前解決は正常。予想どおり、オンプレミスへの接続だけが失敗 |

各段階で判明した原因:

1. **AWSドキュメントに記載されている値`PreferClose`を使用する。Ciliumは`PreferSameZone`に従って動作しませんでした。** AWSの例では`trafficDistribution: PreferClose`を使用しています。`PreferClose`はKubernetes 1.35で非推奨のエイリアスになったため、テストでは新しい名前の`PreferSameZone`を使用しましたが、それが失敗率50%の原因になりました。ハイブリッドノードでは、`kubeProxyReplacement: false`の場合でも、ClusterIPの負荷分散はkube-proxyではなくCilium BPFが行います。EndpointSliceにはゾーンヒントがあったものの、`cilium-dbg bpf lb list`にはCoreDNSバックエンド3つすべてが残っていました。`trafficDistribution: PreferClose`ではオンプレミスのバックエンド2つだけが残りました。EndpointSliceのヒントはどちらの値でも同じように見えるため、ハイブリッドノード上のCiliumでバックエンド一覧を確認してください。
2. **参加時にゾーンラベルを設定する。** テストでは後からラベルを追加し、`kubectl -n kube-system rollout restart ds/cilium`でCiliumを再起動しました。再起動なしで反映されるかどうかは確認していません。nodeadm設定でkubeletの`--node-labels=topology.kubernetes.io/zone=<name>`を指定して参加すれば、この問題を避けられます。
3. **CoreDNSがないクラウドAZも問題になります。** CoreDNSがないゾーンのクラウドPodはすべてのバックエンドに負荷分散されるため、オンプレミスのCoreDNSに割り当てられたクエリは障害中に失敗します。クラウドの各AZにレプリカを1つずつ、さらにオンプレミスにも少なくとも1つ実行してください。
4. **優先アンチアフィニティでは配置を保証できませんでした。** CoreDNSの再起動後、オンプレミスのレプリカが一度1つに減りました。`whenUnsatisfiable: DoNotSchedule`を指定した`topologySpreadConstraints`により、各ゾーンに少なくとも1つのレプリカを配置できます。
5. **ハイブリッドノード上のCoreDNSはPrivateLinkを迂回します。** CoreDNSはノードのリゾルバー（オンプレミスDNS）に転送するため、`sts`と`s3`はパブリックアドレスに解決されました。NAT経由で接続は成功し、正常に見えましたが、S3リクエストは`aws:SourceVpce`バケットポリシーに拒否され、マトリックスのチェック4件が失敗しました。修正として、クラウドVPCにRoute 53 Resolverインバウンドエンドポイントを設置し、CoreDNSに`amazonaws.com`ブロックを追加しました。実際のネットワークでは、オンプレミスDNSサーバーに条件付きフォワーダーを設定して同じことができます。

最終的なCoreDNSアドオン設定値（`aws eks update-addon --configuration-values`）:

```json
{
  "replicaCount": 4,
  "trafficDistribution": "PreferClose",
  "topologySpreadConstraints": [{
    "maxSkew": 1, "topologyKey": "topology.kubernetes.io/zone", "whenUnsatisfiable": "DoNotSchedule",
    "labelSelector": {"matchLabels": {"k8s-app": "kube-dns"}}
  }],
  "corefile": "...default .:53 block...\namazonaws.com:53 {\n    errors\n    cache 30\n    forward . <inbound endpoint IP 1> <inbound endpoint IP 2>\n}"
}
```

`corefile`の値はCorefile全体を置き換えるため、デフォルトの`.:53`ブロックを含める必要があります。Corefile変更後、ハイブリッドノード上のCoreDNSレプリカの1つがConfigMapの変更を反映するのに時間がかかり、しばらく古い設定で応答していました。`rollout restart deploy/coredns`で解決しました。インバウンドエンドポイントのSGでは、VPC範囲とハイブリッドPod範囲からのポート53のみを許可します。障害中はインバウンドエンドポイントにも到達できないため、AWS API名は解決できませんが、その時点ではエンドポイント自体にも到達できません。

## 運用時の注意点

- **CoreDNSの配置**: AWSは混在モードのクラスターで、ハイブリッドノードとクラウドノードの両方に少なくとも1つのCoreDNSレプリカを配置することを推奨しています（[CoreDNSレプリカの設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-webhooks.html)）。上記の測定結果のとおり、障害時に効果を得るには、ゾーンラベル、ゾーン分散、`trafficDistribution`、Ciliumの`loadBalancer.serviceTopology: true`がすべて適切に設定されている必要があります。変更後は実際にリンクを切断して検証してください。
- **Webhookとコントロールプレーンの経路**: APIサーバープロキシリクエストは、クラウドVPC内のEKS管理ENIから送信されました。ハイブリッドノード上でWebhookを実行するには、Pod CIDRへのルーティングが可能であり、オンプレミスのファイアウォールでそれらのENIが存在するVPC範囲を許可する必要があります。
- **静的ルートのずれ**: 再参加したノードが異なるPodブロックを取得することがあります。BGPを使用しない場合は、参加のたびにルートを調整する手順が必要です。
- **インターネットへの送信トラフィック**: この構成ではオンプレミスのデフォルトルートをクラウドに向けていたため、すべてのトラフィックが単一のNATゲートウェイを経由しました。オンプレミスで独自のインターネット経路を使う場合、その経路のNATとファイアウォールポリシーでPod範囲を認識できる必要があります。
- **コスト**: インターフェイスエンドポイントには、AZごとの時間単位料金と処理GBあたりの料金が発生します。

## クイズ

* [SNATなしのPod接続とPrivateLinkに関するクイズ](../quizzes/eks-hybrid-nodes/12-connectivity-validation-quiz.md)

## 参考資料

* [ハイブリッドノード向けのCNIの設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html): サポート対象のネットワーキングモード、マスカレード、BGPの推奨
* [ハイブリッドノード向けネットワーキングの準備](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-networking.html)
* [ハイブリッドノード向けWebhookの設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-webhooks.html): CoreDNSレプリカの配置
* [ハイブリッドノード向けアドオンの設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html): Pod Identity Agent
* [ネットワーク切断時の安定性に関するベストプラクティス](https://docs.aws.amazon.com/eks/latest/best-practices/hybrid-nodes-network-disconnection-best-practices.html)
* [Amazon S3向けAWS PrivateLink](https://docs.aws.amazon.com/AmazonS3/latest/userguide/privatelink-interface-endpoints.html)
* [AWS PrivateLink経由でAWSサービスにアクセスする](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-access-aws-services.html)
* [Amazon ECR Public上のAmazon EKS Cilium Chart](https://gallery.ecr.aws/eks/cilium/cilium): `1.18.13-1`は存在し、`1.18.13-0`は存在しない（`helm show chart oci://public.ecr.aws/eks/cilium/cilium --version`で確認）（参照日 2026年12月19日）
* [Hybrid Nodes Gateway](10-hybrid-nodes-gateway.md)、[ネットワーク構成](02-network-configuration.md)、[ネットワーク分離のセキュリティレビュー](11-network-separation-security.md)
