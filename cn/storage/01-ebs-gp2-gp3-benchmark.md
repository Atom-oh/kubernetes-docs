# EBS gp2 与 gp3 实测基准测试

> **记录的测试环境**：Kubernetes 1.36（Amazon EKS）、EBS CSI driver、fio 3.36
> **最后更新**：2026 年 10 月 16 日

AWS 的一句话宣传语——“从 gp2 迁移到 gp3，节省 20%，性能相同或更好”——广为人知，但很难找到图表说明这种差异**会在何时、以何种形式**出现在 Kubernetes PVC 上。本文将**一个 100 GiB gp2 PVC 和一个 100 GiB gp3 PVC**挂载到同一个 EKS 节点，并用 fio 对两者进行 45 分钟的高负载测试。重点不是“gp2 很慢”，而是：**gp2 有 33 分钟与 gp3 难以区分，随后在不到一秒内降至十分之一**。这些是原始运行中记录的结果，不保证重复测试会得到相同结果。比较不同运行结果时，请记录初始积分、driver/image 版本和节点状况。

![架构图：一个 fio Pod 通过 EBS CSI 挂载的块设备向 gp3（固定 3,000 IOPS）和 gp2（300 IOPS 基准性能，外加 I/O 积分池）发送 4k 随机 I/O；积分池余额报告到 CloudWatch BurstBalance。](../.gitbook/assets/en-storage-01-ebs-gp2-gp3-benchmark-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-storage-01-ebs-gp2-gp3-benchmark-0.html)

## TL;DR：测量结果

| 指标（100 GiB，m5.xlarge） | gp3 | gp2 |
|-----------------------------|-----|-----|
| 4k 随机读取 IOPS（qd32） | 平均 **3,001**，持续 600 秒平稳运行（最低 2,991） | **3,001 → 300**，在 1,999 秒时骤降 |
| 4k 随机读取 p99 延迟（qd32） | 12.9 ms | 109.6 ms（主要受骤降后的时段影响） |
| 4k 随机写入 IOPS（qd32，积分耗尽后） | **3,025** | 601（包含部分重新累积的积分） |
| 4k 随机读取延迟（qd1） | 平均 **0.56 ms** / p99 0.87 ms | 平均 1.65 ms，呈双峰分布：p50 0.60 / p95 3.39 ms |
| 1 MiB 顺序读取 / 写入 | 127 / 126 MiB/s（基准性能 125 MiB/s） | 130 / 129 MiB/s（≤170 GiB 时上限为 128 MiB/s） |
| 月费（首尔区域，100 GiB） | **$9.12** | $11.40 |

一句话总结：**容量相同的情况下，gp2 让你以高出 25% 的价格购买 33 分钟的 3,000 IOPS。**

