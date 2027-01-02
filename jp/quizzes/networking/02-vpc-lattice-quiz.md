# VPC Lattice クイズ

ガイドを確認し、YAMLだけでなく前提条件も説明してください。

## 1. Amazon VPC Lattice の主な目的は何ですか？

- A) インターネットの DNS ベースのグローバル負荷分散
- B) VPC とアカウントをまたぐ、プライベートなアプリケーションおよびリソースの接続
- C) クロスリージョンのデータベースレプリケーション
- D) すべての IP ルーティングの置き換え

<details>
<summary>答えを表示</summary>

B. Lattice はサービスとリソース構成を接続します。HTTP サービスのルーティングとリソースアクセスモデルは別のものであり、関連付け、ネットワーク制御、認可は引き続き適用されます。

</details>

## 2. サービスネットワークは何を表しますか？

- A) 物理ネットワークデバイス
- B) サービス／リソースとクライアントネットワークの関連付けを含む論理的なグループ
- C) サブネットのルートテーブル
- D) すべてのサービスで共有される単一の HTTP リスナー

<details>
<summary>答えを表示</summary>

B. リスナーとルールは個々のサービスに属します。関連付けによってセキュリティグループと該当するポリシーに従った経路が有効になりますが、すべてのリクエストが無条件に認可されるわけではありません。

</details>

## 3. App Mesh と Lattice について正しい記述はどれですか？

- A) Lattice では Pod ごとに Envoy サイドカーが必要
- B) App Mesh は Envoy プロキシを使用し、Lattice はアプリケーションのサイドカーを必要としないマネージドデータプレーンを提供する
- C) ほかのすべてのメッシュではサイドカーが必要
- D) App Mesh は新規デプロイで引き続き利用できる

<details>
<summary>答えを表示</summary>

B. App Mesh は Envoy サイドカープロキシを使用していましたが、Lattice はアプリケーションのサイドカーなしでマネージドデータプレーンを提供します。D は誤りです。AWS App Mesh のサポートは 2026-09-30 に終了し、コンソールとリソースにはアクセスできなくなったため、新規作成ではなく既存のデプロイを移行してください。ほかのメッシュモードでは、サイドカーの要件が異なります。

</details>

## 4. AWS Gateway API Controller はリソースをどのようにマッピングしますか？

- A) Kubernetes Service ごとに 1 つのサービスネットワークが作成される
- B) Gateway は名前でネットワークを選択し、各 HTTPRoute はそれぞれ独自の Lattice サービス／ドメインを作成する
- C) Gateway は常に、すべての Route で共有される 1 つの Ingress IP を作成する
- D) コントローラーは Ingress API のみを使用する

<details>
<summary>答えを表示</summary>

B. GatewayClass がコントローラーを選択します。Gateway は、名前空間を含めずに名前で既存のサービスネットワークを参照し、バックエンドの Service／エンドポイントがターゲットグループを提供します。Gateway だけではネットワークは作成されません。

</details>

## 5. クライアントは割り当てられた Lattice サービスの DNS 名をどのように取得すべきですか？

- A) Kubernetes Service 名にリージョンを追加する
- B) サービスネットワーク ID を推測したホスト名に含める
- C) get-service の dnsEntry、または Route の lattice-assigned-domain-name アノテーションを参照する
- D) すべての Route のアドレスとして Gateway.status.addresses を再利用する

<details>
<summary>答えを表示</summary>

C. 各 Route には、それぞれ独自のサービス／ドメインがあります。実際に返された値を使用してください。サービスを再作成すると、割り当てられた名前が変わることがあります。カスタムドメインには、独自の DNS と証明書の設定が必要です。

</details>

## 6. 認証について正しい記述はどれですか？

- A) サービスで NONE を指定すると、すべてのネットワークポリシーが無効になる
- B) クライアントに IAM ロールがあれば、AWS_IAM は署名なしの curl リクエストを受け付ける
- C) AWS_IAM はサポートされている署名付きリクエストを使用し、該当するすべての IAM 認可レイヤーでアクセスが許可されている必要がある
- D) RAM 共有によって Invoke が自動的に許可される

<details>
<summary>答えを表示</summary>

C. VPC Lattice は SigV4 と SigV4A をサポートしています。署名には vpc-lattice-svcs と UNSIGNED-PAYLOAD を使用してください。呼び出し元のアイデンティティ権限と、該当するネットワーク／サービスの認証ポリシーでアクセスが許可されている必要があります。明示的な Deny が優先されます。NONE が影響するのは、そのレイヤーだけです。

