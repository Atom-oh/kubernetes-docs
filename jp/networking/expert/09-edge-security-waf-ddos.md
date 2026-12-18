# 09. エッジセキュリティ: WAF と DDoS 防御

> **最終更新日**: 2026年12月15日
> **ラボの範囲**: 机上演習のみ。紙上でカウントモードのルール計画を作成します。このワークブックでは、Web ACL、ディストリビューション、Shield サブスクリプション、ロードバランサー、Kubernetes オブジェクトを作成せず、どのシステムにも攻撃トラフィックや負荷トラフィックを送信しません。
> **検証状況**: AWS WAF、AWS Shield、Amazon CloudFront の開発者ガイド、AWS WAF API リファレンス、DDoS 耐性に関する AWS ホワイトペーパー、RFC 4987、OWASP Top 10 2021 のページを確認しました。2026年12月の追加事項は、引用した What's New の投稿と、それらがリンクする開発者ガイドのページ（SDK の自動統合、ボット信頼度レベル、`LATEST` バージョン、Targeted bot control、接続アカウントを使った AI トラフィックの収益化、セキュリティ分析）と照合しました。ルールはデプロイしておらず、トラフィックも測定していません。演習の数値は計算例であり、観測値ではありません。

このワークブックを終えると、攻撃がどのレイヤーを標的にするか、その攻撃が通信経路の**どこで**、どのコントロールによって止められるかを説明し、測定に基づく期待値とロールバックの条件を含めた、カウントモードから始める AWS WAF ルール計画を作成できるようになります。また、インターネットから直接到達できるオリジンがあると、攻撃者にとってあらゆるエッジコントロールが任意のものになってしまう理由も説明できるようになります。

