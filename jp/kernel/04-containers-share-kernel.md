# カーネルを共有するコンテナ

> **re:Invent 2026 シリーズ · 第1回**\
> **テスト環境**: Amazon Linux 2023（kernel 6.18.35, aarch64）、Docker Engine 25.0.16、cgroup v2\
> **最終更新日**: 2026年12月20日

AIエージェントがコードを書き、それを実行しなければならないとき、よくある答えは「コンテナで実行するから大丈夫」です。本当にそうでしょうか。このページでは、1台のホストで異なるディストリビューションのコンテナを2つ起動し、**それぞれが専有するものと共有するもの**を測定します。

結論を先に言うと、2つのコンテナはファイルシステム、プロセス一覧、ネットワークを別々に持ちますが、**1つのカーネルを共有して使います。** Seccompとcgroupsは、そのカーネルに至る経路を制限し、コンテナがカーネルをどれだけ使えるかに上限を設けます。コンテナに独自のカーネルを与えるわけではありません。

[コンテナを支えるカーネル機能](./01-container-primitives.md)では、namespace、cgroups、seccompについて説明しています。[catがファイルを読むときにカーネルが行うこと](./00-cat-system-calls.md)では、ユーザーモードとカーネルモードの境界を越えてシステムコールを追跡しています。このページでは、どちらも繰り返しません。ここで問うのは、これらの機能をすべて適用したあとも、コンテナが共有しているものは何か、ということです。

## テスト環境

| 項目 | 値 |
|---|---|
| ホスト | Amazon Linux 2023.12.20260622、kernel `6.18.35-68.127.amzn2023.aarch64` |
| ランタイム | Docker Engine 25.0.16、runc、cgroup v2、組み込みのseccompプロファイル |
| コンテナ | `python:3.12-alpine`（Alpine Linux v3.25）、`python:3.12-slim-bookworm`（Debian 12） |
| 測定日 | 2026年12月20日（UTC） |

ホストでDockerを利用できたため、測定には`unshare`や`nsenter`ではなくDockerを使いました。すべてのコマンドはこのホスト上だけで実行し、AWSリソースは作成していません。以下の出力は、編集せずに実行結果をそのまま掲載しています。測定スクリプトと生の出力は[サンプルディレクトリ](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/shared-kernel/README.md)にあります。コンテナID、PID、namespace番号、boot IDは実行ごとに変わります。

異なるディストリビューションのコンテナを2つ起動します。

```bash
docker run -d --name ep01-alpine python:3.12-alpine sleep 3600
docker run -d --name ep01-debian python:3.12-slim-bookworm sleep 3600
```

## 測定1：3つのディストリビューション、1つのカーネル

ホストと両方のコンテナで同じ3つのコマンドを実行します。ディストリビューション名、カーネルリリース、boot IDが表示されます。

```text
$ grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id
PRETTY_NAME="Amazon Linux 2023.12.20260622"
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570

$ docker exec ep01-alpine sh -c 'grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
PRETTY_NAME="Alpine Linux v3.25"
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570

$ docker exec ep01-debian sh -c 'grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570
```

