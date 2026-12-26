# SNATなしのPod接続とPrivateLinkの検証

> **サポート対象バージョン**: EKS 1.36、Cilium 1.18.13-1（AWSビルド）、CoreDNSアドオン v1.14.7-eksbuild.10、デフォルトのVPC CNI設定
> **最終更新日**: 2026年12月19日

一部のファイアウォールでは、オンプレミスのPodをノードIPではなく**Pod IP**で識別する必要があります。このページでは、その要件を検証したテストを記録します。Ciliumをネイティブルーティングに切り替えてマスカレードを無効にし、クラスター内外で38件の接続チェックを実施しました。また、オンプレミスのPodがインターネットを経由せずにAWS API（STS、S3）を呼び出せるPrivateLink経路と、リンクがダウンした場合のDNSの動作についても説明します。

テスト環境は**オンプレミスをシミュレート**しています。2つ目のVPCをTransit Gateway（TGW）経由で接続し、そのEC2インスタンスをハイブリッドノードとして登録しています。EC2上でハイブリッドノードを実行することはサポートされておらず、ハイブリッドノードの料金が適用されます。数値は2026年10月19日に実施した1回のテストから得たものです。Direct ConnectまたはVPNを使った実際のオンプレミスネットワークで再検証してください。

## まずサポート範囲を確認する

[ハイブリッドノード向けのCNI設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html)の「サポートされている機能」表では、AWSがサポートするCiliumの**ネットワーキングモードは「VXLANカプセル化」のみ**です。同じページでは、マスカレードを無効にできること、その場合はオンプレミスネットワーク上でPod CIDRがルーティング可能でなければならないことが説明されています。また、Pod CIDRをルーティング可能にするためにCilium BGP Control Planeを使うことが推奨されています。

| 構成 | Pod IPが見える場所 | AWSサポート | ハイブリッドノードゲートウェイ |
|---|---|---|---|
| VXLAN + マスカレード（デフォルト） | クラスター外には見えない。ノードIPが見える | サポート対象 | 使用可能 |
| VXLAN + マスカレード無効 + BGP | クラウドからオンプレミス、およびオンプレミスのサーバー | サポート対象 | 使用可能 |
| **ネイティブルーティング + マスカレード無効**（このページ） | 上記に加え、**ハイブリッドノード間のセグメント** | **サポート範囲外** | 使用不可（VTEP、つまりVXLANが必要） |

VXLANでは、ハイブリッドノード間のトラフィックは外側のヘッダーにノードIPを含むため、そのセグメント上のファイアウォールからPod IPは見えません。そのセグメントでもPod IPが必要かどうかによって、選択肢が変わります。サポート範囲内に収まる2行目の構成で、ほとんどのケースには十分です。AWSサポートの代わりに商用Ciliumサポートまたは社内の専門知識を利用できる場合に限り、3行目の構成を検討してください。

## 構成

### アドレス範囲

| 範囲 | 値 | 備考 |
|---|---|---|
| クラウドVPC | `10.0.0.0/16` | クラウドノードとPod（VPC CNI） |
| リモートノードネットワーク | `172.18.0.0/16` | シミュレートしたオンプレミスVPC（ハイブリッドノードのホスト） |
| リモートPodネットワーク | `172.17.0.0/16` | Ciliumのcluster-pool。ノードごとに`/25` |
| Service | `172.16.0.0/16` | |

### Ciliumの値（ベース値に重ねる設定）

```yaml
routingMode: native
ipv4NativeRoutingCIDR: "172.17.0.0/16"   # remote pod network
autoDirectNodeRoutes: false              # hosts are in different subnets; the on-prem router forwards
enableIPv4Masquerade: false              # no SNAT
vtep:
  enabled: false                         # no gateway
```

CiliumチャートはConfigMapの変更時にエージェントを再起動しません（`rollOutCiliumPods`のデフォルトは`false`）。そのため、値を変更した後に`kubectl -n kube-system rollout restart ds/cilium`を実行してください。その後、`cilium-dbg status`に`Routing: Network: Native`と表示されることを確認します。ConfigMapには引き続き`tunnel-protocol: vxlan`が含まれていますが、影響はありませんでした。ホストNICでキャプチャしたところ、VXLANパケット（UDP 8472および4789）は0件でした。

### ルーティングとSNATの例外

