# 11. WAFルールエンジニアリング：ルールの構造、OWASP CRS、AWS WAFのチューニング

> **最終更新日**: 2026年12月15日
> **ラボの範囲**: 机上演習のみ。架空のログ抜粋を読み、除外、ルール、テストケースを紙上で作成します。このワークブックでは、Web ACL、ルールグループ、WAFエンジン、ロードバランサー、Kubernetesオブジェクトを作成せず、どのシステムにもリクエスト、テストトラフィック、攻撃トラフィックを送信しません。
> **検証状況**: OWASP CRSのドキュメント（アノマリースコアリング、パラノイアレベル、誤検知とチューニング、ルールID、プラグイン、エンジン連携、テスト）、CRSリポジトリのファイル `crs-setup.conf.example`、`REQUEST-942-APPLICATION-ATTACK-SQLI.conf`、`REQUEST-949-BLOCKING-EVALUATION.conf`、`REQUEST-901-INITIALIZATION.conf`、および1つの回帰テスト（最新のGitHubリリースである `v4.31.0` リリースタグを確認。2026年11月23日公開。引用したルールは `main` でも変更されておらず、`4.32.0-dev` とされている。CRSのインストールページには引き続きv4.25.0と記載されている。現在v4.25.2の4.25.x系列はLTS系列）、go-ftwのREADME、Coraza SecLangのドキュメントとJSONボディプロセッサのソース、ModSecurity v2とv3のリファレンスマニュアルのWikiページ（プロジェクトにより非推奨と明記）、`modsecurity.conf-recommended`、AWS WAF Developer Guide（2026年7月29日の事前解析とテキスト変換の各ページ、動的ラベル補間のページ、`LATEST` バージョンのページを含む）、AWS WAF API Referenceを確認しました。2026年7月29日に追加された10種類のテキスト変換の名前は、すべての有効な `Type` 値を列挙する[AWS WAF API Referenceの `TextTransformation` ページ](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html)から取得しました。発表とガイドの変更履歴には、数と一部の名前しか記載されていません。AWS SDK for Python（botocore）の `wafv2` モデルでも、この内訳を確認できます。`TextTransformationType` enumの値は、リリース1.42.97では21個、リリース1.43.126では31個です。**未検証事項:** AWS WAFがSQLインジェクションとXSSの各ステートメントにどの検出エンジンを使用するか（AWSは明らかにしていません）、演習の検索語句が実際にlibinjectionまたはAWSのルールを作動させるか（これはシナリオ上の事実です）、ModSecurityがJSON引数にどのような名前を付けるか（ここで示す命名はCorazaのソースに基づきます）、`NONE` テキスト変換がWCUを追加するかどうか。ルールはデプロイしておらず、リクエストも送信していません。このワークブック内のログ行はすべて架空のものです。

このワークブックを終えると、WAFルールを4つの判断（どこを見るか、どう正規化するか、どう照合するか、何をするか）として読み取れるようになります。また、小さなSecLangルールの記述と読解、OWASP Core Rule Set（CRS）が多数の弱いシグナルを1つのブロック判断にまとめる仕組みの説明、AWS WAFのステートメントとラベルによる同じ意図の表現、そして誤検知をできるだけ狭い除外と、その穴を開けていないことを証明する回帰テストで取り除くことができるようになります。

**前の2章ですでに扱った内容（ここでは繰り返しません）:**

- [ワークブック09](./09-edge-security-waf-ddos.md): 脅威のレイヤーと各攻撃が阻止される場所、OWASP Top 10 2021とマネージドルールグループの対応、AWS WAFのモデル（Web ACL、スコープ、優先度、アクション、レートベースルール、ラベル、2つのオーバーライドスイッチ、WCU、伝播）、Shield StandardとAdvanced、オリジンの秘匿、ログのシグナル、ロールバックトリガーを含むCountモードのルール計画。
- [WAF、エッジ、APIセキュリティ](../../security/14-waf-edge-api-security.md): WAFとNGFW、アプリケーション認可の違い、オリジン保護の選択肢、ルールの順序と終了アクション、リクエストボディとサイズ超過の上限、クライアントIPとレートベースルール、ログフィールドと障害時のポリシー、カナリアルールによる安全なロールアウト。

**このワークブックで追加する内容:** ルールの構造、リクエストの構成要素とテキスト変換、オペレーターと検出ライブラリ、SecLangの構文とフェーズ、CRSのアノマリースコアリングとパラノイアレベル、CRSルールの除外、AWS WAFのステートメントタイプ、構成ツールとしてのスコープダウンステートメントとラベル、マネージドルールグループのオーバーライドとバージョン、WCUの予算管理、CRSからAWS WAFへの対応付けとその限界、誤検知のチューニング手法、ルールの回帰テスト。

