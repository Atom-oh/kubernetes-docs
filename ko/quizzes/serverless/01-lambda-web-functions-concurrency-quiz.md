# Lambda Web Functions의 동시성, 전역 상태와 비용 퀴즈

1. 환경당 동시 요청 상한 64의 의미는?
   - A) 넘지 않는 상한이며 실제 한도는 Lambda가 정한다
   - B) 항상 64개를 받는다
   - C) 최소 64개
   - D) 환경 수 상한

<details>
<summary>정답 보기</summary>

**정답: A) 넘지 않는 상한이며 실제 한도는 Lambda가 정한다**

**설명:**
동적 한도는 새 함수에서 낮게 시작합니다.

</details>

2. 전역 변수 결함이 시험에서 숨은 조건은?
   - A) CPU가 높을 때
   - B) 환경이 많이 떠 있어 요청이 흩어졌을 때
   - C) 환경이 1개일 때
   - D) await가 있을 때

<details>
<summary>정답 보기</summary>

**정답: B) 환경이 많이 떠 있어 요청이 흩어졌을 때**

**설명:**
200개 직후 40명은 환경 40개로 흩어졌습니다.

</details>

3. Web Function에서 요청이 끝난 뒤에도 붙는 요금은?
   - A) 요청 요금
   - B) 없음
   - C) 환경이 사라질 때까지의 메모리
   - D) CPU 시간

<details>
<summary>정답 보기</summary>

**정답: C) 환경이 사라질 때까지의 메모리**

**설명:**
메모리는 환경 수명에 과금됩니다.

</details>

4. `lambda-web-error-type` header가 없는 503은?
   - A) 설정 오류로 재시도 불가
   - B) 인증 실패
   - C) 함수 삭제
   - D) Lambda의 부하 차단으로 backoff 후 재시도 대상

<details>
<summary>정답 보기</summary>

**정답: D) Lambda의 부하 차단으로 backoff 후 재시도 대상**

**설명:**
문서의 구분입니다.

</details>

5. endpoint 인증은 어떻게 둡니까?
   - A) IamAuth와 CloudFront OAC, 배포 ARN 조건
   - B) ApplicationManaged
   - C) 인증 없음
   - D) IP 허용 목록만

<details>
<summary>정답 보기</summary>

**정답: A) IamAuth와 CloudFront OAC, 배포 ARN 조건**

**설명:**
공개 endpoint를 만들지 않습니다.

</details>

[본문으로 돌아가기](../../serverless/01-lambda-web-functions-concurrency.md)
