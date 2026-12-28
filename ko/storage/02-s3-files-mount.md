# Amazon S3 Files 마운트: 동기화 시점, 읽기 경로, 동시 수정, 요금

> **re:Invent 2026 시리즈 · 17·18편**\
> **측정 환경**: 서울 리전, EC2 `m7g.xlarge`(Amazon Linux 2023 arm64, kernel 6.18, amazon-efs-utils 4.0.2), Lambda Python 3.13(arm64)\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

[S3 Files](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-s3-files/)([Lambda 지원](https://aws.amazon.com/about-aws/whats-new/2026/04/aws-lambda-amazon-s3/))는 S3 bucket을 file system으로 마운트합니다. Bucket이 원본이고, 중간의 **high-performance storage**가 최근 file의 사본과 아직 내보내지 않은 수정을 담습니다. EKS 연동은 이 문서의 범위가 아닙니다.

## 1. 구조

```mermaid
flowchart LR
    P[Program] --> K[Linux NFS 4.2 client<br/>127.0.0.1] --> E[efs-proxy<br/>TLS·IAM] --> H[High-performance storage]
    E --> S[(S3 bucket)]
    H <-->|동기화| S
```

```bash
mount -t s3files fs-0123456789abcdef0:/ /mnt/s3files
echo "demo" > /mnt/s3files/demo/memo.txt     # 약 1분 뒤 S3 object로 생성
```

[마운트](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-mounting.html)는 `hard` mount이므로 연결이 끊기면 `read()`가 실패하지 않고 **멈춥니다**([nfs(5)](https://man7.org/linux/man-pages/man5/nfs.5.html)). Application 쪽에 timeout을 둡니다. 암호화와 IAM 인증은 끌 수 없습니다.

## 2. 읽기 경로

1. 수정 후 아직 내보내지 않은 file은 크기와 무관하게 file system에서 읽습니다.
2. High-performance storage에 없으면 S3에서 읽습니다.
3. 있어도 **한 번의 read 요청이 1 MiB 이상이면 S3**에서 읽습니다([성능 문서](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-performance.html)).

Import 규칙의 기본은 128 KiB 미만을 directory 첫 접근 시 가져오는 것입니다.

```yaml
ImportDataRules:
  - {Prefix: "", Trigger: ON_DIRECTORY_FIRST_ACCESS, SizeLessThan: 131072}
  - {Prefix: "tuned/", Trigger: ON_DIRECTORY_FIRST_ACCESS, SizeLessThan: 209715200}
ExpirationDataRules: [{DaysAfterLastAccess: 1}]   # 기본 30일
```

| 읽기(중앙값 20회, 임의 4 KiB 행은 100회, cache 비운 뒤) | Folder | S3 직접 |
|---|---|---|
| 64 KiB 첫 번째 / 두 번째 | 218 ms / 12.5 ms | 28 ms |
| 1 MiB 두 번째 | 84 ms | 36 ms |
| 100 MiB 두 번째 | 387 ms | 1,054 ms(단일), 335 ms(동시 10) |
| 100 MiB에서 4 KiB 임의 위치(기본 / tuned) | 25 ms / 3.8 ms | 29 ms |

- 64 KiB 첫 읽기가 느린 것은 directory의 작은 file을 끌어오기 때문입니다. `ls`로 먼저 열면 12.5 ms입니다.
- 1 MiB 안팎의 단일 file은 folder가 느릴 수 있습니다. 128 KiB~1 MiB 구간은 1,000,000 byte만 쟀으므로 실제 file로 확인합니다.
- 측정 전에 `echo 3 > /proc/sys/vm/drop_caches`를 실행하지 않으면 page cache를 재게 됩니다(100 MiB가 9 ms).

## 3. 보이기까지의 시간

| 경로 | 관찰 |
|---|---|
| Folder → S3 | 쓰기가 **60초 멈춘 뒤** 내보냄. close→S3 16 KiB 61.2~66.0초 |
| 이미 있던 file 수정 → 다른 server의 folder | 2~26 ms |
| S3 → folder | 보통 1~2초 |
| S3 → folder, 그 이름을 먼저 `ls`·`stat`해 본 경우 | **최대 60.1초** |

- 50초마다 계속 고친 file은 5분 동안 S3에 없었습니다([동기화](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-synchronization.html)). Log를 append하는 file은 시간 단위로 새 file로 rotate합니다.
- "없는 이름"(negative lookup)도 NFS client가 directory 속성이 만료될 때까지(30~60초) 기억합니다. 존재 확인은 `os.path.exists()` 대신 directory 목록으로 합니다.

```python
while "result.txt" not in os.listdir(folder):
    time.sleep(1)
```

`noac,lookupcache=none` 조합으로 바꾸면 요청이 늘고(`noac`는 쓰기를 synchronous로 바꿈) 0.9~1.5초였습니다.

- 첫 export와 영구 실패는 extended attribute로 확인합니다(저절로 재시도하는 실패는 나오지 않음).

```bash
getfattr --only-values -n "user.s3files.status;$(date -u +%s)" memo.txt
```

CloudWatch [`PendingExports`, `ExportAge`, `ExportFailures`, `LostAndFoundFiles`](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-monitoring-cloudwatch.html)를 봅니다. Folder의 rename은 S3에서는 object별 copy + delete이므로 S3 소비자에게는 marker file로 완료를 알립니다(제안, 미측정).

## 4. 동시 수정

**Lock 없이 두 server가 같은 file을 고치면, 앞선 내용이 S3로 나가기 전(약 1분)에 덮일 경우 복구할 수 없습니다.** Version에도 `lost+found`에도 남지 않습니다.

| 상황(각 10회, 증가 시험은 5세트) | 결과 |
|---|---|
| Folder 수정 미export + S3 수정 | S3 것이 남고 folder 것은 `.s3files-lost+found-*`로(S3로 내보내지 않으며 저장 요금) |
| 두 server가 2초 간격으로 저장 | 뒤의 것만 남음, 앞의 것은 version 없음 |
| 100 증가 시험(두 server × 50회 × 5세트) | lock 없음 32~52, `flock` 100 |

```python
with open("count.txt.lock", "w") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    n = int(open("count.txt").read())
    with open("count.txt", "w") as f:      # close가 flock 해제보다 먼저
        f.write(str(n + 1))
```

NFS의 close-to-open 때문에 **close 후 unlock, lock 후 open** 순서를 지킵니다. Lock file을 따로 둡니다. `flock`은 advisory이며 S3에 직접 쓰는 writer는 막지 못하므로 [path별 writer를 하나로](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-best-practices.html) 나눕니다.

## 5. Lambda

1 GiB file, 1,769 MB:

| 방법 | 전체 읽기 |
|---|---|
| Folder, 순차 | 31.4초 |
| Folder, 8개 병렬 `os.pread` | 14.3초 |
| S3 직접 | 14.5초 |
| `/tmp` download | 15.2초 |

1 MiB만 필요하면 1 GiB download(13.1초)보다 folder 부분 읽기(0.09초)나 S3 range GET(0.10초)이 낫습니다. 512 MB에서는 병렬·직접 읽기는 거의 같고 순차 읽기는 최대 96초였습니다.

```python
import os
from concurrent.futures import ThreadPoolExecutor

MIB = 1 << 20
fd = os.open(path, os.O_RDONLY)
def piece(at):
    n = 0
    while n < 8 * MIB and (b := os.pread(fd, MIB, at + n)):
        n += len(b)
    return n

with ThreadPoolExecutor(8) as ex:
    total = sum(ex.map(piece, range(0, os.fstat(fd).st_size, 8 * MIB)))
```

**IAM에 `s3:ListBucket`을 반드시 넣습니다.** [Lambda 문서의 예시](https://docs.aws.amazon.com/lambda/latest/dg/configuration-filesystem-s3files.html)처럼 `GetObject`/`GetObjectVersion`만 주면 오류 없이 읽히는 것처럼 보이지만 mount helper의 점검이 403을 받아 S3 직접 읽기가 꺼진 것으로 보였고, 같은 시험에서 S3 Files read 요금이 약 USD 0.2 → 30(1,000회)이 됐습니다. 512 MB 미만 함수는 `DirectS3Read`를 `ENABLED`로 바꿔야 합니다(미측정). CloudWatch `DataReadBytes`가 큰 file만 읽을 때 0에 가까운지 확인합니다.

## 6. 요금

[최소 단위](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-metering.html): read·write 32 KiB, metadata 4 KiB, 저장 10 KiB/file. 4 KiB file은 read·write가 8배, 저장이 2.5배로 계산됩니다. 서울 단가로 **계산한** 값(청구서 미확인):

| 4 KiB × 100만 | S3 Files | S3 직접 |
|---|---|---|
| S3에서 처음 import | USD 2.75 | 해당 없음 |
| 끌어온 뒤 읽기 1회 | USD 1.14 | USD 0.35 |
| 쓰기 1회(export 포함) | USD 8.05 | USD 4.50 |
| 저장 월 | S3 + USD 3.15 | USD 0.10 |

1 MiB 이상 read는 S3 Files data read 요금이 0이었습니다(S3 GET + metadata 4 KiB).

## 7. 선택 기준

| 방법 | 적합 | 부적합 |
|---|---|---|
| S3 Files | 여러 server가 S3 file을 folder로 읽고 수정, S3 반영 1분 지연 허용 | 저장 직후 S3 읽기, 양쪽에서 같은 file 수정 |
| S3 API | 즉시 S3 가시성([consistency](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html#ConsistencyModel)) | path만 받는 program |
| [Mountpoint for S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mountpoint.html)(미측정) | 대용량 읽기, 새 file 쓰기 | 기존 file 수정, lock |
| [EFS](https://docs.aws.amazon.com/efs/latest/ug/whatisefs.html)(미측정) | 공유 수정, S3 불필요 | S3로도 읽어야 함 |

Mount target security group은 compute security group에서 오는 2049만 허용합니다.

## 한계

`lookupcache=pos`, 청구액, 수백만 file directory, 수십 대 동시 사용, 새로 만든 file이 다른 server에 보이는 시간, 5분 넘게 쉬지 않는 수정은 확인하지 않았습니다.

## 참고 자료

- [원문: S3 버킷을 폴더로 쓰는 EC2와 Lambda](https://blog.atomai.click/s3-files-mount/) · [script와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/s3-files-mount)
- [권한](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-prereq-policies.html) · [STG303](https://youtu.be/xH2zxbHAUxw)
- [퀴즈](../quizzes/storage/02-s3-files-mount-quiz.md)
