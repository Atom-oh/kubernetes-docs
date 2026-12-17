# 11. WAF 규칙 엔지니어링: 규칙 해부, OWASP CRS, AWS WAF 튜닝

> **마지막 업데이트**: 2026년 12월 15일
> **실습 경계**: 책상 연습만 합니다. 가상의 로그 발췌를 읽고 예외, 규칙, 테스트 케이스를 문서로 작성할 뿐이며, 이 워크북은 웹 ACL, 규칙 그룹, WAF 엔진, 로드 밸런서, Kubernetes 객체를 만들지 않고 어떤 시스템에도 요청, 테스트, 공격 트래픽을 보내지 않습니다.
> **검증 상태**: OWASP CRS 문서(이상 점수, 편집증 수준, 오탐과 튜닝, 규칙 ID, 플러그인, 엔진 통합, 테스트), CRS 저장소의 `crs-setup.conf.example`, `REQUEST-942-APPLICATION-ATTACK-SQLI.conf`, `REQUEST-949-BLOCKING-EVALUATION.conf`, `REQUEST-901-INITIALIZATION.conf`와 회귀 테스트 한 개(2026년 11월 23일에 게시된 최신 GitHub 릴리스인 `v4.31.0` 태그에서 읽었습니다. 인용한 규칙은 `4.32.0-dev`로 표기되는 `main` 브랜치에서도 바뀌지 않았습니다. CRS 설치 문서는 아직 v4.25.0을 안내하며, 4.25.x 계열(현재 v4.25.2)은 LTS 계열입니다), go-ftw README, Coraza SecLang 문서와 JSON 본문 처리기 소스, ModSecurity v2와 v3 참조 매뉴얼 위키(프로젝트가 deprecated로 표시)와 `modsecurity.conf-recommended`, AWS WAF 개발자 안내서(2026년 7월 29일의 사전 파싱·텍스트 변환 페이지, 동적 레이블 보간 페이지, `LATEST` 버전 페이지 포함)와 API 참조를 확인했습니다. 2026년 7월 29일에 추가된 텍스트 변환 10개의 이름은 유효한 `Type` 값을 모두 나열하는 [AWS WAF API 참조의 `TextTransformation` 페이지](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html)에서 확인했으며, 발표문과 안내서 문서 기록은 개수와 일부 이름만 밝힙니다. AWS SDK for Python(botocore)의 `wafv2` 모델도 이를 뒷받침합니다. `TextTransformationType` 열거형 값은 릴리스 1.42.97에서 21개, 1.43.126에서 31개입니다. **검증하지 못한 것:** AWS WAF의 SQL 인젝션과 XSS 구문이 어떤 탐지 엔진을 쓰는지(AWS가 밝히지 않음), 과제의 검색어가 실제로 libinjection이나 AWS 규칙에 걸리는지(시나리오상의 사실로 둠), ModSecurity가 JSON 인수에 붙이는 이름(본문의 이름은 Coraza 소스 기준), `NONE` 텍스트 변환이 WCU를 더하는지 여부입니다. 규칙을 배포하거나 요청을 보내지 **않았으며**, 이 워크북의 모든 로그는 가상입니다.

이 워크북을 마치면 어떤 WAF 규칙이든 네 가지 결정(어디를 볼지, 어떻게 정규화할지, 어떻게 일치시킬지, 무엇을 할지)으로 읽고, 작은 SecLang 규칙을 쓰고 읽으며, OWASP Core Rule Set(CRS)이 약한 신호 여러 개를 어떻게 하나의 차단 결정으로 바꾸는지 설명하고, 같은 의도를 AWS WAF 구문과 레이블로 표현하고, 가장 좁은 예외와 그 예외가 구멍을 만들지 않았음을 증명하는 회귀 테스트로 오탐을 없앨 수 있어야 합니다.

**앞선 두 장이 이미 다룬 내용(여기서 반복하지 않음):**

- [워크북 09](./09-edge-security-waf-ddos.md): 위협 계층과 공격별로 멈추는 곳, OWASP Top 10 2021과 관리형 규칙 그룹의 대응, AWS WAF 모델(웹 ACL, 범위, 우선순위, 동작, 속도 기반 규칙, 레이블, 두 가지 재정의 스위치, WCU, 전파), Shield Standard와 Advanced, 오리진 은닉, 로깅 신호, 롤백 조건이 있는 count 모드 규칙 계획.
- [WAF·엣지·API 보안](../../security/14-waf-edge-api-security.md): WAF, NGFW, 애플리케이션 인가의 구분, 오리진 보호 옵션, 규칙 순서와 종료 동작, 요청 본문과 초과 크기 한도, 클라이언트 IP와 속도 기반 규칙, 로그 필드와 장애 정책, 카나리 규칙을 쓰는 안전한 배포.

**이 워크북이 더하는 내용:** 규칙 해부, 요청 구성 요소와 텍스트 변환, 연산자와 탐지 라이브러리, SecLang 문법과 단계, CRS 이상 점수와 편집증 수준, CRS 규칙 예외, AWS WAF 구문 유형, 조합 도구로서의 범위 축소 구문과 레이블, 관리형 규칙 그룹 재정의와 버전, WCU 예산, CRS와 AWS WAF의 대응과 그 한계, 오탐 튜닝 방법, 규칙 회귀 테스트.

