# EBS Multi-AZ 볼륨을 이용한 EC2 자체 운영 DB의 장애 전환

> **re:Invent 2026 시리즈 · 19편**\
> **측정 환경**: 서울 리전(2a·2b), `r8g.xlarge`, data volume gp3 300 GiB·6,000 IOPS·150 MB/s, MySQL 8.4.11, PostgreSQL 17.11\
> **자료 기준**: 공식 문서 2026년 12월 4일\
> **마지막 업데이트**: 2026년 12월 28일

[EBS Multi-AZ volume](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-multi-az-volumes.html)은 block 쓰기를 다른 AZ에 동기 복제합니다. 이 문서는 EC2 위의 MySQL·PostgreSQL에서 **S**(단일 instance + snapshot), **M**(Multi-AZ volume + standby instance), **R**(DB 동기 복제, 참조선)을 비교합니다. RTO는 client가 응답받은 쓰기 사이의 가장 긴 간격입니다. 실제 AZ 장애는 재현하지 않았습니다. EKS의 StatefulSet·CSI 구성은 다루지 않습니다.

## 1. 동작

```mermaid
flowchart LR
    P[Primary EC2<br/>AZ a] --> V[(Multi-AZ volume<br/>active a / standby b)]
    W[Watchdog on standby] -->|FailoverVolumes| V
    V --> S[Standby EC2 AZ b:<br/>mount → crash recovery → DNS]
```

- **EBS는 자동 전환하지 않습니다.** `FailoverVolumes`를 누가 언제 부를지 직접 만듭니다.
- Standby 쪽 instance에는 같은 volume ID를 미리 attach할 수 있지만 읽기는 `Remote I/O error`입니다. 전환 뒤 DB는 **crash recovery**부터 시작합니다.
- R의 MySQL은 `rpl_semi_sync_source_timeout`을 사실상 무한(4294967295 ms)으로 두어 비동기 강등을 막았습니다. 기본 10초면 유실 0을 보장하지 못합니다.

## 2. 비계획 장애(각 3회, primary를 OS 종료 없이 정지)

| 구성 | MySQL RTO 중앙값(범위) | PostgreSQL |
|---|---|---|
| R: replica 승격 | 9.3초 (9.3~9.3) | 10.4초 (9.3~10.4) |
| M: watchdog | 124.3초 (117.9~154.6) | 78.1초 (77.3~78.9) |
| M: EventBridge·Lambda(1회) | 117.1초 | 74.4초 |
| S: 같은 instance 재시작 | 142.2초 (129.0~188.8) | 89.7초 (87.0~95.0) |

S는 script가 바로 재시작했으므로 RTO에 감지 시간이 0입니다. 세 구성 모두 응답받은 쓰기를 잃지 않았습니다(실행마다 in-flight 1건은 결과 불명이므로 ledger에서 확인). M의 RTO는 **10여 초의 고정 비용 + 남은 redo·WAL에 비례하는 crash recovery**입니다.

| M 구간(초) | PostgreSQL | MySQL |
|---|---|---|
| 감지 / 볼륨 전환·standby 장치 읽기 | 2.7 / 2.4 | 2.8 / 2.5 |
| File system journal | 0.2 | 15.6 |
| Redo·WAL replay | 25.5 | 95.7 |
| 복구 종료 checkpoint | 40.3 | — |
| DNS·재연결 | 6.9 | 7.7 |

