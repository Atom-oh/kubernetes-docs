# S3와 DynamoDB 기반의 chunk 단위 파일 저장

> **re:Invent 2026 시리즈 · 33편**\
> **측정 환경**: 서울 리전, `c8gn.2xlarge`, Python 3.9.25, boto3 1.42.97, NumPy 2.0.2, Amazon Linux 2023(arm64), 자체 샘플(Lore 재현 아님)\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

파일을 내용 주소 방식의 chunk와 **manifest**(chunk 목록)로 나누면, 수정 뒤에는 달라진 chunk만 올리고 복사는 manifest를 가리키는 이름만 추가합니다.

```mermaid
flowchart LR
  F[파일] -->|content-defined chunking| C[chunk: S3 key = SHA-256]
  C --> M[manifest: S3]
  N[DynamoDB: name → root hash] --> M
```

## 1. Chunk 경계

고정 크기는 앞에 1 byte만 끼워도 뒤 chunk가 모두 바뀝니다. 최근 32 byte의 gear hash가 작아지는 자리에서 자르면(FastCDC 방식) 경계가 내용을 따라갑니다.

```python
h = (h << 1) + GEAR[b]   # 32-bit
if h < limit:
    cut_here()
```

기대 64KiB, 최소 16KiB, 최대 256KiB에서 실제 평균은 73.3KiB(1GiB = 14,296 chunk)였습니다. 같은 byte가 길게 이어지면 최대 크기로만 잘립니다. 길이가 변하지 않는 파일은 고정 크기로 충분합니다.

## 2. 재업로드 (1GiB, 1KiB 수정, 3회 중앙값)

| 수정 | 통째로 | 고정 크기 | content-defined |
|---|---|---|---|
| 앞에 삽입 | 1.0GiB | 1.0GiB | 180KiB |
| 가운데 삽입 | 1.0GiB | 591MiB | 193KiB |
| 가운데 덮어쓰기 | 1.0GiB | 128KiB | 156KiB |

- 보내는 양은 줄지만 경계를 찾으려면 **파일 전체를 읽습니다**. 빠른 server에서는 가운데 삽입 재업로드가 통째로와 같은 1.7초였습니다. 100Mbps 회선이라면 전송 시간만 86초 대 0.02초입니다(계산값이며 경계 탐색과 hash 시간은 제외).
- manifest도 chunking합니다. 1GiB의 chunk 목록은 503KiB입니다. 가운데 삽입 때 새 chunk까지 합친 전송량은 목록을 통째로 올리면 587KiB, 나눠 올리면 151KiB입니다(20회 계산의 중앙값).
- S3 `UploadPartCopy`로도 5MiB만 보낼 수 있지만 수정 위치를 알아야 하고 10.3초였습니다.

## 3. 이름 복사와 동시성

DynamoDB `TransactWriteItems`로 원본 root를 확인하며 새 이름을 씁니다. 1TiB도 0.02초였고, S3 복사는 128MiB × 256 동시 요청으로 1분 2초였습니다.

```python
self.write(("ConditionCheck", {"Key": {"name": {"S": name}}, "ConditionExpression": "root = :root",
                               "ExpressionAttributeValues": {":root": {"B": ref["root"]}}}),
           ("Put", {"Item": self.item(new, ref), "ConditionExpression": "attribute_not_exists(#n)",
                    "ExpressionAttributeNames": {"#n": "name"}}))
```

chunk 업로드는 `IfNoneMatch="*"`와 `ChecksumSHA256`을 씁니다. 조건부 쓰기는 **중복 저장을 막을 뿐 중복 전송은 막지 않으며** 412 요청도 과금됩니다. `TransactionConflict`는 backoff 재시도하고 `ConditionalCheckFailed`는 재시도하지 않습니다.

이름을 새 내용으로 바꿀 때도 `root = :old` 조건을 겁니다. 시험에서 동시 쓰기 10건 중 매번 1건만 성공했습니다. 이 조건은 겹친 upload만 막으며, 이전에 받은 파일로 동료의 변경을 덮어쓰는 것은 막지 못합니다.

## 4. 삭제와 garbage collection

- 원본을 지우며 chunk를 지우면 복사본이 `NoSuchKey`가 됩니다. `rm`은 이름만 지우고 `gc`는 **모든 이름에서 닿지 않는 chunk만** 지웁니다.
- 업로드 중 `gc`는 아직 이름이 없는 새 chunk를 지웁니다. 하나의 gate item에 조건을 걸어 상호 배제합니다.

```python
self.gate("ADD pushers :me", "attribute_not_exists(gc)", **{":me": me})          # push
self.gate("SET gc = :t", "attribute_not_exists(gc) AND attribute_not_exists(pushers)")  # gc (값 생략)
```

업로드가 끊이지 않는 서비스에는 mark 후 유예 삭제 설계가 더 필요합니다. 다중 tenant라면 hash만으로 chunk를 읽거나 존재 여부를 알 수 없도록 접근 권한을 분리합니다(샘플에는 없음).

## 5. 비용과 효과가 사라지는 경우

64KiB chunk 1GiB의 첫 PUT 요금 6.4센트는 약 2.6개월 저장료와 같고, 읽기는 25.0초(객체 1개 2.1초)였습니다. 샘플은 CPU 1개로 초당 500~600개 요청을 만드는 데 그쳤고, 1MiB chunk는 3.2초였습니다. 128KB보다 작은 object는 일부 storage class에서 128KB로 계산됩니다. 요금은 모두 계산값이며 청구서로 확인하지 않았습니다.

| 파일 (1KiB 삽입 등) | 새로 올릴 비율 |
|---|---:|
| 비압축 log | 0.04% |
| gzip 후 chunking(10% 위치 삽입, 압축 파일 대비) | 90% |
| 암호화 후 chunking | 100% |
| Linux kernel patch release `tar` | 65% |

**먼저 chunking하고 chunk별로 압축**하며, client-side 암호화는 효과를 없앱니다(S3 server-side 암호화는 무관). 변경이 흩어지면(1GiB의 1,000곳) 64KiB는 7.6%, 1MiB는 69%를 다시 올립니다. 자신의 파일 두 판으로 먼저 측정합니다.

```bash
python3 measure_diff.py tar yesterday.pak today.pak
```

[scripts 폴더](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/chunked-file-copy/scripts)에서 `pip install boto3 numpy` 뒤 실행합니다. `tar`는 두 파일 비교 subcommand 이름이며 어떤 형식에도 씁니다. 출력의 `chunk_bytes` ÷ `size`가 다시 올릴 비율입니다.

## 6. 한계

Lore와의 성능 비교, 실제 game 파일, 서로 다른 chunk로 채운 1TiB의 읽기·gc, 다른 Region은 확인하지 않았습니다. 샘플은 파일 전체를 memory에 올리는 시험용입니다.

## 참고 자료

- [큰 파일을 통째로 다시 올리지 않고 고치고 복사하는 방법](https://blog.atomai.click/chunked-file-copy/) · [scripts와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/chunked-file-copy)
- [S3 conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html) · [DynamoDB transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html)
- [Lore](https://github.com/EpicGames/lore) · [FastCDC](https://www.usenix.org/conference/atc16/technical-sessions/presentation/xia)

[퀴즈](../quizzes/storage/04-chunked-file-storage-quiz.md)
