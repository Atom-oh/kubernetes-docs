# Verifying Post-Quantum TLS on ALB and AWS APIs

> **re:Invent 2026 Series · Part 16**\
> **Test environment**: Seoul Region, internal ALB and a client without public IP, `aws-cdk-lib` 2.279.0\
> **Measured on**: December 22, 2026\
> **Last Updated**: December 28, 2026

Ciphertext stored today could be decrypted later by a quantum computer ("harvest now, decrypt later"). The answer is moving key exchange to the hybrid **X25519MLKEM768** (X25519 + FIPS 203 ML-KEM-768). It is negotiated only when **both client and server support it; otherwise the connection silently uses the old method.** It exists only in TLS 1.3. This page covers verifying and enabling it.

## 1. Connection segments

```mermaid
flowchart LR
    C[Client] -->|1 listener policy| A[ALB] -->|2 backend policy<br/>per load balancer| T[HTTPS target]
    C2[SDK or CLI] -->|3 client TLS library| S[AWS API endpoint]
```

Each segment is a separate TLS connection with its own place to check. The [CloudFront viewer side](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/secure-connections-supported-viewer-protocols-ciphers.html) is automatic, while the [origin side is announced as coming](https://aws.amazon.com/security/post-quantum-cryptography/aws-pq-readiness-confidentiality/).

`key_share` grows to 1216 bytes (1184 + 32) in ClientHello and 1120 (1088 + 32) in the reply, and the whole ClientHello grows from 332 bytes (OpenSSL 3.0.22) to 1,568 (3.5.10), which no longer fits one packet on a 1,500 MTU path; test old proxies and DPI boxes on the real path. Median handshake over 200 runs in one VPC: 4.82ms to 5.05ms.

## 2. ALB default policies differ

| Created with (no policy) | Default | Verified |
|---|---|---|
| Console | `ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09` | [documentation](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html) |
| CLI `create-listener` | **`ELBSecurityPolicy-2016-08`** | measured |
| CDK `ApplicationListener` without feature flag | **`ELBSecurityPolicy-2016-08`** | measured |
| CDK with `@aws-cdk/aws-elasticloadbalancingv2:usePostQuantumTlsPolicy` | `ELBSecurityPolicy-TLS13-1-2-PQ-2025-09` | synthesis |

`2016-08` has no TLS 1.3 so it can never be PQ. Only new projects from `cdk init` get the flag in `cdk.json`. **Write the policy in code.**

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
  open: false,   // default true adds 0.0.0.0/0 inbound to the security group
  defaultTargetGroups: [tg],
});
```

In `aws-cdk-lib` 2.279.0, `SslPolicy.RECOMMENDED` is `2016-08` and `RECOMMENDED_TLS` has no PQ. PQ policies still accept classical key exchange, so they **do not enforce PQ**. PQ policies named `TLS13-1-3` reject TLS 1.2 clients, so find remaining clients in connection logs first. For CNSA 2.0 policies see [AWS Load Balancer Controller](../networking/03-aws-lb-controller.md).

### Guardrail: IAM conditions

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

One combined statement for create and modify let an existing PQ listener be downgraded. `DenyDowngradeFromPq` denies only when the policy key is present, so switching HTTP to HTTPS while omitting the policy may not be blocked. That case, NLB and SCP use were not tested.

## 3. Backend segment

You cannot pick the backend policy; it [follows the listener policies and applies **per load balancer**](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html).

| Listener policy | Measured with an OpenSSL 3.5 target |
|---|---|
| Any PQ policy present | TLSv1.3, X25519MLKEM768 |
| Non-PQ TLS 1.3 policy | TLSv1.3, X25519 |
| `2016-08` and others | TLSv1.2, prime256v1 |

On an ALB with a PQ listener (443) and a `2016-08` listener (8443), backend connections for 8443 requests were X25519MLKEM768 too. A target without ML-KEM (OpenSSL 3.0) falls back to classical. `HTTP` target groups have no TLS.

## 4. Does the client really offer it

Version alone misleads.

| Client | Result |
|---|---|
| OpenSSL 3.5.10 (Debian 13), Node.js 24.24.0 | PQ |
| Amazon Linux 2023 (OpenSSL 3.5.8), default | **classical** (crypto policy has no ML-KEM) |
| AL2023 + `update-crypto-policies --set DEFAULT:PQ` (AL2023.12+) | PQ |
| Go 1.25.14 with `go.mod` `go 1.23` | **classical** (`tlsmlkem=0`) |
| Go 1.25.14 with `go 1.25` or `GODEBUG=tlsmlkem=1` | PQ |
| Java 21 + Apache HTTP client | classical |
| Java 21 + CRT client (SDK 2.61.5; [default since 2.35.11](https://docs.aws.amazon.com/sdkref/latest/guide/pqtls-details.html)) | PQ |
| AWS CLI 2.15.0 / 2.44.6 official images, AL2023 package 2.38.0 | classical / PQ / classical |

```java
SdkHttpClient http = AwsCrtHttpClient.builder()
    .postQuantumTlsEnabled(true)   // default from 2.35.11
    .build();
