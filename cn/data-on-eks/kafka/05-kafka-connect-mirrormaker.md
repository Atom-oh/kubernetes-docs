# 第 5 部分：Kafka Connect 和 MirrorMaker

> **审核基准**：Strimzi 1.3.0、Kafka 4.3.1、Debezium PostgreSQL 3.6.3.Final、Aiven S3 sink 3.4.6（未针对 Kafka 4.3.1 重新测试 3.4.6 的兼容性；sha512 根据发布 zip 计算）\
> **最近审核**：2026 年 12 月 19 日

## Connect worker 和 connector

Kafka Connect 运行在 Kafka 与外部系统之间传输数据的插件。
只有在已有合适插件，并且数据库/存储权限、格式和网络前提条件均已满足时，配置才足够。

| 方向 | 示例 | 重要区别 |
| --- | --- | --- |
| Source：外部系统 → Kafka | Debezium PostgreSQL CDC | 初始快照和逻辑 WAL 流式传输不同于 JDBC 轮询 |
| Sink：Kafka → 外部系统 | Aiven S3 sink | 支持的格式和交付行为取决于具体插件 |

在分布式模式下，**Kafka broker** 协调 worker 组；当选出的 worker leader 负责计算分配。worker 故障会触发重新分配，这需要时间，并可能导致重放。connector task 故障并不自动等同于 worker 故障；请检查故障并配置重启行为。

Standalone Connect 可以在容器或 Kubernetes 上运行，但没有分布式 worker 故障转移。Strimzi 的 `KafkaConnect` 管理分布式模式。三个 worker 并不会让只有一个 task 的 PostgreSQL connector 运行三个 task。

分布式 Connect 使用经过日志压实的 config、source-offset 和 status topic。
config topic 需要**一个分区**。每个 Connect Deployment 都应使用自己的 group ID 和 topic 名称。这里以 RF=3 为基准，是因为存在三个 broker；对于 broker 数量更少的情况，这并不是普遍适用的最低要求。复制不是备份。Sink consumer offset 通常存储在 Kafka consumer group 中，而不是 source-offset 存储 topic 中。

## Strimzi v1 不只是更改 apiVersion

Strimzi 1.3.0 提供 `kafka.strimzi.io/v1` API。升级之前，请按照此版本的迁移流程转换旧资源；不要只把 `v1beta2` 改名。

| 资源 | 当前 v1 字段 |
| --- | --- |
| KafkaConnect worker 组 | `spec.groupId` |
| KafkaConnect 内部 topic 名称 | `spec.configStorageTopic`、`spec.offsetStorageTopic`、`spec.statusStorageTopic` |
| KafkaMirrorMaker2 目标和 worker 存储 | `spec.target`，并包含自身的 `groupId` 和三个 topic 名称字段 |
| KafkaMirrorMaker2 源连接 | `spec.mirrors[].source` |

旧版 MM2 的 `connectCluster`、`clusters`、`sourceCluster`、`targetCluster` 和 `heartbeatConnector` 字段不属于此 v1 Schema。Apache MM2 包含 heartbeat connector 实现，但这并不意味着它是可配置的 `KafkaMirrorMaker2` v1 字段。

## 准备 Connect 示例

使用[第 2 部分](./02-strimzi-operator.md)中的三 broker `my-cluster`，并启用 TLS/SCRAM 和 Topic/User Operator。部署前替换示例中的 ECR 账号/仓库名称以及 DB/S3 名称。准备以下额外依赖项：

- `debezium-db-credentials`：包含 `password` 键的 Kubernetes Secret。
- `rds-ca`：包含 `ca.crt` 的 Secret，其中存放受信任的 PostgreSQL/RDS CA 链。
- 一个现有的 ECR 仓库、一个当前的 `kubernetes.io/dockerconfigjson` 类型推送 Secret（命名为 `ecr-registry-credentials`），以及节点的镜像拉取权限。
- 用于 **Connect Pod** 的工作负载 AWS 身份，其范围限定为预期的 S3 存储桶/前缀。配置 Pod Identity 或 IRSA，并验证插件实际使用的凭证链。构建推送身份与运行时 S3 身份是分开的。

