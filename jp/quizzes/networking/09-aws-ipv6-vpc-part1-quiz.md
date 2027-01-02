# AWS IPv6 と VPC 接続 パート 1 クイズ: IPv6 アドレス指定とプロトコル

> **最終更新日**: 2026年12月30日

[章](../../networking/09-aws-ipv6-vpc-part1.md)に戻る。各質問につき、回答を1つ選んでください。

1. `2001:0db8:0000:0000:0001:0000:0000:0001` の RFC 5952 に準拠した正規形はどれですか？
   - A) `2001:db8::1::1`
   - B) `2001:db8::1:0:0:1`
   - C) `2001:db8:0:0:1::1`
   - D) `2001:DB8::1:0000:0000:1`

<details>
<summary>回答を表示</summary>

**回答: B) `2001:db8::1:0:0:1`**

**解説:** `::` を使えるのは1回だけです。長さが同じゼロの連続部分が2つある場合は、前の方を短縮します。16進数字は小文字で表記します。

</details>

2. `fe80::/10` アドレスについて正しいのはどれですか？
   - A) インターネット上でルーティングされる
   - B) プライベートなサイト内でルーティングされる
   - C) 1つのリンク内でのみ有効であり、ルーターは転送しない
   - D) DHCPv6 サーバーが存在する場合にのみ使われる

<details>
<summary>回答を表示</summary>

**回答: C) 1つのリンク内でのみ有効であり、ルーターは転送しない**

**解説:** すべての IPv6 インターフェイスはリンクローカルアドレスを持ちます。`%eth0` などのゾーン ID でインターフェイスを指定します。

</details>

3. 1つの `/56` プレフィックスには、`/64` サブネットがいくつ含まれますか？
   - A) 256
   - B) 64
   - C) 4,096
   - D) 65,536

<details>
<summary>回答を表示</summary>

**回答: A) 256**

**解説:** `2^(64-56) = 256` です。

</details>

4. IPv4 の ARP に相当する役割を果たす IPv6 の処理はどれですか？
   - A) Router Solicitation
   - B) MLD レポート
   - C) DHCPv6 Solicit
   - D) 要請ノードマルチキャストアドレス宛てに送信される Neighbor Solicitation

<details>
<summary>回答を表示</summary>

**回答: D) 要請ノードマルチキャストアドレス宛てに送信される Neighbor Solicitation**

**解説:** NS は要請ノードマルチキャストグループ宛てに送信され、NA がリンク層アドレスを返します。IPv6 にはブロードキャストがありません。

</details>

5. DHCPv6 について正しい記述はどれですか？
   - A) オプションとしてデフォルトルーターを通知する
   - B) デフォルトルートは Router Advertisement から取得する
   - C) UDP 67/68 を使用する
   - D) ブロードキャストでサーバーを検出する

<details>
<summary>回答を表示</summary>

**回答: B) デフォルトルートは Router Advertisement から取得する**

**解説:** DHCPv6 にデフォルトルーターのオプションはありません。ポート 546/547 と `ff02::1:2` マルチキャストグループを使用します。

</details>

6. 小さなリクエストは成功するのに、大きなレスポンスでは接続が止まります。最初に何を確認しますか？
   - A) Router Advertisement の間隔
   - B) DAD 失敗のログ
   - C) ICMPv6 Packet Too Big（タイプ 2）がブロックされているかどうか
   - D) AAAA レコードの TTL

<details>
<summary>回答を表示</summary>

**回答: C) ICMPv6 Packet Too Big（タイプ 2）がブロックされているかどうか**

**解説:** IPv6 ルーターはフラグメント化を行わないため、Packet Too Big をブロックすると PMTUD ブラックホールが発生します。

</details>

7. RFC 4890 に従うと、通過トラフィックを処理するファイアウォールが破棄してはならない ICMPv6 メッセージはどれですか？
   - A) Packet Too Big
   - B) すべての Router Advertisement
   - C) リンク外へ転送される Redirect
   - D) Node Information Query

<details>
<summary>回答を表示</summary>

**回答: A) Packet Too Big**

**解説:** Destination Unreachable、Packet Too Big、Time Exceeded のコード 0、および Parameter Problem のコード 1 と 2 は破棄してはなりません。NDP メッセージはリンク内にとどまります。

</details>

8. AWS のドキュメントによると、VPC インスタンスはどのように IPv6 アドレスを受け取りますか？
   - A) インスタンスが SLAAC でアドレスを生成する
   - B) PPP でネゴシエーションする
   - C) ユーザーデータにのみ書き込まれる
   - D) DHCPv6 が ENI に割り当てられたアドレスを通知する

<details>
<summary>回答を表示</summary>

**回答: D) DHCPv6 が ENI に割り当てられたアドレスを通知する**

**解説:** DHCPv6 が ENI のアドレスを通知します。VPC での SLAAC サポートについて説明している AWS ドキュメントは見つかりませんでした。

</details>
