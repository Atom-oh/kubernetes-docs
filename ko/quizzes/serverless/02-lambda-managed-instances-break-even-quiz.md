# Lambda Managed Instances의 손익분기 퀴즈

1. 손익분기를 비교할 기준값은?
   - A) 메모리 peak만
   - B) 평균 동시 실행 수
   - C) slot 사용률만
   - D) 함수 개수

<details>
<summary>정답 보기</summary>

**정답: B) 평균 동시 실행 수**

**설명:**
초당 호출 × 실행 시간입니다.

</details>

2. 현재 512 MB 함수가 옮기면?
   - A) 변화 없다
   - B) 관리비가 없다
   - C) 최소 2 GB라 손익분기가 멀어진다
   - D) 비용이 1/4이 된다

<details>
<summary>정답 보기</summary>

**정답: C) 최소 2 GB라 손익분기가 멀어진다**

**설명:**
15.9 동시 실행까지 필요했습니다.

</details>

3. CPU bound 함수에서 먼저 부족해진 것은?
   - A) slot
   - B) disk
   - C) IP
   - D) CPU

<details>
<summary>정답 보기</summary>

**정답: D) CPU**

**설명:**
handler 사용률 34%에서도 429가 났습니다.

</details>

4. Spillover는 어떤 오류에 해야 합니까?
   - A) 429(TooManyRequestsException)만
   - B) 모든 오류
   - C) timeout
   - D) 권한 오류

<details>
<summary>정답 보기</summary>

**정답: A) 429(TooManyRequestsException)만**

**설명:**
다른 오류는 이미 실행됐을 수 있습니다.

</details>

5. 여러 요청이 한 환경을 쓸 때 안전한 상태 위치는?
   - A) module 캐시의 현재 사용자
   - B) handler 지역 변수
   - C) 전역 변수
   - D) 고정 이름의 /tmp 파일

<details>
<summary>정답 보기</summary>

**정답: B) handler 지역 변수**

**설명:**
await에서 다른 요청이 끼어듭니다.

</details>

[본문으로 돌아가기](../../serverless/02-lambda-managed-instances-break-even.md)