ECR 授权令牌会在 12 小时后过期。请在构建之前维护/刷新推送 Secret。仅分配 IRSA 角色，并不能确保所选镜像构建器可以登录 ECR。Strimzi 1.3 仅使用 Buildah 构建 Connect 镜像；请在实际节点上检查构建 Pod 的要求。

将以下内容保存为 `create-topics.py`，运行该脚本，然后应用 `connect-topics.json`。
七天数据保留时间是实验环境的选择；在依赖此数据管道之前，应根据中断和恢复要求确定保留大小。

```python
import json
from pathlib import Path

topics = [
    ("connect-cluster-configs", 1, "compact"),
    ("connect-cluster-offsets", 3, "compact"),
    ("connect-cluster-status", 3, "compact"),
    ("orders-db.public.orders", 3, "delete"),
    ("orders-db.public.order_items", 3, "delete"),
]
items = []
for name, partitions, cleanup in topics:
    config = {"cleanup.policy": cleanup, "min.insync.replicas": 2}
    if cleanup == "delete":
        config["retention.ms"] = 604800000
    items.append({
        "apiVersion": "kafka.strimzi.io/v1", "kind": "KafkaTopic",
        "metadata": {"name": name, "namespace": "kafka",
                     "labels": {"strimzi.io/cluster": "my-cluster"}},
        "spec": {"partitions": partitions, "replicas": 3, "config": config},
    })
Path("connect-topics.json").write_text(json.dumps({"apiVersion": "v1", "kind": "List", "items": items}, indent=2) + "\n")
```

```yaml
apiVersion: kafka.strimzi.io/v1
kind: KafkaUser
metadata:
  name: connect-cluster
  namespace: kafka
  labels:
    strimzi.io/cluster: my-cluster
spec:
  authentication:
    type: scram-sha-512
  authorization:
    type: simple
    acls:
      - resource:
          type: topic
          name: connect-cluster-
          patternType: prefix
        operations: [Read, Write, Create, Describe, DescribeConfigs]
      - resource:
          type: topic
          name: orders-db.
          patternType: prefix
        operations: [Read, Write, Describe]
      - resource:
          type: group
          name: connect-cluster
          patternType: literal
        operations: [Read]
      - resource:
          type: group
          name: connect-orders-s3-sink
          patternType: literal
        operations: [Read]
      - resource:
          type: cluster
        operations: [IdempotentWrite]
```

将用户资源保存为 `connect-user.yaml`。创建权限限定在 Connect 内部 topic 前缀；五个 topic 由 Topic Operator 预先创建，并设置了明确的配置。自动创建 source 数据 topic 的功能已禁用。添加其他表/topic 时，需要显式进行相应更新。

## 构建和部署 Connect

保存为 `connect.yaml`。下载的两个插件制品都带有 SHA-512 校验和。
`spec.build` 是一种受支持的选项；经过测试的预构建镜像或受支持的插件镜像卷也是其他选项。构建成功并不能证明 DB/S3 访问正常。

目录配置提供程序会从允许的路径读取挂载的 Secret；它不需要 Kubernetes API Secret 读取 RBAC。此配置取代了不完整的 `${secrets:...}` 示例，后者既没有配置提供程序，也没有访问权限。