この章は、[ワークブック 08](./08-cdn-edge-delivery.md#edge-origin-path) のエッジからオリジンまでの通信経路（CloudFront → VPC origin → internal ALB）を前提とし、その内容を再説明しません。サーバー自体のホストファイアウォールについては[入門 06](../beginner/06-firewalls-host-security.md)を参照してください。WAF の配置、ルール順序の落とし穴、リクエストボディの検査制限、転送されたクライアント IP、ログフィールドの全一覧については[WAF、エッジ、API セキュリティ](../../security/14-waf-edge-api-security.md)で説明しています。このワークブックでは、これらを繰り返す代わりに該当するセクションへのリンクを示します。Pod レベルのルールについては[Network Policies](../../security/04-network-policies.md)、Ingress 側については[AWS Load Balancer Controller](../03-aws-lb-controller.md)を参照してください。コントローラーのドキュメントにある例では `alb.ingress.kubernetes.io/scheme: internet-facing` を使っていますが、**このコースのエッジ設計では ALB は internal**（`alb.ingress.kubernetes.io/scheme: internal`）で、CloudFront VPC origin の背後にあります。そのため、例にあるこの値だけを読み替えてください。BGP を使った Anycast ルーティングについては[ワークブック 02](./02-routing-policy-convergence.md)、TCP ハンドシェイクについては[ネットワークの基礎 第 2 部](../../basics/06-network-fundamentals-part2.md)を参照してください。

**準備するもの:** テキストエディターと AWS ドキュメント。AWS アカウントは不要です。自分で設計を構築する場合は、AWS WAF の料金（Web ACL ごと、ルールごと、100 万リクエストごとの料金に加えて、Bot Control、アカウント乗っ取り防止、Anti-DDoS ルールグループ（Shield Advanced の対象となる場合を除く）、CAPTCHA と Challenge、1,500 WCU を超える容量、ログ記録に対する追加料金）、CloudFront とロードバランサーの料金、さらに申し込む場合は AWS Shield Advanced の料金（料金ページには、1 年契約で月額 3,000 ドルからと記載されています）が発生します。**その費用とクリーンアップは、学習者自身の責任です。** 書面で承認されたテスト計画がない限り、自分のリソースに対するものも含め、攻撃トラフィックを使ったテストは絶対に行わないでください。

## 1. 問いを念頭に置いて読む

試験範囲は読む内容を選ぶためだけに使います。数値と動作の根拠は、最初の列にある公式ページです。

| 読む資料 | 対応する試験範囲 | 自分の言葉で答える問い |
|---|---|---|
| [AWS Shield Standard の概要](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-standard-summary.html)、[CloudFront と Route 53 の Shield 緩和ロジック](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-event-mitigation-logic-continuous-inspection.html) | ANS-C01 Domain 4 Network Security, Compliance, and Governance、Task 4.1（AWS WAF と AWS Shield によるインバウンドトラフィックフローの保護） | CloudFront ディストリビューションを標的とする SYN flood が、オリジンへの SYN flood にならないのはなぜですか？ |
| [ルールアクションの使用](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html)、[レートベースルールの設定](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html)、[Web リクエストのラベル付け](https://docs.aws.amazon.com/waf/latest/developerguide/waf-labels.html) | Domain 4、Task 4.1（脅威モデル、緩和策） | リクエストの評価を終了させるアクションと、後続のルールからリクエストを参照できるようにするアクションは、それぞれどれですか？ |
| [AWS Shield Advanced の機能](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-capabilities.html)、[Anti-DDoS マネージドルールグループ](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-anti-ddos.html) | Domain 4、Task 4.1 | Shield Advanced は Shield Standard にない機能を何を追加し、事前に何が必要ですか？ |
| [保護のテストと調整](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing.html)、[Web ACL トラフィックのログ記録](https://docs.aws.amazon.com/waf/latest/developerguide/logging.html)、[サンプリングされたリクエストの表示](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-view-sample.html) | Domain 4、Task 4.2（モニタリングとログ記録によるセキュリティの検証と監査） | どのログフィールドを見れば、カウントモードのルールが一致したはずだと分かりますか？ |
| [OWASP Top 10 2021](https://owasp.org/Top10/2021/) | Domain 4、Task 4.1（一般的なセキュリティ脅威） | 10 のカテゴリのうち、エッジ WAF でリスクを軽減できるものはどれですか？また、アプリケーションでしか修正できないものはどれですか？ |

読んだ後、クライアントから Pod までの経路を描き、セクション 2 の各攻撃がどこで止まるかを記入してください。攻撃を止める場所を指し示せない設計レビューでは、その攻撃を検討したことにはなりません。

## 2. 脅威のレイヤー: 各攻撃が枯渇させるもの

攻撃が使い切ろうとするリソース、つまりリンク帯域幅、接続状態、TLS 処理の CPU、アプリケーションの処理能力に注目すると、攻撃を分類しやすくなります。

| レイヤー | 攻撃 | 仕組み | 枯渇させるもの |
|---|---|---|---|
| L3 | **UDP リフレクション** | 攻撃者が被害者のアドレスを送信元として偽装し、サードパーティーサーバー（DNS、NTP、SSDP、CLDAP、Memcached、CharGen、QOTD）に小さな UDP リクエストを送信します。サーバーは、その何倍も大きな応答を被害者に送ります。DNS の場合、AWS のホワイトペーパーによると増幅率は 28～54 倍です | リンクとネットワークの容量 |
| L4 | **SYN flood** | 3 ウェイハンドシェイク（[第 2 部](../../basics/06-network-fundamentals-part2.md)）を完了しない多数の SYN | リスナーの半開接続用バックログ（[RFC 4987](https://www.rfc-editor.org/rfc/rfc4987.html) §2.2）。攻撃でリンクを埋め尽くす必要はありません |
| L6 | **TLS の悪用** | ハンドシェイクとして送られる解読不能なデータ、終わりのない再ネゴシエーション、または短時間で繰り返されるセッションの開始と終了 | TLS を終端する側の CPU |
| L7 | **HTTP flood** | 有効なユーザーのリクエストに見えるリクエスト。人間のブラウジングを模倣することもあります | アプリケーションの処理能力。少ないトラフィックでも十分な場合があります |
| L7 | **キャッシュバスティング** | クエリ文字列を変化させて CDN からすべてのリクエストを転送させる HTTP flood（[ワークブック 08](./08-cdn-edge-delivery.md) のセクション 5） | キャッシュの背後にあるオリジンの処理能力 |
| L7 | **エクスプロイトの試行** | 既知の脆弱性クラスを狙うペイロード（セクション 4） | 機密性と完全性。処理能力ではありません |
| L7 | **ボット、スクレーパー、クレデンシャルスタッフィング** | 自動化されたコンテンツ窃取や、漏洩したユーザー名とパスワードの組み合わせを使ったログイン試行 | ビジネスロジックとアカウント。ホワイトペーパーによると、これらは厳密には DDoS ではありませんが、DDoS のように見えます |

ここから 2 つの帰結が導かれます。第一に、リフレクション攻撃には送信元アドレスを偽装する能力が必要であり、送信元アドレス検証を適用するネットワーク（[BCP 38](https://www.rfc-editor.org/info/bcp38)）によってこれを防げます。第二に、L7 攻撃は形式上正しいトラフィックなので、パケットの妥当性だけを確認するコントロールでは止められません。リクエストを読み取るコントロールが必要です。

## 3. 各攻撃が止められる場所

| 攻撃 | 止められる場所 | 仕組み | 担当者 |
|---|---|---|---|
| UDP リフレクション | CloudFront エッジ | Shield の緩和策は、Web アプリケーションにとって有効なトラフィックだけを通します。CloudFront は形式上正しい接続だけを受け付けます | AWS（自動） |
| SYN flood | CloudFront エッジ | Shield の TCP SYN プロキシが、サービスに接続が到達する前にハンドシェイクを検証します（ステートレス SYN Cookie） | AWS（自動） |
| TLS の悪用 | CloudFront エッジ | TLS はエッジで終端するため、オリジンが受け取るのは形式上正しいリクエストだけです（[ワークブック 08](./08-cdn-edge-delivery.md) のセクション 7） | AWS（自動） |
| HTTP flood、キャッシュバスティング | エッジの WAF Web ACL | レートベースルール、Anti-DDoS マネージドルールグループ、Challenge | あなた |
| エクスプロイトの試行 | WAF Web ACL、その後アプリケーション | 最初のフィルターとしてマネージドルールグループを使い、アプリケーションで入力検証と認可を行います | あなた |
| クレデンシャルスタッフィング | WAF（アカウント乗っ取り防止）、その後アプリケーション | 盗難された認証情報のチェックとログイン回数の制限を行い、アプリケーションでは MFA とロックアウトポリシーを適用します | あなた |
| オリジンを直接狙う攻撃 | オリジンへのパブリック経路がない場合を除き、**どこでも止められない** | オリジンの隠蔽（セクション 8） | あなた |

**SYN Cookie**を使うと、リスナーは SYN-RECEIVED の間、接続状態を保持せずに済みます。サーバーは必要な情報を SYN-ACK のシーケンス番号にエンコードし、有効な ACK が返ってきたときに状態を再構築します（[RFC 4987](https://www.rfc-editor.org/rfc/rfc4987.html) §3.6）。AWS のホワイトペーパーでは、エッジサービスのステートレスな SYN flood 緩和策は、SYN Cookie を使って受信接続を検証してから転送する方式だと説明しており、また、最新のオペレーティングシステムでは SYN Cookie がデフォルトで有効になっていると述べています。CloudFront はオリジンへの永続的な接続も維持するため、ビューアーからの新しい接続が新しいオリジン接続になるわけではありません。AWS WAF もセキュリティグループも、これらの機能を代替しません。AWS WAF は HTTP リクエストを検査するため、接続が確立した後にのみ作用します。セキュリティグループは送信元、プロトコル、ポートに基づいて許可または拒否しますが、レートは制限しません。

**吸収**には、フラッドを上回る容量が必要です。CloudFront の Shield 緩和策に関する AWS のページによると、CloudFront は DNS によるトラフィックの誘導と Anycast ルーティングを組み合わせて、攻撃を発生源の近くで緩和し、障害を局所化します。これはワークブック 08 の説明と一致しています。DNS は各ビューアーを POP に誘導し、攻撃トラフィックは単一のオリジンではなく複数の POP に到達します。Shield による緩和はエッジサービスに統合されており、ホワイトペーパーによると、これによって緩和までの時間は数分から 1 秒未満に短縮されます。

**拒否されたトラフィックの料金:** ホワイトペーパーによると、CloudFront または AWS WAF が拒否したリクエストについては、HTTP リクエストにもデータ転送アウトにも料金はかかりません。WAF がブロックしたリクエストで発生するのは WAF のリクエスト検査料金であり、オリジンの処理能力は消費されません。

**実務上の要点:** エッジはトラフィック量を抑えますが、誰が何をしてよいかは判断しません。AWS WAF はエクスプロイトや不正利用の対象範囲を狭めますが、[認可はアプリケーション側で行います](../../security/14-waf-edge-api-security.md)（その章のセクション 1）。WAF だけをビジネス上の操作に対するチェックとしている設計は、単一障害点を抱えています。

## 4. OWASP Top 10 2021 とエッジ WAF でできること

[OWASP Top 10 2021](https://owasp.org/Top10/2021/) には、A01 から A10 まで 10 個のWeb アプリケーションリスクカテゴリがあります。OWASP はその後、2025 年版を公開していますが、このワークブックでは 2021 年版を使います。AWS はコアルールセットについて、Top 10 などの OWASP の出版物で説明されている「高リスクで、よく発生する脆弱性の一部」に対する保護を提供すると説明しています。マネージドルールは既知のリクエストパターンをフィルタリングするものとして扱い、カテゴリ全体をカバーするものとは考えないでください。

| 2021 年のカテゴリ | エッジ WAF ができること（AWS マネージドルールグループの例） | アプリケーションまたはプラットフォームでしかできないこと |
|---|---|---|
| A01 アクセス制御の不備 | 限定的。リクエスト自体は正当なものに見えます | すべてのリクエストでオブジェクトレベルの認可を行う |
| A02 暗号化の失敗 | WAF では対応できません | すべての区間で TLS を使う（[ワークブック 08](./08-cdn-edge-delivery.md) のセクション 7）、鍵とデータを適切に扱う |
| A03 インジェクション | SQL インジェクションルール（`AWSManagedRulesSQLiRuleSet`、200 WCU）、コアルールセットのクロスサイトスクリプティングルール | パラメーター化クエリ、出力エンコード |
| A04 安全でない設計 | なし | 脅威モデリング、ビジネス上の制限 |
| A05 セキュリティ設定のミス | 間接的な対応 | 設定レビュー。インターネットから到達可能なオリジンは、エッジ設計上の設定ミスです（セクション 8） |
| A06 脆弱で古いコンポーネント | 既知の不正な入力（`AWSManagedRulesKnownBadInputsRuleSet`、200 WCU）。たとえば Log4j や Java のデシリアライズパターン | パッチ適用。WAF ルールで得られるのは一時的な猶予にすぎません |
| A07 識別と認証の失敗 | アカウント乗っ取り防止（`AWSManagedRulesATPRuleSet`、50 WCU、有料） | MFA、ロックアウト、セッション管理 |
| A08 ソフトウェアとデータの完全性の失敗 | なし | 署名付きアーティファクト、サプライチェーンのコントロール |
| A09 セキュリティログとモニタリングの失敗 | WAF ログとメトリクスは入力情報の 1 つです（セクション 9） | レイヤーをまたいだ相関分析とアラート |
| A10 サーバーサイドリクエストフォージェリ（SSRF） | EC2 メタデータの持ち出しを試みるリクエストを検出するコアルールセットのルール（`EC2MetaDataSSRF_*`） | エグレス制御と、アプリケーションでの URL 検証 |

コアルールセット（`AWSManagedRulesCommonRuleSet`）のコストは 700 WCU です。また、たとえば `SizeRestrictions_BODY` は 8 KB を超えるリクエストボディをブロックします。アップロード用のパスでは、これが誤検知のよくある原因になります（セクション 10）。

## 5. AWS WAF のモデル

**Web ACL。** AWS WAF コンソールでは、現在 Web ACL を **protection pack (web ACL)** と呼んでいますが、このワークブックでは「Web ACL」と表記します。Web ACL はルールとルールグループ、およびどのルールも評価を終了させなかったリクエストに適用される**デフォルトアクション**（Allow または Block）を保持します。各リソースに関連付けられる Web ACL は最大 1 つで、1 つの Web ACL で複数のリソースを保護できます。

**スコープ。** CloudFront 用の Web ACL は**グローバル**で、固定のリージョンである US East (N. Virginia) に作成されます。CLI では `--scope=CLOUDFRONT --region=us-east-1` を指定し、API と SDK では `us-east-1` エンドポイントを使います。CloudFront ディストリビューションに関連付けた Web ACL を、別の種類のリソースに関連付けることはできません。ALB などのリージョナルリソースには、そのリージョン内に別の `REGIONAL` Web ACL が必要です。このパターンの例外は Amplify アプリです。ガイドでは Amplify アプリをリージョナルとして記載していますが、その Web ACL はグローバルな CloudFront スコープで作成する必要があります（リソース一覧全体については[security/14 のセクション 1](../../security/14-waf-edge-api-security.md)を参照）。

**ルール、ルールグループ、順序。** ルールはステートメントとアクションで構成されます。ルールグループは、再利用可能なルールの集合であり、自分で作成したものか、**マネージドルールグループ**（AWS Managed Rules、AWS Marketplace の販売者）のいずれかです。AWS WAF は、ルールが評価を終了させるか、ルールがなくなるまで、数値の小さい優先度から順に評価します。ルールグループ内では、そのグループ独自の優先度が使われます。順序に関する落とし穴（先行する広範囲な Allow、グループ全体の除外）については[security/14 のセクション 3](../../security/14-waf-edge-api-security.md)を参照してください。

**アクション:**

| アクション | 評価を終了するか | 動作 |
|---|---|---|
| Allow | はい | リクエストを保護対象リソースに転送します。独自のルールでカスタムリクエストヘッダーを挿入できます |
| Block | はい | デフォルトでは保護対象リソースが `403 (Forbidden)` を返します。独自のルールでカスタムレスポンスを定義できます |
| Count | いいえ | 一致をカウントして次のルールに進みます。ラベルとカスタムリクエストヘッダーを追加できます |
| CAPTCHA | トークンによって異なります | 有効で期限切れでないトークンがあれば Count と同様に動作します。トークンがない、無効、または期限切れの場合はブロックし、クライアントが表示できるときは CAPTCHA パズルを送信します |
| Challenge | トークンによって異なります | トークンの判定方法は同じですが、パズルの代わりにブラウザーに対するサイレントチャレンジを行います |

CAPTCHA と Challenge が動作するのは、ブラウザーがセキュアコンテキストで HTTPS エンドポイントにアクセスするときだけで、どちらにも追加料金がかかります。ブラウザーではない API クライアントはこれらに応答できないため、マシン向け API は別途テストしてください。また AWS WAF は、アプリからのリクエストにトークンを追加するアプリケーション統合 SDK も提供しています。AWS は **Monetize** アクションも追加しています（HTTP `402 Payment Required`、CloudFront Web ACL 専用、評価を終了するアクションで、レートベースルールでは使用不可）。これはこのワークブックの演習対象外です。このセクションの最後では、2026 年 11 月の支払い変更について説明します。

**レートベースルール。** レートベースルールは、各**集約単位**（たとえば送信元 IP）について、**評価期間**である 60、120、300、600 秒（デフォルトは 300 秒）にわたりリクエストをカウントします。そして**制限値**（最小 10）を超えた単位からの、その後の一致リクエストにアクションを適用します。アクションには Allow 以外のものを指定できます。たとえば `POST` で `/login` に対するリクエストだけをカウントし、そのリクエストにアクションを適用するよう、**スコープダウンステートメント**で対象を絞り込めます。設計時には次の動作を考慮してください。

- AWS WAF は、最近のリクエストをより重く扱うアルゴリズムでレートを推定するため、設定値ちょうどではなく、その近辺で制限します。
- ガイドによると、レートは評価期間とは独立して頻繁にチェックされ、API リファレンスでは約 10 秒ごととされています。制限が始まるまで数分間、リクエストが多すぎる状態が続くことがあります。また、レートが下がった後も、通常は 30 秒未満ですが制限が続くことがあります。
- 制限値、期間、集約方法、転送 IP の設定、スコープのいずれかを変更すると、カウントが**リセット**され、最大 1 分間レート制限が中断することがあります。
- レートベースステートメントは、別のステートメント（たとえば `NotStatement`）の中にネストできませんが、そのスコープダウンステートメントには含められます。
- IP のみで集約する場合、`GetRateBasedStatementManagedKeys` は現在制限中のアドレスを一覧表示します。

CloudFront → ALB → Ingress の経路で集約対象にするクライアントアドレスについては、[security/14 のセクション 5](../../security/14-waf-edge-api-security.md)を参照してください。

**ラベル。** ラベルは、一致したルールがリクエストに追加するメタデータです。同じ Web ACL 内で後続のルールが評価される間は保持され、後続ルールは**ラベル一致ステートメント**でそれを読み取ります。ユーザー定義のラベル形式は `awswaf:<account id>:<rulegroup or webacl>:<name>:<namespace>:...:<label name>`、マネージドルールグループのラベル形式は `awswaf:managed:<vendor>:<rule group name>:...` です。たとえば `awswaf:managed:aws:core-rule-set:NoUserAgent_Header` です。AWS Managed Rules のルールグループはすべてラベルを追加します。基本的なパターンは、ルールを Count にしてラベルだけを付け、後続のルールでラベルの組み合わせに応じた判断を行うことです。ラベルは CloudWatch のラベルメトリクスにも反映されます。また、2026 年以降、ルールは動的なラベル補間によってラベル値をカスタムリクエストヘッダーにコピーし、オリジンに渡せるようになりました（[ワークブック 11 のセクション 7](./11-waf-rule-engineering.md#label-interpolation)）。

**マネージドルールのオーバーライド。** 次の 2 種類のスイッチを区別してください。

| オーバーライド | 動作 | テストに使うか |
|---|---|---|
| **ルールアクションのオーバーライド**（`RuleActionOverrides`、グループ内の各ルールに適用） | 一致したリクエストは、たとえば Count のように、指定したオーバーライドのアクションをそのルールのアクションとした場合とまったく同じように処理されます。グループ内の他のルールの評価は続きます | はい。ルールグループをテストする方法として、公式に記載されています |
| **ルールグループの戻りアクションを Count にオーバーライド** | グループは通常どおり評価され、最初に一致した評価終了ルールで停止します。Web ACL に返される結果だけが Count になります | いいえ。ガイドによると、グループ内の評価方法は変わらないため、そのリクエストでは後続のルールは実行されません |

`RuleActionOverrides` は、2022 年 10 月に以前の `ExcludedRules` 設定に置き換わりました。

**容量（WCU）。** Web ACL Capacity Unit は、ルールの実行に必要なリソースを示す単位であり、トラフィックの検査方法を変えるものではありません。単純なステートメントのコストは、正規表現パターンセットや JSON ボディの検査などより低くなります。ルールグループの**容量は変更不可**で、作成時に設定されます（最大 5,000 WCU）。Web ACL でグループを使う場合、現在の内容ではなく、そのグループの容量がコストになります。Web ACL で使用できる容量は最大 5,000 WCU です。基本料金には 1,500 WCU が含まれ、それを超える容量には段階的な追加料金がかかります。デプロイ前にルール一覧の容量を確認するには `CheckCapacity` API を使います。

**伝播。** 変更がすべてのロケーションに行き渡るまでには数秒から数分かかります。そのため、短時間、一部のロケーションでは新しいアクションが適用され、別のロケーションでは古いアクションが適用されることがあります。

### 2026 年 11 月の更新: WAF 料金の簡素化を発表

[2026 年 11 月 23 日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/)によると、**2027 年 2 月 1 日**から AWS WAF の料金体系は、保護するリソース、WAF が検査するトラフィック、適用する保護レベルの 3 つの要素に簡素化されます。Web ACL ごと、ルールごと、ルールグループのサブスクリプション、容量段階ごとの個別料金がなくなり、ルールの追加や変更によって料金が変わることもなくなります。このワークブックの料金説明（準備の注記にある料金一覧と、上記の 1,500 WCU 超過分に対する段階料金）は、切り替えまで適用される現行モデルに基づいています。2027 年 2 月以降の費用を見積もる場合は、[新しい料金ページ](https://aws.amazon.com/waf/pricing/)で再計算してください。また発表では、各 Web ACL に追加料金なしで最大 2,500 WCU が含まれること（1,500 WCU から増加）、Bot Control の一般的な保護機能と Anti-DDoS ルールグループを追加料金なしで追加できること、さらに、Bot Control の Targeted 保護、Fraud Control、API Security、AI Security などの高度な保護で評価されたトラフィックに限り、プレミアムリクエスト料金が適用されることも述べています。対象リージョンにはソウルが含まれます。

### 2026 年 10 月・11 月の更新: Targeted Bot Control の導入と SDK の自動統合

Targeted Bot Control と Fraud Control のグループは、AWS WAF JavaScript SDK が提供するブラウザーシグナルに依存します。この機能の利用方法を変更する発表が 2 件あります。

**SDK の自動統合**（[2026 年 10 月 30 日](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-waf-automatic-sdk-integration-amazon-cloudfront/)）。CloudFront スコープの Web ACL に Targeted レベルの Bot Control、アカウント乗っ取り防止（ATP）、またはアカウント作成詐欺防止（ACFP）が含まれる場合、CloudFront はアプリケーションを変更することなく、追加料金もなく、配信する HTML に SDK のスクリプトタグを挿入します。API では、Web ACL の `AssociationConfig` にある `CLOUDFRONT` キーの下の `ChallengeJavascriptSdkInjection` が該当します。開発者ガイドでは、計画に含めるべき副作用として次の項目を挙げています。

- **デフォルトの状態。** 対象グループを含む新しい Web ACL をコンソールで作成した場合、デフォルトで有効になります。API で Web ACL を作成した場合は無効で、既存の Web ACL に対象グループを追加した場合も無効です。この設定を含まない `UpdateWebACL` リクエストを送ると、コンソールで有効にしていても無効になります。
- **許可されるすべてのオブジェクトが変化する。** CloudFront はオリジンからオブジェクトを非圧縮で取得します（圧縮された状態での配信を維持するには、キャッシュ動作で圧縮を有効にします）。また `Range` と `If-Range` を削除するため、コンテンツタイプに関係なく、常にオブジェクト全体を `200` で返します。この設定は Web ACL 全体に適用され、パス単位では制限できません。ページ単位で対象外にするには `Cache-Control: no-transform` を設定します。
- **タグが挿入されないページ。** 上部近くに `head` 要素を含む `200` の `text/html` レスポンスだけが変更されます。Origin Shield はサポートされていません。また、高頻度のキャッシュされていないリクエスト、一部の Lambda@Edge のケース、埋め込み型 POP ではタグが挿入されないことがあります。Content Security Policy では `https://*.awswaf.com` を許可する必要があり、nonce またはハッシュを使う `'strict-dynamic'` はサポートされません。
- **モバイル SDK ではない。** 挿入されるのは JavaScript SDK のみで、CAPTCHA JavaScript API やモバイル SDK は挿入されません。挿入は失敗時にフェイルオープンになり、レスポンスにタグが付与されたかどうかを記録するメトリクスやログフィールドはありません。そのため、トークンがない場合に動作するルールは、まず Count で試してください。

**ボット信頼度レベル、`LATEST`、Targeted bot control 設定**（[2026 年 11 月 17 日](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-bot-control-onboarding/)）。`AWSManagedRulesBotControlRuleSet` のバージョン 8.0 は、リクエストに対する Targeted 検出結果を 1 つのラベル `awswaf:managed:aws:bot-control:targeted:signal:bot_signal:high`、`:medium`、`:low` にまとめます。これらのラベルは、デフォルトで Count を使う `TGT_SignalBotHigh`、`TGT_SignalBotMedium`、`TGT_SignalBotLow` で照合できます。AWS は High と Medium には CAPTCHA、Low には Challenge を推奨しています。新しい `LATEST` バージョンは、常に最新の Bot Control 静的バージョンを指します。CloudFront スコープの protection pack 専用で、CloudFront の定額プランでは使えないコンソール設定の **Targeted bot control** を有効にすると、既存ルールの後に Targeted レベルのグループを追加し、機械学習を使用して、各レベルに推奨アクションを適用し、`LATEST` を設定して、SDK の自動統合も利用できるようになります。リージョナル Web ACL の場合は、グループを追加し、各レベルのルールを自分でオーバーライドします。

このワークブックの設計に関係する事項は次のとおりです。

- `LATEST` では、デフォルトのバージョンとは異なり、事前通知もリリース候補の段階もありません。そのため、変更申請なしに検出内容が変化します。Bot Control のバージョンを自動的に追随させるかどうかを決め、リリースごとに信頼度レベルのラベルメトリクスを確認してください。後から別のバージョンを固定すると、コンソール設定が無効になり、レベルごとのアクション管理も停止します。
- 推奨される CAPTCHA と Challenge のアクションが機能するのはブラウザーだけです。セクション 10 のモバイル `/api/*` トラフィックは引き続きこれらに応答できません。また、自動統合ではモバイル SDK も挿入されません。モバイル SDK を統合するか、ガイドでも推奨されているように、スコープダウンステートメントでそのパスを除外してください。正当な自動クライアントも同様に除外し、確認中は各レベルのルールを Count にしてください。

### 2026 年 11 月の更新: AI トラフィック収益化での Stripe 支払い

[2026 年 11 月 5 日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-stripe-fiat-payouts/)によると、Monetize の支払いは、自己管理型のステーブルコインウォレットに加えて Stripe 経由でも決済できるようになりました。エージェントは引き続き `402` レスポンスを受け取った後にステーブルコイン認証情報で支払います。Stripe の場合、支払いは現地通貨で Stripe の残高に入金されるため、ステーブルコインを保有したり、ウォレットを運用したりする必要はありません。Web ACL の `MonetizationConfig` では、接続アカウント ARN を参照する `ConnectedAccountConfigs` エントリを使います。このアカウントは支払いプロバイダーに直接ではなく、Billing and Cost Management コンソールの **Payment preferences** で作成します。アカウントの参照には `payments:GetConnectedAccount` が必要です。発表では AWS WAF コンソールから Stripe Connect を通じて Stripe アカウントを接続すると説明されていますが、開発者ガイドでは Billing コンソールを使う手順が説明されています。接続アカウントが利用できるのは商用パーティションのみで、`TEST` 通貨モードは使用できません。また、支払いネットワークのチェーンは `CryptoConfig` と接続アカウントのどちらか一方でしか使用できません。この統合は CloudFront を使用する AWS WAF のお客様に追加料金なしで提供されます。通常の AWS WAF 料金と Stripe の処理手数料は別途適用されます。Monetize は引き続きこのワークブックの演習対象外です。

## 6. AWS Shield Standard と Shield Advanced

| | Shield Standard | Shield Advanced |
|---|---|---|
| 料金と有効化 | 追加料金なしで、すべての AWS 顧客に自動で適用されます | サブスクリプション制。料金ページには、自動更新される 1 年契約で月額 3,000 ドルからと記載されています。明示的に追加したリソース（または AWS Firewall Manager の Shield Advanced ポリシーを通じて追加したリソース）のみを保護します |
| 対象範囲 | 最も一般的で頻繁に発生するネットワーク層とトランスポート層の攻撃。CloudFront ディストリビューション、Route 53 ホストゾーン、Global Accelerator のスタンダードアクセラレーターは、既知のネットワーク層とトランスポート層の攻撃すべてに対する保護を受けます | CloudFront、Route 53 ホストゾーン、Global Accelerator のスタンダードアクセラレーター、Elastic IP アドレス（およびその背後にある EC2 インスタンスと NLB）、ALB、Classic Load Balancer |
| アプリケーション層（L7） | 単独では対応なし。L7 は WAF の役割です | AWS WAF Web ACL を使います。保護対象リソースには、標準的な WAF 料金のうち 1,500 WCU までとデフォルトのボディサイズまでが含まれます。Bot Control、CAPTCHA、1,500 WCU を超える容量、大きなボディの検査は含まれません。サブスクリプションには Anti-DDoS ルールグループも追加料金なしで含まれ、支払者あたり月間 500 億リクエストまで AWS WAF リクエスト料金がカバーされます（超過分は 100 万件あたり 0.15 ドル） |
| L7 の自動緩和 | なし | 次の段落を参照 |
| 対応チーム | なし | **Shield Response Team**（SRT）が攻撃時の支援やカスタム緩和策を提供します。Business Support または Enterprise Support プランが必要です（DDoS 耐性に関するホワイトペーパーでは Business Support+ または Enterprise Support と記載） |
| 検出 | 自動 | Route 53 ヘルスチェックを使ったヘルスベース検出。**プロアクティブエンゲージメント**（SRT からの連絡）にはヘルスチェックが必要です |
| コスト保護 | なし | 攻撃によって発生した一部のスケーリング料金に対する Shield Advanced サービスクレジット |
| 可視性 | サービスメトリクス以外はなし | コンソール、API、CloudWatch メトリクスによるイベント詳細、保護グループ |

**2026 年の L7 自動緩和。** 2026 年 3 月 26 日以降、**Anti-DDoS マネージドルールグループ**（`AWSManagedRulesAntiDDoSRuleSet`、50 WCU。AWS WAF 単独では追加料金がかかり、Shield Advanced サブスクリプションでは追加料金なしで利用可能）が HTTP リクエストフラッドに対する AWS の標準的な解決策となり、既存のお客様が引き続き利用できる Shield Advanced のレイヤー 7 自動緩和に代わります。このルールグループはトラフィックを対象リソースのベースラインと比較し、イベント中のすべてのリクエストにラベルを付け（`awswaf:managed:aws:anti-ddos:event-detected`）、疑わしい送信元には信頼度を示すラベル（`low-`、`medium-`、`high-suspicion-ddos-request`）を付けます。ソフトな緩和策としてサイレント Challenge を送信し（Challenge の対象としてラベル付けできるのは `GET` リクエストのみ）、ハードな緩和策としてブロックします。従来の Shield Advanced 機能は 150 WCU のルールグループを追加し、ベースラインの学習に 24 時間から 30 日かかります。Count または Block を適用できます。CDN の背後にある ALB では CDN が元のクライアント属性を転送しない可能性があるため、効果が下がります。AWS は代わりに CloudFront ディストリビューションで有効にすることを推奨しています。

## 7. 参照経路における多層防御

![エッジセキュリティのアニメーション。① ボットネットが L3/L4 フラッド（UDP リフレクションと SYN flood）を CloudFront エッジに送信し、Shield がそこで吸収するため、オリジンには何も到達しない。② ボットが /login に形式上正しい HTTPS flood を送信する。L3/L4 のチェックは通過するが、WAF Web ACL のレートベースルール（例のルール名は rate-login）がブロックし、クライアントは 403 Forbidden を受け取る。③ 正当な GET は Shield を通過し、WAF ルールが評価を終了させないため、Web ACL のデフォルトアクション Allow によって転送される。④ CloudFront は VPC origin 経由で接続する。プライベートサブネット内のサービス管理 ENI（10.0.11.25）が internal ALB（10.0.12.40）に接続し、ALB のセキュリティグループは CloudFront-VPCOrigins-Service-SG またはオリジン側プレフィックスリストからの接続だけを許可する。⑤ internal スキームを指定した Ingress から作成された ALB が Pod IP（10.0.13.31）に転送し、Pod の NetworkPolicy は ALB サブネットからのみ許可する。Pod は 200 を返す。インターネット向けロードバランサーはなく、パブリック CIDR からの接続を許可するインバウンドルールもない。](../../.gitbook/assets/en-networking-expert-09-edge-security-waf-ddos-anim-0.svg)

| レイヤー | コントロール | 許可するもの | 動作したことを示す証拠 |
|---|---|---|---|
| エッジネットワーク | Shield Standard、CloudFront（DNS による誘導、Anycast、SYN プロキシ、エッジでの TLS 終端） | 形式上正しい HTTP(S) 接続 | ネットワーク層のイベント中もオリジン負荷が変わらないこと。サブスクリプションを利用している場合は Shield Advanced のイベントデータ |
| エッジアプリケーション | グローバル Web ACL（`CLOUDFRONT` スコープ、us-east-1） | どのルールも評価を終了させず、デフォルトアクションが適用されるリクエスト | WAF ログの `terminatingRuleId`、`action`、ラベル |
| オリジン経路 | VPC origin から internal ALB へ（[ワークブック 08](./08-cdn-edge-delivery.md#edge-origin-path)） | CloudFront からの接続のみ。ALB のアドレスはプライベートのみ | テスト対象となるインターネット経路が存在しない |
| ALB のセキュリティグループ | `CloudFront-VPCOrigins-Service-SG`（自分のディストリビューション）またはマネージドプレフィックスリスト `com.amazonaws.global.cloudfront.origin-facing`（どのディストリビューションでも可）からのインバウンドのみ | CloudFront VPC origin の ENI | セキュリティグループのルール。ALB アクセスログには VPC origin サブネットのアドレスのみが表示されることを確認 |
| Ingress | `alb.ingress.kubernetes.io/scheme: internal` と `target-type: ip` を指定した AWS Load Balancer Controller（[AWS Load Balancer Controller](../03-aws-lb-controller.md)） | 定義したリスナールール | Ingress イベント、ターゲットのヘルス状態 |
| Pod | ALB のサブネットを指定した `ipBlock` からの NetworkPolicy Ingress（[Network Policies](../../security/04-network-policies.md#kubernetes-networkpolicy-spec)） | ALB ノードからの接続 | 有効にしている場合は、CNI のポリシーログに記録される拒否された接続 |
| ホスト | ホストファイアウォール（[入門 06](../beginner/06-firewalls-host-security.md)） | ノードが提供する必要のあるポート | ファイアウォールのカウンター |
| アプリケーション | 認証と認可 | ユーザーに許可された操作 | アプリケーションの監査ログ |

**Pod が認識する送信元アドレス。** ALB はプロキシです。ELB のガイドによると、サーバーアクセスログに含まれるのはロードバランサーの IP アドレスだけで、クライアントのアドレスは `X-Forwarded-For` に含まれます。このヘッダーを信頼できるのは、適切に保護されたシステムが追加した場合だけです。そのため Pod IP ターゲットから見えるのは ALB ノードのプライベートアドレスであり、前述の NetworkPolicy では ALB サブネットを指定しています。Kubernetes のドキュメントでは、アドレス変換が NetworkPolicy の処理前と処理後のどちらに行われるかは、ネットワークプラグイン、クラウドプロバイダー、Service の実装によって異なると警告しています。このルールを信頼する前に、使用中の CNI で観測された送信元を確認してください。また、NetworkPolicy はそれを適用するプラグインがなければ効果がないことにも留意してください。

**Web ACL は 1 つか 2 つか。** CloudFront の Web ACL を ALB にも関連付けることはできません。ALB にリージョナル Web ACL を追加すると、別個の検査がもう 1 つ加わり、それぞれに独自のログと料金が発生します。そうする価値がある状況については[security/14 のセクション 2](../../security/14-waf-edge-api-security.md)で説明しています。

## 8. オリジンの隠蔽: 到達可能なオリジンがエッジを迂回させる理由

上の表のエッジ部分にあるすべてのコントロールが適用されるのは、ディストリビューションを経由するリクエスト**だけ**です。攻撃者が、オリジンがインターネットから応答するアドレスや DNS 名を知ると、そこにリクエストを送信し、Shield のエッジでの吸収、グローバル Web ACL、レートベースルール、CloudFront の TLS 終端を一度にすべて迂回できます。するとオリジンは自分自身の処理能力だけで、直接の SYN flood や HTTP flood に対処しなければならず、WAF ログには何も記録されません。

**隠蔽**とは、オリジンへのインターネット経路が一切ないことを意味します。参照設計におけるこれはフィルターではなく、ルーティング上の特性です。internal ALB はプライベートアドレスしか持たないため、後でセキュリティグループを緩めても、インターネットから到達可能にはなりません（[ワークブック 08](./08-cdn-edge-delivery.md#edge-origin-path)）。これと比べて弱い設計として、[security/14 の選択肢 A](../../security/14-waf-edge-api-security.md)では、CloudFront プレフィックスリストからの接続を許可し、シークレットヘッダーをチェックするパブリック ALB を説明しています。このプレフィックスリストが許可するのは、**あらゆる** CloudFront ディストリビューションです。攻撃者が作成したディストリビューションも含まれます。また、ヘッダーは共有シークレットであり、漏洩した時点で機能しなくなります。このコースではこの設計を採用しません。

**レビュー時に迂回経路を洗い出す:** 以前のパブリックオリジンを指したままの古い DNS レコード、同じクラスター内にある他のロードバランサーや `LoadBalancer` タイプの Service、NodePort、管理エンドポイント、同じアプリケーションを提供するテスト環境。ある経路に付けたオリジンのプライベートラベルだけでは、他の経路がないことの証明にはなりません。

## 9. ログとメトリクス: 各シグナルが証明すること

| シグナル | 場所 | 分かること | 制約 |
|---|---|---|---|
| WAF ログ | 名前が `aws-waf-logs-` で始まる CloudWatch Logs のロググループ、S3 バケット、または Amazon Data Firehose ストリーム | リクエストごとの `terminatingRuleId` と `action`、`nonTerminatingMatchingRules` に含まれる Count の一致、`ruleGroupId`、`labels` | 別途料金が発生します。保存するリクエストをフィルタリングでき、フィールドをマスキングできます（`xxx` として表示） |
| CloudWatch メトリクス | AWS WAF のメトリクス | アクション別の一致数（Count ルールの一致は Count メトリクスに表示）、各ラベルのラベルメトリクス | ルールグループ内の Count アクションのルールは Web ACL ディメンションのメトリクスを出力せず、Rule、RuleGroup、Region ディメンションのみを出力します |
| サンプリングされたリクエスト | Web ACL コンソールのタブまたは `GetSampledRequests` | 過去 3 時間から、ルールに一致したリクエストとデフォルトアクションが適用されたリクエストをそれぞれ最大 100 件表示し、ルール、アクション、URI を確認できます | サンプリングを有効にする必要があります。ルールグループ内の Count ルールのサンプルは Web ACL ビューに表示されません。ログのマスキングはサンプリングには適用されません |
| トラフィック概要ダッシュボード | WAF コンソール | CloudWatch メトリクスのほぼリアルタイムな概要 | 概要情報であり、リクエストごとの証拠ではありません |
| セキュリティ分析ダッシュボード（2026 年 11 月） | WAF コンソールの **Security analytics** | 複数のリージョンと CloudFront にある protection pack のリクエストログデータを 1 つの画面で表示します。リクエスト検索やラベルフィルターを使って、Count ルールがブロックするはずのリクエストを確認できます | 料金プランに応じて 7～30 日間を検索できます。エクスポートはできません。リージョナル protection pack ではデフォルトで無効であり、有効にすると完全なリクエストログがリージョン外に保存されます（[security/14 のセクション 6](../../security/14-waf-edge-api-security.md)） |
| Shield Advanced イベント | Shield コンソール、API、CloudWatch | 保護対象リソースで検出されたイベントと緩和策 | サブスクリプションが必要です |
| CloudFront ログ | [ワークブック 08 のセクション 10](./08-cdn-edge-delivery.md) | エッジにおけるリクエストごとのステータスコードと結果タイプ | 一致したルールは WAF ログにあるため、両方を突き合わせます |

WAF のログフィールドの全一覧は[security/14 のセクション 6](../../security/14-waf-edge-api-security.md)にあります。Count ルールの証拠として信頼できるのは**ログとラベルメトリクス**です。サンプリングされたリクエストや Web ACL メトリクスでは、マネージドルールグループ内の Count の一致が見えない場合があるためです。

## 10. 演習: ロールバックの条件を含むカウントモードのルール計画

机上演習です。承認済みアカウントで後から実行できる計画を作成しますが、デプロイはしません。結果には、**計算例であり、測定値ではない**と明記してください。

**シナリオ。** あるショップは、セクション 7 の参照経路を通じて `/assets/*`、`/login`（ブラウザーフォームの `POST`）、`/api/*`（ブラウザーではないモバイルアプリ）、`/api/upload`（最大 5 MB の画像）を提供しています。CloudFront ログを 7 日分確認して、次のベースラインを得ました。

| パス | ボリューム | 任意の 5 分間における IP ごとのピーク | 備考 |
|---|---|---|---|
| `POST /login` | 1 日あたり 120 万件、成功率 96% | p99 は 18 リクエスト。1 つのアドレス `198.51.100.20` は 640 件に達する | `198.51.100.20` は、複数の従業員が共有する取引先のオフィスの NAT |
| `/api/upload` | 1 日あたり 40,000 件 | p99 は 6 | すべてのリクエストボディが 8 KB より大きい |
| `/api/*`（その他） | 1 日あたり 900 万件 | p99 は 120 | モバイルアプリのため、Challenge や CAPTCHA を実行できない |

Web ACL のデフォルトアクションは Allow です。

**計画（各行を記入または確認する）:**

| 優先度 | ルール | 試行時のアクション | 試行中に予想される一致数 | Block に移行する前の判断 |
|---|---|---|---|---|
| 10 | `RuleActionOverrides` を使ってすべてのルールを Count にオーバーライドした `AWSManagedRulesCommonRuleSet` | Count（ルールごと） | 1 日あたり約 40,000 件の `/api/upload` リクエスト（ボディが 8 KB 超）のほぼすべてで `SizeRestrictions_BODY` が一致します。実ユーザーでは他のルールはほとんど一致しません | スコープダウンステートメントで `/api/upload` をグループから除外するか、`SizeRestrictions_BODY` を Count のままにして、他のパスに対するラベル一致ルールを追加します |
| 20 | `AWSManagedRulesSQLiRuleSet`、ルールを Count にオーバーライド | Count（ルールごと） | 実ユーザーではほぼゼロ | Block への移行前に、既知のクライアントからの一致をすべて調査します |
| 30 | `rate-login`: IP で集約するレートベースルール、評価期間 300 秒、制限値 100、スコープダウン条件は `POST` かつ `/login` で始まるパス | Count | 通常のユーザーは一致しません（p99 の 18 は 100 を大きく下回ります）。`198.51.100.20` は 100 を超えるたびに一致します。静かな状態の後に 5 分間だけ 640 件のバーストがあった場合、カウントされるリクエストは約 540 件（制限値を超えた分）です。100 を超える状態が長く続くと、推定レートが制限値を下回るまでルールの適用が続くため、その後のリクエストのほぼすべてがカウントされます | 誤検知への対処: `198.51.100.20` を含む IP セットを使ってスコープダウンの内側に `NOT` を追加するか、そのアドレスに対して別の高い制限値を設定します |

行 30 の断片を次に示します。誤検知への対処後、`PartnerNat` 除外を追加した**後の**ルールを表しています。表で説明した試行中には `NotStatement` はありません。これは**Web ACL 内の 1 つのルール**であり、Web ACL 全体でもデプロイコマンドでもありません。`PartnerNat` は自分で作成する IP セットです。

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

1. 計画を完成させます。各行について、確認する証拠（ログフィールド、メトリクス、ラベル）、試行期間、判断する担当者を記入してください。
2. 行 10 でルールグループの戻りアクションをオーバーライドするのではなく、ルールごとに `RuleActionOverrides` を使う理由を説明してください（セクション 5）。
3. `PartnerNat` による除外の有無について、孤立したバースト 1 回の場合とピークが継続する場合それぞれの `rate-login` の Count 一致数を計算し、実際の数値が異なる理由を説明してください（カウントが近似値であること、検出の遅延、レートが下がった後も制限が短時間続くこと）。
4. Block に移行する各ルールについて、**ロールバック条件**を記述してください。測定可能な閾値、期間、担当者、具体的なアクションを含めます。例: 「`rate-login` を Block に変更した後、`/login` の成功率が 10 分間連続して 96% のベースラインを 2 パーセントポイント以上下回った場合、または合成ログインチェックからのリクエストが 1 件でもブロックされた場合、オンコールエンジニアは `rate-login` を Count に戻し、変更を記録する。」ロールバック自体も反映に数秒から数分かかり、レートベースルールの場合はカウントがリセットされることに注意してください。
5. モバイルの `/api/*` トラフィックに対して、Challenge や CAPTCHA の代わりに何を適用するか、その理由も含めて決めてください。
6. Anti-DDoS マネージドルールグループを計画に含めるかどうか、また含める場合は行 30 と比べてどの位置にするかを決めてください。

**レビュー基準:**

- 期待値はすべてベースライン表から導き、計算過程を示します。
- Block への移行ごとに、マネージドルールグループ内の Count の一致を確認できる証拠（ログまたはラベル）が含まれます。サンプリングされたリクエストだけでは不十分です。
- 計画では一度に 1 つのルールだけを変更し、結果を判断する前に伝播を待つ時間を確保します。
- 計画によってオリジンを露出させたり、インターネット向けロードバランサーを追加したり、パブリック CIDR からの接続を許可したりしません。

## 11. 障害と復旧の観測

この表は、**それぞれの診断をどの証拠で確認するか**を演習するものです。承認済みの環境で後からシナリオを再現する場合は、次の証拠を正確に収集してください。

| 障害 | 予想される動作 | 証拠 | その証拠からは分からないこと |
|---|---|---|---|
| マネージドルールが正当なアップロードをブロックする | Block に移行した直後に `/api/upload` で `403` が返る | WAF ログの `terminatingRuleId` がグループを示し、ルールは `SizeRestrictions_BODY`。CloudFront の `403` 率が上昇 | グループ内の他のルールも安全かどうか |
| 攻撃中にレート制限を変更した | 最大 1 分間、制限が中断する | 変更記録。Count または Block のメトリクスが下がってから戻る | 新しい制限値が適切かどうか |
| Block から Count にロールバックした | 短時間、一部のロケーションではブロックが続く | 数秒から数分かけて Block メトリクスが低下する | ある時点ですべてのロケーションに新しい設定が反映されたかどうか |
| 露出したオリジンに直接リクエストが届く | WAF メトリクスが横ばいのままオリジンに過負荷がかかる | オリジンアクセスログに CloudFront ENI 以外の送信元が記録される | 攻撃者が見つけた経路（セクション 8 の一覧を確認） |
| ディストリビューションに対する L3/L4 flood | オリジンには影響しない | オリジンのメトリクスは横ばい。サブスクリプションを利用している場合は Shield Advanced のイベント | アプリケーション層が安全かどうか |
| Anti-DDoS イベント | 正当なリクエストかどうかにかかわらず、すべてのリクエストに `event-detected` が付く | ラベルメトリクス | ラベルが付いたリクエストが悪意のあるものかどうか（それを示すのは疑い度のラベルだけ） |
| モバイル API に Challenge が適用される | アプリのリクエストが失敗する | WAF ログでは、アプリのトラフィックに対して Challenge ルールが評価を終了するルールとして示され、アプリのエラー率が上昇 | クライアントがボットかどうか |

**復旧も変更の 1 つです。** 各ロールバックは Web ACL の更新であり、インシデントの原因となった変更と同じ伝播動作があります。Block に変更する前に、ロールバックコマンドとその担当者を計画に記載してください。インシデント発生中に記載してはいけません。

## 12. 成果物と完了基準

| 成果物 | 完了基準 |
|---|---|
| 脅威マップ | セクション 2 のすべての攻撃について、通信経路上の停止位置、停止させるコントロール、担当者を記載 |
| Shield の選択 | Standard のみを使うか、Advanced を使う場合は利用する機能、その前提条件（サポートプラン、ヘルスチェック）、料金を記載 |
| ルール計画 | 優先度、試行時のアクション、計算過程を含む期待一致数、誤検知への対応、ルールごとのロールバック条件を記載 |
| オリジン経路のレビュー | 参照経路で隠蔽が確保されていることを確認し、迂回経路の一覧を確認し、インターネット向けロードバランサーやパブリック CIDR からの Ingress がないことを確認 |
| 証拠の計画 | 各ルールについて、一致したことを証明するログフィールドまたはメトリクスと、既知の死角を記載 |

各攻撃がどのレイヤーを狙い、どこで止まるか、AWS WAF がルールとアクションをどのように評価するか、カウントモードのテストでルールごとのオーバーライドを使う理由、Shield Advanced が Standard に追加する機能、オリジンにパブリック経路があってはならない理由を、出典に基づいて説明できれば完了です。[WAF、エッジ、API セキュリティ](../../security/14-waf-edge-api-security.md)の WAF 配置を復習し、[ワークブック 08](./08-cdn-edge-delivery.md#edge-origin-path)のオリジン経路を再確認してから、[クイズ](../../quizzes/networking/expert/09-edge-security-waf-ddos-quiz.md)に取り組んでください。

## 参考資料

AWS WAF 開発者ガイド

- [AWS WAF のルールアクションの使用](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html)（Allow、Block とデフォルトの `403`、Count、CAPTCHA、Challenge、Monetize）
- [ルールの優先度の設定](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-processing-order.html)
- [レートベースルールの概要設定](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html)、[レートベースルールの注意点](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-caveats.html)
- [Web リクエストのラベル付け](https://docs.aws.amazon.com/waf/latest/developerguide/waf-labels.html)、[ラベルの構文と命名要件](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-label-requirements.html)
- [ルールグループのアクションのオーバーライド](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-rule-group-override-options.html)
- [Web ACL Capacity Unit（WCU）](https://docs.aws.amazon.com/waf/latest/developerguide/aws-waf-capacity-units.html)
- [AWS リソースに対する保護の関連付けと解除](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html)（US East (N. Virginia) におけるグローバル Web ACL、リソースごとに Web ACL は 1 つ）
- [ベースラインルールグループ](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-baseline.html)（コアルールセット、既知の不正な入力）、[ユースケース別のルールグループ](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-use-case.html)（SQL データベース）、[アカウント乗っ取り防止ルールグループ](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-atp.html)、[Anti-DDoS ルールグループ](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-anti-ddos.html)
- [AWS WAF 保護のテストと調整](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing.html)、[モニタリングと調整](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html)（カウントモード、誤検知への対策、伝播）
- [Web ACL トラフィックのログ記録](https://docs.aws.amazon.com/waf/latest/developerguide/logging.html)、[ログの送信先](https://docs.aws.amazon.com/waf/latest/developerguide/logging-destinations.html)、[ログ記録の設定](https://docs.aws.amazon.com/waf/latest/developerguide/logging-management-configure.html)（`aws-waf-logs-` プレフィックス、マスキング、フィルター）
- [Web リクエストのサンプルの表示](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-view-sample.html)
- [AWS WAF で保護できるリソース](https://docs.aws.amazon.com/waf/latest/developerguide/how-aws-waf-works-resources.html)（グローバルな CloudFront スコープの Amplify Web ACL）
- [CloudFront ディストリビューションの SDK 自動統合](https://docs.aws.amazon.com/waf/latest/developerguide/waf-challenge-javascript-sdk-injection.html)、[ボット信頼度レベル](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-bot-confidence.html)、[Bot Control マネージドルールグループの LATEST バージョン](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning-latest.html)、[コンソールで Targeted bot control を有効にする](https://docs.aws.amazon.com/waf/latest/developerguide/waf-bot-control-targeted-console.html)
- [AI トラフィック収益化の開始方法](https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-traffic-monetization-getting-started.html)（`MonetizationConfig`、接続アカウント）
- [protection pack（Web ACL）のセキュリティ分析](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-security-analytics.html)

AWS Shield（同じガイド内）

- [AWS Shield](https://docs.aws.amazon.com/waf/latest/developerguide/shield-chapter.html)、[Shield Standard の概要](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-standard-summary.html)
- [CloudFront と Route 53 の Shield 緩和ロジック](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-event-mitigation-logic-continuous-inspection.html)（有効な Web トラフィックのみ、TCP SYN プロキシ、エッジでの TLS、DNS と Anycast）
- [Shield Advanced の概要](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary.html)、[機能とオプション](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-capabilities.html)、[保護対象リソース](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-protected-resources.html)
- [Shield Advanced によるアプリケーション層の DDoS 緩和の自動化](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-automatic-app-layer-response.html)（2026 年 3 月 26 日以降のデフォルトは Anti-DDoS ルールグループ、150 WCU、ベースラインの学習に 24 時間から 30 日、CDN の背後にある ALB）
- [AWS Shield の料金](https://aws.amazon.com/shield/pricing/)

その他の AWS 資料

- [AWS WAF API リファレンス: CreateWebACL](https://docs.aws.amazon.com/waf/latest/APIReference/API_CreateWebACL.html)（`CLOUDFRONT` スコープと `us-east-1`、デフォルトアクション）、[RateBasedStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_RateBasedStatement.html)（制限値の範囲、期間、約 10 秒ごとのレート確認、ネスト）
- [AWS DDoS 耐性のベストプラクティス: インフラストラクチャ層への攻撃](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/infrastructure-layer-attacks.html)、[UDP リフレクション攻撃](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/udp-reflection-attacks.html)、[SYN flood 攻撃](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/syn-flood-attacks.html)、[アプリケーション層への攻撃](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/application-layer-attacks.html)、[緩和手法](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/mitigation-techniques.html)、[エッジでの Web アプリケーション配信（BP1）](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/web-application-delivery-at-the-edge-bp1.html)
- [Amazon CloudFront 開発者ガイド: AWS WAF 保護の使用](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/distribution-web-awswaf.html)、[VPC origin によるアクセス制限](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)
- [Elastic Load Balancing: HTTP ヘッダーと Application Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/x-forwarded-headers.html)（サーバーログに記録されるロードバランサーのアドレス、`X-Forwarded-For`）

標準規格とその他の一次資料

- [RFC 4987: TCP SYN Flooding Attacks and Common Mitigations](https://www.rfc-editor.org/rfc/rfc4987.html)（§2.2、§3.6）
- [BCP 38](https://www.rfc-editor.org/info/bcp38)（送信元アドレス検証）
- [OWASP Top 10 2021](https://owasp.org/Top10/2021/)
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)（`ipBlock`、送信元アドレスの書き換え、プラグイン要件）
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html)、[RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)（例示用アドレス）

試験範囲（トピックの選択にのみ使用）

- [AWS Certified Advanced Networking - Specialty (ANS-C01): Domain 4](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01-domain4.html)
