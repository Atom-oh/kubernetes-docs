# Part 3: EKS への MLflow のデプロイ

> **レビュー基準**: MLflow 3.16.0 · community chart 1.11.7、最新リリース 3.18.2 を確認 · 2026-12-19

## ラボ環境のセットアップ

サポート対象の EKS Kubernetes バージョン、互換性のある kubectl、Helm 3、メタデータデータベース、アーティファクトストレージを準備します。`kubectl >=1.34` のような下限だけでは、すべての API サーバーとの互換性は保証されません。実際のクラスターについて、クライアントとサーバーのバージョンスキューポリシーを確認してください。

この章は、ダウンロードした Helm Chart、ネイティブな Helm レンダリング、MLflow 3.16.0 のサーバーソースに基づいています。**AWS のプロビジョニング、RDS 接続、S3 アップロード、EKS へのデプロイが成功することを確認したものではありません。** ローカルの SQLite/API チェックについては[パート 1](01-tracking.md)、Registry のチェックについては[パート 2](02-model-registry.md)を参照してください。

## EKS で MLflow の Tracking Server を実行する理由

サーバー、データベース、アーティファクト、アクセス制御、バックアップ、アップグレードに対する責任を担いながら、Kubernetes のデプロイ、可観測性、IAM のパターンを再利用できます。SageMaker MLflow Apps やその他のマネージドレジストリも選択肢ですが、サポート対象のバージョン、認証、機能、コストが必ずしも同じとは限りません。

チームで共有するからといって、別の新しい RDS リソースや S3 リソースを必ずプロビジョニングする必要があるわけではありません。小規模な SQLite/PVC の演習も可能です。並行性、耐久性、復旧要件に基づいて本番環境のアーキテクチャを選択してください。

## アーキテクチャ

| レイヤー | 確認対象となる責務と状態 |
|---|---|
| HTTP サーバー | SDK API、UI、アーティファクトプロキシ、認証、認可、ホスト/CORS ポリシー、ワーカー |
| メタデータデータベース | experiment/run/metric/model/registry のメタデータ、接続プール、マイグレーション、バックアップ |
| アーティファクトストア | model/data/plot ファイル、バケット/プレフィックス、IAM、暗号化、保持期間 |
| 認証ストア | ユーザー/権限データベース、セッション/署名シークレット、選択した認証方式で使用するキャッシュ |
| オプション機能の状態 | 有効化したジョブ、トレーシング/評価、またはゲートウェイ機能が使用するキュー、キャッシュ、一時ファイル |

PostgreSQL と S3 を使っても、すべての機能がステートレスになるわけではありません。たとえば、Pod ごとの基本認証用 SQLite データベースでは、レプリカ間でユーザーや権限が異なることがあります。OIDC プラグインのキャッシュとジョブストレージも個別に確認してください。

SQLite はリレーショナルデータベースであり、書き込みを直列化して複数のプロセスをサポートします。2 人目のユーザーが接続しただけで直ちに失敗するわけではありません。ただし、Pod ごとに別々の SQLite ファイルは共有データベースではありません。また、ファイルを共有する場合も、書き込み、ファイルシステムのロック、復旧に関する制約があります。本番環境で PostgreSQL を選ぶ際は、これらの要件と照らし合わせてください。

![保護されたアクセスを通じて、メタデータ/認証データベースと S3 アーティファクトを使用する MLflow サーバーに接続します。S3 の IAM 権限と PostgreSQL のログイン権限は別々です。レプリカをスケールする前に、共有状態を外部化します。](../../.gitbook/assets/en-ai-ml-mlflow-03-eks-deployment-0.png)

[インタラクティブ図](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-mlflow-03-eks-deployment-0.html)

## インストール方法とバージョンの固定

| 方法 | 確認した内容 |
|---|---|
| Community Helm Chart | `community-charts/mlflow` 1.11.7 をダウンロードしてレンダリング。appVersion は 3.16.0、デフォルトイメージは `burakince/mlflow` |
| MLflow リポジトリの Helm Chart | `v3.16.0/charts` には、appVersion 3.15.2 の Helm Chart 0.1.1 が含まれています。ソースタグ、Helm Chart のバージョン、イメージのバージョンはそれぞれ異なります |
| 直接マニフェストを使用 | ファイルベースの認証情報の受け渡し、ネットワーク、認証、マイグレーションのポリシーを直接制御する必要がある場合の選択肢 |

