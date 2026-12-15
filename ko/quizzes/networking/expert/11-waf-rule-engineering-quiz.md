# 11. WAF 규칙 엔지니어링: 규칙 해부, OWASP CRS, AWS WAF 튜닝 퀴즈

> **마지막 업데이트**: 2026년 12월 15일

[워크북](../../../networking/expert/11-waf-rule-engineering.md)으로 돌아갑니다.
문항마다 답 하나를 고르고 워크북의 어떤 규칙이 답을 뒷받침하는지 설명합니다.
설계 추론 문제이며 실제로 규칙을 배포하거나 요청을 보냈다는 주장이 아닙니다.

1. 쿼리 인수에서 작은따옴표를 찾는 규칙이 검사하는 값은 엔진과 변환을 합쳐 정확히 한 번 URL 디코딩된 상태입니다. 뒤의 애플리케이션은 값을 두 번 디코딩합니다. 입력 `%2527`은 어떻게 되는가?
   - A) URL 디코딩은 `%`가 없어질 때까지 반복되므로 규칙이 일치합니다.
   - B) 규칙은 `%27`을 보고 일치하지 않지만 애플리케이션은 `'`를 받게 되어 규칙이 우회됩니다.
   - C) `%25`가 잘못된 값이므로 규칙이 요청을 거부합니다.

<details>
<summary>정답 보기</summary>

**정답: B) 규칙은 `%27`을 보고 일치하지 않지만 애플리케이션은 `'`를 받게 되어 규칙이 우회됩니다.**

**설명:** `%25`는 인코딩된 퍼센트 기호이므로 한 번 디코딩하면 `%2527`이 `%27`이 되고, 두 번째에 `'`가 됩니다. 규칙은 애플리케이션과 같은 방식으로 정규화해야 합니다. 애플리케이션보다 많이 디코딩하면 오탐이 생길 수도 있어, Coraza는 의도한 경우가 아니면 두 번 디코딩하지 말라고 경고합니다.

</details>

2. `%26lt%3B` 안에 숨은 `<`를 찾아야 합니다. 어떤 변환 순서가 찾아내는가?
   - A) `URL_DECODE` 다음에 `HTML_ENTITY_DECODE`.
   - B) `HTML_ENTITY_DECODE` 다음에 `URL_DECODE`.
   - C) 변환은 교환 법칙이 성립하므로 어느 순서든 같습니다.

<details>
<summary>정답 보기</summary>

**정답: A) `URL_DECODE` 다음에 `HTML_ENTITY_DECODE`.**

**설명:** URL 디코딩이 `&lt;`를 만들고 엔티티 디코딩이 `<`를 만듭니다. 순서를 뒤집으면 엔티티 디코더는 엔티티를 찾지 못하고 URL 디코더는 `&lt;`만 남깁니다. AWS WAF는 `Priority`가 낮은 것부터, SecLang은 적힌 순서대로 `t:`를 적용합니다.

</details>

3. CRS 규칙 942100의 동작은 `block`인데, 기본 CRS 설치에서는 스스로 요청을 멈추지 않습니다. 이유는?
   - A) `block`은 `SecDefaultAction`의 중단 동작을 수행하는데 `crs-setup.conf.example`이 이를 `pass`로 설정합니다. 규칙은 이상 점수만 더하고 나중에 규칙 949110이 `deny`합니다.
   - B) `block`은 5단계에서만 동작합니다.
   - C) CRS 규칙은 항상 `DetectionOnly` 모드입니다.

<details>
<summary>정답 보기</summary>

**정답: A) `block`은 `SecDefaultAction`의 중단 동작을 수행하는데 `crs-setup.conf.example`이 이를 `pass`로 설정합니다. 규칙은 이상 점수만 더하고 나중에 규칙 949110이 `deny`합니다.**

**설명:** 이상 점수 방식입니다. 탐지 규칙은 기록하고 `setvar`로 점수를 더합니다. `REQUEST-949-BLOCKING-EVALUATION.conf`의 차단 평가가 2단계에서 합계를 인바운드 임계값과 비교해 도달하면 거부합니다. 5단계는 로깅 단계라 차단할 수 없습니다.

</details>

4. CRS 기본값에서 어떤 인바운드 일치 조합이 거부되는가?
   - A) `WARNING` 하나.
   - B) `WARNING` 하나와 `NOTICE` 하나.
   - C) `NOTICE` 하나.

