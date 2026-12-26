# アカウント構造と IAM 境界

> **最終更新日**: 2026年12月19日

## 1. アカウントの分割: 何を基準にすべきか？

アカウントの分割方法として最もよく候補に挙がるのは、チーム、ブランド、ドメイン、環境（本番／非本番）です。しかし、**アカウントはチーム名ではなく、関連するワークロードが共有するセキュリティ要件、サービスクォータ、コスト／所有権、ライフサイクルに基づいて判断すべきです。** チームは組織再編によって頻繁に変わりますが、ドメイン（ビジネス機能）は比較的安定したアカウントの候補です。

| 選択肢 | 構成 | メリット | デメリット |
|---|---|---|---|
| ドメイン × 環境 | ドメインごとに本番／非本番のアカウントを分ける | コスト、クォータ、権限、所有権をドメインに結び付けやすい | 小規模なドメインにも固定コストが発生し、ドメインの再編がそのまま移行につながる |
| ブランド × 環境 | ブランドと環境ごとにアカウントを用意し、それぞれに複数のドメインを含める | アカウント境界を通じて、ブランド単位のコスト、クォータ、権限、分離、移管を管理できる | ブランドをまたいで使う共有機能の所有権が曖昧になる。ブランドのライフサイクルの変化がアカウントの再編に直結する |
| 少数の中央集約型ワークロードアカウント | 複数のドメイン／チームのワークロードを、少数の共有アカウントに配置する | 初期運用が簡単で、小規模なワークロードを導入しやすい | クォータ、権限、影響範囲が拡大し、後から分割しにくくなる |
| **ハイブリッド構成** | 小規模なワークロードは共有アカウントに置き、ドメイン、規制、クォータの境界が明確なワークロードには専用アカウントを用意する | 要件に応じて共有、ドメイン別、専用のアカウントを組み合わせられる | 判断基準が曖昧だと、例外が急増する |

実際には、まずハイブリッド構成を採用し、再現可能な判断マトリクスを使って毎回、共有か専用かを決める方法が一般的です（マトリクスの設計方法については[判断フレームワーク](./06-decision-framework-and-poc.md)を参照してください）。

必要なのがコストの分離だけなら、ブランドはメタデータとして扱います。規制、独立したクォータ、権限、事業分離の可能性など、明確な境界がある場合にのみ、ブランドをアカウント分割の軸にします。複数のドメインにまたがるデータを集約して API 経由で提供するワークロードは、独立した SLO、クォータ、データアクセス、ライフサイクルを持つ場合、独自のワークロードアカウントを設ける候補になります。**アカウントを分けることが、必ずしも EKS クラスターを分けることを意味するわけではありません。**

> **事業分離の計画**: サブネット共有は、1つの Organization 内でサポートされています。離脱する前に、独立したネットワークへの移行を準備してください。共有を解除した後も既存のリソースが稼働し続けることがありますが、新しいリソースの作成や、マネージドサービスの置き換え／スケーリングに影響する可能性があります。共有解除によって、すべてのリソースが直ちに削除されたり停止したりするわけではありません。

## 2. アカウントと EKS ランタイムの関係

アカウントの分割を決めたら、どのアカウントの EKS クラスターで Kubernetes ワークロードを実行するかを決める必要があります。

| 選択肢 | 構成 | メリット | デメリット |
|---|---|---|---|
| ワークロードアカウントごとに専用 EKS | 各ワークロードアカウントが独自の EKS クラスターを所有する | アカウントとランタイムの所有権／影響範囲が一致する | 小規模なワークロードにもクラスターが必要になり、管理対象のクラスター数とアイドル状態のキャパシティが増える |
| **ワークロードアカウント + 共有クラスターアカウント** | Lambda/SQS/DB などのリソースは各ワークロードアカウントに配置し、Kubernetes ワークロードは別のクラスターアカウントにある共有 EKS で実行する | アカウント境界と管理対象の EKS クラスター数を独立して決められる | アカウント間の ID、ネットワーク、クラスターの所有権が複雑になる |

