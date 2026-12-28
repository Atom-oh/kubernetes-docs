# IAM 정책 변경의 자동 승인 기준 퀴즈

1. `ValidatePolicy`에 경고가 없는 변경을 자동 승인하면 안 되는 이유는 무엇입니까?
   - A) 문법과 모범 사례만 보며 팀이 허락한 범위인지는 판단하지 않는다
   - B) 항상 실패를 반환한다
   - C) 호출이 유료라서
   - D) trust 정책은 읽지 못해서

<details>
<summary>정답 보기</summary>

**정답: A) 문법과 모범 사례만 보며 팀이 허락한 범위인지는 판단하지 않는다**

**설명:**
`s3:*` 전체 허용에도 보안 경고가 없었습니다.

</details>

2. 바뀐 문서만 `CheckNoNewAccess`로 비교하면 Deny 삭제가 `PASS`가 되는 까닭은 무엇입니까?
   - A) 그 문서가 허용하는 범위는 늘지 않았고 다른 정책은 보지 않는다
   - B) Deny는 검사하지 않는다
   - C) API 버전이 낮다
   - D) role에는 Deny를 붙일 수 없다

<details>
<summary>정답 보기</summary>

**정답: A) 그 문서가 허용하는 범위는 늘지 않았고 다른 정책은 보지 않는다**

**설명:**
양쪽에 같은 "모두 허용"을 붙이고 Deny만 비교합니다.

</details>

3. 승인 판정 함수의 기본값으로 옳은 것은 무엇입니까?
   - A) 사람 검토
   - B) 자동 승인
   - C) 거절
   - D) 무작위

<details>
<summary>정답 보기</summary>

**정답: A) 사람 검토**

**설명:**
필요한 검사가 모두 pass일 때만 승인하고, 모르는 상태는 검토가 됩니다.

</details>

4. 저위험 목록에 있는 `s3:ListAllMyBuckets`가 잘못 막혔습니다. 원인으로 보이는 것은 무엇입니까?
   - A) `Resource: *`가 중요 resource를 포함한다고 판정
   - B) API 오류 429
   - C) 조건 key 누락
   - D) 정책 `Version`

<details>
<summary>정답 보기</summary>

**정답: A) `Resource: *`가 중요 resource를 포함한다고 판정**

**설명:**
모든 `*`가 걸리는 것은 아니며 같은 시험에서 `sqs:ListQueues`는 통과했습니다.

</details>

5. 저위험 목록과 검사 script를 어디에서 가져와야 합니까?
   - A) 요청자가 수정할 수 없는 보호된 branch
   - B) 변경 요청 안의 파일
   - C) 요청자의 PC
   - D) PR 설명

<details>
<summary>정답 보기</summary>

**정답: A) 요청자가 수정할 수 없는 보호된 branch**

**설명:**
같은 요청에 있으면 목록을 넓혀 스스로 승인할 수 있습니다.

</details>

[본문으로 돌아가기](../../security/23-iam-policy-auto-approval.md)