<details>
<summary>정답 보기</summary>

**정답: B) `WARNING` 하나와 `NOTICE` 하나.**

**설명:** 기본 인바운드 임계값은 5입니다. `WARNING`은 3, `NOTICE`는 2를 더하므로 합이 5가 되고, 비교가 "이상"이므로 거부됩니다. `WARNING`(3)이나 `NOTICE`(2) 하나만으로는 5에 못 미칩니다. `CRITICAL`(5)은 하나만으로 충분하며, 그래서 942100은 즉시 차단처럼 동작합니다.

</details>

5. 팀이 새로 차단되는 것 없이 PL2를 시험해 보려고 합니다. CRS v4에서 이를 하는 설정은?
   - A) `tx.blocking_paranoia_level`을 2로, 인바운드 임계값을 10으로 올립니다.
   - B) PL1 규칙을 모두 지우고 PL2를 켭니다.
   - C) `tx.blocking_paranoia_level`은 1로 두고 `tx.detection_paranoia_level`을 2로 설정합니다. PL2 규칙은 실행되고 기록되지만 임계값 점수에는 들어가지 않습니다.

<details>
<summary>정답 보기</summary>

**정답: C) `tx.blocking_paranoia_level`은 1로 두고 `tx.detection_paranoia_level`을 2로 설정합니다. PL2 규칙은 실행되고 기록되지만 임계값 점수에는 들어가지 않습니다.**

**설명:** CRS 문서는 이를 실행(executing) 편집증 수준이라고 부릅니다. 차단 수준보다 높은 규칙은 실행되지만 임계값 점수에는 들어가지 않습니다. 팀은 그 규칙들의 오탐을 예외로 정리한 뒤 차단 수준을 올립니다. CRS는 오탐을 견디려고 임계값을 올리는 것을 나쁜 관행이라고 합니다.

</details>

6. CRS 운영자가 **런타임** 예외(`ctl:ruleRemoveTargetById`)와 **설정 시점** 예외(`SecRuleRemoveById`)를 하나씩 둬야 합니다. 각각 어디에 두는가?
   - A) 둘 다 `crs-setup.conf`에 둡니다.
   - B) 런타임 예외는 CRS 앞의 `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`에, 설정 시점 예외는 CRS 뒤의 `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf`에 둡니다.
   - C) 런타임 예외는 CRS 뒤에, 설정 시점 예외는 CRS 앞에 둡니다.

<details>
<summary>정답 보기</summary>

**정답: B) 런타임 예외는 CRS 앞의 `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`에, 설정 시점 예외는 CRS 뒤의 `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf`에 둡니다.**

**설명:** 런타임 예외는 바꿀 규칙보다 먼저 실행되어야 하는 `SecRule`입니다. 설정 시점 지시어는 규칙이 정의된 뒤에야 그 규칙을 지울 수 있으며, 그래서 Coraza는 `SecRuleRemoveById`가 규칙을 불러오는 `Include` 뒤에 와야 한다고 설명합니다.

</details>

7. 규칙 942100이 `/api/search`의 정상 필드 `json.query`에 걸립니다. 보호를 가장 적게 없애는 변경은?
   - A) `SecRuleRemoveById 942100`.
   - B) `SecRuleUpdateTargetById 942100 "!ARGS:json.query"`.
   - C) 경로가 `/api/search`일 때만 `ctl:ruleRemoveTargetById=942100;ARGS:json.query`를 적용하는 런타임 규칙.

<details>
<summary>정답 보기</summary>

**정답: C) 경로가 `/api/search`일 때만 `ctl:ruleRemoveTargetById=942100;ARGS:json.query`를 적용하는 런타임 규칙.**

**설명:** A는 모든 곳에서 규칙을 없애고, B는 모든 경로에서 그 규칙의 필드 검사를 없앱니다. C는 한 경로에서 한 규칙의 변수 하나만 빼므로 다른 모든 필드와 경로에는 942100이 남습니다. 그래도 그 필드에는 잔여 위험이 남으며 회귀 테스트 묶음에 기록해야 합니다.

</details>