2つ目のパターンでは、クラスターアカウントの IAM ロールと、別アカウントのデータへのアクセスを区別してください。共有 VPC では、EKS を作成する参加者が**クラスターアカウント**です。これは、データベースまたはキューだけを所有するワークロードアカウントとは異なる場合があります。適宜、Pod Identity のターゲットロールのチェーン、サービスリソースポリシー、または IRSA を選択してください。

### EKS 関連クォータ: 余裕があるものと、実際に上限に達するもの

| クォータ | デフォルト | 変更可能 |
|---|---|---|
| クラスター / リージョン | 100 | はい |
| マネージドノードグループ / クラスター | 30 | はい |
| ノード / ノードグループ | 450 | はい |
| コントロールプレーンのセキュリティグループ / クラスター | 4 | いいえ |
| パブリックエンドポイントへのアクセスを許可する CIDR / クラスター | 40 | いいえ |
| **Access Entries / クラスター** | **3,000** | **いいえ** |

ほとんどの EKS クォータには余裕がありますが、**クラスターごとの Access Entries の上限 3,000（変更不可）は、実際にすぐ近づく上限です**。数十のチームで、ワークロード × 環境ごとに個別の CI/CD ロールを発行すると、上限に達する可能性があります。アクセス経路を Permission Sets またはチーム単位のロールに集約し、Access Entries をプリンシパルの種類ごとにグループ化することを推奨します。

マネージドノードグループが30個というのは変更可能なデフォルト値であり、テナント数の固定上限が30という意味ではありません。Karpenter の NodePools と taints/tolerations は配置を制御しますが、それだけでは強固なセキュリティ境界にはなりません。適用されるクォータ、権限、共有カーネル、ノードエージェントの権限をまとめて評価してください。

## 3. AWS への人間のアクセス（Workforce IAM）

| 選択肢 | 構成 | メリット | デメリット |
|---|---|---|---|
| **Identity Center + RBAC** | ユーザーは Identity Center 経由でログインし、ロールベースの Permission Sets を使ってアカウントにアクセスする | 一時的な認証情報、集中管理による失効／監査 | チーム × ドメイン × 環境の組み合わせによって Permission Sets が増えることがある |
| RBAC + 限定的な ABAC | RBAC のロールごとの権限上限の範囲内で、タグを使ってリソースの対象範囲をさらに制限する | 権限上限を保ちつつ、拡張性を確保できる | RBAC と ABAC の両方をテストし、誰がタグを付与できるかを管理する必要がある |
| ABAC 中心 | ユーザーとリソースのタグが一致した場合に、主に権限を付与する | アカウント／ワークロードの拡大に伴うポリシーの重複を減らせる | タグを付与する権限の管理が不十分だと、権限の際限ない拡大やデバッグの困難さが増す |

一般的な選択肢からは、アカウントごとの IAM ユーザーを除外することを推奨します。Identity Center が利用できない場合の緊急アクセスに限り、例外として認めてください。その場合は、目的、所有者、利用条件、認証情報の保管方法、定期レビュー、終了条件を明記します。

### IAM Identity Center の実際の上限

| クォータ | デフォルト | 変更可能 |
|---|---|---|
| Permission Sets の合計 | 3,500 | はい |
| アカウントあたりのプロビジョニング済み Permission Sets | 500 | はい |
| Permission Set あたりのマネージドポリシー | 25。別途設定されている IAM ロールのデフォルト上限 10 は、必要に応じて引き上げる必要がある | Permission Set の上限: いいえ |
| Permission Set あたりのインラインポリシー | 32,768 バイト、空白文字を除いて 10,240 バイト | いいえ |
| **1つのアカウントにおける1つの Permission Set に割り当て可能なグループ数** | **100** | **いいえ** |
| 設定可能なアカウント数 | 7,000 | はい |
| Identity Center API のスロットリング | 合計 20 TPS。読み取りの上限引き上げはサポート経由 | API ごとの追加上限を確認 |