```yaml
apiVersion: kafka.strimzi.io/v1
kind: KafkaConnect
metadata:
  name: connect-cluster
  namespace: kafka
  annotations:
    strimzi.io/use-connector-resources: "true"
spec:
  version: 4.3.1
  replicas: 3
  bootstrapServers: my-cluster-kafka-bootstrap.kafka.svc:9093
  groupId: connect-cluster
  configStorageTopic: connect-cluster-configs
  offsetStorageTopic: connect-cluster-offsets
  statusStorageTopic: connect-cluster-status
  tls:
    trustedCertificates:
      - secretName: my-cluster-cluster-ca-cert
        certificate: ca.crt
  authentication:
    type: scram-sha-512
    username: connect-cluster
    passwordSecret:
      secretName: connect-cluster
      password: password
  config:
    config.storage.replication.factor: 3
    offset.storage.replication.factor: 3
    status.storage.replication.factor: 3
    offset.flush.interval.ms: 60000
    topic.creation.enable: false
    key.converter: org.apache.kafka.connect.json.JsonConverter
    key.converter.schemas.enable: true
    value.converter: org.apache.kafka.connect.json.JsonConverter
    value.converter.schemas.enable: true
    config.providers: dir
    config.providers.dir.class: org.apache.kafka.common.config.provider.DirectoryConfigProvider
    config.providers.dir.param.allowed.paths: /mnt/debezium
  template:
    pod:
      volumes:
        - name: debezium-credentials
          secret:
            secretName: debezium-db-credentials
        - name: rds-ca
          secret:
            secretName: rds-ca
    connectContainer:
      volumeMounts:
        - name: debezium-credentials
          mountPath: /mnt/debezium
          readOnly: true
        - name: rds-ca
          mountPath: /mnt/rds-ca
          readOnly: true
  build:
    output:
      type: docker
      image: 123456789012.dkr.ecr.ap-northeast-2.amazonaws.com/connect-cluster:kafka4.3.1-deb3.6.3-s3-3.4.6
      pushSecret: ecr-registry-credentials
    plugins:
      - name: debezium-postgres
        artifacts:
          - type: tgz
            url: https://repo.maven.apache.org/maven2/io/debezium/debezium-connector-postgres/3.6.3.Final/debezium-connector-postgres-3.6.3.Final-plugin.tar.gz
            sha512sum: 400495c485a1da532c5d7e2dcc3bbb1b7f7dcdbcdc74c82529309cb89a2c37298319ea45ea00414b3ce750a51ad01084e104725e810c55c1a7c1981baff201a0
      - name: aiven-s3
        artifacts:
          - type: zip
            url: https://github.com/Aiven-Open/cloud-storage-connectors-for-apache-kafka/releases/download/v3.4.6/s3-sink-connector-for-apache-kafka-3.4.6.zip
            sha512sum: 12d5f20afdcda112496340ddb8ce27d5ba50adc2d292148ef3bec63435c2bcb4157f9ca05e33c38905f697df025039659bc9f55091209e6f14778d71405700a2
  resources:
    requests:
      cpu: "1"
      memory: 2Gi
    limits:
      cpu: "2"
      memory: 2Gi
```

```bash
python3 create-topics.py
kubectl apply -f connect-topics.json -f connect-user.yaml
kubectl -n kafka wait --for=condition=Ready --timeout=180s kafkauser/connect-cluster
kubectl -n kafka wait --for=condition=Ready --timeout=180s \
  kafkatopic/connect-cluster-configs kafkatopic/connect-cluster-offsets \
  kafkatopic/connect-cluster-status kafkatopic/orders-db.public.orders \
  kafkatopic/orders-db.public.order_items
kubectl apply -f connect.yaml
kubectl -n kafka wait --for=condition=Ready --timeout=900s kafkaconnect/connect-cluster
```

启用 `strimzi.io/use-connector-resources: "true"` 后，应通过 CR 管理 connector 的变更；直接进行 REST 更改可能会被协调过程覆盖。请限制 Connect REST API 和 Kubernetes 更新权限。此 worker Deployment 中的所有插件共用其挂载的 Secret 和工作负载身份；应将不同信任域隔离在不同的 Connect Deployment 中。

## PostgreSQL CDC source

应用 `source.yaml` 之前，请启用 PostgreSQL 逻辑复制，并安排所需的复制槽/WAL 发送进程、复制用户和表权限。
对于 RDS PostgreSQL，启用逻辑复制参数可能需要重启。请遵循实际引擎版本对应的操作流程。监控保留的 WAL：停滞的复制槽可能会占满存储空间。不要把删除复制槽作为常规重启步骤。

由获授权的表所有者在数据库 `orders` 中创建 publication：

```sql
CREATE PUBLICATION debezium_orders_pub
FOR TABLE public.orders, public.order_items;
```

