# EKS 上的 ClickHouse 实测基准

> **记录的测试环境**：ClickHouse 24.8（实测版本；24.x 系列现已终止生命周期，参见“测试环境”下的版本说明）、Kubernetes 1.36（Amazon EKS）
> **最后更新**：2026年12月19日

每份基准报告都说“ClickHouse 很快”，但要找到在**普通 EKS 节点和默认 gp3 卷上测得的数据**，出乎意料地困难。本文将 1 亿条 Kubernetes 日志加载到一个刻意保持适中的环境中（4 vCPU 节点和默认配置的 gp3 100 GiB 卷），并测量实际表现。这里报告的是历史结果。本页不包含完整的原始 query_log、每条精确查询或每次缓存状态，因此不能保证能得到完全相同的数据。对于下文的新一轮测试示例，请保留精确的 SQL、设置、版本和原始结果。

![架构图，显示从 numbers_mt 生成器到 MergeTree 表的数据写入路径，以及经由主索引剪枝、布隆过滤器跳过索引和列读取的查询路径；列数据可由页缓存提供，也可直接从 gp3 读取。](../.gitbook/assets/en-database-01-clickhouse-on-eks-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-database-01-clickhouse-on-eks-0.html)

## TL;DR：实测结果

| 测量项 | 结果 |
|-------------|--------|
| 写入（服务器内生成 + 插入） | 1 亿行 / 106.7 秒 = **约 94 万行/秒** |
| 存储大小（默认 LZ4） | 15.37 GiB → **7.82 GiB（1.97 倍）** |
| 存储大小（ZSTD(3)） | 15.37 GiB → **4.16 GiB（3.7 倍）**，比 LZ4 小 47% |
| ORDER BY 键范围计数（1 小时窗口） | **4 毫秒**（计数 59,916 行，而读取量仅为 1 亿行中的 16,385 行） |
| 按 Pod 分组统计 ERROR 数量（2 天窗口） | **0.36 秒**（扫描 2800 万行） |
| `LIKE '%timeout%'` 全表扫描 | 热缓存 **2.63 秒** / 请求 Direct I/O **31.5 秒**（相差 12 倍） |
| trace_id 点查 | 全表扫描 1.13 秒 → **使用布隆过滤器索引后 0.036 秒（快 31 倍）** |

## 测试环境

| 项目 | 值 |
|------|-------|
| 集群 | Amazon EKS，Kubernetes 1.36，ap-northeast-2 |
| 节点 | **m5.xlarge**（4 vCPU，16 GiB），由 Karpenter 配置的一台专用节点（基准测试 Pod 独占该节点运行） |
| Pod 资源 | requests：2.5 vCPU / 9 Gi，limits：3.5 vCPU / 12 Gi |
| 存储 | EBS **gp3 100 GiB，默认设置**（基准为 3,000 IOPS / 125 MiB/s），EBS CSI 驱动 |
| ClickHouse | 官方镜像 `clickhouse/clickhouse-server:24.8`（24.8.14.39），默认配置 |
| 每小时成本 | 按需使用 m5.xlarge：$0.236/小时 + gp3 100 GiB：$0.0912/GB-月（首尔区域，通过 Pricing API 查询，2026-09） |

