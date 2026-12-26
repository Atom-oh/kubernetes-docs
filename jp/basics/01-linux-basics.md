# Linuxの基礎

> **サポート対象バージョン**: 確認済みの例: Ubuntu 24.04 LTS、Debian 13、Amazon Linux 2023。パッケージ名やサービス名はディストリビューションによって異なります。**最終更新日**: 2026年9月15日

Linuxの基礎を理解することは、Kubernetesとコンテナ技術を理解するうえで不可欠です。このドキュメントでは、Kubernetes環境で特に重要となるLinuxの中核的な概念を解説します。

ターミナルやネットワーキングに初めて触れる方は、[Linux Networking from the Beginning](../networking/beginner/README.md)のレッスン1から始めてください。このドキュメントは、その後にコンテナやカーネルの概念をさらに深く学ぶためのリファレンスとしても利用できます。

## ラボ環境のセットアップ

このドキュメントの例を実行するには、次の環境が必要です。

### 必要な環境

* Linuxオペレーティングシステム（Ubuntu 24.04 LTS、Debian 13、またはAmazon Linux 2023を推奨）
* ターミナルへのアクセス
* sudo権限

### クラウド環境のセットアップ（任意）

隔離されたトレーニング用VMを使用してください。AWSでは、正しいアーキテクチャとリージョンを指定してAL2023を選択してください。古い、AMI IDをハードコードした設定は移植性がありません。AWSによると、AL2の標準サポートは2026年6月30日に終了しています。次のコマンドはAMIを検索するだけです。インスタンスの作成とスコープを限定したアクセス権の設定は別途行い、その後、既存のインスタンスに接続してください。

```bash
# Read-only AMI discovery; select a kernel-specific parameter when reproducibility is required.
aws ssm get-parameter --region us-east-1 \
  --name /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64 \
  --query Parameter.Value --output text

# SSH connection
ssh -i your-key.pem ec2-user@your-instance-public-ip
```

### ローカル環境のセットアップ（任意）

ローカルで練習する場合は、次のいずれかを使用できます。

* **VirtualBox + Vagrant**: 仮想マシン環境を構築する
* **WSL2**: Windows上でLinux環境を使用する
* **Docker**: 基本的なシェル操作の練習に適しています。通常のコンテナでは、完全なsystemdホスト環境や、ホストネットワーク／カーネルに関する演習に必要な権限は提供されません。

## 目次

