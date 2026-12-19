# WAF·origin 보호 퀴즈

> **마지막 업데이트**: 2026년 12월 19일

[본문과 공식 출처 보기](../../security/14-waf-edge-api-security.md)

### 1. 문서의 직접 WAF 연결이 지원되는 API Gateway 리소스는?

- A) REST API
- B) 모든 HTTP API
- C) 모든 WebSocket API
- D) 모든 NLB listener

<details>
<summary>정답 보기</summary>

**정답: A) REST API**

**설명:** 지원 리소스 목록을 확인합니다. 앞단 CloudFront 보호와 직접 연결은 구분합니다.

</details>

### 2. 앞선 넓은 Allow가 일치하면 어떤 일이 생기는가?

- A) 뒤의 모든 규칙이 계속 평가된다
- B) 평가 종료로 뒤의 보호를 건너뛸 수 있다
- C) Count만 종료된다
- D) default Block이 항상 덮어쓴다

<details>
<summary>정답 보기</summary>

**정답: B) 평가 종료로 뒤의 보호를 건너뛸 수 있다**

**설명:** Allow·Block은 종료하고 Count는 계속합니다. priority와 좁은 예외 범위를 검토합니다.

</details>

### 3. body 검사 한도를 올바르게 비교한 것은?

- A) ALB는 항상 64 KB 검사
- B) 모든 리소스 한도가 동일
- C) ALB는 기본 8 KB(AppSync는 고정 8 KB), CloudFront는 기본 16 KB이며 ALB·CloudFront 모두 최대 64 KB까지 설정 가능
- D) 검사 한도와 업로드 한도는 같다

<details>
<summary>정답 보기</summary>

**정답: C) ALB는 기본 8 KB(AppSync는 고정 8 KB), CloudFront는 기본 16 KB이며 ALB·CloudFront 모두 최대 64 KB까지 설정 가능**

**설명:** AWS WAF body 검사 문서 기준으로 ALB는 기본 8 KB이고 16·32·48·64 KB로 설정할 수 있으며, AppSync는 8 KB 고정입니다. 검사 크기는 앱 업로드 한도와 다릅니다. AWS 문서는 gRPC body 검사도 제외합니다.

</details>

### 4. oversize MATCH는 항상 요청을 차단하는가?

- A) action에 관계없이 그렇다
- B) NOT 안에서도 그렇다
- C) 앞의 Allow 후에도 그렇다
- D) 아니다; statement 일치이며 최종 결과는 action·조합에 달렸다

<details>
<summary>정답 보기</summary>

**정답: D) 아니다; statement 일치이며 최종 결과는 action·조합에 달렸다**

**설명:** action·논리 조합·앞선 종료 규칙을 확인합니다. MATCH는 독립 Block action이 아닙니다.

</details>

### 5. CloudFront IP 범위만으로 자신의 distribution을 식별할 수 없는 이유는?

- A) 다른 CloudFront 경로도 같은 인프라를 사용할 수 있다
- B) CloudFront는 HTTPS를 못 쓴다
- C) ALB에는 listener rule이 없다
- D) 모든 origin header는 암호학적 서명이다

<details>
<summary>정답 보기</summary>

**정답: A) 다른 CloudFront 경로도 같은 인프라를 사용할 수 있다**

**설명:** 네트워크 제한과 보호한 origin header·listener 조건 또는 지원 VPC origin을 결합하고 우회를 시험합니다.

</details>

### 6. 바깥의 NOT가 없는 직접 forwarded-IP statement에서 header가 없으면?

- A) fallback이 항상 차단한다
- B) statement는 no match이며 malformed fallback과 다르다
- C) header가 자동 인증된다
- D) 항상 마지막 주소를 쓴다

<details>
<summary>정답 보기</summary>

**정답: B) statement는 no match이며 malformed fallback과 다르다**

**설명:** 누락은 malformed fallback을 호출하지 않습니다. 바깥 NOT는 no match를 match로 반전할 수 있습니다. Geo·ASN·rate는 첫 주소, IP set은 설정한 FIRST·LAST·ANY를 사용합니다.

</details>

### 7. rate-based rule의 올바른 설명은?

- A) 정확한 초당 quota다
- B) window 변경 후 모든 counter가 유지된다
- C) 근사 추적이며 관련 설정 변경은 counter를 초기화한다
- D) client가 바꾸는 집계 키는 회피를 막는다

<details>
<summary>정답 보기</summary>

**정답: C) 근사 추적이며 관련 설정 변경은 counter를 초기화한다**

**설명:** window·집계·초기화·공유 NAT·키 분산을 시험하고 업무 quota는 앱에서 검증합니다.

</details>

### 8. WAF 로그 redaction만으로 자동 확인되는 범위는?

- A) 모든 sampled request도 redaction
- B) 어디에도 민감 정보가 나올 수 없음
- C) 로그 누락 불가
- D) 설정한 로그 필드 처리이며 sampling·data protection은 별도 검토

<details>
<summary>정답 보기</summary>

**정답: D) 설정한 로그 필드 처리이며 sampling·data protection은 별도 검토**

**설명:** 실제 수집 데이터를 확인합니다. sampling과 Security Lake 수집은 로그 redaction으로 자동 보호되지 않습니다.

</details>

