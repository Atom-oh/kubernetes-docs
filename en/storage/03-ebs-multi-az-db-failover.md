# Failover for Self-Managed Databases on EC2 with EBS Multi-AZ Volumes

> **re:Invent 2026 Series · Part 19**\
> **Test environment**: Seoul Region (2a and 2b), `r8g.xlarge`, data volume gp3 300 GiB, 6,000 IOPS, 150 MB/s, MySQL 8.4.11, PostgreSQL 17.11\
> **Documentation basis**: December 4, 2026\
> **Last Updated**: December 28, 2026

An [EBS Multi-AZ volume](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-multi-az-volumes.html) replicates block writes synchronously to another AZ. For MySQL and PostgreSQL on EC2 this page compares **S** (single instance plus snapshots), **M** (Multi-AZ volume plus standby instance) and **R** (database synchronous replication, as a reference). RTO is the longest gap between acknowledged writes. A real AZ outage was not reproduced, and EKS StatefulSet/CSI setups are out of scope.

## 1. How it works

```mermaid
flowchart LR
    P[Primary EC2<br/>AZ a] --> V[(Multi-AZ volume<br/>active a / standby b)]
    W[Watchdog on standby] -->|FailoverVolumes| V
    V --> S[Standby EC2 AZ b:<br/>mount, crash recovery, DNS]
```

- **EBS does not fail over by itself.** You build who calls `FailoverVolumes` and when.
- The standby instance can pre-attach the same volume ID but reads fail with `Remote I/O error`. After failover the database starts with **crash recovery**.
- For R, MySQL `rpl_semi_sync_source_timeout` was set effectively infinite (4294967295 ms) to prevent silent async; the default 10 s cannot guarantee zero loss.

## 2. Unplanned failure (3 runs each, primary stopped without OS shutdown)

| Setup | MySQL RTO median (range) | PostgreSQL |
|---|---|---|
| R: promote replica | 9.3 s (9.3–9.3) | 10.4 s (9.3–10.4) |
| M: watchdog | 124.3 s (117.9–154.6) | 78.1 s (77.3–78.9) |
| M: EventBridge and Lambda (1 run) | 117.1 s | 74.4 s |
| S: restart same instance | 142.2 s (129.0–188.8) | 89.7 s (87.0–95.0) |

S was restarted immediately by the script, so its RTO includes zero detection time. No setup lost an acknowledged write (one in-flight request per run had unknown outcome; check the ledger). M's RTO is **a fixed 10-odd seconds plus crash recovery proportional to remaining redo/WAL**.

| M phase (s) | PostgreSQL | MySQL |
|---|---|---|
| Detect / volume failover and standby device readable | 2.7 / 2.4 | 2.8 / 2.5 |
| File system journal | 0.2 | 15.6 |
| Redo/WAL replay | 25.5 | 95.7 |
| End-of-recovery checkpoint | 40.3 | — |
| DNS and reconnect | 6.9 | 7.7 |