* [Linuxカーネルとユーザー空間](01-linux-basics.md#linux-kernel-and-user-space)
* [プロセス管理](01-linux-basics.md#process-management)
* [名前空間](01-linux-basics.md#namespaces)
* [cgroups（コントロールグループ）](01-linux-basics.md#cgroups-control-groups)
* [ファイルシステム](01-linux-basics.md#file-system)
* [ネットワーキングの基礎](01-linux-basics.md#networking-basics)
* [セキュリティコンテキスト](01-linux-basics.md#security-context)
* [systemdとサービス管理](01-linux-basics.md#systemd-and-service-management)
* [カーネルパラメーターとモジュール](01-linux-basics.md#kernel-parameters-and-modules)
* [システムリソース制限](01-linux-basics.md#system-resource-limits)
* [ログ管理](01-linux-basics.md#log-management)
* [DNSとネットワーク設定](01-linux-basics.md#dns-and-network-configuration)
* [時刻同期](01-linux-basics.md#time-synchronization)
* [パッケージ管理](01-linux-basics.md#package-management)
* [Linuxの基本コマンド](01-linux-basics.md#essential-linux-commands)
* [コンテナ関連のLinux機能](01-linux-basics.md#container-related-linux-features)

## Linuxカーネルとユーザー空間

### カーネルの役割

> **重要な概念**: Linuxカーネルはオペレーティングシステムの中核であり、ハードウェアとソフトウェアの間を仲介します。

Linuxカーネルはオペレーティングシステムの中核であり、ハードウェアとソフトウェアの間を仲介します。主な機能は次のとおりです。

* **プロセス管理**: プロセスの作成、スケジューリング、終了
* **メモリ管理**: 仮想メモリと物理メモリの割り当て
* **デバイス管理**: ハードウェアデバイスとの通信
* **システムコールインターフェース**: ユーザー空間のプログラムがカーネルのサービスにアクセスするための手段を提供

### ユーザー空間

ユーザー空間は、通常のアプリケーションが実行されるメモリ領域です。ユーザー空間のプログラムは、システムコールを通じてカーネルのサービスにアクセスします。

![Linuxのユーザー空間、カーネル空間、ハードウェアの各層。アプリケーションとシェルは、システムライブラリとシステムコールインターフェースを通じてカーネルサブシステムにアクセスし、デバイスドライバーはCPU、メモリ、ストレージ、ネットワークカードにアクセスする。](../.gitbook/assets/en-basics-01-linux-basics-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-01-linux-basics-0.html)

### システムコールの例

| システムコール | 説明                     | 関連コマンド         |
| ----------- | --------------------- | ------------------- |
| `fork()`    | 新しいプロセスを作成    | `ps`、`top`         |
| `exec()`    | プログラムを実行       | `bash`、`sh`        |
| `open()`    | ファイルを開く             | `cat`、`less`       |
| `read()`    | ファイルからデータを読み取る   | `cat`、`grep`       |
| `write()`   | ファイルにデータを書き込む    | `echo`、`tee`       |
| `socket()`  | ネットワークソケットを作成 | `netstat`、`ss`     |
| `clone()`   | 名前空間を作成      | `unshare`、`docker` |

### Linuxカーネルのアーキテクチャ

![層構造で示したLinuxカーネルのアーキテクチャ。アプリケーションとシェルはシステムライブラリとシステムコールインターフェースを通じてカーネルに入り、カーネルサブシステムはデバイスドライバーを通じてハードウェアを制御する。](../.gitbook/assets/en-basics-01-linux-basics-1.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-01-linux-basics-1.html)

## プロセス管理

### プロセスとスレッド

* **プロセス**: 独立したメモリ空間を持つ、実行中プログラムのインスタンス
* **スレッド**: プロセス内で実行される作業単位。同じプロセスのスレッドはメモリ空間を共有します。

### プロセスの状態

* **実行中**: CPU上で現在実行されている
* **待機中**: I/Oの完了またはイベントの発生を待っている
* **実行可能**: 実行可能だが、CPUの割り当てを待っている
* **ゾンビ**: 終了しているが、親プロセスが状態を確認していない
* **停止中**: 一時停止状態

### 主なプロセス管理コマンド

```bash
# View process list
ps aux

# Real-time process monitoring
top

# Enhanced real-time process monitoring
htop

# Terminate process
kill <PID>
killall <process-name>

# Background execution
command &

# Job management
jobs
fg %<job-number>
bg %<job-number>
```

## 名前空間

名前空間は、プロセスのグループを分離し、各グループがシステムリソースを独立して認識できるようにするLinuxカーネルの機能です。これはコンテナ技術の中核をなす要素です。

### 主な名前空間の種類

* **PID名前空間**: プロセスIDを分離し、コンテナが独自のPID 1（init）を持てるようにする
* **ネットワーク名前空間**: ネットワークスタック（インターフェース、IPアドレス、ルーティングテーブル、ファイアウォールなど）を分離する。コンテナネットワーキングの基盤となる
* **マウント名前空間**: マウントテーブルを分離する。ファイルシステムの内容とコンテナのルートを分離するには、適切なマウント／ルート設定が必要
* **UTS名前空間**: ホスト名とNISドメイン名（DNSドメイン名ではない）を分離し、各コンテナに一意のホスト識別子を与える
* **IPC名前空間**: プロセス間通信のリソース（共有メモリ、セマフォ、メッセージキューなど）を分離する。マイクロサービスアーキテクチャにおけるサービス分離で重要となる
* **ユーザー名前空間**: ユーザーIDとグループIDを分離し、セキュリティを強化するrootlessコンテナ実行をサポートする
* **cgroup名前空間**: cgroupのルートディレクトリを分離し、コンテナ内から見えるリソース制限を提供する
* **時間名前空間**: CLOCK_MONOTONIC/CLOCK_BOOTTIMEのオフセットを仮想化する（Linux 5.6以降）。リアルタイムの壁時計は仮想化しない

### 名前空間関連のコマンド

```bash
# Check process namespaces
ls -la /proc/<PID>/ns/

# Execute command in new namespace
sudo unshare --mount --net --pid --fork --mount-proc bash

# Enter existing process's namespace
sudo nsenter --target <PID> --net --pid bash

# Create and manage network namespaces
ip netns add <name>
ip netns exec <name> <command>

# Using user namespace for rootless container execution
unshare --user --map-root-user --mount --net bash

# Using time namespace (Linux 5.6+)
sudo unshare --time --fork bash
```

## cgroups（コントロールグループ）

cgroupsは、プロセスグループによるリソース使用を制限・分離するLinuxカーネルの機能です。コンテナのリソース制限を実装するために使用されます。クラウドネイティブ環境やKubernetesにおけるリソース管理の中核技術です。

### cgroupsの主な機能

* **CPU時間の制限**: プロセスグループが利用できるCPU時間を制限し、CPUコアを割り当てる
* **メモリ制限**: プロセスグループが利用できるメモリを制限し、OOM（メモリ不足）の動作を制御する
* **ブロックI/Oの制限**: ディスクI/Oの帯域幅を制限し、優先度を設定する
* **ネットワークトラフィック制御**: tc/eBPFとcgroupによる分類を組み合わせる。cgroup v2には、単独で使えるネットワーク帯域幅の設定項目はない
* **デバイスアクセス制御**: 特定のデバイスに対するアクセス制御と権限管理
* **PID制御**: プロセスの作成数を制限してfork爆弾を防ぐ
* **Freezer**: プロセスグループを一時停止・再開する（コンテナの一時停止に使用）
* **cpuset**: プロセスを特定のCPUコアやNUMAノードに割り当てる

### cgroups v1とv2

* **cgroups v1**: リソースの種類ごとに別々の階層構造を持つ。レガシーシステムで現在も使用されている
* **cgroups v2**: 一貫性のある管理を実現する統合された単一階層構造。最新のディストリビューションでデフォルト
* **ハイブリッドモード**: 互換性を維持しつつ新機能を利用するため、v1とv2を併用する

### cgroups関連のコマンド

```bash
# Check cgroups
ls -la /sys/fs/cgroup/                     # cgroups v2
ls -la /sys/fs/cgroup/cpu /sys/fs/cgroup/memory  # cgroups v1

# cgroups management through systemd (modern approach)
sudo systemctl set-property --runtime <service-name> CPUQuota=20%
sudo systemctl set-property --runtime <service-name> MemoryMax=1G
sudo systemctl set-property --runtime <service-name> IOWeight=500

# Check process cgroup
cat /proc/<PID>/cgroup

# Run only the example command inside a transient cgroup managed by systemd.
sudo systemd-run --scope -p CPUQuota=20% -p MemoryHigh=768M -p MemoryMax=1G sleep 60
# memory.max/high take one byte count or "max"; cpu.max takes quota and period.
# Do not move your shell into systemd-owned user.slice or edit its control files.

# Container runtime and cgroups
podman stats  # Monitor container resource usage
docker run --cpus=0.5 --memory=512m nginx  # Set resource limits
```

## ファイルシステム

### ファイルシステムの階層構造

Linuxは、単一のルートディレクトリ（`/`）から始まる階層型のファイルシステム構造を持ちます。

主なディレクトリ:

* `/bin`: 基本コマンド
* `/sbin`: システム管理コマンド
* `/etc`: システム設定ファイル
* `/home`: ユーザーのホームディレクトリ
* `/var`: 可変データ（ログ、キャッシュなど）
* `/tmp`: 一時ファイル
* `/usr`: ユーザープログラムとデータ
* `/proc`: プロセスとカーネルの情報（仮想ファイルシステム）
* `/sys`: システムとハードウェアの情報（仮想ファイルシステム）

### ファイルシステムの種類

* **ext4**: 一般的なLinuxファイルシステム。デフォルトはディストリビューションによって異なる
* **XFS**: 大容量のファイルシステムに適している
* **Btrfs**: スナップショットや圧縮などの高度な機能を提供する
* **OverlayFS**: 複数のディレクトリを単一のディレクトリとして表現する（コンテナで広く使用）
* **tmpfs**: メモリを基盤とする一時ファイルシステム。swapが無効化されていない限り、ページがswapに移動することがある

### マウントとボリューム

```bash
# Mount file system
mount -t <filesystem-type> <source> <mount-point>

# Check mounted file systems
mount
df -h

# Unmount file system
umount <mount-point>
```

## ネットワーキングの基礎

### ネットワークインターフェース

* **lo**: ループバックインターフェース（127.0.0.1）
* **eth0、ens3など**: 物理ネットワークインターフェース
* **docker0、cni0など**: 仮想ブリッジインターフェース（コンテナネットワーキング）

### ネットワーク設定コマンド

```bash
# Check network interfaces
ip addr show
ifconfig

# Check routing table
ip route
route -n

# Check network connections
netstat -tuln
ss -tuln

# Network packet analysis
tcpdump -i <interface>
```

### ネットワーク名前空間と仮想インターフェース

```bash
# Create network namespace
ip netns add <namespace-name>

# Create virtual ethernet pair
ip link add <veth1> type veth peer name <veth2>

# Connect virtual interface to namespace
ip link set <veth2> netns <namespace-name>
```

## セキュリティコンテキスト

### ユーザーとグループ

* **UID（ユーザーID）**: ユーザー識別子
* **GID（グループID）**: グループ識別子
* **root（UID 0）**: 管理者権限を持つ特別なユーザー

### ファイル権限

Linuxのファイル権限は、所有者、グループ、その他のユーザーそれぞれに対する読み取り（r）、書き込み（w）、実行（x）の権限で構成されます。

![ls -lの10文字の権限文字列が、ファイル種別を表す文字と、所有者・グループ・その他のユーザーそれぞれのr w xの3文字に分かれることを示す図。drwxr-xr--は、所有者にはすべての権限、グループには読み取りと実行、その他のユーザーには読み取りのみを許可するディレクトリとして解説されている。](../.gitbook/assets/en-basics-01-linux-basics-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-01-linux-basics-2.html)

### 権限関連のコマンド

```bash
# Change file permissions
chmod 755 <filename>  # rwxr-xr-x
chmod u+x <filename>  # Add execute permission for owner

# Change file owner
chown <user>:<group> <filename>

# Special permissions
chmod 4755 <filename>  # Set setuid
chmod 2755 <filename>  # Set setgid
chmod 1755 <filename>  # Set sticky bit
```

### SELinuxとAppArmor

* **SELinux（Security-Enhanced Linux）**: NSAが開発した強制アクセス制御システム
* **AppArmor**: プログラムごとのセキュリティプロファイルを使用するアクセス制御システム

```bash
# Check SELinux status
getenforce

# Only in a reviewed isolated lab: permissive disables enforcement system-wide.
# sudo setenforce 0
# Restore the original mode after investigation; do not use permissive as a generic fix.

# Check AppArmor status
aa-status

# AppArmor profile management
aa-enforce /etc/apparmor.d/<profile>
aa-complain /etc/apparmor.d/<profile>
```

## systemdとサービス管理

systemdは、最新のLinuxシステムで使われるinitシステム兼サービスマネージャーです。Kubernetesノード上のkubeletやcontainerdなどのコアサービスを管理するために使用されます。

### systemdの主な機能

* **サービス管理**: システムサービスの起動、停止、再起動、有効化／無効化
* **依存関係の管理**: サービス間の依存関係を自動管理し、並列起動する
* **ログ記録**: journaldによる統合ログ管理
* **タイマー**: cronの代わりに使えるタイマーユニット
* **リソース管理**: cgroupsを使ったサービスごとのリソース制限

### systemdのユニットの種類

* **service**: システムサービス（例: kubelet.service、containerd.service）
* **socket**: ソケットベースのアクティベーション
* **target**: ユニットのグループ（ランレベルに類似）
* **timer**: スケジュールされたタスク
* **mount**: ファイルシステムのマウント
* **device**: デバイスユニット

### systemdのコマンド

```bash
# Check service status
systemctl status kubelet
systemctl status containerd

# Service control
systemctl start <service>
systemctl stop <service>
systemctl restart <service>
systemctl reload <service>  # Reload configuration

# Set auto-start at boot
systemctl enable <service>
systemctl disable <service>

# Check service logs
journalctl -u kubelet -f  # Real-time logs
journalctl -u kubelet --since "1 hour ago"
journalctl -u kubelet --no-pager

# List all services
systemctl list-units --type=service
systemctl list-unit-files --type=service

# Check failed services
systemctl --failed

# Reload systemd configuration
systemctl daemon-reload
```

### systemdユニットファイルの作成

小規模なトレーニング用サービスを使って、ユニットの構造を確認します。systemctl cat kubeletでkubeletを調べてください。ディストリビューションまたはkubeadmが管理するユニットやドロップインを置き換えず、そのまま維持してください。

```ini
# /etc/systemd/system/linux-basics-demo.service
[Unit]
Description=Linux basics training service
Documentation=man:systemd.service(5)
Wants=network-online.target
After=network-online.target

[Service]
ExecStart=/usr/bin/sleep infinity
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

[systemdの自動起動とファイルの出所に関する原則](./07-systemd-autostart-file-origin.md)では、どのユニットが起動時に実行されるか、その理由、およびどのパッケージがユニットと実行ファイルを配置したかを追跡する方法を説明しています。

### systemdのリソース制限

以下のコマンドは、上記のトレーニング用ユニットを保存し、ラボVMでdaemon-reloadを完了していることを前提とします。これらの学習用制限を本番環境のkubelet/containerdに適用しないでください。

```bash
# CPU limit (20%)
sudo systemctl set-property --runtime linux-basics-demo.service CPUQuota=20%

# Memory limit (1GB)
sudo systemctl set-property --runtime linux-basics-demo.service MemoryMax=1G

# I/O weight setting (1-10000, default 100)
sudo systemctl set-property --runtime linux-basics-demo.service IOWeight=500

# Check settings
systemctl show linux-basics-demo.service | grep -E 'CPUQuota|MemoryMax|IOWeight'
```

## カーネルパラメーターとモジュール

### sysctlによるカーネルパラメーターの設定

sysctlは、実行中のカーネルパラメーターを照会・変更するツールです。Kubernetesクラスターの設定時に、ネットワークやシステムのパラメーターを調整するために不可欠です。

#### CNI固有のsysctl設定と調整例

以下の設定は、すべてのKubernetesノードで必須となるデフォルト値ではありません。選択したIPファミリー、CNI、Serviceプロキシの要件を確認してください。ブリッジのnetfilter設定は、br_netfilterを使用する構成にのみ適用されます。パフォーマンス、ARP、conntrackの値は、測定せずに本番環境へ適用しないでください。既存値を記録し、隔離されたトレーニング用VMを使用してください。

```bash
# Enable IP forwarding (required for container networking)
sudo sysctl -w net.ipv4.ip_forward=1
sudo sysctl -w net.ipv6.conf.all.forwarding=1

# Enable bridge traffic to pass through iptables (only for CNI configurations requiring bridge netfilter)
sudo sysctl -w net.bridge.bridge-nf-call-iptables=1
sudo sysctl -w net.bridge.bridge-nf-call-ip6tables=1

# Increase maximum file descriptor count
sudo sysctl -w fs.file-max=2097152

# Network performance tuning
sudo sysctl -w net.core.somaxconn=32768
sudo sysctl -w net.ipv4.tcp_max_syn_backlog=8192
sudo sysctl -w net.core.netdev_max_backlog=16384

# ARP cache settings (for large clusters)
sudo sysctl -w net.ipv4.neigh.default.gc_thresh1=80000
sudo sysctl -w net.ipv4.neigh.default.gc_thresh2=90000
sudo sysctl -w net.ipv4.neigh.default.gc_thresh3=100000

# Check current settings
sysctl net.ipv4.ip_forward
sysctl -a | grep bridge-nf-call

# Persistent settings (/etc/sysctl.conf or /etc/sysctl.d/*.conf)
cat <<EOF | sudo tee /etc/sysctl.d/99-kubernetes.conf
net.ipv4.ip_forward = 1
net.bridge.bridge-nf-call-iptables = 1
net.bridge.bridge-nf-call-ip6tables = 1
EOF

# Apply settings
sudo sysctl --system
```

### カーネルモジュールの管理

モジュールの要件は、ランタイム、CNI、ストレージの選択によって異なります。IPVSモードはKubernetes 1.35以降で非推奨です。以下のIPVSコマンドは、既存のIPVSクラスターにのみ使用してください。新しいクラスターで、一覧にあるすべてのモジュールをプリロードしないでください。

```bash
# Load modules
sudo modprobe overlay  # OverlayFS (container storage)
sudo modprobe br_netfilter  # Bridge networking
sudo modprobe ip_vs  # IPVS load balancing (kube-proxy IPVS mode)
sudo modprobe ip_vs_rr  # Round Robin algorithm
sudo modprobe ip_vs_wrr  # Weighted Round Robin
sudo modprobe ip_vs_sh  # Source Hashing

# Check loaded modules
lsmod | grep overlay
lsmod | grep br_netfilter

# Check module information
modinfo overlay

# Set auto-load at boot
cat <<EOF | sudo tee /etc/modules-load.d/kubernetes.conf
overlay
# Add br_netfilter only if required by the chosen CNI.
EOF

# Unload module
sudo modprobe -r <module-name>
```

### カーネルバージョンと機能の確認

```bash
# Check kernel version
uname -r

# Check kernel compile options
cat /boot/config-$(uname -r) | grep OVERLAY
cat /boot/config-$(uname -r) | grep NETFILTER

# Check available kernel features
cat /proc/filesystems  # Supported file systems
cat /proc/sys/net/ipv4/ip_forward  # IP forwarding status
```

## システムリソース制限

### ulimit - ユーザーごとのリソース制限

ulimitは、プロセスが使用できるシステムリソースを制限します。十分なリソースを確保するために、Kubernetesノードで調整が必要になる場合があります。

```bash
# Check current limits
ulimit -a

# Key limit items
ulimit -n      # Number of open file descriptors
ulimit -u      # Maximum number of processes
ulimit -m      # RSS limit; not enforced on modern Linux
ulimit -v      # Virtual memory size

# Change limits (current session)
ulimit -n 65536  # Increase file descriptors to 65536

# Persistent settings (/etc/security/limits.conf)
sudo tee -a /etc/security/limits.conf <<EOF
*               soft    nofile          65536
*               hard    nofile          65536
*               soft    nproc           32768
*               hard    nproc           32768
EOF

# Settings for specific users/groups
sudo tee -a /etc/security/limits.conf <<EOF
root            soft    nofile          65536
root            hard    nofile          65536
@docker         soft    nofile          65536
@docker         hard    nofile          65536
EOF
```

### PAMの制限設定

limits.confは、pam_limitsを使用する新しいログインセッションに適用されます。通常のsystemdシステムサービスには自動的に継承されません。LimitNOFILE/TasksMaxなどのサービス用ドロップインを使用してください。既存のセッションやプロセスには変更が反映されません。common-sessionの設定を重複して追加するのではなく、ディストリビューションのPAMチェーンを確認してください。

```bash
# Inspect the active configuration; PAM file names differ by distribution.
grep -R pam_limits.so /etc/pam.d
systemctl show kubelet -p LimitNOFILE -p TasksMax
```

### プロセスごとのリソース確認

```bash
# Check current resource limits for a process
cat /proc/<PID>/limits

# Check file descriptors for a specific process
find /proc/<PID>/fd -mindepth 1 -maxdepth 1 -printf '%f\n' | wc -l
```

## ログ管理

### journald - systemd統合ログ

journaldは、Kubernetesノード上のシステムサービスのログを管理するsystemdのログシステムです。

```bash
# Full system logs
journalctl

# Specific service logs
journalctl -u kubelet
journalctl -u containerd
journalctl -u docker

# Real-time logs (similar to tail -f)
journalctl -u kubelet -f

# Time range specification
journalctl --since "2025-11-24 10:00:00"
journalctl --since "1 hour ago"
journalctl --since yesterday
journalctl --until "2025-11-24 12:00:00"

# Filter by priority
journalctl -p err        # Error and higher severity (0-3)
journalctl -p warning    # Warnings and above
journalctl -p debug      # All including debug

# Change output format
journalctl -u kubelet -o json        # JSON format
journalctl -u kubelet -o json-pretty # Pretty JSON
journalctl -u kubelet -o cat         # Messages only

# Boot logs
journalctl -b           # Current boot logs
journalctl -b -1        # Previous boot logs
journalctl --list-boots # Boot list

# Check disk usage
journalctl --disk-usage

# Clean logs
journalctl --vacuum-time=7d   # Remove archived journal files older than 7 days
journalctl --vacuum-size=1G   # Remove oldest archived journals toward 1GiB total
```

### journaldの設定

```bash
# journald configuration file
sudo vi /etc/systemd/journald.conf

# Key configuration options
# Storage=persistent        # Persistent storage to disk
# SystemMaxUse=1G          # Maximum disk usage
# SystemKeepFree=500M      # Minimum free space
# MaxRetentionSec=1month   # Maximum retention period

# Apply configuration
sudo systemctl restart systemd-journald
```

### 従来のsyslog

一部のシステムでは、現在もsyslogを使用しています。

```bash
# syslog file locations
# /var/log/syslog         # Debian/Ubuntu
# /var/log/messages       # RHEL/CentOS

# Real-time log viewing
tail -f /var/log/syslog

# Log search
grep "kubelet" /var/log/syslog
grep -i "error" /var/log/syslog
```

### ログローテーション

通常のアプリケーションファイルにはlogrotateを使用してください。copytruncateではコピーと切り詰めの間に競合が発生し、ログ記録が失われる可能性があります。アプリケーションが対応している場合は、ログを再オープンする方法を優先してください。KubeletはCRIコンテナログのローテーションを独自に管理します。

```bash
# logrotate configuration
sudo vi /etc/logrotate.d/linux-basics-demo

# File content (only application text logs not managed by kubelet):
```

```text
/var/log/linux-basics-demo/*.log {
    daily
    rotate 7
    missingok
    notifempty
    compress
    delaycompress
    copytruncate
}
```

```bash
# Run rotation manually
sudo logrotate -f /etc/logrotate.d/linux-basics-demo
```

## DNSとネットワーク設定

### DNSの設定

ホストのresolv.confをNetworkManagerまたはsystemd-resolvedが管理している場合があるため、まず確認してください。8.8.8.8などのパブリックリゾルバーでは、cluster.localのServiceを解決できません。ClusterFirstのPodは、kubeletが設定するクラスターDNSを使用します。ホストのリゾルバーにクラスター検索サフィックスを追加しても、クラスターDNSへの接続性は得られません。

```bash
# On the Linux host
cat /etc/resolv.conf
cat /etc/hosts
# If a cluster is available, inspect its actual DNS Service address.
kubectl -n kube-system get service kube-dns
# Run inside an existing Pod with DNS utilities and ClusterFirst policy:
# nslookup kubernetes.default.svc.cluster.local
```

以下は、**Podのリゾルバーファイル形式**の例です。IP、名前空間、クラスターのドメイン名を実際の値に置き換えてください。ホストの設定にそのままコピーしないでください。

```text
nameserver <cluster-dns-service-ip>
search <namespace>.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

### systemd-resolved

最新のLinuxディストリビューションではsystemd-resolvedが使用されています。

```bash
# Check systemd-resolved status
systemctl status systemd-resolved

# Check DNS servers
resolvectl status

# DNS cache statistics
resolvectl statistics

# Clear DNS cache
resolvectl flush-caches
```

### ネットワーク設定ファイル

ディストリビューションがNetworkManagerとnetplanのどちらを使用しているか確認してください。netplanのYAMLは/etc/netplanに置くファイルの内容であり、シェルコマンドではありません。リモートのアドレスやルーティングを変更する前に復旧手段を準備し、netplan tryで検証してください。

```bash
nmcli connection show
nmcli device status
# On a netplan-based installation:
ls /etc/netplan
```

```yaml
# Example netplan file: replace eth0 with the actual interface name.
network:
  version: 2
  ethernets:
    eth0:
      dhcp4: true
```

```bash
sudo netplan generate
sudo netplan try
```

## 時刻同期

時刻同期は分散システムにおいて非常に重要です。Kubernetesクラスター内のすべてのノードで、正確な時刻を維持する必要があります。

### chronyd（推奨）

chronydは、変化するネットワーク状況に適したNTPクライアント／サーバーです。同期性能は、クロック、時刻ソース、設定によって異なります。

```bash
# Install chronyd (RHEL/CentOS)
sudo yum install chrony

# Install chronyd (Ubuntu/Debian)
sudo apt install chrony

# Check the installed unit: chronyd on RHEL/Amazon Linux, chrony on Debian/Ubuntu.
systemctl status chronyd

# Check time synchronization status
chronyc tracking

# NTP server list
chronyc sources

# Detailed information
chronyc sourcestats

# Manual time synchronization
# Only during a reviewed maintenance window; stepping can disrupt time-sensitive workloads.
# sudo chronyc makestep
```

### chronydの設定

RHEL系のシステムでは一般に/etc/chrony.confを使用します。Debian/Ubuntuでは/etc/chrony/chrony.confを使用します。パブリックサーバーに置き換える前に、ディストリビューションやプロバイダーの設定（EC2上のAmazon Time Sync Serviceを含む）を確認してください。以下は設定ファイルの内容です。

```text
# Choose an approved reachable time source.
server <approved-ntp-server> iburst
# Permit stepping only during the first three clock updates.
makestep 1.0 3
```

```bash
# Choose the unit actually installed on your distribution:
systemctl status chronyd.service  # RHEL/Amazon Linux
systemctl status chrony.service   # Debian/Ubuntu
chronyc tracking
chronyc sources
```

### timesyncd（ディストリビューション固有の選択肢）

Ubuntuは25.10でデフォルトの時刻サービスをchronyに切り替えました。それ以前のリリースやイメージではsystemd-timesyncdを使用している場合があります。有効にする時刻サービスは1つにしてください。show-timesyncはtimesyncd専用です。chronyはchronycで確認してください。

```bash
timedatectl status
# Only for installations using systemd-timesyncd:
timedatectl show-timesync --all
systemctl status systemd-timesyncd
```

```ini
# /etc/systemd/timesyncd.conf: use approved servers for this environment.
[Time]
NTP=<approved-ntp-server>
```

```bash
# After editing a timesyncd installation:
sudo systemctl restart systemd-timesyncd
```

### タイムゾーンの設定

```bash
# Check current time and timezone
timedatectl

# List timezones
timedatectl list-timezones

# Change timezone
sudo timedatectl set-timezone Asia/Seoul

# Manually set time (when NTP is disabled)
: "${LAB_TIME:?Set an intentional time for an isolated VM with NTP disabled}"
# sudo timedatectl set-time "$LAB_TIME"

# Enable/disable NTP
sudo timedatectl set-ntp true
```

## パッケージ管理

Kubernetesや関連ツールのインストールと管理にパッケージマネージャーを使用します。

### apt（Debian/Ubuntu）

```bash
# Update package list
sudo apt update

# Upgrade packages
sudo apt upgrade

# Install package
sudo apt install <package-name>

# Remove package
sudo apt remove <package-name>
sudo apt purge <package-name>  # Remove configuration files as well

# Search packages
apt search <keyword>

# Package information
apt show <package-name>

# List installed packages
apt list --installed

# Add repository (Kubernetes example)
set -o pipefail
: "${KUBERNETES_MINOR:?Choose a supported cluster-compatible minor, for example v1.37}"
sudo apt install -y ca-certificates curl gnupg
sudo mkdir -p -m 755 /etc/apt/keyrings
curl -fsSL "https://pkgs.k8s.io/core:/stable:/${KUBERNETES_MINOR}/deb/Release.key" | \
  sudo gpg --dearmor -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg
echo "deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/${KUBERNETES_MINOR}/deb/ /" | \
  sudo tee /etc/apt/sources.list.d/kubernetes.list

# Clean unnecessary packages
sudo apt autoremove
sudo apt autoclean
```

### yum/dnf（RHEL/CentOS/Fedora）

```bash
# Install package
sudo yum install <package-name>
sudo dnf install <package-name>  # Fedora/RHEL 8+

# Update packages
sudo yum update
sudo dnf update

# Remove package
sudo yum remove <package-name>
sudo dnf remove <package-name>

# Search packages
yum search <keyword>
dnf search <keyword>

# Package information
yum info <package-name>
dnf info <package-name>

# List installed packages
yum list installed
dnf list installed

# Add repository (Kubernetes example)
: "${KUBERNETES_MINOR:?Choose a supported cluster-compatible minor, for example v1.37}"
cat <<EOF | sudo tee /etc/yum.repos.d/kubernetes.repo
[kubernetes]
name=Kubernetes
baseurl=https://pkgs.k8s.io/core:/stable:/${KUBERNETES_MINOR}/rpm/
enabled=1
gpgcheck=1
gpgkey=https://pkgs.k8s.io/core:/stable:/${KUBERNETES_MINOR}/rpm/repodata/repomd.xml.key
exclude=kubelet kubeadm kubectl cri-tools kubernetes-cni
EOF

# Clean cache
sudo yum clean all
sudo dnf clean all
```

### パッケージバージョンの固定

Kubernetesコンポーネントにはバージョン互換性の要件があるため、自動更新を防ぐ必要があります。

```bash
# apt (Ubuntu/Debian)
sudo apt-mark hold kubelet kubeadm kubectl

# Remove apt hold
sudo apt-mark unhold kubelet kubeadm kubectl

# DNF: install the distribution-supported versionlock plugin first.
# Alternatively, use the Kubernetes repository exclusions shown above.
sudo dnf versionlock add kubelet kubeadm kubectl

# Remove the versionlock entry
sudo dnf versionlock delete kubelet kubeadm kubectl
```

## Linuxの基本コマンド

### ファイルとディレクトリの管理

```bash
ls -la           # List files (including hidden)
cd <directory>   # Change directory
pwd              # Print current directory
mkdir -p <path>  # Create directory (create parent directories if needed)
rm -rf <path>    # Remove files/directories
cp -r <source> <destination> # Copy files/directories
mv <source> <destination>    # Move or rename files/directories
find <path> -name "<pattern>" # Search files
```

### テキスト処理

```bash
cat <file>        # Output file contents
less <file>       # View file contents page by page
grep "<pattern>" <file> # Search pattern in file
sed 's/<pattern>/<replacement>/' <file> # Text substitution
awk '{print $1}' <file> # Text processing
```

### システム情報

```bash
uname -a         # Kernel information
lsb_release -a   # Distribution information
free -h          # Memory usage
df -h            # Disk usage
du -sh <path>    # Directory size
```

### プロセスとサービスの管理

```bash
systemctl status <service> # Check service status
systemctl restart <service> # Or use start/stop as separate subcommands
journalctl -u <service> # View service logs
```

## コンテナ関連のLinux機能

### OverlayFS

OverlayFSは、複数のディレクトリを単一のディレクトリとして表現するユニオンマウント型のファイルシステムです。Dockerなどのコンテナランタイムが、イメージのレイヤーを実装するために使用します。

### ネットワークブリッジとNAT

Dockerのデフォルトブリッジネットワークでは、外部とのトラフィックにブリッジとNATを使用します。KubernetesのCNI実装では、ルーティング、オーバーレイ、VPCネイティブネットワーキングが使われる場合があります。Pod間のトラフィックが常にNATされるわけではありません。

![単一ホストでのDockerブリッジネットワーキング。2つのコンテナがvethペアを介してdocker0ブリッジに接続し、外部インターネットへ到達するトラフィックはiptablesのNATルールとホストのeth0インターフェースを通過する。](../.gitbook/assets/en-basics-01-linux-basics-10.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-01-linux-basics-10.html)

### システムコールのフィルタリング（seccomp）

seccomp（Secure Computing Mode）は、プロセスが利用できるシステムコールを制限するLinuxカーネルの機能です。コンテナのセキュリティ強化に使用されます。

### ケイパビリティの制限

Linuxのケイパビリティは、従来のroot権限をより小さな権限単位に分割します。コンテナに必要なケイパビリティのみを付与することで、セキュリティを強化できます。

主なケイパビリティ:

* `CAP_NET_ADMIN`: ネットワーク設定の変更
* `CAP_SYS_ADMIN`: システム管理タスク
* `CAP_CHOWN`: ファイル所有者の変更
* `CAP_DAC_OVERRIDE`: ファイル権限の回避

## まとめ

Linuxの基礎と機能は、Kubernetesやコンテナ技術を理解するうえで不可欠です。このドキュメントで扱った主なトピックをまとめます。

### 中核技術

* **名前空間とcgroups**: コンテナの分離とリソース管理の基盤
* **OverlayFS**: コンテナイメージのレイヤー構造の中核
* **systemd**: Kubernetesノードのサービス管理

### 運用に不可欠な知識

* **カーネルパラメーターの調整**: sysctlによるネットワークとシステムの最適化
* **モジュール管理**: CNIプラグインとストレージドライバーのサポート
* **ログ管理**: journaldによるシステムログとサービスログの分析
* **時刻同期**: 分散システムにおける整合性の維持

### トラブルシューティング

* **リソース制限**: ulimitとcgroupsによるリソース管理
* **ネットワーキング**: DNS、ブリッジ、iptablesの設定
* **パッケージ管理**: Kubernetesコンポーネントのバージョン管理

このLinuxの基礎知識を身につければ、Kubernetes環境の問題を効率的にトラブルシューティングし、クラスターを最適化して、安定して運用できるようになります。

## クイズ

この章で学んだ内容を確認するには、[Linux Basics Quiz](../quizzes/basics/01-linux-basics-quiz.md)に挑戦してください。

## 参考資料

* [The Linux Documentation Project](https://tldp.org/)
* [Linux Kernel Documentation](https://www.kernel.org/doc/)
* [Linux Namespaces](https://man7.org/linux/man-pages/man7/namespaces.7.html)
* [Control Groups v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html)

## 検証用参考資料

- https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html
- https://kubernetes.io/docs/concepts/architecture/cgroups/
- https://man7.org/linux/man-pages/man7/time_namespaces.7.html
- https://man7.org/linux/man-pages/man2/getrlimit.2.html
- https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html
- https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html
- https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html
- https://www.freedesktop.org/software/systemd/man/latest/journalctl.html
- https://kubernetes.io/docs/concepts/cluster-administration/logging/
- https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/install-kubeadm/
- https://ubuntu.com/about/release-cycle
- https://www.debian.org/releases/
- https://www.centos.org/centos-linux-eol/
- https://documentation.ubuntu.com/server/how-to/networking/timedatectl-and-timesyncd/
- https://aws.amazon.com/amazon-linux-2/faqs/
- https://docs.aws.amazon.com/linux/al2023/ug/ec2.html
- https://github.com/logrotate/logrotate/blob/main/logrotate.8.in
- https://github.com/linux-pam/linux-pam/blob/master/modules/pam_limits/limits.conf.5.xml
