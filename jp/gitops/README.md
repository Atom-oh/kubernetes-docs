# GitOps

> **最終更新日**: 2026年12月19日

## 目次
- [GitOpsとは？](#what-is-gitops)
- [基本原則](#core-principles)
- [プッシュモデルとプルモデル](#push-vs-pull-model)
- [GitOpsツールの概要](#gitops-tools-overview)
- [ツール選定ガイド](#tool-selection-guide)
- [Amazon EKSでのGitOps](#gitops-on-amazon-eks)
- [始め方](#getting-started)

## GitOpsとは？

GitOpsは、インフラストラクチャ管理にインフラ自動化のためのDevOpsのベストプラクティス（バージョン管理、コラボレーション、コンプライアンス、CI/CDなど）を適用する運用フレームワークです。この用語は2017年にWeaveworksが提唱し、その後、クラウドネイティブアプリケーションのデプロイ手法としてCNCFに認められるようになりました。

GitOpsの中核では、Gitリポジトリを宣言的なインフラストラクチャおよびアプリケーション設定の唯一の信頼できる情報源として使用します。望ましい状態への変更はGitのコミットを通じて行われ、自動化されたプロセスによって実際のシステム状態が宣言された状態と一致するようにします。

![開発者が変更をGitにプッシュし、GitOpsエージェントがそれを監視してKubernetesクラスターに反映し、クラスターが状態をエージェントに報告する仕組みを示すアーキテクチャ図。](../.gitbook/assets/en-gitops-readme-10.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-readme-10.html)

### 歴史と発展

| マイルストーン | 確認済みのプロジェクト沿革 |
|---|---|
| Flux | 2019年7月にCNCF Sandboxに参加、2021年3月にIncubatingに昇格、2022年11月30日にGraduated |
| Argoプロジェクト | 2020年3月にCNCF Incubatingに参加、2022年12月6日にGraduated |
| OpenGitOps | バージョン付きの原則を公開。公開済みの文書と、作業中のmainブランチを区別する |

### CNCF OpenGitOpsの定義

OpenGitOpsプロジェクトは、次の4つの原則によってGitOpsを定義しています。

1. **宣言的である**: GitOpsで管理するシステムでは、望ましい状態を宣言的に表現する必要がある
2. **バージョン管理され、不変である**: 望ましい状態は、不変性とバージョン管理が保証され、完全なバージョン履歴が保持される方法で保存される
3. **自動的にプルされる**: ソフトウェアエージェントが、ソースから望ましい状態の宣言を自動的にプルする
4. **継続的に調整される**: ソフトウェアエージェントが実際のシステム状態を継続的に監視し、望ましい状態を適用しようとする

## 基本原則

Gitの履歴には望ましい設定が記録されます。Gitでrevertしても、データベースのマイグレーション、削除されたデータ、外部の状態は復元されません。Argo CDの自動同期、prune、selfHealはそれぞれ独立した設定です。GitOpsとは、調整を試みる制御ループを指します。

### 宣言的な設定

インフラストラクチャ、アプリケーション、ポリシー、設定など、すべてをコードとして定義します。これにより、次のことが可能になります。

- **再現性**: バージョン管理された設定に加え、利用可能なアーティファクト、シークレット、データがあれば、環境を再作成できる
- **監査可能性**: 設定履歴を保持できる。ただし、実行時やAPIの監査ログは別途収集する必要がある
- **一貫性**: 共通のベースを使用し、環境ごとの差異を明示してレビューできる

```yaml
# Example: Declarative application state
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-app
  labels:
    app: web-app
    version: v1.2.3
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web-app
  template:
    metadata:
      labels:
        app: web-app
    spec:
      containers:
      - name: web-app
        image: myregistry/web-app:v1.2.3
        ports:
        - containerPort: 8080
```

### 信頼できる唯一の情報源としてのGit

Gitリポジトリには、システム全体の望ましい状態を保存します。

- **アプリケーション設定**
- **インフラストラクチャの定義**
- **セキュリティポリシー**
- **環境固有の設定**

### 自動調整

GitOpsエージェントは、継続的に次の処理を行います。

1. Gitリポジトリを監視して変更を検出する
2. 望ましい状態と実際の状態を比較する
3. システムを準拠した状態にするために変更を適用する
4. 状態とドリフトを報告する

### 自己修復システム

調整の試行は、同期/self-healポリシー、権限、ヘルス状態に依存します。たとえば、Argo CDの自動同期とselfHealには設定が必要です。インストールしただけで、手動変更がすべて元に戻ったり、失われたデータが復旧したりするわけではありません。

## プッシュモデルとプルモデル

従来のプッシュ型デプロイと、プル型のGitOpsを比較します。CIから`kubectl apply`を実行するだけのパイプラインでは、それだけでOpenGitOpsの自動プルと継続的な調整の原則を満たすことはできません。

![従来のプッシュ型CI/CDではパイプラインが変更をクラスターに直接適用し、GitOpsのプルモデルではエージェントがGitを監視して自ら変更を適用する様子を対比したフローチャート。](../.gitbook/assets/en-gitops-readme-11.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-readme-11.html)

### プッシュモデル

従来のプッシュモデルでは、次のようになります。
- CI/CDパイプラインがクラスターに直接アクセスする
- CIシステムに認証情報を保存する
- クラスター外部から変更をプッシュする

**デメリット:**
- CIシステムにクラスターの認証情報が必要
- 誰が変更を加えたか監査しにくい
- ドリフトを自動検出できない

### プルモデル（推奨）

GitOpsのプルモデルでは、次のようになります。
- エージェントはターゲットクラスター、または別の管理クラスターで稼働する
- エージェントがGitから変更をプルする
- 管理クラスターのエージェントにも、リモートのターゲットへの認証済みネットワーク/APIアクセスが必要

**メリット:**
- CIに保持するターゲットクラスターの認証情報を減らせる。エージェントには引き続きソース/APIへのアクセス権限が必要
- Gitに完全な監査証跡が残る
- ドリフトの自動検出と修正
- ファイアウォールの内側でも動作する

## GitOpsツールの概要

### ArgoCD

[ArgoCD](argocd/README.md)は、Kubernetes向けの宣言的なGitOps継続的デリバリーツールです。

**主な機能:**
- 可視化のためのWeb UI
- マルチクラスター対応
- SSO連携
- ロールバック機能
- ヘルス状態の監視
- フリート管理用のApplicationSet

**最適な用途:** 視覚的な管理、マルチクラスターへのデプロイ、エンタープライズ機能を求めるチーム

### FluxCD

FluxCDは、オープンで拡張性の高い、Kubernetes向け継続的デリューションソリューション群です。

**主な機能:**
- 軽量でモジュール化されている
- HelmとKustomizeをネイティブにサポート
- イメージの自動化
- マルチテナンシー
- 通知コントローラー

**最適な用途:** CLI中心の軽量なソリューションや、イメージ自動化ワークフローを好むチーム

### Jenkins X / JayeX

Jenkins X / JayeXは、Kubernetes上のクラウドネイティブアプリケーション向けにCI/CDを提供します。

**主な機能:**
- CI/CDパイプラインの自動化
- プレビュー環境
- GitOpsによるプロモーション
- Tektonベースのパイプライン

**評価に適した用途:** CI/CDとプレビュー環境のワークフローを統合したい場合。Jenkins X / JayeXは、単にGitOpsを有効化したJenkinsではありません

### 比較表

| 要件 | Argo CD | Flux |
|---|---|---|
| デフォルトのUI | 組み込みのWeb UIとCLI | コアコントローラー/CLI。エコシステムのUIはオプション |
| Helmの動作 | helm templateを使用。リソースのライフサイクルはArgo CDが管理 | Helm ControllerがHelmリリースのライフサイクルを管理 |
| イメージの更新 | Argo CD Image Updaterは別途必要 | Image Reflector/Automationコントローラーをオプションで利用 |
| マルチテナンシー | AppProjects、RBAC、デプロイ先/ソースの制限 | Kubernetes RBAC、ServiceAccountの偽装、名前空間をまたぐ制限 |
| OCIソース | 汎用OCI/Helmソースに対応。レイヤー/メディアタイプを検証する | OCIRepository/Helmソースに対応。検証/レイヤーの設定を確認する |
| 処理能力 | アプリケーション数/クラスター数と調整負荷を測定する | インストール済みコントローラー、ソース、調整負荷を測定する |

## ツール選定ガイド

### 次の場合はArgoCDを選ぶ

- 運用向けの視覚的なダッシュボードが必要
- マルチクラスター管理が必要
- エンタープライズ向けのSSO/RBACが重要
- チームがUIベースのワークフローを好む
- フリート管理にApplicationSetが必要

### 次の場合はFluxCDを選ぶ

- 軽量でモジュール化されたアーキテクチャを好む
- イメージ自動化が主な要件である
- CLI中心のワークフローを好む
- リソースの制約が懸念される
- Helm Controllerとの緊密な連携が必要

### 選定の枠組み

この図は選定時の問いを示すものであり、各ツールが特定の機能に限定されることを示すものではありません。表と実際のユースケースに即した試験を参考に、現在の機能、認可の境界、運用コストを比較してください。

![Web UIの必要性、マルチクラスターの適用範囲、RBAC要件、イメージ自動化の優先度、軽量な構成の優先度に基づいて、ArgoCD、FluxCD、またはいずれかを選ぶ判断を導く決定木。](../.gitbook/assets/en-gitops-readme-12.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-readme-12.html)

## Amazon EKSでのGitOps

### EKS固有の考慮事項

Amazon EKSでGitOpsを実装する場合は、次の点を考慮してください。

#### IAM連携

ServiceAccountのアノテーションだけでは、IAMアクセスは確立されません。IRSAのOIDCプロバイダー/信頼ポリシー/SDKサポート、またはEKS Pod Identityの関連付けを設定してください。AWS APIの権限と、ターゲットKubernetes APIの認証/RBACは別個のものです。

AWS APIに安全にアクセスするには、IAM Roles for Service Accounts (IRSA)を使用します。

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: gitops-controller
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/GitOpsRole
```

#### マルチアカウントアーキテクチャ

![管理アカウント内のArgoCDがGitから読み取り、アカウント間接続を通じて、開発、ステージング、本番環境の各アカウントにあるEKSクラスターを調整する様子を示すアーキテクチャ図。](../.gitbook/assets/en-gitops-readme-13.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-readme-13.html)

#### AWSサービスとの連携

GitOpsでは、次の方法でAWSリソースを管理できます。

- **AWS Controllers for Kubernetes (ACK)**: AWSサービス向けのネイティブなK8s CRD
- **Crossplane**: マルチクラウドのリソースプロビジョニング
- **Terraform Controller**: GitOpsによるTerraformの状態管理

### 推奨アーキテクチャ

```
├── infrastructure/
│   ├── base/                    # Shared infrastructure
│   │   ├── vpc/
│   │   ├── eks/
│   │   └── iam/
│   └── environments/
│       ├── dev/
│       ├── staging/
│       └── production/
├── applications/
│   ├── base/                    # Application base configs
│   └── overlays/
│       ├── dev/
│       ├── staging/
│       └── production/
└── platform/
    ├── argocd/                  # GitOps tooling
    ├── monitoring/              # Observability stack
    └── security/                # Security policies
```

## 始め方

### ArgoCDクイックスタート

互換性のあるKubernetesバージョンを使用し、専用の空の名前空間を用意して、CRD/RBAC用のクラスター権限を確保してください。この非HAインストール例では、Argo CD 3.5.13を固定して使用します。本番環境に導入する前に、完全版の[インストールガイド](argocd/01-installation.md)を確認してください。初期管理者の認証情報は変更し、使用後にブートストラップ用Secretを削除する必要があります。

1. **ArgoCDをインストールする:**
   ```bash
   kubectl create namespace argocd
   kubectl apply --server-side -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.13/manifests/install.yaml
   ```

2. **UIにアクセスする:**
   ```bash
   kubectl port-forward svc/argocd-server -n argocd 8080:443
   ```

3. **初期パスワードを取得する:**
   ```bash
   kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d
   ```

ArgoCDの詳細なセットアップについては、[ArgoCDのドキュメント](argocd/README.md)を参照してください。

### FluxCDクイックスタート

`GITHUB_ORG`/`GITOPS_REPOSITORY`、ドキュメントに記載されたGitHub認証、Kubernetes権限を準備してください。ブートストラップではGitに書き込みを行い、クラスターコントローラーをインストールします。個人所有者の場合に限り`--personal`を追加し、必要に応じてオプションのイメージ自動化コントローラーを明示的に選択してください。

1. **Flux CLIをインストールする:**
   ```bash
   curl --fail --location https://fluxcd.io/install.sh -o install-flux.sh
   # Review the script and select a supported version before running it.
   sudo bash install-flux.sh
   ```

2. **Fluxをブートストラップする:**
   ```bash
   flux bootstrap github \
     --owner="$GITHUB_ORG" \
     --repository="$GITOPS_REPOSITORY" \
     --path=clusters/my-cluster
   ```

FluxCDの詳細なセットアップについては、FluxCDのドキュメントを参照してください。

## セクション内の案内

| トピック | 説明 |
|-------|-------------|
| [ArgoCD](argocd/README.md) | インストール、アプリケーション、同期戦略などを網羅したArgoCDの完全ガイド |
| [FluxCD](02-fluxcd.md) | FluxCDのセットアップ、ソースコントローラー、イメージ自動化 |

## 参考資料

- [CNCF GitOpsワーキンググループ](https://github.com/cncf/tag-app-delivery/tree/main/gitops-wg)
- [OpenGitOpsプロジェクト](https://opengitops.dev/)
- [GitOpsの原則](https://www.gitops.tech/)

## クイズ

学んだ内容を確認するため、次のクイズに挑戦してください。
- [ArgoCDクイズ](../quizzes/gitops/01-argocd-quiz.md)
- [FluxCDクイズ](../quizzes/gitops/02-fluxcd-quiz.md)
- [GitOps比較クイズ](../quizzes/gitops/03-gitops-comparison-quiz.md)

### 参照資料

- [OpenGitOpsの原則](https://github.com/open-gitops/documents/blob/v1.0.0/PRINCIPLES.md)
- [Argoプロジェクトの成熟度](https://www.cncf.io/projects/argo/)
- [Fluxプロジェクトの成熟度](https://www.cncf.io/projects/flux/)
- [Argo CDのOCIソース](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/)
- [Argo CDの自動同期](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)
- [Fluxのマルチテナンシー](https://fluxcd.io/flux/installation/configuration/multitenancy/)
- [Fluxエコシステム](https://fluxcd.io/ecosystem/)
- [JayeXプロジェクト](https://jayex.io/v3/about/)