</details>

## 7. Lattice の名前付きターゲットグループタイプではないものはどれですか？

- A) INSTANCE
- B) IP
- C) LAMBDA
- D) RDS

<details>
<summary>答えを表示</summary>

D. サービスのターゲットグループタイプには INSTANCE、IP、LAMBDA、ALB があります。これは、Lattice が RDS データベースに接続できないという意味ではありません。リソース構成とリソースゲートウェイは、別の TCP リソースアクセスモデルを提供します。サービスの認証ポリシーは、そのリソーストラフィックを制御しません。

</details>

## 8. backendRefs の weight 比率が 90:10 の場合、何を意味しますか？

- A) 連続する 10 件のリクエストごとに、必ず 1 件がカナリアに届く
- B) 2 つのバックエンド間の相対的なトラフィック分配
- C) Pod のレプリカ数に関する要件
- D) Gateway API でサポートされていないアノテーション

<details>
<summary>答えを表示</summary>

B. ネイティブの backendRefs.weight は相対的な分配を設定します。少数のリクエストサンプルが正確な比率になるとは限りません。両方のバックエンドが存在し、正常な状態である必要があります。カナリアの割合を増やす前に、エラーとレイテンシを確認してください。

</details>

## 9. サービスネットワークのクロスアカウント共有について説明してください。

<details>
<summary>答えを表示</summary>

所有者は、ネットワーク ARN と対象のアカウント、組織、または OU に対して RAM 共有を作成します。共有が有効になっている組織内の利用者は招待を受け入れる必要はありません。それ以外の該当する構成では、共有の受諾が必要です。利用者は自分の VPC を関連付けるか、適切なサービスネットワークエンドポイントを作成します。共有しても Invoke は許可されません。呼び出し元ポリシー、認証ポリシー、ネットワーク経路、セキュリティグループでもアクセスが許可されている必要があります。共有を停止しても、既存の関連付けは残ります。

</details>

## 10. デモバックエンドの Kubernetes ヘルスチェックポリシーを記述してください。

<details>
<summary>答えを表示</summary>

ターゲット Service と同じ名前空間に TargetGroupPolicy を使用します。コントローラーの CRD では intervalSeconds/timeoutSeconds/statusMatch を使用しますが、AWS API では healthCheckIntervalSeconds/healthCheckTimeoutSeconds/matcher を使用します。

```yaml
apiVersion: application-networking.k8s.aws/v1alpha1
kind: TargetGroupPolicy
metadata:
  name: stable-health
  namespace: lattice-demo
spec:
  targetRef:
    group: ''
    kind: Service
    name: service-stable
  protocol: HTTP
  protocolVersion: HTTP1
  healthCheck:
    enabled: true
    protocol: HTTP
    protocolVersion: HTTP1
    port: 8080
    path: /health
    intervalSeconds: 30
    timeoutSeconds: 5
    healthyThresholdCount: 2
    unhealthyThresholdCount: 2
    statusMatch: '200'
```

バックエンドは実際に 8080 でリッスンし、/health に対して 200 を返す必要があります。しきい値は準備状態の判定に役立ちますが、可用性やダウンタイムゼロを保証するものではありません。ターゲットタイプとプロトコル固有の動作を確認してください。

</details>

## 11. Transit Gateway と VPC Lattice はどのように異なりますか？

<details>
<summary>答えを表示</summary>

Transit Gateway はネットワーク間で IP トラフィックをルーティングします。Lattice はサービスとリソース構成を公開します。HTTP サービスの経路では L7 ルーティングを利用でき、TLS／TCP／リソース機能では利用可能な機能が異なります。両方を併用できます。サービスネットワーク VPC エンドポイントは、トランジット／ピアリング経由で到達する該当クライアントをサポートしますが、VPC を直接関連付けるだけでは、そのトランジットアクセスは許可されません。

</details>

## 12. 認証ポリシーはどのレベルに適用できますか。また、デモ API のパスをどのように制限しますか？

<details>
<summary>答えを表示</summary>

