# EBS gp2 vs gp3 実測ベンチマーク

> **記録されたテスト環境**: Kubernetes 1.36（Amazon EKS）、EBS CSI driver、fio 3.36
> **最終更新日**: 2026年10月16日

AWSの「gp2をgp3に移行すれば、20%節約でき、同等以上のパフォーマンスが得られる」という決まり文句は有名ですが、Kubernetes PVC上でその差が**いつ、どのような形で**現れるのかを示すグラフは、なかなか見つかりません。この記事では、**100 GiBのgp2 PVCを1つ、100 GiBのgp3 PVCを1つ**、単一のEKSノードにアタッチし、fioで45分間、両方に負荷をかけます。要点は「gp2は遅い」ではありません。**gp2は33分間gp3と見分けがつかないほど同等ですが、その後、わずか1秒で10分の1に低下します。** ここに示すのは、再実行時に保証される結果ではなく、最初の実行で記録された結果です。実行結果を比較するときは、初期クレジット、ドライバーとイメージのバージョン、ノードの状態を記録してください。

![アーキテクチャ図: fio Podが、EBS CSIでアタッチされたブロックデバイスを通じてgp3（固定3,000 IOPS）とgp2（ベースライン300 IOPSに加えてI/Oクレジットプール）に4kランダムI/Oを送信し、プール残高をCloudWatch BurstBalanceに報告する。](../.gitbook/assets/en-storage-01-ebs-gp2-gp3-benchmark-0.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-storage-01-ebs-gp2-gp3-benchmark-0.html)

## 要約: 実測結果

| 指標（100 GiB、m5.xlarge） | gp3 | gp2 |
|-----------------------------|-----|-----|
| 4kランダム読み取りIOPS（qd32） | **平均3,001**、600秒間一定（最小2,991） | **3,001 → 300**、1,999秒時点で急落 |
| 4kランダム読み取りp99レイテンシ（qd32） | 12.9 ms | 109.6 ms（急落後の期間が大きく影響） |
| 4kランダム書き込みIOPS（qd32、クレジット枯渇後） | **3,025** | 601（一部再充填されたクレジットを含む） |
| 4kランダム読み取りレイテンシ（qd1） | 平均 **0.56 ms** / p99 0.87 ms | 平均1.65 ms、二峰性: p50 0.60 / p95 3.39 ms |
| 1 MiBシーケンシャル読み取り / 書き込み | 127 / 126 MiB/s（ベースライン125 MiB/s） | 130 / 129 MiB/s（170 GiB以下の場合の上限128 MiB/s） |
| 月額料金（ソウルリージョン、100 GiB） | **$9.12** | $11.40 |

一言で言えば、**同じ容量なら、gp2は25%高い料金で、3,000 IOPSを33分間提供します。**

