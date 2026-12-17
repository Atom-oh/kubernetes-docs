# WAF·엣지·API 보안과 origin 우회 차단

> **검토 기준**: AWS WAF·CloudFront·ALB 공식 문서. 기능·검사 한도는 연결 리소스별로 구분합니다.
> **마지막 업데이트**: 2026년 12월 16일

이 장의 목표는 “WAF가 있다”를 “보호 대상 요청이 WAF를 통과하고, 검사 범위와 예외를 알며, 앱까지 안전하게 처리된다”로 바꾸는 것입니다. 앱·origin·운영 검증 항목은 이 가이드의 설계 제안입니다.

## 1. WAF, NGFW, 앱 인가를 구분한다

AWS WAF는 Web ACL(콘솔에서는 protection pack)을 연결한 리소스의 웹 요청만 검사합니다. 개발자 안내서의 지원 목록은 Amazon CloudFront distribution과 다음 Regional 리소스 유형입니다: API Gateway **REST API**, ALB, Elastic Load Balancing for Envoy proxy, AppSync GraphQL API, Cognito user pool, App Runner service, Bedrock AgentCore Gateway, Verified Access instance, AWS Amplify Hosting app, AWS Amplify Gen 3 app. API Gateway HTTP API·WebSocket API나 NLB에 동일 방식으로 직접 연결할 수 있다고 가정하지 않습니다. CloudFront용 Web ACL은 `CLOUDFRONT` scope와 `us-east-1` API endpoint, ALB 등 나머지 Regional 리소스는 `REGIONAL` scope와 리소스 Region을 사용합니다. **Amplify는 예외입니다.** Regional 목록에 있지만 Amplify Hosting·Amplify Gen 3 app에 연결할 Web ACL은 Global(CloudFront) scope로 만들어야 하며, 기존 Regional Web ACL은 호환되지 않습니다. [S09] [S44]

Palo Alto VM-Series와 FortiGate의 NGFW 기능, Palo Alto·Fortinet의 별도 WAF 제품을 혼동하지 않습니다. 웹 애플리케이션 인가도 별도 계층입니다. 인증된 사용자의 다른 고객 데이터 접근, 잘못된 object ID 인가, 결제 한도·중복 처리, LLM 도구 권한은 앱에서 검증할 항목으로 제안합니다.

| 흐름 | 주 통제 | 남는 검증 |
|---|---|---|
| 공개 HTTP(S) | CloudFront/ALB에 연결한 WAF | 직접 origin, body 한도, 규칙 예외, 앱 인가 |
| TLS가 유지된 IP 세션 | NGFW 경로와 선택적 복호화 | 실제 payload 가시성·예외 |
| 클러스터 내부 webhook | 접근 제한, admission·RBAC | Pod에서의 도달성과 controller 권한 |
| 업로드·gRPC·WebSocket | 지원 경로와 앱 처리별 검증 | 초기 요청 이후 메시지·파일 처리 범위 |

ingress-nginx admission CVE는 Pod 네트워크에서 접근하는 webhook 경로를 다루므로, 공개 URL의 WAF 검증과 별도로 시험해야 합니다. [S01]

### 2026년 11월 업데이트: AWS WAF 요금 단순화

[2026년 11월 23일 발표](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/)에 따르면 AWS WAF 요금이 구성(web ACL·rule·rule group 구독·capacity 티어별 과금)이 아니라 보호 대상 기준으로 단순화됩니다. 새 요금은 보호하는 리소스, WAF가 검사하는 트래픽, 적용하는 보호 수준의 세 가지 축으로 산정되며 규칙을 추가·변경해도 단가가 바뀌지 않습니다. **2027년 2월 1일부터** 전체 상용 Region(발표문의 목록에 서울 포함)과 GovCloud·중국 Region·AWS Isolated Region에 적용되므로, 그 전까지는 기존 요금 체계가 유지됩니다. 규칙 수를 기준으로 한 비용 추정은 적용 시점 이후 다시 검토하세요.

### 2026년 11월 업데이트: AI 엔드포인트(LLM·MCP·A2A) 자동 검색·보호