8. 일부 SecLang 설정에서 `query` 같은 JSON 필드가 아예 인수로 나타나지 않는 이유는?
   - A) SecLang은 JSON을 검사할 수 없습니다.
   - B) JSON 본문 처리기는 암묵적으로 쓰이지 않습니다. ModSecurity 권장 규칙 200001 같은 규칙이 `application/json`에 `ctl:requestBodyProcessor=JSON`을 설정해야 하며, CRS 자체 초기화 규칙은 `application/x-amz-json-*`와 `+json` 유형만 다룹니다.
   - C) JSON 인수는 1단계에서만 쓸 수 있습니다.

<details>
<summary>정답 보기</summary>

**정답: B) JSON 본문 처리기는 암묵적으로 쓰이지 않습니다. ModSecurity 권장 규칙 200001 같은 규칙이 `application/json`에 `ctl:requestBodyProcessor=JSON`을 설정해야 하며, CRS 자체 초기화 규칙은 `application/x-amz-json-*`와 `+json` 유형만 다룹니다.**

**설명:** Coraza 문서는 JSON과 XML 처리기가 암묵적으로는 절대 쓰이지 않는다고 밝힙니다. 본문 인수는 1단계가 아니라 2단계에 존재합니다. 예외에 쓸 변수 이름은 자신의 엔진이 로그에 남기는 이름이며, Coraza는 JSON 값을 `json.`에 키 경로를 이어 붙여 이름 짓습니다.

</details>

9. `AWSManagedRulesSQLiRuleSet`에 `/api/search`를 제외하는 범위 축소 구문을 추가했습니다. `/api/search`로 가는 요청은 어떻게 되는가?
   - A) 규칙 그룹 전체와 일치하지 않는 것으로 처리되어, 헤더·쿠키·쿼리 인수 규칙을 포함한 SQL 데이터베이스 규칙이 하나도 검사하지 않습니다.
   - B) 그 요청에 대해서만 `SQLi_BODY`를 건너뜁니다.
   - C) 범위 축소 구문이 자체 변환을 적용하고, 그룹은 변환된 요청을 검사합니다.

<details>
<summary>정답 보기</summary>

**정답: A) 규칙 그룹 전체와 일치하지 않는 것으로 처리되어, 헤더·쿠키·쿼리 인수 규칙을 포함한 SQL 데이터베이스 규칙이 하나도 검사하지 않습니다.**

**설명:** 범위 축소 구문은 어떤 요청이 그룹에 도달할지만 고릅니다. 자기 변환을 그룹에 넘기지 않고 그룹의 검사 방식도 바꾸지 못합니다. JSON 필드 하나를 고치기에는 지나치게 넓습니다.

</details>

10. `RuleActionOverrides` 항목에 `SQLi_BODY` 대신 `"Name": "SQLI_BODY"`라고 썼습니다. AWS WAF는 어떻게 하는가?
   - A) 검증 오류로 웹 ACL 업데이트를 거부합니다.
   - B) 관리형 규칙 그룹에서는 재정의를 조용히 무시하므로 `SQLi_BODY`가 계속 차단합니다.
   - C) 이름을 대소문자 구분 없이 맞춰 재정의를 적용합니다.

<details>
<summary>정답 보기</summary>

**정답: B) 관리형 규칙 그룹에서는 재정의를 조용히 무시하므로 `SQLi_BODY`가 계속 차단합니다.**

**설명:** 재정의의 규칙 이름은 대소문자를 구분합니다. 관리형 규칙 그룹에서는 잘못된 이름의 재정의를 AWS WAF가 조용히 무시하며, 업데이트가 실패하는 것은 고객 소유 규칙 그룹뿐입니다. 이름은 문서에서 복사하고 로그(`overriddenAction`)로 재정의를 확인합니다.

</details>

11. CRS 이상 점수와 가장 가까운 AWS WAF 설계는?
   - A) `SensitivityLevel`을 `HIGH`로 둔 `SqliMatchStatement`.
   - B) 한도가 5인 속도 기반 규칙.
   - C) 레이블을 붙이는 Count 규칙들 뒤에, And·Or·Not으로 `LabelMatchStatement`를 쓰는 규칙을 둡니다. 이는 임계값이 있는 점수가 아니라 불리언 조합입니다.

<details>
<summary>정답 보기</summary>

