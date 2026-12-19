# オリジン保護による WAF、エッジおよび API セキュリティ

> **レビューの根拠**: AWS WAF、CloudFront、ALB の公式ドキュメント。機能と検査上限は、関連付けられたリソースごとに区別しています。
> **最終更新日**: 2026年12月16日

目的は、保護対象のリクエストが WAF を通過すること、検査上限と例外が理解されていること、そしてアプリケーションがリクエストを安全に処理することを示すことです。以下のアプリケーション、オリジン、運用に関する基準は、設計上の提案です。

## 1. WAF、NGFW、アプリケーションの認可を分ける

AWS WAF がリクエストを検査するのは、Web ACL（現在、コンソールでは Protection Pack と呼ばれます）に関連付けられたリソースだけです。Developer Guide には、Amazon CloudFront ディストリビューションと、次のリージョナルリソースタイプが記載されています。API Gateway **REST API**、ALB、Envoy プロキシ向け Elastic Load Balancing、AppSync GraphQL API、Cognito ユーザープール、App Runner サービス、Bedrock AgentCore Gateway、Verified Access インスタンス、AWS Amplify Hosting アプリ、AWS Amplify Gen 3 アプリです。同じ直接関連付けが API Gateway HTTP/WebSocket API や NLB でも機能すると想定しないでください。CloudFront の ACL は `CLOUDFRONT` スコープと `us-east-1` の API エンドポイントを使います。ALB およびその他のリージョナルリソースは、リソースのリージョンで `REGIONAL` スコープを使います。**Amplify は例外です**。リージョナルとして記載されていますが、Amplify Hosting アプリまたは Amplify Gen 3 アプリ用の Web ACL は Global（CloudFront）スコープで作成する必要があり、既存のリージョナル Web ACL とは互換性がありません。[S09] [S44]

VM-Series/FortiGate NGFW の機能と、Palo Alto/Fortinet が別途提供する WAF 製品を区別してください。アプリケーションの認可は、さらに別のレイヤーです。顧客間のオブジェクトアクセス、ビジネス上の制限、決済処理の重複、LLM ツールの権限をアプリケーションで確認してください。

| フロー | 主な制御 | 残る検証事項 |
|---|---|---|
| パブリック HTTP(S) | CloudFront/ALB に関連付けた WAF | オリジンへの直接アクセス、ボディ上限、例外、アプリケーションの認可 |
| TLS を維持する IP セッション | NGFW 経路と選択した復号 | 実際のペイロードの可視性と免除 |
| 内部の admission webhook | アクセス制限、admission、RBAC | Pod への到達可能性とコントローラー権限 |
| アップロード/gRPC/WebSocket | サポート対象の経路とアプリケーション固有の処理 | 初回リクエスト以降のカバレッジとファイル処理 |

ingress-nginx の admission CVE は、Pod ネットワークから到達可能な webhook に関するものです。パブリック URL の WAF カバレッジとは分けてテストしてください。[S01]

### 2026年11月の更新: AWS WAF の簡素化された料金体系

[2026年11月23日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/)によると、AWS WAF の料金体系は、設定方法ではなく保護する対象に応じたものに簡素化されます（従来は Web ACL、ルール、ルールグループのサブスクリプション、キャパシティ階層ごとに別料金が適用されていました）。新しい料金は、保護するリソース、WAF が検査するトラフィック、適用する保護レベルの3つの要素に基づきます。ルールの追加や変更によって料金は変わらなくなります。適用開始日は**2027年2月1日**で、商用リージョン（発表ではソウルも含まれます）に加え、GovCloud、中国、AWS Isolated リージョンが対象です。それまでは現行の料金モデルが適用されます。切り替え後は、ルール数に基づくコスト見積もりを見直してください。

### 2026年11月の更新: AI エンドポイント（LLM、MCP、A2A）の自動検出と保護

