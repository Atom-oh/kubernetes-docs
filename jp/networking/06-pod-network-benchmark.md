# Pod ネットワークベンチマーク：同一ノード、同一 AZ、AZ 間、および DNS の ndots

> **記録されたテスト環境**：Kubernetes 1.36（Amazon EKS）、Amazon VPC CNI v1.21.1、kube-proxy iptables モード  
> **測定日**：2026年9月2日 · **内容レビュー**：2026年9月12日

このページでは、2026年9月2日に `fsi-demo-cluster`（ソウル）で実施したベンチマークレポートを保存しています。対象は Pod 間 RTT、HTTP/gRPC レイテンシ、iperf3 スループット、DNS クエリ数です。これらの実行では、AZ をまたぐとレイテンシが増加し、2つのノード間パスでは同程度のスループットが得られました。ただし、これは AZ に依存しない帯域幅の保証を示すものではありません。測定1～2のアプリケーショントラフィックには Pod IP を直接使用しました。測定3ではそのコストをモデル化し、測定4では既存の `kube-dns` ClusterIP を使用しました。報告された10クエリの DNS 探索は、このリゾルバー、検索リスト、および応答シーケンスに依存するものであり、すべての EKS Pod に当てはまるわけではありません。過去のバージョンと測定値は保持されていますが、監査では EKS ベンチマークを再実行しておらず、請求書も確認していません。

![ノード A（ap-northeast-2a）上のクライアント Pod が、同一ノード上のサーバー Pod、同じ AZ のノード B 上のサーバー Pod、および ap-northeast-2b のノード C 上のサーバー Pod に到達する様子（RTT 0.040 / 0.339 / 0.544 ms、単一フロー 29.97 / 4.96 / 4.96 Gbps）。](../.gitbook/assets/en-networking-06-pod-network-benchmark-0.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-06-pod-network-benchmark-0.html)

この図は、テスト時のトポロジーを記録したものです。図の +0.21 ms はこれらの実行間で観測された差であり、$4.47 は以下で説明する過去の十進 GB ベースのコストモデルです。確認済みの請求額でも、AZ ごとに一律に適用されるコストでもありません。

## 要点：測定結果

1. **報告された RTT**：同一ノード **0.040 ms** → 同一 AZ **0.339 ms** → AZ 間 **0.544 ms**（ping、200プローブの平均）。観測された差は、2つのノード間パスで +0.21 ms、同一ノードとの比較で +0.50 ms です。
2. **HTTP p50 / p99**（fortio、100 qps、4接続、keepalive、60秒）：0.259 / 0.350 ms → 0.461 / 0.667 ms → 0.704 / 0.812 ms。アプリケーションから見ても同じ段階的な増加が確認されました。
3. **報告された帯域幅**：単一 TCP フローでは、どちらのノード間パスも **4.96 Gbps** に到達し、8フローでは **9.94 Gbps** に達しました。これは m5.xlarge の10 Gbps バーストピークに近い値です。クラスター配置グループ外で一般的な単一フローの5 Gbps上限と整合しますが、インスタンスの機能やパスによって上限は異なる場合があります。
4. **同一ノード上の Pod 間通信**：単一フローで **29.97 Gbps**（クライアントプロセスの CPU は99.8 %で、CPU 負荷と整合）、8フローで **48.15 Gbps**。この VPC CNI 構成では、トラフィックは Pod の veth ペアとホストのネットワークスタックを通過し、物理 NIC は使用しません。
5. **コストモデル**：180秒の AZ 間テストでは **223.4十進 GB** を送信しました。元のペイロードベースのモデルでは、各端で $0.01/GB として **$4.47** と見積もっています。これは請求書ではありません。180秒の実行中に、1.25 Gbps のベースラインに向かう段階的な低下は観測されませんでした。
6. **報告された DNS**：この glibc Pod が `ndots:5` の設定で `sts.ap-northeast-2.amazonaws.com` を名前解決した際、**10クエリ**（うち8件は NXDOMAIN）を送信し、ウォーム状態での中央値は **3.78 ms** でした。末尾にドットを付けると **2クエリ** / 0.80 ms、`ndots:1` では2クエリ / 0.54 ms でした。これらはサンプル値であり、保証値ではありません。
7. **新規接続**：keepalive を無効にすると、p50 は0.259 → 0.664、0.461 → 1.079、0.704 → **1.517 ms** に変化しました。この増加には TCP 接続確立が寄与していますが、テストではハンドシェイク、ソケット、アプリケーションの各コストを切り分けていません。

## テスト環境

| 項目 | 値 |
|---|---|
| クラスター | Amazon EKS `fsi-demo-cluster`、ap-northeast-2（ソウル）、コントロールプレーン `v1.36.2-eks-bca9cf6`、使用した AZ は2つ（2a、2b） |
| ノード | このテストのために Karpenter の `system` NodePool が新規起動した **m5.xlarge × 3**：2a のクライアントノード、2a のサーバーノード、2b のサーバーノード。4 vCPU、Intel Xeon Platinum 8175M @ 2.50GHz |
| ノード OS | Amazon Linux 2023.12.20260817、カーネル `6.18.41-94.142.amzn2023.x86_64`、containerd 2.2.5、kubelet v1.36.3-eks-cb19647 |
| CNI | Amazon VPC CNI `v1.21.1-eksbuild.8`（+ network-policy-agent v1.3.4）；`ENABLE_PREFIX_DELEGATION=false`、`ENABLE_POD_ENI=false`、`AWS_VPC_K8S_CNI_EXTERNALSNAT=false`、`NETWORK_POLICY_ENFORCING_MODE=standard`、`WARM_ENI_TARGET=1`、`WARM_IP_TARGET=3` |
| kube-proxy | `v1.35.3-eksbuild.5`、`mode: "iptables"` |
| CoreDNS | `v1.14.2-eksbuild.4`、2レプリカ、各 AZ に1つ（`10.0.x.x` / 2a、`10.0.x.x` / 2b）；Service `kube-dns` ClusterIP `172.20.0.10`；Corefile `kubernetes cluster.local … { pods insecure }`、`forward . /etc/resolv.conf`、`cache 30`、`loadbalance`；**NodeLocal DNSCache なし**、`autopath` プラグインなし |
| Pod の resolv.conf（デフォルト） | `search bench-net.svc.cluster.local svc.cluster.local cluster.local ap-northeast-2.compute.internal` / `nameserver 172.20.0.10` / `options ndots:5` |
| Pod NIC | eth0 MTU **9001**（ジャンボフレーム）、TCP 輻輳制御 `cubic`、iperf3 `tcp_mss_default: 8949` |
| EC2 ネットワーク仕様 | m5.xlarge「最大10 Gigabit」：ベースライン **1.25 Gbps**、ピーク **10 Gbps**、4 vCPU（比較対象：m5.large はベースライン0.75 Gbps、ピーク10 Gbps、2 vCPU）。`aws ec2 describe-instance-types` で確認。ENA が必要 |
| 料金 | usagetype `APN2-DataTransfer-Regional-Bytes`、「Regional Data Transfer - in/out/between AZs or when using public IP or Elastic IP addresses」、**$0.01/GB**（`aws pricing get-products --region us-east-1`、2026-09に照会） |
| ツール | `nicolaka/netshoot:v0.14`（iperf **3.19**、fortio **1.69.5**、iputils ping 20250605、tcpdump 4.99.5）；DNS クライアント `python:3.12-slim`（Debian 13、**glibc 2.41**、Python 3.12.14） |
| テスト時間帯 | 2026-09-02 07:58–08:40 UTC（最初の Pod は07:58:22Z、DNS Pod は08:16:24Z） |

