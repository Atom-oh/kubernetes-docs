# AWS IPv6とVPC接続 パート3：VPC、ハイブリッド接続、サービス接続

> **最終更新日**: 2026年12月30日

このページでは、VPC間およびオンプレミスとの接続、プライベートエンドポイント、ロードバランサー、DNSに関するIPv6のサポート状況と制約を記録します。IPv4の設計については繰り返しません。[組織間VPC接続](05-cross-org-vpc-connectivity.md)と[WANおよびハイブリッド接続の設計](expert/07-wan-hybrid-connectivity.md)を参照してください。サポート状況は変わるため、[IPv6サポート一覧](https://docs.aws.amazon.com/vpc/latest/userguide/aws-ipv6-support.html)とリンク先のドキュメントを確認してください。CLIコマンドは**実行していない例**です。

![デュアルスタックVPCから他のVPC（ピアリング、Transit Gateway、Cloud WAN）、オンプレミス（VPN、Direct Connect）、サービス（VPCエンドポイント、PrivateLink）、クライアント（ELB、Route 53）へのIPv6経路。](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part3-0.svg)

## 1. 概要

| 接続 | IPv6 | 主な制約 |
|---|---|---|
| VPCピアリング | サポート（同一リージョンおよびリージョン間） | 両側にルートが必要。CIDRの重複は不可 |
| Transit Gateway | サポート | VPCアタッチメントのIPv6サポートはデフォルトで`disable` |
| Cloud WAN | サポート | VPCアタッチメントの`Ipv6Support`オプション |
| Site-to-Site VPN | サポート | Transit GatewayとCloud WANのみ。仮想プライベートゲートウェイは不可 |
| Direct Connect | サポート | VIFにIPv6 BGPセッションを追加。ピアアドレスはAWSが割り当て |
| インターフェイスエンドポイント | サービスがサポートする場合 | エンドポイントのIPアドレスタイプを選択 |
| ゲートウェイエンドポイント（S3、DynamoDB） | サポート | IPv6プレフィックスリストを使用できるのは、IPアドレスタイプが`ipv6`または`dualstack`の場合のみ |
| ALB / NLB / GWLB | デュアルスタック | Classic Load BalancerはVPC内でIPv6をサポートしない |
| Route 53 | AAAA、PTR、エイリアス、ヘルスチェック | 名前解決と到達可能性は別の問題 |

## 2. VPCピアリング

1つのピアリング接続でIPv4とIPv6の両方を転送できます。両方のVPCにIPv6 CIDRを関連付け、ピアのIPv6 CIDR宛てのルートをピアリング接続に追加します。IPv6ルートのみを追加すれば、IPv6のみの接続になります。

- IPv4またはIPv6のCIDRが重複していると、ピアリング接続を作成できません。**IPv6のみの利用を意図している場合でも、IPv4 CIDRが重複していれば作成できません。**
- 推移的なピアリングはサポートされません。
- ピアVPC内のAmazon DNSサーバーには問い合わせできません。

([VPCピアリングの制約](https://docs.aws.amazon.com/vpc/latest/peering/vpc-peering-basics.html))

## 3. Transit Gateway

[VPCアタッチメントのIPv6サポート](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-vpc-attachments.html)は、デフォルトで`disable`です。有効にすると、アタッチメントサブネット内のTransit Gateway ENIにIPv6アドレスが割り当てられ、ルート伝播を設定していれば、VPCのIPv6 CIDRがTransit Gatewayルートテーブルに伝播されます。

この設定は**パケットフィルターではありません**。無効のままでも静的IPv6ルートは作成でき、VPCのルートテーブルがIPv6トラフィックをTransit Gatewayに送信する場合は、トラフィックが流入する可能性があります。ルート、NACL、SGでブロックしてください。

```bash
# Example, not run
aws ec2 modify-transit-gateway-vpc-attachment \
  --transit-gateway-attachment-id tgw-attach-EXAMPLE --options Ipv6Support=enable
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block 2001:db8:2000::/56 --transit-gateway-id tgw-EXAMPLE
```

- アタッチメントサブネットにはIPv6 CIDRが必要です。また、IPv6のみのサブネットを使ってアタッチメントを作成することはできません（[VPCアタッチメント](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-vpc-attachments.html)）。
- 既存のアタッチメントにIPv6を追加した後は、IPv6サポート設定と、Transit Gateway ENIに実際にIPv6アドレスが割り当てられていることの両方を確認してください。常に自動で割り当てられるかどうかは確認できていません。
- Transit GatewayピアリングではIPv6ルーティングがサポートされ、ピアリングをまたぐルートは静的に設定します。
- Transit Gatewayは、VPCアタッチメントおよびConnectアタッチメントに流入するトラフィックに対してPacket Too Bigを生成します。VPN、Direct Connect、ピアリングの各アタッチメントではPMTUDをサポートしません（[クォータ](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html)）。

## 4. AWS Cloud WAN

Cloud WANはIPv4とIPv6をサポートします。VPCアタッチメントではIPv6のみのサブネットを使用できません（[VPCアタッチメント](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cloudwan-vpc-attachment.html)）。VPCアタッチメントの作成時に[`Ipv6Support`オプション](https://docs.aws.amazon.com/networkmanager/latest/APIReference/API_CreateVpcAttachment.html)を設定し、セグメントとVPCルートテーブルのIPv6ルートを確認してください。Connectアタッチメント内のCIDRなどの詳細については、[Cloud WANのドキュメント](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cloudwan-create-policy-version.html)を参照してください。このオプションを省略した場合のデフォルト値は確認できていません。

```bash
# Example, not run (you supply the variables)
aws networkmanager create-vpc-attachment --core-network-id core-network-EXAMPLE \
  --vpc-arn "$VPC_ARN" --subnet-arns "$SUBNET_ARN_A" "$SUBNET_ARN_C" \
  --options Ipv6Support=true
```

## 5. Site-to-Site VPN

VPNでは、トンネルの外側アドレスと内側のパケットそれぞれについて、IPバージョンを別々に選択します（[IPv4およびIPv6トラフィック](https://docs.aws.amazon.com/vpn/latest/s2svpn/ipv4-ipv6.html)）。

| 外側 / 内側 | 仮想プライベートゲートウェイ | Transit Gateway、Cloud WAN |
|---|---|---|
| IPv4 / IPv4 | はい | はい |
| IPv4 / IPv6 | いいえ | はい |
| IPv6 / IPv6 | いいえ | はい |
| IPv6 / IPv4 | いいえ | はい |

- 1つのVPN接続で、内側のIPv4とIPv6を**同時に転送することはできません**。両方が必要な場合は、接続を2つ作成してください。
- 既存の接続をIPv6に変更することはできません。新しい接続を作成してください。
- 外側アドレスにIPv6を使用する場合、カスタマーゲートウェイでは両方のトンネルにIPv6が必要です。プライベートIP VPNは外側アドレスのIPv6をサポートしません。
- Site-to-Site VPNはPMTUDをサポートしません（[制約](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPC_VPN.html)）。MSSクランプなどを使ってMTUに対処してください。
- [VPN FAQ](https://aws.amazon.com/vpn/faqs/)には、トンネルエンドポイントはIPv4のみという古い記述が残っています。この表はUser Guideに従っています。

## 6. Direct Connect

仮想インターフェイスには、IPv4とIPv6のBGPセッションをそれぞれ1つずつ設定できます。IPv6ピアアドレスは指定できません。AWSが`/125`を割り当てます。マルチプロトコルBGPはサポートされないため、アドレスファミリーごとに別のセッションが必要です（[BGPピアの追加](https://docs.aws.amazon.com/directconnect/latest/UserGuide/add-peer-to-vif.html)）。

```bash
# Example, not run: no addresses are given for an IPv6 peer
aws directconnect create-bgp-peer --virtual-interface-id dxvif-EXAMPLE \
  --new-bgp-peer asn=65010,addressFamily=ipv6
```

プレフィックスのクォータとVIF設計については、[WANの章](expert/07-wan-hybrid-connectivity.md)を参照してください。IPv6 BGPセッションを片方の経路だけに作成して、IPv4の冗長性が失われていないか確認してください。

## 7. VPCエンドポイントとPrivateLink

[インターフェイスエンドポイント](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-access-aws-services.html)のIPアドレスタイプは、サービスのサポート状況とサブネットに適合している必要があります。

| IPアドレスタイプ | 使用できる条件 |
|---|---|
| `ipv4` | 選択したすべてのサブネットにIPv4がある |
| `ipv6` | 選択したすべてのサブネットがIPv6のみ |
| `dualstack` | 選択したすべてのサブネットにIPv4とIPv6がある |

- サービスによっては、PrivateLinkエンドポイントではIPv6をサポートしていても、パブリックエンドポイントではサポートしていない場合や、その逆の場合があります。サービスごとに確認してください。
- エンドポイントENIのIPv6アドレスにはインターネットから到達できません（`denyAllIgwTraffic`）。
- DNSレコードのIPタイプによって、A、AAAA、またはその両方のどれが返されるかが決まります。
- [ゲートウェイエンドポイント](https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-endpoints.html)は、IPアドレスタイプに応じたプレフィックスリストのルートを追加します。IPv6ルートが追加されるのは、`ipv6`（選択したすべてのサブネットがIPv6のみ）または`dualstack`（すべてのサブネットにIPv4とIPv6がある）の場合です。IPv6レコードを取得するには、`s3.dualstack.<region>.amazonaws.com`などのデュアルスタックエンドポイントを使用するか、DNSレコードのIPタイプを設定してください。IPv4のみのゲートウェイエンドポイントでは、AAAAアドレス宛てのトラフィックはそのエンドポイントを使用しません。DynamoDBのDNSレコードのIPタイプは変更できません。
- IPv6を受け入れるには、**提供するエンドポイントサービス**のNLBがデュアルスタックである必要があります。ターゲットはIPv4のままでもかまいません（[エンドポイントサービスの設定](https://docs.aws.amazon.com/vpc/latest/privatelink/configure-endpoint-service.html)）。

## 8. Elastic Load Balancing

クライアントからロードバランサーへの接続（ロードバランサーのIPアドレスタイプ）と、ロードバランサーからターゲットへの接続（ターゲットグループのIPアドレスタイプ）は別々に選択します（[ELBの仕組み](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html)）。

| ロードバランサー | `ipv4` | `dualstack` | `dualstack-without-public-ipv4` |
|---|---|---|---|
| ALB | はい | はい | はい（internalスキームでは不可） |
| NLB | はい | はい | いいえ |
| GWLB | はい | はい | いいえ |
| Classic | はい | いいえ（VPC内） | いいえ |

- `ipv6`ターゲットグループには、デュアルスタックのロードバランサーとIPv6ターゲットが必要です。IPv4ターゲットグループを維持すれば、バックエンドを変更せずにクライアントへIPv6を提供できます。ただし、デュアルスタックロードバランサー上のUDPリスナーではIPv4ターゲットグループを使用できません（[NLBターゲットグループ](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-target-groups.html)）。また、NLBがIPv6クライアントからIPv4ターゲットへ転送する場合、ターゲットに見えるのはクライアントアドレスではなくNLBのプライベートIPです（[属性](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/edit-target-group-attributes.html)）。
- デュアルスタックNLBでUDPリスナーを使用するには、IPv6ソースNATプレフィックスの設定が必要です（[NLBの作成](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/create-network-load-balancer.html)）。
- ロードバランサーのセキュリティグループにIPv6のインバウンドルールがない場合、IPv6クライアントのみ接続に失敗します。内部ロードバランサーでは、送信元としてVPCまたはオンプレミスのIPv6プレフィックスを使用してください。
- インターネットゲートウェイから内部デュアルスタックロードバランサーへのアクセスはブロックされます。ピアリング、Transit Gateway、Direct Connect、VPN経由の経路はブロックされません。
- クライアントアドレスは`X-Forwarded-For`にIPv6として表示されるため、アプリケーションのIP解析とレート制限キーを確認してください。

```bash
# Example, not run: make an internal ALB dualstack
aws elbv2 set-ip-address-type --load-balancer-arn "$INTERNAL_ALB_ARN" \
  --ip-address-type dualstack
```

## 9. Route 53

- IPv4とIPv6の両方を提供するターゲットには、`A`レコードと`AAAA`レコードの両方が必要です。ELBの場合は、エイリアス`A`レコードとエイリアス`AAAA`レコードを作成してください。
- `ip6.arpa`配下に、ニブル単位の逆引き`PTR`レコードを作成してください。ヘルスチェックでは、IPアドレスで指定したIPv6エンドポイントをテストできます。ドメイン名で指定したヘルスチェックはIPv4のみを使用します（[Route 53 FAQ](https://aws.amazon.com/route53/faqs/)）。
- [Route 53 Resolverエンドポイント](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-dual-stack-and-ipv6-only-support-for-amazon-route-53-resolver-endpoints/)はデュアルスタックとIPv6のみをサポートします。オンプレミスネットワークがIPv6のみの場合は、エンドポイントのIPバージョンとファイアウォールを確認してください。
- DNS64は[パート2](09-aws-ipv6-vpc-part2.md)で説明したサブネットの設定です。AAAAレコードが返されても、経路が開いているとは限りません。クライアントがAAAAを優先する場合、IPv6ルートやSGルールがないと、IPv4では発生しなかった遅延や失敗が起きます。

## 確認問題

[パート3のクイズ](../quizzes/networking/09-aws-ipv6-vpc-part3-quiz.md)

前へ：[パート2](09-aws-ipv6-vpc-part2.md) · 次へ：[パート4：EKS IPv6](09-aws-ipv6-vpc-part4.md)
