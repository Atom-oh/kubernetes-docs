# Podによるノード認証情報へのアクセスのブロックとセッションの失効

> **re:Invent 2026 シリーズ · 第28回**\
> **テスト環境**: ソウルリージョン、EKS 1.37、AMI `1.37.4-20261220` (arm64)、VPC CNI 1.23.3、EKS Pod Identity Agent アドオン 1.4.1\
> **測定日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

IMDS (`169.254.169.254`) に到達できる Pod は、ノード IAM ロールの一時認証情報を受け取ります。Pod Identity または IRSA を通じてアプリケーションに独自のロールを割り当てても、SDK がそのロールを優先して使うだけです。アクセス経路は別途遮断する必要があります。このドキュメントでは、自分のクラスターでの確認、ブロック、失効、復旧について説明します。

```mermaid
flowchart LR
  P[Regular Pod] -->|2 hops| N[Node network]
  H[hostNetwork Pod] -->|1 hop| N
  N --> I[IMDS 169.254.169.254]
  I --> R[Node role temporary credentials]
```

## 1. 確認

以下のコマンドは確認用の一時 Pod を作成しますが、設定は変更しません。ノードロールの ARN が返された場合は経路が開いており、`Unable to locate credentials` が返された場合は、そのノードでブロックされています。Pod が配置されたノードによって結果が異なることがあります。

```bash
kubectl run imds-check --rm -i --restart=Never --image=public.ecr.aws/aws-cli/aws-cli:2.35.11 \
  -- sts get-caller-identity --query Arn --output text
```

稼働中のノード**と今後作成されるノード**の `MetadataOptions` を確認してください。起動テンプレートと、Karpenter の `EC2NodeClass.spec.metadataOptions` を確認します。記事の[確認スクリプト](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/pod-node-credentials)では、`HttpTokens=required` かつ `HttpPutResponseHopLimit=1`（またはメタデータエンドポイントが無効）の場合に限り、ノードをブロック済みと判定します。値が欠けている場合は「不明」とします。ただし、起動テンプレートなしで作成された AL2023 マネージドノードグループは、文書化されたデフォルト値に基づいてブロック済みと判定します。

| ノードの作成方法 (AL2023) | デフォルトのホップ制限 | 根拠 |
|---|---|---|
| EKS API マネージドノードグループ (起動テンプレートなし、または値の指定なし) | 1 | 測定 (各方法につきノード1台) |
| eksctl マネージドノードグループ | 2 | 測定、eksctl のソース |
| カスタム AMI を使った起動テンプレート | 2 | AWS ドキュメント |
| Karpenter | 1 | Karpenter ドキュメント |
| EKS Auto Mode | 1 (変更不可) | AWS ドキュメント |

デフォルト値は作成方法や AMI によって異なるため、デフォルトに頼らず、起動テンプレートで両方の値を明示的に設定してください。

## 2. ブロック

### ホップ制限 1

```bash
aws ec2 modify-instance-metadata-options --instance-id <instance-id> \
  --http-tokens required --http-put-response-hop-limit 1
```

今後作成するノードについては、新しいバージョンの起動テンプレートに同じ値を設定し、`aws eks update-nodegroup-version` でノードを入れ替えます。起動テンプレートなしで作成したグループは、新しいグループに移行する必要があります。新しい eksctl グループでは、`disablePodIMDS: true` を設定してください。両方の値を**セットで**設定します。ホップ制限が制限するのは IMDSv2 トークンの応答です。テストでは、トークンなしの GET に対する応答 (401) は、ホップ制限 1 でも Pod に届きました。IMDSv1 を許可するノードでの動作は測定していません。ホップ制限では `hostNetwork` Pod をブロックできません。

| 設定 (IMDSv2 必須) | 通常の Pod | hostNetwork Pod |
|---|---|---|
| ホップ制限 2 | 30/30 で認証情報を取得 | 30/30 で認証情報を取得 |
| ホップ制限 1 | 15/15 で取得に失敗 | **15/15 で認証情報を取得 (ブロックされない)** |

変更前に、メタデータからリージョンまたは VPC ID を読み取るワークロードを確認してください。たとえば AWS Load Balancer Controller は、ホップ制限を 2 以上にするか、`--aws-region` と `--aws-vpc-id` を明示的に指定するよう求めます。

### NetworkPolicy は補助的な制御

```yaml
apiVersion: networking.k8s.aws/v1alpha1
kind: ClusterNetworkPolicy
metadata: {name: block-imds}
spec:
  tier: Admin
  priority: 10
  subject: {namespaces: {}}
  egress:
    - name: deny-imds
      action: Deny
      to:
        - networks: [169.254.169.254/32]
```

VPC CNI のネットワークポリシー機能を有効にする必要があります。また、`ClusterNetworkPolicy` には VPC CNI 1.21.1 以降が必要です。制限事項:

- デフォルトの `standard` モードでは、新規 Pod 20個中17個 (`ClusterNetworkPolicy` では18個) が、起動後約0.9秒間 IMDS に到達しました。`strict` モードは測定していません。
- ポリシー適用後も、すでに取得した認証情報は引き続き使用できました (S3 読み取り 135/135)。
- `169.254.0.0/16` 全体をブロックすると、`169.254.170.23` を使う Pod Identity も機能しなくなります (9/9 で失敗)。
- 標準の `NetworkPolicy` は名前空間単位で適用され、許可ルールは加算されます。