| 場所 | 設定 | 理由 |
|---|---|---|
| オンプレミスルーター | 各ノードのPodブロック（`/25`）を、そのノードにルーティング | 本番環境ではCilium BGP Control Planeで広告します。テストではオンプレミスVPCのルートテーブルに静的ルートを設定しました。ノードが再参加して異なるPodブロックを取得すると、静的ルートは古くなります。 |
| クラウドルートテーブル、TGW | `172.17.0.0/16`をオンプレミス方向に設定 | 戻りのトラフィックがPod IPに直接到達するようにします |
| VPC CNI | `AWS_VPC_K8S_CNI_EXCLUDE_SNAT_CIDRS=172.17.0.0/16,172.18.0.0/16` | オンプレミス向けのトラフィックでも、クラウドPodは自身のIPを維持します。**ノード範囲（172.18）を指定しないと、オンプレミスのサーバーにはクラウドノードIPが見えます。** |
| クラスターセキュリティグループ | `172.17.0.0/16`全体、および`172.18.0.0/16`からのUDP/TCP 53 | Podトラフィック、およびhostNetwork PodからのDNS（hostNetwork PodはノードIPからCoreDNSを呼び出す） |

## 接続マトリックスの結果

各チェックでは、HTTPレスポンスだけでなく、サーバーが記録した**送信元アドレス**も検証しました。確認にはnginxのアクセスログ（`$remote_addr`）、またはKubernetes外のサーバーに対しては、接続元アドレスを返す`socat`リスナーを使用しました。結果はPASSが38件、FAILが0件でした。

| セグメント | チェック数 | 確認内容 | 結果 |
|---|---|---|---|
| PodからPod、直接通信 | 7 | 同じハイブリッドノード上、ハイブリッドノード間、ハイブリッドノードとクラウドの双方向、クラウド間 | サーバーが確認した送信元 = クライアントPod IP |
| ClusterIP Service | 3 | ハイブリッドからハイブリッドのバックエンド、ハイブリッドからクラウドのバックエンド、クラウドからハイブリッドのバックエンド | kube-proxyは宛先のみを書き換え、送信元Pod IPは維持される |
| DNS | 4 | 2つのハイブリッドPodとhostNetwork PodからのService名、およびパブリック名 | CoreDNS（クラウドノード）とVPCリゾルバー経由で名前解決 |
| Kubernetes API | 2 | `kubernetes.default.svc/livez`、ServiceAccountトークン | 200、および403（認証済みだがRBAC許可なし） |
| コントロールプレーンからハイブリッドノード | 3 | APIサーバープロキシ（Webhook経路）、`exec`と`logs`、metrics-server | プロキシリクエストはクラウドVPC内のEKS管理ENIから到着 |
| Kubernetes外のオンプレミスサーバー | 2 | ハイブリッドPodとクラウドPodからハイブリッドホスト上の`socat`へ | サーバーが172.17.xおよび10.0.xのPod IPを受信 |
| インターネット | 3 | ハイブリッドPod 2つ、クラウドPod 1つ | すべて単一のクラウドNATゲートウェイ経由で送信。経路上でのアドレス変換はここだけ |
| Ciliumポリシー | 3 | ハイブリッドPod上の`fromCIDR: 10.0.0.0/16` | ハイブリッドPodはブロック、クラウドPodは許可。削除後に元の状態へ復帰 |
| MTU、大容量転送 | 2 | 双方向に32 MiBを転送し、sha256を比較 | 一致。Pod MTUは9001。8500バイトのパケットを使ったDF pingは成功 |
| ALB IPターゲット | 1 | ハイブリッドPod 2つ | 正常 |
| PrivateLink | 8 | 以下を参照 | すべてPASS |

`fromCIDR`ポリシーが機能したことも、SNATが行われていない証拠です。クラウドPodはVPC CNIを使い、Ciliumのidentityを持たないため、ポリシーではIP範囲によってのみ照合できます。Pod IPが変更されずに届く場合に限り、この照合が機能します。

Pod MTUは9001で、TGWの上限は8500です。TCPは問題ありませんでした。これは、TGWがMSSをクランプするためです。UDPなど、MSSクランプが行われないプロトコルや、DXまたはVPN経路では、別途パスMTUを確認してください。

### 初回実行時の3つの失敗

