# AWS IPv6 と VPC 接続性 第 2 部: VPC の IPv6

> **最終更新日**: 2026年12月30日

このページでは、VPC に IPv6 を追加する際のサブネットの種類、アドレスの取得元、ルーティング、IPv4 専用の宛先へのアクセス、アクセス制御について説明します。最後のセクションは、セキュリティチーム向けのチェックリストです。プロトコルの基本については[第 1 部](09-aws-ipv6-vpc-part1.md)を参照してください。CLI コマンドは**実行していない例**です。

## 1. サブネットの種類

VPC には IPv4 CIDR が必須で、VPC レベルで IPv4 を無効にはできません。IPv6 はその VPC に追加します。VPC 内の各サブネットは、次の 3 種類のいずれかです。

| 種類 | アドレス | 要件 |
|---|---|---|
| IPv4 専用 | IPv4 | 従来の構成 |
| デュアルスタック | IPv4 + IPv6 | プロトコルは独立しているため、それぞれについてルート、SG、NACL を設定する |
| IPv6 専用 | IPv6 | EC2 Nitro インスタンスのみ。OS と AMI は、VPC の IPv4 アドレスがなくても動作する必要がある |

CIDR のサイズに関するルール（[VPC CIDR ブロック](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-cidr-blocks.html)、[サブネット CIDR ブロック](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html)）:

- VPC: 最大 5 つの IPv6 CIDR を設定でき、サイズは `/44`～`/60`、4 ビット刻みです。
- サブネット: `/44`～`/64`、4 ビット刻みです。
- サブネット CIDR の**先頭 4 つと末尾の**アドレスは使用できません。`<subnet prefix>::1`（例: `2001:db8:1234:1a00::1`）は VPC ルーターで、EUI-64 リンクローカルアドレスおよび `fe80:ec2::1` からも到達できます。

IPv6 専用サブネットのインスタンスにも IPv4 リンクローカルアドレス（`169.254.0.0/16`）が割り当てられ、VPC 内サービスの IPv4 リンクローカルエンドポイントを利用できます（[サブネット](https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html)）。Nitro インスタンスでは、以下の ULA エンドポイントも利用できます。

| サービス | IPv6 アドレス | 注記 |
|---|---|---|
| Instance Metadata Service | `fd00:ec2::254` | インスタンスで IMDS IPv6 エンドポイントを有効にします（実行中のインスタンスでは `--http-protocol-ipv6 enabled`、起動時には `HttpProtocolIpv6=enabled`）（[新規インスタンス](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-new-instances.html)、[既存のインスタンス](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-existing-instances.html)） |
| Route 53 Resolver | `fd00:ec2::253` | Nitro インスタンス |
| Amazon Time Sync Service | `fd00:ec2::123` | Nitro インスタンス（[ドキュメント](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configure-ec2-ntp.html)） |

IPv6 を使用するには、VPC とサブネットに IPv6 CIDR が必要です。また、サブネットでアドレスを自動割り当てするか、起動時または ENI 上でアドレスを指定する必要があります。アドレスは停止と起動の後も保持され、インスタンスを終了すると解放されます（[EC2 の IP アドレス指定](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-instance-addressing.html)）。

## 2. アドレスの取得元: Amazon 提供、BYOIP、IPAM

AWS では、AWS がインターネットにアドバタイズできるアドレスを**パブリック IPv6**、アドバタイズされず、アドバタイズもできないアドレスを**プライベート IPv6**と呼びます（[IP アドレス指定](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-ip-addressing.html)）。これは RFC の GUA/ULA の区分とは異なります。GUA もプライベートとして使用できます。