グループ数の上限 100 が適用されるのは、**特定の Permission Set とアカウントの組み合わせ**であり、アカウント内の全グループではありません。異なる Permission Sets のグループを合算し、100 をアカウント全体の RBAC 上限と見なさないでください。

> **設計案**: RBAC の簡素化、ABAC、アカウント分離を比較する前に、Permission Set ごとの割り当て数とポリシーの重複を測定してください。50 で警告を出す設定は、任意のローカルしきい値であり、AWS の要件でも、ABAC を必須とする条件でもありません。

## 4. AWS へのワークロード（アプリケーション／自動化）のアクセス

以下は相互に排他的な選択肢ではありません。実行環境と、アカウント間アクセスが必要かどうかに応じて組み合わせるパターンです。

| 方法 | 構成 | 適する対象 |
|---|---|---|
| ランタイムロール | IAM ロールを実行環境（EC2/Lambda/ECS など）に関連付ける | EKS 以外のワークロード |
| **EKS Pod Identity** | Pod Identity アソシエーションを介して Pod を IAM ロールに関連付ける | 対応する EKS ワークロード（推奨する方向性） |
| IRSA | Kubernetes サービスアカウントトークン + IAM OIDC プロバイダー | 互換性が必要な既存のクラスター／ツールチェーン |
| **アカウント間のターゲットロール** | 送信元ロールがターゲットアカウントのロールを引き受ける | ターゲットロールの権限で実行する必要があるアクセス経路 |

静的アクセスキーは、ロールまたはフェデレーションに対応していないレガシー統合に限り、例外として許可してください。その場合は、目的、所有者、有効期限、ローテーションを明記します。

プライマリの Pod Identity アソシエーションロールはクラスターアカウントにあります。`targetRoleArn` を設定すると2つのロールがチェーンされます。一方、対応するリソースポリシーを使えば、その送信元ロールを直接認可できます。IRSA を使ってターゲットアカウントの OIDC プロバイダー／ロールに直接フェデレーションすることもできます。ロールの再利用方法とセッションタグ／ポリシーの設計によってロール数は変わるため、「ワークロードごとに必ず2つ」というわけではありません。AWS API 用のワークロードロールは、Kubernetes API アクセス用の Access Entries とは分けて数えます。

### アカウントのセキュリティベースライン: 連絡先、IMDS、アクセスキー

よく見られるベースラインの不備は4つあります。アカウント作成時だけでなく、すべてのアカウントで（IMDS については利用中のすべてのリージョンで）確認してください。

| 不備 | 確認方法 | 修正方法とガードレール |
|---|---|---|
| セキュリティ用の代替連絡先がない | Security Hub CSPM のコントロール `Account.1`（AWS Config ルール `security-account-information-provided`）、または `aws account get-alternate-contact --account-id <member> --alternate-contact-type SECURITY` | AWS Account Management のすべての機能と信頼されたアクセスを有効にしたうえで、管理アカウントまたは委任管理者アカウントからメンバーアカウントの連絡先を設定します: `aws account put-alternate-contact --account-id <member> --alternate-contact-type SECURITY ...`。管理アカウントでは、自身の ID を指定できません。そのアカウント内で `--account-id` を付けずに設定してください。監視対象の配布リストを使用します |
| セキュリティイベントの担当者がいない | ルートメールアドレス、セキュリティ連絡先、AWS Health の不正使用イベント、Security Incident Response のケースを誰が確認するかを一覧にする | `AWS Health Abuse Event` という detail-type の `aws.health` イベントを EventBridge 経由で担当者のいるキューまたはチャネルにルーティングします。Health の組織ビューを使うと、管理アカウントまたは委任管理者アカウントがすべてのアカウントのイベントを一元的に受け取れます。Security Incident Response はインシデント対応チームのメンバーにケース通知をメールで送信し、`aws.security-ir` イベントを発行します |
| IMDSv1 を許可したままのインスタンスがある | `ImdsV1Enabled` メトリクス、または `describe-instances --filters Name=metadata-options.http-tokens,Values=optional`。`MetadataNoToken` は実際の IMDSv1 呼び出し数をカウントします | `MetadataNoToken` がゼロの状態を維持するまでソフトウェアを更新し、その後 `modify-instance-metadata-options --http-tokens required` を実行します。新しいインスタンスを起動する際は、リージョンごとに `aws ec2 modify-instance-metadata-defaults --http-tokens required` を設定し、`--http-tokens-enforced enabled` を追加し、`--imds-support v2.0` を指定して AMI を登録します。さらに、EC2 宣言型ポリシー（`instance_metadata_defaults`）または `ec2:MetadataHttpTokens` に対する SCP を使って組織全体に適用します |
| 未使用、またはローテーションされていない IAM ユーザーアクセスキーがある | IAM 認証情報レポート、`aws iam get-access-key-last-used`、IAM Access Analyzer の未使用アクセスに関する検出結果 | 未使用のキーを無効化して削除します。人のアクセスは Identity Center（セクション3）に、ワークロードはロール（上の表）に移行します。文書化された例外だけを残し、それらをローテーションします |

