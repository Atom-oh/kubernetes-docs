# ALB と AWS API でポスト量子 TLS を検証する

> **re:Invent 2026 シリーズ · 第16回**\
> **テスト環境**: ソウルリージョン、内部 ALB、パブリック IP を持たないクライアント、`aws-cdk-lib` 2.279.0\
> **測定日**: 2026年12月22日\
> **最終更新日**: 2026年12月28日

現在保存されている暗号文が、将来、量子コンピューターによって解読される可能性があります（「今収集し、後で解読する」）。その対策として、鍵交換をハイブリッド方式の **X25519MLKEM768**（X25519 + FIPS 203 ML-KEM-768）に移行します。これは**クライアントとサーバーの両方が対応している場合にのみネゴシエートされ、そうでなければ接続は通知なく従来の方式を使います。** TLS 1.3 でのみ利用できます。このページでは、その検証方法と有効化方法を説明します。

## 1. 接続区間

```mermaid
flowchart LR
    C[Client] -->|1 listener policy| A[ALB] -->|2 backend policy<br/>per load balancer| T[HTTPS target]
    C2[SDK or CLI] -->|3 client TLS library| S[AWS API endpoint]
```

各区間はそれぞれ独立した TLS 接続であり、確認箇所も異なります。[CloudFront のビューワー側](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/secure-connections-supported-viewer-protocols-ciphers.html)は自動で対応しますが、[オリジン側は今後提供予定と発表されています](https://aws.amazon.com/security/post-quantum-cryptography/aws-pq-readiness-confidentiality/)。

ClientHello の `key_share` は1216バイト（1184 + 32）に、応答では1120バイト（1088 + 32）になります。また、ClientHello 全体は332バイト（OpenSSL 3.0.22）から1,568バイト（3.5.10）に増加します。これでは MTU 1,500 の経路で1つのパケットに収まらないため、実際の経路上にある古いプロキシや DPI 装置をテストしてください。1つの VPC 内で200回実行した場合のハンドシェイク時間の中央値は、4.82ms から5.05msでした。

## 2. ALB のデフォルトポリシーは作成方法によって異なる

| 作成方法（ポリシー指定なし） | デフォルト | 検証方法 |
|---|---|---|
| コンソール | `ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09` | [ドキュメント](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html) |
| CLI `create-listener` | **`ELBSecurityPolicy-2016-08`** | 実測 |
| CDK `ApplicationListener`（機能フラグなし） | **`ELBSecurityPolicy-2016-08`** | 実測 |
| `@aws-cdk/aws-elasticloadbalancingv2:usePostQuantumTlsPolicy` を使った CDK | `ELBSecurityPolicy-TLS13-1-2-PQ-2025-09` | 合成結果 |

`2016-08` は TLS 1.3 に対応していないため、ポスト量子対応にはなりません。`cdk init` で作成した新規プロジェクトにのみ、このフラグが `cdk.json` に設定されています。**ポリシーはコードに明示してください。**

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

`aws-cdk-lib` 2.279.0 では、`SslPolicy.RECOMMENDED` は `2016-08` であり、`RECOMMENDED_TLS` はポスト量子に対応していません。ポスト量子ポリシーでも従来型の鍵交換が引き続き許可されるため、**ポスト量子方式を強制するものではありません**。`TLS13-1-3` という名前のポスト量子ポリシーは TLS 1.2 クライアントを拒否するため、まず接続ログで残存クライアントを確認してください。CNSA 2.0 ポリシーについては、[AWS Load Balancer Controller](../networking/03-aws-lb-controller.md) を参照してください。

### ガードレール: IAM 条件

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

作成と変更を1つのステートメントにまとめると、既存のポスト量子対応リスナーをダウングレードできてしまいます。`DenyDowngradeFromPq` はポリシーキーが存在する場合にのみ拒否するため、ポリシーを指定せずに HTTP から HTTPS に切り替える操作はブロックされない可能性があります。このケース、NLB、および SCP での使用は検証していません。

## 3. バックエンド区間

バックエンドポリシーは選択できません。[リスナーポリシーに従い、**ロードバランサーごとに適用されます**](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html)。

| リスナーポリシー | OpenSSL 3.5 のターゲットでの実測結果 |
|---|---|
| ポスト量子ポリシーが設定されている場合 | TLSv1.3, X25519MLKEM768 |
| ポスト量子非対応の TLS 1.3 ポリシー | TLSv1.3, X25519 |
| `2016-08` など | TLSv1.2, prime256v1 |

ポスト量子対応リスナー（443）と `2016-08` リスナー（8443）を持つ ALB では、8443 へのリクエストに対するバックエンド接続も X25519MLKEM768 でした。ML-KEM に対応していないターゲット（OpenSSL 3.0）では、従来方式にフォールバックします。`HTTP` ターゲットグループには TLS がありません。

## 4. クライアントが実際に対応方式を提示しているか

バージョンだけでは判断を誤ります。

| クライアント | 結果 |
|---|---|
| OpenSSL 3.5.10（Debian 13）、Node.js 24.24.0 | ポスト量子 |
| Amazon Linux 2023（OpenSSL 3.5.8）、デフォルト | **従来方式**（暗号ポリシーに ML-KEM がない） |
| AL2023 + `update-crypto-policies --set DEFAULT:PQ`（AL2023.12 以降） | ポスト量子 |
| `go.mod` が `go 1.23` の Go 1.25.14 | **従来方式**（`tlsmlkem=0`） |
| `go 1.25` または `GODEBUG=tlsmlkem=1` を指定した Go 1.25.14 | ポスト量子 |
| Java 21 + Apache HTTP client | 従来方式 |
| Java 21 + CRT client（SDK 2.61.5。[2.35.11 以降のデフォルト](https://docs.aws.amazon.com/sdkref/latest/guide/pqtls-details.html)） | ポスト量子 |
| AWS CLI 2.15.0 / 2.44.6 の公式イメージ、AL2023 パッケージ 2.38.0 | 従来方式 / ポスト量子 / 従来方式 |

```java
SdkHttpClient http = AwsCrtHttpClient.builder()
    .postQuantumTlsEnabled(true)   // default from 2.35.11
    .build();
```

## 5. 証拠: 3種類の記録

`TLSv1.3` も暗号スイート名も、鍵交換方式を明らかにしません。

- **ALB 接続ログ**（デフォルトでは無効）。[13番目のフィールド](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-connection-logs.html) `tls_keyexchange` を確認します。対象はクライアントから ALB への接続のみです。`-` は RSA 鍵交換（前方秘匿性なし）を意味していました。

```bash
zcat *.log.gz | awk '{split($14,a,"/"); print a[2], $4, $5, $13}' | sort | uniq -c
```

- **CloudTrail** の `tlsDetails.keyExchange`。S3 と KMS のパケットキャプチャと一致しました。すべてのサービスがこの情報を記録するわけではなく、AWS サービスがユーザーに代わって実行したイベントには含まれません。

```bash
aws cloudtrail lookup-events --max-results 50 \
  --lookup-attributes AttributeKey=EventName,AttributeValue=ListKeys \
  --query 'Events[].CloudTrailEvent' --output text \
| jq -c 'select(.userIdentity.invokedBy == null) | {eventTime, userAgent, keyExchange: .tlsDetails.keyExchange}'
```

- **パケットキャプチャ**: `tshark` の `tls.handshake.extensions_key_share_group`（4588 = X25519MLKEM768、29 = x25519、23 = secp256r1）。

ターゲット側で結果を確認するには、ALB の [`x-amzn-tls-kx` リクエストヘッダー](../networking/03-aws-lb-controller.md)を有効にできます（ドキュメントに記載されていますが、実測はしていません）。

ポスト量子対応ではない ALB HTTPS リスナーを検索します。

```bash
for lb in $(aws elbv2 describe-load-balancers \
    --query 'LoadBalancers[?Type==`application`].LoadBalancerArn' --output text); do
  aws elbv2 describe-listeners --load-balancer-arn "$lb" --output text \
    --query 'Listeners[?Protocol==`HTTPS` && !contains(SslPolicy, `-PQ-`)].[ListenerArn,SslPolicy]'
done
```

## 6. 依然として従来方式: 署名

確認したエンドポイント（S3、KMS、CloudFront で配信されるドキュメントサイト）では、鍵交換はポスト量子対応でしたが、ハンドシェイクの署名と証明書チェーンは RSA でした。署名の偽造は接続中に行う必要があるため、優先度は異なります。KMS の [ML-DSA キー](https://docs.aws.amazon.com/kms/latest/developerguide/pqkeys.html)はデータに署名するものであり、TLS 証明書ではありません。ソウルでは ACM が ML-DSA 証明書のインポートを拒否しました。OpenSSH は[バージョン9.0以降、デフォルトでポスト量子鍵交換を提示します](https://www.openssh.com/pq.html)が、AL2023 の `DEFAULT` ポリシーには含まれていません。

## 制限事項

インターネット経路上の中間装置、他のリージョンの ACM、NLB と API Gateway、およびコンソールのデフォルトを手動で再現する方法は検証していません。

## 参考資料

- [元記事（韓国語）](https://blog.atomai.click/aws-post-quantum-tls-alb/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/aws-post-quantum-tls-alb)
- [AL2023 のポスト量子ポリシー](https://docs.aws.amazon.com/linux/al2023/ug/crypto-policies-pq.html) · [KMS のポスト量子 TLS](https://docs.aws.amazon.com/kms/latest/developerguide/pqtls.html) · [SEC204](https://youtu.be/AAWK9hHLnGo)（セッション概要のみ確認）
- [クイズ](../quizzes/security/29-post-quantum-tls-alb-quiz.md)