関連資料: AWS WAFでも保護できるマネージドEnvoyロードバランサーについては[Envoy向けElastic Load Balancing](../08-elb-for-envoy.md)、L3/L4スイッチングとサーバーロードバランシングの内部については[ワークブック10](./10-l3-l4-switching-load-balancing.md)を参照してください。リファレンスエッジパス（CloudFront、VPC origin、**internal** ALB）については[ワークブック08](./08-cdn-edge-delivery.md#edge-origin-path)を参照してください。この章でその構成が変わることはありません。

**準備:** テキストエディターと、以下にリンクしたドキュメントがあれば十分です。AWSアカウント、WAFエンジン、テストサーバーは不要です。後でこれらのいずれかを構築する場合、費用、後片付け、テスト計画の承認は学習者自身の責任です。また、攻撃文字列を含む回帰テストは、自分が所有する隔離されたテストインスタンスに対してのみ実行してください。

## 1. 答えるべき問いを持って読む

試験範囲は、読むべき資料を選ぶためだけに使います。数値と動作は、左列の公式ページに基づきます。

| 読む資料 | 対応する試験範囲 | 自分の言葉で答える問い |
|---|---|---|
| [CRS: アノマリースコアリング](https://coreruleset.org/docs/2-how-crs-works/2-1-anomaly_scoring/index.html)、[CRS: パラノイアレベル](https://coreruleset.org/docs/2-how-crs-works/2-2-paranoia_levels/index.html) | ANS-C01 ドメイン4、タスク4.1（一般的な脅威と軽減策） | `block` アクションを持つCRS検出ルールが、それだけではリクエストをブロックしないのはなぜですか？ |
| [CRS: 誤検知とチューニング](https://coreruleset.org/docs/2-how-crs-works/2-3-false-positives-and-tuning/index.html) | ドメイン4、タスク4.1 | 4種類の除外のうち、保護を最も多く残すのはどれで、どのファイルに記述しますか？ |
| [Coraza: SecLangアクション](https://coraza.io/docs/seclang/actions/)、[Coraza: 変換](https://coraza.io/docs/seclang/transformations/)、[Coraza: 実行フロー](https://coraza.io/docs/seclang/execution-flow/) | ドメイン4、タスク4.1 | `t:` 変換の順序によって、ルールが検出できる内容が変わるのはなぜですか？ |
| [AWS WAF: テキスト変換](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-transformation.html)、[SQLインジェクション攻撃ルールステートメント](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-sqli-match.html)、[スコープダウンステートメント](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-scope-down-statements.html) | ドメイン4、タスク4.1 | マネージドルールグループのスコープダウンステートメントは、それに一致しないリクエストをどう扱いますか？ |
| [AWS WAF: 監視とチューニング](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html)、[バージョン指定されたマネージドルールグループ](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning.html) | ドメイン4、タスク4.2（監視、ログ記録、監査） | マネージドルールを実行したまま、そのラベルを後続ルールで利用できる状態に保つ誤検知対策はどれですか？ |

読んだ後、すでに運用しているルールを1つ（エンジンは問いません）選び、セクション2にある4つの判断を、それぞれ1行で書き出してください。変換チェーンを挙げられないなら、そのルールが何を見落とすかも説明できません。

<a id="rule-anatomy"></a>

## 2. WAFルールの構造

どの製品のWAFルールでも、4つの判断を行います。それらを個別に書き出すことが、回避手法と誤検知の両方を見つける最も手早い方法です。

```mermaid
flowchart LR
    R["HTTP request"] --> C["1. Component<br/>where to look"]
    C --> T["2. Transformations<br/>how to normalise"]
    T --> O["3. Operator<br/>how to match"]
    O --> A["4. Action<br/>what to do, log, label"]
```

**1. リクエストの構成要素（どこを見るか）。** ルールは、リクエストの一部分を検査します。URIパス、クエリ文字列または個々のクエリ引数、指定したヘッダーまたはすべてのヘッダー、Cookie、未加工のボディ、あるいはJSON（またはフォームフィールド、XML）として解析したボディなどです。選択によって、検査範囲とコストの両方が決まります。SecLangの `ARGS`（全引数）やAWS WAFの `AllQueryArguments` を対象とするルールは、すべての引数を検査しますが、名前を指定した引数だけを対象とするルールよりコストが高く、誤検知も多くなります。ボディルールが検査できるのは、エンジンから転送される範囲に限られます。AWS WAFが検査するのは、リソースタイプの上限までのボディだけです（[security/14のセクション4](../../security/14-waf-edge-api-security.md)）。また、JSONフィールドが使えるのは、エンジンがボディをJSONとして解析した場合だけです（セクション3）。

**2. 変換（どう正規化するか）。** 攻撃者は、アプリケーションではデコードされる一方で、文字どおりのパターンには一致しないように、ペイロードをエンコードします。変換は照合前にそれを元に戻します。

| 目的 | SecLang（`t:`） | AWS WAF（`Type`） |
|---|---|---|
| パーセントデコード | `urlDecode`, `urlDecodeUni` | `URL_DECODE`, `URL_DECODE_UNI` |
| 大文字・小文字の統一 | `lowercase`, `uppercase` | `LOWERCASE`, `UPPERCASE` |
| HTMLエンティティ（`&lt;`, `&#x3c;`） | `htmlEntityDecode` | `HTML_ENTITY_DECODE` |
| 連続する空白を1つの空白にする | `compressWhitespace` | `COMPRESS_WHITE_SPACE` |
| すべての空白を除去、または両端の空白を削除 | `removeWhitespace`, `trim`, `trimLeft`, `trimRight` | `REMOVE_WHITESPACE`, `TRIM`, `TRIM_LEFT`, `TRIM_RIGHT` |
| Nullバイト | `removeNulls` | `REMOVE_NULLS` |
| Base64 | `base64Decode` | `BASE64_DECODE`, `BASE64_DECODE_EXT` |
| コマンドライン難読化 | `cmdLine` | `CMD_LINE`, `CMD_LINE_UNIX`, `CMD_LINE_WIN` |
| JavaScriptエスケープ | `jsDecode` | `JS_DECODE`, `JS_DECODE_EXT` |
| コメント記号（`/* */`, `--`, `#`） | `replaceComments`, `removeCommentsChar` | `REPLACE_COMMENTS`, `REMOVE_COMMENTS_CHAR` |
| 値のハッシュ | `md5`, `sha1` | `MD5`, `SHA256` |
| パスの正規化（`/a/./b/../c`） | `normalizePath` | `NORMALIZE_PATH`, `NORMALIZE_PATH_WIN` |
| 変換なし | `t:none`（継承した変換を解除） | `NONE` |

[2026年7月29日の発表](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-waf/)によると、AWS WAFは10種類のテキスト変換を追加しました。追加されたのはUppercase、Trim、Remove Whitespace、SHA256と、OSに応じたコマンドラインおよびJavaScriptのデコード機能です。他のテキスト変換と同様、それぞれ10 WCUかかります。API上の値は `UPPERCASE`、`TRIM`、`TRIM_LEFT`、`TRIM_RIGHT`、`REMOVE_WHITESPACE`、`REMOVE_COMMENTS_CHAR`、`SHA256`、`CMD_LINE_UNIX`、`CMD_LINE_WIN`、`JS_DECODE_EXT` です（[API Reference](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html)では、すべて有効な `Type` 値として列挙されています。botocoreのAWS SDK `wafv2` モデルでは、1.43.126にこの10種類があり、1.42.97にはありません。発表にある数と名前付きの例に一致しています）。各派生型は相互に置き換えられるものではありません。

- **コマンドライン。** `CMD_LINE` は `\`、`"`、`'`、`^` をすべて削除します。`CMD_LINE_UNIX` は `\`、`"`、`'` を削除しますが `^` は保持し、両端の空白も削除します。`CMD_LINE_WIN` は `"`、`'`、`^`、バッククォートを削除し、キャレットによる行継続をまとめて削除します。一方、単一のバックスラッシュは保持するため、`c:\windows\system32\cmd.exe` はそのまま残ります。コマンドを実行するシェルに合った変換を選んでください。
- **JavaScript。** `JS_DECODE_EXT` は `\\`、`\/`、`\'`、`\"` をデコードしますが、`\d` や `\w` などの認識されないエスケープは保持するため、`\windows` のようなWindowsパスは変更されません。
- **ハッシュ。** Corazaが提供するのは `md5` と `sha1` で、SHA-256はありません。そのため、ハッシュ値を比較するSecLangルールを `SHA256` にそのまま移植することも、その逆もできません。

**順序が重要です。** Corazaは変換を「ルールに記述された順に」適用し、別の順序で実行すると「熟練した攻撃者が検出を回避できる」と警告しています。AWS WAFは `Priority` 値の小さい順に変換を適用します。その理由を2つの例で見てみましょう。

- **二重エンコード。** シングルクォート `'` は1回エンコードすると `%27`、2回エンコードすると `%2527` になります（`%25` 自体がパーセント記号です）。エンジン自身によるデコードも含め、経路上でのデコード回数をすべて数えてください。Corazaの `urlDecode` の説明では、「すでにURLデコード済みの変数（リクエストパラメーターなど）に対しては、URLデコードを2回行う意図がない限り使うべきではない」とされています。したがってSecLangでは、`ARGS` はすでに1回デコードされた状態で届き、そこに `t:urlDecode` を適用すると2回目のデコードになります。アプリケーションがWAF全体より多くデコードする場合（たとえば、プロキシでのデコード後にフレームワークでもデコードする場合）、アプリケーションが `'` と認識する値をWAFは `%27` と認識するため、ルールを回避されます。逆に、アプリケーションより多くデコードすると、アプリケーションには届かない値に正当なデータ中のリテラル `%25` が変換されてしまい、誤検知の原因になります。アプリケーションのデコード回数に合わせてください。
- **多層エンコード。** `%26lt%3B` はHTMLエンティティ `&lt;` のURLエンコードであり、それは `<` です。URLデコードを先に行い、その後HTMLエンティティをデコードすれば、ルールは `<` を認識します。逆の順では、エンティティデコーダーはエンティティを見つけられず、その後URLデコーダーが `&lt;` を生成するため、`<` を探すルールは見落とします。一般則は、アプリケーションが処理する順序で、外側のエンコードから元に戻し、その後で大文字・小文字と空白を統一してから照合することです。

<a id="parser-differentials"></a>

**パーサーの差異と事前解析変換。** デコードだけが不一致の原因ではありません。WAFとアプリケーションが同じクエリ文字列を異なる引数に分割する場合、*パーサーの差異*が生じます。AWSは、検査ルールを回避するために、攻撃者がクエリ文字列の区切り文字をエンコードまたは操作する、パーサー差異攻撃と*HTTPパラメーター汚染*（HPP）について説明しています。AWS WAFのドキュメントには、単純な `&` での分割と異なる区切り処理が2つ記載されています。重複キーを配列にまとめるバックエンド（.NET、API Gateway、Express.jsを例示）と、`;` を `&` と同じ区切り文字として扱うサービス（API Gateway REST APIを例示）です。

[2026年7月29日の発表](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-waf/)以降、`PreParseTextTransformations` を使うと、AWS WAFが未加工のクエリ文字列を引数に解析する**前に**正規化できます。これが適用されるのは `SingleQueryArgument` または `AllQueryArguments` の場合だけです。1つのステートメントあたり最大10個まで指定でき、それぞれ10 WCUが加算され、標準の `TextTransformations` より先に実行されます。デフォルトの `NONE` は、未加工の文字列を変更せずにパーサーへ渡します。選択肢は次のとおりです。

| 事前解析タイプ | 効果 | バックエンドでの利用場面 |
|---|---|---|
| `URL_DECODE`, `URL_DECODE_UNI` | `%HH`（および `%uHHHH`）を先にデコードするため、`%26` や `%3D` が新しい `&` や `=` の区切りになり得る | 分割前にデコードする |
| `COMBINE_DUPLICATE_QUERY_ARGS_BY_COMMA` | 重複キーの値を最初の出現位置でカンマ区切りの値にまとめる。`a=1&b=2&a=3` は `a=1,3&b=2` になる | 重複キーを配列にまとめる |
| `REPLACE_SEMICOLONS_WITH_AMPERSANDS` | 解析前にすべての `;` を `&` に置換する | `;` を区切り文字として扱う |

デコード回数に関する議論のルールは、ここにも当てはまります。最悪のケースではなく、バックエンドに合わせてください。上記の説明に基づくと、分割後にデコードするバックエンドの前段で `URL_DECODE` を実行すると、アプリケーションには見えない区切りをWAFが認識してしまい、差異を解消するどころか新たに生み出すことになります。JSONボディの場合、AWS WAFはJSONを解析して検査対象の要素を取り出した後に、指定された変換を適用します。

**3. オペレーター（どう照合するか）。** 最も低コストで正確なものから、最も汎用的なものへの順です。

| オペレーターファミリー | SecLang | AWS WAF | 典型的な用途 |
|---|---|---|---|
| 完全一致、前方一致、後方一致 | `@streq`, `@beginsWith`, `@endsWith` | `EXACTLY`、`STARTS_WITH`、`ENDS_WITH` を指定した `ByteMatchStatement` | パス、メソッド、ヘッダー値 |
| 部分文字列または単語 | `@contains` | `CONTAINS`、`CONTAINS_WORD` を指定した `ByteMatchStatement` | 既知の文字列 |
| 複数のリテラル文字列 | `@pm`（Aho-Corasick、大文字・小文字を区別しない） | `RegexPatternSetReferenceStatement` または複数のバイト照合 | キーワードリスト |
| 正規表現 | `@rx`（CorazaではRE2構文） | `RegexMatchStatement`、`RegexPatternSetReferenceStatement`（例外付きlibpcre構文） | 構造化されたパターン |
| 攻撃検出ライブラリ | `@detectSQLi`, `@detectXSS`（libinjection） | `SqliMatchStatement`（感度 `LOW` または `HIGH`）、`XssMatchStatement` | 正規表現ではうまく表せないインジェクションの種類 |
| サイズ、アドレス、地域 | `@gt`, `@ipMatch` | `SizeConstraintStatement`、`IPSetReferenceStatement`、`GeoMatchStatement` | 上限と送信元 |

正規表現の方言は異なります。Coraza（RE2）上のCRSルールで動作するパターンが、AWS WAF（例外付きlibpcre）でそのまま有効とは限りませんし、その逆も同様です。実際に実行するエンジンでパターンをテストしてください。

**libinjection** は、入力をSQLまたはHTMLとしてトークン化し、そのトークン列がインジェクションに見えるかどうかを判定するライブラリです。Corazaは `@detectSQLi` と `@detectXSS` がこれを使用すると説明しており、CRSのルール942100は `@detectSQLi` を呼び出します。AWSのドキュメントには、SQLインジェクションとXSSの各ステートメントが何を検出するかは記載されていますが、どのエンジンを使うかは記載されていません。したがって、「AWSはlibinjectionを使っている」かどうかは不明として扱ってください。

**4. アクション（何をするか、記録するか、ラベルを付けるか）。** アクションは、評価を終了するか（block、deny、allow）、続行するか（pass、count）、何をログに記録するか、ルールが後続ルール向けにどのメタデータを残すか（CRSのアノマリースコア変数、AWS WAFのラベル）を決定します。重要なのは組み合わせ方です。**スコアを付けるだけ、またはラベルを付けるだけ**のルールを他のルールと組み合わせると、単独のルールでは安全に下せない判断を実現できます。AWSのアクションの意味については[ワークブック09のセクション5](./09-edge-security-waf-ddos.md)、ルール順序による落とし穴については[security/14のセクション3](../../security/14-waf-edge-api-security.md)を参照してください。

<a id="seclang"></a>

## 3. ModSecurityとCorazaのSecLang

ModSecurity（v2およびライブラリlibModSecurityとしてのv3）とCorazaは、同じルール言語SecLangを読み取ります。CRSはModSecurity v2をリファレンス実装として説明し、ModSecurity v3ではCRSユニットテストの2～4パーセントが失敗し、CorazaはCRS v4のテストスイート全体に合格するとしています。ModSecurity Wikiのリファレンスマニュアルはプロジェクトによって非推奨とされています。このセクションでは、両者で一致する箇所についてCorazaのドキュメントを参照します。

**構文:** `SecRule VARIABLES OPERATOR [ACTIONS]`。変数はリクエストの構成要素です（`ARGS`、`ARGS_NAMES`、`REQUEST_HEADERS:User-Agent`、`REQUEST_COOKIES`、クエリ文字列を含まないパスの `REQUEST_FILENAME`、クエリ文字列を含む `REQUEST_URI`）。オペレーターを指定しない場合は `@rx` が使われます。

**フェーズ。** すべてのルールは5つのフェーズのいずれかで実行されます。

| フェーズ | 名前 | 利用可能なデータ | ここでルールはブロックできるか？ |
|---|---|---|---|
| 1 | リクエストヘッダー | 接続データ、URIとクエリ引数、リクエストヘッダー | はい |
| 2 | リクエストボディ | フォームフィールド、multipart、JSONとXMLの引数、未加工のボディ | はい |
| 3 | レスポンスヘッダー | レスポンスのステータスとヘッダー | はい（リクエストはすでにバックエンドに到達しています） |
| 4 | レスポンスボディ | レスポンスボディ | はい（バックエンドはすでに処理を行っています） |
| 5 | ロギング | すべて | **いいえ**: Corazaはこのフェーズを「妨害的ではない」としており、レスポンス送信後に実行される場合があります |

JSONフィールドを検査するルールは、ボディがフェーズ1では解析されないため、フェーズ2で実行する必要があります。

**CRSを読む際に必要なアクション:**

| アクション | 意味 |
|---|---|
| `id:N` | 必須。数値で、一意でなければなりません。`1`～`99,999` はローカル用途、`900,000`～`999,999` はOWASP CRS用に予約されています |
| `phase:N` | 5つのフェーズのいずれか。省略した場合、Corazaはフェーズ2をデフォルトにします |
| `t:none,t:...` | `t:none` は継承した変換を解除し、残りは順番に実行されます |
| `severity:'CRITICAL'` | テキスト値は `EMERGENCY`（0）から `DEBUG`（7）まで。CRSでは `CRITICAL`、`ERROR`、`WARNING`、`NOTICE` を使用します |
| `deny` | ルール処理を停止し、トランザクションをインターセプトします（Corazaでは、`status` を設定しない場合は403） |
| `block` | プレースホルダー。直前の `SecDefaultAction` で定義された妨害アクションを実行します |
| `pass` | 一致しても次のルールへ進みます |
| `chain` | 次のルールも一致しなければなりません（論理AND）。`id` と妨害アクションを置くのはチェーンの先頭ルールだけです |
| `setvar` | 変数を作成または更新します。たとえば、アノマリースコアへの加算など |
| `ctl` | たとえばルールやターゲットを削除するなど、このトランザクションに限りエンジン設定を変更します |
| `capture`, `msg`, `tag`, `log`, `nolog` | 正規表現グループの捕捉、メッセージ、カテゴリタグ、ログ記録 |

**CRSを読むうえで重要なのは `block` と `deny` の違いです。** CRSの検出ルールは `block` を使います。CRSの `crs-setup.conf.example` では、`SecDefaultAction "phase:2,log,auditlog,pass"`（他のフェーズも同様）を設定しているため、検出ルールでの `block` は「ログに記録して通過させる」という意味になります。`deny` を使うのはブロック判定ルールだけです（セクション4）。

**小さなルールを2つ見てみましょう。** 1つ目は、JSONボディを解析するようエンジンに指示する、ModSecurityの `modsecurity.conf-recommended` にあるルールです。Corazaによると、JSONとXMLのボディプロセッサは「暗黙には使用されない」ため、このようなルールがなければJSONフィールドは引数になりません。

```apache
SecRule REQUEST_HEADERS:Content-Type "^application/json" \
     "id:'200001',phase:1,t:none,t:lowercase,pass,nolog,ctl:requestBodyProcessor=JSON"
```

CRS自身（`REQUEST-901-INITIALIZATION.conf` のルール901360と901370）は、`application/x-amz-json-1.0` と `1.1`、および `+json` メディアタイプに対してJSONプロセッサを有効にしますが、通常の `application/json` には有効にしません。通常のJSONは上記のエンジン設定に依存します。JSONプロセッサを使うと、ボディプロセッサのソースによれば、Corazaは各値に `json.` を付け、キーのパスをドットでつないだ名前を割り当てます（`{"filters":{"category":"books"}}` は `ARGS:json.filters.category` になります）。**想定で済ませず、必ず自分のエンジンのログにある変数名を確認してください。**

2つ目は、このワークブック用に作成したローカルルール（IDはローカル範囲）で、フェーズ、チェーン、チェーンの先頭に置く妨害アクションを示しています。

```apache
SecRule REQUEST_METHOD "@streq POST" \
    "id:10020,phase:1,deny,log,msg:'POST to retired API version',severity:'NOTICE',chain"
    SecRule REQUEST_FILENAME "@beginsWith /api/v1/" "t:none"
```

このルールが拒否するのは、両方の条件が一致する場合だけです。メソッドが `POST` **であり、かつ**パスが `/api/v1/` で始まる場合です。`deny` を使うため、すぐにブロックされ、CRSのアノマリースコアリングには参加しません。これは攻撃検出ルールではなく、ポリシールールとして意図的に選択した動作です。

**エンジンモード。** `SecRuleEngine On` はルールを処理し、`Off` は処理しません。`DetectionOnly` はルールを処理しますが、妨害アクションは実行しません。`DetectionOnly` はルールセット全体に適用するAWS WAFのCountに相当するSecLang設定です。

<a id="crs-anomaly-scoring"></a>

## 4. OWASP CRS v4：アノマリースコアリングとパラノイアレベル

**アノマリースコアリング。** CRSの検出ルールはブロックしません。一致したルールが `setvar` でトランザクション単位のスコアに加点し、別の評価ルールが合計としきい値を比較します。

1. すべてのリクエストルール（フェーズ1と2）を実行し、それぞれがインバウンドスコアに加点します。
2. `REQUEST-949-BLOCKING-EVALUATION.conf` がインバウンドスコアと `tx.inbound_anomaly_score_threshold` を比較します。ルール949110（フェーズ2）は、スコアがしきい値以上の場合に `deny` を実行します。
3. すべてのレスポンスルール（フェーズ3と4）を実行します。
4. `RESPONSE-959-BLOCKING-EVALUATION.conf` がアウトバウンドスコアと `tx.outbound_anomaly_score_threshold` を比較します。アウトバウンドブロックではレスポンスが返されませんが、バックエンドはすでにリクエストを処理しています。

| デフォルト設定 | 値 | 出典 |
|---|---|---|
| インバウンドしきい値 | 5 | `crs-setup.conf.example` のルール900110、CRSのアノマリースコアリングページ |
| アウトバウンドしきい値 | 4 | 同上 |
| `CRITICAL` の加点 | 5（`tx.critical_anomaly_score`） | CRSのアノマリースコアリングページ |
| `ERROR` の加点 | 4（`tx.error_anomaly_score`） | 同上 |
| `WARNING` の加点 | 3（`tx.warning_anomaly_score`） | 同上 |
| `NOTICE` の加点 | 2（`tx.notice_anomaly_score`） | 同上 |

デフォルト値で計算すると、`CRITICAL` が1件一致（5点）すれば5点に達し、拒否されます。`WARNING` が1件（3点）だけではしきい値に達しません。`WARNING` が2件一致すると（3 + 3 = 6）、拒否されます。`WARNING` と `NOTICE` の組み合わせ（3 + 2 = 5）も同様です。これがスコアリングの狙いです。弱いシグナルはそれぞれ単独なら許容しつつ、複数が重なればブロックできます。任意の早期ブロック設定（`tx.early_blocking`、ルール900120）を有効にすると、フェーズ1とフェーズ3の後にも判断を加えられます。

ルールごとに `SecDefaultAction` をdenyに変更して各ルールが個別にブロックする、従来型の「traditional」モードについて、CRSは非推奨としています。「バージョン3.0以降ではアノマリースコアリングがデフォルトの検出モードです。従来型の検出モードは推奨されません。」

リリースタグ `v4.31.0` におけるルール942100の内容は次のとおりです。

| 部分 | 値 |
|---|---|
| 変数 | `REQUEST_COOKIES`, `REQUEST_COOKIES_NAMES`, `REQUEST_HEADERS:User-Agent`, `REQUEST_HEADERS:Referer`, `ARGS_NAMES`, `ARGS`, `XML:/*`, `XML://@*` |
| オペレーター | `@detectSQLi`（libinjection） |
| 変換 | `t:none,t:utf8toUnicode,t:urlDecodeUni,t:removeNulls` |
| アクション | `phase:2`、`block`、`capture`、`multiMatch`、`severity:'CRITICAL'`、タグ `paranoia-level/1` |
| スコア | `setvar:'tx.inbound_anomaly_score_pl1=+%{tx.critical_anomaly_score}'` |

したがって、パラノイアレベル1では、942100が1回一致するだけで5点が加算され、デフォルトのしきい値に達します。実質的に942100は即時ブロックのように機能するため、誤検知のよくある原因になります。

<a id="paranoia-levels"></a>

**パラノイアレベル。** 検出ルールは4つのレベルのいずれかに属します。

| レベル | CRSの説明 |
|---|---|
| PL1 | 「誤検知を取り除くためのチューニングを最小限に抑えた、基本的なセキュリティ」（デフォルト） |
| PL2 | 「実際のユーザーデータを扱う場合に適切なルール」 |
| PL3 | 「誤検知が多い、オンラインバンキングレベルのセキュリティ」 |
| PL4 | 「至宝」に対して十分なほど強固なルール |

v4の `crs-setup.conf.example` は2つの変数を使います。`tx.blocking_paranoia_level`（ルール900000）は、どのレベルをしきい値の判定に含めるかを設定します。`tx.detection_paranoia_level`（ルール900001）は、どのレベルを実行するかを設定します。デフォルトはブロックレベルと同じで、「それより低くしてはならない」とされています。CRSのパラノイアレベルページでは、2つ目の概念を**実行パラノイアレベル**と呼んでいます。ブロックレベルを超えるルールは実行されてログに記録されますが、「アノマリースコアのしきい値判定には加算されません」。スコアはレベルごとに保持されます。リクエストには `tx.inbound_anomaly_score_pl1`～`tx.inbound_anomaly_score_pl4`、レスポンスには `tx.outbound_anomaly_score_pl1`～`tx.outbound_anomaly_score_pl4` が使われます。ルール949052～949063は、ブロックレベルまでの各レベルを `tx.blocking_inbound_anomaly_score` に加算し、ルール949110がその合計をインバウンドしきい値と比較します。CRSのアノマリースコアリングページの例には、v3の名前 `tx.anomaly_score_pl1` が引き続き掲載されていますが、v4のルールファイルでは上記の名前を使っています。

**まずPL1をチューニングする理由。** レベルを上げるたびにルールと誤検知が増えます。PL1がきれいになる前にレベルを上げると、どの除外がどのレベルに属するか判別できません。ドキュメントに記載された手順は次のとおりです。

1. PL1でブロックを有効にし、除外で誤検知を解消します（セクション5）。
2. 検出レベルをブロックレベルより1つ上げます。新しいルールはログに記録されますが、スコアには加算されません。
3. そのログをもとに、新しいレベルでの誤検知に対する除外を記述します。
4. ブロックレベルを上げます。

しきい値を上げて誤検知を許容する方法は、CRSによれば「直感に反するだけでなく、悪い慣行」です。しきい値をデフォルトより高くすると、「かなりの数の攻撃」が通過すると警告しています。例外として認められているのは、チューニングを開始した時点での**一時的な**非常に高いしきい値（最大10000の値が例示されています）で、時間をかけて徐々に引き下げる方法です。

**ルールIDの範囲とファイル構成。** CRSはID 900,000～999,999を予約しています。各ファイルには1,000個のIDブロックが割り当てられ、IDにはファイル番号が含まれます。`REQUEST-942-...` には `942xxx` のルールがあります。チューニング担当者がよく読むファイルは次のとおりです。

| ファイル | 内容 |
|---|---|
| `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf.example` | 実行時除外（セクション5） |
| `REQUEST-901-INITIALIZATION.conf` | デフォルト、ボディプロセッサの選択 |
| `REQUEST-911`～`REQUEST-922` | メソッドの強制、スキャナー検出、プロトコルの強制と攻撃、multipart |
| `REQUEST-930`～`REQUEST-934` | LFI、RFI、RCE、PHP、一般ルール |
| `REQUEST-941-APPLICATION-ATTACK-XSS.conf` | XSS |
| `REQUEST-942-APPLICATION-ATTACK-SQLI.conf` | SQLインジェクション |
| `REQUEST-943`, `REQUEST-944` | セッション固定、Java |
| `REQUEST-949-BLOCKING-EVALUATION.conf` | インバウンドの判定 |
| `RESPONSE-950`～`RESPONSE-956` | データ漏えい |
| `RESPONSE-959-BLOCKING-EVALUATION.conf` | アウトバウンドの判定 |
| `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf.example` | 設定時除外（セクション5） |

<a id="crs-exclusions"></a>

## 5. CRSルールの除外：保護を最も多く残す方法

ルール除外は、定められたコンテキストで、CRSのルールを実行しないようにするか、ルールが検査する変数を1つ除外するものです。CRSのドキュメントでは4種類が定義されています。

| | ルール全体（またはタグ） | ルール（またはタグ）の変数1つ |
|---|---|---|
| **設定時**（すべてのリクエストに適用） | `SecRuleRemoveById`, `SecRuleRemoveByTag` | `SecRuleUpdateTargetById`, `SecRuleUpdateTargetByTag` |
| **実行時**（`ctl` を使い、リクエストごとに判断する `SecRule`） | `ctl:ruleRemoveById`, `ctl:ruleRemoveByTag` | `ctl:ruleRemoveTargetById`, `ctl:ruleRemoveTargetByTag` |

**配置は任意ではありません。** 実行時除外は、影響を与えるルールより**前に**実行される必要があるため、`REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf` に記述します。設定時除外は、ルールの定義より**後に**置く必要があるため、`RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf` に記述します。Corazaによると、`SecRuleRemoveById` はルールを読み込む `Include` の後に記述する必要があります。

**最も狭い除外**は、条件を付けた右下のセル、つまり**1つのルール**から**1つの変数**を、**1つのパス**（可能ならメソッドも1つ）に限って除外する方法です。CRSのドキュメントにある実行時除外の例もこの形式です。

```apache
SecRule REQUEST_URI "@beginsWith /dynamic/new_post" \
    "id:1020,phase:1,pass,t:none,nolog,ctl:ruleRemoveTargetById=941150;ARGS:text_input"
```

これは、URIが `/dynamic/new_post` で始まるリクエストについて、ルール941150が `ARGS:text_input` を検査しないという意味です。941150は他のすべての変数を引き続き検査し、他のすべてのパスでは `text_input` も引き続き検査します。除外ルールはフェーズ1で実行され、フェーズ2で実行される941150より前に処理されます。また、ローカル範囲のIDを使用しています。

保護を最も多く失うもの（避けるべきもの）から、最も狭いもの（優先すべきもの）への順です。

| 変更 | 失われる保護 |
|---|---|
| `SecRuleEngine DetectionOnly`、またはしきい値を恒久的に引き上げる | すべてのリクエストに対する、すべてのルール |
| `SecRuleRemoveByTag "attack-sqli"` | あらゆる場所での、すべてのSQLiルール |
| `SecRuleRemoveById 942100` | あらゆる場所での、1つのルール |
| 1つのパスに対する `ctl:ruleRemoveById=942100` | 1つのパス上での、すべての変数に対する1つのルール |
| `SecRuleUpdateTargetById 942100 "!ARGS:json.query"` | すべてのパス上での、1つのルールの1つの変数 |
| 1つのパスに対する `ctl:ruleRemoveTargetById=942100;ARGS:json.query` | 1つのパス上での、1つのルールの1つの変数 |

CRSとCorazaのドキュメントにある注意点:

- ターゲットの除外が適用されるのは、チェーンの最初のルールだけです。
- CRSのドキュメントでは、`ctl` は正規表現をサポートしないとされています。一方、Corazaの `ctl` ドキュメントには、`ARGS:/^json\.\d+\.jobdescription$/` という正規表現ターゲットの例があります。正規表現ターゲットはエンジン固有として扱い、変数名を正確に指定する方法を優先してください。
- パスをキーにした除外は、WAFが認識するパスと比較されるため、他のものと同じ方法で正規化してください。`REQUEST_FILENAME` はクエリ文字列を除外し、`REQUEST_URI` は含みます。
- すべての除外について、ルール、変数、パス、理由、担当者、有効期限を記録してください。AWS WAFの例外についても、[security/14のセクション3](../../security/14-waf-edge-api-security.md)で同じ助言をしています。

**プラグイン。** CRS v4では、v3のアプリケーション除外パッケージに代わり、プラグインシステムが導入されました。ルール除外プラグインは、既知のアプリケーションに合わせてルールを無効化または調整します。プラグインはコアルールの前後に、次の順序で読み込まれます。`crs-setup.conf`、`plugins/*-config.conf`、`plugins/*-before.conf`、`rules/*.conf`、`plugins/*-after.conf`。レジストリは[coreruleset/plugin-registry](https://github.com/coreruleset/plugin-registry)です。プラグインも他者が作成した除外であることに変わりはありません。読み込む前に、何を除外するのか確認してください。

<a id="aws-waf-statements"></a>

## 6. AWS WAFのステートメント、構成要素、キャパシティ

AWS WAFのモデルについてはワークブック09で扱いました。このセクションでは、ルールステートメントを構成する要素を扱います。

**ステートメントタイプ**（API名。「ネスト可能」とは、And/Or/Notの内部やスコープダウンステートメント内で使用できることを意味します）。

| ステートメント | 照合対象 | ネスト可能 | 基本WCU |
|---|---|---|---|
| `ByteMatchStatement`（コンソールでは文字列照合） | `EXACTLY`、`STARTS_WITH`、`ENDS_WITH`、`CONTAINS`、`CONTAINS_WORD` による、構成要素内の文字列 | はい | 完全一致、前方一致、後方一致は2。部分一致または単語一致は10 |
| `RegexMatchStatement` | 1つの正規表現 | はい | ガイドを参照 |
| `RegexPatternSetReferenceStatement` | 別途管理する正規表現パターンセット内のいずれかのパターン | はい | 25 |
| `SqliMatchStatement` | SQLインジェクション。`SensitivityLevel` は `LOW`（デフォルト）または `HIGH` | はい | `LOW` は20、`HIGH` は30 |
| `XssMatchStatement` | クロスサイトスクリプティング | はい | 40 |
| `SizeConstraintStatement` | 数値と比較した構成要素のサイズ | はい | ガイドを参照 |
| `GeoMatchStatement` | 国コード。また、検査するすべてのリクエストに国のラベルを付与 | はい | ガイドを参照 |
| `IPSetReferenceStatement` | IPセット内の送信元アドレス | はい | ガイドを参照 |
| `LabelMatchStatement` | 先行ルールが付与したラベル（`Scope: LABEL`）または名前空間（`Scope: NAMESPACE`） | はい | 1 |
| `AndStatement`, `OrStatement`, `NotStatement` | 論理的な組み合わせ | はい | ネストしたステートメントによる |
| `RateBasedStatement` | 集約インスタンスごとのリクエストレート（[ワークブック09](./09-edge-security-waf-ddos.md)） | いいえ | ガイドを参照 |
| `ManagedRuleGroupStatement`, `RuleGroupReferenceStatement` | ルールグループ | いいえ。Web ACLルールの最上位のみ | グループの固定キャパシティ |

上記の照合ステートメントに**追加されるWCU**: **すべてのクエリパラメーター**では10 WCUを加算し、**JSONボディ**では基本コストを**2倍**にし、**テキスト変換ごと**および事前解析変換ごとに10 WCUを加算します。スコープダウンステートメントのコストは、その内部にあるステートメントのWCUのみで、それ以外はかかりません。

**`FieldToMatch`** はステートメントごとに1つの構成要素を指定します。`UriPath`、`QueryString`、`SingleQueryArgument`、`AllQueryArguments`、`Method`、`SingleHeader`、`Headers`、`Cookies`、`HeaderOrder`、`Body`、`JsonBody`、`JA3Fingerprint`、`JA4Fingerprint` などがあります。複数の構成要素を検査するには、ステートメントを複数作成して組み合わせてください。ステートメントがすべてのヘッダー（`Headers`）またはすべてのCookie（`Cookies`）を検査する場合、転送されるのは先頭8 KBと先頭200項目だけです。`SingleHeader` ステートメントは、指定した1つのヘッダーの内容全体を検査します。ボディはリソースタイプの検査上限までしか転送されません。上限とサイズ超過時の処理については、[security/14のセクション4](../../security/14-waf-edge-api-security.md)に記載されています。

**`JsonBody`** はフィールド単位のルールを可能にする構成要素です。

| フィールド | 値 | 意味 |
|---|---|---|
| `MatchPattern` | `All: {}` または `IncludedPaths: ["/a/b", ...]`（JSON Pointer） | 検査する要素。**除外するパスのオプションはありません**。含めるものを列挙します。 |
| `MatchScope` | `ALL`, `KEY`, `VALUE` | キー、値、またはその両方 |
| `InvalidFallbackBehavior` | `EVALUATE_AS_STRING`, `MATCH`, `NO_MATCH` | 解析に失敗した場合の処理。未設定の場合、AWS WAFは最初の解析失敗までの範囲だけを評価します。 |
| `OversizeHandling` | `CONTINUE`（デフォルト）、`MATCH`、`NO_MATCH` | 検査上限より大きいボディの処理 |

**テキスト変換**は、`{ "Priority": n, "Type": "..." }` オブジェクトのリストです。AWS WAFは優先度の低い順に実行します。優先度はすべて異なる必要がありますが、連続している必要はありません。

**SQLインジェクションの感度。** デフォルトは `LOW` です。Developer Guideでは、攻撃をより多く検出できるため `HIGH` を推奨すると同時に、誤検知も増えるとしています。API Referenceでは、他のSQLインジェクション対策があるリソースや、誤検知の許容度が低いリソースには `LOW` を推奨しています。AWSのマネージドSQLデータベースルールグループは、`SQLi_*` ルールで組み込みステートメントを `LOW` に設定して使用しています。

**WCUの予算計算例。** Web ACLが使用できるのは最大5,000 WCUで、基本料金には1,500 WCUが含まれます（[ワークブック09のセクション5](./09-edge-security-waf-ddos.md)。2027年2月に発表された料金変更へのリンクもあります）。公開されているコストに基づくと、次のようになります。

| 項目 | WCU | 数値の出典 |
|---|---|---|
| `AWSManagedRulesCommonRuleSet` | 700 | マネージドルールグループのキャパシティ |
| `AWSManagedRulesSQLiRuleSet` | 200 | マネージドルールグループのキャパシティ |
| `AWSManagedRulesKnownBadInputsRuleSet` | 200 | マネージドルールグループのキャパシティ |
| `JsonBody` に対する、`URL_DECODE` と `HTML_ENTITY_DECODE` を適用する `LOW` の `SqliMatchStatement` 1つ | 20 × 2 + 2 × 10 = 60 | ステートメントの基本コスト、JSONの2倍計算、変換 |
| `LabelMatchStatement` 1つ | 1 | ステートメントのコスト |
| バイト照合とレートベースルールを加える前の小計 | 1,161 | 合計 |

AWS WAFが共有する変換を1回だけ数える場合、実際の合計はこの合計値より**低く**なる場合があります。`NONE` 変換が10 WCUを加算するかどうかは、ドキュメントに記載されていません。デプロイ前に、ルール一覧を `CheckCapacity` に渡してください。信頼すべき数値は、このAPIが返す値だけです。

<a id="managed-rule-groups"></a>

## 7. マネージドルールグループ：オーバーライド、スコープダウン、ラベル、バージョン

マネージドルールの内部は不透明です。ルール名、説明、ラベルは確認できますが、パターンは確認できません。4つのスイッチでチューニングしますが、それぞれ保護を異なる範囲で取り除きます。

| スイッチ | 動作 | 残る保護 |
|---|---|---|
| **ルールアクションのオーバーライド**（ルールごとの `RuleActionOverrides`） | そのルールの一致にオーバーライド（通常は `Count`）を適用し、グループの残りの評価は続行する | 他のすべてのルール。そのルールも引き続きリクエストに**ラベルを付ける** |
| グループの**スコープダウンステートメント** | スコープダウンに一致しないリクエストは、**グループ全体**に一致しないものとして扱われる | 対象外リクエストには、このグループによる保護は何も残らない |
| グループの後に置く**ラベル照合ルール** | オーバーライドしたルールが付けたラベルを独自のルールで読み取り、たとえば誤検知が発生するパスでなければブロックするといった判断をする | 独自に除外した組み合わせ以外のすべて |
| **バージョン**の固定 | 変更するか有効期限が切れるまで静的バージョンを使用する | そのバージョンに含まれていた保護 |

API ReferenceとDeveloper Guideの補足:

- **オーバーライドに指定するルール名は大文字・小文字を区別**します。マネージドルールグループでは、無効なルール名を指定したオーバーライドはAWS WAFに**黙って無視されます**。入力を間違えると、そのルールはブロックし続けるのに、エラーは通知されません。ルールグループのドキュメントまたは `DescribeManagedRuleGroup` から名前をコピーし、ログの `overriddenAction` でオーバーライドを確認してください。
- グループを参照するルールの `OverrideAction` は、通常 `None` にします。[ワークブック09](./09-edge-security-waf-ddos.md)で説明しているとおり、`Count` を設定してもグループ内ルールの評価方法は変わりません。
- スコープダウンステートメントはリクエストを選択するだけです。グループの検査方法は変更できず、独自のテキスト変換がグループに引き継がれることもありません。
- ラベル照合ステートメントが認識するのは、同じWeb ACL内の**先行ルール**が評価時に付けたラベルだけです。ラベルはその評価の外には保持されませんが、ログとラベルメトリクスには表示されます。また、後述する動的ラベル補間を使い、値をヘッダーにコピーしてオリジンに渡すこともできます。すべてのAWS Managed Rulesグループはラベルを付けます。たとえばSQLデータベースグループは、`SQLi_BODY` に対して `awswaf:managed:aws:sql-database:SQLi_Body` というラベルを付けます。
- **バージョン。** バージョンを指定しない場合はベンダーのデフォルトバージョンが使われます。AWSはAWS Managed Rulesのデフォルトを別の静的バージョンに切り替える前に、SNS通知を送信します。静的バージョン（例: `Version_8.0`）は、変更するか有効期限が切れるまで固定されます。`ListAvailableManagedRuleGroupVersions` で、利用可能なバージョンと現在のデフォルトを確認できます。AWS Managed Rulesのバージョンは有効期限が切れると自動的にデフォルトに切り替わり、有効期限の切れたバージョンを引き続き使用しているWeb ACLに対し、AWS WAFは他の更新をブロックします。本番環境への適用前にルールの変更をテストする必要がある場合は、静的バージョンを固定し、有効期限メトリクスを追跡して通知を購読してください。2026年11月17日以降、Bot Controlグループ（このグループのみ）は、新しい静的バージョンがAWSからリリースされるたびに切り替わる `LATEST` も提供しています。事前通知もリリース候補の段階もありません。一方、デフォルトバージョンの場合は、切り替えの少なくとも1週間前にSNS通知が届きます。`LATEST` を選ぶと、本番前のテストという本ワークブックの制御を、検出の迅速化と引き換えにすることになります。どのグループを自動更新にするかを記録してください（[ワークブック09のセクション5](./09-edge-security-waf-ddos.md)）。

これは、1つのルールをCountにオーバーライドし、バージョンを固定したマネージドSQLデータベースグループです。これは**Web ACL内の1つのルール**であり、完全なWeb ACLではありません。バージョン文字列は、`ListAvailableManagedRuleGroupVersions` で確認した値に置き換えるプレースホルダーです。

```json
{
  "Name": "aws-sqli",
  "Priority": 20,
  "Statement": {
    "ManagedRuleGroupStatement": {
      "VendorName": "AWS",
      "Name": "AWSManagedRulesSQLiRuleSet",
      "Version": "<static version from ListAvailableManagedRuleGroupVersions>",
      "RuleActionOverrides": [
        { "Name": "SQLi_BODY", "ActionToUse": { "Count": {} } }
      ]
    }
  },
  "OverrideAction": { "None": {} },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "aws-sqli" }
}
```

**構成ツールとしてのラベル。** ラベルを付けるだけのCountルールの後に、And、Or、Notでラベルの組み合わせを照合するルールを置く方法で、AWS WAFは複数のシグナルから判断を組み立てます。AWSは誤検知対策としてこのパターンを説明しています。つまり、問題のあるルールはグループ内でCountにし、ラベル照合ルールはグループの後に残します。独自のルールは `RuleLabels` でラベルを追加できます（それぞれ最大5つの名前空間を指定できますが、`aws` や `managed` などの予約語は使えません）。

<a id="label-interpolation"></a>

**ラベルの転送：動的ラベル補間。** [2026年5月11日の発表](https://aws.amazon.com/about-aws/whats-new/2026/05/aws-waf-dynamic-label-interpolation/)によると、カスタムリクエストヘッダー、カスタムレスポンスヘッダー、カスタムレスポンスボディでは `${namespace:}` プレースホルダーを使用できます。AWS WAFは評価時に、リクエストに付けられたラベルをもとにこの値を解決します。新しいAPIフィールドはなく、追加コストもありません。Developer Guideにある解決ルールは次のとおりです。

- **末尾のコロン**は重要です。名前空間内のすべてのラベルを要求します。ラベルが1つなら最後のセグメント（`${awswaf:managed:aws:bot-control:bot:category:}` は `scraping` になる）、複数ならカンマ区切りリスト、ラベルがなければ空文字列になります。
- 独自ルールのラベルを指定する場合は**完全修飾名**が必要です（`${awswaf:<account id>:webacl:<web ACL name>:app:tier:}`）。ラベル照合ステートメントでは短縮形も使えます。
- 文字列値1つにつきプレースホルダーは**最大10個**です。それ以降のプレースホルダーはリテラル文字列のまま出力されます。
- **合成ラベル**はリクエスト自体から解決されます。`${awswaf:request_id:}`、`${awswaf:ip:}`、`${awswaf:ja3:}`、`${awswaf:ja4:}` が使えます。ブロックページにリクエストIDを表示すれば、誤検知を報告する利用者が問い合わせ時にそのIDを伝えられます。

これが、CRS形式のシグナルセットをアプリケーションに渡すためにAWS WAFが提供する最も近い方法です。WAFがCountでラベルを付け、アプリケーションがシグナルを組み合わせて、たとえばMFAを必須にするといった判断をします。このワークブック用に作成した、JSONの例にあるSQLデータベースグループの後に配置する**Web ACL内の1つのルール**を示します。

```json
{
  "Name": "forward-sqli-labels",
  "Priority": 23,
  "Statement": {
    "LabelMatchStatement": { "Scope": "NAMESPACE", "Key": "awswaf:managed:aws:sql-database:" }
  },
  "Action": {
    "Count": {
      "CustomRequestHandling": {
        "InsertHeaders": [
          { "Name": "sqli-labels", "Value": "${awswaf:managed:aws:sql-database:}" },
          { "Name": "request-id", "Value": "${awswaf:request_id:}" }
        ]
      }
    }
  },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "forward-sqli-labels" }
}
```

AWS WAFは挿入するリクエストヘッダーすべてに `x-amzn-waf-` を付けるため、オリジンは `x-amzn-waf-sqli-labels`（セクション11のリクエストでは `SQLi_Body`）と `x-amzn-waf-request-id` を受信します。注意点は2つあります。

- **偽装。** AWS WAFは、ルールが同じ名前のヘッダーを挿入する場合に限り、そのヘッダーを上書きします。どのルールもヘッダーを追加しないリクエストでは、クライアントが独自の `x-amzn-waf-*` ヘッダーを送信できます。AWSは、ヘッダー名がすでに `x-amzn-waf-` で始まるリクエストをブロックする文字列照合ルール（`MatchScope: KEY`、`STARTS_WITH` を指定した `Headers`）をドキュメント化しています。このルールを最初に置き、リファレンス設計ではWAF経由が唯一の経路であるため、アプリケーションがこれらのヘッダーを信頼するのはWAF経由の場合だけにしてください（[ワークブック08](./08-cdn-edge-delivery.md#edge-origin-path)）。
- **アクションの種類。** カスタムリクエストヘッダーは、CountやAllowなどの非ブロッキングアクションでのみ追加されます。ブロックされたリクエストでは、カスタムレスポンスボディまたはヘッダーを通じて値を返します。

<a id="crs-aws-mapping"></a>

## 8. CRSの概念をAWS WAFに対応付ける方法と、その対応が崩れる箇所

| CRSまたはSecLangの概念 | 最も近いAWS WAFの構成 | 対応の忠実度 |
|---|---|---|
| 変数（`ARGS`、`REQUEST_HEADERS`、`REQUEST_COOKIES`、JSONの `ARGS`） | `FieldToMatch`（`AllQueryArguments`、`Headers`、`Cookies`、`JsonBody`、...） | 近い。ただし1つのステートメントにつき構成要素は1つで、セクション6の転送上限もある |
| `t:` 変換チェーン | `Priority` による `TextTransformations` | 近い。変換の名前と正確な動作は異なる |
| `@rx`、`@pm` | `RegexMatchStatement`、`RegexPatternSetReferenceStatement`、`ByteMatchStatement` | 意図は近い。正規表現の方言は異なる（CorazaではRE2、AWS WAFでは例外付きlibpcre） |
| `@detectSQLi`、`@detectXSS`（libinjection） | `SqliMatchStatement`（`LOW`/`HIGH`）、`XssMatchStatement` | **概算的**。AWSは検出エンジンを明らかにしていないため、同じ文字列でも結果が異なる場合がある |
| `chain` | `AndStatement` | 近い |
| `deny` / `pass` | `Block` / `Count` | 近い。ただしAWSの `Allow` も**終了アクション**であり、先に実行されると後続のルールをすべてスキップする |
| アノマリースコアとしきい値 | 同等のものはない。Countとラベルを使用し、その後にAnd/Or/Notを使った `LabelMatchStatement` を置く | **概算的**。ラベルで表現できるのは「ラベルAとラベルB」のようなブール値の組み合わせで、しきい値付きの合計ではない。「5つのうち弱いシグナルが2つ」という条件は、組み合わせとして明示する必要がある |
| パラノイアレベル | 選択したマネージドルールグループと `SensitivityLevel` | **同等のものはない**。ルールを追加または削除するレベル切り替えはない |
| `SecRuleRemoveById` | `RuleActionOverrides` によるCountへの変更 | 近い。ルールがラベルを付け続けるので、可観測性は高い |
| `ctl:ruleRemoveTargetById`（1つの変数、1つのパス） | マネージドルールに対する直接的な同等手段はない。ルールをCountにオーバーライドし、そのパスを除外するラベルルールを追加して、他のフィールドは `JsonBody` の `IncludedPaths` を使った独自ステートメントで検査する | **粗い**。除外はルールとパスの単位となり、フィールド単位の検査範囲は手作業で再構築する必要がある（セクション11） |
| `SecRuleEngine DetectionOnly` | すべてのルールへのCountオーバーライド、または独自ルールのCountアクション | 近い |
| CRSのリリースバージョン | マネージドルールグループの `Version` | 近い |
| 引数区切り文字（`SecArgumentSeparator`。ModSecurityの `modsecurity.conf-recommended` は `application/x-www-form-urlencoded` に対して `&` を設定） | 事前解析の `REPLACE_SEMICOLONS_WITH_AMPERSANDS`（セクション2） | **Corazaには移植できない**。Corazaのディレクティブ一覧では、解析後に破棄するModSecurityディレクティブの中に `SecArgumentSeparator` が含まれている |
| スコアまたはシグナルをバックエンドに渡す | 動的ラベル補間によって `x-amzn-waf-` リクエストヘッダーに埋め込む（セクション7） | 概算的。数値スコアではなくラベル値 |
| go-ftwの回帰テスト | 隔離されたテスト用Web ACLに対し、クラウドモードのgo-ftwを実行（HTTPステータスのみ） | 概算的。結果にはルールIDがなく、ステータスコードだけが含まれる |

実際上の帰結は、CRSで1行で済む除外がAWS WAFでは3つのルールになる場合があり、それぞれにWCUがかかり、テストも必要になるということです。

<a id="tuning-method"></a>

## 9. 誤検知のチューニング手法

[ワークブック09のセクション10](./09-edge-security-waf-ddos.md)では、想定される一致とロールバックトリガーを含むCountモードのロールアウト計画をすでに扱っています。このセクションでは、その途中段階、つまり一致を除外に変える方法を扱います。

1. **ブロックせずにベースラインを取る。** CRSでは `SecRuleEngine DetectionOnly` または、ドキュメントに記載された一時的な高いしきい値を使います。AWS WAFでは、マネージドルールをCountにオーバーライドします。週単位のサイクル、バッチジョブ、リリースを観測できる期間、実行してください。
2. **非ブロッキングの一致を捉える証拠を収集する。** CRSでは、ルールID、一致した変数、値を含むエンジンのエラーおよび監査ログを使います。AWS WAFでは、ログ（`nonTerminatingMatchingRules`、`ruleGroupList`、`labels`）とラベルメトリクスを使います。サンプリングされたリクエストやWeb ACLのメトリクスでは、マネージドルールグループ内のCount一致が見えない場合があります（ワークブック09のセクション9）。
3. **すべての一致を分類する。** 真陽性（攻撃またはスキャナー）、誤検知（正当なトラフィック）、不明のいずれかに分類します。誤検知はルールID、変数、パスごとにまとめます。同じパス上の同じフィールドであれば、リクエスト数にかかわらず1つの問題として扱います。
4. **できる範囲で原因を修正する。** 独自のルールに誤りがあるなら、その構成要素、変換、パターンを修正します。アプリケーションがヘッダー内の自由記述フィールドなど、通常とは異なる値を送信しているなら、アプリケーションの変更を検討します。
5. **最も狭い除外を記述する。** ルール、次にフィールド、次にパス、次にメソッドの順で絞り込みます。CRSでは、パス条件の中に `ctl:ruleRemoveTargetById` を置きます。AWS WAFでは、Countへのオーバーライドにラベルルールを組み合わせ、必要に応じて独自ルールで検査範囲を補います。1つのフィールドの問題を解決するために、ルールグループ全体、タグ全体、エンジン全体を無効に**しないでください**。担当者と有効期限を記録します。
6. **除外を回帰テストする**（セクション10）。原因となった無害なリクエストと、その周辺にある既知の不正リクエストを使います。
7. **一度に1つずつ変更を適用する**。ワークブック09のロールバックトリガーを使い、ブロックする設定に移行します。
8. **監視し、見直す。** アプリケーションの新しいフィールド、CRSの新しいリリース、マネージドルールの新しいバージョンはいずれも新たな誤検知をもたらす可能性があります。アップグレードのたびにテストデータセットを再実行してください。

| 証拠 | 証明できること | 証明できないこと |
|---|---|---|
| 正当だと分かっているリクエスト上のルールIDと一致した変数 | そのフィールドでルールが作動すること | そのフィールドが攻撃に使われることは決してない、ということ |
| 除外後に一致がゼロ | その無害なリクエストが一致しなくなったこと | そのフィールド内の攻撃も引き続き検出できること（設計上、できません） |
| 同じパス上で引き続き一致する既知の不正リクエスト | 他のフィールドとルールがそのパスを引き続き保護していること | 含めていないエンコードへの対応範囲 |

<a id="regression-testing"></a>

## 10. ルールの回帰テスト

除外はセキュリティ制御に対するコード変更です。後から誰かが対象を広げた場合に失敗するテストが必要です。

**go-ftw** はCRSプロジェクトのテストランナーです。CRSのテストページでは、「以前使われていたテストランナーftwの後継」と説明されています（go-ftwのREADMEによると、FTWはFramework for Testing WAFsの略です）。テストは、トップレベルに `meta`、`rule_id`、`tests` を持つYAMLファイルです。各テストには `test_id`、`desc`、`stages` があります。各ステージには `input`（メソッド、URI、ヘッダー、データ、送信先）と `output` があります。出力はステータスの検証（`status`）またはログの検証（`expect_ids` または `no_expect_ids` を指定した `log`）のいずれかです。デフォルトでは、go-ftwはWAFのログから一致したルールIDを確認します。**クラウドモード**（`--cloud`、または設定で `mode: 'cloud'`）では、HTTPステータスコードだけで判定します。これは、テスト用Web ACLのようにログを読み取れないWAFに対して使う方法です。テスト用Web ACLをテスト用internal ALBに関連付け、同じVPC内のホストからgo-ftwを実行するか、VPC originを使ってテスト用CloudFrontディストリビューションに関連付けてください。テストのためにインターネット向けロードバランサーを前段に置いてはいけません。CRSのルール942100に対するテストには、既知の不正なボディ `var=1234 OR 1=1` が含まれています。レスポンスフェーズのテストでは、WAFテスト用の単純なバックエンドサーバーAlbedoを使用します。

これは、CRSのテストファイルと同じ構造で、このワークブック用に作成したテストファイルです。本番環境や第三者のシステムではなく、`127.0.0.1` 上の隔離されたテストインスタンス専用です。

```yaml
---
meta:
  author: "platform-team"
  description: "Exclusion 1100 for /api/search (worked scenario, not run)"
rule_id: 942100
tests:
  - test_id: 1
    desc: "Benign search phrase in json.query on /api/search is not flagged"
    stages:
      - input:
          dest_addr: 127.0.0.1
          port: 80
          method: POST
          uri: "/api/search"
          headers:
            Host: localhost
            User-Agent: "OWASP CRS test agent"
            Content-Type: application/json
          data: '{"query":"how to use union select in postgres","filters":{"category":"books"}}'
        output:
          log:
            no_expect_ids: [942100]
  - test_id: 2
    desc: "Known-bad string in another field on the same path is still flagged"
    stages:
      - input:
          dest_addr: 127.0.0.1
          port: 80
          method: POST
          uri: "/api/search"
          headers:
            Host: localhost
            User-Agent: "OWASP CRS test agent"
            Content-Type: application/json
          data: '{"query":"books","filters":{"category":"1234 OR 1=1"}}'
        output:
          log:
            expect_ids: [942100]
```

**全般的な攻撃ではなく、除外の境界を中心にテストデータセットを設計してください。**

| ケース | 期待結果 | 理由 |
|---|---|---|
| 誤検知の原因となった正当なリクエスト | 検出されない | 修正が機能している |
| 同じパス上の**別のフィールド**にある既知の不正データ | 検出される | 除外がフィールド単位であることを確認する |
| **別のパス**の**同じフィールド**にある既知の不正データ | 検出される | 除外がパス単位であることを確認する |
| 同じパス上の同じフィールドにある既知の不正データ | 除外したルールでは検出されない（**残存リスク**として記録する） | 何を手放したかを正確に示す。ほかのルールまたはアプリケーション側の制御で対処する必要がある |
| `/api/search-export` のような**類似パス**の同じフィールドにある既知の不正データ | 検出される | 後から正確なパス照合を緩めてプレフィックス照合にし、除外の範囲が気付かぬうちに広がった場合に失敗させる |

4行目は、チームが書き忘れがちなケースです。このケースがなければ、除外の代償を誰も説明できません。

<a id="fp-exercise"></a>

## 11. 机上演習：JSON検索フィールドでのSQLi誤検知

机上演習です。**例示用シナリオであり、測定結果ではありません。** 以下のログは架空のもので、アドレスはドキュメント用の範囲から取得しています。この正確な語句を実際のエンジンが検出するかどうかはテストしていません。

**シナリオ。** 開発者向けドキュメントサイトは、JSONボディを持つ `POST /api/search` を提供します。ボディには自由記述の `query` フィールドと、`filters.category` があります。ユーザーはSQLチュートリアルを検索するため、`query` にはSQLのキーワードが頻繁に含まれます。同じアプリケーションは、次の2つのスタックの背後で稼働しています。

- **スタックA**: 内部ALBの後、クラスター内でCRS v4をPL1に設定して実行するCoraza。
- **スタックB**: 優先度20で `AWSManagedRulesSQLiRuleSet` を設定した、CloudFrontディストリビューション上のAWS WAF。

エッジパスはリファレンス構成と同じで、CloudFrontからVPC originを経由してinternal ALBに至ります（[ワークブック08](./08-cdn-edge-delivery.md#edge-origin-path)）。修正によって、インターネット向けロードバランサーやパブリックCIDRルールを追加してはなりません。

**スタックAのログ抜粋（架空、フィールドを簡略化）:**

| 時刻（UTC） | ルール | フェーズ | 一致した変数 | 一致した値 | メッセージ | 結果 |
|---|---|---|---|---|---|---|
| 10:02:11 | 942100 | 2 | `ARGS:json.query` | `how to use union select in postgres` | libinjectionによるSQLインジェクション攻撃を検出 | PL1インバウンドスコアに+5 |
| 10:02:11 | 949110 | 2 | `TX:BLOCKING_INBOUND_ANOMALY_SCORE` | `5` | インバウンドアノマリースコアが上限超過（合計スコア: 5） | `deny`、403 |

**スタックBのログ抜粋（架空、実際のフィールド名を使用。一部フィールドは省略）:**

```json
{
  "timestamp": 1797328931000,
  "formatVersion": 1,
  "terminatingRuleId": "aws-sqli",
  "terminatingRuleType": "MANAGED_RULE_GROUP",
  "action": "BLOCK",
  "terminatingRuleMatchDetails": [
    { "conditionType": "SQL_INJECTION", "sensitivityLevel": "LOW", "matchedData": ["union", "select"] }
  ],
  "ruleGroupList": [
    { "ruleGroupId": "...", "terminatingRule": { "ruleId": "SQLi_BODY", "action": "BLOCK", "ruleMatchDetails": null } }
  ],
  "nonTerminatingMatchingRules": [],
  "httpRequest": { "clientIp": "203.0.113.45", "uri": "/api/search", "httpMethod": "POST" },
  "labels": [ { "name": "awswaf:managed:aws:sql-database:SQLi_Body" } ]
}
```

7日間に、こうしたブロックが2,900件の異なるクライアントアドレスから3,400件ありました。サポートチームがサンプルを確認したところ、すべて実際のユーザー検索でした。ほかに関係するルールやパスはありません。

**課題:**

1. **(a) CRSの除外。**
   - スタックAに最も狭い実行時除外を記述してください。ローカル範囲のルールIDを使い、配置するファイルと実行フェーズを示してください。
   - なぜ949110ではなく942100を対象にするのか説明してください。
   - `SecRuleRemoveById 942100` と `SecRuleUpdateTargetById 942100 "!ARGS:json.query"` が、どちらも回答の除外より範囲が広い理由を説明してください。
2. **(b) AWS WAFでの同等の実装。**
   - スタックB用のルールを記述してください。オーバーライド、ラベルルール、優先度を含めます。
   - グループにスコープダウンステートメントを設定するのは適切かどうか、その理由も示してください。
   - `/api/search` 上の `filters.category` について、設計でどの範囲の保護が維持されるか述べ、保護が失われる場合は復元するルールを追加してください。
   - セクション6に基づき、追加WCUを見積もってください。
3. **(c) 回帰テストケース。** 両方のスタックについて、セクション10のテストデータセットを記述してください。スタックBでは、クラウドモードのgo-ftwで確認できることと、できないことも述べてください。
4. **(d) ブロックに移行する条件。**
   - 各変更をブロック設定にする前に必要な証拠と期間を定義してください。
   - 誰が変更を承認するかを定義してください。
   - ロールバックトリガーを定義してください。ワークブック09のセクション10の形式を使い、そこにある数値はコピーしないでください。
5. **残存リスク。** 攻撃者が `/api/search` の `query` フィールドで何を得られるか、そして代わりにどの制御で対処する必要があるか（検索バックエンドでのパラメーター化クエリなど）を、1段落で記述してください。

<details>
<summary>回答例の概要（自分の回答を書いてから確認してください）</summary>

**(a)** ファイル `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`、フェーズ1:

```apache
SecRule REQUEST_FILENAME "@streq /api/search" \
    "id:1100,phase:1,pass,t:none,nolog,ctl:ruleRemoveTargetById=942100;ARGS:json.query"
```

- **942100を選ぶ理由:** 949110はスコアをしきい値と比較するだけです。949110を除外すると、すべてのルールによるブロックが無効になります。フィールドに一致したルールは942100です。
- **代替案の範囲が広い理由:**
  - `SecRuleRemoveById 942100` は、すべてのパスのすべてのフィールドについてルールを削除します。
  - `SecRuleUpdateTargetById` は、すべてのパスで942100から `json.query` を削除します。
- **引き続き確認すべきこと:**
  - 自分のエンジンのログで変数名を確認する。
  - `REQUEST_FILENAME` に正規化済みのパスが格納されていることを確認する。
  - `REQUEST_METHOD` に対するチェーンでメソッド条件を加えると、除外をさらに狭められます。

**(b)**

- **優先度20:** `SQLi_BODY` をCountにオーバーライドするマネージドグループ（JSONの例はセクション7を参照）。
- **優先度21:** `SQLi_Body` ラベルがあり、パスが誤検知の発生する `/api/search` **ではない**場合にブロックするルール:

```json
{
  "Name": "sqli-body-except-search",
  "Priority": 21,
  "Statement": {
    "AndStatement": {
      "Statements": [
        { "LabelMatchStatement": { "Scope": "LABEL", "Key": "awswaf:managed:aws:sql-database:SQLi_Body" } },
        { "NotStatement": { "Statement": { "ByteMatchStatement": {
            "SearchString": "/api/search", "FieldToMatch": { "UriPath": {} },
            "TextTransformations": [{ "Priority": 0, "Type": "NORMALIZE_PATH" }],
            "PositionalConstraint": "EXACTLY" } } } }
      ]
    }
  },
  "Action": { "Block": {} },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "sqli-body-except-search" }
}
```

この設計では、`/api/search` 上では `query` だけでなく、ボディ内のどこにあるSQLインジェクションもブロックされなくなります。CRSの回答よりも大まかな対応です。他のフィールドへの保護を復元するには、次のようにします。

- **優先度22:** パスが `/api/search` と完全一致することを条件とし、`JsonBody` に次の設定を指定した `SqliMatchStatement` を適用するルールを追加します。
  - `"MatchPattern": { "IncludedPaths": ["/filters/category"] }`
  - `"MatchScope": "VALUE"`
  - `"InvalidFallbackBehavior": "EVALUATE_AS_STRING"`
  - `"OversizeHandling": "MATCH"`
  - テキスト変換は `URL_DECODE`（優先度0）と `HTML_ENTITY_DECODE`（優先度1）。
  - アクションはBlock。
- **保守上のリスク:** `IncludedPaths` は検査するフィールドを列挙するため、後からAPIに追加されたフィールドは、誰かが追加するまで検査されません。リリースチェックリストに追加してください。
- **スコープダウン:** `/api/search` を除外するグループのスコープダウンステートメントでは、そのパスに対するヘッダー、Cookie、クエリ引数のルールも含め、すべてのSQLデータベースルールが無効になります。採用しないでください。
- **任意の可視性向上策:** セクション7の `forward-sqli-labels` ルールを優先度23に置くと、検索バックエンドで、マネージドルールがブロックしていたであろう `/api/search` のリクエストを記録できます。保護の復元にはなりません。
- **その他のルール:** `SQLiExtendedPatterns_BODY` についてもログを確認してください。そのルールもフィールドに一致する場合は、同じ対処が必要です。
- **WCUの見積もり:**
  - 優先度21: ラベル照合に1、完全一致のバイト照合に2、変換1つに10。
  - 優先度22: JSONのSQLiステートメントに60、パス照合に約2～12。
  - 合計で約75～85 WCU。`CheckCapacity` で確認してください。

**(c)** セクション10の表にある5行を、両方のスタックについて記述します。

- **スタックA:** 上記のgo-ftwファイルを使い、テスト3～5を追加します。
- **スタックB:** 隔離されたテスト用Web ACLをテスト用internal ALBに関連付け、同じVPC内のホストからクラウドモードのgo-ftwを実行します（または、VPC originを使ったテスト用CloudFrontディストリビューションを使用します）。インターネット向けロードバランサーを使用してはいけません。403か、403以外かは確認できます。
  - どのルールが一致したかは分かりません。
  - テスト用Web ACLのログにある `terminatingRuleId` とラベルを確認します。

**(d)** 判定条件の例:

- **期間:** 対象ルールをDetectionまたはCountのままにして、除外を7日間運用する。
- **証拠:**
  - `/api/search` の `ARGS:json.query` に対する942100の一致がゼロ。
  - 両方のスタックで回帰テスト5ケースすべてに合格する。
  - 他のパスに対するCount一致がベースラインから変わっていない。
  - 他のパスに対する `SQLi_Body` のラベルメトリクスが変わっていない。
- **承認:** アプリケーションセキュリティ責任者が承認し、除外に有効期限を設定する。CRSまたはマネージドルールのバージョンをアップグレードするたびに見直す。
- **ロールバック:** 適用後、`/api/search` 以外のいずれかのパスで、ブロックされたリクエストの割合が7日間のベースラインを15分間上回った場合、オンコールエンジニアがラベルルールをCountに戻し、変更を記録する。

</details>

**レビュー基準:**

- それぞれの除外が、ルール1つ、変数またはラベル1つ、パス1つを対象にしている。グループ全体を無効にしていない。
- CRSの除外をCRSより前に配置し、対象ルールより前のフェーズで実行している。
- AWSの設計で、`/api/search` 上で失われる検査範囲と、それ以外を復元する方法を明確に示している。
- 回帰テストデータセットに、残存リスクのケースと類似パスのケースが含まれている。
- 本番環境や第三者を対象とするテストがなく、オリジンを外部公開する設計変更もない。

## 12. 成果物と完了基準

| 成果物 | 完了基準 |
|---|---|
| ルール構造シート | 運用する3つのルールについて、構成要素、変換チェーン、オペレーター、アクションと、それぞれで既知の回避リスクまたは誤検知リスクを1つ記載している |
| CRS設定メモ | ブロックおよび検出のパラノイアレベル、しきい値、`application/json` 用のボディプロセッサ、除外ファイルの場所を記載している |
| 除外台帳 | 各除外について、ルール、変数またはラベル、パス、メソッド、理由、担当者、有効期限、対象のテストファイルを記載している |
| AWS WAFルール設計 | オーバーライド、ラベルルール、バージョンを固定するかデフォルトにするかとその理由、`CheckCapacity` の結果を記載している |
| 回帰テストデータセット | 各除外について5つの境界ケースを含み、942100の既知の不正データをベースラインとしている |

以下について、根拠とともに説明できれば完了です。

- `block` を使うCRSの検出ルールが、それ単独ではブロックしない理由。
- デフォルトのしきい値と重大度スコアの組み合わせ方。
- パラノイアレベルを上げる前にPL1をチューニングする理由。
- 保護を最も多く残す除外の種類。
- AWS WAFのラベルがスコアリングをどの程度近似し、その近似がどこで破綻するか。
- マネージドルールのオーバーライドでルール名を誤記すると危険な理由。

[ワークブック09](./09-edge-security-waf-ddos.md)でAWS WAFのモデルを、[WAF、エッジ、APIセキュリティ](../../security/14-waf-edge-api-security.md)で検査上限を確認した後、[クイズ](../../quizzes/networking/expert/11-waf-rule-engineering-quiz.md)に取り組んでください。

## 参考資料

OWASP CRS

- [CRSドキュメント](https://coreruleset.org/docs/): [アノマリースコアリング](https://coreruleset.org/docs/2-how-crs-works/2-1-anomaly_scoring/index.html)（しきい値5と4、重大度スコア、ブロック判定ファイル、早期ブロック）、[パラノイアレベル](https://coreruleset.org/docs/2-how-crs-works/2-2-paranoia_levels/index.html)、[誤検知とチューニング](https://coreruleset.org/docs/2-how-crs-works/2-3-false-positives-and-tuning/index.html)（4種類の除外、配置、例）
- [ルールID](https://coreruleset.org/docs/3-about-rules/ruleid/index.html)、[ルール](https://coreruleset.org/docs/3-about-rules/rules/index.html)（ファイル構成）
- [プラグイン](https://coreruleset.org/docs/4-about-plugins/4-1-plugins/index.html)、[インストール](https://coreruleset.org/docs/1-getting-started/1-1-crs-installation/index.html)（最新リリースの記載、アプリケーション除外パッケージからプラグインへの移行）、[エンジン連携の選択肢](https://coreruleset.org/docs/1-getting-started/1-4-engine_integration_options/index.html)（ModSecurity v2、v3、Corazaの互換性）
- [従来の検出モード（非推奨）](https://coreruleset.org/docs/5-advanced-topics/5-1-self-contained-mode/index.html)
- [ルールセットのテスト](https://coreruleset.org/docs/6-development/6-5-testing-the-rule-set/index.html)（go-ftw、Albedo）
- リリースタグ `v4.31.0` のCRSリポジトリファイル: [crs-setup.conf.example](https://github.com/coreruleset/coreruleset/blob/v4.31.0/crs-setup.conf.example)、[REQUEST-901-INITIALIZATION.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-901-INITIALIZATION.conf)、[REQUEST-942-APPLICATION-ATTACK-SQLI.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-942-APPLICATION-ATTACK-SQLI.conf)、[REQUEST-949-BLOCKING-EVALUATION.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-949-BLOCKING-EVALUATION.conf)、[942100の回帰テスト](https://github.com/coreruleset/coreruleset/blob/v4.31.0/tests/regression/tests/REQUEST-942-APPLICATION-ATTACK-SQLI/942100.yaml)
- [go-ftw README](https://github.com/coreruleset/go-ftw)（YAML形式、クラウドモード）、[CRSプラグインレジストリ](https://github.com/coreruleset/plugin-registry)

SecLangエンジン

- Coraza: [SecLang構文](https://coraza.io/docs/seclang/syntax/)、[ディレクティブ](https://coraza.io/docs/seclang/directives/)、[アクション](https://coraza.io/docs/seclang/actions/)、[オペレーター](https://coraza.io/docs/seclang/operators/)、[変換](https://coraza.io/docs/seclang/transformations/)、[変数](https://coraza.io/docs/seclang/variables/)、[実行フロー](https://coraza.io/docs/seclang/execution-flow/)、[入門](https://coraza.io/docs/tutorials/introduction/)、[JSONボディプロセッサのソース](https://github.com/corazawaf/coraza/blob/main/internal/bodyprocessors/json.go)
- ModSecurity: [リファレンスマニュアル v2.x](https://github.com/owasp-modsecurity/ModSecurity/wiki/Reference-Manual-(v2.x))、[v3.x](https://github.com/owasp-modsecurity/ModSecurity/wiki/Reference-Manual-(v3.x))（プロジェクトによって非推奨と明記）、[modsecurity.conf-recommended](https://github.com/owasp-modsecurity/ModSecurity/blob/v3/master/modsecurity.conf-recommended)（ルール200001）

AWS WAF Developer Guide

- [テキスト変換](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-transformation.html)、[事前解析テキスト変換](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-preparse-transformation.html)、[動的ラベル補間](https://docs.aws.amazon.com/waf/latest/developerguide/waf-dynamic-label-interpolation.html)、[カスタムリクエストヘッダーの挿入](https://docs.aws.amazon.com/waf/latest/developerguide/customizing-the-incoming-request.html)（`x-amzn-waf-` プレフィックス、プレフィックス偽装対策ルール）、[ドキュメントの変更履歴](https://docs.aws.amazon.com/waf/latest/developerguide/doc-history.html)、[文字列照合](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-string-match.html)、[正規表現パターンセット照合](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-regex-pattern-set-match.html)、[SQLインジェクション](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-sqli-match.html)、[クロスサイトスクリプティング](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-xss-match.html)、[ラベル照合](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-label-match.html)、[ANDステートメント](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-and.html)、[マネージドルールグループステートメント](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-managed-rule-group.html)、[スコープダウンステートメント](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-scope-down-statements.html)
- [ラベル照合の例](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-label-match-examples.html)、[Web ACLのキャパシティユニット](https://docs.aws.amazon.com/waf/latest/developerguide/aws-waf-capacity-units.html)
- [バージョン指定されたマネージドルールグループ](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning.html)、[Bot ControlマネージドルールグループのLATESTバージョン](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning-latest.html)、[バージョンの有効期限](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning-expiration.html)、[バージョンに関するベストプラクティス](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-best-practice.html)
- [ユースケース別ルールグループ](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-use-case.html)（SQLデータベースグループ、200 WCU、ルール名とラベル）
- [監視とチューニング](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html)（誤検知対策）、[ログフィールド](https://docs.aws.amazon.com/waf/latest/developerguide/logging-fields.html)、[ログの例](https://docs.aws.amazon.com/waf/latest/developerguide/logging-examples.html)（JSONボディの場所は `UNKNOWN` と報告）

AWS WAF API Reference

- [Statement](https://docs.aws.amazon.com/waf/latest/APIReference/API_Statement.html)、[Rule](https://docs.aws.amazon.com/waf/latest/APIReference/API_Rule.html)（`RuleLabels`、`OverrideAction`）、[OverrideAction](https://docs.aws.amazon.com/waf/latest/APIReference/API_OverrideAction.html)、[FieldToMatch](https://docs.aws.amazon.com/waf/latest/APIReference/API_FieldToMatch.html)、[JsonBody](https://docs.aws.amazon.com/waf/latest/APIReference/API_JsonBody.html)、[JsonMatchPattern](https://docs.aws.amazon.com/waf/latest/APIReference/API_JsonMatchPattern.html)、[TextTransformation](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html)、[SqliMatchStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_SqliMatchStatement.html)、[LabelMatchStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_LabelMatchStatement.html)、[ManagedRuleGroupStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_ManagedRuleGroupStatement.html)、[RuleActionOverride](https://docs.aws.amazon.com/waf/latest/APIReference/API_RuleActionOverride.html)、[ListAvailableManagedRuleGroupVersions](https://docs.aws.amazon.com/waf/latest/APIReference/API_ListAvailableManagedRuleGroupVersions.html)

標準

- [RFC 3986 セクション2.1](https://www.rfc-editor.org/rfc/rfc3986.html#section-2.1)（パーセントエンコード）、[RFC 6901](https://www.rfc-editor.org/rfc/rfc6901.html)（`IncludedPaths` で使用するJSON Pointer）、[RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)（ドキュメント用アドレス）

試験範囲（トピック選択にのみ使用）

- [AWS Certified Advanced Networking - Specialty (ANS-C01): ドメイン4](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01-domain4.html)
