# DynamoDB 벡터 검색과 S3 Vectors의 recall·지연·비용 비교

> **re:Invent 2026 시리즈 · 20편**\
> **측정 환경**: 서울 리전, 영어 위키백과 2,492개 문서의 문단 10만 개, bge-m3(1,024차원), 코사인 거리, top 10\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

ANN 검색의 **recall@10**은 전부 비교해 만든 정답 10개 가운데 서비스가 찾은 비율입니다. 같은 10만 벡터를 [DynamoDB 벡터 검색](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearch.html)과 [S3 Vectors](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-best-practices.html)(`ENHANCED`)에 넣고 쟀습니다. 결과는 데이터·크기·모델·리전 하나의 값이며 제품 순위가 아닙니다. 비용은 **측정이 아니라 계산·추정**입니다.

## 1. 정확도와 지연(조건 없음)

| | DynamoDB | S3 Vectors |
|---|---|---|
| recall, 문단 질문 5,000개 | 99.94% | 96.77% |
| recall, 사람 질문 799개(MIRACL) | 99.61% | 94.59% |
| 1위를 놓친 사람 질문 | 0 / 799 | 28 / 799 |
| 지연 중앙값 / p99 | 11 ms / 16.4 ms | 62 ms / 68.3 ms |

DynamoDB 값은 **1만 벡터일 때 만든 인덱스를 10만으로 키운 상태**입니다. 데이터를 다 넣은 뒤 만든 인덱스로는 조건 없는 검색을 재지 않았습니다. S3 Vectors가 문단 질문에서 잘못 넣은 결과는 모두 실제 11~20위였습니다. 새로 쓴 항목은 200개 중 DynamoDB 197개, S3 Vectors 200개가 첫 검색에 보였습니다([DynamoDB의 인덱스 반영은 eventually consistent](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html)).

## 2. 조건 검색: 인라인 필터와 파티션 키

```mermaid
flowchart TD
    Q[SearchVectors + 조건] --> F{조건 유형}
    F -->|파티션 키| P[해당 파티션 안에서 탐색]
    F -->|인라인 필터| I[탐색 중 조건 일치만 선택<br/>결과가 TopK보다 적을 수 있음]
```

조건에 맞는 항목이 100개(10만 중)일 때 인라인 필터는 평균 **6.8개**만 반환했고 recall은 15.7%였습니다. 오류나 경고가 없습니다. 같은 조건을 파티션 키로 두자 모두 찾았습니다. 5개일 때 데이터를 넣은 뒤 만든 인덱스는 1,000개 질문 중 944개가 **빈 결과**였습니다(인덱스 1개로 측정). AWS 문서·발표의 설명(필터에 맞는 항목을 TopK까지 반환)과 다른 관측이며 원인은 확인하지 못했습니다.

```python
import logging, boto3

log = logging.getLogger(__name__)
ddb = boto3.client("dynamodb", region_name="ap-northeast-2")
TABLE, GROUP, MATCHES = "articles", "g5", 5  # g5: 10만 개 중 5개 항목
item = ddb.scan(TableName=TABLE, Limit=1)["Items"][0]  # 질문 벡터로 사용
r = ddb.search_vectors(
    TableName=TABLE, IndexName="all", TopK=10,  # grp, topic을 INLINE_FILTER로 둔 인덱스
    SearchVector=item["emb"]["L"],
    SearchConditionExpression="grp = :g",
    ExpressionAttributeValues={":g": {"S": GROUP}},
    ReturnConsumedCapacity="TOTAL",
)
if len(r["SearchResults"]) < min(10, MATCHES):
    log.warning("short result: %s bytes",
                r["ConsumedCapacity"]["VectorSearchRequestBytes"])
```

`VectorSearchRequestBytes`는 인라인 필터에서 selectivity와 무관하게 약 68.1~68.9 KB였고, 파티션 키에서는 파티션이 작을수록 줄었습니다(25~65 KB, 가장 작은 값은 인덱스마다 달랐습니다). 결과 개수가 부족한데 처리한 byte(`VectorSearchRequestBytes`)가 평소와 같으면 이 현상을 의심합니다. 질문과 먼 주제로 필터링하면 조건 일치가 1,000개여도 recall이 49.4%였습니다. 무작위 분할 조건(1% 이상)에서는 약 97~100%였습니다. S3 Vectors는 개수는 채웠지만 100개 조건에서 recall 79.2%였습니다.