[2026년 11월 23일 발표](https://aws.amazon.com/about-aws/whats-new/2026/11/waf-ai-endpoint-discovery-protection/)에 따라 AWS WAF에 **AI Security** managed rule group이 추가되었습니다. LLM·MCP·A2A 엔드포인트를 보호하며, 프로토콜 인식과 적합성 검사로 잘못된 형식의 MCP·A2A 메시지를 차단하고, content inspection을 활성화하면 Amazon Bedrock Guardrails를 호출해 프롬프트·응답 내용을 검사합니다(추가 요금과 별도의 Bedrock 과금 발생). AI 엔드포인트 검색은 새 [API Gateway API Portal](https://aws.amazon.com/about-aws/whats-new/2026/11/api-security-with-waf/)이 트래픽 로그·서비스 구성에서 자동 수행하며, 문서화되지 않은 공개 MCP 서버는 shadow API로 표시됩니다. AI Security는 미국 동부(버지니아 북부·오하이오)·미국 서부(오레곤)·유럽(런던·스톡홀름)·아시아 태평양(도쿄·시드니) Region에서 제공되며, **아시아 태평양(서울)은 목록에 없습니다**. 1절에서 앱 계층 검증으로 둔 LLM 도구 권한과는 별개로, 엣지에서의 AI 프로토콜 검사 계층이 추가된 것입니다. 같은 날 발표된 API Security rule group은 5절에서 다룹니다.

### 2026년 11월 업데이트: Amplify app과 Lightsail distribution

리소스 목록의 Amplify 두 항목은 소유 모델이 다른 두 제품입니다.

- **Amplify Hosting**은 [2025년 3월 26일](https://aws.amazon.com/about-aws/whats-new/2025/03/aws-amplify-hosting-web-application-firewall-protection/) 방화벽 지원을 GA했습니다. Amplify 콘솔의 one-click 보호로 만들거나 AWS WAF에서 만든 Web ACL을 연결하며, Global(CloudFront) scope여야 합니다. AWS WAF 사용료와 별도로 app당 월 $15.00(시간 단위 일할)가 Amplify Hosting에 청구됩니다. [S48] [S53]
- **새 AWS Amplify**는 hosting·PostgreSQL·로그인을 한 서비스로 묶어 [2026년 11월 30일 다시 소개](https://aws.amazon.com/about-aws/whats-new/2026/11/reintroducing-aws-amplify-for-web-apps/)되었고, WAF 안내서는 이를 Amplify Gen 3 app이라 부르며 같은 날 연결 지원을 추가했습니다. 출시 Region은 버지니아 북부·오하이오·오레곤·아일랜드·런던·스톡홀름·뭄바이·시드니·도쿄 9곳이며 **아시아 태평양(서울)은 목록에 없습니다**. 모든 app은 추가 비용 없는 **Amplify managed firewall**(`AWSManagedRulesKnownBadInputsRuleSet`, `AWSManagedRulesAmazonIpReputationList`, `AWSManagedRulesCommonRuleSet`)과 Shield Standard로 보호됩니다. 로그·샘플에서는 `authorization`, `cookie`, `x-api-key`, `apikey`, `x-amplifygen3-session` header를 해시하고 query string을 치환합니다. [S45]
- managed firewall에 없는 규칙(SQL injection, IP·국가 제한, CAPTCHA, 사용자 정의 rate limit)이 필요하면 **custom firewall**을 추가합니다. 직접 소유하는 protection pack이며, app의 Region과 무관하게 `us-east-1`의 `CLOUDFRONT` scope로 만들고 모든 환경·사용자 도메인을 포함한 app 전체에 적용됩니다. Pro 플랜 이상이 필요하며 Pro는 Web ACL 최대 5개·ACL당 규칙 최대 10개, Pro Plus는 최대 10개·20개이고, regex 매칭·JavaScript challenge·bot control은 Pro Plus 이상이 필요합니다. 플랜에 포함된 protection pack은 한 app 전용입니다. Targeted Bot Control·account takeover prevention 같은 프리미엄 그룹은 플랜과 별도로 AWS WAF가 과금하며, app에서 분리한 protection pack에는 표준 AWS WAF 요금이 적용되고 app은 managed firewall로 돌아갑니다. 규칙은 7절처럼 Count부터 적용합니다. [S46] [S47]

**Lightsail CDN distribution은 AWS WAF 리소스 목록에 없습니다.** [2026년 10월 22일 발표](https://aws.amazon.com/about-aws/whats-new/2026/10/lightsail-cdn-waf-support/)에 따르면 distribution의 Security 탭이나 Lightsail API(`enableWaf` [S54])에서 WAF를 켜고 managed rule group을 토글합니다. 월 USD $10.00·$35.00 distribution 플랜에서 지원되며, custom rule group(account takeover prevention, account creation fraud prevention, Bot Control)은 $35.00 플랜에서만 쓸 수 있습니다. 허용·차단 요청은 distribution 지표로 확인합니다. 직접 관리하는 Web ACL 연결이 아니라 Lightsail이 관리하는 기능으로 봅니다. Lightsail 안내서는 편집할 Web ACL을 설명하지 않으므로, 이 장의 규칙 순서·로그·검증 절차를 그대로 대응시킬 수 없습니다. [S49]

## 2. 보호 경로와 origin을 함께 설계한다

```mermaid
flowchart LR
    U["사용자"] --> C["CloudFront + Web ACL"]
    C --> O["접근 제한된 ALB origin"]
    O --> K["Ingress / Gateway"]
    K --> A["앱 인증·인가"]
    D["origin 직접 접근 시험"] -. "거부 확인" .-> O
```

그림은 논리적 설계입니다. CloudFront WAF만 사용하는 경우와 ALB에도 별도 Regional Web ACL을 연결하는 경우를 선택해 문서화합니다. 이중 검사를 자동 기본값으로 두지 않고 로그·오탐·비용을 확인합니다.

### 선택 A: 공인 ALB origin

AWS의 CloudFront→ALB 제한 예제를 기반으로 다음 통제를 결합합니다. [S16]

1. ALB security group에서 CloudFront origin-facing managed prefix list를 검토합니다.
2. CloudFront origin custom header와 ALB listener의 해당 header 조건을 함께 사용합니다.
3. 기본 listener action은 승인 경로에 해당하지 않는 요청을 거부하도록 설계합니다.
4. origin HTTPS와 secret header의 교체·설정 조회 권한을 관리합니다.
5. ALB DNS·대체 도메인·IP·별도 listener·추가 LB·NodePort를 통한 우회를 시험합니다.

**CloudFront IP 범위만으로 자신의 distribution을 식별할 수 없습니다.** Header는 다른 CloudFront 경로와 구분하기 위한 추가 조건이며 노출되면 공유 비밀로서 효력이 낮아집니다. 실사용 값을 소스·스크린샷·일반 로그에 남기지 않습니다. 앱이 받는 전달 header만 믿는 구성과 listener가 origin 접근을 제한하는 구성도 구분합니다. [S16]

### 선택 B: CloudFront VPC origin

CloudFront VPC origins는 지원되는 VPC 내 private subnet origin으로 전달하는 선택지입니다. Internet Gateway 부착 요구가 origin에 공인 IP를 부여하라는 뜻은 아닙니다. 지원 Region·리소스·프로토콜 제약, subnet 주소와 서비스 관리 security group 설정을 현재 문서에서 확인합니다. NLB의 지원과 WAF의 NLB 직접 연결은 서로 다른 문제입니다. [S17]

#### 2026년 10월 업데이트: VPC origin dual-stack 지원

[2026년 10월 15일 발표](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-vpc-origin-dualstack/)에 따르면 CloudFront VPC origin이 dual-stack을 지원합니다. 이전에는 VPC origin 연결이 IPv4 전용이어서 IPv6를 쓰려면 origin을 public subnet으로 옮기는 트레이드오프가 있었지만, 이제 private subnet origin을 유지한 채 IPv6 트래픽을 전달하도록 구성할 수 있습니다. VPC origin을 지원하는 상용 Region에서 제공되며, dual-stack 전환 시에도 위의 origin 우회 경로 점검은 그대로 필요합니다.

#### 2026년 12월 업데이트: TLS listener NLB 지원

[2026년 12월 10일 발표](https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-cloudfront-vpc-origins-nlb-tls/)로 CloudFront VPC origin이 TLS listener가 있는 NLB를 지원합니다. 이전에는 VPC origin이 TCP listener NLB만 지원해, NLB에서 TLS를 종료하려면 NLB를 public subnet에 두고 security group·ACL 등으로 접근을 직접 제한해야 했습니다. 이제 TLS listener NLB를 private subnet에 유지한 채 CloudFront를 유일한 진입점으로 만들 수 있으며, 인증서 관리와 복호화는 백엔드 대상 대신 NLB가 담당합니다. VPC origin을 지원하는 전체 상용 Region에서 추가 요금 없이 제공됩니다.

### 선택 C: AWS 밖의 origin (데이터센터 또는 다른 클라우드)

VPC origin은 VPC 안의 origin에만 연결됩니다. 데이터센터에서 실행되는 애플리케이션도 바람직한 최종 형태는 선택 B입니다. endpoint를 VPC에서 공개하고(CloudFront에서 VPC origin을 거쳐 internal ALB로), 그 VPC에서 Direct Connect나 Site-to-Site VPN으로 데이터센터에 연결하면 데이터센터 방화벽은 인터넷에서 오는 웹 트래픽을 받지 않습니다. 그 전까지 자체 데이터센터의 origin은 CloudFront가 인터넷으로 접근하는 **custom origin**이며, 선택 A에서 ALB security group이 하던 일을 그 앞의 경계 방화벽이 맡습니다. 아래 단계는 과도기 통제로 다룹니다. [S55] [S56]

1. **CloudFront origin-facing 주소만 허용합니다.** managed prefix list `com.amazonaws.global.cloudfront.origin-facing`(IPv6는 `com.amazonaws.global.ipv6.cloudfront.origin-facing`)은 security group이나 route table에서 참조하는 VPC 리소스이므로 온프레미스 방화벽은 참조할 수 없습니다. 대신 `ip-ranges.json`의 `prefixes`(IPv4)와 `ipv6_prefixes` 양쪽에서 `service`가 `CLOUDFRONT_ORIGIN_FACING`인 항목으로 주소 객체를 만듭니다. 목록은 바뀌므로 객체를 자동으로 갱신합니다. US East (N. Virginia)의 SNS topic `AmazonIpSpaceChanged`는 어느 서비스의 AWS 주소 범위든 바뀌면 발행되므로, 자동화는 이 service만 골라 이전 목록과 비교한 뒤 방화벽을 바꿔야 합니다. [S56] [S66]
2. **CloudFront가 아니라 우리 distribution을 식별합니다.** 이 대역은 다른 사람의 distribution을 포함한 모든 CloudFront distribution을 허용합니다. 비밀 값을 담은 custom origin header를 추가하고 그 header가 없는 요청을 origin(reverse proxy, origin 앞 WAF 또는 애플리케이션)에서 거부합니다. origin 구간은 HTTPS로 두어 header가 암호화되게 하고, CloudFront 가이드의 겹침 절차대로 값을 교체합니다. CloudFront가 클라이언트 인증서를 제시하는 origin mTLS는 custom origin에 쓸 수 있는 더 강한 대안이며, VPC origin에서는 쓸 수 없습니다. [S55] [S69]
3. **클라이언트 IP 기준 규칙은 엣지에 둡니다.** CloudFront 뒤에서는 데이터센터 방화벽과 인라인 IPS가 출발지를 CloudFront 주소로 봅니다. 그래서 거기에 둔 클라이언트별 rate limit이나 국가 규칙은 서로 무관한 사용자를 한 묶음으로 처리합니다. 이런 규칙은 CloudFront web ACL에 두고(5절), 전달된 클라이언트 주소 header는 신뢰 경계가 아니라 참고 데이터로 다룹니다.
4. **우회 경로가 막혔는지 증명합니다.** CloudFront를 거치지 않고 origin 공인 주소, 그 주소로 해석되는 모든 DNS 이름, 다른 포트로 요청해 봅니다. 모두 방화벽에서 거부되어야 하고, DNS에 origin 주소가 공개되어 있으면 안 됩니다. 방화벽 주소 객체를 갱신할 때마다 다시 확인합니다.

어느 선택이든 별도 공인 Service·NodePort·관리 endpoint가 같은 앱을 노출하는지 확인합니다. private origin이라는 명칭만으로 모든 진입 경로 검토를 끝내지 않습니다.

## 3. 규칙 순서와 terminating action

AWS WAF는 숫자가 작은 priority부터 평가합니다. `Allow`와 `Block`은 terminating action이고, `Count`는 평가를 계속합니다. `CAPTCHA`·`Challenge`는 유효 token이 있으면 non-terminating이며 없거나 유효하지 않으면 평가를 종료합니다. 종료 action으로 결정되지 않은 요청에는 Web ACL default action이 적용됩니다. [S10]

| 함정 | 발생하는 문제 | 설계 제안 |
|---|---|---|
| 앞단의 넓은 `Allow` | 뒤의 managed rule·rate rule 평가가 끝남 | 꼭 필요한 좁은 범위만 허용하고 정책 순서 재검토 |
| 전체 rule group을 예외 | 다른 보호까지 제거될 수 있음 | 개별 규칙·경로·method·소유자·기한을 기록 |
| `Count`를 차단으로 간주 | 모니터링만 수행 | rule action·override·effective result를 확인 |
| Challenge를 모든 API에 적용 | 자동 클라이언트 호환성 문제 | 브라우저와 기계 API를 분리해 시험 |

Managed Rules 선택·업데이트도 변경 관리 대상입니다. AWS managed baseline·known bad inputs·SQLi 등 필요한 그룹을 정상 업무 자료와 비교하고, 제품이 지원하는 버전 고정·변경 알림을 확인합니다. 그룹 이름만으로 모든 공격을 탐지한다고 표현하지 않습니다.

## 4. request body와 oversize의 실제 한계

| 연결 리소스 | AWS WAF body 검사 크기 |
|---|---|
| AppSync | 고정 8 KB |
| ALB | 기본 8 KB, 16·32·48·64 KB로 설정 가능 |
| CloudFront, API Gateway, Cognito, App Runner, Verified Access, Bedrock AgentCore Gateway, Elastic Load Balancing for Envoy | 기본 16 KB, 32·48·64 KB로 설정 가능 |
| gRPC 요청 | AWS 문서는 body 검사 규칙이 적용되지 않는다고 명시 |

이 표는 body 검사 크기이며 업로드 허용 크기나 전체 요청 크기와 다릅니다. 크기를 늘릴 때 비용·리소스 지원을 확인합니다. 리소스 유형의 기본값보다 큰 body를 검사하면 AWS WAF 추가 요금이 붙습니다. 일부 managed rule의 자체 크기 조건은 Web ACL의 검사 크기 변경과 별도로 평가해야 합니다. [S11]

Amplify를 표에 넣지 않은 것은 의도적입니다. WAF body 한도 문서에는 Amplify가 없습니다. 새 Amplify 안내서는 managed firewall이 CloudFront의 AWS WAF 기본값인 16 KB까지 body를 검사한다고 설명하고, 대용량 업로드는 presigned URL로 Amazon S3에 직접 올리도록 권장합니다. [S45] 이전 Amplify Hosting 안내서는 여전히 body 규칙이 처음 8 KB로 제한된다고 쓰므로, Amplify Hosting 연결에서는 어느 숫자도 가정하지 말고 실제 한도를 확인합니다. [S48]

**ALB의 HTTP/2 target.** ALB target group의 protocol version이 HTTP/2이면, target group 속성 **WAF HTTP/2 traffic inspection behavior**(`waf.http2.traffic_inspection_behavior`)가 AWS WAF의 body 검사 시점을 정합니다. 기본값인 **Inspect immediately**는 그때까지 도착한 데이터로 각 요청을 검사하며, client가 전송을 끝내기 전에 서버가 응답하는 양방향 streaming에 맞습니다. **Inspect after sufficient data**(값 `inspect_after_sufficient_data`)는 충분한 HTTP/2 data frame을 받은 뒤 검사합니다. ELB 안내서는 payload를 여러 frame으로 나누는 우회를 막는 데 도움이 된다고 설명하고, WAF 안내서는 대부분의 request-response 앱에 이 설정을 권장합니다. 즉 기본값이 일반 API의 권장값이 아니므로, 보호 대상 ALB 뒤의 HTTP/2 target group마다 속성을 읽어 확인합니다. [S11] [S50]

검사 가능한 부분보다 body·headers·cookies가 크면 해당 rule statement의 oversize handling이 중요합니다. [S12]

- `CONTINUE`: 전달된 검사 가능 부분으로 평가합니다.
- `MATCH`: 초과를 그 statement의 match로 취급합니다.
- `NO_MATCH`: 초과를 그 statement의 non-match로 취급합니다.

**`MATCH`는 자체로 Block 명령이 아닙니다.** rule action과 `NOT` 등 statement 조합에 따라 최종 결과가 달라집니다. 앞선 terminating `Allow`는 요청이 뒤의 초과 크기 차단 규칙에도 도달하지 않게 할 수 있습니다. [S10] [S12]

앱에서 전체 body 크기·schema·content type·압축 해제·파일 처리·인가를 검증하도록 제안합니다. 대용량 업로드에는 별도 경로와 저장소 기반 후속 검사를 검토합니다. 임계치 전후 정상 JSON·multipart와 검사 prefix 뒤의 데이터로 WAF와 앱의 처리 결과를 비교합니다. 공격 payload 없이도 한도와 경로를 확인할 수 있습니다.

## 5. 클라이언트 IP와 rate-based rule

CloudFront→ALB→Ingress→앱의 각 단계에서 연결 peer IP와 전달된 client IP가 다를 수 있습니다. 신뢰할 proxy·origin 경로를 정의한 뒤 forwarded IP 설정을 사용합니다. Geo match·ASN match·rate-based statement는 첫 주소를 사용합니다. IP set match는 설정한 `FIRST`·`LAST`·`ANY` 위치를 사용하며, `ANY`는 최대 10개를 검사하고 주소가 더 많으면 마지막 10개를 검사합니다. [S13]

Header가 없으면 직접 statement는 no match이며 malformed 값의 fallback을 호출하지 않습니다. 바깥의 `NOT`는 no match를 match로 반전할 수 있으므로 forwarded-IP 설정뿐 아니라 전체 statement 조합을 시험합니다. [S13]

다음은 API 남용 방어의 설계 제안입니다.

| 요청 유형 | 검토할 집계·앱 통제 | 시험 자료 |
|---|---|---|
| 로그인·비밀번호 재설정 | client IP, 계정 단위 앱 정책, 경로·method scope | 공유 NAT, 정상 재시도, 존재하지 않는 계정 |
| 검색·고비용 API | 지원되는 custom aggregation과 앱 quota | 쿼리 비용, token 발급·교체, client 유형 |
| 웹 수집·봇 | browser token·지원 bot 규칙·앱 검증 | SDK, 모바일, 접근성 도구 |
| 업로드·결제 | 앱 인가·크기·idempotency·업무 한도 | 중복 제출, 실패 후 재시도 |

Rate-based rule은 근사 추적이며 정확한 초당 quota가 아닙니다. 현재 지원 evaluation window는 60·120·300·600초입니다. limit·window·집계·scope 변경은 카운트를 초기화하고 enforcement가 최대 1분 중단될 수 있습니다. token이나 arbitrary header를 집계 키로 쓰면 공격자의 값 분산과 누락 값을 시험합니다. [S14] [S37] [S43]

### 2026년 11월 업데이트: API 자동 검색과 API Security managed rule group

[2026년 11월 23일 발표](https://aws.amazon.com/about-aws/whats-new/2026/11/api-security-with-waf/)에 따르면 API Gateway **API Portal**이 AWS Organization 전체에서 API Gateway·ALB·CloudFront 뒤의 API를 트래픽 로그와 서비스 구성 기록으로 찾아 분류하고, zombie·shadow API와 WAF 보호가 없는 API를 보고합니다. 새 **API Security** managed rule group(`AWSManagedRulesAPISecurityRuleSet`)은 정상 호출처럼 보이는 API 공격 범주 세 가지, 즉 객체 수준 인가 남용(BOLA), 취약한 인증(Broken Authentication)·credential stuffing, 정찰·열거를 다루며 위 표의 로그인·검색 행과 겹칩니다. 개발자 안내서 기준 설계 포인트는 다음과 같습니다. [S52]

- **두 가지 탐지.** 결정적(deterministic) 규칙은 `Authorization` header의 JWT 구조(서명 없는 token, 빈 서명, 내장 key·인증서 체인, 원격 key URL, key 식별자의 path traversal·injection)를 검사하며 첫 요청부터 동작하지만 **서명을 검증하지는 않습니다**. 행위 기반 탐지는 리소스별 baseline과 비교해 client의 여러 요청을 점수화합니다. 첫 baseline까지 약 하루, 정확도가 안정되기까지 1~2주를 잡습니다.
- **신뢰도 수준.** High는 기본 Block, Medium·Low는 기본 Count입니다. IP 주소로만 식별되는 client(해시할 credential이 없는 경우)는 High로 보고되지 않으므로, 기본 작업을 그대로 쓰면 행위 기반 규칙은 인증하지 않은 client를 차단하지 않습니다.
- **앱에 남는 검증.** credential stuffing 탐지는 `Authorization` header만 읽습니다. body로 보내는 credential은 Fraud Control account takeover prevention을 씁니다. 다른 사용자의 레코드를 한 번 요청한 것만으로는 탐지되지 않으므로 요청별 소유권 확인은 앱에 남습니다(1절). 응답은 검사하지 않습니다.
- **범위.** CloudFront·ALB·API Gateway REST API용 Web ACL과 REST API만 지원합니다(WebSocket·stream mode 미지원). 이 그룹이 들어 있는 Web ACL을 다른 리소스 유형에 연결하면 AWS WAF가 거부합니다. Firewall Manager AWS WAF 정책은 이 그룹을 지원하지 않습니다.
- **비용.** 평가한 요청마다 추가 요금이 붙습니다. scope-down statement로 비용을 줄일 수 있지만 그 트래픽은 baseline에서도 빠지므로, 표본이 아니라 보호할 endpoint 전체로 범위를 잡습니다.

API Security는 AWS WAF가 제공되는 모든 Region에서 쓸 수 있으며 AWS GovCloud(US)·중국 Region·AWS European Sovereign Cloud는 제외됩니다. API Portal은 [API Gateway FAQ](https://aws.amazon.com/api-gateway/faqs/)에 나열된 32개 Region에서 제공되며 아시아 태평양(서울)도 포함됩니다. API Portal 리소스는 Regional이고, CloudFront 뒤의 API는 미국 동부(버지니아 북부)에서만 검색됩니다. 행위 기반 규칙은 Count로 시작해, 레이블을 위 표의 시험 자료와 비교한 뒤 적용합니다.

## 6. 로그에서 무엇을 검증할 것인가

`terminatingRuleId`, `action`, `nonTerminatingMatchingRules`, managed rule 내부 결과, labels, `ruleMatchDetails`, `oversizeFields`, 요청 경로·method·요청 ID를 확인합니다. Count 결과를 terminating rule만으로 찾지 않습니다. WAF 로그의 필드 의미는 [공식 필드 문서][S36]를 기준으로 합니다.

개인정보·token·인증 header는 필요한 범위로 제한합니다. **로그 redaction은 request sampling이나 Security Lake 수집을 자동으로 보호하지 않습니다.** 샘플링·data protection 설정을 별도로 검토하고 실제 관측 데이터를 확인합니다. 수집 지연·누락도 앱 로그와 함께 관찰할 것을 제안합니다. [S15]

ALB의 `waf.fail_open.enabled`는 WAF로 요청을 전달할 수 없을 때 target으로 허용할지를 결정하며 기본값은 `false`입니다. 현재 값을 읽고 장애 시 허용·거부 기대를 명시합니다. “WAF 장애 시 항상 차단”을 제품 연결만으로 가정하지 않습니다. 다른 failure behavior 설정은 현재 리소스의 공식 속성에 있는지부터 확인합니다. [S18]

### 2026년 11월 업데이트: Security analytics 대시보드

[2026년 11월 19일 발표](https://aws.amazon.com/about-aws/whats-new/2026/02/aws-waf-security-analytics-dashboard/)(URL 경로는 `2026/02`이지만 게시일은 2026년 11월 19일)에 따르면 AWS WAF 콘솔에 여러 Region과 CloudFront의 protection pack 요청 로그를 한 화면에 보여 주는 **Security analytics** 페이지가 추가되었습니다. 요청을 action별로 묶고 국가·Region·Web ACL·리소스·규칙·레이블·client IP·ASN·JA4 fingerprint·경로·host별로 나눠 보며, 로그 전달 설정 없이 요청을 검색할 수 있습니다. 페이지에서 IP 주소나 국가를 바로 차단할 수도 있습니다. 이 장의 증거 수집 관점에서 볼 점은 다음과 같습니다. [S51]

- **조회 기간은 요금제에 따라 다릅니다.** 종량제는 21일, CloudFront free flat-rate 플랜은 7일·제한된 필터·요청 검색 없음, Pro flat-rate 이상은 30일입니다. 로그 데이터는 내보낼 수 없습니다.
- **데이터 위치.** Regional protection pack은 security analytics가 기본으로 꺼져 있고, 켜면 집계·처리를 위해 전체 요청 로그가 해당 AWS Region 밖으로 전송·저장됩니다. 위의 sampling·Security Lake와 같은 data protection 질문으로 검토하고, 규제 대상 워크로드라면 켜기 전에 결정합니다.
- **용도와 한계.** Count 규칙이 붙인 레이블로 필터링하면 적용 전에 그 규칙이 무엇을 차단할지 볼 수 있습니다. 조회 기간을 넘는 보존, 내보내기, 앱 로그와의 상관 분석이 필요하면 로그 전달을 대신하지 못합니다. 페이지에서 추가한 차단도 Web ACL 변경이므로 7절의 변경 기록에 남깁니다.

GovCloud(US)·중국 Region을 제외한, AWS WAF가 제공되는 모든 상용 Region에서 추가 비용 없이 제공됩니다.

## 7. 안전한 검증과 적용 순서

아래 JSON은 **Web ACL 안의 단일 Rule 예시**이며 완성된 ACL·association·배포 명령이 아닙니다. 승인한 테스트 요청의 고유 header를 `Count`하여 요청 경로와 로그를 확인합니다.

```json
{
  "Name": "DocumentedCanaryCount",
  "Priority": 0,
  "Statement": {
    "ByteMatchStatement": {
      "SearchString": "security-review",
      "FieldToMatch": { "SingleHeader": { "Name": "x-doc-waf-canary" } },
      "TextTransformations": [{ "Priority": 0, "Type": "NONE" }],
      "PositionalConstraint": "EXACTLY"
    }
  },
  "Action": { "Count": {} },
  "VisibilityConfig": {
    "SampledRequestsEnabled": false,
    "CloudWatchMetricsEnabled": true,
    "MetricName": "DocumentedCanaryCount"
  }
}
```

고유 priority와 metric name은 기존 ACL에 맞춰 조정합니다. 이 예시는 악성 요청·오탐 검증을 대신하지 않습니다. 이어서 staging에서 좁게 제한한 benign canary의 Block 동작과 앱 미도달을 확인하고, 업무 replay로 실제 보호 규칙을 평가합니다. Count→Block 전환, 예외 기한, rollback 담당자를 기록합니다.

| 검증 | 기대 결과·저장할 증거 |
|---|---|
| 정상 업무·자동 API client | 성공, 오류율·p95·토큰/Challenge 결과 |
| canary Count·Block | 비종료/종료 action 구분, WAF와 앱 로그 연관 |
| origin 직접·다른 distribution | 설정한 origin 경계에서 거부 |
| body 임계치 전후·대용량 | oversize 처리와 앱 전체 입력 검증 |
| forwarded header 누락·위조 | 신뢰 경계와 규칙 적용 여부 |
| 공유 NAT·분산 키·rate rule 변경 | 정상 사용자 영향과 근사 제한·초기화 |
| ACL 분리·허용 예외·WAF 실패 | 변경 탐지와 명시한 장애 정책 |

실제 WAF·장비 배포, 공격 재현, 부하 측정은 이번 문서 보강에서 실행하지 않았습니다.

## 8. WAF 평가 전에 팀과 정해야 할 질문

AWS WAF를 다른 엣지 사업자와 비교하는 팀은 PoC 전에 거의 같은 질문을 꺼냅니다. 질문마다 테스트가 증명할 수 있는 범위가 달라지므로 테스트 시작 전에 답을 정해 둡니다. *제안*으로 표시한 부분은 설계 가이드이고, 나머지는 인용한 AWS 자료의 내용입니다.

| 질문 | 정할 것 | 근거 |
|---|---|---|
| 비교 테스트에서 사업자를 어떻게 배치하는가? | *제안:* 사업자를 직렬로 잇지 말고 사업자마다 테스트 도메인을 따로 두어 같은 공격 시나리오를 보냅니다. 직렬로 이으면 앞 사업자가 차단한 트래픽은 뒤 사업자에게 도달하지 않습니다. 모든 사업자의 결과를 같은 SIEM으로 모으고, 시나리오마다 탐지 여부와 가중치로 점수를 매깁니다. | 제안 |
| 다른 사용자에게 영향 없이 차단을 시험할 수 있는가? | 운영 환경이나 출시 전 환경과 distribution 또는 web ACL을 공유하는 테스트 도메인은 그 차단도 공유합니다. *제안:* Block 테스트에는 별도 distribution과 web ACL을 씁니다. 차단 없이 탐지만 비교하려면 rule action을 Count로 override합니다. Count도 label과 로그는 남깁니다(3절, 6절). | [S10] |
| 학습형 규칙을 평가하기에 기간이 충분한가? | API Security의 패턴 규칙(JWT 구조)은 첫 요청부터 동작하지만, 행위 탐지는 첫 기준선까지 약 하루, 정확도가 안정되기까지 1~2주가 걸립니다. 2주 이하의 PoC는 앞의 것은 충분히, 뒤의 것은 일부만 평가합니다. IP 주소로만 식별되는 클라이언트는 High로 보고되지 않으므로, 자격 증명 header가 전혀 없는 공격 스크립트로는 기본 Block 동작을 볼 수 없습니다(5절). | [S52] |
| 클라이언트 유형별로 token을 어떻게 받는가? | HTML 페이지는 CloudFront의 SDK 자동 삽입을 씁니다. targeted Bot Control·ATP·ACFP가 있는 CloudFront web ACL에서만 동작하고 JSON만 반환하는 응답에는 삽입되지 않습니다. 켜면 CloudFront가 객체를 압축 없이 가져오고 `Range` header를 제거하므로 지연 시간이나 전송량 비교가 왜곡됩니다. SPA나 다른 도메인의 API는 JavaScript SDK를 통합하고, 호출하는 도메인을 web ACL의 **token domain** 목록(`TokenDomains`)에 넣은 뒤 token을 `x-aws-waf-token` header로 보냅니다. 도메인이 빠지면 `awswaf:managed:token:rejected:domain_mismatch` label이 붙습니다. 네이티브 앱은 mobile SDK를 씁니다. *제안:* 서버 간 호출은 scope-down statement로 Targeted Bot Control에서 제외하고 API Security와 rate-based rule로 보호합니다. | [S70] [S57] [S58] [워크북 09](../networking/expert/09-edge-security-waf-ddos.md) |
| WebSocket은 어떻게 되는가? | handshake는 `Upgrade: websocket`을 담은 HTTP `GET`이며 AWS WAF는 다른 요청처럼 이를 검사하고, managed group이 이를 막을 수 있습니다(handshake에서 `403`). AWS 샘플은 managed group보다 앞에 upgrade header를 허용하는 Allow 규칙을 둡니다. 하지만 그 header는 클라이언트가 정하는 값이고 Allow는 평가를 끝내므로, 이 header를 단 요청은 이후의 managed rule과 rate-based rule을 모두 건너뜁니다(3절의 넓은 조기 Allow 위험). *제안:* 로그의 `terminatingRuleId`로 handshake를 막은 규칙을 찾아 그 규칙만 Count로 override합니다. rule group 뒤에, WebSocket 경로·`GET`·`Upgrade: websocket`이 모두 맞는 요청을 제외하고 그 규칙의 label이 붙은 요청을 차단하는 규칙(label match와 `NOT` 조합)을 둡니다. [워크북 09](../networking/expert/09-edge-security-waf-ddos.md)가 `SizeRestrictions_BODY`에 쓰는 방식입니다. 평가를 일찍 끝내는 규칙이 없으므로 다른 managed rule과 rate-based rule도 handshake를 검사합니다. 메시지 검증은 애플리케이션에 둡니다. | [S65] |
| Amazon Bedrock 호출이 실패하면 AI Security는 어떻게 동작하는가? | Guardrails 호출이 실패하면 `guardrails:call_failed`와 사유 label이 붙고, 기본적으로 `Guardrails_CallFailed` 규칙이 Count하여 메시지는 **평가 없이 통과**합니다(fail-open). Block으로 override하면(fail-closed) 호출이 실패하는 동안 메시지를 계속 차단하며, 여기에는 Bedrock throttling과 반복 실패 후 AWS WAF가 거는 최대 1분의 호출 중지가 포함됩니다. AWS WAF가 web ACL별 자체 속도 제한으로 보내지 않은 호출은 Bedrock quota에 포함되지 않으므로, quota를 늘리면 throttling에는 도움이 되지만 그 제한에는 효과가 없습니다. response inspection을 켜면 응답 경로의 내부 장애 시 override와 관계없이 클라이언트가 오류 응답을 받습니다. 어느 쪽이든 `call_failed` label 지표에 CloudWatch alarm을 겁니다. role에는 `bedrock:InvokeGuardrailChecks`가, web ACL을 수정하는 주체에는 그 role에 대한 `iam:PassRole`이 필요합니다. | [S59] [S68] [S60] [S61] |
| AI 콘텐츠는 어느 Region에서 평가되는가? | CloudFront web ACL은 Region을 선택할 수 없습니다. 각 edge location은 rule group을 쓸 수 있는 Region 중 가장 가까운 곳으로 콘텐츠를 보내며, 그 Region은 시청자나 origin이 있는 국가 밖일 수 있습니다. Asia Pacific (Seoul)은 그 목록에 없으므로(1절) 한국 사용자의 콘텐츠는 한국 밖에서 평가되고, Seoul의 ALB나 API Gateway용 web ACL은 이 rule group을 쓸 수 없습니다. 지원 Region의 ALB와 API Gateway web ACL은 해당 Region에서 평가합니다. 규제 대상 데이터라면 content inspection을 켜기 전에 검토합니다. | [S67] [S61] |
| 긴급 managed rule은 얼마나 빨리 Block에 도달하는가? | 최근의 새 CVE용 규칙은 새 static version에 **Count** action으로 배포되며, 여러 버전에 걸칠 때도 있습니다. CVE-2026-114938의 경우 KnownBadInputs 1.28(2026-11-17)이 `Java4Shell` 규칙 3개를, 1.29(2026-11-19)가 `Java4Shell_AUTHORIZATION_HEADER`를 추가했습니다. 보안 공지 2026-189는 버전을 고정하고 Count로 매칭을 검토한 뒤 Block으로 override하라고 안내하면서, 이 규칙은 일부만 막으며 완전한 해결은 패치라고 밝혔습니다. changelog 기준으로 해당 CVE의 규칙을 모두 담은 최신 static version으로 고정합니다. *제안:* managed rules SNS topic, changelog, 버전 고정, Count 검토, Block override, 변경 기록(7절)을 묶은 runbook을 준비합니다. | [S62] [S63] [워크북 11](../networking/expert/11-waf-rule-engineering.md) |
| 비교 결과를 어디로 모으는가? | Security analytics는 콘솔 전용이고 내보내기가 되지 않습니다. SIEM에서 비교하려면 Firehose, S3 또는 CloudWatch Logs로 로그를 전달합니다(6절). | [S51] [S15] |
| Shield Advanced는 무엇을 포함하는가? | 보호 대상 리소스에 대해 Shield Advanced는 1,500 WCU와 기본 body 검사 크기까지의 AWS WAF 요금을 포함하지만, Bot Control·Fraud Control 같은 **premium rule set은 제외**합니다. 이 비용은 2027년 2월 요금 변경(1절)과 함께 따로 추정합니다. | [S64] |

답은 7절의 검증 표 옆, PoC 계획서에 기록합니다. 회의록이나 대화에만 남은 답은 증거가 아닙니다.

## 다음 학습

- [다층 방어와 침해 대응](./13-defense-in-depth-incident-response.md)
- [Palo Alto·Fortinet NGFW](./15-ngfw-paloalto-fortinet.md)
- [GWLB·GENEVE](./16-gwlb-geneve-inspection.md)
- [이 장의 퀴즈](../quizzes/security/14-waf-edge-api-security-quiz.md)

## 참고 자료와 조사 기준

아래 공식 자료는 2026-10-15에 조회했고, S44~S54와 날짜별 업데이트 링크는 2026-12-15에, S55~S70은 2026-12-16에 조회했습니다. 변경 시 해당 제품·브랜치의 최신 경보와 제약을 다시 확인합니다.

- [S01: Kubernetes: CVE-2025-1974][S01]
- [S09: AWS WAF: Associating a web ACL][S09]
- [S10: AWS WAF: Rule action][S10]
- [S11: AWS WAF: Body inspection sizes][S11]
- [S12: AWS WAF: Oversize request components][S12]
- [S13: AWS WAF: Forwarded IP addresses][S13]
- [S14: AWS WAF: Rate-based rules][S14]
- [S15: AWS WAF: Logging][S15]
- [S16: CloudFront: Restricting access to ALB origins][S16]
- [S17: CloudFront: VPC origins][S17]
- [S18: ALB: Attributes][S18]
- [S36: AWS WAF: Log fields][S36]
- [S37: AWS WAF: Rate evaluation window][S37]
- [S43: AWS WAF: Rate rule caveats][S43]
- [S44: AWS WAF: Resources that you can protect][S44]
- [S45: AWS Amplify: Firewall (Amplify managed firewall)][S45]
- [S46: AWS Amplify: Add a custom firewall to your app][S46]
- [S47: AWS Amplify: Pricing and spend limits][S47]
- [S48: Amplify Hosting: Firewall support for hosted sites][S48]
- [S49: Amazon Lightsail: Distribution security controls][S49]
- [S50: ALB: WAF HTTP/2 traffic inspection behavior (target group attributes)][S50]
- [S51: AWS WAF: Security analytics for protection packs][S51]
- [S52: AWS WAF: API Security][S52]
- [S53: Amplify Hosting: Firewall pricing][S53]
- [S54: Amazon Lightsail API: UpdateDistribution][S54]
- [S55: CloudFront: custom origin 파일 접근 제한][S55]
- [S56: AWS 블로그: 서드파티 방화벽으로 온프레미스 웹 서버의 CloudFront origin 보안 강화][S56]
- [S57: AWS 블로그: AWS WAF JavaScript integration과 token domain][S57]
- [S58: AWS Knowledge Center: AWS WAF mobile SDK token domain 불일치][S58]
- [S59: AWS WAF: AI Security 구성 요소(Amazon Bedrock 호출 실패)][S59]
- [S60: AWS WAF: AI Security용 IAM role][S60]
- [S61: AWS WAF: AI Security rule group 추가][S61]
- [S62: AWS 보안 공지 2026-189][S62]
- [S63: AWS WAF: AWS Managed Rules changelog][S63]
- [S64: AWS 블로그: AWS WAF와 Shield Advanced 결합 비용 추정][S64]
- [S65: AWS 블로그: CloudFront VPC origin을 통한 WebSocket 스트리밍][S65]
- [S66: Amazon VPC: AWS IP 주소 범위 알림][S66]
- [S67: AWS WAF: AI Security][S67]
- [S68: AWS WAF: AI Security 테스트와 배포][S68]
- [S69: CloudFront: origin mutual TLS 활성화][S69]
- [S70: AWS WAF: CloudFront 자동 SDK 통합][S70]

[S01]: https://kubernetes.io/blog/2025/03/24/ingress-nginx-cve-2025-1974/
[S09]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html
[S10]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html
[S11]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-setting-body-inspection-limit.html
[S12]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-oversize-request-components.html
[S13]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-forwarded-ip-address.html
[S14]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based.html
[S15]: https://docs.aws.amazon.com/waf/latest/developerguide/logging.html
[S16]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/restrict-access-to-load-balancer.html
[S17]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html
[S18]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/application-load-balancers.html
[S36]: https://docs.aws.amazon.com/waf/latest/developerguide/logging-fields.html
[S37]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html
[S43]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-caveats.html
[S44]: https://docs.aws.amazon.com/waf/latest/developerguide/how-aws-waf-works-resources.html
[S45]: https://docs.aws.amazon.com/amplify/latest/userguide/WAF-integration.html
[S46]: https://docs.aws.amazon.com/amplify/latest/userguide/customize-your-app-firewall-custom.html
[S47]: https://docs.aws.amazon.com/amplify/latest/userguide/pricing.html
[S48]: https://docs.aws.amazon.com/amplify/hosting/userguide/WAF-integration.html
[S49]: https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-distribution-security.html
[S50]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html
[S51]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-security-analytics.html
[S52]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-api-security.html
[S53]: https://docs.aws.amazon.com/amplify/hosting/userguide/waf-pricing.html
[S54]: https://docs.aws.amazon.com/lightsail/2016-11-28/api-reference/API_UpdateDistribution.html
[S55]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-overview.html
[S56]: https://aws.amazon.com/blogs/networking-and-content-delivery/how-to-enhance-cloudfront-origin-security-of-on-premise-web-servers-using-third-party-firewalls/
[S57]: https://aws.amazon.com/blogs/networking-and-content-delivery/optimizing-web-application-user-experiences-with-aws-waf-javascript-integrations/
[S58]: https://repost.aws/knowledge-center/waf-mobile-sdk-troubleshoot
[S59]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-components.html
[S60]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-role.html
[S61]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-rg-using.html
[S62]: https://aws.amazon.com/security/security-bulletins/2026-189-aws/
[S63]: https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-changelog.html
[S64]: https://aws.amazon.com/blogs/aws-cloud-financial-management/how-to-estimate-your-aws-waf-and-aws-shield-advanced-costs/
[S65]: https://aws.amazon.com/blogs/networking-and-content-delivery/private-ai-agent-with-websocket-streaming-over-cloudfront-vpc-origins-and-the-next-generation-of-opensearch-serverless-for-knowledge-retrieval/
[S66]: https://docs.aws.amazon.com/vpc/latest/userguide/subscribe-notifications.html
[S67]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security.html
[S68]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-deploying.html
[S69]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-enable-mtls-distributions.html
[S70]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-challenge-javascript-sdk-injection.html
