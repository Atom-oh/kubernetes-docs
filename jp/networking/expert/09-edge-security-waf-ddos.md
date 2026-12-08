# 09. エッジセキュリティ: WAF と DDoS 防御

> **最終更新日**: 2026年11月30日
> **ラボの範囲**: 机上演習のみです。Count モードのルール計画を紙に書きます。このワークブックでは、Web ACL、ディストリビューション、Shield サブスクリプション、ロードバランサー、Kubernetes オブジェクトを作成せず、どのシステムにも攻撃トラフィックや負荷トラフィックを送信しません。
> **検証状況**: AWS WAF、AWS Shield、Amazon CloudFront の開発者ガイド、AWS WAF API リファレンス、DDoS 耐性に関する AWS ホワイトペーパー、RFC 4987、OWASP Top 10 2021 のページを確認しました。ルールはデプロイしておらず、トラフィックも測定していません。演習の数値は計算例であり、観測値ではありません。

このワークブックを終えると、攻撃が標的とするレイヤーを特定し、攻撃が経路の**どこで**どの制御によって止まるかを説明し、測定に基づく期待値とロールバックのトリガーを含む、まず Count モードで始める AWS WAF ルール計画を作成できるようになります。また、インターネットから直接到達できるオリジンがあると、攻撃者にとってすべてのエッジ制御が任意のものになってしまう理由も説明できるようになります。