| 症状 | 原因 | 修正 |
|---|---|---|
| hostNetwork PodがService名を名前解決できない | hostNetwork PodはノードIP（172.18.x）からCoreDNSを呼び出すが、クラスターSGにその範囲からのポート53ルールがなかった | クラスターSGで`172.18.0.0/16`からのUDPおよびTCP 53を許可する |
| オンプレミスのサーバーにクラウドPodのノードIPが見える | VPC CNIのSNAT除外リストにPod範囲はあったが、オンプレミスのノード範囲は含まれていなかった | `AWS_VPC_K8S_CNI_EXCLUDE_SNAT_CIDRS`に`172.18.0.0/16`を追加する |
| 匿名の`GET /version`が401を返す | EKS 1.36では匿名リクエストがヘルスエンドポイントにのみ許可される | 到達性のチェックには`/livez`または`/readyz`を使用する |

## PrivateLink経由でオンプレミスPodからAWS APIを呼び出す

AWS APIの呼び出し時にオンプレミスPodがインターネットを経由しないようにするには、クラウドVPCにインターフェイスエンドポイントを配置し、DXまたはVPN経由で接続します。

```
hybrid Pod (172.17.x)
  -> CoreDNS -> VPC resolver: sts.<region>.amazonaws.com and s3.<region>.amazonaws.com resolve to endpoint ENIs (10.0.x)
  -> TGW (DX/VPN in production), source Pod IP preserved
  -> STS and S3 interface endpoints (2 AZs, private DNS)
```

ハイブリッドPodはクラスターDNS（CoreDNS）を経由してからVPCリゾルバーで名前解決するため、エンドポイントのプライベートDNSがそのまま適用されます。Kubernetes外のオンプレミスサーバーで同じ応答を得るには、[Route 53 Resolverインバウンドエンドポイント](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-forwarding-inbound-queries.html)が必要です。

### コンポーネント

| コンポーネント | 設定 |
|---|---|
| STSインターフェイスエンドポイント | プライベートDNSを有効化 |
| S3インターフェイスエンドポイント | プライベートDNSを有効化。**S3ゲートウェイエンドポイントがないVPCでは、`DnsOptions.PrivateDnsOnlyForInboundResolverEndpoint: AllResolvers`を設定します。** これを設定しなかった初回の試行は、"To set PrivateDnsOnlyForInboundResolverEndpoint to true, the VPC must have a Gateway endpoint"というエラーで失敗しました。 |
| エンドポイントセキュリティグループ | `10.0.0.0/16`（VPC）および`172.17.0.0/16`（ハイブリッドPod）からのTCP 443のみを許可。ノード範囲の`172.18.0.0/16`は意図的に除外 |
| IAM | クラスターOIDCプロバイダー、およびServiceAccountにバインドされたロール（IRSA） |
| バケットポリシー | テスト用ロールは、`aws:SourceVpce`がS3エンドポイントの場合にのみ許可 |

