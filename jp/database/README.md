# Kubernetes上のデータベース概要

> **最終更新日**: 2026年9月11日

「データベースをKubernetes上で実行すべきか？」は、もはや「はい」か「いいえ」かの問題ではありません。本当の問いは、**どのデータベースを、どのOperatorで運用し、どのストレージ上で動かすか**です。このセクションでは、その判断の枠組みを解説し、仕様書の数値ではなく実測データで裏付けます。

## このセクションの内容

| ドキュメント | 内容 |
|----------|----------------|
| [EKS上のClickHouse実測ベンチマーク](./01-clickhouse-on-eks.md) | 1億件のログ行を読み込んだ、EKS上の単一ノードClickHouse：実測した取り込みスループット、圧縮率、クエリレイテンシ、スキップインデックスの効果 |
| [DynamoDBのベクトル検索とS3 Vectors](./02-vector-search-recall.md) | 10万個のベクトルを対象とした再現率、レイテンシ、フィルタリング、推定コスト |
| [Aurora PostgreSQLのフェイルオーバーとキャッシュ](./03-aurora-failover-cold-cache.md) | CCMとリーダー負荷の有無によるレイテンシ回復 |

## マネージドサービスとKubernetes上のセルフホスト

| 評価基準 | マネージド（RDS/Aurora/ElastiCache）が有利 | K8s上のセルフホストが有利 |
|-----------|---------------------------------------|----------------------|
| 運用要員 | 専任のDBA／プラットフォームチームが不要 | プラットフォームチームがライフサイクルを管理する |
| エンジンの選択肢 | 成熟したマネージドサービスを利用できるPostgreSQL/MySQL/Redis | 利用可能なマネージドサービスでは満たせないリージョン／拡張機能／バージョンが必要な場合。また、ClickHouse Cloudとの比較も行う |
| コスト構造 | サービス料金に運用コストの削減効果が加わる | インフラ、HA、バックアップ、アップグレード、人員を含めて考える |
| デプロイ密度 | テナントが少数 | GitOpsでテナントごとのデータベースを数十個展開する |
| 制御要件 | 提供リージョン、暗号化、監査機能を確認する | 追加の制御と運用責任の両方を自ら担う |

重要なのは、**データベースのライフサイクルと復旧の責任を誰が担うか**です。検証済みのOperatorは作業の一部を自動化できますが、インストールしただけではHAやバックアップが実現するわけではありません。サポート対象のエンジン／Kubernetesの組み合わせと復旧機能を確認してください。標準のStatefulSetを使うチームは、それに対応する自動化を実装し、運用上の責任を自ら果たす必要があります。

## Operatorの状況（2026年）

| データベース | 主なOperator | 成熟度に関する注記 |
|----------|-------------------|----------------|
| PostgreSQL | CloudNativePG、Crunchy PGO、Zalando | サポート対象のPostgreSQL/Kubernetesのバージョンと復旧動作を比較する |
| MySQL | Percona Operator、Vitess（シャーディング）、MySQL Operator（Oracle） | Vitessはシャーディングプラットフォーム。PerconaとOracleのエンジンおよび機能のサポートを比較する |
| Redis/Valkey | OT-CONTAINER-KIT redis-operatorとその代替製品。エンジンのサポートを確認する | キャッシュ用途では、まず必ずElastiCacheの料金と比較する |
| ClickHouse | Altinity clickhouse-operator | 成熟したコミュニティOperatorを備えたApache-2.0ライセンスのデータベース。マネージドの代替サービスはClickHouse Cloud |
| MongoDB | MongoDB Controllers for Kubernetes、Percona | 旧Community Operatorは非推奨。現行のリポジトリ／移行ガイドを利用する |
| Kafka | Strimzi | ストリーミングについては[データパイプラインのセクション](../data-on-eks/kafka/README.md)を参照 |

## K8s上のデータベース運用を支える4つの柱

1. **ストレージ**：ボリュームの種類がパフォーマンスの上限を決めます。[EBS gp2とgp3のベンチマーク](../storage/01-ebs-gp2-gp3-benchmark.md)で示されているように、容量が同じでもIOPSに10倍の差が生じることがあります。データベースではgp3から始め、プロビジョンドIOPSも選択肢に入れます。
2. **トポロジー**：`topologySpreadConstraints`を使ってレプリカをAZ間に分散し、あわせてAZ間転送料金とレプリケーションラグもコストに織り込みます。
3. **リソース分離**：Guaranteed QoSが必要な場合、すべてのコンテナでCPU／メモリのrequestsとlimitsを同じ値にする必要があります。これによってOOM、CPUスロットリング、ノード障害がなくなるわけではありません。実測したワークロードに合わせて、CPU limits、キャッシュ、バックグラウンド処理、クエリメモリの余裕を調整します。
4. **実際にリストアしたことのあるバックアップ**：Operatorのバックアップ機能（例：CloudNativePGがサポートするBarman CloudプラグインからS3へのバックアップ）を有効にするのは最低限の要件です。定期的なリストア訓練を行ってこそ、バックアップが実効性を持ちます。

## 関連資料

- [ログバックエンドとしてのClickHouse](../observability/logging/04-clickhouse.md)：可観測性パイプラインの観点から見たClickHouse
- [Kubernetesストレージ](../core/04-storage.md) / [ストレージのセクション](../storage/README.md)
- [EKSストレージ パート1](../eks/04-eks-storage-part1.md)

## 参考資料

- [MongoDB Operatorの移行](https://github.com/mongodb/mongodb-kubernetes/blob/master/docs/migration/community-operator-migration.md)
- [CloudNativePG](https://cloudnative-pg.io/docs/)
- [ClickHouse Cloud](https://clickhouse.com/cloud)
- [Altinity ClickHouse Operator](https://github.com/Altinity/clickhouse-operator)