この章では、[ワークブック 08](./08-cdn-edge-delivery.md#edge-origin-path) のエッジからオリジンへの経路（CloudFront → VPC origin → internal ALB）を前提とし、再解説はしません。サーバー自体のホストファイアウォールについては[初心者向け 06](../beginner/06-firewalls-host-security.md)を参照してください。WAF の配置、ルール順序に関する落とし穴、リクエストボディの検査制限、転送されたクライアント IP、ログフィールドの全一覧については[「WAF、エッジ、API セキュリティ」](../../security/14-waf-edge-api-security.md)で扱います。このワークブックでは繰り返さず、該当セクションへのリンクを示します。Pod レベルのルールは[ネットワークポリシー](../../security/04-network-policies.md)、Ingress 側については[AWS Load Balancer Controller](../03-aws-lb-controller.md)を参照してください。コントローラーのドキュメントでは `alb.ingress.kubernetes.io/scheme: internet-facing` の例を使っていますが、**このコースのエッジ設計では ALB は internal**（`alb.ingress.kubernetes.io/scheme: internal`）で、CloudFront VPC origin の背後に配置されます。そのため、例ではこの値だけを置き換えて読んでください。BGP を使った Anycast ルーティングについては[ワークブック 02](./02-routing-policy-convergence.md)、TCP ハンドシェイクについては[ネットワークの基礎 第 2 部](../../basics/06-network-fundamentals-part2.md)を参照してください。

**準備するもの:** テキストエディターと AWS のドキュメント。AWS アカウントは不要です。自分で設計を構築すると、AWS WAF の料金（Web ACL ごと、ルールごと、100 万リクエストごとの料金に加え、Bot Control、アカウント乗っ取り防止、Anti-DDoS ルールグループ（Shield Advanced に含まれる場合を除く）、CAPTCHA、Challenge、1,500 WCU を超える容量、ログ記録の追加料金）、CloudFront とロードバランサーの料金が発生します。また、AWS Shield Advanced に登録する場合は、料金ページに記載された、1 年契約で月額 3,000 ドルからの料金がかかります。**費用と後片付けは、学習者自身の責任です。** 書面で承認されたテスト計画がない限り、自分のリソースに対するものを含め、攻撃トラフィックを使ったテストは絶対に行わないでください。

## 1. 答えを考えながら読む

試験範囲は読む内容を選ぶためだけに使います。数値と挙動は、最初の列にある公式ページに基づいています。

| 読む資料 | 対応する試験範囲 | 自分の言葉で答える質問 |
|---|---|---|
| [AWS Shield Standard の概要](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-standard-summary.html)、[CloudFront と Route 53 における Shield の緩和ロジック](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-event-mitigation-logic-continuous-inspection.html) | ANS-C01 ドメイン 4「ネットワークセキュリティ、コンプライアンス、ガバナンス」、タスク 4.1（AWS WAF と AWS Shield を使ったインバウンドトラフィックフローの保護） | CloudFront ディストリビューションを狙った SYN flood が、なぜオリジンでの SYN flood にならないのか。 |
| [ルールアクションの使用](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html)、[レートベースルールの設定](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html)、[Web リクエストのラベル付け](https://docs.aws.amazon.com/waf/latest/developerguide/waf-labels.html) | ドメイン 4、タスク 4.1（脅威モデル、緩和戦略） | リクエストの評価を終了させるアクションと、後続のルールに評価を続けさせるアクションはそれぞれどれか。 |
| [AWS Shield Advanced の機能](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-capabilities.html)、[Anti-DDoS マネージドルールグループ](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-anti-ddos.html) | ドメイン 4、タスク 4.1 | Shield Advanced は Shield Standard にない何を追加し、事前に何を必要とするか。 |
| [保護のテストと調整](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing.html)、[Web ACL トラフィックのログ記録](https://docs.aws.amazon.com/waf/latest/developerguide/logging.html)、[サンプリングされたリクエストの表示](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-view-sample.html) | ドメイン 4、タスク 4.2（モニタリングとログ記録によるセキュリティの検証と監査） | ルールを Count モードにした場合にマッチしたことは、ログのどのフィールドで分かるか。 |
| [OWASP Top 10 2021](https://owasp.org/Top10/2021/) | ドメイン 4、タスク 4.1（一般的なセキュリティ脅威） | 10 個のカテゴリのうち、エッジ WAF でリスクを軽減できるものと、アプリケーションでしか修正できないものはそれぞれどれか。 |

読んだ後、クライアントから Pod までの経路を描き、セクション 2 の各攻撃がどこで止まるかを記してください。攻撃の停止箇所を示せない設計レビューでは、その攻撃を網羅したことになりません。

## 2. 脅威レイヤー: 各攻撃が枯渇させるもの

攻撃が使い果たそうとしているリソースが何か、つまり、リンク帯域幅、接続状態、TLS 処理の CPU、アプリケーション処理のどれかを考えると、攻撃の位置付けが分かりやすくなります。

| レイヤー | 攻撃 | 仕組み | 枯渇させるもの |
|---|---|---|---|
| L3 | **UDP リフレクション** | 攻撃者は小さな UDP リクエストの送信元として被害者のアドレスを偽装し、サードパーティのサーバー（DNS、NTP、SSDP、CLDAP、Memcached、CharGen、QOTD）に送信します。サーバーは、より大きな応答を被害者に返します。DNS について、AWS ホワイトペーパーでは増幅率を 28～54 倍としています。 | リンクとネットワークの容量 |
| L4 | **SYN flood** | 3 ウェイハンドシェイク（[第 2 部](../../basics/06-network-fundamentals-part2.md)）を完了しない SYN を大量に送信します。 | リスナーの半開接続用バックログ（[RFC 4987](https://www.rfc-editor.org/rfc/rfc4987.html) §2.2）。リンクを埋め尽くす必要はありません。 |
| L6 | **TLS の悪用** | ハンドシェイクとして提示される解読不能なデータ、終わりのない再ネゴシエーション、またはセッションの急速な開始と終了。 | TLS を終端する側の CPU |
| L7 | **HTTP flood** | 正当なユーザーのものに見えるリクエスト。人間の閲覧を模倣する場合もあります。 | アプリケーションの処理能力。少ないトラフィック量でも十分な場合があります。 |
| L7 | **キャッシュ回避** | CDN がすべてのリクエストを転送せざるを得ないよう、クエリ文字列を変えながら HTTP flood を行います（[ワークブック 08](./08-cdn-edge-delivery.md) のセクション 5）。 | キャッシュ背後にあるオリジンの処理能力 |
| L7 | **エクスプロイトの試行** | 既知の脆弱性クラスを狙うペイロード（セクション 4）。 | 機密性と完全性。処理能力ではありません。 |
| L7 | **ボット、スクレーパー、クレデンシャルスタッフィング** | 自動化されたコンテンツの窃取と、漏えいしたユーザー名・パスワードの組み合わせを使ったログイン試行。 | ビジネスロジックとアカウント。ホワイトペーパーでは、これらは厳密には DDoS ではないものの、DDoS のように見えると説明しています。 |

ここから 2 つのことが分かります。第一に、リフレクション攻撃には送信元アドレスを偽装する能力が必要です。送信元アドレス検証を適用するネットワーク（[BCP 38](https://www.rfc-editor.org/info/bcp38)）では、それができません。第二に、L7 攻撃は正しい形式のトラフィックです。そのため、パケットの妥当性だけを確認する制御では止められず、リクエストを読み取る制御が必要です。

## 3. 各攻撃が止まる場所

| 攻撃 | 停止する場所 | 仕組み | 担当者 |
|---|---|---|---|
| UDP リフレクション | CloudFront エッジ | Shield の緩和策は、Web アプリケーションにとって有効なトラフィックだけを通します。CloudFront は正しい形式の接続だけを受け付けます。 | AWS（自動） |
| SYN flood | CloudFront エッジ | Shield の TCP SYN プロキシが、接続がサービスに到達する前にハンドシェイクを検証します（ステートレスな SYN cookie）。 | AWS（自動） |
| TLS の悪用 | CloudFront エッジ | TLS はエッジで終端されるため、オリジンに届くのは正しい形式のリクエストだけです（[ワークブック 08](./08-cdn-edge-delivery.md) のセクション 7）。 | AWS（自動） |
| HTTP flood、キャッシュ回避 | エッジの WAF Web ACL | レートベースルール、Anti-DDoS マネージドルールグループ、Challenge | あなた |
| エクスプロイトの試行 | WAF Web ACL、その後アプリケーション | 最初のフィルターとしてのマネージドルールグループ、アプリケーションでの入力検証と認可 | あなた |
| クレデンシャルスタッフィング | WAF（アカウント乗っ取り防止）、その後アプリケーション | 盗まれた認証情報の検証とログイン回数の制限、アプリケーションでの MFA とロックアウトポリシー | あなた |
| オリジンを直接狙う攻撃 | オリジンへのパブリック経路がない場合を除き、**どこでも止まらない** | オリジンの隠蔽（セクション 8） | あなた |

**SYN cookie** を使うと、リスナーは SYN-RECEIVED 状態の接続について状態を保持しなくて済みます。サーバーは SYN-ACK のシーケンス番号に必要な情報をエンコードし、有効な ACK が返ってきたときに状態を再構築します（[RFC 4987](https://www.rfc-editor.org/rfc/rfc4987.html) §3.6）。AWS ホワイトペーパーでは、エッジサービスによるステートレスな SYN flood 緩和について、SYN cookie で受信接続を検証してから転送すると説明し、最新のオペレーティングシステムでは SYN cookie がデフォルトで有効になっていると述べています。CloudFront はオリジンとの永続的な接続も維持するため、閲覧者の新しい接続が、新たなオリジン接続になるわけではありません。AWS WAF もセキュリティグループも、これらの仕組みの代わりにはなりません。AWS WAF は HTTP リクエストを検査するため、接続が確立された後にのみ機能します。セキュリティグループは送信元、プロトコル、ポートに基づいて許可または拒否するだけで、レートは制限しません。

**吸収**には、フラッドより大きな容量が必要です。CloudFront に対する Shield の緩和策についての AWS のページでは、CloudFront は DNS によるトラフィック誘導と Anycast ルーティングを組み合わせ、攻撃の発生源近くで緩和し、障害を局所化すると説明しています。これはワークブック 08 の説明とも一致します。DNS は各閲覧者を POP に誘導し、攻撃トラフィックは 1 つのオリジンではなく複数の POP に到達します。Shield の緩和策はエッジサービスに統合されており、ホワイトペーパーによれば、これにより緩和までの時間は数分から 1 秒未満に短縮されます。

**拒否されたトラフィックの料金:** ホワイトペーパーによると、CloudFront または AWS WAF が拒否したリクエストについては、HTTP リクエスト料金もデータ転送アウト料金も発生しません。WAF がブロックしたリクエストでは、WAF のリクエスト検査料金は発生しますが、オリジンの処理能力は消費しません。

**実務上のポイント:** エッジはトラフィック量を抑えますが、誰が何をしてよいかは判断しません。AWS WAF はエクスプロイトや不正利用の対象範囲を狭めますが、[認可はアプリケーション側で行います](../../security/14-waf-edge-api-security.md)（同章のセクション 1）。業務上の操作に対するチェックが WAF だけの設計では、単一障害点が生じます。

## 4. OWASP Top 10 2021 とエッジ WAF でできること

[OWASP Top 10 2021](https://owasp.org/Top10/2021/) には、A01 から A10 までの Web アプリケーションのリスクカテゴリが 10 個あります。その後、OWASP は 2025 年版を公開していますが、このワークブックでは 2021 年の一覧を使います。AWS は、コアルールセットについて、Top 10 などの OWASP の刊行物に記載された「高リスクでよく発生する脆弱性の一部」に対する保護を提供すると説明しています。マネージドルールは、既知のリクエストパターンに対するフィルターとして扱い、カテゴリ全体を網羅するものとは考えないでください。

| 2021 年のカテゴリ | エッジ WAF ができること（AWS マネージドルールグループの例） | アプリケーションまたはプラットフォームでしかできないこと |
|---|---|---|
| A01 アクセス制御の不備 | 限定的。リクエスト自体は正当なものに見えます。 | すべてのリクエストに対するオブジェクト単位の認可 |
| A02 暗号化の失敗 | WAF では対応できません。 | すべての区間での TLS（[ワークブック 08](./08-cdn-edge-delivery.md) のセクション 7）、鍵とデータの取り扱い |
| A03 インジェクション | SQL インジェクションルール（`AWSManagedRulesSQLiRuleSet`、200 WCU）、コアルールセットのクロスサイトスクリプティングルール | パラメーター化クエリ、出力エンコーディング |
| A04 安全でない設計 | 対応できません。 | 脅威モデリング、業務上の制限 |
| A05 セキュリティ設定の不備 | 間接的な対応 | 設定のレビュー。パブリックに到達可能なオリジンは、エッジ設計上の設定ミスです（セクション 8）。 |
| A06 脆弱で古いコンポーネント | 既知の悪意ある入力（`AWSManagedRulesKnownBadInputsRuleSet`、200 WCU）。例: Log4j と Java デシリアライゼーションのパターン。 | パッチ適用。WAF ルールで得られるのは時間だけです。 |
| A07 識別と認証の失敗 | アカウント乗っ取り防止（`AWSManagedRulesATPRuleSet`、50 WCU、有料） | MFA、ロックアウト、セッション管理 |
| A08 ソフトウェアとデータの整合性の失敗 | 対応できません。 | 署名付きアーティファクト、サプライチェーン制御 |
| A09 セキュリティログとモニタリングの失敗 | WAF ログとメトリクスは、判断材料の 1 つです（セクション 9）。 | 複数レイヤーにまたがる相関分析とアラート |
| A10 サーバーサイドリクエストフォージェリ（SSRF） | EC2 メタデータの持ち出し試行を検出するコアルールセットのルール（`EC2MetaDataSSRF_*`） | アプリケーションでの送信制御と URL 検証 |

コアルールセット（`AWSManagedRulesCommonRuleSet`）の容量は 700 WCU です。また、たとえば `SizeRestrictions_BODY` は 8 KB を超えるリクエストボディをブロックします。これはアップロードパスで誤検知がよく発生する原因の 1 つです（セクション 10）。

## 5. AWS WAF の仕組み

**Web ACL。** AWS WAF コンソールでは、Web ACL は現在 **保護パック（Web ACL）** と呼ばれています。このワークブックでは「Web ACL」と表記します。Web ACL にはルールとルールグループのほか、どのルールも評価を終了させなかったリクエストに適用される**デフォルトアクション**（Allow または Block）が含まれます。各リソースに関連付けられる Web ACL は最大 1 つで、1 つの Web ACL で複数のリソースを保護できます。

**スコープ。** CloudFront 用の Web ACL は**グローバル**であり、リージョンは固定で米国東部（バージニア北部）です。CLI では `--scope=CLOUDFRONT --region=us-east-1` を指定します。API と SDK では `us-east-1` エンドポイントを使います。CloudFront ディストリビューションに関連付けた Web ACL を、別の種類のリソースに関連付けることはできません。ALB などのリージョナルリソースには、そのリソースがあるリージョンの別の `REGIONAL` Web ACL が必要です。

**ルール、ルールグループ、順序。** ルールはステートメントとアクションで構成されます。ルールグループは再利用可能なルールの集合で、自分で作成したものか、**マネージドルールグループ**（AWS Managed Rules、AWS Marketplace の販売者）のいずれかです。AWS WAF は数値の小さい優先度から順にルールを評価し、あるルールが評価を終了させるか、すべてのルールを評価し終えるまで続けます。ルールグループ内では、そのグループ独自の優先度が適用されます。順序に関する落とし穴（早い段階での広範な Allow、グループ全体の除外）については、[security/14 のセクション 3](../../security/14-waf-edge-api-security.md)を参照してください。

**アクション:**

| アクション | 評価を終了するか | 動作 |
|---|---|---|
| Allow | はい | リクエストを保護対象リソースに転送します。独自のルールでカスタムリクエストヘッダーを挿入できます。 |
| Block | はい | デフォルトでは保護対象リソースが `403 (Forbidden)` を返します。独自のルールでカスタムレスポンスを定義できます。 |
| Count | いいえ | マッチをカウントし、次のルールに進みます。ラベルとカスタムリクエストヘッダーを追加できます。 |
| CAPTCHA | トークンによって異なります | 有効かつ有効期限内のトークンがあれば、Count と同様に動作します。トークンがない、無効、または期限切れの場合はブロックし、クライアントが表示できる場合は CAPTCHA パズルを送信します。 |
| Challenge | トークンによって異なります | トークンの扱いは CAPTCHA と同じですが、パズルの代わりにブラウザーに対するサイレントチャレンジを行います。 |

CAPTCHA と Challenge が動作するのは、ブラウザーがセキュアコンテキストで HTTPS エンドポイントにアクセスする場合のみで、どちらも追加料金が発生します。ブラウザーではない API クライアントは回答できないため、マシン向け API は別途テストしてください。AWS WAF には、アプリからのリクエストにトークンを追加するアプリケーション統合 SDK もあります。AWS は **Monetize** アクション（HTTP `402 Payment Required`、CloudFront Web ACL のみ、評価終了アクション、レートベースルールでは使用不可）も追加していますが、このワークブックの範囲外です。

**レートベースルール。** レートベースルールは、**集計対象**（たとえば送信元 IP）ごとに、60、120、300、600 秒の**評価ウィンドウ**（デフォルトは 300 秒）でリクエストを数え、**上限**（最小値は 10）を超えた集計対象からの、それ以降のマッチするリクエストにアクションを適用します。アクションは Allow 以外ならどれでも指定できます。**スコープダウンステートメント**を使うと、カウントとアクションの対象となるリクエストを、たとえば `/login` への `POST` のみに限定できます。設計時には、次の動作を考慮してください。

- AWS WAF は、直近のリクエストほど重みを大きくするアルゴリズムでレートを推定するため、正確に設定値で制限するのではなく、設定値の近くで制限します。
- ガイドによると、レートはウィンドウとは独立して頻繁に確認され、API リファレンスでは約 10 秒ごととされています。制限が始まるまで、数分間はリクエストが非常に速いペースで到着する場合があります。また、レートが下がった後もしばらく制限が続くことがあり、通常は 30 秒未満です。
- 上限、ウィンドウ、集計方法、転送された IP の設定、またはスコープを変更すると、**カウントがリセット**され、最大 1 分間、レート制限が一時停止することがあります。
- レートベースステートメントを別のステートメント（たとえば `NotStatement`）の中にネストすることはできませんが、そのスコープダウンステートメントにはネストできます。
- IP のみで集計する場合、`GetRateBasedStatementManagedKeys` で現在制限中のアドレスを一覧表示できます。

CloudFront → ALB → Ingress の経路において、どのクライアントアドレスを集計するかについては、[security/14 のセクション 5](../../security/14-waf-edge-api-security.md)を参照してください。

**ラベル。** ラベルは、マッチしたルールがリクエストに付与するメタデータです。同じ Web ACL の評価が続く間は保持され、後続のルールが**ラベルマッチステートメント**を使って参照できます。独自のラベルの形式は `awswaf:<account id>:<rulegroup or webacl>:<name>:<namespace>:...:<label name>`、マネージドルールグループのラベルの形式は `awswaf:managed:<vendor>:<rule group name>:...` です。たとえば `awswaf:managed:aws:core-rule-set:NoUserAgent_Header` のようになります。AWS Managed Rules のすべてのルールグループがラベルを追加します。基本的なパターンは、ルールを Count に設定してラベルだけを付け、その後に続くルールでラベルの組み合わせに基づいて判断することです。ラベルからは CloudWatch のラベルメトリクスも生成されます。

**マネージドルールのオーバーライド。** 異なるスイッチが 2 つあります。

| オーバーライド | 動作 | テストに使うか |
|---|---|---|
| **ルールアクションのオーバーライド**（`RuleActionOverrides`、グループ内のルールごと） | マッチしたリクエストは、そのルールのアクションがオーバーライドされたものとして処理されます。たとえば Count にすると、グループ内の他のルールの評価は続きます。 | はい。ルールグループをテストする方法として、ドキュメントで推奨されています。 |
| **ルールグループの戻り値アクションを Count にオーバーライド** | グループは通常どおり評価を行い、最初に評価を終了させるマッチで停止します。Web ACL に返される結果だけが Count に変わります。 | いいえ。ガイドによると、グループ内での評価方法は変わらないため、そのリクエストについて後続のルールは実行されません。 |

`RuleActionOverrides` は、2022 年 10 月に旧設定の `ExcludedRules` に取って代わりました。

**容量（WCU）。** Web ACL 容量ユニットは、ルールの実行に必要なリソースを示すもので、トラフィックの検査方法を変えるものではありません。単純なステートメントは、正規表現パターンセットや JSON ボディ検査などよりも低コストです。ルールグループには、作成時に決められる**変更不可の容量**（最大 5,000 WCU）があり、Web ACL でグループを使うと、現在の内容ではなく、その容量分が消費されます。Web ACL で使用できる容量は最大 5,000 WCU です。基本料金には 1,500 が含まれ、それを超える容量には段階制の追加料金が発生します。デプロイ前にルール一覧の容量を確認するには、`CheckCapacity` API を使います。

**伝播。** 変更がすべてのロケーションに反映されるまで、数秒から数分かかります。そのため、短時間のあいだ、あるロケーションでは新しいアクションが適用されていても、別のロケーションでは以前のアクションが適用されていることがあります。

### 2026 年 11 月の更新: WAF 料金体系の簡素化を発表

[2026 年 11 月 23 日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/)によると、**2027 年 2 月 1 日**から AWS WAF の料金体系は、保護するリソース、WAF が検査するトラフィック、適用する保護レベルの 3 つの要素に簡素化されます。Web ACL ごと、ルールごと、ルールグループのサブスクリプション、容量の段階制料金は廃止され、ルールの追加や変更によって料金が変わることもなくなります。このワークブックに記載された料金の説明（準備事項に記載した料金一覧と、上記の 1,500 WCU を超える容量の段階制料金）は、切り替えまで適用される現行モデルに基づいています。2027 年 2 月以降の費用を見積もる場合は、[新しい料金ページ](https://aws.amazon.com/waf/pricing/)を確認してください。

## 6. AWS Shield Standard と Shield Advanced

| | Shield Standard | Shield Advanced |
|---|---|---|
| 料金と有効化 | 追加料金なしで、すべての AWS 顧客に自動適用 | サブスクリプション制。料金ページには、1 年契約で自動更新される月額 3,000 ドルからの料金が記載されています。明示的に追加したリソースのみが保護対象です（または AWS Firewall Manager の Shield Advanced ポリシーを通じて追加したリソース）。 |
| 保護範囲 | 最も一般的で頻繁に発生するネットワーク層とトランスポート層の攻撃。CloudFront ディストリビューション、Route 53 ホストゾーン、Global Accelerator の標準アクセラレーターは、既知のすべてのネットワーク層およびトランスポート層の攻撃に対する保護を受けます。 | CloudFront、Route 53 ホストゾーン、Global Accelerator の標準アクセラレーター、Elastic IP アドレス（およびその背後にある EC2 インスタンスと NLB）、ALB、Classic Load Balancer |
| アプリケーション層（L7） | 単独では対応なし。L7 は WAF が担当します。 | AWS WAF Web ACL を使用します。保護対象リソースの標準的な WAF 料金は、1,500 WCU とデフォルトのボディサイズまでカバーされます。Bot Control、CAPTCHA、1,500 WCU を超える容量、より大きなボディの検査はカバーされません。サブスクリプションには Anti-DDoS ルールグループも追加料金なしで含まれ、支払いアカウントごとに月間 500 億リクエストまで AWS WAF リクエスト料金がカバーされます（超過分は 100 万リクエストごとに 0.15 ドル）。 |
| 自動 L7 緩和 | なし | 次の段落を参照してください。 |
| 対応チーム | なし | 攻撃中の支援とカスタム緩和策を提供する **Shield Response Team（SRT）**。Business Support または Enterprise Support プランが必要です（DDoS 耐性ホワイトペーパーでは Business Support+ または Enterprise Support と記載）。 |
| 検出 | 自動 | Route 53 ヘルスチェックを使ったヘルスベースの検出。「**プロアクティブエンゲージメント**」（SRT からの連絡）にはヘルスチェックが必要です。 |
| コスト保護 | なし | 攻撃に起因する一部のスケーリング料金に対する Shield Advanced サービスクレジット |
| 可視性 | サービスメトリクス以外はなし | コンソール、API、CloudWatch メトリクスでのイベント詳細、保護グループ |

**2026 年の自動 L7 緩和。** 2026 年 3 月 26 日以降、**Anti-DDoS マネージドルールグループ**（`AWSManagedRulesAntiDDoSRuleSet`、50 WCU。通常の AWS WAF では追加料金が発生し、Shield Advanced サブスクリプションでは追加料金なしで含まれます）は、AWS による HTTP リクエストフラッド対策のデフォルトのソリューションです。既存の顧客は引き続き利用できますが、このルールグループは Shield Advanced の Layer 7 自動緩和機能に取って代わるものです。このルールグループはトラフィックをリソースのベースラインと比較し、イベント中はすべてのリクエストに `awswaf:managed:aws:anti-ddos:event-detected` のラベルを付け、疑わしい送信元には信頼度別にラベル（`low-`、`medium-`、`high-suspicion-ddos-request`）を付けます。ソフト緩和策としてサイレント Challenge を送り（Challenge 可能とラベル付けできるのは `GET` リクエストのみ）、ハード緩和策としてブロックします。従来の Shield Advanced 機能では 150 WCU のルールグループを追加し、ベースラインの学習に 24 時間から 30 日を要します。Count または Block を選択でき、CDN の背後にある ALB では、CDN が元のクライアント属性を転送しない可能性があるため、効果が低くなります。AWS は、代わりに CloudFront ディストリビューションで有効にすることを推奨しています。

## 7. 参照経路における多層防御

![エッジセキュリティのアニメーション。① ボットネットが CloudFront エッジに L3/L4 フラッド（UDP リフレクションと SYN flood）を送信する。Shield がそこで吸収し、オリジンには何も到達しない。② ボットが /login に正しい形式の HTTPS flood を送信する。L3/L4 のチェックは通過するが、WAF Web ACL のレートベースルール（名前の例: rate-login）がブロックし、クライアントは 403 Forbidden を受け取る。③ 正当な GET は Shield を通過する。WAF ルールが評価を終了させないため、Web ACL のデフォルトアクション Allow が転送する。④ CloudFront は VPC origin を通じて接続する。プライベートサブネットにあるサービス管理の ENI、10.0.11.25 が internal ALB、10.0.12.40 への接続を開始する。そのセキュリティグループが許可するのは、CloudFront-VPCOrigins-Service-SG またはオリジン向けプレフィックスリストのみ。⑤ scheme internal の Ingress から作成された ALB は、Pod IP 10.0.13.31 に転送する。その NetworkPolicy は ALB サブネットからの接続のみを許可し、Pod は 200 を返す。インターネット向けロードバランサーはなく、パブリック CIDR を許可するインバウンドルールもない。](../../.gitbook/assets/en-networking-expert-09-edge-security-waf-ddos-anim-0.svg)

| レイヤー | 制御 | 許可するもの | 有効性を示す証拠 |
|---|---|---|---|
| エッジネットワーク | Shield Standard、CloudFront（DNS による誘導、Anycast、SYN プロキシ、エッジでの TLS） | 正しい形式の HTTP(S) 接続 | ネットワーク層のイベント中にオリジン負荷が変化しないこと。サブスクリプションに加入している場合は Shield Advanced のイベントデータ。 |
| エッジアプリケーション | グローバル Web ACL（`CLOUDFRONT` スコープ、us-east-1） | どのルールも評価を終了させなかったリクエスト。その後、デフォルトアクションが適用されます。 | WAF ログの `terminatingRuleId`、`action`、ラベル |
| オリジン経路 | VPC origin から internal ALB へ（[ワークブック 08](./08-cdn-edge-delivery.md#edge-origin-path)） | CloudFront のみ。ALB にはプライベートアドレスのみが割り当てられます。 | インターネット経路がなく、テスト対象となる経路もありません。 |
| ALB セキュリティグループ | `CloudFront-VPCOrigins-Service-SG`（自分のディストリビューション）または管理対象プレフィックスリスト `com.amazonaws.global.cloudfront.origin-facing`（任意のディストリビューション）からのインバウンドのみ | CloudFront の VPC origin ENI | セキュリティグループのルール。ALB アクセスログには、VPC origin サブネットのアドレスのみが記録されると想定します。 |
| Ingress | `alb.ingress.kubernetes.io/scheme: internal` および `target-type: ip` を設定した AWS Load Balancer Controller（[AWS Load Balancer Controller](../03-aws-lb-controller.md)） | 定義したリスナールール | Ingress イベント、ターゲットのヘルス |
| Pod | ALB サブネットを指定した `ipBlock` からの NetworkPolicy ingress（[ネットワークポリシー](../../security/04-network-policies.md#kubernetes-networkpolicy-spec)） | ALB ノードからの接続 | 有効になっている場合、CNI のポリシーログに記録される拒否接続 |
| ホスト | ホストファイアウォール（[初心者向け 06](../beginner/06-firewalls-host-security.md)） | ノードが提供する必要のあるポート | ファイアウォールのカウンター |
| アプリケーション | 認証と認可 | ユーザーに許可された操作 | アプリケーションの監査ログ |

**Pod が認識する送信元アドレス。** ALB はプロキシです。ELB のガイドによると、サーバーアクセスログに記録されるのはロードバランサーの IP アドレスのみであり、クライアントのアドレスは `X-Forwarded-For` で届きます。この値を信頼できるのは、適切に保護されたシステムが追加した場合だけです。したがって、Pod IP をターゲットとする場合に Pod から見えるのは ALB ノードのプライベートアドレスであり、上記の NetworkPolicy では ALB サブネットを指定しています。Kubernetes のドキュメントでは、アドレスの書き換えが NetworkPolicy の処理前に起きるか後に起きるかは、ネットワークプラグイン、クラウドプロバイダー、Service の実装によって異なると警告しています。そのため、ルールを信頼する前に CNI で観測される送信元を確認してください。また、適用を強制するプラグインがなければ NetworkPolicy は効果がないことも忘れないでください。

**Web ACL は 1 つか 2 つか。** CloudFront の Web ACL を ALB にも関連付けることはできません。ALB にリージョナル Web ACL を追加すると、独自のログと費用を伴う別個の検査がもう 1 つ増えます。それが有益なケースについては、[security/14 のセクション 2](../../security/14-waf-edge-api-security.md)で説明しています。

## 8. オリジンの隠蔽: 到達可能なオリジンがエッジを迂回させる理由

上の表のエッジに関する行に記載されたすべての制御は、**ディストリビューションを通過するリクエストにのみ**適用されます。攻撃者が、インターネットからオリジンに応答させられるアドレスや DNS 名を知っていれば、そこにリクエストを送り、Shield によるエッジでの吸収、グローバル Web ACL、レートベースルール、CloudFront の TLS 終端をすべて一度に迂回します。その場合、オリジンは自らの処理能力だけで、生の SYN flood と HTTP flood に対処することになり、WAF ログには何も記録されません。

**オリジンの隠蔽**とは、オリジンにインターネット経路が一切ないことです。参照設計では、これはフィルターではなくルーティングの特性です。internal ALB にはプライベートアドレスしかないため、後からセキュリティグループを緩くしても、インターネットから到達可能にはなりません（[ワークブック 08](./08-cdn-edge-delivery.md#edge-origin-path)）。これより弱い設計として、[security/14 の選択肢 A](../../security/14-waf-edge-api-security.md)が説明する、CloudFront プレフィックスリストからの接続を許可し、秘密のヘッダーを検査するパブリック ALB と比較してください。プレフィックスリストは、攻撃者が作成したディストリビューションを含む、**任意の** CloudFront ディストリビューションからの接続を許可します。また、ヘッダーは共有シークレットなので、漏えいすると機能しなくなります。このコースでは、この設計を使いません。

**レビュー時に確認する迂回経路の一覧:** 古いパブリックオリジンを指し続けている過去の DNS レコード、同じクラスター内にある他のロードバランサーや `LoadBalancer` 型の Service、NodePort、管理用エンドポイント、同じアプリケーションを提供するテスト環境。ある経路にプライベートオリジンのラベルが付いていても、別の経路がないことの証明にはなりません。

## 9. ログとメトリクス: 各シグナルで証明できること

| シグナル | 場所 | 分かること | 制限 |
|---|---|---|---|
| WAF ログ | 名前が `aws-waf-logs-` で始まる CloudWatch Logs ロググループ、S3 バケット、または Amazon Data Firehose ストリーム | リクエストごとの `terminatingRuleId` と `action`、`nonTerminatingMatchingRules` に含まれる Count のマッチ、`ruleGroupId`、`labels` | 別途料金が発生します。保持するリクエストをフィルターし、フィールドをマスキングできます（`xxx` と表示）。 |
| CloudWatch メトリクス | AWS WAF メトリクス | アクション別のマッチ数（Count ルールのマッチは Count メトリクスに表示）、各ラベルのラベルメトリクス | ルールグループ内の Count アクションルールは Web ACL ディメンションのメトリクスを出力せず、Rule、RuleGroup、Region ディメンションのみを出力します。 |
| サンプリングされたリクエスト | Web ACL コンソールのタブ、または `GetSampledRequests` | 過去 3 時間のリクエストから、ルールにマッチした最大 100 件とデフォルトアクションが適用された最大 100 件。ルール、アクション、URI が含まれます。 | サンプリングを有効にする必要があります。ルールグループ内の Count ルールのサンプルは Web ACL の表示に出ません。ログ記録のマスキングはサンプリングには適用されません。 |
| トラフィック概要ダッシュボード | WAF コンソール | CloudWatch メトリクスのほぼリアルタイムの概要 | 概要情報であり、リクエストの証拠ではありません。 |
| Shield Advanced のイベント | Shield コンソール、API、CloudWatch | 保護対象リソースで検出されたイベントと緩和策 | サブスクリプションが必要です。 |
| CloudFront ログ | [ワークブック 08 のセクション 10](./08-cdn-edge-delivery.md) | エッジでのリクエストごとのステータスコードと結果タイプ | マッチしたルールは WAF ログにあるため、両方のログを関連付けてください。 |

WAF のログフィールドの全一覧は、[security/14 のセクション 6](../../security/14-waf-edge-api-security.md)を参照してください。Count に設定したルールの証拠として信頼できるのは、**ログとラベルメトリクス**です。サンプリングされたリクエストと Web ACL メトリクスでは、マネージドルールグループ内の Count マッチが表示されないことがあります。

## 10. 演習: ロールバックトリガーを含む Count モードのルール計画

机上演習です。承認済みのアカウントで、後から誰かが実行できる計画を書きますが、デプロイはしません。結果に**計算例であり、測定値ではない**と明記してください。

**シナリオ。** あるショップは、参照経路を通じて `/assets/*`、`/login`（`POST`、ブラウザーフォーム）、`/api/*`（モバイルアプリ用、ブラウザーではない）、`/api/upload`（最大 5 MB の画像）を提供しています。CloudFront ログの 7 日間のベースラインは次のとおりです。

| パス | トラフィック量 | 任意の 5 分間における IP ごとのピーク | 備考 |
|---|---|---|---|
| `POST /login` | 1 日あたり 120 万件、成功率 96% | p99 は 18 リクエスト。1 つのアドレス `198.51.100.20` は 640 件に達する。 | `198.51.100.20` はパートナー企業のオフィス NAT で、多数の従業員が共有しています。 |
| `/api/upload` | 1 日あたり 40,000 件 | p99 は 6 | すべてのリクエストボディが 8 KB を超えます。 |
| `/api/*`（その他） | 1 日あたり 900 万件 | p99 は 120 | モバイルアプリのため、Challenge や CAPTCHA を実行できません。 |

Web ACL のデフォルトアクションは Allow です。

**計画（各行を記入するか、内容を確認してください）:**

| 優先度 | ルール | 試行時のアクション | 試行中に予想されるマッチ | Block にする前の判断 |
|---|---|---|---|---|
| 10 | `RuleActionOverrides` を使い、`AWSManagedRulesCommonRuleSet` のすべてのルールを Count にオーバーライド | Count（ルールごと） | `SizeRestrictions_BODY` は、1 日あたり 40,000 件の `/api/upload` リクエストのほぼすべてにマッチ（ボディが 8 KB 超）。実際のユーザーに対する他のルールのマッチはほぼゼロ。 | スコープダウンステートメントで `/api/upload` をグループの対象外にするか、`SizeRestrictions_BODY` を Count のままにし、他のパス用にラベルマッチルールを追加する。 |
| 20 | `AWSManagedRulesSQLiRuleSet`、各ルールを Count にオーバーライド | Count（ルールごと） | 実際のユーザーからのマッチはほぼゼロ | Block にする前に、既知のクライアントからのマッチをすべて調査する。 |
| 30 | `rate-login`: IP で集計するレートベースルール、ウィンドウ 300 秒、上限 100、スコープダウンは `POST` かつ `/login` で始まるパス | Count | 通常のユーザーはマッチしない（p99 の 18 は 100 を大きく下回る）。`198.51.100.20` は 100 を超えるたびにマッチする。静穏期間の後に 5 分間だけ 640 件の急増が単独で発生した場合、約 540 件がカウントされる（上限を超えたリクエスト）。100 を超える状態が長く続く場合、推定レートが上限を下回るまでルールが作用し続けるため、それ以降のリクエストはほぼすべてカウントされる。 | 誤検知を避けるには、スコープダウン内に `NOT`（`198.51.100.20` を含む IP セット）を追加するか、そのアドレスに対してより高い上限を別途設定する。 |

行 30 のフラグメントを次に示します。誤検知への対処を決めた**後**のルールを示しており、`PartnerNat` を除外しています。表の試行中は、`NotStatement` はありません。これは**Web ACL 内の 1 つのルール**であり、完全な Web ACL でもデプロイコマンドでもありません。`PartnerNat` は作成する IP セットです。

```json
{
  "Name": "rate-login",
  "Priority": 30,
  "Statement": {
    "RateBasedStatement": {
      "Limit": 100,
      "EvaluationWindowSec": 300,
      "AggregateKeyType": "IP",
      "ScopeDownStatement": {
        "AndStatement": {
          "Statements": [
            { "ByteMatchStatement": { "SearchString": "POST", "FieldToMatch": { "Method": {} },
                "TextTransformations": [{ "Priority": 0, "Type": "NONE" }], "PositionalConstraint": "EXACTLY" } },
            { "ByteMatchStatement": { "SearchString": "/login", "FieldToMatch": { "UriPath": {} },
                "TextTransformations": [{ "Priority": 0, "Type": "NONE" }], "PositionalConstraint": "STARTS_WITH" } },
            { "NotStatement": { "Statement": { "IPSetReferenceStatement": {
                "ARN": "arn:aws:wafv2:us-east-1:111122223333:global/ipset/PartnerNat/<id>" } } } }
          ]
        }
      }
    }
  },
  "Action": { "Count": {} },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "rate-login" }
}
```

**タスク:**

1. 計画を完成させてください。各行について、参照する証拠（ログフィールド、メトリクス、ラベル）、試行期間、決定者を記入してください。
2. 行 10 でルールグループの戻り値アクションのオーバーライドではなく、ルールごとの `RuleActionOverrides` を使う理由を説明してください（セクション 5）。
3. `PartnerNat` を除外する場合としない場合について、単独で発生する急増時と持続するピーク時それぞれの `rate-login` に対する Count マッチの予想数を計算し、実際の数が異なる理由を説明してください（カウントが概算であること、検出の遅れ、レート低下後も制限が短時間続くこと）。
4. Block に切り替える各ルールについて、**ロールバックトリガー**を記述してください。測定可能な閾値、時間枠、担当者、具体的なアクションを含める必要があります。例: 「`rate-login` を Block に切り替えた後、`/login` の成功率が 10 分連続でベースラインの 96% を 2 パーセントポイント以上下回る場合、または合成ログインチェックからのリクエストが 1 件でもブロックされた場合、オンコールエンジニアは `rate-login` を Count に戻し、変更を記録する。」ロールバック自体も反映に数秒から数分かかり、レートベースルールではカウントがリセットされることに注意してください。
5. モバイルの `/api/*` トラフィックに対して、Challenge や CAPTCHA の代わりに何を使うか、その理由とともに決めてください。
6. Anti-DDoS マネージドルールグループを計画に含めるかどうか、含める場合は行 30 に対してどの位置に置くかを決めてください。

**レビュー基準:**

- 予想される数値がすべてベースライン表から導かれ、計算が示されている。
- Block に切り替える各ルールについて、マネージドルールグループ内の Count マッチを確認できる証拠元がある（サンプリングされたリクエストだけでなく、ログまたはラベル）。
- 計画ではルールを 1 つずつ変更し、結果を判断する前に伝播を待つ時間を設けている。
- 計画のどの部分も、オリジンを公開したり、インターネット向けロードバランサーを追加したり、パブリック CIDR を許可したりしない。

## 11. 障害と復旧の観測

この表は、各診断を**どの証拠で確認できるか**を考える演習です。後日、承認された環境でシナリオを再現する場合は、ここに示す証拠を正確に収集してください。

| 障害 | 期待される動作 | 証拠 | その証拠からは分からないこと |
|---|---|---|---|
| マネージドルールが正当なアップロードをブロックする | 切り替え直後に `/api/upload` で `403` が発生 | WAF ログの `terminatingRuleId` がグループ、ルールが `SizeRestrictions_BODY`。CloudFront の `403` 率が上昇。 | グループ内の他のルールが安全かどうか |
| 攻撃中にレート制限を変更した | 最大 1 分間、制限が一時停止する | 変更記録。Count または Block メトリクスが低下してから回復する。 | 新しい上限が適切かどうか |
| Block から Count にロールバックする | 短時間、一部のロケーションでは引き続きブロックされる | Block メトリクスが数秒から数分かけて減少する。 | ある時点で全ロケーションに新しい設定が反映されたかどうか |
| 公開されたオリジンへの直接リクエスト | WAF メトリクスが横ばいのまま、オリジンに過負荷がかかる | オリジンアクセスログに CloudFront ENI 以外の送信元が記録される。 | 攻撃者が見つけた経路（セクション 8 の一覧で調査） |
| ディストリビューションへの L3/L4 flood | オリジンに影響しない | オリジンのメトリクスが横ばい。サブスクリプションに加入している場合は Shield Advanced のイベント。 | アプリケーション層が安全かどうか |
| Anti-DDoS イベント | 正当かどうかにかかわらず、すべてのリクエストに `event-detected` が付く | ラベルメトリクス | ラベル付けされたリクエストが悪意のあるものかどうか（そのことを示すのは疑わしさのラベルのみ） |
| モバイル API に Challenge を適用した | アプリのリクエストが失敗する | WAF ログで Challenge ルールがアプリトラフィックに対する評価終了ルールとして示され、アプリのエラー率が上昇する。 | クライアントがボットかどうか |

**復旧も変更の一部です。** 各ロールバックは Web ACL の更新であり、インシデントの原因となった変更と同じ伝播の挙動があります。Block に切り替える前に、ロールバックコマンドと担当者を計画に記載してください。インシデント中に記載してはいけません。

## 12. 成果物と完了条件

| 成果物 | 完了条件 |
|---|---|
| 脅威マップ | セクション 2 のすべての攻撃について、経路上の停止制御と担当者を記載している。 |
| Shield の選択 | Standard のみ、または Advanced と、使用する機能、その前提条件（サポートプラン、ヘルスチェック）、費用を記載している。 |
| ルール計画 | 優先度、試行時のアクション、計算式を含む予想マッチ数、誤検知への判断、ルールごとのロールバックトリガーを記載している。 |
| オリジン経路のレビュー | 参照経路でオリジンが隠蔽されていることを確認し、迂回経路の一覧を確認し、インターネット向けロードバランサーやパブリック CIDR からの Ingress がないことを確認している。 |
| 証拠計画 | 各ルールについて、マッチを証明するログフィールドまたはメトリクスと、既知の死角を記載している。 |

各攻撃が標的とするレイヤーと停止する場所、AWS WAF がルールとアクションを評価する方法、Count モードでのテストにルールごとのオーバーライドを使う理由、Shield Advanced が Standard に追加する機能、オリジンにパブリック経路があってはならない理由を、出典とともに説明できれば完了です。[「WAF、エッジ、API セキュリティ」](../../security/14-waf-edge-api-security.md)で WAF の配置を復習し、[ワークブック 08](./08-cdn-edge-delivery.md#edge-origin-path)でオリジン経路を再確認してから、[クイズ](../../quizzes/networking/expert/09-edge-security-waf-ddos-quiz.md)に取り組んでください。

## 参考資料

AWS WAF 開発者ガイド

- [AWS WAF のルールアクションの使用](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html)（Allow、Block とそのデフォルトの `403`、Count、CAPTCHA、Challenge、Monetize）
- [ルールの優先度の設定](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-processing-order.html)
- [レートベースルールの概要設定](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html)、[レートベースルールに関する注意事項](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-caveats.html)
- [Web リクエストのラベル付け](https://docs.aws.amazon.com/waf/latest/developerguide/waf-labels.html)、[ラベルの構文と命名要件](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-label-requirements.html)
- [ルールグループのアクションのオーバーライド](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-rule-group-override-options.html)
- [Web ACL 容量ユニット（WCU）](https://docs.aws.amazon.com/waf/latest/developerguide/aws-waf-capacity-units.html)
- [AWS リソースへの保護の関連付けまたは関連付け解除](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html)（米国東部（バージニア北部）のグローバル Web ACL、リソースごとに Web ACL は 1 つ）
- [ベースラインルールグループ](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-baseline.html)（コアルールセット、既知の悪意ある入力）、[ユースケース別ルールグループ](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-use-case.html)（SQL データベース）、[アカウント乗っ取り防止ルールグループ](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-atp.html)、[Anti-DDoS ルールグループ](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-anti-ddos.html)
- [AWS WAF の保護のテストと調整](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing.html)、[モニタリングと調整](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html)（Count モード、誤検知の緩和、伝播）
- [Web ACL トラフィックのログ記録](https://docs.aws.amazon.com/waf/latest/developerguide/logging.html)、[ログの送信先](https://docs.aws.amazon.com/waf/latest/developerguide/logging-destinations.html)、[ログ記録の設定](https://docs.aws.amazon.com/waf/latest/developerguide/logging-management-configure.html)（`aws-waf-logs-` プレフィックス、マスキング、フィルター）
- [Web リクエストのサンプルの表示](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-view-sample.html)

AWS Shield（同じガイド内）

- [AWS Shield](https://docs.aws.amazon.com/waf/latest/developerguide/shield-chapter.html)、[Shield Standard の概要](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-standard-summary.html)
- [CloudFront と Route 53 における Shield の緩和ロジック](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-event-mitigation-logic-continuous-inspection.html)（有効な Web トラフィックのみ、TCP SYN プロキシ、エッジでの TLS、DNS と Anycast）
- [Shield Advanced の概要](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary.html)、[機能とオプション](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-capabilities.html)、[保護対象リソース](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-protected-resources.html)
- [Shield Advanced によるアプリケーション層 DDoS 緩和の自動化](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-automatic-app-layer-response.html)（2026 年 3 月 26 日以降のデフォルトの Anti-DDoS ルールグループ、150 WCU、ベースライン学習に 24 時間から 30 日、CDN 背後の ALB）
- [AWS Shield の料金](https://aws.amazon.com/shield/pricing/)

その他の AWS 資料

- [AWS WAF API リファレンス: CreateWebACL](https://docs.aws.amazon.com/waf/latest/APIReference/API_CreateWebACL.html)（`CLOUDFRONT` スコープと `us-east-1`、デフォルトアクション）、[RateBasedStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_RateBasedStatement.html)（上限の範囲、ウィンドウ、約 10 秒ごとのレート確認、ネスト）
- [DDoS 耐性に関する AWS のベストプラクティス: インフラストラクチャ層の攻撃](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/infrastructure-layer-attacks.html)、[UDP リフレクション攻撃](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/udp-reflection-attacks.html)、[SYN flood 攻撃](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/syn-flood-attacks.html)、[アプリケーション層攻撃](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/application-layer-attacks.html)、[緩和手法](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/mitigation-techniques.html)、[エッジにおける Web アプリケーション配信（BP1）](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/web-application-delivery-at-the-edge-bp1.html)
- [Amazon CloudFront 開発者ガイド: AWS WAF 保護の使用](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/distribution-web-awswaf.html)、[VPC origins を使ったアクセス制限](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)
- [Elastic Load Balancing: HTTP ヘッダーと Application Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/x-forwarded-headers.html)（サーバーログ内のロードバランサーアドレス、`X-Forwarded-For`）

標準規格とその他の一次資料

- [RFC 4987: TCP SYN フラッディング攻撃と一般的な緩和策](https://www.rfc-editor.org/rfc/rfc4987.html)（§2.2、§3.6）
- [BCP 38](https://www.rfc-editor.org/info/bcp38)（送信元アドレス検証）
- [OWASP Top 10 2021](https://owasp.org/Top10/2021/)
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)（`ipBlock`、送信元の書き換え、プラグインの要件）
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html)、[RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)（例示用アドレス）

試験範囲（トピック選択にのみ使用）

- [AWS Certified Advanced Networking - Specialty（ANS-C01）: ドメイン 4](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01-domain4.html)
