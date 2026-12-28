# Agent skill 목록의 크기와 선택 정확도 퀴즈

1. 검색 top-k의 실패를 분석할 때 먼저 확인할 것은?
   - A) 정답이 목록에 있었는지
   - B) model의 temperature
   - C) 응답 길이
   - D) Region 이름

<details>
<summary>정답 보기</summary>

**정답: A) 정답이 목록에 있었는지**

**설명:**
목록에 없으면 model을 바꿔도 고를 수 없습니다.

</details>

2. 없는 skill 이름을 반환하는 문제를 막는 방법은?
   - A) 목록을 무작위로 섞는다
   - B) 반환 이름이 보여 준 목록에 있는지 코드로 확인한다
   - C) 설명을 지운다
   - D) effort를 올린다

<details>
<summary>정답 보기</summary>

**정답: B) 반환 이름이 보여 준 목록에 있는지 코드로 확인한다**

**설명:**
검증에 실패하면 `NONE`으로 처리합니다.

</details>

3. 역할 목록이 cache 비용에서 유리한 이유는?
   - A) 출력이 짧다
   - B) model이 작다
   - C) 요청 사이에 byte가 동일하다
   - D) 검색을 쓴다

<details>
<summary>정답 보기</summary>

**정답: C) 요청 사이에 byte가 동일하다**

**설명:**
검색 목록은 질문마다 달라집니다.

</details>

4. `usage.inputTokens`만 합산하면?
   - A) output이 두 번 세어진다
   - B) 비용이 0이 된다
   - C) Region 요금이 바뀐다
   - D) cache read·write token이 빠진다

<details>
<summary>정답 보기</summary>

**정답: D) cache read·write token이 빠진다**

**설명:**
세 값을 합쳐야 전체 input입니다.

</details>

[본문으로 돌아가기](../../ai-ml/15-agent-skill-catalog-selection.md)