请确保具有适当的主键/replica identity，以支持所需的更新/删除事件。connector 会先执行初始快照，然后流式传输 WAL。
PostgreSQL connector 使用一个 task；`tasksMax` 是上限，并不保证并行运行。

```yaml
apiVersion: kafka.strimzi.io/v1
kind: KafkaConnector
metadata:
  name: orders-db-source
  namespace: kafka
  labels:
    strimzi.io/cluster: connect-cluster
spec:
  class: io.debezium.connector.postgresql.PostgresConnector
  tasksMax: 1
  config:
    database.hostname: orders-db.REPLACE.ap-northeast-2.rds.amazonaws.com
    database.port: 5432
    database.user: debezium
    database.password: "${dir:/mnt/debezium:password}"
    database.dbname: orders
    database.sslmode: verify-full
    database.sslrootcert: /mnt/rds-ca/ca.crt
    topic.prefix: orders-db
    plugin.name: pgoutput
    slot.name: debezium_orders
    publication.name: debezium_orders_pub
    publication.autocreate.mode: disabled
    table.include.list: 'public[.]orders,public[.]order_items'
    snapshot.mode: initial
```

挂载的密码不会显示在清单中。请测试凭证轮换以及重启/重新配置行为，不要假设现有 DB 连接会立即采用变更后的 Secret。

## Aiven S3 sink

保存为 `sink.yaml`。3.4.6 connector 的实际类名是
`io.aiven.kafka.connect.s3.AivenKafkaConnectS3SinkConnector`。
旧示例中的类 `io.aiven.kafka.connect.s3.S3SinkConnector` 不存在于该制品中。`flush.size` 和 `rotate.schedule.interval.ms` 也不是它的配置键；不得将它们从其他供应商的 S3 connector 示例中照搬过来。

```yaml
apiVersion: kafka.strimzi.io/v1
kind: KafkaConnector
metadata:
  name: orders-s3-sink
  namespace: kafka
  labels:
    strimzi.io/cluster: connect-cluster
spec:
  class: io.aiven.kafka.connect.s3.AivenKafkaConnectS3SinkConnector
  tasksMax: 3
  config:
    topics: orders-db.public.orders
    aws.s3.bucket.name: REPLACE-WITH-YOUR-BUCKET
    aws.s3.region: ap-northeast-2
    key.converter: org.apache.kafka.connect.json.JsonConverter
    key.converter.schemas.enable: true
    value.converter: org.apache.kafka.connect.json.JsonConverter
    value.converter.schemas.enable: true
    format.output.type: jsonl
    format.output.fields: key,value,offset,timestamp
    file.compression.type: gzip
    file.max.records: 10000
```

这里存储的是 **CDC 事件信封**，包含操作类型以及 before/after 数据，而不是自动物化的当前状态表。source 和 sink 都启用了 Schema 信封的 JSON converter。请确保 converter 设置与实际 Kafka 记录一致。`file.max.records` 控制记录分组，worker 的 `offset.flush.interval.ms` 会影响定期刷新；它并不保证每个对象都会在固定期限内到达。

如果没有指定显式凭证选项，则会使用 AWS 默认凭证链。仅对预期目标以及所需的任何 KMS 密钥，授予插件所需的对象操作/分段上传操作权限。在将归档视为恢复数据源之前，请测试正常事件、删除事件、墓碑记录、重试和重启重放。S3 对象不会自动提供端到端的 exactly-once 行为。

```bash
kubectl apply -f source.yaml -f sink.yaml
kubectl -n kafka get kafkaconnector orders-db-source orders-s3-sink -o yaml
```

检查当前 generation、conditions、`status.connectorStatus.connector.state` 以及每个 task 的状态/trace。还要检查 source 和目标的实际进度。`Ready=True` 是 Operator 对状态的观察，并不能证明数据是最新的。

## MirrorMaker 2 和灾难恢复

MM2 在写入新的目标 offset 时会保留记录字节和分区编号。
它不会保留 source offset 编号，也不会自动迁移 Schema Registry ID、应用事务、外部 sink 状态或所有安全策略。

