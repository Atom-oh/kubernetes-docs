# AI agent inventory와 책임자 관리 퀴즈

1. 번역을 한 번 호출하는 함수와 agent를 CloudTrail의 `Converse` 기록만으로 구분할 수 있습니까?
   - A) region으로 구분한다
   - B) 구분할 수 없다
   - C) `modelId`로 구분한다
   - D) 호출 시간으로 구분한다

<details>
<summary>정답 보기</summary>

**정답: B) 구분할 수 없다**

**설명:**
둘 다 `Converse`이며 code의 반복 여부를 확인해야 합니다.

</details>

2. 자동 발견 목록에 3개만 있습니다. 옳은 보고는 무엇입니까?
   - A) 나머지는 삭제됐다
   - B) CloudTrail은 볼 필요 없다
   - C) 지원 종류 가운데 3개이며 다른 경로는 따로 확인해야 한다
   - D) 회사의 agent는 3개다

<details>
<summary>정답 보기</summary>

**정답: C) 지원 종류 가운데 3개이며 다른 경로는 따로 확인해야 한다**

**설명:**
Lambda와 서버의 agent는 나타나지 않았습니다.

</details>

3. `bedrock-mantle` 호출이 기본 CloudTrail 기록에 없는 까닭은 무엇입니까?
   - A) 호출이 실패했다
   - B) region이 다르다
   - C) 90일이 지났다
   - D) data event라 따로 설정해야 한다

<details>
<summary>정답 보기</summary>

**정답: D) data event라 따로 설정해야 한다**

**설명:**
문서에 따라 data event로 기록됩니다.

</details>

4. quarantine 명령 직후 새 호출이 거절됐습니다. 옳은 판단은 무엇입니까?
   - A) 하던 작업은 계속될 수 있으니 상태와 산출물을 확인한다
   - B) 모든 작업이 멈췄다
   - C) role 권한이 회수됐다
   - D) record가 삭제됐다

<details>
<summary>정답 보기</summary>

**정답: A) 하던 작업은 계속될 수 있으니 상태와 산출물을 확인한다**

**설명:**
측정에서 작업은 82~84초까지 이어졌고 role 권한은 남습니다.

</details>

5. AgentCore Runtime 호출을 판정할 때 session name 접두어만 믿지 않는 까닭은 무엇입니까?
   - A) Registry가 덮어쓴다
   - B) role을 맡을 수 있는 주체가 흉내 낼 수 있다
   - C) session name은 비어 있다
   - D) CloudTrail이 기록하지 않는다

<details>
<summary>정답 보기</summary>

**정답: B) role을 맡을 수 있는 주체가 흉내 낼 수 있다**

**설명:**
`invokedBy`가 있는 `AssumeRole` record와 대조합니다.

</details>

[본문으로 돌아가기](../../security/24-ai-agent-inventory.md)
