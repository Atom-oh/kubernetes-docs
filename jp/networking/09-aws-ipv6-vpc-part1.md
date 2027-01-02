# AWS IPv6 と VPC 接続 パート1：IPv6 アドレスとプロトコル

> **最終更新日**: 2026年12月30日

このページでは、AWS VPC に IPv6 を適用する前に知っておく必要があるアドレスの構成とリンクローカルの動作について説明します。プロトコルの動作は RFC に基づき、AWS の動作は AWS 公式ドキュメントに基づいています。このシリーズの CLI コマンドは構文の例を示すだけのものであり、**実行していません**。AWS リソースは作成していません。

| パート | トピック |
|---|---|
| **パート1** | アドレス形式と種類、プレフィックスとサブネット分割、ICMPv6、NDP、SLAAC、DHCPv6、PMTUD |
| [パート2](09-aws-ipv6-vpc-part2.md) | デュアルスタックおよび IPv6 専用サブネット、アドレスの取得元、ルーティング、NAT64 と DNS64、セキュリティグループと NACL、セキュリティチェック |
| [パート3](09-aws-ipv6-vpc-part3.md) | ピアリング、Transit Gateway、Cloud WAN、VPN、Direct Connect、PrivateLink、ELB、Route 53 |
| [パート4](09-aws-ipv6-vpc-part4.md) | EKS IPv6 クラスター |

25 種類のプロトコルの1つとして IPv6 を簡潔に解説した内容は、[ネットワークの基礎 パート1](../basics/06-network-fundamentals-part1.md)にあります。

## 1. IPv6 アドレスの形式