관련 자료: AWS WAF가 보호할 수 있는 관리형 Envoy 로드 밸런서는 [Elastic Load Balancing for Envoy](../08-elb-for-envoy.md)에, L3/L4 스위칭과 서버 로드 밸런싱 내부 구조는 [워크북 10](./10-l3-l4-switching-load-balancing.md)에 있습니다. 기준 엣지 경로(CloudFront, VPC 오리진, **internal** ALB)는 [워크북 08](./08-cdn-edge-delivery.md#edge-origin-path)에 있으며 이 장은 그 경로를 바꾸지 않습니다.

**준비 조건:** 텍스트 편집기와 아래에 링크한 문서만 있으면 됩니다. AWS 계정, WAF 엔진, 테스트 서버는 필요 없습니다. 나중에 직접 구축한다면 비용, 정리, 테스트 계획 승인은 학습자 본인의 책임이며, 공격 문자열을 담은 회귀 테스트는 본인이 소유한 격리된 테스트 인스턴스에만 실행합니다.

## 1. 질문을 정하고 읽기

시험 범위는 읽을 범위를 정하는 데만 씁니다. 숫자와 동작은 첫 열의 공식 문서로 확인합니다.

| 읽을 것 | 대응하는 시험 범위 | 자신의 말로 답할 질문 |
|---|---|---|
| [CRS: Anomaly scoring](https://coreruleset.org/docs/2-how-crs-works/2-1-anomaly_scoring/index.html), [CRS: Paranoia levels](https://coreruleset.org/docs/2-how-crs-works/2-2-paranoia_levels/index.html) | ANS-C01 Domain 4, Task 4.1(일반 위협과 완화 전략) | 동작이 `block`인 CRS 탐지 규칙이 왜 스스로는 요청을 차단하지 않는가? |
| [CRS: False positives and tuning](https://coreruleset.org/docs/2-how-crs-works/2-3-false-positives-and-tuning/index.html) | Domain 4, Task 4.1 | 네 가지 예외 유형 중 보호를 가장 적게 없애는 것은 무엇이며 어느 파일에 두는가? |
| [Coraza: SecLang actions](https://coraza.io/docs/seclang/actions/), [Coraza: Transformations](https://coraza.io/docs/seclang/transformations/), [Coraza: Execution flow](https://coraza.io/docs/seclang/execution-flow/) | Domain 4, Task 4.1 | `t:` 변환의 순서가 왜 규칙이 탐지할 수 있는 것을 바꾸는가? |
| [AWS WAF: Text transformations](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-transformation.html), [SQL injection attack rule statement](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-sqli-match.html), [Scope-down statements](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-scope-down-statements.html) | Domain 4, Task 4.1 | 관리형 규칙 그룹의 범위 축소 구문은 그 구문과 일치하지 않는 요청을 어떻게 처리하는가? |
| [AWS WAF: Monitoring and tuning](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html), [Versioned managed rule groups](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning.html) | Domain 4, Task 4.2(모니터링, 로깅, 감사) | 관리형 규칙을 계속 실행하고 그 레이블을 이후 규칙이 쓸 수 있게 두는 오탐 완화 방법은 무엇인가? |

읽은 뒤에는 지금 운영 중인 규칙 하나(엔진 무관)를 골라 2절의 네 가지 결정을 한 줄씩 적어 봅니다. 변환 순서를 말하지 못하면 그 규칙이 무엇을 놓치는지도 말할 수 없습니다.

<a id="rule-anatomy"></a>

## 2. WAF 규칙의 해부

제품과 상관없이 모든 WAF 규칙은 네 가지를 결정합니다. 이를 따로 적어 보는 것이 우회와 오탐을 함께 찾는 가장 빠른 방법입니다.

```mermaid
flowchart LR
    R["HTTP 요청"] --> C["1. 구성 요소<br/>어디를 볼지"]
    C --> T["2. 변환<br/>어떻게 정규화할지"]
    T --> O["3. 연산자<br/>어떻게 일치시킬지"]
    O --> A["4. 동작<br/>무엇을 할지, 로그, 레이블"]
```

**1. 요청 구성 요소(어디를 볼지).** 규칙은 요청의 한 부분만 검사합니다. URI 경로, 쿼리 문자열 전체나 개별 쿼리 인수, 이름을 지정한 헤더나 전체 헤더, 쿠키, 원시 본문, JSON(또는 폼 필드, XML)으로 파싱한 본문 가운데 하나입니다. 이 선택이 적용 범위와 비용을 함께 정합니다. SecLang의 `ARGS`(모든 인수)나 AWS WAF의 `AllQueryArguments`에 거는 규칙은 모든 인수를 보지만, 이름을 지정한 인수 하나에 거는 규칙보다 비용과 오탐이 큽니다. 본문 규칙은 엔진이 넘겨받은 만큼만 봅니다. AWS WAF는 리소스 유형별 한도까지만 본문을 검사하고([security/14 4절](../../security/14-waf-edge-api-security.md)), JSON 필드는 엔진이 본문을 JSON으로 파싱했을 때만 존재합니다(3절).

**2. 변환(어떻게 정규화할지).** 공격자는 리터럴 패턴이 일치하지 않도록 페이로드를 인코딩하고, 애플리케이션은 그것을 디코딩해서 씁니다. 변환은 일치 검사 전에 그 인코딩을 되돌립니다.

| 목적 | SecLang(`t:`) | AWS WAF(`Type`) |
|---|---|---|
| 퍼센트 디코딩 | `urlDecode`, `urlDecodeUni` | `URL_DECODE`, `URL_DECODE_UNI` |
| 대소문자 통일 | `lowercase`, `uppercase` | `LOWERCASE`, `UPPERCASE` |
| HTML 엔티티(`&lt;`, `&#x3c;`) | `htmlEntityDecode` | `HTML_ENTITY_DECODE` |
| 연속 공백을 공백 하나로 | `compressWhitespace` | `COMPRESS_WHITE_SPACE` |
| 공백 전부 제거 또는 양끝 다듬기 | `removeWhitespace`, `trim`, `trimLeft`, `trimRight` | `REMOVE_WHITESPACE`, `TRIM`, `TRIM_LEFT`, `TRIM_RIGHT` |
| 널 바이트 | `removeNulls` | `REMOVE_NULLS` |
| Base64 | `base64Decode` | `BASE64_DECODE`, `BASE64_DECODE_EXT` |
| 명령줄 난독화 | `cmdLine` | `CMD_LINE`, `CMD_LINE_UNIX`, `CMD_LINE_WIN` |
| JavaScript 이스케이프 | `jsDecode` | `JS_DECODE`, `JS_DECODE_EXT` |
| 주석 시퀀스(`/* */`, `--`, `#`) | `replaceComments`, `removeCommentsChar` | `REPLACE_COMMENTS`, `REMOVE_COMMENTS_CHAR` |
| 값의 해시 | `md5`, `sha1` | `MD5`, `SHA256` |
| 경로 정규화(`/a/./b/../c`) | `normalizePath` | `NORMALIZE_PATH`, `NORMALIZE_PATH_WIN` |
| 변환 없음 | `t:none`(상속된 변환을 지움) | `NONE` |

[2026년 7월 29일 발표](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-waf/)에 따르면 AWS WAF는 텍스트 변환 10개를 추가했으며, 발표문은 Uppercase, Trim, Remove Whitespace, SHA256과 운영체제별 명령줄·JavaScript 디코딩을 예로 듭니다. 다른 텍스트 변환과 마찬가지로 하나에 10 WCU입니다. API 값으로는 `UPPERCASE`, `TRIM`, `TRIM_LEFT`, `TRIM_RIGHT`, `REMOVE_WHITESPACE`, `REMOVE_COMMENTS_CHAR`, `SHA256`, `CMD_LINE_UNIX`, `CMD_LINE_WIN`, `JS_DECODE_EXT`입니다(모두 [API 참조](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html)에 유효한 `Type` 값으로 나열되어 있습니다. AWS SDK의 `wafv2` 모델에서 botocore 1.43.126에는 이 10개가 있고 1.42.97에는 없어, 발표문의 개수와 예시 이름과 일치합니다). 변형끼리는 서로 바꿔 쓸 수 없습니다.

- **명령줄.** `CMD_LINE`은 `\`, `"`, `'`, `^`를 모두 지웁니다. `CMD_LINE_UNIX`는 `\`, `"`, `'`를 지우되 `^`는 남기고 양끝 공백도 다듬습니다. `CMD_LINE_WIN`은 `"`, `'`, `^`, 백틱을 지우고 캐럿 줄 이음을 한 단위로 없애며, 단일 백슬래시는 남겨 `c:\windows\system32\cmd.exe`가 보존됩니다. 명령을 실행할 셸에 맞는 것을 고릅니다.
- **JavaScript.** `JS_DECODE_EXT`는 `\\`, `\/`, `\'`, `\"`를 디코딩하지만 `\d`, `\w` 같은 알 수 없는 이스케이프는 그대로 두므로 `\windows` 같은 Windows 경로가 바뀌지 않습니다.
- **해시.** Coraza에는 SHA-256 없이 `md5`와 `sha1`만 있으므로, 해시 값을 비교하는 SecLang 규칙은 `SHA256`으로 그대로 옮겨지지 않고 반대도 마찬가지입니다.

**순서가 중요합니다.** Coraza는 변환을 "규칙에 나타난 순서대로" 적용하며, 다른 순서로 수행하면 "숙련된 공격자가 탐지를 우회할 수 있다"고 경고합니다. AWS WAF는 `Priority` 값이 낮은 것부터 높은 것 순으로 적용합니다. 이유를 보여 주는 예 두 가지입니다.

- **이중 인코딩.** 작은따옴표 `'`는 한 번 인코딩하면 `%27`, 두 번 인코딩하면 `%2527`입니다(`%25`가 퍼센트 기호 자체). 경로상의 디코딩 횟수는 **엔진 자신의 디코딩까지** 모두 셉니다. Coraza의 `urlDecode` 설명은 이 변환을 "이미 URL 디코딩된 변수(요청 매개변수 등)에는 쓰지 말라, URL 디코딩을 두 번 하려는 의도가 아니라면"이라고 경고합니다. 즉 SecLang에서 `ARGS`는 이미 한 번 디코딩된 상태로 들어오며, 거기에 `t:urlDecode`를 걸면 두 번째 디코딩입니다. 애플리케이션이 WAF 전체보다 더 많이 디코딩한다면(예: 프록시가 한 번, 프레임워크가 또 한 번) WAF는 `%27`을 보는데 애플리케이션은 `'`를 받아 규칙이 우회됩니다. 반대로 애플리케이션보다 더 많이 디코딩하면, 리터럴 `%25`가 든 정상 데이터가 애플리케이션이 받지도 않는 값으로 바뀌어 오탐의 원인이 됩니다. 디코딩 횟수는 애플리케이션에 맞춥니다.
- **겹친 인코딩.** `%26lt%3B`는 HTML 엔티티 `&lt;`(즉 `<`)를 URL 인코딩한 것입니다. URL 디코딩을 먼저, HTML 엔티티 디코딩을 나중에 하면 규칙은 `<`를 봅니다. 순서를 뒤집으면 엔티티 디코더는 엔티티를 찾지 못하고, 이어서 URL 디코더가 `&lt;`를 만들어 `<`를 찾는 규칙은 놓칩니다. 일반 원칙은 바깥 인코딩부터 애플리케이션과 같은 순서로 풀고, 그다음 대소문자와 공백을 정리하고, 마지막에 일치를 검사하는 것입니다.

<a id="parser-differentials"></a>

**파서 차이와 사전 파싱 변환.** 불일치는 디코딩만이 아닙니다. WAF와 애플리케이션이 같은 쿼리 문자열을 서로 다른 인수로 나누면 *파서 차이*(parser differential)가 생깁니다. AWS는 파서 차이 공격과 *HTTP 매개변수 오염*(HPP)을, 공격자가 쿼리 문자열 구분자를 인코딩하거나 조작해 검사 규칙을 우회하는 것으로 설명합니다. AWS WAF 문서가 짚는 구분자 동작은 단순한 `&` 분리와 다른 두 가지입니다. 중복 키를 배열로 합치는 백엔드(.NET, API Gateway, Express.js를 예로 듦)와, `;`를 `&`처럼 구분자로 보는 서비스(API Gateway REST API를 예로 듦)입니다.

[2026년 7월 29일 발표](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-waf/) 이후 `PreParseTextTransformations`는 AWS WAF가 원시 쿼리 문자열을 인수로 파싱하기 **전에** 정규화합니다. `SingleQueryArgument`나 `AllQueryArguments`에서만 쓸 수 있고, 구문당 10개까지이며, 하나마다 10 WCU가 더해지고, 표준 `TextTransformations`보다 먼저 실행됩니다. 기본값 `NONE`은 원시 문자열을 그대로 파서에 넘깁니다. 선택지는 다음과 같습니다.

| 사전 파싱 유형 | 효과 | 백엔드가 이럴 때 사용 |
|---|---|---|
| `URL_DECODE`, `URL_DECODE_UNI` | `%HH`(와 `%uHHHH`)를 먼저 디코딩하므로 `%26`, `%3D`가 새 `&`, `=` 경계가 될 수 있음 | 나누기 전에 디코딩함 |
| `COMBINE_DUPLICATE_QUERY_ARGS_BY_COMMA` | 중복 키의 값을 첫 위치에 쉼표로 이은 하나의 값으로 합침: `a=1&b=2&a=3`이 `a=1,3&b=2`가 됨 | 중복 키를 배열로 합침 |
| `REPLACE_SEMICOLONS_WITH_AMPERSANDS` | 파싱 전에 모든 `;`를 `&`로 바꿈 | `;`를 구분자로 봄 |

디코딩 횟수에서 본 원칙이 여기에도 적용됩니다. 최악의 경우가 아니라 백엔드에 맞춥니다. 위 설명에서 추론하면, 먼저 나누고 나중에 디코딩하는 백엔드 앞에 사전 파싱 `URL_DECODE`를 두면 애플리케이션이 보지 않는 경계를 WAF가 보게 되어, 차이를 없애는 대신 새로 만듭니다. JSON 본문에서는 AWS WAF가 JSON을 파싱해 검사할 요소를 뽑은 뒤에 변환을 적용합니다.

**3. 연산자(어떻게 일치시킬지).** 저렴하고 정확한 것부터 일반적인 것 순서입니다.

| 연산자 계열 | SecLang | AWS WAF | 주 용도 |
|---|---|---|---|
| 완전 일치, 접두, 접미 | `@streq`, `@beginsWith`, `@endsWith` | `ByteMatchStatement`의 `EXACTLY`, `STARTS_WITH`, `ENDS_WITH` | 경로, 메서드, 헤더 값 |
| 부분 문자열, 단어 | `@contains` | `ByteMatchStatement`의 `CONTAINS`, `CONTAINS_WORD` | 알려진 문자열 |
| 여러 리터럴 문자열 | `@pm`(Aho-Corasick, 대소문자 무시) | `RegexPatternSetReferenceStatement` 또는 여러 바이트 일치 | 키워드 목록 |
| 정규식 | `@rx`(Coraza는 RE2 문법) | `RegexMatchStatement`, `RegexPatternSetReferenceStatement`(예외가 있는 libpcre 문법) | 구조가 있는 패턴 |
| 공격 탐지 라이브러리 | `@detectSQLi`, `@detectXSS`(libinjection) | `SqliMatchStatement`(민감도 `LOW` 또는 `HIGH`), `XssMatchStatement` | 정규식으로 표현하기 어려운 인젝션 유형 |
| 크기, 주소, 지역 | `@gt`, `@ipMatch` | `SizeConstraintStatement`, `IPSetReferenceStatement`, `GeoMatchStatement` | 한도와 출발지 |

정규식 방언이 다릅니다. Coraza(RE2)에서 CRS 규칙으로 동작하는 패턴이 AWS WAF(문서화된 예외가 있는 libpcre)에서 그대로 유효하다는 보장은 없고 반대도 마찬가지입니다. 패턴은 실제로 실행할 엔진에서 시험합니다.

**libinjection**은 입력을 SQL이나 HTML 토큰으로 나눈 뒤 그 토큰 순서가 인젝션처럼 보이는지 판정하는 라이브러리입니다. Coraza 문서는 `@detectSQLi`와 `@detectXSS`가 이를 쓴다고 밝히고, CRS 규칙 942100은 `@detectSQLi`를 호출합니다. AWS는 SQL 인젝션과 XSS 구문이 무엇을 탐지하는지는 설명하지만 어떤 엔진을 쓰는지는 밝히지 않으므로, "AWS가 libinjection을 쓴다"는 말은 알 수 없는 사실로 둡니다.

**4. 동작(무엇을 할지, 무엇을 기록하고 표시할지).** 동작은 평가를 끝낼지(block, deny, allow) 계속할지(pass, count), 무엇을 기록할지, 이후 규칙을 위해 어떤 메타데이터(CRS 이상 점수 변수, AWS WAF 레이블)를 남길지를 정합니다. 핵심은 조합입니다. **점수만 더하거나 레이블만 붙이는** 규칙은 다른 규칙과 묶어, 어느 한 규칙만으로는 안전하게 내릴 수 없는 결정을 만들 수 있습니다. AWS 동작의 의미는 [워크북 09 5절](./09-edge-security-waf-ddos.md)에, 순서의 함정은 [security/14 3절](../../security/14-waf-edge-api-security.md)에 있습니다.

<a id="seclang"></a>

## 3. ModSecurity와 Coraza SecLang

ModSecurity(v2, 그리고 라이브러리 형태인 v3 libModSecurity)와 Coraza는 같은 규칙 언어인 SecLang을 읽습니다. CRS 문서는 ModSecurity v2를 참조 구현으로 두고, ModSecurity v3가 CRS 단위 테스트의 2~4%에서 실패하며, Coraza는 CRS v4 테스트 묶음을 모두 통과한다고 설명합니다. ModSecurity 위키의 참조 매뉴얼은 프로젝트가 deprecated로 표시했으므로, 이 절은 두 문서가 일치하는 부분을 Coraza 문서 기준으로 인용합니다.

**문법:** `SecRule VARIABLES OPERATOR [ACTIONS]`. 변수는 요청 구성 요소입니다(`ARGS`, `ARGS_NAMES`, `REQUEST_HEADERS:User-Agent`, `REQUEST_COOKIES`, 쿼리 문자열을 뺀 경로인 `REQUEST_FILENAME`, 쿼리 문자열을 포함한 `REQUEST_URI`). 연산자를 생략하면 `@rx`를 씁니다.

**단계(phase).** 모든 규칙은 다섯 단계 중 하나에서 실행됩니다.

| 단계 | 이름 | 사용 가능한 데이터 | 이 단계에서 차단할 수 있는가? |
|---|---|---|---|
| 1 | 요청 헤더 | 연결 정보, URI와 쿼리 인수, 요청 헤더 | 예 |
| 2 | 요청 본문 | 폼 필드, multipart, JSON과 XML 인수, 원시 본문 | 예 |
| 3 | 응답 헤더 | 응답 상태와 헤더 | 예(요청은 이미 백엔드에 도달) |
| 4 | 응답 본문 | 응답 본문 | 예(백엔드는 이미 일을 마침) |
| 5 | 로깅 | 전부 | **아니요**: Coraza는 이 단계를 비중단(not disruptive)으로 설명하며 응답이 이미 전송된 뒤 실행될 수도 있습니다 |

JSON 필드를 검사하는 규칙은 2단계에서 실행해야 합니다. 1단계에서는 본문이 아직 파싱되지 않았기 때문입니다.

**CRS를 읽는 데 필요한 동작:**

| 동작 | 의미 |
|---|---|
| `id:N` | 필수이며 숫자이고 고유해야 함. `1`~`99,999`는 로컬 용도, `900,000`~`999,999`는 OWASP CRS용으로 예약 |
| `phase:N` | 다섯 단계 중 하나. Coraza는 생략 시 2단계 |
| `t:none,t:...` | `t:none`은 상속된 변환을 지우고 나머지는 적힌 순서대로 실행 |
| `severity:'CRITICAL'` | 텍스트 값 `EMERGENCY`(0)~`DEBUG`(7). CRS는 `CRITICAL`, `ERROR`, `WARNING`, `NOTICE`를 씀 |
| `deny` | 규칙 처리를 멈추고 트랜잭션을 가로챔(Coraza: `status`가 없으면 403) |
| `block` | 자리 표시자. 직전 `SecDefaultAction`에 정의된 중단 동작을 수행 |
| `pass` | 일치해도 다음 규칙으로 계속 |
| `chain` | 다음 규칙도 일치해야 함(논리 AND). `id`와 중단 동작은 체인 시작 규칙에만 둠 |
| `setvar` | 변수를 만들거나 갱신(예: 이상 점수 더하기) |
| `ctl` | 이 트랜잭션에 한해 엔진 설정을 바꿈(예: 규칙이나 대상 제거) |
| `capture`, `msg`, `tag`, `log`, `nolog` | 정규식 그룹 캡처, 메시지, 분류 태그, 로깅 |

**`block`과 `deny`의 차이가 CRS를 읽는 열쇠입니다.** CRS 탐지 규칙은 `block`을 씁니다. CRS의 `crs-setup.conf.example`은 `SecDefaultAction "phase:2,log,auditlog,pass"`(다른 단계도 같은 형태)를 설정하므로, 탐지 규칙의 `block`은 "기록하고 통과"를 뜻합니다. `deny`를 쓰는 것은 차단 평가 규칙뿐입니다(4절).

**작은 규칙 두 개.** 첫째는 ModSecurity의 `modsecurity.conf-recommended`에 있는 규칙으로, 엔진에 JSON 본문을 파싱하라고 지시합니다. Coraza 문서는 JSON과 XML 본문 처리기가 "암묵적으로는 절대 쓰이지 않는다"고 밝히므로, 이런 규칙이 없으면 JSON 필드는 인수가 되지 않습니다.

```apache
SecRule REQUEST_HEADERS:Content-Type "^application/json" \
     "id:'200001',phase:1,t:none,t:lowercase,pass,nolog,ctl:requestBodyProcessor=JSON"
```

CRS 자체(`REQUEST-901-INITIALIZATION.conf`의 901360, 901370)는 `application/x-amz-json-1.0`, `1.1`과 `+json` 미디어 유형에 JSON 처리기를 켜지만 일반 `application/json`에는 켜지 않습니다. 일반 JSON은 위와 같은 엔진 설정에 달려 있습니다. Coraza 본문 처리기 소스에 따르면 JSON 처리기는 값마다 `json.`에 키 경로를 점으로 이은 이름을 붙입니다(`{"filters":{"category":"books"}}`는 `ARGS:json.filters.category`). **변수 이름은 짐작하지 말고 항상 자신의 엔진 로그에서 그대로 옮깁니다.**

둘째는 이 워크북용으로 작성한 로컬 규칙(로컬 범위 ID)으로, 단계, 체인, 체인 시작 규칙의 중단 동작을 보여 줍니다.

```apache
SecRule REQUEST_METHOD "@streq POST" \
    "id:10020,phase:1,deny,log,msg:'POST to retired API version',severity:'NOTICE',chain"
    SecRule REQUEST_FILENAME "@beginsWith /api/v1/" "t:none"
```

메서드가 `POST`**이고** 경로가 `/api/v1/`로 시작할 때만 거부합니다. `deny`를 쓰므로 즉시 차단하며 CRS 이상 점수에는 참여하지 않습니다. 정책 규칙에는 의도적인 선택이지만 공격 탐지 규칙에는 맞지 않습니다.

**엔진 모드.** `SecRuleEngine On`은 규칙을 처리하고, `Off`는 처리하지 않으며, `DetectionOnly`는 규칙을 처리하되 중단 동작은 절대 실행하지 않습니다. `DetectionOnly`는 규칙 전체에 대한 AWS WAF Count에 해당합니다.

<a id="crs-anomaly-scoring"></a>

## 4. OWASP CRS v4: 이상 점수와 편집증 수준

**이상 점수(anomaly scoring).** CRS 탐지 규칙은 차단하지 않습니다. 일치한 규칙마다 `setvar`로 트랜잭션 점수에 값을 더하고, 별도의 평가가 합계를 임계값과 비교합니다.

1. 요청 규칙(1·2단계)을 모두 실행하고 각 규칙이 인바운드 점수를 더합니다.
2. `REQUEST-949-BLOCKING-EVALUATION.conf`가 인바운드 점수를 `tx.inbound_anomaly_score_threshold`와 비교합니다. 규칙 949110(2단계)은 점수가 임계값 이상이면 `deny`합니다.
3. 응답 규칙(3·4단계)을 모두 실행합니다.
4. `RESPONSE-959-BLOCKING-EVALUATION.conf`가 아웃바운드 점수를 `tx.outbound_anomaly_score_threshold`와 비교합니다. 아웃바운드 차단은 응답을 돌려주지 않는다는 뜻일 뿐, 백엔드는 이미 요청을 처리했습니다.

| 기본값 | 값 | 출처 |
|---|---|---|
| 인바운드 임계값 | 5 | `crs-setup.conf.example` 규칙 900110, CRS 이상 점수 문서 |
| 아웃바운드 임계값 | 4 | 같음 |
| `CRITICAL` 점수 | 5(`tx.critical_anomaly_score`) | CRS 이상 점수 문서 |
| `ERROR` 점수 | 4(`tx.error_anomaly_score`) | 같음 |
| `WARNING` 점수 | 3(`tx.warning_anomaly_score`) | 같음 |
| `NOTICE` 점수 | 2(`tx.notice_anomaly_score`) | 같음 |

기본값으로 계산해 보면 `CRITICAL` 하나(5)는 5에 도달해 거부됩니다. `WARNING` 하나(3)만으로는 거부되지 않습니다. `WARNING` 두 개(3 + 3 = 6)는 거부되고, `WARNING`과 `NOTICE`(3 + 2 = 5)도 거부됩니다. 이것이 점수 방식의 요점입니다. 하나씩은 허용되는 약한 신호 여러 개가 함께 차단을 만들 수 있습니다. 선택 설정인 조기 차단(`tx.early_blocking`, 규칙 900120)은 1단계와 3단계 뒤에 판정을 하나씩 더합니다.

각 규칙이 `SecDefaultAction`을 deny로 바꿔 스스로 차단하던 예전 "전통" 방식에 대해 CRS는 "3.0부터 이상 점수가 기본 탐지 방식이며 전통 탐지 방식은 권장하지 않는다(discouraged)"고 설명합니다.

`v4.31.0` 릴리스 태그의 규칙 942100은 다음과 같이 읽습니다.

| 부분 | 값 |
|---|---|
| 변수 | `REQUEST_COOKIES`, `REQUEST_COOKIES_NAMES`, `REQUEST_HEADERS:User-Agent`, `REQUEST_HEADERS:Referer`, `ARGS_NAMES`, `ARGS`, `XML:/*`, `XML://@*` |
| 연산자 | `@detectSQLi`(libinjection) |
| 변환 | `t:none,t:utf8toUnicode,t:urlDecodeUni,t:removeNulls` |
| 동작 | `phase:2`, `block`, `capture`, `multiMatch`, `severity:'CRITICAL'`, 태그 `paranoia-level/1` |
| 점수 | `setvar:'tx.inbound_anomaly_score_pl1=+%{tx.critical_anomaly_score}'` |

즉 942100이 한 번 일치하면 편집증 수준 1 점수에 5가 더해지고, 그것만으로 기본 임계값에 도달합니다. 실제로는 942100이 즉시 차단처럼 동작하며, 그래서 오탐의 흔한 원인이 됩니다.

<a id="paranoia-levels"></a>

**편집증 수준(paranoia level).** 탐지 규칙은 네 수준 중 하나에 속합니다.

| 수준 | CRS 설명 |
|---|---|
| PL1 | 오탐을 걷어 낼 필요가 최소인 기본 보안("Baseline security with a minimal need to tune away false positives"). 기본값 |
| PL2 | 실제 사용자 데이터가 오갈 때 적합한 규칙 |
| PL3 | 오탐이 많은 온라인 뱅킹 수준의 보안 |
| PL4 | "crown jewels"를 지킬 만큼 강한(편집증적인) 규칙 |

v4의 `crs-setup.conf.example`은 변수 두 개를 씁니다. `tx.blocking_paranoia_level`(규칙 900000)은 어떤 수준이 임계값 점수에 들어가는지를 정합니다. `tx.detection_paranoia_level`(규칙 900001)은 어떤 수준을 실행할지를 정하며, 기본값은 차단 수준과 같고 차단 수준보다 "낮으면 안 됩니다". CRS의 편집증 수준 문서는 두 번째 개념을 **실행(executing) 편집증 수준**이라고 부릅니다. 차단 수준보다 높은 수준의 규칙은 실행되고 기록되지만 "이상 점수 임계값에는 절대 들어가지 않습니다". 점수는 수준별로 따로 쌓입니다. 요청은 `tx.inbound_anomaly_score_pl1`~`tx.inbound_anomaly_score_pl4`, 응답은 `tx.outbound_anomaly_score_pl1`~`tx.outbound_anomaly_score_pl4`에 쌓입니다. 규칙 949052~949063이 차단 수준까지의 점수를 `tx.blocking_inbound_anomaly_score`에 합산하고, 규칙 949110이 이 합계를 인바운드 임계값과 비교합니다. CRS 이상 점수 문서의 예시는 아직 v3 이름인 `tx.anomaly_score_pl1`을 보여 주지만, v4 규칙 파일은 위 이름을 씁니다.

**왜 PL1부터 튜닝하는가.** 수준이 오를수록 규칙과 오탐이 늘어납니다. PL1이 깨끗해지기 전에 수준을 올리면 어떤 예외가 어느 수준 때문인지 구분할 수 없습니다. 문서화된 순서는 다음과 같습니다.

1. PL1을 차단 상태로 두고 예외(5절)로 오탐을 정리합니다.
2. 탐지 수준을 차단 수준보다 하나 높입니다. 새 규칙은 기록만 되고 점수에는 들어가지 않습니다.
3. 그 로그를 보고 새 수준의 오탐에 대한 예외를 작성합니다.
4. 차단 수준을 올립니다.

CRS는 반대로 임계값을 올려 오탐을 견디는 방식을 "직관에 반하고 나쁜 관행"이라고 하며, 기본값보다 높은 임계값은 "상당수의 공격"을 통과시킨다고 경고합니다. 예외는 하나입니다. 튜닝 초기에 **일시적으로** 아주 높은 임계값(문서는 10000까지 언급)으로 시작해 점차 낮추는 방식입니다.

**규칙 ID 범위와 파일 구성.** CRS는 ID 900,000~999,999를 예약합니다. 파일마다 1,000개 단위 ID 블록을 쓰고 파일 번호가 ID에 들어갑니다(`REQUEST-942-...`의 규칙은 `942xxx`). 튜닝할 때 가장 많이 보는 파일은 다음과 같습니다.

| 파일 | 내용 |
|---|---|
| `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf.example` | 런타임 예외(5절) |
| `REQUEST-901-INITIALIZATION.conf` | 기본값, 본문 처리기 선택 |
| `REQUEST-911`~`REQUEST-922` | 메서드 강제, 스캐너 탐지, 프로토콜 강제와 공격, multipart |
| `REQUEST-930`~`REQUEST-934` | LFI, RFI, RCE, PHP, 일반 공격 |
| `REQUEST-941-APPLICATION-ATTACK-XSS.conf` | XSS |
| `REQUEST-942-APPLICATION-ATTACK-SQLI.conf` | SQL 인젝션 |
| `REQUEST-943`, `REQUEST-944` | 세션 고정, Java |
| `REQUEST-949-BLOCKING-EVALUATION.conf` | 인바운드 판정 |
| `RESPONSE-950`~`RESPONSE-956` | 데이터 유출 |
| `RESPONSE-959-BLOCKING-EVALUATION.conf` | 아웃바운드 판정 |
| `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf.example` | 설정 시점 예외(5절) |

<a id="crs-exclusions"></a>

## 5. CRS 규칙 예외: 보호를 가장 적게 없애기

규칙 예외(rule exclusion)는 정해진 맥락에서 CRS가 어떤 규칙을 실행하지 않거나, 그 규칙으로 특정 변수를 검사하지 않도록 지시합니다. CRS 문서는 네 가지를 설명합니다.

| | 규칙 전체(또는 태그) | 규칙(또는 태그)의 변수 하나 |
|---|---|---|
| **설정 시점**(모든 요청에 적용) | `SecRuleRemoveById`, `SecRuleRemoveByTag` | `SecRuleUpdateTargetById`, `SecRuleUpdateTargetByTag` |
| **런타임**(`ctl`을 쓰는 `SecRule`이 요청마다 판단) | `ctl:ruleRemoveById`, `ctl:ruleRemoveByTag` | `ctl:ruleRemoveTargetById`, `ctl:ruleRemoveTargetByTag` |

**위치는 선택 사항이 아닙니다.** 런타임 예외는 영향을 줄 규칙보다 **먼저** 실행되어야 하므로 `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`에 둡니다. 설정 시점 예외는 규칙이 정의된 **뒤에** 와야 하므로 `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf`에 둡니다. Coraza도 `SecRuleRemoveById`는 규칙을 불러오는 `Include` 뒤에 나와야 한다고 설명합니다.

**가장 좁은 예외**는 위 표 오른쪽 아래 칸에 조건을 붙인 것입니다. **한 경로**(가능하면 한 메서드)에서만 **한 규칙**이 **변수 하나**를 검사하지 않게 합니다. CRS 문서의 런타임 예외 예시가 바로 이 형태입니다.

```apache
SecRule REQUEST_URI "@beginsWith /dynamic/new_post" \
    "id:1020,phase:1,pass,t:none,nolog,ctl:ruleRemoveTargetById=941150;ARGS:text_input"
```

URI가 `/dynamic/new_post`로 시작하는 요청에서만 규칙 941150이 `ARGS:text_input`을 검사하지 않는다는 뜻입니다. 941150은 다른 모든 변수를 여전히 검사하고, 다른 모든 경로에서는 `text_input`도 여전히 검사합니다. 이 예외 규칙은 941150이 실행되는 2단계보다 앞선 1단계에서 실행되고, 로컬 범위 ID를 씁니다.

넓은 것(피할 것)부터 좁은 것(선호할 것) 순서입니다.

| 변경 | 잃는 보호 |
|---|---|
| `SecRuleEngine DetectionOnly` 또는 임계값 영구 상향 | 모든 요청의 모든 규칙 |
| `SecRuleRemoveByTag "attack-sqli"` | 모든 곳의 모든 SQLi 규칙 |
| `SecRuleRemoveById 942100` | 모든 곳의 규칙 하나 |
| 한 경로에 `ctl:ruleRemoveById=942100` | 한 경로에서 모든 변수에 대한 규칙 하나 |
| `SecRuleUpdateTargetById 942100 "!ARGS:json.query"` | 모든 경로에서 규칙 하나의 변수 하나 |
| 한 경로에 `ctl:ruleRemoveTargetById=942100;ARGS:json.query` | 한 경로에서 규칙 하나의 변수 하나 |

CRS와 Coraza 문서의 주의 사항입니다.

- 대상 예외는 체인의 첫 규칙에만 적용됩니다.
- CRS 문서는 `ctl`이 정규식을 지원하지 않는다고 하지만, Coraza의 `ctl` 문서에는 정규식 대상 예시(`ARGS:/^json\.\d+\.jobdescription$/`)가 있습니다. 정규식 대상은 엔진마다 다르다고 보고 정확한 변수 이름을 우선합니다.
- 경로를 조건으로 거는 예외는 WAF가 보는 경로와 비교합니다. 그러니 다른 모든 것과 같은 방식으로 정규화합니다. `REQUEST_FILENAME`은 쿼리 문자열을 빼고, `REQUEST_URI`는 포함합니다.
- 예외마다 규칙, 변수, 경로, 이유, 담당자, 만료일을 기록합니다. [security/14 3절](../../security/14-waf-edge-api-security.md)이 AWS WAF 예외에 같은 원칙을 둡니다.

**플러그인.** CRS v4는 v3의 애플리케이션 예외 패키지를 없애고 플러그인 체계로 바꿨습니다. 규칙 예외 플러그인은 알려진 애플리케이션에 맞게 규칙을 끄거나 조정합니다. 플러그인은 핵심 규칙 앞뒤에 다음 순서로 불러옵니다: `crs-setup.conf`, `plugins/*-config.conf`, `plugins/*-before.conf`, `rules/*.conf`, `plugins/*-after.conf`. 레지스트리는 [coreruleset/plugin-registry](https://github.com/coreruleset/plugin-registry)입니다. 플러그인도 결국 다른 사람이 쓴 예외이므로, 불러오기 전에 무엇을 없애는지 검토합니다.

<a id="aws-waf-statements"></a>

## 6. AWS WAF 구문, 구성 요소, 용량

AWS WAF 모델은 워크북 09에서 다뤘습니다. 이 절은 규칙 구문을 이루는 부품을 다룹니다.

**구문 유형**(API 이름. "중첩 가능"은 And/Or/Not과 범위 축소 구문 안에 쓸 수 있다는 뜻)

| 구문 | 일치 기준 | 중첩 가능 | 기본 WCU |
|---|---|---|---|
| `ByteMatchStatement`(콘솔: string match) | 구성 요소 안의 문자열. `EXACTLY`, `STARTS_WITH`, `ENDS_WITH`, `CONTAINS`, `CONTAINS_WORD` | 예 | 완전·접두·접미 2, 포함·단어 포함 10 |
| `RegexMatchStatement` | 정규식 하나 | 예 | 안내서 참조 |
| `RegexPatternSetReferenceStatement` | 따로 관리하는 정규식 패턴 집합의 아무 패턴 | 예 | 25 |
| `SqliMatchStatement` | SQL 인젝션. `SensitivityLevel` `LOW`(기본) 또는 `HIGH` | 예 | 20(LOW) 또는 30(HIGH) |
| `XssMatchStatement` | 크로스 사이트 스크립팅 | 예 | 40 |
| `SizeConstraintStatement` | 구성 요소 크기와 숫자 비교 | 예 | 안내서 참조 |
| `GeoMatchStatement` | 국가 코드. 검사한 모든 요청에 국가 레이블도 붙임 | 예 | 안내서 참조 |
| `IPSetReferenceStatement` | IP 집합에 든 출발지 주소 | 예 | 안내서 참조 |
| `LabelMatchStatement` | 앞선 규칙이 붙인 레이블(`Scope: LABEL`)이나 네임스페이스(`Scope: NAMESPACE`) | 예 | 1 |
| `AndStatement`, `OrStatement`, `NotStatement` | 논리 조합 | 예 | 중첩된 구문에 따라 다름 |
| `RateBasedStatement` | 집계 인스턴스별 요청 속도([워크북 09](./09-edge-security-waf-ddos.md)) | 아니요 | 안내서 참조 |
| `ManagedRuleGroupStatement`, `RuleGroupReferenceStatement` | 규칙 그룹 | 아니요: 웹 ACL 규칙의 최상위에만 | 그룹의 고정 용량 |

**WCU 추가분**(위 일치 구문 공통): **All query parameters**를 쓰면 10 WCU를 더하고, **JSON body**를 쓰면 **기본 비용이 두 배**가 되며, **텍스트 변환 하나마다**, 그리고 사전 파싱 변환 하나마다 10 WCU를 더합니다. 범위 축소 구문의 비용은 그 안에 쓴 구문의 WCU뿐이며 추가 비용은 없습니다.

`FieldToMatch`는 구문마다 구성 요소를 정확히 하나 지정합니다. `UriPath`, `QueryString`, `SingleQueryArgument`, `AllQueryArguments`, `Method`, `SingleHeader`, `Headers`, `Cookies`, `HeaderOrder`, `Body`, `JsonBody`, `JA3Fingerprint`, `JA4Fingerprint` 등이 있습니다. 두 구성 요소를 보려면 구문 두 개를 써서 조합합니다. 모든 헤더(`Headers`)나 모든 쿠키(`Cookies`)를 검사하는 구문에는 앞 8 KB와 앞 200개까지만 전달됩니다. `SingleHeader` 구문은 그 헤더 하나의 내용 전체를 검사합니다. 본문은 리소스 유형별 검사 한도까지만 전달되며, 그 한도와 초과 크기 처리는 [security/14 4절](../../security/14-waf-edge-api-security.md)에 정리되어 있습니다.

`JsonBody`는 필드 단위 규칙을 가능하게 하는 구성 요소입니다.

| 필드 | 값 | 의미 |
|---|---|---|
| `MatchPattern` | `All: {}` 또는 `IncludedPaths: ["/a/b", ...]`(JSON Pointer) | 검사할 요소. **제외 경로 옵션은 없으며**, 포함할 것을 나열합니다 |
| `MatchScope` | `ALL`, `KEY`, `VALUE` | 키, 값, 또는 둘 중 하나 |
| `InvalidFallbackBehavior` | `EVALUATE_AS_STRING`, `MATCH`, `NO_MATCH` | 파싱 실패 시 처리. 지정하지 않으면 첫 파싱 실패 지점까지만 평가 |
| `OversizeHandling` | `CONTINUE`(기본), `MATCH`, `NO_MATCH` | 검사 한도보다 큰 본문의 처리 |

**텍스트 변환**은 `{ "Priority": n, "Type": "..." }` 객체 목록이며, 우선순위가 낮은 것부터 높은 것 순으로 실행합니다. 우선순위는 연속일 필요는 없지만 모두 달라야 합니다.

**SQL 인젝션 민감도.** 기본값은 `LOW`입니다. 개발자 안내서는 `HIGH`가 더 많은 공격을 탐지하므로 권장 설정이라고 하면서도 오탐이 더 많다고 설명합니다. API 참조는 다른 SQL 인젝션 보호가 있거나 오탐 허용도가 낮은 리소스에는 `LOW`가 낫다고 합니다. AWS 관리형 SQL 데이터베이스 규칙 그룹의 `SQLi_*` 규칙은 내장 구문을 `LOW`로 씁니다.

**WCU 예산 계산 예.** 웹 ACL은 최대 5,000 WCU를 쓸 수 있고 기본 요금에 1,500이 포함됩니다([워크북 09 5절](./09-edge-security-waf-ddos.md). 2027년 2월 요금 변경 예고도 그곳에 링크되어 있습니다). 문서화된 비용으로 계산하면 다음과 같습니다.

| 항목 | WCU | 숫자의 근거 |
|---|---|---|
| `AWSManagedRulesCommonRuleSet` | 700 | 관리형 규칙 그룹 용량 |
| `AWSManagedRulesSQLiRuleSet` | 200 | 관리형 규칙 그룹 용량 |
| `AWSManagedRulesKnownBadInputsRuleSet` | 200 | 관리형 규칙 그룹 용량 |
| `JsonBody`에 `URL_DECODE`, `HTML_ENTITY_DECODE`를 적용한 `LOW` `SqliMatchStatement` 하나 | 20 × 2 + 2 × 10 = 60 | 구문 기본 비용, JSON 두 배, 변환 |
| `LabelMatchStatement` 하나 | 1 | 구문 비용 |
| 바이트 일치와 속도 기반 규칙 전 소계 | 1,161 | 합계 |

실제 합계는 합산보다 **작을** 수 있습니다. AWS WAF가 같은 변환을 한 번만 셀 수 있기 때문입니다. `NONE` 변환이 10을 더하는지는 문서에 없습니다. 배포 전에 규칙 목록을 `CheckCapacity`에 넣어 확인하고, 그 값만 믿습니다.

<a id="managed-rule-groups"></a>

## 7. 관리형 규칙 그룹: 재정의, 범위 축소, 레이블, 버전

관리형 규칙은 내부가 보이지 않습니다. 규칙 이름, 설명, 레이블은 보이지만 패턴은 보이지 않습니다. 튜닝 수단은 네 가지이고, 각각 없애는 보호의 양이 다릅니다.

| 수단 | 하는 일 | 남는 보호 |
|---|---|---|
| **규칙 동작 재정의**(`RuleActionOverrides`, 규칙 단위) | 그 규칙의 일치를 재정의 동작(보통 `Count`)으로 처리하고 그룹의 나머지는 계속 평가 | 다른 모든 규칙. 재정의된 규칙도 요청에 **레이블은 붙임** |
| 그룹의 **범위 축소 구문** | 범위 축소와 일치하지 않는 요청은 **그룹 전체와** 일치하지 않은 것으로 처리 | 제외된 요청에는 그 그룹의 보호가 전혀 없음 |
| 그룹 뒤의 **레이블 일치 규칙** | 재정의된 규칙이 붙인 레이블을 직접 읽고 결정(예: 오탐 경로가 아니면 Block) | 잘라 낸 조합을 뺀 전부 |
| **버전** 고정 | 직접 바꾸거나 만료될 때까지 정적 버전 유지 | 그 버전이 가진 것 |

API 참조와 개발자 안내서의 주의 사항입니다.

- **재정의의 규칙 이름은 대소문자를 구분**하며, 관리형 규칙 그룹에서는 잘못된 규칙 이름을 쓴 재정의를 AWS WAF가 **조용히 무시**합니다. 오타가 나면 규칙은 계속 차단하고, 이를 알려 주는 오류도 없습니다. 이름은 규칙 그룹 문서나 `DescribeManagedRuleGroup`에서 복사하고, 로그(`overriddenAction`)로 재정의가 적용됐는지 확인합니다.
- 그룹을 참조하는 규칙의 `OverrideAction`은 보통 `None`으로 둡니다. `Count`로 바꿔도 그룹 안 규칙의 평가 방식은 바뀌지 않습니다([워크북 09](./09-edge-security-waf-ddos.md) 참고).
- 범위 축소 구문은 요청을 고를 뿐입니다. 그룹의 검사 방식을 바꿀 수 없고, 그 안의 텍스트 변환도 그룹에 전달되지 않습니다.
- 레이블 일치 구문은 같은 웹 ACL에서 **먼저** 평가된 규칙의 레이블만 봅니다. 레이블은 그 평가 밖으로 이어지지 않지만 로그와 레이블 지표에는 나타나며, 동적 레이블 보간(아래)으로 그 값을 오리진에 보낼 헤더에 넣을 수 있습니다. AWS Managed Rules 그룹은 모두 레이블을 붙이며, 예를 들어 SQL 데이터베이스 그룹은 `SQLi_BODY`에 `awswaf:managed:aws:sql-database:SQLi_Body`를 붙입니다.
- **버전.** 버전을 지정하지 않으면 공급자의 기본 버전을 씁니다. AWS Managed Rules는 기본 버전을 다른 정적 버전으로 옮기기 전에 SNS 알림을 보냅니다. 정적 버전(예: `Version_8.0`)은 직접 바꾸거나 만료될 때까지 유지됩니다. `ListAvailableManagedRuleGroupVersions`는 버전 목록과 현재 기본 버전을 돌려줍니다. 만료된 AWS Managed Rules 버전은 자동으로 기본 버전으로 바뀌고, 만료 버전을 쓰는 웹 ACL에 대한 다른 업데이트는 AWS WAF가 막습니다. 운영 전에 규칙 변경을 시험해야 한다면 정적 버전을 고정하고, 만료 지표를 추적하고, 알림을 구독합니다. 2026년 11월 17일부터 Bot Control 그룹(이 그룹만)에는 `LATEST`도 있습니다. AWS가 새 정적 버전을 낼 때마다 그 버전으로 옮겨 가며 사전 알림도 release candidate 단계도 없습니다. 반면 기본 버전은 옮기기 최소 1주 전에 SNS 알림이 옵니다. `LATEST`는 이 워크북의 운영 전 시험이라는 통제를 더 빠른 탐지와 맞바꾸므로, 어떤 그룹을 따라가게 둘지 기록합니다([워크북 09의 5절](./09-edge-security-waf-ddos.md)).

다음은 규칙 하나를 Count로 재정의하고 버전을 고정한 관리형 SQL 데이터베이스 그룹입니다. **웹 ACL 안의 규칙 하나**일 뿐 완전한 웹 ACL이 아니며, 버전 문자열은 `ListAvailableManagedRuleGroupVersions`의 값으로 바꿀 자리 표시자입니다.

```json
{
  "Name": "aws-sqli",
  "Priority": 20,
  "Statement": {
    "ManagedRuleGroupStatement": {
      "VendorName": "AWS",
      "Name": "AWSManagedRulesSQLiRuleSet",
      "Version": "<static version from ListAvailableManagedRuleGroupVersions>",
      "RuleActionOverrides": [
        { "Name": "SQLi_BODY", "ActionToUse": { "Count": {} } }
      ]
    }
  },
  "OverrideAction": { "None": {} },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "aws-sqli" }
}
```

**조합 도구로서의 레이블.** 레이블만 붙이는 Count 규칙과, 그 레이블 조합을 And·Or·Not으로 검사하는 규칙을 이어 두는 것이 AWS WAF에서 여러 신호로 결정을 만드는 방법입니다. AWS는 오탐 대응으로 이 패턴을 안내합니다. 문제가 되는 규칙은 그룹 안에서 Count로 두고, 그룹 뒤의 레이블 일치 규칙은 계속 유지합니다. 직접 만든 규칙은 `RuleLabels`로 레이블을 붙입니다(레이블마다 네임스페이스 5개까지, `aws`, `managed` 같은 예약어는 쓸 수 없음).

<a id="label-interpolation"></a>

**레이블 전달: 동적 레이블 보간.** [2026년 5월 11일 발표](https://aws.amazon.com/about-aws/whats-new/2026/05/aws-waf-dynamic-label-interpolation/)에 따르면 사용자 지정 요청 헤더, 사용자 지정 응답 헤더, 사용자 지정 응답 본문에 `${namespace:}` 자리 표시자를 쓸 수 있고, AWS WAF가 평가 시점에 요청의 레이블로 값을 채웁니다. 새 API 필드도 추가 비용도 없습니다. 개발자 안내서의 해석 규칙은 다음과 같습니다.

- **끝의 콜론**에 의미가 있습니다. 네임스페이스 안의 레이블 전부를 요청합니다. 레이블이 하나면 마지막 구간으로(`${awswaf:managed:aws:bot-control:bot:category:}`는 `scraping`), 여러 개면 쉼표로 이은 목록으로, 없으면 빈 문자열로 바뀝니다.
- 직접 만든 규칙의 레이블은 레이블 일치 구문이 짧은 형식을 받더라도 **완전한 이름**(`${awswaf:<계정 ID>:webacl:<웹 ACL 이름>:app:tier:}`)으로 써야 합니다.
- **문자열 값 하나에 자리 표시자 10개**까지입니다. 그 뒤의 자리 표시자는 문자 그대로 출력에 남습니다.
- **합성 레이블**은 요청 자체에서 값을 얻습니다: `${awswaf:request_id:}`, `${awswaf:ip:}`, `${awswaf:ja3:}`, `${awswaf:ja4:}`. 차단 페이지에 요청 ID를 보여 주면 오탐을 신고하는 사용자가 인용할 값이 생깁니다.

AWS WAF에서 CRS식 신호 묶음을 애플리케이션에 넘기는 가장 가까운 방법입니다. WAF는 Count로 레이블만 붙이고, 애플리케이션이 신호를 조합해 판단합니다(예: MFA 요구). 아래는 이 워크북을 위해 쓴 조각으로, 위 JSON의 SQL 데이터베이스 그룹 뒤에 두는 **웹 ACL 안의 규칙 하나**입니다.

```json
{
  "Name": "forward-sqli-labels",
  "Priority": 23,
  "Statement": {
    "LabelMatchStatement": { "Scope": "NAMESPACE", "Key": "awswaf:managed:aws:sql-database:" }
  },
  "Action": {
    "Count": {
      "CustomRequestHandling": {
        "InsertHeaders": [
          { "Name": "sqli-labels", "Value": "${awswaf:managed:aws:sql-database:}" },
          { "Name": "request-id", "Value": "${awswaf:request_id:}" }
        ]
      }
    }
  },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "forward-sqli-labels" }
}
```

AWS WAF는 삽입하는 요청 헤더마다 `x-amzn-waf-`를 앞에 붙이므로, 오리진은 `x-amzn-waf-sqli-labels`(11절 요청이라면 `SQLi_Body`)와 `x-amzn-waf-request-id`를 받습니다. 주의할 점 두 가지:

- **위조.** AWS WAF가 같은 이름의 헤더를 덮어쓰는 것은 규칙이 그 헤더를 넣을 때뿐입니다. 어떤 규칙도 헤더를 넣지 않는 요청에는 클라이언트가 직접 `x-amzn-waf-*` 헤더를 보낼 수 있습니다. AWS는 헤더 이름이 이미 `x-amzn-waf-`로 시작하는 요청을 차단하는 문자열 일치 규칙(`Headers`, `MatchScope: KEY`, `STARTS_WITH`)을 안내합니다. 그 규칙을 맨 앞에 두고, 애플리케이션은 WAF를 거친 경로에서만 이 헤더를 믿게 합니다. 기준 설계에서는 그 경로가 유일한 경로입니다([워크북 08](./08-cdn-edge-delivery.md#edge-origin-path)).
- **어떤 작업인지.** 사용자 지정 요청 헤더는 Count나 Allow 같은 차단하지 않는 작업에서만 나옵니다. 차단된 요청에는 사용자 지정 응답 본문이나 응답 헤더로 값을 넣습니다.

<a id="crs-aws-mapping"></a>

## 8. CRS 개념과 AWS WAF의 대응, 그리고 대응이 깨지는 곳

| CRS·SecLang 개념 | 가장 가까운 AWS WAF 구성 | 충실도 |
|---|---|---|
| 변수(`ARGS`, `REQUEST_HEADERS`, `REQUEST_COOKIES`, JSON `ARGS`) | `FieldToMatch`(`AllQueryArguments`, `Headers`, `Cookies`, `JsonBody` 등) | 가까움. 단 구문당 구성 요소 하나, 6절의 전달 한도 |
| `t:` 변환 체인 | `Priority` 순서의 `TextTransformations` | 가까움. 이름과 세부 동작은 변환마다 다름 |
| `@rx`, `@pm` | `RegexMatchStatement`, `RegexPatternSetReferenceStatement`, `ByteMatchStatement` | 의도는 가까움. 정규식 방언 다름(Coraza는 RE2, AWS WAF는 예외가 있는 libpcre) |
| `@detectSQLi`, `@detectXSS`(libinjection) | `SqliMatchStatement`(`LOW`/`HIGH`), `XssMatchStatement` | **근사**: AWS는 탐지 엔진을 밝히지 않으므로 같은 문자열의 결과가 다를 수 있음 |
| `chain` | `AndStatement` | 가까움 |
| `deny` / `pass` | `Block` / `Count` | 가까움. AWS의 `Allow`도 **종료** 동작이라 앞쪽 Allow는 이후 규칙을 모두 건너뜀 |
| 이상 점수와 임계값 | 대응 없음. Count와 레이블 뒤에 And/Or/Not을 쓰는 `LabelMatchStatement` | **근사**: 레이블은 "레이블 A이고 B" 같은 불리언 조합이지, 합계와 임계값이 아님. "다섯 신호 중 약한 신호 둘"은 조합을 일일이 적어야 함 |
| 편집증 수준 | 관리형 그룹 선택과 `SensitivityLevel` | **대응 없음**: 규칙을 더하거나 빼는 수준 스위치가 없음 |
| `SecRuleRemoveById` | `RuleActionOverrides`로 Count | 가까움. 규칙이 레이블은 계속 붙이므로 관찰성은 오히려 좋음 |
| `ctl:ruleRemoveTargetById`(변수 하나, 경로 하나) | 관리형 규칙에는 직접 대응 없음. 규칙을 Count로 재정의하고, 경로를 제외하는 레이블 규칙을 두고, 나머지 필드는 `JsonBody` `IncludedPaths`를 쓰는 자체 구문으로 다시 덮음 | **거침**: 예외가 규칙·경로 단위이고 필드 단위 보호는 손으로 다시 만들어야 함(11절) |
| `SecRuleEngine DetectionOnly` | 모든 규칙에 Count 재정의, 또는 자체 규칙의 Count 동작 | 가까움 |
| CRS 릴리스 버전 | 관리형 규칙 그룹 `Version` | 가까움 |
| 인수 구분자(`SecArgumentSeparator`. ModSecurity의 `modsecurity.conf-recommended`는 `application/x-www-form-urlencoded`용으로 `&`를 지정) | 사전 파싱 `REPLACE_SEMICOLONS_WITH_AMPERSANDS`(2절) | **Coraza로 옮길 수 없음**: Coraza 지시어 문서는 `SecArgumentSeparator`를 파싱만 하고 버리는 ModSecurity 지시어로 분류함 |
| 점수나 신호를 백엔드에 전달 | 동적 레이블 보간으로 `x-amzn-waf-` 요청 헤더에 넣기(7절) | 근사: 숫자 점수가 아니라 레이블 값 |
| go-ftw 회귀 테스트 | 격리된 테스트 웹 ACL에 cloud 모드(HTTP 상태만)로 go-ftw 실행 | 근사: 결과에 규칙 ID 없이 상태 코드만 |

실무에서의 결과는 이렇습니다. CRS에서 한 줄인 예외가 AWS WAF에서는 규칙 세 개가 될 수 있고, 그 각각이 WCU를 쓰며 테스트가 필요합니다.

<a id="tuning-method"></a>

## 9. 오탐 튜닝 방법

예상 일치 수와 롤백 조건을 갖춘 count 모드 배포 계획은 이미 [워크북 09 10절](./09-edge-security-waf-ddos.md)에 있습니다. 이 절은 그 중간 단계, 즉 일치 기록을 예외로 바꾸는 과정을 다룹니다.

1. **차단 없이 기준선을 잡습니다.** CRS는 `SecRuleEngine DetectionOnly`나 문서화된 일시적 고임계값을 쓰고, AWS WAF는 관리형 규칙을 Count로 재정의합니다. 주간 주기, 배치 작업, 릴리스가 모두 보일 만큼 오래 돌립니다.
2. **차단되지 않은 일치까지 보이는 증거를 모읍니다.** CRS는 규칙 ID, 일치한 변수와 값이 남는 엔진의 오류 로그와 감사 로그를, AWS WAF는 로그(`nonTerminatingMatchingRules`, `ruleGroupList`, `labels`)와 레이블 지표를 씁니다. 샘플 요청과 웹 ACL 지표는 관리형 그룹 안의 Count 일치를 숨길 수 있습니다(워크북 09 9절).
3. **모든 일치를 분류합니다.** 정탐(공격이나 스캐너), 오탐(정상 트래픽), 미확인 중 하나로 나눕니다. 오탐은 규칙 ID, 변수, 경로로 묶습니다. 같은 경로의 같은 필드라면 요청이 몇 건이든 문제는 하나입니다.
4. **가능하면 원인을 고칩니다.** 자체 규칙이 틀렸다면 구성 요소, 변환, 패턴을 바로잡습니다. 애플리케이션이 이상한 것을 보낸다면(예: 헤더에 자유 텍스트 필드) 애플리케이션 변경을 검토합니다.
5. **가장 좁은 예외를 씁니다.** 규칙, 필드, 경로, 메서드 순으로 좁힙니다. CRS에서는 경로 조건 안의 `ctl:ruleRemoveTargetById`입니다. AWS WAF에서는 Count 재정의와 레이블 규칙이고, 필요하면 자체 규칙으로 보호를 다시 덮습니다. **필드 하나를 고치려고 규칙 그룹 전체, 태그 전체, 엔진을 끄지 않습니다.** 담당자와 만료일을 기록합니다.
6. **예외를 회귀 테스트합니다**(10절). 원인이 된 정상 요청과, 그 주변의 알려진 악성 요청을 함께 씁니다.
7. **한 번에 하나씩 차단으로 올립니다.** 워크북 09의 롤백 조건을 함께 둡니다.
8. **모니터링하고 다시 엽니다.** 애플리케이션의 새 필드, CRS 새 릴리스, 관리형 규칙의 새 버전은 모두 새 오탐을 가져옵니다. 업그레이드 전마다 테스트 묶음을 다시 돌립니다.

| 증거 | 증명하는 것 | 증명하지 못하는 것 |
|---|---|---|
| 정상임이 확인된 요청의 규칙 ID와 일치 변수 | 그 규칙이 그 필드에서 발동함 | 그 필드가 공격에 쓰이지 않는다는 것 |
| 예외 적용 뒤 일치 0건 | 정상 요청이 더는 일치하지 않음 | 그 필드의 공격도 여전히 잡힌다는 것(설계상 잡히지 않음) |
| 같은 경로의 알려진 악성 요청이 여전히 일치 | 다른 필드와 규칙이 그 경로를 계속 보호함 | 넣지 않은 인코딩에 대한 보호 |

<a id="regression-testing"></a>

## 10. 규칙 회귀 테스트

예외는 보안 통제에 대한 코드 변경입니다. 나중에 누군가 예외를 넓히면 실패하는 테스트가 필요합니다.

**go-ftw**는 CRS 프로젝트의 테스트 러너입니다. CRS 테스트 문서는 이를 "이전에 쓰던 테스트 러너 ftw의 후속"이라고 소개합니다(go-ftw README에 따르면 FTW는 Framework for Testing WAFs의 약자입니다). 테스트는 YAML 파일이며 최상위에 `meta`, `rule_id`, `tests`가 있습니다. 각 테스트에는 `test_id`, `desc`, `stages`가 있고, 각 단계에는 `input`(메서드, URI, 헤더, 데이터, 대상)과 `output`이 있습니다. `output`은 상태 코드 검사(`status`)이거나 로그 검사(`log` 아래 `expect_ids` 또는 `no_expect_ids`)입니다. 기본 모드에서 go-ftw는 WAF 로그를 읽어 어떤 규칙 ID가 발동했는지 봅니다. **cloud 모드**(`--cloud` 또는 설정의 `mode: 'cloud'`)에서는 HTTP 상태 코드만으로 판정하므로, 로그를 읽을 수 없는 WAF(예: 테스트 웹 ACL)에 쓸 수 있습니다. 테스트 웹 ACL은 테스트용 internal ALB에 연결하고 같은 VPC 안의 호스트에서 go-ftw를 실행하거나, VPC 오리진을 쓰는 테스트용 CloudFront 배포에 연결합니다. 테스트를 위해 internet-facing 로드 밸런서를 두면 안 됩니다. CRS의 942100 테스트에는 알려진 악성 본문 `var=1234 OR 1=1`이 있습니다. 응답 단계 테스트에는 WAF 테스트용 간단한 백엔드 서버인 Albedo를 씁니다.

다음은 CRS 테스트 파일 구조를 따라 이 워크북용으로 작성한 파일입니다. `127.0.0.1`의 격리된 테스트 인스턴스용이며, 운영 시스템이나 제3자 시스템에는 절대 쓰지 않습니다.

```yaml
---
meta:
  author: "platform-team"
  description: "Exclusion 1100 for /api/search (worked scenario, not run)"
rule_id: 942100
tests:
  - test_id: 1
    desc: "Benign search phrase in json.query on /api/search is not flagged"
    stages:
      - input:
          dest_addr: 127.0.0.1
          port: 80
          method: POST
          uri: "/api/search"
          headers:
            Host: localhost
            User-Agent: "OWASP CRS test agent"
            Content-Type: application/json
          data: '{"query":"how to use union select in postgres","filters":{"category":"books"}}'
        output:
          log:
            no_expect_ids: [942100]
  - test_id: 2
    desc: "Known-bad string in another field on the same path is still flagged"
    stages:
      - input:
          dest_addr: 127.0.0.1
          port: 80
          method: POST
          uri: "/api/search"
          headers:
            Host: localhost
            User-Agent: "OWASP CRS test agent"
            Content-Type: application/json
          data: '{"query":"books","filters":{"category":"1234 OR 1=1"}}'
        output:
          log:
            expect_ids: [942100]
```

**테스트 묶음은 공격 일반이 아니라 예외의 경계를 따라 설계합니다.**

| 케이스 | 기대 결과 | 이유 |
|---|---|---|
| 오탐을 일으킨 정상 요청 | 걸리지 않음 | 수정이 효과가 있음 |
| 같은 경로의 **다른 필드**에 든 알려진 악성 문자열 | 걸림 | 예외가 필드 단위임 |
| **다른 경로**의 **같은 필드**에 든 알려진 악성 문자열 | 걸림 | 예외가 경로 단위임 |
| 같은 경로의 **같은 필드**에 든 알려진 악성 문자열 | 제외된 규칙에는 걸리지 않음(**잔여 위험**, 문서로 남김) | 포기한 것을 정확히 보여 줌. 다른 규칙이나 애플리케이션 통제가 맡아야 함 |
| `/api/search-export` 같은 **이웃 경로**의 같은 필드에 든 알려진 악성 문자열 | 걸림 | 누군가 나중에 정확한 경로 일치를 접두 일치로 느슨하게 바꾸면 예외가 조용히 넓어지는데, 그때 실패함 |

팀이 가장 자주 빼먹는 것이 네 번째 줄입니다. 그 줄이 없으면 예외의 비용을 아무도 말할 수 없습니다.

<a id="fp-exercise"></a>

## 11. 책상 과제: JSON 검색 필드의 SQLi 오탐

책상 과제입니다. **풀이용 시나리오이며 측정값이 아닙니다.** 아래 로그는 가상이고, 주소는 문서용 대역이며, 실제 엔진이 이 문구에 걸리는지는 시험하지 않았습니다.

**시나리오.** 개발자 문서 사이트가 JSON 본문을 받는 `POST /api/search`를 제공합니다. 본문에는 자유 텍스트인 `query`와 `filters.category`가 있습니다. 사용자는 SQL 자습서를 검색하므로 `query`에 SQL 키워드가 자주 들어갑니다. 같은 애플리케이션이 두 스택 뒤에서 동작합니다.

- **스택 A**: CRS v4 PL1을 쓰는 Coraza. 클러스터 안, internal ALB 뒤에 있습니다.
- **스택 B**: CloudFront 배포의 AWS WAF. 우선순위 20에 `AWSManagedRulesSQLiRuleSet`이 있습니다.

엣지 경로는 기준 경로(CloudFront, VPC 오리진, internal ALB, [워크북 08](./08-cdn-edge-delivery.md#edge-origin-path))입니다. 수정 과정에서 internet-facing 로드 밸런서나 공인 CIDR 규칙을 추가하면 안 됩니다.

**스택 A 로그 발췌(가상, 필드 단순화):**

| 시각(UTC) | 규칙 | 단계 | 일치 변수 | 일치 값 | 메시지 | 결과 |
|---|---|---|---|---|---|---|
| 10:02:11 | 942100 | 2 | `ARGS:json.query` | `how to use union select in postgres` | SQL Injection Attack Detected via libinjection | PL1 인바운드 점수 +5 |
| 10:02:11 | 949110 | 2 | `TX:BLOCKING_INBOUND_ANOMALY_SCORE` | `5` | Inbound Anomaly Score Exceeded (Total Score: 5) | `deny`, 403 |

**스택 B 로그 발췌(가상, 필드 이름은 실제, 일부 필드 생략):**

```json
{
  "timestamp": 1797328931000,
  "formatVersion": 1,
  "terminatingRuleId": "aws-sqli",
  "terminatingRuleType": "MANAGED_RULE_GROUP",
  "action": "BLOCK",
  "terminatingRuleMatchDetails": [
    { "conditionType": "SQL_INJECTION", "sensitivityLevel": "LOW", "matchedData": ["union", "select"] }
  ],
  "ruleGroupList": [
    { "ruleGroupId": "...", "terminatingRule": { "ruleId": "SQLi_BODY", "action": "BLOCK", "ruleMatchDetails": null } }
  ],
  "nonTerminatingMatchingRules": [],
  "httpRequest": { "clientIp": "203.0.113.45", "uri": "/api/search", "httpMethod": "POST" },
  "labels": [ { "name": "awswaf:managed:aws:sql-database:SQLi_Body" } ]
}
```

7일 동안 이런 차단이 서로 다른 클라이언트 주소 2,900개에서 3,400건 나왔고, 지원팀은 표본으로 확인한 건이 모두 실제 사용자 검색이라고 확인했습니다. 다른 규칙이나 경로는 관련이 없습니다.

**과제:**

1. **(a) CRS 예외.**
   - 스택 A에 쓸 가장 좁은 런타임 예외를 작성합니다. 로컬 범위의 규칙 ID를 붙이고, 어느 파일에 두는지와 어느 단계에서 실행되는지를 적습니다.
   - 예외 대상이 949110이 아니라 942100인 이유를 설명합니다.
   - `SecRuleRemoveById 942100`과 `SecRuleUpdateTargetById 942100 "!ARGS:json.query"`가 왜 둘 다 답보다 넓은지 설명합니다.
2. **(b) AWS WAF 대응.**
   - 스택 B의 규칙(재정의, 레이블 규칙, 각 우선순위)을 작성합니다.
   - 그룹에 범위 축소 구문을 거는 방법이 여기서 허용되는지와 그 이유를 적습니다.
   - `/api/search`의 `filters.category`에 대해 설계가 유지하는 보호를 밝히고, 보호를 잃는다면 되살리는 규칙을 추가합니다.
   - 6절을 바탕으로 추가 WCU를 추정합니다.
3. **(c) 회귀 케이스.** 10절의 테스트 묶음을 두 스택 모두에 대해 작성합니다. 스택 B에 대해서는 cloud 모드 go-ftw가 확인할 수 있는 것과 없는 것을 적습니다.
4. **(d) 승격 기준.**
   - 각 변경이 차단으로 올라가기 전에 필요한 증거와 기간을 정합니다.
   - 누가 승인하는지 정합니다.
   - 롤백 조건을 정합니다. 워크북 09 10절의 형식을 따르되 숫자는 그대로 옮기지 않습니다.
5. **잔여 위험.** 공격자가 `/api/search`의 `query`에서 얻는 것과, 대신 그것을 막아야 하는 통제(예: 검색 백엔드의 매개변수화된 쿼리)를 한 문단으로 씁니다.

<details>
<summary>참고 답안 개요(직접 작성한 뒤 확인)</summary>

**(a)** 파일은 `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`, 실행 단계는 1단계입니다.

```apache
SecRule REQUEST_FILENAME "@streq /api/search" \
    "id:1100,phase:1,pass,t:none,nolog,ctl:ruleRemoveTargetById=942100;ARGS:json.query"
```

- **942100인 이유:** 949110은 점수를 임계값과 비교할 뿐이므로, 949110을 제외하면 모든 규칙의 차단이 꺼집니다. 그 필드와 일치한 규칙은 942100입니다.
- **다른 방법이 더 넓은 이유:**
  - `SecRuleRemoveById 942100`은 모든 경로의 모든 필드에서 규칙을 없앱니다.
  - `SecRuleUpdateTargetById`는 모든 경로에서 942100의 `json.query` 검사를 없앱니다.
- **남은 확인:**
  - 변수 이름을 자신의 엔진 로그에서 확인합니다.
  - `REQUEST_FILENAME`이 정규화된 경로를 담는지 확인합니다.
  - `REQUEST_METHOD` 체인으로 메서드 조건을 더하면 더 좁아집니다.

**(b)**

- **우선순위 20:** `SQLi_BODY`를 Count로 재정의한 관리형 그룹(7절의 JSON).
- **우선순위 21:** `SQLi_Body` 레이블이 있고 경로가 `/api/search`가 **아니면** Block하는 규칙입니다.

```json
{
  "Name": "sqli-body-except-search",
  "Priority": 21,
  "Statement": {
    "AndStatement": {
      "Statements": [
        { "LabelMatchStatement": { "Scope": "LABEL", "Key": "awswaf:managed:aws:sql-database:SQLi_Body" } },
        { "NotStatement": { "Statement": { "ByteMatchStatement": {
            "SearchString": "/api/search", "FieldToMatch": { "UriPath": {} },
            "TextTransformations": [{ "Priority": 0, "Type": "NORMALIZE_PATH" }],
            "PositionalConstraint": "EXACTLY" } } } }
      ]
    }
  },
  "Action": { "Block": {} },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "sqli-body-except-search" }
}
```

이 설계로는 `/api/search`에서 `query`뿐 아니라 본문 전체의 SQL 인젝션을 더는 차단하지 않습니다. CRS 답보다 거칩니다. 나머지 필드의 보호는 이렇게 되살립니다.

- **우선순위 22:** 경로가 정확히 `/api/search`**이고** `JsonBody`에 다음 설정의 `SqliMatchStatement`가 일치하면 Block하는 규칙을 둡니다.
  - `"MatchPattern": { "IncludedPaths": ["/filters/category"] }`
  - `"MatchScope": "VALUE"`
  - `"InvalidFallbackBehavior": "EVALUATE_AS_STRING"`
  - `"OversizeHandling": "MATCH"`
  - 변환 `URL_DECODE`(우선순위 0)와 `HTML_ENTITY_DECODE`(우선순위 1).
- **유지 관리 위험:** `IncludedPaths`는 검사할 필드를 나열하는 방식이라, 나중에 API에 추가된 필드는 누군가 넣기 전까지 검사되지 않습니다. 릴리스 체크리스트 항목으로 둡니다.
- **범위 축소:** `/api/search`를 빼는 범위 축소 구문은 그 경로에서 헤더, 쿠키, 쿼리 인수 규칙을 포함한 SQL 데이터베이스 규칙 **전체**를 없애므로 채택하지 않습니다.
- **선택적 가시성:** 7절의 `forward-sqli-labels` 규칙을 우선순위 23에 두면, 검색 백엔드가 관리형 규칙이 차단했을 `/api/search` 요청을 기록할 수 있습니다. 보호를 되살리지는 않습니다.
- **다른 규칙:** `SQLiExtendedPatterns_BODY`도 로그에서 확인합니다. 그 규칙도 이 필드와 일치한다면 같은 처리가 필요합니다.
- **WCU 추정:**
  - 우선순위 21: 레이블 일치 1, 완전 일치 바이트 일치 2, 변환 하나 10.
  - 우선순위 22: JSON SQLi 구문 60, 경로 일치 약 2~12.
  - 합계는 대략 75~85 WCU입니다. `CheckCapacity`로 확인합니다.

**(c)** 10절 표의 다섯 줄을 두 스택에 모두 씁니다.

- **스택 A:** 위 go-ftw 파일에 테스트 3~5를 더합니다.
- **스택 B:** 격리된 테스트 웹 ACL을 테스트용 internal ALB에 연결하고 같은 VPC 안의 호스트에서 cloud 모드 go-ftw를 실행하면(또는 VPC 오리진을 쓰는 테스트용 CloudFront 배포를 쓰면) 403 여부는 확인할 수 있습니다. internet-facing 로드 밸런서는 쓰지 않습니다.
  - 어떤 규칙이 일치했는지는 알 수 없습니다.
  - 테스트 웹 ACL 로그의 `terminatingRuleId`와 레이블을 함께 읽습니다.

**(d)** 기준의 예입니다.

- **기간:** 영향받는 규칙을 탐지 또는 Count로 둔 채 예외를 7일 운영합니다.
- **증거:**
  - `/api/search`의 `ARGS:json.query`에서 942100 일치가 0건입니다.
  - 다섯 회귀 케이스가 두 스택 모두에서 통과합니다.
  - 다른 경로의 Count 일치가 기준선과 같습니다.
  - 다른 경로의 `SQLi_Body` 레이블 지표가 그대로입니다.
- **승인:** 애플리케이션 보안 담당자가 승인합니다. 예외에는 만료일을 두고, CRS나 관리형 규칙 버전을 업그레이드할 때마다 검토합니다.
- **롤백:** 승격 뒤 `/api/search`가 아닌 경로의 차단 비율이 15분 동안 7일 기준선을 넘으면, 당번 엔지니어가 레이블 규칙을 Count로 되돌리고 변경을 기록합니다.

</details>

**검토 기준:**

- 예외마다 규칙 하나, 변수나 레이블 하나, 경로 하나를 지정했으며 그룹 전체를 끈 것이 없습니다.
- CRS 예외는 CRS보다 앞에 두었고, 영향받는 규칙보다 앞선 단계에서 실행됩니다.
- AWS 설계는 `/api/search`에서 잃는 보호와 나머지를 되살리는 방법을 분명히 밝힙니다.
- 회귀 테스트 묶음에 잔여 위험 케이스와 이웃 경로 케이스가 있습니다.
- 운영 시스템이나 제3자를 겨냥한 테스트가 없고, 오리진을 노출하는 설계 변경도 없습니다.

## 12. 산출물과 완료 기준

| 산출물 | 완료 기준 |
|---|---|
| 규칙 해부표 | 운영 중인 규칙 세 개의 구성 요소, 변환 체인, 연산자, 동작과 각각의 알려진 우회 또는 오탐 위험 하나 |
| CRS 설정 메모 | 차단·탐지 편집증 수준, 임계값, `application/json` 본문 처리기, 예외 파일 위치 |
| 예외 대장 | 예외마다 규칙, 변수나 레이블, 경로, 메서드, 이유, 담당자, 만료일, 그 예외를 다루는 테스트 파일 |
| AWS WAF 규칙 설계 | 재정의, 레이블 규칙, 버전(고정 또는 기본과 그 이유), `CheckCapacity` 결과 |
| 회귀 테스트 묶음 | 예외마다 다섯 가지 경계 케이스와 942100 알려진 악성 기준 케이스 |

다음을 출처와 함께 설명할 수 있으면 완료입니다.

- `block`을 쓰는 CRS 탐지 규칙이 왜 스스로 차단하지 않는가.
- 기본 임계값과 심각도 점수는 어떻게 합쳐지는가.
- 왜 편집증 수준을 올리기 전에 PL1에서 튜닝하는가.
- 어떤 예외가 보호를 가장 적게 없애는가.
- AWS WAF 레이블은 점수 방식을 어떻게 흉내 내며, 그 흉내는 어디서 깨지는가.
- 관리형 규칙 재정의 이름의 오타는 왜 위험한가.

[워크북 09](./09-edge-security-waf-ddos.md)의 AWS WAF 모델과 [WAF·엣지·API 보안](../../security/14-waf-edge-api-security.md)의 검사 한도를 다시 확인한 뒤 [퀴즈](../../quizzes/networking/expert/11-waf-rule-engineering-quiz.md)를 풉니다.

## 참고 자료

OWASP CRS

- [CRS 문서](https://coreruleset.org/docs/): [Anomaly scoring](https://coreruleset.org/docs/2-how-crs-works/2-1-anomaly_scoring/index.html)(임계값 5와 4, 심각도 점수, 차단 평가 파일, 조기 차단), [Paranoia levels](https://coreruleset.org/docs/2-how-crs-works/2-2-paranoia_levels/index.html), [False positives and tuning](https://coreruleset.org/docs/2-how-crs-works/2-3-false-positives-and-tuning/index.html)(예외 네 유형, 위치, 예시)
- [Rule IDs](https://coreruleset.org/docs/3-about-rules/ruleid/index.html), [The rules](https://coreruleset.org/docs/3-about-rules/rules/index.html)(파일 구성)
- [Plugins](https://coreruleset.org/docs/4-about-plugins/4-1-plugins/index.html), [Installation](https://coreruleset.org/docs/1-getting-started/1-1-crs-installation/index.html)(최신 릴리스 안내, 애플리케이션 예외 패키지의 플러그인 전환), [Engine integration options](https://coreruleset.org/docs/1-getting-started/1-4-engine_integration_options/index.html)(ModSecurity v2, v3, Coraza 호환성)
- [Traditional detection mode (deprecated)](https://coreruleset.org/docs/5-advanced-topics/5-1-self-contained-mode/index.html)
- [Testing the rule set](https://coreruleset.org/docs/6-development/6-5-testing-the-rule-set/index.html)(go-ftw, Albedo)
- `v4.31.0` 릴리스 태그의 CRS 저장소 파일: [crs-setup.conf.example](https://github.com/coreruleset/coreruleset/blob/v4.31.0/crs-setup.conf.example), [REQUEST-901-INITIALIZATION.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-901-INITIALIZATION.conf), [REQUEST-942-APPLICATION-ATTACK-SQLI.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-942-APPLICATION-ATTACK-SQLI.conf), [REQUEST-949-BLOCKING-EVALUATION.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-949-BLOCKING-EVALUATION.conf), [942100 회귀 테스트](https://github.com/coreruleset/coreruleset/blob/v4.31.0/tests/regression/tests/REQUEST-942-APPLICATION-ATTACK-SQLI/942100.yaml)
- [go-ftw README](https://github.com/coreruleset/go-ftw)(YAML 형식, cloud 모드), [CRS 플러그인 레지스트리](https://github.com/coreruleset/plugin-registry)

SecLang 엔진

- Coraza: [SecLang syntax](https://coraza.io/docs/seclang/syntax/), [Directives](https://coraza.io/docs/seclang/directives/), [Actions](https://coraza.io/docs/seclang/actions/), [Operators](https://coraza.io/docs/seclang/operators/), [Transformations](https://coraza.io/docs/seclang/transformations/), [Variables](https://coraza.io/docs/seclang/variables/), [Execution flow](https://coraza.io/docs/seclang/execution-flow/), [Introduction](https://coraza.io/docs/tutorials/introduction/), [JSON 본문 처리기 소스](https://github.com/corazawaf/coraza/blob/main/internal/bodyprocessors/json.go)
- ModSecurity: [Reference Manual v2.x](https://github.com/owasp-modsecurity/ModSecurity/wiki/Reference-Manual-(v2.x))와 [v3.x](https://github.com/owasp-modsecurity/ModSecurity/wiki/Reference-Manual-(v3.x))(프로젝트가 deprecated로 표시), [modsecurity.conf-recommended](https://github.com/owasp-modsecurity/ModSecurity/blob/v3/master/modsecurity.conf-recommended)(규칙 200001)

AWS WAF 개발자 안내서

- [Text transformations](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-transformation.html), [Pre-parse text transformations](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-preparse-transformation.html), [Dynamic label interpolation](https://docs.aws.amazon.com/waf/latest/developerguide/waf-dynamic-label-interpolation.html), [Inserting custom request headers](https://docs.aws.amazon.com/waf/latest/developerguide/customizing-the-incoming-request.html)(`x-amzn-waf-` 접두사, 위조 접두사 차단 규칙), [Document history](https://docs.aws.amazon.com/waf/latest/developerguide/doc-history.html), [String match](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-string-match.html), [Regex pattern set match](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-regex-pattern-set-match.html), [SQL injection](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-sqli-match.html), [Cross-site scripting](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-xss-match.html), [Label match](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-label-match.html), [AND statement](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-and.html), [Managed rule group statement](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-managed-rule-group.html), [Scope-down statements](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-scope-down-statements.html)
- [Label match examples](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-label-match-examples.html), [Web ACL capacity units](https://docs.aws.amazon.com/waf/latest/developerguide/aws-waf-capacity-units.html)
- [Versioned managed rule groups](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning.html), [LATEST version for the Bot Control managed rule group](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning-latest.html), [Version expiration](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning-expiration.html), [Best practices for versions](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-best-practice.html)
- [Use-case specific rule groups](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-use-case.html)(SQL 데이터베이스 그룹, 200 WCU, 규칙 이름과 레이블)
- [Monitoring and tuning](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html)(오탐 완화), [Log fields](https://docs.aws.amazon.com/waf/latest/developerguide/logging-fields.html), [Log examples](https://docs.aws.amazon.com/waf/latest/developerguide/logging-examples.html)(JSON 본문 위치가 `UNKNOWN`으로 기록됨)

AWS WAF API 참조

- [Statement](https://docs.aws.amazon.com/waf/latest/APIReference/API_Statement.html), [Rule](https://docs.aws.amazon.com/waf/latest/APIReference/API_Rule.html)(`RuleLabels`, `OverrideAction`), [OverrideAction](https://docs.aws.amazon.com/waf/latest/APIReference/API_OverrideAction.html), [FieldToMatch](https://docs.aws.amazon.com/waf/latest/APIReference/API_FieldToMatch.html), [JsonBody](https://docs.aws.amazon.com/waf/latest/APIReference/API_JsonBody.html), [JsonMatchPattern](https://docs.aws.amazon.com/waf/latest/APIReference/API_JsonMatchPattern.html), [TextTransformation](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html), [SqliMatchStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_SqliMatchStatement.html), [LabelMatchStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_LabelMatchStatement.html), [ManagedRuleGroupStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_ManagedRuleGroupStatement.html), [RuleActionOverride](https://docs.aws.amazon.com/waf/latest/APIReference/API_RuleActionOverride.html), [ListAvailableManagedRuleGroupVersions](https://docs.aws.amazon.com/waf/latest/APIReference/API_ListAvailableManagedRuleGroupVersions.html)

표준

- [RFC 3986 2.1절](https://www.rfc-editor.org/rfc/rfc3986.html#section-2.1)(퍼센트 인코딩), [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901.html)(`IncludedPaths`가 쓰는 JSON Pointer), [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)(문서용 주소)

시험 범위(주제 선정에만 사용)

- [AWS Certified Advanced Networking - Specialty (ANS-C01): Domain 4](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01-domain4.html)
