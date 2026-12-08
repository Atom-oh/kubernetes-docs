# オリジン保護による WAF、エッジおよび API セキュリティ

> **レビューの根拠**: AWS WAF、CloudFront、ALB の公式ドキュメント。機能と検査上限は、関連付けられたリソースごとに区別しています。
> **最終更新日**: 2026年11月30日

この文書の目的は、保護対象のリクエストが WAF を通過すること、検査上限と例外が理解されていること、そしてアプリケーションがリクエストを安全に処理することを示すことです。以下のアプリケーション、オリジン、運用上の基準は、設計上の提案です。

## 1. WAF、NGFW、アプリケーション認可を分ける

AWS WAF は、CloudFront、ALB、API Gateway **REST API** など、サポート対象の関連付けられたリソースへのリクエストを検査します。同じ直接関連付けが API Gateway HTTP/WebSocket API や NLB でも機能すると想定しないでください。CloudFront ACL では `CLOUDFRONT` スコープと `us-east-1` API エンドポイントを使用します。ALB などのリージョナルリソースでは、リソースのリージョンで `REGIONAL` スコープを使用します。[S09]

VM-Series/FortiGate NGFW の機能と、別製品である Palo Alto/Fortinet WAF の機能を区別してください。アプリケーション認可はさらに別のレイヤーです。顧客間のオブジェクトアクセス、ビジネス上の上限、決済処理の重複、LLM ツールの権限をアプリケーションで確認してください。

| フロー | 主な制御 | 追加で確認すること |
|---|---|---|
| パブリック HTTP(S) | CloudFront/ALB に関連付けた WAF | オリジンへの直接アクセス、本文の上限、例外、アプリケーション認可 |
| TLS を維持する IP セッション | NGFW 経路と選択的な復号 | 実際のペイロードの可視性と除外設定 |
| 内部の admission webhook | アクセス制限、admission、RBAC | Pod の到達可能性とコントローラーの権限 |
| アップロード/gRPC/WebSocket | サポート対象の経路とアプリケーション固有の処理 | 初期リクエスト以降のカバレッジとファイル処理 |

ingress-nginx の admission CVE は Pod ネットワークから到達可能な webhook に関するものです。パブリック URL に対する WAF カバレッジとは分けてテストしてください。[S01]

### 2026年11月の更新: AWS WAF の料金体系の簡素化

[2026年11月23日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/)によると、AWS WAF の料金体系は、設定方法ではなく保護対象に基づく形に簡素化されます（従来は Web ACL ごと、ルールごと、ルールグループのサブスクリプションごと、容量ティアごとに別々の料金が適用されていました）。新しい請求額は、保護するリソース、WAF が検査するトラフィック、適用する保護レベルという3つの要素に基づきます。ルールを追加または変更しても料金は変わりません。商用リージョンに加え、GovCloud および中国リージョンで **2027年2月1日** に適用開始となり、それまでは現行の料金体系が適用されます。切り替え後は、ルール数に基づくコスト見積もりを見直してください。

### 2026年11月の更新: AI エンドポイント（LLM、MCP、A2A）の自動検出と保護

