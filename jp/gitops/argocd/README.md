# ArgoCD

> **レビュー基準**: Argo CD 3.5.2、Argo Rollouts 1.10.0。リリースノートの確認後、Argo CD のマニフェストで固定するバージョンをパッチ 3.5.5 に更新（サンプルは再実行していません）
> **最終更新日**: 2026年12月14日

## 目次
- [ArgoCD とは？](#what-is-argocd)
- [主な利点](#key-benefits)
- [アーキテクチャ概要](#architecture-overview)
- [主要な概念](#core-concepts)
- [ガイド内のナビゲーション](#sub-guide-navigation)
- [クイックスタート](#quick-start)
- [バージョン互換性](#version-compatibility)

## ArgoCD とは？

ArgoCD は、Kubernetes 向けの宣言的な GitOps 継続的デリバリーツールです。Git リポジトリで定義された望ましい状態とクラスター内の実際の状態を同期することで、Kubernetes クラスターへのアプリケーションのデプロイを自動化します。

Argo CD は CNCF Graduated の Argo プロジェクトの一部です。採用されているという事実だけでは、特定のセキュリティ要件や可用性要件に適しているとは判断できません。

![ArgoCD のコントロールプレーンが Repo Server を介して Git、Helm、OCI のソースからマニフェストを取得し、Application Controller がそれらを管理対象の Kubernetes クラスターに調整・同期するアーキテクチャ図。ユーザーは Web UI、CLI、gRPC API を通じて API Server にアクセスする。](../../.gitbook/assets/en-gitops-argocd-overview-0.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-overview-0.html)

## 主な利点

### GitOps ネイティブ

- **Git を唯一の信頼できる情報源として利用**: すべてのアプリケーション構成を Git に保存
- **宣言的なデプロイ**: 望ましい状態を定義すれば、あとは ArgoCD が処理
- **監査証跡**: Git のコミットを通じて、すべての変更の完全な履歴を記録
- **ロールバック**: 保持されている構成リビジョンを再デプロイ。データベースや外部状態の復旧は別途必要

### マルチクラスター管理

- **一元管理**: 1 つの ArgoCD インスタンスから数百のクラスターを管理
- **ApplicationSet**: テンプレートベースのマルチクラスター・デプロイ
- **Cluster Generator**: ラベルに基づいて動的にクラスターを選択

### エンタープライズ対応

- **RBAC**: きめ細かなロールベースのアクセス制御
- **SSO 統合**: OIDC による直接統合、または他の ID プロバイダー向けの対応済み Dex コネクター
- **マルチテナンシー**: Project ベースの分離
- **高可用性**: 本番環境に対応した HA デプロイ

### 開発者エクスペリエンス

- **Web UI**: 視覚的なアプリケーション管理と監視
- **CLI**: 機能が充実したコマンドラインインターフェース
- **通知**: Slack、Teams、メール、Webhook との連携
- **ヘルスモニタリング**: 組み込みおよびカスタムのヘルスチェック

## アーキテクチャ概要

### コアコンポーネント

| コンポーネント | 説明 | レプリカ数（HA） |
|-----------|-------------|---------------|
| **API Server** | すべての API リクエスト、認証、RBAC を処理 | 2+ |
| **Repository Server** | リポジトリのクローン、マニフェストの生成、結果のキャッシュ | 2+ |
| **Application Controller** | アプリケーションを監視し、状態を調整 | 2+（シャーディング） |
| **Redis** | Repo Server と Controller のキャッシュ層 | 3（HA） |
| **Dex** | オプションの ID ブローカー。標準バンドルのインメモリストレージは、レプリカを追加しても安全にスケールできない | 標準バンドルでは 1 |
| **Notification Controller** | イベント発生時に通知を送信 | 1+ |
| **ApplicationSet Controller** | ApplicationSet リソースを管理 | 1+ |

### データフロー

![ユーザーが API Server を通じて ArgoCD アプリケーションを作成し、API Server が Repo Server を介してマニフェストをレンダリングするシーケンス図。その後、Application Controller が調整ループ内で Kubernetes に対して望ましい状態と実際の状態を繰り返し比較し、差異があれば変更を適用する。](../../.gitbook/assets/en-gitops-argocd-overview-1.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-overview-1.html)

## 主要な概念

### Application

Application CRD は ArgoCD の主要なリソースです。次の項目を定義します。
- **Source**: マニフェストの取得元（Git リポジトリ、Helm Chart、OCI）
- **Destination**: デプロイ先（クラスターと namespace）
- **Sync Policy**: 同期の処理方法

### Project

Project は論理的なグループ化とアクセス制御を提供します。
- 使用可能なリポジトリを制限
- デプロイ先のクラスターと namespace を制限
- 許可または禁止するリソースを定義

### ApplicationSet

ApplicationSet を使うと、ジェネレーターによって 1 つの定義から複数のアプリケーションを管理できます。
- **List Generator**: 静的な値のリスト
- **Cluster Generator**: 登録済みクラスターを対象にする
- **Git Generator**: リポジトリのディレクトリやファイルをスキャン
- **Matrix/Merge**: 複数のジェネレーターを組み合わせる

### Sync

同期によって、クラスターの状態を望ましい状態に一致させます。
- **手動 Sync**: ユーザーが実行
- **自動 Sync**: Git の変更時に自動実行
- **Self-Heal**: 差異を自動修正
- **Prune**: 孤立したリソースを削除

## ガイド内のナビゲーション

| ガイド | 説明 |
|-------|-------------|
| [インストール](01-installation.md) | インストール方法、CLI のセットアップ、HA 構成、EKS 統合 |
| [アプリケーション](02-applications.md) | Application CRD、ソースの種類、ヘルスチェック、フック、App of Apps |
| [Sync 戦略](03-sync-strategies.md) | Sync ポリシー、wave、window、差分比較、再試行の構成 |
| [ApplicationSet](04-applicationsets.md) | すべてのジェネレーター、テンプレート、段階的 Sync、マルチクラスターのパターン |
| [トラフィック管理](05-traffic-management.md) | Argo Rollouts、blue-green、canary、分析、Ingress 統合 |
| [Project と RBAC](06-projects-rbac.md) | AppProject、RBAC ポリシー、マルチテナンシー、JWT トークン |
| [セキュリティ](07-security.md) | SSO 統合、シークレット管理、TLS、監査ログ |
| [通知](08-notifications.md) | 通知サービス、トリガー、テンプレート、サブスクリプション |
| [ベストプラクティス](09-best-practices.md) | リポジトリのパターン、パフォーマンス調整、トラブルシューティング、EKS のヒント |
| [Rollouts Experiment 詳説](10-rollouts-experiment.md) | Experiment CRD、一時的な ReplicaSet の検証、AnalysisRun の判定結果 |

## クイックスタート

### 1. ArgoCD をインストールする

これは、HA 構成ではないセルフマネージド環境での評価用サンプルです。互換性のあるクラスター、CRD/RBAC 権限、専用の空の namespace を準備してください。本番環境の HA、認証、アップグレードに関する判断には、[インストールガイド](01-installation.md)を参照してください。

```bash
# Create namespace
kubectl create namespace argocd

# Install ArgoCD
kubectl apply --server-side -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.5/manifests/install.yaml

# Wait for pods to be ready
kubectl wait --for=condition=Ready pods --all -n argocd --timeout=300s
```

### 2. UI にアクセスする

```bash
# Port forward to access locally
kubectl port-forward svc/argocd-server -n argocd 8080:443
```

### 3. 初期パスワードを取得する

```bash
# Retrieve the initial admin password
kubectl -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath="{.data.password}" | base64 -d && echo
```

### 4. CLI でログインする

使用する OS/アーキテクチャに合った CLI をインストールし、[インストールガイド](01-installation.md)に従ってリリースのチェックサムを検証してください。別のターミナルでポートフォワーディングを実行したままにしてください。

```bash
# Install CLI (macOS)
brew install argocd

# Login
argocd login localhost:8080

# Change the bootstrap password
argocd account update-password
kubectl -n argocd delete secret argocd-initial-admin-secret
```

### 5. 最初のアプリケーションをデプロイする

```bash
# Create application via CLI
argocd app create guestbook \
  --repo https://github.com/argoproj/argocd-example-apps.git \
  --path guestbook \
  --dest-server https://kubernetes.default.svc \
  --dest-namespace default

# Sync the application
argocd app sync guestbook
```

または、宣言的に作成します。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: guestbook
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/argoproj/argocd-example-apps.git
    targetRevision: HEAD
    path: guestbook
  destination:
    server: https://kubernetes.default.svc
    namespace: default
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
```

## バージョン互換性

レビュー対象の基準バージョンは **Argo CD 3.5.2 / Helm Chart 10.8.4** です。リリースノートの確認後、マニフェストのサンプルをパッチ 3.5.5 に更新しました（再実行はしていません）。Chart 10.8.4 がデプロイする Argo CD は v3.5.2 のままです。3.5.5 が初めて含まれたのは Chart 10.10.3 です。アプリケーションとインストール用 Chart のバージョンは異なります。Argo CD のパッチ提供対象は直近 3 つのマイナー系列で、より古い系列は EOL です。

### テスト済み Kubernetes バージョンの組み合わせ

| Argo CD | Kubernetes |
|---|---|
| 3.5 | 1.36, 1.35, 1.34, 1.33 |
| 3.4 | 1.35, 1.34, 1.33, 1.32 |
| 3.3 | 1.35, 1.34, 1.33, 1.32 |

これは 3.5.5 リポジトリに記録された上流のテストマトリクスです。Chart の最小 kubeVersion 制約、Kubernetes/EKS のサポート期間、マネージド Argo CD のバージョンポリシーとは異なります。EKS のマイナーバージョンと Argo CD のマイナーバージョンに、一対一の対応関係はありません。

### 最近のリリース

- 3.5.0: **2026年8月4日**にリリース。サーバーの Helm 4 レンダラーなどの変更について、移行ガイダンスを確認してください。
- 3.5.1: 2026年8月12日にリリース。
- 3.5.2: 2026年8月27日にリリース。
- 3.5.3: 2026年9月14日にリリース。バグ修正（ヘルスチェック、Sync の再試行状態、UI）。
- 3.5.4: 2026年10月6日にリリース。**セキュリティパッチリリース**です。Kustomize の remote ref、および Kustomize の Helm config home を介した repo-server でのコマンド実行、Jsonnet import を介した repo-server のファイル読み取り、PreDelete/PostDelete フックによる AppProject の制限回避という、4 件の CRITICAL な問題を修正しています（CVE-2026-77459）。同じ修正は v3.4.10/v3.3.15 にもバックポートされました。動作の変更点として、Kustomize のビルドでは `helmGlobals.configHome` が適用されなくなり、4 MiB を超える OCI マニフェストは拒否されます。アップグレード前に[リリースノート](https://github.com/argoproj/argo-cd/releases/tag/v3.5.4)を確認してください。
- 3.5.5: 2026年10月12日にリリース。バグ修正パッチリリースです（古いマニフェスト、CMP の失敗後に repo-server で発生する goroutine リーク、OCI キャッシュの動作など）。v3.4.11/v3.3.16 も同日に公開されました。[リリースノート](https://github.com/argoproj/argo-cd/releases/tag/v3.5.5)を参照してください。
- 3.5.6: 2026年10月20日にリリース。バグ修正パッチリリースです。v3.4.12（2026年10月21日）と v3.3.17（2026年10月20日）も同じ期間に公開されました。[リリースノート](https://github.com/argoproj/argo-cd/releases/tag/v3.5.6)を参照してください。
- 3.3.18: 2026年10月22日にリリース。3.3 系列向けの**セキュリティ修正**が含まれており、侵害された eMudhra CA 証明書を信頼しないようにします（2026年10月20日に公表された中間 CA の侵害に対する、エコシステム全体での修正）。[リリースノート](https://github.com/argoproj/argo-cd/releases/tag/v3.3.18)を参照してください。
- [3.6.0-rc1](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0-rc1): 3.6 系列の最初のリリース候補で、2026年9月15日に公開されました。本番環境の基準バージョンではありません。
- [3.6.0-rc3](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0-rc3): 3.6 系列のリリース候補で、2026年10月15日に公開されました。同様に、本番環境の基準バージョンではありません。
- [3.6.0-rc4](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0-rc4): 3.6 系列の最新のリリース候補で、2026年10月22日に公開されました。同様に、本番環境の基準バージョンではありません。
- 3.5.7: 2026年11月2日にリリース。バグ修正パッチリリースです。v3.4.13 と v3.3.19 も同日に公開されました。[リリースノート](https://github.com/argoproj/argo-cd/releases/tag/v3.5.7)を参照してください。
- 3.6.0: 2026年11月3日にリリースされた、3.6 系列の GA リリースです（ApplicationSet の段階的 Sync に関するメトリクス/条件と強制更新アノテーション、設定可能な Dex ストレージと TLS 設定、CloudNativePG クラスターの休止/再開アクションなど）。バグ修正パッチ v3.6.1 は2026年11月4日に続いてリリースされました。このドキュメントのレビュー基準は引き続き 3.5.x です。マイナーバージョンを上げる前に、[アップグレードガイダンスとリリースノート](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0)をお読みください。
- 3.6.3: 2026年11月24日にリリース。7 件の勧告に対応する**セキュリティパッチリリース**です。4 件の HIGH な問題は、update 権限がないのに upsert によって既存のリポジトリを上書きできる repository create（GHSA-mfgm-4p7x-3ccr）、認証されていない単一のリクエストで API server がクラッシュする問題（GHSA-w7rw-fg89-2cjf）、Helm Chart のホームリンクを介した保存型 XSS（GHSA-rxm8-qc6h-3c8h）、許可された ApplicationSet namespace を無視する ApplicationSet delete API（GHSA-rvmf-gjc9-wjgq）です。同じ修正は同日に v3.5.9/v3.4.15 にもバックポートされました。**互換性に影響する可能性があります**。Helm のリリース名（`spec.source.helm.releaseName`）はテンプレートとして評価されず、そのまま Helm に渡されるようになったため、有効な Helm リリース名である必要があります。テンプレート構文に依存していた Application では、マニフェストの生成に失敗します。アップグレード前に[リリースノート](https://github.com/argoproj/argo-cd/releases/tag/v3.6.3)を確認してください。
- 3.6.4: 2026年12月2日にリリースされたバグ修正パッチリリースです。v3.5.10 と v3.4.16 は2026年12月1日に公開されました。これらに先立って、11月下旬には dlclark/regexp2 依存関係を CVE-2026-77299 対応のために更新した v3.6.2 と、7 件の勧告に対するセキュリティ修正を含む2026年11月24日の v3.6.3/v3.5.9/v3.4.15 がリリースされています。[リリースノート](https://github.com/argoproj/argo-cd/releases/tag/v3.6.4)を参照してください。
- 3.6.6: 2026年12月10日にリリース。**v3.6.5 はタグ付けされましたが、公開されませんでした**。リリースビルドが失敗したため、バイナリもイメージも存在せず、v3.6.4 の次のリリースは v3.6.6 です。同梱の Helm を 4.3.3 にアップグレードする**セキュリティパッチ**が含まれています（[GHSA-93vf-7wpc-3qjq](https://github.com/helm/helm/security/advisories/GHSA-93vf-7wpc-3qjq)）。Helm は `values.schema.json` 内の外部 `$ref`（`http://`、`https://`、`file://`。サブチャートのスキーマを含む）を解決しなくなりました。そのような `$ref` を使用する Chart ではマニフェストの生成に失敗します。参照先の定義を Chart のスキーマに直接記述するか、すべてのスキーマ検証を無効にする `spec.source.helm.skipSchemaValidation: true` を回避策として使用してください。バグ修正パッチ v3.5.12/v3.4.18（Go 1.26.12、Kustomize 5.8.3）も同じ期間に公開されました。[リリースノート](https://github.com/argoproj/argo-cd/releases/tag/v3.6.6)を参照してください。

### 2026年10月の更新: Argo CD 4.0 のビジョン策定が始まる

[9月30日の CNCF の投稿](https://www.cncf.io/blog/2026/09/30/argocon-north-america-2026-what-to-expect-as-the-argo-community-looks-toward-cd-4-0/)によると、Argo コミュニティは Argo CD 4.0 のビジョン策定を開始しました。また、KubeCon NA と併催される終日・2 トラックのイベント ArgoCon North America 2026 は、最近の進展と今後のバージョンを取り上げるメンテナーの基調講演で幕を開けます。これはロードマップの初期段階における方向性の策定であり、4.0 の機能や時期はまだ確定していません。

### Argo Rollouts

Rollouts は独立した Controller であり、Argo CD を使用せずに利用できます。このレビューでは、バージョン 1.10.0 のドキュメントを使用しています。関連のない製品間でバージョン番号を対応づけるのではなく、Rollouts の CRD/Controller、トラフィックプラグイン、Kubernetes、Argo CD のヘルスチェック統合との互換性を検証してください。

### EKS マネージド Argo CD 機能

Argo CD 向け EKS Capability は、セルフマネージドインストールとは異なる運用モデルです。カスタム構成が適用されるのは、Capability の構成対象 namespace にあり、ラベル `app.kubernetes.io/part-of: argocd` が付いた、**サポート対象の** argocd-cm キーのみです。サポートされていないキーやフラグは無視されます。標準 Lua ライブラリや任意の実行プラグインが使用できるとは想定しないでください。[マネージド構成ガイド](https://docs.aws.amazon.com/eks/latest/userguide/argocd-configure-settings.html)を参照してください。

2026年10月のテストでは、ローカルクラスターでさえ EKS ARN を指定したクラスター Secret を使って登録する必要があり、自動作成された access entry は `AmazonEKSEditPolicy` と `AmazonEKSAdminViewPolicy` の両方をアタッチするまで同期できませんでした。デフォルトの Git ポーリングでは、コミットから Synced になるまで 342～697 秒かかりましたが、GitHub webhook を使うと約 7 秒になりました。サインインに使えるのは IAM Identity Center のみで、CMP と `argocd admin` は利用できず、バージョンは AWS が選択します。以前は利用できなかった Argo CD Notifications は、[2026年11月3日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-argo-cd-notifications/)以降サポートされています。IAM Capability Role を介した Amazon SQS/EventBridge 配信と、AWS Secrets Manager を参照するサードパーティートークンも利用できます。権限、マルチクラスター構成、バージョンへの備え、セルフマネージドとの比較については、[EKS Capabilities](../../eks/13-eks-capabilities.md)を参照してください。

## 次のステップ

1. **[インストールガイド](01-installation.md)**: 本番環境向けに ArgoCD をセットアップする
2. **[アプリケーションガイド](02-applications.md)**: Application CRD について学ぶ
3. **[ApplicationSet ガイド](04-applicationsets.md)**: マルチクラスター・デプロイ

## リソース

- [ArgoCD 公式ドキュメント](https://argo-cd.readthedocs.io/)
- [ArgoCD GitHub リポジトリ](https://github.com/argoproj/argo-cd)
- [Argo Rollouts ドキュメント](https://argoproj.github.io/argo-rollouts/)
- [CNCF Argo プロジェクトページ](https://www.cncf.io/projects/argo/)

## クイズ

学習内容を確認するには、[ArgoCD インストールクイズ](../../quizzes/gitops/argocd/01-installation-quiz.md)に挑戦してください。

### バージョン別レビュー資料

- [Argo CD 3.5.5 でテスト済みの Kubernetes バージョン](https://github.com/argoproj/argo-cd/blob/v3.5.5/docs/operator-manual/tested-kubernetes-versions.md)
- [リリースサポートポリシー](https://github.com/argoproj/argo-cd/blob/v3.5.5/docs/developer-guide/release-process-and-cadence.md)
- [3.5.0 リリース](https://github.com/argoproj/argo-cd/releases/tag/v3.5.0)
- [3.5.2 リリース](https://github.com/argoproj/argo-cd/releases/tag/v3.5.2)
- [3.5.3 リリース](https://github.com/argoproj/argo-cd/releases/tag/v3.5.3)
- [3.5.4 リリース](https://github.com/argoproj/argo-cd/releases/tag/v3.5.4)
- [Chart 10.10.3（Argo CD 3.5.5 を含む最初の Chart）](https://github.com/argoproj/argo-helm/releases/tag/argo-cd-10.10.3)
- [HA コンポーネントの動作](https://github.com/argoproj/argo-cd/blob/v3.5.5/docs/operator-manual/high_availability.md)