上流リポジトリのソースがあることは、同じバージョンの OCI パッケージが公開されている証明にはなりません。レビュー時に公式 OCI Helm Chart 0.1.1 の pull は `not found` となったため、ここでは確認済みのインストールコマンドとして紹介していません。

以下のコマンドでは、Helm Chart のデフォルト値を検出、ダウンロード、レンダリングして確認します。下記のチェックを参考に、本番環境用の values は別途準備してください。

```bash
helm repo add community-charts https://community-charts.github.io/helm-charts
helm repo update community-charts
helm show chart community-charts/mlflow --version 1.11.7
helm pull community-charts/mlflow --version 1.11.7 --untar --untardir ./vendor
helm show values community-charts/mlflow --version 1.11.7 > values.reference.yaml
helm template mlflow ./vendor/mlflow --namespace mlflow -f values.reference.yaml > rendered.yaml
```

適用する前に、レンダリングされたイメージ/ダイジェスト、ServiceAccount、認証情報の受け渡し、CLI 引数、プローブ、Service、Ingress を確認します。この Helm Chart のデフォルトは upstream の MLflow イメージではなくコミュニティ提供のイメージです。そのデータベースドライバー、AWS SDK、認証プラグインも確認してください。

### Helm Chart 1.11.7 の重要なデフォルト値

- デフォルト値には `replicaCount: 1`、`auth.enabled: false`、`ingress.enabled: false` が含まれます。
- `backendStore.defaultSqlitePath: ":memory:"` は、インメモリのメタデータを設定します。**これは upstream CLI の新しい SQLite ファイルのデフォルト値とは異なります。** Helm Chart をデフォルト設定でインストールしても、永続性のある本番サービスにはなりません。
- 外部 PostgreSQL には `backendStore.postgres.*` を使用します。認証情報の参照には `backendStore.existingDatabaseSecret.*` を使用します。
- `artifactRoot.proxiedArtifactStorage: true` と併せて `artifactRoot.s3.*` を確認してください。ネイティブレンダリングでは `--artifacts-destination=s3://...` と `--serve-artifacts` が生成されました。
- 基本認証データベースの設定は、別の `auth.postgres.*` にあります。Tracking データベースを変更しても、認証状態が自動的に共有されるわけではありません。
- `backendStore.databaseMigration: true` を設定すると、Pod の init-container パスが追加されます。複数のレプリカで同時にマイグレーションを実行する前に、バックアップ、調整された単一のマイグレーション段階、互換性チェックを計画してください。

実際の値と Secret を設定せずに名前を埋めるだけでは、本番環境の準備は完了しません。この Helm Chart では、一部のデータベース/認証情報が**コンテナ環境変数**を通じて渡されます。SecretKeyRef を使えば Git への平文値の記録は避けられますが、プロセス環境への露出はなくなりません。ポリシーで環境変数内のシークレット値が禁止されている場合は、Secrets Manager/SSM または同等のストアから提供する認証情報ファイルと、それらのファイルを使用するデプロイを準備してください。静的な AWS キーを Helm values やイメージに含めないでください。

## IAM とデータベース認証

S3 権限は、対象のバケット/プレフィックスに限定してください。実際の操作に応じて、`GetObject`、`PutObject`、一覧表示、マルチパート、KMS の各権限を確認します。プロキシモードではサーバーの AWS 権限を使い、直接アーティファクトモードではクライアントの権限を使います。サーバーのフラグを変更しただけでは、既存の experiment URI は書き換えられません。

EKS Pod Identity を利用するには、Agent、association、サポート対象の SDK が必要であり、対象となるのは Linux EC2 ワーカーです。Fargate や Windows の Pod で必ず利用できるわけではありません。サポートされている構成では IRSA も選択肢になります。ServiceAccount 名やアノテーションを 1 つ指定しただけでは、IAM の信頼関係、association、SDK の設定は完了しません。

