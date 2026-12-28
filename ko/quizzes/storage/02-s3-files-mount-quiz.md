# Amazon S3 Files 마운트의 동기화, 읽기 경로, 동시 수정, 요금 퀴즈

1. 두 server가 lock 없이 같은 file을 2초 간격으로 저장했습니다. 앞의 내용은?
   - A) version에도 남지 않아 복구할 수 없다
   - B) lost+found에 남는다
   - C) S3 version으로 남는다
   - D) 충돌 오류가 난다

<details>
<summary>정답 보기</summary>

**정답: A) version에도 남지 않아 복구할 수 없다**

**설명:**
export 전에 덮였기 때문입니다.

</details>

2. 5분 동안 50초마다 고친 file은 S3에 언제 나타납니까?
   - A) 고치기를 멈추고 약 1분 뒤
   - B) 50초마다
   - C) 60초마다
   - D) 즉시

<details>
<summary>정답 보기</summary>

**정답: A) 고치기를 멈추고 약 1분 뒤**

**설명:**
60초의 idle이 필요합니다.

</details>

3. 한 번에 1 MiB 이상을 읽으면 데이터는 어디서 옵니까?
   - A) S3
   - B) high-performance storage
   - C) page cache 전용
   - D) /tmp

<details>
<summary>정답 보기</summary>

**정답: A) S3**

**설명:**
요청 크기 기준입니다.

</details>

4. S3에 새 file이 생겼는지 확인할 때 최대 60초 지연을 줄이는 방법은?
   - A) directory 목록을 읽어 확인한다
   - B) `os.path.exists()`를 반복한다
   - C) flock을 건다
   - D) sleep 75를 넣는다

<details>
<summary>정답 보기</summary>

**정답: A) directory 목록을 읽어 확인한다**

**설명:**
negative lookup이 cache됩니다.

</details>

5. Lambda에 `s3:ListBucket`이 없을 때 관찰된 영향은?
   - A) 오류 없이 S3 직접 읽기가 꺼져 요금이 늘었다
   - B) mount가 실패했다
   - C) 읽기가 모두 403이 됐다
   - D) 속도가 10배 느려졌다

<details>
<summary>정답 보기</summary>

**정답: A) 오류 없이 S3 직접 읽기가 꺼져 요금이 늘었다**

**설명:**
시간은 비슷해 눈치채기 어렵습니다.

</details>

[본문으로 돌아가기](../../storage/02-s3-files-mount.md)