異なるのは最初の行だけです。カーネルリリースとboot IDは、文字単位で一致しています。カーネルは起動時にboot IDを一度生成します（[random(4)](https://man7.org/linux/man-pages/man4/random.4.html)）。3か所で同じ値が報告されるということは、同じ起動、つまり同じ実行中のカーネルを見ているということです。

`/proc/version`も一致します。AlpineコンテナとDebianコンテナの内部から読み取ると、Amazon Linux向けにビルドされたカーネルが記載されています。

```text
$ cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026

$ docker exec ep01-alpine cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026

$ docker exec ep01-debian cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026
```

コンテナイメージにカーネルは含まれていません。AlpineとDebianのイメージに含まれるのは、Cライブラリ、シェル、パッケージといったユーザー空間のファイルです。[コンテナ技術](../basics/03-container-technology.md)ではイメージとランタイムを、[インストール済みカーネルと実行中カーネルの原則](./06-installed-vs-running-kernel.md)ではノードのカーネルが変わるタイミングを説明しています。

## 測定2：namespaceが隠すものと、隠せないもの

### 分離されるnamespace

`/proc/self/ns`配下のリンクには、プロセスが属する各namespaceの番号が示されます。同じ番号なら同じnamespaceです。列はホスト、Alpineコンテナ、Debianコンテナの順です。

```text
$ paste <(for n in /proc/self/ns/*; do readlink $n; done) <(docker exec ep01-alpine sh -c 'for n in /proc/self/ns/*; do readlink $n; done') <(docker exec ep01-debian sh -c 'for n in /proc/self/ns/*; do readlink $n; done')
cgroup:[4026531835]	cgroup:[4026533575]	cgroup:[4026533651]
ipc:[4026531839]	ipc:[4026533567]	ipc:[4026533649]
mnt:[4026531832]	mnt:[4026533196]	mnt:[4026533647]
net:[4026531833]	net:[4026533576]	net:[4026533652]
pid:[4026531836]	pid:[4026533568]	pid:[4026533650]
pid:[4026531836]	pid:[4026533568]	pid:[4026533650]
time:[4026531834]	time:[4026531834]	time:[4026531834]
time:[4026531834]	time:[4026531834]	time:[4026531834]
user:[4026531837]	user:[4026531837]	user:[4026531837]
uts:[4026531838]	uts:[4026533566]	uts:[4026533648]
```

ディレクトリには`pid_for_children`と`time_for_children`のエントリもあるため、`pid`と`time`は2回表示されています。

- `cgroup`、`ipc`、`mnt`、`net`、`pid`、`uts`は、3列すべてで異なります。コンテナごとに独自のものがあります。
- `time`と`user`は、3列すべてで同じです。Dockerのデフォルトでは、コンテナはホストのuser namespaceとtime namespaceを使います。[コンテナを支えるカーネル機能](./01-container-primitives.md#user-namespaces-why-they-were-not-the-default-for-so-long)では、user namespaceが長い間デフォルトではなかった理由を説明しています。

[namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html)では、これら8種類のnamespaceを定義しています。いずれもカーネルのバージョンやカーネルモジュールを分離しません。

### 隠されるもの：プロセスとネットワークインターフェース

PID 1の名前、表示されるプロセス数、ネットワークインターフェース数を数えます。

```text
$ sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=systemd processes=539 interfaces=12

$ docker exec ep01-alpine sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=sleep processes=5 interfaces=2

$ docker exec ep01-debian sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=sleep processes=5 interfaces=2
```

ホストには539個のプロセスと12個のインターフェースが見えます。各コンテナに見えるのは5個のプロセスと2個のインターフェースで、この5個には数える処理をしている`sh`、`ls`、`grep`も含まれています。これがPID namespaceとネットワークnamespaceの働きです。測定1では、マウントnamespaceについてもすでに確認しました。同じパス`/etc/os-release`が、それぞれのコンテナでは異なるファイルを示していました。

### 隠されないもの：カーネルモジュール

カーネルにロードされているモジュール数を数え、モジュール名の一覧をMD5でハッシュします。

```text
$ wc -l < /proc/modules; cut -d" " -f1 /proc/modules | sort | md5sum
44
4dbe330ae0d7e82c7c8ac8a8fdbca014  -

$ docker exec ep01-alpine sh -c 'wc -l < /proc/modules; cut -d" " -f1 /proc/modules | sort | md5sum'
44
4dbe330ae0d7e82c7c8ac8a8fdbca014  -

$ docker exec ep01-debian sh -c 'wc -l < /proc/modules; cut -d" " -f1 /proc/modules | sort | md5sum'
44
4dbe330ae0d7e82c7c8ac8a8fdbca014  -

$ docker exec ep01-alpine sh -c 'head -3 /proc/modules | cut -d" " -f1-3'
af_packet_diag 12288 0
udp_diag 12288 0
veth 36864 0
```

3か所すべてで、44個のモジュールと同じ名前のハッシュ値が報告されています。Alpineコンテナが、一覧にある`veth`モジュールをロードしたわけではありません。ホストのカーネルにロードされているモジュールを読み取っているのです。

### ホストから見たコンテナ

ホストからAlpineコンテナの最初のプロセスを確認します。

```text
$ pid=$(docker inspect -f '{{.State.Pid}}' ep01-alpine); ps -o pid,user,comm -p $pid; grep NSpid /proc/$pid/status
    PID USER     COMMAND
 620177 root     sleep
NSpid:	620177	1
```

コンテナ内でPID 1の`sleep`は、ホスト上ではPID 620177です。`NSpid`の後に続く2つの数値は、同じプロセスがホストのPID namespaceとコンテナのPID namespaceで持つIDです（[proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)）。ホストのカーネルは、ほかのプロセスと同じようにこのプロセスをスケジュールします。user namespaceがホストのものなので、所有者はホストの`root`です。

### あるコンテナの動作が別のコンテナにも現れる

`/proc/sys/fs/file-nr`の最初の数値は、カーネル全体で割り当てられているファイルハンドル数です（[proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html)）。Debianコンテナで値を読み取り、Alpineコンテナで30,000個のファイルを5秒間開いたままにし、そのあとDebianコンテナでもう一度読み取ります。

```text
$ docker exec ep01-debian cat /proc/sys/fs/file-nr
7538	0	9223372036854775807

$ docker exec -d ep01-alpine python3 -c 'import os, time; fds = [os.open("/dev/null", os.O_RDONLY) for _ in range(30000)]; time.sleep(5)'

$ sleep 2; docker exec ep01-debian cat /proc/sys/fs/file-nr
37478	0	9223372036854775807

$ sleep 6; docker exec ep01-debian cat /proc/sys/fs/file-nr
7360	0	9223372036854775807
```

Alpineコンテナがファイルを開いたままにしている間、Debianコンテナで読み取った値は7538から37478に増えました。ファイルが閉じられたあとは7360に戻りました。ホスト上のほかのプロセスもファイルを開いたり閉じたりするため、差分がちょうど30,000になるわけではありません。2つのコンテナのファイルテーブルは、1つのカーネルが管理する1つのデータ構造です。

## 測定3：seccompはカーネルに至る経路を狭める

Seccompは、プロセスが実行できるシステムコールをフィルタリングします。まず、フィルターが設定されているか確認します。`Seccomp: 2`はフィルターモード、`0`はオフです。

```text
$ grep Seccomp /proc/self/status
Seccomp:	0
Seccomp_filters:	0

$ docker exec ep01-alpine grep Seccomp /proc/self/status
Seccomp:	2
Seccomp_filters:	1
```

次に、[syscall_probe.py](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/shared-kernel/syscall_probe.py)で5つのシステムコールを実行します。プローブはIDを要求するか、ファイルディスクリプターを受け取って閉じます。モジュールのロード、マウント、脆弱性へのアクセスは行いません。Dockerのデフォルトseccompプロファイルを使って1回、プロファイルを無効にしてもう1回実行します。

```text
$ docker run --rm -v "$PWD/syscall_probe.py:/probe.py:ro" python:3.12-alpine python3 /probe.py
arch=aarch64 kernel=6.18.35-68.127.amzn2023.aarch64 Seccomp=2
getpid()                           -> ok (1)
keyctl(KEYCTL_GET_KEYRING_ID)      -> EPERM (Operation not permitted)
io_uring_setup(1)                  -> EPERM (Operation not permitted)
userfaultfd(UFFD_USER_MODE_ONLY)   -> EPERM (Operation not permitted)
unshare(CLONE_NEWUSER)             -> EPERM (Operation not permitted)

$ docker run --rm --security-opt seccomp=unconfined -v "$PWD/syscall_probe.py:/probe.py:ro" python:3.12-alpine python3 /probe.py
arch=aarch64 kernel=6.18.35-68.127.amzn2023.aarch64 Seccomp=0
getpid()                           -> ok (1)
keyctl(KEYCTL_GET_KEYRING_ID)      -> ok (440238886)
io_uring_setup(1)                  -> ok (3)
userfaultfd(UFFD_USER_MODE_ONLY)   -> ok (3)
unshare(CLONE_NEWUSER)             -> ok (0)
```

**制限されるもの。** デフォルトプロファイルでは、4つのシステムコールが`EPERM`で拒否されます。プロファイルをオフにしてほかは何も変えないと、4つすべてが成功します。要求はカーネルのkeyring、io_uring、userfaultfd、user namespace作成のコードに届きます。[Dockerのドキュメント](https://docs.docker.com/engine/security/seccomp/)では、デフォルトプロファイルは300を超えるシステムコールのうち約44個をブロックする許可リストだと説明されています。その効果は記録にも残っています。Dockerの[セキュリティ上の未発生事例](https://docs.docker.com/engine/security/non-events/)のページでは、`keyctl()`呼び出しを通じた権限昇格のバグCVE-2016-0728が、デフォルトseccompプロファイルによってブロックされた事例として挙げられています。これはプローブで`EPERM`が返されたのと同じシステムコールです。

**制限されないもの。** 許可されたすべてのシステムコールは、引き続き同じホストカーネルで処理されます。どちらの出力でも`kernel=`の値はホストのものです。また、許可される範囲も広いままです。このホストのカーネルヘッダーで定義されているシステムコール番号を数えます。この操作には`gcc`とカーネルヘッダーが必要です。

```text
$ printf '#include <sys/syscall.h>\n' | gcc -E -dM - | grep -c '^#define __NR_'
325
```

このカーネル（aarch64）では325個のシステムコール番号が定義されています。Dockerの数値によると、プロファイルがブロックするのはその一部で、コンテナ内のコードは残りを呼び出せます。同じDockerのページでは、緩和されなかったバグとしてDirty COW（CVE-2016-5195）も挙げられています。許可されたシステムコールから到達できるカーネルのバグを、seccompで止めることはできません。

Kubernetesでは、もう1点確認が必要です。[Kubernetesのseccompチュートリアル](https://kubernetes.io/docs/tutorials/security/seccomp/)によると、kubeletで`--seccomp-default`が有効になっていないノードでは、プロファイルを設定していないPodは`Unconfined`として実行されます。これは上の2つ目の出力と同じ状態です。[Pod Security Standards](../security/03-pod-security-standards.md)では、プロファイルの設定方法を説明しています。

## 測定4：cgroupsは使用量に上限を設ける

メモリを64 MiB、プロセス数を16、CPUを0.5個に制限したコンテナを作成し、そのcgroupファイルを読み取ります。

```text
$ docker run --rm --memory 64m --memory-swap 64m --pids-limit 16 --cpus 0.5 python:3.12-alpine sh -c 'cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/pids.max /sys/fs/cgroup/cpu.max'
67108864
16
50000 100000
```

**制限されるもの。** カーネルが制限を適用します。256 MiBを割り当てようとするプロセスは`allocated 256 MiB`を表示できず、終了コード137（128 + SIGKILL 9）で終了します。30個のプロセスを起動しようとするシェルは、`fork`に失敗します。

```text
$ docker run --rm --memory 64m --memory-swap 64m python:3.12-alpine python3 -c 'data = bytearray(256 * 1024 * 1024); print("allocated 256 MiB")'; echo "exit code: $?"
exit code: 137

$ sudo dmesg | grep -o 'Memory cgroup out of memory: Killed process [0-9]* ([^)]*)' | tail -1
Memory cgroup out of memory: Killed process 622431 (python3)

$ docker run --rm --pids-limit 16 python:3.12-alpine sh -c 'for i in $(seq 1 30); do sleep 2 & done; wait; echo done'
sh: line 0: can't fork: Resource temporarily unavailable
```

強制終了の記録は、ホストのカーネルログに残っています。制限を適用しているのも、共有カーネルです。

**制限されないもの。** 同じ制限を設定したコンテナで、メモリ総量、CPU数、カーネルリリース、boot IDを読み取り、ホストと比較します。

```text
$ docker run --rm --memory 64m --memory-swap 64m --pids-limit 16 --cpus 0.5 python:3.12-alpine sh -c 'grep MemTotal /proc/meminfo; nproc; uname -r; cat /proc/sys/kernel/random/boot_id'
MemTotal:       129545800 kB
16
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570

$ grep MemTotal /proc/meminfo; nproc
MemTotal:       129545800 kB
16
```

コンテナのメモリ上限は64 MiBですが、`MemTotal`にはホストの約123 GiBが表示され、`nproc`にはホストの16 CPUが表示されます。カーネルリリースとboot IDは測定1と同じです。cgroupはリソース使用量を数え、上限を適用します。コンテナに別のカーネルを与えるわけでも、コンテナが呼び出せるシステムコールを減らすわけでもありません。[コンテナを支えるカーネル機能](./01-container-primitives.md#cgroups-how-much-can-it-use)では、cgroup v2でのOOM診断とCPUスロットリングを説明しています。

作業が終わったらコンテナを削除します。

```bash
docker rm -f ep01-alpine ep01-debian
```

## 1つのカーネルの脆弱性が及ぶ範囲

このセクションでは何も実行しません。公開されているCVE記録と公式ドキュメントだけを引用します。

測定結果を一文にまとめると、ホスト上のすべてのコンテナのシステムコールを、1つの6.18.35カーネルが処理しています。そのカーネルのコードに権限昇格のバグがあれば、どのコンテナから始まった攻撃も、同じカーネルに到達します。

[Kubernetesのマルチテナンシードキュメント](https://kubernetes.io/docs/concepts/security/multi-tenancy/)でも同じ構造を説明しています。コンテナは共有カーネル上で実行されるプロセスであり、コンテナから脱出した攻撃者はホストと、その上のすべてのプロセスやファイルに到達できます。信頼できないコードに対しては、各Podを仮想マシンやユーザー空間カーネルなどの別個の実行環境で動かすサンドボックス化を推奨しています。

次の表には、公開されているLinuxカーネルのCVEを掲載しています。説明はNVDの記録を要約したものです。

| CVE | NVDの説明（要約） | このページの測定内容との関連 |
|---|---|---|
| [CVE-2022-0847](https://nvd.nist.gov/vuln/detail/CVE-2022-0847)（Dirty Pipe） | pipe buffer内のフラグが初期化されていない。権限のないローカルユーザーが、読み取り専用ファイルに裏付けられたページキャッシュページに書き込み、権限を昇格できる | パイプはコンテナで日常的に使われる機能です。公開されている[Dockerデフォルトseccompプロファイル](https://github.com/moby/profiles/blob/main/seccomp/default.json)の許可リストには、`pipe2`と`splice`が含まれています |
| [CVE-2022-0492](https://nvd.nist.gov/vuln/detail/CVE-2022-0492) | cgroup v1の`release_agent`処理にある欠陥。一定の条件下で権限が昇格し、namespaceによる分離を回避される | 分離機構であるcgroupsもカーネルコードです。そのコードのバグによって分離が破られました |
| [CVE-2022-0185](https://nvd.nist.gov/vuln/detail/CVE-2022-0185) | Filesystem Contextにおけるヒープバッファオーバーフロー。権限のないuser namespaceが有効な場合、またはnamespace内で`CAP_SYS_ADMIN`を持つ場合に権限が昇格する | 測定3でデフォルトプロファイルがブロックした`unshare(CLONE_NEWUSER)`は、この前提条件で必要となる種類の呼び出しです。seccompのないコンテナでは成功しました |
| [CVE-2024-1086](https://nvd.nist.gov/vuln/detail/CVE-2024-1086) | netfilter nf_tablesにおけるuse-after-free。ローカルでの権限昇格 | Netfilterはホストカーネルの機能です（[コンテナを支えるカーネル機能](./01-container-primitives.md#netfilter-and-conntrack-the-reality-of-kubernetes-networking)） |

NVDの記録によると、この4件はいずれも[CISAの既知の悪用脆弱性カタログ](https://www.cisa.gov/known-exploited-vulnerabilities-catalog)に掲載されています。つまり、実際の攻撃で使われたということです。

いずれもすでに修正済みの過去の事例です。実行しているカーネルへのパッチ適用状況は、[Amazon Linux Security Center](https://alas.aws.amazon.com/alas2023.html)など、ディストリビューションのセキュリティ情報で確認してください。パッチは一度に1つのバグを取り除きますが、構造は変わりません。次のカーネルのバグが見つかったときも、その影響はホスト上のすべてのコンテナに及びます。

## まとめ

| 機構 | 制限されたもの（測定結果） | 残ったもの（測定結果） |
|---|---|---|
| Namespace | 表示されるプロセス数は539 → 5、インターフェース数は12 → 2、コンテナごとのファイルシステム | カーネルリリース、boot ID、44個のカーネルモジュール、user namespaceとtime namespace、カーネル全体のファイルハンドル数 |
| seccomp | プローブの4つの呼び出しが`EPERM`を返した | 許可されたすべての呼び出しを同じホストカーネルが処理する |
| cgroups | 64 MiBを超えたプロセスが強制終了され、プロセス数の上限は16 | ホストのメモリ総量とCPU数が見える。カーネルとシステムコールは変わらない |

AIが書いたコードは、事前にその動作を把握できないコードです。コンテナだけで隔離しても、そのコードはホストカーネルのシステムコールを直接呼び出します。Seccomp、capabilities、LSMを重ねて使うことも依然として必要です。しかし、これらの防御策もすべて共有カーネルの内部にあります。[ランタイムセキュリティ](../security/08-runtime-security.md)では検知とポリシーを、[EKS上のAgent Sandbox](../ai-ml/09-agent-sandbox.md)ではランタイムを変更してKubernetesの境界を強化する方法を説明しています。

## 理解度を確認する

コンテナを`--memory 64m`とデフォルトseccompプロファイルを指定して実行します。コンテナ内で`uname -r`を実行すると、ホストとは異なる値が表示されるでしょうか。

<details>
<summary>回答を表示</summary>

いいえ。測定4では、メモリを64 MiBに制限したコンテナにも、ホストと同じ`6.18.35-68.127.amzn2023.aarch64`が表示されました。cgroupは使用量を制限し、seccompは実行可能なシステムコールを制限します。どちらもコンテナが使うカーネルは変えません。

</details>

[クイズで、何が隠され何が隠されないかを確認する](../quizzes/kernel/04-containers-share-kernel-quiz.md)

## 次回：AWSがVM境界を採用する理由

カーネルの共有を止めるには、ワークロードごとに独自のカーネルが必要です。その境界となるのが仮想マシンです。re:Invent 2026のセッションSVS337、[AWS Lambda MicroVMs: Strong isolation for agents & beyond](https://youtu.be/KVQbayaDUkQ)の説明では、既存の選択肢を次のようにまとめています。VMは分離性に優れる一方で起動が遅く、「コンテナは高速だがカーネルを共有する」。関数はゼロまでスケールできる一方で、状態に制限があります。

AWSが2026年に発表した2つのサービスは、境界をVM側に移します。次の表は、発表で明記されている内容のみを再掲しています。

| | [AWS Lambda MicroVMs](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/)（2026年6月） | [AWS Nitro Sandboxes](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)（2026年11月） |
|---|---|---|
| 分離境界 | Firecracker仮想化によるVMレベルの分離 | Nitro Hypervisorが管理する軽量VM、ハードウェアによる分離 |
| 対象 | ユーザーまたはAIが提供するコード。ユーザーまたはジョブごとに1つのMicroVM | Amazon EKS Pod、Amazon ECSタスク、軽量VM、およびそれらの中で実行されるAIエージェント |
| 発表で明記されている機能 | ほぼ瞬時の起動と再開、最大8時間の一時停止と再開、Dockerfileから構築するMicroVMイメージ、MicroVMごとの専用HTTPS URL | 複数のワークロードが1つのEC2インスタンスを共有しながら、各Podまたはタスクには独自のVMが割り当てられる。EKSとECSでは1行の変更で有効化できる。Pod Identity、VPC CNI、EBS/EFS/S3、CloudWatchは引き続き動作し、暗号学的なアテステーションにも対応 |
| 提供状況 | 米国東部（バージニア北部）、米国東部（オハイオ）、米国西部（オレゴン）、アジアパシフィック（東京）、欧州（アイルランド） | ほとんどのNitroベースEC2インスタンス、すべての商用リージョン、追加料金なし |

セッションCMP303、[AWS Nitro System deep dive: Security, isolation, and innovation](https://youtu.be/MybIXIXfhQU)の説明によると、第6世代Nitro SystemではAWS Nitro Isolation Engineが導入され、クラウド分離に形式検証が取り入れられ、コンテナにもNitroレベルの分離が拡張されます。

このページで検証していない項目は、次回以降に取り上げます。

- **未検証**: MicroVMまたはNitro Sandbox内の`uname -r`とboot IDが、ホストや隣接するワークロードと異なるかどうか。次回以降、同じコマンドを使って測定します。
- **未検証**: Nitro Sandboxの「1行の変更」がどのフィールドを指すのか、またどのインスタンスタイプがサポートされているか。
- **未検証**: 起動時間とオーバーヘッドの数値。どちらの発表にも数値はありません。

第2回ではLambda MicroVMs（Firecracker）を取り上げます。第3回では、ハードウェアを使ってEKS Podを分離するNitro Sandboxesを取り上げます。

## 参考資料

- [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) · [seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) · [random(4)](https://man7.org/linux/man-pages/man4/random.4.html) · [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) · [proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html)
- [Control Group v2 · Linux kernel documentation](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [Dockerのseccompセキュリティプロファイル](https://docs.docker.com/engine/security/seccomp/) · [Dockerのセキュリティ上の未発生事例](https://docs.docker.com/engine/security/non-events/)
- [マルチテナンシー · Kubernetes](https://kubernetes.io/docs/concepts/security/multi-tenancy/) · [seccompでコンテナのシステムコールを制限する · Kubernetes](https://kubernetes.io/docs/tutorials/security/seccomp/)
- NVD: [CVE-2022-0847](https://nvd.nist.gov/vuln/detail/CVE-2022-0847) · [CVE-2022-0492](https://nvd.nist.gov/vuln/detail/CVE-2022-0492) · [CVE-2022-0185](https://nvd.nist.gov/vuln/detail/CVE-2022-0185) · [CVE-2024-1086](https://nvd.nist.gov/vuln/detail/CVE-2024-1086) · [CVE-2016-5195](https://nvd.nist.gov/vuln/detail/CVE-2016-5195)
- [AWS、ユーザーおよびAI生成コードを隔離実行するLambda MicroVMsを発表](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/)
- [ハードウェアで分離されたPod、タスク、VM向けにAmazon EKS、ECS、EC2でAWS Nitro Sandboxesを発表](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)
- [AWS Lambda MicroVMs: Strong isolation for agents & beyond (SVS337)](https://youtu.be/KVQbayaDUkQ) · [AWS Nitro System deep dive: Security, isolation, and innovation (CMP303)](https://youtu.be/MybIXIXfhQU)
