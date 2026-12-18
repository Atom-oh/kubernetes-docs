# AWS Continuum: EKS チームのための検証済みエクスポージャー管理

> **レビューの根拠**: AWS Continuum User Guide、AWS Continuum API および AWS CLI リファレンス、AWS Security Agent User Guide、AWS Continuum の製品ページ、FAQ、料金ページ、コードの脆弱性に関する AWS News Blog のローンチ記事、および 2026年6月17日から12月1日までの AWS What's New の記事。報道記事は使用していません。
> **最終更新**: 2026年12月15日
> **ラボの範囲**: デスク上での演習のみ。この章では、Continuum 環境、collector、integration、ペネトレーションテスト、IAM ロール、EKS access entry、ロードバランサー、セキュリティグループを作成せず、いかなるシステムにもトラフィックを送信しません。以下に引用するコマンドとマニフェストは、読むためのものです。
> **検証状況**: 「参考資料」に記載したページは、2026年12月15日に、全体または引用したセクション（CI/CD パイプラインガイドや EKS オンボーディングページなどの長いページは一部）を読み、リージョンの提供状況は AWS リージョンサービス API カタログで確認しました（Continuum のコード API は `us-east-1` に、`ResumePentestJob` を含む AWS Security Agent API は `ap-northeast-2` に掲載されています）。**未検証**: コードの脆弱性に Enforce モードを設定する方法（API リファレンスには記載なし。詳細は[セクション1](#what-is-continuum)を参照）、コードの脆弱性が提供されていないリージョンで実行されるワークロードについて、collector が AWS コンテキストを提供できるかどうか、Continuum for agents が EKS 上のエージェントをどのように検出するか、ランタイムコンテナイメージと OpenAI Daybreak integration のリージョン、1回のパッケージ評価で消費される推論ユニット数。デプロイも測定も行っていません。

AWS Continuum は、エクスポージャーを検出、優先順位付け、検証し、修正するセキュリティサービスです。すでに実行している検出ツールに取って代わるものではありません。既存ツールの検出結果と独自のスキャン結果を取り込み、どれが実環境で悪用可能かを確認し、ビジネスへの影響に基づいて順位を付け、修正案を提示します。この章では、サービスのモデルを説明し、2026年12月15日時点で一般提供されている機能とその提供リージョンを記録し、EKS プラットフォームに関わる各要素がこのコースの他の内容、つまり[イメージセキュリティ](./07-image-security.md)、[ランタイムセキュリティ](./08-runtime-security.md)、[多層防御とインシデント対応](./13-defense-in-depth-incident-response.md)、[ワークロード ID](./17-eks-workload-identity-migration.md)とどのように連携するかを示します。

## 1. Continuum とは何か、どのように構成されているか {#what-is-continuum}

AWS は[2026年6月17日](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-continuum/)に Continuum を発表し、コードの脆弱性は招待制プレビューとして提供されました。同じ発表で、AWS Security Agent のペネトレーションテストとコードスキャンは、それぞれ Continuum penetration testing と Continuum code scanning（プレビュー）になり、脅威モデリングもプレビューで開始されました。現在の[ユーザーガイド](https://docs.aws.amazon.com/continuum/latest/userguide/what-is-continuum.html)には、文書化された3つの機能（コードの脆弱性、プレビュー中のソフトウェアサプライチェーン、ペネトレーションテスト）が記載されています。また、[製品ページ](https://aws.amazon.com/continuum/)には、すべてプレビュー中のエージェント、脅威、Web アプリが追加されています。

コードの脆弱性については、[API および CLI リファレンス](https://docs.aws.amazon.com/cli/latest/reference/continuum/index.html)で、次の6つのリソースが定義されています。

| 用語 | Continuum における意味 | このコースで最も近い概念 |
| --- | --- | --- |
| Environment | 分析の単位。選択したコードソース、スキャンとパッチ作成を管理する運用ポリシー、Continuum の作業状況で構成される | 名前空間とリポジトリを組み合わせたような、範囲が定められたアプリケーション境界 |
| Integration | ソースプロバイダーへの接続。ユーザーガイドには GitHub、GitLab、Amazon S3 が記載されている | リポジトリへの読み取り用認証情報 |
| Collector | アカウントに AWS Config を登録し、インフラストラクチャの状態を関連付けられた環境に転送する | Security Hub が読み取る情報に相当するインベントリフィード |
| Scan | 選択されたソースをビルドし、分析する | CI セキュリティスキャン |
| Finding | 報告された脆弱性。Continuum が悪用可能性を検証する | スキャナーの検出結果 |
| Issue | 検証の証拠とパッチを伴う、重大度付きの作業項目に昇格した確定済み Finding | 証拠が添付されたチケット |

ペネトレーションテストは独自のリソースを使用します。AWS Security Agent コンソールではテストは agent space に属し、Continuum コンソールでは環境に属します。各コンソールは独自のデータを保持するため、[1つのアプリケーションのテストは1つのコンソールで管理してください](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html)。

「mode」という単語は、互いに無関係な4つの箇所で使われています。手順書を作成するときは、混同しないようにしてください。

| 場所 | モード | ソースの説明 |
| --- | --- | --- |
| コードの脆弱性 | まず Learn、次に Enforce | [2026年10月22日の発表](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)によると、Continuum は Learn モードで開始し、承認対象の修正案を提示します。精度を信頼できるようになったら Enforce モードに切り替えます。同日に公開された[ローンチブログ](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)では、すべての修正に人の承認が必要であり、自律的なアクションの選択機能は「将来的に」提供されると説明されています。[`update-environment` リファレンス](https://docs.aws.amazon.com/cli/latest/reference/continuum/update-environment.html)では、`patchCreationPolicy`（`ENABLED` または `DISABLED`）、`focusMode`、`issueBudget`、ネットワーク許可リストを設定できますが、Enforce 設定はありません。Enforce は発表済みの機能として扱い、設定可能とは見なさないでください |
| 脅威（招待制プレビュー） | 応答タイプごとの learn mode と enforce mode | 各応答タイプは learn mode で始まり、各アクションに人の承認が必要です（[2026年12月1日の発表](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/)） |
| ソフトウェアサプライチェーン（プレビュー） | ルールごとの `AUDIT` または `ENFORCE` | `AUDIT` はブロックせずに、ブロックされた場合に何が起きるかを報告します。悪意のあるパッケージのベースラインは常に `ENFORCE` で実行されます（[概念](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)） |
| Runtime Monitoring 用の GuardDuty オプション脅威検出ルール（Custom Detection Rules。Continuum ではない） | Dry run または live | [第13章](./13-defense-in-depth-incident-response.md#detection-evidence)を参照 |

## 2. 機能の提供状況とリージョン {#capability-status}

2026年12月15日時点の状況。「記載なし」は、発表またはユーザーガイドでリージョンが挙げられており、その中にアジアパシフィック（ソウル）が含まれていないことを意味します。

| 機能 | 状況と日付 | リージョン | アジアパシフィック（ソウル） |
| --- | --- | --- | --- |
| オンデマンドのペネトレーションテスト（旧 AWS Security Agent） | 一般提供。2026年[9月30日](https://aws.amazon.com/about-aws/whats-new/2026/09/aws-continuum-penetration/)に6リージョン追加。2026年[12月1日](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-continuous-pentest-ga/)に新しい Continuum コンソールエクスペリエンスを提供 | AWS Security Agent コンソールと API で15リージョン（[一覧](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)）。Continuum コンソールのエクスペリエンスは米国東部（バージニア北部）と米国西部（オレゴン） | AWS Security Agent コンソールと API のみで**利用可能** |
| CI/CD からの継続的なペネトレーションテスト | [2026年10月5日](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-penetration-testing/)にパブリックプレビュー。12月1日に一般提供 | ペネトレーションテストが提供されている15リージョン | AWS Security Agent コンソールで**利用可能**。[比較ページ](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html)では、Continuum コンソールでは利用不可と記載 |
| 脅威モデリング（STRIDE） | 2026年6月17日にプレビュー開始。12月1日に一般提供 | ペネトレーションテストが提供されている15リージョン | AWS Security Agent コンソールと API で**利用可能** |
| テスト実行の一時停止と再開 | [2026年11月19日](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-pause-resume/) | ペネトレーションテストが提供されているすべてのリージョン | AWS Security Agent Web アプリと `StopPentestJob` および `ResumePentestJob` API で**利用可能**。Continuum コンソールでは利用不可。ユーザーガイドでは、再開できる **Pause run** と、再開できない **Stop run** を区別 |
| 実行前のタスク時間見積もり | [2026年11月20日](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-cost-estimates/) | ペネトレーションテストが提供されているすべてのリージョン | **利用可能**。AWS Security Agent コンソールのみ |
| コードの脆弱性 | 2026年6月17日に招待制プレビュー。[2026年10月22日](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)に一般提供 | [ローンチブログ](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)によると、米国東部（バージニア北部）と米国西部（オレゴン） | **利用不可**（Continuum のコード API は `ap-northeast-2` に掲載されていない） |
| コードスキャン（旧 AWS Security Agent code scanning） | 2026年6月17日からプレビュー | 比較ページでは、AWS Security Agent コンソールでコードレビューがプレビュー、Continuum コンソールでは利用不可と記載 | 発表には記載なし。AWS Security Agent のコードレビュー API は `ap-northeast-2` に掲載 |
| OpenAI Daybreak を利用したコードの脆弱性 | [2026年12月1日](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-integrates-openai-daybreak/) | 発表では AWS リージョン一覧を参照 | 記載なし |
| ソフトウェアサプライチェーン：パッケージのブロック | [2026年12月1日](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/)にパブリックプレビュー | 米国東部（バージニア北部）、米国西部（オレゴン）、欧州（フランクフルト） | 記載なし |
| ソフトウェアサプライチェーン：セキュア・バイ・デザインのランタイムコンテナイメージ | 2026年12月1日から招待制プレビュー | 発表には記載なし | 記載なし |
| エージェント | [2026年12月1日](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/)から招待制プレビュー | 米国東部（バージニア北部）、米国西部（オレゴン）、欧州（フランクフルト）、欧州（アイルランド） | 記載なし |
| 脅威 | [2026年12月1日](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/)から招待制プレビュー | 米国東部（バージニア北部）、米国西部（オレゴン）、欧州（フランクフルト） | 記載なし |
| Web アプリ | [2026年12月1日](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-web-app-gated-preview/)から招待制プレビュー | 米国東部（バージニア北部）、米国西部（オレゴン）、欧州（フランクフルト）、欧州（アイルランド） | 記載なし |

9月30日の記事では、新しいリージョンの名称に一貫性がありません（たとえば、ある段落では「US East (Columbus)」、次の段落では「US East (Ohio)」となっています）。`ap-northeast-2` を含む[AWS Security Agent のレジリエンスページ](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)のリージョン一覧を使用してください。

招待制プレビューを利用するには、[Continuum プレビューページ](https://pages.awscloud.com/continuum-Preview.html)からアクセスをリクエストする必要があります。利用できるユーザーは AWS が決定します。招待制プレビューの機能を本番環境の制御計画に含めないでください。

2026年12月15日時点の[料金ページ](https://aws.amazon.com/continuum/pricing/)に示された料金（米ドル）は次のとおりです。ペネトレーションテストはタスク時間あたり50ドルで、秒単位で課金されます。継続的なテストと脅威モデリングにも同じ料金が適用されます。タスク時間は並列タスクごとに加算されるため、通常は実際の経過時間より長くなります。コードの脆弱性には、保護対象のコード行数に応じた月額コンテキスト料金（最初の1,000万行は100万行あたり200ドル）に加え、Continuum 推論ユニットあたり10ドルの推論料金がかかります。サプライチェーンのブロックは、同じ推論ユニットを使ってパッケージ評価ごとに課金されます。また、新規のペネトレーションテスト顧客向けに2か月間の無料トライアル（各トライアル月最大400タスク時間）、サプライチェーン向けにアカウントごとの30日間の無料トライアルも掲載されています。予算を立てる前に料金ページを確認してください。

## 3. Continuum と EKS プラットフォームの接点 {#eks-integration}

### 3.1 AWS コンテキスト：collector と読み取り専用の EKS 接続

Continuum は、攻撃者が Finding から何に到達できるかに基づいて優先順位を付けるため、インフラストラクチャの情報が必要です。コードを実行するアカウントとリージョンで、[collector](https://docs.aws.amazon.com/continuum/latest/userguide/cv-adding-context.html)を1つ有効にします（[クォータ](https://docs.aws.amazon.com/continuum/latest/userguide/quotas.html)はアカウント・リージョンごとに1つの collector）。collector は、EKS クラスター、Fargate プロファイル、ノードグループ、IAM ロール、OIDC プロバイダー、Elastic Load Balancing のリスナーとターゲットグループ、CloudFront ディストリビューション、AWS WAF web ACL、GuardDuty 検出器などの AWS Config リソースを収集します。また、Lambda のデータ、EKS の Kubernetes オブジェクト、ECR コンテナイメージも収集します。collector を関連付け、`continuum.amazonaws.com` を信頼し、`aws:SourceAccount` と `aws:SourceArn` を条件に指定したカスタマー管理ロールを渡した後でのみ、環境がインベントリを使用します。クロスアカウントで収集する場合は、collector のリソースポリシーで許可を与える必要もあります。

到達可能性の結果が何を意味するかについて、ユーザーガイドは慎重に説明しています。Continuum はセキュリティグループ、ルート、ロードバランサーの設定をもとに推論しますが、「正式なネットワーク到達可能性の証明は行いません」。これは優先順位付けのシグナルとして扱ってください。パスが公開されているかどうかを証明するには、[第13章](./13-defense-in-depth-incident-response.md#traffic-inventory)のテストを引き続き実施してください。

クラスター内部を確認するには、[EKS クラスターを接続](https://docs.aws.amazon.com/continuum/latest/userguide/cv-onboard-eks-cluster.html)します。この設計は、[第02章](./02-kubernetes-auth-authz.md)で学ぶ最小権限のパターンに沿っています。

| 要素 | 内容 | 確認事項 |
| --- | --- | --- |
| Reader IAM ロール | コンソールが作成する `ContinuumKubernetesReader-<collector-id>`。信頼ポリシーのみで、権限ポリシーはない | アカウントごとに1つ。削除するとアクセスが取り消される |
| EKS access entry | ロールを Kubernetes グループ `continuum:readers` にマッピングする。クラスターの認証モードは `API` または `API_AND_CONFIG_MAP` である必要がある | `CONFIG_MAP` からの変更は一方向 |
| ClusterRole `continuum-reader` | Pods、ワークロード、Services、EndpointSlices、Ingress、Gateway API、NetworkPolicies、RBAC、admission webhook、および Cilium、Calico、Istio、Envoy Gateway、kgateway、NGINX Gateway Fabric、Kyverno ClusterPolicies の CRD に対する `get`、`list`、`watch` | 書き込み動詞なし、Secrets なし |
| 名前を指定した ConfigMap | 常に `kube-system` の `amazon-vpc-cni` に対する `get`。Cilium、Istio、ingress-nginx、Envoy Gateway を実行している場合は、それらの ConfigMap に対する `get` も含む | collector は名前を指定されたこれらの ConfigMap のみを読み取り、Envoy Gateway の設定ファイルを除き、トラフィックルーティングを制御する設定だけを保持する。Envoy Gateway の設定ファイルは全体を保持する。Secret は `valueFrom` で参照し、認証情報をリテラル値として記述しない |

Continuum は Amazon EKS クラスター通信サービス経由でクラスターにアクセスします。「パブリックエンドポイントも、VPC ピアリングも、インストールするエージェントもありません」。プライベート専用クラスターはプライベートのままです。RBAC を一度適用するときだけ、プライベートエンドポイントへの経路を持つホストが必要です。ユーザーガイドに記載されたマッピング手順は次のとおりです。

```bash
# From the user guide. Read only; this chapter does not run it.
aws eks create-access-entry \
    --region region \
    --cluster-name cluster \
    --principal-arn arn:aws:iam::account-id:role/ContinuumKubernetesReader-collector-id \
    --kubernetes-groups continuum:readers \
    --type STANDARD
```

Reader は NetworkPolicies、メッシュの AuthorizationPolicies、Kyverno ClusterPolicies を参照するため、Continuum は到達可能性の評価で[第04章](./04-network-policies.md)、[サービスメッシュの各章](../service-mesh/istio/README.md)、[第01章](./01-kyverno-policy-management.md)の制御を考慮できます。CNI が適用していない NetworkPolicy も、このインベントリではポリシーとして表示されます。そのため、第04章の説明に従って実際に適用されているか確認してください。

ソウルのユーザーにとって重要なのは、collector はコードが実行されるリージョンに配置する一方、コードの脆弱性はバージニア北部とオレゴンのみで提供されている点です。ソウルのみで実行されるワークロードのコンテキストを collector が提供できるかどうかは、ユーザーガイドに記載されていません。

### 3.2 EKS 上で実行されるエージェント（招待制プレビュー）

[2026年12月1日の発表](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/)によると、Continuum for agents は、登録されていないシャドーエージェントも含め、AWS、Microsoft Azure、Google Cloud 全体の AI エージェントを、タグ付け、登録、コード変更なしで検出します。エージェントごとに、ID、権限、モデル、ツールを証拠とともに表示します。Amazon EKS 上で実行されるエージェントは、Amazon Bedrock AgentCore の機能である AWS Agent Registry に公開され、所有者がそのエージェントの所有権を主張できます。

EKS チームにとって重要なのは権限の列です。ノード IAM ロールに依存したままのエージェント Pod が持つ実効的な AWS 権限は、ノードロールの権限です。[第17章](./17-eks-workload-identity-migration.md)のように、エージェントをワークロードごとの ID に移行すると、このインベントリが意味を持つようになります。参照した資料には、検出方法は記載されていません。

### 3.3 ビルドパイプラインと AI コーディングエージェントにおけるパッケージと MCP サーバー（プレビュー）

Continuum for software supply chain は、パッケージをインストールする前に許可または拒否の判定を返します（[ユーザーガイド](https://docs.aws.amazon.com/continuum/latest/userguide/software-supply-chain.html)）。[発表](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/)によると、オープンソースのパッケージ**と MCP サーバー**を検査し、開発者のワークステーション、ビルドパイプライン、AI コーディングエージェントに接続できます。文書化されているエコシステムは cargo、gem、Go、Maven、npm、NuGet（Linux 上）、pip です。MCP サーバーが言及されているのは発表のみです。

[概念ページ](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)によると、既定でブロックされるものと、そうでないものは次のとおりです。

- **悪意のあるパッケージのベースライン**はサービスによって管理され、常に有効かつ `ENFORCE` であり、無効にできません。Amazon の振る舞い検出エンジンがブロック対象のパッケージを特定します。発表では、Amazon Inspector が OpenSSF Malicious Packages データベースに195,000件以上の報告を寄せたことも記されています。
- 既知の悪用されている脆弱性（`KEV`）と Inspector の重大度（`INSPECTOR_SEVERITY`）は、それらを使うルールを**追加した場合にのみ**ブロックされます。アカウント・リージョンごとにカスタマー管理ポリシーを1つ作成でき、ポリシーごとにルールを5つ設定できます。
- 例外には正当化理由が必要で、365日以内に期限切れになります。ベースラインに対する例外を設定すると、悪意があると判明しているパッケージもインストール可能になります。
- 保護対象は Continuum 経由で行われるインストールに限られます。Continuum CLI は「サンドボックスではない」ため、別の方法で実行したインストールは検査されません。
- 抑制されていない一致が `AUDIT` ルールのみの場合、判定には理由 `POLICY_RULE_MATCHED`、評価されたアクション `DENY`、適用アクション `ALLOW` が記録されます。クライアントは適用アクションのみを使用します（[概念](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)）。
- 各判定にはパッケージ URL、呼び出し元のプリンシパル、判定、その証拠が記録され、45日間保持されます。

これはインストール前のゲートです。[第07章](./07-image-security.md)のイメージスキャン、署名、admission 制御を補完するものであり、置き換えるものではありません。Amazon Linux 2027 をベースに構築されたランタイムコンテナイメージ（Python、Node.js、Java、Go）は招待制プレビュー中で、プレビュー期間中は無料です。

Claude Code と Codex 向けの[coding agent プラグイン](https://docs.aws.amazon.com/continuum/latest/userguide/cv-coding-agent-plugin.html)を使うと、エージェントは独自の認証情報で `aws continuum` コマンドを実行してリポジトリに接続し、結果を説明し、修正を準備できます。AWS の変更とプルリクエストは、すべてユーザーが承認します。OpenAI Daybreak integration は、Finding とその証拠を Codex に取り込みます。

### 3.4 アプリケーションを公開せずに EKS アプリケーションをペネトレーションテストする

ペネトレーションテスターは、AWS、オンプレミス、他のクラウドにあるアプリケーションと、VPC 内のプライベートアプリケーションにアクセスできます（[FAQ](https://aws.amazon.com/continuum/faqs/)）。EKS サービスを対象にする方法として、ポリシーに沿ったものが2つあります。

1. **すでにあるパブリックエントリーポイント経由でテストする。** このコースでは、内部 ALB への VPC origin を設定した CloudFront がこれに当たります。CloudFront ドメインをテストすると、AWS WAF を含む、攻撃者から見えるものと同じ経路をテストできます。VPC origin として機能する内部 ALB にテスターのセキュリティグループを追加しないでください。その ALB が許可するのは CloudFront VPC origin のみです。
2. **内部専用サービスの場合は VPC 内でテストする。** [プライベートターゲット](https://docs.aws.amazon.com/securityagent/latest/userguide/perform-penetration-test.html)では、VPC、サブネット、セキュリティグループを選択し、そのサブネット内のリソースからテストを実行します。セキュリティグループには、ターゲットへのアウトバウンドアクセスが必要です。名前を指定したセキュリティグループのみを許可する設計では、ターゲットのインバウンドルールでそのグループを許可する必要があります。第13章の推奨に従い、所有者を定めた期間限定の例外として記録し、実行後に削除してください。テストのためにターゲットを `0.0.0.0/0` に公開してはいけません。

どちらの方法でも、最初に DNS TXT レコードまたは検証ファイルを使って、ターゲットドメインの所有権を証明します（[AWS Security Blog](https://aws.amazon.com/blogs/security/aws-security-agent-on-demand-penetration-testing-now-generally-available/)）。CI/CD ゲートでは、[パイプライン連携](https://docs.aws.amazon.com/securityagent/latest/userguide/cicd-pentest.html)によりデプロイ後にテストが実行され、指定した重大度しきい値以上の Finding があれば、次の環境への昇格をブロックできます。認証には OIDC フェデレーションで IAM ロールを使用します。そのロールの信頼ポリシーで `sub` クレームのリポジトリ部分にワイルドカードを使わないでください。第17章で説明した IRSA 信頼ポリシーの `sub` 条件と同じ原則です。CI/CD の実行は一時停止も再開もできません。パイプラインは変更ごとに新しい実行を開始するためです。手動実行は、作成から[7日以内に再開できます](https://docs.aws.amazon.com/securityagent/latest/userguide/pause-resume-penetration-test.html)。

### 3.5 Security Hub、GuardDuty、Inspector

6月17日と10月22日の発表では、Continuum は GuardDuty と Security Hub と「連携して動作する」と説明されています。ソースで実際に説明されている内容は次のとおりです。

| サービス | 役割 | Continuum との関係 |
| --- | --- | --- |
| AWS Security Hub | Finding を集約し、エクスポージャーを相関付け、リソースの重要度に基づいて順位付けする | Continuum Web アプリ（招待制プレビュー）は、Continuum の Finding と Security Hub の Finding を組み合わせる。2026年12月までの Security Hub の変更については[第13章](./13-defense-in-depth-incident-response.md#detection-evidence)を参照 |
| Amazon GuardDuty | [第08章](./08-runtime-security.md)の EKS Runtime Monitoring を含む脅威検出 | Continuum for threats（招待制プレビュー）は、GuardDuty、CloudTrail、AWS Config のシグナルを統合する。プレビュー中は、侵害された IAM 認証情報を隔離し、EC2 インスタンスを隔離できる。collector は GuardDuty 検出器をインベントリ化する |
| Amazon Inspector | EC2、ECR、Lambda の脆弱性管理 | サプライチェーンのルールは、パッケージの最も重大な脆弱性評価を示す `INSPECTOR_SEVERITY` シグナルを条件にできる。また、Inspector はサプライチェーンの発表に記載された悪意のあるパッケージの報告にも貢献した |

コードの脆弱性は、既存ツールの Finding も取り込むため、スキャナーと並行して動くのではなく、その後段に位置します。

## 4. アカウント外に出る情報 {#data-flows}

何かを接続する前に、各機能が受け取るデータを確認してください。以下の内容は、[データ保護ページ](https://docs.aws.amazon.com/continuum/latest/userguide/data-protection.html)、FAQ、上記の関連ページに基づいています。

| データ | 送信先 | ソースの詳細 |
| --- | --- | --- |
| ソースコード | Continuum は IAM ロールを介して、同じアカウントとリージョンにある GitHub、GitLab、S3 バケットから読み取り、スキャン用にビルドする | GitLab はプライベートグループとプライベートプロジェクトのみで動作する。[GitLab integration のセキュリティページ](https://docs.aws.amazon.com/continuum/latest/userguide/gitlab-integration-security.html)では、パッチによって脆弱性がリポジトリを読めるすべての人に開示されることが理由として挙げられている |
| AWS とクラスターのインベントリ | collector は AWS Config リソース、Lambda データ、ECR コンテナイメージ、読み取り専用ロールで許可された Kubernetes オブジェクトを、認可された環境に送信する（Secrets は含まない。名前を指定した ConfigMap のみ含み、Envoy Gateway の設定ファイルは全体を保持する） | AWS コンテキストの追加ページと EKS オンボーディングページ |
| ビルド時のネットワークアクセス | 環境の `allowedDomains` リスト（最大50件）で、依存関係の解決に使用できるドメインを制御する | `update-environment` リファレンス |
| エクスプロイト検証 | Continuum は隔離されたサンドボックスで再現可能なエクスプロイトを実行し、概念実証コードと手順を Issue とプルリクエストに添付する | プルリクエストを読める人は誰でも証拠を見られる |
| モデル推論（コードの脆弱性、ペネトレーションテスト） | 地理的範囲内でのリージョン間推論。米国からのリクエストは米国内にとどまる。ペネトレーションテストでは常に有効で、SCP によってルーティングは変わらない | アジアパシフィック（ムンバイ）、アジアパシフィック（ソウル）、アジアパシフィック（シンガポール）、南米（サンパウロ）では、AWS Security Agent は**グローバル**なリージョン間推論を使用し、商用リージョンのいずれにもルーティングされる可能性がある（[レジリエンスページ](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)）。この点を9月30日の記事にあるデータレジデンシーの説明と照らし合わせて検討する |
| ペネトレーションテストのログ | 自分のアカウント内の CloudWatch | FAQ |
| パッケージの判定 | パッケージ URL、呼び出し元のプリンシパル、判定、証拠。45日間保持 | サプライチェーン機能では、コンテンツをモデルのトレーニングに使用しない |
| サービス改善 | 現在、Continuum はサービス改善のためのコンテンツを収集しない。コードの脆弱性については、AWS Organizations の AI サービスオプトアウトポリシーで事前にオプトアウトできる | データ保護ページ |

## 5. デスク上の演習：Learn モードで Finding を追う {#desk-exercise}

このシナリオは架空のものです。リソースの作成も、トラフィックの送信も行いません。

**設定。** `orders-api` は米国西部（オレゴン）の EKS クラスター上で動作し、CloudFront、VPC origin、内部 ALB の背後にあります。その Pod は注文データのエクスポートを格納した1つの S3 バケットを読み取れる EKS Pod Identity ロールを使用します。ノード IMDS の hop limit は1です。リポジトリは GitHub のプライベートリポジトリで、セクション3.1で説明した読み取り専用アクセスを使ってクラスターに接続しています。

**ステップ1：Finding。** 既存のスキャナーが、`orders-api` の image-proxy ハンドラーにサーバーサイドリクエストフォージェリがあると報告しました。Continuum はこれを Finding として取り込みます。次の情報を書き留めてください。ファイルと行番号、CWE、スキャナーが付けた重大度、認証なしでハンドラーにアクセスできるかどうか。

**ステップ2：コンテキスト。** インベントリから経路をたどります。CloudFront -> VPC origin -> 内部 ALB -> ターゲットグループのバインディング -> Pods。次に影響範囲を確認します。Pod のロールはエクスポート用バケットにアクセスできる。Pod から IMDS には到達できない。NetworkPolicy は支払いサービスと S3 エンドポイントへのエグレスを制限している。これらの事実のうち、優先順位を上げるもの、下げるものはどれでしょうか。どれが、証明された経路ではなく、Continuum が推論に使う設定上の情報でしょうか。

**ステップ3：検証。** Continuum は証拠レベルを割り当て、問題を再現できる場合はサンドボックスでエクスプロイトを実行します。修正をレビューする前に、チームがどの証拠を必要とするかを決めてください。静的な証拠、再現されたエクスプロイト、それとも CloudFront 経由でデプロイ済みの経路に対するペネトレーションテストでしょうか。

**ステップ4：Issue とパッチ。** Finding は、重大度、証拠、プルリクエストとして提供されるパッチを伴う Issue に昇格します。Learn モードでは人がレビューしてマージします。Continuum はプルリクエストを追跡し、最新の修復実行で要求されたプルリクエストがすべて対象ブランチにマージされると、その Issue をクローズし、新しい Finding の対象外にします。レビュー用チェックリスト：パッチは拒否リストではなくホストの許可リストを追加しているか、既存のテストに合格するか、Kubernetes マニフェスト、セキュリティグループ、ロードバランサーの設定を変更するか。パッチによって、インターネット向けロードバランサー、パブリック IP、`0.0.0.0/0` ルールを導入してはいけません。

**ステップ5：Enforce への移行を検討する前のガードレール。** 表を埋めてください。左の2列は API リファレンスに基づき、残りは自分たちのポリシーを記入します。

| ガードレール | 現在利用できる制御 | 自分たちの判断 |
| --- | --- | --- |
| この環境ではパッチを一切作成しない | `patchCreationPolicy: DISABLED` | |
| 重大度の高い Finding のみに取り組む | `focusMode: FOCUSED`（既定値は `COMPREHENSIVE`） | |
| スキャンごとの作業量を制限する | `issueBudget.maxIssuesPerScan`（1～1000。0で上限を解除） | |
| ビルド時のエグレスを制限する | `network.allowedDomains` | |
| マージのたびに人の承認を必須にする | Git プロバイダーのブランチ保護（Continuum の設定ではない） | |
| 自動で実行する可能性のある修正クラス | 現在の API では設定不可。ローンチブログでは、将来的な信頼性の条件として、テストカバレッジ、適用範囲の制限、過去の成功率が挙げられている | |
| ロールバックの担当者と時間制限 | プロセス制御 | |

**ステップ6：アカウント外に出る情報。** このシナリオで該当する項目を、セクション4から挙げてください。ソースコード、サンドボックスのエクスプロイト、推論の場所、ログです。リポジトリを接続する前に、データ取り扱いルールと相反する項目がないか判断してください。

**ステップ7：最後まで確認する。** マージ後、エクスポージャーが解消されたことをどう示しますか。再スキャンと、CloudFront 経由で実行するペネトレーションテストを挙げてください。別途、Security Hub Network Scanning に到達可能ポートの Finding が引き続き表示されないことも確認します。これにより、パッチで新しいパブリック経路が開かれていないことは分かりますが、CloudFront の経路そのものをテストしたことにはなりません（[第13章](./13-defense-in-depth-incident-response.md#traffic-inventory)）。

議論のポイント。ステップ2：内部 ALB と NetworkPolicy によって到達範囲は狭まりますが、CloudFront 経由の経路があるため、ハンドラーにはインターネットから到達できます。実際の影響はバケットへのアクセスです。ステップ5：このコースでは、`patchCreationPolicy` を有効に保ち、ブランチ保護を維持し、Continuum のパッチがマージされて取り消されなかった実績を測定できるまでは、無人で実行する修正クラスを許可しないのが妥当です。

## 6. 留意すべき制限事項 {#limits}

- コードの脆弱性、サプライチェーン、エージェント、脅威、Web アプリは、アジアパシフィック（ソウル）では提供されていません。ペネトレーションテストは、AWS Security Agent コンソールと API から利用できます。
- コードの脆弱性に対する Enforce モードは発表されていますが、2026年12月15日時点の API リファレンスには設定項目がありません。
- 到達可能性は設定に基づく推論であり、証明ではありません。
- サプライチェーンのブロックが適用されるのは、そこを経由するインストールだけです。KEV と重大度によるブロックには、独自のルールが必要です。
- エージェント、脅威、Web アプリは招待制プレビューです。アクセスにはリクエストが必要で、動作が変更される場合があります。

## 続けて学ぶ

- [イメージセキュリティ](./07-image-security.md)
- [ランタイムセキュリティ](./08-runtime-security.md)
- [多層防御とインシデント対応](./13-defense-in-depth-incident-response.md)
- [EKS ノードの IAM 権限を IRSA と Pod Identity に移行する](./17-eks-workload-identity-migration.md)
- [章末クイズ](../quizzes/security/18-aws-continuum-quiz.md)

## 参考資料

すべてのページを2026年12月15日に確認しました。

- [AWS Continuum とは](https://docs.aws.amazon.com/continuum/latest/userguide/what-is-continuum.html)
- [コードの脆弱性](https://docs.aws.amazon.com/continuum/latest/userguide/code-vulnerabilities.html)
- [AWS コンテキストの追加](https://docs.aws.amazon.com/continuum/latest/userguide/cv-adding-context.html)
- [Amazon EKS クラスターを AWS Continuum に接続する](https://docs.aws.amazon.com/continuum/latest/userguide/cv-onboard-eks-cluster.html)
- [AWS Continuum を coding agent とともに使用する](https://docs.aws.amazon.com/continuum/latest/userguide/cv-coding-agent-plugin.html)
- [ソフトウェアサプライチェーン](https://docs.aws.amazon.com/continuum/latest/userguide/software-supply-chain.html)と[概念](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)
- [AWS Continuum における GitLab integration のセキュリティ](https://docs.aws.amazon.com/continuum/latest/userguide/gitlab-integration-security.html)
- [Continuum penetration testing と AWS Security Agent の比較](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html)
- [AWS Continuum のデータ保護](https://docs.aws.amazon.com/continuum/latest/userguide/data-protection.html)
- [AWS Continuum のクォータ](https://docs.aws.amazon.com/continuum/latest/userguide/quotas.html)
- [AWS CLI: continuum](https://docs.aws.amazon.com/cli/latest/reference/continuum/index.html)と[update-environment](https://docs.aws.amazon.com/cli/latest/reference/continuum/update-environment.html)
- [AWS Security Agent: レジリエンス（リージョン一覧）](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)、[ペネトレーションテストの作成](https://docs.aws.amazon.com/securityagent/latest/userguide/perform-penetration-test.html)、[CI/CD パイプライン](https://docs.aws.amazon.com/securityagent/latest/userguide/cicd-pentest.html)、[一時停止と再開](https://docs.aws.amazon.com/securityagent/latest/userguide/pause-resume-penetration-test.html)
- [AWS Continuum 製品ページ](https://aws.amazon.com/continuum/)、[FAQ](https://aws.amazon.com/continuum/faqs/)、[料金](https://aws.amazon.com/continuum/pricing/)
- [AWS Security Blog: AWS Security Agent のオンデマンド・ペネトレーションテストが一般提供開始](https://aws.amazon.com/blogs/security/aws-security-agent-on-demand-penetration-testing-now-generally-available/)
- [AWS News Blog: AWS Continuum のコードの脆弱性機能が一般提供開始](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)
- What's New: [6月17日](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-continuum/)、[9月30日](https://aws.amazon.com/about-aws/whats-new/2026/09/aws-continuum-penetration/)、[10月5日](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-penetration-testing/)、[10月22日](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)、[11月19日](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-pause-resume/)、[11月20日](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-cost-estimates/)、12月1日：[継続的なペネトレーションテストと脅威モデリングの一般提供](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-continuous-pentest-ga/)、[OpenAI Daybreak](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-integrates-openai-daybreak/)、[ソフトウェアサプライチェーン](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/)、[エージェント](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/)、[脅威](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/)、[Web アプリ](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-web-app-gated-preview/)
