# DNS 조회를 통한 데이터 유출의 차단과 탐지

> **re:Invent 2026 시리즈 · 13편**\
> **측정 환경**: 서울 리전, Route 53 Resolver DNS Firewall(Advanced 포함), Resolver query logging\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

Internet 접속을 막은 server에서도 VPC 기본 DNS([Route 53 VPC Resolver](https://docs.aws.amazon.com/vpc/latest/userguide/AmazonDNS-concepts.html))로 가는 조회는 security group과 network ACL로 걸러지지 않습니다. 조회한 이름의 앞부분에 data를 실으면 그 domain의 authoritative server가 받게 됩니다(DNS tunneling). 이 문서는 [DNS Firewall](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-overview.html)로 이 경로를 막고 살피는 구성과 그 한계를 정리합니다. 우회 조건은 다루지 않습니다.

## 1. 남는 경로

나가는(outbound) 규칙이 VPC 내부 443뿐인 server에서 `https://example.com`과 `dig @1.1.1.1`은 timeout됐지만 VPC 기본 DNS의 조회는 답을 받았고, 방금 만든 이름의 `NXDOMAIN`은 **domain 주인의 DNS server까지 다녀온 응답**이었습니다.

| 경로 | Outbound 전부 허용 | VPC 내부 443만 |
|---|---|---|
| VPC 기본 DNS | 됨 | **됨** |
| 웹(443) | 됨 | 막힘 |
| 외부 resolver 직접(53) | 됨 | 막힘 |
| DoH(443) | 됨 | 막힘 |

## 2. 네 겹 구성

```mermaid
flowchart LR
    A[① Outbound 제한<br/>외부 DNS·DoH 차단] --> B[② 허용 domain 목록]
    B --> C[③ Advanced 탐지]
    C --> D[④ Query log 분석]
```

### ① 다른 길을 닫기

DNS Firewall은 VPC 기본 DNS로 온 조회만 봅니다. 53번은 security group에서 허용하지 않고, DoH는 443이므로 목적지를 좁히거나 [Network Firewall](./27-sni-egress-control.md)로 거릅니다.

### ② 허용 목록

금지 목록은 적은 것만 막습니다. 허용 목록은 처음 보는 domain을 모두 막지만 **허용한 domain 아래의 이름은 통과**하므로 좁게 적습니다.

```text
넓음:  *.partner.example      # 하위 이름의 조회를 누가 받는지 모름
좁음:  api.partner.example    # 실제로 쓰는 이름만
```

- Private hosted zone 이름에도 목록 규칙이 적용되므로 내부 이름과 SSM·STS·S3 등 AWS endpoint를 포함합니다.
- 기본으로 CNAME 대상까지 검사하므로 [그 이름도 목록에 필요](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-rule-settings.html)합니다.
- 사용 domain을 모르면 [Automated Allowlists](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/firewall-advanced-automated-allowlists.html)([2026년 11월](https://aws.amazon.com/about-aws/whats-new/2026/11/route-53-dns-firewall-auto-allowlists/))가 후보를 만듭니다(Advanced 요금, 시험하지 않음).

### ③ Advanced 탐지와 규칙 순서

Advanced의 tunneling·DGA 탐지는 confidence를 고릅니다. 직접 만든 조회의 결과(3회, **실제 공격 탐지율이 아니며** 조건을 바꾸면 달라짐):

| Tunneling 규칙 | 데이터를 실은 모양(1,080회) | 정상 이름(긴 무작위 300개 + 실제 서비스 380개) |
|---|---|---|
| HIGH | 30% 탐지 | 오탐 0 |
| LOW | 61% 탐지 | 긴 무작위 이름 40%(300개 중), 실제 서비스 이름 380개 중 1개 의심 |

탐지는 허용 목록을 대신하지 못합니다. DGA 규칙과 tunneling 규칙은 서로를 대신하지 않으므로 필요하면 둘 다 켭니다.

DNS Firewall은 낮은 priority 번호부터 보고 **첫 일치에서 멈춥니다.** `ALERT`도 "경고 후 계속"이 아니라 [**경고 후 통과**](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-rule-actions.html)입니다. 차단 앞에 `ALERT`를 추가하면 차단이 풀립니다. 문서 동작을 근거로 한 제안 순서입니다(전체 구성은 시험하지 않음).

```text
10  BLOCK  tunneling HIGH      # 허용 domain 아래의 유출 모양도 여기서 평가
20  ALLOW  허용 domain
30  BLOCK  *
```

경고 규칙부터 시작합니다. 먼저 [query logging](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-query-logs.html)이나 [EventBridge](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/dns-firewall-eventbridge-integration.html)를 준비하고, 기존 규칙 번호를 확인한 뒤 뒤에 붙입니다.

```bash
aws route53resolver list-firewall-rule-group-associations --vpc-id "$VPC_ID"
G=$(aws route53resolver create-firewall-rule-group --name dns-tunnel-alert \
  --query FirewallRuleGroup.Id --output text)
aws route53resolver create-firewall-rule --firewall-rule-group-id "$G" \
  --name tunnel-low --priority 10 --action ALERT \
  --dns-threat-protection DNS_TUNNELING --confidence-threshold LOW
aws route53resolver associate-firewall-rule-group --firewall-rule-group-id "$G" \
  --vpc-id "$VPC_ID" --priority 9000 --name dns-tunnel-alert
```

- 경고 event에는 **confidence 단계가 없습니다.** 단계별로 세려면 rule group을 나눕니다(Advanced 요금이 group마다).
- 앞선 `ALLOW`나 `BLOCK *`에 걸린 조회는 뒤의 `ALERT`에 닿지 않으므로 **0건을 안전으로 읽지 않습니다.**
- Private hosted zone 이름으로 tunneling 탐지를 시험하면 탐지되지 않아 "고장"으로 오해할 수 있습니다(측정에서 180개 중 0, 원인 미확정). 소유한 public domain으로 확인합니다.
- 장애 시 기본은 조회 차단(fail closed)이며 [VPC 설정](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-vpc-configuration.html)에서 정합니다.

### ④ Query log에서 다시 찾기

탐지가 놓쳐도 log에는 남습니다. CloudWatch Logs Insights:

```text
filter ispresent(srcids.instance)
| parse query_name /(?<parent>[^.]+\.[^.]+)\.$/
| stats count_distinct(query_name) as names, count(*) as lookups by srcids.instance, parent
| sort names desc
| limit 20
```

한 server가 한 domain에 조회한 **서로 다른 이름의 수**입니다. 순위는 범인이 아니라 확인 순서이며, `amazonaws.com`처럼 원래 이름이 많은 domain도 위에 옵니다. `co.kr` 형태는 정규식을 늘립니다.

## 3. 제거 절차

Advanced 규칙이 든 group을 VPC에 연결해 둔 동안 **시간당 USD 0.16**이 과금됩니다. 연결을 끊고(`disassociate-firewall-rule-group`) 완료를 기다린 뒤 rule과 group을 삭제합니다. 원문의 [스크립트](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dns-exfil-firewall)를 참고합니다.

## 비용과 한계

- 목록 규칙은 조회 100만 건당 USD 0.60, 사용자 목록은 domain당 월 USD 0.0005([요금표](https://aws.amazon.com/route53/pricing/), 2026-12-26 확인). Query log 저장 비용은 별도입니다.
- 실제 악성 domain, 양방향 tunnel, 장기간 조회, 다른 리전, `BLOCK *`를 포함한 전체 구성은 확인하지 않았습니다. 조건 파일을 공개하지 않아 독자가 비율을 재현할 수 없습니다.
- IP를 직접 쓰는 연결은 DNS를 거치지 않아 이 구성에 보이지 않습니다.

## 참고 자료

- [원문: DNS 조회로 새는 데이터의 탐지와 차단](https://blog.atomai.click/dns-exfiltration-firewall/) · [종류별 집계](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dns-exfil-firewall)
- [Advanced 탐지](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/firewall-advanced-protections.html) · [AWS 블로그: egress 통제](https://aws.amazon.com/blogs/security/prevent-data-exfiltration-aws-egress-controls-for-cloud-workloads/)
- [퀴즈](../quizzes/security/26-dns-exfiltration-firewall-quiz.md)