[2026年11月23日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/waf-ai-endpoint-discovery-protection/)によると、AWS WAF に、LLM、MCP、A2A エンドポイントを保護する**AI Security** マネージドルールグループが追加されます。プロトコルを認識して準拠状況を確認し、不正な MCP および A2A メッセージをブロックします。コンテンツ検査を有効にすると、Amazon Bedrock Guardrails を呼び出してプロンプトと応答を検査します（追加料金が発生し、Bedrock では検査呼び出しに別途料金がかかります）。検出は新しい[API Gateway API Portal](https://aws.amazon.com/about-aws/whats-new/2026/11/api-security-with-waf/)を通じて行われます。このポータルは、トラフィックログとサービス設定から AI エンドポイントを自動認識します。ドキュメント化されていないパブリック公開の MCP サーバーは、シャドー API として表示されます。AI Security は、米国東部（バージニア北部、オハイオ）、米国西部（オレゴン）、欧州（ロンドン、ストックホルム）、アジアパシフィック（東京、シドニー）で利用できます。**アジアパシフィック（ソウル）は記載されていません**。この機能は、セクション1で説明したアプリケーションレイヤーの LLM ツール権限とは別に、エッジレベルで AI プロトコルを検査するレイヤーを追加します。同日に発表された関連する API Security ルールグループについては、セクション5を参照してください。

### 2026年11月の更新: Amplify アプリと Lightsail ディストリビューション

リソース一覧にある Amplify の2つの項目は、所有モデルの異なる2つの製品です。

- **Amplify Hosting** は、[2025年3月26日](https://aws.amazon.com/about-aws/whats-new/2025/03/aws-amplify-hosting-web-application-firewall-protection/)にファイアウォールの一般提供を開始しました。Amplify コンソールから（ワンクリック保護）、または AWS WAF で作成した Web ACL をアタッチします。ACL は Global（CloudFront）スコープにある必要があります。Amplify Hosting の料金は、AWS WAF の使用料に加えて、アプリ1つあたり月額15.00ドルで、時間単位で按分されます。[S48] [S53]
- **新しい AWS Amplify** は、ホスティング、PostgreSQL、サインインを1つのサービスにまとめ、[2026年11月30日に再登場しました](https://aws.amazon.com/about-aws/whats-new/2026/11/reintroducing-aws-amplify-for-web-apps/)。WAF ガイドでは Amplify Gen 3 アプリと呼ばれ、同日に関連付け機能が追加されました。9つのリージョン（バージニア北部、オハイオ、オレゴン、アイルランド、ロンドン、ストックホルム、ムンバイ、シドニー、東京）で提供が開始されました。**アジアパシフィック（ソウル）は記載されていません**。すべてのアプリは、追加料金なしで**Amplify マネージドファイアウォール**によって保護されます。これには `AWSManagedRulesKnownBadInputsRuleSet`、`AWSManagedRulesAmazonIpReputationList`、`AWSManagedRulesCommonRuleSet` に加え、Shield Standard が含まれます。ログとサンプルでは、`authorization`、`cookie`、`x-api-key`、`apikey`、`x-amplifygen3-session` ヘッダーがハッシュ化され、クエリ文字列が置き換えられます。[S45]
- マネージドファイアウォールにないルール（SQL インジェクション、IP または国の制限、CAPTCHA、カスタムレート制限）には、アプリのリージョンにかかわらず `us-east-1` の `CLOUDFRONT` スコープに、自分が所有する Protection Pack として**カスタムファイアウォール**を追加します。アプリ全体（すべての環境とカスタムドメインを含む）に適用されます。Pro プラン以上が必要です。Pro では Web ACL を最大5つ、それぞれ最大10ルールまで利用でき、Pro Plus では最大10個、それぞれ最大20ルールまで利用できます。正規表現マッチング、JavaScript challenge、Bot Control を利用するには Pro Plus 以上が必要です。プランに含まれる Protection Pack は、1つのアプリ専用です。Targeted Bot Control やアカウント乗っ取り防止などのプレミアムグループには、プラン料金とは別に AWS WAF の料金が発生します。アプリから Protection Pack を削除すると、標準の AWS WAF 料金体系に切り替わり、アプリはマネージドファイアウォールに戻ります。セクション7と同様に、まずルールを Count で展開してください。[S46] [S47]

**Lightsail CDN ディストリビューションは AWS WAF のリソース一覧に含まれていません。**[2026年10月22日の発表](https://aws.amazon.com/about-aws/whats-new/2026/10/lightsail-cdn-waf-support/)によると、ディストリビューション自体の Security タブ、または Lightsail API（`enableWaf` [S54]）から WAF を有効にし、そこでマネージドルールグループを切り替えます。月額10.00ドルおよび35.00ドルのディストリビューションプランでサポートされています。カスタムルールグループ（アカウント乗っ取り防止、アカウント作成詐欺防止、Bot Control）は、月額35.00ドルのプランでのみ利用できます。ディストリビューションのメトリクスで許可およびブロックされたリクエストを監視します。これは Lightsail が管理する機能として扱い、自分で管理する Web ACL の関連付けとは見なさないでください。Lightsail ガイドには編集可能な Web ACL が記載されていないため、この章のルール順序、ログ記録、検証手順をそのまま適用することはできません。[S49]

## 2. リクエスト経路に沿ったオリジン保護の設計

```mermaid
flowchart LR
    U["User"] --> C["CloudFront + Web ACL"]
    C --> O["Restricted ALB origin"]
    O --> K["Ingress / Gateway"]
    K --> A["Application authentication / authorization"]
    D["Direct-origin test"] -. "Verify rejection" .-> O
```

これは論理設計です。CloudFront WAF のみを使うのか、ALB にもリージョナル ACL を適用するのかを文書化してください。二重検査を選択する前に、ログ記録、誤検知、コストを評価してください。

### オプションA: パブリック ALB オリジン

AWS の CloudFront から ALB へのアクセス制限の例を参考に、複数の制御を組み合わせてください。[S16]

1. ALB セキュリティグループで、CloudFront のオリジン向けマネージドプレフィックスリストを確認します。
2. CloudFront のオリジンカスタムヘッダーと、ALB リスナーのヘッダー条件を組み合わせます。
3. 承認された経路以外からのリクエストを拒否するデフォルトのリスナーアクションを設計します。
4. オリジン HTTPS、ヘッダーシークレットのローテーション、設定読み取り権限を管理します。
5. ALB の DNS 名、別ドメイン、アドレス、リスナー、他のロードバランサー、NodePort をテストします。

**CloudFront のアドレス範囲から、自分のディストリビューションを特定することはできません**。ヘッダーを追加すると、他の CloudFront 経路と区別できますが、その値は共有シークレットであり、漏えいすると有効性が失われます。実際の値をソース、スクリーンショット、通常のログに記載しないでください。転送ヘッダーを信頼するアプリケーションと、オリジンへのアクセスを制限するリスナーは別物です。[S16]

### オプションB: CloudFront VPC origin

CloudFront VPC origin は、プライベート VPC サブネット内のサポート対象オリジンに配信できます。Internet Gateway のアタッチ要件があっても、オリジンにパブリック IP を割り当てる必要はありません。現在のリージョン、リソース、プロトコルの制約、サブネットアドレス、サービス管理セキュリティグループの設定を確認してください。NLB オリジンのサポートと、WAF を NLB に直接関連付けることは別の機能です。[S17]

#### 2026年10月の更新: VPC origin のデュアルスタック対応

[2026年10月15日の発表](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-vpc-origin-dualstack/)によると、CloudFront VPC origin がデュアルスタックに対応しました。従来、VPC origin への接続は IPv4 のみで、IPv6 を提供するにはオリジンをパブリックサブネットに移す必要がありました。現在はオリジンをプライベートサブネットに維持したまま、IPv6 配信を設定できます。VPC origin がサポートされている商用リージョンで利用でき、デュアルスタック移行後も、上記のオリジン迂回チェックは引き続き必要です。

#### 2026年12月の更新: TLS リスナーを備えた NLB のサポート

[2026年12月10日の発表](https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-cloudfront-vpc-origins-nlb-tls/)によると、CloudFront VPC origin が TLS リスナーを備えた NLB に対応しました。従来、VPC origin がサポートしていた NLB は TCP リスナーを備えたものに限られていました。そのため、NLB で TLS を終端するには NLB をパブリックサブネットに置き、セキュリティグループ、ACL などの制御で自分でアクセスを制限する必要がありました。現在は、TLS リスナーを備えた NLB をプライベートサブネットに置いて、CloudFront のみを入口とし、バックエンドターゲットではなく NLB に証明書管理と復号を担わせることができます。VPC origin がサポートされているすべての商用リージョンで、追加料金なしで利用できます。

### オプションC: AWS 外部のオリジン（データセンターまたは別のクラウド）

VPC origin が到達できるのは、VPC 内のオリジンだけです。データセンターで動作するアプリケーションの最終形として望ましいのは、引き続きオプションBです。VPC から Direct Connect または Site-to-Site VPN 経由でデータセンターに接続できるよう、VPC からエンドポイントを公開します（CloudFront から VPC origin 経由で内部 ALB に接続します）。これにより、データセンターのファイアウォールがインターネットからの Web トラフィックを受け入れる必要がなくなります。それまでの間、自社データセンターのオリジンは、CloudFront がインターネット経由で到達する**カスタムオリジン**です。その前段にある境界ファイアウォールが、オプションAの ALB セキュリティグループの役割を担います。以下のレイヤーは暫定的な制御として扱ってください。[S55] [S56]

1. **CloudFront のオリジン向けアドレスのみを許可する**。マネージドプレフィックスリスト `com.amazonaws.global.cloudfront.origin-facing`（IPv6 では `com.amazonaws.global.ipv6.cloudfront.origin-facing`）は VPC リソースで、セキュリティグループまたはルートテーブルから参照します。オンプレミスのファイアウォールからは参照できません。代わりに `ip-ranges.json` からアドレスオブジェクトを作成します。`prefixes`（IPv4）と `ipv6_prefixes` の両方から、`service` が `CLOUDFRONT_ORIGIN_FACING` のエントリーを使います。リストは変更されるため、オブジェクトを自動更新してください。米国東部（バージニア北部）の `AmazonIpSpaceChanged` SNS トピックは、AWS の範囲に**何らかの変更があるたび**に通知するため、ファイアウォールを変更する前に、このサービスだけを対象としたフィルタリングと差分確認を自動化に組み込む必要があります。[S56] [S66]
2. **CloudFront ではなく、自分のディストリビューションを識別する**。これらの範囲では他者のものも含め、すべての CloudFront ディストリビューションからの接続が許可されます。シークレットのオリジンカスタムヘッダーを追加し、オリジン（リバースプロキシ、オリジン WAF、アプリケーション）で、そのヘッダーがないリクエストを拒否します。ヘッダーが暗号化されたままになるよう、オリジンまで HTTPS を使い、CloudFront ガイドの重複期間を設ける手順に従って値をローテーションします。CloudFront がクライアント証明書を提示するオリジン mTLS は、カスタムオリジンに対するより強力な代替手段ですが、VPC origin では利用できません。[S55] [S69]
3. **クライアント IP ルールはエッジで適用する**。CloudFront の背後では、データセンターのファイアウォールやインライン IPS からは CloudFront アドレスが送信元として見えるため、そこでクライアント単位のレート制限や地理的ルールを適用すると、関係のないユーザーが同じグループになります。これらのルールは CloudFront Web ACL（セクション5）に置き、転送されたクライアントアドレスのヘッダーは、信頼境界ではなくデータとして扱ってください。
4. **迂回経路が閉じていることを証明する**。CloudFront を経由せずに、オリジンのパブリックアドレス、そのアドレスに解決されるすべての DNS 名、代替ポートにリクエストを送信します。ファイアウォールでそれぞれ拒否され、DNS がオリジンのアドレスを公開していないことを確認してください。ファイアウォールオブジェクトを更新するたびに繰り返します。

どのオプションでも、同じアプリケーションを公開している追加のパブリック Service、NodePort、管理エンドポイントを確認してください。プライベートオリジンというラベルを付けただけでは、入口経路の棚卸しは完了しません。

## 3. ルールの順序と終了アクション

AWS WAF は数値の小さい優先度から評価します。`Allow` と `Block` は評価を終了し、`Count` は評価を続けます。有効なトークンがある場合、`CAPTCHA` と `Challenge` は評価を終了しません。受け入れ可能なトークンがない場合は評価を終了します。どのルールもリクエストを決定しない場合、ACL のデフォルトアクションが適用されます。[S10]

| 落とし穴 | 結果 | 設計上の提案 |
|---|---|---|
| 広範な `Allow` を早い段階に置く | 後続のマネージドルールやレートルールが評価されない | 許可範囲を絞り、順序を確認する |
| グループ全体を除外する | 他の保護まで削除される可能性がある | 個々のルール、パス、メソッド、担当者、期限を記録する |
| `Count` をブロックと見なす | リクエストは監視されるだけ | アクション、オーバーライド、有効な結果を確認する |
| すべての API に Challenge を適用する | 自動クライアントとの互換性に問題が生じる | ブラウザー API と機械向け API を別々にテストする |

マネージドルールの選択と更新には、変更管理が必要です。関連するベースライン、既知の不正な入力、SQLi グループを正当なトラフィックで評価し、サポートされるバージョンの固定や変更通知を確認してください。グループ名だけでは、攻撃を完全に検知できることの根拠にはなりません。

## 4. リクエストボディとサイズ超過の上限

| 関連付けられたリソース | AWS WAF のボディ検査サイズ |
|---|---|
| AppSync | 固定で 8 KB |
| ALB | デフォルトで 8 KB。16、32、48、64 KB に設定可能 |
| CloudFront、API Gateway、Cognito、App Runner、Verified Access、Bedrock AgentCore Gateway、Envoy 向け Elastic Load Balancing | デフォルトで 16 KB。32、48、64 KB に設定可能 |
| gRPC リクエスト | AWS のドキュメントによると、ボディ検査ルールは適用されない |

これらは検査上限であり、アップロード可能なサイズやリクエスト全体の上限ではありません。上限を引き上げる場合は、サポート状況とコストを確認する必要があります。AWS WAF では、リソースタイプのデフォルトより大きなリクエストボディを検査すると追加料金が発生します。マネージドルール独自のサイズ条件は、ACL の検査サイズ設定とは別のものです。[S11]

Amplify は、WAF のボディ上限ページに記載されていないため、意図的に表に含めていません。新しい Amplify ガイドによると、マネージドファイアウォールは CloudFront 向けの AWS WAF デフォルト値である 16 KB までリクエストボディを検査し、大きなアップロードは署名付き URL を使って Amazon S3 に直接送ることを推奨しています。[S45] 以前からある Amplify Hosting のガイドでは、ボディルールは最初の 8 KB に制限されると記載されています。そのため、どちらかの数値を前提にせず、Amplify Hosting の関連付けで有効な上限を確認してください。[S48]

**ALB ターゲットへの HTTP/2**。ALB ターゲットグループで HTTP/2 プロトコルバージョンを使う場合、ターゲットグループ属性 **WAF HTTP/2 traffic inspection behavior**（`waf.http2.traffic_inspection_behavior`）によって、AWS WAF がリクエストボディを検査するタイミングが決まります。デフォルトの **Inspect immediately** は、その時点で利用可能なデータを使って各リクエストを検査します。サーバーがクライアントの送信完了前に応答する双方向ストリーミングに適しています。**Inspect after sufficient data**（値は `inspect_after_sufficient_data`）は、十分な HTTP/2 データフレームを受信するまで待機します。ELB ガイドによると、これはペイロードをフレームに分割して行う迂回を防ぐのに役立ち、WAF ガイドでは、ほとんどのリクエスト/レスポンス型アプリケーションに推奨されています。したがって、通常の API ではデフォルトが推奨設定ではありません。保護対象 ALB の背後にあるすべての HTTP/2 ターゲットグループで、この属性を確認してください。[S11] [S50]

ボディ、ヘッダー、Cookie が検査上限を超える場合は、ステートメントのサイズ超過処理が重要です。[S12]

- `CONTINUE`: 検査可能な部分を評価します。
- `MATCH`: そのステートメントでは、サイズ超過をマッチとして扱います。
- `NO_MATCH`: そのステートメントでは、サイズ超過を非マッチとして扱います。

**`MATCH` は Block コマンドではありません。最終的な動作は**、アクションと `NOT` などの周囲のステートメントによって決まります。また、先行する終了アクション付きの許可ルールによって、後続のサイズ超過をブロックするルールが実行されない場合もあります。[S10] [S12]

アプリケーションでボディ全体のサイズ、スキーマ、コンテンツタイプ、展開処理、ファイル処理、認可を検証してください。大容量アップロードには別経路を用意し、ストレージに保存した後の検査も検討してください。しきい値の前後にある正当な JSON/multipart リクエストと、検査対象のプレフィックス以降のデータを比較してください。上限や経路を確認するために、攻撃ペイロードは必要ありません。

## 5. クライアント IP とレートベースルール

CloudFront→ALB→Ingress→アプリケーションの経路では、接続ピアのアドレスと転送されたクライアントアドレスは異なる場合があります。転送 IP 設定を使う前に、信頼するプロキシとオリジン経路を定義してください。Geo match、ASN match、レートベースステートメントでは最初のアドレスが使われます。IP set match では、設定した `FIRST`、`LAST`、`ANY` の位置が使われます。`ANY` は最大10個のアドレスを確認し、それ以上ある場合は最後の10個を使います。[S13]

ヘッダーがない場合、直接のステートメントはマッチせず、不正な値に対するフォールバックも呼び出されません。外側の `NOT` によって非マッチがマッチに反転することがあるため、転送 IP 設定だけでなく、ステートメント全体のツリーをテストしてください。[S13]

提案する API 不正利用対策:

| リクエスト | 集約/アプリケーションでの確認事項 | テストケース |
|---|---|---|
| ログイン/パスワードリセット | クライアント IP、アプリケーションのアカウントポリシー、パス/メソッドの範囲 | 共有 NAT、正当な再試行、存在しないアカウント |
| 検索/高負荷 API | サポートされるカスタム集約とアプリケーションのクォータ | クエリコスト、トークンの発行/ローテーション、クライアントの種類 |
| クローリング/ボット | ブラウザートークン、サポート対象のボットルール、アプリケーションでの確認 | SDK、モバイル、アクセシビリティ対応クライアント |
| アップロード/決済 | 認可、サイズ、冪等性、ビジネス上の制限 | 送信の重複、失敗後の再試行 |

レートルールは概算で追跡するものであり、正確な秒間リクエスト数のクォータではありません。サポートされる評価ウィンドウは60、120、300、600秒です。しきい値、ウィンドウ、集約、スコープを変更するとカウンターがリセットされ、最大1分間、強制適用が一時停止する場合があります。トークンや任意のヘッダーをキーとして使う場合、攻撃者が制御するキーの変化や値の欠落をテストしてください。[S14] [S37] [S43]

### 2026年11月の更新: API の検出と API Security マネージドルールグループ

[2026年11月23日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/api-security-with-waf/)によると、API Gateway の新しい**API Portal**は、トラフィックログとサービス設定記録から、AWS Organization 全体の API Gateway、ALB、CloudFront の背後にある API を検出して分類します。ゾンビ API とシャドー API を特定し、WAF による保護がない API を報告します。新しい **API Security** マネージドルールグループ（`AWSManagedRulesAPISecurityRuleSet`）は、正当な呼び出しに見える3種類の API 攻撃を対象とします。これらは上のログインと検索の行に関連する攻撃です。オブジェクトレベル認可の悪用（BOLA）、認証の不備とクレデンシャルスタッフィング、偵察と列挙です。Developer Guide に基づく設計上のポイントは以下のとおりです。[S52]

- **検出方式は2種類**。決定論的ルールは `Authorization` ヘッダーの JWT 構造（署名されていないトークン、空の署名、埋め込みキーや証明書チェーン、リモートキー URL、キー識別子のパストラバーサルやインジェクション）を確認します。最初のリクエストから機能しますが、**署名は検証しません**。行動ベースの検出は、リソースごとのベースラインと照らし、複数のリクエストにわたるクライアントのアクティビティを評価します。最初のベースラインができるまで約1日分のトラフィックを見込み、精度が安定するまで1～2週間かかります。
- **信頼度**。High はデフォルトで Block、Medium と Low はデフォルトで Count です。クレデンシャルをハッシュ化できず IP アドレスだけで特定されるクライアントは、High と報告されることはありません。そのため、デフォルトのアクションでは、行動ベースのルールが認証されていないクライアントをブロックすることはありません。
- **アプリケーションで引き続き対応すること**。クレデンシャルスタッフィングの検出対象は `Authorization` ヘッダーのみです。ボディに含まれるクレデンシャルには、Fraud Control のアカウント乗っ取り防止を使ってください。他のユーザーのレコードに対するリクエストは、単独では検出されないため、リクエストごとの所有者チェックはアプリケーションで引き続き行います（セクション1）。レスポンスは検査されません。
- **スコープ**。サポート対象は CloudFront、ALB、API Gateway REST API の Web ACL のみで、REST API のみです（WebSocket やストリームモードは対象外）。AWS WAF は、これを含む Web ACL を別のリソースタイプに関連付けることを拒否します。Firewall Manager の AWS WAF ポリシーではサポートされません。
- **コスト**。評価対象リクエストごとに追加料金が発生します。スコープダウンステートメントでコストを削減できますが、そのトラフィックはベースラインからも除外されます。そのため、サンプルではなく、保護対象のエンドポイントにスコープを設定してください。

API Security は、AWS GovCloud（米国）リージョン、中国リージョン、AWS European Sovereign Cloud を除き、AWS WAF が利用可能なすべてのリージョンで利用できます。API Portal は、アジアパシフィック（ソウル）を含む[API Gateway FAQ](https://aws.amazon.com/api-gateway/faqs/)に記載された32リージョンで利用できます。そのリソースはリージョナルであり、CloudFront を前段に置く API は米国東部（バージニア北部）でのみ検出されます。行動ベースのルールは Count で開始し、強制適用する前に、上の表のテストケースとラベルを比較してください。

## 6. ログと障害時ポリシーの検証

`terminatingRuleId`、`action`、`nonTerminatingMatchingRules`、内部のマネージドルール結果、ラベル、`ruleMatchDetails`、`oversizeFields`、パス、メソッド、リクエスト ID を確認してください。Count のマッチは、終了ルールだけを見ても確認できません。[公式のフィールド定義][S36]を使ってください。

個人データ、トークン、認証ヘッダーを最小限に抑えてください。**ログの秘匿化によって、リクエストサンプリングや Security Lake への収集が自動的に保護されるわけではありません**。サンプリング/データ保護を別途確認し、収集データを検査してください。アプリケーションログと合わせて監視の遅延やイベントの欠落を確認することは、運用上の提案です。[S15]

ALB の `waf.fail_open.enabled` は、リクエストを WAF に送信できない場合にターゲットへ転送するかどうかを制御します。デフォルト値は `false` です。有効な属性値を読み取り、期待する許可/拒否の動作を文書化してください。関連付けがあるだけでは、WAF の障害時にすべてのリクエストがブロックされるとは限りません。提案する他の障害時設定については、まずリソースの最新の公式属性を確認してください。[S18]

### 2026年11月の更新: Security analytics ダッシュボード

[2026年11月19日の発表](https://aws.amazon.com/about-aws/whats-new/2026/02/aws-waf-security-analytics-dashboard/)によると（記事は2026年11月19日付ですが、URL のパスには `2026/02` と記載されています）、AWS WAF コンソールに **Security analytics** ページが追加され、複数のリージョンの Protection Pack と CloudFront のリクエストログを1つの画面に表示できます。リクエストをアクション別にグループ化し、国、リージョン、Web ACL、リソース、ルール、ラベル、クライアント IP、ASN、JA4 フィンガープリント、パス、ホストごとにトラフィックを分類します。また、リクエスト検索もでき、ログ配信を設定する必要はありません。このページから IP アドレスや国を直接ブロックできます。この章の証跡収集に関するポイントは次のとおりです。[S51]

- **参照期間は料金プランにより異なります**。従量課金では21日間、CloudFront の無料定額プランでは7日間（フィルターフィールドが限られ、リクエスト検索は不可）、Pro 定額プラン以上では30日間です。ログデータはエクスポートできません。
- **データの保存場所:** リージョナル Protection Pack では、security analytics はデフォルトで無効です。有効にすると、集約のために完全なリクエストログが AWS リージョン外に転送・保存されます。上記のサンプリングや Security Lake と同じデータ保護上の観点で確認し、規制対象のワークロードで有効にする前に判断してください。
- **利用方法と制限:** Count ルールが追加するラベルでフィルタリングすれば、強制適用前にルールがブロックする内容を確認できます。ただし、参照期間を超える保存、エクスポート、アプリケーションログとの相関分析が必要な場合、ログ配信の代わりにはなりません。また、このページから追加したブロックは Web ACL の変更であり、セクション7の変更記録に含める必要があります。

AWS WAF が利用可能なすべての商用リージョンで追加料金なしで利用できますが、GovCloud（米国）リージョンと中国リージョンでは利用できません。

## 7. 安全な検証と段階的な展開

この JSON は **Web ACL 内の1つの Rule** であり、ACL 全体、関連付け、デプロイコマンドではありません。承認済みのテストリクエストに含まれる一意のヘッダーを Count し、経路とログ記録を確認します。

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

優先度とメトリクス名を既存の ACL と調整してください。これは悪意のあるリクエストの検出や誤検知を検証するものではありません。ステージングでは、範囲を限定した正当な Block canary を続けて実施し、リクエストがアプリケーションに到達しないことを確認します。実際の保護ルールは、業務トラフィックの再生で評価してください。Count から Block への変更、例外の期限、ロールバック担当者を記録します。

| 検証 | 期待する結果と保持する証跡 |
|---|---|
| 正当な業務用/自動 API クライアント | 成功、エラー率、p95、トークン/Challenge の結果 |
| Count/Block canary | 非終了と終了の結果、WAF/アプリケーションの相関 |
| オリジンへの直接アクセス/別のディストリビューション | 設定されたオリジン境界で拒否されること |
| ボディしきい値付近のリクエスト/大容量アップロード | サイズ超過の動作と、アプリケーションによる入力全体の検証 |
| 転送ヘッダーの欠落/偽装 | 信頼境界とルールの適用可能性 |
| 共有 NAT/分散キー/レートルールの更新 | 正当なユーザーへの影響、概算の制限、リセット |
| ACL の削除/例外/WAF の障害 | 変更の検知と、文書化された障害時の動作 |

このドキュメントの更新では、WAF/アプライアンスのデプロイ、攻撃の再現、トラフィック性能の測定は行っていません。

## 8. WAF の評価を始める前に: チームで確認する質問

AWS WAF と他のエッジプロバイダーを比較するチームが、概念実証（PoC）の前によく提起する質問は共通しています。各質問によってテストで証明できる内容が変わるため、テスト開始前に確認してください。*提案*と記した内容は設計上のガイダンスであり、それ以外は引用した AWS の情報源に基づきます。

| 質問 | 決めること | 根拠 |
|---|---|---|
| プロバイダーを並行比較するテストでは、どのように配置するか。 | *提案:* 各プロバイダーに専用のテストドメインを割り当て、プロバイダーを直列に連結するのではなく、同じ攻撃シナリオをそれぞれに送信します。直列にすると、最初のプロバイダーによるブロックで、後続のプロバイダーからトラフィックが見えなくなります。すべてのプロバイダーの結果を同じ SIEM に送り、各シナリオを検出したかどうかと重みで評価します。 | 提案 |
| 他のユーザーに影響を与えずにテストでブロックできるか。 | テストドメインが本番環境またはリリース前の環境とディストリビューションや Web ACL を共有している場合、ブロックも共有されます。*提案:* Block テストには専用のディストリビューションと Web ACL を使います。ブロックせずに検出を比較するには、ルールアクションを Count にオーバーライドします。Count でもラベルとログエントリーは追加されます（セクション3、6）。 | [S10] |
| 学習ベースのルールを評価するには、テスト期間は十分か。 | API Security のパターンルール（JWT 構造）は最初のリクエストから機能します。行動ベースの検出では、最初のベースラインまで約1日かかり、安定するまで1～2週間必要です。2週間以下の PoC では前者を完全に評価できますが、後者は部分的にしか評価できません。IP アドレスだけで特定されたクライアントは High と報告されないため、クレデンシャルヘッダーを一切含まない攻撃スクリプトでは、デフォルトの Block を確認できません（セクション5）。 | [S52] |
| クライアントの種類ごとに、どのようにトークンを取得するか。 | HTML ページでは、CloudFront の自動 SDK 挿入を使います。これは、Targeted Bot Control、ATP、または ACFP を使う CloudFront Web ACL でのみ有効で、JSON のみのレスポンスには挿入されません。また、CloudFront によるオブジェクト取得が非圧縮になり、`Range` ヘッダーも削除されるため、レイテンシやデータ転送量の比較に影響します。シングルページアプリや別ドメイン上の API では、JavaScript SDK を統合し、呼び出し元ドメインを Web ACL の **token domain** リスト（`TokenDomains`）に追加して、`x-aws-waf-token` ヘッダーでトークンを送信します。ドメインがない場合は、ラベル `awswaf:managed:token:rejected:domain_mismatch` に表示されます。ネイティブアプリではモバイル SDK を使います。*提案:* スコープダウンステートメントでサーバー間呼び出しを Targeted Bot Control から除外し、API Security とレートベースルールで保護します。 | [S70] [S57] [S58] [workbook 09](../networking/expert/09-edge-security-waf-ddos.md) |
| WebSocket はどうなるか。 | ハンドシェイクは `Upgrade: websocket` を含む HTTP `GET` であり、AWS WAF は通常のリクエストと同様に検査するため、マネージドグループがこれをブロックする場合があります（ハンドシェイクで `403`）。AWS のサンプルでは、マネージドグループより前に Upgrade ヘッダーの Allow ルールを置きます。しかし、そのヘッダーはクライアントが制御でき、Allow は評価を終了するため、このヘッダーを含むすべてのリクエストについて、それ以降のマネージドルールとレートベースルールがスキップされます（セクション3で説明した、広範な Allow を早い段階に置くリスク）。*提案:* ログの `terminatingRuleId` からブロックルールを見つけ、そのルールだけを Count にオーバーライドします。ルールグループの後に、そのルールのラベルに一致するリクエストをブロックするルールを追加します。ただし、WebSocket のパス、`GET`、`Upgrade: websocket` に一致するものは除外します（ラベル一致と `NOT` の組み合わせ）。[workbook 09](../networking/expert/09-edge-security-waf-ddos.md) で `SizeRestrictions_BODY` に使っているパターンを参考にしてください。ルールが早期に評価を終了しないため、他のマネージドルールやレートベースルールも引き続きハンドシェイクを検査します。メッセージの検証はアプリケーションで行ってください。 | [S65] |
| Amazon Bedrock に障害が発生した場合、AI Security はどう動作するか。 | Guardrails の呼び出しに失敗すると、`guardrails:call_failed` と理由を示すラベルが追加されます。デフォルトでは `Guardrails_CallFailed` ルールは Count し、メッセージは**未評価のまま通過**します（フェイルオープン）。Block にオーバーライドすると（フェイルクローズ）、Bedrock のスロットリングや、障害の繰り返し後に AWS WAF が適用する最大1分間の一時停止を含め、呼び出しに失敗している間は AWS WAF がメッセージをブロックします。AWS WAF が独自の Web ACL ごとのレート制限により保留する呼び出しは Bedrock のクォータに加算されません。そのため、Bedrock のクォータを大きくすればスロットリングには対応できますが、この制限には対応できません。レスポンス検査を有効にしている場合、レスポンス経路で内部障害が発生すると、オーバーライドの設定にかかわらずクライアントにエラーが返されます。どちらの設定でも、`call_failed` ラベルのメトリクスに CloudWatch アラームを設定してください。ロールには `bedrock:InvokeGuardrailChecks` が必要です。また、Web ACL を更新するユーザーには、そのロールに対する `iam:PassRole` が必要です。 | [S59] [S68] [S60] [S61] |
| AI コンテンツはどこで評価されるか。 | CloudFront Web ACL ではリージョンを選択できません。各エッジロケーションは、ルールグループが利用可能な最寄りのリージョンにコンテンツを送信します。そのリージョンは、閲覧者やオリジンの国の外にある場合もあります。アジアパシフィック（ソウル）はその一覧にありません（セクション1）。そのため、韓国の閲覧者からのコンテンツは韓国外で評価され、ソウルの ALB または API Gateway 用 Web ACL ではこのルールグループを使えません。サポート対象リージョンの ALB と API Gateway の Web ACL では、それぞれのリージョン内で評価されます。規制対象データのコンテンツ検査を有効にする前に確認してください。 | [S67] [S61] |
| 緊急のマネージドルールが Block に適用されるまで、どのくらいかかるか。 | 新たな CVE に対応する最新ルールは、Count アクションを持つ新しい静的バージョンで提供されます。複数のバージョンにわたる場合もあります。CVE-2026-114938 では、KnownBadInputs 1.28（2026-11-17）で `Java4Shell` ルールが3つ追加され、1.29（2026-11-19）で `Java4Shell_AUTHORIZATION_HEADER` が追加されました。セキュリティ速報2026-189は、バージョンを固定し、Count でマッチを確認してから Block にオーバーライドするよう推奨しています。また、これらのルールでは部分的な保護しか得られず、完全な対策はパッチ適用であると明記しています。変更履歴に従い、CVE に対するすべてのルールを含む最新の静的バージョンを固定してください。*提案:* マネージドルールの SNS トピック、変更履歴、バージョン固定、Count による確認、Block へのオーバーライド、変更記録（セクション7）を含む運用手順書を用意します。 | [S62] [S63] [workbook 11](../networking/expert/11-waf-rule-engineering.md) |
| 比較のために、結果はどこに送るか。 | Security analytics はコンソール内だけで利用でき、エクスポートできません。SIEM との比較には、Firehose、S3、CloudWatch Logs を通じてログを配信してください（セクション6）。 | [S51] [S15] |
| Shield Advanced では何が対象になるか。 | 保護対象リソースについて、Shield Advanced は AWS WAF の料金を最大1,500 WCU とデフォルトのボディ検査サイズまで負担しますが、Bot Control や Fraud Control などの**プレミアムルールセットは対象外**です。2027年2月の料金変更と合わせて、これらの費用を別途見積もってください（セクション1）。 | [S64] |

回答はセクション7の検証表とともに PoC 計画に記録してください。会議メモや会話にしか残っていない回答は、証拠になりません。

## 続けて学ぶ

- [多層防御とインシデント対応](./13-defense-in-depth-incident-response.md)
- [Palo Alto と Fortinet の NGFW](./15-ngfw-paloalto-fortinet.md)
- [GWLB と GENEVE](./16-gwlb-geneve-inspection.md)
- [章末クイズ](../quizzes/security/14-waf-edge-api-security-quiz.md)

## 参考資料と調査の根拠

一次資料は2026-10-15に参照しました。S44～S54と日付付きの更新リンクは2026-12-15に、S55～S70は2026-12-16に参照しました。変更を行う前に、選択した製品/ブランチのアドバイザリと制約を再確認してください。

- [S01: Kubernetes: CVE-2025-1974][S01]
- [S09: AWS WAF: Web ACL の関連付け][S09]
- [S10: AWS WAF: ルールアクション][S10]
- [S11: AWS WAF: ボディ検査サイズ][S11]
- [S12: AWS WAF: サイズ超過したリクエストコンポーネント][S12]
- [S13: AWS WAF: 転送された IP アドレス][S13]
- [S14: AWS WAF: レートベースルール][S14]
- [S15: AWS WAF: ログ記録][S15]
- [S16: CloudFront: ALB オリジンへのアクセス制限][S16]
- [S17: CloudFront: VPC origin][S17]
- [S18: ALB: 属性][S18]
- [S36: AWS WAF: ログフィールド][S36]
- [S37: AWS WAF: レート評価ウィンドウ][S37]
- [S43: AWS WAF: レートルールに関する注意事項][S43]
- [S44: AWS WAF: 保護可能なリソース][S44]
- [S45: AWS Amplify: ファイアウォール（Amplify マネージドファイアウォール）][S45]
- [S46: AWS Amplify: アプリへのカスタムファイアウォールの追加][S46]
- [S47: AWS Amplify: 料金と利用上限][S47]
- [S48: Amplify Hosting: ホストされたサイトのファイアウォールサポート][S48]
- [S49: Amazon Lightsail: ディストリビューションのセキュリティ制御][S49]
- [S50: ALB: WAF HTTP/2 traffic inspection behavior（ターゲットグループ属性）][S50]
- [S51: AWS WAF: Protection Pack の Security analytics][S51]
- [S52: AWS WAF: API Security][S52]
- [S53: Amplify Hosting: ファイアウォールの料金][S53]
- [S54: Amazon Lightsail API: UpdateDistribution][S54]
- [S55: CloudFront: カスタムオリジン上のファイルへのアクセス制限][S55]
- [S56: AWS ブログ: サードパーティ製ファイアウォールを使ったオンプレミス Web サーバーの CloudFront オリジンセキュリティ強化][S56]
- [S57: AWS ブログ: AWS WAF JavaScript 統合とトークンドメイン][S57]
- [S58: AWS Knowledge Center: AWS WAF モバイル SDK のトークンドメイン不一致][S58]
- [S59: AWS WAF: AI Security のコンポーネント（Amazon Bedrock 呼び出しの失敗）][S59]
- [S60: AWS WAF: AI Security 用 IAM ロール][S60]
- [S61: AWS WAF: AI Security ルールグループの追加][S61]
- [S62: AWS セキュリティ速報 2026-189][S62]
- [S63: AWS WAF: AWS Managed Rules の変更履歴][S63]
- [S64: AWS ブログ: AWS WAF と Shield Advanced の合算コストの見積もり][S64]
- [S65: AWS ブログ: CloudFront VPC origin 経由の WebSocket ストリーミング][S65]
- [S66: Amazon VPC: AWS IP アドレス範囲の通知][S66]
- [S67: AWS WAF: AI Security][S67]
- [S68: AWS WAF: AI Security のテストとデプロイ][S68]
- [S69: CloudFront: オリジン相互 TLS の有効化][S69]
- [S70: AWS WAF: CloudFront との SDK 自動統合][S70]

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
[S44]: https://docs.aws.amazon.com/waf/latest/developerguide/how-aws-waf-works-resources.html
[S45]: https://docs.aws.amazon.com/amplify/latest/userguide/WAF-integration.html
[S46]: https://docs.aws.amazon.com/amplify/latest/userguide/customize-your-app-firewall-custom.html
[S47]: https://docs.aws.amazon.com/amplify/latest/userguide/pricing.html
[S48]: https://docs.aws.amazon.com/amplify/hosting/userguide/WAF-integration.html
[S49]: https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-distribution-security.html
[S50]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html
[S51]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-security-analytics.html
[S52]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-api-security.html
[S53]: https://docs.aws.amazon.com/amplify/hosting/userguide/waf-pricing.html
[S54]: https://docs.aws.amazon.com/lightsail/2016-11-28/api-reference/API_UpdateDistribution.html
[S55]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-overview.html
[S56]: https://aws.amazon.com/blogs/networking-and-content-delivery/how-to-enhance-cloudfront-origin-security-of-on-premise-web-servers-using-third-party-firewalls/
[S57]: https://aws.amazon.com/blogs/networking-and-content-delivery/optimizing-web-application-user-experiences-with-aws-waf-javascript-integrations/
[S58]: https://repost.aws/knowledge-center/waf-mobile-sdk-troubleshoot
[S59]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-components.html
[S60]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-role.html
[S61]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-rg-using.html
[S62]: https://aws.amazon.com/security/security-bulletins/2026-189-aws/
[S63]: https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-changelog.html
[S64]: https://aws.amazon.com/blogs/aws-cloud-financial-management/how-to-estimate-your-aws-waf-and-aws-shield-advanced-costs/
[S65]: https://aws.amazon.com/blogs/networking-and-content-delivery/private-ai-agent-with-websocket-streaming-over-cloudfront-vpc-origins-and-the-next-generation-of-opensearch-serverless-for-knowledge-retrieval/
[S66]: https://docs.aws.amazon.com/vpc/latest/userguide/subscribe-notifications.html
[S67]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security.html
[S68]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-deploying.html
[S69]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-enable-mtls-distributions.html
[S70]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-challenge-javascript-sdk-injection.html