[2026年11月23日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/waf-ai-endpoint-discovery-protection/)によると、AWS WAF に LLM、MCP、A2A エンドポイントを保護する **AI Security** マネージドルールグループが追加されます。この機能はプロトコルを識別してコンプライアンスを確認し、不正な MCP および A2A メッセージをブロックします。また、コンテンツ検査を有効にすると、Amazon Bedrock Guardrails を呼び出してプロンプトと応答を検査します（追加料金が発生し、検査呼び出しには Bedrock の料金が別途かかります）。新しい [API Gateway API Portal](https://aws.amazon.com/about-aws/whats-new/2026/11/api-security-with-waf/) を通じて検出が行われ、トラフィックログとサービス設定から AI エンドポイントを自動的に識別します。ドキュメントに記載されていない、一般公開された MCP サーバーはシャドー API として検出されます。AI Security は、米国東部（バージニア北部、オハイオ）、米国西部（オレゴン）、欧州（ロンドン、ストックホルム）、アジアパシフィック（東京、シドニー）で利用できます。これにより、エッジレベルの AI プロトコル検査レイヤーが追加されます。これは、セクション1で説明した、アプリケーションレイヤーに維持される LLM ツールの権限とは別のものです。

## 2. リクエスト経路に沿ってオリジン保護を設計する

```mermaid
flowchart LR
    U["User"] --> C["CloudFront + Web ACL"]
    C --> O["Restricted ALB origin"]
    O --> K["Ingress / Gateway"]
    K --> A["Application authentication / authorization"]
    D["Direct-origin test"] -. "Verify rejection" .-> O
```

これは論理設計です。CloudFront WAF だけを使うのか、ALB にもリージョナル ACL を適用するのかを明記してください。二重検査を選択する前に、ログ記録、誤検知、コストを評価してください。

### オプション A: パブリック ALB オリジン

AWS の CloudFront から ALB へのアクセス制限の例に基づき、制御を組み合わせてください。[S16]

1. ALB セキュリティグループで、CloudFront のオリジン向けマネージドプレフィックスリストを確認します。
2. CloudFront のオリジンカスタムヘッダーと、ALB リスナーのヘッダー条件を組み合わせます。
3. 承認された経路以外からのリクエストを拒否するよう、デフォルトのリスナーアクションを設計します。
4. オリジン HTTPS、ヘッダーシークレットのローテーション、設定読み取り権限を管理します。
5. ALB の DNS 名、別ドメイン、アドレス、リスナー、他のロードバランサー、NodePort をテストします。

**CloudFront のアドレス範囲だけでは、利用しているディストリビューションを特定できません。** ヘッダーを加えることで他の CloudFront 経路と区別できますが、その値は共有シークレットであり、漏えいすると有効性が失われます。実際の値をソースコード、スクリーンショット、通常のログに含めないでください。転送ヘッダーを信頼するアプリケーションと、オリジンアクセスを制限するリスナーは別のものです。[S16]

### オプション B: CloudFront VPC origin

CloudFront VPC origin は、プライベート VPC サブネット内のサポート対象オリジンに配信できます。Internet Gateway のアタッチ要件は、オリジンにパブリック IP が必要であることを意味しません。現行のリージョン、リソース、プロトコルに関する制限、サブネットのアドレス、サービス管理のセキュリティグループ設定を確認してください。NLB オリジンのサポートは、WAF と NLB の直接関連付けとは別のものです。[S17]

#### 2026年10月の更新: VPC origin のデュアルスタックサポート

[2026年10月15日の発表](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-vpc-origin-dualstack/)によると、CloudFront VPC origin がデュアルスタックに対応しました。従来、VPC origin への接続は IPv4 のみだったため、IPv6 で配信するにはオリジンをパブリックサブネットに移す必要がありましたが、現在はオリジンをプライベートサブネットに維持したまま、IPv6 配信を設定できます。VPC origin がサポートされている商用リージョンで利用でき、デュアルスタック移行後も、上記のオリジン迂回チェックは引き続き適用されます。

どちらのオプションでも、同じアプリケーションを公開している追加のパブリック Service、NodePort、管理エンドポイントを確認してください。オリジンがプライベートであるというだけでは、入口経路の棚卸しは完了しません。

## 3. ルールの順序と評価を終了させるアクション

AWS WAF は、数値の小さい優先度から評価します。`Allow` と `Block` は評価を終了し、`Count` は評価を継続します。有効なトークンがある場合、`CAPTCHA` と `Challenge` は評価を終了しません。許容されるトークンがない場合は評価を終了します。どのルールでもリクエストの処理が決まらなかった場合は、ACL のデフォルトアクションが適用されます。[S10]

| 落とし穴 | 結果 | 設計上の提案 |
|---|---|---|
| 優先度の早い位置にある広範な `Allow` | 後続のマネージドルール/レートルールが評価されない | 許可範囲を絞り、順序を確認する |
| グループ全体の例外化 | 他の保護も削除される可能性がある | 個々のルール、パス、メソッド、担当者、有効期限を記録する |
| `Count` をブロックと見なす | リクエストは監視されるだけ | アクション、オーバーライド、有効な結果を確認する |
| すべての API への Challenge | 自動化クライアントとの互換性に問題が生じる | ブラウザー API と機械向け API を分けてテストする |

マネージドルールの選択と更新には変更管理が必要です。関連するベースライン、不正入力、SQLi の各グループを正規のトラフィックに対して評価し、サポートされているバージョン固定と変更通知を確認してください。グループ名だけでは、攻撃を完全に検知できるとは限りません。

## 4. リクエスト本文とサイズ超過の上限

| 関連付けられたリソース | AWS WAF の本文検査サイズ |
|---|---|
| ALB、AppSync | 固定で 8 KB |
| CloudFront、API Gateway、Cognito、App Runner、Verified Access、Bedrock AgentCore Gateway | デフォルトで 16 KB。サポート対象の場合は最大 64 KB まで設定可能 |
| gRPC リクエスト | AWS のドキュメントでは、本文検査ルールは適用されないとされています |

これらは検査上限であり、アップロード可能なサイズやリクエスト全体のサイズの上限ではありません。上限を引き上げる場合は、サポート状況とコストを確認してください。マネージドルール独自のサイズ条件は、ACL の検査サイズ設定とは別のものです。[S11]

本文、ヘッダー、Cookie が検査上限を超える場合、ステートメントのサイズ超過時の処理が重要です。[S12]

- `CONTINUE`: 検査可能な範囲を評価します。
- `MATCH`: そのステートメントではサイズ超過を一致として扱います。
- `NO_MATCH`: そのステートメントではサイズ超過を不一致として扱います。

**`MATCH` は Block の命令ではありません。** 最終的な動作は、アクションや `NOT` など、周囲のステートメントに依存します。先に評価される終了アクションを伴う許可ルールによって、後続のサイズ超過ブロックルールが実行されないこともあります。[S10] [S12]

本文全体のサイズ、スキーマ、コンテンツタイプ、展開処理、ファイル処理、認可をアプリケーションで検証してください。大容量アップロードには別経路を検討し、ストレージへの保存後に追加検査を行ってください。しきい値付近の正常な JSON/multipart リクエストと、検査対象のプレフィックスより後にあるデータを比較してください。上限や経路の確認に攻撃ペイロードは必要ありません。

## 5. クライアント IP とレートベースルール

CloudFront→ALB→Ingress→アプリケーションの経路では、接続元のピアアドレスと転送されたクライアントアドレスが異なる場合があります。転送 IP の設定を使う前に、信頼するプロキシとオリジン経路を定義してください。Geo match、ASN match、レートベースステートメントでは、最初のアドレスが使われます。IP set match では、設定した `FIRST`、`LAST`、`ANY` の位置が使われます。`ANY` は最大10個のアドレスを確認し、10個を超える場合は最後の10個を使います。[S13]

ヘッダーがない場合、直接のステートメントは不一致となり、不正な値に対するフォールバック処理は呼び出されません。外側の `NOT` によって不一致が一致に反転する場合があるため、転送 IP の設定だけでなく、ステートメントツリー全体をテストしてください。[S13]

API の不正利用に対する制御案:

| リクエスト | 集計/アプリケーションでの確認 | テストケース |
|---|---|---|
| ログイン/パスワードリセット | クライアント IP、アプリケーションのアカウントポリシー、パス/メソッドの適用範囲 | 共有 NAT、正当な再試行、不明なアカウント |
| 検索/高負荷 API | サポート対象のカスタム集計とアプリケーションのクォータ | クエリコスト、トークンの発行/ローテーション、クライアント種別 |
| クローラー/ボット | ブラウザートークン、サポート対象のボットルール、アプリケーションでの確認 | SDK、モバイル、アクセシビリティ対応クライアント |
| アップロード/決済 | 認可、サイズ、冪等性、ビジネス上の上限 | 重複送信、失敗後の再試行 |

レートルールによる追跡は概算であり、1秒あたりのリクエスト数を正確に制限するクォータではありません。サポートされる評価期間は 60、120、300、600 秒です。上限、期間、集計、適用範囲を変更するとカウンターがリセットされ、最大1分間、適用が一時停止する場合があります。トークンや任意のヘッダーをキーに使う場合は、攻撃者が制御できるキーの多様化と値の欠落をテストしてください。[S14] [S37] [S43]

## 6. ログ記録と障害時のポリシーを検証する

`terminatingRuleId`、`action`、`nonTerminatingMatchingRules`、内部マネージドルールの結果、ラベル、`ruleMatchDetails`、`oversizeFields`、パス、メソッド、リクエスト ID を確認してください。Count の一致は、終了ルールだけを見ても確認できません。[公式のフィールド定義][S36]を使用してください。

個人データ、トークン、認証ヘッダーを必要最小限に抑えてください。**ログのマスキングだけでは、リクエストサンプリングや Security Lake の収集は自動的に保護されません。** サンプリングとデータ保護を別途確認し、収集されたデータを検査してください。アプリケーションログと併せて、監視データの遅延やイベント欠落を確認することは運用上の提案です。[S15]

ALB の `waf.fail_open.enabled` は、リクエストを WAF に送信できない場合にターゲットへ転送するかどうかを制御します。デフォルト値は `false` です。有効な属性値を読み取り、想定する許可/拒否の動作を文書化してください。関連付けられているだけでは、WAF のすべての障害時にリクエストがブロックされるとは限りません。他の障害時設定を提案する場合は、まずそのリソースの現行の公式属性情報で確認してください。[S18]

## 7. 安全な検証とロールアウト

この JSON は Web ACL 内の **1つの Rule** であり、ACL 全体、関連付け、デプロイコマンドではありません。承認済みのテストリクエストで一意なヘッダーをカウントし、経路とログ記録を確認します。

```json
{
  "Name": "DocumentedCanaryCount",
  "Priority": 0,
  "Statement": {
    "ByteMatchStatement": {
      "SearchString": "security-review",
      "FieldToMatch": { "SingleHeader": { "Name": "x-doc-waf-canary" } },
      "TextTransformations": [{ "Priority": 0, "Type": "NONE" }],
      "PositionalConstraint": "EXACTLY"
    }
  },
  "Action": { "Count": {} },
  "VisibilityConfig": {
    "SampledRequestsEnabled": false,
    "CloudWatchMetricsEnabled": true,
    "MetricName": "DocumentedCanaryCount"
  }
}
```

優先度とメトリクス名を既存の ACL と調整してください。これだけでは、悪意のあるリクエストの検知や誤検知を検証できません。ステージング環境では、次に適用範囲を絞った正常な Block canary を使い、アプリケーションに到達しないことを確認します。実際の保護ルールは、業務トラフィックのリプレイを使って評価してください。Count から Block への変更、例外の有効期限、ロールバックの担当者を記録します。

| 検証項目 | 期待される結果と保存する証跡 |
|---|---|
| 正規の業務用/自動化 API クライアント | 成功率、エラー率、p95、トークン/Challenge の結果 |
| Count/Block canary | 評価が継続する結果と終了する結果の違い、WAF/アプリケーション間の相関 |
| オリジンへの直接アクセス/別のディストリビューション | 設定したオリジン境界で拒否される |
| 本文サイズのしきい値付近のリクエスト/大容量アップロード | サイズ超過時の動作と、アプリケーションによる入力全体の検証 |
| 転送ヘッダーの欠落/偽装 | 信頼境界とルールの適用可否 |
| 共有 NAT/分散キー/レートルールの更新 | 正規ユーザーへの影響、概算上限、リセット |
| ACL の削除/例外/WAF の障害 | 変更の検知と文書化された障害時の動作 |

この文書の更新では、WAF/アプライアンスのデプロイ、攻撃の再現、トラフィック性能の測定は行っていません。

## 続けて学ぶ

- [多層防御とインシデント対応](./13-defense-in-depth-incident-response.md)
- [Palo Alto と Fortinet の NGFW](./15-ngfw-paloalto-fortinet.md)
- [GWLB と GENEVE](./16-gwlb-geneve-inspection.md)
- [章末クイズ](../quizzes/security/14-waf-edge-api-security-quiz.md)

## 参考資料と調査の根拠

一次資料は 2026-10-15 に参照しました。変更を加える前に、選択した製品/ブランチについて、アドバイザリと制約を再確認してください。

- [S01: Kubernetes: CVE-2025-1974][S01]
- [S09: AWS WAF: Web ACL の関連付け][S09]
- [S10: AWS WAF: ルールアクション][S10]
- [S11: AWS WAF: 本文検査サイズ][S11]
- [S12: AWS WAF: サイズ超過したリクエストコンポーネント][S12]
- [S13: AWS WAF: 転送 IP アドレス][S13]
- [S14: AWS WAF: レートベースルール][S14]
- [S15: AWS WAF: ログ記録][S15]
- [S16: CloudFront: ALB オリジンへのアクセス制限][S16]
- [S17: CloudFront: VPC origin][S17]
- [S18: ALB: 属性][S18]
- [S36: AWS WAF: ログフィールド][S36]
- [S37: AWS WAF: レート評価期間][S37]
- [S43: AWS WAF: レートルールの注意事項][S43]

[S01]: https://kubernetes.io/blog/2025/03/24/ingress-nginx-cve-2025-1974/
[S09]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html
[S10]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html
[S11]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-setting-body-inspection-limit.html
[S12]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-oversize-request-components.html
[S13]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-forwarded-ip-address.html
[S14]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based.html
[S15]: https://docs.aws.amazon.com/waf/latest/developerguide/logging.html
[S16]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/restrict-access-to-load-balancer.html
[S17]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html
[S18]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/application-load-balancers.html
[S36]: https://docs.aws.amazon.com/waf/latest/developerguide/logging-fields.html
[S37]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html
[S43]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-caveats.html
