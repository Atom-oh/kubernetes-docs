# コンテナを支えるカーネル機能

> **サポート対象バージョン**: Linux 6.1 / 6.12 / 6.18 (Amazon Linux 2023)、Kubernetes 1.25+ (cgroup v2)
> **最終更新日**: 2026年10月16日

## このドキュメントの内容

- どのカーネル機能を組み合わせてコンテナが作られるのか、そして「コンテナ」というカーネルオブジェクトは存在しないということ
- cgroup v1 から v2 への移行で、運用上実際に何が変わったのか（特に OOM の診断）
- Kubernetes のネットワーキングにおける netfilter と conntrack の位置づけ

## まず、カーネルに「コンテナ」は存在しない

これがコンテナを理解する出発点です。`struct container` は存在せず、コンテナを作成する単一の syscall もありません。

コンテナとは、**複数の独立したカーネル機能を組み合わせて作られる慣習的な仕組み**です。ランタイム（containerd、runc）がプロセスを起動するとき、これらの機能をまとめて適用します。

| 目的 | カーネル機能 |
|---|---|
| **何が見えるか**（分離） | namespaces |
| **どれだけ使えるか**（制限） | cgroups |
| **何ができるか**（権限） | capabilities、seccomp、LSM (AppArmor/SELinux) |
| **ファイルシステムをどう構成するか** | overlayfs (union mount) |
| **トラフィックがどう流れるか** | veth、bridge/route、netfilter |

この仕組みが組み合わせであることから、実務上、次の2つの結論が導かれます。

**第一に、分離は完全に二者択一ではありません。** 一部の namespace を共有し、ほかを分離できます。Kubernetes Pod はまさにその例です。同じ Pod 内のコンテナはネットワークと IPC の namespace を**共有**し、mount と PID の namespace は通常**分離**されます。そのため、Pod 内のコンテナ同士は `localhost` 経由で通信できます（ネットワークを共有）が、互いのファイルシステムは見えません（mount が別々）。

**第二に、忘れた分離設定は、気づかれない抜け穴になります。** カーネルは「コンテナを作る」という処理を知らないため、ランタイムが seccomp プロファイルを適用しなければ、ワークロードはその制限なしで実行されます。コンテナのセキュリティがランタイムとポリシーの設定にかかっているのはこのためです。

## Namespaces: 何が見えるか

namespace は**カーネルリソースの「名前空間」を分離する**ため、同じ名前や番号でも、namespace が異なれば別のものを指します。

| Namespace | 分離するもの | Pod 内での扱い |
|---|---|---|
| **mnt** | マウントポイント | コンテナごと |
| **pid** | プロセス ID | コンテナごと（`shareProcessNamespace: true` の場合は Pod 内で共有） |
| **net** | インターフェース、ルーティングテーブル、netfilter ルール、ソケット、ポート | **Pod ごとに共有** |
| **ipc** | System V IPC、POSIX メッセージキュー | Pod 内で共有 |
| **uts** | hostname、domainname | Pod 内で共有 |
| **user** | UID/GID マッピング | デフォルトでは未使用（下記参照） |
| **cgroup** | cgroup のルートパス | コンテナごと |
| **time** | 起動時刻、単調増加クロック (5.6+) | 未使用 |

### net namespace が Pod の境界である理由

Pod の ID はここで決まります。Kubernetes は Pod ごとに1つの net namespace を作成し（pause コンテナが保持します）、**その Pod 内のすべてのコンテナを同じ net namespace に配置します**。

その結果、次のようになります。

- Pod 内のコンテナは**同じ IP と同じポート空間**を共有する → 1つの Pod 内で2つのコンテナがどちらも 8080 にバインドすることはできない
- `localhost` による通信が可能 → サイドカーパターンの基盤
- **netfilter ルールも net namespace ごとに分離される** → そのため、サイドカーメッシュの init container は Pod の net namespace 内に iptables ルールを設定でき、そのルールはノード全体には影響しない（[VPC Lattice Kernel Datapath](../service-mesh/vpc-lattice/07-kernel-datapath.md) を参照）
- ルーティングテーブルも別々 → Pod 内の `ip route` はノードのものではない

