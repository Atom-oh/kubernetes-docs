# パート 5: Kafka Connect と MirrorMaker

> **レビュー時の基準**: Strimzi 1.3.0、Kafka 4.3.1、Debezium PostgreSQL 3.6.3.Final、Aiven S3 sink 3.4.6（Kafka 4.3.1 との互換性は 3.4.6 では再テストされていません。sha512 はリリース zip から計算）\
> **最終レビュー日**: 2026年12月19日

## Connect ワーカーとコネクター

Kafka Connect は、Kafka と外部システム間でデータを移動するプラグインを実行します。
適切なプラグインがすでに存在し、データベース／ストレージの権限、形式、ネットワークの前提条件が満たされている場合に限り、設定だけで十分です。

| 方向 | 例 | 重要な違い |
| --- | --- | --- |
| ソース: 外部システム → Kafka | Debezium PostgreSQL CDC | 初回スナップショットと論理 WAL ストリーミングは、JDBC ポーリングとは異なります |
| シンク: Kafka → 外部システム | Aiven S3 sink | サポートされる形式と配信動作は、個々のプラグインによって異なります |

分散モードでは、**Kafka ブローカー**がワーカーグループを調整し、選出されたワーカーリーダーが割り当てを計算します。ワーカーに障害が発生すると再割り当てが行われますが、時間がかかることがあり、再生が発生する可能性もあります。コネクタータスクの障害は、ワーカー障害と自動的に同じ事象になるわけではありません。障害を調査し、再起動動作を設定してください。

スタンドアロンの Connect はコンテナ内または Kubernetes 上で実行できますが、分散ワーカーのフェイルオーバー機能はありません。Strimzi の `KafkaConnect` は分散モードを管理します。ワーカーが 3 つあっても、単一タスクの PostgreSQL コネクターが 3 タスクで実行されるわけではありません。

分散 Connect は、圧縮された config、source-offset、status トピックを使用します。
config トピックには **1 つのパーティション**が必要です。各 Connect デプロイメントには、それぞれ独自のグループ ID とトピック名を設定してください。ここではブローカーが 3 台あるため RF=3 を基準としています。これは、ブローカーが少ない環境でも機能する普遍的な最小値ではありません。レプリケーションはバックアップではありません。シンクのコンシューマーオフセットは通常、source-offset ストレージトピックではなく、Kafka のコンシューマーグループに保存されます。

## Strimzi v1 は apiVersion の変更だけではありません

Strimzi 1.3.0 は `kafka.strimzi.io/v1` API を提供します。アップグレードの前に、リリースの移行手順に従って古いリソースを変換してください。`v1beta2` の名前を変更するだけではいけません。

| リソース | 現在の v1 フィールド |
| --- | --- |
| KafkaConnect ワーカーグループ | `spec.groupId` |
| KafkaConnect 内部トピック名 | `spec.configStorageTopic`, `spec.offsetStorageTopic`, `spec.statusStorageTopic` |
| KafkaMirrorMaker2 の宛先とワーカーストレージ | `spec.target`。独自の `groupId` と 3 つのトピック名フィールドを指定 |
| KafkaMirrorMaker2 のソース接続 | `spec.mirrors[].source` |

旧 MM2 の `connectCluster`、`clusters`、`sourceCluster`、`targetCluster`、`heartbeatConnector` フィールドは、この v1 スキーマにはありません。Apache MM2 には heartbeat connector の実装が含まれますが、それによって `KafkaMirrorMaker2` v1 で設定可能なフィールドになるわけではありません。

## Connect の例を準備する

[パート 2](./02-strimzi-operator.md) の TLS/SCRAM と Topic/User Operator を使用する 3 ブローカー構成の `my-cluster` を使用します。デプロイ前に、例にある ECR アカウント／リポジトリ名と DB/S3 名を置き換えてください。次の追加の依存関係を準備します。

- `debezium-db-credentials`: `password` キーを含む Kubernetes Secret。
- `rds-ca`: 信頼できる PostgreSQL/RDS CA チェーンを含む `ca.crt` を持つ Secret。
- 既存の ECR リポジトリ、`ecr-registry-credentials` という名前の最新の `kubernetes.io/dockerconfigjson` push Secret、ノードに対するイメージの pull 権限。
- **Connect Pod** 用のワークロード AWS アイデンティティ。使用する S3 バケット／プレフィックスにスコープを限定します。Pod Identity または IRSA を設定し、プラグインが実際に使用する認証情報チェーンを検証してください。ビルドと push に使うアイデンティティと、実行時の S3 アイデンティティは別です。

