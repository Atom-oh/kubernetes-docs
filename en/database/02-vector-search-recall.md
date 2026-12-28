# Recall, Latency and Cost of DynamoDB Vector Search and S3 Vectors

> **re:Invent 2026 Series · Part 20**\
> **Test environment**: Seoul Region, 100,000 passages from 2,492 English Wikipedia articles, bge-m3 (1,024 dimensions), cosine distance, top 10\
> **Measured**: December 26, 2026\
> **Last Updated**: December 28, 2026

**Recall@10** for ANN search is the share of the brute-force top 10 that the service returns. The same 100,000 vectors were loaded into [DynamoDB vector search](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearch.html) and [S3 Vectors](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-best-practices.html) (`ENHANCED`). These are results for one dataset, size, model and Region, not a product ranking. Costs are **calculated estimates, not measurements**.

## 1. Accuracy and latency (no filter)

| | DynamoDB | S3 Vectors |
|---|---|---|
| Recall, 5,000 passage queries | 99.94% | 96.77% |
| Recall, 799 human questions (MIRACL) | 99.61% | 94.59% |
| Human questions that missed rank 1 | 0 / 799 | 28 / 799 |
| Latency median / p99 | 11 ms / 16.4 ms | 62 ms / 68.3 ms |

The DynamoDB numbers come from an index **built at 10,000 vectors and grown to 100,000**; unfiltered search was not measured on an index built after loading. All wrong results S3 Vectors returned for passage queries were truly ranked 11–20. Of 200 new items, the first search showed 197 in DynamoDB and 200 in S3 Vectors ([DynamoDB index updates are eventual](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html)).

## 2. Filtering: inline filter versus partition key

```mermaid
flowchart TD
    Q[SearchVectors + condition] --> F{Condition type}
    F -->|Partition key| P[Search within the partition]
    F -->|Inline filter| I[Keep matches while searching<br/>may return fewer than TopK]
```

With 100 matching items out of 100,000, the inline filter returned **6.8 items** on average with 15.7% recall, without error or warning. The same condition as a partition key found them all. With 5 matching items, on an index built after loading, 944 of 1,000 queries returned **nothing** (one index). This differs from AWS documentation and talks (matching items returned up to TopK); the cause was not determined.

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

`VectorSearchRequestBytes` stayed at about 68.1–68.9 KB for inline filters regardless of selectivity, while partition-key searches processed less for smaller partitions (25–65 KB; the smallest differed between index builds). A short result with normal processed bytes is the symptom. Filtering to a topic unrelated to the question gave 49.4% recall even with 1,000 matches; random partitions of 1% or more gave about 97–100%. S3 Vectors filled the count but had 79.2% recall at 100 matches.

## 3. Creating a partition-key index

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

- A partition-key index searches **one partition at a time**; global search needs another index. Items lacking the key are left out.
- The partition key is [not a security boundary](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html); the application enforces tenant isolation.
- Changing dimensions, distance, key, filters or projection requires a new index. Backfilling 100,000 items took 25 minutes (partition key) and 17 minutes (filter).
- On-demand tables only ([requirements](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearch.Requirements.html)). Each partition key value is limited to [1 GB/s search and 10 MB/s write](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchBestPractices.html), and search uses dedicated endpoints ([SDKs route to them automatically](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html)): account-based `<account-id>.search-ddb.<region>.amazonaws.com` and dual-stack `search-dynamodb.<region>.api.aws`. Restricted egress must allow the one you use.

## 4. Cost (Seoul prices checked December 26, 2026; estimated)

| 1 million vectors | DynamoDB | S3 Vectors |
|---|---|---|
| 1 million searches | USD 0.17 | USD 11.72 |
| Monthly storage | USD 2.08 | USD 0.25 |
| Initial load (S3 in batches of 500) | USD 5.57 | USD 0.84 |

Estimated monthly search break-even: about 160,000 if the index is created first, 230,000 if embeddings were loaded first, 68,000 if embeddings stay in DynamoDB after moving to S3. Free tier (25 GB), per-tenant indexes and Standard-IA shift it between about 14,000 and 950,000. Reading result bodies is excluded. S3 Vectors bills a [128 KB minimum per PUT](https://aws.amazon.com/s3/pricing/), so single-item writes cost USD 26.73 per million. See [DynamoDB pricing](https://aws.amazon.com/dynamodb/pricing/).

## 5. Choosing

| Situation | Choose |
|---|---|
| Table must stay provisioned | S3 Vectors, or a separate on-demand table for embeddings |
| Narrow single condition (tenant) | DynamoDB partition-key index (measured with 6 values only) |
| Narrow condition not expressible as a key | Measure S3 Vectors filtering first |
| More searches than break-even, or rank 1 matters | DynamoDB |
| Large store, rare search | S3 Vectors |

## 6. Verify with your own data

[`my_recall.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dynamodb-vector-search-recall/scripts) reads the whole table to build brute-force answers and computes recall (read only; boto3 1.45.8+, Python 3.10+). At 100,000 items it used about 2 GB of memory and 50,792 RRUs. Score by **distance no worse than the true 10th**, not ID equality, and exclude the query item. Run it off-peak on production tables. The script does not support partition-key indexes, more than 1 million vectors, or S3 Vectors. It also queries with 200 stored items, which are easier than real questions, so recall can look optimistic; also test with real query embeddings.

## Limits

Concurrent load, accuracy and latency at 1 million vectors or more, Korean embeddings, tens of thousands of partitions and per-tenant S3 Vectors indexes were not measured. The p50 and p99 latencies quoted here come from quiet batches; filtered, first-call and new-item latencies were affected by load on the client host.

## References

- [Source article (Korean)](https://blog.atomai.click/dynamodb-vector-search-recall/) · [Scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dynamodb-vector-search-recall)
- [Quiz](../quizzes/database/02-vector-search-recall-quiz.md)