AWS は、ネットワーク I/O クレジットが残っている間であっても、バースト帯域幅はベストエフォートであると説明しています。受信トラフィックと送信トラフィックでは、クレジットプールが別々です。新しいインスタンスは最大クレジットの状態で開始しますが、ピーク帯域幅の利用可否やバースト継続時間は変動します。この180秒の実行で確認できるのは、実行時間内にベースラインへの段階的な低下が見られなかったことだけです。記録された m5.xlarge のベースライン1.25 Gbps / ピーク10 Gbps は、公式の [M5 ネットワーク仕様](https://docs.aws.amazon.com/ec2/latest/instancetypes/gp.html)にも記載されています。現在のクレジット動作については、[EC2 帯域幅ガイド](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-network-bandwidth.html)を参照してください。

実行時のテスト用 Pod の配置：

| Pod | IP | ノード | ゾーン | 役割 / requests |
|---|---|---|---|---|
| `cli` | 10.0.2.109 | ip-10-0-2-128（nodeclaim `system-76r87`） | ap-northeast-2a | クライアント；2500m / 1Gi |
| `srv-same` | 10.0.2.72 | ip-10-0-2-128、`cli` と同一ノード（必須の podAffinity） | ap-northeast-2a | サーバー；200m / 256Mi |
| `srv-a` | 10.0.2.37 | ip-10-0-2-20（nodeclaim `system-ksrbg`、`cli` への podAntiAffinity） | ap-northeast-2a | サーバー；2800m / 1Gi |
| `srv-b` | 10.0.3.65 | ip-10-0-3-32（nodeclaim `system-svdvk`） | ap-northeast-2b | サーバー；2500m / 1Gi |
| `dns-default` | 10.0.2.5 | ip-10-0-2-20（`srv-a` への podAffinity） | ap-northeast-2a | glibc リゾルバー、デフォルトの `ndots:5` |
| `dns-ndots1` | 10.0.2.143 | ip-10-0-2-20 | ap-northeast-2a | glibc リゾルバー、`dnsConfig.options ndots=1` |

サーバー Pod は `sh -c "iperf3 -s -p 5201 & exec fortio server -http-port 8080 -grpc-port 8079 -tcp-port 8078"` を実行し、すべての bench Pod に `karpenter.sh/do-not-disrupt: "true"` が設定されています。`srv-a` は当初 m5.large / 1500m で要求されましたが、Karpenter が `no instance type has enough resources` と報告しました（DaemonSet のオーバーヘッドが m5.large の割り当て可能な1930mのうち821mを消費するため）。そのため m5.xlarge / 2800m に変更しました。

### テスト用マニフェスト

以下は記録されたテスト用マニフェストです。過去のセレクター、requests、イメージ、コマンド、アノテーションをそのまま保持しています。アプリケーション用の Service オブジェクトは含まれていません。これらのセレクターだけでは、新しいノードや隔離されたノードが必ず用意されるとは限りません。新たに実行する前に、承認済みのテスト用 NodePool、利用可能な AZ、リソース予算に合わせてコピーを調整してください。共有の `system` プールに、内容を確認せずデプロイしないでください。イメージダイジェストとツールのバージョンを記録してください。変更可能なイメージタグや netshoot のビルド時ダウンロードでは、元と同じバイナリーが使われる保証はありません。以下の改訂手順は、この過去の成果物とは別のものです。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: bench-net
  labels:
    bench: net
---
# client: fresh m5.xlarge in ap-northeast-2a
apiVersion: v1
kind: Pod
metadata:
  name: cli
  namespace: bench-net
  labels: { app: cli, role: client }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  nodeSelector:
    topology.kubernetes.io/zone: ap-northeast-2a
    node.kubernetes.io/instance-type: m5.xlarge
    karpenter.sh/nodepool: system
  terminationGracePeriodSeconds: 5
  containers:
    - name: netshoot
      image: nicolaka/netshoot:v0.14
      command: ["sleep", "infinity"]
      resources:
        requests: { cpu: "2500m", memory: "1Gi" }
---
# same-node: co-located with cli through required podAffinity
apiVersion: v1
kind: Pod
metadata:
  name: srv-same
  namespace: bench-net
  labels: { app: srv-same, role: server, zone: a }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  affinity:
    podAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector: { matchLabels: { app: cli } }
          topologyKey: kubernetes.io/hostname
  terminationGracePeriodSeconds: 5
  containers:
    - name: netshoot
      image: nicolaka/netshoot:v0.14
      command: ["sh", "-c", "iperf3 -s -p 5201 & exec fortio server -http-port 8080 -grpc-port 8079 -tcp-port 8078"]
      ports: [{ containerPort: 8080 }, { containerPort: 5201 }]
      resources:
        requests: { cpu: "200m", memory: "256Mi" }
---
# same-AZ: same AZ as cli, different node (podAntiAffinity). m5.large did not fit because of DaemonSet overhead, hence m5.xlarge
apiVersion: v1
kind: Pod
metadata:
  name: srv-a
  namespace: bench-net
  labels: { app: srv-a, role: server, zone: a }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  nodeSelector:
    topology.kubernetes.io/zone: ap-northeast-2a
    node.kubernetes.io/instance-type: m5.xlarge
    karpenter.sh/nodepool: system
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector: { matchLabels: { app: cli } }
          topologyKey: kubernetes.io/hostname
  terminationGracePeriodSeconds: 5
  containers:
    - name: netshoot
      image: nicolaka/netshoot:v0.14
      command: ["sh", "-c", "iperf3 -s -p 5201 & exec fortio server -http-port 8080 -grpc-port 8079 -tcp-port 8078"]
      ports: [{ containerPort: 8080 }, { containerPort: 5201 }]
      resources:
        requests: { cpu: "2800m", memory: "1Gi" }
---
# cross-AZ: fresh m5.xlarge in ap-northeast-2b
apiVersion: v1
kind: Pod
metadata:
  name: srv-b
  namespace: bench-net
  labels: { app: srv-b, role: server, zone: b }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  nodeSelector:
    topology.kubernetes.io/zone: ap-northeast-2b
    node.kubernetes.io/instance-type: m5.xlarge
    karpenter.sh/nodepool: system
  terminationGracePeriodSeconds: 5
  containers:
    - name: netshoot
      image: nicolaka/netshoot:v0.14
      command: ["sh", "-c", "iperf3 -s -p 5201 & exec fortio server -http-port 8080 -grpc-port 8079 -tcp-port 8078"]
      ports: [{ containerPort: 8080 }, { containerPort: 5201 }]
      resources:
        requests: { cpu: "2500m", memory: "1Gi" }
```

2つの DNS Pod は `srv-a` と同じノード上にあったと報告されています。`app` イメージは Debian 13 / glibc 2.41 と報告されています。musl やその他のリゾルバーは測定していません。`sniffer` は Pod のネットワーク名前空間を共有するため、クラスターでパケットキャプチャが許可されていれば、該当するアプリケーション DNS パケットをキャプチャできます。以下の例から両方の DNS オブジェクトを作成するには、これを複製し、2つ目のオブジェクトの名前と `app` ラベルを `dns-ndots1` に変更して、そのオブジェクトでのみ `dnsConfig` のコメントを解除してください。両方のイメージは同一にし、新しい実行では記録したダイジェストを指定してください。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: dns-default          # the second Pod is name: dns-ndots1 plus the dnsConfig block below
  namespace: bench-net
  labels: { app: dns-default, role: dns }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  affinity:
    podAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector: { matchLabels: { app: srv-a } }
          topologyKey: kubernetes.io/hostname
  # present only in dns-ndots1:
  # dnsConfig:
  #   options:
  #     - name: ndots
  #       value: "1"
  terminationGracePeriodSeconds: 5
  containers:
    - name: app
      image: python:3.12-slim
      command: ["sleep", "infinity"]
      resources: { requests: { cpu: "50m", memory: "64Mi" } }
    - name: sniffer
      image: nicolaka/netshoot:v0.14
      command: ["sleep", "infinity"]
      resources: { requests: { cpu: "50m", memory: "64Mi" } }
```

## 測定1. RTT と HTTP レイテンシ：同一ノード → 同一 AZ → AZ 間

ICMP プローブ（`ping -c 200 -i 0.05 -q`）で、エンドポイントのカーネル処理とスケジューリングを含む、アイドル時のパスを評価します。続いて、同じパスを HTTP/1.1 と gRPC で使用しました。新規接続1回の `curl` による connect / total 時間を参考値として示します。

| パス | RTT min / **avg** / max / mdev (ms) | 損失 | curl、コールド状態のリクエスト1回：connect / total |
|---|---|---|---|
| 同一ノード → 10.0.2.72 | 0.021 / **0.040** / 0.089 / 0.007 | 0/200 | 0.194 ms / 0.497 ms |
| 同一 AZ → 10.0.2.37 | 0.300 / **0.339** / 0.450 / 0.017 | 0/200 | 0.497 ms / 2.333 ms |
| AZ 間 → 10.0.3.65 | 0.504 / **0.544** / 0.625 / 0.015 | 0/200 | 0.694 ms / 4.038 ms |

観測された差：同一 AZ − 同一ノード = +0.30 ms、AZ 間 − 同一 AZ = **+0.21 ms**、AZ 間 − 同一ノード = +0.50 ms。このサンプルで報告された mdev 値は最大でも0.017 msです。curl の `time_total` は転送操作を測定するもので、プロセスの起動時間は測定しません。1回の観測だけでは分布を評価できません。[curl の時間定義](https://curl.se/docs/manpage.html)を参照してください。

### HTTP/1.1：100 qps、4接続、keepalive、60秒（6,000リクエスト）、ms

| パス | avg | **p50** | p90 | p99 | p99.9 | max | min |
|---|---|---|---|---|---|---|---|
| 同一ノード | 0.260 | **0.259** | 0.299 | 0.350 | 1.267 | 2.080 | 0.111 |
| 同一 AZ | 0.468 | **0.461** | 0.560 | 0.667 | 0.783 | 2.823 | 0.336 |
| AZ 間 | 0.706 | **0.704** | 0.782 | 0.812 | 1.150 | 4.581 | 0.551 |

### gRPC ping：100 qps、4接続、30秒（3,000リクエスト）、ms

| パス | avg | **p50** | p90 | p99 | p99.9 | max | min |
|---|---|---|---|---|---|---|---|
| 同一ノード | 0.410 | **0.397** | 0.449 | 0.869 | 1.187 | 1.314 | 0.241 |
| 同一 AZ | 0.601 | **0.592** | 0.687 | 0.889 | 1.052 | 1.105 | 0.448 |
| AZ 間 | 0.878 | **0.865** | 0.967 | 1.209 | 2.582 | 2.826 | 0.692 |

レポートによると、HTTP エコーの本文は約75バイトで、リクエストペイロードは空、すべての実行でエラーはゼロでした。各プロトコルの結果カウンターは個別に確認してください。HTTP ステータス200、gRPC Ping の結果、gRPC health-check の `SERVING` はそれぞれ異なる応答です。`-grpc -ping` は、デフォルトの health-check ではなく Ping を選択します。

**読み取り方。** HTTP p50 は ping の平均を約0.22 / 0.12 / 0.16 ms上回りますが、異なるプロトコルの異なる統計値を差し引いても、ユーザー空間のオーバーヘッドを切り分けることはできません。観測された HTTP p50 の段階的な増加は +0.202 ms と +0.243 ms であり、ノードごと、または AZ ごとに一定のコストではありません。これらの実装では gRPC p50 は HTTP p50 を0.138 / 0.131 / 0.161 ms上回りますが、その差のうち HTTP/2、シリアライズ、スケジューリング、クライアント／サーバーのコードがそれぞれどれだけを占めるかは証明されていません。HTTP p99 は0.350 → 0.667 → 0.812 ms、gRPC p99.9 は1.187 → 1.052 → **2.582 ms** です。いずれも各条件につき1回の実行で報告された分布です。

> **メッシュベンチマークとの比較。** [Istio sidecar と ambient のレポート](../service-mesh/istio/comparison/03-sidecar-vs-ambient.md)では、sidecar シナリオ全体で **+1.29 ms**（2.11 − 0.82 ms）の p50 差が記録されています。これは単一プロキシだけを切り分けた値ではありません。Graviton のハードウェア、200 qps、16接続、Fortio 1.69.4 を使用しており、この M5 / 100 qps / 4接続のテストとは条件が異なります。これらの数値を、普遍的な「メッシュのホップ」と「AZ のホップ」のコストとして加算したり、順位付けしたりすることはできません。

### 新規接続のコスト：keepalive=false、100 qps、4接続、30秒（3,000リクエスト）、ms

すべてのリクエストで新しい TCP 接続を開く場合（fortio `-keepalive=false`）、レイテンシはどうなるでしょうか。

| パス | avg | **p50** | p90 | p99 | p99.9 | max | min | keepalive の p50 との差 |
|---|---|---|---|---|---|---|---|---|
| 同一ノード | 0.672 | **0.664** | 0.782 | 0.957 | 1.253 | 1.306 | 0.364 | **+0.405 ms** |
| 同一 AZ | 1.066 | **1.079** | 1.185 | 1.369 | 1.582 | 1.795 | 0.769 | **+0.618 ms** |
| AZ 間 | 1.530 | **1.517** | 1.678 | 1.796 | 1.981 | 2.009 | 1.300 | **+0.813 ms** |

観測された増加は **+0.405 / +0.618 / +0.813 ms** です。新しい TCP 接続では確立処理が追加されますが、これらの測定から「1 RTT + 0.3 ms」という固定の内訳が証明されるわけではありません。実際のワークロードで接続再利用を測定することは有用な最適化ですが、AZ 間の正しい動作に必須というわけではありません。接続の終了方法によっては、接続の頻繁な生成と終了により、アクティブクローズ側のエンドポイントで TIME_WAIT 状態が増える場合もあります。ここではソケットと TIME_WAIT を測定していません。

### 固定接続プールでの最大 qps：レイテンシはスループット（クローズドループ、16接続、20秒）

`-qps 0`（無制限、クローズドループ）では、16接続で維持できる最大リクエストレートにより、レイテンシの差がスループットの差として現れます。

| パス | リクエスト数 | **達成 qps** | 平均 ms | p50 | p90 | p99 | p99.9 | 最大 |
|---|---|---|---|---|---|---|---|---|
| 同一ノード | 899,827 | **44,991** | 0.355 | 0.249 | 0.733 | 1.695 | 3.389 | 13.593 |
| 同一 AZ | 770,156 | **38,507** | 0.415 | 0.396 | 0.537 | 0.728 | 1.147 | 4.502 |
| AZ 間 | 512,060 | **25,602** | 0.624 | 0.597 | 0.770 | 0.949 | 1.293 | 4.725 |

約16件のリクエストが処理中で、クライアントの待ち時間がほとんどない定常的なクローズドループでは、リトルの法則によりスループット ≈ 同時実行数 / 平均レイテンシとなります。16 / 0.000355 = 45,070（報告値44,991）、16 / 0.000415 = 38,554（38,507）、16 / 0.000624 = 25,641（25,602）です。このテストで報告された AZ 間のレートは、同一 AZ と比べて **33.5 %低い**値です。この関係だけでは、レイテンシの排他的な原因を特定したり、普遍的な AZ ペナルティを予測したりできません。同一ノードでテールが悪化した原因として、共有 CPU の競合は考えられますが、ここでのプロファイリングではその原因を立証していません。

## 測定2. スループット：単一フローの5 Gbps上限とインスタンスの10 Gbps上限

iperf3 3.19、TCP、1回あたり20秒、`-J`、クライアント `cli`。CPU 列は iperf3 自身によるプロセス単位の値で、100 % は1 vCPUに相当します。

| パス | フロー数（-P） | 送信 Gbps | 受信 Gbps | 再送 | 送信バイト数 | クライアント CPU | サーバー CPU | 送信側 TCP 平均 RTT（ストリーム1） | 最大 snd_cwnd |
|---|---|---|---|---|---|---|---|---|---|
| 同一ノード（cli→srv-same） | 1 | **29.97** | 29.97 | 13 | 74,921,541,632 | **99.8 %** | 80.9 % | 34 µs | 1,861,392 B |
| 同一ノード | 8 | **48.15** | 48.08 | 14,567 | 120,375,083,008 | 179.0 % | 186.9 % | 201 µs / 767 µs（ストリーム1、2） | 5,888,442 B |
| 同一 AZ（cli→srv-a、2a→2a） | 1 | **4.96** | 4.96 | 4 | 12,411,731,968 | 19.5 % | 15.4 % | **5,641 µs** | 4,349,214 B |
| 同一 AZ | 8 | **9.94** | 9.93 | 5,874 | 24,846,139,392 | 36.3 % | 159.3 % | 2,720 µs / 1,626 µs | 1,163,370 B |
| AZ 間（cli→srv-b、2a→2b） | 1 | **4.96** | 4.96 | 2 | 12,411,994,112 | 20.0 % | 22.5 % | **5,420 µs** | 4,304,469 B |
| AZ 間 | 8 | **9.94** | 9.93 | 5,979 | 24,845,090,816 | 36.7 % | 138.2 % | 3,671 µs / 3,237 µs | 1,226,013 B |

ここでは、次の4点に注目してください。

1. **同一ノードのトラフィックは物理 NIC を迂回しました。** 単一フローで29.97 Gbps、クライアントプロセスの CPU は99.8 %でした。8フローでは48.15 Gbpsに達しました。それでも、ホストルーティング、両方の Pod の veth パス、カーネル処理、CPU スケジューリングは影響します。これは CPU 負荷を示す証拠を伴うネットワークベンチマークであり、純粋なメモリーコピー速度の測定ではありません。
2. **ノード間の単一フローは、どちらも4.96 Gbpsに達しました。** これはクラスター配置グループ外で一般的な5 Gbps上限と整合します。AWS は、クラスター配置グループ内のフローでは最大10 Gbps、同一 AZ 内の対象となる ENA Express パスでは最大25 Gbpsも記載しています。iperf3 プロセスの CPU 使用率が低いからといって、ホストやネットワーク処理のあらゆる上限要因を除外できるわけではありません。
3. **8フローでは、どちらも9.94 Gbpsに達しました。** この時間帯に、これらのパスで観測されたスループットが同程度だったことを裏付けています。再送は単一フローでも発生しており（ノード間パスで4 / 2）、8フローでは増加しました（5,874 / 5,979）。再送回数だけでは、ENA によるシェーピングや損失箇所は特定できません。ENA の許容量カウンターは収集していません。
4. **負荷時の TCP RTT は、アイドル時の ICMP RTT より高くなりました。** 単一フローで送信側が報告した RTT は約 **5.6 / 5.4 ms**、輻輳ウィンドウは約4.3 MBでした。アイドル時の ping 平均は0.34 / 0.54 msです。キューイングは考えられる説明ですが、プロトコル、サンプリング、負荷条件が異なります。キューの位置も、すべての多重化 RPC に保証される追加5 msも測定されていません。

報告された MSS 8949 は、MTU 9001 と観測された IPv4/TCP のオーバーヘッドに整合します。有効な MSS は、ヘッダーとパス MTU によっても変わります。以下の送信バイト数はアプリケーション転送量であり、課金対象の使用量を独立に検証した値ではありません。

> この一般的な EC2 パスでは、並列フローにより、単一フローよりもインスタンスで利用可能なバースト帯域幅を多く使用できました。並列度を上げると、CPU 負荷、輻輳、コストも変わります。Kafka の fetcher や転送の並行度を変更する前に、実際のインスタンスとパスの上限を確認してください。これらの測定は、「すべての接続が5 Gbpsに制限される」ことも、「1つの AZ が常に帯域幅を2倍にする」ことも裏付けていません。

### 3分間の連続実行とバーストクレジット

報告された m5.xlarge のベースラインは1.25 Gbpsで、ベストエフォートのピークは最大10 Gbpsです。過去の4フローによる AZ 間テストは、180秒間、10秒間隔で実行されました（`iperf3 -c 10.0.3.65 -p 5201 -t 180 -P 4 -i 10 -J`）。この IP は記録されたテスト用環境のものです。新たにテストする際は、現在の Pod IP を取得してください。

| 項目 | 値 |
|---|---|
| 10秒間隔ごとの Gbps（全18区間） | 9.94、9.93 ×12、9.92、9.93 ×4（**最小9.92、最大9.94**） |
| 合計送信量 | 180.0秒で223,376,179,200 B = **223.4 GB**（9.93 Gbps） |
| 再送 | 44,842回（約249回/秒；10秒区間ごとに2,273～2,669回） |
| CPU | クライアント30.7 %（システム30.1 %）、サーバー54.2 %（システム52.2 %） |

**180秒以内に1.25 Gbpsに向かう低下は観測されませんでした。** これはクレジットが無制限であることや、ピーク帯域幅が継続的に保証されることを示すものではありません。AWS は、クレジットが枯渇するとベースラインに向かってスロットリングされる、可変のベストエフォート型バーストについて説明しています。この短い実行から推測するのではなく、該当するベースラインと測定済みワークロードの要件を使って、長時間のバックアップやリバランスを見積もってください。

## 測定3. AZ 間データ転送料金のモデル

このセクションでは、レポートのコスト計算を推定値として保持しています。ベンチマークで得られたのはペイロードのバイト数と公開料金表であり、Cost and Usage Report（CUR）や請求書ではありません。

同一リージョン内の AZ 間で EC2 プライベート IP を直接使って転送する場合、[EC2 の料金ページ](https://aws.amazon.com/ec2/pricing/on-demand/)には各端で $0.01/GB と記載されています。報告された Pricing API の公開項目は `APN2-DataTransfer-Regional-Bytes`、**$0.0100000000 USD/GB** でした。`get-products` が返すのは料金カタログの価格であり、アカウント固有の実際の支払料金ではありません。1方向のペイロード転送では、送信側の「out」と受信側の「in」の両方で料金が発生する場合がありますが、同量の逆方向転送が必要なわけではありません。他の AWS サービスを経由するパスでは、課金ルールが異なる場合があります。

| シナリオ | 過去の十進 GB モデルにおけるペイロード量 | 推定コスト（モデル上の GB × $0.01 × 2） |
|---|---|---|
| 180秒間の実行（測定ペイロード；推定コスト） | 223.4 GB | 223.4 × $0.01 ≈ **各端 $2.23、合計 $4.47** |
| 測定2の AZ 間 iperf3 転送（12.41 + 24.85 + 223.38 GB） | 260.6 GB | 各端約 $2.61、**合計約 $5.21**（他のトラフィックは除外） |
| 30日間にわたり平均1 Gbpsで AZ 間転送を行う場合（**仮定**） | 0.125 GB/s × 86,400秒 × 30日 = 324,000 GB ≈ **324 TB** | 324,000 × $0.02 ≈ **月額 $6,480** |
| leader が100 MiB/sで取り込む、3 AZ に分散した RF3 StatefulSet（**仮定**、レプリケーショントラフィックのみ） | follower は2つあり、それぞれ別の AZ に配置 → 2 × 100 MiB/s = 209,715,200 B/s × 2,592,000秒 ≈ 543,600 GB ≈ **月544 TB** | 543,600 × $0.02 ≈ **月額 $10,870** |

4つのコスト行すべてで、元の **十進換算（1 GB = 10⁹ペイロードバイト）** をモデル上の仮定として使用しています。この監査では、EC2 の課金対象使用量がこの換算と一致することを確認していません。正確な生データの合計は、連続実行で223,376,179,200 B、3回すべての AZ 間 iperf3 実行で260,633,264,128 Bです。実際に計測された単位、料金、課金される両端、プロトコルのオーバーヘッド／再送、および適用可能なクレジットや割引については、[CUR のデータ転送記録](https://docs.aws.amazon.com/cur/latest/userguide/cur-data-transfers-charges.html)と照合してください。さらに、最後の2行では30日間トラフィックが継続することを仮定しています。レプリケーション量には producer / consumer のトラフィックは含まれていません。**$4.47 と $5.21 は推定値であり、実際に支出したと証明された金額ではありません。**

**運用担当者が行うべきこと。**

- **対応している場合は、適切なローカルのエンドポイントを優先する。** 現在の Kubernetes ドキュメントでは `Service.spec.trafficDistribution: PreferSameZone` を使用しており、`PreferClose` は非推奨の別名です。これはフォールバックを伴う優先設定であり、厳密なゾーン制限ではありません。API サーバー、kube-proxy のバージョン、機能のサポート状況を確認してください。このクラスターでは、コントロールプレーンが1.36である一方、記録時の kube-proxy は1.35でした。この優先設定もアプリケーションの Service パスも測定されておらず、Pod IP への直接トラフィックには影響しません。
- **ローカリティと耐障害性のバランスを取る。** ゾーンを意識した読み取りやクライアントの配置により、回避可能な転送を減らせる場合がありますが、RF3 の全レプリカを1つの AZ に移すと、AZ 障害に対する保護が失われます。必要なレプリカ／フェイルオーバー設計を維持してください。[ゾーン対応クラスター運用](../ops/15-zonal-operations-guide.md)を参照してください。
- **課金される両端を測定する。** バックアップ、リバランス、再生処理について、送信元／送信先 AZ と計測されたデータ量を追跡してください。該当する「in」と「out」の使用記録を合算してください。これらは別々のアカウントに属する場合があります。ペイロードバイト数だけから最終請求額を推測しないでください。

## 測定4. DNS：ndots:5 によるクエリ増幅

![ndots:5 で glibc が1回名前解決すると、絶対名から応答を得る前に4つの検索サフィックスを A+AAAA のペアで順に試します（NXDOMAIN 8件、合計10クエリ）。これに対して、末尾にドットを付けると2クエリで終わります。](../.gitbook/assets/en-networking-06-pod-network-benchmark-1.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-06-pod-network-benchmark-1.html)

この図は、記録された glibc の検索シーケンスを示しています。4.37 ms は報告された A 応答までの時間であり、`getaddrinfo` の呼び出し全体の時間ではありません。上流への矢印は説明用です。Pod でのキャプチャでは、その区間は観測されていません。「cache 30」は TTL の上限であり、30秒間のキャッシュヒットを保証するものではありません。

記録された Pod には4つの検索ドメインがあり、`ndots:5` が設定されていました。この構成は、すべての EKS、DNS ポリシー、OS、ノード設定に共通するものではありません。この glibc の `AF_UNSPEC` 名前解決では、各候補について A と AAAA の両方が要求され、絶対名の STS 名前解決が成功する前に、4つの検索候補から NXDOMAIN が返されました。A/AAAA の並行性とクエリ数は、リゾルバーのオプション、アドレスファミリー、早期の成功、再試行、TCP へのフォールバックによって変わる場合があります。過去のキャプチャには `tcpdump -i eth0 -nn udp port 53` を使用しており、UDP DNS のみを観測します。レポートでは、最初のプロセスによる名前解決を1回行い、その後20回の時間計測付き反復を行ったとされています。プロセスでの最初の呼び出しだけでは、CoreDNS や上流のキャッシュがコールド状態だったとは証明できません。[Kubernetes の Pod DNS 設定](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)を参照してください。

### 1回の名前解決で送信されたクエリ数とウォーム状態でのレイテンシ（20回の反復）、ms

| Pod / ndots | 名前（ドット数） | 送信クエリ数 | NXDOMAIN 応答数 | ウォーム時の最小値 | **中央値** | p90 | 最大値 |
|---|---|---|---|---|---|---|---|
| default / 5 | `kubernetes.default`（1） | 4 | 2 | 0.87 | **1.71** | 1.97 | 2.61 |
| default / 5 | `kubernetes.default.svc.cluster.local`（4） | **10** | 8 | 1.53 | **3.63** | 4.45 | 6.41 |
| default / 5 | `kubernetes.default.svc.cluster.local.`（末尾にドット） | 2 | 0 | 0.33 | **0.46** | 1.09 | 1.58 |
| default / 5 | `sts.ap-northeast-2.amazonaws.com`（3） | **10** | 8 | 3.08 | **3.78** | 4.66 | 4.84 |
| default / 5 | `sts.ap-northeast-2.amazonaws.com.`（末尾にドット） | 2 | 0 | 0.42 | **0.80** | 1.25 | 2.17 |
| default / 5 | `www.amazon.com`（2） | **10** | 8 | 2.51 | **3.46** | 3.74 | 5.86 |
| ndots1 / 1 | `kubernetes.default`（1） | **6** | 4 | 1.16 | **2.04** | 2.80 | 4.54 |
| ndots1 / 1 | `kubernetes.default.svc.cluster.local`（4） | 2 | 0 | 0.35 | **0.97** | 1.08 | 1.35 |
| ndots1 / 1 | `kubernetes.default.svc.cluster.local.` | 2 | 0 | 0.34 | **0.40** | 0.97 | 1.17 |
| ndots1 / 1 | `sts.ap-northeast-2.amazonaws.com`（3） | 2 | 0 | 0.45 | **0.54** | 1.22 | 1.42 |
| ndots1 / 1 | `sts.ap-northeast-2.amazonaws.com.` | 2 | 0 | 0.47 | **0.75** | 1.20 | 1.30 |
| ndots1 / 1 | `www.amazon.com`（2） | 2 | 0 | 0.63 | **0.90** | 1.27 | 2.74 |

報告されたプロセス初回の時間は次のとおりです：default / `sts` 6.22 ms、default / `sts.` 2.87 ms、default / `www.amazon.com` 9.58 ms、default / `kubernetes.default.svc.cluster.local` 7.40 ms、ndots1 / `kubernetes.default` 10.52 ms、ndots1 / `sts` 2.84 ms。これらにはリゾルバーの初期化処理が含まれており、以下のパケット時系列とは別の値です。

**読み取り方。** これらのサンプルでは、外部名と末尾にドットを付けていないクラスター FQDN は、**10クエリ / NXDOMAIN 8件** となりました。末尾にドットを付けた STS の中央値は3.78 → 0.80 ms、クラスター FQDN の中央値は3.63 → 0.46 msに低下しました。`kubernetes.default` は2番目の検索候補で成功したため、必要なクエリは4件だけでした。つまり、検索展開で常に検索リスト全体を使うわけではありません。[CoreDNS cache](https://coredns.io/plugins/cache/) は否定応答をキャッシュできますが、`cache 30` が設定するのは TTL の最大値です。実際の応答 TTL と最小値も適用され、レプリカごとにキャッシュは独立しています。設定がなければ、Kubernetes プラグインのデフォルト TTL は5秒です。キャッシュがヒットしても、クエリが順番に行われることに変わりはありません。ただし、このキャプチャから、すべてのウォーム状態の名前解決で上流へのトラフィックが回避されたとは証明できません。

### 探索シーケンス：`sts.ap-northeast-2.amazonaws.com` のコールド状態での名前解決1回（ndots:5、tcpdump、最初のパケットからの経過 ms）

| t (ms) | 172.20.0.10 に送信した候補（A + AAAA を並行送信） | 応答 |
|---|---|---|
| 0.00 | `sts.ap-northeast-2.amazonaws.com.bench-net.svc.cluster.local.` | NXDomain（権威あり、CoreDNS kubernetes プラグイン）0.92 / 1.14 で応答 |
| 1.21 | `sts.ap-northeast-2.amazonaws.com.svc.cluster.local.` | 2.01 / 2.26 で NXDomain 応答 |
| 2.32 | `sts.ap-northeast-2.amazonaws.com.cluster.local.` | 3.15 / 3.41 で NXDomain 応答 |
| 3.47 | `sts.ap-northeast-2.amazonaws.com.ap-northeast-2.compute.internal.` | NXDomain（VPC リゾルバーに転送、権威なし）3.68 / 3.93 で応答 |
| 3.99 | `sts.ap-northeast-2.amazonaws.com.` | **A 10.0.x.x、A 10.0.x.x** 4.37 で応答（AAAA：データなし） |

この表には10クエリと8件の NXDOMAIN が記録されています。**4.37 ms** は最初のクエリから報告された A 応答までの時間です。AAAA の完了時間は記載されていないため、プロセス初回の呼び出し全体である6.22 msを示すものではありません。候補ごとの RTT が一律に0.8～1.1 msというわけではありません。4番目のペアは0.21 / 0.46 ms、最後の A は0.38 msでした。kube-proxy iptables は、パケットごとに独立してエンドポイントを選ぶのではなく、新しい conntrack フローに対してエンドポイントを選びます。A/AAAA のリクエストが同じフローを共有する場合があります。2つのエンドポイントが均等に選択される場合、フローの半数が各エンドポイントに向かうというのは参考となる期待値ですが、**AZ 間の DNS クエリの割合を測定した値ではありません**。Service VIP `172.20.0.10` が表示された Pod のキャプチャだけでは、選択されたバックエンドの AZ を特定できません。元のレポートでは、2つの STS プライベートアドレスはインターフェイスエンドポイントの ENI に割り当てられたものとされ、転送先候補まで2.2 ms、クラスター FQDN のパケット上の探索全体で5.6 ms、末尾にドットを付けた場合は0.4～0.5 msと記録されています。これらはそれぞれ別の観測結果です。

### `ndots:1` の動作と、その副作用

- **このサンプルにおける外部名**：10 → **2クエリ**、中央値は約3.5～3.8 → **0.5～0.9 ms**。この改善は、名前とリゾルバーの動作に依存します。
- **短い名前では、失敗する試行が余分に発生する場合があります。** ここでは `kubernetes.default` にドットが1つあるため `ndots:1` の条件を満たし、glibc は最初に `kubernetes.default.` を試しました。CoreDNS はこれを転送し、報告上1.6 ms後に NXDOMAIN を受け取った後、名前空間のサフィックスを試し、最後に `svc.cluster.local` を使って `172.20.0.1` で成功しました。結果は6クエリ、NXDOMAIN 4件、中央値2.04 msで、1.71 msより遅くなりました。この動作によって、内部名のように見える名前が上流に開示される場合があります。`ndots` を変更する前に、各アプリケーションの Service 名をテストしてください。完全な Service 名を使うと、この曖昧さを軽減できます。
- **末尾のドットを付けると、名前は絶対名になります。** このリゾルバーでは検索展開を回避できます。ただし、再試行、異なるアドレスファミリー設定、キャッシュ状態によっては、パケット上のクエリ数が2件になる保証も、レイテンシが一定になる保証もありません。

### 増幅の計算（導出値）

**同じ応答パターン**で、アプリケーションの DNS キャッシュがなく、リクエストごとに名前解決を1回行う場合、毎秒1,000回の名前解決 × 10クエリ = 毎秒10,000クエリです。一方、2クエリの形式では毎秒2,000クエリとなります。10,000クエリのうち8,000件（80 %）は NXDOMAIN を受け取ります。これはクエリ数のモデルであり、CoreDNS の CPU 使用率や AZ 間の割合を測定したものではありません。観測された中央値の差は、STS で3.78 − 0.80 = 2.98 ms、クラスター FQDN で3.63 − 0.46 = 3.17 msです。リクエストごとに固定でかかるペナルティではありません。

**実際のアプリケーションでテストする選択肢：**

- クライアントが対応している場合は、絶対 DNS 名を使ってください。HTTPS や AWS SDK のエンドポイント URL の末尾に、何も考えずドットを付けないでください。Host の処理、SNI、証明書検証、リクエスト署名が引き続き正しく動作する必要があります。
- `dnsConfig: {options: [{name: ndots, value: "1"}]}` を、短い名前の動作やアプリケーションの DNS キャッシュと合わせて評価してください。
- 適切な場合は、[NodeLocal DNSCache](https://kubernetes.io/docs/tasks/administer-cluster/nodelocaldns/) を評価してください。キャッシュヒットはローカルで処理されますが、ミスした場合は引き続き上流に問い合わせることがあります。現在の [EKS Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/auto-networking.html) では、ノードローカルの CoreDNS がシステムサービスとしてすでに実行されています。Auto Mode のみを使用するクラスターでは CoreDNS Deployment は不要ですが、混在クラスター内の非 Auto ノードでは引き続き必要です。
- [CoreDNS autopath](https://coredns.io/plugins/autopath/) を使うと、サーバー側で検索候補を補完できます。ただし、Kubernetes との統合には `pods verified`、送信元 Pod IP の可視性、および関連する Pod watch / RBAC / メモリーが必要です。記録された `pods insecure` 設定は、この要件を満たしません。この最適化はここではテストしていません。

## 再現方法：改訂手順

承認済みの隔離されたラボを使い、このテスト専用の未使用 Namespace を用意してください。最初のテスト用マニフェストを調整したコピーとして `bench-net.yaml`、両方の DNS オブジェクトを `bench-dns.yaml` として保存し、Namespace 名が一致するようにしてください。適用前に、NodePool の容量、AZ、スケジューリング、パケットキャプチャの権限を確認してください。テスト実行のために本番の admission やセキュリティ制御を弱めないでください。これらのコマンドは実行時間を制限していますが、それでもノードを飽和させ、料金が発生する可能性があります。

すべてのコマンドは、`cli` 内で対話型シェルに入らず、**オペレーターの Bash シェル**から実行してください。監査では構文と選択したローカルツールの動作を確認しましたが、このテスト用マニフェストをデプロイしたり、EKS でこれらのネットワーク負荷を実行したりしていません。

**1. 調整したテスト用マニフェストをデプロイし、配置を確認します。**

```bash
set -euo pipefail
BENCH_NS=bench-net
kubectl apply -f bench-net.yaml
kubectl -n "$BENCH_NS" wait --for=condition=Ready \
  pod/cli pod/srv-same pod/srv-a pod/srv-b --timeout=300s
kubectl -n "$BENCH_NS" get pods -o wide
kubectl get nodes -L topology.kubernetes.io/zone,node.kubernetes.io/instance-type,karpenter.sh/nodepool

SAME_IP=$(kubectl -n "$BENCH_NS" get pod srv-same -o jsonpath='{.status.podIP}')
AZ_IP=$(kubectl -n "$BENCH_NS" get pod srv-a -o jsonpath='{.status.podIP}')
CROSS_IP=$(kubectl -n "$BENCH_NS" get pod srv-b -o jsonpath='{.status.podIP}')
: "${SAME_IP:?missing srv-same IP}" "${AZ_IP:?missing srv-a IP}" "${CROSS_IP:?missing srv-b IP}"
for bench_pod in srv-same srv-a srv-b; do
  kubectl -n "$BENCH_NS" logs "$bench_pod" --tail=30
  kubectl -n "$BENCH_NS" exec "$bench_pod" -- ss -lnt
done
for bench_ip in "$SAME_IP" "$AZ_IP" "$CROSS_IP"; do
  kubectl -n "$BENCH_NS" exec cli -- \
    curl --fail --silent --show-error --max-time 5 "http://$bench_ip:8080/" >/dev/null
done
```

続行する前に、`cli` と `srv-same` が同じノード上にあること、`srv-a` が同じ AZ 内の別ノードを使用すること、`srv-b` が別の AZ を使用することを確認してください。サーバーがポート5201/8080/8079を listen していることと、起動エラーがないことを確認してください。過去のテスト用マニフェストには readiness probe がないため、Pod が Ready であるだけでは、これらのプロセスが listen しているとは証明できません。ノード ID、IP、イメージ ID、実際の `iperf3 --version` / `fortio version` を記録してください。Pod が再作成された場合は停止し、アドレスを更新してください。

**2. RTT と参考用 HTTP リクエスト1回を測定します。**

```bash
for bench_ip in "$SAME_IP" "$AZ_IP" "$CROSS_IP"; do
  kubectl -n "$BENCH_NS" exec cli -- ping -c 200 -i 0.05 -q "$bench_ip"
done
kubectl -n "$BENCH_NS" exec cli -- curl --fail --silent --show-error --max-time 5 \
  -o /dev/null -w 'connect=%{time_connect} total=%{time_total}\n' "http://$CROSS_IP:8080/"
```

**3. スループットを測定します。実行時間を制限し、出力ファイルはオペレーターのローカルに保存します。**

```bash
for bench_ip in "$SAME_IP" "$AZ_IP" "$CROSS_IP"; do
  kubectl -n "$BENCH_NS" exec cli -- iperf3 -c "$bench_ip" -p 5201 -t 20 -P 1 -J > "t1-$bench_ip-P1.json"
  kubectl -n "$BENCH_NS" exec cli -- iperf3 -c "$bench_ip" -p 5201 -t 20 -P 8 -J > "t1-$bench_ip-P8.json"
done
kubectl -n "$BENCH_NS" exec cli -- \
  iperf3 -c "$CROSS_IP" -p 5201 -t 180 -P 4 -i 10 -J > t1-cross-sustained180-P4.json
```

終了ステータスだけでなく、JSON 内のエラーも確認してください。`end.sum_sent.bits_per_second`、`end.sum_sent.retransmits`、`end.cpu_utilization_percent.host_total` / `remote_total`、`end.streams[].sender.mean_rtt` / `max_snd_cwnd` を確認してください。iperf3 3.19 のプロセス CPU 使用率では、経過実時間に対する1 CPU 分の時間を100 %とします。複数スレッドでは100 %を超えることがあります。TCP RTT フィールドの単位はマイクロ秒です。

**4. リクエストのレイテンシを測定します。確認済みの各サーバーアドレスで繰り返します。**

```bash
for bench_ip in "$SAME_IP" "$AZ_IP" "$CROSS_IP"; do
  kubectl -n "$BENCH_NS" exec cli -- fortio load -quiet -r 0.00001 -json - \
    -qps 100 -c 4 -t 60s "http://$bench_ip:8080/" > "http-$bench_ip.json"
  kubectl -n "$BENCH_NS" exec cli -- fortio load -quiet -r 0.00001 -json - \
    -qps 100 -c 4 -t 30s -keepalive=false "http://$bench_ip:8080/" > "new-connection-$bench_ip.json"
  kubectl -n "$BENCH_NS" exec cli -- fortio load -quiet -r 0.00001 -json - \
    -qps 0 -c 16 -t 20s "http://$bench_ip:8080/" > "closed-loop-$bench_ip.json"
  kubectl -n "$BENCH_NS" exec cli -- fortio load -quiet -r 0.00001 -json - \
    -grpc -ping -qps 100 -c 4 -t 30s "$bench_ip:8079" > "grpc-$bench_ip.json"
done
```

Fortio 1.69.5 では、`-r` はヒストグラムの最小バケット幅を秒単位で指定します。デフォルトの `0.001` は1 ms、`0.00001` は10 µsです。バケットが大きいと、値が広がる可能性があります。パーセンタイルはバケット範囲内で補間され、範囲の端では観測された最小値／最大値も含まれます。したがって、値が入ったバケットが1つだけでも、**p50 = 0.5 msを意味するわけではありません**。このレポートでは、最初の粗い解像度で得られたパーセンタイルを破棄し、解像度10 µsで再実行しました。すべての補間パーセンタイルを偽物とみなすのではなく、この経緯を保持してください。表にあるテール値や新規接続の中央値のうち、複数は1 msを超えています。平均値とあわせて、ヒストグラム全体とエラーカウンターを保存してください。

**5. DNS：1回の名前解決のキャプチャと時間計測付き反復を分けます。**

```bash
kubectl apply -f bench-dns.yaml
kubectl -n "$BENCH_NS" wait --for=condition=Ready pod/dns-default pod/dns-ndots1 --timeout=300s
for bench_pod in dns-default dns-ndots1; do
  kubectl -n "$BENCH_NS" exec "$bench_pod" -c app -- cat /etc/resolv.conf
  kubectl -n "$BENCH_NS" exec "$bench_pod" -c app -- ldd --version
done
```

ターミナル1では、1回だけの名前解決を行う前にキャプチャを開始します。このフィルターはポート53上の通常の UDP および TCP DNS を対象とします。暗号化 DNS や CoreDNS の上流への通信は対象外です。ウォーム状態での反復を行う前に、1回の名前解決が終わったら Ctrl-C でキャプチャを停止してください。

```bash
kubectl -n bench-net exec -it dns-default -c sniffer -- \
  tcpdump -l -i eth0 -nn '(udp or tcp) and port 53'
```

ターミナル2では、このローカルヘルパーを作成し、**`kubectl exec -i`** で転送します。最初のモードではリゾルバーをちょうど1回呼び出します。ウォームモードでは、測定対象外のウォームアップを1回行った後、同じプロセス内で20回呼び出します。この改訂手順では、キャプチャ範囲を明確に分けています。

```bash
cat > dns-probe.py <<'PY'
import json
import socket
import statistics
import sys
import time

name, mode = sys.argv[1:3]
if mode not in ("first", "warm"):
    raise SystemExit("mode must be first or warm")

def one():
    started = time.perf_counter()
    socket.getaddrinfo(name, 80, socket.AF_UNSPEC, socket.SOCK_STREAM)
    return (time.perf_counter() - started) * 1000

first = one()
if mode == "first":
    print(json.dumps({"name": name, "first_process_ms": first}))
else:
    samples = [one() for _ in range(20)]
    ordered = sorted(samples)
    print(json.dumps({
        "name": name, "warmup_ms": first, "samples_ms": samples,
        "min_ms": ordered[0], "median_ms": statistics.median(ordered),
        "p90_ms": ordered[17], "max_ms": ordered[-1],
    }))
PY
BENCH_NS=bench-net
DNS_POD=dns-default
DNS_NAME=sts.ap-northeast-2.amazonaws.com
kubectl -n "$BENCH_NS" exec -i "$DNS_POD" -c app -- \
  python3 - "$DNS_NAME" first < dns-probe.py
```

キャプチャを停止した後、次を実行します。

```bash
kubectl -n "$BENCH_NS" exec -i "$DNS_POD" -c app -- \
  python3 - "$DNS_NAME" warm < dns-probe.py
```

表にある名前で繰り返し、`DNS_POD=dns-ndots1` に変更してください。キャプチャ対象も同様に切り替えてください。クエリ／応答ペアは初回のみの時間帯から数えてください。21回の名前解決を1回として数えないでください。ダイジェスト、リゾルバーのバージョン、構成は一致させてください。ただし、測定時間やキャッシュ状態は異なる可能性があります。元のイメージダイジェストと完全なパケット／JSON 成果物はこのページに含まれていないため、完全に同じ結果を再現できる保証はありません。

**6. このテストで作成したリソースだけを削除します。** `bench-net` がこの実行専用に作られた Namespace であれば、結果を保存した後、`kubectl delete namespace bench-net` で削除してください。残っているノードとコストは別途確認してください。Karpenter の集約動作は、ポリシー、予算、他のワークロードによって異なります。Namespace を削除しても、ノードがすぐに削除されるとは限りません。`do-not-disrupt` は、あらゆる強制的な中断方法に対する保護ではありません。

## 注意事項

- **ノードは新規起動されましたが、完全に単独で動いていたわけではありません。** Karpenter がこのテスト用に m5.xlarge を3台起動して間もなく、集約処理によって他の Namespace の小規模な Pod が数個移動してきました（`cli` のノードに1個、`srv-b` のノードに3個。ベンチマークのトラフィックとは無関係な小規模な内部サービスとコントローラーです）。実行中はアイドル状態か低トラフィックで、負荷は最大180秒のバーストに限られていました。`cli` ノードでは CPU の *要求量* が3901m / 3920m（99 %）でしたが、これは実際の使用率について何も示しません。
- **実行は1回（各条件 n = 1、1日間）です。** 分散を推定するための独立した繰り返しはありません。このサンプル数では順位付け、比率、因果関係の説明にも限界があり、いずれも SLA ではありません。
- **アプリケーションの ClusterIP とトラフィック分散は測定していません。** ベンチマーク用 Namespace で Service の作成に失敗し、`failed calling webhook "mservice.elbv2.k8s.aws": … no endpoints available for service "aws-load-balancer-webhook-service"` と報告されています。`failurePolicy: Fail` の Webhook が失敗すると、該当するリクエストは拒否されます。適用範囲はルール、Namespace／オブジェクトのセレクター、match 条件によって決まります。この過去の事象は、現在のクラスターで Service を一切作成できないことを示すものではありません。ベンチマークでは Webhook を迂回していません。DNS では既存の `kube-dns` Service を引き続き使用しました。[トラブルシューティング手順書](../ops/16-troubleshooting-playbook.md)を参照してください。
- **ENA の許容量カウンターは収集していません。** `ethtool -S` は、適切なアクセス権限を使ってホストの実際の ENA インターフェイスを対象に実行する必要があります。Pod 自身の `eth0` は通常 veth であり、`hostNetwork` を使うだけでは、適切なデバイスや権限があるとは証明できません。関連するカウンターには `bw_in_allowance_exceeded`、`bw_out_allowance_exceeded`、`pps_allowance_exceeded`、`conntrack_allowance_exceeded`、`linklocal_allowance_exceeded` があります。再送数は、これらの測定の代わりにはなりません。
- **バーストクレジットの枯渇は、180秒以内に観測されなかっただけです。** 「最大～」とされるインスタンスでは、長時間の連続転送でベースライン（1.25 Gbps）に向けてスロットリングされる場合があります。180秒を超えるテストは行っていません。
- **DNS キャッシュの状態は制御していません。** プロセス初回の名前解決と繰り返しの名前解決では結果が異なりますが、`cache 30` は30秒間のヒットを保証しません。レプリカの選択と上流の状態が、どちらの測定時間にも影響する可能性があります。報告された比較は観測結果です。
- **同一ノードでの CPU 負荷は考えられる要因です。** クライアントプロセスの CPU が99.8 %だったことは、29.97 Gbps という結果の説明と整合します。しかし、すべてのボトルネックを立証するものではなく、29.97 / 48.15 Gbps が他のインスタンスでも得られることを意味しません。
- **他の CNI モードやポリシー適用方式との比較は行っていません。** Prefix delegation と Security Groups for Pods は無効で、Namespace に NetworkPolicy はありませんでした。また、これらの単独の Pod は、サポート対象のコントローラー管理ワークロードに対する VPC CNI NetworkPolicy 適用の検証にもなりません。

## 関連資料

- [Amazon VPC CNI](./01-vpc-cni.md)：これらの測定で使われたデータプレーン（Pod が VPC IP を直接取得する仕組み、prefix delegation、ENI/IP のウォームアップ）
- [ゾーン対応クラスター運用](../ops/15-zonal-operations-guide.md)：測定3の請求額を抑える、ゾーンに沿った配置と AZ フェイルオーバー設計
- [トラブルシューティング手順書](../ops/16-troubleshooting-playbook.md)：Webhook 障害の診断。このページの事象は過去のもの
- [Sidecar と Ambient Mode の選択ガイド](../service-mesh/istio/comparison/03-sidecar-vs-ambient.md)：ハードウェア／ワークロードの異なる実験。その +1.29 ms はシナリオ全体の差
- [EBS gp2 と gp3 の実測ベンチマーク](../storage/01-ebs-gp2-gp3-benchmark.md)：同じクラスターのストレージパスを実測
- [EKS 上の Kafka 実測ベンチマーク](../data-on-eks/kafka/09-kafka-benchmark.md)：レプリケーショントラフィック、フロー上限、可用性のトレードオフ
- [ガイドブックのロードマップ：実測ベンチマークシリーズ](../roadmap.md)
- [クイズ：Pod ネットワークベンチマーク](../quizzes/networking/06-pod-network-benchmark-quiz.md)

### レビューで使用した主な参考資料

- [Fortio 1.69.5 のヒストグラム実装](https://github.com/fortio/fortio/blob/v1.69.5/stats/stats.go) · [CLI フラグ](https://github.com/fortio/fortio/blob/v1.69.5/cli/fortio_main.go)
- [glibc 2.41 の検索順序](https://github.com/bminor/glibc/blob/glibc-2.41/resolv/res_query.c) · [A/AAAA の転送](https://github.com/bminor/glibc/blob/glibc-2.41/resolv/res_send.c)
- [CoreDNS Kubernetes / autopath の要件](https://coredns.io/plugins/kubernetes/)
- [Kubernetes Service のトラフィック分散](https://kubernetes.io/docs/concepts/services-networking/service/) · [仮想 IP の処理](https://kubernetes.io/docs/reference/networking/virtual-ips/)
- [EC2 ENA ネットワークメトリクス](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/monitoring-network-performance-ena.html)
- [Karpenter の中断とクリーンアップ条件](https://karpenter.sh/docs/concepts/disruption/)
