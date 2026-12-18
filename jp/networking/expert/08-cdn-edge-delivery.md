# 08. CDN とエッジ配信の設計

> **最終更新日**: 2026年12月15日
> **ラボの範囲**: 読み取り専用の観察。この演習では、CloudFront が配信する公開アセットに対して `curl` リクエストを数回送信します。このワークブックでは、Distribution、Origin、VPC、ロードバランサーを作成しません。
> **検証状況**: Amazon CloudFront Developer Guide、AWS Knowledge Center のページ、RFC 9111/5861 を確認しました。執筆中に、CloudFront が配信する公開アセットのヘッダーを観察し、**Hit 応答のみ確認しました**（Miss は記録されていません）。Distribution は**設定も測定もしていません**。2026年12月の更新については、Origin の設定（Origin HTTP version）、Origin mutual TLS、Lambda Web Function OAC、CloudFront Functions のネットワーク呼び出し、標準ログのページを読みました。Viewer ヘッダーの内容は、What's New の投稿に基づいて要約しています。

このワークブックを終えると、**リクエストがどこで応答されるか**（エッジ POP、Regional Edge Cache、Origin Shield、または Origin）を予測し、応答ヘッダーから、なぜそこで応答されたかを説明し、Origin が CloudFront 経由でのみ到達可能になるようにエッジから Origin までの経路を図示できるようになります。

