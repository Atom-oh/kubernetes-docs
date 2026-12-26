# Linuxネットワーキングを最初から学ぶ

> **学習環境の基準**: Ubuntu Server 24.04 LTS。代替としてRocky Linux 9の手順も用意
>
> **最終更新日**: 2026年12月23日

このコースは、最初のターミナル操作から始めます。ファイルを作成してプログラムをインストールし、IPとDNSを設定して、SSHで接続し、ファイアウォールルールを適用して、パケットを観察します。最後に、小規模なWebサービスの問題を診断し、学んだ内容をDocker、Kubernetes、クラウドネットワーキングに結び付けます。

すべてのコマンドを暗記する必要はありません。目標は、**どのマシンを変更しているのか、何をもって成功と判断するのか、以前の状態にどう戻すのか**を説明できるようになることです。

## コースの概要 {#course-map}

初めて学ぶ場合は、レッスン1から始めてください。Linuxの経験者も、共通のラボ環境とレッスン2でのインターフェースの識別が必要です。時間は個人練習を含む計画上の目安であり、実際にかかる時間は経験によって異なります。

| 順序 | レッスン | できるようになること | 所要時間の目安 |
|---|---|---|---|
| 1 | [LinuxとCLI](01-linux-cli.md) · [クイズ](../../quizzes/networking/beginner/01-linux-cli-quiz.md) | ディストリビューションを特定し、ファイル、エディター、パッケージ、サービスを扱う | 2–3時間 |
| 2 | [アドレスとインターフェース](02-addressing-interfaces.md) · [クイズ](../../quizzes/networking/beginner/02-addressing-interfaces-quiz.md) | IP、サブネット、ゲートウェイ、DNSの役割を区別し、NICを特定する | 2–3時間 |
| 3 | [永続的なネットワーク設定](03-persistent-configuration.md) · [クイズ](../../quizzes/networking/beginner/03-persistent-configuration-quiz.md) | NetplanまたはNetworkManagerを設定し、再起動後や復旧時の動作を確認する | 3–4時間 |
| 4 | [DNSと接続性](04-dns-connectivity.md) · [クイズ](../../quizzes/networking/beginner/04-dns-connectivity-quiz.md) | 名前解決、ルート、ポート、HTTPを個別に調査する | 2–3時間 |
| 5 | [SSHによるリモートアクセス](05-ssh-access.md) · [クイズ](../../quizzes/networking/beginner/05-ssh-access-quiz.md)<br>詳しく読む: [鍵交換と2つの鍵](05-ssh-access-key-principles.md) | ホスト鍵を検証し、ユーザー鍵でログインし、有効な設定を確認する | 2–3時間 |
| 6 | [ファイアウォールとホストセキュリティ](06-firewalls-host-security.md) · [クイズ](../../quizzes/networking/beginner/06-firewalls-host-security-quiz.md) | 必要なトラフィックを許可し、SELinuxとFail2banについて説明する | 3–4時間 |
| 7 | [監視とパフォーマンス](07-monitoring-performance.md) · [クイズ](../../quizzes/networking/beginner/07-monitoring-performance-quiz.md) | ソケット、パケット、トラフィックを観察し、測定の限界を説明する | 2–3時間 |
| 8 | [総合演習とクラウドとのつながり](08-container-cloud-capstone.md) · [クイズ](../../quizzes/networking/beginner/08-container-cloud-capstone-quiz.md) | 小規模な障害を再現、切り分け、復旧し、次のステップを選ぶ | 3–4時間 |

