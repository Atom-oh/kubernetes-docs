# AWS Load Balancer Controller

> **レビュー基準**: AWS Load Balancer Controller / Helm chart v3.6.0
> **最終更新日**: 2026年12月15日

## 概要

AWS Load Balancer Controller は、Kubernetes クラスター向けに AWS Elastic Load Balancer (ELB) を管理するコントローラーです。Kubernetes の Ingress および Service リソースを、AWS Application Load Balancer (ALB) および Network Load Balancer (NLB) と自動的に連携させます。

### 主な機能

- **Application Load Balancer (ALB)**: HTTP/HTTPS トラフィック、パスベースルーティング、ホストベースルーティング
- **Network Load Balancer (NLB)**: TCP/UDP トラフィック、高性能な L4 負荷分散
- **TargetGroupBinding**: 既存の Target Group を Kubernetes Service に接続
- **AWS WAF 統合**: Web Application Firewall の適用
- **AWS Shield**: DDoS 保護

![EKS クラスター内の Ingress および Service リソースが AWS Load Balancer Controller を起動し、コントローラーがそれぞれ独自の Target Group を持つ Application Load Balancer と Network Load Balancer を作成する様子を示す図。TargetGroupBinding は既存の Target Group を直接バインドし、両方の Target Group に同じバックエンド Pod が登録される。](../.gitbook/assets/en-networking-03-aws-lb-controller-0.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-03-aws-lb-controller-0.html)

## アーキテクチャ

### コントローラーの動作

![AWS Load Balancer Controller が新しい Ingress または Service に反応し、ELBv2 API を通じて ALB または NLB、Target Group、リスナールールを作成してリソースのステータスを更新し、Pod の変更に合わせてターゲットを登録し続けるシーケンス。](../.gitbook/assets/en-networking-03-aws-lb-controller-1.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-03-aws-lb-controller-1.html)

### コンポーネント構成

RBAC、CRD、プローブ、Webhook 証明書を含む、リリース済みの Chart をすべてインストールしてください。コントローラーは Kubernetes オブジェクトを監視して AWS API を呼び出します。アプリケーションのトラフィックは、コントローラーの Pod ではなく、ロードバランサーとそのターゲットを通過します。リーダー選出を使う場合、1 つのレプリカが調整処理を行い、残りはスタンバイ容量と Webhook の可用性を提供します。レプリカ数だけでは、ノードまたは Availability Zone 間への配置は保証されません。

## 前提条件

### 所有権と互換性

この章では、**セルフマネージドのオープンソースコントローラー**を設定します。EKS Auto Mode は独自のマネージド負荷分散機能を提供します。NLB Service には `eks.amazonaws.com/nlb`、ALB IngressClass には `eks.amazonaws.com/alb` を使用し、その TargetGroupBinding API は `elbv2.k8s.aws/v1beta1` とは異なります。クラスを変更したり、すべてのアノテーションをそのままコピーしたりするのではなく、Auto Mode の移行ガイドを確認してください。両方のモデルが存在する場合は、明示的なクラスを指定することで曖昧さを避けられます。

現在サポートされている EKS Kubernetes リリースを使用し、クラスター全体で CRD を共有するすべてのコントローラーについて互換性を確認してください。LBC **v3.6.0** は **2026-10-05** にリリースされ、確認済みの Chart **3.6.0** にはそのコントローラーが含まれています。v3.6.0 も、v3.5.0 と同じ Gateway API **v1.6.0** CRD を基準としているため、Gateway API ユーザーはアップグレード前に v1.6.0 CRD が必要です。リリースノートでは、コントローラーのアップグレード前に最新の AWS 提供 LBC CRD（Chart の `helm show crds` 出力）を適用するよう求めています。また、LBC 固有の Gateway CRD は `gateway.k8s.aws/v1` を使用します。これは、任意の最新 Gateway API または Kubernetes リリースに互換性があるという意味ではありません。以前の一般的な「Kubernetes 1.22 以降」というインストール要件は、現在の EKS サポートマトリックスではありません。

コントローラーの Webhook には、コントロールプレーンから TCP 9443 への到達性が必要です。IMDS が制限されている場合や、コントローラーが Fargate/Hybrid Nodes 上で動作する場合は、リージョンと VPC の値を明示的に設定し、そのコンピューティングタイプでサポートされる認証情報の仕組みを選択してください。IP ターゲットには、VPC 内でルーティング可能な Pod アドレスと、サポートされているエンドポイント/ENI 検出が必要です。Amazon VPC CNI は EKS で一般的に使われる選択肢ですが、使用可能な CNI 構成はそれだけではありません。Instance ターゲットには、NodePort に対応した Service と適切なノードネットワークが必要です。



### 1. IAM ポリシーの作成

**v3.6.0** に同梱された IAM ポリシーを、正しい AWS パーティションで使用してください。広範な検出権限およびセキュリティグループ権限、リソース/タグの条件、このデプロイで有効にする機能を確認してください。ポリシーを作成する前に、レビュー済みのポリシーを保存してください。アップストリームのポリシーを最小権限が保証されたものとみなしたり、古い v2.8 ポリシーを現在のインストールにコピーしたりしないでください。コントローラーの AWS 認証情報には、サポートされているノード上で **IRSA または EKS Pod Identity** を使用できます。これらは Kubernetes API RBAC とは別のものです。

### 2. IRSA の設定

```bash
export AWS_REGION=us-east-1
export CLUSTER_NAME=my-cluster
export AWS_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
export VPC_ID="$(aws eks describe-cluster --name "$CLUSTER_NAME" \
  --query 'cluster.resourcesVpcConfig.vpcId' --output text)"
kubectl config current-context

aws eks describe-cluster --name "$CLUSTER_NAME" \
  --query cluster.identity.oidc.issuer --output text
# Only if this cluster's IAM OIDC provider does not already exist:
eksctl utils associate-iam-oidc-provider --cluster "$CLUSTER_NAME" \
  --region "$AWS_REGION" --approve

curl --fail --location --output iam-policy-upstream.json \
  https://raw.githubusercontent.com/kubernetes-sigs/aws-load-balancer-controller/v3.6.0/docs/install/iam_policy.json
export REVIEWED_POLICY_FILE=iam-policy-reviewed.json
test -s "$REVIEWED_POLICY_FILE"
export CONTROLLER_POLICY_ARN="$(aws iam create-policy \
  --policy-name AWSLoadBalancerControllerIAMPolicy \
  --policy-document "file://$REVIEWED_POLICY_FILE" --query Policy.Arn --output text)"
eksctl create iamserviceaccount --cluster "$CLUSTER_NAME" --region "$AWS_REGION" \
  --namespace kube-system --name aws-load-balancer-controller \
  --attach-policy-arn "$CONTROLLER_POLICY_ARN" --approve
```

既存のレビュー済みポリシー/ロールがある場合は、再作成せずに再利用してください。再利用する IRSA ロールには、このクラスターの OIDC プロバイダーと、対象の ServiceAccount を信頼する信頼ポリシーステートメントが必要です。既存の ServiceAccount を使用する場合は、変更する前に所有者とアノテーションを確認してください。Pod Identity は専用のエージェント/関連付けとロールの信頼設定を使用します。静的アクセスキーを Chart の値にコピーしないでください。

