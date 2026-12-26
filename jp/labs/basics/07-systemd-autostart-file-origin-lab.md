# systemdの自動起動とファイルの出所を調べるラボ

> **難易度**: 初級（手順6と8は中級）\
> **所要時間**: 30分（最初のイメージのダウンロード時間を除く）\
> **検証環境**: Docker Engine 25.0.16、kind v0.33.0（Kubernetes v1.37.0、Debian 13、systemd 257、dpkg 1.22.22）、Amazon Linux 2023コンテナ（rpm 4.16）、kubectl v1.36.2、Linux arm64\
> **最終更新日**: 2026年12月26日

## 学習目標

- 自動起動するプログラムの設定ファイルと実行ファイルを見つける。
- それぞれのファイルをどのパッケージが配置したのかを調べ、パッケージに属さない通常のファイルも確認する。
- サービスを追加し、ノードコンテナを再起動して、`enable`したものだけが再び実行されることを確かめる。
- パッケージファイルを**変更**した場合と新しいファイルを**追加**した場合に、`dpkg`と`rpm`が何を報告するかを比較する。
- ノードを置き換えたとき、何が消えて何が戻るかを確認する。
- （任意）cronジョブとユーザーユニットがシステムユニットの一覧に含まれないことを確かめる。

[systemdの自動起動とファイルの出所に関する原則](../../basics/07-systemd-autostart-file-origin.md)では、それぞれの結果が得られる理由を説明しています。

## このラボで変更しないもの

お使いのコンピューターのsystemdユニット、cron、パッケージは変更しません。変更はすべてラボ用コンテナ内で行い、最後にコンテナを削除します。通常使っている`~/.kube/config`にも触れません。

::: warning kindノードは特権コンテナです
コンテナ内でsystemdとkubeletを実行するため、kindは`--privileged`を指定してノードを起動します。特権コンテナ内のrootはホストのデバイスやカーネル設定にアクセスできるため、**分離は不十分です**。個人用コンピューターか使い捨てのVMを使い、ノード内では、このドキュメントにないコマンドや信頼できないプログラムを実行しないでください。

このドキュメント内の`systemctl`コマンドはすべて、`node`という関数を通じてコンテナ内で実行します。`node`を付け忘れると、コマンドは**お使いのコンピューター上で**実行されます。
:::

## 前提条件