以下两篇文章计算了 gp3 之后的下一种选择 gp3a 的成本：[EBS gp3 与 gp3a：当 EKS 节点日志激增时，花钱买时间及成本盈亏平衡点](https://blog.atomai.click/ebs-gp3a-eks-logs/)（韩语）以及 [gp3a 何时能降低 EKS StatefulSet 卷的 EBS 成本](https://blog.atomai.click/eks-statefulset-gp3a/)（韩语）。

## 测试环境

| 项目 | 值 |
|------|-------|
| 集群 | Amazon EKS、Kubernetes 1.36、ap-northeast-2 |
| 节点 | **m5.xlarge**（4 vCPU，16 GiB），由 Karpenter 配置；实例 EBS 限制：基准性能 6,000 IOPS / 1,150 Mbps（143.75 MB/s ≈137 MiB/s），突发性能 18,750 IOPS / 4,750 Mbps |
| 卷 | 一个 EBS **gp2 100 GiB** 卷和一个 **gp3 100 GiB** 卷，使用默认设置（`StorageClass` 为 `gp2` / `gp3`，EBS CSI driver） |
| Pod | `alpine:3.20` + `fio 3.36`，`direct=1`（绕过页缓存），`libaio` 引擎，8 GiB 测试文件 |
| 执行方式 | **两个卷从未同时测量**；多个卷共享实例持续/突发 I/O 预算，因此并发测试会造成干扰 |
| 定价 | gp2 $0.114/GB-月，gp3 $0.0912/GB-月 + 额外 IOPS $0.0057/IOPS-月 + 额外吞吐量 $0.0456/MiB/s-月（首尔区域，Pricing API，2026 年 9 月） |

`nodeSelector` 固定选择 m5.xlarge，只有一个原因：其实例级 EBS 限制（6,000 IOPS）远高于卷的限制（3,000），从而留出余量来观察卷的表现。还要通过节点总 I/O 以及实例/卷超限指标确认瓶颈所在。在较小的实例上（m5.large 的基准性能为 3,600 IOPS），这两个限制会相互混淆，结果也就难以解读。

### Deployment 清单

记录的运行使用了 `alpine:3.20` / fio 3.36。Alpine 3.20 已退出常规支持，因此下面的**重新运行**示例使用 3.24.2。软件包版本可能发生变化：保存打印出的 fio 版本和镜像摘要，并将新结果与历史测量结果分开。这适用于已配置 `ebs.csi.aws.com` 及其 IAM 权限的常规 EC2 节点，不适用于 EKS Auto Mode 配置器。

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

> 添加 `karpenter.sh/do-not-disrupt` 注解是有原因的：第一次尝试此基准测试时没有这个注解，结果确实失败了。当节点上的另一个工作负载退出后，Karpenter 判定该节点“利用率不足”，开始整合节点，并在 45 分钟运行进行到一半时驱逐了 fio Pod（退出码 137）。此注解会阻止某些自愿中断，但不能保证节点故障、Spot 中断、强制终止或终止宽限期已到时不受影响；PDB 同样无法阻止非自愿故障。请持久化保存结果，并确保运行可重新启动。

### fio 命令

每个阶段都使用下列通用选项，并按此顺序逐项运行。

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

## 测量 1：45 分钟的 4k 随机读取：积分骤降

![IOPS 时间序列：gp3 在 10 分钟内保持平稳的 3,000 IOPS；gp2 保持 3,000 IOPS，随后在 1,999 秒时垂直降至 300 IOPS。](../.gitbook/assets/en-storage-01-ebs-gp2-gp3-iops-timeline.svg)

这是 fio 记录的每秒 IOPS 日志（gp2 有 2,699 个样本，gp3 有 600 个），按原样绘制。下表排除了每个日志的首个一秒样本（两个卷均为 5,997，这是一个原因仍需单独追查的初始瞬态；将其纳入可能会改变汇总平均值）。

| | gp3（600 秒） | gp2 骤降前（0–1,999 秒） | gp2 骤降后（2,000–2,700 秒） |
|---|---|---|---|
| 平均 IOPS | **3,001** | **3,001** | **300** |
| 最低 / 最高 | 2,991 / 3,004 | 2,997 / 3,005 | 297 / 304 |
| 平均延迟（qd32） | 10.4 ms | ≈10.4 ms | ≈106 ms |

解读方法：

- **骤降前，gp2 与 gp3 难以区分**。两者都提供 3,001 IOPS；两者的 p50 都处于 10.0–10.2 ms。“gp2 很慢”在这里完全不成立：有积分的 gp2 卷就是一个 3,000 IOPS 的卷。
- **骤降只用了 1 秒**。1,998 秒时为 3,001 IOPS，1,999 秒时为 2,659，2,000 秒时为 300。性能不是逐渐下降的；90% 的容量仿佛开关一拨就消失了。从应用的角度看，这就是“数据库查询突然慢了 10 倍，但没人部署任何东西”的事故模式。
- **这些数字与 AWS 文档的计算结果相差不到一秒**。100 GiB gp2 卷的基准性能为 3 IOPS/GiB × 100 = **300 IOPS**，积分池有 5.4M 积分，突发持续时间为 `5,400,000 ÷ (3,000 − 300) = 2,000 s`。AWS 表格列出的数据是“100 GiB → 2,000 秒”；我们测得 1,999 秒。
- **106 ms 的延迟并不意味着卷本身很慢**。Little 定律（平均延迟 = 未完成 I/O 数 ÷ 吞吐量）计算得出 32 ÷ 300 = 106.7 ms。我们让 32 个 I/O 保持在途，但每秒只完成 300 个，因此队列会增长。3,000 IOPS 时的 10.4 ms 也来自同样的计算（32 ÷ 3,000 = 10.7 ms）。**当平均在途 I/O 约为 32 时，这可以近似表示总响应时间；但无法区分排队时间与服务时间**。请在不同运行之间比较相同的 fio `slat`、`clat` 或 `lat` 指标。

> **测试条件说明**：在记录此次运行的大约 13 分钟前，第一次尝试（被 Karpenter 驱逐而提前中断）已经以 3,000 IOPS 对同一个 gp2 卷进行了约 8 分钟的负载测试（14:55–15:03 UTC）。简单的积分模型表明，这次预先消耗积分应当使骤降早于 2,000 秒；但我们观测到的骤降发生在 2,000 秒。我们无法确定原因（驱逐前实际 I/O 持续时间不确定）。请将**本次运行中记录的骤降形态（一秒内下降 90%）和最低值（300 IOPS）视为测量结果**，并将 **AWS 公式（2,000 秒）作为精确持续时间的规划值**。

## 测量 2：积分耗尽后的随机写入：3,025 对 601 IOPS

| 4k 随机写入，qd32，120 秒 | gp3 | gp2（刚耗尽积分后） |
|---|---|---|
| IOPS | **3,025** | **601** |
| 平均延迟 | 10.3 ms | 52.0 ms |
| p50 / p95 / p99 | 10.2 / 11.2 / 12.0 ms | 11.1 / 109.6 / 133.7 ms |

这里真正值得注意的是 gp2 为什么达到 601 IOPS，而不是其 300 IOPS 的基准值。在 gp2 写入测试前紧接着的 120 秒内（也就是 gp3 写入测试运行期间），gp2 处于空闲状态，并累积了 **300 积分/秒 × 120 秒 = 36,000 积分**。在 120 秒测试中用掉这 36,000 积分，相当于在 300 IOPS 的基准值之上增加 300 IOPS，正好是 **600 IOPS**。实测值为 601。

所以，gp2 积分池并不是“耗尽后就永远空了”，而是**一个只要卷闲置就会缓慢补充的银行账户**。这就是为什么间歇性流量下的 gp2 “时快时慢”；这种模式很难排查，因为它很少能按需复现。双峰分布（p50 为 11 ms，p95 为 110 ms）就是其特征：还有积分的秒数很快；没有积分的秒数则会卡在队列里。

## 测量 3：qd1 延迟：低并发下的分布

队列深度为 1 会降低应用产生的并发。内核、虚拟化、EBS 服务和限流造成的延迟仍可能产生影响；这并不只是对物理 SSD 的测量。

| 4k 随机读取，qd1，60 秒 | gp3 | gp2（受限流） |
|---|---|---|
| 平均延迟 | **0.564 ms** | 1.651 ms |
| p50 | 0.569 ms | **0.602 ms** |
| p95 | 0.627 ms | 3.391 ms |
| p99 | 0.872 ms | 3.555 ms |
| 实际达到的 IOPS | 1,759 | 603 |

- **gp3 的 0.56 ms（p99 为 0.87 ms）是此环境中 EBS 通用型 SSD 的实际往返时间**。在 qd1 下，1,759 IOPS 低于 3,000 的上限，因此没有发生限流，吞吐量完全由延迟决定（1 ÷ 0.564 ms ≈ 1,773）。
- **看一下 gp2 的 p50：0.602 ms**。一半 I/O 的速度与 gp3 完全相同。p50 值相近，并不能证明物理设备或服务内部机制相同。另一半 I/O 的延迟达到 3.4–3.6 ms，因为超出每秒允许额度的 I/O（603 IOPS；计算方式与测量 2 相同：60 秒闲置期间累积 18,000 积分，再加上 300 IOPS 基准值）被滞留在限流队列中。
- 实际结论：**限流体现在分布形态上，而非平均值上**。只显示平均延迟的仪表板会读出 1.6 ms（“稍微慢一点”），而 p95 实际上已上升 6 倍。这就是存储仪表板需要同时显示 p50 和 p95/p99 的原因。

## 测量 4：1 MiB 顺序 I/O：两者上限均为 125–128 MiB/s

| 1 MiB 顺序 I/O，qd8，60 秒 | gp3 读取 | gp3 写入 | gp2 读取 | gp2 写入 |
|---|---|---|---|---|
| 吞吐量 | 127.3 MiB/s | 126.0 MiB/s | 130.3 MiB/s | 128.9 MiB/s |
| 平均延迟 | 58.0 ms | 58.5 ms | 56.7 ms | 57.3 ms |

在这里，gp2 和 gp3 的表现基本相同。gp3 的上限是其 125 MiB/s 的基准性能；gp2 的上限是 128 MiB/s，适用于 170 GiB 或以下的卷。计算也解释了为什么 gp2 的顺序测试没有因积分池耗尽而变慢：EBS 会将一次 1 MiB I/O 计为四次 256 KiB 操作，因此 130 MiB/s ≈ 520 IOPS，远低于此前 120 秒闲置期间累积的 36,000 积分。先触及的是吞吐量上限，而不是 IOPS 上限。

还有一点：此节点（m5.xlarge）的实例级 EBS 带宽基准值为 1,150 Mbps ≈ **137 MiB/s**。当实例突发容量可用时，吞吐量设为 250 MiB/s 的 gp3 卷可以超过 137 MiB/s。**规划长期持续需求时，请以约 137 MiB/s 的基准值为准**。AWS 规定每 24 小时内至少一次可达到最高性能 30 分钟，但这并不表示可用时长固定为恰好 30 分钟。升级卷前，请检查实例规格说明中的 EBS 带宽列。相同原因导致 [ClickHouse 基准测试](../database/01-clickhouse-on-eks.md)中的全表扫描卡在了 125–137 MiB/s 这个区间。

## 成本对比

按首尔区域价格（Pricing API，2026 年 9 月）计算，如果目标是“如何获得 3,000 IOPS”，就没有理由继续使用 gp2。

| 配置 | 月费 | 可持续 IOPS | 吞吐量 |
|---------------|--------------|------------------|------------|
| gp2 100 GiB | $11.40 | **300**（3,000 突发最多持续 33 分钟） | 128 MiB/s |
| gp3 100 GiB（默认） | **$9.12** | **3,000**，不限时 | 125 MiB/s |
| gp3 100 GiB + 6,000 IOPS | $26.22（$9.12 + 3,000 × $0.0057） | 6,000 | 125 MiB/s |
| gp3 100 GiB + 250 MiB/s | $14.82（$9.12 + 125 × $0.0456） | 3,000 | 250 MiB/s |
| gp2 1,000 GiB（为 IOPS 而“扩容”的卷） | $114.00 | 3,000 | 250 MiB/s |

最后一行对应的是实践中最常见的浪费。在 gp2 时代，要为需要 IOPS 的 100 GiB 数据集提供资源，常规做法是分配 1,000 GiB。gp3 100 GiB 可用 **$9.12** 提供相同的 3,000 IOPS，便宜 12.5 倍（$114.00 ÷ $9.12）。将 IOPS 与容量解耦正是 gp3 的核心，而这张表展示了由此带来的结果。

## 在 Kubernetes 上迁移到 gp3

### 新卷：将 gp3 设为默认 StorageClass

默认 StorageClass 因集群版本和配置方式而异。使用 `kubectl get storageclass -o yaml` 检查 provisioner、类型和默认注解。下面是常规 EBS CSI 示例；如有现存的默认类，请明确调整。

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

### 现有 PVC：使用 VolumeAttributesClass 原地修改

`VolumeAttributesClass`（`storage.k8s.io/v1`，自 Kubernetes 1.34 起 GA）可以在不删除 PVC 的情况下更改卷类型。EBS CSI driver 支持 `type`、`iops` 和 `throughput` 参数，并在底层调用 EBS Elastic Volumes（`ModifyVolume`），因此 Pod 可以继续运行。

```yaml
apiVersion: storage.k8s.io/v1
kind: VolumeAttributesClass
metadata:
  name: gp3-baseline
driverName: ebs.csi.aws.com
parameters:
  type: gp3
```

将上面的 VAC 保存为 `gp3-baseline-volumeattributesclass.yaml`。使用 `kubectl api-resources --api-group=storage.k8s.io` 检查 API 发现结果，并安装兼容的 EBS CSI/external-provisioner/resizer 版本。选择 PVC 所在的命名空间。只指定类型可能会保留 gp2 原有的较高吞吐量，而不是将其降至 gp3 基准值，并因此产生额外费用。

```bash
kubectl apply -f gp3-baseline-volumeattributesclass.yaml
kubectl patch pvc data-postgres-0 --type=merge -p '{"spec":{"volumeAttributesClassName":"gp3-baseline"}}'
kubectl get pvc data-postgres-0 -o jsonpath='{.status.currentVolumeAttributesClassName}'
```

有两点需要注意：EBS 要求同一卷的每次修改都必须达到 `completed` 状态后才能开始下一次修改（一个 1 TiB 卷通常最多需要六小时，但完成时间无法保证）；而且在滚动的 24 小时内，**每个卷最多允许修改四次**，因此应将类型、IOPS 和吞吐量的更改合并到一个请求中。此外，在 Kubernetes 1.31–1.33 上，请确认发行版的 `v1beta1` API 和 control-plane/sidecar 功能门配置。直接调用 ModifyVolume 和使用 VAC 都不会自动更改现有的 `storageClassName`。请通过 PVC/VAC 管理期望属性，并检查 PVC 修改状态以及实际 EBS 类型/IOPS/吞吐量。

### 监控尚未迁移的 gp2

迁移完成前，请针对 CloudWatch EBS 指标 **`BurstBalance`**（剩余积分百分比）设置告警。对于本文中的 gp2 卷，余额为 15% 时，在持续 3,000 IOPS 的情况下大约还可运行五分钟；实际消耗量、告警评估周期和缺失数据都可能影响这一估算。性能骤降不会提前通知；积分余额就是预警。

## 如何复现

1. 应用上述清单：`kubectl apply -f bench-storage.yaml`，然后运行 `kubectl wait -n bench-storage pod/fio --for=condition=Ready --timeout=300s`。
2. 将 fio 命令块放入 Pod 内的 Shell 脚本，并使用 `nohup` **运行**，将结果写入卷（`/mnt/gp3/results`）。不要假设 `kubectl exec` 能持续 45 分钟；Pod 的 `/tmp` 会随 Pod 一起消失。
3. 直接绘制 `--write_iops_log` 输出（`*_iops.1.log`，格式为 `time_ms, iops, ...`），得到 IOPS 时间序列。
4. 删除专用的 `bench-storage` 命名空间前，将原始 JSON、IOPS 日志、CloudWatch 时间序列和 PVC/EBS 设置导出到集群之外。此示例使用 Delete 回收策略，因此数据也会被删除。请另外删除集群范围的 `bench-gp2` / `bench-gp3` StorageClass。费用取决于实际的节点、卷、EKS 控制平面和网络使用量，包括运行结束后资源继续保留的时长。

## 注意事项

- **单个卷，单次运行**。AWS 对 gp2 和 gp3 的设计目标都是“99% 的时间内达到预置性能”，因此，不同日期测试的其他卷，其 IOPS 可能会有几个百分点的偏差。本文关注的是**积分模型的变化形态**，而不是绝对数值。
- 有关骤降测量前 gp2 卷曾承受负载的情况，请参阅测量 1 中的说明。
- `direct=1` 会绕过页缓存。真实数据库有缓冲池和操作系统缓存，因此用少得多的 IOPS 也能正常运行；这恰恰是 gp2 的性能骤降“只在某些时候”出现、且需要很长时间才能诊断出来的原因。
- 大于 100 GiB 的 gp2 卷具有按比例提高的基准性能（334 GiB → 1,002 IOPS）；而在 1,000 GiB 及以上时，基准性能至少为 3,000 IOPS，因此不会出现性能骤降。本文结论适用于**基准性能低于 3,000 IOPS 的 gp2 卷**。

## 延伸阅读

- [存储概览](./README.md)：如何选择 EKS 存储，以及本基准测试的适用场景
- [EKS 存储（第 1 部分）](../eks/04-eks-storage-part1.md)：安装 EBS CSI driver 和 StorageClass 基础知识
- [EKS 上的 ClickHouse 实测基准测试](../database/01-clickhouse-on-eks.md)：本文提到的 125 MiB/s 吞吐量上限如何影响真实数据库的全表扫描

## 参考资料

- [EBS gp2/gp3 性能](https://docs.aws.amazon.com/ebs/latest/userguide/general-purpose.html)
- [EC2 EBS 优化带宽](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ebs-optimized.html)
- [EBS 修改注意事项](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-modify-volume.html)
- [VolumeAttributesClass](https://kubernetes.io/docs/concepts/storage/volume-attributes-classes/)
- [EBS CSI 卷修改](https://github.com/kubernetes-sigs/aws-ebs-csi-driver/blob/master/docs/modify-volume.md)
- [Karpenter 中断](https://karpenter.sh/docs/concepts/disruption/)
- [fio 延迟定义](https://github.com/axboe/fio/blob/master/HOWTO.rst)
- [Alpine 版本支持](https://alpinelinux.org/releases/)
