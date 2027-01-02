# systemdの自動起動とファイルの出所に関する原則

> **対応バージョン**: Kubernetes v1.37、例はsystemd 257（Debian 13）\
> **最終更新日**: 2026年12月26日

サーバーを再起動したら、自分では起動していないプログラムが動いていました。誰もログインしていません。

```text
$ ps -eo pid,ppid,lstart,args
    PID    PPID                  STARTED COMMAND
…
    131       1 Sat Dec 26 09:18:02 2026 sleep infinity
…
```

名前は単に` sleep`で、親プロセス（PPID）の番号は1です。**何がこれを起動したのでしょうか？** 手がかりを4つたどり、[最後のセクション](#the-steps-in-order)で答えを示します。

自動的に起動するプログラムの背後には必ず、何をいつ実行するかを記した**設定ファイル**があります。つまり、問いは2つに分かれます。どの設定がそのプログラムを起動したのか、そして、その設定とプログラムを**誰が配置したのか**です。このドキュメントでは、起動から設定ファイルまでの経路をたどったあと、パッケージの記録を使ってファイルの出所を調べる方法と、その記録では分からないことを説明します。

例の出力は、[ラボ](../labs/basics/07-systemd-autostart-file-origin-lab.md)で使用したkind v0.33.0のノードから、2026年12月26日に取得したものです。`…`は省略部分を表します。この場面での「再起動」はノードコンテナの再起動です。systemdは最初から起動し直しますが、カーネルは再起動しません。

## まず知っておくこと

| 概念 | ここで必要な知識 | 詳細 |
|---|---|---|
| サービスと`systemctl` | systemdが管理するバックグラウンドプログラムと、systemdに問い合わせたり操作したりするコマンド | [Linuxの基礎](./01-linux-basics.md#systemd-and-service-management) |
| 起動 | カーネルがメモリに読み込まれた後、制御がsystemdに渡される仕組み | [インストール済みカーネルと実行中カーネルの原則](../kernel/06-installed-vs-running-kernel.md#_1-the-kernel-is-read-into-memory-at-boot) |
| パッケージ | プログラムと設定ファイルをまとめたインストール単位。Debianベースのシステムでは`dpkg`、Amazon Linux 2023では`rpm`が記録を管理する | [Linuxの基礎](./01-linux-basics.md#package-management) |

## 1. すべてはPID 1から始まる

カーネルが起動を終えると、1つのプログラムを実行します。その最初のプログラムのプロセスID（PID）は1で、現在のサーバー向けディストリビューションのほとんどでは**systemd**です（[systemd(1)](https://www.freedesktop.org/software/systemd/man/latest/systemd.html)）。systemdは、決められたディレクトリ群から**ユニット**と呼ばれる設定ファイルを読み込み、そこに記されたプログラムを実行します。

systemdにPIDを渡すと、そのプロセスのユニットを教えてくれます。

```text
$ systemctl status 131
● lab-clock.service - Lab: record the start time (lab-clock)
     Loaded: loaded (/etc/systemd/system/lab-clock.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:18:03 UTC; 1s ago
…
$ systemctl cat lab-clock.service
# /etc/systemd/system/lab-clock.service
[Unit]
Description=Lab: record the start time (lab-clock)

[Service]
ExecStart=/usr/local/bin/lab-clock lab-clock

[Install]
WantedBy=multi-user.target
```

- `ExecStart`は**何を**実行するかを示し、`WantedBy`はユニットが有効化された後に**いつ**実行するかを示します。
- **手がかり1**: `sleep`の正体は`lab-clock.service`です。`lab-clock`スクリプトは最後に自分自身を`sleep`に置き換えるため、名前だけでは分かりませんでした。

つまり、自動起動には必ず**2つの要素**があります。設定ファイル（ユニット）と、`ExecStart`が指す実行ファイルです。このドキュメントでは、両者を分けて見ていきます。

## 2. ユニットのディレクトリには優先順位がある

systemdはいくつかのディレクトリからユニットを探します。よく見かけるのは次の4つで、上にあるほど優先順位が高くなります（[systemd.unit(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html#Unit%20File%20Load%20Path)）。

| ディレクトリ | 主な用途 |
|---|---|
| `/etc/systemd/system` | 管理者が置くファイル |
| `/run/systemd/system` | 実行時に作成されるユニット。メモリ上にあるため、再起動すると消える |
| `/usr/local/lib/systemd/system` | 管理者が手動でインストールしたプログラム |
| `/usr/lib/systemd/system` | ディストリビューションのパッケージ |

`systemctl show -p UnitPath --value`を実行すると、完全な一覧が表示されます。これらの役割はあくまで**慣例**です。rootなら`/usr/lib`にもファイルを置けるため、ディレクトリだけではファイルの出所を証明できません。

この構造では、元のファイルに手を加えずに動作を変更する方法が2つあります。

- **上書き**: `/etc`に**同じ名前**のユニットを置きます。systemdはそのファイルだけを読み込み、`/usr/lib`にあるファイルは無視します。パッケージの更新で元のファイルが改善されても、その変更は反映されません。
- **拡張（ドロップイン）**: `name.service.d/`ディレクトリに`.conf`の断片を置きます。systemdは元のユニットを読み込んだ**後に**これを読み込むため、設定を追加したり変更したりできます。

![ユニットディレクトリの読み込み順を示す2つの例。上半分は上書き。systemdはsystemd-tmpfiles-clean.timerを/etc、/run、/usr/local/lib、/usr/libの順に探す。/etcに同じ名前のファイルがあるため、それだけが読み込まれ、/usr/libにある元のファイルは読み込まれない。下半分は拡張。systemd-tmpfiles-clean.serviceについて、systemdは最初に/usr/libの元のファイルを読み込み、その後に/etcのドロップインlab.confを読み込む。その結果、元のExecStartとドロップインのExecStartPostの両方が実行される。](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-2.svg)

ドロップインは設定を追加するだけではありません。kindノードのkubeletを見てみましょう。

```text
$ systemctl cat kubelet.service | grep -E '^# /|^Exec'
# /etc/systemd/system/kubelet.service
ExecStart=/usr/bin/kubelet
# /etc/systemd/system/kubelet.service.d/10-kubeadm.conf
ExecStart=
ExecStart=/usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS …
…
```

ドロップイン内の空の`ExecStart=`は、先に読み込まれたコマンドを**消去**し、次の行で新しいコマンドを設定します（[systemd.service(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#ExecStart=)）。ユニットファイルだけを開いていたら、実際に実行される内容を誤って読み取っていたでしょう。`systemctl cat`は、元のファイルとすべてのドロップインを、それぞれのパスとともに表示します。

今回の場面にあるユニットはどうでしょうか？

```text
$ systemctl show lab-clock.service -p FragmentPath -p DropInPaths
FragmentPath=/etc/systemd/system/lab-clock.service
DropInPaths=
```

**手がかり2**: 設定は管理者が使う`/etc`にあり、ドロップインはありません。確認すべき設定ファイルはこれだけです。

## 3. enableはリンクを作成する

これらのディレクトリにユニットファイルが置かれているだけでは、起動時に実行されません。**何かがそのユニットを呼び出す必要があります。**

起動時にsystemdは、`default.target`という目標を有効にします。通常、これは`multi-user.target`または`graphical.target`の別名で、`graphical.target`はさらに`multi-user.target`を呼び出します。systemdは、その目標が必要とするユニットを起動し、さらにそれらが必要とするユニットを起動します（[bootup(7)](https://www.freedesktop.org/software/systemd/man/latest/bootup.html)）。サーバーではよくある経路です。

![起動から実行ファイルまでの経路を上から下へ示す。PID 1であるsystemdが、起動目標の別名であるdefault.targetを有効にする。multi-user.targetはこの経路上にあり、直接、またはgraphical.targetを介して有効になる。multi-user.target.wantsディレクトリにはlab-clock.serviceへのリンクがあり、lab-manual.serviceへのリンクはない。systemdはリンク先のlab-clock.serviceユニットファイルを読み込み、そのExecStartから/usr/local/bin/lab-clockを実行する。lab-manual.serviceにはユニットファイルがあるが、呼び出すものがないため実行されない。](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-1.svg)

`systemctl enable`はユニットの`[Install]`セクションを読み込み、通常は`.wants/`ディレクトリにリンクを作成し、systemdに設定を再読み込みさせます。今すぐユニットを起動するわけではありません。一方、`start`は今すぐユニットを実行しますが、リンクは作成しません。

| コマンド | 今すぐ実行 | 次回起動時に実行 |
|---|---|---|
| `start` | はい | 変更なし（リンクがなければ、いいえ） |
| `enable` | いいえ | はい |
| `enable --now` | はい | はい |

ラボでは`lab-clock`を`enable --now`で起動し、`lab-manual`を`start`で起動してから、ノードを再起動しました。その後の状態は次のとおりです。

```text
$ systemctl is-enabled lab-clock.service lab-manual.service
enabled
disabled
$ ls -l /etc/systemd/system/multi-user.target.wants/
…
lrwxrwxrwx. 1 root root 37 Dec 26 09:18 lab-clock.service -> /etc/systemd/system/lab-clock.service
…
$ systemctl is-active lab-clock.service lab-manual.service
active
inactive
```

**手がかり3**: 今回の場面のプログラムを呼び出したのは、`multi-user.target.wants/`にある`lab-clock.service`へのリンクです。`lab-manual`にはリンクがないため、ユニットファイルが残っていても実行されません。

`systemctl is-enabled`の出力は、このリンクの有無として解釈してください（[systemctl(1)](https://www.freedesktop.org/software/systemd/man/257/systemctl.html)）。`disabled`は有効化するリンクがないことを意味します。`static`はユニットに`[Install]`セクションがなく、有効化できないことを意味します。**どちらも「実行されない」という意味ではありません。** タイマーやソケット、別のユニットから起動されることがあります。パッケージが`/usr/lib`の下に`.wants/`リンクを含めて配布することもあります。次のタイマーが`static`なのに起動時に有効になるのはそのためです。

```text
$ systemctl is-enabled systemd-tmpfiles-clean.timer
static
$ systemctl is-active systemd-tmpfiles-clean.timer
active
$ ls -l /usr/lib/systemd/system/timers.target.wants/
…
lrwxrwxrwx. 1 root root 31 Apr 13  2026 systemd-tmpfiles-clean.timer -> ../systemd-tmpfiles-clean.timer
```

## 4. スケジュールに従った実行: タイマーとcron

**タイマー**は「いつ」だけを保持するユニットです。時刻になると、同じ名前のサービス、または`Unit=`で指定された別のユニットを起動します（[systemd.timer(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)）。そのため、タイマーを見つけたら、もう1段階たどる必要があります。

```text
$ systemctl list-timers --all
NEXT                         LEFT LAST PASSED UNIT                         ACTIVATES
Sat 2026-12-26 09:33:03 UTC 14min -         - systemd-tmpfiles-clean.timer systemd-tmpfiles-clean.service
…
```

`UNIT`は実行時刻を示すタイマーです。タイマーが実行するものは、`ACTIVATES`にあるサービスで確認できます。

**cron**は、より古くからある方式です。cronプログラムは独自の設定ファイルを読み込み、実行時刻になると各コマンドを実行します。`/etc/crontab`、`/etc/cron.d/`、ユーザーごとのファイルを置くディレクトリ（Debianでは`/var/spool/cron/crontabs/`、[cron(8)](https://manpages.debian.org/trixie/cron/cron.8.en.html)、Amazon Linux 2023では`/var/spool/cron/`）を読み込みます。`/etc/cron.hourly`、`cron.daily`、`cron.weekly`、`cron.monthly`に置かれたスクリプトも、それぞれの間隔で実行されます。

systemdが認識するのは**cronという1つのサービスだけ**です。cron内のジョブはユニットではないため、`systemctl`の一覧には表示されません。ラボで古いノードと置き換えた**新しいノード**にcronをインストールし、毎分`sleep 45`を実行するジョブを`/etc/cron.d/lab-cron`に置いて、そのプロセスについて調べました。

```text
$ systemctl status 1426
● cron.service - Regular background program processing daemon
…
     CGroup: /system.slice/cron.service
             ├─1064 /usr/sbin/cron -f
             ├─1424 /usr/sbin/CRON -f
             └─1426 sleep 45
```

分かったのは`cron.service`までです。ジョブが記述されている`/etc/cron.d/lab-cron`はどこにも表示されません。cronサービスのファイルがすべて未変更のパッケージファイルであっても、これらのディレクトリに誰かが何を置いたかは別途確認する必要があります。

## 5. ユーザーユニットとlinger

自動起動を設定するのに管理者である必要はありません。ユーザーは自分のホームディレクトリにある`~/.config/systemd/user/`にユニットを置けます（管理者は全ユーザー向けのユニットを`/etc/systemd/user`に用意できます。[systemd.unit(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)）。そのユーザー専用の別のsystemdインスタンスが、そこにあるユニットを読み込みます（[user@.service(5)](https://www.freedesktop.org/software/systemd/man/latest/user@.service.html)）。

通常、これらのユニットはユーザーの**ログイン時**に起動し、そのユーザーの最後のログインセッションが終了すると停止します。**linger**を有効にすると、動作が変わります。有効な場合、ユーザーのsystemdインスタンスは起動時に開始し、ログアウト後も動き続けます（[loginctl(1)](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html)）。

![起動、ログイン、ログアウトを通る4本のタイムライン。systemdの有効なシステムサービスは起動時から動作する。タイマーで起動するサービスとcronジョブは、誰もログインしているかどうかにかかわらず、スケジュールされた時刻に動作する。lingerが無効なユーザーのユニットはログインからログアウトまでのみ動作する。lingerが有効なユーザーのユニットは起動時からログアウト後まで動作する。ユーザーユニットも有効化されている。](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-3.svg)

[ブログ記事の測定結果](https://blog.atomai.click/unpackaged-autostart-services/#survive)（韓国語）は図と一致しています。5台のサーバー（Amazon Linux 2023.12.20261219、systemd 252、2026年12月26日）を再起動したところ、lingerが有効なユーザーのサービスはログインなしで実行され、lingerが無効なユーザーのサービスはそのユーザーがログインした後にのみ実行されました。

特に指定しない限り、`systemctl`が答えるのは**システムユニットだけ**です。rootであっても、他のユーザーのユニットは一覧に含まれません。同じ新しいノードで`labuser`を作成し、`lab-user.service`を追加してlingerを有効にし、rootとして調べました。これは今回の場面のノードではないため、ここには`lab-clock`はありません。

```text
$ loginctl list-users
 UID USER    LINGER STATE
1000 labuser yes    lingering
…
$ systemctl list-unit-files 'lab-*'
UNIT FILE STATE PRESET

0 unit files listed.
$ ls /var/lib/systemd/linger
labuser
$ find /home -path '*/systemd/user/*' -name '*.service'
/home/labuser/.config/systemd/user/default.target.wants/lab-user.service
/home/labuser/.config/systemd/user/lab-user.service
```

`lingering`は、そのユーザーにログインセッションはないものの、lingerが有効なためユーザーのsystemdインスタンスが動いていることを意味します。`lab-user.service`は実行中なのに、ユニット一覧には何も表示されません。lingerディレクトリとホームディレクトリ内のファイルを調べて初めて見つかります。他のユーザーのsystemdに状態を問い合わせるのではなく、**ファイルを読んでください**。ブログの実験では、lingerが無効でログアウト中のユーザーについて`systemctl --user -M user@ status …`を実行しただけで、停止中のサービスが起動しました（[5台すべてのAmazon Linux 2023サーバーで確認](https://blog.atomai.click/unpackaged-autostart-services/#found)、韓国語）。

## 6. パッケージの記録で分かること、分からないこと

ファイルまでたどり着いたら、その出所を調べます。パッケージをインストールすると、**どのパスにファイルを配置したか**と、**内容のフィンガープリント**（ハッシュ）が記録されます。これを使って、次の2つの問いを調べられます。

| 問い | Debianベース | rpmベース |
|---|---|---|
| このファイルの所有パッケージは何か | `dpkg -S <path>` | `rpm -qf <path>` |
| パッケージのファイルは記録と一致しているか | `dpkg -V <package>` | `rpm -V <package>` |

各コマンドが見逃すものは異なります。所有パッケージを調べても**内容は確認されず**、内容のチェック対象は**記録にあるファイルだけ**です。

| ファイルに起きたこと | 所有パッケージを調べる（`-S`、`-qf`） | 内容を確認する（`-V`） |
|---|---|---|
| 変更なし | パッケージ名 | 何も表示されない |
| パッケージのファイルが**変更された** | パッケージ名（問題がないように見える） | **報告される** |
| 新しいファイルが**追加された** | **所有者なし** | 何も表示されない（問題がないように見える） |

ラボでは、パッケージに含まれる`systemd-tmpfiles-clean.service`にコメントを追加し、実行ファイル`systemd-tmpfiles`の末尾に空行を追加しました。`lab-clock.service`は新たに追加したファイルです。

```text
$ dpkg -S /usr/lib/systemd/system/systemd-tmpfiles-clean.service
systemd: /usr/lib/systemd/system/systemd-tmpfiles-clean.service
$ dpkg -S /etc/systemd/system/lab-clock.service
dpkg-query: no path found matching pattern /etc/systemd/system/lab-clock.service
$ dpkg -V | grep -v '^missing'
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
```

所有パッケージだけを調べると、変更されたファイルも問題がないように見えます。`-V`では`5`が表示されます（内容のフィンガープリントが異なることを示します）。追加された`lab-clock`は逆で、`-V`に行が表示されません。先頭の`journald.conf`は、イメージのビルド時にkindが編集したファイルです。

**手がかり4**: `lab-clock.service`はどのパッケージにも属していません。実行ファイル`/usr/local/bin/lab-clock`も同じ結果になります。

見落としをなくすには、両方の問いを確認する必要があります。`-V`が何も表示しないからといって、「自動起動エントリが追加されていない」という意味ではありません。ブログの実験（同じ5台のサーバーに自動起動エントリを12個配置）では、`rpm -Va`はパッケージファイルを変更した2個だけを報告し、追加された10個は報告しませんでした（[方式別の結果](https://blog.atomai.click/unpackaged-autostart-services/#results)、韓国語）。

### dpkgとrpmの違い

[ラボ](../labs/basics/07-systemd-autostart-file-origin-lab.md)では、これらの違いを確認できます（dpkg 1.22.22、rpm 4.16）。

| | dpkg | rpm |
|---|---|---|
| 比較するもの | 現在は内容のmd5フィンガープリントのみ（[dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html)） | サイズ、フィンガープリント、パーミッション、所有者、更新日時など（[rpm(8)](https://rpm.org/docs/4.20.x/man/rpm.8.html)、4.20のドキュメント） |
| パーミッションだけが変更されたファイル | 報告されない | `M`として報告される |
| 差異がある場合の終了コード | 0 | 1 |
| リンク経由で所有者を調べる場合（`/bin/bash`） | 見つからない。`realpath`で解決したパスを使って調べる | 見つかる |
| 内容チェックで表示されるパス | 記録されたパス | 記録されたパス。`/usr/lib/…`への変更が`/lib/…`として表示されることがあるため、比較する前にリンクを解決する |

### 記録そのものの限界

- **記録には人の情報がありません。** 分かるのは、どのパッケージがその場所にファイルを置いたかだけです。パッケージ経由で配置されていないファイルについては、「どのパッケージにも属さない」というのが答えのすべてです。
- **パッケージに属していることは、ファイルが安全である証明にはなりません。** パッケージの入手元が信頼できるかどうかは、別の問題です。
- **rootは記録も変更できます。** dpkgのフィンガープリントは`/var/lib/dpkg/info/`にあるテキストファイルです。dpkgのマニュアル自体も、このチェックをセキュリティ検証として扱わないよう述べています。サーバーが侵害された疑いがある場合は、[そのサーバーの回答を信頼しない方法](https://blog.atomai.click/unpackaged-autostart-services/#found)（韓国語）が必要です。

## 7. 設定ファイルと実行ファイルを別々に調べる理由

2つの要素の出所は異なる場合があります。一方だけ調べても、もう一方を見落とします。

![自動起動の2つの要素とそれぞれの出所。各ペアでは上の枠が設定ファイル、下の枠がそれによって実行されるファイル。1つ目はsystemd-tmpfiles-clean.serviceとsystemd-tmpfilesの両方がsystemdパッケージに属し、変更されていない。2つ目は同じサービスの設定は変更されていないが、実行ファイルの内容は変更されている例。設定だけを調べても見落とす。3つ目はパッケージに含まれないドロップインlab.confが、dashパッケージの通常のファイルである/bin/shを呼び出す例。実行ファイルだけを調べても見落とす。4つ目はkubelet.serviceとkubeletの両方がパッケージ外だが、kindノードイメージに含まれる通常のファイル。5つ目はlab-clock.serviceとlab-clockもどちらもパッケージ外で、ラボで人が追加したファイル。パッケージの記録では4つ目と5つ目を区別できない。](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-0.svg)

- **通常の設定が変更されたプログラムを呼び出す場合**（番号2）: ユニットだけを確認すると、何も問題がないように見えます。図では実行ファイルだけが変更されています。
- **パッケージ外の設定が通常のプログラムを呼び出す場合**（番号3）: シェル自体は通常のパッケージファイルですが、実際に何が起こるかは、その後に続くコマンドやスクリプトに記されています。

番号3の例は次のとおりです。

```text
$ cat /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
[Service]
ExecStartPost=/bin/sh -c 'echo "$(date -u +%%FT%%TZ) started by drop-in" >> /var/log/lab-clock.log'
$ dpkg -S /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
dpkg-query: no path found matching pattern /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
$ realpath /bin/sh
/usr/bin/dash
$ dpkg -S /usr/bin/dash
dash: /usr/bin/dash
```

`/bin/sh`だけを調べていたら、「パッケージ`dash`の通常ファイル」というところで調査を終えていたでしょう。`Exec…`の最初の語だけで止めず、**コマンドと、そのコマンドに渡されるファイル**も確認してください。

### パッケージ外だからといって悪意があるとは限らない

図の番号4と5では、同じ結果になります。パッケージの記録では、通常のkubeletと、誰かがたった今追加したファイルを**区別できません**。「パッケージに属さない」は断定ではなく、確認すべき事項を示すものです。通常のファイルの多くはパッケージ外にあります。

- ノードイメージ（AMI）のビルド時に直接コピーされたプログラム
- ユーザーデータ（サーバー起動時に渡されるスクリプト）や、それを実行するプログラムcloud-initによって初回起動時に作成されたサービス
- デプロイツールや管理者が`/usr/local`にインストールしたプログラム
- systemdが起動のたびに作成する`/run/systemd/generator`内のユニット

したがって、次に問うべきなのは「削除してよいか」ではなく、「**イメージ、ユーザーデータ、デプロイ記録のどれに、これを配置したと記されているか**」です。同じイメージから新たに起動したサーバーと比較すると、原因をすばやく絞り込めます。どれにも説明が見つからない場合は、[ブログ記事に記載された対応手順](https://blog.atomai.click/unpackaged-autostart-services/#found)（韓国語）に従ってください。

## 8. Kubernetesノードの場合

### kubeletもsystemdサービスである

ノードが起動すると、systemdがcontainerdとkubeletを起動し、kubeletがPodを起動します。kubeletは常時動作する必要があるため、何らかの仕組みで管理されていなければなりません。DEBやRPMからインストールした場合、[systemdが管理するよう設定されています](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/kubelet-integration/#the-kubelet-drop-in-file-for-systemd)。そのため、他のサービスと同じ方法でノード上のkubeletの設定を見つけられます。

```text
$ systemctl is-active kubelet.service
active
$ dpkg -S /etc/systemd/system/kubelet.service /usr/bin/kubelet
dpkg-query: no path found matching pattern /etc/systemd/system/kubelet.service
dpkg-query: no path found matching pattern /usr/bin/kubelet
```

これは正常に動作しているkubeletですが、どちらの要素も記録にありません。パッケージに属するかどうかは、**ノードの構築方法によって異なります。**

| ノード | kubeletのユニットと実行ファイル | 根拠 |
|---|---|---|
| kind v0.33.0（Kubernetes v1.37.0） | どちらもパッケージ外 | ラボの出力 |
| EKS 1.35向けAmazon Linux 2023 AMI | どちらもパッケージ外 | [ブログでの測定](https://blog.atomai.click/unpackaged-autostart-services/#normal)（1台のサーバーで、クラスターには未参加。バージョンは[テスト計画](https://blog.atomai.click/assets/data/unpackaged-autostart-services/plan.md)に記載。どちらも韓国語） |
| kubeadmの説明どおりにDEBまたはRPMをインストールしたノード | パッケージに属すると想定される | 公式ドキュメント。こちらでは未確認 |

「パッケージに属さないものはすべて削除する」というルールを適用すると、最初の2つではkubeletが削除されてしまいます。

Bottlerocketは構成が異なります。ルートファイルシステムは読み取り専用で、`/etc`はメモリ上にあります（[セキュリティ機能](https://github.com/bottlerocket-os/bottlerocket/blob/develop/SECURITY_FEATURES.md)）。そのため、このドキュメントにあるディレクトリやパッケージコマンドをそのまま使うことはできません。ブログ記事では[確認方法](https://blog.atomai.click/unpackaged-autostart-services/#check)（韓国語）を説明しています。

### コンテナには通常systemdがない

コンテナが起動すると、イメージで指定されたプログラムが直接PID 1になります。アプリケーションイメージには通常systemdが含まれておらず、含まれていてもPID 1として実行されなければユニットは読み込まれません。そのため、イメージ内の`.service`ファイルが自動的に起動することはありません。kindノードのように、意図的にsystemdをPID 1として実行するイメージは例外です。これはラボのPod内部の様子です。

```text
$ kubectl exec daemonset/lab-agent -- sh -c 'echo "PID 1: $(cat /proc/1/comm)"; command -v systemctl || echo "no systemctl"'
PID 1: sleep
no systemctl
```

反対方向にも落とし穴があります。コンテナ内で`systemctl`や`dpkg`を使って調べると、対象になるのはノードではなく**そのコンテナ**です。ノードの自動起動については、ノード上で調べてください。

### ノードを置き換えてもDaemonSetが戻ってくる理由

Podを起動した設定はノードのディスク上ではなく、**クラスターのAPIサーバー**にあります。ノードがクラスターに参加すると、DaemonSetは[そのノードにもPodを配置します](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/)。そのため、新しいノードに置き換えてもPodが戻ってきます。置き換え後に何が起きるかは、**自動起動の設定がどこに保存されているか**で決まります。

| 設定の場所 | ノードの再起動 | 新しいノードへの置き換え |
|---|---|---|
| ノードのディスク（`/etc`内のユニット、cron） | 再び実行される | 消える |
| ノードのディスク（static Podマニフェスト） | 再び起動する | 消える |
| ノードイメージ（AMI）内のサービス、またはユーザーデータが作成したサービス | 再び実行される | 再作成される |
| クラスター（DaemonSet、Deployment） | 再び起動する | DaemonSetも新しいノードで起動する |

これは、書き込み可能なディスクを持つ通常のLinuxノードについての説明です。ブログ記事では、Amazon Linux 2023で[1行目と3行目を測定](https://blog.atomai.click/unpackaged-autostart-services/#survive)（韓国語）しており、ラボでは最後の行にあるノードの置き換えを確認できます。ユーザーデータスクリプト自体は、デフォルトでは[初回起動時にのみ実行されます](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html)。再起動後に再び実行されるのは、そのスクリプトが作成したサービスです。

2行目の**static Pod**は、特殊な種類のPodです。kubeletはAPIサーバーを経由せず、ノード上のディレクトリから[マニフェストを直接読み込みます](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/)（kubeadmでは`/etc/kubernetes/manifests`）。このディレクトリはkubeletの設定に指定されているため、ここも自動起動用ディレクトリです。

ノード上で見慣れないコンテナを見つけたら、まず誰がそのPodを作成したのか確認します。

```text
$ kubectl get pods -A -o custom-columns='NAME:.metadata.name,OWNER:.metadata.ownerReferences[*].kind'
NAME                                                  OWNER
lab-agent-z9d5r                                       DaemonSet
…
coredns-559f6c778d-9wkbp                              ReplicaSet
…
etcd-autostart-lab-control-plane                      Node
…
```

- `DaemonSet`または`ReplicaSet`: クラスターの設定を確認します。
- `Node`: static Podです。そのノード上のマニフェストディレクトリを確認します。
- `<none>`: 現在、そのPodを管理するコントローラーがありません。多くの場合、誰かがPodを直接作成しています。

Podでなければ、Dockerやcontainerdを使って直接起動された可能性があるため、ノード上のユニットやスクリプトを調べ直してください。

実行中のプロセスの**動作**を監視するのは別のツールの役割で、[ランタイムセキュリティ](../security/08-runtime-security.md)で説明しています。監視とは別に、自動起動するよう設定されたものの一覧も必要です。

## 順を追った手順

見慣れないプログラムを最後までたどる手順は次のとおりです。

| 手順 | 問い | 確認する場所 |
|---|---|---|
| 1 | どのユニットが起動したか | `systemctl status <PID>` |
| 2 | そのユニットを呼び出すのは何か | `systemctl list-dependencies --reverse <unit>`、`systemctl list-timers --all`、手順1の`TriggeredBy:`行（タイマー、ソケット） |
| 3 | 実際に読み込まれた設定ファイルはどれか | `systemctl cat <unit>`: ユニットファイルとすべてのドロップイン |
| 4 | 実際に実行されるファイルはどれか | すべての`Exec…`行。シェルを呼び出す場合は、シェルに渡されるスクリプトも確認する |
| 5 | 手順3と4のファイルを配置したのは誰で、変更されていないか | ファイルごとに、所有者（`-S`、`-qf`）と内容（`-V`）を確認する |
| 6 | パッケージにない場合、どこから来たのか | イメージ、ユーザーデータ、デプロイ記録、担当者 |

最初の場面にあった`sleep infinity`について、同じ順番で答えると次のとおりです。

1. `lab-clock.service`
2. `multi-user.target.wants/`内のリンク
3. `/etc/systemd/system/lab-clock.service`
4. `/usr/local/bin/lab-clock`
5. どちらもパッケージ外
6. ラボの手順3で実行したコマンド

**答え**: ラボを実行した人がサービスを追加し、有効化しました。systemdとパッケージの記録で分かるのは手順5までです。最後の答えは、誰が何をしたかの記録から得られました。この場合、その記録はラボのドキュメントです。そのような記録がなければ、それが通常のものかどうかはまだ分かりません。

経路が分岐する場合もあります。手順1で、そのプログラム専用のサービスではなくcronサービスが見つかったら、cronの設定を調べます。`user@….service`の下にある場合は、そのユーザーのホームディレクトリを調べます。コンテナの場合は、[そのPodを作成したもの](#why-a-daemonset-comes-back-after-a-node-is-replaced)を調べます。Amazon Linux 2023では、cronジョブが`session-<number>.scope`として表示されることもあります（[pam_systemd(8)](https://www.freedesktop.org/software/systemd/man/latest/pam_systemd.html)）。ログインした人が実行したプログラムにも同じ名前が使われるため、人が実行したと結論づける前にcronの設定を確認してください。

この手順ですべてが見つかるわけではありません。このドキュメントでは扱わない自動起動場所もあります。`rc.local`、起動のたびに実行されるcloud-initの`per-boot`スクリプト、`at`ジョブ、シェルの起動ファイル（`/etc/profile.d`、`.bashrc`）、udevルールなどです。たとえば、`per-boot`スクリプトを逆にたどると、パッケージ由来の通常のサービスであるcloud-initに行き着きます。**ユニットが通常のものであっても、そのプログラムが読み込むディレクトリを確認してください。** [ブログ記事](https://blog.atomai.click/unpackaged-autostart-services/#check)（韓国語）では、多くの場所を一度に確認するスクリプトと、その限界を説明しています。

## 理解度チェック

サーバーの自動起動エントリを調べるために`rpm -Va`を実行しました。ユニットファイルやサービスプログラムについては何も表示されません。見慣れない自動起動エントリはないと報告できますか？

<details>
<summary>答えを見る</summary>

いいえ。`rpm -Va`が確認するのは、パッケージによってインストールされたファイルが記録と一致しているかどうかだけです。新たに追加されたユニットやスクリプトは記録にないため、出力にも表示されません。自動起動用ディレクトリにある各ファイルと、それらが呼び出す各実行ファイルについて、`rpm -qf`で所有者も調べてください。所有者がいないというだけで悪意があるとは限らないため、誰がそこに配置したのかを確認してください。

</details>

## 自分で試す

- [systemdの自動起動とファイルの出所に関するラボ](../labs/basics/07-systemd-autostart-file-origin-lab.md): kindノード内にサービスを追加して再起動し、変更されたファイルと追加されたファイルの確認結果を比較します。
- [クイズで出力を読み解く](../quizzes/basics/07-systemd-autostart-file-origin-quiz.md)