## 3. 失効: トークン発行時刻による拒否

経路をブロックしても、発行済みの認証情報は無効になりません。**最初にブロックしてから、失効させてください。** ブロックしなければ、IMDS は新しい認証情報を発行します (ホップ制限 2 では、6台中5台のノードで5分以内に再取得できました)。

> **影響**: このポリシーにより、そのロールを共有する**すべてのノード**の現在のセッションが中断されます。先にセクション4を確認し、承認済みのインシデント対応手順に従って実行してください。

```bash
cutoff=$(date -u +%Y-%m-%dT%H:%M:%SZ)
aws iam put-role-policy --role-name <node-role> --policy-name RevokeOlderSessions \
  --policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Deny","Action":"*","Resource":"*",
    "Condition":{"DateLessThan":{"aws:TokenIssueTime":"'$cutoff'"}}}]}'
```

IAM の反映には時間がかかるため、遮断はすぐには完了しません。2台のノードで12分間の観測を4回行った際の、最後に成功した呼び出しまでの時間:

| 呼び出し | 中央値 | 最大値 |
|---|---:|---:|
| EC2 describe | 34 s | 1 min 27 s |
| ECR login | 35 s | 4 min 37 s |
| S3 read | 9 min 41 s | 9 min 46 s |

S3 では拒否と成功が混在し、10分以降に成功はありませんでした。`AccessDenied` が1回出ただけで完了と判断せず、約20分間 CloudTrail を監視してください。S3 オブジェクトの読み取りは、データイベントが有効な場合にのみ表示されます。次の点には個別に対処してください。

- 拒否ポリシーでは `sts:GetCallerIdentity` をブロックできません。また、EKS はこの呼び出しでノードを認証します。そのため、認証情報の有効期限が切れるまでクラスター API へのアクセスが残る可能性があります (ドキュメントからの推測であり、測定はしていません)。コントロールプレーンの監査ログを確認してください。監査ログはデフォルトで無効であり、事前に有効にしている場合にのみ利用できます。
- 影響を受けた Pod が使用した IRSA または Pod Identity のロールのセッションを失効させてください。盗まれたノード認証情報、またはそれらの Pod ロールを使って引き受けた他のロールのセッションは、それぞれのロールで個別に失効させる必要があります。
- 古い認証情報と、それを使って取得した ECR のログイン情報 (12時間) の有効期限が切れてから、ポリシーを削除してください。

## 4. 失効後に正常なノードで発生する障害と復旧

ノードは `Ready` のままですが、新しい Pod の起動時に障害が現れます (各条件につき、1台または2台のノードで1回観測)。

| 機能 | 症状 | 変更していないノードでの復旧 |
|---|---|---|
| 新しい Pod IP | `failed to assign an IP address to container` | 約22分 |
| Pod Identity | 認証情報の取得に失敗 | 約60分 |
| イメージのプル | `403` | 4 h 18 min (同じイメージ。失効前にプルしていなかった別のリポジトリのイメージも、観測終了時点の4 h 22 minで依然 `403`) |
| ノードロールを使うアプリ | 拒否 | 観測終了時点 (4 h 22 min) までに復旧せず |

kubelet とエージェントはキャッシュ済みの認証情報を使い続けます。**ノードを再起動すると (2台で1～3分)、または新しいノードを追加すると、すぐに復旧しました。** 同じインスタンスプロファイルを再アタッチしても効果はなく、システム Pod を再起動すると状況は悪化しました。`imagePullPolicy: Always` が設定されたエージェントは `ImagePullBackOff` になりました。

## 5. 対応の順序

```mermaid
flowchart TD
  A[1. Hop limit 1 on all nodes + isolate the Pod] --> B[2. Deny by issue time, watch CloudTrail and audit logs]
  B --> C[3. Preserve nodes under investigation, replace with the new template]
  C --> D[4. Move app permissions from the node role to IRSA or Pod Identity]
```

ノードグループごとにロールを分けると、失効による影響範囲を限定できます。権限の移行については、[EKS ワークロード ID の移行](./17-eks-workload-identity-migration.md)を参照してください。GuardDuty のインスタンス認証情報の持ち出しに関する検出結果が対象とするのは、AWS 外または別アカウントからの利用であり、同じノード上の Pod による利用ではありません。

## 6. 制限事項

未検証の項目: IMDSv1 を許可するノード、失効後のクラスター API ログイン、既存の eksctl ノードグループの変更、他のリージョンやバージョン、大規模クラスター。GuardDuty の検出、`strict` モード、およびカスタム AMI、Karpenter、Auto Mode のデフォルト値は、ドキュメントに基づく情報です。テストには独自のクラスターと偽のデータを使用し、認証情報をノードの外に持ち出すことはありませんでした。

## 参考資料

- [Pod によって持ち出されたノード権限のブロックと失効 (韓国語)](https://blog.atomai.click/pod-node-credentials/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/pod-node-credentials)
- [EC2 インスタンスのメタデータオプション](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html)
- [EKS の ID とアクセスに関するベストプラクティス](https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html)
- [VPC CNI ネットワークポリシー](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [IAM ロールの一時認証情報を失効させる](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html)

[クイズ](../quizzes/security/30-node-credential-exposure-response-quiz.md)
