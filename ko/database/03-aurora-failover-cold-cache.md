# Aurora PostgreSQL 장애 조치 후 buffer cache와 Cluster Cache Management

> **re:Invent 2026 시리즈 · 22편**\
> **측정 환경**: 서울 리전, Aurora PostgreSQL 17.9, `db.r8g.large` writer·reader, 한 AZ, 주문 테이블 약 8 GB, open loop 3,000 req/s(읽기 95%)\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

Writer와 reader는 storage를 공유하지만 **buffer cache는 따로**입니다. Failover 뒤 쓰기가 곧 성공해도 새 writer의 cache가 비어 있으면 조회는 storage를 읽습니다. 따라서 훈련에서는 **쓰기 중단 시간**과 **지연이 평소로 돌아오는 시간**을 따로 재야 합니다. 진짜 장애와 AZ 간 failover는 시험하지 않았습니다.

Aurora MySQL은 [Aurora MySQL 수동·자동 Failover의 차이, Writer Endpoint 재접속과 Multi-AZ가 지켜 주는 범위](https://blog.atomai.click/aurora-mysql-failover/)를 다룬 글을 보세요.

## 1. Cluster Cache Management(CCM) 동작

```mermaid
sequenceDiagram
    participant W as Writer
    participant D as Designated reader
    D->>W: 보유 page 요약(Bloom filter)
    W->>D: 자주 쓴 page 주소(usage count 기준)
    D->>D: storage에서 읽어 cache 채움
```

[CCM](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/AuroraPostgreSQL.cluster-cache-mgmt.html)은 다음 writer가 될 reader 하나의 cache를 유지합니다. 문서의 조건은 writer의 promotion tier 0, **tier 0 reader 한 대**, writer와 같은 instance class·size입니다. Aurora Global Database에서는 지원 제한을 먼저 확인합니다.

```bash
aws rds modify-db-cluster-parameter-group --db-cluster-parameter-group-name my-cluster-params \
  --parameters ParameterName=apg_ccm_enabled,ParameterValue=1,ApplyMethod=immediate
for i in my-db-1 my-db-2; do
  aws rds modify-db-instance --db-instance-identifier $i --promotion-tier 0 --apply-immediately
done
```

## 2. 결과(조건마다 6회 중앙값)

| | CCM 끔 | CCM 켬 |
|---|---|---|
| 쓰기 중단 | 0.5초 | 0.7초 |
| p50 회복(평소 약 0.4 ms) | 118초(110~127) | 3.0초(2.5~3.5) |
| Table hit ratio 회복 | 210초 | 처음부터 |
| 명령 이후 실패 요청 | 11,018건 | 2,863건 |

- CCM 끔의 첫 10초 table hit ratio는 8%, p50은 1,017 ms(1초 넘게 대기한 요청은 실패로 제외)였습니다. Database 전체 hit ratio는 73%였으므로 **table 단위**(`pg_statio_user_tables`)로 감시합니다.
- 조회 하나가 page 8개를 읽으면 전부 hit할 확률은 h⁸이라, p50이 돌아오려면 h ≈ 91.7%가 필요합니다. 실측 회복 시점의 hit ratio 91~94%와 맞습니다.
- CCM에 유리한 조건입니다(데이터가 cache에 들어가고 자주 쓴 page로 준비).

## 3. 켜져 있어도 채우지 않는 경우

Reader의 `shared_buffers`가 writer보다 0.1~0.15% 작을 때, 7번 중 6번은 채우지 않았습니다. 이때 `aurora_ccm_status()`로 계산한 warm 비율은 **100%**를 보인 경우가 있습니다. Reader에서 직접 확인합니다.

```sql
SHOW shared_buffers;  -- writer와 reader에서 비교
SELECT c.relname, count(*) AS pages,
       round(100.0 * count(*) / greatest(c.relpages, 1), 1) AS percent_of_table
FROM pg_buffercache b JOIN pg_class c ON b.relfilenode = pg_relation_filenode(c.oid)
 AND b.reldatabase = (SELECT oid FROM pg_database WHERE datname = current_database())
WHERE c.relkind IN ('r','i','m')
GROUP BY c.relname, c.relpages ORDER BY pages DESC LIMIT 10;
```

Reader는 read-only이므로 writer에서 먼저 `CREATE EXTENSION pg_buffercache`를 한 번 실행해야 합니다. SQL은 전체 cache를 훑으므로 한가할 때 실행합니다. CCM이 꺼져 있으면 `aurora_ccm_status()`는 오류를 내므로 감시에서 0으로 바꾸지 않습니다.

## 4. Reader가 다른 부하를 처리하는 경우

| Failover 직전 reader(3,000 req/s) | CCM 끔·같은 table(3회) | CCM 켬·다른 table(4회) |
|---|---|---|
| Orders page 보유율 | 97% | 73% |
| p50 회복 | 3.6초 | 116초 |
| 실패 요청 | 1,450건 | 4,276건 |

같은 table을 읽던 reader는 CCM 없이도 이미 warm했습니다. 다른 table을 읽던 reader(두 table 합 16 GB > cache 약 10 GB)에서는 CCM을 켜도 회복 시간이 거의 줄지 않았습니다(CCM 끔·다른 table 조건은 재지 않아 기여도는 알 수 없음). 문서는 designated reader에 부하를 주지 않도록 권합니다.

## 5. 회복 시간 어림

Writer에서 table의 `heap_blks_hit + heap_blks_read` 증가율 r(page/s)과 자주 읽는 page 수 N을 구합니다.

- Hit ratio 99%까지 ≈ 4.6 × N ÷ r(95%까지는 3.0). 이 실험은 207초 계산, 210초 실측.
- p50까지 ≈ ln(1 ÷ (1 − 0.5^(1/k))) × N ÷ r (k: 조회당 page 수). k=8에서 112초 계산, 118초 실측.

균등 접근을 가정한 한 부하의 검증이며, 이미 일부 warm한 reader에는 맞지 않았습니다(53초 계산, 116초 실측).

## 6. 판단과 훈련

- 전용 standby reader가 이미 있으면 CCM을 켤 근거가 충분합니다. 새로 두면 `db.r8g.large` I/O-Optimized 월 약 USD 316입니다(2026-12-26 단가). Aurora Standard는 reader가 cache를 채우는 storage 읽기가 과금됩니다([요금](https://aws.amazon.com/rds/aurora/pricing/)).
- 시험 환경에서 `aws rds failover-db-cluster`를 실행하고 쓰기 성공, p50, 실패 요청, table hit ratio를 함께 기록합니다. Cluster endpoint는 직접 접속보다 늦을 수 있습니다(12회 중 7회 0.1초 이상).
- CCM은 Aurora PostgreSQL 기능입니다. Aurora MySQL의 failover 설정에는 적용하지 않습니다.

## 한계

한 AZ, `db.r8g.large`, cache에 들어가는 데이터, 균등 접근, 연결 64개로만 측정했습니다. reader 여러 대, cache보다 큰 데이터, 실제 장애, 다른 엔진 버전은 확인하지 않았습니다.

## 참고 자료

- [원문](https://blog.atomai.click/aurora-failover-cold-cache/) · [script와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/aurora-cold-cache)

- [CCM 권장 가이드](https://docs.aws.amazon.com/prescriptive-guidance/latest/ccm-and-qpm-aurora-postgresql/cluster-cache-management.html) · [pg_buffercache](https://www.postgresql.org/docs/17/pgbuffercache.html)
- [퀴즈](../quizzes/database/03-aurora-failover-cold-cache-quiz.md)
