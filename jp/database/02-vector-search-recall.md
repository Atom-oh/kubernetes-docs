# DynamoDBベクトル検索とS3 Vectorsの再現率、レイテンシー、コスト

> **re:Invent 2026シリーズ · 第20回**\
> **テスト環境**: ソウルリージョン、英語版Wikipediaの2,492記事から抽出した100,000件の文章、bge-m3（1,024次元）、コサイン距離、top 10\
> **測定日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

ANN検索の**Recall@10**（再現率@10）は、総当たり検索で得られる上位10件のうち、サービスが返す件数の割合です。同じ100,000件のベクトルを、[DynamoDBベクトル検索](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearch.html)と[S3 Vectors](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-best-practices.html)（`ENHANCED`）に読み込みました。これらは1つのデータセット、サイズ、モデル、リージョンでの結果であり、製品の優劣を示すものではありません。コストは**測定値ではなく計算による推定値**です。

## 1. 精度とレイテンシー（フィルターなし）

| | DynamoDB | S3 Vectors |
|---|---|---|
| 再現率、5,000件の文章クエリ | 99.94% | 96.77% |
| 再現率、人間による799件の質問（MIRACL） | 99.61% | 94.59% |
| 1位を取り逃した人間による質問 | 0 / 799 | 28 / 799 |
| レイテンシーの中央値 / p99 | 11 ms / 16.4 ms | 62 ms / 68.3 ms |

DynamoDBの数値は、**ベクトル数10,000件で構築し、その後100,000件まで増やした**インデックスから得られたものです。読み込み後に構築したインデックスでのフィルターなし検索は測定していません。S3 Vectorsが文章クエリに対して返した誤った結果は、すべて実際には11～20位でした。新たに追加した200件のうち、最初の検索でDynamoDBでは197件、S3 Vectorsでは200件が見つかりました（[DynamoDBのインデックス更新は結果整合性です](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html)）。

## 2. フィルタリング：インラインフィルターとパーティションキー

```mermaid
flowchart TD
    Q[SearchVectors + condition] --> F{Condition type}
    F -->|Partition key| P[Search within the partition]
    F -->|Inline filter| I[Keep matches while searching<br/>may return fewer than TopK]
```

一致するアイテムが100,000件中100件の場合、インラインフィルターは平均**6.8件**を返し、再現率は15.7%でした。エラーや警告はありませんでした。同じ条件をパーティションキーとして指定すると、すべて見つかりました。読み込み後に構築したインデックスで、一致するアイテムが5件の場合、1,000件のクエリのうち944件で**何も返されません**でした（1つのインデックス）。これはAWSのドキュメントや講演（一致するアイテムが最大TopK件まで返される）とは異なりますが、原因は特定できませんでした。

```python
import logging, boto3

log = logging.getLogger(__name__)
ddb = boto3.client("dynamodb", region_name="ap-northeast-2")
TABLE, GROUP, MATCHES = "articles", "g5", 5  # g5: 5 of 100,000 items
item = ddb.scan(TableName=TABLE, Limit=1)["Items"][0]  # used as the query vector
r = ddb.search_vectors(
    TableName=TABLE, IndexName="all", TopK=10,  # index with grp and topic as INLINE_FILTER
    SearchVector=item["emb"]["L"],
    SearchConditionExpression="grp = :g",
    ExpressionAttributeValues={":g": {"S": GROUP}},
    ReturnConsumedCapacity="TOTAL",
)
if len(r["SearchResults"]) < min(10, MATCHES):
    log.warning("short result: %s bytes",
                r["ConsumedCapacity"]["VectorSearchRequestBytes"])
```

選択性にかかわらず、インラインフィルターでの`VectorSearchRequestBytes`は約68.1～68.9 KBのままでした。一方、パーティションキー検索では、パーティションが小さいほど処理量が少なくなりました（25～65 KB。最小値はインデックスの構築ごとに異なりました）。処理バイト数が通常どおりなのに結果が少ない場合は、問題の兆候です。質問と無関係なトピックに絞ると、一致するアイテムが1,000件あっても再現率は49.4%でした。ランダムなパーティションでは、割合が1%以上なら約97～100%でした。S3 Vectorsでは指定件数が埋まりましたが、一致するアイテムが100件の場合の再現率は79.2%でした。

## 3. パーティションキーインデックスの作成