> **版本说明。** 实测时使用的 LTS 版本是 24.8，但 ClickHouse 的[安全策略](https://github.com/ClickHouse/ClickHouse/blob/master/SECURITY.md)已不再将任何 24.x 版本列为受支持版本（截至 2026 年 10 月 12 日，受支持的版本线为 26.9、26.8 LTS、26.7 和 26.3 LTS）。新部署请使用当前的 LTS 标签。下文测量的机制（主键剪枝、LZ4/ZSTD 编解码器、布隆过滤器跳过索引）在当前版本中仍然存在，但在根据这些数据进行容量规划之前，请先在计划部署的版本上重新测试。

这个环境刻意不追求高规格。本基准关注的不是“ClickHouse 在专用 i 系列 NVMe 主机上有多快”，而是“在集群现有的通用节点和默认 gp3 卷上，能达到什么表现”。

### 部署清单

这个**重新运行**示例使用受支持的 LTS 版本 26.3.79.6；历史 24.8 测量结果保持不变。示例需要常规的 EC2 EBS CSI/IAM 和 PVC 配置。请保留默认用户的网络限制，并通过 `kubectl exec` 中的 localhost 客户端执行基准测试。记录镜像摘要、EBS 配置以及实际 CPU/内存使用量。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: bench-database
---
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: bench-clickhouse-gp3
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
  name: clickhouse-data
  namespace: bench-database
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: bench-clickhouse-gp3
  resources:
    requests:
      storage: 100Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: clickhouse
  namespace: bench-database
  annotations:
    karpenter.sh/do-not-disrupt: "true"
spec:
  nodeSelector:
    node.kubernetes.io/instance-type: m5.xlarge
  containers:
    - name: clickhouse
      image: clickhouse/clickhouse-server:26.3.79.6
      resources:
        requests: { cpu: "2500m", memory: 9Gi }
        limits: { cpu: "3500m", memory: 12Gi }
      readinessProbe:
        exec:
          command: ["clickhouse-client", "--host", "127.0.0.1", "--query", "SELECT 1"]
        initialDelaySeconds: 5
        periodSeconds: 5
      volumeMounts:
        - name: data
          mountPath: /var/lib/clickhouse
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: clickhouse-data
```

> 对于生产环境的生命周期/恢复自动化，可以选择使用由 [Altinity clickhouse-operator](https://github.com/Altinity/clickhouse-operator) 管理的 `ClickHouseInstallation`，而不是裸 Pod。这里使用裸 Pod 是为了简化测量对象。

## 数据集：1 亿条贴近实际的 Kubernetes 日志

均匀随机数据（generateRandom）会扭曲压缩比，因此这里按照真实日志的样子生成数据：**重复的模板加上可变字段**。数据包含 10 个命名空间，每个命名空间有一个 Pod 名称（Pod 后缀根据选择命名空间时使用的同一分桶计算哈希，因此只有 10 个不同的 Pod 值；这项简化会影响压缩数据，参见测量 2），ERROR 比例为 0.8%，时间戳跨度为 7 天。

```sql
CREATE TABLE logs
(
  timestamp   DateTime64(3),
  namespace   LowCardinality(String),
  pod         String,
  container   LowCardinality(String),
  level       LowCardinality(String),
  message     String,
  trace_id    String,
  duration_ms Float32
)
ENGINE = MergeTree
PARTITION BY toDate(timestamp)
ORDER BY (namespace, timestamp);
```

```sql
INSERT INTO logs (timestamp, namespace, pod, container, level, trace_id, duration_ms, message)
WITH
  ['payment','order','user','search','catalog','cart','shipping','auth','gateway','recommend'] AS nss,
  ['GET /api/v1/orders','POST /api/v1/payments','GET /api/v1/users','GET /api/v1/search',
   'POST /api/v1/cart/items','GET /api/v1/products','POST /api/v1/shipments','POST /oauth/token',
   'GET /healthz','GET /api/v1/recommendations'] AS eps
SELECT
  toDateTime64('2026-08-25 00:00:00', 3) + toIntervalMillisecond(number * 6) AS timestamp,
  nss[(cityHash64(number) % 10) + 1] AS namespace,
  concat(namespace, '-7c7dd4f9c-', substring(lower(hex(sipHash64(cityHash64(number) % 10))), 1, 5)) AS pod,
  if(cityHash64(number + 2) % 10 < 8, 'app', 'istio-proxy') AS container,
  multiIf(cityHash64(number + 3) % 1000 < 8, 'ERROR',
          cityHash64(number + 3) % 1000 < 50, 'WARN',
          cityHash64(number + 3) % 1000 < 300, 'DEBUG', 'INFO') AS level,
  lower(hex(sipHash128(number))) AS trace_id,
  round(if(level = 'ERROR', 2000 + (cityHash64(number + 4) % 30000) / 10,
           (cityHash64(number + 4) % 20000) / 100), 1) AS duration_ms,
  multiIf(
    level = 'ERROR', concat('upstream request timeout after ', toString(round(duration_ms)),
                            'ms endpoint=', eps[(cityHash64(number + 5) % 10) + 1],
                            ' status=503 trace_id=', trace_id),
    concat(eps[(cityHash64(number + 5) % 10) + 1], ' completed status=200 in ',
           toString(duration_ms), 'ms trace_id=', trace_id)
  ) AS message
FROM numbers_mt(100000000)
SETTINGS max_threads = 3, max_insert_threads = 2, max_memory_usage = 9000000000;
```

## 测量 1：写入：106.7 秒写入 1 亿行

```text
Elapsed: 106.747 sec  →  ~936,800 rows/s, 7 daily partitions, 36 active parts
```

**请根据实际测量内容来理解这个数据。** 数据在服务器内部生成并直接插入（INSERT…SELECT），因此不包含网络传输和文本解析开销；它测量的是**服务器内路径**。测量结果还包含数据生成所需的 CPU 工作，因此并非外部写入的理论上限。客户端、格式、网络、批处理和并发度都可能让外部吞吐量升高或降低。这个核心结论仍然成立：在 3.5 vCPU 限额内，ClickHouse 每秒排序、压缩并写入约 94 万行数据，使用的是 125 MiB/s 的默认 gp3 卷。最终压缩大小除以经过时间约为 75 MiB/s，这不是实测的 EBS 物理写入速率。请分别检查页缓存/回写、合并和持久化刷新条件。

## 测量 2：压缩：哪些列在消耗存储成本

总体而言：15.37 GiB → 7.82 GiB（**1.97 倍**，默认 LZ4）。各列的具体情况更值得关注：

| 列 | 压缩后 | 未压缩 | 比率 |
|--------|-----------|--------------|-------|
| message | 3.97 GiB | 8.75 GiB | 2.2 倍 |
| **trace_id** | **3.08 GiB** | 3.07 GiB | **1.0 倍（不可压缩）** |
| timestamp | 404.07 MiB | 762.94 MiB | 1.89 倍 |
| duration_ms | 289.17 MiB | 381.47 MiB | 1.32 倍 |
| level | 45.88 MiB | 95.72 MiB | 2.09 倍 |
| container | 39.27 MiB | 95.72 MiB | 2.44 倍 |
| pod | 9.32 MiB | 2.15 GiB | **236 倍** |
| namespace | 488.63 KiB | 95.72 MiB | **201 倍** |

大小和比率与 `system.parts_columns` 报告的完全一致（对压缩/未压缩字节总和使用 `formatReadableSize` 得出）；比率根据原始字节数计算，而非根据四舍五入后的大小计算。

有两点尤为突出：

1. **LowCardinality 加上 ORDER BY 局部性，效果非常显著**：namespace 是第一个 ORDER BY 键，因此相同值会形成很长的连续段：95.7 MiB 压缩至 489 KiB。pod 出于相同原因压缩了 236 倍，但需要注意：这个生成器为每个命名空间恰好生成一个 Pod 名称（总共 10 个不同值），所以 pod 的表现就像 namespace 的第二个副本。真实集群中，每个命名空间有几十个 Pod，且每次重启都会出现新名称，因此 pod 的压缩效果会明显差一些。
2. **高熵 ID 会占用约 40% 的存储空间**：在本次测试中，32 个字符的十六进制 trace_id 几乎无法用 LZ4 压缩（1.0 倍），占 7.82 GiB 总量中的 3.08 GiB（39.4%）。设计日志数据模式时，“是否将 ID 存储为字符串”是影响存储成本最大的单一因素。十六进制编码每字节只表示 4 位信息，因此其他编解码器仍有压缩空间。UUID/FixedString(16) 的二进制表示可以减少原始数据宽度，但仍应测量最终存储大小、编解码器/索引影响以及查询兼容性。

### LZ4 与 ZSTD(3)：存储空间减少 47%，全表扫描慢 1.9 倍

相同数据被重新插入到使用 `CODEC(ZSTD(3))` 的表中：

| | LZ4（默认） | ZSTD(3) |
|---|--------------|---------|
| 压缩后大小 | 7.82 GiB（1.97 倍） | **4.16 GiB（3.7 倍）** |
| 重新压缩并插入（1 亿行） | - | 120.0 秒 |
| `LIKE '%timeout%'` 全表扫描（热缓存） | **2.63 秒** | 4.9 秒 |

存储空间减少了 47%，但受 CPU 限制的全表扫描慢了 1.9 倍。**热数据使用 LZ4，随后由 TTL 驱动重新压缩为 ZSTD**，是一种值得评估的方案。最佳编解码器取决于实际数据、CPU 和 I/O 限制。

## 测量 3：查询：哪些快、哪些慢，以及原因

每条查询都在清除 mark/未压缩缓存后运行：① 使用 `min_bytes_to_use_direct_io=1` 绕过页缓存运行一次（请求 Direct I/O）；② 进行三次热缓存运行（报告其中的最小值）。

| # | 查询模式 | 直接从磁盘读取 | 热缓存 | 读取行数（`read_rows`） |
|---|--------------|----------------|------|-----------|
| Q1 | `WHERE namespace='payment' AND timestamp BETWEEN …`（1 小时计数） | 13 毫秒 | **4 毫秒** | 16,385（0.016%），结果为 59,916 |
| Q2 | 按 Pod 统计 ERROR 数量，2 天 GROUP BY（这里的 `LIMIT 10` 没什么实际作用：数据集中只有 10 个 Pod） | 0.57 秒 | **0.36 秒** | 2800 万 |
| Q3 | `message LIKE '%timeout%'` 全范围全表扫描 | **31.5 秒** | 2.63 秒 | 1 亿 |
| Q4 | 按命名空间计算 duration 的 p50/p99，整个范围 | 1.34 秒 | **1.03 秒** | 1 亿（无筛选条件） |
| Q5 | `trace_id = '…'` 点查（无索引） | 24.3 秒 | 1.13 秒 | 1 亿 |

解读方式如下：

- **Q1 为什么只需 4 毫秒**：PARTITION BY (day) 和 ORDER BY (namespace, timestamp) 两者相互配合，因此 `payment` 命名空间的 1 小时窗口是一个连续键范围。查询统计了 59,916 行，而 `system.query_log` 显示只读取了 16,385 行：从 ClickHouse 24.6 起，完全落在主键范围内的 granule 可以直接通过索引计数，只有范围边缘处不完整的 granule（约两个各含 8,192 行的 granule）才会被解压。请使用 `EXPLAIN indexes = 1` 和实际 read_rows 验证是否适用这项优化；它并不适用于每一个计数查询。
- **Q3 的 31.5 秒（直接读取）与 2.63 秒（热缓存）**：从磁盘读取约 4 GiB 的压缩 message 列，相当于 4 GiB ÷ 31.5 秒 ≈ **130 MiB/s，处于一个很窄的区间内；gp3 卷上限（125 MiB/s）与这台 m5.xlarge 自身的 EBS 基准带宽（1,150 Mbps ≈ 137 MiB/s）都在这个区间**；这两个上限过于接近，无法据此判断本次测试首先受哪一项限制。同一查询从页缓存提供数据时则受 CPU 限制（约 3800 万行/秒）。这证明了全表扫描性能可能取决于**卷吞吐量设置**，而非数据库本身的属性。（参见 [EBS gp2 与 gp3 基准测试](../storage/01-ebs-gp2-gp3-benchmark.md)。）Q5 的无索引测试也体现了相同情况：3.08 GiB 的 trace_id 在 24.3 秒内读取完，相当于约 130 MiB/s。
- **Q4 为什么能在约 1 秒内全表扫描 1 亿行**：这是列式存储最典型的优势：按列大小计算，它只读取 duration_ms（289 MiB）和 namespace（0.5 MiB），而非 7.8 GiB 数据；热缓存测试在对 1 亿个 Float32 值计算分位数时受 CPU 限制。
- **Q2/Q4 的短耗时并不能隔离出物理磁盘吞吐量。** 最终大小除以时间后高于 125 MiB/s，本身并不能证明命中了页缓存。清除 mark/未压缩缓存也不会清除 OS 页缓存。原始测试在追查缓存/读取方式/短窗口影响之前就已结束；重新测试时，请同时保留 query_log 的 ProfileEvents 以及节点/EBS I/O 指标。

## 测量 4：布隆过滤器跳过索引：1.13 秒 → 0.036 秒

trace_id 点查不在 ORDER BY 键范围内，因此默认情况下会执行全表扫描（1.13 秒）。添加跳过索引：

```sql
ALTER TABLE logs ADD INDEX trace_bf trace_id TYPE bloom_filter(0.01) GRANULARITY 4;
ALTER TABLE logs MATERIALIZE INDEX trace_bf;  -- asynchronous; wait for system.mutations.is_done
```

| | 无索引 | bloom_filter(0.01) |
|---|---------|-------------------|
| 热缓存查询时间 | 1.13 秒 | **0.036 秒（快 31 倍）** |
| 读取行数 | 1 亿 | **108 万（跳过 98.9%）** |
| 读取数据量 | 3.82 GiB | 42.6 MiB |
| 索引大小 | - | 119.7 MiB（占表的 1.5%） |

“跳转到某个 Trace ID”是可观测性日志存储中最常见的查询。额外使用 1.5% 的存储空间，并花费 20 秒构建索引，就能将查询速度提升 31 倍。如果你在 ClickHouse 日志后端上运行 Grafana，请根据实际筛选选择性、误报率、写入/合并成本和查询计划评估这个索引。

## 从成本角度来看

2026-09-11 的 Pricing API 查询确认，首尔区域 Linux m5.xlarge 的按需价格为 `$0.236/h`，gp3 价格为 `$0.0912/GB-month`。EBS 按**预配置容量**计费。无论数据集占用 7.82 GiB 还是 4.16 GiB，这个示例中的 100 GiB 卷每月都要花费 **$9.12**；根据已用空间计算的 `$0.71/$0.38` 并非实际卷账单。

按每天 1 亿行、持续 30 天计算，这种合成数据在 LZ4 下的压缩比意味着仅数据本身就约占 235 GiB，无法装入示例中的 100 GiB 卷。进行容量规划时，还需为合并工作区、索引、副本、备份和余量预留空间。仅预配置 235 GiB 卷每月就约需 `$21.43`，还不包括节点、EKS、网络和运维成本。仅比较 EBS 存储和 CloudWatch Logs 写入费用，并不能证明总成本更低。

## 如何复现

以下是用于比较不同模式的新一轮测试示例。这里没有保留历史 Q1/Q2 的精确时间窗口和 Q5 的 ID，因此不能声称这些示例能复现原始行数/耗时。请将精确 SQL、版本、时区、读取设置和原始结果一并保存。

```sql
-- Q1: explicit example window for a new run, not recovered historical SQL.
SELECT count() FROM logs
WHERE namespace = 'payment'
  AND timestamp >= toDateTime64('2026-08-26 00:00:00', 3)
  AND timestamp < toDateTime64('2026-08-26 01:00:00', 3);

-- Q2: a two-day example window.
SELECT namespace, pod, count() AS errors FROM logs
WHERE level = 'ERROR'
  AND timestamp >= toDateTime64('2026-08-26 00:00:00', 3)
  AND timestamp < toDateTime64('2026-08-28 00:00:00', 3)
GROUP BY namespace, pod ORDER BY errors DESC LIMIT 10;

-- Q3: full-range message scan.
SELECT count() FROM logs WHERE message LIKE '%timeout%';

-- Q4: approximate quantiles; all candidate rows are still processed.
SELECT namespace, quantiles(0.5, 0.99)(duration_ms) AS p50_p99
FROM logs GROUP BY namespace;

-- Q5: a trace ID that the generator creates for number=42.
SELECT * FROM logs
WHERE trace_id = lower(hex(sipHash128(toUInt64(42))));
```

```bash
kubectl apply -f clickhouse.yaml
kubectl wait -n bench-database pod/clickhouse --for=condition=Ready --timeout=300s
kubectl exec -n bench-database clickhouse -- \
  clickhouse-client --host 127.0.0.1 --query 'SELECT version(), timezone()'
# Save the CREATE TABLE block as schema.sql and INSERT block as insert.sql.
kubectl exec -i -n bench-database clickhouse -- \
  clickhouse-client --host 127.0.0.1 --multiquery < schema.sql
kubectl exec -i -n bench-database clickhouse -- \
  clickhouse-client --host 127.0.0.1 --time --multiquery < insert.sql
# Run the selected query with a unique ID; store its exact SQL with the results.
kubectl exec -i -n bench-database clickhouse -- \
  clickhouse-client --host 127.0.0.1 --query_id benchmark-q3-run1 \
  --time --multiquery < q3.sql
```

对于请求 Direct I/O 的变体，请在该 SELECT 语句后追加 `SETTINGS min_bytes_to_use_direct_io=1`。使用默认读取设置重复测试，并保留每个样本和中位数，而不只是最小值。执行 `SYSTEM FLUSH LOGS` 后，导出匹配的 query_log 行；比较之前，请等待 `system.mutations` 中的索引物化完成。还要记录查询/文件系统/OS 缓存和后台合并条件。

删除专用的 `bench-database` 命名空间和 `bench-clickhouse-gp3` StorageClass 之前，请先将测试结果导出到集群之外。示例中的 Delete 回收策略会在删除 PVC 时删除基准测试数据。

## 注意事项

- **单节点、单次运行环境。** 在复制/分片环境或其他实例类型上，绝对数值会有所不同。可迁移的结论是相对表现模式：剪枝、列式存储、缓存影响和索引影响。
- 写入数据测量的是服务器内生成/插入，而不是外部采集吞吐量（参见测量 1）。
- 合成数据的压缩比对字段组成很敏感。将高熵 trace_id 包含在 message 中，使压缩结果更保守；但 pod 列的结果（只有 10 个不同名称，参见测量 2）较为乐观。实际日志的压缩效果可能更好，也可能更差，具体取决于数据模式。
- 首次热缓存运行较慢，因为缓存尚未填满（Q3：首次运行 8.7 秒，之后为 2.6 秒）。表中的热缓存数据是三次运行中的最小值。

## 延伸阅读

- [将 ClickHouse 用作日志后端](../observability/logging/04-clickhouse.md)：与采集流水线（Fluent Bit/Vector）集成
- [EBS gp2 与 gp3 实测基准](../storage/01-ebs-gp2-gp3-benchmark.md)：与解读 Q3 相关的卷/实例吞吐量限制
- [Kubernetes 上的数据库概述](./README.md)：Operator 生态以及托管与自托管决策框架

## 审阅来源

- [ClickHouse 支持策略](https://github.com/ClickHouse/ClickHouse/blob/master/SECURITY.md)
- [官方 Docker 镜像行为](https://github.com/ClickHouse/ClickHouse/blob/master/docker/server/README.md)
- [分位数采样](https://clickhouse.com/docs/sql-reference/aggregate-functions/reference/quantile)
- [数据跳过索引](https://clickhouse.com/docs/optimize/skipping-indexes)
- [部分计数优化](https://github.com/ClickHouse/ClickHouse/pull/60463)
- [EBS 定价](https://aws.amazon.com/ebs/pricing/)
- [ClickHouse 26.3 LTS 版本发布 v26.3.79.6-lts](https://github.com/ClickHouse/ClickHouse/releases/tag/v26.3.79.6-lts)（访问于 2026-12-19）
