# Kubernetes 上的数据库概览

> **最后更新**：2026年9月11日

“应该在 Kubernetes 上运行数据库吗？”已不再是一个非此即彼的问题。真正的问题是：**选择哪种数据库、由哪个 Operator 运维，以及使用哪种存储**。本节介绍相关决策框架，并以实测数据而非规格表作为依据。

## 本节内容

| 文档 | 涵盖内容 |
|----------|----------------|
| [EKS 上 ClickHouse 的实测基准测试](./01-clickhouse-on-eks.md) | 在 EKS 上运行的单节点 ClickHouse，载入 1 亿条日志：实测写入吞吐量、压缩比、查询延迟，以及跳数索引的影响 |
| [DynamoDB 向量搜索与 S3 Vectors](./02-vector-search-recall.md) | 对 10 万个向量的召回率、延迟、筛选和成本估算 |
| [Aurora PostgreSQL 故障转移与缓存](./03-aurora-failover-cold-cache.md) | 有无 CCM 和读取器负载时的延迟恢复情况 |

## 托管服务与 Kubernetes 上的自托管方案

| 标准 | 托管服务（RDS/Aurora/ElastiCache）更合适 | K8s 自托管更合适 |
|-----------|---------------------------------------|----------------------|
| 运维人员配置 | 无需专门的 DBA/平台团队 | 由平台团队负责整个生命周期 |
| 引擎可用性 | PostgreSQL/MySQL/Redis 均有成熟的托管服务 | 所需的区域/扩展/版本无法由现有托管服务满足；还应比较 ClickHouse Cloud |
| 成本结构 | 服务费用加上节省的运维成本 | 综合考虑基础设施、高可用性、备份、升级和人员成本 |
| 部署密度 | 租户较少 | 通过 GitOps 为数十个租户批量部署数据库 |
| 控制要求 | 核实所提供的区域、加密和审计能力 | 自行承担额外的控制能力和运维责任 |

关键问题是**由谁负责数据库生命周期和恢复工作**。经过验证的 Operator 可以自动化其中部分工作，但仅安装 Operator 并不能保证高可用性或备份。请核实其支持的引擎/Kubernetes 版本组合和恢复功能。使用原生 StatefulSet 的团队必须自行实现相应的自动化，并承担运维责任。

## 数据库 Operator 生态（2026）

| 数据库 | 主要 Operator | 成熟度说明 |
|----------|-------------------|----------------|
| PostgreSQL | CloudNativePG、Crunchy PGO、Zalando | 比较支持的 PostgreSQL/Kubernetes 版本及恢复行为 |
| MySQL | Percona Operator、Vitess（分片）、MySQL Operator（Oracle） | Vitess 是分片平台；比较 Percona/Oracle 对引擎和功能的支持 |
| Redis/Valkey | OT-CONTAINER-KIT redis-operator 及其他方案；请核实引擎支持情况 | 用作缓存时，务必先与 ElastiCache 的定价比较 |
| ClickHouse | Altinity clickhouse-operator | Apache-2.0 许可的数据库，拥有成熟的社区 Operator；托管替代方案是 ClickHouse Cloud |
| MongoDB | MongoDB Controllers for Kubernetes、Percona | 旧版 Community Operator 已弃用；请使用当前仓库/迁移指南 |
| Kafka | Strimzi | 流处理内容见[数据流水线部分](../data-on-eks/kafka/README.md) |

## 在 K8s 上运行数据库的四大运维支柱

1. **存储**：卷类型决定了你的性能预算。正如 [EBS gp2 与 gp3 基准测试](../storage/01-ebs-gp2-gp3-benchmark.md)所示，相同容量的卷，其 IOPS 可能相差 10 倍。数据库应从 gp3 起步，并可考虑预置 IOPS。
2. **拓扑**：使用 `topologySpreadConstraints` 将副本分散到不同 AZ，同时也要考虑跨 AZ 传输成本和复制延迟。
3. **资源隔离**：若需要 Guaranteed QoS，每个容器的 CPU/内存请求值都必须与限制值相同。这并不能消除 OOM、CPU 节流或节点故障。应根据实测工作负载，为 CPU 限制、缓存、后台任务和查询内存预留余量。
4. **实际执行过恢复的备份**：启用 Operator 的备份功能（例如 CloudNativePG 支持的 Barman Cloud 插件，可将备份写入 S3）只是基本要求；定期进行恢复演练才能真正发挥作用。

## 相关阅读

- [将 ClickHouse 用作日志后端](../observability/logging/04-clickhouse.md)：从可观测性流水线的角度介绍 ClickHouse
- [Kubernetes 存储](../core/04-storage.md) / [存储部分](../storage/README.md)
- [EKS 存储第 1 部分](../eks/04-eks-storage-part1.md)

## 参考资料

- [MongoDB Operator 迁移](https://github.com/mongodb/mongodb-kubernetes/blob/master/docs/migration/community-operator-migration.md)
- [CloudNativePG](https://cloudnative-pg.io/docs/)
- [ClickHouse Cloud](https://clickhouse.com/cloud)
- [Altinity ClickHouse Operator](https://github.com/Altinity/clickhouse-operator)
