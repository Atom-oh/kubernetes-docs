# AI 고객 답변의 문장별 근거 검사 퀴즈

1. 문장별 근거 검사에서 pass 판정을 내리는 주체는?
   - A) model의 전체 의견
   - B) 답을 생성한 model
   - C) Guardrails 점수만
   - D) model이 만든 표를 읽은 코드

<details>
<summary>정답 보기</summary>

**정답: D) model이 만든 표를 읽은 코드**

**설명:**
model은 근거를 찾고 코드가 판정합니다.

</details>

2. 오류 없이 검사가 빠지는 상황을 막으려면?
   - A) 검사했다는 증거를 요구한다
   - B) try/except만 둔다
   - C) timeout을 늘린다
   - D) temperature를 낮춘다

<details>
<summary>정답 보기</summary>

**정답: A) 검사했다는 증거를 요구한다**

**설명:**
`source="INPUT"`은 오류 없이 점수가 없었습니다.

</details>

3. 설명서를 고친 뒤 확인해야 할 것은?
   - A) 아무것도 다시 잴 필요 없다
   - B) 맞는 답 오차단과 틀린 답 차단을 모두 다시 잰다
   - C) 틀린 답 차단만 본다
   - D) latency만 본다

<details>
<summary>정답 보기</summary>

**정답: B) 맞는 답 오차단과 틀린 답 차단을 모두 다시 잰다**

**설명:**
105 → 74로 줄었지만 Opus에서는 18개가 새로 막혔습니다.

</details>

4. 처리 Region을 제한해야 할 때 주의할 것은?
   - A) Classic은 한국어에 최적화돼 있다
   - B) structured output은 cross-Region이 필수다
   - C) Guardrails Standard는 cross-Region profile이 필수다
   - D) Standard는 호출 Region에서만 처리된다

<details>
<summary>정답 보기</summary>

**정답: C) Guardrails Standard는 cross-Region profile이 필수다**

**설명:**
Standard 요청은 다른 APAC Region에서 처리될 수 있습니다.

</details>

[본문으로 돌아가기](../../ai-ml/16-reply-grounding-check.md)