次に進む前に、各レッスンの完了条件を満たし、クイズの回答を自分の言葉で説明してください。レッスン1でパッケージ操作を学んだら、レッスン2～4の前に[ゲストツールの準備](#guest-tools)に戻ってください。カーネルチューニングやCNI実装の比較は、基礎演習の後に取り組みます。

## ラボVMを準備する {#lab-environment}

### まずはVMを1台用意する

1. PCでサポートされている仮想化アプリケーションを使います。OSイメージは、アプリケーションがサポートする仮想CPUアーキテクチャに合わせてください。たとえば、Armマシンでは、その仮想化ツールがサポートするArmイメージが必要です。
2. [Ubuntu Server公式ダウンロード](https://ubuntu.com/download/server)から**24.04 LTS**イメージを選びます。別のバージョンを使う場合は、パッケージとサービスの既定値を再確認してください。[インストールガイド](https://documentation.ubuntu.com/server/tutorial/basic-installation/)に従い、パスワードを設定した通常ユーザーを作成します。例では`student`を使います。自分のユーザー名に置き換えてください。
3. VMごとの初期割り当ては、2 vCPU、メモリ2 GiB、ディスク20 GiBです。これはラボ用の計画上の提案であり、パフォーマンスの保証でも、すべてのハイパーバイザーに共通する最小仕様でもありません。
4. 最初のNICを、ハイパーバイザーの**DHCP付きNATネットワーク**に接続します。これにより、インストールやパッケージのダウンロードが可能になり、その後の演習でも設定を変更せずに使えます。
5. ハイパーバイザーの**コンソールウィンドウ**からログインします。まだSSHは必要ありません。ゲストを通常の手順でシャットダウンし、クリーンインストールのスナップショットを作成します。

レッスン1で必要なのはVM 1台だけです。通常のコンテナでは、完全なVMが備えるsystemdやネットワークマネージャーの代わりにはなりません。WSLはシェルの練習には使えますが、後半で扱うネットワークやファイアウォールの環境が同じだと想定してはいけません。

### レッスン2以降に向けてVMを2台用意する

両方のゲストにUbuntuを使うと、1つのディストリビューションに集中できます。Rocky Linux 9は代替の選択肢です。[Rocky公式イメージ](https://rockylinux.org/download)と[ドキュメント](https://docs.rockylinux.org/)を利用してください。両方のディストリビューションを同時に学ぶ必要はありません。

1. 2台目のVMを個別にインストールし、ゲストを`net-client`と`net-server`として識別できるようにします。単純に複製するとマシン識別子やSSHホスト鍵が重複することがあるため、最初は個別にインストールしてください。
2. 両方のゲストを通常の手順でシャットダウンし、それぞれに**2つ目のNIC**を追加します。
3. 2つ目のNICを両方とも、たとえば`linux-net-lab`のような同じ**内部仮想ネットワーク**に接続します。そのネットワークにDHCPサーバーや外部へのアップリンクを接続しないでください。「ブリッジ」、「NAT」、「ホストオンリー」の設定は相互に置き換えられるものではありません。選択したモードが実際に何へ接続するのか確認してください。
4. ハイパーバイザーの設定で各NICのMACアドレスを記録します。ゲストを起動し、レッスン2でそれらのアドレスを`ip -br link`の出力と照合します。`eth1`、`enp0s8`、`ens19`などの名前は環境によって異なります。インターフェース名を確認せずにそのまま使わないでください。
5. IPアドレスはレッスン2と3で設定します。インストーラーで、2つ目のNICに適当なゲートウェイやDNSサーバーを追加しないでください。

| 項目 | クライアントVM | サーバーVM |
|---|---|---|
| 役割 | SSHとcurlのリクエストを送信する | SSHとHTTPのリクエストを受信する |
| 管理NIC | 既存のNAT/DHCP設定を維持する | 既存のNAT/DHCP設定を維持する |
| ラボNIC | `192.0.2.10/24` | `192.0.2.20/24` |
| ラボNICのゲートウェイ/DNS | なし | なし |
| 復旧手段 | ハイパーバイザーのコンソールとスナップショット | ハイパーバイザーのコンソールとスナップショット |

```text
Client lab NIC                       Server lab NIC
192.0.2.10/24 ── internal virtual network ── 192.0.2.20/24
      |                                       |
Separate NAT/DHCP management NIC     Separate NAT/DHCP management NIC
```

`192.0.2.0/24`は、この文書では隔離されたローカルネットワークでのみ使う文書用のアドレス範囲であり、インターネット上でルーティングされるネットワーク設計には使いません。管理NICは引き続きゲストを別のネットワークに接続するため、VM全体がエアギャップになるわけではありません。

## レッスン1の後にゲストツールを準備する {#guest-tools}

まず[レッスン1のパッケージ操作](01-linux-cli.md)を学び、その後、**レッスン2～4の前に各使い捨てゲストVM内で**このチェックポイントを完了します。リポジトリへの接続には既存のNAT/DHCP管理接続を使い、内部ラボNICにはアップリンク、ゲートウェイ、DNSサーバーを設定しないでください。最小構成のイメージでは、ネットワークが機能していても診断ツールが含まれていない場合があります。

### 不足しているコマンドと対応するパッケージを特定する

**各ゲストで通常ユーザーとして実行。確認のみ:**

```bash
hostname
cat /etc/os-release
command -v ip ss ping getent grep timeout dig tracepath traceroute python3 curl nc ncat
```

実行ファイルのパスが表示されれば、そのコマンドは利用できます。結果が判然としない場合は、たとえば`command -v dig`のように1つだけ調べてください。利用できない代替コマンドでは、パスが表示されなかったり終了ステータスが0以外になったりするのが通常です。すべての不足コマンドではなく、**そのゲストで選択した演習に必要なコマンド**を記録してください。

| コマンド / 用途 | Ubuntu Server 24.04パッケージ | Rocky Linux 9パッケージ | 必要な場所 |
|---|---|---|---|
| `ip`、`ss`: インターフェース、ルート、ソケット | `iproute2` | `iproute` | 両方のゲスト |
| `ping`: 回数を制限したICMP確認 | `iputils-ping` | `iputils` | 両方のゲスト |
| `dig`: DNSプロトコルの問い合わせ | `bind9-dnsutils` | `bind-utils` | レッスン4のクライアント |
| `tracepath`: 既定の経路追跡方法 | `iputils-tracepath` | `iputils` | クライアント。この行または次の行から選択 |
| Linuxの`traceroute`: 代替の経路追跡方法 | `traceroute` | `traceroute` | この代替方法を選んだ場合のみ、クライアント |
| `python3`: 一時的なHTTPサーバー | `python3`（インタープリターパッケージも依存関係として導入） | `python3` | サーバー |
| `curl`: HTTPリクエスト | `curl` | 既存の`curl-minimal` **または** `curl`プロバイダー | クライアントとサーバーの自己確認 |
| OpenBSDの`nc` / Ncatの`ncat`: TCPプローブ | `netcat-openbsd` → `nc`を使用 | `nmap-ncat` → `ncat`を使用 | クライアント |

このチェックポイントでは、**既定で`tracepath`を選びます**。Linuxの`traceroute`がすでにインストールされている場合は、レッスン4の対応するコマンドを使ってもかまいません。両方を必須にしないでください。Rockyでは、`iputils`が`ping`と`tracepath`の両方を提供します。指定したnetcat実装を使ってください。コマンド名が似ていても、オプションが同じとは限りません。

`getent`、`grep`、`timeout`、sudo、エディターは、ゲストとレッスン1の基準環境に含まれます。これらの確認に失敗した場合は、まずその基準環境を整えてください。この表の要件を満たすために、別のネットワークマネージャーやリゾルバーをインストールしないでください。**すでにNetworkManagerで管理されているRockyゲスト**では、必要に応じて`NetworkManager-tui`が`nmtui`を提供します。そのインターフェースを使う場合に限り、同じ選択パッケージの手順で確認・インストールしてください。networkdを使うゲストには必要ありません。

### 選択した不足ツールだけを確認してインストールする

初めてインストールする前に、ゲストのスナップショット`before-guest-tools`を作成し、インストール済みのパッケージとプロバイダーの状態を記録します。以下では、自分のディストリビューションに該当する手順**だけ**を使ってください。各例では、**`dig`が不足している**ことを想定しています。すでに利用できる場合は、そのインストールを省略してください。選択した別のコマンドが不足している場合は、`TOOL_PACKAGE`を表にある対応する1つのパッケージに置き換え、候補とトランザクションの確認を繰り返します。表全体をインストールコマンドに貼り付けないでください。

**Ubuntuゲストで通常ユーザーとして実行。sudoが必要なのは該当行のみ:**

```bash
TOOL_PACKAGE=bind9-dnsutils
dpkg-query -W "$TOOL_PACKAGE"
sudo apt update
apt-cache policy "$TOOL_PACKAGE"
sudo apt-get --simulate install "$TOOL_PACKAGE"
```

ローカルのパッケージ照会で「パッケージが見つからない」と表示されるのは、そのパッケージが存在しない場合には想定どおりです。リポジトリーのインデックスを正常に更新した後、`Candidate`のバージョンと、シミュレーションで提示された依存関係、アップグレード、削除を確認します。候補がない場合やリポジトリーエラーがある場合は、停止して設定済みのUbuntuリポジトリーや管理経路を確認してください。パッケージがすでにインストールされているのにコマンドが見つからない場合は、競合するプロバイダーをインストールせず、ファイルとコマンド検索パスを調べてください。

**選択したコマンドが不足していて**、プレビューに意図したパッケージと依存関係が含まれている場合に限り、**Ubuntuゲスト**にインストールします。

```bash
sudo apt install "$TOOL_PACKAGE"
```

実際の確認プロンプトも確認してください。プレビューからインストールまでの間にメタデータが変わることがあります。予期しないアップグレードや削除を自動的に承認しないでください。

**Rockyゲストで通常ユーザーとして実行**: パッケージを選ぶ前に、curlのプロバイダーを個別に確認します。

```bash
command -v curl
rpm -q curl curl-minimal
```

パッケージ照会の一方で「インストールされていない」と表示されても正常です。すでに`curl`が動作している場合は、**それを提供しているプロバイダーをそのまま維持**し、もう一方のパッケージを要求しないでください。利用可能であることを確認した後、`rpm -qf "$(command -v curl)"`で所有元を特定できます。これらのHTTP演習では、既存の`curl-minimal`で十分です。`curl`と`curl-minimal`は競合します。このコースに従うために、`--allowerasing`やパッケージの入れ替えを使わないでください。

`curl`がなく、**どちらのプロバイダーもインストールされていない**場合は、以下の手順で`curl-minimal`を選択します。プロバイダーはインストール済みなのにコマンドが見つからない場合は、置き換えずに、そのファイルとPATHを調べてください。

**Rockyゲストで通常ユーザーとして実行。`dig`が不足している場合のみの例:**

```bash
TOOL_PACKAGE=bind-utils
rpm -q "$TOOL_PACKAGE"
dnf info "$TOOL_PACKAGE"
sudo dnf --assumeno install "$TOOL_PACKAGE"
```

利用可能なパッケージ、アーキテクチャ、リポジトリー、提示される依存関係や削除を確認します。`--assumeno`はインストールせずにトランザクションを拒否します。拒否されたトランザクションで終了ステータスが0以外になっても、ネットワーク確認に失敗したという意味ではありません。候補がない場合は、設定済みのRocky 9リポジトリーを調べてください。必須の表にEPELは含まれていません。その後、**選択した不足コマンドに限り**、**Rockyゲスト**にインストールします。

```bash
sudo dnf install "$TOOL_PACKAGE"
```

確定する前に、最後のトランザクション内容を確認してください。インストール済みのcurlプロバイダーと既存のネットワークマネージャーを維持してください。パッケージ候補やバージョンはゲスト上で確認されるものであり、この文書が保証する値ではありません。

### コマンドを再確認し、復旧記録を残す

**両方のゲストで通常ユーザーとして実行**: `command -v ip ss ping getent grep timeout`で基準ツールが見つかることを確認します。このチェックポイントで既定の選択をした場合は、該当するゲストで次を確認してください。

```bash
# Client, either distribution; substitute traceroute only if you selected it:
command -v dig tracepath curl
```

```bash
# Ubuntu client only:
command -v nc
```

```bash
# Rocky client only:
command -v ncat
```

```bash
# Server, either distribution:
command -v python3 curl
python3 --version
```

選択したツールのパスが表示され、Pythonは3.9以降であることを確認します。追加したパッケージを記録してください。これらの確認で分かるのはツールが利用できることまでであり、ネットワーク通信の成功ではありません。レッスン4で必要なツールが見つからない場合は、ここに戻ってください。

ツールは後のレッスンでも使うため、残しておいてください。指定したパッケージを削除しても、依存関係、設定、キャッシュ、ログまで正確に元に戻るわけではありません。既存のプロバイダーを削除したり、クリーンアップとして広範囲なautoremoveを実行したりしないでください。この準備全体を取り消すには、依存する演習を終えてから`before-guest-tools`を復元します。ただし、スナップショットの復元では、それ以降にゲスト上で行った作業も破棄されることに注意してください。

パッケージ対応関係は、2026年9月15日に各ディストリビューションの一次資料と照合しました。Ubuntu Nobleのファイル一覧: [iproute2](https://packages.ubuntu.com/noble/amd64/iproute2/filelist)、[ping](https://packages.ubuntu.com/noble/amd64/iputils-ping/filelist)、[dig](https://packages.ubuntu.com/noble/amd64/bind9-dnsutils/filelist)、[tracepath](https://packages.ubuntu.com/noble/amd64/iputils-tracepath/filelist)、[traceroute](https://packages.ubuntu.com/noble/amd64/traceroute/filelist)、[netcat](https://packages.ubuntu.com/noble/amd64/netcat-openbsd/filelist)、[curl](https://packages.ubuntu.com/noble/amd64/curl/filelist)、[Pythonパッケージの依存関係](https://packages.ubuntu.com/noble/python3)。Rocky 9のパッケージ仕様: [iproute](https://git.rockylinux.org/staging/rpms/iproute/-/blob/r9/SPECS/iproute.spec)、[iputils](https://git.rockylinux.org/staging/rpms/iputils/-/blob/r9/SPECS/iputils.spec)、[BINDユーティリティ](https://git.rockylinux.org/staging/rpms/bind/-/blob/r9/SPECS/bind.spec)、[Ncat](https://git.rockylinux.org/staging/rpms/nmap/-/blob/r9/SPECS/nmap.spec)、[curlプロバイダー](https://git.rockylinux.org/staging/rpms/curl/-/blob/r9/SPECS/curl.spec)。実際に使うアーキテクチャとバージョンに合ったものは、ゲスト上での照会によって選択されます。x86_64のファイル一覧は例であり、そのアーキテクチャを使う要件ではありません。

## コマンドの読み方 {#command-conventions}

- **クライアント**、**サーバー**、**両方**は、コマンドを実行する場所を示します。まずホスト名を確認してください。
- コマンドブロックでは、`$`と`#`のプロンプトを省略しています。`sudo`は、そのコマンドに管理者権限を要求します。
- `LAB_IF`のような大文字の名前は、現在のシェルで使う変数です。新しいターミナルを開いた後や、指示に従って実際のNICを特定した後には、再度設定してください。
- YAMLとINIのブロックは設定ファイルの内容であり、シェルに貼り付けて実行するコマンドではありません。
- 「出力例」は、実行結果を保証するものではありません。アドレス、インターフェース、カウンター、時刻を自分の環境と比較してください。
- 変更する前に、以前の状態と設定を記録してください。一度に1つずつ変更し、確認に失敗した場合はレッスンの復旧手順を使ってください。

これらの演習は、使い捨てのVMで行います。普段使っている端末や、リモートの本番サーバーのネットワークやファイアウォールを変更するものではありません。

## 用語集（入門） {#starter-glossary}

| 用語 | 基本的な意味 |
|---|---|
| Kernel / user space | ハードウェアとリソースを管理する中核部分 / その上で動作するシェルやプログラム |
| NIC / interface | 通信デバイス / OS上でそのデバイスを操作するために使う名前と設定 |
| MAC / IP | リンク上でフレームを届けるためのアドレス / ネットワークをまたいでパケットを届けるためのアドレス |
| Subnet / prefix | 先頭ビットを共有するアドレス範囲 / そのビット数 |
| Gateway / route | 次に転送するルーター / 宛先に応じて選択される転送ルール |
| DHCP / DNS | ネットワーク設定をリースする / 名前に関連付けられた情報を検索する |
| TCP / UDP / port | 2つのトランスポートプロトコル / ホスト上の通信エンドポイントを識別する番号 |
| HTTP / SSH | Webのリクエスト/レスポンスプロトコル / 認証と暗号化を備えたリモートアクセスプロトコル |
| Socket / listener | プログラムの通信エンドポイント / 新しい接続を待ち受けるソケット |
| Firewall / SELinux | トラフィックのルール / プロセスによるリソースへのアクセスを制御するポリシー |
| NAT / CNI | アドレス変換 / コンテナネットワークを設定するためのインターフェースと実装のエコシステム |

## 完了条件 {#completion}

「コマンドが実行できた」だけで完了としないでください。

- 自分のディストリビューションとパッケージマネージャーについて説明し、ファイルを編集する。
- ラボNICと管理NICを区別し、IP、ルート、DNSの設定を管理している場所を特定する。
- SSHのホストID、鍵ログイン、有効な設定、復旧方法を確認する。
- ラボサービスへのアクセスを意図したクライアントだけに許可し、追加したルールを元に戻す。
- 観察結果を使い、DNSの失敗、TCP接続の失敗、HTTPエラーを区別する。
- ソケット、パケット、アプリケーションの証拠を組み合わせて[総合演習レポート](08-container-cloud-capstone.md#capstone-report)を作成する。

続けて、[プロトコルの詳細](../../basics/06-network-fundamentals-part1.md)、[カーネル内のパケット経路](../../kernel/02-network-stack.md)、[Linuxの高度な診断](../07-linux-network-diagnostics.md)、[Kubernetes Serviceのラボ](../../labs/core/03-services-networking-lab.md)に取り組んでください。CNI製品のインストールを最初のステップにする必要はありません。

## エキスパート向けの学習経路に進む

[エキスパート向けネットワーキング学習経路](../expert/README.md)では、この入門コースに続いて、プロトコル、ルーティング、パケット経路、ポリシーや障害の発生前・発生中・発生後の証拠を扱う9つのワークブックに取り組みます。章によって環境が異なるため、まずは[受講前チェック](../expert/README.md#entry-check)を確認してください。

## 外部コースの利用 {#further-study}

外部コースは任意です。[BootlinのLinuxネットワーキングコース](https://bootlin.com/training/networking/)は、その後のカーネルネットワーキング学習に役立ちます。[Linux Foundationのネットワーキングコース一覧](https://training.linuxfoundation.org/networking/)から、専門分野に進むためのコースを探すこともできます。内容、価格、日程は提供元に確認してください。

CentOS 7の教材や、古い`ifconfig`ベースのレッスンを読む際は、概念と実行環境を分けて考えてください。このコースでは、上記のディストリビューションと`ip`、`ss`を使用します。

**開始:** [レッスン1: LinuxとCLI](01-linux-cli.md)