## 3. 파티션 키 인덱스 생성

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
# IndexStatus == ACTIVE 이고 Backfilling이 false가 될 때까지 대기
```

- 파티션 키 인덱스는 **한 번에 한 파티션**만 검색합니다. 전체 검색이 필요하면 인덱스가 하나 더 필요합니다. 키 값이 없는 항목은 인덱스에서 빠집니다.
- 파티션 키는 [보안 경계가 아닙니다](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html). 테넌트 격리는 애플리케이션 책임입니다.
- 차원·거리·키·필터·projection 변경은 재생성이 필요합니다. 10만 개 backfill은 파티션 키 인덱스 25분, 필터 인덱스 17분이었습니다.
- On-demand 테이블에서만 지원합니다([요구 사항](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearch.Requirements.html)). [파티션 키 값마다 검색 1 GB/s·쓰기 10 MB/s](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchBestPractices.html) 한도가 있고, 검색은 전용 endpoint를 사용합니다([SDK가 자동으로 연결](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html)). 계정 기반 `<account-id>.search-ddb.<region>.amazonaws.com`과 dual-stack `search-dynamodb.<region>.api.aws` 두 가지이며, egress를 제한한 환경은 사용하는 endpoint를 허용해야 합니다.

## 4. 비용(서울 단가, 2026-12-26 확인, 추정)

| 벡터 100만 개 | DynamoDB | S3 Vectors |
|---|---|---|
| 검색 100만 회 | USD 0.17 | USD 11.72 |
| 월 보관 | USD 2.08 | USD 0.25 |
| 최초 적재(S3는 500개씩) | USD 5.57 | USD 0.84 |

월 검색 손익분기: 인덱스를 먼저 만든 경우 약 16만 회, 임베딩을 먼저 넣은 경우 23만 회, S3로 옮기고도 DynamoDB 임베딩을 남기면 6.8만 회(추정). 조건(25 GB 무료 구간, 테넌트별 인덱스, Standard-IA)에 따라 약 1.4만~95만 회까지 달라집니다. 위 금액에는 결과 본문을 읽는 비용이 없습니다. S3 Vectors는 [PUT 요청당 최소 128 KB](https://aws.amazon.com/s3/pricing/)로 과금하므로 1건씩 쓰면 100만 개에 USD 26.73입니다. 단가는 [DynamoDB pricing](https://aws.amazon.com/dynamodb/pricing/)에서 확인합니다.

## 5. 선택

| 상황 | 선택 |
|---|---|
| Provisioned 테이블 고정 | S3 Vectors 또는 임베딩 전용 on-demand 테이블 |
| 좁은 단일 조건(tenant 등) | DynamoDB 파티션 키 인덱스(값 6종류로만 측정) |
| 파티션 키로 만들 수 없는 좁은 조건 | S3 Vectors 필터부터 측정 |
| 검색이 손익분기보다 많거나 1위 누락이 중요 | DynamoDB |
| 많이 보관하고 가끔 검색 | S3 Vectors |

## 6. 자기 데이터로 검증

원문의 [`my_recall.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dynamodb-vector-search-recall/scripts)는 테이블을 전부 읽어 brute-force 정답을 만들고 recall을 계산합니다(읽기 전용, boto3 1.45.8 이상·Python 3.10 이상). 10만 개에서 약 2 GB 메모리, 50,792 RRU를 썼습니다. 정답은 ID 일치가 아니라 **진짜 10번째 거리 이내**로 채점하고, 질문 자신은 제외합니다. 운영 테이블에서는 한가한 시간에 실행합니다. 이 script는 파티션 키 인덱스, 100만 개를 넘는 벡터, S3 Vectors를 지원하지 않습니다. 또 저장된 항목 200개를 질문으로 쓰므로 실제 질문보다 쉬워 recall이 높게 나올 수 있습니다. 실제 질문의 임베딩으로도 확인합니다.

## 한계

동시 부하, 100만 개 이상의 정확도·지연, 한국어 임베딩, 고객 수만 명 규모의 파티션, S3 Vectors 테넌트별 인덱스의 정확도는 재지 않았습니다. 본문의 p50·p99 지연은 부하가 없는 batch의 값입니다. Filter·첫 호출·새 항목 지연은 측정 서버 부하의 영향을 받았습니다.

## 참고 자료

- [원문](https://blog.atomai.click/dynamodb-vector-search-recall/) · [script와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dynamodb-vector-search-recall)
- [퀴즈](../quizzes/database/02-vector-search-recall-quiz.md)
