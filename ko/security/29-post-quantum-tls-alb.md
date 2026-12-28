# ALB와 AWS API의 양자내성 TLS 확인

> **re:Invent 2026 시리즈 · 16편**\
> **측정 환경**: 서울 리전, internal ALB와 public IP 없는 client, `aws-cdk-lib` 2.279.0\
> **측정일**: 2026년 12월 22일\
> **마지막 업데이트**: 2026년 12월 28일

지금 저장해 둔 암호문을 나중에 quantum computer로 푸는 위협(harvest now, decrypt later)에 대한 대책은 key exchange를 hybrid **X25519MLKEM768**(X25519 + FIPS 203 ML-KEM-768)로 바꾸는 것입니다. **Client와 server가 모두 지원해야 협상되고, 안 되면 오류 없이 기존 방식으로 연결됩니다.** TLS 1.3에서만 지원됩니다. 이 문서는 협상 여부를 확인하고 켜는 방법을 다룹니다.

## 1. 연결 구간

```mermaid
flowchart LR
    C[Client] -->|① listener 정책| A[ALB] -->|② backend 정책<br/>ALB 단위| T[HTTPS target]
    C2[SDK·CLI] -->|③ client TLS library| S[AWS API endpoint]
```

세 구간은 서로 다른 TLS 연결이며 확인하는 곳도 다릅니다. [CloudFront의 viewer 구간](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/secure-connections-supported-viewer-protocols-ciphers.html)은 자동이지만 [origin 구간은 지원 예정](https://aws.amazon.com/security/post-quantum-cryptography/aws-pq-readiness-confidentiality/)입니다.

ClientHello의 `key_share`가 1216바이트(1184 + 32), 서버 응답이 1120바이트(1088 + 32)로 커집니다. ClientHello 전체는 332바이트(OpenSSL 3.0.22)에서 1,568바이트(3.5.10)가 되어 MTU 1,500 구간에서는 한 packet에 담기지 않습니다. 오래된 proxy·DPI 장비는 실제 경로에서 시험합니다. 같은 VPC의 handshake 200회 중앙값은 4.82ms → 5.05ms였습니다.

## 2. ALB 기본 정책의 차이

| 생성 방법(정책 미지정) | 기본 | 확인 |
|---|---|---|
| Console | `ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09` | [문서](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html) |
| CLI `create-listener` | **`ELBSecurityPolicy-2016-08`** | 실측 |
| CDK `ApplicationListener`, feature flag 없음 | **`ELBSecurityPolicy-2016-08`** | 실측 |
| CDK, `@aws-cdk/aws-elasticloadbalancingv2:usePostQuantumTlsPolicy` 켬 | `ELBSecurityPolicy-TLS13-1-2-PQ-2025-09` | synth로 확인 |

`2016-08`은 TLS 1.3이 없어 PQ가 될 수 없습니다. `cdk init`으로 새로 만든 project의 `cdk.json`에만 flag가 들어 있습니다. **정책을 code에 직접 적으세요.**

```bash
aws elbv2 describe-listeners --load-balancer-arn "$ALB_ARN" \
  --query 'Listeners[].[Port,SslPolicy]' --output text
aws elbv2 modify-listener --listener-arn "$LISTENER_ARN" \
  --ssl-policy ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09
```

```javascript
new elbv2.ApplicationListener(stack, 'Https', {
  loadBalancer: alb, port: 443, certificates: [cert],
  sslPolicy: elbv2.SslPolicy.TLS13_12_RES_PQ,
  open: false,   // 기본값 true는 security group에 0.0.0.0/0 inbound를 추가
  defaultTargetGroups: [tg],
});
```

`aws-cdk-lib` 2.279.0의 `SslPolicy.RECOMMENDED`는 `2016-08`, `RECOMMENDED_TLS`는 PQ가 없는 정책입니다. PQ 정책은 고전 key exchange도 받으므로 **PQ를 강제하지 않습니다.** 이름이 `TLS13-1-3`인 PQ 정책은 TLS 1.2 client를 받지 않으므로, connection log로 남은 client를 먼저 확인합니다. CNSA 2.0 정책은 [AWS Load Balancer Controller](../networking/03-aws-lb-controller.md)를 참고합니다.

### Guardrail: IAM 조건

```json
[
  { "Sid": "DenyCreateHttpsWithoutPq", "Effect": "Deny",
    "Action": "elasticloadbalancing:CreateListener", "Resource": "*",
    "Condition": {
      "StringEquals": { "elasticloadbalancing:ListenerProtocol": "HTTPS" },
      "StringNotLike": { "elasticloadbalancing:SecurityPolicy": "*-PQ-*" } } },
  { "Sid": "DenyDowngradeFromPq", "Effect": "Deny",
    "Action": "elasticloadbalancing:ModifyListener", "Resource": "*",
    "Condition": {
      "Null": { "elasticloadbalancing:SecurityPolicy": "false" },
      "StringNotLike": { "elasticloadbalancing:SecurityPolicy": "*-PQ-*" } } }
]
```

`CreateListener`와 `ModifyListener`를 한 문장으로 묶으면 기존 PQ listener의 downgrade가 통과했습니다. `DenyDowngradeFromPq` 문장은 요청에 정책 key가 있을 때만 거부하므로, HTTP→HTTPS로 바꾸면서 정책을 생략하는 요청은 막지 못할 수 있습니다. 이 경우와 NLB, SCP는 시험하지 않았습니다.

## 3. Backend 구간

Backend 정책은 고를 수 없고 [listener 정책에서 정해지며 **load balancer 단위**](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html)입니다.

| Listener 정책 | OpenSSL 3.5 target에서 실측 |
|---|---|
| PQ 정책이 하나라도 있음 | TLSv1.3, X25519MLKEM768 |
| PQ 아닌 TLS 1.3 정책 | TLSv1.3, X25519 |
| `2016-08` 등 | TLSv1.2, prime256v1 |

PQ listener(443)와 `2016-08` listener(8443)를 함께 둔 ALB에서는 8443 요청의 backend도 X25519MLKEM768이었습니다. Target이 ML-KEM을 모르면(OpenSSL 3.0) 고전으로 내려갑니다. `HTTP` target group에는 TLS가 없습니다.

## 4. Client가 실제로 제안하는가

Version만 보면 틀립니다.

| Client | 결과 |
|---|---|
| OpenSSL 3.5.10(Debian 13), Node.js 24.24.0 | PQ |
| Amazon Linux 2023(OpenSSL 3.5.8) 기본 | **고전** — crypto policy에 ML-KEM 없음 |
| AL2023 + `update-crypto-policies --set DEFAULT:PQ`(AL2023.12+) | PQ |
| Go 1.25.14, `go.mod`가 `go 1.23` | **고전**(`tlsmlkem=0`) |
| Go 1.25.14, `go 1.25` 또는 `GODEBUG=tlsmlkem=1` | PQ |
| Java 21 + Apache HTTP client | 고전 |
| Java 21 + CRT client(SDK 2.61.5, [2.35.11+ 기본](https://docs.aws.amazon.com/sdkref/latest/guide/pqtls-details.html)) | PQ |
| AWS CLI 2.15.0 / 2.44.6 공식 image, AL2023 package 2.38.0 | 고전 / PQ / 고전 |

```java
SdkHttpClient http = AwsCrtHttpClient.builder()
    .postQuantumTlsEnabled(true)   // 2.35.11 이상은 기본값
    .build();
```

## 5. 증명: log 세 가지

`TLSv1.3`과 cipher suite 이름에는 key exchange가 없습니다.

- **ALB connection log**(기본 꺼짐) [13번째 필드](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-connection-logs.html) `tls_keyexchange`. Client→ALB만 기록합니다. `-`는 RSA key exchange(forward secrecy 없음)였습니다.

```bash
zcat *.log.gz | awk '{split($14,a,"/"); print a[2], $4, $5, $13}' | sort | uniq -c
```

- **CloudTrail** `tlsDetails.keyExchange`. S3·KMS에서 packet capture와 일치했습니다. 모든 service가 남기지는 않으며, AWS service가 대신 호출한 event에는 없습니다.

```bash
aws cloudtrail lookup-events --max-results 50 \
  --lookup-attributes AttributeKey=EventName,AttributeValue=ListKeys \
  --query 'Events[].CloudTrailEvent' --output text \
| jq -c 'select(.userIdentity.invokedBy == null) | {eventTime, userAgent, keyExchange: .tlsDetails.keyExchange}'
```

- **Packet capture**: `tshark`의 `tls.handshake.extensions_key_share_group`(4588 = X25519MLKEM768, 29 = x25519, 23 = secp256r1).

Target에서 협상 결과를 보려면 ALB의 [`x-amzn-tls-kx` 요청 header](../networking/03-aws-lb-controller.md)를 켤 수 있습니다(문서 기준, 미측정).

PQ가 아닌 ALB HTTPS listener 검색:

```bash
for lb in $(aws elbv2 describe-load-balancers \
    --query 'LoadBalancers[?Type==`application`].LoadBalancerArn' --output text); do
  aws elbv2 describe-listeners --load-balancer-arn "$lb" --output text \
    --query 'Listeners[?Protocol==`HTTPS` && !contains(SslPolicy, `-PQ-`)].[ListenerArn,SslPolicy]'
done
```

## 6. 아직 고전인 것: 서명

확인한 endpoint(S3, KMS, CloudFront 문서 site)는 key exchange가 PQ여도 handshake 서명과 인증서 chain은 RSA였습니다. 서명 위조는 연결 시점에 가능해야 하므로 우선순위가 다릅니다. KMS의 [ML-DSA key](https://docs.aws.amazon.com/kms/latest/developerguide/pqkeys.html)는 data 서명용이며 TLS 인증서가 아닙니다. 서울 리전의 ACM은 ML-DSA 인증서 import를 거부했습니다. OpenSSH는 [9.0부터 PQ key exchange가 기본](https://www.openssh.com/pq.html)이지만 AL2023 `DEFAULT` 정책에는 빠져 있었습니다.

## 한계

인터넷 경로의 middlebox, 다른 리전의 ACM, NLB·API Gateway, console 기본값의 직접 생성은 확인하지 않았습니다.

## 참고 자료

- [원문: AWS 양자내성 TLS 점검](https://blog.atomai.click/aws-post-quantum-tls-alb/) · [script와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/aws-post-quantum-tls-alb)
- [AL2023 PQ 정책](https://docs.aws.amazon.com/linux/al2023/ug/crypto-policies-pq.html) · [KMS PQ TLS](https://docs.aws.amazon.com/kms/latest/developerguide/pqtls.html) · [SEC204](https://youtu.be/AAWK9hHLnGo)(세션 소개만 확인)
- [퀴즈](../quizzes/security/29-post-quantum-tls-alb-quiz.md)
