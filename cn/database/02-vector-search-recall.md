# DynamoDB 向量搜索与 S3 Vectors 的召回率、延迟和成本

> **re:Invent 2026 系列 · 第 20 篇**\
> **测试环境**：首尔区域，来自 2,492 篇英文维基百科文章的 100,000 个段落，bge-m3（1,024 维），余弦距离，Top 10\
> **测量时间**：2026 年 12 月 26 日\
> **最后更新**：2026 年 12 月 28 日

ANN 搜索的 **Recall@10（召回率@10）**，是服务返回的结果中属于暴力搜索 Top 10 的比例。同一批 100,000 个向量分别加载到 [DynamoDB 向量搜索](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearch.html) 和 [S3 Vectors](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-best-practices.html)（`ENHANCED`）中。这些结果仅适用于一个数据集、规模、模型和区域，不能用于产品排名。成本是**计算得出的估算值，并非测量结果**。

## 1. 准确率与延迟（无筛选条件）

| | DynamoDB | S3 Vectors |
|---|---|---|
| 召回率，5,000 个段落查询 | 99.94% | 96.77% |
| 召回率，799 个真实问题（MIRACL） | 99.61% | 94.59% |
| 未命中排名第 1 的真实问题数 | 0 / 799 | 28 / 799 |
| 延迟中位数 / p99 | 11 ms / 16.4 ms | 62 ms / 68.3 ms |

DynamoDB 的数据来自一个**在 10,000 个向量时构建、随后增长到 100,000 个向量的索引**；未测量在加载完成后才构建的索引进行无筛选搜索时的表现。S3 Vectors 对段落查询返回的所有错误结果，实际排名都在第 11–20 位。新增 200 个项目后，首次搜索在 DynamoDB 中显示了 197 个，在 S3 Vectors 中显示了 200 个（[DynamoDB 索引更新具有最终一致性](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html)）。

## 2. 筛选：内联筛选条件与分区键

```mermaid
flowchart TD
    Q[SearchVectors + condition] --> F{Condition type}
    F -->|Partition key| P[Search within the partition]
    F -->|Inline filter| I[Keep matches while searching<br/>may return fewer than TopK]
```

在 100,000 个项目中有 100 个符合条件的项目时，内联筛选平均返回 **6.8 个项目**，召回率为 15.7%，且没有报错或警告。将同一条件用作分区键，则能找到全部项目。在 5 个项目符合条件的情况下，对于加载完成后才构建的索引，1,000 次查询中有 944 次**没有返回任何结果**（单个索引）。这与 AWS 文档和演讲中的描述（返回符合条件的项目，最多达到 TopK）不同；原因尚未确定。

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

使用内联筛选时，`VectorSearchRequestBytes` 始终约为 68.1–68.9 KB，不受筛选选择性影响；而分区较小时，分区键搜索处理的数据更少（25–65 KB；不同索引构建下，最小值有所不同）。结果数量不足、但处理字节数正常，就是问题的表现。筛选出与问题无关的主题时，即使有 1,000 个匹配项，召回率也只有 49.4%；随机分区的比例达到 1% 或更高时，召回率约为 97–100%。S3 Vectors 虽然返回了足够数量的结果，但在 100 个匹配项时召回率为 79.2%。

## 3. 创建分区键索引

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

- 分区键索引**每次只能搜索一个分区**；全局搜索需要另一个索引。缺少该键的项目会被排除。
- 分区键[不是安全边界](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html)；租户隔离由应用程序负责执行。
- 更改维度、距离度量、键、筛选条件或投影都需要新建索引。对 100,000 个项目进行回填，分区键索引耗时 25 分钟，筛选索引耗时 17 分钟。
- 仅支持按需表（[要求](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearch.Requirements.html)）。每个分区键值的上限为[搜索 1 GB/s、写入 10 MB/s](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchBestPractices.html)，搜索使用专用端点（[SDK 会自动将请求路由到这些端点](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html)）：基于账户的 `<account-id>.search-ddb.<region>.amazonaws.com`，以及双栈端点 `search-dynamodb.<region>.api.aws`。受限的出站流量必须允许访问你使用的端点。

## 4. 成本（2026 年 12 月 26 日核对的首尔价格；估算值）

| 1 百万个向量 | DynamoDB | S3 Vectors |
|---|---|---|
| 1 百万次搜索 | USD 0.17 | USD 11.72 |
| 月度存储 | USD 2.08 | USD 0.25 |
| 初始加载（S3 每批 500 个） | USD 5.57 | USD 0.84 |

估算的月度搜索盈亏平衡点：若先创建索引，约为 160,000 次；若先加载嵌入向量，约为 230,000 次；若迁移到 S3 后仍将嵌入向量保留在 DynamoDB 中，约为 68,000 次。免费套餐（25 GB）、按租户创建索引以及 Standard-IA 会使该数值在约 14,000 到 950,000 之间变化。不包括读取结果正文的费用。S3 Vectors 对每次 PUT 按[最低 128 KB 计费](https://aws.amazon.com/s3/pricing/)，因此每百万次单项目写入的成本为 USD 26.73。请参阅 [DynamoDB 定价](https://aws.amazon.com/dynamodb/pricing/)。

## 5. 如何选择

| 情况 | 选择 |
|---|---|
| 表必须保持预置容量 | S3 Vectors，或为嵌入向量单独使用按需表 |
| 单一且范围较窄的条件（租户） | DynamoDB 分区键索引（仅对 6 个值进行了测量） |
| 范围较窄、无法表示为键的条件 | 先测量 S3 Vectors 筛选效果 |
| 搜索次数超过盈亏平衡点，或排名第 1 很重要 | DynamoDB |
| 大型存储、搜索不频繁 | S3 Vectors |

## 6. 使用自己的数据进行验证

[`my_recall.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dynamodb-vector-search-recall/scripts) 会读取整张表来生成暴力搜索答案并计算召回率（只读；boto3 1.45.8+，Python 3.10+）。处理 100,000 个项目时，它使用约 2 GB 内存和 50,792 个 RRU。评分时，应根据**距离不劣于真实 Top 10 中第 10 个结果**来判断，而不是要求 ID 相同，并排除查询项目本身。请在生产表的非高峰时段运行。该脚本不支持分区键索引、超过 100 万个向量或 S3 Vectors。它还使用存储的 200 个项目进行查询，这比真实问题更简单，因此召回率可能显得偏高；也请使用真实查询嵌入向量进行测试。

## 限制

未测量并发负载、100 万个及以上向量时的准确率和延迟、韩语嵌入向量、数万个分区，以及按租户创建 S3 Vectors 索引的情况。此处给出的 p50 和 p99 延迟来自空闲时段的批量测试；筛选后的延迟、首次调用延迟和新项目延迟都受到客户端主机负载的影响。

## 参考资料

- [原文（韩语）](https://blog.atomai.click/dynamodb-vector-search-recall/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dynamodb-vector-search-recall)
- [测验](../quizzes/database/02-vector-search-recall-quiz.md)