認証ポリシーは、サービスネットワーク、および AWS_IAM を設定した個々のサービスに適用できます。該当する両方のレイヤーと呼び出し元のアイデンティティポリシーで、リクエストを許可する必要があります。ワイルドカードの照合には StringLike を使用し、ルートパスも明示的に含めてください。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::123456789012:role/MyAppRole"
      },
      "Action": "vpc-lattice-svcs:Invoke",
      "Resource": "*",
      "Condition": {
        "StringLike": {
          "vpc-lattice-svcs:RequestPath": [
            "/api",
            "/api/*"
          ]
        }
      }
    }
  ]
}
```

StringEquals を使用すると、/api/* という文字列にそのまま一致します。このポリシーが対象とするのは正規化されたパスです。アプリケーションによる正規化とコントローラーのパスルーティングは、それぞれ別の動作です。呼び出し認可の管理には PutResourcePolicy ではなく PutAuthPolicy を使用してください。

</details>

## 13. AWS Gateway API Controller v2.4.0 の IRSA インストールについて説明してください。

<details>
<summary>答えを表示</summary>

クラスターでサポートされる Kubernetes バージョン、Gateway API との互換性、IAM OIDC プロバイダー、ネットワーク／Webhook の到達性を確認します。対象のアカウントと機能に合わせて、リリースで推奨されているポリシーを確認してください。上流で広範な権限を持つポリシーは、最小権限を保証するものではありません。専用のコントローラーサービスアカウントと、リリース済みの OCI chart を使用します。

```bash
curl --fail --location --output controller-policy-upstream.json \
  https://raw.githubusercontent.com/aws/aws-application-networking-k8s/v2.4.0/files/controller-installation/recommended-inline-policy.json

# Use the policy reviewed for this account and the enabled controller features.
export REVIEWED_POLICY_FILE=controller-policy-reviewed.json
test -s "$REVIEWED_POLICY_FILE"
export CONTROLLER_POLICY_ARN="$(aws iam create-policy \
  --policy-name VPCLatticeControllerPolicy \
  --policy-document "file://$REVIEWED_POLICY_FILE" \
  --query Policy.Arn --output text)"

# Prerequisite: this cluster's IAM OIDC provider already exists.
eksctl create iamserviceaccount \
  --cluster "$CLUSTER_NAME" --region "$AWS_REGION" \
  --namespace aws-application-networking-system \
  --name gateway-api-controller \
  --attach-policy-arn "$CONTROLLER_POLICY_ARN" \
  --approve
```

```bash
curl --fail --location --output gateway-api-v1.5.0.yaml \
  https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.5.0/standard-install.yaml
# Inspect changes first if any Gateway API controller is already installed.
kubectl apply --server-side -f gateway-api-v1.5.0.yaml

helm pull oci://public.ecr.aws/aws-application-networking-k8s/aws-gateway-controller-chart \
  --version v2.4.0
helm show crds ./aws-gateway-controller-chart-v2.4.0.tgz > lattice-crds.yaml
kubectl apply --server-side -f lattice-crds.yaml

helm install gateway-api-controller ./aws-gateway-controller-chart-v2.4.0.tgz \
  --namespace aws-application-networking-system --create-namespace \
  --set serviceAccount.create=false \
  --set serviceAccount.name=gateway-api-controller \
  --set-string awsRegion="$AWS_REGION" \
  --set-string awsAccountId="$AWS_ACCOUNT_ID" \
  --set-string clusterVpcId="$VPC_ID" \
  --set-string clusterName="$CLUSTER_NAME" \
  --wait --timeout 5m

kubectl -n aws-application-networking-system get pods
kubectl -n aws-application-networking-system logs \
  -l control-plane=gateway-api-controller -c manager --tail=100
```

コントローラーのロールはリソースを管理するためのものであり、アプリケーション呼び出し元のロールではありません。既存のサービスアカウント／リリースを使用する場合は、所有関係に配慮したアップグレードが必要です。Helm は CRD を自動的にアップグレードしません。サービスネットワーク／認証ポリシーの設定については、ガイドの別項目を参照してください。

</details>

## 14. 安定版／カナリアを 90:10 に分ける HTTPRoute を記述してください。

<details>
<summary>答えを表示</summary>

前提条件として、ガイドにある lattice-demo 内の my-network HTTPS Gateway、既存のサービスネットワークと有効な認証ポリシー、8080 を使用する両方のバックエンド Deployment／Service、ターゲットグループのヘルスポリシーが必要です。そのうえで、次を適用します。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api
  namespace: lattice-demo
spec:
  parentRefs:
  - name: my-network
    sectionName: https
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api
    backendRefs:
    - name: service-stable
      port: 8080
      weight: 90
    - name: service-canary
      port: 8080
      weight: 10
```