## インストール

### Helm によるインストール

```bash
helm repo add eks https://aws.github.io/eks-charts
helm repo update eks
helm pull eks/aws-load-balancer-controller --version 3.6.0

# Review cluster-wide CRD changes and other controllers before applying.
curl --fail --location --output gateway-api-v1.6.0.yaml \
  https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.6.0/standard-install.yaml
kubectl apply --server-side -f gateway-api-v1.6.0.yaml
helm show crds ./aws-load-balancer-controller-3.6.0.tgz > lbc-crds.yaml
kubectl apply --server-side -f lbc-crds.yaml

# Save the values below as controller-values.yaml and replace its cluster/region/VPC.
helm install aws-load-balancer-controller ./aws-load-balancer-controller-3.6.0.tgz \
  -n kube-system -f controller-values.yaml --wait --timeout 5m
```

```yaml
# values.yaml example
clusterName: my-cluster
serviceAccount:
  create: false
  name: aws-load-balancer-controller

region: us-east-1
vpcId: vpc-0123456789abcdef0

# Resource settings
resources:
  requests:
    cpu: 100m
    memory: 128Mi
  limits:
    cpu: 200m
    memory: 256Mi

# Replica count
replicaCount: 2

# Pod Disruption Budget
podDisruptionBudget:
  minAvailable: 1

# Anti-Affinity for HA
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          labelSelector:
            matchExpressions:
              - key: app.kubernetes.io/name
                operator: In
                values:
                  - aws-load-balancer-controller
          topologyKey: kubernetes.io/hostname

# Webhook certificates
enableCertManager: false

# Log level
logLevel: info

# IngressClass settings
ingressClass: alb
createIngressClassResource: true

# Additional settings
enableShield: false
enableWaf: false
enableWafv2: true
# Use explicit Service classes; do not claim unclassified LoadBalancer Services.
enableServiceMutatorWebhook: false
enableEndpointSlices: true
keepTLSSecret: true
clusterSecretsPermissions:
  allowAllSecrets: false
```

リソース値は例であり、本番環境の測定済みサイジング値ではありません。既存のリリースには、保存済みの値を使ったレビュー済みの `helm upgrade` が必要です。Helm は CRD を自動的にはアップグレードしません。`enableServiceMutatorWebhook: false` の場合、この章の NLB Service では `service.k8s.aws/nlb` を明示的に指定します。それ以外の場合、デフォルトの Webhook は新規作成される LoadBalancer Service を変更しますが、後から type を変更する既存の Service は変更しません。`keepTLSSecret: true` は、利用可能な場合に Helm 管理の Webhook Secret を再利用します。GitOps/ローテーション時には CA バンドルと Pod 証明書を調整するか、互換性のある cert-manager を別途インストールして使用してください。アップグレードを強制するために共有 CRD を削除しないでください。

### インストールの確認

```bash
# Check Deployment status
kubectl get deployment -n kube-system aws-load-balancer-controller

# Check Pod status
kubectl get pods -n kube-system -l app.kubernetes.io/name=aws-load-balancer-controller

# Check logs
kubectl logs -n kube-system -l app.kubernetes.io/name=aws-load-balancer-controller

# Check IngressClass
kubectl get ingressclass
```

## Application Load Balancer (ALB)

以下の各マニフェストは、それぞれ独立した例として扱ってください。アカウント/リソース ID、ドメイン、サブネット、セキュリティグループ、証明書 ARN は、対象リージョンで確認済みの値に置き換えてください。参照先の namespace、Service、正常なバックエンドワークロードを先に作成してください。Service の port 80 と target port 8080 は異なる役割を持ちます。containerPort を宣言しても、アプリケーションがリッスンしたり `/health` を実装したりするとは限りません。ヘルスエンドポイント、実際のターゲットポート、HTTP/TLS プロトコル、セキュリティグループ、NetworkPolicy の設定は一致させる必要があります。概要図のイメージは **IP ターゲット**を示しています。Instance ターゲットはノードを登録し、NodePort を使用します。TargetGroupBinding もこのコントローラーによって調整されます。また、シーケンス図は説明用であり、アトミックなトランザクションを表すものではありません。

### 基本的な Ingress 設定

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-ingress
  namespace: default
  annotations:
    # ALB scheme (internet-facing or internal)
    alb.ingress.kubernetes.io/scheme: internet-facing

    # Target Type (ip or instance)
    alb.ingress.kubernetes.io/target-type: ip

    # Listener ports
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTP": 80}, {"HTTPS": 443}]'

    # SSL redirect
    alb.ingress.kubernetes.io/ssl-redirect: "443"

    # ACM certificate
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:us-east-1:ACCOUNT:certificate/CERT_ID

    # Subnet specification
    alb.ingress.kubernetes.io/subnets: subnet-xxx,subnet-yyy,subnet-zzz

    # Security groups
    alb.ingress.kubernetes.io/security-groups: sg-xxxxxxxxx
    alb.ingress.kubernetes.io/manage-backend-security-group-rules: "true"

    # Health check settings
    alb.ingress.kubernetes.io/healthcheck-path: /health
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: "15"
    alb.ingress.kubernetes.io/healthcheck-timeout-seconds: "5"
    alb.ingress.kubernetes.io/healthy-threshold-count: "2"
    alb.ingress.kubernetes.io/unhealthy-threshold-count: "2"

spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api-service
                port:
                  number: 80
```

### 高度な Ingress 設定

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: advanced-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip

    # Group multiple Ingresses into single ALB
    alb.ingress.kubernetes.io/group.name: my-app-group
    alb.ingress.kubernetes.io/group.order: "10"

    # Target group attributes
    alb.ingress.kubernetes.io/target-group-attributes: >-
      stickiness.enabled=true,
      stickiness.lb_cookie.duration_seconds=60,
      slow_start.duration_seconds=30,
      deregistration_delay.timeout_seconds=30

    # IP address type
    alb.ingress.kubernetes.io/ip-address-type: dualstack

    # Load balancer attributes
    alb.ingress.kubernetes.io/load-balancer-attributes: >-
      idle_timeout.timeout_seconds=60,
      routing.http2.enabled=true,
      routing.http.drop_invalid_header_fields.enabled=true,
      access_logs.s3.enabled=true,
      access_logs.s3.bucket=my-alb-logs,
      access_logs.s3.prefix=my-app

    # Tags
    alb.ingress.kubernetes.io/tags: Environment=production,Team=platform

    # WAF v2 integration
    alb.ingress.kubernetes.io/wafv2-acl-arn: arn:aws:wafv2:us-east-1:ACCOUNT:regional/webacl/my-acl/xxx

    # Shield Advanced
    alb.ingress.kubernetes.io/shield-advanced-protection: "true"

spec:
  ingressClassName: alb
  tls:
    - hosts:
        - api.example.com
        - www.example.com
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /v1
            pathType: Prefix
            backend:
              service:
                name: api-v1
                port:
                  number: 80
          - path: /v2
            pathType: Prefix
            backend:
              service:
                name: api-v2
                port:
                  number: 80
    - host: www.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-frontend
                port:
                  number: 80
```