| 组件 | 职责和限制 |
| --- | --- |
| MirrorSourceConnector | 复制记录并生成 offset-sync 映射；topic/配置/ACL 同步取决于设置 |
| MirrorCheckpointConnector | 转换 source group offset 并生成 checkpoint；可以更新符合条件的非活动目标 group |
| Apache MirrorHeartbeatConnector | 生成 heartbeat 记录；即使不读取 source 数据，其 task 也能生成记录，因此仅凭 heartbeat 存在，既不能证明 source 健康，也不能证明复制完整 |

Active-passive 使用单向复制和明确的切换运行手册。
如果 source 无法恢复，故障前尚未复制的记录可能会丢失。重放的记录可能重复；重放窗口不一定很小。请测量复制和 checkpoint 的新鲜度，隔离旧的写入方，验证目标权限/Schema 可用性，更改应用端点/topic 订阅，并测试恢复后的消费位置。MM2 不会执行这些应用层步骤。

在 active-active 模式下，`DefaultReplicationPolicy` 会为远程 topic 添加前缀，并检测**返回到其来源链中已有别名的循环**。它不会排除所有带前缀的 topic：向第三个集群进行多跳复制可能是合理的。`IdentityReplicationPolicy` 会丢失这些命名信息，也不提供等效的循环保护。请谨慎设置有方向性的筛选规则和所有权；它并不是一个适用于两个写入方的通用冲突解决系统。

## 当前 KafkaMirrorMaker2 v1 示例

此单向模板要求跨集群 DNS/网络访问正常、目标有三个 broker、列出的 source/target Secret 位于 `kafka` 命名空间，并且 Kafka ACL 已单独准备好。端点字符串是占位符。请在两个集群都可访问的位置运行 worker；`spec.target` 选择的是 Kafka 存储位置，而不是 Kubernetes 区域。

| 身份 | 需要规划的权限范围 |
| --- | --- |
| Source | 读取/描述选定的 topic，描述选定的 group offset |
| Target | 连接内部 topic 和 worker group；写入/创建预期的远程 topic 和 MM2 内部 topic；读取 offset 映射/checkpoint；更新选定的非活动 group offset |

请预先创建具有适当日志压实/分区配置的内部 topic，或授予所选配置所需的特定创建权限。Source 和 target 凭证可以不同。此示例将 offset-sync 存储在 target 上，并禁用 ACL/配置复制，以便显式管理目标策略。

```yaml
apiVersion: kafka.strimzi.io/v1
kind: KafkaMirrorMaker2
metadata:
  name: primary-to-dr
  namespace: kafka
spec:
  version: 4.3.1
  replicas: 3
  target:
    alias: dr-region
    bootstrapServers: dr-kafka-bootstrap.REPLACE.example.com:9093
    groupId: primary-to-dr
    configStorageTopic: primary-to-dr-configs
    offsetStorageTopic: primary-to-dr-offsets
    statusStorageTopic: primary-to-dr-status
    tls:
      trustedCertificates:
        - secretName: dr-cluster-ca-cert
          certificate: ca.crt
    authentication:
      type: scram-sha-512
      username: mm2-target
      passwordSecret:
        secretName: mm2-target
        password: password
    config:
      config.storage.replication.factor: 3
      offset.storage.replication.factor: 3
      status.storage.replication.factor: 3
  mirrors:
    - source:
        alias: us-east-1
        bootstrapServers: primary-kafka-bootstrap.REPLACE.example.com:9093
        tls:
          trustedCertificates:
            - secretName: primary-cluster-ca-cert
              certificate: ca.crt
        authentication:
          type: scram-sha-512
          username: mm2-source
          passwordSecret:
            secretName: mm2-source
            password: password
      sourceConnector:
        tasksMax: 5
        config:
          replication.factor: 3
          offset-syncs.topic.replication.factor: 3
          offset-syncs.topic.location: target
          sync.topic.acls.enabled: false
          sync.topic.configs.enabled: false
          replication.policy.class: org.apache.kafka.connect.mirror.DefaultReplicationPolicy
      checkpointConnector:
        config:
          checkpoints.topic.replication.factor: 3
          offset-syncs.topic.location: target
          sync.group.offsets.enabled: true
          sync.group.offsets.interval.seconds: 60
          emit.checkpoints.interval.seconds: 60
          replication.policy.class: org.apache.kafka.connect.mirror.DefaultReplicationPolicy
      topicsPattern: 'orders[.].*|payments[.].*'
      groupsPattern: 'orders-consumer-.*'
```

