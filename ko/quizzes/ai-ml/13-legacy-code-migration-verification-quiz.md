# AI로 옮긴 legacy 코드의 출력 동등성 검증 퀴즈

1. 동등성 검증의 기준은?
   - A) AI가 쓴 요구사항 문서
   - B) 변환 코드의 주석
   - C) reviewer AI의 의견
   - D) 원본 프로그램의 실행 출력

<details>
<summary>정답 보기</summary>

**정답: D) 원본 프로그램의 실행 출력**

**설명:**
문서와 코드는 같은 오류를 공유할 수 있습니다.

</details>

2. 부호 없는 `PIC 9`에서 0-1의 결과(같은 compiler 기준)는?
   - A) 1
   - B) -1
   - C) 9
   - D) 0

<details>
<summary>정답 보기</summary>

**정답: A) 1**

**설명:**
부호를 저장할 자리가 없습니다.

</details>

3. 바꾸지 않은 field의 byte 차이를 막는 방법은?
   - A) trim 후 비교한다
   - B) 읽은 record를 보관하고 바뀐 field만 덮어쓴다
   - C) 모든 field를 double로 parse한다
   - D) report를 비교에서 뺀다

<details>
<summary>정답 보기</summary>

**정답: B) 읽은 record를 보관하고 바뀐 field만 덮어쓴다**

**설명:**
parse 후 다시 format하면 표현이 바뀝니다.

</details>

4. 평범한 입력 200건이 모두 맞았다는 결과의 의미는?
   - A) 문서가 정확하다
   - B) compiler 옵션이 무관하다
   - C) 경계 동작은 확인되지 않았다
   - D) 원본과 완전히 같다

<details>
<summary>정답 보기</summary>

**정답: C) 경계 동작은 확인되지 않았다**

**설명:**
같은 program들이 경계 입력에서는 실패했습니다.

</details>

[본문으로 돌아가기](../../ai-ml/13-legacy-code-migration-verification.md)
