# 使用 EBS Multi-AZ 卷为 EC2 上的自管理数据库实现故障转移

> **re:Invent 2026 系列 · 第 19 篇**\
> **测试环境**：首尔区域（2a 和 2b）、`r8g.xlarge`、数据卷 gp3 300 GiB、6,000 IOPS、150 MB/s、MySQL 8.4.11、PostgreSQL 17.11\
> **文档依据**：2026 年 12 月 4 日\
> **最后更新**：2026 年 12 月 28 日

[EBS Multi-AZ 卷](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-multi-az-volumes.html)会将块写入同步复制到另一个 AZ。本页比较 EC2 上 MySQL 和 PostgreSQL 的三种方案：**S**（单实例加快照）、**M**（Multi-AZ 卷加备用实例）和 **R**（数据库同步复制，作为参考）。RTO 是已确认写入之间的最长间隔。我们没有重现真实的 AZ 故障，EKS StatefulSet/CSI 配置也不在讨论范围内。

## 1. 工作原理

```mermaid
flowchart LR
    P[Primary EC2<br/>AZ a] --> V[(Multi-AZ volume<br/>active a / standby b)]
    W[Watchdog on standby] -->|FailoverVolumes| V
    V --> S[Standby EC2 AZ b:<br/>mount, crash recovery, DNS]
```

- **EBS 不会自行故障转移**。你需要自行决定由谁调用 `FailoverVolumes`，以及何时调用。
- 备用实例可以预先挂载同一个卷 ID，但读取会失败并返回 `Remote I/O error`。故障转移后，数据库会启动并执行**崩溃恢复**。
- 对于 R，我们将 MySQL 的 `rpl_semi_sync_source_timeout` 设为实际上无限大（4294967295 ms），以防止悄然变为异步复制；默认值 10 s 无法保证零数据丢失。

## 2. 非计划故障（每种方案运行 3 次，主实例在未关闭操作系统的情况下停止）

| 配置 | MySQL RTO 中位数（范围） | PostgreSQL |
|---|---|---|
| R：提升副本 | 9.3 s（9.3–9.3） | 10.4 s（9.3–10.4） |
| M：看门狗 | 124.3 s（117.9–154.6） | 78.1 s（77.3–78.9） |
| M：EventBridge 和 Lambda（运行 1 次） | 117.1 s | 74.4 s |
| S：重启同一实例 | 142.2 s（129.0–188.8） | 89.7 s（87.0–95.0） |

脚本立即重启了 S，因此其 RTO 不包含检测时间。没有任何方案丢失已确认的写入（每次运行中有一个进行中的请求，其结果未知；请检查账本）。M 的 RTO **由固定的十几秒加上与剩余 redo/WAL 成正比的崩溃恢复时间构成**。

| M 阶段（s） | PostgreSQL | MySQL |
|---|---|---|
| 检测 / 卷故障转移以及备用设备可读 | 2.7 / 2.4 | 2.8 / 2.5 |
| 文件系统日志 | 0.2 | 15.6 |
| Redo/WAL 重放 | 25.5 | 95.7 |
| 恢复结束时的检查点 | 40.3 | — |
| DNS 和重新连接 | 6.9 | 7.7 |

