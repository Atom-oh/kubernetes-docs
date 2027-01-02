# カーネルを共有するコンテナ

> **re:Invent 2026 シリーズ · 第1部**\
> **テスト環境**: Amazon Linux 2023（カーネル 6.18.35、aarch64）、Docker Engine 25.0.16、cgroup v2\
> **最終更新日**: 2026年12月27日

AIエージェントがコードを書き、それを実行しなければならないとき、よくある答えは「コンテナで実行するから大丈夫」です。本当にそうでしょうか。このページでは、1台のホスト上で異なるディストリビューションのコンテナを2つ起動し、**各コンテナが専有するものと共有するもの**を測定します。

要点を先に述べると、2つのコンテナはファイルシステム、プロセス一覧、ネットワークをそれぞれ持ちますが、**1つのカーネルを共有して使います。** Seccompとcgroupは、そのカーネルにつながる経路を絞り、コンテナがカーネルをどれだけ使えるかに上限を設けます。コンテナに独自のカーネルを与えるわけではありません。

[コンテナを支えるカーネル機能](./01-container-primitives.md)では、namespace、cgroup、seccompについて説明しています。[catがファイルを読み取るとき、カーネルで何が起きるか](./00-cat-system-calls.md)では、ユーザーモードとカーネルモードの境界を越えるシステムコールを追っています。このページでは、どちらの内容も繰り返しません。ここで問うのは、これらの機能をすべて適用したあとも、コンテナ間で何が共有されるのか、ということです。

## テスト環境

| 項目 | 値 |
|---|---|
| ホスト | Amazon Linux 2023.12.20260622、カーネル `6.18.35-68.127.amzn2023.aarch64` |
| ランタイム | Docker Engine 25.0.16、runc、cgroup v2、組み込みseccompプロファイル |
| コンテナ | `python:3.12-alpine`（Alpine Linux v3.25）、`python:3.12-slim-bookworm`（Debian 12） |
| 測定日 | 2026年12月20日（UTC） |

ホストでDockerが利用できたため、測定には`unshare`や`nsenter`ではなくDockerを使います。すべてのコマンドはこのホスト上だけで実行し、AWSリソースは作成していません。以下の出力は、編集せず実行結果から転記したものです。測定スクリプトと生の出力は[サンプルディレクトリ](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/shared-kernel/README.md)にあります。コンテナのIDとPID、および各コンテナが専有するnamespaceの番号は、実行のたびに変わります。起動IDはスクリプトを再実行しても変わりませんが、ホストを再起動すると変わります。

異なるディストリビューションのコンテナを2つ起動します。

```bash
docker run -d --name ep01-alpine python:3.12-alpine sleep 3600
docker run -d --name ep01-debian python:3.12-slim-bookworm sleep 3600
```

## 測定1: 3つのディストリビューション、1つのカーネル

ホストと両方のコンテナで、同じ3つのコマンドを実行します。ディストリビューション名、カーネルリリース、起動IDが表示されます。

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