S3ゲートウェイエンドポイントは[オンプレミスから使用できません](https://docs.aws.amazon.com/AmazonS3/latest/userguide/privatelink-interface-endpoints.html)。オンプレミスPodにはインターフェイスエンドポイントが必要です。

以下のバケットポリシーは、エンドポイント外からのテスト用ロールのみをブロックします。オペレーターなど、他のプリンシパルには影響しません。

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

IRSAでは、Podが自身の投影トークンを使ってSTSの`AssumeRoleWithWebIdentity`を直接呼び出すため、トークン交換もすでにSTSエンドポイント経由になります。クラスターOIDCプロバイダーが存在しない場合は、先に作成してください。Podの`env`に`AWS_STS_REGIONAL_ENDPOINTS=regional`を設定すると、SDKはリージョン別のSTS名を使用します。この名前はプライベートDNSで解決されます。

EKS Pod Identityをハイブリッドノードで使うには、[追加の設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html)が必要です。nodeadm設定で`enableCredentialsFile`を指定し、Pod Identity Agentアドオン設定に`{"daemonsets":{"hybrid":{"create":true}}}`を指定します。テストクラスターのデフォルトのAgent DaemonSetはハイブリッドノードを対象外としていたため、このテストではIRSAを使用しました。

### 結果（8件すべてPASS）

| チェック | 結果 |
|---|---|
| ハイブリッドPodから`sts`、`s3`、バケットのホスト名を名前解決 | すべてエンドポイントENIのアドレス（10.0.x）を返す |
| ハイブリッドPod: `sts get-caller-identity`（IRSA） | Assumed-role ARNが返され、トークン交換にはSTSエンドポイントを使用 |
| ハイブリッドPod: `PutObject` | 成功。バケットポリシーはエンドポイント外でこのロールをブロックするため、リクエストはエンドポイント経由 |
| クラウドPod: 同じオブジェクトの`GetObject` | 同じ内容 |
| 同じノード上のPodとhostNetwork PodからSTS ENI:443へ接続 | Pod（172.17.x）はHTTP 302を受信。hostNetwork（172.18.x）はタイムアウト |
| エンドポイント外（ワークステーション）から同じロールを使用 | `aws:SourceVpce`条件によって拒否 |

同じノードから送信されたにもかかわらず、Podは通過し、hostNetwork Podはブロックされました。**AWS側のセキュリティグループでもオンプレミスPodをPod範囲で区別できます**。これはSNATが行われていないことを示す最も直接的な証拠です。

## リンクがダウンしたときのDNSの動作

TGWルートテーブルにブラックホールルート（オンプレミスのノードおよびPod範囲に対する`/17`）を追加し、約95秒間のDXまたはVPN障害を再現しました。ルート変更が反映されるまでに約17秒かかりました。各ハイブリッドノードで、プローブPodが毎秒、オンプレミスのService名とクラウドのService名を名前解決してから、名前とClusterIPの両方でオンプレミスのServiceを呼び出しました。障害中、Podが動作し続ける一方でハイブリッドノードは`NotReady`になりました（プローブのログに途切れはありません）。初回の実行では、リンク復旧から約23秒後に再び`Ready`になりました。

| 構成 | 障害中のハイブリッドPodでの名前解決 | オンプレミスのServiceへの呼び出し | 備考 |
|---|---|---|---|
| デフォルト: 2つのCoreDNSレプリカを両方ともクラウドノードに配置 | **すべての名前解決が失敗**（43～44回のサンプルのうち26回失敗） | ClusterIPでは200、名前では失敗 | オンプレミス内のトラフィックは機能するが、名前解決は機能しない |
| ゾーンラベル + 3レプリカ + `PreferSameZone`（ドキュメントの例とは異なる） | 約半数が失敗（76～80回のうち38～44回） | 名前を使った呼び出しが断続的に失敗 | Ciliumはヒントを無視し、到達不能なクラウドCoreDNSにも引き続き負荷分散 |
| ゾーンラベル + 4レプリカ + **`PreferClose`** + 強制ゾーン分散 + Cilium再起動 | **失敗0件**（96～97回すべて成功） | 名前とClusterIPの両方で200 | クラウドPodの名前解決は正常。想定どおり、オンプレミスへの呼び出しのみ失敗 |

各段階で判明した原因は次のとおりです。

1. **AWSドキュメントの値`PreferClose`を使用してください。Ciliumは`PreferSameZone`に対応した動作をしませんでした。** AWSの例では`trafficDistribution: PreferClose`を使っています。テストでは、Kubernetes 1.35で`PreferClose`が非推奨の別名になったため、新しい名前の`PreferSameZone`を使いましたが、それが約半数の失敗につながりました。ハイブリッドノードでは、`kubeProxyReplacement: false`の場合でも、ClusterIPの負荷分散はkube-proxyではなくCilium BPFが行います。EndpointSliceにゾーンヒントが設定されていたにもかかわらず、`cilium-dbg bpf lb list`には3つすべてのCoreDNSバックエンドが残っていました。`trafficDistribution: PreferClose`を指定すると、オンプレミスのバックエンド2つだけが残りました。どちらの値でもEndpointSliceのヒントは同じように見えるため、ハイブリッドノード上のCiliumでバックエンド一覧を確認してください。
2. **参加時にゾーンラベルを設定してください。** テストでは後からラベルを追加し、`kubectl -n kube-system rollout restart ds/cilium`でCiliumを再起動しました。再起動なしで反映されるかどうかは確認していません。nodeadm設定でkubeletの`--node-labels=topology.kubernetes.io/zone=<name>`を指定して参加させれば、この問題を避けられます。
3. **CoreDNSがないクラウドAZも問題になります。** ゾーン内にCoreDNSがないクラウドPodは、すべてのバックエンドに負荷分散されます。オンプレミスのCoreDNSに割り当てられたクエリは、障害中に失敗します。クラウドの各AZに1レプリカを配置し、さらにオンプレミスにも少なくとも1つ配置してください。
4. **優先アンチアフィニティだけでは配置を保証できませんでした。** CoreDNSの再起動後、オンプレミスのレプリカが一度1つに減りました。`whenUnsatisfiable: DoNotSchedule`を設定した`topologySpreadConstraints`を使うと、各ゾーンに少なくとも1レプリカを配置できます。
5. **ハイブリッドノード上のCoreDNSはPrivateLinkを経由しません。** CoreDNSはノードのリゾルバー（オンプレミスDNS）に転送するため、`sts`と`s3`はパブリックアドレスに解決されました。NAT経由で呼び出し自体は成功して正常に見えますが、S3リクエストは`aws:SourceVpce`バケットポリシーによって拒否され、マトリックスのチェックが4件失敗しました。修正には、クラウドVPCにRoute 53 Resolverインバウンドエンドポイントを配置し、CoreDNSに`amazonaws.com`ブロックを追加しました。実際のネットワークでは、オンプレミスDNSサーバーの条件付きフォワーダーで同じことができます。

最終的なCoreDNSアドオン設定値（`aws eks update-addon --configuration-values`）は次のとおりです。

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

`corefile`の値を指定するとCorefile全体が置き換わるため、デフォルトの`.:53`ブロックを含める必要があります。Corefileの変更後、ハイブリッドノード上のCoreDNSレプリカの1つがConfigMapを読み込むのが遅れ、しばらく古い設定で応答しました。`rollout restart deploy/coredns`で修正されました。インバウンドエンドポイントのSGでは、ポート53をVPC範囲とハイブリッドPod範囲にのみ開放します。障害中はインバウンドエンドポイントにも到達できないため、AWS APIの名前解決はできませんが、その時点ではエンドポイント自体にも到達できません。

## 運用上の注意点

- **CoreDNSの配置**: AWSは、混在モードのクラスターではCoreDNSレプリカを少なくとも1つハイブリッドノードに、1つクラウドノードに配置することを推奨しています（[CoreDNSレプリカの設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-webhooks.html)）。上記の測定結果のとおり、障害時に効果を得るには、ゾーンラベル、ゾーン分散、`trafficDistribution`、Ciliumの`loadBalancer.serviceTopology: true`がすべて正しく設定されている必要があります。変更後は、実際にリンクを切断して検証してください。
- **Webhookとコントロールプレーンの経路**: APIサーバープロキシのリクエストは、クラウドVPC内のEKS管理ENIから到着しました。ハイブリッドノード上でWebhookを実行するには、Pod CIDRをルーティング可能にし、オンプレミスのファイアウォールで、それらのENIが配置されたVPC範囲を許可する必要があります。
- **静的ルートのずれ**: 再参加したノードが異なるPodブロックを取得する場合があります。BGPを使わない場合は、ノードが再参加するたびにルートを調整する手順が必要です。
- **インターネットへのエグレス**: この構成ではオンプレミスのデフォルトルートをクラウドに向けたため、すべての通信が1つのNATゲートウェイを経由しました。オンプレミスが独自のインターネット経路を使う場合、その経路のNATおよびファイアウォールポリシーでPod範囲を認識する必要があります。
- **コスト**: インターフェイスエンドポイントには、AZごとの時間単位料金と処理データ量に応じた料金が発生します。

## クイズ

* [SNATなしのPod接続とPrivateLinkのクイズ](../quizzes/eks-hybrid-nodes/12-connectivity-validation-quiz.md)

## 参考資料

* [ハイブリッドノード向けのCNI設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html): サポートされるネットワーキングモード、マスカレード、BGPの推奨事項
* [ハイブリッドノードのネットワーク準備](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-networking.html)
* [ハイブリッドノード向けのWebhook設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-webhooks.html): CoreDNSレプリカの配置
* [ハイブリッドノード向けのアドオン設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html): Pod Identity Agent
* [ネットワーク切断中の安定性に関するベストプラクティス](https://docs.aws.amazon.com/eks/latest/best-practices/hybrid-nodes-network-disconnection-best-practices.html)
* [Amazon S3向けAWS PrivateLink](https://docs.aws.amazon.com/AmazonS3/latest/userguide/privatelink-interface-endpoints.html)
* [AWS PrivateLink経由でのAWSサービスへのアクセス](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-access-aws-services.html)
* [Amazon ECR Public上のAmazon EKS Ciliumチャート](https://gallery.ecr.aws/eks/cilium/cilium): `1.18.13-1`は存在し、`1.18.13-0`は存在しない（`helm show chart oci://public.ecr.aws/eks/cilium/cilium --version`で検証）（2026-12-19にアクセス）
* [ハイブリッドノードゲートウェイ](10-hybrid-nodes-gateway.md)、[ネットワーク構成](02-network-configuration.md)、[ネットワーク分離のセキュリティレビュー](11-network-separation-security.md)