ECR 認証トークンは 12 時間で期限切れになります。ビルド前に push Secret を維持・更新してください。IRSA ロールを割り当てるだけでは、選択したイメージビルダーが ECR にログインできることは保証されません。Strimzi 1.3 は Buildah だけで Connect イメージをビルドします。実際のノードでビルド Pod の要件を確認してください。

以下を `create-topics.py` として保存して実行し、`connect-topics.json` を適用してください。データ保持期間の 7 日間はラボ向けの選択です。このパイプラインを利用する前に、障害と復旧の要件に合わせて保持期間を設定してください。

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

ユーザーリソースを `connect-user.yaml` として保存してください。作成権限の範囲は Connect の内部トピックプレフィックスに限定されています。5 つのトピックは、明示的な設定を指定して Topic Operator が事前に作成します。ソースデータトピックの自動作成は無効です。テーブル／トピックを追加する場合は、それに合致する更新を明示的に行う必要があります。

## Connect をビルドしてデプロイする

`connect.yaml` として保存してください。ダウンロードする 2 つのプラグイン成果物には SHA-512 チェックサムがあります。`spec.build` はサポートされている選択肢の 1 つです。事前にビルドしてテストしたイメージや、サポート対象のプラグインイメージボリュームも選択肢になります。ビルドの成功は、DB/S3 にアクセスできることを証明するものではありません。

directory config provider は、許可されたパスにマウントされた Secret を読み取ります。Kubernetes API の Secret 読み取り RBAC は必要ありません。これは、provider もアクセス権限も設定されていなかった不完全な `${secrets:...}` の例に代わるものです。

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

`strimzi.io/use-connector-resources: "true"` を指定すると、コネクターの変更は CR 経由で管理されます。REST API から直接変更すると、調整によって元に戻される場合があります。Connect REST API と Kubernetes の更新権限を制限してください。このワーカーデプロイメント内のすべてのプラグインは、マウントされた Secret とワークロードアイデンティティを共有します。異なる信頼ドメインは、別々の Connect デプロイメントに分離してください。

## PostgreSQL CDC ソース

`source.yaml` を適用する前に、PostgreSQL の論理レプリケーションを有効にし、必要なレプリケーションスロット／WAL sender、レプリケーションユーザー、テーブル権限を準備してください。RDS for PostgreSQL では、論理レプリケーションのパラメーターを有効にする際に再起動が必要になることがあります。実際のエンジンバージョンに応じた手順を使用してください。保持される WAL を監視してください。停止したスロットによってストレージがいっぱいになることがあります。通常の再起動手順としてスロットを削除してはいけません。

権限を持つテーブル所有者が、データベース `orders` に publication を作成します。

```sql
CREATE PUBLICATION debezium_orders_pub
FOR TABLE public.orders, public.order_items;
```

必要な更新／削除イベントに適した主キー／レプリカアイデンティティが設定されていることを確認してください。コネクターは初回スナップショットを取得した後、WAL をストリーミングします。PostgreSQL コネクターが使用するタスクは 1 つです。`tasksMax` は最大数であり、並列実行を保証するものではありません。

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

マウントされたパスワードはマニフェストに出力されません。既存の DB 接続が変更された Secret をすぐに使用すると決めつけずに、認証情報のローテーションと再起動／再設定時の動作をテストしてください。

## Aiven S3 sink

`sink.yaml` として保存してください。3.4.6 コネクターの実際のクラスは
`io.aiven.kafka.connect.s3.AivenKafkaConnectS3SinkConnector` です。
以前の例にあったクラス `io.aiven.kafka.connect.s3.S3SinkConnector` は
この成果物には含まれていません。また、`flush.size` と `rotate.schedule.interval.ms` はこのコネクターの設定キーではありません。別ベンダーの S3 コネクターの設定をコピーしてはいけません。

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

ここに保存されるのは、操作と変更前／変更後のデータを含む **CDC イベントエンベロープ**です。現在の状態を表すテーブルが自動的に作成されるわけではありません。ソースとシンクでは、スキーマエンベロープを有効にした JSON converter を使用します。実際の Kafka レコードに合わせて converter の設定を統一してください。`file.max.records` はレコードのグループ化を制御し、ワーカーの `offset.flush.interval.ms` は定期的なフラッシュに影響します。どちらも、すべてのオブジェクトが一定の期限内に到着することを保証するものではありません。

