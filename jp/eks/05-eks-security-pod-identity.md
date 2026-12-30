# EKS Pod Identity

> **最終更新日**: 2026年12月7日

このページは、[Amazon EKS Security](./05-eks-security.md) の「EKS Pod Identity」セクションを詳しく分割したものです。Pod Identity Agent と認証情報のフロー、ロールの信頼関係と関連付けの準備、クロスアカウントおよびキャッシュに関する考慮事項を設定する際の参考資料です。IRSA との比較、本番環境での移行順序、ライブデモについては、ワークブック [Migrate EKS node IAM permissions to IRSA and Pod Identity](../security/17-eks-workload-identity-migration.md) を参照してください。そのため、このページでは概要を示し、ワークブックへのリンクを掲載しています。

## 目次

1. [Pod Identity が提供するもの](#what-pod-identity-provides)
2. [IRSA との比較](#comparison-with-irsa)
3. [Agent と認証情報のフロー](#agent-and-credential-flow)
4. [ロールと関連付けの準備](#prepared-role-and-association)
5. [クロスアカウントとキャッシュに関する考慮事項](#cross-account-and-cache-considerations)
6. [IRSA から Pod Identity への移行手順](#irsa-to-pod-identity-migration-procedure)

## Pod Identity が提供するもの

EKS Pod Identity は、SDK のコンテナ認証情報プロバイダーと EKS Auth を通じて、一時的な AWS 認証情報を提供します。Pod Identity の関連付けは、クラスター／namespace／ServiceAccount と IAM ロールの対応付けです。ServiceAccount を作成するものではなく、Kubernetes RBAC 権限を付与するものでもありません。

### 2026年12月の更新: Agent とワークロードのアイデンティティ（プレビュー）

2026年12月1日、[Amazon EKS は AWS IAM による agent とワークロードのアイデンティティ対応をプレビュー版として発表しました](https://aws.amazon.com/about-aws/whats-new/2026/12/eks-supports-iam-for-agents-preview/)。EKS Pod Identity を基盤として、各 agent またはワークロードに検証可能な独自のアイデンティティを付与します。このアイデンティティは、ワークロードがどの IAM ロールを使用するかにかかわらずワークロードに紐づくため、ワークロード単位の許可と、AWS の内外における単一アイデンティティでの監査が可能になります。このページのロールベースのモデルに変更はなく、プレビューではその上にアイデンティティのレイヤーが追加されます。[ワークブックの2026年12月の更新](../security/17-eks-workload-identity-migration.md)を参照し、プレビュー機能を採用する前に、EKS のドキュメントで対象範囲とリージョンの対応状況を確認してください。発行、ポリシー、取り消しについては、[EKS Workload Identity](../security/22-eks-workload-identity-for-agents.md) で説明しています。

## IRSA との比較

2つの仕組みの違い（クラスターごとの設定、信頼ポリシー、スケールの上限、クロスアカウント、職務分掌）については、ワークブックの[IRSA と Pod Identity の比較](../security/17-eks-workload-identity-migration.md#irsa-and-pod-identity-compared)表を参照してください。このページの設定例を読む際は、次の違いに留意してください。

- **信頼と紐付け**: IRSA は、発行者／サブジェクト／オーディエンスの信頼条件を持つ IAM OIDC プロバイダーを使用します。Pod Identity は、`pods.eks.amazonaws.com` のロール信頼関係と EKS API の関連付けを使用します。
- **認証情報の経路**: IRSA では、SDK がウェブアイデンティティトークンを STS と交換します（[IRSA の仕組み](../security/17-eks-workload-identity-migration.md#irsa-flow)）。Pod Identity では、SDK がノード Agent のコンテナ認証情報エンドポイントを呼び出し、そこから EKS Auth が認証情報を取得します（[EKS Pod Identity の仕組み](../security/17-eks-workload-identity-migration.md#pod-identity-flow)）。
- **セッションタグ**: Pod Identity の Kubernetes セッションタグはデフォルトで有効になっており、意図的に無効化することもできます。セッションタグは、引き受けたロールのセッションを識別するもので、アプリケーションが作成するすべての AWS リソースに自動的にタグ付けするものではありません。

設定が簡単でも、IAM、ネットワーク、SDK、アプリケーションの検証が不要になるわけではありません。

## Agent と認証情報のフロー

<!-- Diagram repair pending: SDK calls container credential endpoint; agent calls EKS Auth AssumeRoleForPodIdentity, not STS directly or arbitrary request interception.
![Architecture diagram of the six-step EKS Pod Identity flow in which a pod's credential request is intercepted by the node's Pod Identity Agent DaemonSet, the agent checks the Pod Identity Association that maps the service account to an IAM role, calls AssumeRoleForPodIdentity to obtain temporary credentials from AWS STS, and delivers them back to the pod.](../.gitbook/assets/en-eks-05-eks-security-4.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-4.html)
-->

関連付けが設定された新しい Pod が作成されると、EKS はオーディエンスが pods.eks.amazonaws.com のトークン、トークンファイルの環境変数、コンテナ認証情報 URI を注入します。SDK は Agent のエンドポイント（一般的には 169.254.170.23/v1/credentials）を呼び出します。Agent は **EKS Auth の AssumeRoleForPodIdentity** を呼び出し、返された認証情報を SDK が利用できるようにします。これは、すべてのアプリケーションリクエストを透過的に横取りする仕組みではありません。アプリケーションは引き続き、自身の認証情報を使って AWS サービスを直接呼び出します。手順ごとのフロー図は、[EKS Pod Identity の仕組み](../security/17-eks-workload-identity-migration.md#pod-identity-flow)を参照してください。

標準の対応 EC2 ノードでは、Pod Identity Agent アドオン／DaemonSet を使用します。Auto Mode では、この機能が管理対象ノードの一部として提供されます。Hybrid Nodes では、ドキュメントに記載された OS、Agent、ノード認証情報の設定（ノードの `nodeadm` 設定にある `spec.hybrid.enableCredentialsFile: true` と、Agent アドオンの `daemonsets.hybrid.create`。Bottlerocket には別個の設定があります。[Hybrid Nodes のアドオン配置と Pod Identity](../eks-hybrid-nodes/04-node-bootstrap.md#add-on-placement-and-pod-identity)を参照）を使用して対応します。標準の EC2 Agent 設定をそのまま使い回さないでください。EKS Fargate はこの Pod Identity Agent 経路に対応しておらず、Windows ノード、Outposts、EKS Anywhere も対応していません。実際のコンピューティング環境の対応状況と、ノードの EKS Auth 権限／ネットワークアクセスを確認してください。

## ロールと関連付けの準備

標準的な管理対象 Agent のインストールでは、クラスターの実際のバージョンと互換性のあるアドオンカタログを、管理者に確認してください。古い v1.0.0 ビルドをハードコードしたり、Auto Mode や別の管理者が所有する環境に Agent を重複してインストールしたりしないでください。

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the existing cluster}"
: "${AWS_REGION:?Set its Region}"
EKS_VERSION=$(aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query cluster.version --output text)
aws eks describe-addon-versions --addon-name eks-pod-identity-agent \
  --kubernetes-version "$EKS_VERSION" --region "$AWS_REGION" --output json
```

[IRSA の例にある S3 読み取り範囲を限定したポリシー](./05-eks-security-irsa-oidc.md#a-scoped-irsa-example)と、この信頼関係を使って、同一アカウント内の IAM ロールを準備してください。アカウントとクラスターの値は、必ず一緒に置き換えてください。この例は、デフォルトのセッションタグを使用します。タグを無効にする場合は、これらの条件を見直す必要があります。呼び出し元には、適切な関連付けの権限と、対象ロールに対する iam:PassRole が必要です。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "pods.eks.amazonaws.com"
      },
      "Action": [
        "sts:AssumeRole",
        "sts:TagSession"
      ],
      "Condition": {
        "StringEquals": {
          "aws:RequestTag/eks-cluster-arn": "arn:aws:eks:us-west-2:111122223333:cluster/my-cluster",
          "aws:RequestTag/kubernetes-namespace": "security-demo",
          "aws:RequestTag/kubernetes-service-account": "podid-reader"
        }
      }
    }
  ]
}
```

次の新規関連付けの例では、既存の関連付けを上書きしないようにしています。IAM ロールの作成、Agent のインストール、Kubernetes アカウントの作成は行いません。

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the verified cluster}"
: "${AWS_REGION:?Set its Region}"
: "${POD_ID_ROLE_ARN:?Set the prepared same-account role matching the trust example}"
aws eks list-pod-identity-associations --cluster-name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --namespace security-demo --service-account podid-reader --output json > podid-associations-before.json
python3 - <<'PY'
import json
with open("podid-associations-before.json") as stream:
    existing = json.load(stream)["associations"]
if existing:
    raise SystemExit("Association exists; review its owner/configuration before changing it")
PY
aws eks create-pod-identity-association --cluster-name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --namespace security-demo --service-account podid-reader --role-arn "$POD_ID_ROLE_ARN"
```

関連付けが反映されたら、ServiceAccount と、実行時間を制限した新しいテスト用 Job を作成してください。IAM ロールの信頼関係、namespace、アカウント名、バケットのプレフィックスが一致している必要があります。関連付けの作成前に作られた Pod には、注入された設定を受け取らせるため、再作成が必要な場合があります。実際に選択されたプロバイダーと代表的な権限を確認してください。認証情報／トークンのファイルを出力しないでください。

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: podid-reader
  namespace: security-demo
---
apiVersion: batch/v1
kind: Job
metadata:
  name: podid-read-check
  namespace: security-demo
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      serviceAccountName: podid-reader
      restartPolicy: Never
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        runAsGroup: 1000
        fsGroup: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
      - name: reader
        image: public.ecr.aws/aws-cli/aws-cli:2.36.43
        command:
        - aws
        args:
        - s3api
        - list-objects-v2
        - --bucket
        - replace-with-owned-security-bucket
        - --prefix
        - security-demo/
        - --max-items
        - '5'
        env:
        - name: AWS_REGION
          value: us-west-2
        - name: AWS_EC2_METADATA_DISABLED
          value: 'true'
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop:
            - ALL
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 256Mi
        volumeMounts:
        - name: private-home
          mountPath: /root
        - name: tmp
          mountPath: /tmp
      volumes:
      - name: private-home
        emptyDir: {}
      - name: tmp
        emptyDir: {}
      nodeSelector:
        kubernetes.io/os: linux
```

![2つの namespace が、それぞれの ServiceAccount を専用の IAM ロールに関連付ける構成図。両方の namespace の Pod は、共用の Pod Identity Agent と Pod Identity Service に認証情報を要求してから、AWS サービスにアクセスします。](../.gitbook/assets/en-eks-05-eks-security-5.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-5.html)

## クロスアカウントとキャッシュに関する考慮事項

関連付けに使用するロールは、EKS クラスターと同じアカウントに置く必要があります。オプションのターゲット IAM ロールは別のアカウントに置くことができます。Pod Identity は同一アカウント内のロールからそのターゲットへロールを引き継ぐため、両方の信頼関係と AssumeRole 権限を設定します。任意の別アカウントのロールを関連付けロールとして直接指定できるという意味ではありません。

現在のターゲットロールのガイドでは、ターゲットロールがない場合のキャッシュ済み認証情報の有効期間は6時間、ターゲットロールがある場合は59分とされています。関連付けを変更しても、そのキャッシュはリセットされません。Pod を再作成すれば、より早く新しい設定を取得できます。アプリケーションで実際の更新／取り消しの挙動を確認してください。新しい関連付けのセッションポリシーオプションを使用するには、セッションタグを無効にする必要があります。また、ターゲットロールを設定した場合は、そのロールに制約が適用されます。これらのタグを必須とする信頼条件と、確認せずに併用しないでください。

## IRSA から Pod Identity への移行手順

手順ごとの順序とカナリア用コマンドについては、ワークブックの[本番クラスターの移行順序](../security/17-eks-workload-identity-migration.md#migration-order-for-production-clusters)に従ってください。1つのアプリの3つのコピーを測定しながら移行する方法については、ワークブックの[ライブデモ](../security/17-eks-workload-identity-migration.md#live-demo)を参照してください。このページでは、移行前に確認すべき点のみを取り上げます。

移行の準備を始める前に、既存の IRSA の信頼関係と ServiceAccount の設定を保持してください。ロールの信頼関係を Pod Identity のサービスプリンシパルだけに置き換えると、認証情報の更新時に既存の利用者に影響することがあります。次のコマンドは設定を記録するだけです。

```bash
set -euo pipefail
: "${IRSA_ROLE_NAME:?Set the existing role whose trust must be preserved}"
: "${WORKLOAD_NAMESPACE:?Set the workload namespace}"
: "${SERVICE_ACCOUNT:?Set the existing application ServiceAccount}"
aws iam get-role --role-name "$IRSA_ROLE_NAME" \
  --query Role.AssumeRolePolicyDocument --output json > irsa-trust-before.json
kubectl -n "$WORKLOAD_NAMESPACE" get serviceaccount "$SERVICE_ACCOUNT" \
  -o yaml > irsa-serviceaccount-before.yaml
```

- まず、実際のコンピューティング環境の対応状況、互換性のある SDK／コンテナ認証情報プロバイダー、Pod Identity Agent または組み込み機能、準備した IAM ロールの権限を確認してください。
- レビュー済みの Pod Identity の信頼ステートメントを、管理者を通じて既存の信頼ポリシーに統合してください。すべての利用者の移行が完了するまで、IRSA の発行者、サブジェクト、オーディエンスの条件と、無関係でも有効なステートメントは残してください。
- 1つの ServiceAccount に IRSA アノテーションと関連付けの両方が設定されている場合、EKS が新しい Pod に注入するのは Pod Identity の変数のみで、IRSA の変数は注入されません。実行中の Pod には再作成されるまで IRSA の変数が残るため、管理されたロールアウトで切り替え、使用されなくなったアノテーションはその後に削除してください。本番環境の ServiceAccount に関連付けを設定すると、それを使用するすべての新しい Pod が切り替わるため、まず別の ServiceAccount を使ったカナリアで検証してください。その前に本番環境の IRSA アノテーションを削除したり、本番 Deployment を再起動したりしないでください。
- 同じ IAM ロールを示す `get-caller-identity` の成功だけでは、IRSA と Pod Identity を区別できません。トークンやシークレット値を出力せずに、新しい Pod に注入された環境変数名と意図した AWS アクセスを確認してください。また、明示的な認証情報など、SDK のチェーン内で先に評価されるプロバイダーが引き続き使用されていないことを確認してください。
- ワークロード設定を元に戻す手段をテストしておいてください。残っているすべての利用者を洗い出し、移行が完了したことを確認してから、古い IRSA の信頼関係を削除してください。

## 参考資料

- [EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- [Pod Identity の仕組み](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-how-it-works.html)
- [Hybrid のアドオンと Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html)
- [EKS ノードの IAM 権限を IRSA と Pod Identity に移行する](../security/17-eks-workload-identity-migration.md)

## 次のステップ

- 前へ: [IRSA と OIDC Provider](./05-eks-security-irsa-oidc.md)
- 次へ: [Amazon EKS Security - クラスターエンドポイントのアクセス制御](./05-eks-security.md#cluster-endpoint-access-control)
- 関連: [EKS クラスターアクセス認証: IAM と Access Entries](./05-eks-security-cluster-access.md)
- 概要に戻る: [Amazon EKS Security](./05-eks-security.md)

## クイズ

この章で学んだことを確認するには、[トピック別クイズ](../quizzes/eks/05-eks-security-pod-identity-quiz.md)に挑戦してください。
