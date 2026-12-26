# AWS 統合

このドキュメントでは、Amazon EKS 環境で Istio を AWS サービスと統合する方法を説明します。

## 目次

Linux EC2 ベースの EKS ノードおよび AWS Load Balancer Controller を対象に、2026年9月11日にレビューしました。LBC のコマンドは2026年12月19日に v3.8.0 に更新されましたが、再実行していません。以下の NLB パススルー、ALB 終端、NLB 終端はそれぞれ別の設計です。重複する Service/Gateway リソースを併用しないでください。ゲートウェイの Pod ラベルとターゲットポートは、[インストール](01-installation.md)の設定に合わせてください。Service の変更は、管理元の Helm/istioctl 設定に反映してください。EKS Auto Mode は独自のロードバランサー統合とサポート対象のアノテーションを使用します。Fargate では Istio CNI/ztunnel を実行できません。

1. [AWS Load Balancer 統合](04-aws-integration.md#aws-load-balancer-integration)
2. [Istio とその他のソリューションの比較](04-aws-integration.md#istio-vs-other-solutions-comparison)
3. [EKS 固有の最適化](04-aws-integration.md#eks-specific-optimization)
4. [ベストプラクティス](04-aws-integration.md#best-practices)

## AWS Load Balancer 統合

Istio Ingress Gateway を AWS Load Balancer と統合して、外部トラフィックを処理できます。

### Network Load Balancer (NLB) 統合

NLB はレイヤー 4（TCP/UDP）のロードバランサーで、高いパフォーマンスと低レイテンシが求められる場合に適しています。

#### NLB アーキテクチャ

![クライアントからの HTTPS リクエストが AWS Network Load Balancer に到達し、NLB は TCP 443 を EKS クラスター内の 2 つの Istio Ingress Gateway Envoy Pod に転送します。各ゲートウェイは HTTP/HTTPS トラフィックを Service A と Service B の Pod にルーティングします。](../../.gitbook/assets/en-service-mesh-istio-04-aws-integration-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-04-aws-integration-0.html)

#### NLB の設定

**1. AWS Load Balancer Controller をインストールする**

```bash
# Create IAM policy
curl -fsSL -o iam_policy.json https://raw.githubusercontent.com/kubernetes-sigs/aws-load-balancer-controller/v3.8.0/docs/install/iam_policy.json

aws iam create-policy \
    --policy-name AWSLoadBalancerControllerIAMPolicy \
    --policy-document file://iam_policy.json

# Associate the cluster OIDC provider once before creating IRSA
eksctl utils associate-iam-oidc-provider --cluster my-cluster --approve

# IRSA setup
eksctl create iamserviceaccount \
  --cluster=my-cluster \
  --namespace=kube-system \
  --name=aws-load-balancer-controller \
  --attach-policy-arn="arn:aws:iam::<AWS_ACCOUNT_ID>:policy/AWSLoadBalancerControllerIAMPolicy" \
  --override-existing-serviceaccounts \
  --approve

# Install controller with Helm
helm repo add eks https://aws.github.io/eks-charts
helm repo update

helm install aws-load-balancer-controller eks/aws-load-balancer-controller \
  -n kube-system \
  --version 3.8.0 \
  --set clusterName=my-cluster \
  --set region=us-west-2 \
  --set vpcId="<VPC_ID>" \
  --set serviceAccount.create=false \
  --set serviceAccount.name=aws-load-balancer-controller
```

**2. NLB を使用する Istio Ingress Gateway の設定**

```yaml
# istio-ingress-nlb.yaml
apiVersion: v1
kind: Service
metadata:
  name: istio-ingressgateway
  namespace: istio-system
  annotations:
    # NLB configuration
    service.beta.kubernetes.io/aws-load-balancer-type: "external"
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internet-facing"

    # TCP passthrough: TLS terminates at Istio; no ACM TLS listener here

    # Health check configuration
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol: "http"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-port: "15021"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-path: "/healthz/ready"

    # Additional configuration
    service.beta.kubernetes.io/aws-load-balancer-attributes: "load_balancing.cross_zone.enabled=true"
spec:
  type: LoadBalancer
  selector:
    app: istio-ingressgateway
    istio: ingressgateway
  ports:
  - name: http2
    port: 80
    protocol: TCP
    targetPort: 8080
  - name: https
    port: 443
    protocol: TCP
    targetPort: 8443
```

**3. Gateway リソースの設定**

```yaml
apiVersion: networking.istio.io/v1
kind: Gateway
metadata:
  name: my-gateway
  namespace: istio-system
spec:
  selector:
    istio: ingressgateway
  servers:
  - port:
      number: 443
      name: https
      protocol: HTTPS
    tls:
      mode: SIMPLE
      credentialName: my-tls-secret
    hosts:
    - "myapp.example.com"
  - port:
      number: 80
      name: http
      protocol: HTTP
    hosts:
    - "myapp.example.com"
    tls:
      httpsRedirect: true
```

#### NLB の利点

* **高パフォーマンス**: 毎秒数百万件のリクエストを処理
* **低レイテンシ**: レイヤー 4 で動作するため、高速に応答
* **静的 IP**: Elastic IP の割り当てが可能
* **プロトコル対応**: TCP、UDP、TLS
* **容量計画**: 接続数やバイト数の使用量を測定し、リージョンごとの料金と比較

#### NLB のユースケース

* WebSocket、gRPC、その他の長時間接続
* 毎秒数百万件のリクエストの処理
* 静的 IP が必要な場合
* TLS 終端を Istio で行う場合

### Application Load Balancer (ALB) 統合

ALB はレイヤー 7（HTTP/HTTPS）のロードバランサーで、高度なルーティング機能が必要な場合に適しています。

#### ALB アーキテクチャ

この例では、クライアントからの HTTPS トラフィックが ALB に到達し、ALB は ACM を使用して TLS を終端した後、HTTP/1.1 を Istio ゲートウェイに転送します。Envoy はその後、アプリケーションにルーティングします。

#### ALB の設定

**1. Ingress リソースを使用して ALB を作成する**

```yaml
# istio-ingress-alb.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: istio-ingress
  namespace: istio-system
  annotations:
    # ALB configuration
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTP": 80}, {"HTTPS": 443}]'
    alb.ingress.kubernetes.io/ssl-redirect: '443'

    # ACM certificate
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:region:account:certificate/cert-id

    # Health check
    alb.ingress.kubernetes.io/healthcheck-protocol: HTTP
    alb.ingress.kubernetes.io/healthcheck-port: '15021'
    alb.ingress.kubernetes.io/healthcheck-path: /healthz/ready
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: '15'
    alb.ingress.kubernetes.io/healthcheck-timeout-seconds: '5'
    alb.ingress.kubernetes.io/success-codes: '200'
    alb.ingress.kubernetes.io/healthy-threshold-count: '2'
    alb.ingress.kubernetes.io/unhealthy-threshold-count: '2'

    # Additional configuration
    alb.ingress.kubernetes.io/load-balancer-attributes: idle_timeout.timeout_seconds=60
    alb.ingress.kubernetes.io/target-group-attributes: deregistration_delay.timeout_seconds=30
spec:
  ingressClassName: alb
  rules:
  - host: "myapp.example.com"
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: istio-ingressgateway
            port:
              number: 80
```

この ALB 設計では、ゲートウェイの Service を ClusterIP として設定し、NLB も同時に作成されないようにします。ALB は TLS を終端し、デフォルトでは HTTP/1.1 を転送します。この HTTP ゲートウェイには HTTPS リダイレクトを設定しないでください。アプリケーションのルートには、`my-alb-gateway` にバインドした VirtualService を追加します。

```yaml
apiVersion: networking.istio.io/v1
kind: Gateway
metadata:
  name: my-alb-gateway
  namespace: istio-system
spec:
  selector:
    istio: ingressgateway
  servers:
  - port:
      number: 80
      name: http
      protocol: HTTP
    hosts:
    - "myapp.example.com"
```

**2. パスベースのルーティング**

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: istio-ingress-path-based
  namespace: istio-system
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
spec:
  ingressClassName: alb
  rules:
  - host: "api.example.com"
    http:
      paths:
      - path: /v1
        pathType: Prefix
        backend:
          service:
            name: istio-ingressgateway
            port:
              number: 80
  - host: "admin.example.com"
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: istio-ingressgateway
            port:
              number: 80
```

#### ALB の利点

* **高度なルーティング**: パス、ヘッダー、クエリ文字列に基づくルーティング
* **WAF 統合**: AWS WAF によるセキュリティ強化
* **認証統合**: Cognito、OIDC との統合
* **ACM 統合**: 証明書管理の自動化
* **コンテナ向けの最適化**: ECS、EKS 向けに最適化

#### ALB のユースケース

* HTTP/HTTPS のみのトラフィック
* パスベースのルーティングが必要な場合
* WAF によるセキュリティが必要な場合
* 1 つのロードバランサーで複数のドメインを処理する場合

### NLB と ALB の比較

| 項目 | NLB | ALB |
| ------------------- | -------------------------------------- | ---------------------------------------- |
| **OSI レイヤー** | レイヤー 4 (TCP/UDP) | レイヤー 7 (HTTP/HTTPS) |
| **容量** | トラフィックと容量の設定による | トラフィックと容量の設定による |
| **レイテンシ** | 非常に低い | 低い |
| **静的 IP** | 対応 (Elastic IP) | 非対応 |
| **TLS 終端** | TCP パススルー、または NLB で TLS リスナーを使用 | ALB で処理可能 |
| **ルーティング** | IP/ポートベース | パス、ホスト、ヘッダーベース |
| **WAF 統合** | 利用不可 | 利用可能 |
| **コスト** | NLCU の使用量とリージョンごとの料金 | LCU の使用量とリージョンごとの料金 |
| **WebSocket** | ネイティブ対応 | 対応 |
| **gRPC** | ネイティブ対応 | HTTP/2 が必要 |
| **推奨用途** | 高パフォーマンス、WebSocket、gRPC | HTTP ルーティング、WAF、認証 |

## Istio とその他のソリューションの比較

### Istio と VPC Lattice

VPC Lattice は AWS のマネージド型アプリケーションネットワークサービスです。

#### アーキテクチャの比較

![Istio のコントロールプレーンが設定を Envoy サイドカーに配信し、サイドカー同士が mTLS で直接メッシュ接続する構成と、AWS VPC Lattice のマネージドサービスネットワークがサイドカーのないアプリケーション Pod 間でプレーンな HTTP をルーティングする構成を並べて比較した図。](../../.gitbook/assets/en-service-mesh-istio-04-aws-integration-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-04-aws-integration-2.html)

#### 機能の比較

| 項目 | Istio | VPC Lattice |
| ---------------------- | ------------------------------------ | --------------------------- |
| **管理** | セルフマネージド | AWS マネージド (フルマネージド) |
| **サイドカー** | サイドカーモードではサイドカーあり、ambient ではなし | 不要 |
| **リソースのオーバーヘッド** | サイドカー/ambient のトポロジーによる | 低い (サイドカーなし) |
| **複雑さ** | 高い | 低い |
| **学習曲線** | 急 | 緩やか |
| **トラフィック管理** | 非常に高度 (きめ細かい制御) | 基本的 (必要な機能を備える) |
| **mTLS** | 管理対象のワークロード ID/証明書 | TLS パススルーを介してアプリケーションが管理 |
| **可観測性** | 豊富なメトリクス、トレース | 基本的なメトリクス |
| **フォールトインジェクション** | 対応 | 非対応 |
| **サーキットブレーカー** | きめ細かい制御 | 同等の Istio ポリシー API はなく、サービスクォータとは異なる |
| **レート制限** | ローカル + グローバル | 同等の Istio ポリシー API はなく、サービスクォータとは異なる |
| **マルチクラスター** | 強力にサポート | VPC 間接続 |
| **クロスアカウント** | 複雑 | 簡単 (ネイティブ対応) |
| **コスト** | コンピューティングコスト (EC2) | サービスの使用料金 |
| **ベンダーロックイン** | なし (オープンソース) | AWS へのロックイン |
| **Kubernetes 専用** | いいえ (VM に対応) | いいえ (EC2、Lambda など) |

VPC Lattice の TLS パススルーではアプリケーションの TLS/mTLS は維持されますが、IAM ID ベースの認証を強制できず、そのリスナーでは Lambda ターゲットも使用できません。HTTPS リスナーと TLS パススルーでは、セキュリティ機能が異なります。

#### Istio を選ぶ場合

**Istio が適しているのは、次の場合です。**

1. **きめ細かなトラフィック制御が必要**
   * カナリアデプロイ、A/B テスト、トラフィックミラーリング
   * 複雑なルーティングルール (ヘッダー、Cookie ベースなど)
   * カオスエンジニアリングのためのフォールトインジェクション
2. **強固なセキュリティ要件がある**
   * サービス間の mTLS 暗号化を自動化
   * きめ細かな認可ポリシー
   * JWT 検証、RBAC
3. **高度な可観測性が必要**
   * 詳細なメトリクス (レイテンシ P50/P95/P99)
   * 分散トレーシング (Jaeger、Zipkin)
   * サービストポロジーの可視化 (Kiali)
4. **マルチクラスターのメッシュを構成する**
   * 複数の EKS クラスター間の通信
   * クラスター間のフェイルオーバー
   * グローバルロードバランシング
5. **ベンダーに依存しない構成にする**
   * 他のクラウドやオンプレミスへの移行の可能性がある
   * Kubernetes 標準を使用する

**例: Istio の高度なトラフィック管理**

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: reviews
spec:
  hosts:
  - reviews
  http:
  # Header-based routing
  - match:
    - headers:
        user-agent:
          regex: ".*Mobile.*"
    route:
    - destination:
        host: reviews
        subset: mobile-v2
  # Canary deployment (10%)
  - match:
    - headers:
        x-canary:
          exact: "true"
    route:
    - destination:
        host: reviews
        subset: v3
      weight: 10
    - destination:
        host: reviews
        subset: v2
      weight: 90
  # Traffic Mirroring
  - route:
    - destination:
        host: reviews
        subset: v2
    mirror:
      host: reviews
      subset: v3
    mirrorPercentage:
      value: 100
```

#### VPC Lattice を選ぶ場合

**VPC Lattice が適しているのは、次の場合です。**

1. **シンプルなサービス接続**
   * 基本的なロードバランシングとルーティングだけが必要
   * 迅速な導入が重要
2. **運用負荷を低く抑える**
   * AWS マネージドサービスを優先する
   * サイドカー管理の負担を避けたい
3. **VPC/アカウント間通信**
   * 複数の AWS アカウントにまたがるサービスを接続する
   * VPC ピアリングなしで通信する
4. **混在環境**
   * EKS + EC2 + Lambda の混在環境
   * Kubernetes 以外のさまざまなコンピューティングタイプを使用する
5. **コストの最適化**
   * サイドカーのリソースコストを削減する
   * 小規模なサービスを運用する

#### Istio と VPC Lattice の併用

2 つのソリューションは相互排他的ではなく、併用できます。

![AWS アカウント 1 の 1 つの EKS クラスター内で Istio がサイドカーと mTLS を設定し、VPC Lattice のサービスネットワークがクラスターのトラフィックをアカウント間でルーティングして、AWS アカウント 2 にあるサイドカーのないサービスと Lambda 関数に接続する構成を示す図。](../../.gitbook/assets/en-service-mesh-istio-04-aws-integration-3.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-04-aws-integration-3.html)

**ユースケース:**

* **クラスター内**: きめ細かなトラフィック管理とセキュリティには Istio を使用
* **クラスター間/アカウント間**: シンプルな接続には VPC Lattice を使用
* **混在環境**: Istio クラスターと Lambda/EC2 の接続には VPC Lattice を使用

### Istio と Cilium (eBPF ベース)

Cilium は eBPF を使用する Kubernetes のネットワーキングおよびセキュリティソリューションです。

#### アーキテクチャの比較

| 項目 | Istio | Cilium |
| -------------------- | --------------------------------- | ------------------------------ |
| **テクノロジースタック** | Envoy Proxy (サイドカー) | eBPF (カーネルレベル) |
| **主な目的** | Service Mesh | CNI + Service Mesh |
| **ネットワーキング** | Kubernetes CNI 上で動作 | CNI 自体を提供 |
| **パフォーマンス** | 良好 | 優秀 (カーネルレベル) |
| **リソース使用量** | 多い (サイドカー) | 少ない (カーネルレベル) |
| **L7 機能** | 非常に強力 | 基本的 |
| **可観測性** | 豊富 | Hubble (基本的) |
| **学習曲線** | 急 | 急 |
| **成熟度** | 高い | 中程度 (Service Mesh 機能) |

#### 機能の比較

| 機能 | Istio | Cilium |
| ---------------------- | ------------------------------- | ----------------------------------- |
| **ネットワークポリシー** | Kubernetes + Istio | Kubernetes + Cilium (より強力) |
| **L7 ロードバランシング** | 非常にきめ細かい | 基本的 |
| **mTLS** | ワークロードの mTLS を自動化 | 相互認証と WireGuard/IPsec 暗号化は別の機能 |
| **トラフィック管理** | 非常に高度 | 基本的 |
| **可観測性** | Prometheus、Jaeger、Kiali | Hubble |
| **パフォーマンス** | 良好 | 優秀 |
| **マルチクラスター** | 強力 | Cluster Mesh |

#### どちらを選ぶか

**Istio を選ぶ場合:**

* L7 トラフィック管理が主要な要件である
* 強力なサービスメッシュ機能が必要である
* 豊富な可観測性およびデバッグツールが必要である

**Cilium を選ぶ場合:**

* CNI の置き換えを検討している
* ネットワークセキュリティが主な懸念事項である
* パフォーマンスの最適化が重要である
* eBPF テクノロジーを活用したい

**併用する場合:**

* CNI に Cilium、Service Mesh に Istio を使用できる
* ただし、機能の重複と複雑さの増加を考慮する

## EKS 固有の最適化

VPC CNI Pod ENI trunking と SecurityGroupPolicy を使用する ambient ワークロードでは、[EKS ambient の前提条件](https://istio.io/latest/docs/ambient/install/platform-prerequisites/#amazon-elastic-kubernetes-service-eks)を確認してください。Pod のセキュリティグループを厳格に強制すると、リンクローカルのヘルスプローブが機能しなくなる場合があります。ドキュメントに記載されている選択肢には、標準の強制モードまたは exec プローブがあります。CNI モードを変更する前に、ポリシーへの影響を評価してください。

### IAM Roles for Service Accounts (IRSA) 統合

EC2 ベースのノードで AWS API 認証情報を使用する場合、EKS Pod Identity もサポート対象の選択肢です。Pod Identity Agent と互換性のある AWS SDK が必要で、IRSA のロールアノテーションは使用しません。どちらの仕組みも Istio SPIFFE ワークロード ID の代わりにはなりません。

Istio ワークロードが AWS サービスに安全にアクセスできるように、IRSA を設定します。

#### IRSA の設定

```bash
# 1. Create OIDC provider
eksctl utils associate-iam-oidc-provider \
    --cluster my-cluster \
    --approve

# 2. Create IAM policy
cat <<EOF > app-policy.json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "s3:GetObject",
                "s3:ListBucket"
            ],
            "Resource": [
                "arn:aws:s3:::my-bucket",
                "arn:aws:s3:::my-bucket/*"
            ]
        }
    ]
}
EOF

aws iam create-policy \
    --policy-name MyAppS3Policy \
    --policy-document file://app-policy.json

# 3. Link IAM Role to Service Account
eksctl create iamserviceaccount \
    --cluster my-cluster \
    --namespace default \
    --name my-app-sa \
    --role-name my-app-role \
    --attach-policy-arn "arn:aws:iam::<ACCOUNT_ID>:policy/MyAppS3Policy" \
    --approve
```

#### Istio と IRSA の使用

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: my-app-sa
  namespace: default
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::<ACCOUNT_ID>:role/my-app-role
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-app
  namespace: default
spec:
  selector:
    matchLabels:
      app: my-app
  template:
    metadata:
      labels:
        app: my-app
    spec:
      serviceAccountName: my-app-sa  # Using IRSA
      containers:
      - name: app
        image: my-app:latest
        env:
        - name: AWS_REGION
          value: us-west-2
```

### AWS Certificate Manager (ACM) 統合

Istio Gateway で ACM 証明書を使用する方法です。

#### NLB での TLS 終端

```yaml
apiVersion: v1
kind: Service
metadata:
  name: istio-ingressgateway
  namespace: istio-system
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-type: "external"
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-ssl-cert: "arn:aws:acm:region:account:certificate/cert-id"
    service.beta.kubernetes.io/aws-load-balancer-ssl-ports: "443"
    service.beta.kubernetes.io/aws-load-balancer-backend-protocol: "tcp"
spec:
  type: LoadBalancer
  selector:
    istio: ingressgateway
  ports:
  - name: https
    port: 443
    targetPort: 8080
```

これは独立した構成です。ACM の TLS は NLB で終端され、ターゲットは暗号化されていない HTTP を受信します。TLS Gateway を、Service のポート 443 でこの HTTP リスナーに置き換えてください。このバックエンドに SIMPLE TLS や HTTPS リダイレクトを使用しないでください。

```yaml
apiVersion: networking.istio.io/v1
kind: Gateway
metadata:
  name: nlb-terminated-gateway
  namespace: istio-system
spec:
  selector:
    istio: ingressgateway
  servers:
  - port:
      number: 443
      name: http-after-nlb
      protocol: HTTP
    hosts:
    - "myapp.example.com"
```

#### Istio での TLS 終端 (ACM Private CA)

```bash
# Generate a private key and CSR locally; clients must trust this private CA
openssl req -new -newkey rsa:2048 -nodes \
  -keyout private-key.pem -out csr.pem \
  -subj '/CN=myapp.example.com' -addext 'subjectAltName=DNS:myapp.example.com'

CA_ARN='arn:aws:acm-pca:region:account:certificate-authority/ca-id'
CERT_ARN=$(aws acm-pca issue-certificate \
  --certificate-authority-arn "$CA_ARN" \
  --csr fileb://csr.pem \
  --signing-algorithm SHA256WITHRSA \
  --validity Value=365,Type=DAYS \
  --query CertificateArn --output text)
aws acm-pca wait certificate-issued \
  --certificate-authority-arn "$CA_ARN" --certificate-arn "$CERT_ARN"
aws acm-pca get-certificate \
  --certificate-authority-arn "$CA_ARN" --certificate-arn "$CERT_ARN" \
  --output json > issued-certificate.json
jq -r '.Certificate + "\n" + .CertificateChain' issued-certificate.json > certificate-chain.pem
kubectl create secret tls my-tls-secret \
  --cert=certificate-chain.pem --key=private-key.pem -n istio-system
```

```yaml
apiVersion: networking.istio.io/v1
kind: Gateway
metadata:
  name: my-gateway
  namespace: istio-system
spec:
  selector:
    istio: ingressgateway
  servers:
  - port:
      number: 443
      name: https
      protocol: HTTPS
    tls:
      mode: SIMPLE
      credentialName: my-tls-secret  # ACM certificate
    hosts:
    - "myapp.example.com"
```

証明書を発行しただけでは、Secret のインストールや更新は行われません。更新と Secret の更新を自動化してください。ACM ARN を Istio の `credentialName` として直接使用することはできません。

### CloudWatch Container Insights 統合

Istio メトリクスを CloudWatch に送信して、統合監視を実装します。

#### CloudWatch Agent の設定

```bash
# For EC2-backed EKS; OIDC association is required for this IRSA path
kubectl create namespace amazon-cloudwatch --dry-run=client -o yaml | kubectl apply -f -
eksctl create iamserviceaccount \
  --cluster my-cluster --namespace amazon-cloudwatch --name cwagent-prometheus \
  --attach-policy-arn arn:aws:iam::aws:policy/CloudWatchAgentServerPolicy --approve
curl -fsSL -o prometheus-eks.yaml \
  https://raw.githubusercontent.com/aws-samples/amazon-cloudwatch-container-insights/latest/k8s-deployment-manifest-templates/deployment-mode/service/cwagent-prometheus/prometheus-eks.yaml
# Review/pin this manifest; merge the Istio scrape jobs and EMF declarations below before applying
kubectl apply -f prometheus-eks.yaml
kubectl rollout status deployment/cwagent-prometheus -n amazon-cloudwatch
```

namespace と ServiceAccount を作成しただけでは、agent はデプロイされません。公式マニフェストには、Deployment、RBAC、マウントされた ConfigMap が含まれています。デプロイツールが ServiceAccount を置き換える場合は、IRSA アノテーションを保持してください。既存のインストール環境では、2 つ目の collector をデプロイするのではなく、管理元の設定を更新してください。

#### Prometheus メトリクスのスクレイピング

```yaml
# prometheus-config.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prometheus-config
  namespace: amazon-cloudwatch
data:
  prometheus.yaml: |
    global:
      scrape_interval: 1m
      scrape_timeout: 10s

    scrape_configs:
    # Istio Control Plane metrics
    - job_name: 'istiod'
      kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
          - istio-system
      relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app, __meta_kubernetes_pod_container_port_name]
        action: keep
        regex: istiod;http-monitoring

    # Envoy sidecar metrics
    - job_name: 'envoy-stats'
      metrics_path: /stats/prometheus
      kubernetes_sd_configs:
      - role: pod
      relabel_configs:
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: '.*-envoy-prom'
```

`prometheus-cwagentconfig` の `logs.metrics_collected.prometheus.emf_processor.metric_declaration` の下に宣言を追加してください。スクレイプ用の ConfigMap だけでは、カスタム CloudWatch メトリクスは公開されません。マニフェストの `prometheus_config_path` やその他の設定は保持したうえで、agent を再デプロイまたは再起動してください。例:

```json
{
  "source_labels": ["job"],
  "label_matcher": "^envoy-stats$",
  "dimensions": [["ClusterName", "job"]],
  "metric_selectors": ["^istio_requests_total$", "^istio_tcp_received_bytes_total$"]
}
```

#### CloudWatch Logs Insights のクエリ

これらは個別のクエリとして実行してください。ログコレクターによって取り込まれた proxy ログが必要です。Prometheus による収集ではアクセスログは収集されません。レイテンシクエリは、数値の `request_duration_ms` フィールドを含む構造化 JSON を前提としています (Envoy の `%DURATION%` から設定するか、最初にログ形式を解析してください)。

```text
# Istio error log analysis
fields @timestamp, @message
| filter @logStream like /istio-proxy/
| filter @message like /error/
| sort @timestamp desc
| limit 100

```

```text
# Request latency analysis
fields @timestamp, request_duration_ms
| filter @logStream like /istio-proxy/
| stats avg(request_duration_ms), max(request_duration_ms), pct(request_duration_ms, 95) by bin(5m)
```

### EKS の最適化設定

#### 1. Pod リソースの最適化

```yaml
# Envoy sidecar resource optimization
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  meshConfig:
    defaultConfig:
      concurrency: 2  # Envoy worker threads, not a connection-pool limit
      proxyMetadata:
        # EKS optimization
        ISTIO_META_DNS_CAPTURE: "true"
  values:
    global:
      proxy:
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 2000m
            memory: 1024Mi
```

#### 2. Cluster Autoscaler に関する考慮事項

HPA はレプリカ数をスケールし、Metrics Server とリソースリクエストが必要です。Cluster Autoscaler/Karpenter はノードをスケールします。競合する HPA を新たに作成するのではなく、既存のチャートで管理されている HPA を設定してください。

```yaml
# Istio Gateway Autoscaling
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: istio-ingressgateway
  namespace: istio-system
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: istio-ingressgateway
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 80
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
```

#### 3. Pod Disruption Budget

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: istio-ingressgateway
  namespace: istio-system
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: istio-ingressgateway
```

## ベストプラクティス

### 1. ロードバランサーの選択ガイド

**NLB を使用する場合:**

* gRPC、WebSocket、その他の長時間接続
* 毎秒数百万件のリクエストの処理
* 静的 IP が必要
* Istio で TLS を終端する

**ALB を使用する場合:**

* HTTP/HTTPS のみ
* パスベースのルーティング
* WAF によるセキュリティが必要
* Cognito 認証との統合

### 2. TLS の終端場所

**ロードバランサーで終端する場合:**

* ACM 証明書の自動更新
* 管理が簡単
* Istio の負荷を軽減

**Istio で終端する場合:**

* エンドツーエンドの暗号化が必要
* きめ細かな TLS ポリシー制御
* mTLS を使用する

### 3. コストの最適化

* **Spot Instances**: Istio Gateway のワークロードに使用
* **Graviton Instances**: ARM ベースのインスタンスでコストを削減
* **リソース制限**: サイドカーのリソース制限を適切に設定
* **Ambient Mode**: サイドカーのオーバーヘッドをなくす方法として検討

### 4. セキュリティ

* **IRSA**: IAM ロールで AWS サービスにアクセス
* **Security Groups**: 最小権限の原則
* **mTLS**: サービス間の暗号化を有効化
* **Network Policy**: Amazon VPC CNI、Cilium、または Calico で適用を有効化し、プラットフォームの対応状況を確認

### 5. 監視

* **CloudWatch**: ログとメトリクスを統合
* **X-Ray**: 分散トレーシング
* **Prometheus + Grafana**: 詳細なメトリクス
* **Kiali**: サービスメッシュの可視化

## 次のステップ

AWS 統合が完了したら、以下のドキュメントを参照してください。

1. [**トラフィック管理**](traffic-management/README.md): 高度なトラフィック管理機能
2. [**セキュリティ**](security/README.md): mTLS と認証/認可
3. [**可観測性**](observability/README.md): メトリクス、ログ、トレースの収集

## 参考資料

* [AWS Load Balancer Controller](https://kubernetes-sigs.github.io/aws-load-balancer-controller/)
* [EKS ベストプラクティス - ネットワーキング](https://docs.aws.amazon.com/eks/latest/best-practices/networking.html)
* [VPC Lattice ドキュメント](https://docs.aws.amazon.com/vpc-lattice/)
* [Cilium ドキュメント](https://docs.cilium.io/)
* [AWS Container Insights](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/ContainerInsights.html)

* [アノテーション](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/service/annotations/)
* [Ingress アノテーション](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/ingress/annotations/)
* [v3.8.0](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.8.0)
* [AWS Load Balancer Controller のチャートメタデータ](https://raw.githubusercontent.com/aws/eks-charts/master/stable/aws-load-balancer-controller/Chart.yaml)
* [Helm を使用して AWS Load Balancer Controller をインストールする - Amazon EKS](https://docs.aws.amazon.com/eks/latest/userguide/lbc-helm.html)
* [VPC Lattice サービスの TLS リスナー - Amazon VPC Lattice](https://docs.aws.amazon.com/vpc-lattice/latest/ug/tls-listeners.html)
* [issue-certificate](https://docs.aws.amazon.com/cli/latest/reference/acm-pca/issue-certificate.html)
* [get-certificate](https://docs.aws.amazon.com/cli/latest/reference/acm-pca/get-certificate.html)
* [ContainerInsights Prometheus のセットアップ](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/ContainerInsights-Prometheus-Setup.html)
* [追加の Prometheus ソースをスクレイピングしてメトリクスをインポートする - Amazon CloudWatch](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/ContainerInsights-Prometheus-Setup-configure.html)
* [EKS Pod Identity が Pod に AWS サービスへのアクセスを許可する仕組み - Amazon EKS](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
* [Kubernetes ネットワークポリシーで Pod のトラフィックを制限する - Amazon EKS](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
* [DNS プロキシ](https://istio.io/latest/docs/ops/configuration/traffic-management/dns-proxy/)