```

## 5. Proof: three records

Neither `TLSv1.3` nor the cipher suite name reveals the key exchange.

- **ALB connection log** (off by default), [13th field](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-connection-logs.html) `tls_keyexchange`; client-to-ALB only. A `-` meant RSA key exchange (no forward secrecy).

```bash
zcat *.log.gz | awk '{split($14,a,"/"); print a[2], $4, $5, $13}' | sort | uniq -c
```

- **CloudTrail** `tlsDetails.keyExchange`; matched packet captures for S3 and KMS. Not every service records it, and events made by AWS services on your behalf lack it.

```bash
aws cloudtrail lookup-events --max-results 50 \
  --lookup-attributes AttributeKey=EventName,AttributeValue=ListKeys \
  --query 'Events[].CloudTrailEvent' --output text \
| jq -c 'select(.userIdentity.invokedBy == null) | {eventTime, userAgent, keyExchange: .tlsDetails.keyExchange}'
```

- **Packet capture**: `tls.handshake.extensions_key_share_group` in `tshark` (4588 = X25519MLKEM768, 29 = x25519, 23 = secp256r1).

To see the result at the target, the ALB [`x-amzn-tls-kx` request header](../networking/03-aws-lb-controller.md) can be enabled (per documentation, not measured).

Find ALB HTTPS listeners without PQ:

```bash
for lb in $(aws elbv2 describe-load-balancers \
    --query 'LoadBalancers[?Type==`application`].LoadBalancerArn' --output text); do
  aws elbv2 describe-listeners --load-balancer-arn "$lb" --output text \
    --query 'Listeners[?Protocol==`HTTPS` && !contains(SslPolicy, `-PQ-`)].[ListenerArn,SslPolicy]'
done
```

## 6. Still classical: signatures

The endpoints checked (S3, KMS, a CloudFront-served docs site) had PQ key exchange but RSA handshake signatures and chains. Forging a signature must happen during the connection, so priority differs. KMS [ML-DSA keys](https://docs.aws.amazon.com/kms/latest/developerguide/pqkeys.html) sign data and are not TLS certificates. ACM in Seoul rejected importing an ML-DSA certificate. OpenSSH [offers PQ key exchange by default since 9.0](https://www.openssh.com/pq.html), but AL2023's `DEFAULT` policy omits it.

## Limits

Middleboxes on internet paths, ACM in other Regions, NLB and API Gateway, and creating the console default by hand were not verified.

## References

- [Source article (Korean)](https://blog.atomai.click/aws-post-quantum-tls-alb/) · [Scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/aws-post-quantum-tls-alb)
- [AL2023 PQ policy](https://docs.aws.amazon.com/linux/al2023/ug/crypto-policies-pq.html) · [KMS PQ TLS](https://docs.aws.amazon.com/kms/latest/developerguide/pqtls.html) · [SEC204](https://youtu.be/AAWK9hHLnGo) (only the session abstract was checked)
- [Quiz](../quizzes/security/29-post-quantum-tls-alb-quiz.md)
