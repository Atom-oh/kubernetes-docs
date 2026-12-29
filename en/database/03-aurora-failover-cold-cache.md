# Buffer Cache and Cluster Cache Management After Aurora PostgreSQL Failover

> **re:Invent 2026 Series · Part 22**\
> **Test environment**: Seoul Region, Aurora PostgreSQL 17.9, `db.r8g.large` writer and reader in one AZ, orders table of about 8 GB, open-loop 3,000 req/s (95% reads)\
> **Measured**: December 26, 2026\
> **Last Updated**: December 28, 2026

Writer and reader share storage but **not the buffer cache**. Writes may succeed right after failover while the new writer's cache is cold and reads go to storage. A drill must therefore measure **write downtime** and **time until latency returns** separately. Real failures and cross-AZ failover were not tested.

For Aurora MySQL, see [manual vs. automatic Aurora MySQL failover, writer endpoint reconnection and what Multi-AZ protects](https://blog.atomai.click/aurora-mysql-failover/) (in Korean).

## 1. How Cluster Cache Management (CCM) works

```mermaid
sequenceDiagram
    participant W as Writer
    participant D as Designated reader
    D->>W: summary of held pages (Bloom filter)
    W->>D: addresses of frequently used pages (by usage count)
    D->>D: reads them from storage
```

[CCM](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/AuroraPostgreSQL.cluster-cache-mgmt.html) keeps one future writer's cache warm. The documented conditions are writer promotion tier 0, **exactly one tier-0 reader**, and the same instance class and size. Check the restrictions for Aurora Global Database first.

```bash
aws rds modify-db-cluster-parameter-group --db-cluster-parameter-group-name my-cluster-params \
  --parameters ParameterName=apg_ccm_enabled,ParameterValue=1,ApplyMethod=immediate
for i in my-db-1 my-db-2; do
  aws rds modify-db-instance --db-instance-identifier $i --promotion-tier 0 --apply-immediately
done
```

## 2. Results (median of 6 runs each)

| | CCM off | CCM on |
|---|---|---|
| Write downtime | 0.5 s | 0.7 s |
| p50 recovery (baseline about 0.4 ms) | 118 s (110–127) | 3.0 s (2.5–3.5) |
| Table hit ratio recovery | 210 s | immediately |
| Failed requests after the command | 11,018 | 2,863 |

- With CCM off, the first 10 s had an 8% table hit ratio and 1,017 ms p50 (requests waiting over 1 s were counted as failures and excluded). The database-wide hit ratio was 73%, so monitor **per table** (`pg_statio_user_tables`).
- With 8 pages per query, all hit with probability h⁸, so p50 needs h ≈ 91.7%, matching the measured 91–94% at recovery.
- Conditions favored CCM (data fits in cache and pages were prepared as frequently used).

## 3. Enabled but not warming

When the reader's `shared_buffers` was 0.1–0.15% smaller than the writer's, it failed to warm in 6 of 7 trials, and the warm percentage derived from `aurora_ccm_status()` sometimes read **100%**. Check the reader directly.

```sql
SHOW shared_buffers;  -- compare writer and reader
SELECT c.relname, count(*) AS pages,
       round(100.0 * count(*) / greatest(c.relpages, 1), 1) AS percent_of_table
FROM pg_buffercache b JOIN pg_class c ON b.relfilenode = pg_relation_filenode(c.oid)
 AND b.reldatabase = (SELECT oid FROM pg_database WHERE datname = current_database())
WHERE c.relkind IN ('r','i','m')
GROUP BY c.relname, c.relpages ORDER BY pages DESC LIMIT 10;
```

The reader is read-only, so run `CREATE EXTENSION pg_buffercache` once on the writer first. The query scans the whole cache, so run it off-peak. With CCM off `aurora_ccm_status()` raises an error; do not map that to zero in monitoring.

## 4. A reader that serves other load

| Reader before failover (3,000 req/s) | CCM off, same table (3 runs) | CCM on, another table (4 runs) |
|---|---|---|
| Orders pages held | 97% | 73% |
| p50 recovery | 3.6 s | 116 s |
| Failed requests | 1,450 | 4,276 |

A reader serving the same table was already warm without CCM. When it read another table (16 GB together, about 10 GB of cache), CCM barely shortened recovery (CCM off with another table was not measured, so CCM's share is unknown). The documentation advises not loading the designated reader.

## 5. Estimating recovery

On the writer, take the growth rate r (pages/s) of `heap_blks_hit + heap_blks_read` and the number N of frequently read pages.

- To a 99% hit ratio ≈ 4.6 × N ÷ r (3.0 for 95%). Here: 207 s calculated, 210 s measured.
- To p50 ≈ ln(1 ÷ (1 − 0.5^(1/k))) × N ÷ r (k pages per query). With k=8: 112 s calculated, 118 s measured.

Validated on one uniform-access workload only; it did not fit a partly warm reader (53 s calculated, 116 s measured).

## 6. Decision and drills

- If you already keep a dedicated standby reader, enabling CCM is well justified. Adding one costs about USD 316 per month (`db.r8g.large`, I/O-Optimized, prices as of December 26, 2026). On Aurora Standard the reader's warming reads are billed ([pricing](https://aws.amazon.com/rds/aurora/pricing/)).
- Run `aws rds failover-db-cluster` in a test environment and record write success, p50, failed requests and table hit ratio together. The cluster endpoint can lag a direct connection (by 0.1 s or more in 7 of 12 runs).
- CCM is an Aurora PostgreSQL feature; it does not apply to Aurora MySQL failover.

## Limits

One AZ, `db.r8g.large`, data that fits in cache, uniform access and 64 connections. Multiple readers, data larger than cache, real failures and other engine versions were not tested.

## References

- [Source article (Korean)](https://blog.atomai.click/aurora-failover-cold-cache/) · [Scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/aurora-cold-cache)

- [CCM recommendations](https://docs.aws.amazon.com/prescriptive-guidance/latest/ccm-and-qpm-aurora-postgresql/cluster-cache-management.html) · [pg_buffercache](https://www.postgresql.org/docs/17/pgbuffercache.html)
- [Quiz](../quizzes/database/03-aurora-failover-cold-cache-quiz.md)
