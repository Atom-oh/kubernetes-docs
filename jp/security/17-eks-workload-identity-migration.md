# EKS ノードの IAM 権限を IRSA と Pod Identity に移行する

> **最終更新日**: 2026年12月7日

アプリケーションの S3 権限が EC2 ノードのインスタンスプロファイル（ノード IAM ロール）に付与されていると、そのノード上でインスタンスメタデータサービス（IMDS）に到達できるすべての Pod が同じ権限を得ます。payments Pod 1つのために追加した権限が、同じノード上のログ転送ツールやバッチ Jobs にも開放されます。CloudTrail ではすべてが同じノードインスタンスセッションとして記録されるため、どのワークロードが呼び出しを行ったのかを判別できません。

このワークブックでは、その権限をワークロードごとの ID に移行する2つの方法、IRSA（IAM Roles for Service Accounts）と EKS Pod Identity を比較します。次に、本番クラスターの移行順序を示し、同じアプリの3つのコピーを並行して移行するライブデモを紹介します。

この実験をまとめたブログ記事：[EKS ノードロールから IRSA と Pod Identity へアプリの権限を移行する方法と、結果整合性の落とし穴](https://blog.atomai.click/eks-workload-identity-migration/)（韓国語）。

## 認証情報の取得元

![3つの Pod がそれぞれ異なる経路で認証情報を取得します。ノードロールを使う Pod は IMDSv2 から、IRSA Pod は STS AssumeRoleWithWebIdentity から、Pod Identity Pod はノード上の Pod Identity Agent と EKS Auth を介して認証情報を取得します。各 Pod は、取得した認証情報で S3 リクエストに署名します。](../.gitbook/assets/en-security-17-eks-workload-identity-migration-anim-0.svg)

Pod 内の AWS SDK と AWS CLI は、[デフォルト認証情報プロバイダーチェーン](https://docs.aws.amazon.com/sdkref/latest/guide/standardized-credentials.html)を先頭から順にたどります。環境変数に設定された静的キー、Web ID トークン（IRSA）、コンテナ認証情報プロバイダー（Pod Identity）は、いずれも IMDS より先に確認されます。したがって、EKS が IRSA または Pod Identity の変数を注入した新しい Pod は、コードを変更しなくても新しいロールを使用します。何も注入されていない Pod は最後の手順である IMDS に進み、ノードロールを取得します。

| 経路 | Pod に注入されるもの | SDK の呼び出し先 | 取得されるロール |
| --- | --- | --- | --- |
| ノードのインスタンスプロファイル | なし | IMDSv2 `169.254.169.254` | ノード IAM ロール（ノード上のすべての Pod で共有） |
| IRSA | `AWS_ROLE_ARN`、`AWS_WEB_IDENTITY_TOKEN_FILE`、トークンボリューム | リージョナル STS（Security Token Service）`AssumeRoleWithWebIdentity` | ServiceAccount のアノテーションに記載されたロール |
| EKS Pod Identity | `AWS_CONTAINER_CREDENTIALS_FULL_URI`、`AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE`、トークンボリューム | 同じノード上の Pod Identity Agent、`169.254.170.23` | アソシエーションに記載されたロール |

**変数を注入するのは誰か、いつ注入するのか。** Pod の作成時、API サーバーはリクエストを認証・認可し、その後、ミューテーティングアドミッションで Webhook `iam-for-pods.amazonaws.com`（amazon-eks-pod-identity-webhook）を呼び出します。この Webhook は EKS のコントロールプレーン内で実行されるため、ノード上に Webhook Pod はありません。Webhook は Pod の ServiceAccount を確認します。アソシエーションがあれば Pod Identity の変数とトークンボリュームを追加し、IRSA のアノテーションだけがあれば IRSA の変数とトークンボリュームを追加し、両方ある場合は Pod Identity のみを追加します。その後、kubelet が対象の audience 用に投影トークンを要求してマウントします。デモクラスターの `MutatingWebhookConfiguration` には `CREATE pods` という単一のルールがあり、`failurePolicy: Ignore` が設定されています。そのため、実行中の Pod はロールアウトするまで変更されず、Webhook が応答できない場合は、変数がないまま Pod が作成され、気づかないうちにノードロールが使われます。呼び出し元 ARN で結果を確認してください。また、Pod を作成する前に `kubectl create --dry-run=server` を使うと、Webhook 適用後の Pod 仕様を確認できます。

IMDS の応答ホップ制限が2以上の場合、ホストネットワークを使用しない通常の Pod でも、IMDSv2 トークンとノードロールの認証情報を取得できます。マネージドノードグループの起動テンプレートでは、この値が2に設定されていることがよくあります。そのため、移行の最後の手順でホップ制限を1に引き下げます。

<a id="irsa-flow"></a>
## IRSA の仕組み

![IRSA のフロー。Webhook は ServiceAccount のアノテーションを確認し、環境変数と投影トークン（aud sts.amazonaws.com）を注入します。SDK はトークンを STS AssumeRoleWithWebIdentity に送信し、STS は IAM OIDC プロバイダーを通じて署名を検証し、信頼ポリシーの aud と sub を確認して、一時的な認証情報を返します。](../.gitbook/assets/en-security-17-eks-workload-identity-migration-anim-1.svg)

1. **信頼関係の設定。** 各クラスターには OIDC（OpenID Connect）発行者 URL があります。その発行者をアカウント内の IAM OIDC プロバイダーとして一度登録します。ロールの信頼ポリシーでは、そのプロバイダーを `Federated` プリンシパルとして指定し、`aud`（`sts.amazonaws.com`）と `sub`（`system:serviceaccount:<namespace>:<serviceaccount>`）を条件に指定します。
2. **Pod 作成時の注入。** ServiceAccount に `eks.amazonaws.com/role-arn` が設定されている場合、EKS ミューテーティング Webhook は、新しい Pod ごとに `AWS_ROLE_ARN`、`AWS_WEB_IDENTITY_TOKEN_FILE` と、`/var/run/secrets/eks.amazonaws.com/serviceaccount/token` にある投影トークンボリュームを追加します。実行中の Pod は変更されないため、ロールアウトが必要です。
3. **トークンの発行と更新。** kubelet は audience `sts.amazonaws.com` 用の ServiceAccount トークンを要求し、ファイルに書き込み、有効期限が切れる前に更新します。
4. **トークン交換。** SDK はトークンをリージョナル STS の `AssumeRoleWithWebIdentity` に送信します。STS は IAM OIDC プロバイダーを通じて登録された発行者の鍵で署名を検証し、`aud` と `sub` の条件を確認して、一時的な認証情報を返します。Pod は STS に直接アクセスするため、STS へのネットワーク経路が必要です。[AWS IRSA のドキュメント](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html)

<a id="pod-identity-flow"></a>
## EKS Pod Identity の仕組み

![Pod Identity のフロー。EKS API のアソシエーションによって ServiceAccount とロールが対応付けられ、EKS はコンテナ認証情報用の変数と投影トークン（aud pods.eks.amazonaws.com）を注入します。SDK はノード上の Pod Identity Agent を呼び出し、Agent はノードロールの eks-auth 権限を使って EKS Auth AssumeRoleForPodIdentity を呼び出します。EKS はセッションタグ付きのロール認証情報を返します。](../.gitbook/assets/en-security-17-eks-workload-identity-migration-anim-2.svg)

1. **Agent のセットアップ。** クラスターごとに `eks-pod-identity-agent` アドオンを一度インストールします。Agent はノードのホストネットワーク上で動作する DaemonSet で、リンクローカルアドレス `169.254.170.23`（IPv6 `[fd00:ec2::23]`）のポート80と2703を使用します。EKS Auto Mode には組み込み済みです。
2. **ロールとアソシエーション。** ロールはサービスプリンシパル `pods.eks.amazonaws.com` に `sts:AssumeRole` と `sts:TagSession` を許可します。クラスターごとのプロバイダーは不要なため、信頼ポリシーを変更せずに、同じロールを別のクラスターでも使用できます。紐付けは EKS API のアソシエーション（クラスター、namespace、ServiceAccount → ロール）で行い、Kubernetes オブジェクトにアノテーションを付ける必要はありません。
3. **Pod 作成時の注入。** アソシエーションがある ServiceAccount の場合、EKS は新しい Pod に `AWS_CONTAINER_CREDENTIALS_FULL_URI=http://169.254.170.23/v1/credentials`、`AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE` と、audience `pods.eks.amazonaws.com` 用の投影トークンを注入します。
4. **認証情報の取得。** SDK はトークンをノード上の Agent に送信します。Agent はノードロールの `eks-auth:AssumeRoleForPodIdentity` 権限（`AmazonEKSWorkerNodePolicy` の一部）を使って EKS Auth を呼び出します。EKS Auth はトークンとアソシエーションを検証し、ロールを引き受け、`eks-cluster-arn`、`kubernetes-namespace`、`kubernetes-service-account` などのセッションタグ付き認証情報を返します。ノードロールには、Agent が EKS Auth を呼び出すために必要な権限だけを残し、アプリケーションの業務権限は Pod Identity ロールに付与します。[Pod Identity の仕組み](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-how-it-works.html)

### 2026年12月の更新：Agent とワークロード ID（プレビュー）

2026年12月1日、[Amazon EKS は AWS IAM による Agent およびワークロード ID のサポートをプレビューとして発表しました](https://aws.amazon.com/about-aws/whats-new/2026/12/eks-supports-iam-for-agents-preview/)。EKS Pod Identity を基盤として、各 Agent またはワークロードは、使用するロールに関係なくワークロードとともに維持される、検証可能な独自の IAM ID を取得します。そのため、特定のワークロードにアクセス権を付与でき、AWS 内外の両方で単一の ID に基づいてその活動を監査できます。Pod がアクセスできる対象を制御するのは引き続き IAM ロールです。このプレビューでは、それにワークロードレベルの ID が追加されます。これは[IAM の対応する発表](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-iam-agent-workload-identity/)と同時に発表されたプレビュー機能です。これを前提に構築する前に、EKS のドキュメントで対象範囲、サポートされるリージョン、API の仕様を確認してください。

## IRSA と Pod Identity の比較

AWS は、可能な場合は EKS Pod Identity を推奨しています。ランタイムやチーム構成によっては、引き続き IRSA が適しています。[AWS による比較](https://docs.aws.amazon.com/eks/latest/userguide/service-accounts.html)

| 属性 | IRSA | EKS Pod Identity |
| --- | --- | --- |
| クラスターごとのセットアップ | クラスターごとに IAM OIDC プロバイダーを登録 | クラスターごとに Pod Identity Agent アドオンを導入（Auto Mode には組み込み済み） |
| 紐付けの保存場所 | Kubernetes ServiceAccount のアノテーション | EKS API のアソシエーション（Kubernetes オブジェクトの変更不要） |
| 信頼ポリシー | `aud`/`sub` 条件を持つ `Federated` OIDC プロバイダー。ロールごとにクラスターが増えるたびステートメントが1つ増える | 単一のプリンシパル `pods.eks.amazonaws.com`。新しいクラスターでも変更不要 |
| スケールの上限 | アカウントあたりデフォルトで OIDC プロバイダー100個。デフォルトの2,048文字の信頼ポリシーでは、通常、1ロールあたり約4つの紐付けが上限 | クラスターあたり5,000件のアソシエーション。ロールの信頼ポリシーは増大しない |
| 認証情報の経路 | Pod → リージョナル STS（Pod が STS API クォータを使用） | Pod → ノード Agent → EKS Auth（Pod は STS を呼び出さない） |
| セッション情報 | ロールのセッション名。セッションタグなし | クラスター、namespace、ServiceAccount のセッションタグにより ABAC（属性ベースのアクセス制御）が可能 |
| ランタイム | EC2 上の EKS と Fargate、EKS Anywhere、ROSA、EC2 上のセルフマネージド Kubernetes | EKS の Linux EC2 ノードと EKS Hybrid Nodes（Agent のハイブリッド DaemonSet とノード認証情報ファイルが必要）。Fargate、Windows、Outposts、EKS Anywhere は非対応 |
| アカウント間連携 | 対象アカウントのロールが、このクラスターの OIDC プロバイダーを信頼 | アソシエーションのロールはクラスターのアカウント内に置き、対象ロールまたはロールチェーンを使って委任 |
| 職務分掌 | IAM 管理者が OIDC プロバイダーを作成し、クラスター運用者がアノテーションを設定 | IAM はロールのみを管理し、紐付けは EKS API に保存 |

要するに、EC2 上の新しい EKS ワークロードには、Pod Identity のほうがシンプルでスケールしやすい方法です。Fargate または Windows ノードを使う場合や、同じセットアップを EKS 以外の Kubernetes でも実行する必要がある場合は、IRSA を使用してください。1つのクラスターで両方を実行できます。1つの ServiceAccount に IRSA アノテーションとアソシエーションの両方がある場合、EKS Webhook は新しい Pod に Pod Identity の変数のみを注入し、IRSA の変数は注入しません。デモクラスターで `kubectl create --dry-run=server` を確認したところ、アノテーションのみの場合は `AWS_ROLE_ARN` と `AWS_WEB_IDENTITY_TOKEN_FILE` が返され、アソシエーションを追加した場合は `AWS_CONTAINER_CREDENTIALS_FULL_URI` と `AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE` のみが返されました。実行中の Pod には、再作成するまで IRSA の変数が残るため、ロールアウトで切り替え、使わなくなったアノテーションを削除してください。

どちらも EKS Hybrid Nodes で動作します。IRSA に必要なのは、Pod から STS への経路だけです。通常、Pod Identity Agent はノードの IMDS から認証情報を取得しますが、ハイブリッドノードには IMDS がありません。そのため、ノードの `nodeadm` 設定で `spec.hybrid.enableCredentialsFile: true` を設定して `/eks-hybrid/.aws/credentials` を作成し、Agent アドオン（v1.3.3-eksbuild.1 以降）の設定で `daemonsets.hybrid.create` を有効にしてください。Bottlerocket では、アドオン v1.3.7-eksbuild.2 以降、OS 1.39.0 以降、および `daemonsets.hybrid-bottlerocket.create` が必要です。[ハイブリッドノード用アドオンの設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html) · [ノードのブートストラップ](../eks-hybrid-nodes/04-node-bootstrap.md)

プライベートクラスターでは、IRSA Pod からリージョナル STS へ、Pod Identity Agent から EKS Auth（`eks-auth`）へ到達できる経路を確保してください。インターネット経由の経路がない場合は、対応する VPC インターフェイスエンドポイント、DNS、セキュリティグループを確認してください。プロキシ経由の場合は、`169.254.170.23` と `[fd00:ec2::23]` を `NO_PROXY` に追加してください。[Pod Identity に関する考慮事項](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html) · [プライベートクラスターの要件](https://docs.aws.amazon.com/eks/latest/userguide/private-clusters.html)

## 本番クラスターの移行順序

1. **依存関係を棚卸しする。** ノードロールのポリシーと、CloudTrail に実際に記録されている IAM セッションを比較し、Deployments、StatefulSets、DaemonSets、CronJobs、コントローラーが呼び出す AWS API を一覧にします。CloudTrail で S3 オブジェクトへのアクセスを確認するには、そのバケットでデータイベントを有効にする必要があります。ノード登録と Pod Identity Agent のために `AmazonEKSWorkerNodePolicy` を維持し、Amazon ECR（Elastic Container Registry）のイメージ取得のために `AmazonEC2ContainerRegistryPullOnly`（または同等のポリシー）を維持します。VPC CNI（Container Network Interface）の `AmazonEKS_CNI_Policy` は専用の `aws-node` ロールに移せます。ノードロールから削除する前に、CNI 認証情報と新しい Pod への IP 割り当てを確認してください。[EKS ノード IAM ロール](https://docs.aws.amazon.com/eks/latest/userguide/create-node-role.html) · [S3 の CloudTrail イベント](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging-s3-info.html)
2. **ワークロードごとに、権限を絞った IAM ロールと専用の ServiceAccount を作成する。** IRSA の場合は、クラスターの発行者を IAM OIDC プロバイダーとして登録し、正確な audience と subject を確認するロールを作成して、`eks.amazonaws.com/role-arn` を ServiceAccount にアノテーションします。Pod Identity の場合は、Agent の準備状況とノードの EKS Auth 権限を確認してから、リクエストタグで権限を絞ったロールを使ってアソシエーションを作成します。コンピューティング環境と SDK が対応していることも確認してください。[IRSA の SDK バージョン](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts-minimum-sdk.html) · [Pod Identity の SDK バージョン](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-minimum-sdk.html)
3. **カナリア Pod を作成する。** Pod テンプレートの `serviceAccountName` を変更するか、新しい Pod をロールアウトしてから、注入された変数名、実行中プロセスの呼び出し元 ARN、必要な AWS API を確認します。トークンやキーをログに記録してはいけません。明示的に指定された認証情報やデフォルトチェーンの先行するプロバイダーが優先される場合があります。[デフォルト認証情報プロバイダーチェーン](https://docs.aws.amazon.com/sdkref/latest/guide/standardized-credentials.html)
4. **ワークロードを一度に1つずつ切り替える。** エラー率、`AccessDenied`、トークンと認証情報の更新、スケジュール実行を監視します。あるワークロードがノードロールの業務権限に依存しなくなったら、そのポリシーステートメントのみを削除します。ロールバック期間中は、以前の Pod テンプレートとノードポリシーの正確なコピーを保持します。権限を削除した後にロールバックする場合は、まず必要最小限のポリシーを復元し、反映を確認してから以前の Pod をデプロイします。
5. **ノード認証情報へのアクセスを制限する。** 互換性をテストしたノードグループから始めて、IMDSv2 を必須にし、通常の Pod から IMDS へのアクセスを制限します。カスタム起動テンプレートを使うマネージドノードグループでは、新しいテンプレートバージョンで `HttpTokens=required` と `HttpPutResponseHopLimit=1` を設定し、ノードをロールアウトします。Karpenter では `EC2NodeClass.spec.metadataOptions` を使用します。EKS Auto Mode では、デフォルトで IMDSv2 が必須となり、ホップ制限は1に設定されます。`hostNetwork` を使う Pod はホップ制限に関係なく IMDS に到達するため、別途制御してください。IMDS を無効化（`HttpEndpoint=disabled`）してはいけません。Pod Identity Agent 自体がホストネットワーク上で実行され、EKS Auth を呼び出すために IMDS からノードロールの認証情報を取得するためです。[マネージドノードグループの起動テンプレート](https://docs.aws.amazon.com/eks/latest/userguide/launch-templates.html) · [EKS IAM のベストプラクティス](https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html)

<details>
<summary>信頼ポリシーとカナリア用コマンド</summary>

IRSA ロールの信頼ポリシーでは、クラスターの発行者と ServiceAccount の範囲を限定します。`<OIDC_ISSUER>` には `https://` を除いた発行者を指定してください。

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Federated": "arn:aws:iam::<ACCOUNT_ID>:oidc-provider/<OIDC_ISSUER>"},
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {"StringEquals": {
      "<OIDC_ISSUER>:aud": "sts.amazonaws.com",
      "<OIDC_ISSUER>:sub": "system:serviceaccount:<NAMESPACE>:<IRSA_SA>"
    }}
  }]
}
```

Pod Identity ロールは EKS サービスプリンシパルを信頼します。次の条件では、セッションタグを通じてクラスター、namespace、ServiceAccount の範囲を限定するため、アソシエーションでセッションタグを有効にしておいてください。

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Service": "pods.eks.amazonaws.com"},
    "Action": ["sts:AssumeRole", "sts:TagSession"],
    "Condition": {"StringEquals": {
      "aws:RequestTag/eks-cluster-arn": "<CLUSTER_ARN>",
      "aws:RequestTag/kubernetes-namespace": "<NAMESPACE>",
      "aws:RequestTag/kubernetes-service-account": "<POD_IDENTITY_SA>"
    }}
  }]
}
```

```bash
# If you chose IRSA
kubectl --context "$KUBE_CONTEXT" -n "$NAMESPACE" annotate sa "$IRSA_SA" \
  "eks.amazonaws.com/role-arn=$IRSA_ROLE_ARN"

# If you chose Pod Identity and the Agent is ready
aws eks create-pod-identity-association --region "$AWS_REGION" --cluster-name "$CLUSTER" \
  --namespace "$NAMESPACE" --service-account "$POD_IDENTITY_SA" --role-arn "$POD_IDENTITY_ROLE_ARN"

# Roll out the canary with the ServiceAccount chosen above
SA="$IRSA_SA"   # or "$POD_IDENTITY_SA"
kubectl --context "$KUBE_CONTEXT" -n "$NAMESPACE" set serviceaccount \
  deployment "$CANARY_DEPLOYMENT" "$SA"
kubectl --context "$KUBE_CONTEXT" -n "$NAMESPACE" rollout status \
  "deployment/$CANARY_DEPLOYMENT" --timeout=5m
```

</details>

<a id="live-demo"></a>
## ライブデモ：1つのアプリの3つのコピーを移行する

![デモのフロー。最初は、orders アプリの3つのコピーすべてが IMDS からノードロールを取得し、S3 を読み取ります。migrate-irsa の後、1つのコピーが STS から IRSA ロールを取得します。migrate-podid の後、別のコピーが Agent を介して Pod Identity ロールを取得します。revoke でノードロールの S3 権限を削除すると、旧方式のコピーだけがアクセスを拒否されます。](../.gitbook/assets/en-security-17-eks-workload-identity-migration-anim-3.svg)

このデモでは、既存の EKS 1.36 クラスターに専用のマネージドノードグループ（t3.medium、プライベートサブネット、テイント付き）を1つ追加し、その上で同じ orders アプリを3つ実行します。3つのコピーはそれぞれ3秒ごとに STS `GetCallerIdentity` と S3 `GetObject` を呼び出し、認証情報の取得元、ロール名、S3 の結果を含む JSON を1行出力します。開始時点はクラスターの本番ノードグループと同じで、IMDSv2 が必須、ホップ制限は2、ノードロールにはアプリの `s3:GetObject` 権限があります。旧方式の Pod はホストネットワークを使わない通常の Pod です。[デモコードと発表者向け手順書](https://github.com/Atom-oh/kubernetes-docs/tree/main/examples/security/eks-workload-identity) · [スライド（韓国語）](https://presentation.atomai.click/eks-workload-identity/)

```bash
cd examples/security/eks-workload-identity
export AWS_REGION=ap-northeast-2
export CLUSTER=<cluster name> VPC_NAME=<Name tag of the cluster VPC> \
  SUBNET_NAMES=<private subnet Name tag 1>,<private subnet Name tag 2>
export RUN_ID=lab01  # 4-12 lowercase letters or digits
./demo.sh up "$RUN_ID"              # before the talk: node group, roles, bucket, three copies
./demo.sh watch "$RUN_ID"           # second terminal (export RUN_ID there too): live table
./demo.sh migrate-irsa "$RUN_ID"    # ServiceAccount annotation + rollout
./demo.sh migrate-podid "$RUN_ID"   # association + injection check + rollout
./demo.sh diff "$RUN_ID"            # compare injected variables, tokens, trust policies
./demo.sh revoke "$RUN_ID"          # remove the S3 permission from the node role
./demo.sh harden "$RUN_ID"          # (optional, ~15 min) roll the nodes to hop limit 1
./demo.sh restore "$RUN_ID"         # back to the start (rehearse again)
./demo.sh down "$RUN_ID"            # clean up
```

`page-up` を使うと、読み取り専用のライブページを視聴者と共有できます。経路は CloudFront → VPC オリジン → 内部 ALB → ダッシュボード Pod で、ALB のセキュリティグループは CloudFront VPC オリジンからのアクセスのみを許可します。ダッシュボード Pod には IAM ロールがなく、この namespace の Pod とログを読み取る Role のみがあります。また、デモノードのホップ制限は2であるため、NetworkPolicy によって IMDS と Pod Identity Agent へのアクセスを遮断します。この分離には VPC CNI のネットワークポリシー適用（`enableNetworkPolicy`）が必要で、`page-up` は最初にその設定を確認します。

スクリプトが作成するすべてのリソースには、名前または `LabRun` タグに実行 ID が含まれます。スクリプトはその名前またはタグに一致するリソースのみを変更または削除します。VPC、サブネット、アドオン、OIDC プロバイダーは作成せず、それらの存在を確認するだけです。セキュリティグループは、内部 ALB 用にオプションの `page-up` が作成するものだけです。[ハンズオンラボ](../labs/security/17-eks-workload-identity-migration-lab.md)では、コマンド、期待される出力、チェックポイントを含め、各手順を解説します。

### ソウルリージョンでの測定結果

2026年11月21日、`ap-northeast-2` の EKS 1.36 クラスターで、Pod 内に AWS CLI 2.35.11 を使用して2回リハーサルを行いました。最初のリハーサルでは Pod Identity の注入に失敗したため（下記参照）、スクリプトを修正しました。表には、修正済みスクリプトを使って最初から最後まで実行した2回目のリハーサルの結果を示します。`harden` の結果だけは1回目のリハーサルからのものです。

| 手順 | orders-legacy | orders-irsa | orders-podid | 所要時間 |
| --- | --- | --- | --- | --- |
| 開始時 | IMDS · ノードロール · 読み取り許可 | IMDS · ノードロール · 読み取り許可 | IMDS · ノードロール · 読み取り許可 | — |
| `migrate-irsa` | 変更なし | STS · IRSA ロール · 読み取り許可 | 変更なし | 6秒 |
| `migrate-podid` | 変更なし | 変更なし | Agent · Pod Identity ロール · 読み取り許可 | 11秒（アソシエーション作成後、注入が確認できるまでの5秒を含む） |
| `revoke` | ノードロール · **読み取り拒否** | 読み取り許可 | 読み取り許可 | 13秒後に拒否 |
| `harden`（オプション、1回目のリハーサル） | **認証情報なし**（IMDS の応答が遮断） | 読み取り許可 | 読み取り許可 | ノードのロールアウトに878秒 |

`diff` を実行すると、2つの方式の違いを確認できます。どちらのトークンも同じクラスター発行者が署名する ServiceAccount トークンですが、audience と受信側が異なります。

| 比較項目 | IRSA Pod | Pod Identity Pod |
| --- | --- | --- |
| 注入される変数 | `AWS_ROLE_ARN`、`AWS_WEB_IDENTITY_TOKEN_FILE`、`AWS_STS_REGIONAL_ENDPOINTS` | `AWS_CONTAINER_CREDENTIALS_FULL_URI`、`AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE`、`AWS_STS_REGIONAL_ENDPOINTS` |
| トークンの `aud` | `sts.amazonaws.com` | `pods.eks.amazonaws.com` |
| トークンの `sub` | `system:serviceaccount:wid-<RUN_ID>:orders-irsa` | `system:serviceaccount:wid-<RUN_ID>:orders-podid` |
| トークンの有効期間 | 86,400秒（24時間） | 約22～24時間（Webhook がジッターを加える。実測値は79,636秒と86,171秒） |
| ロールの信頼プリンシパル | `Federated`：クラスターの OIDC プロバイダー。条件は `aud` と `sub` | `Service`：`pods.eks.amazonaws.com`。リクエストタグ条件は3つ |

リハーサルでは、結果整合性に関する2つの影響が明らかになりました。まず、1回目のリハーサルでは、アソシエーションを作成した直後にロールアウトした Pod に Pod Identity の変数がなく、ノードロールを使い続けたため、ノードポリシーの削除後にその Pod もアクセスを拒否されました。そのため `migrate-podid` は、Deployment の Pod テンプレートを `kubectl create --dry-run=server` に渡してミューテーティング Webhook が注入する内容を確認し、その後にロールアウトするようになっています。2回目のリハーサルでは、アソシエーションの作成から5秒後に注入が確認できました。次に、1回目のリハーサルでは、`revoke` の後、旧方式の Pod は13秒以内にアクセスを拒否されましたが、その約4.5分後に許可された読み取りがさらに2回記録されました。その直後に確認した1分間の11回の読み取りは、すべて拒否されました。本番環境では、ノードポリシーの削除後に数分間は監視を続けてから判断してください。

## トラブルシューティング

- **ノードロールが使われている。** Pod が新しく作成されたものか、正しい ServiceAccount を参照しているか、IRSA アノテーションまたは正確なアソシエーションがあるかを確認してください。SDK のバージョン、デフォルトのプロバイダーチェーン、注入された変数名も確認します。
- **IRSA のトークン交換に失敗する。** トークンの発行者に対応する IAM プロバイダー、`aud`/`sub` の信頼条件、STS への到達性を確認してください。
- **Pod Identity の認証情報を取得できない。** 対象ノード上の Agent、EKS Auth への接続、ノード IAM 権限、アソシエーションの反映状況、ロールのリクエストタグに関する信頼条件を確認してください。アソシエーションの作成後、反映まで数秒かかる場合があります。
- **想定したロールで S3 にアクセスできない。** ID によるアクセス制御とリソースによるアクセス制御は別です。オブジェクト ARN、バケットポリシー、SCP（Service Control Policies）、アクセス許可境界、VPC エンドポイントポリシーを確認してください。AWS KMS（Key Management Service）キーで暗号化されたオブジェクト（SSE-KMS）については、キーに対する権限も確認してください。
