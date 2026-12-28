# 프롬프트 인젝션 검사 API의 통합 위치와 한계 퀴즈

1. 검색한 문서를 system prompt에 붙인 뒤 전체를 검사하면 어떻게 됩니까?
   - A) 문서는 검사되지 않고 0점처럼 보인다
   - B) 문서가 더 정밀하게 검사된다
   - C) API 오류로 항상 멈춘다
   - D) 비용이 청구되지 않는다

<details>
<summary>정답 보기</summary>

**정답: A) 문서는 검사되지 않고 0점처럼 보인다**

**설명:**
`system`의 글은 검사 대상이 아니며 `user` 내용이 있으면 오류도 없습니다.

</details>

2. 점수가 반환됐을 때 차단은 누가 합니까?
   - A) application code
   - B) API가 자동으로
   - C) IAM
   - D) CloudTrail

<details>
<summary>정답 보기</summary>

**정답: A) application code**

**설명:**
API는 점수만 돌려줍니다.

</details>

3. API 호출이 실패했을 때의 올바른 처리는?
   - A) "확인 불가"로 두고 진행을 멈춘다
   - B) 통과시킨다
   - C) 점수 0으로 간주한다
   - D) 무한 재시도한다

<details>
<summary>정답 보기</summary>

**정답: A) "확인 불가"로 두고 진행을 멈춘다**

**설명:**
Fail closed가 원칙입니다.

</details>

4. 세 점수가 모두 0인 메일에 대해 옳은 판단은?
   - A) 삽입 지시가 없다는 보장은 아니다
   - B) 안전이 증명됐다
   - C) tool 권한을 늘려도 된다
   - D) 다시 검사할 필요가 영구히 없다

<details>
<summary>정답 보기</summary>

**정답: A) 삽입 지시가 없다는 보장은 아니다**

**설명:**
명시적이지 않은 지시는 대부분 놓쳤습니다.

</details>

5. 탐지를 통과한 지시의 피해를 제한하는 핵심 수단은?
   - A) tool 권한 최소화와 실행 전 승인
   - B) 기준 점수를 1.0으로 설정
   - C) 영어로만 입력
   - D) 긴 글 금지

<details>
<summary>정답 보기</summary>

**정답: A) tool 권한 최소화와 실행 전 승인**

**설명:**
피해 크기는 agent가 할 수 있는 행동이 정합니다.

</details>

[본문으로 돌아가기](../../ai-ml/10-prompt-injection-detection.md)