### 9. 데이터센터 origin이 CloudFront 뒤에 있다. 경계 방화벽의 허용 목록은 어떻게 만드는가?

- A) managed prefix list `com.amazonaws.global.cloudfront.origin-facing`을 직접 참조한다
- B) `ip-ranges.json`에서 service가 `CLOUDFRONT`인 IPv4·IPv6 범위를 모두 허용한다
- C) `ip-ranges.json`의 `CLOUDFRONT_ORIGIN_FACING` 항목으로 주소 객체를 만들고 자동 갱신한다
- D) `X-Forwarded-For`의 클라이언트 IP만 허용한다

<details>
<summary>정답 보기</summary>

**정답: C) `ip-ranges.json`의 `CLOUDFRONT_ORIGIN_FACING` 항목으로 주소 객체를 만들고 자동 갱신한다**

**설명:** managed prefix list는 VPC 리소스라 온프레미스 방화벽이 참조할 수 없습니다. `prefixes`와 `ipv6_prefixes`를 모두 쓰고, `AmazonIpSpaceChanged` SNS topic은 어느 서비스의 AWS 주소 범위든 바뀌면 발행되므로 자동화가 이 서비스만 걸러 diff한 뒤 방화벽을 바꿔야 합니다. 이 범위는 모든 distribution을 허용하므로 비밀 origin header나 origin mTLS를 함께 씁니다(2절 선택 C).

</details>

### 10. 기본 rule action에서 AI Security의 Amazon Bedrock 호출이 실패하면 메시지는 어떻게 되는가?

- A) `Guardrails_CallFailed`가 기본으로 차단하므로 차단된다(fail-closed)
- B) `guardrails:call_failed` label이 붙고 평가 없이 통과한다(fail-open)
- C) Bedrock이 응답할 때까지 AWS WAF가 메시지를 붙잡고 재시도한다
- D) Bedrock quota가 초기화될 때까지 메시지가 대기열에 들어간다

<details>
<summary>정답 보기</summary>

**정답: B) `guardrails:call_failed` label이 붙고 평가 없이 통과한다(fail-open)**

**설명:** 호출이 실패하면 `guardrails:call_failed`와 사유 label이 붙고, `Guardrails_CallFailed`는 기본이 Count라 메시지가 통과합니다. Block으로 override하면 throttling과 반복 실패 후 최대 1분의 호출 중지를 포함해 호출이 실패하는 동안 메시지가 차단됩니다. 어느 쪽이든 `call_failed` label 지표에 CloudWatch alarm을 겁니다(8절).

</details>

### 11. managed rule이 WebSocket handshake를 `403`으로 막는다. 그 rule group의 나머지 rule을 포함해 다른 모든 rule이 handshake를 계속 검사하게 하는 수정은?

- A) AWS 샘플처럼 managed rule group 앞에 `Upgrade: websocket` Allow rule을 둔다
- B) 차단 rule이 들어 있는 managed rule group을 제거한다
- C) handshake가 들어가도록 web ACL의 body 검사 한도를 올린다
- D) 차단 rule만 Count로 override하고, rule group 뒤에 그 label이 붙은 요청 중 handshake가 아닌 요청을 차단한다

<details>
<summary>정답 보기</summary>

**정답: D) 차단 rule만 Count로 override하고, rule group 뒤에 그 label이 붙은 요청 중 handshake가 아닌 요청을 차단한다**

**설명:** 로그의 `terminatingRuleId`로 차단 rule을 찾습니다. 추가한 rule은 WebSocket 경로·`GET`·`Upgrade: websocket`이 모두 맞는 요청을 제외하고 그 label이 붙은 요청을 차단하므로, 정상 handshake에서는 평가가 일찍 끝나지 않고 다른 managed rule과 rate-based rule이 계속 검사합니다. upgrade header는 클라이언트가 정하는 값이고 Allow는 평가를 끝내므로, A에서는 이 header를 단 요청이 이후의 managed rule과 rate-based rule을 모두 건너뜁니다(8절).

</details>

### 12. 새 CVE용 KnownBadInputs rule이 새 static version으로 나왔다. Block까지 가는 안전한 순서는?

- A) 긴급 rule은 처음부터 Block action으로 나오므로 default version을 그대로 쓴다
- B) 그 CVE의 rule을 모두 담은 최신 static version을 고정하고 Count로 검토한 뒤 Block으로 override하고 패치한다
- C) 그 CVE용 rule이 처음 추가된 static version을 고정하고 바로 Block으로 override한다
- D) managed rule 대신 넓은 정규식 rule 하나를 Block으로 둔다

<details>
<summary>정답 보기</summary>

**정답: B) 그 CVE의 rule을 모두 담은 최신 static version을 고정하고 Count로 검토한 뒤 Block으로 override하고 패치한다**

**설명:** 최근의 새 CVE용 rule은 새 static version에 Count action으로, 때로 여러 버전에 걸쳐 나옵니다. CVE-2026-114938은 1.28이 rule 3개를, 1.29가 1개를 더 추가했으므로 changelog 기준으로 그 CVE의 rule을 모두 담은 최신 static version을 고정합니다. 보안 공지는 이 rule이 일부만 막는다고 밝히므로 완전한 해결은 패치입니다(8절).

</details>
