# 在 ALB 和 AWS API 上验证后量子 TLS

> **re:Invent 2026 系列 · 第 16 篇**\
> **测试环境**：首尔区域、内部 ALB 和没有公网 IP 的客户端，`aws-cdk-lib` 2.279.0\
> **测量日期**：2026 年 12 月 22 日\
> **最后更新**：2026 年 12 月 28 日

如今存储的密文可能会在未来被量子计算机解密（“先窃取，后解密”）。解决办法是将密钥交换迁移到混合方案 **X25519MLKEM768**（X25519 + FIPS 203 ML-KEM-768）。只有**客户端和服务器都支持时，才会协商使用该方案；否则连接会静默地采用旧方法**。它仅适用于 TLS 1.3。本页介绍如何验证和启用它。

## 1. 连接区段

```mermaid
flowchart LR
    C[Client] -->|1 listener policy| A[ALB] -->|2 backend policy<br/>per load balancer| T[HTTPS target]
    C2[SDK or CLI] -->|3 client TLS library| S[AWS API endpoint]
```

每个区段都是独立的 TLS 连接，各自都有需要检查的地方。[CloudFront 面向查看器的一侧](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/secure-connections-supported-viewer-protocols-ciphers.html)会自动启用，而[源站一侧的支持则已宣布即将推出](https://aws.amazon.com/security/post-quantum-cryptography/aws-pq-readiness-confidentiality/)。

ClientHello 中的 `key_share` 会增至 1216 字节（1184 + 32），回复中则会增至 1120 字节（1088 + 32）；整个 ClientHello 会从 332 字节（OpenSSL 3.0.22）增至 1,568 字节（3.5.10），在 MTU 为 1,500 的路径上已无法装入单个数据包；请在实际路径上测试旧代理和 DPI 设备。在同一个 VPC 中进行 200 次测试，握手中位数为 4.82ms 至 5.05ms。

## 2. ALB 的默认策略各不相同

| 创建方式（未指定策略） | 默认值 | 验证方式 |
|---|---|---|
| 控制台 | `ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09` | [文档](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html) |
| CLI `create-listener` | **`ELBSecurityPolicy-2016-08`** | 实测 |
| 未启用功能标志的 CDK `ApplicationListener` | **`ELBSecurityPolicy-2016-08`** | 实测 |
| 启用了 `@aws-cdk/aws-elasticloadbalancingv2:usePostQuantumTlsPolicy` 的 CDK | `ELBSecurityPolicy-TLS13-1-2-PQ-2025-09` | 合成 |

`2016-08` 不支持 TLS 1.3，因此绝不可能是 PQ 策略。只有通过 `cdk init` 创建的新项目会在 `cdk.json` 中获得该标志。**请在代码中明确指定策略。**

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

在 `aws-cdk-lib` 2.279.0 中，`SslPolicy.RECOMMENDED` 对应 `2016-08`，而 `RECOMMENDED_TLS` 不含 PQ。PQ 策略仍接受经典密钥交换，因此**并不强制使用 PQ**。名称中带有 `TLS13-1-3` 的 PQ 策略会拒绝 TLS 1.2 客户端，因此请先通过连接日志找出仍在使用的客户端。有关 CNSA 2.0 策略，请参阅 [AWS Load Balancer Controller](../networking/03-aws-lb-controller.md)。

### 防护措施：IAM 条件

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

将创建和修改合并在同一条语句中，会允许现有的 PQ 监听器降级。`DenyDowngradeFromPq` 只会在策略键存在时拒绝操作，因此，从 HTTP 切换到 HTTPS 时如果没有指定策略，操作可能不会被拦截。此情况、NLB 和 SCP 的使用均未经过测试。

## 3. 后端区段

你无法选择后端策略；它会[遵循监听器策略，并按每个负载均衡器应用](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html)。

| 监听器策略 | 使用 OpenSSL 3.5 目标实测结果 |
|---|---|
| 存在任意 PQ 策略 | TLSv1.3, X25519MLKEM768 |
| 非 PQ TLS 1.3 策略 | TLSv1.3, X25519 |
| `2016-08` 和其他策略 | TLSv1.2, prime256v1 |

在同时配置了 PQ 监听器（443）和 `2016-08` 监听器（8443）的 ALB 上，针对 8443 请求的后端连接也使用了 X25519MLKEM768。不支持 ML-KEM 的目标（OpenSSL 3.0）会回退到经典方案。`HTTP` 目标组不使用 TLS。

## 4. 客户端是否真的会提供该方案

仅凭版本号判断容易出错。

| 客户端 | 结果 |
|---|---|
| OpenSSL 3.5.10（Debian 13），Node.js 24.24.0 | PQ |
| Amazon Linux 2023（OpenSSL 3.5.8），默认设置 | **经典方案**（加密策略不包含 ML-KEM） |
| AL2023 + `update-crypto-policies --set DEFAULT:PQ`（AL2023.12+） | PQ |
| 使用 `go.mod` `go 1.23` 的 Go 1.25.14 | **经典方案**（`tlsmlkem=0`） |
| 使用 `go 1.25` 或 `GODEBUG=tlsmlkem=1` 的 Go 1.25.14 | PQ |
| Java 21 + Apache HTTP 客户端 | 经典方案 |
| Java 21 + CRT 客户端（SDK 2.61.5；[自 2.35.11 起为默认值](https://docs.aws.amazon.com/sdkref/latest/guide/pqtls-details.html)） | PQ |
| AWS CLI 2.15.0 / 2.44.6 官方镜像，AL2023 软件包 2.38.0 | 经典方案 / PQ / 经典方案 |

```java
SdkHttpClient http = AwsCrtHttpClient.builder()
    .postQuantumTlsEnabled(true)   // default from 2.35.11
    .build();
```

## 5. 证明：三条记录

`TLSv1.3` 和密码套件名称都无法揭示密钥交换方式。

- **ALB 连接日志**（默认关闭），[第 13 个字段](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-connection-logs.html) `tls_keyexchange`；仅适用于客户端到 ALB 的连接。`-` 表示 RSA 密钥交换（无前向保密性）。

```bash
zcat *.log.gz | awk '{split($14,a,"/"); print a[2], $4, $5, $13}' | sort | uniq -c
```

- **CloudTrail** `tlsDetails.keyExchange`；S3 和 KMS 的记录与数据包捕获结果相符。并非所有服务都会记录该字段，而且由 AWS 服务代表你发起的事件不包含该字段。

```bash
aws cloudtrail lookup-events --max-results 50 \
  --lookup-attributes AttributeKey=EventName,AttributeValue=ListKeys \
  --query 'Events[].CloudTrailEvent' --output text \
| jq -c 'select(.userIdentity.invokedBy == null) | {eventTime, userAgent, keyExchange: .tlsDetails.keyExchange}'
```

- **数据包捕获**：在 `tshark` 中查看 `tls.handshake.extensions_key_share_group`（4588 = X25519MLKEM768，29 = x25519，23 = secp256r1）。

若要在目标端查看结果，可以启用 ALB 的 [`x-amzn-tls-kx` 请求标头](../networking/03-aws-lb-controller.md)（根据文档说明，未实测）。

查找未使用 PQ 的 ALB HTTPS 监听器：

```bash
for lb in $(aws elbv2 describe-load-balancers \
    --query 'LoadBalancers[?Type==`application`].LoadBalancerArn' --output text); do
  aws elbv2 describe-listeners --load-balancer-arn "$lb" --output text \
    --query 'Listeners[?Protocol==`HTTPS` && !contains(SslPolicy, `-PQ-`)].[ListenerArn,SslPolicy]'
done
```

## 6. 仍是经典方案：签名

检查过的端点（S3、KMS 和由 CloudFront 提供服务的文档站点）都使用了 PQ 密钥交换，但握手签名和证书链仍为 RSA。伪造签名必须在连接期间完成，因此优先级有所不同。KMS 的 [ML-DSA 密钥](https://docs.aws.amazon.com/kms/latest/developerguide/pqkeys.html)用于签署数据，并非 TLS 证书。首尔区域的 ACM 拒绝导入 ML-DSA 证书。OpenSSH [自 9.0 起默认提供 PQ 密钥交换](https://www.openssh.com/pq.html)，但 AL2023 的 `DEFAULT` 策略不包含该方案。

## 限制

尚未验证互联网路径上的中间设备、其他区域的 ACM、NLB 和 API Gateway，以及手动创建控制台默认策略的情况。

## 参考资料

- [原文（韩语）](https://blog.atomai.click/aws-post-quantum-tls-alb/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/aws-post-quantum-tls-alb)
- [AL2023 PQ 策略](https://docs.aws.amazon.com/linux/al2023/ug/crypto-policies-pq.html) · [KMS PQ TLS](https://docs.aws.amazon.com/kms/latest/developerguide/pqtls.html) · [SEC204](https://youtu.be/AAWK9hHLnGo)（仅核对了会议摘要）
- [测验](../quizzes/security/29-post-quantum-tls-alb-quiz.md)