異なるのは最初の行だけです。カーネルリリースと起動IDは、文字単位で一致しています。起動IDは、カーネルが起動後に初めて読み取られたときに一度生成するランダムな値で、次の起動まで保持されます（[random(4)](https://man7.org/linux/man-pages/man4/random.4.html)、[カーネルのドキュメント](https://docs.kernel.org/admin-guide/sysctl/kernel.html)）。3か所で同じ値が報告されているということは、同じ起動、つまり同じ実行中のカーネルを見ているということです。

`/proc/version`も一致します。AlpineコンテナとDebianコンテナの中から読み取ると、Amazon Linux向けにビルドされたカーネルが示されます。

```text
$ cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026

$ docker exec ep01-alpine cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026

$ docker exec ep01-debian cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026
```

コンテナイメージにはカーネルが含まれていません。AlpineイメージとDebianイメージに含まれるのは、Cライブラリ、シェル、パッケージなどのユーザー空間ファイルです。[コンテナ技術](../basics/03-container-technology.md)ではイメージとランタイムを、[インストール済みカーネルと実行中カーネルの原則](./06-installed-vs-running-kernel.md)では、ノードのカーネルが変わるタイミングを説明しています。

## 測定2: namespaceが隠すものと、隠せないもの

### どのnamespaceが分離されるか

`/proc/self/ns`の下にあるリンクは、プロセスが属している各namespaceの番号を示します。同じ番号なら同じnamespaceです。列は、ホスト、Alpineコンテナ、Debianコンテナの順です。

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

ディレクトリには`pid_for_children`と`time_for_children`もあるため、`pid`と`time`はそれぞれ2回表示されています。

- `cgroup`、`ipc`、`mnt`、`net`、`pid`、`uts`は、3列すべてで異なります。各コンテナはそれぞれ独自のものを持っています。
- `time`と`user`は、3列すべてで同じです。Dockerのデフォルトでは、コンテナはホストのuser namespaceとtime namespaceを使います。[コンテナを支えるカーネル機能](./01-container-primitives.md#user-namespaces-why-they-were-not-the-default-for-so-long)では、user namespaceが長い間デフォルトではなかった理由を説明しています。

[namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html)では、これら8種類のnamespaceが定義されています。いずれも、カーネルのバージョンやカーネルモジュールを分離しません。

### 隠されるもの: プロセスとネットワークインターフェース

PID 1の名前を表示し、見えているプロセスとネットワークインターフェースの数を数えます。

```text
$ sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=systemd processes=539 interfaces=12

$ docker exec ep01-alpine sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=sleep processes=5 interfaces=2

$ docker exec ep01-debian sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=sleep processes=5 interfaces=2
```

ホストからは539個のプロセスと12個のインターフェースが見えます。各コンテナからは5個のプロセスと2個のインターフェースが見えます。その5個には、数える処理を実行している`sh`、`ls`、`grep`も含まれています。これはPID namespaceとネットワークnamespaceの働きです。測定1では、マウントnamespaceについてもすでに確認しました。同じパス`/etc/os-release`が、各コンテナ内では異なるファイルでした。

### 隠されないもの: カーネルモジュール

カーネルにロードされているモジュールの数を数え、モジュール名の一覧をMD5でハッシュします。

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

3か所とも、同じハッシュ値のモジュール名とともに44個のモジュールが報告されます。Alpineコンテナが、一覧にある`veth`モジュールをロードしたわけではありません。ホストカーネルにロードされたモジュールを読み取っているのです。

### ホストから見たコンテナ

ホストからAlpineコンテナの最初のプロセスを調べます。

```text
$ pid=$(docker inspect -f '{{.State.Pid}}' ep01-alpine); ps -o pid,user,comm -p $pid; grep NSpid /proc/$pid/status
    PID USER     COMMAND
 620177 root     sleep
NSpid:	620177	1
```

コンテナ内でPID 1の`sleep`は、ホスト上ではPID 620177です。`NSpid`の後にある2つの数字は、同じプロセスがホストのPID namespaceとコンテナのPID namespaceで持つIDです（[proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)）。ホストカーネルは、ほかのプロセスと同じようにこのプロセスをスケジュールします。user namespaceはホストのものなので、所有者はホストの`root`です。

### あるコンテナの動作が、別のコンテナにも現れる

`/proc/sys/fs/file-nr`の最初の数値は、カーネル全体で割り当てられたファイルハンドルの数です（[proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html)）。まずDebianコンテナで読み取ります。次に、Alpineコンテナで`/dev/null`を30,000回開き、5秒間にわたって30,000個のファイルハンドルを保持します。`open()`は同じファイルに対する呼び出しでも、毎回新しいファイルハンドルを作成します（[open(2)](https://man7.org/linux/man-pages/man2/open.2.html)）。ハンドルが開いている間に1回、閉じたあとにもう1回、Debianコンテナで値を読み取ります。

```text
$ docker exec ep01-debian cat /proc/sys/fs/file-nr
7538	0	9223372036854775807

$ docker exec -d ep01-alpine python3 -c 'import os, time; fds = [os.open("/dev/null", os.O_RDONLY) for _ in range(30000)]; time.sleep(5)'

$ sleep 2; docker exec ep01-debian cat /proc/sys/fs/file-nr
37478	0	9223372036854775807

$ sleep 6; docker exec ep01-debian cat /proc/sys/fs/file-nr
7360	0	9223372036854775807
```

Alpineコンテナがファイルハンドルを開いたまま保持している間に、Debianコンテナで読み取った値は7538から37478に増加しました。ハンドルが閉じられると7360に下がりました。ホスト上のほかのプロセスもファイルを開閉するため、差分はちょうど30,000にはなりません。各プロセスは独自のファイルディスクリプタテーブルを持っています。しかし、割り当て済みファイルハンドルの数は、カーネル全体で1つのカウンターに記録され、両方のコンテナのハンドルがそこに加算されます。

## 測定3: seccompがカーネルへの経路を絞る

Seccompは、プロセスが呼び出せるシステムコールをフィルタリングします。まず、フィルターが設定されているか確認します。`Seccomp: 2`はフィルターモード、`0`は無効を表します。

```text
$ grep Seccomp /proc/self/status
Seccomp:	0
Seccomp_filters:	0

$ docker exec ep01-alpine grep Seccomp /proc/self/status
Seccomp:	2
Seccomp_filters:	1
```

次に、[syscall_probe.py](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/shared-kernel/syscall_probe.py)で5つのシステムコールを実行します。このプローブはIDを取得し、ファイルディスクリプタを受け取って閉じ、最後に`unshare(CLONE_NEWUSER)`を呼び出します。この呼び出しが成功すると、プローブプロセスは新しいuser namespaceに移動し、結果を表示して終了します。モジュールのロード、マウント、脆弱性へのアクセスは一切行いません。Dockerのデフォルトseccompプロファイルを適用した場合と、プロファイルを無効にした場合に、それぞれ1回ずつ実行します。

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

**制限できること。** デフォルトプロファイルでは、4つの呼び出しが`EPERM`で拒否されます。プロファイルを無効にし、それ以外を何も変えないと、4つすべてが成功します。リクエストは、カーネルのキーリング、io_uring、userfaultfd、user namespace作成のコードに到達します。[Dockerのドキュメント](https://docs.docker.com/engine/security/seccomp/)では、デフォルトプロファイルを、300を超えるシステムコールのうち約44個をブロックする許可リストとして説明しています。その効果は、実際の事例にも記録されています。Dockerの[セキュリティ上、発生しなかった事例](https://docs.docker.com/engine/security/non-events/)のページには、`keyctl()`呼び出しを通じた権限昇格であるCVE-2016-0728が、デフォルトのseccompプロファイルによってブロックされた不具合として挙げられています。これはプローブで`EPERM`を返したものと同じシステムコールです。

**制限できないこと。** 許可されたすべてのシステムコールは、引き続き同じホストカーネルが処理します。両方の出力にある`kernel=`の値は、ホストのものです。また、許可される範囲も広いままです。このホストのカーネルヘッダーで定義されているシステムコール番号を数えます。これには`gcc`とカーネルヘッダーが必要です。

```text
$ printf '#include <sys/syscall.h>\n' | gcc -E -dM - | grep -c '^#define __NR_'
325
```

このカーネル（aarch64）では、325個のシステムコール番号が定義されています。Dockerの数値に基づけば、プロファイルがブロックするのはその一部で、コンテナ内のコードは残りを呼び出せます。Dockerの[セキュリティ上、発生しなかった事例](https://docs.docker.com/engine/security/non-events/)のページでは、Dirty COW（CVE-2016-5195）が「緩和されなかった不具合」に挙げられています。また、一部のオペレーティングシステムでは、`ptrace`をseccompでフィルタリングし、`/proc/self/mem`を読み取り専用にすることで、部分的に緩和できると説明しています。許可されたシステムコールを通じて到達できるカーネルの不具合を、seccompで止めることはできません。

Kubernetesでは、もう1つ確認すべき点があります。[Kubernetesのseccompチュートリアル](https://kubernetes.io/docs/tutorials/security/seccomp/)によると、kubeletで`--seccomp-default`が有効になっていないノードでは、プロファイルを指定しないPodは`Unconfined`として実行されます。これは、上記2つ目の出力の状態です。[Pod Security Standards](../security/03-pod-security-standards.md)では、プロファイルの設定方法を説明しています。

## 測定4: cgroupが使用量に上限を設ける

メモリ64 MiB、プロセス16個、CPUの半分に制限したコンテナを作成し、そのcgroupファイルを読み取ります。

```text
$ docker run --rm --memory 64m --memory-swap 64m --pids-limit 16 --cpus 0.5 python:3.12-alpine sh -c 'cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/pids.max /sys/fs/cgroup/cpu.max'
67108864
16
50000 100000
```

**制限できること。** 制限を適用するのはカーネルです。256 MiBを確保しようとするプロセスは`allocated 256 MiB`を表示せず、コード137（128 + SIGKILL 9）で終了します。30個のプロセスを起動しようとするシェルは、`fork`に失敗します。

```text
$ docker run --rm --memory 64m --memory-swap 64m python:3.12-alpine python3 -c 'data = bytearray(256 * 1024 * 1024); print("allocated 256 MiB")'; echo "exit code: $?"
exit code: 137

$ sudo dmesg | grep -o 'Memory cgroup out of memory: Killed process [0-9]* ([^)]*)' | tail -1
Memory cgroup out of memory: Killed process 622431 (python3)

$ docker run --rm --pids-limit 16 python:3.12-alpine sh -c 'for i in $(seq 1 30); do sleep 2 & done; wait; echo done'
sh: line 0: can't fork: Resource temporarily unavailable
```

強制終了の記録は、ホストのカーネルログに残ります。制限を適用するのも、共有カーネルです。

**制限できないこと。** 同じ制限を設定したコンテナ内で、メモリ総量、CPU数、カーネルリリース、起動IDを読み取り、ホストと比較します。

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

コンテナは64 MiBに制限されていますが、`MemTotal`にはホストの約123.5 GiBが示され、`nproc`にはホストの16個のCPUが示されます。カーネルリリースと起動IDは測定1と同じです。cgroupはリソース使用量を計上し、上限を適用します。コンテナに別のカーネルを与えるわけでも、コンテナが呼び出せるシステムコールを減らすわけでもありません。[コンテナを支えるカーネル機能](./01-container-primitives.md#cgroups-how-much-can-it-use)では、cgroup v2におけるOOMの診断とCPUスロットリングを説明しています。

作業が終わったら、コンテナを削除します。

```bash
docker rm -f ep01-alpine ep01-debian
```

## 1つのカーネルの脆弱性が及ぶ範囲

このセクションでは何も実行しません。公開されているCVEレコードと公式ドキュメントのみを引用します。

測定結果は、次の一文にまとめられます。このホスト上のすべてのコンテナのシステムコールを、1つの6.18.35カーネルが処理します。そのカーネルのコードに権限昇格の不具合があれば、どのコンテナから始まる攻撃も同じカーネルに到達します。

[Kubernetesのマルチテナンシードキュメント](https://kubernetes.io/docs/concepts/security/multi-tenancy/)でも、同じ構造が説明されています。コンテナは共有カーネル上で動くプロセスであり、コンテナから脱出した攻撃者は、ホストと、その上のすべてのプロセスおよびファイルに到達できます。信頼できないコードについては、Podごとに仮想マシンやユーザー空間カーネルなどの独立した実行環境で動かすサンドボックス化を推奨しています。

以下の表には、公開されているLinuxカーネルCVEを示します。説明はNVDのレコードを要約したものです。

| CVE | NVDの説明（要約） | このページの測定と関係する点 |
|---|---|---|
| [CVE-2022-0847](https://nvd.nist.gov/vuln/detail/CVE-2022-0847)（Dirty Pipe） | パイプバッファーのフラグが初期化されていない。権限のないローカルユーザーが、読み取り専用ファイルに裏付けられたページキャッシュページに書き込み、権限を昇格できる | パイプはコンテナで日常的に使われる機能です。公開されている[Dockerのデフォルトseccompプロファイル](https://github.com/moby/profiles/blob/main/seccomp/default.json)の許可リストには、`pipe2`と`splice`が含まれています |
| [CVE-2022-0492](https://nvd.nist.gov/vuln/detail/CVE-2022-0492) | cgroup v1の`release_agent`処理に不具合がある。特定の状況下で権限を昇格し、namespaceによる分離を回避できる | 分離の仕組みであるcgroupも、カーネルコードです。そのコードの不具合によって分離が破られました |
| [CVE-2022-0185](https://nvd.nist.gov/vuln/detail/CVE-2022-0185) | Filesystem Contextのヒープバッファーオーバーフロー。権限のないuser namespaceが有効な場合、またはnamespace内で`CAP_SYS_ADMIN`を持つ場合に、権限を昇格できる | 測定3でデフォルトプロファイルがブロックした`unshare(CLONE_NEWUSER)`は、この不具合の前提条件に関係する種類の呼び出しです。seccompが無効なコンテナでは成功しました |
| [CVE-2024-1086](https://nvd.nist.gov/vuln/detail/CVE-2024-1086) | netfilter nf_tablesのuse-after-free。ローカル権限昇格 | netfilterはホストカーネルの機能です（[コンテナを支えるカーネル機能](./01-container-primitives.md#netfilter-and-conntrack-the-reality-of-kubernetes-networking)） |

NVDのレコードによると、4件すべてが[CISAの既知の悪用された脆弱性カタログ](https://www.cisa.gov/known-exploited-vulnerabilities-catalog)に含まれています。つまり、実際の攻撃で使われた脆弱性です。

いずれも、修正済みの過去の事例です。実行しているカーネルにパッチが適用されているか、[Amazon Linux Security Center](https://alas.aws.amazon.com/alas2023.html)などのディストリビューションのセキュリティ情報で確認してください。パッチで一度に取り除けるのは1つの不具合です。構造は変わりません。コンテナ内から新たな不具合を引き起こすことができ、ホストカーネルを掌握できるなら、その影響範囲は再び、そのホストと同じカーネルを共有するすべてのコンテナに及びます。攻撃を開始できるコンテナは、不具合の前提条件によって異なります。表のCVE-2022-0185では、権限のないuser namespace、またはnamespace内の`CAP_SYS_ADMIN`が必要です。

## まとめ

| 仕組み | 制限されたもの（測定結果） | 残ったもの（測定結果） |
|---|---|---|
| namespace | 見えるプロセス数は539 → 5、インターフェース数は12 → 2、コンテナごとのファイルシステム | カーネルリリース、起動ID、44個のカーネルモジュール、user namespaceとtime namespace、カーネル全体のファイルハンドル数 |
| seccomp | プローブの4つの呼び出しが`EPERM`を返した | 許可されたすべての呼び出しを同じホストカーネルが処理する |
| cgroup | 64 MiBを超えたプロセスが強制終了され、プロセス数は16に制限された | ホストのメモリ総量とCPU数が見え、カーネルとシステムコールは変わらない |

AIが書いたコードは、事前に挙動を把握できないコードです。コンテナだけで隔離しても、そのコードはホストカーネルのシステムコールを直接呼び出します。Seccomp、ケイパビリティ、LSMを重ねて適用することも、引き続き必要です。しかし、これらの防御策はすべて、共有カーネルの内部にあります。[ランタイムセキュリティ](../security/08-runtime-security.md)では検知とポリシーを、[EKS上のAgent Sandbox](../ai-ml/09-agent-sandbox.md)ではランタイムを変更してKubernetesの境界を強化する方法を説明しています。

## 理解度を確認する

コンテナを`--memory 64m`とデフォルトのseccompプロファイルで実行します。その中で`uname -r`を実行すると、ホストとは異なる値が表示されますか？

<details>
<summary>回答を表示</summary>

いいえ。測定4では、64 MiBに制限されたコンテナに、ホストと同じ`6.18.35-68.127.amzn2023.aarch64`が表示されました。cgroupは使用量を制限し、seccompは呼び出せるシステムコールを制限します。どちらも、コンテナが使うカーネルを変えるものではありません。

</details>

[クイズで、何が隠され、何が隠されないかを復習する](../quizzes/kernel/04-containers-share-kernel-quiz.md)

## 次回: AWSがVMの境界を使う理由

[Kubernetesのマルチテナンシードキュメント](https://kubernetes.io/docs/concepts/security/multi-tenancy/)では、ワークロードがホストカーネルを直接共有しないようにする方法として、仮想マシンとユーザー空間カーネルの2つを挙げています。仮想マシンを使うと、各ワークロードは独自のカーネルを持ちます。[gVisor](https://gvisor.dev/docs/)のようなユーザー空間カーネルは、アプリケーションのシステムコールをホストカーネルに直接渡すのではなく、まずユーザー空間で処理します。このシリーズの次の2部では、仮想マシンの境界を取り上げます。re:Invent 2026のセッションSVS337、[AWS Lambda MicroVM: エージェントなどに強力な分離を](https://youtu.be/KVQbayaDUkQ)の説明では、既存の選択肢が要約されています。VMは優れた分離を実現する一方で起動が遅く、「コンテナは高速ですがカーネルを共有」し、関数はゼロまでスケールできますが状態が制限されます。

AWSが2026年に発表した2つのサービスは、境界をVMに近づけます。以下の表では、発表で明示された内容だけを再掲します。

| | [AWS Lambda MicroVM](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/)（2026年6月） | [AWS Nitro Sandboxes](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)（2026年11月） |
|---|---|---|
| 分離境界 | Firecracker仮想化によるVMレベルの分離 | Nitro Hypervisorが管理する軽量VM、ハードウェアによる分離 |
| 対象 | ユーザーまたはAIが提供するコード。ユーザーまたはジョブごとに1つのMicroVM | Amazon EKSのPod、Amazon ECSのタスク、軽量VM、およびそれらの中で実行されるAIエージェント |
| 発表で明示された機能 | ほぼ瞬時の起動と再開、最大8時間の一時停止と再開、Dockerfileから作成するMicroVMイメージ、MicroVMごとの専用HTTPS URL | 1つのEC2インスタンスで複数のワークロードを共有しつつ、各Podまたはタスクに独自のVMを割り当てる。EKSとECSでは1行の変更で有効化できる。Pod Identity、VPC CNI、EBS/EFS/S3、CloudWatchはそのまま機能する。暗号学的アテステーション |
| 提供状況 | 米国東部（バージニア北部）、米国東部（オハイオ）、米国西部（オレゴン）、アジアパシフィック（東京）、欧州（アイルランド） | ほとんどのNitroベースのEC2インスタンス、すべての商用リージョン、追加料金なし |

セッションCMP303、[AWS Nitro Systemの詳細: セキュリティ、分離、イノベーション](https://youtu.be/MybIXIXfhQU)の説明によると、第6世代Nitro SystemではAWS Nitro Isolation Engineが導入され、クラウド分離に形式検証が取り入れられ、Nitroレベルの分離がコンテナにも拡張されます。

このページで検証していない点は、次の各部で扱います。

- **未検証**: MicroVMまたはNitro Sandbox内の`uname -r`と起動IDが、ホストや隣接するワークロードのものと異なるかどうか。次の各部では同じコマンドで測定します。
- **未検証**: Nitro Sandboxesの「1行の変更」がどのフィールドを指すのか、および対応するインスタンスタイプ。
- **未検証**: 起動時間とオーバーヘッドの数値。どちらの発表にも数値はありません。

第2部ではLambda MicroVM（Firecracker）を取り上げます。第3部では、ハードウェアでEKSのPodを分離するNitro Sandboxesを取り上げます。

## 参考資料

- [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) · [seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) · [random(4)](https://man7.org/linux/man-pages/man4/random.4.html) · [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) · [proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html)
- [Control Group v2 · Linuxカーネルのドキュメント](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [Dockerのseccompセキュリティプロファイル](https://docs.docker.com/engine/security/seccomp/) · [Dockerのセキュリティ上、発生しなかった事例](https://docs.docker.com/engine/security/non-events/)
- [マルチテナンシー · Kubernetes](https://kubernetes.io/docs/concepts/security/multi-tenancy/) · [seccompでコンテナのシステムコールを制限する · Kubernetes](https://kubernetes.io/docs/tutorials/security/seccomp/)
- NVD: [CVE-2022-0847](https://nvd.nist.gov/vuln/detail/CVE-2022-0847) · [CVE-2022-0492](https://nvd.nist.gov/vuln/detail/CVE-2022-0492) · [CVE-2022-0185](https://nvd.nist.gov/vuln/detail/CVE-2022-0185) · [CVE-2024-1086](https://nvd.nist.gov/vuln/detail/CVE-2024-1086) · [CVE-2016-5195](https://nvd.nist.gov/vuln/detail/CVE-2016-5195)
- [ユーザーおよびAI生成コードを分離して実行するLambda MicroVMをAWSが発表](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/)
- [ハードウェアで分離されたPod、タスク、VMを実現するAWS Nitro SandboxesをAmazon EKS、ECS、EC2向けに発表](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)
- [AWS Lambda MicroVM: エージェントなどに強力な分離を（SVS337）](https://youtu.be/KVQbayaDUkQ) · [AWS Nitro Systemの詳細: セキュリティ、分離、イノベーション（CMP303）](https://youtu.be/MybIXIXfhQU)
