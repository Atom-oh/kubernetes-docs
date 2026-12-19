# EKS Pod Identity

> **最終更新日**: 2026年12月7日

このページは、[Amazon EKS Security](./05-eks-security.md) の「EKS Pod Identity」セクションを詳しく切り出したものです。Pod Identity Agent と認証情報のフロー、ロールの信頼関係とアソシエーションの準備、クロスアカウントおよびキャッシュに関する考慮事項を確認するためのセットアップ資料です。IRSA との比較、本番環境での移行順序、ライブデモについてはワークブック [Migrate EKS node IAM permissions to IRSA and Pod Identity](../security/17-eks-workload-identity-migration.md) を参照してください。このページでは要点のみをまとめ、ワークブックへのリンクを掲載します。

## 目次

1. [Pod Identity が提供するもの](#what-pod-identity-provides)
2. [IRSA との比較](#comparison-with-irsa)
3. [Agent と認証情報のフロー](#agent-and-credential-flow)
4. [ロールとアソシエーションの準備](#prepared-role-and-association)
5. [クロスアカウントとキャッシュに関する考慮事項](#cross-account-and-cache-considerations)
6. [IRSA から Pod Identity への移行手順](#irsa-to-pod-identity-migration-procedure)

## Pod Identity が提供するもの

EKS Pod Identity は、SDK のコンテナ認証情報プロバイダーと EKS Auth を通じて、一時的な AWS 認証情報を提供します。Pod Identity アソシエーションは、クラスター／namespace／ServiceAccount と IAM ロールの対応付けです。ServiceAccount を作成するものでも、Kubernetes RBAC 権限を付与するものでもありません。

### 2026年12月の更新: Agent とワークロードのアイデンティティ（プレビュー）

2026年12月1日、[Amazon EKS は AWS IAM による Agent とワークロードのアイデンティティのサポートをプレビューとして発表しました](https://aws.amazon.com/about-aws/whats-new/2026/12/eks-supports-iam-for-agents-preview/)。EKS Pod Identity を基盤として、各 Agent またはワークロードに検証可能な独自のアイデンティティが付与されます。このアイデンティティは、どの IAM ロールを使用するかにかかわらずワークロードとともに維持され、AWS 内外でワークロード単位の権限付与と単一アイデンティティによる監査を可能にします。このページのロールベースのモデルに変更はありません。プレビューでは、その上にアイデンティティのレイヤーが追加されます。導入前に、[ワークブックの2026年12月の更新](../security/17-eks-workload-identity-migration.md)を確認し、EKS ドキュメントで対象範囲とリージョンのサポート状況を検証してください。

## IRSA との比較

2つの仕組みの違い（クラスターごとのセットアップ、信頼ポリシー、スケール上限、クロスアカウント、職務分離）については、ワークブックの[IRSA と Pod Identity の比較](../security/17-eks-workload-identity-migration.md#irsa-and-pod-identity-compared)表を参照してください。このページのセットアップ例を読む際は、以下の違いを念頭に置いてください。

- **信頼とバインド**: IRSA は発行者／サブジェクト／オーディエンスの信頼条件を持つ IAM OIDC プロバイダーを使用します。Pod Identity は `pods.eks.amazonaws.com` のロール信頼関係と EKS API アソシエーションを使用します。
- **認証情報の経路**: IRSA では SDK がウェブアイデンティティトークンを STS と交換します（[IRSA の仕組み](../security/17-eks-workload-identity-migration.md#irsa-flow)）。Pod Identity では SDK がノード Agent のコンテナ認証情報エンドポイントを呼び出し、Agent が EKS Auth から認証情報を取得します（[EKS Pod Identity の仕組み](../security/17-eks-workload-identity-migration.md#pod-identity-flow)）。
- **セッションタグ**: Pod Identity の Kubernetes セッションタグはデフォルトで有効ですが、意図的に無効にできます。セッションタグは引き受けたロールのセッションを識別するものであり、アプリケーションが作成するすべての AWS リソースに自動的にタグを付けるものではありません。

セットアップが簡単になっても、IAM、ネットワーク、SDK、アプリケーションの検証が不要になるわけではありません。

## Agent と認証情報のフロー

<!-- Diagram repair pending: SDK calls container credential endpoint; agent calls EKS Auth AssumeRoleForPodIdentity, not STS directly or arbitrary request interception.
![Architecture diagram of the six-step EKS Pod Identity flow in which a pod's credential request is intercepted by the node's Pod Identity Agent DaemonSet, the agent checks the Pod Identity Association that maps the service account to an IAM role, calls AssumeRoleForPodIdentity to obtain temporary credentials from AWS STS, and delivers them back to the pod.](../.gitbook/assets/en-eks-05-eks-security-4.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-4.html)
-->

アソシエーションに関連付けられた新規作成 Pod に対して、EKS はオーディエンスが pods.eks.amazonaws.com のトークン、トークンファイルの環境変数、コンテナ認証情報 URI を注入します。SDK は Agent のエンドポイント（通常は 169.254.170.23/v1/credentials）を呼び出します。Agent は **EKS Auth の AssumeRoleForPodIdentity** を呼び出し、返された認証情報を SDK が利用できるようにします。これはアプリケーションのすべてのリクエストを透過的に横取りするものではなく、アプリケーションは引き続き自身の認証情報を使って AWS サービスを直接呼び出します。手順ごとのフロー図は、[EKS Pod Identity の仕組み](../security/17-eks-workload-identity-migration.md#pod-identity-flow)を参照してください。

標準的なサポート対象の EC2 ノードでは、Pod Identity Agent アドオン／DaemonSet を使用します。Auto Mode では、この機能がマネージドノードの一部として提供されます。Hybrid Nodes では、ドキュメントに記載された OS、Agent、ノード認証情報の設定（ノードの `nodeadm` 設定で `spec.hybrid.enableCredentialsFile: true`、Agent アドオンで `daemonsets.hybrid.create` を設定し、Bottlerocket では別の設定を使用します。[Hybrid Nodes のアドオン配置と Pod Identity](../eks-hybrid-nodes/04-node-bootstrap.md#add-on-placement-and-pod-identity)を参照）でサポートされます。標準的な EC2 Agent の設定をそのまま流用しないでください。EKS Fargate はこの Pod Identity Agent 経路をサポートしておらず、Windows ノード、Outposts、EKS Anywhere も同様です。実際のコンピューティング環境のサポート状況と、ノードの EKS Auth 権限／ネットワークアクセスを確認してください。

## ロールとアソシエーションの準備

標準的なマネージド Agent のインストールでは、担当者を通じて、実際のクラスターのバージョンと互換性のあるアドオンカタログを確認してください。古い v1.0.0 ビルドをハードコードしたり、Auto Mode や別の管理者が管理している環境に Agent を重複してインストールしたりしないでください。

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the existing cluster}"
: "${AWS_REGION:?Set its Region}"
EKS_VERSION=$(aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query cluster.version --output text)
aws eks describe-addon-versions --addon-name eks-pod-identity-agent \
  --kubernetes-version "$EKS_VERSION" --region "$AWS_REGION" --output json
```

[IRSA の例で使われている、範囲を限定した S3 読み取りポリシー](./05-eks-security-irsa-oidc.md#a-scoped-irsa-example)を設定した同一アカウント内の IAM ロールと、以下の信頼関係を準備してください。アカウントとクラスターの値は、まとめて置き換えてください。この例は、デフォルトのセッションタグに依存します。タグを無効にする場合は、これらの条件を見直す必要があります。呼び出し元には、適切なアソシエーション権限と、対象ロールに対する iam:PassRole 権限が必要です。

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

以下の新規アソシエーションの例は、既存のアソシエーションを上書きしないようにします。IAM ロールの作成、Agent のインストール、Kubernetes アカウントの作成は行いません。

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

アソシエーションが反映された後、ServiceAccount と、新たに作成する実行時間を制限したテスト Job を作成してください。IAM ロールの信頼関係、namespace、アカウント名、バケットのプレフィックスは一致している必要があります。アソシエーションが作成される前に作成された Pod には、注入された設定を反映させるため、再作成が必要な場合があります。実際に選択されたプロバイダーと代表的な権限を確認してください。認証情報ファイルやトークンファイルを表示しないでください。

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

![2つのnamespaceでそれぞれServiceAccountを独自のIAMロールに関連付け、両方のnamespaceのPodが、共有のPod Identity AgentとPod Identity Serviceから認証情報を取得してからAWSサービスにアクセスする様子を示すアーキテクチャ図。](../.gitbook/assets/en-eks-05-eks-security-5.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-5.html)

## クロスアカウントとキャッシュに関する考慮事項

アソシエーションに使用するロールは、EKS クラスターと同じアカウントに存在する必要があります。オプションで指定するターゲット IAM ロールは別のアカウントに置くことができます。Pod Identity は同一アカウントのロールからそのターゲットロールへロールを連鎖させます。その場合、信頼関係と AssumeRole 権限の両方を設定してください。これは、任意の別アカウントのロールをアソシエーションロールとして直接指定できるという意味ではありません。

現行のターゲットロールガイドでは、ターゲットロールがない場合の認証情報のキャッシュ期間は6時間、ターゲットロールがある場合は59分とされています。アソシエーションを変更しても、そのキャッシュはリセットされません。Pod を再作成すると、新しい設定をより早く取得できます。アプリケーションで実際にどのように更新／失効が行われるかを確認してください。新しいアソシエーションのセッションポリシーオプションを使用するには、セッションタグが無効である必要があります。また、ターゲットロールが設定されている場合は、そのロールを制約します。これらのタグを必須とする信頼条件と、確認せずに組み合わせないでください。

## IRSA から Pod Identity への移行手順

手順の順序とカナリア用コマンドについては、ワークブックの[本番クラスターでの移行順序](../security/17-eks-workload-identity-migration.md#migration-order-for-production-clusters)に従ってください。また、1つのアプリの3つのレプリカを移行する際の実測値については、[ライブデモ](../security/17-eks-workload-identity-migration.md#live-demo)を参照してください。このページでは、移行前に確認すべきポイントのみを取り上げます。

移行の準備をする前に、既存の IRSA 信頼関係と ServiceAccount の設定を維持してください。ロールの信頼関係を Pod Identity サービスプリンシパルだけに置き換えると、認証情報の更新時に既存の利用者が影響を受ける可能性があります。以下のコマンドは設定のみを記録します。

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

- まず、実際のコンピューティング環境がサポート対象であること、互換性のある SDK／コンテナ認証情報プロバイダー、Pod Identity Agent または組み込み機能、準備した IAM ロールの権限を確認してください。
- 確認済みの Pod Identity 信頼ステートメントを、管理者を通じて既存の信頼ポリシーに統合してください。すべての利用者の移行が完了するまでは、IRSA の発行者、サブジェクト、オーディエンスの条件と、無関係な有効なステートメントを維持してください。
- 1つの ServiceAccount に IRSA アノテーションとアソシエーションの両方が設定されている場合、EKS が注入するのは **新しい Pod** に対する Pod Identity の環境変数のみであり、IRSA の環境変数は注入されません。実行中の Pod は再作成されるまで IRSA の環境変数を保持するため、制御されたロールアウトで切り替え、使用しなくなったアノテーションはその後に削除してください。本番の ServiceAccount にアソシエーションを設定すると、それを使用するすべての新しい Pod が切り替わるため、まず別の ServiceAccount を使ったカナリアで検証してください。それまでは、本番の IRSA アノテーションを削除したり、本番 Deployment を再起動したりしないでください。
- `get-caller-identity` が成功し、同じ IAM ロールが表示されただけでは、IRSA と Pod Identity の違いを判別できません。トークンやシークレット値を表示せずに、新しい Pod に注入された環境変数名と、意図した AWS アクセスを確認してください。また、明示的な認証情報など、SDK のプロバイダーチェーンで優先順位が高いプロバイダーが引き続き使用されていないことを確認してください。
- ワークロード設定を元に戻すための、テスト済みの手順を用意してください。残っているすべての利用者を洗い出し、移行が完了したことを確認してから、古い IRSA 信頼関係を削除してください。

## 参考資料

- [EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- [Pod Identity の仕組み](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-how-it-works.html)
- [Hybrid のアドオンと Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html)
- [Migrate EKS node IAM permissions to IRSA and Pod Identity](../security/17-eks-workload-identity-migration.md)

## 次のステップ

- 前へ: [IRSA と OIDC プロバイダー](./05-eks-security-irsa-oidc.md)
- 次へ: [Amazon EKS Security - クラスターエンドポイントのアクセス制御](./05-eks-security.md#cluster-endpoint-access-control)
- 関連資料: [EKS クラスターアクセス認証: IAM と Access Entries](./05-eks-security-cluster-access.md)
- 概要に戻る: [Amazon EKS Security](./05-eks-security.md)

## クイズ

この章で学んだことを確認するには、[トピック別クイズ](../quizzes/eks/05-eks-security-pod-identity-quiz.md)に挑戦してください。
