# DNSルックアップを介したデータ流出のブロックと検知

> **re:Invent 2026 シリーズ · 第13回**\
> **テスト環境**: ソウルリージョン、Route 53 Resolver DNS Firewall（Advanced を含む）、Resolver クエリログ\
> **測定日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

インターネットへのアクセスを無効にしたサーバーでも、VPC のデフォルト DNS（[Route 53 VPC Resolver](https://docs.aws.amazon.com/vpc/latest/userguide/AmazonDNS-concepts.html)）へのルックアップは、セキュリティグループやネットワーク ACL によってフィルタリングされません。問い合わせる名前の先頭のラベルに含めたデータは、そのドメインの権威 DNS サーバーに届きます（DNS トンネリング）。この記事では、[DNS Firewall](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-overview.html) を使ってこの経路をブロックし、監視する方法と、その制約を説明します。回避条件については扱いません。

## 1. 残る経路

VPC 内で許可されている送信ルールが 443 のみのサーバーでは、`https://example.com` と `dig @1.1.1.1` はタイムアウトしましたが、VPC のデフォルト DNS を介したルックアップには応答があり、新たに作成した架空の名前に対する `NXDOMAIN` は、**ドメイン所有者の DNS サーバーに届いていました**。

| 経路 | すべての送信を許可 | VPC 内部の 443 のみ |
|---|---|---|
| VPC デフォルト DNS | 動作する | **動作する** |
| Web（443） | 動作する | ブロック |
| 外部リゾルバーへの直接接続（53） | 動作する | ブロック |
| DoH（443） | 動作する | ブロック |

## 2. 4つのレイヤー

```mermaid
flowchart LR
    A[1 restrict egress<br/>external DNS and DoH] --> B[2 domain allow list]
    B --> C[3 Advanced detection]
    C --> D[4 query log analysis]
```

### 1. ほかの経路を閉じる

DNS Firewall が検査するのは、VPC のデフォルト DNS へのクエリだけです。セキュリティグループでポート 53 を許可しないでください。DoH は 443 を使うため、宛先を絞り込むか、[Network Firewall](./27-sni-egress-control.md) でフィルタリングします。

### 2. 許可リスト

拒否リストでブロックできるのは、リストに記載したものだけです。許可リストを使うと、見慣れないドメインはすべてブロックされますが、**許可したドメイン配下の名前は引き続き通過する**ため、エントリーの範囲を狭く保ってください。

```text
wide:    *.partner.example      # you do not know who receives lookups under it
narrow:  api.partner.example    # only names actually used
```

- リストルールはプライベートホストゾーンの名前にも適用されるため、SSM、STS、S3 などの内部名や AWS エンドポイントも含めてください。
- デフォルトでは CNAME の転送先も検査されるため、[それらもリストに含める必要があります](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-rule-settings.html)。
- 使用しているドメインがわからない場合は、[Automated Allowlists](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/firewall-advanced-automated-allowlists.html)（[2026年11月](https://aws.amazon.com/about-aws/whats-new/2026/11/route-53-dns-firewall-auto-allowlists/)）で候補を生成できます（Advanced の料金が発生し、未テスト）。

### 3. Advanced の検知とルールの順序

Advanced のトンネリング検知と DGA 検知には、信頼度のレベルがあります。筆者が作成したクエリでの結果（3回実行。**実際の攻撃検知率ではなく、クエリの組み合わせによって変わります**）は次のとおりです。

| トンネリングルール | データを運ぶ形式（1,080件） | 正常な名前（長いランダム文字列 300件 + 実在するサービス名 380件） |
|---|---|---|
| HIGH | 30%を検知 | 誤検知なし |
| LOW | 61%を検知 | 長いランダム文字列 300件のうち40%、実在するサービス名 380件のうち1件 |

検知は許可リストの代わりにはなりません。DGA 検知とトンネリング検知は互いの代わりにはならないため、必要に応じて両方を有効にしてください。

DNS Firewall は優先度番号が最も小さいルールから評価し、**最初に一致したルールで処理を終了します**。`ALERT` は「警告して続行」ではなく、[**警告して通過させる**](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-rule-actions.html)アクションです。ブロックルールより前に `ALERT` を追加すると、ブロックが無効になります。文書化された動作を踏まえた提案順序です（構成全体はテストしていません）。

```text
10  BLOCK  tunneling HIGH      # also evaluates exfiltration shapes under allowed domains
20  ALLOW  allowed domains
30  BLOCK  *
```

まずはアラートから始めてください。[クエリログ](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-query-logs.html)または[EventBridge](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/dns-firewall-eventbridge-integration.html)を先に準備し、既存の優先度を確認してから、それらの後ろに関連付けます。

```bash
aws route53resolver list-firewall-rule-group-associations --vpc-id "$VPC_ID"
G=$(aws route53resolver create-firewall-rule-group --name dns-tunnel-alert \
  --query FirewallRuleGroup.Id --output text)
aws route53resolver create-firewall-rule --firewall-rule-group-id "$G" \
  --name tunnel-low --priority 10 --action ALERT \
  --dns-threat-protection DNS_TUNNELING --confidence-threshold LOW
aws route53resolver associate-firewall-rule-group --firewall-rule-group-id "$G" \
  --vpc-id "$VPC_ID" --priority 9000 --name dns-tunnel-alert
```

- アラートイベントには**信頼度レベルが含まれません**。レベルごとに件数を数えるには、別々のルールグループを使用します（グループごとに Advanced の料金が発生します）。
- 先行する `ALLOW` または `BLOCK *` に一致したクエリは、後続の `ALERT` に到達しません。そのため、**アラートが 0 件でも安全とは限りません**。
- プライベートホストゾーン名を使ってトンネリング検知をテストしても、何も検知されず、「壊れている」ように見えます（測定では180件中0件。原因は未確認）。自分が所有するパブリックドメインで確認してください。
- デフォルトではファイアウォールに障害が発生するとクエリはブロックされます（フェイルクローズ）。この設定は[VPC 設定](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-vpc-configuration.html)で変更できます。

### 4. クエリログを検索する

検知をすり抜けたクエリも、ログには残ります。CloudWatch Logs Insights：

```text
filter ispresent(srcids.instance)
| parse query_name /(?<parent>[^.]+\.[^.]+)\.$/
| stats count_distinct(query_name) as names, count(*) as lookups by srcids.instance, parent
| sort names desc
| limit 20
```

これは、1台のサーバーが1つのドメイン配下で問い合わせた**異なる名前の数**を数えます。順位は調査の優先順位を示すもので、犯人の一覧ではありません。`amazonaws.com` のように多数の名前があるドメインも上位になります。`co.kr` のようなドメインに対応するには、正規表現を拡張してください。

## 3. 削除

Advanced ルールを含むグループを VPC に関連付けると、**1時間あたり USD 0.16**かかります。関連付けを解除（`disassociate-firewall-rule-group`）して、完了を待ってから、ルールとグループを削除してください。元となった[スクリプト](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dns-exfil-firewall)を参照してください。

## コストと制約

- リストルールの料金はクエリ100万件あたり USD 0.60、カスタムリストの料金はドメイン1件あたり月額 USD 0.0005 です（[料金](https://aws.amazon.com/route53/pricing/)、2026年12月26日確認）。クエリログの保存料金は別途かかります。
- 未検証の項目：実際の悪意あるドメイン、双方向トンネル、長時間実行されるクエリ、ほかのリージョン、`BLOCK *` を含む構成全体。条件ファイルは公開されていないため、読者は割合を再現できません。
- IP アドレスを直接使う接続は DNS を経由しないため、ここでは検知できません。

## 参考資料

- [元記事（韓国語）](https://blog.atomai.click/dns-exfiltration-firewall/) · [集計データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dns-exfil-firewall)
- [Advanced の保護機能](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/firewall-advanced-protections.html) · [送信制御に関する AWS ブログ](https://aws.amazon.com/blogs/security/prevent-data-exfiltration-aws-egress-controls-for-cloud-workloads/)
- [クイズ](../quizzes/security/26-dns-exfiltration-firewall-quiz.md)
