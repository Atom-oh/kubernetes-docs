# Aurora PostgreSQL 故障转移后的缓冲区缓存与集群缓存管理

> **re:Invent 2026 系列 · 第 22 篇**\
> **测试环境**：首尔区域，Aurora PostgreSQL 17.9，同一 AZ 中的 `db.r8g.large` 写入实例和读取实例，约 8 GB 的 orders 表，开环 3,000 req/s（95% 为读取）\
> **测量日期**：2026年12月26日\
> **最后更新**：2026年12月28日

写入实例和读取实例共享存储，但**不共享缓冲区缓存**。故障转移后，写入可能立即成功，但新写入实例的缓存仍是冷的，读取请求会访问存储。因此，演练必须分别测量**写入中断时间**和**延迟恢复所需时间**。本次未测试真实故障和跨 AZ 故障转移。

关于 Aurora MySQL，请参阅[手动与自动 Aurora MySQL 故障转移、写入器端点重新连接以及 Multi-AZ 的保护范围](https://blog.atomai.click/aurora-mysql-failover/)（韩语）。

## 1. 集群缓存管理（CCM）的工作原理

```mermaid
sequenceDiagram
    participant W as Writer
    participant D as Designated reader
    D->>W: summary of held pages (Bloom filter)
    W->>D: addresses of frequently used pages (by usage count)
    D->>D: reads them from storage
```

[CCM](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/AuroraPostgreSQL.cluster-cache-mgmt.html) 可让一个未来可能晋升为写入实例的实例保持缓存预热。文档列出的条件是：写入实例晋升层级为 0、**恰好有一个层级为 0 的读取实例**，且实例类别和大小相同。请先检查 Aurora Global Database 的限制。

```bash
aws rds modify-db-cluster-parameter-group --db-cluster-parameter-group-name my-cluster-params \
  --parameters ParameterName=apg_ccm_enabled,ParameterValue=1,ApplyMethod=immediate
for i in my-db-1 my-db-2; do
  aws rds modify-db-instance --db-instance-identifier $i --promotion-tier 0 --apply-immediately
done
```

## 2. 结果（每项均为 6 次运行的中位数）

| | 关闭 CCM | 启用 CCM |
|---|---|---|
| 写入中断时间 | 0.5 s | 0.7 s |
| p50 恢复时间（基线约为 0.4 ms） | 118 s（110–127） | 3.0 s（2.5–3.5） |
| 表命中率恢复时间 | 210 s | 立即 |
| 命令执行后的失败请求数 | 11,018 | 2,863 |

- 关闭 CCM 时，前 10 s 的表命中率为 8%，p50 为 1,017 ms（等待超过 1 s 的请求计为失败，并从 p50 计算中排除）。数据库整体命中率为 73%，因此应按**表**监控（`pg_statio_user_tables`）。
- 每次查询涉及 8 个页面时，全部命中的概率为 h⁸，因此 p50 需要 h ≈ 91.7%；这与恢复时测得的 91–94% 相符。
- 测试条件有利于 CCM（数据可放入缓存，且页面已作为频繁使用的页面预热）。

## 3. 已启用但未预热

当读取实例的 `shared_buffers` 比写入实例小 0.1–0.15% 时，7 次试验中有 6 次未能预热成功，而且根据 `aurora_ccm_status()` 得出的预热百分比有时会显示为 **100%**。请直接检查读取实例。

```sql
SHOW shared_buffers;  -- compare writer and reader
SELECT c.relname, count(*) AS pages,
       round(100.0 * count(*) / greatest(c.relpages, 1), 1) AS percent_of_table
FROM pg_buffercache b JOIN pg_class c ON b.relfilenode = pg_relation_filenode(c.oid)
 AND b.reldatabase = (SELECT oid FROM pg_database WHERE datname = current_database())
WHERE c.relkind IN ('r','i','m')
GROUP BY c.relname, c.relpages ORDER BY pages DESC LIMIT 10;
```

读取实例是只读的，因此请先在写入实例上运行一次 `CREATE EXTENSION pg_buffercache`。此查询会扫描整个缓存，请在非高峰时段运行。关闭 CCM 时，`aurora_ccm_status()` 会报错；不要在监控中将其映射为 0。

## 4. 承担其他负载的读取实例

| 故障转移前读取实例（3,000 req/s） | 关闭 CCM，同一张表（3 次运行） | 启用 CCM，另一张表（4 次运行） |
|---|---|---|
| 缓存中保留的 Orders 页面 | 97% | 73% |
| p50 恢复时间 | 3.6 s | 116 s |
| 失败请求数 | 1,450 | 4,276 |

读取实例如果服务的是同一张表，即使不启用 CCM，缓存也已预热。如果它读取的是另一张表（合计 16 GB，而缓存约为 10 GB），CCM 几乎没有缩短恢复时间（未测量读取另一张表时关闭 CCM 的情况，因此无法确定 CCM 的贡献）。文档建议不要让指定的读取实例承担负载。

## 5. 估算恢复时间

在写入实例上，测量 `heap_blks_hit + heap_blks_read` 的增长速率 r（页面/秒），以及频繁读取的页面数 N。

- 恢复到 99% 命中率所需时间 ≈ 4.6 × N ÷ r（恢复到 95% 时为 3.0）。本次计算结果为 207 s，实测为 210 s。
- 恢复到 p50 所需时间 ≈ ln(1 ÷ (1 − 0.5^(1/k))) × N ÷ r（k 为每次查询的页面数）。当 k=8 时，计算结果为 112 s，实测为 118 s。

该估算仅在一种均匀访问负载下得到验证；它不适用于部分预热的读取实例（计算结果为 53 s，实测为 116 s）。

## 6. 决策与演练

- 如果你已经保留了专用备用读取实例，启用 CCM 是很值得的。新增一个实例每月约需 316 美元（`db.r8g.large`、I/O 优化，价格截至2026年12月26日）。在 Aurora 标准版上，读取实例的预热读取会计费（[定价](https://aws.amazon.com/rds/aurora/pricing/)）。
- 在测试环境中运行 `aws rds failover-db-cluster`，并同时记录写入成功情况、p50、失败请求数和表命中率。集群端点可能会比直接连接延迟（在 12 次运行中有 7 次延迟 0.1 s 或更长）。
- CCM 是 Aurora PostgreSQL 的一项功能；不适用于 Aurora MySQL 故障转移。

## 限制

测试仅涉及一个 AZ、`db.r8g.large`、可放入缓存的数据、均匀访问模式和 64 个连接。未测试多个读取实例、超过缓存容量的数据、真实故障及其他引擎版本。

## 参考资料

- [原文（韩语）](https://blog.atomai.click/aurora-failover-cold-cache/) · [脚本与原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/aurora-cold-cache)
- [CCM 建议](https://docs.aws.amazon.com/prescriptive-guidance/latest/ccm-and-qpm-aurora-postgresql/cluster-cache-management.html) · [pg_buffercache](https://www.postgresql.org/docs/17/pgbuffercache.html)
- [测验](../quizzes/database/03-aurora-failover-cold-cache-quiz.md)