S3 用の IAM ロールがあっても、PostgreSQL へのログインが自動的に認可されるわけではありません。データベースのネットワークアクセス、TLS 検証、ユーザー/認証情報、または個別に構成された IAM データベース認証を確認してください。意図せずノードロールの認証情報にフォールバックしないよう、IMDS と SDK の設定も確認してください。

## サーバーアクセスとヘルスチェック

ClusterIP、プライベート ALB、TLS はネットワークやトランスポートを制御するものであり、ユーザーごとの MLflow 権限に代わるものではありません。ALB を直接公開してよいと決めつけず、組織で保護された Ingress アーキテクチャを使用してください。

実際の呼び出し元に合わせて、MLflow 3.16.0 の `allowed_hosts` と CORS origin を設定してください。この community Helm Chart では、対応する CLI 引数を `extraArgs.allowedHosts` と `extraArgs.corsAllowedOrigins` で設定します。Host/CORS の制限は、ログインや認可の代わりにはなりません。

3.16.0 では基本認証のデフォルトが fail-closed の認可動作に変更されました。バージョン 3.16.1 では同梱のデフォルト管理者パスワードが削除されたため、デフォルトの認証情報に依存しないでください。起動前に、承認済みの管理者パスワードと認証設定を明示的に構成してください。この章の Helm Chart と MLflow 3.16.0 の組み合わせは、3.16.1 または 3.17.x で再検証されていません。また、3.17.0 以降に移行する場合は SQL バックエンドのスキーマアップグレードが必要です。

確認済みのヘルスエンドポイントは **`/health`** で、`"OK", 200` を返す実装です。これは HTTP プロセスが応答するかを確認するものであり、RDS/S3 接続やユーザー認可を継続的に確認するものではありません。このリリースでは、ヘルスエンドポイントはホスト検証の対象外です。`static-prefix`、Ingress の書き換え、プラグインを使用する場合は、実際のサービスパスを確認してください。

## 運用上の注意事項

レプリカをスケールする前に、メタデータ/認証データベース、セッションシークレット、有効化したキュー/キャッシュを共有するか外部化し、フェイルオーバーをテストしてください。その後、トポロジー分散、PDB、readiness、リソース制限を適用します。Pod が 2 つあるだけで高可用性が保証されるわけではありません。

1 回の API 呼び出しが必ず 1 回の SQL 書き込みになるとは限りません。バッチロギング、トランザクション、トレースの有効ペイロード、メトリクス履歴、ワーカーごとの接続プールを併せて測定してください。レプリカ/ワーカー全体の接続プール数を合算してください。単一のプールの設定だけでは、データベースが必要とする総接続数は把握できません。

Aurora Serverless v2 は、設定した容量範囲と接続、I/O、トランザクションの制約の範囲内で動作します。無制限の負荷急増を吸収するものでも、コスト低下を保証するものでもありません。実測した負荷と復旧要件に基づいて、プロビジョンド RDS/Aurora と比較してください。

メタデータ/認証データベースとアーティファクトをまとめてバックアップし、復元をテストしてください。`mlflow gc` などの恒久削除ツールは、定期的なクリーンアップに追加するのではなく、保持ポリシーに照らして確認してください。モデルのエイリアス変更とサービングの再デプロイも、それぞれ別の操作です。

## 主な情報源

- [MLflow 3.16.1 パッチリリース](https://github.com/mlflow/mlflow/releases/tag/v3.16.1)
- [MLflow 3.16.0 レビュー基準](https://github.com/mlflow/mlflow/releases/tag/v3.16.0)
- [Tracking Server のアーキテクチャ](https://mlflow.org/docs/3.16.0/self-hosting/architecture/tracking-server/)
- [Community Helm Chart](https://github.com/community-charts/helm-charts/tree/main/charts/mlflow)
- [MLflow リポジトリの Helm Chart](https://github.com/mlflow/mlflow/tree/v3.16.0/charts)
- [サーバーのヘルスチェック実装](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/server/__init__.py)
- [EKS Pod Identity の制限事項](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- [SQLite のユースケースと並行性](https://www.sqlite.org/whentouse.html)
- [Aurora Serverless v2 の容量設定](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2.setting-capacity.html)

[メインページ](README.md) · [クイズ](../../quizzes/ai-ml/mlflow/03-eks-deployment-quiz.md)