该模式会匹配 `orders.` 和 `payments.` 前缀；不包括裸名称 `orders`、`payments` 或 `orders-db.public.orders`。请根据实际 topic 清单调整。Source connector 和 checkpoint connector 的复制策略、分隔符和 offset-syncs 位置必须一致。

`sync.group.offsets.enabled=true` 只会更新符合条件且**不活动/不存在**的目标 group 中可转换的 offset；它不会覆盖正在积极消费的 group。Consumer 成员关系、权限、映射/checkpoint 可用性以及已提交的目标位置都会影响结果。切勿仅凭此设置或 Operator 的 Ready 状态就推断故障转移成功。

## 网络和监控

对于运行在目标区域的 worker，source 到 worker 的获取流量会跨区域传输。压缩 worker 的**目标 producer** 并不会追溯性地压缩这部分获取流量；source producer/topic 的压缩方式和部署位置也很重要。请测量网络两段链路、CPU 和延迟，不要仅凭一个参数就承诺节省开销。

`replication-latency-ms` 是在目标确认记录时测量的，相对于记录时间戳而言。时间戳模式、历史重放和时钟偏差都会影响该指标。`record-age-ms` 是在读取路径上观测到的。还应监控每个分区的进度、错误、数据新鲜度和 checkpoint 新鲜度；停滞或空流可能会产生过时/缺失的采样值。Prometheus 指标名称取决于 exporter 的映射，因此 Kafka 指标名称不会自动成为 PromQL 名称。

## 参考资料和验证

这些示例已根据发布的 v1 CRD 和原生 connector 配置定义进行检查。本地 MM2 行为检查不能证明实际的跨区域连通性、数据库权限、ECR 构建、S3 交付或灾难恢复切换能够成功。

- [Strimzi 1.3.0 CRD：权威资源字段](https://github.com/strimzi/strimzi-kafka-operator/tree/1.3.0/install/cluster-operator)
- [Strimzi 1.3.0 部署指南](https://strimzi.io/docs/operators/1.3.0/deploying.html)
- [Debezium 3.6 PostgreSQL connector](https://debezium.io/documentation/reference/3.6/connectors/postgresql.html)
- [Aiven S3 connector 3.4.6](https://github.com/Aiven-Open/cloud-storage-connectors-for-apache-kafka/blob/v3.4.6/s3-sink-connector/README.md)
- [ECR 授权令牌有效期](https://docs.aws.amazon.com/AmazonECR/latest/APIReference/API_GetAuthorizationToken.html)
- [Kafka 4.3.1 MirrorSourceConnector](https://github.com/apache/kafka/blob/4.3.1/connect/mirror/src/main/java/org/apache/kafka/connect/mirror/MirrorSourceConnector.java)
- [Kafka 4.3.1 MirrorCheckpointTask](https://github.com/apache/kafka/blob/4.3.1/connect/mirror/src/main/java/org/apache/kafka/connect/mirror/MirrorCheckpointTask.java)
- [Kafka 4.3.1 MirrorHeartbeatTask](https://github.com/apache/kafka/blob/4.3.1/connect/mirror/src/main/java/org/apache/kafka/connect/mirror/MirrorHeartbeatTask.java)
- [Kafka 4.3.1 MirrorSourceTask](https://github.com/apache/kafka/blob/4.3.1/connect/mirror/src/main/java/org/apache/kafka/connect/mirror/MirrorSourceTask.java)

## 后续步骤

[第 6 部分：MSK 集成](./06-msk-integration.md)比较托管选项。

[返回主页](./README.md)

## 测验

[Topic 测验](../../quizzes/data-on-eks/kafka/05-kafka-connect-mirrormaker-quiz.md)