明示的な認証情報オプションがない場合は、AWS のデフォルト認証情報チェーンが使用されます。プラグインに必要なオブジェクト／マルチパート操作だけを、使用する宛先および必要な KMS キーに限定して許可してください。このアーカイブを復旧元として扱う前に、通常のイベント、削除、tombstone、再試行、再起動後の再生をテストしてください。S3 オブジェクトがエンドツーエンドの exactly-once 動作を自動的に実現するわけではありません。

```bash
kubectl apply -f source.yaml -f sink.yaml
kubectl -n kafka get kafkaconnector orders-db-source orders-s3-sink -o yaml
```

現在の generation、conditions、`status.connectorStatus.connector.state`、各タスクの state/trace を確認してください。実際のソースと宛先の進捗も確認します。`Ready=True` は Operator の状態観測であり、データが最新であることの証明ではありません。

## MirrorMaker 2 と災害復旧

MM2 はレコードのバイト列とパーティション番号を維持しながら、宛先の新しいオフセットを書き込みます。ソースのオフセット番号は維持されず、スキーマレジストリ ID、アプリケーショントランザクション、外部シンクの状態、すべてのセキュリティポリシーが自動的に移行されるわけでもありません。

| コンポーネント | 責務と制限 |
| --- | --- |
| MirrorSourceConnector | レコードをコピーしてオフセット同期マッピングを出力します。トピック／設定／ACL の同期は設定に依存します |
| MirrorCheckpointConnector | ソースグループのオフセットを変換してチェックポイントを出力します。条件を満たす非アクティブな宛先グループを更新する場合があります |
| Apache MirrorHeartbeatConnector | heartbeat レコードを出力します。ソースデータを読み取らずにタスクが出力できるため、heartbeat が存在するだけではソースの健全性もレプリケーションの完了も証明できません |

アクティブ・パッシブでは、一方向レプリケーションと明示的な切り替え手順書を使用します。
ソースを復旧できない場合、障害前にレプリケートされなかったレコードが失われる可能性があります。レコードの再生で重複が発生することがあり、再生対象の期間が短いとは限りません。レプリケーションとチェックポイントの鮮度を測定し、古い側の書き込み元をフェンスし、宛先の権限／スキーマが利用可能であることを確認し、アプリケーションのエンドポイント／トピックサブスクリプションを変更して、再開位置をテストしてください。MM2 はこれらのアプリケーション側の手順を実行しません。

アクティブ・アクティブでは、`DefaultReplicationPolicy` はリモートトピックにプレフィックスを付け、**起点チェーン内ですでに使われているエイリアスに戻る**ループを検出します。プレフィックス付きのトピックをすべて除外するわけではありません。3 つ目のクラスターへのマルチホップレプリケーションは正当な場合があります。`IdentityReplicationPolicy` はこの命名情報を失い、同等のループ保護も提供しません。方向を意識したフィルターと所有権を設定してください。これは、2 つの書き込み元間の競合を汎用的に解決するシステムではありません。

## 現行の KafkaMirrorMaker2 v1 の例

この一方向テンプレートでは、クラスター間の DNS／ネットワークアクセスが機能していること、宛先ブローカーが 3 台あること、namespace `kafka` に記載されたソース／宛先 Secret があること、Kafka ACL を別途準備していることが必要です。エンドポイント文字列はプレースホルダーです。両方のクラスターに到達できる場所でワーカーを実行してください。`spec.target` は Kafka のストレージ先を選択するものであり、Kubernetes のリージョンを選択するものではありません。

| アイデンティティ | 計画時に必要なスコープ |
| --- | --- |
| ソース | 選択したトピックの読み取り／説明、選択したグループオフセットの説明 |
| 宛先 | Connect の内部トピックとワーカーグループへのアクセス。意図したリモートトピックと MM2 内部トピックの書き込み／作成。オフセットマッピング／チェックポイントの読み取り。選択した非アクティブグループのオフセット更新 |