- [ ] Dockerが起動していること、[kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0、およびkubectl v1.36以降
- [ ] bash。コマンドは**新しく開いた1つのターミナル**で、順番どおりに実行してください。コマンド間でシェル変数と関数を共有するため、途中でターミナルを切り替えないでください。新しいターミナルには専用の`KUBECONFIG`が設定されていないので、`kubectl`のコマンドは普段使っているクラスターに送信されます。
- [ ] インターネット接続

macOSまたはWindows上のDocker Desktopでは、このラボを実行していません。

**期待される出力に含まれる値について。** 時刻、Pod名、IPアドレス、コンテナIDは実行ごとに異なります。検証に使ったコンピューターの値が外部に漏れないよう、`boot_id`は`11111111-2222-4333-8444-555555555555`に置き換えています。パッケージのバージョンも、今後変わる可能性があります。

## ステップ0: 準備

コントロールプレーンノード1台とワーカーノード1台でクラスターを作成します。変更するのはワーカーノードだけです。

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/autostart-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
NODE_IMAGE=kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
WORKER=autostart-lab-worker
cat > "$LAB_DIR/kind.yaml" <<'EOF'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
EOF
kind create cluster --name autostart-lab --config "$LAB_DIR/kind.yaml" --image "$NODE_IMAGE" --wait 120s
kubectl wait --for=condition=Ready node --all --timeout=120s

# Run a command inside the worker node, never on your own computer.
node() { docker exec "$WORKER" "$@"; }

# Wait up to 60 seconds for a service in the worker node to become active.
wait_active() {
  for _ in $(seq 60); do
    node systemctl is-active --quiet "$1" 2>/dev/null && return 0
    sleep 1
  done
  echo "$1 is not active. Check: docker logs $WORKER" >&2
  return 1
}
```

最後の2行が次のようになったら続行します。

```text
node/autostart-lab-control-plane condition met
node/autostart-lab-worker condition met
```

## ステップ1: 自動起動のエントリーからファイルをたどる

ノードで最初に実行されたプログラムと、後で実行されるようスケジュールされたものを調べます。

```bash
node ps -p 1 -o pid,args
node realpath /sbin/init
node systemctl list-timers --all --no-pager
```

```text
    PID COMMAND
      1 /sbin/init
/usr/lib/systemd/systemd
NEXT                         LEFT LAST PASSED UNIT                         ACTIVATES
Sat 2026-12-26 09:32:25 UTC 14min -         - systemd-tmpfiles-clean.timer systemd-tmpfiles-clean.service

1 timers listed.
```

PID 1は`/sbin/init`です。リンクを解決すると、実体がsystemdだと分かります。時間になると、タイマー`systemd-tmpfiles-clean.timer`が同名のサービスを起動します（`ACTIVATES`）。

次に、ユニットを構成するファイルを調べます。

```bash
# Show which files a unit is made of: the unit file, its drop-ins, and the programs it starts.
parts() {
  node systemctl show "$1" -p FragmentPath -p DropInPaths --no-pager
  node systemctl show "$1" -p ExecStartPre -p ExecStart -p ExecStartPost --no-pager |
    sed -n 's/^\(Exec[A-Za-z]*\)=.*argv\[\]=\(.*\) ; ignore_errors=.*/\1: \2/p'
}
parts systemd-tmpfiles-clean.timer
echo ---
parts systemd-tmpfiles-clean.service
echo ---
parts kubelet.service
```

```text
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.timer
DropInPaths=
---
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.service
DropInPaths=
ExecStart: systemd-tmpfiles --clean
---
FragmentPath=/etc/systemd/system/kubelet.service
DropInPaths=/etc/systemd/system/kubelet.service.d/10-kubeadm.conf /etc/systemd/system/kubelet.service.d/11-kind.conf
ExecStartPre: /bin/sh -euc if [ -f /sys/fs/cgroup/cgroup.controllers ]; then /kind/bin/create-kubelet-cgroup-v2.sh; fi
ExecStartPre: /bin/sh -euc if [ ! -f /sys/fs/cgroup/cgroup.controllers ] && [ ! -d /sys/fs/cgroup/systemd/kubelet ]; then mkdir -p /sys/fs/cgroup/systemd/kubelet; fi
ExecStart: /usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS $KUBELET_KUBEADM_ARGS $KUBELET_EXTRA_ARGS
```

- `FragmentPath`は、systemdが実際に読み込んだユニットファイルです。クリーンアップ用のユニットは`/usr/lib`にあり、kubeletのユニットは`/etc`にあります。
- `DropInPaths`には、追加された設定フラグメントが列挙されています。kubeletには2つあります。
- `Exec…`の行は、ユニットが実行するコマンドです。kubeletのユニットはメインプログラムの前に、`/bin/sh`を通じて別のスクリプトも実行します。

`systemd-tmpfiles`のようにパスを指定せずに書かれたプログラムについては、フルパスを調べます。次に、kubeletの各`Exec…`行がどのファイルに記述されているかを確認します。

```bash
node sh -c 'command -v systemd-tmpfiles'
node systemctl cat kubelet.service --no-pager | grep -E '^# /|^Exec'
```

```text
/usr/bin/systemd-tmpfiles
# /etc/systemd/system/kubelet.service
ExecStart=/usr/bin/kubelet
# /etc/systemd/system/kubelet.service.d/10-kubeadm.conf
ExecStart=
ExecStart=/usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS $KUBELET_KUBEADM_ARGS $KUBELET_EXTRA_ARGS
# /etc/systemd/system/kubelet.service.d/11-kind.conf
ExecStartPre=/bin/sh -euc "if [ -f /sys/fs/cgroup/cgroup.controllers ]; then /kind/bin/create-kubelet-cgroup-v2.sh; fi"
ExecStartPre=/bin/sh -euc "if [ ! -f /sys/fs/cgroup/cgroup.controllers ] && [ ! -d /sys/fs/cgroup/systemd/kubelet ]; then mkdir -p /sys/fs/cgroup/systemd/kubelet; fi"
```

`#`で始まる行はファイルのパスです。`10-kubeadm.conf`は空の`ExecStart=`でユニットファイルのコマンドをクリアし、新しいコマンドを記述しています。また、`11-kind.conf`は最初に実行するスクリプトを追加しています。ユニットファイルだけを読んでも、どちらも分かりませんでした。

## ステップ2: どのパッケージが配置したのか？

kindノードはDebianをベースにしているため、`rpm`ではなく`dpkg`に問い合わせます。`-S`は、パスを所有するパッケージを探します。

```bash
node dpkg -S /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles
node dpkg -S /etc/systemd/system/kubelet.service
node dpkg -S /usr/bin/kubelet
```

```text
systemd: /usr/lib/systemd/system/systemd-tmpfiles-clean.service
systemd: /usr/bin/systemd-tmpfiles
dpkg-query: no path found matching pattern /etc/systemd/system/kubelet.service
dpkg-query: no path found matching pattern /usr/bin/kubelet
```

クリーンアップサービスでは、設定ファイルも実行ファイルも`systemd`パッケージに属します。**一方、kubeletについては、どちらのファイルもパッケージの記録にありません。** それでも、このノードの中核となるプログラムであり、これは正常です。kindはパッケージをインストールする代わりに、イメージのビルド時にファイルをコピーしました。「パッケージに含まれていない」ことは、悪意のあるものだという意味ではありません。**別の場所で、誰がそこに配置したのかを調べる必要がある**ということです。

### 問い合わせる前にパスを解決する

`dpkg -S`には注意点があります。

```bash
node dpkg -S /bin/bash
node realpath /bin/bash
node dpkg -S /usr/bin/bash
```

```text
dpkg-query: no path found matching pattern /bin/bash
/usr/bin/bash
bash: /usr/bin/bash
```

同じファイルなのに、`/bin/bash`で問い合わせても見つかりません。このディストリビューションでは`/bin`は`/usr/bin`へのリンクであり、dpkgは記録されているパスだけを検索します。**先に`realpath`で実際のパスを調べてから**問い合わせてください。

## ステップ3: サービスを追加して再起動する

時刻を記録するだけのスクリプトと、それを呼び出すサービスを2つ追加します。`lab-clock`は`enable`し、`lab-manual`は`start`だけします。

```bash
docker exec -i "$WORKER" sh -c 'cat > /usr/local/bin/lab-clock && chmod 755 /usr/local/bin/lab-clock' <<'EOF'
#!/bin/sh
# Harmless: append the time to a log file, then sleep.
echo "$(date -u +%FT%TZ) started by $1" >> /var/log/lab-clock.log
exec sleep infinity
EOF
for name in lab-clock lab-manual; do
  docker exec -i "$WORKER" sh -c "cat > /etc/systemd/system/$name.service" <<EOF
[Unit]
Description=Lab: record the start time ($name)

[Service]
ExecStart=/usr/local/bin/lab-clock $name

[Install]
WantedBy=multi-user.target
EOF
done
node systemctl daemon-reload
node systemctl enable --now lab-clock.service
node systemctl start lab-manual.service
node systemctl is-enabled lab-clock.service lab-manual.service
node ls -l /etc/systemd/system/multi-user.target.wants/
node cat /var/log/lab-clock.log
```

```text
Created symlink '/etc/systemd/system/multi-user.target.wants/lab-clock.service' → '/etc/systemd/system/lab-clock.service'.
enabled
disabled
total 0
lrwxrwxrwx. 1 root root 38 Aug 20 11:30 containerd.service -> /etc/systemd/system/containerd.service
lrwxrwxrwx. 1 root root 35 Aug 20 11:30 kubelet.service -> /etc/systemd/system/kubelet.service
lrwxrwxrwx. 1 root root 37 Dec 26 09:18 lab-clock.service -> /etc/systemd/system/lab-clock.service
lrwxrwxrwx. 1 root root 44 Aug 20 11:30 undo-mount-hacks.service -> /etc/systemd/system/undo-mount-hacks.service
2026-12-26T09:18:01Z started by lab-clock
2026-12-26T09:18:01Z started by lab-manual
```

今は両方とも実行中ですが、`multi-user.target.wants`ディレクトリにリンクが作られたのは`lab-clock`だけです。このリンクを作ったのが`enable`の処理です。

次に、ノードコンテナを再起動します。

```bash
boot_info() {
  echo "PID 1 started: $(node ps -p 1 -o lstart=)"
  echo "boot_id:       $(node cat /proc/sys/kernel/random/boot_id)"
}
boot_info
docker restart "$WORKER"
wait_active lab-clock.service
boot_info
node systemctl is-active lab-clock.service lab-manual.service
node cat /var/log/lab-clock.log
```

```text
PID 1 started: Sat Dec 26 09:17:24 2026
boot_id:       11111111-2222-4333-8444-555555555555
autostart-lab-worker
PID 1 started: Sat Dec 26 09:18:02 2026
boot_id:       11111111-2222-4333-8444-555555555555
active
inactive
2026-12-26T09:18:01Z started by lab-clock
2026-12-26T09:18:01Z started by lab-manual
2026-12-26T09:18:03Z started by lab-clock
```

再び実行されたのは`lab-clock`だけです。ログの3行目がその証拠です。`lab-manual`のファイルは残っていますが、起動するリンクがないため、状態は`inactive`です。

### 実行中のプログラムからさかのぼる

ここまでは、すでにサービス名が分かっていました。実際には、まず**見慣れないプログラム**を見つけることになります。プロセス一覧に`sleep infinity`が表示されたとします。何が起動したのでしょうか？ PIDを指定して`systemctl status`を実行すると、そのプロセスがどのユニットに属しているか分かります。

```bash
node ps -eo pid,ppid,lstart,args | grep -E 'PID|[s]leep infinity'
PID=$(node ps -eo pid,args | awk '/[s]leep infinity/ {print $1; exit}')
node systemctl status "$PID" --no-pager --lines=0
echo ---
node systemctl list-dependencies --reverse --no-pager lab-clock.service
echo ---
node systemctl cat lab-clock.service --no-pager
```

PIDやメモリなどの値は実行ごとに異なります。

```text
    PID    PPID                  STARTED COMMAND
    131       1 Sat Dec 26 09:18:02 2026 sleep infinity
● lab-clock.service - Lab: record the start time (lab-clock)
     Loaded: loaded (/etc/systemd/system/lab-clock.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:18:03 UTC; 1s ago
 Invocation: c72a4e1131e94e2f85fb7200f21825f3
   Main PID: 131 (sleep)
      Tasks: 1 (limit: 22769)
     Memory: 176K (peak: 1.7M)
        CPU: 6ms
     CGroup: /system.slice/lab-clock.service
             └─131 sleep infinity
---
lab-clock.service
● └─multi-user.target
●   └─graphical.target
---
# /etc/systemd/system/lab-clock.service
[Unit]
Description=Lab: record the start time (lab-clock)

[Service]
ExecStart=/usr/local/bin/lab-clock lab-clock

[Install]
WantedBy=multi-user.target
```

1. プロセス名は`sleep`ですが、ユニット名は`lab-clock.service`です。スクリプトの最後で`exec sleep`を実行して自身を置き換えたため、名前だけでは分かりません。
2. このユニットを呼び出すのは`multi-user.target`で、さらにそのユニットは`graphical.target`によって呼び出されます。このノードでは`default.target`が`graphical.target`なので、どちらも起動時にアクティブになります。
3. ユニットファイルを読むと、実際の実行ファイルが`/usr/local/bin/lab-clock`だと分かります。

設定ファイルと実行ファイルの両方を見つけました。ステップ4では、この2つのファイルがどこから来たのかを調べます。

### コンテナの再起動はサーバーの再起動ではない

再起動直後の出力では、PID 1の開始時刻は変わりましたが、**`boot_id`は変わっていません**。コンテナを再起動するとsystemdは最初から実行されますが、カーネルは再起動しないためです。

| | ノードコンテナの再起動 | サーバーの再起動 |
|---|---|---|
| systemd（PID 1）がユニットを読み込み、再び起動する | はい | はい |
| ファームウェア、ブートローダー、カーネル、initramfs | スキップ | 実行 |
| `boot_id` | 同じ | 新しい値 |

このラボで確認できるのは最初の行だけです。サーバーでは`boot_id`を使って、再起動後に何かが再び実行されたかを判断できます。ここでは判断できません。

## ステップ4: パッケージの検査で追加ファイルが見つかるか？

各ファイルについて、**どのパッケージが配置したのか**、そして**内容が現在も同じか**という2つの点を調べる関数を定義します。

```bash
# Ask two questions about each file: which package put it here, and is the content still the same?
origin() {
  docker exec -i "$WORKER" bash -s -- "$@" <<'EOF'
for path in "$@"; do
  real=$(realpath "$path")
  if owner=$(dpkg -S "$real" 2>/dev/null); then
    package=${owner%%: *}
    if dpkg -V "$package" | grep -q "^..5.* $real\$"; then state=CHANGED; else state="no change found"; fi
    echo "$path -> package $package, $state"
  else
    echo "$path -> no package"
  fi
done
EOF
}
origin /etc/systemd/system/lab-clock.service /usr/local/bin/lab-clock
origin /etc/systemd/system/kubelet.service /usr/bin/kubelet
origin /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles
```

```text
/etc/systemd/system/lab-clock.service -> no package
/usr/local/bin/lab-clock -> no package
/etc/systemd/system/kubelet.service -> no package
/usr/bin/kubelet -> no package
/usr/lib/systemd/system/systemd-tmpfiles-clean.service -> package systemd, no change found
/usr/bin/systemd-tmpfiles -> package systemd, no change found
```

`lab-clock`とkubeletに対する結果は**同じ**です。一方はたった今追加したもの、もう一方はイメージに含まれていた通常のプログラムです。パッケージの記録からは区別できません。

`dpkg -V`は、インストールされたすべてのパッケージのファイルと記録を照合します。追加したサービスは検査結果に表示されるでしょうか？

```bash
# "missing" lines are files this slim image left out on purpose, such as manuals.
node dpkg -V > "$LAB_DIR/verify.txt"
echo "exit code: $?"
grep -c '^missing' "$LAB_DIR/verify.txt"
grep -v '^missing' "$LAB_DIR/verify.txt"
grep -c lab-clock "$LAB_DIR/verify.txt"
```

```text
exit code: 0
5446
??5?????? c /etc/systemd/journald.conf
0
```

- 最後の`0`は、`lab-clock`を含む行の数です。**新しく追加したファイルは、検査結果にまったく表示されません。**
- 5,446行の`missing`は、このイメージが容量節約のために省略しているマニュアル、翻訳などのファイルです。このイメージでは通常のため、後の手順では除外します。一般的なサーバーでは、`missing`は存在するはずのファイルがなくなっていることを意味するので、除外せず調査してください。
- `journald.conf`の`5`は、ファイル内容のフィンガープリントが記録と異なることを意味し、`c`はパッケージが設定ファイルとして登録したファイルであることを示します。イメージのビルド時にkindが編集しているため、これも正常です。
- 差異があるのに、**終了コードは0です**。スクリプトでは`dpkg -V`の終了コードを当てにしないでください。

## ステップ5: パッケージのファイルを変更するとどうなるか？

今度は逆に、パッケージがインストールしたファイルに手を加えます。サービスのユニットファイルにコメントを追加し、実行ファイルに空行を追加し、タイマーファイルのパーミッションだけを変更します。どの変更も動作には影響しません。

```bash
node sh -c 'echo "# edited in the lab" >> /usr/lib/systemd/system/systemd-tmpfiles-clean.service'
node sh -c 'echo >> /usr/bin/systemd-tmpfiles'
node chmod 600 /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
node dpkg -V systemd | grep -v '^missing'
origin /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles \
  /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
```

```text
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
/usr/lib/systemd/system/systemd-tmpfiles-clean.service -> package systemd, CHANGED
/usr/bin/systemd-tmpfiles -> package systemd, CHANGED
/usr/lib/systemd/system/systemd-tmpfiles-clean.timer -> package systemd, no change found
```

内容を変更した2つのファイルは表示されます。**パーミッションを変更したタイマーは表示されません。** `?`は検査が行われなかったことを意味します。現在、dpkgが比較するのはファイル内容のフィンガープリント（md5）だけです。

### ファイルを変更せずに動作を変える: 拡張と上書き

パッケージのファイルに触れなくても、動作を変更できます。`/etc`にドロップインを置き、タイマーのユニットファイルを`/etc`にコピーします。

```bash
node mkdir /etc/systemd/system/systemd-tmpfiles-clean.service.d
docker exec -i "$WORKER" sh -c 'cat > /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf' <<'EOF'
[Service]
ExecStartPost=/bin/sh -c 'echo "$(date -u +%%FT%%TZ) started by drop-in" >> /var/log/lab-clock.log'
EOF
node cp /usr/lib/systemd/system/systemd-tmpfiles-clean.timer /etc/systemd/system/
node systemctl daemon-reload
parts systemd-tmpfiles-clean.timer
echo ---
parts systemd-tmpfiles-clean.service
echo ---
node systemctl start systemd-tmpfiles-clean.service
node tail -n 1 /var/log/lab-clock.log
node dpkg -V systemd | grep -v '^missing'
```

```text
FragmentPath=/etc/systemd/system/systemd-tmpfiles-clean.timer
DropInPaths=
---
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.service
DropInPaths=/etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
ExecStart: systemd-tmpfiles --clean
ExecStartPost: /bin/sh -c echo "$(date -u +%FT%TZ) started by drop-in" >> /var/log/lab-clock.log
---
2026-12-26T09:18:08Z started by drop-in
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
```

- タイマーの`FragmentPath`は`/etc`に移りました。`/usr/lib`にある元のファイルは、もう読み込まれません。
- サービスは引き続き`/usr/lib`のユニットファイルを使いますが、ドロップインで追加した`ExecStartPost`は実際に実行されました。
- `dpkg -V`の出力は**変更前と同じ**です。どちらのファイルも新規追加だからです。

systemdに問い合わせれば、これらの変更を確認できます。

```bash
node systemd-delta --no-pager --diff=false systemd/system | grep tmpfiles-clean
origin /etc/systemd/system/systemd-tmpfiles-clean.timer \
  /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf /bin/sh
```

```text
[OVERRIDDEN] /etc/systemd/system/systemd-tmpfiles-clean.timer → /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
[EXTENDED]   /usr/lib/systemd/system/systemd-tmpfiles-clean.service → /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
/etc/systemd/system/systemd-tmpfiles-clean.timer -> no package
/etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf -> no package
/bin/sh -> package dash, no change found
```

`[OVERRIDDEN]`は隠されたファイル、`[EXTENDED]`は追加されたフラグメントを示します。最後の行にも注目してください。ドロップインが呼び出す最初のプログラム`/bin/sh`は、`dash`パッケージに含まれる通常のファイルです。**実行ファイルだけを調べていたら、「問題なし」という結果になっていたでしょう。** 設定ファイルと、シェルに渡される内容も確認する必要があります。

## ステップ6: ノードを置き換えるとどうなるか？

DaemonSetを起動し、その中にsystemdがあるか確認します。

```bash
kubectl apply -f - <<'EOF'
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: lab-agent
spec:
  selector:
    matchLabels: {app: lab-agent}
  template:
    metadata:
      labels: {app: lab-agent}
    spec:
      terminationGracePeriodSeconds: 1
      containers:
        - name: agent
          image: public.ecr.aws/docker/library/debian:trixie-slim
          command: ["sleep", "infinity"]
EOF
kubectl rollout status daemonset/lab-agent --timeout=120s
kubectl exec daemonset/lab-agent -- sh -c 'echo "PID 1: $(cat /proc/1/comm)"; command -v systemctl || echo "no systemctl"'
kubectl get pods -l app=lab-agent -o wide
```

これで期待される出力は終わりです。

```text
daemon set "lab-agent" successfully rolled out
PID 1: sleep
no systemctl
NAME              READY   STATUS    RESTARTS   AGE   IP           NODE                   NOMINATED NODE   READINESS GATES
lab-agent-zw6bw   1/1     Running   0          4s    10.244.1.2   autostart-lab-worker   <none>           <none>
```

このコンテナのPID 1はsystemdではなく`sleep`です。ノードで使った方法では、このPodを誰が起動したかは分かりません。起動設定はノード上のファイルではなく、クラスター内のDaemonSetです。

次に、ワーカーノードを破棄し、同じイメージから新しいノードを作成して、クラスターに参加させます。実際のクラスターでは、ノードグループやオートスケーラーがこれを行います。`docker run`のオプションは、kindがノードを作成するときに使うものに合わせています。これはkindの公式機能ではないため、他のバージョンでは動作しない可能性があります。

```bash
kubectl delete node "$WORKER"
docker rm -f -v "$WORKER"

WORKER=autostart-lab-worker2
docker run -d --name "$WORKER" --hostname "$WORKER" \
  --label io.x-k8s.kind.cluster=autostart-lab --label io.x-k8s.kind.role=worker \
  --privileged --security-opt seccomp=unconfined --security-opt apparmor=unconfined \
  --cgroupns=private --network kind --tmpfs /tmp --tmpfs /run --volume /var \
  --volume /lib/modules:/lib/modules:ro "$NODE_IMAGE"
wait_active containerd.service

JOIN=$(docker exec autostart-lab-control-plane kubeadm token create --print-join-command)
node $JOIN --ignore-preflight-errors=all > "$LAB_DIR/join.log" 2>&1
kubectl wait --for=create "node/$WORKER" --timeout=60s
kubectl wait --for=condition=Ready "node/$WORKER" --timeout=120s
kubectl rollout status daemonset/lab-agent --timeout=120s
```

期待される出力で確認する行は次のとおりです。

```text
node/autostart-lab-worker2 condition met
node/autostart-lab-worker2 condition met
daemon set "lab-agent" successfully rolled out
```

新しいノードの状態を確認します。

```bash
kubectl get pods -l app=lab-agent -o wide --field-selector "spec.nodeName=$WORKER"
node ls /etc/systemd/system/lab-clock.service /usr/local/bin/lab-clock
node systemctl is-active kubelet.service
```

```text
NAME              READY   STATUS    RESTARTS   AGE   IP           NODE                    NOMINATED NODE   READINESS GATES
lab-agent-z9d5r   1/1     Running   0          4s    10.244.2.2   autostart-lab-worker2   <none>           <none>
ls: cannot access '/etc/systemd/system/lab-clock.service': No such file or directory
ls: cannot access '/usr/local/bin/lab-clock': No such file or directory
active
```

| | 新しいノードでの状態 | 理由 |
|---|---|---|
| `lab-clock` | なくなった | 古いノードのディスクにしか存在しなかった |
| `kubelet` | ある | ノードイメージに含まれている |
| `lab-agent` Pod | 再び実行中 | クラスターに保存されたDaemonSetが、新しいノード上にも作成した |

**ノードの置き換え後に戻ってくるのは、設定がノードの外にあるものです。**

## ステップ7: rpmにも同じことを尋ねる

Amazon Linux 2023など、rpmを使うサーバーでは、コマンドと結果が少し異なります。パッケージの検査にsystemdは不要なので、今度は**特権なし**の通常のコンテナを使います。cronを含む`cronie`パッケージをインストールし、問い合わせます。

```bash
docker run -d --name autostart-lab-rpm public.ecr.aws/amazonlinux/amazonlinux:2023 sleep infinity
rpm_box() { docker exec autostart-lab-rpm "$@"; }
rpm_box dnf -q -y install cronie > "$LAB_DIR/dnf.log" 2>&1
UNIT=/usr/lib/systemd/system/crond.service
rpm_box rpm -qf "$UNIT" /usr/sbin/crond /bin/bash
rpm_box rpm -V cronie
echo "exit code: $?"
```

コンテナIDに続く、期待される出力は次のとおりです。

```text
cronie-1.5.7-1.amzn2023.0.2.aarch64
cronie-1.5.7-1.amzn2023.0.2.aarch64
bash-5.2.15-1.amzn2023.0.2.aarch64
exit code: 0
```

`/bin/bash`も含め、3つすべてのパスについてrpmから回答がありました。問題がなければ、`rpm -V`は何も表示しません。

ユニットファイルの内容を変更し、実行ファイルのパーミッションだけを変更し、新しいユニットを追加します。

```bash
rpm_box sh -c "echo '# edited in the lab' >> $UNIT"
rpm_box chmod 600 /usr/sbin/crond
rpm_box sh -c 'echo "# added in the lab" > /usr/lib/systemd/system/lab-clock.service'
rpm_box rpm -V cronie
echo "exit code: $?"
rpm_box rpm -qf /usr/lib/systemd/system/lab-clock.service
```

```text
S.5....T.    /lib/systemd/system/crond.service
.M.......    /usr/sbin/crond
exit code: 1
file /usr/lib/systemd/system/lab-clock.service is not owned by any package
```

`/usr/lib/systemd/system/crond.service`を編集しましたが、出力では`/lib/systemd/system/crond.service`となっています。`rpm -V`は**パッケージに記録されたパス**を表示します。この場合、`/lib`は`/usr/lib`へのリンクです。出力でパスを探すときは、照合する両方のパスのリンクを解決してください。

| | dpkg（ステップ4と5） | rpm（ステップ7） |
|---|---|---|
| 新たに追加したファイル | 検査対象に含まれない | 検査対象に含まれない |
| 内容を変更したファイル | `5`で表示 | `S`（サイズ）、`5`（フィンガープリント）、`T`（時刻）で表示 |
| パーミッションだけを変更したファイル | 表示されない | `M`で表示 |
| 差異がある場合の終了コード | 0 | 1 |
| 所有パッケージの問い合わせ | `dpkg -S`（パスを解決してから） | `rpm -qf` |

最初の行は、どちらのツールでも同じです。**`-V`では記録にないファイルを見つけられません。各ファイルの所有者を問い合わせる必要があります。**

## ステップ8: cronとユーザーユニット（任意）

これまでの例はすべてシステムユニットでした。次に、ユニット一覧だけを見ていると見落とすものを2つ作成します。kindノードにはcronがなく、ログインマネージャー（`systemd-logind`）も実行されていないため、ステップ6で作成した新しいノードにインストールして起動します。

まずはcronです。毎分`sleep 45`を実行するジョブを追加し、そのプロセスのユニットを調べます。

```bash
node sh -c 'apt-get -qq update && DEBIAN_FRONTEND=noninteractive apt-get -qq install -y --no-install-recommends cron libpam-systemd' > "$LAB_DIR/apt.log" 2>&1
node systemctl start cron.service systemd-logind.service
echo '* * * * * root exec sleep 45' | docker exec -i "$WORKER" sh -c 'cat > /etc/cron.d/lab-cron'
# cron runs this job at the start of every minute, so wait up to 90 seconds.
for _ in $(seq 90); do PID=$(node pgrep -xf 'sleep 45') && break; sleep 1; done
node systemctl status "$PID" --no-pager --lines=0
echo ---
node dpkg -S /usr/sbin/cron
node dpkg -S /etc/cron.d/lab-cron
```

```text
● cron.service - Regular background program processing daemon
     Loaded: loaded (/usr/lib/systemd/system/cron.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:19:00 UTC; 1min 1s ago
 Invocation: 4128ded07a974543acf079aa30af30cd
       Docs: man:cron(8)
   Main PID: 1064 (cron)
      Tasks: 3 (limit: 22769)
     Memory: 1M (peak: 1.7M)
        CPU: 12ms
     CGroup: /system.slice/cron.service
             ├─1064 /usr/sbin/cron -f
             ├─1424 /usr/sbin/CRON -f
             └─1426 sleep 45
---
cron: /usr/sbin/cron
dpkg-query: no path found matching pattern /etc/cron.d/lab-cron
```

ユニットは`cron.service`で、`cron`パッケージに含まれる通常のプログラムです。しかし、`sleep 45`が記述されているのは**パッケージに含まれない`/etc/cron.d/lab-cron`です**。ユニットを調べるだけでは見つかりません。

次は、一般ユーザーに属するユニットです。`labuser`を作成し、ホームディレクトリにユニットと有効化用リンクを置きます。これは`systemctl --user enable`が行うことを手作業で再現します。その後、lingerを有効にします。

```bash
node useradd -m labuser
node mkdir -p /home/labuser/.config/systemd/user/default.target.wants
docker exec -i "$WORKER" sh -c 'cat > /home/labuser/.config/systemd/user/lab-user.service' <<'EOF'
[Unit]
Description=Lab: a user service

[Service]
ExecStart=/usr/bin/sleep infinity

[Install]
WantedBy=default.target
EOF
node ln -s ../lab-user.service /home/labuser/.config/systemd/user/default.target.wants/
echo "linger off: $(node pgrep -u labuser -xf '/usr/bin/sleep infinity' || echo 'not running')"
node loginctl enable-linger labuser
for _ in $(seq 30); do PID=$(node pgrep -u labuser -xf '/usr/bin/sleep infinity') && break; sleep 1; done
echo "linger on:  running, PID $PID"
node loginctl list-users --no-pager
echo ---
node systemctl status "$PID" --no-pager --lines=0
echo ---
node systemctl list-unit-files --no-pager 'lab-*'
node ls /var/lib/systemd/linger
node find /home -path '*/systemd/user/*' -name '*.service'
```

```text
linger off: not running
linger on:  running, PID 1506
 UID USER    LINGER STATE
1000 labuser yes    lingering

1 users listed.
---
● user@1000.service - User Manager for UID 1000
     Loaded: loaded (/usr/lib/systemd/system/user@.service; static)
    Drop-In: /usr/lib/systemd/system/user@.service.d
             └─10-login-barrier.conf
     Active: active (running) since Sat 2026-12-26 09:20:02 UTC; 1s ago
 Invocation: dd3e90297176417696158c6bb4ebbedc
       Docs: man:user@.service(5)
   Main PID: 1493 (systemd)
     Status: "Ready."
      Tasks: 3
     Memory: 4.5M (peak: 8.5M)
        CPU: 43ms
     CGroup: /user.slice/user-1000.slice/user@1000.service
             ├─app.slice
             │ └─lab-user.service
             │   └─1506 /usr/bin/sleep infinity
             └─init.scope
               ├─1493 /usr/lib/systemd/systemd --user
               └─1495 "(sd-pam)"
---
UNIT FILE STATE PRESET

0 unit files listed.
labuser
/home/labuser/.config/systemd/user/default.target.wants/lab-user.service
/home/labuser/.config/systemd/user/lab-user.service
```

- lingerを有効にすると、ログインしていなくてもサービスが起動しました。`STATE`の`lingering`は、ユーザーにログインセッションがなく、lingerによってのみ存在している状態を意味します。lingerを有効にすると、そのユーザーのsystemdがすぐに起動し、次回の起動時からはブート時に起動します。
- `systemctl status`で確認できるのは`user@1000.service`までです。`CGroup`の下に`lab-user.service`が表示されています。
- rootとして問い合わせても、`lab-*`ユニットは**0件**でした。他のユーザーのユニットはシステムユニットの一覧には含まれません。最後の2つのコマンドのように、lingerディレクトリとホームディレクトリ内のファイルを調べて見つけます。

## クリーンアップ

このラボで作成したクラスター、コンテナ、ファイルだけを削除します。追加したノードにはkindのラベルが付いているため、クラスターとともに削除されます。

```bash
kind delete cluster --name autostart-lab
docker rm -f -v autostart-lab-rpm
rm -f -- "${LAB_DIR:?}"/{kubeconfig,kind.yaml,verify.txt,join.log,dnf.log,apt.log}
rmdir -- "${LAB_DIR:?}"
unset KUBECONFIG LAB_DIR NODE_IMAGE WORKER PID JOIN UNIT
unset -f node wait_active parts boot_info origin rpm_box
docker ps -a --filter name=autostart-lab --format '{{.Names}}'
```

```text
Deleting cluster "autostart-lab" ...
Deleted nodes: ["autostart-lab-worker2" "autostart-lab-control-plane"]
autostart-lab-rpm
```

最後の`docker ps`は、**残っている**ラボ用コンテナの名前を表示します。クリーンアップが成功すれば、何も追加表示されません。このターミナルは閉じてかまいません。kindノード、DebianとAmazon Linuxのイメージ、`kind` Dockerネットワークは、他の作業で使われている可能性があるため削除していません。イメージが不要であれば、`docker image ls`で確認して、自分で削除してください。

## 結果をまとめる

自分の結果を使って空欄を埋めてください。

| ファイル | パッケージ | `dpkg -V`に表示されるか？ | 再起動後に実行されるか？ |
|---|---|---|---|
| `kubelet.service`と`/usr/bin/kubelet` | | | |
| `lab-clock.service`とそのスクリプト | | | |
| `lab-manual.service` | | | |
| コメントを追加した`systemd-tmpfiles-clean.service` | | | （タイマーから呼び出される） |
| ドロップイン`lab.conf` | | | （サービス実行時） |

<details>
<summary>回答例を表示</summary>

| ファイル | パッケージ | `dpkg -V`に表示されるか？ | 再起動後に実行されるか？ |
|---|---|---|---|
| `kubelet.service`と`/usr/bin/kubelet` | なし（kindイメージ由来） | いいえ | はい |
| `lab-clock.service`とそのスクリプト | なし（自分で追加した） | いいえ | はい |
| `lab-manual.service` | なし（自分で追加した） | いいえ | いいえ |
| コメントを追加した`systemd-tmpfiles-clean.service` | `systemd` | はい | （タイマーから呼び出される） |
| ドロップイン`lab.conf` | なし（自分で追加した） | いいえ | （サービス実行時） |

</details>

## 検証範囲

2026年12月26日、このドキュメントの22個の`bash`ブロックを抽出し、上記の環境で最初から最後まで変更せずに実行して、出力を転記しました。置き換えた値は`boot_id`だけです。x86_64、macOS、Windowsではラボを実行していません。

ステップ8で示すのは、lingerを有効にした時点だけです。[ブログ記事の測定結果](https://blog.atomai.click/unpackaged-autostart-services/#survive)（韓国語）では、サーバーの実際の再起動、ログイン、ログアウトを調べています。

## 次のステップ

- [systemdの自動起動とファイルの出所に関する原則のクイズ](../../quizzes/basics/07-systemd-autostart-file-origin-quiz.md)
- 自分のサーバーを検査するスクリプトと、見覚えのないエントリーを削除する前にすべきことについては、ブログ記事の[確認方法](https://blog.atomai.click/unpackaged-autostart-services/#check)と[対応の手順](https://blog.atomai.click/unpackaged-autostart-services/#found)（韓国語）を参照してください。