- Remaining redo was 432–540 MB (MySQL) and 2.0–2.2 GB WAL (PostgreSQL). Raising `max_wal_size`, `checkpoint_timeout` or `innodb_redo_log_capacity` also raises the worst case for M and S. The final checkpoint was bound by volume IOPS.
- S had one `StartInstances` rejected with `InsufficientInstanceCapacity`.
- Restoring S from a snapshot after losing an AZ gave data as of the **`CreateSnapshot` call**; creation took 16–32 minutes, which was lost. Writes resumed 194–275 s after the AZ loss (PostgreSQL). Lazy loading slows the restored volume ([initialization rate](https://docs.aws.amazon.com/ebs/latest/userguide/initalize-volume.html) can be set).

## 3. Steady-state cost

| fio (database stopped) | Single-AZ | Multi-AZ |
|---|---|---|
| 4 KiB write + fsync, QD1 (per s) | 559 | 325 (−42%) |
| 16 KiB write, QD16 IOPS | 6,100 | 6,091 |

Cross-AZ ping 1.17 ms. Relative to S (single-AZ), MySQL `oltp_write_only` TPS at 16 threads: M −25%, R −11% (at 64 threads M −11%). PostgreSQL pgbench at 16 threads: M −7%, R −38% (the 1-thread result was excluded due to an unexplained inversion). **Measure with your own workload.**

Seoul price (checked December 4, 2026): the volume above is USD 45.60 per month single-AZ and USD 91.20 Multi-AZ ([pricing](https://aws.amazon.com/ebs/pricing/)). [TRIM](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-trim.html) and Adaptive Volumes (gp3a, io2a) are not available for Multi-AZ.

## 4. Planned work

`ModifyInstanceAttribute` cannot change the type of an instance with a Multi-AZ volume attached. Write gap when moving the volume to a different standby instance:

| Operation | M (move) | S (in place) |
|---|---|---|
| Type change (2 runs) | 13–26 s | 28–47 s |
| Minor upgrade (1 run) | MySQL 30.5 s, PostgreSQL 18.8 s | 19.6 s, 4.8 s |
| Rollback (1 run) | 20.5 s, 16.5 s | 16.7 s, 7.9 s |

M's upgrade benefit is not speed but rollback to an **untouched original instance** ([MySQL downgrade](https://dev.mysql.com/doc/refman/8.4/en/downgrading.html), [PostgreSQL versioning](https://www.postgresql.org/support/versioning/); not for major upgrades). Flush dirty pages before stopping with `CHECKPOINT` (PostgreSQL) or `innodb_max_dirty_pages_pct=0` (MySQL): PostgreSQL's 67 s shutdown checkpoint became a 1.6–10.7 s stop.

## 5. Detection and fencing

- **A TCP check is not enough.** PostgreSQL keeps listening while rejecting with `57P03` during its shutdown checkpoint. Sending a StartupMessage and expecting an authentication request (`R`) cut detection from 33 s to 2.5 s.
- `StopInstances` with only `Force` still attempts a clean OS shutdown; use [`SkipOsShutdown`](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-stop-methods.html) to inject failure.
- The watchdog asks a **witness on another host** after 3 consecutive failures; in production place it in a third AZ. Disable watchdog and Lambda path during planned work.

```python
def maz_failover(ec2, instance_id, source_az, retry_s=60):
    # pin source_az to the primary's original AZ in configuration
    if source_az not in _active_azs(ec2, instance_id):
        return "already"
    end = time.monotonic() + retry_s
    while True:
        try:
            ec2.failover_volumes(InstanceId=instance_id, SourceActiveAvailabilityZone=source_az)
            return "done"
        except ClientError as e:
            code = e.response["Error"]["Code"]
            if code == "IncorrectState":
                return "already"
            if code != "FailoverNotReady":
                raise
            if time.monotonic() >= end:
                return "not_ready_timeout"
            time.sleep(1)
```

Reading `SourceActiveAvailabilityZone` from `DescribeVolumes` each time would **move an already failed-over volume back.** Passing the instance ID fails over all attached Multi-AZ volumes crash-consistently.

- Backup path: EC2 state-change event → Lambda → `FailoverVolumes` → SSM Run Command. Also connect a `StatusCheckFailed` alarm for failures visible only as status checks (not measured; slower).

```json
{"source": ["aws.ec2"], "detail-type": ["EC2 Instance State-change Notification"],
 "detail": {"instance-id": ["<instance-id>"], "state": ["stopping", "stopped", "shutting-down"]}}
```

- Use `EBS Failover Notification` (`completed`/`stalled`) for follow-up only.
- **Fencing**: in a false failover the old primary's I/O failed with NVMe errors (`sc 0x82`), so data did not diverge. **Connections are not cut**, however: a PostgreSQL probe waited 300 s. Set client query timeouts and stop the old database.
- `UPSERT` a 1 s TTL DNS record. Create new names before clients resolve them (default SOA negative cache 900 s).

The standby role needs `ec2:FailoverVolumes` on tagged volumes and instances, `ec2:DescribeVolumes` to read state, and `route53:ChangeResourceRecordSets` limited to the record name.

## 6. Restoring redundancy

After a host failure M reported `in-sync` and `ready` in 3.2–5.3 s. For R, restarting the old primary to synchronous connection took 121–468 s (MySQL) and 141–319 s (PostgreSQL, `pg_rewind`), a different basis from M. MySQL `AFTER_SYNC` can leave errant GTIDs, forcing a full clone in 2 of 4 runs. `WAIT_FOR_EXECUTED_GTID_SET()` **returns 1** on timeout, so check it before promotion. Apply lag is R's RTO floor (one promotion took 447 s); disable `rpl_semi_sync_source_enabled` before rejoining.

## 7. Choosing

| Situation | Choose |
|---|---|
| Hot standby already, or RTO under 1 minute | R |
| Single database without replication that must survive AZ loss | M (AZ outage not reproduced) |
| Frequent instance type changes | M |
| Mostly minor upgrades | S is enough |
| Write-heavy and commit-latency sensitive | S |

## Differences in an AZ outage (documentation, not reproduced)

- A witness in the primary AZ prevents failover.
- If the old AZ stays down the volume becomes `out-of-sync` and I/O may pause, typically up to 60 s.
- Changing the standby AZ with `ModifyVolume` recopies from scratch (up to 6 hours for the first 1 TiB), during which failover is `FailoverNotAllowed`; detach a standby instance first or use `ForceDetachStandby`.

## References

- [Source article (Korean)](https://blog.atomai.click/ebs-multi-az-db-failover/) · [Failover code, IAM and results](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ebs-multi-az-db-failover)
- [EBS gp2/gp3 benchmark](./01-ebs-gp2-gp3-benchmark.md) · [Quiz](../quizzes/storage/03-ebs-multi-az-db-failover-quiz.md)