- **連絡先**: 代替連絡先はルートメールアドレスに追加されるものであり、ルートメールアドレスには引き続きすべての連絡が届きます。セキュリティ連絡先には、AWS Support やその他のサービスチームからセキュリティ関連のお知らせが届きます。
- **IMDS のデフォルト設定**: アカウントのデフォルト設定は新しいインスタンスにのみ適用され、起動時に上書きできます。`--http-tokens-enforced enabled` を指定すると、要件に準拠しないインスタンスの起動は失敗します。いずれの設定も既存のインスタンスは変更しません。AMI に設定した `imds-support v2.0` は元に戻せません。宣言型ポリシーを使うと設定が固定され、アカウント管理者による変更を防げます。また、`"Effect": "Deny"` と `"NumericLessThan": {"ec2:RoleDelivery": "2.0"}` を含む SCP または IAM ポリシーのステートメントを使うと、IMDSv1 経由で取得した EC2 ロール認証情報で署名された API 呼び出しを拒否できます。AWS の例では、コンテナホストのホップ制限に 2 を使用しています。通常の Pod からノードの認証情報へのアクセスを許可すべきかどうかは EKS の判断事項です。[ワークロード ID のラボ、ステップ6](../labs/security/17-eks-workload-identity-migration-lab.md)および[Auto Mode NodeClass](../eks-auto-mode/02-nodepool-configuration.md)で説明しています。
- **アクセスキー**: 認証情報レポートはアカウントごとに生成され、再生成は最大で4時間に1回です。各ユーザーの最初の2つのアクセスキーが対象で、サービス固有の認証情報は含まれません。未使用アクセスの検出は、委任管理者アカウントから組織全体を対象に実行できます。Well-Architected の SEC02-BP05 では、避けられない長期キーを定期的に、最長でも90日ごとにローテーションするよう求めています。
- **対応**: イベントをルーティングする前に、[多層防御とインシデント対応](../security/13-defense-in-depth-incident-response.md)で説明しているインシデント対応の役割を割り当て、ランブックを実行してください。

## 5. Kubernetes API アクセス

| 方法 | 構成 | 状態 |
|---|---|---|
| **EKS Access Entries** | Access Entries を使って IAM プリンシパルごとのクラスターアクセスを管理する。Access Policy または RBAC 用の Kubernetes グループマッピングを使用する | 推奨する方向性 |
| aws-auth ConfigMap | クラスターの `aws-auth` ConfigMap を使って、IAM プリンシパルと Kubernetes ID の対応付けを管理する | レガシークラスターの移行中に限り例外として残す |