**정답: C) 레이블을 붙이는 Count 규칙들 뒤에, And·Or·Not으로 `LabelMatchStatement`를 쓰는 규칙을 둡니다. 이는 임계값이 있는 점수가 아니라 불리언 조합입니다.**

**설명:** AWS WAF에는 이상 점수가 없습니다. 앞선 규칙의 레이블은 조합할 수 있지만 "약한 신호 다섯 개 중 아무 두 개"는 조합을 일일이 적어야 합니다. 민감도는 구문 하나의 탐지를 바꿀 뿐이고, 속도 기반 규칙은 신호가 아니라 요청을 셉니다.

</details>

12. `JsonBody`에 `URL_DECODE`와 `HTML_ENTITY_DECODE`를 적용한 `LOW` `SqliMatchStatement` 하나의 WCU를 추정하고, 최종 확인 수단을 고르면?
   - A) 60(기본 20, JSON 본문이라 두 배인 40, 변환마다 10). `CheckCapacity`로 확인.
   - B) 변환은 무료이므로 20.
   - C) SQL 인젝션은 항상 관리형 그룹만큼 비싸므로 200.

<details>
<summary>정답 보기</summary>

**정답: A) 60(기본 20, JSON 본문이라 두 배인 40, 변환마다 10). `CheckCapacity`로 확인.**

**설명:** 개발자 안내서는 `LOW`의 기본 비용을 20(`HIGH`는 30)으로 두고, JSON 본문이면 기본 비용을 두 배로, 텍스트 변환마다 10을 더합니다. 200 WCU는 관리형 SQL 데이터베이스 그룹의 고정 용량입니다. AWS WAF가 공유 변환을 한 번만 셀 수 있어 실제 합계는 더 작을 수 있으므로 `CheckCapacity` 값을 믿습니다.

</details>

13. `/api/search`의 `json.query` 예외에 대한 회귀 테스트 묶음에서 정상 요청은 통과했습니다. 예외가 포기한 것을 문서로 남기는 추가 케이스는?
   - A) `/api/search`의 `filters.category`에 든 알려진 악성 문자열. 걸릴 것으로 기대.
   - B) `/api/search`의 `json.query`에 든 알려진 악성 문자열. 제외된 규칙에 **걸리지 않을** 것으로 기대하고 잔여 위험으로 기록.
   - C) 초당 10,000 요청의 부하 테스트.

<details>
<summary>정답 보기</summary>

**정답: B) `/api/search`의 `json.query`에 든 알려진 악성 문자열. 제외된 규칙에 걸리지 않을 것으로 기대하고 잔여 위험으로 기록.**

**설명:** A는 예외가 필드 단위임을 증명하며 이것도 필요합니다. 하지만 무엇을 내주었는지 정확히 보여 주는 것은 B뿐이며, 그래야 백엔드의 매개변수화된 쿼리 같은 다른 통제를 책임자로 지정할 수 있습니다. 부하 테스트는 규칙 회귀 테스트 묶음에 속하지 않으며, 테스트 묶음은 격리된 테스트 인스턴스에만 실행합니다.

</details>

14. AWS WAF 테스트 웹 ACL에 cloud 모드 go-ftw를 실행하는 것이 WAF 로그 확인을 대신할 수 없는 이유는?
   - A) cloud 모드는 HTTP 상태 코드만으로 통과 여부를 판정하므로 어떤 규칙이나 레이블이 403을 만들었는지 알 수 없습니다.
   - B) cloud 모드는 요청을 보내지 않습니다.
   - C) cloud 모드는 Coraza에서만 동작합니다.

<details>
<summary>정답 보기</summary>

**정답: A) cloud 모드는 HTTP 상태 코드만으로 통과 여부를 판정하므로 어떤 규칙이나 레이블이 403을 만들었는지 알 수 없습니다.**

**설명:** 기본 모드의 go-ftw는 WAF 로그를 읽어 `expect_ids`와 `no_expect_ids`를 확인합니다. 로그에 접근할 수 없는 cloud 모드는 403인지 아닌지만 봅니다. 테스트마다 테스트 웹 ACL 로그의 `terminatingRuleId`, `ruleGroupList`, `labels`와 맞춰 봅니다.

</details>

완료 기준: 모든 답을 워크북의 규칙으로 설명하고, 예외와 테스트 케이스에는 **측정값이 아닌 풀이 시나리오**라고 표시합니다.