この章では基本事項を前提とします。DNS キャッシュと TTL の動作については、[Network Fundamentals Part 3](../../basics/06-network-fundamentals-part3.md)（[HTTP/1.1 メッセージの構造](../../basics/06-network-fundamentals-part3.md#http11-message-structure)を含む）を参照してください。TLS ハンドシェイク、SNI、終端ポイントについては[Part 2](../../basics/06-network-fundamentals-part2.md)、CloudFront、ALB、ACM の役割については[Part 4](../../basics/06-network-fundamentals-part4.md)で説明しています。Part 3 では DNS キャッシュを扱いますが、HTTP キャッシュは扱わないため、セクション6でこの章に必要な HTTP キャッシュの用語を定義します。BGP を使った Anycast ルーティングについては[ワークブック02](02-routing-policy-convergence.md)を、Origin の背後にあるプライベート接続については[ワークブック07](07-wan-hybrid-connectivity.md)を参照してください。

**準備するもの:** `curl` とインターネット接続が使えるシェル。AWS アカウントは不要です。リファレンス設計を自分で構築すると、CloudFront のリクエストとデータ転送、無料枠を超える Invalidation パス、Origin Shield のリクエスト、ロードバランサーの稼働時間、インスタンスの稼働時間に費用が発生します。**その費用とクリーンアップは、学習者自身の責任です**。既存の承認済みラボアカウント以外ではリソースを作成しないでください。

## 1. 問いを立てて読む

試験範囲は、何を読むかを決めるためだけに使います。数値や動作は、左端の列に記載した公式ドキュメントに基づいています。

| 読む資料 | 対応する試験範囲 | 自分の言葉で答える問い |
|---|---|---|
| [How CloudFront delivers content](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/HowCloudFrontWorks.html)、[Origin Shield](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-shield.html) | ANS-C01 Domain 1 Network Design、Task 1.1（エッジネットワークサービス） | どのリクエストが Regional Edge Cache を迂回し、どのリクエストが Origin Shield を迂回しますか？ |
| [Understand the cache key](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/understanding-the-cache-key.html)、[Control origin requests with a policy](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/controlling-origin-requests.html) | ANS-C01 Domains 1 and 2（Network Implementation） | Origin に渡す必要があるものの、キャッシュキーには**含めてはいけない**ものは何ですか？ |
| [Manage how long content stays in the cache](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Expiration.html)、[RFC 9111](https://www.rfc-editor.org/rfc/rfc9111.html)、[RFC 5861](https://www.rfc-editor.org/rfc/rfc5861.html) | ANS-C01 Domain 2、プロトコルの基本原則 | Origin の `s-maxage` とキャッシュポリシーの最大 TTL が食い違うとき、どちらが優先されますか？ |
| [Restrict access with VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)、[Restrict access to an Amazon S3 origin](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html) | ANS-C01 Domain 4 Network Security, Compliance, and Governance | CloudFront 以外から Origin に到達できないようにするものは何ですか？ |
| [View CloudFront metrics](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/viewing-cloudfront-metrics.html)、[Standard log fields](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logs-reference.html) | ANS-C01 Domain 3 Network Management and Operation | POP の Hit と Origin Shield の Hit を見分けるフィールドはどれですか？ |

読んだ後、Viewer、POP、Regional Edge Cache、Origin Shield（使用する場合）、Origin を図に描き、**キャッシュ階層**と**接続区間**を異なる線種で示してください。各区間には、それぞれ独自の TCP または QUIC 接続と独自の TLS セッションがあります。そのため、「エンドツーエンドで HTTPS」という主張は、1つの接続ではなく、すべての区間について成り立つことを意味します。

## 2. CDN を使う理由

CDN が変えるものは3つあります。設計では、どれを得るために導入するのかを明記してください。

| 目標 | 仕組み | 設計で明記する制約 |
|---|---|---|
| **レイテンシ（RTT）の低減** | Viewer の TCP/QUIC および TLS ハンドシェイクは、遠方の Origin ではなく近くの POP で終端します。キャッシュ Hit なら、Origin への往復自体が不要になります | Miss の場合も、POP から Origin までの経路にかかる時間は発生します。Part 2 では、TLS 1.3 のフルハンドシェイクに約1 RTT かかると説明しましたが、その RTT は Viewer から POP までの短い区間のものになります |
| **Origin の負荷軽減** | Hit は Origin に到達しません。Regional Edge Cache、Origin Shield、リクエスト集約によって Miss も減ります | Hit 率を左右するのは、選択したキャッシュキーと TTL（セクション5、6）であり、CDN だけではありません |
| **トラフィックの吸収** | トラフィックを1つの Origin ではなく、大規模な分散エッジに流します | CDN を迂回して Origin に到達できない場合に限り、トラフィック吸収は Origin を保護します（セクション9）。大容量攻撃と L7 攻撃への防御は、次のワークブックのテーマである[エッジセキュリティ](./09-edge-security-waf-ddos.md)で扱います |

CloudFront は各リクエストを、通常はレイテンシが最も低い場所など、そのリクエストを最適に処理できるエッジロケーションにルーティングし、Origin へのトラフィックを AWS ネットワーク経由で運びます。

## 3. リクエストの振り分け: DNS ベースと Anycast

Viewer が**どの POP**と通信するかを決める仕組みが必要です。一般的な方法は2つあります。

| 方法 | POP の選択方法 | フェイルオーバーと粒度 | 使用例 |
|---|---|---|---|
| **DNS ベース** | CDN の権威 DNS が、適切な POP のアドレスを Viewer のリゾルバーに応答します | リゾルバーが再クエリしたときに変更が反映されますが、キャッシュ済みの応答の影響を受けます（Part 3: TTL を今下げても、すでにキャッシュされている応答の有効期間は短くなりません）。権威サーバーから見えるのは Viewer ではなく**リゾルバー**のアドレスです。ただし、リゾルバーがクライアントサブネット情報を渡す場合は除きます（[RFC 7871](https://www.rfc-editor.org/rfc/rfc7871.html)） | CloudFront のデフォルト: 「DNS は、リクエストを最適に処理できる CloudFront POP（エッジロケーション）にルーティングします」 |
| **Anycast** | 複数のサイトが BGP 経由で**同じ**プレフィックスをアナウンスし、通常のルーティングによって各パケットがトポロジー上最も近いアナウンサーに到達します（[RFC 4786](https://www.rfc-editor.org/rfc/rfc4786.html)） | フェイルオーバーは、BGP の経路撤回と収束に従います（ワークブック02）。RFC 4786 は、ルーティングの変更によってセッションの残りが別のノードに送られる可能性があるため、ノードの選択をトランザクションより長く安定させる必要があると警告しています | CloudFront **Anycast static IPs**: 許可リスト登録や、A レコードで apex ドメインを指定するための、専用静的 IPv4（または IPv4 と IPv6）アドレスのオプトインリスト。SNI とともに使用できます |

**実際の運用では:** DNS ベースの振り分けでは、遠方のリゾルバー経由で接続する Viewer が、Viewer から遠い POP に到達することがあります。Anycast でいう「最も近い」とは、BGP ホップ数が最少、または最も優先されることを意味し、レイテンシが最も低いという意味ではありません。どちらの方法も、連続する2つのリクエストが同じ POP、または同じサーバーに到達することを保証しません。これはセクション11の演習で重要になります。

## 4. キャッシュ階層: POP、Regional Edge Cache、Origin Shield、Origin

**GET の処理方法:**

1. DNS が Viewer を POP にルーティングします。そこでオブジェクトがキャッシュされ、有効であれば、POP が返します。
2. POP で Miss が発生すると、POP は**通常**、最も近い **Regional Edge Cache** に問い合わせます。Regional Edge Cache は個々の POP より大きなキャッシュを持つため、POP に残るほどの人気がなくなったオブジェクトも、ここではより長くキャッシュされます。
3. Regional Edge Cache でも Miss が発生すると、CloudFront は（有効になっている場合は Origin Shield 経由で）リクエストを Origin に転送します。応答は Regional Edge Cache 経由で POP に戻り、**両方**がコピーを保存します。CloudFront は最初のバイトが届くとすぐに転送を開始します。

![CDN キャッシュの MISS から HIT へのアニメーション。① Client A が Distribution 名を解決すると、DNS はレイテンシが最も低いエッジ POP を応答し、A は GET /img/logo.png を送信します。② エッジ POP にはそのキャッシュキーのオブジェクトがないため MISS となり、Regional Edge Cache に問い合わせますが、そこでも Miss になります。③ Origin（CloudFront VPC origin 経由で到達する内部 ALB）が、Cache-Control: max-age=3600 とともに 200 を返します。④ 応答が戻る途中で Regional Edge Cache と POP がそれぞれコピーを保存し、Client A は x-cache: Miss from cloudfront を受け取ります。⑤ Client B が同じ POP に同じオブジェクトを要求すると HIT になり、POP は Age: 42 と x-cache: Hit from cloudfront を付けてキャッシュから応答します。Origin にはリクエストが到達しません。](../../.gitbook/assets/en-networking-expert-08-cdn-edge-delivery-anim-0.svg)

**Regional Edge Cache を迂回するリクエスト**（Developer Guide）:

- プロキシする HTTP メソッド `PUT`、`POST`、`PATCH`、`OPTIONS`、`DELETE` は、POP から Origin に直接送られます。
- リクエスト時の判定で動的と見なされたリクエストは、Origin に直接送られます。
- Origin が S3 バケットで、リクエストに最適な Regional Edge Cache がそのバケットと同じ Region にある場合、POP はバケットに直接接続します。

Regional Edge Cache は POP と同じ機能を備えています。Invalidation を行うと、両方からオブジェクトが削除されます。

**Origin Shield** は Regional Edge Cache と Origin の間に置く、任意の追加レイヤーです。CloudFront のすべてのキャッシュレイヤーから Origin へのリクエストは Origin Shield を経由するため、各オブジェクトの取得に必要な Origin リクエストを最小1回にできます。ただし、Origin と同じ Region からのリクエストは迂回します。Origin へのレイテンシが最も低い Region を Origin Shield に選択してください（CloudFront に Regional Edge Cache がある場所でのみ提供されています）。Origin Shield に送られるリクエストごとに、**追加**レイヤーとして課金されます。動的リクエスト（`PUT`、`POST`、`PATCH`、`DELETE`、および TTL が3600秒未満かキャッシュが無効になっている `GET`/`HEAD`）は常に課金対象となります。一方、キャッシュ可能なリクエストは、別の Region の Regional Edge Cache から届いた場合にのみ課金対象になります。AWS は、動的なプロキシコンテンツ、キャッシュ可能性の低いコンテンツ、リクエスト頻度の低いコンテンツには適さないとしています。

**リクエスト集約:** 最初の Miss が Origin からの応答を待っている間に、同じキャッシュキーへのリクエストがさらに到着すると、CloudFront はそれらを一時停止し、最初の応答でまとめて応答します。集約されるのは、キャッシュキーが同じリクエストだけです。ログでは、最初のリクエストは `Miss`、集約されたリクエストは `Hit` として表示されます。

## 5. キャッシュキーの設計と Hit 率

**キャッシュキー**は、キャッシュ内のオブジェクトを一意に識別するものです。リクエストから前回と同じキャッシュキーが生成され、そのオブジェクトがキャッシュ内にあり有効であれば Hit になります。RFC 9111 では、最小のキーはリクエストメソッドと対象 URI であり、`Vary` によってリクエストヘッダーが追加されると定義されています。

**CloudFront のデフォルト:** Distribution のドメイン名と URL パスです。クエリ文字列、ヘッダー、Cookie は、デフォルトではキーに**含まれません**。Developer Guide では、異なるクエリ文字列、`User-Agent`、`Referer`、`session_id` Cookie を持つ `/content/stories/example-story.html` への2つのリクエストが示されていますが、2番目のリクエストも Hit になります。`OPTIONS` への応答は `GET` や `HEAD` とは別にキャッシュされます。

**2つのポリシー、それぞれ異なる役割:**

| ポリシー | 制御するもの | ルール |
|---|---|---|
| **キャッシュポリシー** | キャッシュキーに含めるもの、および最小/デフォルト/最大 TTL | 値によって応答が変わる場合に限り、その値を含める |
| **Origin request policy** | Miss 時に、キーに追加せず Origin に渡すもの | キャッシュキー内の値はすべて自動的に転送されます。キャッシュキーを分割せずに Origin に渡す必要がある値（分析、テレメトリ）には、このポリシーを使います |

Origin request には、URL パス、本文、CloudFront が自動的に追加する `Host`、`User-Agent`、`X-Amz-Cf-Id` などのヘッダーが必ず含まれます。

**キーを分割する要素と代替策:**

| 候補 | 問題 | 代替策 |
|---|---|---|
| `Accept-Language` | `en-US,en`、`en,en-US`、`en-US, en`、`en-US` はすべて英語を意味しますが、別々のオブジェクトが作られます | 言語を URL に含める（`/en-US/...`） |
| `User-Agent` | 数千ものバリエーションがあります | キーから除外する |
| セッション Cookie | ユーザーごとに固有のため、各ユーザーに専用のコピーが作られます | キーから除外するか、応答をキャッシュ不可にする |
| Origin が無視するクエリ文字列 | 重複したオブジェクトが作られます | 除外するか、指定したパラメーターだけを含める |

**Hit 率**は、Viewer リクエストのうち Hit となる割合です。キーに含める値を必要最小限にすること、鮮度を保てる範囲で TTL を長くすること、Viewer が複数の Region に分散している場合は Origin Shield を使うことで Hit 率を上げられます。

## 6. TTL、Cache-Control、Invalidation

**ここで使用する HTTP キャッシュの用語**（RFC 9111）: 保存された応答は、鮮度の有効期間内は**fresh**であり、その期間が過ぎると**stale**になります。共有キャッシュ（CDN）は、`s-maxage`、次に `max-age`、次に `Expires` から `Date` を差し引いた値、の順で最初に該当する値を使って有効期間を計算します。通常、stale な応答を使うには Origin による**検証**が必要です（条件付きリクエストを送り、`304 Not Modified` が返されることがあります）。`Age` ヘッダーは、Origin で応答が生成または検証されてから経過した秒数について、送信側が推定した値です。このヘッダーがある場合、そのリクエストに対して Origin が応答を生成したのではないことを示します。応答は、鮮度の有効期間が現在の Age より長い間 fresh です。そのため残り時間は、有効期間から `Age` を差し引いた値です。`no-cache` は、検証に成功しない限り、保存済みの応答を再利用してはならないという意味です。`no-store` は、保存してはならないという意味です。

**CloudFront が Origin ヘッダーとキャッシュポリシーの TTL を組み合わせる方法:**

| Origin の応答 | 最小 TTL = 0 | 最小 TTL > 0 |
|---|---|---|
| `Cache-Control: max-age` | CloudFront は `max-age` と最大 TTL の小さい方の期間キャッシュします | 上下限に合わせて調整します。最小 TTL を下回る場合は最小 TTL、最大 TTL を上回る場合は最大 TTL が使われます |
| `max-age` **と** `s-maxage` | CloudFront は `s-maxage` を使います（最大 TTL が上限）。ブラウザーは `max-age` を使います | `s-maxage` を最小 TTL と最大 TTL の範囲内に調整します |
| `max-age` なし | デフォルト TTL | 最小 TTL とデフォルト TTL の大きい方 |
| `Expires` | その日時または最大 TTL のうち、先に到来する方まで | 最小 TTL と最大 TTL の範囲内に調整します |
| `no-cache`、`no-store`、および/または `private` | CloudFront とブラウザーはヘッダーに従います | それでも CloudFront は**最小 TTL**の間キャッシュします |

その他のルール:

- `max-age` と `Expires` の両方がある場合、CloudFront は `max-age` だけを使います。
- GET リクエストの Viewer 側の `Cache-Control` や `Pragma` で、CloudFront に Origin への再接続を強制することはできません。CloudFront はこれらを無視します。
- キャッシュポリシーを使わない場合（レガシー設定）、デフォルト TTL は24時間です。
- **注意点:** 最小 TTL が0を超える場合、Origin が `no-cache` を送っても、最小 TTL の間はキャッシュされます。その後 Origin に到達できなくなり、最小 **または** 最大 TTL が0を超えている場合、CloudFront は以前取得したオブジェクトを配信します。そのため、最小 TTL だけを下げてもこの動作は止まりません。代わりに Origin の応答に `Cache-Control: stale-if-error=0` を追加すると、CloudFront はエラーを返します。

**意図的に stale を配信する:** CloudFront は [RFC 5861](https://www.rfc-editor.org/rfc/rfc5861.html) の拡張機能をサポートしています。

- `max-age=3600, stale-while-revalidate=600`: 1時間経過した後、CloudFront はバックグラウンドで新しいコピーを取得する間、最大10分間 stale なコピーを配信します。
- `max-age=3600, stale-if-error=86400`: 1時間経過した後、Origin に到達できないか 5xx エラーが返された場合、CloudFront は最大24時間、stale なコピーの配信を続けます。
- いずれの場合も、stale なコンテンツが配信されるのは、ディレクティブと**最大 TTL**のうち小さい方までです。

**Invalidation とバージョン付きファイル名の比較:**

| | Invalidation | バージョン付きファイル名（`app.3f9c.js`） |
|---|---|---|
| 効果 | POP と Regional Edge Cache からオブジェクトを削除します。次のリクエストは Origin に送られます | 新しい URL は新しいキャッシュキーになります。古いものと新しいものは共存します |
| ブラウザーおよび企業プロキシのキャッシュ | 影響を受けません。ユーザーは、そこで有効期限が切れるまで古いコピーを使い続けることがあります | ページが新しい名前を参照するため、すべてのキャッシュが新しいものを取得します |
| 費用 | 1アカウントあたり、月間最初の1,000件の Invalidation パスは無料。その後はパスごとに課金されます。`*` ワイルドカードのパスは、削除対象のファイル数にかかわらず1パスとして数えられます | Invalidation の料金はありません。ただし、新しいバージョンをエッジに転送する費用はかかります |
| レートクォータ | 毎秒150パスまたはタグ、ワイルドカード Invalidation は毎秒1件（Developer Guide のクォータページ） | なし |
| ロールバック | 再度 Invalidation を行う | ページの参照先を古い名前に戻す |

AWS は、頻繁に更新するファイルにはバージョン付きファイル名を推奨しています。CloudFront FAQ と Knowledge Center の記事には、旧来の「同時に処理中」の上限（Distribution あたり個別ファイル3,000件、ワイルドカードパス15件）が今も記載されていますが、現行情報の参照先は Developer Guide のクォータページです。設計時にそのページを確認してください。

## 7. エッジと Origin の TLS

Viewer 側と Origin 側は、別々の TLS セッションです（Part 2: TLS の終端によって次のホップが暗号化されるわけではありません）。

**Viewer から CloudFront:**

- Viewer protocol policy では、HTTP と HTTPS の両方を許可する、HTTP を HTTPS にリダイレクトする、HTTPS のみを必須にする、のいずれかを選べます。
- CloudFront Distribution 用の ACM 証明書は、**米国東部**（バージニア北部）でリクエストまたはインポートする必要があります。CloudFront は、その証明書を各ロケーションに配布します。
- HTTP/2 には TLS 1.2 以降と SNI をサポートする Viewer が必要です。HTTP/3 には TLS 1.3 と SNI が必要です。

**CloudFront から Origin:**

- Origin protocol policy は、HTTP only、HTTPS only、または match viewer です。match viewer を選択するのは、Viewer policy が redirect-to-HTTPS または HTTPS only の場合に限ります。
- Origin の証明書は、Distribution に設定した Origin のドメイン名、または転送する場合は `Host` ヘッダーと一致する必要があります。CloudFront はその名前を SNI としても送信します。証明書が名前と一致しない、信頼できる CA によるものでない、チェーンが壊れている、または有効期限が切れている場合、CloudFront は接続を切断し、Viewer に `502` を返します。
- ALB Origin の場合、ALB の証明書は**ALB の Region**に置かれ、Viewer 用証明書の us-east-1 とは別になります。
- **VPC origin** では、CloudFront はパブリック DNS の名前解決ではなく ARN を使って内部 ALB に到達します。設定するホスト名は SNI と証明書の照合にのみ使われるため、内部 ALB を指すパブリック DNS レコードは不要です（AWS Networking blog、2026年）。

**実際の運用では:** 接続区間ごとに、プロトコル、証明書とその Region、最小 TLS バージョン、証明書の更新担当者を記録してください。設計レビューで「HTTPS」と言うなら、両方の行を記入します。

### 2026年12月の更新: WebSocket と gRPC の Origin mTLS、および Viewer TLS の詳細

**Origin mutual TLS。** [Origin mTLS](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-mtls-authentication.html) では、Origin との TLS ハンドシェイクで CloudFront が ACM にインポートしたクライアント証明書を提示し、Origin が自身の信頼ストアを使って検証します。CloudFront が証明書を提示するだけです。有効性、有効期限、失効（CRL または OCSP）の確認は Origin の役割です。[2026年11月18日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-cloudfront-origin-mtls-websockets-grpc/)によると、Origin mTLS は **WebSocket と gRPC** のトラフィックも対象とするようになりました。そのため、HTTP、WebSocket、gRPC のすべてで、共有シークレットヘッダーや IP 許可リストを証明書ベースの1つの確認に置き換えられます。追加料金はなく、従量課金制と Business、Premium の定額プランで利用できます。

この章のリファレンス設計での適用範囲については、AWS が[Origin mTLS は VPC origins では使用できない](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-enable-mtls-distributions.html)としています（埋め込み POP、および Lambda@Edge の Origin request と Origin response トリガーでも使用できません）。リファレンス経路は CloudFront から VPC origin 経由で内部 ALB に接続するため、制御を担うのは引き続き VPC origin です。内部 ALB に到達できるのは CloudFront だけです。Origin mTLS は、オンプレミスや AWS 以外のサーバーなど、CloudFront が独自の経路で到達するカスタム Origin にのみ使用してください（[2026年11月18日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-cloudfront-origin-mtls-websockets-grpc/)では、独自のエンドポイント経由で到達する ALB および API Gateway Origin も挙げられています。このコースではインターネット向け ALB を使わないため、その選択肢は適用されません）。VPC origins のページでは引き続き、**VPC origins では gRPC はサポートされない**とされています（セクション9）。そのため、Origin mTLS を使った gRPC も、同様にカスタム Origin が対象です。

**Viewer TLS details ヘッダー。** [2026年10月30日の発表](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-viewer-isp-post-quantum-visbility/)によると、Origin request policy を使って `CloudFront-Viewer-TLS-Details` を転送できます。このヘッダーは各 Viewer 接続の鍵交換、署名方式、署名公開鍵の種類を記述するため、Origin はポスト量子鍵交換が実際にどれだけの Viewer でネゴシエートされたかを測定できます。これは**Viewer 側の区間**に関する情報だけです。上の表にある Origin 側の区間は独立した TLS セッションであり、独自にネゴシエーションを行います。

## 8. 動的コンテンツの高速化、HTTP/2、HTTP/3

すべてがキャッシュ可能とは限りませんが、キャッシュできないトラフィックにも CDN は役立ちます。

- **Viewer とのハンドシェイクの短縮:** TCP/QUIC と TLS のハンドシェイクは、近くの POP を相手に実行されます。
- **Origin 接続の維持:** 応答後も CloudFront は数秒間 Origin 接続を開いたままにします（カスタム Origin と VPC origin では、Keep-Alive timeout を設定できます）。そのため、次のリクエストでは新しい TCP および TLS ハンドシェイクを省けます。
- **AWS ネットワーク:** エッジと AWS Region 内の Origin の間のトラフィックは、AWS ネットワーク内にとどまります。
- **動的リクエストは Regional Edge Cache を迂回します**（セクション4）。そのため、キャッシュを余分に検索することで遅くなることはありません。

**接続区間ごとのプロトコルバージョン:**

| 接続区間 | バージョン | 備考 |
|---|---|---|
| Viewer ↔ CloudFront | HTTP/1.0 と 1.1 はデフォルトで有効。HTTP/2 と HTTP/3 は有効化できます | HTTP/3 は UDP 上の QUIC で動作し、CloudFront は接続移行をサポートするため、Viewer は接続を失わずにネットワークを切り替えられます |
| CloudFront → カスタムまたは VPC origin | デフォルトは HTTP/1.1。**Origin HTTP version** を HTTP/2 に設定すると HTTP/2（2026年11月以降） | HTTP/1.1 では、Viewer 側の HTTP/2 多重化は Origin に引き継がれないため、Origin の接続容量を計画してください。HTTP/2 では Origin が処理する接続数と TLS ハンドシェイク数が少なくなります |

HTTP/2 と HTTP/3 は HTTP のセマンティクスを維持しつつフレーミングを変更するため（Part 3）、キャッシュキーと TTL はどのバージョンでも同じように動作します。

**Origin への HTTP/2**（[2026年11月23日の発表](https://aws.amazon.com/about-aws/whats-new/2026/01/amazon-cloudfront-http2-origins/)および[Origin HTTP version](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesOrigin.html#DownloadDistValuesOriginHttpVersion)による）: これにより、以前の「Origin 側の区間は HTTP/1.1 のみ」という制約が置き換えられました。設定値は `CustomOriginConfig` と `VpcOriginConfig` の `OriginHttpVersion`（`http1.1` または `http2`）です。複数の Distribution が同じ VPC origin を共有している場合でも、Distribution ごとに選択します。HTTP/1.1 が引き続きデフォルトであり、このフィールドを省略して更新すると HTTP/1.1 に戻ります。CloudFront は Origin SSL プロトコルの最小バージョンが TLSv1.2 以降の場合に限り、HTTPS 経由で HTTP/2 を提供します。プロトコルが HTTP only の場合、match viewer が HTTP の Viewer リクエストを受けた場合、最小 Origin プロトコルが TLSv1.2 より古い場合、および Lambda@Edge の Origin request または Origin response 関数が設定されたキャッシュビヘイビアーでは、HTTP/1.1 を使うことがあります。HTTP/2 を受け付けない Origin に対しては、自動的に HTTP/1.1 が使われます。HTTP/2 上の WebSocket には、拡張 CONNECT のサポートが必要です。追加料金はありません。

## 9. CloudFront の対応付けとエッジから Origin までの経路

| 概念 | CloudFront の機能 | 設計上の注意 |
|---|---|---|
| キャッシュキーと TTL | キャッシュポリシー | キーの値は最小限にし、TTL はビヘイビアーごとに設定 |
| キャッシュを分割せずに転送 | Origin request policy | キャッシュで変化させずに Origin が必要とする値 |
| パスごとのビヘイビアー | キャッシュビヘイビアー（パスパターン） | 例: `/assets/*` はバージョン付きファイル名で長い TTL、`/api/*` はキャッシュ無効 |
| プライベート S3 Origin | Origin access control（OAC） | レガシーの OAI より推奨 |
| プライベート ALB、NLB、EC2 Origin | VPC origin | 以下に示す、この教材のリファレンス設計 |
| Lambda Web Function Origin（2026年10月以降） | Origin type `lambda` の OAC | `IamAuth`、OAC、`aws:SourceArn` でスコープを限定したポリシーを使う場合に限り、ここで許可。詳細はこのセクション末尾の更新を参照 |

**S3 用の OAC:** CloudFront は Origin リクエストに署名し、バケットポリシーはその Distribution のみを許可します。AWS は、2022年12月以降に提供開始されたオプトイン Region を含むすべての Region の S3 バケット、SSE-KMS、動的リクエスト（`PUT`、`DELETE`）をサポートすることから、OAI より OAC を推奨しています。OAC を使う場合、S3 Object Ownership は **Bucket owner enforced**（新しいバケットのデフォルト）である必要があります。S3 の**ウェブサイトエンドポイント**はカスタム Origin であり、OAC は使用できません。

<a id="edge-origin-path"></a>

### エッジから Origin までの経路: VPC origin から内部 ALB へ

**リファレンス設計:** CloudFront → **VPC origin** → プライベートサブネット内の**内部** ALB → ターゲットグループ。Origin にパブリックアドレスはなく、受信できるのは CloudFront からのトラフィックのみです。CloudFront の背後にインターネット向けロードバランサーを配置せず、Origin にパブリック CIDR を許可するインバウンドルールを決して追加しないでください。

![エッジから Origin までの経路を示すアニメーション。① Viewer はキャッシュ可能な GET /menu.json を HTTPS で送信します。TLS はエッジ POP で終端し、リクエストは POP と Regional Edge Cache の両方で Miss になります。② CloudFront は VPC origin 経由で Origin に接続します。プライベートサブネット内のサービス管理 ENI（例: 10.0.11.25）が内部 ALB（10.0.12.40）への接続を開始します。③ ALB のセキュリティグループは、CloudFront-VPCOrigins-Service-SG（または CloudFront の Origin-facing マネージドプレフィックスリスト）からのトラフィックのみを許可します。④ ALB リスナーはターゲットグループに転送し、そのターゲットは ALB のセキュリティグループからのトラフィックのみを受け入れます。⑤ インターネット上のクライアントが ALB に直接到達しようとしても失敗します。内部 ALB にはプライベートアドレスしかないため、インターネット上の何もそこにルーティングできず、その試行は VPC に到達しません。VPC にはインターネットゲートウェイがアタッチされていますが、この経路のルーティングには使われません。](../../.gitbook/assets/en-networking-expert-08-cdn-edge-delivery-anim-1.svg)

**VPC origin の要件**（Developer Guide）:

- **Origin の種類:** プライベートサブネット内で完全にデプロイされ、Active 状態にある ALB、NLB、または EC2 インスタンス。Gateway Load Balancer は Origin にできず、NLB にはセキュリティグループをアタッチする必要があります。TLS リスナーを持つ NLB は当初 Origin にできませんでしたが、[2026年12月10日の発表](https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-cloudfront-vpc-origins-nlb-tls/)によりサポートされています。NLB はプライベートサブネット内にとどまったまま TLS を終端します。
- **VPC:** VPC には**インターネットゲートウェイをアタッチする必要があります**。これは VPC がインターネットからトラフィックを受信できることを示しますが、Origin へのルーティングには**使われません**。ルートテーブルの変更も不要です。
- **サブネット:** CloudFront はプライベートサブネットにサービス管理 ENI を作成します。少なくとも1つの空き IPv4 アドレス（デュアルスタックの場合は IPv6 アドレスも1つ）が必要です。
- **セキュリティグループ:** Origin にはセキュリティグループが必要です。受信ルールでは、事前に追加できる **CloudFront マネージドプレフィックスリスト**（`com.amazonaws.global.cloudfront.origin-facing`、デュアルスタックでは IPv6 リストも含む）か、VPC origin 作成後に使用可能になるサービス管理の **`CloudFront-VPCOrigins-Service-SG`** のいずれかからのトラフィックを許可します。後者は自分の Distribution のみを許可するため、より制限的です。このグループを編集したり、同じ名前のプレフィックスで独自のグループを作成したりしないでください。
- **サポート対象外:** gRPC、Lambda@Edge の Origin request トリガーと Origin response トリガー。CloudFront から Origin へのトラフィックでは、インバウンド NACL ルールは評価されません。一方、**アウトバウンド** NACL ルールは戻り経路で評価されるため、CloudFront Origin-facing 範囲に向けたエフェメラル TCP ポート 1024–65535 を許可する必要があります。
- **クォータ:** アカウントあたり VPC origins は25個（引き上げ可能）、VPC origin あたり Distribution は50個。

**内部 ALB に CloudFront を迂回して到達できない理由:** 内部ロードバランサーのノードはプライベート IP アドレスしか持ちません。その DNS 名はパブリックに解決できますが、解決されるのはプライベートアドレスなので、VPC にアクセスできるクライアントしか到達できません。これはフィルターではなくルーティング上の特性であり、後でセキュリティグループルールを緩めても変わりません。ALB が Kubernetes Ingress によって作成される場合、[AWS Load Balancer Controller](../03-aws-lb-controller.md) は `alb.ingress.kubernetes.io/scheme: internal` を設定します。

**プレフィックスリストとサービスセキュリティグループ:** マネージドプレフィックスリストには CloudFront のすべての Origin-facing サーバーが含まれるため、**どの Distribution でも**許可されます。一方、VPC origin のサービスグループが許可するのは自分の Distribution だけです。インバウンドルールとして設定する場合、このプレフィックスリストはセキュリティグループルールのクォータに対して、ルール重み55として数えられます。[WAF, Edge and API Security](../../security/14-waf-edge-api-security.md) では、WAF の配置と、この設計をより弱いパブリック ALB Origin（プレフィックスリストとシークレットヘッダーを併用）と比較しています。教材のリファレンス設計では後者を使用しません。次のワークブックの[エッジセキュリティ](./09-edge-security-waf-ddos.md)では、この経路を攻撃者側の視点から扱います。

### 2026年12月の更新: Lambda Web Function Origin と CloudFront Functions のネットワーク呼び出し

**Lambda Web Functions を Origin として使う。** [2026年10月12日の発表](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-lambda-web-functions-origin/)によると、Lambda Web Function を CloudFront Origin として使えます（CloudFront China Region を除く全世界で利用可能、追加料金なし）。Lambda Web Function には AWS 管理の HTTPS エンドポイントがあり、この章で扱う Origin の種類のうち、VPC origin の背後に置かれないのはこれだけです。このコースでは、[OAC ガイド](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-lambda-web.html)で必須とされる次の形式に限って許可します。

- **エンドポイント認証タイプは `IamAuth`。** CloudFront は各リクエストに署名します（`.lambda-web.<Region>.on.aws` で終わるリージョナルエンドポイントには SigV4、`.lambda-web.global.on.aws` で終わるグローバルエンドポイントには SigV4a）。エンドポイントは署名を検証します。IAM 認証のないエンドポイントは、このコースで許可される Origin ではありません。
- **OAC** の Origin type は `lambda`、Signing behavior は `always-amz-auth`（「常に署名し、Viewer の認可情報を保持」。この Origin type でサポートされる唯一の動作）にします。
- **リソースベースのポリシー**では、`cloudfront.amazonaws.com` に対し、エンドポイント ARN を対象としてアクション `lambda:InvokeWebFunctionEndpoint` を許可し、`aws:SourceArn` に**自分の Distribution の ARN**を指定する `StringEquals` 条件を設定します。
- **アプリケーションレベルの認証**は引き続き適用します。OAC は Viewer の元の認証情報を変更せずに渡すため、Function が `Authorization` ヘッダーを使う場合、キャッシュポリシーにそのヘッダーを含める必要があります。

同じガイドに記載されているその他の制約: Viewer の `Host` ヘッダーを除外する Origin request policy を使ってください（たとえば `AllViewerExceptHostHeader`。そうしないとエンドポイントは 404 を返します）。このキャッシュビヘイビアーでは Lambda@Edge の Origin request および Origin response トリガーは拒否されます。また、OAC はオプトイン Region を含むグローバルエンドポイントをサポートしません（CloudFront はそれらに署名できず、Origin は 403 を返します）。

**CloudFront Functions のネットワーク呼び出し。** [2026年11月18日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/cloudfront-functions-network-calls/)によると、Viewer request および Viewer response 関数（JavaScript runtime 2.0）は `cf.fetch()` を呼び出して応答を読み取るか、`cf.beacon()` を使ってバックグラウンドイベントを送信できます。[ネットワーク呼び出しヘルパーのページ](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/helper-functions-network-calls.html)に基づく要件は次のとおりです。

- 呼び出し先は、同じ Distribution にすでに設定されている Origin でなければならず、Origin ID で指定します。ホスト名を含む URL は受け付けられません。そのため、この呼び出しは設定済みの Origin が備える機能を再利用します。OAC の署名、VPC origin の経路（公開エンドポイントなしで Function がプライベートサブネット内のサービスに到達可能）、カスタム Origin ヘッダー、またはカスタム Origin 上の Origin mTLS がこれに含まれます。
- **1回の呼び出しにつきネットワーク呼び出しは1回**（`fetch()` と `beacon()` の合計）。Origin の応答タイムアウトにかかわらず、呼び出しは**1秒後**にタイムアウトします。
- 無料の定額プランを使う Distribution、**Continuous deployment** を使う Distribution、マルチテナント Distribution と Distribution tenant、Connection Functions ではサポートされません。呼び出しはグローバルスコープではなく、ハンドラー内で実行する必要があります。
- `TestFunction` やコンソールの Test タブでは使えません。そこで呼び出すと `TypeError` が発生するため、Function の残りの部分もテスト可能にしておきたい場合は `try`/`catch` で囲んでください。
- **AWS WAF はネットワーク呼び出しを検査しません**（Web ACL が評価するのは Viewer リクエストであり、Function が送るリクエストではありません）。また、**CloudFront は呼び出しの応答をキャッシュしません**。呼び出しに到達するたびにリクエストが送信されます。
- 料金: Function の呼び出し料金に加えて100万回あたり $0.10。Pro 定額プラン以上では料金に含まれます。

設計上の影響: ネットワーク呼び出しに依存するエッジでの認可チェックでは、タイムアウトやエラー時の動作を決める必要があります（ガイドの例ではフェイルクローズにしています）。1秒の時間枠は、その Function が実行されるすべての Viewer リクエストに関わるため、キャッシュビヘイビアーと並べてその判断を記録してください。Continuous deployment を使う Distribution はネットワーク呼び出しをサポートしないため、`cf.fetch()` を呼び出す Function はステージング Distribution 経由でデプロイできません。また、セクション10の `primary-distribution-id` ログフィールドも該当しません。代わりに、別の非本番 Distribution でテストしてください。

## 10. 可観測性: 各シグナルで確認できること

| シグナル | 場所 | 分かること |
|---|---|---|
| `x-cache` 応答ヘッダー | Viewer の応答 | `Hit from cloudfront`、`RefreshHit from cloudfront`（期限切れのコピーが Origin で再検証された）、または `Miss from cloudfront` |
| `Age` | Viewer の応答 | Origin でコピーが生成または検証されてからの秒数。Hit では `Date` と `Age` を合わせると、おおよその現在時刻になります |
| `x-amz-cf-pop` | Viewer の応答 | 応答した POP。2回目の Miss から何かを結論づける前に、リクエスト間で比較します |
| `Via` | Viewer の応答 | メッセージを処理した中継者（[RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html)）。同じ POP への2回のリクエストでも、サーバー識別子が異なることがあります |
| `x-edge-result-type` | 標準ログ | `Hit`、`RefreshHit`、`Miss`、`LimitExceeded`、`CapacityExceeded`、`Error`、`Redirect`。WebSocket と gRPC は常に `Miss` になります |
| `x-edge-detailed-result-type` | 標準ログ | 一覧に記載された場合を除き、`x-edge-result-type` と同じ値。Origin Shield が応答した場合は `OriginShieldHit`（Origin Shield として動作する Regional Edge Cache にルーティングされたリクエストは `Hit` と記録されます） |
| `time-to-first-byte` | 標準ログ | リクエストを受信してから最初のバイトを書き込むまでの秒数。サーバー側で測定されます |
| キャッシュ Hit 率、Origin レイテンシ | CloudWatch の追加メトリクス（有料、Distribution あたり最大8つ、us-east-1 で公開） | Hit 率に含まれるのはキャッシュ可能なリクエストのみです（`POST`、`PUT`、エラーは除外）。Origin レイテンシは、Origin から配信されたリクエストの最初のバイトまでのレイテンシです |

**2回目のリクエストでも Miss になる理由**（AWS Knowledge Center）: 各エッジロケーションがキャッシュするのは、そこで受信したものだけです。そのため、別の POP に到達したリクエストは Miss になります。リクエスト頻度が低いオブジェクトは、有効期限前に削除されることがあります。キャッシュキー内のヘッダー、Cookie、クエリ文字列がリクエストを分割することもあります。また、Origin の `Cache-Control` や `Expires` によって有効期間が短くなる場合もあります。

### 2026年12月の更新: 標準ログの新しいフィールドと Viewer ヘッダー

[2026年11月18日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/cloudfront-standard-logging-cmcd-fields/)によると、標準ログ（S3、CloudWatch Logs、Data Firehose へ配信）に、これまでリアルタイムログでのみ使用できたフィールドが追加されました。[標準ログのページ](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logging.html)には、次のフィールドが記載されています。

| フィールド | 上の表に追加される情報 |
|---|---|
| `s-ip` | リクエストを処理した CloudFront サーバーの IP アドレス。同じ POP への2つのリクエストの動作が異なる場合、`x-amz-cf-pop` より詳細な情報が得られます |
| `primary-distribution-id`、`primary-distribution-dns-name` | Continuous deployment 使用時に、どの Distribution がプライマリか。これによりステージングトラフィックと本番トラフィックを分けられます |
| `x-edge-mqcs` | MQAR 対応 Origin group 上の MediaPackage v2 から CMSD ヘッダー付きで取得したセグメントの Media Quality Confidence Score（0～100） |
| `cmcd-*`（例: `cmcd-session-id`、`cmcd-buffer-length`、`cmcd-encoded-bitrate`） | 動画プレーヤーが送信する Common Media Client Data（CTA-5004）。Viewer の再バッファリング状況を CloudFront の配信データと照合できます |

標準ログの料金が適用されます。[2026年10月30日の発表](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-viewer-isp-post-quantum-visbility/)によると、Origin request policy を通じて、次の2つの任意ヘッダーも Origin に転送できます。`CloudFront-Viewer-ISP`（Viewer のインターネットサービスプロバイダー。ネットワーク別にトラフィックやパフォーマンスを分析するため）と `CloudFront-Viewer-TLS-Details`（セクション7）。Origin request policy でヘッダーを転送しても、キャッシュキーには追加されないため、Hit 率は低下しません。

## 11. 演習: 応答ヘッダーから Miss と Hit を読み取る

これは読み取り専用の観察です。結果には「**サードパーティ Distribution の観察**」と明記してください。対象のキャッシュポリシーは見えないため、すべての結論はヘッダーからの推測です。

**対象を選ぶ:** 応答に `x-cache: ... from cloudfront` と `x-amz-cf-pop` が付いている、公開静的アセット（画像、CSS、JavaScript ファイル）を選びます。特定のサイトが特定の動作をすると決めつけず、まずヘッダーを確認してください。承認済みの自分の Distribution がある場合は、それを使ってください。既知のポリシーと比較できます。

```bash
URL='https://<cloudfront-served-host>/<path-to-static-asset>'
curl -sI "$URL" | grep -iE '^(HTTP|date|age|cache-control|x-cache|via|x-amz-cf-pop)'
sleep 5
curl -sI "$URL" | grep -iE '^(HTTP|date|age|cache-control|x-cache|via|x-amz-cf-pop)'
```

`curl -I` は `HEAD` を送信します。Developer Guide によると、`GET` と `HEAD` とは別にキャッシュされるのは `OPTIONS` への応答だけです。そのため、ここでのヘッダーは `GET` でも使われる同じキャッシュオブジェクトのものです。本文を破棄しつつ実際の `GET` を繰り返す場合は、`curl -s -o /dev/null -D - "$URL"` を使ってください。

**出力例**（形式のみを示すもので、特定のサイトから取得したものではありません。値は異なります）:

```text
HTTP/2 200
date: Thu, 19 Nov 2026 09:00:00 GMT
cache-control: max-age=86400
x-cache: Miss from cloudfront
via: 1.1 <edge-server-id-1>.cloudfront.net (CloudFront)
x-amz-cf-pop: <POP-code>

HTTP/2 200
date: Thu, 19 Nov 2026 09:00:00 GMT
cache-control: max-age=86400
x-cache: Hit from cloudfront
via: 1.1 <edge-server-id-2>.cloudfront.net (CloudFront)
x-amz-cf-pop: <POP-code>
age: 5
```

**解釈のルール:**

| 結果 | 結論 | 次に確認すること |
|---|---|---|
| Miss の後に Hit、`x-amz-cf-pop` は同じ | 最初のリクエストがこの POP のキャッシュを埋めた（またはその POP が参照した Regional Cache を埋めた）ため、2回目は Origin を使わずに応答されました | `age` はリクエスト間の時間にほぼ一致し、`date` は変わりません |
| **最初の**リクエストが Hit | 別の Viewer がすでにキャッシュを埋めています | `date` + `age` ≈ 現在時刻。`age` が `max-age` に近い場合、まもなく期限切れになります |
| Miss の後に Miss | 異なる POP、削除、差異のある値を含むキャッシュキー、またはキャッシュ不可の応答が原因です | `x-amz-cf-pop` を比較し、`cache-control` の `no-store`、`private`、`max-age=0` を確認します |
| `RefreshHit` | コピーの期限が切れ、Origin で再検証されました | `age` がほぼ0から再開することを確認します |
| `via` のサーバー識別子が変わったが POP は同じ | 同じ POP 内の別サーバーが応答しました。キャッシュオブジェクトは見つかっています | 対処は不要です |

**課題:**

1. 2回リクエストを実行し、それぞれの `x-amz-cf-pop`、`x-cache`、`age`、`date`、`cache-control` を記録します。
2. `date` + `age` を計算して時計と比較し、差を説明します。
3. `cache-control` に基づいて、共有キャッシュがコピーを fresh と見なせる期間と、CDN が使う値（`s-maxage` または `max-age`）を述べます。セクション6の表を参照し、Distribution の最小 TTL と最大 TTL がどう影響するかも述べてください。
4. 最初のリクエストがすでに Hit だった場合、その理由を説明します。キャッシュバスティングのクエリ文字列を追加しても、確実に Miss になるわけではありません。キャッシュポリシーでクエリ文字列がキーに含まれていない場合（CloudFront のデフォルト）、`?x=1` でも同じオブジェクトに Hit します。試す場合は、他人のサイトには最大1回だけそのようなリクエストを送り、キャッシュキーに基づいて結果を説明してください。
5. **設計課題（机上確認）:** `/assets/*`（バージョン付きファイル名）、`/index.html`、`/api/*` を持つサイトを対象に、キャッシュビヘイビアーの表を作成します。キャッシュキーの内容、TTL、Origin request policy、Invalidation の計画、Origin Shield をリクエストごとの費用に見合う形で使うかどうかを記載します。次にセクション9に沿って Origin の経路を図示し、セキュリティグループルールを列挙してください。

**レビュー基準:**

- すべての結論が、ヘッダーとセクション4～6または10のルールを根拠として挙げている。
- POP コードを比較する前に、2回目の Miss を「キャッシュが壊れている」と報告していない。
- 設計課題にインターネット向けロードバランサーが含まれていない。インバウンドルールにパブリック CIDR がなく、`/api/*` はキャッシュされないか、応答を変えるすべての値を含むキャッシュキーを使っている。

## 12. 障害と復旧の観察

それぞれの判定を確定するために**どの証拠があればよいか**を、この表で判断してください。後で承認済みの既存環境で状況を再現する場合は、その証拠を収集してください。

| 障害 | 想定される動作 | 証拠 | その証拠だけでは分からないこと |
|---|---|---|---|
| Origin 停止中、オブジェクトはまだ fresh | Hit は続き、Miss は失敗します | `age` が増加する `x-cache: Hit`、ログ上の Miss に対する `Error` | すべてのオブジェクトがキャッシュされているか |
| Origin 停止中、オブジェクトは stale、`stale-if-error` を設定 | ディレクティブと最大 TTL のうち短い方の期間、stale なコピーを配信します | `max-age` を超えた `age`、ログ上の Origin エラー | 停止がどれだけ続いたか |
| Origin 停止中、最小または最大 TTL が0より大きく、`stale-if-error=0` を指定せず `no-cache` を設定 | 以前取得したコピーが配信される可能性があります（セクション6の注意点） | エラーを予想した応答 | この動作がそのコンテンツで許容できるか |
| キャッシュキーが拡大（ヘッダーまたは Cookie を追加） | Hit 率が下がり、Origin レイテンシと負荷が上がります | CloudWatch のキャッシュ Hit 率、Origin リクエスト数 | どの値がキーを分割したか（ポリシーを比較） |
| Origin の証明書不一致または期限切れ | Miss で Viewer に `502` が返ります | Viewer の `502`、Origin TLS エラー | Hit に影響したか（Hit には影響しません） |
| セキュリティグループの変更で CloudFront の送信元を削除 | Miss は接続に失敗し、Hit は続きます | Miss での `504`（CloudFront のトラフィックをブロックする Origin のファイアウォールまたはセキュリティルールは 504 を返します）、SG ルールの変更履歴 | 内部 ALB にインターネットから到達できるようになったか（パブリックアドレスがないため、到達できません） |
| Invalidation で不正なデプロイを修正 | エッジは再取得しますが、ブラウザーとプロキシには古いコピーが残る場合があります | Invalidation の状態、`x-cache: Miss` の後に `Hit` | ユーザーのブラウザーが更新されたか（更新できるのはバージョン付きファイル名の場合のみ） |

**復旧は負荷イベントです。** Invalidation または Origin 障害の後は、多くの POP で同時に Miss が発生します。Regional Edge Cache、Origin Shield、リクエスト集約によって Origin リクエスト数を抑えられますが、キャッシュの再充填に対応する Origin の容量を計画してください。エラーが観測されなかったとしても、サンプリングで見つからなかっただけかもしれません。

## 13. 成果物と完了基準

| 成果物 | 完了条件 |
|---|---|
| 経路図 | Viewer、POP、Regional Edge Cache、Origin Shield（使用する場合）、Origin を描き、キャッシュ階層と接続区間を区別し、Regional Edge Cache を迂回するリクエストを示している |
| ヘッダーの観察結果 | 2回分のリクエストについて POP、`x-cache`、`age`、`date`、`cache-control` が記録され、各結論がルールに結び付けられている |
| キャッシュビヘイビアーの表 | パスごとのキャッシュキー、TTL、Origin request policy、Invalidation またはバージョン管理の計画が記載され、Origin Shield を使うかどうかの根拠も示されている |
| Origin の経路とルール | VPC origin から内部 ALB への経路、セキュリティグループルールの送信元（サービスグループまたはプレフィックスリスト）、接続区間ごとの TLS の表が示されている |
| 障害の表 | 各行に想定される動作、証拠、その証拠の限界が記載されている |

リクエストがどのように POP に振り分けられ、どの階層がなぜ応答するのか、キャッシュキーと TTL のルールが Hit 率をどう決めるのか、Invalidation とバージョン付きファイル名の違い、そして Origin に CloudFront 経由でしか到達できない理由を、出典とともに説明できれば完了です。同じ経路の攻撃側の視点については、次のワークブックの[エッジセキュリティ](./09-edge-security-waf-ddos.md)に進み、[WAF, Edge and API Security](../../security/14-waf-edge-api-security.md)で WAF の配置を確認し、[クイズ](../../quizzes/networking/expert/08-cdn-edge-delivery-quiz.md)に取り組んでください。

## 参考資料

Amazon CloudFront Developer Guide

- [What is Amazon CloudFront?](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Introduction.html)（レイテンシが最も低い経路選択、AWS ネットワーク）
- [How CloudFront delivers content](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/HowCloudFrontWorks.html)（POP への DNS ルーティング、Regional Edge Cache、迂回するリクエスト）
- [Use Amazon CloudFront Origin Shield](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-shield.html)（迂回、Region、課金条件、`OriginShieldHit`）
- [Understand the cache key](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/understanding-the-cache-key.html)、[Control origin requests with a policy](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/controlling-origin-requests.html)
- [Manage how long content stays in the cache (expiration)](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Expiration.html)（TTL の表、`stale-while-revalidate`、`stale-if-error`、最小 TTL の警告）
- [Invalidate files to remove content](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Invalidation.html)、[Pay for file invalidation](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/PayingForInvalidation.html)
- [Quotas](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cloudfront-limits.html)（Invalidation のレート、VPC origins、Origin access control）
- [Request and response behavior for custom origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/RequestAndResponseBehaviorCustomOrigin.html)（接続維持、リクエスト集約、`Via`、Origin プロトコル。このページの HTTP/1.1 のみという記述は、2026年11月の Origin HTTP version 設定より前のもの）
- [Distribution settings reference](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesGeneral.html)（サポートする HTTP バージョン、HTTP/2 と HTTP/3 の要件）
- [Require HTTPS between CloudFront and your custom origin](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-https-cloudfront-to-custom-origin.html)（Origin protocol policy、Origin 証明書の名前）
- [Restrict access to an Amazon S3 origin](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html)（OAC）
- [Restrict access with VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)（要件、セキュリティグループ、制約）
- [Origin settings: Origin HTTP version](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesOrigin.html#DownloadDistValuesOriginHttpVersion)（`OriginHttpVersion`、HTTP/1.1 にフォールバックする状況）
- [Origin mutual TLS with CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-mtls-authentication.html)、[Enable origin mutual TLS](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-enable-mtls-distributions.html)（VPC origins では使用不可）
- [Restrict access to an AWS Lambda Web Function origin](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-lambda-web.html)（`IamAuth`、OAC、`aws:SourceArn` ポリシー）
- [Helper methods for network calls](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/helper-functions-network-calls.html)（`cf.fetch()`、`cf.beacon()`、1回の呼び出しにつき1回、1秒のタイムアウト）
- [Standard logging](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logging.html)（`s-ip`、Continuous deployment のフィールド、`x-edge-mqcs`、CMCD フィールド）、[Add CloudFront request headers](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/adding-cloudfront-headers.html)
- [Locations and IP address ranges of CloudFront edge servers](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/LocationsOfEdgeServers.html)（マネージドプレフィックスリスト）
- [Request Anycast static IPs](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/request-static-ips.html)
- [View CloudFront and edge function metrics](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/viewing-cloudfront-metrics.html)（キャッシュ Hit 率、Origin レイテンシ）、[Standard log file fields](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logs-reference.html)
- [Restrict access to Application Load Balancers](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/restrict-access-to-load-balancer.html)（ALB 証明書の Region と us-east-1 の Viewer 証明書の違い）
- [HTTP 504 status code (Gateway Timeout)](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/http-504-gateway-timeout.html)（Origin のファイアウォールが CloudFront をブロックする場合）

その他の AWS 資料

- [How Elastic Load Balancing works](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html)（内部ロードバランサーのスキーム）
- [AWS whitepaper: Origin HTTPS configuration](https://docs.aws.amazon.com/whitepapers/latest/secure-content-delivery-amazon-cloudfront/origin-https-configuration.html)（Origin 証明書の条件、SNI、`502`）
- [AWS Knowledge Center: What protocols does CloudFront support?](https://repost.aws/knowledge-center/cloudfront-supported-protocols)（HTTP/1.0 と 1.1 はデフォルトで有効。このページの Origin への HTTP/1.1 のみという記述は、Origin HTTP version 設定より前のもの）
- [AWS Knowledge Center: X-Cache: Miss from CloudFront](https://repost.aws/knowledge-center/cloudfront-x-cachemiss-error)、[Custom object caching and origin headers](https://repost.aws/knowledge-center/cloudfront-custom-object-caching)（`x-cache` の値、`x-amz-cf-pop`）
- [AWS Knowledge Center: Associate a certificate in US East (N. Virginia)](https://repost.aws/knowledge-center/migrate-ssl-cert-us-east)
- [Amazon CloudFront FAQs](https://aws.amazon.com/cloudfront/faqs/)（同時に処理できる Invalidation の旧上限）、[Amazon CloudFront pricing](https://aws.amazon.com/cloudfront/pricing/)
- [AWS Networking blog: Private AI agent over CloudFront VPC Origins](https://aws.amazon.com/blogs/networking-and-content-delivery/private-ai-agent-with-websocket-streaming-over-cloudfront-vpc-origins-and-the-next-generation-of-opensearch-serverless-for-knowledge-retrieval/)（VPC origin の ARN によるルーティング、Origin 証明書）
- [AWS Networking blog: managed prefix list for CloudFront](https://aws.amazon.com/blogs/networking-and-content-delivery/limit-access-to-your-origins-using-the-aws-managed-prefix-list-for-amazon-cloudfront/)（ルール重み55）

標準規格

- [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html)（キャッシュキー、鮮度、`Age`、`no-cache`、`s-maxage`）
- [RFC 5861: HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861.html)
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)（`Via`）
- [RFC 4786: Operation of Anycast Services](https://www.rfc-editor.org/rfc/rfc4786.html)、[RFC 7871: Client Subnet in DNS Queries](https://www.rfc-editor.org/rfc/rfc7871.html)
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html)（アドレスの例）

試験範囲（トピックの選択にのみ使用）

- [AWS Certified Advanced Networking - Specialty (ANS-C01) exam guide](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01.html)