| 取得元 | パブリック/プライベート | 特徴 |
|---|---|---|
| Amazon 提供 | パブリック | VPC に要求すると `/56` が割り当てられます。範囲は選択できず、関連付けを解除した後に同じ範囲が再び割り当てられるとは限りません |
| IPAM 内の Amazon 所有プール | パブリック | 複数の VPC で共有するプール内の連続した CIDR。[VPC FAQ](https://aws.amazon.com/vpc/faqs/) によると、割り当ては `/52` 単位で開始されます |
| BYOIPv6 | パブリックまたはプライベート | 独自のプレフィックスを持ち込みます。パブリックにアドバタイズ可能なプールは `/48` より小さい範囲を受け付けず、ROA が必要です。アドバタイズ不可のプールは `/60` まで受け付けます（[EC2 BYOIP](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-byoip.html)） |
| IPAM プライベート IPv6 | プライベート | ULA または独自の GUA。IPAM 経由でのみ使用でき、料金はかかりません |

アドバタイズ不可の BYOIP の最小サイズについては、ドキュメント間で記述が異なります。EC2 User Guide では `/60` とされていますが、API リファレンスと（歴史的な資料である）[IPv6 on AWS ホワイトペーパー](https://docs.aws.amazon.com/pdfs/whitepapers/latest/ipv6-on-aws/ipv6-on-aws.pdf)では `/56` とされています。プロビジョニングの前に確認してください。

プライベート IPv6 の制約:

- ULA の範囲は `fd80::/9` 内の `/9`～`/60` です。`fd00::/16` は Amazon が予約しています。
- 自分が所有していない GUA をプライベートアドレスとして使用することはできません。また、プライベート GUA のプロビジョニングは IPAM で有効にする必要があります。
- プライベートアドレスは、インターネットゲートウェイや Egress-only Internet Gateway があってもインターネットに到達できません。IGW の境界で破棄されます。インターネットアクセスには、パブリック IPv6 を持つリソースを経由する必要があります。

## 3. ルートテーブルとゲートウェイ

VPC に IPv6 CIDR を関連付けると、その CIDR に対する `local` ルートが作成されます。それ以外のルートは自分で追加します。IPv4 と IPv6 のルートは別々です。

![パブリックなデュアルスタックサブネットは ::/0 をインターネットゲートウェイに送信し、プライベートなデュアルスタックサブネットは ::/0 を Egress-only Internet Gateway に送信します。IPv6 専用サブネットは ::/0 を Egress-only Internet Gateway に、64:ff9b::/96 をパブリックサブネット内の NAT gateway に送信します。](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part2-0.svg)

| 宛先 | ターゲット | 意味 |
|---|---|---|
| `2001:db8:1234:1a00::/56` | `local` | VPC 内 |
| `::/0` | Internet Gateway | 双方向。インターネット側から接続を開始できる |
| `::/0` | Egress-only Internet Gateway | VPC から開始した接続と、その応答 |
| `64:ff9b::/96` | NAT Gateway | NAT64 |

IPv6 ではインターネットゲートウェイはアドレスを変換しません。インターネットからはインスタンスのアドレスが見えます。そのため、パブリックサブネットとプライベートサブネットを分けるのはアドレスの形式ではなく、**ルートのターゲット**です。実際のアクセス可否は SG と NACL で決まります。

### Egress-only Internet Gateway

[ Egress-only Internet Gateway](https://docs.aws.amazon.com/vpc/latest/userguide/egress-only-internet-gateway.html) は IPv6 専用で、ステートフルです。インターネット側から開始される IPv6 接続をブロックします。セキュリティグループをアタッチすることはできません。トラフィックはサブネットの NACL で制御してください。ゲートウェイ自体は無料ですが、データ転送には料金がかかります。IPv4 で相当するものは NAT Gateway です。

```bash
# Example, not run
aws ec2 create-egress-only-internet-gateway --vpc-id vpc-EXAMPLE
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block ::/0 \
  --egress-only-internet-gateway-id eigw-EXAMPLE
```

## 4. NAT64 と DNS64

IPv6 専用のワークロードが IPv4 専用の宛先に到達するには、2 つの機能を組み合わせます（[DNS64 と NAT64](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-nat64-dns64.html)）。

1. **DNS64**: サブネットの設定です。名前に AAAA レコードがあればそのまま返します。ない場合は、Route 53 Resolver が IPv4 アドレスの前に `64:ff9b::/96` を付けて AAAA レコードを合成します。例: `192.0.2.10` → `64:ff9b::c000:20a`。
2. **NAT64**: NAT Gateway に組み込まれており、有効化の操作は不要です。`64:ff9b::/96` 宛てのパケットは、送信元に NAT Gateway の IPv4 アドレスを使い、宛先には末尾 32 ビットを IPv4 アドレスとして使います。NAT Gateway のサブネットはデュアルスタックである必要はありません。

```bash
# Example, not run
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block 64:ff9b::/96 --nat-gateway-id nat-EXAMPLE
aws ec2 modify-subnet-attribute --subnet-id subnet-EXAMPLE --enable-dns64
```

注意点:

- DNS64 はサブネット内の**すべてのリソース**に適用されます。
- IPv4 アドレスを直接指定した URL（`http://192.0.2.10/`）は DNS を経由しないため、アドレスは合成されず、接続に失敗します。
- 独自の DNS リゾルバーを使用する場合、そのリゾルバーで DNS64 を実行する必要があります（[RFC 6147](https://www.rfc-editor.org/rfc/rfc6147)）。
- オンプレミスの IPv4 宛先には、Route 53 Resolver のアウトバウンドエンドポイントと NAT Gateway 経由の経路（プライベート NAT を含む）を使用します。
- NAT64 を使用するサブネットの SG と NACL で、`64:ff9b::/96` 宛てのトラフィックを許可する必要があります（[DNS64 と NAT64](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-nat64-dns64.html)）。
- NAT Gateway には時間単位の料金と処理料金がかかります。IPv6 対応の宛先には Egress-only Internet Gateway または VPC endpoint 経由で直接アクセスすることで、NAT の処理を回避できます。

## 5. セキュリティグループと NACL

ルールは IP バージョンごとに評価されます。`0.0.0.0/0` のルールでは IPv6 は許可されず、`::/0` のルールでは IPv4 は許可されません。

| オブジェクト | IPv6 CIDR を持つ VPC でのデフォルト |
|---|---|
| デフォルトのセキュリティグループ | `::/0` に対する全許可のアウトバウンドルールが追加されます。新しいセキュリティグループも、デフォルトですべてのアウトバウンドトラフィックを許可します |
| デフォルト NACL | すでにルールを変更している方向（インバウンドまたはアウトバウンド）を除き、インバウンドとアウトバウンドに `::/0` の許可ルールが追加されます |
| カスタム NACL | 何も追加されません。IPv6 ルールは自分で設定してください |

（[デフォルトのセキュリティグループ](https://docs.aws.amazon.com/vpc/latest/userguide/default-security-group.html)、[デフォルトのネットワーク ACL](https://docs.aws.amazon.com/vpc/latest/userguide/default-network-acl.html)）

### ICMPv6

- **NACL** はステートレスなので、ICMPv6（プロトコル 58）のルールが必要です。少なくとも Packet Too Big（タイプ 2）をインバウンドとアウトバウンドの両方で許可してください。制限の厳しいカスタム NACL では、応答に使うエフェメラルポートとともに、このルールも見落としがちです。AWS の[PMTUD と NACL のページ](https://docs.aws.amazon.com/vpc/latest/userguide/path_mtu_discovery.html)では、IPv4 の例だけを使ってルールの手順を示しています。
- **セキュリティグループ**: [EC2 の MTU ページ](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html)によると、接続が自動追跡される場合（NAT Gateway、ロードバランサー、Egress-only Internet Gateway など）、追跡されない場合、またはインバウンド ICMP が許可されている場合には、PMTUD の応答を受信できます。明示的なルールが必要な場合は、VPC CIDR やオンプレミスのプレフィックスなど、範囲を絞った送信元を指定してください。セキュリティグループで `::/0` を許可しないでください。Egress-only Internet Gateway の自動追跡については[接続追跡のページ](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-connection-tracking.html)に記載されています。このページでは、ロードバランサーとして Network Load Balancer も挙げられています。
- SG と NACL は、Amazon DNS、DHCP、インスタンスメタデータ、Amazon Time Sync Service、および VPC ルーターが使用する予約済みアドレスとの間のトラフィックをフィルタリングしません（[セキュリティグループ](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html)、[ネットワーク ACL](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html)）。これらのページには「DHCP」と記載されており、DHCPv6 は明記されていません。NDP にどのように適用されるかは確認できていません。

## 6. セキュリティチェック（ブルーチーム）

IPv4 用に書かれた制御には、IPv6 を有効にした時点で抜け穴が生じます。以下のクエリコマンドは、読み取り専用の未実行例です。

### 6.1 `::/0` のルート

```bash
aws ec2 describe-route-tables \
  --query "RouteTables[].{id:RouteTableId,r:Routes[?DestinationIpv6CidrBlock=='::/0']}[?length(r)>\`0\`]" \
  --output json
```

- ターゲットが `igw-` なら、そのサブネットへインターネットから接続する経路があります。サブネットがパブリックであるべきか確認してください。
- プライベートサブネットの `::/0` は通常 `eigw-` をターゲットにします。Transit Gateway やファイアウォールエンドポイント経由で送信する場合は、ターゲットが意図したものか確認してください。
- IPv4 では NAT のみを使用していたプライベートサブネットに IPv6 を追加する際は、そのサブネットがパブリック用のルートテーブルに関連付けられていないことを確認してください。
- `2000::/3` など、ほかの広範なプレフィックスを IGW に向けるルートも同じ効果があります。

### 6.2 セキュリティグループの `::/0`

```bash
aws ec2 describe-security-group-rules \
  --query 'SecurityGroupRules[?IsEgress==`false` && CidrIpv6==`"::/0"`].[GroupId,IpProtocol,FromPort,ToPort]' \
  --output table
```

- インバウンドの `::/0` は検出事項です。`0.0.0.0/0` だけを確認するルール（カスタム AWS Config ルール、IaC スキャナーのポリシーなど）では、IPv6 を見落とす可能性があります。
- プレフィックスリスト内の IPv6 CIDR と、`/1` など非常に広いプレフィックスも確認してください。
- アウトバウンドの `::/0` はデフォルトです。データ流出を制御する必要があるワークロードでは、アウトバウンドを制限してください。

### 6.3 IPv6 アドレスを持つリソース

```bash
aws ec2 describe-subnets \
  --query 'Subnets[?length(Ipv6CidrBlockAssociationSet)>`0`].[SubnetId,VpcId,AssignIpv6AddressOnCreation]' --output table
aws ec2 describe-network-interfaces \
  --query 'NetworkInterfaces[?length(Ipv6Addresses)>`0` || Ipv6Prefixes].[NetworkInterfaceId,InterfaceType,SubnetId]' \
  --output table
```

- `[::]` にバインドされたサービスは、IPv6 経由でも公開されています。管理ポートのリッスンアドレスを確認してください。
- 内部 ALB と NLB では、`ipv6.deny_all_igw_traffic` のデフォルト値は `true` です。この設定は、ピアリング、Transit Gateway、Direct Connect、VPN 経由のトラフィックをブロックしません。
- [VPC Block Public Access](https://aws.amazon.com/blogs/networking-and-content-delivery/best-practices-for-securing-your-ipv6-infrastructure-on-aws-using-vpc-block-public-access/) は、双方向モードまたはインバウンドのみのモードで、ルートや SG の設定にかかわらず、インターネットゲートウェイと Egress-only Internet Gateway 経由のトラフィックをブロックします。

### 6.4 Egress-only Internet Gateway

```bash
aws ec2 describe-egress-only-internet-gateways \
  --query 'EgressOnlyInternetGateways[].[EgressOnlyInternetGatewayId,Attachments[0].VpcId]' \
  --output table
```

- Egress-only がブロックするのは**インバウンドから開始される接続**のみです。アウトバウンドの宛先は制限しません。ドメイン単位でアウトバウンドを制御するには、[AWS Network Firewall](https://docs.aws.amazon.com/network-firewall/latest/developerguide/what-is-aws-network-firewall.html) またはプロキシが必要です。
- IPv6 アドレスは NAT の背後に隠れないため、外部のログにワークロードのアドレスが記録されます。

### 6.5 VPC Flow Logs

ENI に複数のアドレスがある場合、デフォルト（バージョン 2）形式の `dstaddr` は元のパケットアドレスと異なることがあります。現在のドキュメントでは、セカンダリ IPv4 アドレスについてこの動作が説明されていますが、セカンダリ IPv6 での動作は確認できていません。元のアドレスを保持するには、カスタム形式の `pkt-srcaddr`/`pkt-dstaddr` を使用してください（[Flow log のレコード](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html)、[制限事項](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs-limitations.html)）。Flow Logs には、Amazon DNS、DHCP、デフォルト VPC ルーター、および一部のほかの宛先へのトラフィックは記録されません。

| フィールド | IPv6 で重要な理由 |
|---|---|
| `type` | `IPv4` / `IPv6` / `EFA` |
| `pkt-srcaddr`, `pkt-dstaddr` | 元のパケットアドレス（Pods、NAT） |
| `protocol` | `58` は ICMPv6 |
| `flow-direction` | インターフェイスから見た `ingress` / `egress` |
| `traffic-path` | アウトバウンドの経路（IGW、ピアリングなど） |
| `action` | `ACCEPT` / `REJECT` |
| `tcp-flags` | 接続を開始した側（SYN=2、SYN-ACK=18） |

```bash
# Example, not run
aws ec2 create-flow-logs --resource-type VPC --resource-ids vpc-EXAMPLE \
  --traffic-type ALL --log-destination-type cloud-watch-logs \
  --log-group-name /vpc/flowlogs/example --deliver-logs-permission-arn "$FLOW_LOG_ROLE_ARN" \
  --log-format '${version} ${interface-id} ${type} ${srcaddr} ${dstaddr} ${pkt-srcaddr} ${pkt-dstaddr} ${srcport} ${dstport} ${protocol} ${tcp-flags} ${flow-direction} ${traffic-path} ${action} ${start} ${end} ${log-status}'
```

以下のレコードは説明用に作成したもので、実際のログではありません。外部アドレスからの TCP 22 の SYN が拒否されたケースを示しています。

```text
5 eni-EXAMPLE IPv6 2001:db8:ffff::9 2001:db8:1234:1a01::15 2001:db8:ffff::9 2001:db8:1234:1a01::15 50122 22 6 2 ingress - REJECT 1798600000 1798600060 OK
```

### 6.6 その他の抜け穴

- AWS WAF では IPv4 と IPv6 の IP セットは別々です。IP セットに `0.0.0.0/0` や `::/0` は含められません。
- IPv4 の範囲だけを列挙した IAM の `aws:SourceIp` 条件は、IPv6 リクエストに対して異なる動作をします。
- SIEM の検知、許可リスト、オンプレミスのファイアウォールが IPv6 アドレスを解析し、正規化できることを確認してください。

## 確認問題

[第 2 部のクイズ](../quizzes/networking/09-aws-ipv6-vpc-part2-quiz.md)

前へ: [第 1 部](09-aws-ipv6-vpc-part1.md) · 次へ: [第 3 部: 接続性](09-aws-ipv6-vpc-part3.md)