### user namespace: 長い間デフォルトではなかった理由

user namespace は、コンテナの UID/GID をホスト上の別の範囲にマッピングします。これにより、コンテナから脱出した場合の多くの操作で権限を下げられますが、カーネルの脆弱性やその他の権限昇格経路に対する封じ込めを**保証するものではありません**。

それでも長い間デフォルトにならなかった理由は、**ファイルの所有権**です。ボリューム上のファイルはホストの UID で記録されます。コンテナ側から別の UID に見えると、権限が一致しません。これを解決するには、マウント時に UID を変換する必要があり（idmapped mounts、kernel 5.12+）、ストレージドライバーと CSI も対応していなければなりません。

### Kubernetes の user namespace 対応状況

[Kubernetes feature gates のリファレンス](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/)と[v1.36 GA の発表](https://kubernetes.io/blog/2026/04/23/kubernetes-v1-36-userns-ga/)によると、成熟度の段階は次のとおりです（設計: [KEP-127](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/127-user-namespaces/kep.yaml)）。

| 段階 | バージョン |
|---|---|
| alpha | v1.25 |
| beta | v1.30 (v1.33 からデフォルトで有効) |
| **stable (GA)** | **v1.36** |

feature gate は `UserNamespacesSupport` で、kubelet と kube-apiserver に適用されます。**v1.36 から GA となるため、feature gate を有効にしなくても `hostUsers: false` が機能します。**

::: warning 要確認
これらの成熟度段階は upstream Kubernetes のものです。**EKS がそのバージョンを提供しているか、また、お使いのコンテナランタイムと CSI ドライバーが idmapped mounts に対応しているかは、別途確認が必要です。** 導入前に、EKS のサポート対象バージョンとランタイム／ストレージの組み合わせを確認してください。
:::

Linux 上で実機検証した内容（クラスター上では未検証）: [mount namespace によって2つのプロセスが同じパスを開き、異なるファイルを読み取る仕組みを EKS Pod の ConfigMap ボリュームに適用する方法](https://blog.atomai.click/eks-root-user-mode/)（韓国語）。

## cgroups: どれだけ使えるか

cgroups（control groups）は、**プロセスのグループによるリソース使用量を測定し、制限します。** Kubernetes の `requests`/`limits` が最終的に反映される場所です。

### v1 と v2 の構造上の違い

| 項目 | cgroup v1 | cgroup v2 |
|---|---|---|
| **階層構造** | コントローラー（cpu、memory、blkio…）ごとに**別々のツリー** | **統合された単一のツリー** |
| **プロセスの所属先** | コントローラーごとに別のグループに所属できる | ちょうど1つのグループに所属する |
| **メモリと IO の連携** | 困難（別々のツリー間では連携できない） | 可能（同じツリー内） |
| **圧力情報** | なし | **PSI** (`cpu.pressure`、`memory.pressure`、`io.pressure`) |
| **CPU 制限の表現** | `cpu.cfs_quota_us` / `cpu.cfs_period_us` | `cpu.max`（1つのファイルに「quota period」を記述） |
| **メモリ制限の表現** | `memory.limit_in_bytes` | `memory.max` と `memory.high`（ソフトな圧力制御） |
| **AL2023 EKS AMI** | - | **デフォルト** |

v1 の「コントローラーごとに別々のツリー」という構造が実際に問題となったのは、**メモリ回収と IO の連携**です。メモリが不足してページキャッシュを破棄する必要があるとき、その回収処理自体がディスク IO を発生させますが、v1 では2つのコントローラーが互いの状況を把握できませんでした。v2 の統合ツリーでは、両方を同じ階層で扱えます。

### 2026年10月の更新: cgroup v1 の非推奨化が進行中

Kubernetes ブログで cgroup v1 から v2 への移行状況がまとめられています（[The Shift to cgroup v2 in Kubernetes](https://kubernetes.io/blog/2026/10/06/kubernetes-cgroups-v2-shift/)、2026年10月6日）。cgroup v2 の管理機能は v1.25 から stable で、cgroup v1 のサポートは v1.31 からメンテナンスモードに入っています。**v1.35 以降、kubelet の `failCgroupV1` はデフォルトで `true` となり、cgroup v1 のノードでは kubelet がデフォルトで起動しなくなります。** kubelet の設定で `failCgroupV1: false` にすると一時的に上書きできますが、完全な削除は KEP-5573 で追跡されています。kubeadm クラスターでは、kubelet v1.35 以降の場合、SystemVerification の事前チェックで cgroup v1 はエラーとして扱われます（古い kubelet では警告）。v1.35 より前のリリースを使用している場合は、アップグレード前にすべての Linux ノードを cgroup v2 に移行してください。

### 運用上の最大の変化: OOM の診断

cgroup v2 について、必ず知っておくべき事実があります。

> **`memory.current` にはページキャッシュが含まれます。**

したがって、アプリケーションが実際に保持しているメモリ（anon/RSS）が制限を大きく下回っていても、多数のファイルを読み込むとページキャッシュが蓄積し、`memory.current` が制限に達することがあります。

ここで重要な違いがあります。**ページキャッシュは回収可能です。** 通常は、カーネルが制限に達するとページキャッシュを破棄して空きを作るため、OOM は発生しません。問題は、**メモリ回収が割り当てに追いつかない場合**に起きます。そのとき OOM killer が作動します。

実務上の注意点:

| 誤解 | 実際のところ |
|---|---|
| 「`memory.current` が制限に近いので、まもなく OOM になる」 | 回収可能なファイルキャッシュが含まれている場合がある。内訳を決めつけず、anon/file/kernel の使用量と圧力を確認する |
| 「RSS だけ見ればよい」 | RSS が低くても、回収が追いつかなければ OOM は発生する |
| 「制限を上げれば解決する」 | 原因が回収の遅さなら、再発する |

**診断時に確認する値:**

| ファイル／値 | 意味 |
|---|---|
| `memory.current` | 現在の使用量（ページキャッシュを含む） |
| `memory.stat` → `anon` | 匿名メモリ（アプリケーションが実際に保持しているメモリ） |
| `memory.stat` → `file` | ページキャッシュ |
| `memory.events` → `oom` / `oom_kill` | OOM の発生数／OOM による kill 数 |
| `memory.events` → `high` / `max` | ソフト／ハード制限に達した回数 |
| `memory.pressure` (PSI) | メモリ圧力によって**処理が停滞した時間の割合** |

**PSI は特に有用です。** 使用量（どれだけ使っているか）ではなく、**圧力**（その結果、どれだけ長く待たされたか）を示すためです。`memory.pressure` の `some avg10` が上昇している場合、メモリ回収に時間を費やしています。これは使用量のグラフだけでは分かりません。

### CPU 制限とスロットリング: 使用率が低くても遅くなる理由

CPU 制限は**帯域幅の制限**です。`cpu.max` が `20000 100000` の場合、「100ms の期間あたり最大 20ms」という意味です。

直感に反することが起きます。アプリケーションが複数のスレッドで短時間に処理を実行すると、**期間の早い段階で割り当て量を使い切り、期間が終わるまで強制的に停止させられます。** 平均使用率はわずか 20% に見える一方で、レイテンシは急増します。

スレッドが複数あると、さらに悪化します。4つのスレッドが同時に実行される場合、20ms の割り当て量は実時間で 5ms のうちに消費されます。残りの 95ms は待ち時間になります。

**診断方法:** `cpu.stat` の `nr_throttled`（スロットリングされた期間数）と `throttled_usec`（スロットリングの合計時間）を確認します。`nr_throttled` が `nr_periods` に対して無視できない割合なら、制限が原因です。

**対処の方向性**（requests/limits の設計については[リソース最適化](../ops/10-resource-optimization.md)を参照）:

- 制限を引き上げるか、解除する（ノードの安定性とのトレードオフ）
- アプリケーションのスレッド数を制限に合わせる（JVM の `-XX:ActiveProcessorCount`、Go の `GOMAXPROCS` など）。**コンテナが認識する CPU 数と実際の quota の不一致が、根本原因であることがよくあります**
- `cpu.pressure` PSI で実際の停滞時間を確認する

## 権限: 何ができるか

分離（namespaces）と制限（cgroups）を設定しても、プロセスが実行できる**操作**を減らすには、別の層が必要です。

| 機能 | 役割 | Kubernetes での設定 |
|---|---|---|
| **capabilities** | root 権限を細かい単位で付与／削除する (`CAP_NET_ADMIN`、`CAP_SYS_ADMIN` など) | `securityContext.capabilities.add/drop` |
| **seccomp** | 許可する **syscall** の集合を制限する | `securityContext.seccompProfile` (`RuntimeDefault` を推奨) |
| **LSM** (AppArmor/SELinux) | ポリシーでファイルやネットワークへのアクセスを制御する | `securityContext.appArmorProfile` など |
| **no_new_privs** | setuid バイナリーによる権限昇格を防ぐ | `allowPrivilegeEscalation: false` |

この3つの層は、それぞれ異なる問いに答えます。capabilities は「この権限を持っているか」、seccomp は「この syscall を呼び出してよいか」、LSM は「このオブジェクトに触れてよいか」を扱います。**どれか1つだけでは不十分で、組み合わせるのが一般的です。**

`CAP_NET_ADMIN` については触れておく価値があります。サイドカーメッシュの init container は iptables ルールを設定するためにこれを必要とします。そのため、メッシュを導入すると、「この Pod が NET_ADMIN を持っているのはなぜか」というセキュリティレビュー上の問いが生じます。

## netfilter と conntrack: Kubernetes ネットワーキングの実態

### netfilter

netfilter は、カーネルのネットワークスタック内の定められた位置に**フック**を提供するフレームワークです。`iptables`、`nftables`、`ipvs` はすべて、それらのフックを使うユーザー空間のツール、またはその上に構築された実装です。

主なフックポイント:

| フック | タイミング |
|---|---|
| `PREROUTING` | パケット到着後、ルーティングの判断より**前**（DNAT の位置） |
| `INPUT` | ローカルプロセス宛てのパケット |
| `FORWARD` | 通過するパケット |
| `OUTPUT` | ローカルから送出されるパケット |
| `POSTROUTING` | ルーティングの**後**、送出の直前（SNAT/MASQUERADE の位置） |

Kubernetes でこれらのフックが使われる箇所:

- **Service ClusterIP → Pod IP の変換**: `PREROUTING`/`OUTPUT` での DNAT
- **Pod → 外部トラフィックの送信元変換**: `POSTROUTING` での MASQUERADE
- **NetworkPolicy**: CNI が `FORWARD` などにルールを挿入する（Calico の iptables dataplane）
- **サイドカーメッシュによるトラフィックのインターセプト**: Pod の net namespace 内で `OUTPUT`/`PREROUTING` に REDIRECT を設定

### kube-proxy のモード: iptables、IPVS、nftables

Service の実装には3つの方式があり、**2025～2026年に状況が変化しました。**

| モード | ルール評価 | 状況 |
|---|---|---|
| **iptables** | ルールチェーンの検索コストはルールの配置に依存する。現行の kube-proxy は更新を最適化している | 明示的に変更されていない場合のデフォルト。インストールされた実装を確認する |
| **IPVS** | カーネル内の L4 ロードバランサー。ハッシュベースの O(1) | **Kubernetes 1.35 (2025年12月) で非推奨**。1.40 でデフォルト無効化、1.43 で削除する予定 |
| **nftables** | O(1) の検索に加え、**ルールを増分更新** | **Kubernetes 1.33 で GA** (1.29 で alpha → 1.31 で beta)。ワーカーノードに **kernel 5.13+** が必要 |

読み解く際のポイント:

- **大規模クラスターでは、iptables モードのボトルネックはルール数と更新コストです。** Service と Endpoint が増えるほど kube-proxy の同期に時間がかかり、その間、ルールは最新の状態ではありません。
- **IPVS を実行している場合は、移行計画が必要です。** upstream は 1.40 でのデフォルト無効化、1.43 での削除を予定しています。計画時には、保守されている [KEP-5495 のスケジュール](https://github.com/kubernetes/enhancements/blob/master/keps/sig-network/5495-deprecate-ipvs-mode-in-kube-proxy/README.md)を確認してください。推奨される移行先は nftables モードです。
- AL2023 ノードは kernel 6.x を実行するため、nftables モードに必要なカーネル要件を満たしています。
- nftables が GA になっても、**デフォルトは引き続き iptables**です。明示的に切り替える必要があります。

### conntrack: インシデントの最も一般的な原因

netfilter が NAT を行うには、**接続を記憶しておく**必要があります。送信時にアドレスを書き換えたなら、戻りの通信では元に戻さなければなりません。この記憶を保持するカーネルテーブルが `nf_conntrack` です。

kube-proxy の netfilter モードでは、Service の NAT にコネクショントラッキングを使います。ただし、**NAT を行わないトラフィックも追跡される場合があり**、headless Service、外部 Endpoint、eBPF の実装では経路が異なります。すべての Kubernetes Service が必ず1つの DNAT 経路を通ると考えてはいけません。

**問題の核心は、テーブルが枯渇したときに何が起きるかです。** 目立ったエラーは発生しません。新しい接続は**気づかれないまま破棄**され、アプリケーション側では接続タイムアウトや接続拒否として現れます。アプリケーション側から原因を特定する方法はありません。

| 観測箇所 | 意味 |
|---|---|
| `/proc/sys/net/netfilter/nf_conntrack_count` | 現在のエントリー数 |
| `/proc/sys/net/netfilter/nf_conntrack_max` | 上限 |
| `conntrack -S` → `insert_failed` | 挿入失敗。これだけで枯渇の証拠とせず、count/max、drop、カーネルログと照らし合わせる |
| `conntrack -S` → `drop` | 破棄されたパケット |
| `dmesg` → `nf_conntrack: table full, dropping packet` | カーネル警告 |

**EKS 固有の注意点が1つあります。** kube-proxy も conntrack の値を管理し、**EKS ではデフォルトで `kube-proxy-config` ConfigMap が提供され、コマンドライン引数より優先されます。** そのため、ノード上の sysctl を引き上げても、kube-proxy によって元の値に戻されることがあります。正しい方法は、ConfigMap の `conntrack.maxPerCore`/`conntrack.min` を調整し、kube-proxy DaemonSet を再起動することです。

`nf_conntrack_max` を引き上げると、**ノードのメモリ使用量が増えます。** エントリーごとにメモリを消費するため、上限なく引き上げることはできません。ノードのサイズに合わせる必要があります。具体的な設定については[EKS ノードのカーネルチューニング](./03-eks-node-tuning.md)を参照してください。

::: warning 有効な kube-proxy 設定を確認する
過去の Bottlerocket の報告では、ノードの sysctl 値が kube-proxy によって上書きされていました。`--config` が使われている場合は、上書きされる CLI フラグではなく、**有効な設定**（`conntrack.maxPerCore` と `conntrack.min`）を編集してください。両方を 0 にすると、上限の設定を意図的にノードの sysctl に委ねます。デプロイ済みのアドオン／バージョンでの挙動を確認し、ノードに適用された値を検証してください。ノードのメモリ予算も確保してください。
:::

過去の問題は、現在の Bottlerocket のすべてのリリースで同じ挙動があることを示す証拠ではありません。ロールアウト後に有効な設定と実際の sysctl を確認してください。

### conntrack の圧力を軽減する

負荷そのものを軽減する方法があります。

- headless Service は Service VIP の DNAT を避けますが、**conntrack を本質的に回避するわけではありません**。
- Cilium は eBPF map によって kube-proxy/netfilter の機能を置き換えられます。Cilium 独自の追跡／map の圧力と、残っている netfilter 経路を測定してください。
- 接続の再利用により接続の入れ替わりを減らせます。確立済み接続の容量とタイムアウトの挙動を両方確認してください。

## overlayfs: イメージレイヤーの構成方法

コンテナイメージのレイヤーを、1つのファイルシステムとして見せる仕組みは**ユニオンマウント**であり、具体的には `overlayfs` です。

構成要素は3つあります。

| レイヤー | 役割 |
|---|---|
| **lowerdir** | 読み取り専用: イメージレイヤー（複数を重ねられる） |
| **upperdir** | 書き込み可能: コンテナによる変更 |
| **merged** | コンテナから見える統合ビュー |

運用上重要な特性は**copy-up**です。lowerdir のファイルを変更すると、まず**ファイル全体が upperdir にコピーされてから**変更されます。そのため、次のようになります。

- **大きなファイルを少しだけ変更しても、ファイル全体のコピーコストがかかります。** 1GB のファイルの1バイトを変更する場合でも、1GB がコピーされます
- コンテナ内で大量に書き込むと、ノードのディスク（エフェメラルストレージ）を消費します
- **書き込みの多いパスにはボリュームを使います**（emptyDir、PVC など）

## まとめ

- カーネルに「コンテナ」は存在しません。コンテナは、namespaces（分離）+ cgroups（制限）+ capabilities/seccomp/LSM（権限）+ overlayfs（ファイルシステム）+ netfilter（ネットワーク）の**組み合わせ**です。そのため、分離は選択的であり、設定し忘れた分離は気づかれない抜け穴になります。
- **net namespace が Pod の境界です。** IP／ポート空間の共有、`localhost` による通信、Pod 単位の netfilter ルールは、すべてこれに由来します。
- cgroup v2 では、**`memory.current` にページキャッシュが含まれます。** OOM の診断では、`memory.stat` → `anon`、`memory.events`、**PSI (`memory.pressure`)** をあわせて確認する必要があります。
- CPU 制限は**帯域幅の制限**であるため、使用率が低くてもスロットリングによってレイテンシが急増します。`cpu.stat` → `nr_throttled` が証拠になります。
- kube-proxy では、**nftables が 1.33 で GA となり、IPVS は 1.35 で非推奨になりました**。upstream は IPVS を 1.40 でデフォルト無効化し、1.43 で削除する予定です。デフォルトは引き続き iptables です。
- conntrack が枯渇すると、新しい接続が破棄されることがあります。count/max、drop/insert カウンター、ログで診断し、制限を変更する前に有効な kube-proxy 設定を確認してください。

次の記事: [カーネルのネットワークスタック](./02-network-stack.md)では、パケットが通る経路全体を順に説明します。

## 参考資料

- [Control Group v2: Linux kernel documentation](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [PSI - Pressure Stall Information](https://docs.kernel.org/accounting/psi.html)
- [namespaces(7): Linux manual](https://man7.org/linux/man-pages/man7/namespaces.7.html)
- [KEP-127: Support User Namespaces](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/127-user-namespaces/README.md)
- [bottlerocket-os/bottlerocket#4221: conntrack limit not applied](https://github.com/bottlerocket-os/bottlerocket/issues/4221)
- [NFTables mode for kube-proxy (Kubernetes Blog)](https://kubernetes.io/blog/2025/02/28/nftables-kube-proxy/)
- [KEP-5495: Deprecate IPVS mode in kube-proxy](https://github.com/kubernetes/enhancements/blob/master/keps/sig-network/5495-deprecate-ipvs-mode-in-kube-proxy/README.md)
- [Running kube-proxy in nftables Mode: EKS Best Practices](https://docs.aws.amazon.com/eks/latest/best-practices/nftables.html)
- [Increase nf_conntrack_max limit on EKS nodes](https://repost.aws/knowledge-center/eks-increase-nf-conntrack-max-limit)
- [Amazon EKS-Optimized Amazon Linux 2023 AMIs](https://aws.amazon.com/blogs/containers/amazon-eks-optimized-amazon-linux-2023-amis-now-available/)