- 剩余 redo 为 432–540 MB（MySQL），WAL 为 2.0–2.2 GB（PostgreSQL）。增大 `max_wal_size`、`checkpoint_timeout` 或 `innodb_redo_log_capacity` 也会增加 M 和 S 的最坏耗时。最终检查点受卷 IOPS 限制。
- S 有一次 `StartInstances` 调用因 `InsufficientInstanceCapacity` 被拒绝。
- AZ 丢失后从快照恢复 S，得到的数据截至 **`CreateSnapshot` 调用时**；创建耗时 16–32 分钟，这部分数据因此丢失。AZ 故障后 194–275 s（PostgreSQL）即可恢复写入。延迟加载会降低已恢复卷的速度（可设置[初始化速率](https://docs.aws.amazon.com/ebs/latest/userguide/initalize-volume.html)）。

## 3. 稳态成本

| fio（数据库已停止） | 单 AZ | Multi-AZ |
|---|---|---|
| 4 KiB 写入 + fsync，QD1（每秒） | 559 | 325（−42%） |
| 16 KiB 写入，QD16 IOPS | 6,100 | 6,091 |

跨 AZ ping 为 1.17 ms。相较于 S（单 AZ），MySQL `oltp_write_only` 在 16 个线程下的 TPS：M −25%，R −11%（在 64 个线程下，M −11%）。PostgreSQL pgbench 在 16 个线程下：M −7%，R −38%（由于原因不明的反转，排除了 1 个线程的结果）。**请使用自己的工作负载进行测量。**

首尔价格（截至 2026 年 12 月 4 日查询）：上述卷的单 AZ 价格为每月 USD 45.60，Multi-AZ 价格为每月 USD 91.20（[定价](https://aws.amazon.com/ebs/pricing/)）。Multi-AZ 不支持 [TRIM](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-trim.html) 和 Adaptive Volumes（gp3a、io2a）。

## 4. 计划内操作

挂载了 Multi-AZ 卷的实例无法通过 `ModifyInstanceAttribute` 更改实例类型。将卷迁移到另一台备用实例时的写入中断时间：

| 操作 | M（迁移） | S（原地操作） |
|---|---|---|
| 更改类型（运行 2 次） | 13–26 s | 28–47 s |
| 小版本升级（运行 1 次） | MySQL 30.5 s，PostgreSQL 18.8 s | 19.6 s，4.8 s |
| 回滚（运行 1 次） | 20.5 s，16.5 s | 16.7 s，7.9 s |

M 的升级优势不在于速度，而在于可以回滚到**未经改动的原始实例**（[MySQL 降级](https://dev.mysql.com/doc/refman/8.4/en/downgrading.html)，[PostgreSQL 版本管理](https://www.postgresql.org/support/versioning/)；不适用于主版本升级）。停止之前使用 `CHECKPOINT`（PostgreSQL）或 `innodb_max_dirty_pages_pct=0`（MySQL）刷新脏页：PostgreSQL 关机检查点原本需要 67 s，刷新后停止耗时降至 1.6–10.7 s。

## 5. 检测与隔离

- **仅进行 TCP 检查还不够**。PostgreSQL 在关机检查点期间仍会保持监听，同时返回 `57P03` 拒绝连接。发送 StartupMessage 并等待身份验证请求（`R`），将检测时间从 33 s 缩短到 2.5 s。
- 仅使用 `Force` 调用 `StopInstances` 仍会尝试正常关闭操作系统；若要注入故障，请使用 [`SkipOsShutdown`](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-stop-methods.html)。
- 看门狗在连续失败 3 次后会向**另一台主机上的见证节点**发起询问；生产环境中应将其部署在第三个 AZ。计划内操作期间应禁用看门狗和 Lambda 路径。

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

每次都从 `DescribeVolumes` 读取 `SourceActiveAvailabilityZone`，会**将已完成故障转移的卷切回去**。传入实例 ID 会以崩溃一致的方式对所有已挂载的 Multi-AZ 卷进行故障转移。

- 备用路径：EC2 状态变更事件 → Lambda → `FailoverVolumes` → SSM Run Command。此外，还需为故障连接 `StatusCheckFailed` 告警，以覆盖只能通过状态检查发现的故障（未测量；耗时更长）。

```json
{"source": ["aws.ec2"], "detail-type": ["EC2 Instance State-change Notification"],
 "detail": {"instance-id": ["<instance-id>"], "state": ["stopping", "stopped", "shutting-down"]}}
```

- `EBS Failover Notification`（`completed`/`stalled`）仅用于后续跟进。
- **隔离**：误触发故障转移时，旧主实例的 I/O 因 NVMe 错误（`sc 0x82`）而失败，因此数据没有发生分叉。**但连接不会被切断**：一次 PostgreSQL 探测等待了 300 s。请设置客户端查询超时，并停止旧数据库。
- 使用 `UPSERT` 创建 TTL 为 1 s 的 DNS 记录。请在客户端解析之前创建新名称（默认 SOA 负缓存时间为 900 s）。

备用角色需要对带标签的卷和实例具有 `ec2:FailoverVolumes` 权限，需要 `ec2:DescribeVolumes` 权限以读取状态，并需要受限于记录名称的 `route53:ChangeResourceRecordSets` 权限。

## 6. 恢复冗余

主机故障后，M 在 3.2–5.3 s 内报告 `in-sync` 和 `ready`。对于 R，将旧主实例重新启动到同步连接耗时 121–468 s（MySQL）和 141–319 s（PostgreSQL，`pg_rewind`），这与 M 的测量依据不同。MySQL 的 `AFTER_SYNC` 可能留下异常 GTID，导致 4 次运行中有 2 次必须执行完整克隆。超时后，`WAIT_FOR_EXECUTED_GTID_SET()` **返回 1**，因此提升之前请检查其返回值。应用延迟是 R 的 RTO 下限（一次提升耗时 447 s）；重新加入之前请禁用 `rpl_semi_sync_source_enabled`。

## 7. 如何选择

| 情况 | 选择 |
|---|---|
| 已有热备用，或 RTO 低于 1 分钟 | R |
| 没有复制、但必须经受 AZ 故障的单个数据库 | M（未重现 AZ 故障） |
| 频繁更改实例类型 | M |
| 主要进行小版本升级 | S 已足够 |
| 写入密集且对提交延迟敏感 | S |

## AZ 故障时的差异（依据文档，未重现）

- 如果见证节点位于主 AZ，便会阻止故障转移。
- 如果旧 AZ 持续不可用，卷会变为 `out-of-sync`，I/O 可能暂停，通常最长可达 60 s。
- 使用 `ModifyVolume` 更改备用 AZ 会从头开始重新复制（第一个 1 TiB 最多需要 6 小时），期间故障转移会处于 `FailoverNotAllowed` 状态；请先分离备用实例，或使用 `ForceDetachStandby`。

## 参考资料

- [原文文章（韩语）](https://blog.atomai.click/ebs-multi-az-db-failover/) · [故障转移代码、IAM 和结果](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ebs-multi-az-db-failover)
- [EBS gp2/gp3 基准测试](./01-ebs-gp2-gp3-benchmark.md) · [测验](../quizzes/storage/03-ebs-multi-az-db-failover-quiz.md)