gp3の次の選択肢であるgp3aのコストを試算した記事が2つあります: [EBS gp3とgp3a: EKSノードのログ急増時に得られる時間とコストの損益分岐点](https://blog.atomai.click/ebs-gp3a-eks-logs/)（韓国語）および [EKS StatefulSetボリュームでgp3aがEBSコストを下げる条件](https://blog.atomai.click/eks-statefulset-gp3a/)（韓国語）。

## テスト環境

| 項目 | 値 |
|------|-------|
| クラスター | Amazon EKS、Kubernetes 1.36、ap-northeast-2 |
| ノード | **m5.xlarge**（4 vCPU、16 GiB）、Karpenterがプロビジョニング。インスタンスのEBS上限: ベースライン6,000 IOPS / 1,150 Mbps（143.75 MB/s ≈137 MiB/s）、バースト18,750 IOPS / 4,750 Mbps |
| ボリューム | EBS **gp2 100 GiB**を1つ、**gp3 100 GiB**を1つ、デフォルト設定（`StorageClass`は`gp2` / `gp3`、EBS CSI driver） |
| Pod | `alpine:3.20` + `fio 3.36`、`direct=1`（ページキャッシュをバイパス）、`libaio`エンジン、テストファイル8 GiB |
| 実行方法 | **2つのボリュームを同時に測定したことはありません**。複数のボリュームはインスタンスの持続・バーストI/O予算を共有するため、同時テストでは干渉が生じます |
| 料金 | gp2は$0.114/GB-月、gp3は$0.0912/GB-月 + 追加IOPSは$0.0057/IOPS-月 + 追加スループットは$0.0456/MiB/s-月（ソウルリージョン、Pricing API、2026年9月） |

`nodeSelector`でm5.xlargeを指定している理由は1つだけです。インスタンスレベルのEBS上限（6,000 IOPS）がボリューム上限（3,000）を十分に上回り、ボリュームを観測する余裕を確保できるからです。総ノードI/Oと、インスタンスおよびボリュームの上限超過メトリクスも確認し、ボトルネックを特定してください。より小さいインスタンス（m5.largeのベースラインは3,600 IOPS）では、2つの上限の区別が曖昧になり、結果の解釈が難しくなります。

### Deploymentマニフェスト

記録された実行では`alpine:3.20` / fio 3.36を使用しました。Alpine 3.20は通常サポートが終了しているため、以下の**再実行**例では3.24.2を使用します。パッケージのバージョンは変わる可能性があります。表示されたfioのバージョンとイメージダイジェストを保存し、新しい結果は過去の測定値と分けてください。これは`ebs.csi.aws.com`と必要なIAM権限を設定済みの通常のEC2ノード向けであり、EKS Auto Modeプロビジョナー向けではありません。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: bench-storage
---
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: bench-gp2
provisioner: ebs.csi.aws.com
parameters:
  type: gp2
  encrypted: "true"
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Delete
---
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: bench-gp3
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  encrypted: "true"
  iops: "3000"
  throughput: "125"
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Delete
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: bench-gp2
  namespace: bench-storage
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: bench-gp2
  resources:
    requests:
      storage: 100Gi
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: bench-gp3
  namespace: bench-storage
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: bench-gp3
  resources:
    requests:
      storage: 100Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: fio
  namespace: bench-storage
  annotations:
    karpenter.sh/do-not-disrupt: "true"   # keep consolidation from evicting a 45-minute measurement
spec:
  nodeSelector:
    node.kubernetes.io/instance-type: m5.xlarge
  containers:
    - name: fio
      image: alpine:3.24.2
      command: ["sh", "-c", "apk add --no-cache fio && fio --version && sleep infinity"]
      resources:
        requests: { cpu: "1", memory: 1Gi }
        limits: { cpu: "2", memory: 2Gi }
      volumeMounts:
        - { name: gp2, mountPath: /mnt/gp2 }
        - { name: gp3, mountPath: /mnt/gp3 }
  volumes:
    - name: gp2
      persistentVolumeClaim: { claimName: bench-gp2 }
    - name: gp3
      persistentVolumeClaim: { claimName: bench-gp3 }
  restartPolicy: Never
```

> `karpenter.sh/do-not-disrupt`アノテーションがあるのは、これなしで最初に試したベンチマークが実際に失敗したためです。ノード上の別のワークロードが終了すると、Karpenterはノードを「Underutilized」と判断し、統合を開始して、45分間の実行の途中でfio Podを退避させました（終了コード137）。このアノテーションは、一部の自発的な中断を防ぎます。ノード障害、Spotの中断、強制終了、または`terminationGracePeriod`の経過に対する保護を保証するものではありません。また、PDBでも非自発的な障害は防げません。結果を永続化し、実行を再開できるようにしてください。

### fioコマンド

各フェーズでは以下の共通オプションを使用し、記載順に1つずつ実行しました。

```bash
COMMON="--ioengine=libaio --direct=1 --group_reporting --output-format=json"

# 0. lay out the test files (8 GiB, sequential write)
fio --name=layout --filename=/mnt/gp3/testfile --size=8G --rw=write --bs=1M $COMMON
fio --name=layout --filename=/mnt/gp2/testfile --size=8G --rw=write --bs=1M $COMMON

# 1. 4k random read, qd32: gp3 for 600 s, gp2 for 2,700 s (45 minutes, to catch the credit cliff)
fio --name=gp3-randread --filename=/mnt/gp3/testfile --size=8G --rw=randread --bs=4k \
    --iodepth=32 --runtime=600  --time_based --write_iops_log=gp3_rr --log_avg_msec=1000 $COMMON
fio --name=gp2-randread --filename=/mnt/gp2/testfile --size=8G --rw=randread --bs=4k \
    --iodepth=32 --runtime=2700 --time_based --write_iops_log=gp2_rr --log_avg_msec=1000 $COMMON

# 2. 4k random write, qd32, 120 s (gp2 has exhausted its credits by now)
fio --name=gp3-randwrite --filename=/mnt/gp3/testfile --size=8G --rw=randwrite --bs=4k --iodepth=32 --runtime=120 --time_based $COMMON
fio --name=gp2-randwrite --filename=/mnt/gp2/testfile --size=8G --rw=randwrite --bs=4k --iodepth=32 --runtime=120 --time_based $COMMON

# 3. 4k random read, qd1, 60 s: end-to-end completion latency at low concurrency
fio --name=gp3-lat --filename=/mnt/gp3/testfile --size=8G --rw=randread --bs=4k --iodepth=1 --runtime=60 --time_based $COMMON
fio --name=gp2-lat --filename=/mnt/gp2/testfile --size=8G --rw=randread --bs=4k --iodepth=1 --runtime=60 --time_based $COMMON

# 4. 1 MiB sequential read/write, qd8, 60 s: throughput ceiling
fio --name=gp3-seqread  --filename=/mnt/gp3/testfile --size=8G --rw=read  --bs=1M --iodepth=8 --runtime=60 --time_based $COMMON
fio --name=gp3-seqwrite --filename=/mnt/gp3/testfile --size=8G --rw=write --bs=1M --iodepth=8 --runtime=60 --time_based $COMMON
fio --name=gp2-seqread  --filename=/mnt/gp2/testfile --size=8G --rw=read  --bs=1M --iodepth=8 --runtime=60 --time_based $COMMON
fio --name=gp2-seqwrite --filename=/mnt/gp2/testfile --size=8G --rw=write --bs=1M --iodepth=8 --runtime=60 --time_based $COMMON
```

## 測定1. 4kランダム読み取りを45分間実行: クレジット急落

![IOPS時系列: gp3は10分間、3,000 IOPSを維持する。gp2は3,000 IOPSを維持した後、1,999秒時点で垂直に300 IOPSまで低下する。](../.gitbook/assets/en-storage-01-ebs-gp2-gp3-iops-timeline.svg)

これはfioが記録した1秒ごとのIOPSログ（gp2は2,699サンプル、gp3は600サンプル）を、そのままプロットしたものです。以下の表では各ログの最初の1秒分のサンプル（両ボリュームとも5,997で、原因を別途調査する必要がある初期過渡値）を除外しています。これを含めると、サマリーの平均値が変わる場合があります。

| | gp3（600秒） | 急落前のgp2（0～1,999秒） | 急落後のgp2（2,000～2,700秒） |
|---|---|---|---|
| 平均IOPS | **3,001** | **3,001** | **300** |
| 最小 / 最大 | 2,991 / 3,004 | 2,997 / 3,005 | 297 / 304 |
| 平均レイテンシ（qd32） | 10.4 ms | ≈10.4 ms | ≈106 ms |

読み取り方:

- **急落前のgp2はgp3と見分けがつかないほど同等です。** どちらも3,001 IOPSを提供し、p50はどちらも10.0～10.2 msです。このケースでは「gp2は遅い」というのは誤りです。クレジットのあるgp2ボリュームは3,000 IOPSのボリュームです。
- **急落は1秒で起きました。** 1,998秒時点では3,001 IOPS、1,999秒では2,659、2,000秒では300です。徐々に低下するのではなく、スイッチを切り替えたように容量の90%が消失します。アプリケーションから見ると、「何もデプロイしていないのに、データベースのクエリが突然10倍遅くなった」という障害パターンです。
- **数値はAWSのドキュメントに1秒以内の差で一致します。** 100 GiBのgp2ボリュームのベースラインは3 IOPS/GiB × 100 = **300 IOPS**、クレジットプールは5.4M、バースト時間は`5,400,000 ÷ (3,000 − 300) = 2,000 s`です。AWSの表には「100 GiB → 2,000秒」とありますが、実測値は1,999秒でした。
- **レイテンシ106 msは、ボリューム自体が遅いことを意味しません。** Littleの法則（平均レイテンシ = 処理中のI/O数 ÷ スループット）を適用すると、32 ÷ 300 = 106.7 msです。毎秒300件しか完了しない一方、32件のI/Oを処理中の状態に保つため、キューが伸びます。3,000 IOPS時の10.4 msも同じ計算です（32 ÷ 3,000 = 10.7 ms）。**これは処理中の平均I/O数が約32の場合の総応答時間の概算であり、キューイング時間とサービス時間を分離するものではありません。** fioの同じ`slat`、`clat`、または`lat`メトリクスを実行間で比較してください。

> **テスト条件の開示**: 記録された実行のおよそ13分前に、最初の試行（Karpenterによる退避で途中終了）で、同じgp2ボリュームに約8分間（14:55～15:03 UTC）、すでに3,000 IOPSの負荷をかけていました。単純なクレジットモデルでは、この事前消費によって急落が2,000秒より早まるはずですが、実測では2,000秒時点でした。理由を特定できませんでした（退避前に実際にI/Oが行われていた時間が不確かです）。**1秒以内に90%低下する急落の形状と、300 IOPSという下限は、この実行で報告された結果**として扱い、**正確な時間の計画値にはAWSの計算式（2,000秒）を使用してください。**

## 測定2. クレジット枯渇後のランダム書き込み: 3,025対601 IOPS

| 4kランダム書き込み、qd32、120秒 | gp3 | gp2（枯渇直後） |
|---|---|---|
| IOPS | **3,025** | **601** |
| 平均レイテンシ | 10.3 ms | 52.0 ms |
| p50 / p95 / p99 | 10.2 / 11.2 / 12.0 ms | 11.1 / 109.6 / 133.7 ms |

ここで本当に重要なのは、gp2がベースラインの300ではなく、601 IOPSを記録した理由です。gp2の書き込みテスト直前の120秒間（gp3の書き込みテスト中）、gp2はアイドル状態で、**300クレジット/秒 × 120秒 = 36,000クレジット**を蓄積しました。120秒のテストでこの36,000クレジットを使うと、ベースラインの300 IOPSに300 IOPSが加わり、ちょうど**600 IOPS**になります。実測値は601でした。

つまりgp2のクレジットプールは、一度使い切ったら「永遠に空」のままではありません。**ボリュームがアイドル状態の間、ゆっくり補充される銀行口座**のようなものです。そのため、断続的なトラフィック下のgp2は「速いときも遅いときもある」状態になります。必要なときに再現しにくいため、デバッグが難しいパターンです。二峰性の分布（p50は11 ms、p95は110 ms）はその特徴です。クレジットが残っている秒は速く、なくなった秒はキューで待たされます。

## 測定3. qd1レイテンシ: 低並行性での分布

キュー深度を1にすると、アプリケーションが生成する並行性が抑えられます。それでも、カーネル、仮想化、EBSサービス、スロットリングによる遅延が加わる可能性があり、物理SSDだけを測定するものではありません。

| 4kランダム読み取り、qd1、60秒 | gp3 | gp2（スロットリング中） |
|---|---|---|
| 平均レイテンシ | **0.564 ms** | 1.651 ms |
| p50 | 0.569 ms | **0.602 ms** |
| p95 | 0.627 ms | 3.391 ms |
| p99 | 0.872 ms | 3.555 ms |
| 実測IOPS | 1,759 | 603 |

- **gp3の0.56 ms（p99 0.87 ms）は、この環境におけるEBS汎用SSDの実際の往復時間です。** qd1では1,759 IOPSが上限の3,000未満なので、スロットリングはなく、レイテンシだけでスループットが決まりました（1 ÷ 0.564 ms ≈ 1,773）。
- **gp2のp50を見てください: 0.602 msです。** I/Oの半分はgp3と同じ速さです。p50の値が近いからといって、物理デバイスやサービス内部の仕組みが同一だとは言えません。残り半分は3.4～3.6 msでした。1秒あたりの許容量（603 IOPS。測定2と同じ計算で、60秒間の休止中に蓄積した18,000クレジットにベースライン300を加えた値）を超えたI/Oが、スロットリングキューで待たされたためです。
- 実務上の結論: **スロットリングは平均値ではなく、分布の形に現れます。** 平均レイテンシしか表示しないダッシュボードでは1.6 ms（「少し遅い」）と見えますが、p95は6倍に跳ね上がっています。そのため、ストレージのダッシュボードではp50をp95/p99と並べて確認する必要があります。

## 測定4. 1 MiBシーケンシャル: どちらも125～128 MiB/sで上限に達する

| 1 MiBシーケンシャル、qd8、60秒 | gp3読み取り | gp3書き込み | gp2読み取り | gp2書き込み |
|---|---|---|---|---|
| スループット | 127.3 MiB/s | 126.0 MiB/s | 130.3 MiB/s | 128.9 MiB/s |
| 平均レイテンシ | 58.0 ms | 58.5 ms | 56.7 ms | 57.3 ms |

ここではgp2とgp3は実質的に同等です。gp3はベースラインの125 MiB/sで頭打ちになり、gp2は170 GiB以下のボリュームの上限である128 MiB/sで頭打ちになります。計算上、gp2のシーケンシャルテストが空のクレジットプールによって遅くならなかった理由も説明できます。EBSでは1 MiBのI/Oを256 KiBの操作4回分として数えるため、130 MiB/s ≈ 520 IOPSとなり、直前の120秒間の休止中に蓄積された36,000クレジットの範囲内です。IOPSの上限より先に、スループットの上限に達しました。

もう1点あります。このノード（m5.xlarge）のインスタンスレベルのEBS帯域幅のベースラインは1,150 Mbps ≈ **137 MiB/s**です。バースト容量が利用できる間は、250 MiB/sに設定したgp3ボリュームでも137 MiB/sを超えることがあります。**長期にわたる持続的な需要は、約137 MiB/sのベースラインを基準に計画してください。** AWSが定める最大パフォーマンスは、24時間に少なくとも1回、30分間提供されるものであり、必ずちょうど30分間使えるという一定の許容量ではありません。ボリュームをアップグレードする前に、インスタンスの仕様書にあるEBS帯域幅の項目を確認してください。[ClickHouseのベンチマーク](../database/01-clickhouse-on-eks.md)にある全件スキャンも、同じ理由でちょうどこの125～137 MiB/sの範囲で停滞しました。

## 料金で比較

ソウルリージョンの料金（Pricing API、2026年9月）では、「3,000 IOPSを得る方法は？」という問いに対して、gp2を使い続ける理由はありません。

| 構成 | 月額料金 | 持続可能なIOPS | スループット |
|---------------|--------------|------------------|------------|
| gp2 100 GiB | $11.40 | **300**（3,000のバーストは最長33分） | 128 MiB/s |
| gp3 100 GiB（デフォルト） | **$9.12** | **3,000**、無制限 | 125 MiB/s |
| gp3 100 GiB + 6,000 IOPS | $26.22（$9.12 + 3,000 × $0.0057） | 6,000 | 125 MiB/s |
| gp3 100 GiB + 250 MiB/s | $14.82（$9.12 + 125 × $0.0456） | 3,000 | 250 MiB/s |
| gp2 1,000 GiB（IOPS確保のために「容量を増やした」ボリューム） | $114.00 | 3,000 | 250 MiB/s |

実際によく見られる無駄は、最後の行です。gp2の時代には、IOPSが必要な100 GiBのデータセットに対して、1,000 GiBを割り当てるのが一般的でした。gp3 100 GiBなら同じ3,000 IOPSを$**9.12**で実現でき、12.5倍安くなります（$114.00 ÷ $9.12）。IOPSと容量を切り離せることがgp3の本質であり、この表はその結果です。

## Kubernetesでgp3に移行する

### 新しいボリューム: gp3をデフォルトのStorageClassにする

StorageClassのデフォルトは、クラスターのバージョンやプロビジョニング方法によって異なります。`kubectl get storageclass -o yaml`でプロビジョナー、タイプ、デフォルトのアノテーションを確認してください。以下は通常のEBS CSIの例です。既存のデフォルトクラスがあれば、必要に応じて明示的に調整してください。

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: gp3
  annotations:
    storageclass.kubernetes.io/is-default-class: "true"
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  encrypted: "true"
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
```

```bash
# Run only if gp2 actually exists and is the default.
kubectl annotate storageclass gp2 storageclass.kubernetes.io/is-default-class="false" --overwrite
kubectl apply -f gp3-storageclass.yaml
```

### 既存のPVC: VolumeAttributesClassでその場で変更する

`VolumeAttributesClass`（`storage.k8s.io/v1`、Kubernetes 1.34からGA）を使うと、PVCを削除せずにボリュームのタイプを変更できます。EBS CSI driverは`type`、`iops`、`throughput`パラメーターをサポートしており、内部でEBS Elastic Volumes（`ModifyVolume`）を呼び出すため、Podは稼働を続けます。

```yaml
apiVersion: storage.k8s.io/v1
kind: VolumeAttributesClass
metadata:
  name: gp3-baseline
driverName: ebs.csi.aws.com
parameters:
  type: gp3
```

上記のVACを`gp3-baseline-volumeattributesclass.yaml`として保存してください。`kubectl api-resources --api-group=storage.k8s.io`でAPIの検出結果を確認し、互換性のあるEBS CSI/external-provisioner/resizerのバージョンをインストールしてください。PVCの名前空間を指定します。タイプだけを指定すると、gp2からgp3のベースラインに下げず、より高いスループットが維持される場合があり、その分の追加料金が発生します。

```bash
kubectl apply -f gp3-baseline-volumeattributesclass.yaml
kubectl patch pvc data-postgres-0 --type=merge -p '{"spec":{"volumeAttributesClassName":"gp3-baseline"}}'
kubectl get pvc data-postgres-0 -o jsonpath='{.status.currentVolumeAttributesClassName}'
```

注意点が2つあります。EBSでは、同じボリュームに次の変更を行う前に、各変更が`completed`状態になる必要があります（1 TiBのボリュームでは通常、完了まで最大6時間かかりますが、完了はベストエフォートです）。また、**24時間の期間内に1つのボリュームへ行える変更は最大4回**なので、タイプ、IOPS、スループットの変更は1つのリクエストにまとめてください。Kubernetes 1.31～1.33では、ディストリビューションの`v1beta1` APIと、コントロールプレーン/サイドカーのfeature gate設定を確認してください。`ModifyVolume`を直接実行してもVACを使用しても、既存の`storageClassName`が自動的に変わることはありません。PVC/VACで意図した属性を管理し、PVCの変更ステータスと実際のEBSタイプ/IOPS/スループットの両方を確認してください。

### 残っているgp2にアラームを設定する

移行が完了するまでは、**CloudWatchのEBSメトリクス`BurstBalance`**（残りクレジットの割合）にアラームを設定してください。この記事のgp2ボリュームでは、残量15%は、3,000 IOPSを一定に保つ場合のおよそ5分に相当します。実際の消費量、アラームの評価期間、欠損データを考慮してください。急落は予告なく発生します。クレジット残量がその予告になります。

## 再現方法

1. 上記のマニフェストを適用します: `kubectl apply -f bench-storage.yaml`を実行し、続けて`kubectl wait -n bench-storage pod/fio --for=condition=Ready --timeout=300s`を実行します。
2. fioコマンドのブロックをPod内のシェルスクリプトに入れ、**`nohup`で実行**し、結果をボリューム（`/mnt/gp3/results`）に書き込みます。`kubectl exec`が45分間接続を維持すると想定しないでください。また、Podとともに`/tmp`の内容も消えます。
3. `--write_iops_log`の出力（`*_iops.1.log`、形式は`time_ms, iops, ...`）をそのままプロットし、IOPSの時系列を表示します。
4. 専用の`bench-storage`名前空間を削除する前に、未加工のJSON、IOPSログ、CloudWatchの時系列、PVC/EBS設定をクラスター外にエクスポートします。この例では`Delete` reclaimPolicyを使用しているため、データも削除されます。クラスター全体に適用される`bench-gp2`/`bench-gp3` StorageClassは、別途削除してください。料金は実際のノード、ボリューム、EKSコントロールプレーン、ネットワークの使用状況に応じて発生し、実行後もリソースが残っている時間も課金対象になります。

## 注意事項

- **単一ボリューム、単一回の実行です。** AWSはgp2とgp3の両方について、「プロビジョニングされたパフォーマンスを99%の時間提供」するように設計しています。そのため、別の日に別のボリュームを使うと、IOPSが数パーセント異なる場合があります。この記事で扱うのは**クレジットモデルの形状**であり、絶対値ではありません。
- 急落測定前にgp2ボリュームへ負荷をかけていた件については、測定1の開示を参照してください。
- `direct=1`はページキャッシュをバイパスします。実際のデータベースはバッファプールとOSキャッシュのおかげで、はるかに少ないIOPSで動作します。まさにそのためにgp2の急落は「ときどきしか」現れず、原因究明に時間がかかります。
- 100 GiBを超えるgp2ボリュームでは、容量に比例してベースラインが上がります（334 GiB → 1,002 IOPS）。1,000 GiB以上ではベースラインが少なくとも3,000 IOPSになるため、急落はありません。ここでの結論が当てはまるのは、**ベースラインが3,000 IOPS未満のgp2ボリューム**です。

## 関連記事

- [ストレージの概要](./README.md): EKSストレージの選び方と、このベンチマークの位置づけ
- [EKSストレージ 第1部](../eks/04-eks-storage-part1.md): EBS CSI driverのインストールとStorageClassの基礎
- [EKS上のClickHouse実測ベンチマーク](../database/01-clickhouse-on-eks.md): この記事の125 MiB/sのスループット上限が、実際のデータベースの全件スキャンにどう現れるか

## 参照資料

- [EBS gp2/gp3のパフォーマンス](https://docs.aws.amazon.com/ebs/latest/userguide/general-purpose.html)
- [EC2のEBS最適化帯域幅](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ebs-optimized.html)
- [EBSの変更に関する考慮事項](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-modify-volume.html)
- [VolumeAttributesClass](https://kubernetes.io/docs/concepts/storage/volume-attributes-classes/)
- [EBS CSIによるボリューム変更](https://github.com/kubernetes-sigs/aws-ebs-csi-driver/blob/master/docs/modify-volume.md)
- [Karpenterによる中断](https://karpenter.sh/docs/concepts/disruption/)
- [fioのレイテンシ定義](https://github.com/axboe/fio/blob/master/HOWTO.rst)
- [Alpineのリリースサポート](https://alpinelinux.org/releases/)
