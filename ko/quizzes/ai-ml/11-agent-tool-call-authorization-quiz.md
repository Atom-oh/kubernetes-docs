# AI agent tool 호출의 모델 외부 인가 퀴즈

1. Allow list 방식 정책에서 새로 추가한 환불 tool은 어떻게 됩니까?
   - A) permit을 추가할 때까지 거부된다
   - B) 바로 실행된다
   - C) model이 결정한다
   - D) LOG_ONLY로 자동 전환된다

<details>
<summary>정답 보기</summary>

**정답: A) permit을 추가할 때까지 거부된다**

**설명:**
맞는 permit이 없으면 기본 거부입니다.

</details>

2. 한 번 5만 원 한도 정책만으로 4만 원씩 세 번 환불을 막을 수 있습니까?
   - A) 있다, Gateway가 자동 합산한다
   - B) 없다, 누적은 tool의 ledger가 세야 한다
   - C) 있다, Cedar가 합계를 기억한다
   - D) 있다, prompt에 적으면 된다

<details>
<summary>정답 보기</summary>

**정답: B) 없다, 누적은 tool의 ledger가 세야 한다**

**설명:**
정책은 이번 호출만 평가합니다.

</details>

3. 정책이 거부한 호출의 HTTP status는 대개 무엇입니까?
   - A) 500
   - B) 429
   - C) 200이며 JSON-RPC error를 확인해야 한다
   - D) 403

<details>
<summary>정답 보기</summary>

**정답: C) 200이며 JSON-RPC error를 확인해야 한다**

**설명:**
status만 보면 거부를 성공으로 셉니다.

</details>

4. ledger에서 동시 요청을 안전하게 처리하는 방법은?
   - A) 읽은 뒤 확인하고 쓴다
   - B) model에게 순서를 요청한다
   - C) timeout을 늘린다
   - D) 조건부 갱신으로 확인과 기록을 한 요청에 처리한다

<details>
<summary>정답 보기</summary>

**정답: D) 조건부 갱신으로 확인과 기록을 한 요청에 처리한다**

**설명:**
분리하면 둘 다 같은 값을 읽고 통과할 수 있습니다.

</details>

5. `LOG_ONLY`에서 거부가 0건일 때 옳은 행동은?
   - A) 무해한 시험 tool로 거부가 집계되는지 확인한다
   - B) 문제없다고 결론낸다
   - C) 바로 정책을 삭제한다
   - D) 권한을 제거한다

<details>
<summary>정답 보기</summary>

**정답: A) 무해한 시험 tool로 거부가 집계되는지 확인한다**

**설명:**
Engine 권한이 없으면 기록 없이 실행됩니다.

</details>

[본문으로 돌아가기](../../ai-ml/11-agent-tool-call-authorization.md)