IPv6 アドレスは128ビットで、16ビットのグループ8個を16進数で表し、`:` で区切って記述します。[RFC 4291](https://www.rfc-editor.org/rfc/rfc4291) では表記法が、[RFC 5952](https://www.rfc-editor.org/rfc/rfc5952) では推奨される標準形式が定義されています。

| ルール | 例 |
|---|---|
| 完全な形式 | `2001:0db8:1234:1a01:0000:0000:0000:0015` |
| 各グループの先頭のゼロを省略する | `2001:db8:1234:1a01:0:0:0:15` |
| 連続するゼロのグループを1か所だけ `::` に置き換える | `2001:db8:1234:1a01::15` |
| 16進数の英字は小文字にする | `fe80::1` |
| ゼロのグループが1つだけの場合は `::` を使わない | `2001:db8:0:1:1:1:1:1` |
| 候補が複数ある場合は最長の連続部分を使い、長さが同じなら最初の部分を使う | `2001:db8::1:0:0:1` |
| URL やポートと組み合わせる場合は角括弧で囲む | `https://[2001:db8::15]:443/` |

1つのアドレスを複数の文字列で表せます。ログ検索や許可リストでは、文字列ではなくアドレス型（たとえば Python の `ipaddress`）として比較してください。

```python
import ipaddress
a = ipaddress.ip_address("2001:0DB8:1234:1A01:0000:0000:0000:0015")
b = ipaddress.ip_address("2001:db8:1234:1a01::15")
print(a == b, a.compressed)   # True 2001:db8:1234:1a01::15
```

## 2. アドレスの種類

IPv6 にブロードキャストはありません。通信方式には、**ユニキャスト**（1つのインターフェイス宛て）、**マルチキャスト**（グループ内のすべてのインターフェイス宛て）、**エニーキャスト**（同じアドレスを共有するインターフェイスのうち最も近いもの宛て）があります。エニーキャスト独自の範囲はなく、ユニキャスト空間から割り当てられます。

| 種類 | 範囲 | 適用範囲と用途 |
|---|---|---|
| グローバルユニキャスト (GUA) | `2000::/3`（現在の IANA 割り当て） | インターネット上でルーティング可能 |
| 一意ローカルアドレス (ULA) | `fc00::/7`、実際には `fd00::/8` | プライベートネットワーク。[RFC 4193](https://www.rfc-editor.org/rfc/rfc4193) では、ランダムな40ビットの Global ID が必要 |
| リンクローカル | `fe80::/10` | 1つのリンク上でのみ有効。ルーターは転送しない |
| マルチキャスト | `ff00::/8` | グループへの通信 |
| ループバック | `::1/128` | ホスト自身 |
| 未指定 | `::/128` | まだアドレスがない状態 |
| ドキュメント用 | `2001:db8::/32`、`3fff::/20` | 例示専用（[RFC 3849](https://www.rfc-editor.org/rfc/rfc3849)、[RFC 9637](https://www.rfc-editor.org/rfc/rfc9637)） |
| NAT64 の既知のプレフィックス | `64:ff9b::/96` | IPv4 アドレスを IPv6 に埋め込む（[RFC 6052](https://www.rfc-editor.org/rfc/rfc6052)） |
| IPv4 マップド | `::ffff:0:0/96` | デュアルスタックのソケット API で IPv4 のピアを表す |

インターフェイスには通常、複数のアドレスがあります。少なくともリンクローカルアドレスがあり、それに加えて GUA または ULA アドレスと、参加しているマルチキャストグループがあります。すべてのインターフェイスでリンクローカルに `fe80::/64` を使うため、`fe80::1%eth0` のようなゾーン ID でインターフェイスを指定します。

マルチキャストアドレスは `ff` で始まり、その後に4ビットのフラグと4ビットのスコープが続きます。スコープ `2` はリンクローカル、`5` はサイトローカル、`e` はグローバルです。

| マルチキャストアドレス | 宛先 |
|---|---|
| `ff02::1` | リンク上のすべてのノード |
| `ff02::2` | リンク上のすべてのルーター |
| `ff02::1:2` | DHCPv6 リレーエージェントとサーバー |
| `ff02::1:ffXX:XXXX` | 要請ノード：ユニキャストアドレスの下位24ビットから作られるグループ |

## 3. プレフィックスとサブネット分割

プレフィックスは `address/length` という形式で記述し、length はネットワークビット数を表します。多くのリンク種別では SLAAC が64ビットのインターフェイス ID を前提とするため、LAN セグメントには通常 `/64` を使います。IPv4 のようにホスト数を数えてサブネットを小さくするのではなく、**必要なサブネット数**に応じて親プレフィックスを選びます。

![128ビットのアドレス 2001:db8:1234:1a01::15 を、/56 の VPC CIDR、8ビットのサブネット ID、64ビットのインターフェイス ID に分割した図。1つの /56 から256個の /64 サブネットが得られます。](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part1-0.svg)

親 `/N` には `2^(64-N)` 個の `/64` サブネットが含まれます。

| 親プレフィックス | `/64` サブネット数 |
|---|---|
| `/60` | 16 |
| `/56` | 256 |
| `/52` | 4,096 |
| `/48` | 65,536 |
| `/44` | 1,048,576 |

`2001:db8:1234:1a00::/56` を分割すると、`2001:db8:1234:1a00::/64` から `2001:db8:1234:1aff::/64` までになります。4ビット（ニブル）単位で分割すれば、16進数の1桁が階層の1段になります。`1a0x` をパブリック、`1a1x` をプライベート、`1a2x` をデータ用とすれば、ルートテーブルとファイアウォールで各層を1つの `/60` として指定できます。逆引き DNS（`ip6.arpa`）もニブル単位で委任されます。

IPv6 サブネット全体をスキャンするのは現実的ではありませんが、それはアクセス制御にはなりません。アドレスは DNS、ログ、連番での割り当てを通じて漏れる可能性があります。

## 4. ICMPv6

ICMPv6（[RFC 4443](https://www.rfc-editor.org/rfc/rfc4443)）では、次ヘッダーの値として58を使います。エラーだけでなく、アドレス解決やルーター探索にも使われるため、IPv4 のように「すべての ICMP をブロック」するルールを設定すると、通信そのものが壊れます。

| タイプ | 名前 | 用途 |
|---|---|---|
| 1 | Destination Unreachable | 宛先に到達できない |
| 2 | Packet Too Big | PMTUD |
| 3 | Time Exceeded | Hop Limit に到達 |
| 4 | Parameter Problem | ヘッダーのエラー |
| 128 / 129 | Echo Request / Reply | 到達性テスト |
| 133 / 134 | Router Solicitation / Advertisement | ルーターとプレフィックスの探索 |
| 135 / 136 | Neighbor Solicitation / Advertisement | リンク層アドレスの解決 |
| 137 | Redirect | より適切な次ホップ |

ファイアウォールポリシーは[RFC 4890](https://www.rfc-editor.org/rfc/rfc4890)を基に設定してください。転送トラフィックでは、タイプ1、タイプ2、タイプ3のコード0、タイプ4のコード1と2を破棄してはいけません。Echo Request/Reply も同じセクションに記載されています。NDP（133～137）はリンク上でのみ使われます。

## 5. NDP（Neighbor Discovery Protocol）

NDP（[RFC 4861](https://www.rfc-editor.org/rfc/rfc4861)）は、IPv4 の ARP、ICMP によるルーター探索、リダイレクトの役割を ICMPv6 メッセージで担います。

- **アドレス解決**：Neighbor Solicitation (NS) を宛先の要請ノードマルチキャストアドレスに送り、Neighbor Advertisement (NA) で MAC アドレスを返します。
- **ルーター探索**：ホストが Router Solicitation (RS) を送り、ルーターの Router Advertisement (RA) がデフォルトルーター、オンリンクプレフィックス、MTU を通知します。
- **DAD（Duplicate Address Detection）**：アドレスを使う前に、そのアドレスがすでに使われていないか NS で確認します。
- **NUD（Neighbor Unreachability Detection）**：隣接ノードが引き続き応答するかを追跡します。

NDP メッセージは Hop Limit 255 で送信され、それ以外の値のメッセージは受信側で破棄されます。ルーターを経由したパケットは値が小さくなるため、リンク外からこれらのメッセージを偽造することはできません。ただし、同じリンク上での偽造（たとえば不正な RA）は防止されません。有線 LAN では、スイッチの RA Guard などの機能が必要です。

## 6. SLAAC と DHCPv6

RA のフラグによって、ホストがアドレスと設定をどのように取得するかが決まります。

| 方法 | RA フラグ | アドレス | その他の設定 |
|---|---|---|---|
| SLAAC（[RFC 4862](https://www.rfc-editor.org/rfc/rfc4862)） | Prefix A=1 | ホストがプレフィックスとインターフェイス ID を組み合わせる | RA の RDNSS オプションを通じて DNS を設定できる（[RFC 8106](https://www.rfc-editor.org/rfc/rfc8106)） |
| ステートレス DHCPv6 | A=1, O=1 | SLAAC | DNS などを DHCPv6 から取得 |
| ステートフル DHCPv6（[RFC 9915](https://www.rfc-editor.org/rfc/rfc9915)） | M=1 | DHCPv6 サーバーが割り当てる | DHCPv6 |

SLAAC は次の順に動作します。リンクローカルアドレスを作成し、DAD を行い、RS/RA を交換し、プレフィックスからグローバルアドレスを作成して、もう一度 DAD を行います。MAC アドレスから導出したインターフェイス ID はデバイスの追跡に使われる可能性があるため、オペレーティングシステムでは一時的な ID やランダムな ID も使われます。

DHCPv6 は UDP 上で動作します。クライアントはポート546、サーバーとリレーはポート547を使用し、クライアントは `ff02::1:2` に送信します。DHCPv6 にはデフォルトルーターのオプションがないため、**デフォルトルートは RA から取得します**。

VPC では DHCPv6 によって、ENI に割り当てられた IPv6 アドレスがインスタンスに渡されます（[AWS の IPv6 ホワイトペーパー](https://docs.aws.amazon.com/pdfs/whitepapers/latest/ipv6-on-aws/ipv6-on-aws.pdf)。歴史的な参考資料としてのみ掲載しています）。DHCP オプションセットでは IPv6 DNS サーバーを指定できます（[DHCP オプションセット](https://docs.aws.amazon.com/vpc/latest/userguide/DHCPOptionSet.html)）。VPC でアドレス設定に SLAAC をサポートしていると明記した AWS ドキュメントは見つかりませんでした。アドレスは ENI に割り当てられたものでなければなりません。自己生成したアドレスは VPC のアンチスプーフィングチェックを通過しません。

## 7. PMTUD

IPv6 ルーターはフラグメント化を行いません。すべてのリンクで、少なくとも1280バイトの MTU をサポートする必要があります（[RFC 8200](https://www.rfc-editor.org/rfc/rfc8200)）。それより大きなパケットには、[RFC 8201](https://www.rfc-editor.org/rfc/rfc8201) の PMTUD を使います。

1. 送信元は最初のリンクの MTU を基準に送信を開始します。
2. パケットを転送できないルーターはそれを破棄し、MTU を含む ICMPv6 Packet Too Big（タイプ2）を返します。
3. 送信元はそのサイズ以下で再送します。フラグメント化が必要な場合、Fragment ヘッダーを追加するのは送信元ホストだけです。

ファイアウォールがタイプ2をブロックすると、小さな要求は成功する一方、大きな応答は停止します（ブラックホール）。PLPMTUD は ICMP に依存しません（TCP については [RFC 4821](https://www.rfc-editor.org/rfc/rfc4821)、データグラム転送については [RFC 8899](https://www.rfc-editor.org/rfc/rfc8899)）。

AWS の経路によって MTU は異なります。インターネットゲートウェイと VPN では1500（[EC2 の MTU](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html)）、VPC、Direct Connect、Connect、ピアリングのアタッチメント間の Transit Gateway では8500です。Transit Gateway は VPC と Connect のアタッチメントに入るトラフィックに対して Packet Too Big を生成しますが、VPN、Direct Connect、ピアリングのアタッチメントでは PMTUD をサポートしていません（[Transit Gateway のクォータ](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html)）。

## 8. ホストのコマンド

Linux の例です。実行していません。

```bash
ip -6 address show dev eth0      # scope global / link addresses
ip -6 route show                 # default via fe80::...
ip -6 neigh show                 # NDP neighbor cache
ping -6 -c 3 2001:db8:1234:1a01::1
tracepath -6 2001:db8:1234:1a01::15   # path MTU
sudo tcpdump -ni eth0 'icmp6'    # watch NDP and Packet Too Big
```

## 復習問題

[パート1のクイズ](../quizzes/networking/09-aws-ipv6-vpc-part1-quiz.md)

次へ：[パート2：VPC の IPv6](09-aws-ipv6-vpc-part2.md)
