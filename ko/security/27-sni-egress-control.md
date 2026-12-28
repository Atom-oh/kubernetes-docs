# Network Firewall의 SNI 위조 차단: Route 53 Resolved IP Validation

> **re:Invent 2026 시리즈 · 14편**\
> **측정 환경**: 서울 리전, AWS Network Firewall(strict order, Classic policy), AWS CLI 2.44.8, `jq`, Amazon Linux 2023(arm64)\
> **측정일**: 2026년 12월 27일\
> **마지막 업데이트**: 2026년 12월 28일

Domain 기반 egress 방화벽은 대개 TLS ClientHello의 SNI를 봅니다. SNI는 client가 적는 값이라 **목적지 IP와 묶여 있지 않습니다.** 이 문서는 [Route 53 Resolved IP Validation](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html)([2026년 10월](https://aws.amazon.com/about-aws/whats-new/2026/10/network-firewall-route-53-ip-validation/))으로 이 틈을 줄이는 구성, 정상 연결이 끊기는 조건, 남는 한계를 정리합니다.

## 1. 검사의 두 시점

VPC Resolver가 답한 IP를 기록해 두고 firewall이 목적지 IP를 비교합니다.

```mermaid
flowchart TB
    D[DNS 조회] -->|답한 IP 기록| R[(조회 기록)]
    S[SYN] --> P{policy 검증<br/>조회된 적 있는 IP인가}
    P --> H[ClientHello] --> Q{rule 조건<br/>SNI와 그 이름으로<br/>조회된 IP인가}
    R -.-> P
    R -.-> Q
```

| 구성 | 질문 |
|---|---|
| Policy의 `Route53ResolvedIPValidation` | **아무 이름으로든** 조회된 IP인가 |
| Rule의 `aws_route_53_resolved_domain` | **이 이름으로** 조회된 IP인가(policy 설정이 켜져 있어야 동작) |

```json
"Route53ResolvedIPValidation": {
  "Action": "REJECT",
  "DNSFirewallRuleGroupId": "<rule-group-id>",
  "DNSExpiryExceptionPolicy": "CONTINUE"
}
```

```text
pass tls $HOME_NET any -> any 443 (tls.sni; content:"example.com"; nocase; startswith; endswith; aws_route_53_resolved_domain:"example.com"; flow:to_server,established; sid:20;)
```

Domain list rule group은 `"TargetTypes": ["TLS_SNI", "AWS_ROUTE_53_RESOLVED_DOMAIN"]`을 씁니다. DNS Firewall rule group은 조회 기록을 받는 통로이므로 비어 있어도 되지만 VPC에 연결돼 있어야 합니다.

## 2. 측정 결과

SNI를 허용 domain으로 적고 다른 server에 연결했습니다(60회).

| 구성 | 통과 |
|---|---|
| SNI만 | 60/60 |
| SNI + policy 검증, 대상 server의 이름이 조회된 적 없음 | 0/30 |
| SNI + policy 검증, 대상 server의 진짜 이름을 1번 조회한 뒤 | **30/30** |
| SNI + rule의 조회 이름 조건 | 0/60 |

Policy 검증은 **IP를 code에 직접 적은 연결**을 막는 층이고, SNI 위조는 이름 조건 rule이 막습니다. 반대로 SNI 없이 IP 조건만 쓰면 같은 IP를 공유하는 다른 이름이 통과합니다(CDN). 조회 기록은 rule group이 연결된 모든 VPC가 [공유](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html)합니다. Alert log의 `route53_resolved_ip: true`는 "어떤 이름으로든 조회됨"일 뿐 정상 판정이 아닙니다. `REJECT`로 켜면 조회되지 않은 IP는 TLS가 아닌 연결도 거부되며, UDP 53으로 `8.8.8.8`에 보낸 조회도 pass rule이 있었지만 차단됐습니다.

## 3. 정상인데 끊기는 연결

| 상황 | 결과 | 조치 |
|---|---|---|
| 켜기 전에 조회해 둔 IP | 15/15 차단 | `ALERT`로 먼저 켜 기록 축적 |
| 다른 DNS(`8.8.8.8`)가 준 S3 IP | 24/50 차단(간헐) | VPC 기본 DNS 사용 |
| Firewall과 다른 AZ의 server | 20/20 차단 | AZ마다 firewall endpoint(조회 기록이 AZ별) |
| Rule에 CNAME 대상만 기재 | 10/10 차단 | Program이 **묻는 이름**을 기재 |

문제가 생길 조건을 골라 만든 결과이며 운영 오탐률이 아닙니다. 반대로 S3처럼 IP가 자주 바뀌는 서비스의 조회 직후 연결과, TTL이 지난 IP를 3시간 재사용한 경우는 `CONTINUE`에서 차단되지 않았습니다(원인은 확정하지 못함).

## 4. 막지 못하는 연결

- **허용 domain 안의 다른 tenant**: 허용한 S3 endpoint로는 타인의 bucket 요청도 S3까지 도달합니다. [S3 VPC endpoint policy](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html)처럼 bucket·account를 보는 통제가 필요합니다.
- **ECH(Encrypted Client Hello)**: 평문 SNI는 provider의 바깥 이름이므로 그 이름을 허용하면 뒤의 site를 구분할 수 없습니다. 허용 목록에 넣지 말고, 관리하는 server·browser에서 ECH를 끕니다.
- 외부 DNS·DoH egress는 막고 [DNS 허용 목록](./26-dns-exfiltration-firewall.md)을 함께 둡니다.

## 5. 도입 순서

최신 AWS CLI를 사용합니다. 옛 버전(2.35.11)은 이 설정을 모르며 `update-firewall-policy`는 정책 전체를 덮어쓰므로 설정이 사라질 수 있습니다. IaC 도구의 지원 여부도 확인합니다.

1. **사전 점검**: FLOW·ALERT log, 정책·rule group의 공유 여부(`NumberOfAssociations`), 조회하는 VPC 전체. 처음 켜거나 끄면 [engine이 재시작될 수 있고](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-policy-setting.html) 기존 연결은 [`StreamExceptionPolicy`](https://docs.aws.amazon.com/network-firewall/latest/developerguide/stream-exception-policy.html)(API 기본 `DROP`)를 따르므로 점검 시간에 작업합니다. Strict order에서는 거부·alert 기본 동작이 필요합니다.
2. 빈 DNS Firewall rule group을 VPC에 연결합니다(DNS Firewall 무응답 시 [기본은 조회 차단](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-vpc-configuration.html)).
3. Policy를 `ALERT`로 켜고 [약 24시간 관찰](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-recommendations.html)합니다.

```bash
# flow log에서 조회된 적 없는 목적지 = 고칠 source 목록
find fwlogs -path '*flow*' -name '*.gz' -exec zcat {} + \
  | jq -r '.event | select(.netflow.route53_resolved_ip == false)
      | [.src_ip, .dest_ip, .dest_port, .proto] | @tsv' | sort | uniq -c | sort -rn
```

4. 먼저 CloudWatch `DnsAzUnavailableFlows`가 0인지 확인합니다. 지원하지 않는 AZ에서는 policy가 `ALERT`여도 이름 rule이 traffic을 버립니다. 그다음 이름 조건을 rule에 추가합니다. **Policy가 `ALERT`여도 rule은 즉시 차단**합니다.
5. Policy를 `REJECT`로 바꾸고 실제 연결로 확인합니다. 변경 직후 수 초는 이전 동작이 섞일 수 있었습니다.
6. 되돌릴 때는 **rule의 이름 조건을 먼저 제거**한 뒤 설정을 지웁니다.

예외 범위 `BypassDestinationValidationIPRanges`(제외 목적지)와 `SourceIPRanges`(검증 출발지)는 반대 의미이며, `SourceIPRanges: []`는 [아무것도 검증하지 않습니다](https://docs.aws.amazon.com/network-firewall/latest/APIReference/API_Route53ResolvedIPValidation.html)(설정 저장만 확인). `SourceIPRanges`를 아예 적지 않으면 firewall의 VPC와 추가로 연결한 VPC 대역만 검증하므로, Transit Gateway 중앙 firewall은 모든 client 대역과 firewall VPC 대역을 직접 적어야 합니다. 빠른 경보는 `DnsUnresolvedFlows`에 겁니다. Policy 검증(SYN)에서 막힌 연결은 alert log가 없고 flow log도 10분 넘게 늦게 나타났습니다. 설정 점검 [`check-egress.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/sni-spoofing-egress)(읽기 전용)가 이름만 믿는 rule을 찾습니다.

## 6. 운영 사례

re:Invent 2026 [SEC364](https://youtu.be/N22qT-aULaE)에서 쿠팡은 여러 계정의 egress를 Transit Gateway로 검사 VPC에 모으고, 기본 거부 + domain 허용, `alert` 병기, 허용 요청의 PR·CI/CD 자동화를 설명했습니다. 중앙 구성에서 AZ 정보를 전달하려면 [firewall을 Transit Gateway에 직접 연결](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html)해야 한다고 문서는 적습니다(미시험, 발표 구성의 재현이 아님).

## 비용과 한계

기능 추가 요금은 없습니다. Firewall은 서울에서 endpoint당 시간당 USD 0.395, 처리 1GB당 USD 0.065입니다([요금표](https://aws.amazon.com/network-firewall/pricing/), 2026-12-27 확인). 조회 기록 만료 동작, DoH, 중앙 구성, IPv6·QUIC, Next Generation policy, 운영 트래픽 오탐률은 확인하지 않았습니다.

## 참고 자료

- [원문: SNI를 속인 나가는 연결의 차단과 오탐](https://blog.atomai.click/sni-spoofing-egress/) · [원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/sni-spoofing-egress)
- [AWS 보안 블로그](https://aws.amazon.com/blogs/security/introducing-route-53-resolved-ip-validation-for-aws-network-firewall/) · [문제 해결](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-troubleshooting.html) · [SNI, RFC 6066](https://www.rfc-editor.org/rfc/rfc6066#section-3)
- [DNS 유출 차단](./26-dns-exfiltration-firewall.md) · [퀴즈](../quizzes/security/27-sni-egress-control-quiz.md)
