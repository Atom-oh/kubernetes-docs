# EKS 上的 ClickHouse 实测基准测试

> **记录的测试环境**：ClickHouse 24.8（实测版本；24.x 系列现已停止维护，参见「测试环境」下的版本说明）、Kubernetes 1.36（Amazon EKS）
> **最后更新**：2026 年 12 月 19 日

每份基准测试报告都说“ClickHouse 很快”，但要找到在**普通 EKS 节点和默认 gp3 卷上实测的数据**，却出乎意料地困难。本文在刻意保持朴素的环境中（4 vCPU 节点和默认配置的 100 GiB gp3 卷）载入 1 亿行 Kubernetes 日志，并测量实际表现。这里报告的是历史测试结果。本文未包含完整的原始 query_log、所有精确查询或缓存状态，因此无法保证得到完全相同的数据。对于下面的新运行示例，请保留精确的 SQL、设置、版本和原始结果。

![架构图展示从 numbers_mt 生成器到 MergeTree 表的写入路径，以及查询路径：经过主索引裁剪、布隆过滤器跳过索引和列读取，数据由页缓存或直接从 gp3 卷提供。](../.gitbook/assets/en-database-01-clickhouse-on-eks-0.png)

[🔍 查看交互式架构图](https://www.atomai.click/kubernetes-docs/archmaps/en-database-01-clickhouse-on-eks-0.html)

## TL;DR：实测结果

| 测量项 | 结果 |
|-------------|--------|
| 写入（服务器内生成 + 插入） | 1 亿行 / 106.7 秒 = **约 94 万行/秒** |
| 存储大小（默认 LZ4） | 15.37 GiB → **7.82 GiB（1.97 倍）** |
| 存储大小（ZSTD(3)） | 15.37 GiB → **4.16 GiB（3.7 倍）**，比 LZ4 小 47% |
| 按 ORDER BY 键范围计数（1 小时窗口） | **4 毫秒**（计数 59,916 行，仅读取 1 亿行中的 16,385 行） |
| 按 Pod 分组统计 ERROR 数量（2 天窗口） | **0.36 秒**（扫描 2,800 万行） |
| `LIKE '%timeout%'` 全表扫描 | 热缓存 **2.63 秒** / 请求 Direct I/O **31.5 秒**（12 倍） |
| trace_id 点查 | 全表扫描 1.13 秒 → **使用布隆过滤器索引后 0.036 秒（快 31 倍）** |

## 测试环境

| 项目 | 值 |
|------|-------|
| 集群 | Amazon EKS、Kubernetes 1.36、ap-northeast-2 |
| 节点 | **m5.xlarge**（4 vCPU、16 GiB），由 Karpenter 配置的一个专用节点（基准测试 Pod 独占该节点） |
| Pod 资源 | requests：2.5 vCPU / 9 Gi；limits：3.5 vCPU / 12 Gi |
| 存储 | EBS **gp3 100 GiB，默认设置**（基准值为 3,000 IOPS / 125 MiB/s），EBS CSI 驱动 |
| ClickHouse | 官方镜像 `clickhouse/clickhouse-server:24.8`（24.8.14.39），默认配置 |
| 每小时成本 | m5.xlarge 按需实例 $0.236/小时 + gp3 100 GiB，每 GB-月 $0.0912（首尔区域，通过 Pricing API 查询，2026-09） |

> **版本说明。** 本次测量使用的 LTS 版本是 24.8，但 ClickHouse 的[安全策略](https://github.com/ClickHouse/ClickHouse/blob/master/SECURITY.md)已不再将任何 24.x 版本列为受支持版本（截至 2026 年 10 月 12 日，受支持的版本线为 26.9、26.8 LTS、26.7 和 26.3 LTS）。新部署请使用当前的 LTS 标签。下文测量的机制（主键裁剪、LZ4/ZSTD 编解码器、布隆过滤器跳过索引）在当前版本中均可用，但在据此进行容量规划前，请使用你要部署的版本重新运行测试。

这个环境特意选择得毫不起眼。本基准测试要回答的不是“ClickHouse 在专用 i 系列 NVMe 主机上有多快”，而是“在集群现有的通用节点和默认 gp3 卷上，能达到什么水平”。

### Deployment 清单

此**重新运行**示例使用受支持的 LTS 版本 26.3.79.6；历史 24.8 测量结果保持不变。它需要常规的 EC2 EBS CSI/IAM 和 PVC 配置。请保留默认用户的网络限制，并通过 `kubectl exec` 内部的 localhost 客户端运行基准测试。记录镜像摘要、EBS 配置以及实际 CPU/内存用量。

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

> 对于生产环境的生命周期/恢复自动化，一种选择是使用 [Altinity clickhouse-operator](https://github.com/Altinity/clickhouse-operator) 管理的 `ClickHouseInstallation`，而不是裸 Pod。这里使用裸 Pod 是为了让测量对象保持简单。

## 数据集：1 亿行接近真实情况的 Kubernetes 日志

均匀随机数据（generateRandom）会扭曲压缩比，因此这些数据行按照真实日志的样子生成：**重复的模板加上可变字段**，包含 10 个命名空间、每个命名空间一个 Pod 名称（Pod 后缀是根据选择命名空间时使用的同一个 bucket 进行哈希得到的，因此只有 10 个不同的 Pod 值；这一简化会影响压缩数据，参见测量 2）、0.8% 的 ERROR 比例，以及跨度为 7 天的时间戳。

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

**请按实际含义理解这个数据。** 数据行是在服务器内部生成并直接插入（INSERT…SELECT）的，因此不涉及网络传输和文本解析开销；它测量的是**服务器内路径**。该数据还包含数据生成所需的 CPU 工作，因此不能视为外部写入的理论上限。客户端、格式、网络、批量大小和并发度都会使外部吞吐量朝任一方向变化。最重要的结果仍然可靠：在 3.5 vCPU 限额内，ClickHouse 在默认 125 MiB/s 的 gp3 卷上以每秒约 94 万行的速度完成排序、压缩和写入。最终压缩大小除以耗时约为 75 MiB/s，并非实测的 EBS 物理写入速率。请另外检查页缓存/回写、合并和持久化刷盘条件。

## 测量 2：压缩：哪些列最耗存储

总体而言：15.37 GiB → 7.82 GiB（**1.97 倍**，默认 LZ4）。各列的具体情况更有参考价值：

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

这些大小和比率与 `system.parts_columns` 报告的值完全一致（对压缩/未压缩字节总和使用 `formatReadableSize` 得出）；比率根据原始字节数计算，而不是根据四舍五入后的大小计算。

有两点尤为突出：

1. **LowCardinality 加上 ORDER BY 局部性，效果非常显著**：namespace 是第一个 ORDER BY 键，因此相同值会长时间连续出现，95.7 MiB 压缩至 489 KiB。pod 也因此压缩了 236 倍，但有一点需要注意：这个生成器每个命名空间只生成一个 Pod 名称（共 10 个不同的值），所以 pod 的表现就像 namespace 的另一个副本。真实集群中，每个命名空间会有数十个 Pod，并且每次重启都会生成新名称，因此 pod 的压缩效果会明显差一些。
2. **高熵 ID 会占用约 40% 的存储空间**：本次运行中，32 个字符的十六进制 trace_id 几乎无法通过 LZ4 压缩（1.0 倍），占 7.82 GiB 总量中的 3.08 GiB（39.4%）。设计日志 Schema 时，“是否将 ID 以字符串形式存储”是影响存储成本的最大因素。十六进制编码每字节只承载四比特信息，因此其他编解码器仍有压缩空间。UUID/FixedString(16) 的二进制表示可缩短原始宽度，但仍应测量最终存储大小、编解码器/索引的影响以及查询兼容性。

### LZ4 与 ZSTD(3)：节省 47% 存储空间，扫描速度慢 1.9 倍

将相同数据重新插入 `CODEC(ZSTD(3))` 表中：

| | LZ4（默认） | ZSTD(3) |
|---|--------------|---------|
| 压缩后大小 | 7.82 GiB（1.97 倍） | **4.16 GiB（3.7 倍）** |
| 重新压缩时的插入（1 亿行） | - | 120.0 秒 |
| `LIKE '%timeout%'` 全表扫描（热缓存） | **2.63 秒** | 4.9 秒 |

存储空间减少 47%，但受 CPU 限制的全表扫描变慢了 1.9 倍。**热数据使用 LZ4，再通过 TTL 驱动重新压缩为 ZSTD**，是值得评估的一种方案。最佳编解码器取决于实际数据、CPU 和 I/O 限制。

## 测量 3：查询：哪些快、哪些慢，以及原因

每条查询都在清除 mark/未压缩缓存后运行：① 使用 `min_bytes_to_use_direct_io=1` 运行一次，以绕过页缓存（请求 Direct I/O）；② 热缓存下运行三次（报告最小值）。

| # | 查询模式 | 直接从磁盘读取 | 热缓存 | 读取行数（`read_rows`） |
|---|--------------|----------------|------|-----------|
| Q1 | `WHERE namespace='payment' AND timestamp BETWEEN …`（1 小时计数） | 13 毫秒 | **4 毫秒** | 16,385（0.016%），结果为 59,916 |
| Q2 | 按 Pod 统计 ERROR 数量，2 天 GROUP BY（这里的 `LIMIT 10` 没有实际影响：数据集中只有 10 个 Pod） | 0.57 秒 | **0.36 秒** | 2,800 万 |
| Q3 | `message LIKE '%timeout%'` 全范围全表扫描 | **31.5 秒** | 2.63 秒 | 1 亿 |
| Q4 | 按命名空间统计 duration 的 p50/p99，整个范围 | 1.34 秒 | **1.03 秒** | 1 亿（无筛选条件） |
| Q5 | `trace_id = '…'` 点查（无索引） | 24.3 秒 | 1.13 秒 | 1 亿 |

如何解读这些数据：

- **Q1 为何只需 4 毫秒**：PARTITION BY (day) 和 ORDER BY (namespace, timestamp) 相互匹配，因此一小时的 `payment` 时间窗口是单个连续键范围。查询计数得到 59,916 行，但 `system.query_log` 显示只读取了 16,385 行：从 24.6 版本起，ClickHouse 会直接根据索引统计完全位于主键范围内的 granule，只对范围边界处不完整的 granule 解压（约两个、每个包含 8,192 行的 granule）。请使用 `EXPLAIN indexes = 1` 和实际的 read_rows 验证此优化是否生效；并非所有计数查询都一定能使用此优化。
- **Q3 的 31.5 秒（直接读取）与 2.63 秒（热缓存）**：从磁盘读取约 4 GiB 压缩后的 message 列，相当于 4 GiB ÷ 31.5 秒 ≈ **130 MiB/s；速度受限于一个很窄的区间，而 gp3 卷的吞吐量上限（125 MiB/s）和该 m5.xlarge 自身的 EBS 基准吞吐量（1,150 Mbps ≈ 137 MiB/s）都在这个区间内**；两项限制太接近，无法据此判断本次运行中哪一项先成为瓶颈。同一查询从页缓存提供数据时则受 CPU 限制（约 3,800 万行/秒）。这是全表扫描性能可能受**卷吞吐量设置**影响，而不是数据库自身属性决定的实测证据。（参见 [EBS gp2 与 gp3 基准测试](../storage/01-ebs-gp2-gp3-benchmark.md)。）Q5 的无索引运行也说明了同样的问题：3.08 GiB 的 trace_id 用时 24.3 秒，相当于约 130 MiB/s。
- **Q4 为何能在约 1 秒内全表扫描 1 亿行**：这是列式存储的典型优势。按列大小计算，它只需读取 duration_ms（289 MiB）和 namespace（0.5 MiB），而不是 7.8 GiB 的全部数据；热缓存运行受 CPU 限制，需要对 1 亿个 Float32 值计算分位数。
- **Q2/Q4 的短耗时无法单独说明物理磁盘吞吐量。** 最终大小与耗时的比值高于 125 MiB/s，并不能单独证明命中了页缓存。清除 mark/未压缩缓存也不会清除 OS 页缓存。原始运行结束时，尚未查明缓存/读取方式/短时窗口的影响；重新运行时，请将 query_log 的 ProfileEvents 与节点/EBS I/O 指标一起保留。

## 测量 4：布隆过滤器跳过索引：1.13 秒 → 0.036 秒

trace_id 点查不在 ORDER BY 键覆盖范围内，因此默认情况下会执行全表扫描（1.13 秒）。添加跳过索引：

```sql
ALTER TABLE logs ADD INDEX trace_bf trace_id TYPE bloom_filter(0.01) GRANULARITY 4;
ALTER TABLE logs MATERIALIZE INDEX trace_bf;  -- asynchronous; wait for system.mutations.is_done
```

| | 无索引 | bloom_filter(0.01) |
|---|---------|-------------------|
| 热缓存查找耗时 | 1.13 秒 | **0.036 秒（快 31 倍）** |
| 读取行数 | 1 亿 | **108 万（跳过 98.9%）** |
| 读取数据量 | 3.82 GiB | 42.6 MiB |
| 索引大小 | - | 119.7 MiB（占表的 1.5%） |

“跳转到某个 trace ID”是可观测性日志存储中最常见的查询，只需增加 1.5% 的存储空间并花费 20 秒物化索引，就能快 31 倍。如果你在 ClickHouse 日志后端上运行 Grafana，请结合实际选择性、误报、写入/合并成本和查询计划评估此索引。

## 成本分析

2026-09-11 的 Pricing API 查询确认，首尔区域 Linux m5.xlarge 按需实例价格为 `$0.236/h`，gp3 价格为 `$0.0912/GB-month`。EBS 按**配置容量**计费。无论数据集占用 7.82 GiB 还是 4.16 GiB，本例的 100 GiB 卷每月都要 **$9.12**；根据已用字节计算的 `$0.71/$0.38` 并非实际卷费用。

按每天 1 亿行、持续 30 天计算，这个合成数据集在 LZ4 下的压缩比意味着数据本身约占 235 GiB，无法装入示例中的 100 GiB 卷。进行容量规划时，还要为合并工作空间、索引、副本、备份和预留空间留出余量。仅配置 235 GiB 就约需 `$21.43/月`，还未计入节点、EKS、网络和运维成本。仅比较 EBS 存储费用和 CloudWatch Logs 摄取费用，并不能证明总成本更低。

## 如何复现

以下示例用于在新运行中比较不同模式。这里未保留历史 Q1/Q2 的精确时间窗口和 Q5 ID，因此不能声称这些示例能复现原始行数/耗时。请一并保存精确 SQL、版本、时区、读取设置和原始结果。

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

对于请求 Direct I/O 的变体，请在对应的 SELECT 语句末尾添加 `SETTINGS min_bytes_to_use_direct_io=1`。再使用默认读取设置重复运行，并保留每个样本及中位数，而不只是最小值。执行 `SYSTEM FLUSH LOGS` 后，导出匹配的 query_log 行；比较前，请在 `system.mutations` 中等待索引物化完成。同时记录查询/文件系统/OS 缓存状态和后台合并条件。

删除专用的 `bench-database` 命名空间和 `bench-clickhouse-gp3` StorageClass 前，请先将结果导出到集群外部。示例中的 Delete reclaimPolicy 会在删除 PVC 时一并删除基准测试数据。

## 注意事项

- **单节点、单次运行环境。** 在复制/分片环境中或使用其他实例类型时，绝对值会有所不同。可迁移的参考内容是相对模式：裁剪、列式存储、缓存影响和索引影响。
- 写入数据测量的是服务器内生成/插入，而不是外部采集吞吐量（参见测量 1）。
- 合成数据的压缩比会受字段组成影响。message 中包含高熵 trace_id，使结果偏保守；但 pod 列（只有 10 个不同名称，参见测量 2）的结果偏乐观。根据 Schema 不同，真实日志的压缩效果可能更好，也可能更差。
- 缓存填充期间，第一次热缓存运行较慢（Q3：第一次为 8.7 秒，之后为 2.6 秒）。表中的热缓存数据是三次运行中的最小值。

## 延伸阅读

- [将 ClickHouse 用作日志后端](../observability/logging/04-clickhouse.md)：与采集流水线（Fluent Bit/Vector）集成
- [EBS gp2 与 gp3 实测基准测试](../storage/01-ebs-gp2-gp3-benchmark.md)：解读 Q3 时涉及的卷/实例吞吐量限制
- [Kubernetes 上的数据库概览](./README.md)：Operator 控制器生态，以及托管与自托管的决策框架

## 审阅参考资料

- [ClickHouse 支持策略](https://github.com/ClickHouse/ClickHouse/blob/master/SECURITY.md)
- [官方 Docker 镜像行为](https://github.com/ClickHouse/ClickHouse/blob/master/docker/server/README.md)
- [分位数采样](https://clickhouse.com/docs/sql-reference/aggregate-functions/reference/quantile)
- [数据跳过索引](https://clickhouse.com/docs/optimize/skipping-indexes)
- [部分计数优化](https://github.com/ClickHouse/ClickHouse/pull/60463)
- [EBS 定价](https://aws.amazon.com/ebs/pricing/)
- [ClickHouse 26.3 LTS 版本 v26.3.79.6-lts](https://github.com/ClickHouse/ClickHouse/releases/tag/v26.3.79.6-lts)（访问日期：2026-12-19）