**権限の和集合**: Access Policies と Kubernetes RBAC の許可は合算され、どちらも他方を制限しません。各プリンシパルの主なアクセス経路と、意図的に追加した許可を記録し、重複を確認してください。自動チェックは有用な実装方法ですが、API を使用するための前提条件ではありません。

## 次のステップ

アカウントと IAM の境界を決めたら、次は実行する EKS クラスターの数と可用性の実現方法を決めます → [マルチアカウント・マルチクラスター EKS アーキテクチャ](./03-eks-multi-account-multi-cluster.md)

## 参考資料

- [IAM Identity Center のクォータ](https://docs.aws.amazon.com/singlesignon/latest/userguide/limits.html)
- [IAM Identity Center の ABAC](https://docs.aws.amazon.com/singlesignon/latest/userguide/abac.html)
- [EKS Access Entries](https://docs.aws.amazon.com/eks/latest/userguide/access-entries.html)
- [EKS IAM のベストプラクティス](https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html)
- [EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- [EKS Pod Identity のターゲットロール](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-assign-target-role.html)
- [サービスアカウント用 IAM ロール（IRSA）](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html)
- [EKS のマルチアカウント戦略](https://docs.aws.amazon.com/eks/latest/best-practices/multi-account-strategy.html)
- [EKS のクォータ](https://docs.aws.amazon.com/general/latest/gr/eks.html#limits_eks)
- [EKS の共有サブネット要件](https://docs.aws.amazon.com/eks/latest/userguide/network-reqs.html)
- [サブネットの共有解除](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-sharing-share-subnet-working-with.html)
- [EKS のリソースポリシーパターン](https://docs.aws.amazon.com/eks/latest/best-practices/subnets.html)
- [AWS アカウントの代替連絡先を更新する](https://docs.aws.amazon.com/accounts/latest/reference/manage-acct-update-contact-alternate.html)（2026-12-19 参照）
- [PutAlternateContact API: 管理アカウントの `AccountId` ルール](https://docs.aws.amazon.com/accounts/latest/APIReference/API_PutAlternateContact.html)（2026-12-19 参照）
- [AWS アカウント向け Security Hub CSPM コントロール（Account.1）](https://docs.aws.amazon.com/securityhub/latest/userguide/account-controls.html)（2026-12-19 参照）
- [EventBridge の AWS Health イベント](https://docs.aws.amazon.com/eventbridge/latest/ref/events-ref-health.html)（2026-12-19 参照）
- [アカウントをまたいで AWS Health イベントを集約する](https://docs.aws.amazon.com/health/latest/ug/aggregate-events.html)（2026-12-19 参照）
- [AWS Security Incident Response の設定を検証する](https://docs.aws.amazon.com/security-ir/latest/userguide/config-validation.html)（2026-12-19 参照）
- [AWS Security Incident Response イベントを使用する](https://docs.aws.amazon.com/security-ir/latest/userguide/using-events.html)（2026-12-19 参照）
- [IMDSv2 への移行](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-metadata-transition-to-version-2.html)（2026-12-19 参照）
- [EC2 のポリシー例: IMDSv2 から取得したロール認証情報を必須にする](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ExamplePolicies_EC2.html)（2026-12-19 参照）
- [新しいインスタンスのインスタンスメタデータオプションを設定する](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-new-instances.html)（2026-12-19 参照）
- [AWS Organizations の EC2 ポリシー: インスタンスメタデータ](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_ec2_syntax.html)（2026-12-19 参照）
- [IAM 認証情報レポート](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_getting-report.html)（2026-12-19 参照）
- [get-access-key-last-used](https://docs.aws.amazon.com/cli/latest/reference/iam/get-access-key-last-used.html)（2026-12-19 参照）
- [IAM Access Analyzer の未使用アクセスに関する検出結果](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-concepts.html)（2026-12-19 参照）
- [IAM セキュリティのベストプラクティス](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html)（2026-12-19 参照）
- [Well-Architected SEC02-BP05: 認証情報を定期的に監査してローテーションする](https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/sec_identities_audit.html)（2026-12-19 参照）