適切な圧縮／パーティション設定で内部トピックを事前作成するか、選択した設定で必要となる特定の作成権限を付与してください。ソースと宛先では異なる認証情報を使用できます。この例では、オフセット同期を宛先に保存し、ACL／設定のコピーを無効にすることで、宛先のポリシーを明示的に管理します。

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

このパターンは `orders.` と `payments.` のプレフィックスに一致します。`orders`、`payments`、`orders-db.public.orders` だけには一致しません。実際のトピック一覧に合わせて調整してください。ソースコネクターとチェックポイントコネクターで、レプリケーションポリシー、区切り文字、オフセット同期の保存先を一致させる必要があります。

`sync.group.offsets.enabled=true` は、オフセットを変換できる条件を満たした **非アクティブ／不在の宛先グループ**のみを更新します。アクティブに消費しているグループを上書きするものではありません。コンシューマーのメンバーシップ、権限、マッピング／チェックポイントの利用可能性、すでにコミット済みの宛先位置が結果に影響します。この設定や Operator の Ready 状態だけから、フェイルオーバーの成功を推測してはいけません。

## ネットワークと監視

宛先リージョンでワーカーを実行する場合、ソースからワーカーへのフェッチトラフィックはリージョン間を通過します。ワーカーの**宛先プロデューサー**を圧縮しても、そのフェッチトラフィックがさかのぼって圧縮されるわけではありません。ソースプロデューサー／トピックの圧縮と配置が重要です。1 つの設定値だけで節約を約束するのではなく、両方のネットワーク経路、CPU、レイテンシを測定してください。

`replication-latency-ms` は、宛先がレコードを確認応答した時点で、レコードのタイムスタンプを基準として測定されます。タイムスタンプモード、過去のデータの再生、クロックスキューがこの値に影響します。`record-age-ms` は読み取り経路で観測されます。パーティションごとの進捗、エラー、データの鮮度、チェックポイントの鮮度も監視してください。ストリームが停止していたり空だったりすると、サンプルが古くなったり存在しなくなったりすることがあります。Prometheus のメトリクス名は exporter のマッピングに依存するため、Kafka のメトリクス名が自動的に PromQL の名前になるわけではありません。

## 参考資料と検証

例は、リリース済みの v1 CRD とコネクター固有の設定定義に照らして確認しました。MM2 のローカルでの動作確認だけでは、リージョン間接続、データベース権限、ECR ビルド、S3 配信、災害復旧時の切り替え成功を確認したことにはなりません。

- [Strimzi 1.3.0 CRD: リソースフィールドの正式な定義](https://github.com/strimzi/strimzi-kafka-operator/tree/1.3.0/install/cluster-operator)
- [Strimzi 1.3.0 デプロイガイド](https://strimzi.io/docs/operators/1.3.0/deploying.html)
- [Debezium 3.6 PostgreSQL コネクター](https://debezium.io/documentation/reference/3.6/connectors/postgresql.html)
- [Aiven S3 コネクター 3.4.6](https://github.com/Aiven-Open/cloud-storage-connectors-for-apache-kafka/blob/v3.4.6/s3-sink-connector/README.md)
- [ECR 認証トークンの有効期間](https://docs.aws.amazon.com/AmazonECR/latest/APIReference/API_GetAuthorizationToken.html)
- [Kafka 4.3.1 MirrorSourceConnector](https://github.com/apache/kafka/blob/4.3.1/connect/mirror/src/main/java/org/apache/kafka/connect/mirror/MirrorSourceConnector.java)
- [Kafka 4.3.1 MirrorCheckpointTask](https://github.com/apache/kafka/blob/4.3.1/connect/mirror/src/main/java/org/apache/kafka/connect/mirror/MirrorCheckpointTask.java)
- [Kafka 4.3.1 MirrorHeartbeatTask](https://github.com/apache/kafka/blob/4.3.1/connect/mirror/src/main/java/org/apache/kafka/connect/mirror/MirrorHeartbeatTask.java)
- [Kafka 4.3.1 MirrorSourceTask](https://github.com/apache/kafka/blob/4.3.1/connect/mirror/src/main/java/org/apache/kafka/connect/mirror/MirrorSourceTask.java)

## 次のステップ

[パート 6: MSK との統合](./06-msk-integration.md)では、マネージドサービスの選択肢を比較します。

[メインページに戻る](./README.md)

## クイズ

[トピッククイズ](../../quizzes/data-on-eks/kafka/05-kafka-connect-mirrormaker-quiz.md)