```python
ddb.update_table(
    TableName=TABLE,
    AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"},
                          {"AttributeName": "grp", "AttributeType": "S"}],
    VectorIndexUpdates=[{"Create": {
        "IndexName": "by-grp",
        "VectorAttribute": {"AttributeName": "emb"},
        "SearchSchema": [{"AttributeName": "grp", "SearchSchemaElementType": "HASH"}],
        "Projection": {"ProjectionType": "KEYS_ONLY"},
        "Dimensions": 1024,
        "DistanceFunction": "COSINE",
    }}],
)
# wait until IndexStatus == ACTIVE and Backfilling is false
```

- パーティションキーインデックスで検索できるのは**一度に1つのパーティション**です。全体検索には別のインデックスが必要です。キーのないアイテムは対象外になります。
- パーティションキーは[セキュリティ境界ではありません](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html)。テナントの分離はアプリケーション側で実施します。
- 次元数、距離関数、キー、フィルター、またはプロジェクションを変更するには、新しいインデックスが必要です。100,000件のバックフィルには、パーティションキーの場合は25分、フィルターの場合は17分かかりました。
- オンデマンドテーブルのみが対象です（[要件](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearch.Requirements.html)）。各パーティションキー値には、[検索1 GB/s、書き込み10 MB/sの上限](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchBestPractices.html)があります。検索には専用エンドポイントを使用します（[SDKが自動的にルーティングします](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html)）。エンドポイントは、アカウントベースの`<account-id>.search-ddb.<region>.amazonaws.com`とデュアルスタックの`search-dynamodb.<region>.api.aws`です。送信先を制限している場合は、使用するエンドポイントを許可する必要があります。

## 4. コスト（ソウルの料金を2026年12月26日に確認、推定値）

| ベクトル1,000,000件 | DynamoDB | S3 Vectors |
|---|---|---|
| 検索1,000,000回 | USD 0.17 | USD 11.72 |
| 月額ストレージ | USD 2.08 | USD 0.25 |
| 初回読み込み（S3は500件ずつ） | USD 5.57 | USD 0.84 |

月間検索回数の損益分岐点の推定値は、インデックスを先に作成した場合は約160,000回、埋め込みを先に読み込んだ場合は約230,000回、S3への移行後も埋め込みをDynamoDBに残す場合は約68,000回です。無料利用枠（25 GB）、テナントごとのインデックス、Standard-IAによって、損益分岐点は約14,000～950,000回の範囲で変わります。結果本文の読み取り料金は含まれていません。S3 Vectorsでは[PUTあたり最低128 KB](https://aws.amazon.com/s3/pricing/)が課金対象となるため、アイテムを1件ずつ書き込むと100万件あたりUSD 26.73かかります。[DynamoDBの料金](https://aws.amazon.com/dynamodb/pricing/)も参照してください。

## 5. 選択の目安

| 状況 | 選択肢 |
|---|---|
| テーブルをプロビジョンドのまま維持する必要がある | S3 Vectors、または埋め込み用の別のオンデマンドテーブル |
| 絞り込み条件が1つで、対象範囲が狭い（テナントなど） | DynamoDBのパーティションキーインデックス（測定したのは値6個の場合のみ） |
| 絞り込み条件が狭いが、キーとして指定できない | まずS3 Vectorsのフィルタリングを測定する |
| 損益分岐点を上回る検索回数、または1位の結果が重要 | DynamoDB |
| 大規模なストアで、検索頻度が低い | S3 Vectors |

## 6. 独自データで検証する

[`my_recall.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dynamodb-vector-search-recall/scripts)は、テーブル全体を読み込んで総当たり検索の結果を作成し、再現率を計算します（読み取りのみ。boto3 1.45.8以降、Python 3.10以降）。100,000件では約2 GBのメモリと50,792 RRUを使用しました。スコアはIDが一致するかどうかではなく、**真の10位以内の距離以下かどうか**で評価し、クエリ対象のアイテムは除外してください。本番テーブルでは負荷の低い時間帯に実行してください。このスクリプトはパーティションキーインデックス、ベクトル1,000,000件超、S3 Vectorsには対応していません。また、保存済みの200件を使ってクエリするため、実際の質問より簡単で、再現率が高く見える可能性があります。実際のクエリ埋め込みでもテストしてください。

## 制限事項

同時負荷、ベクトル1,000,000件以上での精度とレイテンシー、韓国語の埋め込み、数万件のパーティション、テナントごとのS3 Vectorsインデックスは測定していません。ここに記載したp50とp99のレイテンシーは、負荷の低いバッチでの値です。フィルター適用時、初回呼び出し時、新規アイテムに対するレイテンシーは、クライアントホストの負荷の影響を受けました。

## 参考資料

- [元記事（韓国語）](https://blog.atomai.click/dynamodb-vector-search-recall/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dynamodb-vector-search-recall)
- [クイズ](../quizzes/database/02-vector-search-recall-quiz.md)