- 남은 redo는 MySQL 432~540 MB, PostgreSQL WAL 2.0~2.2 GB였습니다. `max_wal_size`, `checkpoint_timeout`, `innodb_redo_log_capacity`를 키우면 M·S의 최악 RTO도 늘어납니다. 복구 종료 checkpoint는 volume IOPS에 묶였습니다.
- S의 `StartInstances`가 한 번 `InsufficientInstanceCapacity`로 거부됐습니다.
- S가 AZ를 잃어 snapshot을 복원하면 data는 `CreateSnapshot` **호출 시점** 기준이었고 생성에 16~32분이 걸려 그만큼 유실됐습니다. AZ를 잃은 뒤 쓰기 재개까지는 PostgreSQL 기준 194~275초였습니다. 복원 뒤 지연 로딩이 있습니다([초기화 속도](https://docs.aws.amazon.com/ebs/latest/userguide/initalize-volume.html) 지정 가능).

## 3. 평상시 비용

| fio(DB 정지) | 단일 AZ | Multi-AZ |
|---|---|---|
| 4 KiB write + fsync, QD1(회/초) | 559 | 325(−42%) |
| 16 KiB write, QD16 IOPS | 6,100 | 6,091 |

AZ 간 ping 1.17 ms. S(단일 AZ) 대비 MySQL `oltp_write_only` TPS는 16 thread에서 M −25%, R −11%(64 thread M −11%), PostgreSQL pgbench 16 thread는 M −7%, R −38%였습니다(PostgreSQL 1 thread는 원인 미상의 역전이 있어 제외). **자기 workload로 측정하세요.**

서울 가격(2026-12-04 조회): 위 volume은 단일 AZ 월 USD 45.60, Multi-AZ USD 91.20([pricing](https://aws.amazon.com/ebs/pricing/)). [TRIM](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-trim.html)과 Adaptive Volumes(gp3a·io2a)는 Multi-AZ에서 쓸 수 없습니다.

## 4. 계획 작업

Multi-AZ volume이 붙은 instance는 `ModifyInstanceAttribute`로 type을 바꿀 수 없습니다. 다른 spec의 standby로 volume째 옮기는 방식의 write 공백:

| 작업 | M(이동) | S(제자리) |
|---|---|---|
| Type 변경(2회) | 13~26초 | 28~47초 |
| Minor upgrade(1회) | MySQL 30.5, PostgreSQL 18.8초 | 19.6, 4.8초 |
| Rollback(1회) | 20.5, 16.5초 | 16.7, 7.9초 |

M의 upgrade 이점은 속도가 아니라 **손대지 않은 원래 instance**로의 rollback입니다([MySQL downgrade](https://dev.mysql.com/doc/refman/8.4/en/downgrading.html), [PostgreSQL versioning](https://www.postgresql.org/support/versioning/); major upgrade에는 해당 없음). 정지 전에 `CHECKPOINT`(PostgreSQL)나 `innodb_max_dirty_pages_pct=0`(MySQL)으로 dirty page를 먼저 비웁니다(PostgreSQL 종료 checkpoint 67초 → 정지 1.6~10.7초).

## 5. 감지와 fencing

- **TCP 연결 확인은 부족합니다.** PostgreSQL은 종료 checkpoint 중 `57P03`으로 거절하면서 listen합니다. StartupMessage를 보내 인증 요청(`R`)을 확인하도록 바꾸자 감지가 33초 → 2.5초였습니다.
- `StopInstances`의 `Force`만으로는 정상 OS 종료를 시도합니다. 장애 시험에는 [`SkipOsShutdown`](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-stop-methods.html)을 씁니다.
- Watchdog은 3회 연속 실패 뒤 **다른 host의 witness**에 확인합니다. 운영에서는 세 번째 AZ에 둡니다. 계획 작업 중에는 watchdog과 Lambda 경로를 끕니다.

```python
def maz_failover(ec2, instance_id, source_az, retry_s=60):
    # source_az는 primary의 원래 AZ를 설정값으로 고정한다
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

`SourceActiveAvailabilityZone`을 매번 `DescribeVolumes`로 읽어 넣으면 **이미 넘어간 volume을 되돌립니다.** Instance ID 지정은 붙은 Multi-AZ volume 전체를 crash-consistent하게 넘깁니다.

- 백업 경로: EC2 state-change event → Lambda → `FailoverVolumes` → SSM Run Command. Status check 실패만 있는 장애를 위해 `StatusCheckFailed` alarm도 연결합니다(미측정, 느림).

```json
{"source": ["aws.ec2"], "detail-type": ["EC2 Instance State-change Notification"],
 "detail": {"instance-id": ["<instance-id>"], "state": ["stopping", "stopped", "shutting-down"]}}
```

- `EBS Failover Notification`(`completed`/`stalled`)은 사후 처리에 씁니다.
- **Fencing**: 오판 전환 시 옛 primary의 I/O는 NVMe 오류(`sc 0x82`)로 실패해 data 분기는 없었습니다. 그러나 **연결은 끊기지 않아** PostgreSQL probe는 300초 대기했습니다. Client query timeout을 두고 옛 node의 DB를 정지합니다.
- DNS는 TTL 1초 record를 `UPSERT`합니다. 새 이름은 client보다 먼저 만듭니다(SOA negative cache 기본 900초).

Standby role에는 해당 tag의 volume·instance에 대한 `ec2:FailoverVolumes`, 상태를 읽는 `ec2:DescribeVolumes`, record 이름으로 제한한 `route53:ChangeResourceRecordSets`가 필요합니다.

## 6. 재이중화

M은 host 장애 뒤 3.2~5.3초에 `in-sync`·`ready`였습니다. R은 옛 primary를 다시 시작한 때부터 동기 연결까지 MySQL 121~468초, PostgreSQL 141~319초(`pg_rewind`)였습니다(M과 기준이 다름). MySQL `AFTER_SYNC`는 errant GTID가 남을 수 있어 2/4회 clone으로 전체 복사했습니다. 승격 전 `WAIT_FOR_EXECUTED_GTID_SET()`이 timeout이면 **1을 반환**하므로 반환값을 확인합니다. 적용 지연이 곧 R의 RTO 하한이며(한 번은 승격 447초), 재합류 시 `rpl_semi_sync_source_enabled`를 먼저 끕니다.

## 7. 선택 기준

| 상황 | 권장 |
|---|---|
| Hot standby 운영 중 / RTO 1분 이내 | R |
| 복제 없는 단일 DB, AZ 손실에도 data 보존 | M(AZ 장애는 미재현) |
| 잦은 instance type 변경 | M |
| Minor upgrade 중심 | S로도 충분 |
| Commit latency에 민감한 쓰기 위주 | S |

## AZ 장애에서 달라지는 점(문서 기준, 미재현)

- Witness가 primary AZ에 있으면 전환하지 않습니다.
- 옛 AZ 불능이면 `out-of-sync`가 되고 I/O가 보통 최대 60초 멈출 수 있습니다.
- Standby AZ를 `ModifyVolume`으로 바꾸면 처음부터 복제(첫 1 TiB 최대 6시간)하며 그동안 `FailoverNotAllowed`입니다. Attach된 standby instance는 먼저 분리하거나 `ForceDetachStandby`를 씁니다.

## 참고 자료

- [원문: EBS Multi-AZ 볼륨 장애·업그레이드 실측](https://blog.atomai.click/ebs-multi-az-db-failover/) · [전환 code, IAM 정책, 측정 요약](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ebs-multi-az-db-failover)
- [EBS gp2/gp3 benchmark](./01-ebs-gp2-gp3-benchmark.md) · [퀴즈](../quizzes/storage/03-ebs-multi-az-db-failover-quiz.md)