### 2026年12月の更新: 耐量子 TLS ポリシーと鍵交換ヘッダー

ALB の次の 2 つの変更は、コントローラーに既にあるアノテーションで設定でき、新しいコントローラーリリースは不要です。

- **CNSA 2.0 相互運用セキュリティポリシー** ([2026年11月20日](https://aws.amazon.com/about-aws/whats-new/2026/11/alb-cnsa-2-0-tls-policies/)): [Application Load Balancer のセキュリティポリシー](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html)に記載のとおり、リスナーポリシーは `ELBSecurityPolicy-TLS13-1-3-CNSA2-INTEROP1-FIPS-PQ-2026-07` (TLS 1.3 のみ) と `ELBSecurityPolicy-TLS13-1-2-CNSA2-INTEROP2-FIPS-PQ-2026-07` (TLS 1.3 および 1.2) です。TLS 1.3 では ML-KEM-1024 を提供し、フォールバックとして RFC 9151 (CNSA 1.0) のアルゴリズムを維持します。TLS 1.2 クライアント、または ML-KEM-1024 に対応していないクライアントでは、`secp384r1` が使用されます。`X25519MLKEM768` のようなハイブリッドグループは使用**しません**。どちらのポリシーでも、ALB からターゲットへのバックエンド接続には `ELBSecurityPolicy-TLS13-1-2-CNSA2-INTEROP3-FIPS-PQ-2026-07` が使われます。AWS は、RFC 9151 ポリシーを使用していないリスナーについて、まず RFC 9151 相互運用ポリシーに移行し、切り替え前に接続ログの `tls_protocol`、`tls_cipher`、`tls_keyexchange` フィールドを確認することを推奨しています。ポリシーは `alb.ingress.kubernetes.io/ssl-policy` で設定します。商用リージョンおよび GovCloud (US) リージョンで追加料金なしで利用できます。
- **`x-amzn-tls-kx` リクエストヘッダー** ([2026年11月19日](https://aws.amazon.com/about-aws/whats-new/2026/11/alb-adds-tls-key-exchange-header/)): ロードバランサー属性 `routing.http.x_amzn_tls_kx.enabled` が `true` の場合、ALB は HTTPS リスナーへのリクエストに、クライアントとのネゴシエーションで決定した TLS 鍵交換グループ (例: TLS 1.3 での `x25519`、`secp256r1`、`X25519MLKEM768`) を追加します。これは `routing.http.x_amzn_tls_version_and_cipher_suite.enabled` とは独立しています。コントローラーの `alb.ingress.kubernetes.io/load-balancer-attributes` アノテーションは ELB ロードバランサー属性を適用するため、既存のカンマ区切りリストにこのキーを追加してください。コントローラーのドキュメントではこの特定のキーは例に記載されていないため、作成された ALB 上で `aws elbv2 describe-load-balancer-attributes` を使って属性を確認してください。

```yaml
# Annotation fragment for an internal HTTPS Ingress; not a complete object.
alb.ingress.kubernetes.io/scheme: internal
alb.ingress.kubernetes.io/listen-ports: '[{"HTTPS":443}]'
alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:REGION:ACCOUNT:certificate/CERT_ID
alb.ingress.kubernetes.io/ssl-policy: ELBSecurityPolicy-TLS13-1-2-CNSA2-INTEROP2-FIPS-PQ-2026-07
alb.ingress.kubernetes.io/load-balancer-attributes: routing.http.x_amzn_tls_kx.enabled=true
```

このような ALB をパブリックに公開する場合は、VPC origin を使用する CloudFront 経由に限定してください ([CDN とエッジ配信](./expert/08-cdn-edge-delivery.md#edge-origin-path))。この構成では、閲覧者との TLS セッションは CloudFront で終了するため、このヘッダーとリスナーポリシーが示すのは CloudFront から ALB への区間であり、エンドユーザーの接続ではありません。閲覧者との区間には、CloudFront の `CloudFront-Viewer-TLS-Details` ヘッダーを使用してください。

### パスベースルーティング

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: path-based-routing
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip

    # Condition-based routing
    alb.ingress.kubernetes.io/conditions.api-v2: >-
      [{"field":"http-header","httpHeaderConfig":{"httpHeaderName":"X-Api-Version","values":["v2"]}}]

spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          # Exact path matching
          - path: /health
            pathType: Exact
            backend:
              service:
                name: health-service
                port:
                  number: 80

          # API version routing
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: api-v2
                port:
                  number: 80
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: api-v1
                port:
                  number: 80

          # Static files
          - path: /static
            pathType: Prefix
            backend:
              service:
                name: static-service
                port:
                  number: 80

          # Default path
          - path: /
            pathType: Prefix
            backend:
              service:
                name: default-service
                port:
                  number: 80
```

### 認証の設定

これらの例では、既存の HTTPS 証明書と ID プロバイダーのアプリケーションが必要です。コールバック `https://app.example.com/oauth2/idpresponse`、認可コードフロー、許可するスコープ、必要なクライアントシークレットを設定してください。ALB は IPv4 経由でプロバイダーの token/user-info エンドポイントに到達できる必要があります。内部 ALB には適切なエグレス/NAT 経路が必要な場合があります。認証は HTTPS リスナーでのみ行われます。未認証リクエストに対する `allow` は、バックエンドを保護しません。バックエンドへの直接アクセスを制限し、アプリケーションの要件に従って ALB が署名したユーザークレームを検証してください。

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: auth-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTPS": 443}]'
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:us-east-1:123456789012:certificate/12345678-1234-1234-1234-123456789012

    # Cognito authentication
    alb.ingress.kubernetes.io/auth-type: cognito
    alb.ingress.kubernetes.io/auth-idp-cognito: >-
      {"userPoolARN":"arn:aws:cognito-idp:us-east-1:ACCOUNT:userpool/us-east-1_xxxxx",
       "userPoolClientID":"xxxxxxxxx",
       "userPoolDomain":"my-domain"}
    alb.ingress.kubernetes.io/auth-on-unauthenticated-request: authenticate
    alb.ingress.kubernetes.io/auth-scope: "openid profile email"
    alb.ingress.kubernetes.io/auth-session-cookie: "AWSELBAuthSessionCookie"
    alb.ingress.kubernetes.io/auth-session-timeout: "3600"

spec:
  ingressClassName: alb
  rules:
    - host: app.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: protected-app
                port:
                  number: 80
```

```yaml
# OIDC Authentication Example
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: oidc-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTPS": 443}]'
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:us-east-1:123456789012:certificate/12345678-1234-1234-1234-123456789012

    # OIDC authentication
    alb.ingress.kubernetes.io/auth-type: oidc
    alb.ingress.kubernetes.io/auth-idp-oidc: >-
      {"issuer":"https://accounts.google.com",
       "authorizationEndpoint":"https://accounts.google.com/o/oauth2/v2/auth",
       "tokenEndpoint":"https://oauth2.googleapis.com/token",
       "userInfoEndpoint":"https://openidconnect.googleapis.com/v1/userinfo",
       "secretName":"oidc-secret"}
    alb.ingress.kubernetes.io/auth-on-unauthenticated-request: authenticate

spec:
  ingressClassName: alb
  rules:
    - host: app.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: protected-app
                port:
                  number: 80
---
# OIDC Secret
apiVersion: v1
kind: Secret
metadata:
  name: oidc-secret
type: Opaque
stringData:
  clientID: your-client-id
  clientSecret: your-client-secret
```

OIDC Secret は Ingress と同じ namespace に置く必要があります。Chart のデフォルトは `clusterSecretsPermissions.allowAllSecrets: false` です。このコントローラーには、必要な Secret アクセスのみを許可してください。v3.6.0 は `metadata.name` のフィールドセレクターを使って Secret を監視するため、Role で `resourceNames` を制限できます。実際の Secret は承認済みのシークレット管理ワークフローを通じて作成し、実際のクライアントシークレットをコミットしないでください。

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: lbc-oidc-secret
  namespace: default
rules:
- apiGroups:
  - ''
  resources:
  - secrets
  resourceNames:
  - oidc-secret
  verbs:
  - get
  - list
  - watch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: lbc-oidc-secret
  namespace: default
subjects:
- kind: ServiceAccount
  name: aws-load-balancer-controller
  namespace: kube-system
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: lbc-oidc-secret
```

## Network Load Balancer (NLB)

### 基本的な NLB Service の設定

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nlb-service
  annotations:
    # Specify NLB type
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"

    # Scheme
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internet-facing"

    # Subnet specification
    service.beta.kubernetes.io/aws-load-balancer-subnets: subnet-xxx,subnet-yyy

    # Health check
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol: "HTTP"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-path: "/health"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-port: "8080"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-interval: "10"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-healthy-threshold: "2"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-unhealthy-threshold: "2"

spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: my-app
  ports:
    - name: tcp
      port: 80
      targetPort: 8080
      protocol: TCP
```

### 重み付けされた Target Group

以下の Service では、暗黙的に作成される独自の Target Group の重みを 90、既存の `service-canary:8080` バックエンドの重みを 10 に設定します。どちらの Service にも、意図した正常なエンドポイントがあり、ターゲット設定に互換性が必要です。このアノテーションはカナリアワークロードを作成しません。アノテーションのサフィックスはリスナーのプロトコルとポート、**`actions.TCP-80`** です。

重みは **0～999** の相対値で、新しい接続に適用されます。通常の重み変更では既存の接続は維持されますが、Target Group の重みを 0 に**設定すると、新しい接続を停止するだけでなく、短時間後に既存の接続も閉じます**。これをダウンタイムが確実にゼロになるドレインとして説明しないでください。TLS リスナーには互換性のある Target Group プロトコルが必要で、Target Group のスティッキネスには対応していません。

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nlb-weighted
  namespace: default
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: ip
    service.beta.kubernetes.io/aws-load-balancer-scheme: internal
    service.beta.kubernetes.io/actions.TCP-80: '{"type":"forward","forwardConfig":{"baseServiceWeight":90,"targetGroups":[{"serviceName":"service-canary","servicePort":8080,"weight":10}]}}'
spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: my-app
    version: stable
  ports:
  - name: tcp
    port: 80
    targetPort: 8080
    protocol: TCP
```

### TLS 終端処理を行う NLB

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nlb-tls-service
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internet-facing"

    # TLS configuration
    service.beta.kubernetes.io/aws-load-balancer-ssl-cert: "arn:aws:acm:us-east-1:ACCOUNT:certificate/CERT_ID"
    service.beta.kubernetes.io/aws-load-balancer-ssl-ports: "443"
    service.beta.kubernetes.io/aws-load-balancer-ssl-negotiation-policy: "ELBSecurityPolicy-TLS13-1-2-2021-06"

    # Backend is HTTP
    service.beta.kubernetes.io/aws-load-balancer-backend-protocol: "tcp"

spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: my-app
  ports:
    - name: https
      port: 443
      targetPort: 8080
      protocol: TCP
```

### 2026年12月の更新: NLB の相互 TLS

[2026年11月19日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/network-load-balancer-mtls/)によると、NLB の TLS リスナーは、信頼ストア (CA または AWS Private CA の CA バンドル。証明書失効リストも任意で指定可能) に照らしてクライアントの X.509 証明書を検証できます。この機能は NLB が利用可能なすべての商用リージョンおよび GovCloud (US) リージョンで使用できます。コントローラーでは **v3.7.0** から `service.beta.kubernetes.io/aws-load-balancer-mutual-authentication` でサポートされます。v3.7.0 には `EnhancedDefaultBehavior` が有効なときに ALB mTLS リスナーで既知の問題があるため、**v3.7.1 以降**を使用してください。この章の基準バージョンは v3.6.0 であり、このアノテーションには対応していません。

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nlb-mtls-service
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internal"
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-ssl-cert: "arn:aws:acm:REGION:ACCOUNT:certificate/CERT_ID"
    service.beta.kubernetes.io/aws-load-balancer-ssl-ports: "443"
    # The trust store must already exist; the controller references it by name or ARN.
    service.beta.kubernetes.io/aws-load-balancer-mutual-authentication: >-
      [{"port": 443, "mode": "verify", "trustStore": "my-trust-store",
        "clientCertificateIdentityFilters": [{"field": "san-uri", "matchType": "prefix", "action": "accept", "value": "spiffe://example.org/"}]}]
spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: my-app
  ports:
    - name: https
      port: 443
      targetPort: 8080
      protocol: TCP
```

[コントローラーのアノテーションガイド](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/service/annotations/#mutual-authentication)および[NLB 相互 TLS ガイド](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/mutual-authentication.html)より:

- **モード:** `verify` または `off`。NLB に `passthrough` モードはありません (ALB にはあります)。`ignoreClientCertificateExpiry`、`advertiseTrustStoreCaNames`、`clientCertificateIdentityFilters` (`subject-cn`、`subject-ou`、`san-dns`、`san-uri`。`exact` または `prefix`。アクションは `accept`) は `verify` の場合にのみ適用されます。
- **受け入れの順序:** 証明書チェーンは信頼ストア内の CA につながる必要があり、その後、証明書は少なくとも 1 つの ID フィルターに一致する必要があります。続いて、設定された失効チェックが適用されます。
- **制限:** クライアントチェーンの深さは 4、チェーンサイズは 16 KB、リーフ証明書の subject DN は 1,024 バイトです。鍵は RSA 2K～8K、または ECDSA P-256/P-384/P-521 を使用できます。デフォルトでは、NLB はリーフのクライアント証明書に対して両方の拡張を適用します。Extended Key Usage (EKU) 拡張がある場合は `clientAuth` を含む必要があり、Key Usage (KU) 拡張がある場合は `digitalSignature` または `keyAgreement` を示す必要があります。拡張が存在しない場合、そのチェックはスキップされます (RFC 5280)。verify モードでは **TLS セッション再開はサポートされない**ため、接続ごとにフルハンドシェイクが行われることを想定し、それに合わせてターゲット CPU とクライアントのレイテンシを見積もってください。
- **無効化:** 対象ポートに `"mode": "off"` を設定します。`EnhancedDefaultBehavior` 機能ゲートが有効な場合、アノテーションを削除すると mTLS は無効になります。有効でない場合、リスナーの設定は維持されます。フィルターをクリアするには `"clientCertificateIdentityFilters": []` を設定します。
- **証跡:** NLB アクセスログには、クライアント証明書の subject、有効期間、シリアル番号、検証ステータスが記録されます。

### 内部 NLB

```yaml
apiVersion: v1
kind: Service
metadata:
  name: internal-nlb
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"

    # Internal scheme
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internal"

    # Cross-zone load balancing
    service.beta.kubernetes.io/aws-load-balancer-attributes: "load_balancing.cross_zone.enabled=true"

    # Private subnets
    service.beta.kubernetes.io/aws-load-balancer-subnets: subnet-private-a,subnet-private-b

    # Security groups (optional)
    service.beta.kubernetes.io/aws-load-balancer-security-groups: sg-xxxxxxxxx
    service.beta.kubernetes.io/aws-load-balancer-manage-backend-security-group-rules: "true"

spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: internal-service
  ports:
    - port: 80
      targetPort: 8080
```

### UDP に対応する NLB

```yaml
apiVersion: v1
kind: Service
metadata:
  name: udp-nlb
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-enable-tcp-udp-listener: "true"
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internet-facing"

spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: dns-server
  ports:
    - name: dns-udp
      port: 53
      targetPort: 53
      protocol: UDP
    - name: dns-tcp
      port: 53
      targetPort: 53
      protocol: TCP
```

### Proxy Protocol v2

Proxy Protocol v2 は、接続メタデータとして元のクライアントアドレスをバイナリ形式で伝達しますが、IP パケットの送信元アドレスは保持**しません**。この違いを明確にするため、例ではパケットレベルのクライアント IP 保持を無効にしています。バックエンドは、該当するヘルスチェック接続を含め、アプリケーションデータより前に Proxy Protocol を解析する必要があります。通常の HTTP/TLS サーバーは、設定なしではこのプレフィックスを処理できません。

`preserve_client_ip.enabled` は、ターゲットタイプ/プロトコル/ネットワーク経路でサポートされる場合に NLB のパケット送信元アドレス保持を制御します。Instance/NodePort ターゲットでは、`externalTrafficPolicy: Local` によって kube-proxy の SNAT を後続で行う経路を避けられる場合がありますが、NLB の送信元アドレス保持を普遍的に代替するものではありません。IP ファミリーの変換や、サポートされない中継/ヘアピン経路については、別途検討が必要です。

```yaml
apiVersion: v1
kind: Service
metadata:
  name: proxy-protocol-nlb
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internet-facing"

    # Enable Proxy Protocol v2

    # Target Group attributes
    service.beta.kubernetes.io/aws-load-balancer-target-group-attributes: >-
      proxy_protocol_v2.enabled=true,
      preserve_client_ip.enabled=false

spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: proxy-aware-app
  ports:
    - port: 80
      targetPort: 8080
```

## IngressClass と IngressClassParams

この任意のクラスは、Chart が所有する `alb` クラスを上書きしないよう、`alb-platform` という名前にしています。対象の namespace に `alb-enabled=true` のラベルを付け、Ingress の `spec.ingressClassName: alb-platform` を設定してください。意図したポリシーでない限り、これをクラスターのデフォルトにしないでください。IngressClassParams の設定は、対応するアノテーションより優先されます。

### IngressClass の定義

```yaml
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: alb-platform
spec:
  controller: ingress.k8s.aws/alb
  parameters:
    apiGroup: elbv2.k8s.aws
    kind: IngressClassParams
    name: alb-params
```

### IngressClassParams の設定

```yaml
apiVersion: elbv2.k8s.aws/v1beta1
kind: IngressClassParams
metadata:
  name: alb-params
spec:
  # Default scheme
  scheme: internet-facing

  # IP address type
  ipAddressType: dualstack

  # Namespace selector (allow only specific namespaces)
  namespaceSelector:
    matchLabels:
      alb-enabled: "true"

  # Default tags
  tags:
    - key: Environment
      value: production
    - key: ManagedBy
      value: aws-load-balancer-controller

  # Load balancer attributes
  loadBalancerAttributes:
    - key: idle_timeout.timeout_seconds
      value: "60"
    - key: routing.http2.enabled
      value: "true"

  # Subnet selection
  # subnets:
  #   ids:
  #     - subnet-xxx
  #     - subnet-yyy
  #   tags:
  #     kubernetes.io/role/elb: ["1"]

  # Group settings
  group:
    name: my-default-group
```

## TargetGroupBinding

TargetGroupBinding CRD を使うと、既存の AWS Target Group を Kubernetes Service に直接接続できます。

### 基本的な TargetGroupBinding

```yaml
apiVersion: elbv2.k8s.aws/v1beta1
kind: TargetGroupBinding
metadata:
  name: my-tgb
  namespace: default
spec:
  # Existing Target Group ARN
  targetGroupARN: arn:aws:elasticloadbalancing:us-east-1:ACCOUNT:targetgroup/my-tg/xxxxxxxxxxxx

  # Service to connect
  serviceRef:
    name: my-service
    port: 80

  # Target Type (ip or instance)
  targetType: ip

  # Networking settings
  networking:
    ingress:
      - from:
          - securityGroup:
              groupID: sg-xxxxxxxxx
        ports:
          - port: 80
            protocol: TCP
```

TGB が管理するのはターゲットの登録であり、既存のロードバランサー/リスナーのライフサイクルではありません。Service の port、Target Group のプロトコル/IP ファミリー、バックエンドのターゲットポート、セキュリティグループルールに一貫性を持たせてください。`nodeSelector` がフィルターするのは **Instance** ターゲットだけであり、IP モードの Pod を選択するものではありません。コントローラーの IAM 権限により、アカウント内の他の Target Group を参照できる場合があるため、TGB の作成/更新は信頼できる Operator に限定してください。

複数のクラスターまたは TGB で 1 つの Target Group を共有する場合は、参加する各 TGB の作成時から `spec.multiClusterTargetGroup: true` を設定してください。デフォルトの `false` は全面的な所有を前提としているため、他のクラスターのターゲットを登録解除する可能性があります。このフラグを作成後に安易に切り替えないでください。文書化されている変更操作ではターゲットが残存する可能性があります。クラスターごとに別個の Target Group を使うのも、所有権を分ける方法です。

### 高度な TargetGroupBinding

```yaml
apiVersion: elbv2.k8s.aws/v1beta1
kind: TargetGroupBinding
metadata:
  name: advanced-tgb
  namespace: production
spec:
  targetGroupARN: arn:aws:elasticloadbalancing:us-east-1:ACCOUNT:targetgroup/prod-tg/xxxxxxxxxxxx

  serviceRef:
    name: production-service
    port: 8080

  targetType: ip

  # IP address type
  ipAddressType: ipv4

  # VPC ID (auto-detected, can be explicit)
  # vpcID: vpc-xxxxxxxxx

  # Networking settings
  networking:
    ingress:
      # Allow traffic from multiple security groups
      - from:
          - securityGroup:
              groupID: sg-alb-sg
          - securityGroup:
              groupID: sg-internal-sg
        ports:
          - port: 8080
            protocol: TCP
          - port: 8443
            protocol: TCP

  # Node selector applies to instance targets, not IP-mode pod selection
  # nodeSelector:
  #   matchLabels:
  #     node-type: compute
```

### 複数ポートの TargetGroupBinding

```yaml
# Separate TargetGroupBindings for multiple ports
---
apiVersion: elbv2.k8s.aws/v1beta1
kind: TargetGroupBinding
metadata:
  name: http-tgb
spec:
  targetGroupARN: arn:aws:elasticloadbalancing:...:targetgroup/http-tg/xxx
  serviceRef:
    name: multi-port-service
    port: 80
  targetType: ip
---
apiVersion: elbv2.k8s.aws/v1beta1
kind: TargetGroupBinding
metadata:
  name: https-tgb
spec:
  targetGroupARN: arn:aws:elasticloadbalancing:...:targetgroup/https-tg/yyy
  serviceRef:
    name: multi-port-service
    port: 443
  targetType: ip
```

## WAF および Shield の統合

ALB と同じリージョンにある既存のリージョナル Web ACL を使用し、意図するルールを設定してください。インストール時の値では WAF v2 は有効、Shield 統合は無効です。Shield Advanced の例を使用するには、必要なサブスクリプション/権限を事前に整え、コントローラーの Shield 統合を有効にしてください。アノテーションだけでは有料サブスクリプションは有効にならず、無効化されているコントローラー機能を上書きすることもありません。これらの ALB 統合によって、任意の NLB TCP/UDP トラフィックが WAF によって検査されるわけではありません。また、S3 アクセスログの例では、既存の保存先バケットと、文書化された ALB ログ配信バケットポリシーも必要です。

### AWS WAF v2 の統合

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: waf-protected-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip

    # Connect WAF v2 WebACL
    alb.ingress.kubernetes.io/wafv2-acl-arn: arn:aws:wafv2:us-east-1:ACCOUNT:regional/webacl/my-webacl/xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx

spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api-service
                port:
                  number: 80
```

### AWS Shield Advanced

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shield-protected-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip

    # Enable Shield Advanced protection
    alb.ingress.kubernetes.io/shield-advanced-protection: "true"

spec:
  ingressClassName: alb
  rules:
    - host: critical-app.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: critical-service
                port:
                  number: 80
```

## 主なバージョン更新

- **v2.16.0 (2025-11-20):** ALB Target Optimizer と NLB の重み付き Target Group に対応。Target Optimizer にはそのターゲット制御エージェントと設定が必要であり、LBC をインストールしただけでは有効になりません。
- **v2.17.0 (2025-12-19):** 単一の `aga.k8s.aws/v1beta1` `GlobalAccelerator` CRD を通じた Global Accelerator のサポート。リスナー、エンドポイントグループ、エンドポイントを内包します。Gateway API は GA リリース候補の段階です。Global Accelerator には追加の IAM 権限と機能設定が必要です。
- **v3.5.0 (2026-08-03):** Gateway API v1.6.0 適合性と、安定版 v1 TCPRoute/UDPRoute をサポート。LBC の Gateway 構成リソースは `gateway.k8s.aws/v1` を使用します。引き続き提供されている v1beta1 バージョンは非推奨です。
- **v3.6.0 (2026-10-05):** Gateway API の CRD 基準は v1.6.0 のままで、リリースではアップグレード前に最新の AWS 提供 LBC CRD を適用するよう推奨しています。クロスアカウント TargetGroupBinding における、Pod-AZ ベースの IP 登録のオプトイン機能と、Ingress の `frontend-nlb-status-only` アノテーションが追加されました。
- **v3.7.0 (2026-11-24):** クライアント証明書の ID フィルターを使う NLB 相互 TLS、送信元 IP リスナールールを使用する NLB のデュアルスタックルーティング、TargetGroupBinding の GENEVE Target Group に対応。IAM 権限 `ec2:ValidateSecurityGroupQuotasForInterface` が追加され、CRD が更新されました。既知の問題: `EnhancedDefaultBehavior` が有効な場合、ALB mTLS リスナーの作成または更新に失敗します。**v3.7.1 (2026-12-01)** で修正されています。
- **v3.8.0 (2026-12-14):** NLB QUIC 接続 ID 暗号化 (以下を参照) に対応。IAM 権限 `secretsmanager:CreateSecret` が `arn:aws:secretsmanager:*:*:secret:elasticloadbalancing-nlb*` に限定して追加され、CRD が更新されました。セキュリティに関わる Gateway API の修正: 以前は、`sourceRanges` を設定せずに `securityGroupPrefixes` を設定した `LoadBalancerConfiguration` により、各リスナーポートで `0.0.0.0/0` と `::/0` も許可するマネージドセキュリティグループが作成されていました。v3.8.0 以降は、どちらのフィールドも設定されていない場合に限りこのデフォルトが適用され、調整時にパブリックルールが取り消されます。以前のバージョンでは、同じ制限を行うために `securityGroupPrefixes` と併せて `sourceRanges: []` を設定してください。

この章のインストールコマンドと IAM ポリシーは引き続き v3.6.0 を指定しています。上記で v3.7 または v3.8 と記された機能を使用するには、そのリリースの IAM ポリシーと CRD を適用してコントローラーをアップグレードする必要があります。

**NLB QUIC 接続 ID 暗号化 (v3.8.0)。** [2026年12月11日の発表](https://aws.amazon.com/about-aws/whats-new/2026/12/nlb-supports-quic-cid-encryption/)および[NLB ガイド](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/quic-cid-encryption.html)によると、ターゲットは各 QUIC 接続 ID 内のサーバー ID (QUIC-LB、バイト 1～16 に対する AES-128-ECB) を暗号化します。ELB はターゲットグループごとにアカウント内に作成する Secrets Manager の Secret に鍵を保持するため、接続をターゲットにマッピングできるのは NLB だけです。要件は次のとおりです。IPv4 アドレスタイプの QUIC または TCP_QUIC Target Group であること。暗号化は **Target Group の作成時に選択**し、後から変更できないこと。鍵はデフォルトで 7 日ごとにローテーションされ、最大 6 個が有効になること。ターゲットを 2 つの暗号化 Target Group に登録しないこと。Secret とターゲットによる `GetSecretValue` 呼び出しには Secrets Manager の料金がかかります。コントローラーは `service.beta.kubernetes.io/aws-load-balancer-quic-cid-encryption: "true"` でこの機能を公開しています (`aws-load-balancer-quic-enabled-ports` にポートを指定する必要があります。有効化、無効化、またはアノテーションの**削除によって Target Group が置き換えられます**)。また、`service.beta.kubernetes.io/aws-load-balancer-quic-cid-encryption-key-delivery` を使用します (JSON、デフォルトは `{"mode":"LBCManaged"}`)。このモードではコントローラーが AWS プロバイダーを使う Secrets Store CSI driver の `SecretProviderClass` を作成します。`CustomerManaged` では、`TargetGroupBinding.status.quicCidEncryption.secretArn` を通じた鍵の配信をユーザーが管理します。Pod アノテーションと Pod の IAM ID については、コントローラーの[QUIC CID 暗号化ガイド](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/use_cases/quic_cid_encryption/)を参照してください。

現在の v3.6 は QUIC/TCP_QUIC の設定と ALB JWT 検証に対応しています。これらは別々の機能であり、プロトコル固有の制約があります。JWT 検証は HTTPS 専用で、JSON では **`jwksUri` ではなく `jwksEndpoint`** を使います。有効な証明書、到達可能で信頼できる JWKS エンドポイント、レビュー済みの issuer/claim を備えた HTTPS Ingress のアノテーションに、以下を追加してください。

```yaml
alb.ingress.kubernetes.io/jwt-validation: >-
  {"issuer":"https://accounts.example.com","jwksEndpoint":"https://accounts.example.com/.well-known/jwks.json"}
```

これはアノテーションの一部であり、Kubernetes オブジェクト全体ではありません。署名検証だけで認可が十分だと想定せず、アプリケーションに必要な audience/その他の claim を検証してください。Gateway の別の設定については、[Gateway API ガイド](./04-gateway-api.md)を参照してください。

## アノテーションのリファレンス

### ALB Ingress アノテーション

| アノテーション | 説明 | デフォルト |
|------------|-------------|---------|
| `alb.ingress.kubernetes.io/scheme` | internet-facing または internal | internal |
| `alb.ingress.kubernetes.io/target-type` | ip または instance | instance |
| `alb.ingress.kubernetes.io/subnets` | Subnet ID または名前 | 自動検出 |
| `alb.ingress.kubernetes.io/security-groups` | Security Group ID | 自動作成 |
| `alb.ingress.kubernetes.io/listen-ports` | リスナーポートの JSON | HTTP 80、または certificate-arn が指定されている場合は HTTPS 443 |
| `alb.ingress.kubernetes.io/certificate-arn` | ACM 証明書 ARN | - |
| `alb.ingress.kubernetes.io/ssl-redirect` | SSL リダイレクトポート | - |
| `alb.ingress.kubernetes.io/ssl-policy` | SSL ポリシー | ELBSecurityPolicy-2016-08 |
| `alb.ingress.kubernetes.io/healthcheck-path` | ヘルスチェックパス | / |
| `alb.ingress.kubernetes.io/healthcheck-port` | ヘルスチェックポート | traffic-port |
| `alb.ingress.kubernetes.io/healthcheck-protocol` | ヘルスチェックプロトコル | HTTP |
| `alb.ingress.kubernetes.io/healthcheck-interval-seconds` | ヘルスチェック間隔 | 15 |
| `alb.ingress.kubernetes.io/healthcheck-timeout-seconds` | ヘルスチェックタイムアウト | 5 |
| `alb.ingress.kubernetes.io/healthy-threshold-count` | 正常とみなすしきい値 | 2 |
| `alb.ingress.kubernetes.io/unhealthy-threshold-count` | 異常とみなすしきい値 | 2 |
| `alb.ingress.kubernetes.io/group.name` | Ingress グループ名 | - |
| `alb.ingress.kubernetes.io/group.order` | グループ内の優先順位 | 0 |
| `alb.ingress.kubernetes.io/ip-address-type` | ipv4 または dualstack | ipv4 |
| `alb.ingress.kubernetes.io/load-balancer-attributes` | LB 属性 | - |
| `alb.ingress.kubernetes.io/target-group-attributes` | TG 属性 | - |
| `alb.ingress.kubernetes.io/tags` | リソースタグ | - |
| `alb.ingress.kubernetes.io/wafv2-acl-arn` | WAF v2 WebACL ARN | - |
| `alb.ingress.kubernetes.io/shield-advanced-protection` | Shield 保護 | false |
| `alb.ingress.kubernetes.io/auth-type` | 認証タイプ (none、cognito、oidc) | none |

### NLB Service アノテーション

| アノテーション | 説明 | デフォルト |
|------------|-------------|---------|
| `service.beta.kubernetes.io/aws-load-balancer-type` | external (NLB) または nlb | - |
| `service.beta.kubernetes.io/aws-load-balancer-nlb-target-type` | ip または instance | instance |
| `service.beta.kubernetes.io/aws-load-balancer-scheme` | internet-facing または internal | internal |
| `service.beta.kubernetes.io/aws-load-balancer-subnets` | Subnet ID | 自動検出 |
| `service.beta.kubernetes.io/aws-load-balancer-ssl-cert` | ACM 証明書 ARN | - |
| `service.beta.kubernetes.io/aws-load-balancer-ssl-ports` | SSL 対応ポート | - |
| `service.beta.kubernetes.io/aws-load-balancer-ssl-negotiation-policy` | SSL ポリシー | - |
| `service.beta.kubernetes.io/aws-load-balancer-backend-protocol` | バックエンドプロトコル | - |
| `service.beta.kubernetes.io/aws-load-balancer-proxy-protocol` | Proxy Protocol | - |
| `service.beta.kubernetes.io/aws-load-balancer-cross-zone-load-balancing-enabled` | 非推奨。aws-load-balancer-attributes を使用 | false |
| `service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol` | ヘルスチェックプロトコル | TCP |
| `service.beta.kubernetes.io/aws-load-balancer-healthcheck-path` | ヘルスチェックパス | - |
| `service.beta.kubernetes.io/aws-load-balancer-healthcheck-port` | ヘルスチェックポート | - |
| `service.beta.kubernetes.io/aws-load-balancer-attributes` | LB 属性 | - |
| `service.beta.kubernetes.io/aws-load-balancer-target-group-attributes` | TG 属性 | - |
| `service.beta.kubernetes.io/aws-load-balancer-security-groups` | Security Group | 自動作成 |
| `service.beta.kubernetes.io/aws-load-balancer-mutual-authentication` | TLS ポートごとの NLB mTLS (JSON リスト、v3.7.0 以降) | - |
| `service.beta.kubernetes.io/aws-load-balancer-quic-cid-encryption` | QUIC Target Group の QUIC 接続 ID 暗号化 (v3.8.0 以降) | - |
| `service.beta.kubernetes.io/aws-load-balancer-quic-cid-encryption-key-delivery` | CID 鍵を Pod に配信する主体 (JSON、v3.8.0 以降) | `{"mode":"LBCManaged"}` |

## EKS のベストプラクティス

### 1. サブネットのタグ付け

ロールタグは、対象のパブリック/プライベートサブネットを選択する明確な方法です。セルフマネージド LBC v2.12.1 以降では、ロールタグに一致するサブネットがない場合、デフォルトの `SubnetDiscoveryByReachability` の動作によって、代わりにルートテーブルからサブネットを分類できます。明示的なサブネット ID または IngressClassParams のタグフィルターを使用する方法もあります。EKS Auto Mode では引き続き、文書化されたサブネットタグが必要です。クラスタータグによるフィルタリング、使用可能な IP、選択した AZ ごとに適格なサブネットが 1 つ以上あることを確認してください。通常の ALB には少なくとも 2 つの AZ が必要です。サブネットにタグを付けても、ルートテーブルは変わらず、パブリックサブネットになるわけでもありません。

```bash
# Public subnets (for internet-facing ALB/NLB)
aws ec2 create-tags \
  --resources subnet-xxx \
  --tags Key=kubernetes.io/role/elb,Value=1

# Private subnets (for internal ALB/NLB)
aws ec2 create-tags \
  --resources subnet-yyy \
  --tags Key=kubernetes.io/role/internal-elb,Value=1

# Cluster-specific tag (optional)
aws ec2 create-tags \
  --resources subnet-xxx subnet-yyy \
  --tags Key=kubernetes.io/cluster/my-cluster,Value=shared
```

### 2. セキュリティグループの管理

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: secure-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip

    # Explicit security group specification
    alb.ingress.kubernetes.io/security-groups: sg-alb-external

    # Configure approved inbound sources on this explicit security group.
    # inbound-cidrs is ignored when security-groups is specified.

    # Additional security groups (for backend communication)
    alb.ingress.kubernetes.io/manage-backend-security-group-rules: "true"

spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api-service
                port:
                  number: 80
```

### 3. コストの最適化

IngressGroup は ALB とそのルール領域を共有します。信頼境界内でのみ使用してください。グループに参加する Ingress を作成できるユーザーは、ルーティングと優先順位に影響を与えることができます。RBAC/admission を適用し、マージ対象/排他的なアノテーション設定を確認してください。グループへの参加は namespace 分離機能ではなく、無条件にコストを保証するものでもありません。

```yaml
# Share ALB using Ingress groups
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: app1-ingress
  annotations:
    alb.ingress.kubernetes.io/group.name: shared-alb
    alb.ingress.kubernetes.io/group.order: "1"
spec:
  ingressClassName: alb
  rules:
    - host: app1.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: app1
                port:
                  number: 80
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: app2-ingress
  annotations:
    alb.ingress.kubernetes.io/group.name: shared-alb
    alb.ingress.kubernetes.io/group.order: "2"
spec:
  ingressClassName: alb
  rules:
    - host: app2.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: app2
                port:
                  number: 80
```

### 4. 高可用性の設定

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: ha-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip

    # Specify subnets in 3+ AZs
    alb.ingress.kubernetes.io/subnets: subnet-az-a,subnet-az-b,subnet-az-c

    # ALB cross-zone is enabled at the load-balancer level.
    # Review target-group overrides separately.

    # Health check optimization
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: "10"
    alb.ingress.kubernetes.io/healthy-threshold-count: "2"
    alb.ingress.kubernetes.io/unhealthy-threshold-count: "2"

    # Draining timeout
    alb.ingress.kubernetes.io/target-group-attributes: deregistration_delay.timeout_seconds=30

spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api-service
                port:
                  number: 80
```

## トラブルシューティング

以下の名前付き変数には、実際の namespace とリソース一覧から値を設定してください。インフラを変更する前に、コントローラーのイベント/エラー理由を確認してください。任意の exec によるヘルスチェックは、アプリケーションのイメージに curl が含まれていることを前提とします。含まれていない場合は、承認済みの診断用コンテナを使用してください。証跡を収集する際は、ログと認証情報を保護してください。502 の原因には、接続リセット、不正な応答、TLS の問題などがあります。すべての異常なターゲットで同じ HTTP ステータスになると決めつけず、ALB アクセスログのエラー詳細を調べてください。

### よくある問題

#### 1. ALB が作成されない

```bash
# Check controller logs
kubectl logs -n kube-system -l app.kubernetes.io/name=aws-load-balancer-controller

# Check Ingress events
kubectl describe ingress "$INGRESS_NAME" -n "$NAMESPACE"

# Common causes:
# - Insufficient IAM permissions
# - Missing subnet tags
# - IngressClass not specified
```

#### 2. ターゲットが異常と判定される

```bash
# Check Target Group status
aws elbv2 describe-target-health \
  --target-group-arn "$TARGET_GROUP_ARN"

# Check Pod logs
kubectl logs "$POD_NAME" -n "$NAMESPACE" --tail=100

# Test health check endpoint
kubectl exec "$POD_NAME" -n "$NAMESPACE" -- curl --fail --max-time 5 http://localhost:8080/health

# Check security groups
aws ec2 describe-security-groups --group-ids "$SECURITY_GROUP_ID"
```

#### 3. 502 Bad Gateway

```bash
# Root cause analysis:
# 1. Pod not ready
kubectl get pods -l app=my-app

# 2. Target Group draining
aws elbv2 describe-target-health --target-group-arn "$TARGET_GROUP_ARN"

# 3. Health check failure
# - Verify health check path
# - Adjust health check timeout

# 4. Security group rules
# - Verify ALB -> Pod communication allowed
```

#### 4. SSL 証明書の問題

```bash
# Check ACM certificate status
aws acm describe-certificate --certificate-arn "$ACM_CERTIFICATE_ARN"

# Verify certificate is ISSUED status
# Check domain validation completed

# Verify region (must be same region as ALB)
```

### デバッグ用コマンド

```bash
# Controller detailed logs
kubectl logs -n kube-system deployment/aws-load-balancer-controller -f

# Ingress status check
kubectl get ingress -o wide
kubectl describe ingress "$INGRESS_NAME" -n "$NAMESPACE"

# Service status check
kubectl get svc -o wide
kubectl describe svc "$SERVICE_NAME" -n "$NAMESPACE"

# TargetGroupBinding status check
kubectl get targetgroupbindings -A
kubectl describe targetgroupbinding "$TGB_NAME" -n "$NAMESPACE"

# AWS resource check
aws elbv2 describe-load-balancers --query 'LoadBalancers[?contains(LoadBalancerName, `k8s`)]'
aws elbv2 describe-target-groups --query 'TargetGroups[?contains(TargetGroupName, `k8s`)]'
```

---

## 参考資料

- [AWS Load Balancer Controller ドキュメント](https://kubernetes-sigs.github.io/aws-load-balancer-controller/)
- [GitHub リポジトリ](https://github.com/kubernetes-sigs/aws-load-balancer-controller)
- [EKS ユーザーガイド](https://docs.aws.amazon.com/eks/latest/userguide/aws-load-balancer-controller.html)
- [ALB ドキュメント](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/)
- [NLB ドキュメント](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/)

- [LBC v3.6.0 リリース](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.6.0)
- [LBC v3.6.0 Ingress アノテーション](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.6.0/docs/guide/ingress/annotations.md)
- [LBC v3.6.0 Service アノテーション](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.6.0/docs/guide/service/annotations.md)
- [TargetGroupBinding の所有権](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.6.0/docs/guide/targetgroupbinding/targetgroupbinding.md)
- [サブネット検出](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.6.0/docs/deploy/subnet_discovery.md)
- [NLB リスナーの重みと接続](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-listeners.html)
- [ALB 認証の前提条件](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/listener-authenticate-users.html)
- [EKS Auto Mode の NLB](https://docs.aws.amazon.com/eks/latest/userguide/auto-configure-nlb.html)