この Route にも、ガイドにある IAMAuthPolicy を適用し、調整の状況を確認してください。weight アノテーションは不要です。Route に割り当てられたドメインを使用し、署名付き HTTPS リクエストを送信してください。適用に成功しても、バックエンドが正常であることの証明にはなりません。

</details>

## 15. 専用の管理サービスで、AdminRole と DevOpsRole だけに /admin とそのサブパスへの Invoke を許可してください。

<details>
<summary>答えを表示</summary>

実際のアカウント／ロール ARN を使用し、次をサービス認証ポリシー全体として設定します。その専用サービスに AWS_IAM を設定し、呼び出し元のアイデンティティポリシーとネットワーク認証ポリシーでも、これらのロールとパスが許可されていることを確認してください。ガイドの API 専用ネットワークポリシーは、この別の管理サービスに対応するため、内容を確認したうえで変更する必要があります。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "AWS": [
          "arn:aws:iam::123456789012:role/AdminRole",
          "arn:aws:iam::123456789012:role/DevOpsRole"
        ]
      },
      "Action": "vpc-lattice-svcs:Invoke",
      "Resource": "*",
      "Condition": {
        "StringLike": {
          "vpc-lattice-svcs:RequestPath": [
            "/admin",
            "/admin/*"
          ]
        }
      }
    }
  ]
}
```

lattice-demo 内にある、コントローラー管理の admin という名前の HTTPRoute には、実際の CRD を使用して次のように適用します。

```yaml
apiVersion: application-networking.k8s.aws/v1alpha1
kind: IAMAuthPolicy
metadata:
  name: admin-caller
  namespace: lattice-demo
spec:
  targetRef:
    group: gateway.networking.k8s.io
    kind: HTTPRoute
    name: admin
  policy: '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"AWS":["arn:aws:iam::123456789012:role/AdminRole","arn:aws:iam::123456789012:role/DevOpsRole"]},"Action":"vpc-lattice-svcs:Invoke","Resource":"*","Condition":{"StringLike":{"vpc-lattice-svcs:RequestPath":["/admin","/admin/*"]}}}]}'
```

広範な AllowGeneralAccess ステートメントはありません。このポリシーでは、ほかのロールとパスには Allow がなく、/admin/* だけでなく /admin も明示的に含まれます。パスの正規化／エンコードは、アプリケーションセキュリティ上の要件として扱ってください。ロールを限定した専用サービスとアプリケーション認可により、パスの別名への依存を減らせます。バックエンドへの直接アクセスも保護する必要があります。IAMAuthPolicy を削除すると、対象の認証タイプは NONE に変わります。これは拒否でも、安全なロールバック手段でもありません。

</details>

## 16. コントローラー v2.4.0 で、名前空間 `frontend` の HTTPRoute が名前空間 `backend` の Service を `backendRef` で参照しており、ReferenceGrant が存在しない場合、どうなりますか？

- A) 参照は機能し、すべての v2 リリースと同様に、コントローラーは警告をログに記録するだけ
- B) Route は `ResolvedRefs=False`（`RefNotPermitted`）になり、そのバックエンドにはトラフィックが届かない
- C) Route は `Accepted=False` で拒否され、Lattice サービスが削除される
- D) ReferenceGrant は、ほかの名前空間にある TLS Secret を参照する Gateway リスナーにのみ適用されるため、トラフィックは通常どおり流れる

<details>
<summary>答えを表示</summary>

B. v2.3.0 以降、コントローラーは HTTPRoute、GRPCRoute、TLSRoute のクロスネームスペース `backendRefs` に対して ReferenceGrant を強制します。Route は `Accepted` のままですが、`ResolvedRefs` は理由 `RefNotPermitted` とともに `False` になり、すべてのバックエンドがブロックされるルールは HTTP 500 を返します。A は v2.2.0 の動作で、このバージョンでは `CrossNamespaceRefNotPermitted` Warning Event が出るだけでした。参照を許可するには、**対象の名前空間**（`backend`）に、`frontend` の HTTPRoute を `from` に指定した ReferenceGrant を作成するか、`backendRef` の参照先を変更します。同じ名前空間内の参照には、grant は不要です。

</details>

スコアが 14～16 点ならこの章の内容を十分に理解しています。11～13 点なら、間違えたトピックを復習してください。0～10 点なら、ガイドを読み直してください。クイズのスコアは、本番環境での運用経験を示すものではありません。

[ガイドに戻る](../../networking/02-vpc-lattice.md)
