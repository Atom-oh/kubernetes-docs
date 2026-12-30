# Route 53 解決済み IP 検証による Network Firewall の SNI スプーフィング対策

> **re:Invent 2026 シリーズ · 第14回**\
> **テスト環境**: ソウルリージョン、AWS Network Firewall（厳密な順序、Classic ポリシー）、AWS CLI 2.44.8、`jq`、Amazon Linux 2023（arm64）\
> **測定日**: 2026年12月27日\
> **最終更新日**: 2026年12月28日

ドメインベースのアウトバウンドファイアウォールは、通常、TLS ClientHello の SNI を確認します。SNI はクライアントが書き込むため、**宛先 IP とは結び付いていません。** この記事では、[Route 53 解決済み IP 検証](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html)（[2026年10月](https://aws.amazon.com/about-aws/whats-new/2026/10/network-firewall-route-53-ip-validation/)）を使ってこの隔たりを縮める方法、正当な接続が遮断される場合、そして残る課題を説明します。

## 1. 2つの検査ポイント

VPC Resolver が返した IP が記録され、ファイアウォールは宛先 IP をその記録と照合します。

```mermaid
flowchart TB
    D[DNS lookup] -->|record answered IPs| R[(lookup records)]
    S[SYN] --> P{policy check<br/>was this IP ever resolved}
    P --> H[ClientHello] --> Q{rule condition<br/>SNI, and IP resolved<br/>for that name}
    R -.-> P
    R -.-> Q
```

| 設定 | 確認事項 |
|---|---|
| ポリシー `Route53ResolvedIPValidation` | **いずれかの名前**で解決されたか？ |
| ルール `aws_route_53_resolved_domain` | **この名前**で解決されたか？（ポリシー設定が必要） |

```json
"Route53ResolvedIPValidation": {
  "Action": "REJECT",
  "DNSFirewallRuleGroupId": "<rule-group-id>",
  "DNSExpiryExceptionPolicy": "CONTINUE"
}
```

```text
pass tls $HOME_NET any -> any 443 (tls.sni; content:"example.com"; nocase; startswith; endswith; aws_route_53_resolved_domain:"example.com"; flow:to_server,established; sid:20;)
```

ドメインリストのルールグループでは、`"TargetTypes": ["TLS_SNI", "AWS_ROUTE_53_RESOLVED_DOMAIN"]` を使用します。DNS Firewall ルールグループは名前解決の記録を渡すためだけの経路です。空でもかまいませんが、VPC に関連付ける必要があります。

## 2. 結果

別のサーバーに接続しながら、許可されたドメインに SNI を設定した場合（60回試行）。

| 構成 | 成功 |
|---|---|
| SNI のみ | 60/60 |
| SNI + ポリシーチェック、接続先の名前は一度も解決されていない | 0/30 |
| SNI + ポリシーチェック、接続先の実際の名前を一度解決した後 | **30/30** |
| SNI + ルール内の名前条件 | 0/60 |

ポリシーチェック単独では、**IP をハードコードした接続**に対する防御になります。SNI スプーフィングを阻止するのは名前条件ルールです。SNI を使わず IP 条件だけを使うと、同じ IP を共有する他の名前（CDN など）も通過します。名前解決の記録は、ルールグループに関連付けられたすべての VPC 間で[共有](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html)されます。アラートログの `route53_resolved_ip: true` は「何らかの名前で解決された」という意味であり、「正当な接続」という意味ではありません。`REJECT` を指定すると、TLS 以外でも、名前解決されたことのない IP への接続は拒否されます。通過ルールがあるにもかかわらず、`8.8.8.8` への UDP 53 クエリがブロックされました。

## 3. 遮断される正当な接続

| 状況 | 結果 | 対処 |
|---|---|---|
| 有効化する前に IP が解決されていた | 15/15 がブロック | まず `ALERT` を有効にして記録を作成する |
| 別の Resolver（`8.8.8.8`）から取得した S3 IP | 24/50 がブロック（断続的） | VPC のデフォルト DNS を使用する |
| ファイアウォールとは異なる AZ にあるサーバー | 20/20 がブロック | AZ ごとにファイアウォールエンドポイントを用意する（記録は AZ ごと） |
| CNAME のターゲットだけをルールに記載 | 10/10 がブロック | **プログラムが問い合わせる名前**を記載する |

これらの条件は失敗を引き起こすために選んだものであり、本番環境での誤検知率を示すものではありません。S3 のように IP が頻繁に変わるサービスでは、名前解決の直後の接続や、`CONTINUE` のもとで TTL 経過後も3時間 IP を再利用する接続はブロックされませんでした（原因は特定できていません）。

## 4. 残る課題

- **許可ドメインを利用する他のテナント**: 許可された S3 エンドポイントを通じて他者のバケットにリクエストすると、S3 に到達します。[S3 VPC エンドポイントポリシー](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html)など、バケットやアカウントを考慮した制御を使用してください。
- **ECH（Encrypted Client Hello）**: 平文の SNI はプロバイダーの外側の名前なので、これを許可すると、その後にどのサイトへ接続するかが隠されます。外側の名前を許可リストに追加しないでください。管理対象のサーバーとブラウザーでは ECH を無効にしてください。
- 外部 DNS と DoH へのアウトバウンド通信をブロックし、[DNS 許可リスト](./26-dns-exfiltration-firewall.md)と組み合わせてください。

## 5. 導入手順

現行の AWS CLI を使用してください。古いバージョン（2.35.11）はこの設定を認識せず、`update-firewall-policy` はポリシー全体を上書きするため、この設定が消去される可能性があります。IaC ツールの対応状況も確認してください。

1. **事前確認**: FLOW および ALERT ログ、ポリシーとルールグループが共有されているか（`NumberOfAssociations`）、名前解決を行うすべての VPC。最初に有効化または無効化するときに[エンジンが再起動する場合があります](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-policy-setting.html)。既存のフローには[`StreamExceptionPolicy`](https://docs.aws.amazon.com/network-firewall/latest/developerguide/stream-exception-policy.html)（API のデフォルトは `DROP`）が適用されるため、メンテナンス時間帯に実施してください。厳密な順序では、デフォルトアクションとして drop と alert が必要です。
2. 空の DNS Firewall ルールグループを VPC に関連付けます（DNS Firewall が応答しない場合、[名前解決はデフォルトでブロックされます](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-vpc-configuration.html)）。
3. ポリシーを `ALERT` に設定し、[約24時間観察します](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-recommendations.html)。

```bash
# destinations never resolved = sources to fix
find fwlogs -path '*flow*' -name '*.gz' -exec zcat {} + \
  | jq -r '.event | select(.netflow.route53_resolved_ip == false)
      | [.src_ip, .dest_ip, .dest_port, .proto] | @tsv' | sort | uniq -c | sort -rn
```

4. まず CloudWatch の `DnsAzUnavailableFlows` が 0 であることを確認します。未対応の AZ では、ポリシーが `ALERT` の場合でも名前ルールによってトラフィックが破棄されます。その後、ルールに名前条件を追加します。**ポリシーが `ALERT` の場合でも、ルールは直ちにブロックします。**
5. ポリシーを `REJECT` に切り替え、実際の接続で検証します。変更後数秒間は、以前の動作が混在する場合があります。
6. ロールバックするには、**先にルールの名前条件を削除し**、その後で設定を削除します。

`BypassDestinationValidationIPRanges`（検証を省略する宛先）と `SourceIPRanges`（検査する送信元）は意味が逆です。また、`SourceIPRanges: []` は[何も検査しません](https://docs.aws.amazon.com/network-firewall/latest/APIReference/API_Route53ResolvedIPValidation.html)（設定の保存のみ確認済み）。`SourceIPRanges` を省略すると、ファイアウォールの VPC とアタッチされた VPC の CIDR だけが検証されるため、中央の Transit Gateway ファイアウォールでは、すべてのクライアント範囲とファイアウォール自身の範囲を列挙する必要があります。`DnsUnresolvedFlows` に対してアラームを設定してください。ポリシーチェックによって SYN 時点でブロックされた接続はアラートログに残らず、フローログの出力には10分以上かかることがありました。読み取り専用の[`check-egress.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/sni-spoofing-egress)は、名前だけを信頼しているルールを検出します。

## 6. 運用例

re:Invent 2026 の[SEC364](https://youtu.be/N22qT-aULaE)で Coupang は、複数のアカウントからのアウトバウンド通信を Transit Gateway 経由で検査用 VPC に集約する構成、ドメイン許可ルールとデフォルト拒否、`alert` と `pass` の組み合わせ、PR と CI/CD を使った許可リクエストの自動化について説明しました。ドキュメントによると、中央集約型の構成で AZ 情報を通過させるには、[ファイアウォールを Transit Gateway にアタッチする必要があります](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html)（未検証。これは同社の構成を再現したものではありません）。

## コストと制限

この機能に追加料金はかかりません。ソウルリージョンでのファイアウォール料金は、エンドポイント時間あたり 0.395 USD、GB あたり 0.065 USD です（[料金](https://aws.amazon.com/network-firewall/pricing/)、2026年12月27日確認）。記録の有効期限切れ時の動作、DoH、中央集約型の構成、IPv6/QUIC、Next Generation ポリシー、本番環境での誤検知率は検証していません。

## 参考資料

- [元記事（韓国語）](https://blog.atomai.click/sni-spoofing-egress/) · [生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/sni-spoofing-egress)
- [AWS Security Blog](https://aws.amazon.com/blogs/security/introducing-route-53-resolved-ip-validation-for-aws-network-firewall/) · [トラブルシューティング](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-troubleshooting.html) · [SNI、RFC 6066](https://www.rfc-editor.org/rfc/rfc6066#section-3)
- [DNS データ流出のブロック](./26-dns-exfiltration-firewall.md) · [クイズ](../quizzes/security/27-sni-egress-control-quiz.md)
