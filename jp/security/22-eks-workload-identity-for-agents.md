# EKS ワークロードアイデンティティ：発行、アクセス制御、外部 API 認証

> **re:Invent 2026 シリーズ · 第 6 部、第 7 部**\
> **ステータス**：IAM エージェントとワークロードアイデンティティ（EKS ドキュメントにおけるエージェント向け IAM）は、2026 年 12 月時点で**プレビュー**です\
> **最終更新日**：2026年12月28日

多数の Pod が 1 つの IAM ロールを共有している場合、ロールだけでは呼び出し元を識別できません。ワークロードアイデンティティは、ロールセッションに [SPIFFE](https://spiffe.io/) 形式の名前を追加し、同じ名前で AWS 外部の API に対しても認証できるようにします。このページでは、AWS の公開ドキュメントに基づいて、発行、ポリシー、ログ記録、トークン検証、失効をまとめます。プレビューに関する測定値は含まれていません。適用する前に、リンク先のドキュメントを確認してください。

## 1. ロールとアイデンティティの役割分担

| 質問 | 回答するもの |
|---|---|
| ワークロードが AWS でできることは**何か** | IAM ロール（[EKS Pod Identity](../eks/05-eks-security-pod-identity.md) または [IRSA](../eks/05-eks-security-irsa-oidc.md)） |
| それを実行しているワークロードは**誰か** | ワークロードアイデンティティ（SPIFFE ID） |

アイデンティティを有効にしても、既存の Pod Identity アソシエーションがこれまでどおり AWS 認証情報を提供します。AWS 内では、`kubernetes-namespace` や `kubernetes-pod-name` などの[セッションタグ](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-abac.html)が、すでに `aws:PrincipalTag/…` を通じて機能します。アイデンティティによって追加されるのは、AWS 内外の両方で使われる 1 つの名前です。

| リソース | 役割 |
|---|---|
| provider | 発行者および信頼境界。名前の先頭にある信頼ドメインを決定する |
| template | 検証済みの事実から名前を組み立てるルール |
| attestation policy | どの AWS サービスが、どの事実を保証できるかを定義する。これがなければ何も発行されない |

## 2. 発行シーケンス

```mermaid
sequenceDiagram
    participant Pod
    participant EKS
    participant STS
    participant Agent as Pod Identity Agent
    participant S as AWS service / external API
    EKS->>EKS: verify ServiceAccount token, collect Pod facts
    EKS->>STS: facts + template
    STS->>STS: evaluate attestation policy, build name
    STS-->>EKS: role session carrying the name
    EKS-->>Agent: credentials
    Agent-->>Pod: used by the SDK unchanged
    Pod->>S: call (SigV4 or JWT-SVID / X.509-SVID)
```

EKS は、クラスター名と ARN、namespace、ServiceAccount、Pod 名と UID、ノード名を検証します。コンテナイメージは含まれないため、特定のイメージだけにアイデンティティを発行することはできません。

### 名前の粒度

EKS コンソールでのデフォルトのテンプレートパスは ServiceAccount 単位です。

```text
{aws:RequestedRegion}/eks/{ClusterName}/ns/{Namespace}/sa/{ServiceAccount}
```

同じ ServiceAccount の Pod には同じアイデンティティが付与されるため、ワークロードごとに固有の ServiceAccount を割り当ててください。Pod 名、UID、またはノードで分けるには、IAM コンソール、CLI、または CloudFormation を使って、`{aws:WorkloadAttestation/aws/eks/PodName}` などのキーを含むカスタムテンプレートを作成します。Deployment の Pod は置き換え時に名前と UID が変わるため、特定の Pod を列挙するポリシーは機能しなくなります。そのため、Pod **名**を使うテンプレートは、名前が維持される StatefulSet に適しています（再作成時には UID は変わります）。組織全体で共有する provider では、[パスの先頭にアカウントが追加されます](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-templates.html)。名前にアカウント、Region、またはクラスターが含まれていないと、異なるワークロードが同じ名前とその権限を共有します。作成後にテンプレートパスを変更することはできません。

信頼ドメインは provider の作成時に設定され（デフォルト値または入力した値）、[変更できません](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-manage-providers.html#wi-mp-scheme-domain)。EKS の例と IAM の導入ガイドの例では値が異なるため、ポリシーでは自分の provider の `WorkloadIdentityDomain` を使用してください。

```bash
aws iam get-workload-identity-provider \
  --workload-identity-provider-arn arn:aws:iam::111122223333:workload-identity-provider/payments-prod
```

## 3. リソースポリシーでワークロードを選択する

| 条件キー | 値 |
|---|---|
| `aws:OriginIdentity/Subject` | ワークロードの SPIFFE ID |
| `aws:OriginIdentity/Issuer` | 発行元 provider の ARN |

名前が一意なのは provider 内に限られるため、[両方のキーを確認してください](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html)。ワークロードアイデンティティは IAM プリンシパルではありません。`Principal` ではなく `Condition` に指定してください。

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "AllowCheckoutWorkload",
    "Effect": "Allow",
    "Principal": "*",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::amzn-s3-demo-bucket/*",
    "Condition": {
      "StringEquals": {
        "aws:PrincipalAccount": "111122223333",
        "aws:OriginIdentity/Subject": "spiffe://payments-prod.111122223333.aws.internal/us-west-2/eks/prod-cluster-1/ns/payments/sa/checkout-sa",
        "aws:OriginIdentity/Issuer": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
      }
    }
  }]
}
```

- `aws:PrincipalAccount` がないと、S3 Block Public Access は `"Principal": "*"` のポリシーをパブリックと見なし、拒否します。
- この `Allow` だけでは、読み取り可能なユーザーは制限されません。同一アカウント内では、[アイデンティティポリシーまたは許可するリソースポリシーのどちらか一方](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html)があれば十分です。この ServiceAccount だけに読み取りを制限するには、他の許可を削除するか、明示的な `Deny` を追加してください。
- ドキュメントにある[パスベースの Deny の例](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html#wi-ca-rb-deny)では `Null` 条件が使われています。そのため、アイデンティティのないセッションには適用されず、対象範囲も ServiceAccount ではなくパスです。

## 4. CloudTrail の記録

`AssumeRole` イベントと、そのセッションが AWS サービスに対して実行するイベントの `userIdentity.onBehalfOf` に、名前が[記録されます](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-logging-monitoring.html)。

以下の CloudTrail の例は、セクション 3 のポリシーとは異なる provider ドメインと Region を使っています。ポリシー値は、自分のイベントの `subject` および `issuer` と完全に一致させる必要があります。

```json
"onBehalfOf": {
  "workloadIdentityTemplateArn": "arn:aws:iam::111122223333:workload-identity-template/eks-prod-1",
  "subject": "spiffe://111122223333.aws.internal/us-east-1/eks/prod-cluster-1/ns/payments/sa/checkout-sa",
  "subjectType": "workload",
  "issuer": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
}
```

- S3 の `GetObject` などのデータイベントはイベント履歴に表示されないため、trail が必要です。
- イベント履歴では `onBehalfOf` を使った絞り込みができません。trail を CloudWatch Logs に送信し、Logs Insights で検索してください。
- 複数の Pod が 1 つのアイデンティティを共有している場合は、ロールセッション ARN も確認してください（EKS では Pod 名が含まれます）。
- `onBehalfOf` のないイベントは、アクセスキー ID を使って `AssumeRole` イベントと関連付けてください。

## 5. AWS 外部の API に対する認証：JWT-SVID

| | Secret 内の API キー | JWT-SVID |
|---|---|---|
| Pod が受け取るもの | キーそのもの | リクエストごとに発行される署名付きトークン |
| クラスター内の保存場所 | Secret（[namespace](https://kubernetes.io/docs/concepts/configuration/secret/) で Pod を作成できる人なら誰でも読み取り可能） | 静的なキーはなし |
| 有効期間 | 発行サービスが設定 | 60～3,600 秒 |
| 接続先が確認するもの | キーの一致 | `sub`（ワークロード）と `aud`（オーディエンス） |

JWT-SVID は、[所持者なら誰でも再利用できるベアラートークン](https://spiffe.io/docs/latest/spiffe-specs/jwt-svid/)です。有効期間を短くし、`aud` を 1 つにして、TLS 経由で送信してください。

### トークンを取得する 2 つの方法

| | AWS SDK（STS `GetWebIdentityToken`） | Pod Identity Agent（SPIFFE Workload API） |
|---|---|---|
| 繰り返しリクエストした場合 | リクエストごとに新しい `jti` | `aud` ごとにトークンをキャッシュ |
| 有効期間 | 60～3,600 秒、[デフォルトは 300 秒](https://docs.aws.amazon.com/STS/latest/APIReference/API_GetWebIdentityToken.html) | 1 時間固定 |
| 署名 | RS256 または ES384 | RS256 |
| 適している接続先 | トークンを 1 回受け入れるサービス（EKS のドキュメントでは Okta を例示） | SPIFFE 対応の接続先 |

Agent のキャッシュは無効にできないため、直近の `iat` を必要とするサービスは、キャッシュ済みトークンを拒否する場合があります。

```bash
aws sts get-web-identity-token \
  --token-type JWT_SVID \
  --signing-algorithm RS256 \
  --audience https://api.example.com \
  --duration-seconds 900
```

要件：`aud` は 1 つ、Pod ロールとノードロールに `sts:GetTrustBundles`、Pod ロールに `sts:GetWebIdentityToken`、**リージョナル** STS エンドポイントを使用し、要求する有効期間はロールセッションの残り時間以下であること。トークンの例：

```json
{
  "iss": "https://<provider-id>.workloads.tokens.sts.global.api.aws",
  "sub": "spiffe://acme.prod/111122223333/us-west-2/eks/cluster-1/ns/inference/sa/agent-worker",
  "aud": "https://api.example.com",
  "iat": 1790000000,
  "exp": 1790003600,
  "jti": "<unique id>"
}
```

クラスターと namespace は個別のクレームではなく、`sub` の中に含まれます。

### 検証側のチェックリスト

provider は、[OIDC discovery ドキュメントと JWKS](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-signing-trust-bundle.html#wi-sign-trust-bundle)を公開します。検証に AWS 認証情報は不要です。署名（`kid`）、`iss`、`aud`、`exp`、`sub` を確認してください。署名が証明するのは発行されたことだけです。**認可を決定するのは `sub` と `aud` です**。鍵のローテーション中、JWKS には同じアルゴリズムの鍵が 2 つ含まれます。依拠当事者は、発行者 URL、許可する `sub`／`aud`、および対応付けるアカウントまたはロールを事前に登録する必要があります。他のクラウドのアイデンティティシステムへの直接フェデレーションは、まだサポートされていません。

接続先が OAuth クライアントシークレットまたは API キーしか受け付けない場合は、同じくプレビュー中の [IAM Credential Broker](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker.html)を検討してください。API キーモードでは Pod がキーを受け取るため、シークレットレスではありません。接続先が AWS JWT を受け付ける場合、ドキュメントでは Credential Broker ではなく[アウトバウンドアイデンティティフェデレーション](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_outbound_getting_started.html)を案内しています。これは別の機能であり、上記の JWT-SVID には必要ありません。

X.509-SVID には、アタッチされた AWS Private CA と `sts:GetCertificate` が必要です。[Private CA ガイド](https://docs.aws.amazon.com/privateca/latest/userguide/PcaWorkloadIdentity.html)では、IAM for agents 用の CA を us-east-1 に作成し、ワークロードの各 Region にレプリケートするよう説明しています。STS は CSR 内の異なる名前を無視し、セッションの SPIFFE ID を挿入します。

## 6. 発行の停止とアクセスの拒否

| 方法 | 新しい Pod | 実行中の Pod |
|---|---|---|
| アテステーションポリシーから除外する | アイデンティティ、AWS 認証情報、JWT、X.509 のいずれもなし | セッション更新まで認証情報を保持し、JWT も引き続き取得する |
| ロール上で、このアイデンティティに対するすべてのアクションを `Deny` する | AWS 呼び出しは失敗し、JWT と X.509 も発行されない | 同じ（新たな発行もなし） |
| `sts:GetWebIdentityToken` のみを `Deny` する | 新しい JWT は発行されない | 新しい JWT のみがブロックされ、AWS 呼び出しと証明書の取得は継続する |
| テンプレートを削除する | そのテンプレートのすべてのアイデンティティの発行を停止する | セッションを更新できず、新しい JWT と X.509 も発行されない |
| アソシエーションでアイデンティティを無効にする | AWS 認証情報はあるが、アイデンティティはない | 作り直すまで変更なし |

- アテステーションを変更した後も、実行中の Pod は最大 6 時間アイデンティティを保持します（アソシエーションにターゲットロールがある場合は 59 分）。Pod を再起動すれば直ちに反映されますが、**再起動した Pod は AWS 認証情報も取得できなくなります**。更新時にもポリシーが再評価されるため、再起動していない Pod が更新後も AWS アクセスを維持すると決めつけないでください。AWS 呼び出しを維持したまま JWT だけをブロックするには、`sts:GetWebIdentityToken` を `Deny` してください。
- **発行済みの認証情報は失効できません。** JWT-SVID は最大 1 時間、EKS X.509-SVID は 12 時間有効なため、有効期間がリスクにさらされる時間となります。`sts:DurationSeconds` 条件で上限を設定してください。
- provider の削除は緊急停止手段ではありません。公開鍵は 12 時間残り、復元できず、テンプレートが残っている間は削除に失敗します。
- ドキュメントによると、最初の 3 つの方法は通常 1 分以内に反映されます（アテステーションの変更については、新しい Pod に対して）。
- ロールを共有している場合は、`aws:OriginIdentity/Subject` と `aws:OriginIdentity/Issuer` を条件に `Deny` を適用してください。条件なしの `Deny` は、そのロールを使うすべてのワークロードをブロックします。

## 7. 有効化と権限

前提条件（[EKS ガイド](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-wi-enabling.html)）：

- Pod Identity Agent アドオン `v1.5.0-eksbuild.3` 以降（Auto Mode の場合：2026年11月18日以降の AMI）
- AL2023 ベースの EKS 最適化 AMI または Bottlerocket（Amazon Linux 2 は不可）、ノードロールに `sts:GetTrustBundles`
- IMDS ホップ制限は 1。アソシエーションの変更後は Pod を再起動する
- 非対応：Istio ambient、Nitro Sandbox、この経路を通じたクロスアカウントロール
- 対応 Region：Bahrain と UAE を除く商用 Region
- プレビュー期間中は追加料金なし（X.509 には Private CA の料金が発生）

```bash
aws eks update-pod-identity-association \
  --cluster-name prod-cluster-1 \
  --association-id <association-id> \
  --workload-identity-config '{
    "enabled": true,
    "templateArn": "arn:aws:iam::111122223333:workload-identity-template/eks-prod-1",
    "providerArn": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
  }'
```

| タイミング | 必要な権限 |
|---|---|
| アソシエーションの作成または更新 | `eks:CreatePodIdentityAssociation`、`eks:UpdatePodIdentityAssociation`、`iam:PassRole`、`iam:GetRole` |
| テンプレートの指定 | `iam:PassWorkloadIdentityTemplate`（`iam:PassedToService`=`pods.eks.amazonaws.com`）、テンプレート、そのアテステーションポリシー、provider への読み取りアクセス |
| 発行 | アテステーションポリシーで `pods.eks.amazonaws.com` に対する `sts:IssueWorkloadIdentityContext` を許可する |

ロールの信頼ポリシーについては、ドキュメントの説明が一致していません。[IAM ガイド](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html)では変更不要とされていますが、[EKS API リファレンス](https://docs.aws.amazon.com/eks/latest/APIReference/API_UpdatePodIdentityAssociation.html)では `sts:SetContext` の許可が必要とされています。まずテストクラスターで確認してください。

## 8. 境界の限界

アテステーションが**証明するのは発行時点での出所だけ**であり、発行された認証情報を他者が保持していないことまでは証明しません。Pod の ServiceAccount トークンを取得した人は、そのアイデンティティも取得できます。`serviceaccounts/token` の作成、ノードへのアクセス、`hostNetwork` Pod をまとめて制限してください。有効期限までは使える生のトークンをログに記録してはいけません。トレースには `jti` を使用してください。

## 参考資料

- 出典記事（韓国語）：[Pod ごとのワークロードアイデンティティ](https://blog.atomai.click/eks-pod-workload-identity/)、[シークレットを使わずに外部 API を呼び出す](https://blog.atomai.click/eks-secretless-external-api/)
- [IAM：エージェントとワークロードアイデンティティ（プレビュー）](https://docs.aws.amazon.com/IAM/latest/UserGuide/agent-workload-identity.html) · [EKS ガイド](https://docs.aws.amazon.com/eks/latest/userguide/pod-identity-workload-identity.html) · [SPIFFE JWT-SVID](https://spiffe.io/docs/latest/spiffe-specs/jwt-svid/)
- [SPIFFE/SPIRE](./12-spiffe-spire.md) · [IRSA と Pod Identity の移行](./17-eks-workload-identity-migration.md) · [クイズ](../quizzes/security/22-eks-workload-identity-for-agents-quiz.md)
