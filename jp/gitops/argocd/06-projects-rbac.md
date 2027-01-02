# ArgoCD Projects と RBAC

> **レビュー対象**: Argo CD 3.5.2。パッチ 3.5.13 に更新（例は再実行していません）
> **最終更新日**: 2026年12月19日

## 目次
- [AppProject の概要](#appproject-overview)
- [デフォルトプロジェクト](#default-project)
- [カスタムプロジェクト](#custom-projects)
- [RBAC の設定](#rbac-configuration)
- [マルチテナンシーのパターン](#multi-tenancy-patterns)
- [CI/CD 用 JWT トークン](#jwt-tokens-for-cicd)
- [孤立リソースの監視](#orphaned-resource-monitoring)

## AppProject の概要

AppProject は Application を論理的にグループ化し、デプロイできるリソース、デプロイ先、管理者を制御するアクセス制御を定義します。

AppProject は、ソース、宛先、レンダリングされたリソースの種類、Argo CD API の権限を制限します。Kubernetes RBAC、Pod Security Admission、NetworkPolicy、ResourceQuota に取って代わるものではありません。Pod の種類を拒否しても、Deployment が特権 Pod を作成することは防げません。

実際のリポジトリ URL、グループ、登録済みクラスター、Namespace を指定してください。プラットフォーム管理者はアプリケーションの Namespace を事前に作成し、そのセキュリティポリシーとクォータポリシーを管理します。以下のチーム別・環境別プロジェクトではクラスター範囲のリソースを許可していません。別個のプラットフォームプロジェクトは、信頼された管理者向けです。完全なプロジェクト例はそれぞれ独立した選択肢であり、同じ名前のものも含まれます。

### 主な機能

| 機能 | 説明 |
|---------|-------------|
| ソースの制限 | 使用できる Git リポジトリを制限する |
| 宛先の制限 | 対象クラスターと Namespace を制限する |
| リソースの許可リスト／拒否リスト | 作成可能な K8s リソースを制御する |
| ロール定義 | プロジェクト固有の RBAC ロールを定義する |
| 同期ウィンドウ | Application を同期できる時間帯を定義する |

### AppProject の設定例

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: my-project
  namespace: argocd
  finalizers:
  - resources-finalizer.argocd.argoproj.io
spec:
  description: Project description
  sourceRepos:
  - https://github.com/myorg/*
  - https://stefanprodan.github.io/podinfo
  destinations:
  - namespace: my-app-*
    server: https://kubernetes.default.svc
  - namespace: my-project-*
    server: https://production.k8s.local
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
  - group: '*'
    kind: '*'
  namespaceResourceBlacklist:
  - group: ''
    kind: LimitRange
  - group: ''
    kind: ResourceQuota
  roles:
  - name: developer
    description: Developer access
    policies:
    - p, proj:my-project:developer, applications, get, my-project/*, allow
    - p, proj:my-project:developer, applications, sync, my-project/*, allow
    groups:
    - my-org:developers
  syncWindows:
  - kind: allow
    schedule: 0 9 * * 1-5
    duration: 8h
    applications:
    - '*'
    timeZone: Asia/Seoul
  orphanedResources:
    warn: true
    ignore:
    - group: ''
      kind: ConfigMap
      name: kube-root-ca.crt
```

## デフォルトプロジェクト

ArgoCD は、すべてのソース、宛先、リソースの種類を許可するデフォルトプロジェクトを作成します。このプロジェクトは制限できますが、削除はできません。

### デフォルトプロジェクトの仕様

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: default
  namespace: argocd
spec:
  description: Default project
  sourceRepos:
  - '*'
  destinations:
  - namespace: '*'
    server: '*'
  clusterResourceWhitelist:
  - group: '*'
    kind: '*'
```

### デフォルトプロジェクトを使用する場面

- 開発環境
- 簡単なテスト
- マルチテナンシーの要件がない小規模チーム

### デフォルトプロジェクトの制限

本番環境では、デフォルトプロジェクトを制限してください。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: default
  namespace: argocd
spec:
  description: Restricted default project
  sourceRepos: []
  destinations: []
  sourceNamespaces: []
  clusterResourceWhitelist: []
  namespaceResourceBlacklist:
  - group: '*'
    kind: '*'
```

## カスタムプロジェクト

### チーム別プロジェクト

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-frontend
  namespace: argocd
spec:
  description: Frontend team project
  sourceRepos:
  - https://github.com/myorg/frontend-*
  - https://github.com/myorg/shared-libs
  destinations:
  - namespace: frontend-*
    server: https://kubernetes.default.svc
  - namespace: frontend-*
    server: https://staging.k8s.local
  - namespace: frontend-*
    server: https://production.k8s.local
  clusterResourceWhitelist: []
  roles:
  - name: admin
    description: Project admin
    policies:
    - p, proj:team-frontend:admin, applications, *, team-frontend/*, allow
    - p, proj:team-frontend:admin, repositories, *, team-frontend/*, allow
    groups:
    - myorg:frontend-leads
  - name: developer
    description: Developer access
    policies:
    - p, proj:team-frontend:developer, applications, get, team-frontend/*, allow
    - p, proj:team-frontend:developer, applications, sync, team-frontend/*, allow
    - p, proj:team-frontend:developer, applications, action/apps/Deployment/restart, team-frontend/*, allow
    groups:
    - myorg:frontend-devs
  - name: viewer
    description: Read-only access
    policies:
    - p, proj:team-frontend:viewer, applications, get, team-frontend/*, allow
    groups:
    - myorg:frontend-viewers
```

### 環境別プロジェクト

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: production
  namespace: argocd
spec:
  description: Production environment project
  sourceRepos:
  - https://github.com/myorg/gitops-prod
  destinations:
  - namespace: prod-*
    server: https://production.k8s.local
  - namespace: prod-*
    server: https://production-dr.k8s.local
  clusterResourceWhitelist: []
  namespaceResourceBlacklist:
  - group: ''
    kind: ResourceQuota
  - group: ''
    kind: LimitRange
  syncWindows:
  - kind: allow
    schedule: 0 9 * * 1-5
    duration: 8h
    applications:
    - '*'
    manualSync: true
    timeZone: Asia/Seoul
  roles:
  - name: sre
    description: SRE team with full access
    policies:
    - p, proj:production:sre, applications, *, production/*, allow
    groups:
    - myorg:sre-team
  - name: deployer
    description: CI/CD deployment access
    policies:
    - p, proj:production:deployer, applications, sync, production/*, allow
    - p, proj:production:deployer, applications, get, production/*, allow
```

### プラットフォームインフラストラクチャプロジェクト

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: platform
  namespace: argocd
spec:
  description: Platform infrastructure components
  sourceRepos:
  - https://github.com/myorg/platform-*
  - https://prometheus-community.github.io/helm-charts
  - https://grafana-community.github.io/helm-charts
  - https://charts.jetstack.io
  - docker.io/envoyproxy
  destinations:
  - namespace: kube-system
    server: https://dev-cluster.example.com
  - namespace: kube-system
    server: https://staging-cluster.example.com
  - namespace: kube-system
    server: https://prod-cluster.example.com
  - namespace: monitoring
    server: https://dev-cluster.example.com
  - namespace: monitoring
    server: https://staging-cluster.example.com
  - namespace: monitoring
    server: https://prod-cluster.example.com
  - namespace: logging
    server: https://dev-cluster.example.com
  - namespace: logging
    server: https://staging-cluster.example.com
  - namespace: logging
    server: https://prod-cluster.example.com
  - namespace: envoy-gateway-system
    server: https://dev-cluster.example.com
  - namespace: envoy-gateway-system
    server: https://staging-cluster.example.com
  - namespace: envoy-gateway-system
    server: https://prod-cluster.example.com
  - namespace: cert-manager
    server: https://dev-cluster.example.com
  - namespace: cert-manager
    server: https://staging-cluster.example.com
  - namespace: cert-manager
    server: https://prod-cluster.example.com
  clusterResourceWhitelist:
  - group: '*'
    kind: '*'
  roles:
  - name: platform-admin
    description: Platform team admin
    policies:
    - p, proj:platform:platform-admin, applications, *, platform/*, allow
    - p, proj:platform:platform-admin, clusters, *, platform/*, allow
    - p, proj:platform:platform-admin, repositories, *, platform/*, allow
    groups:
    - myorg:platform-team
```

### スコープの解釈と検証

- AppProject の宛先は `(server OR 登録名) AND namespace` に一致します。クラスター識別子を両方指定しても、AND 条件が追加されるわけではありません。これらの例では server のみを使っています。一方、Application の宛先では server または name のどちらかを選ぶ必要があります。
- ResourceQuota と LimitRange は Namespace スコープです。clusterResourceBlacklist ではこれらをブロックできません。Argo CD のデプロイ経路には namespaceResourceBlacklist を使用してください。
- namespaceResourceWhitelist を省略すると、Namespace スコープの種類はデフォルトで許可されます。明示的な許可リストと拒否リストは併せて評価されます。クラスター範囲の種類には許可リストが必要です。Argo CD 3.5.4 では、クラスターリソースリストで名前パターンもサポートされています。
- Namespace の管理を委任する場合は、その名前も制限してください（group:'', kind:Namespace, name:team-a-*）。この設定でも Namespace のラベル変更は許可されます。テナントの境界を守るには、事前プロビジョニングと Admission 制御のほうが安全です。
- manualSync は許可ウィンドウ外での手動例外を許可しますが、自動同期を無効にするものでも、例外をオンコールロールだけに限定するものでもありません。同期の章で、重複する拒否ウィンドウと明示的なタイムゾーンを確認してください。
- default を制限する前に、既存の Application を明示的なプロジェクトに移し、アクセスを検証してください。

## RBAC の設定

ArgoCD RBAC は `argocd-rbac-cm` ConfigMap で設定します。

### RBAC ポリシーの構文

```
p, <subject>, <resource>, <action>, <object>, <effect>
g, <subject>, <role>
```

| フィールド | 説明 |
|-------|-------------|
| `subject` | ユーザー、グループ、またはロール |
| `resource` | applications、clusters、repositories など |
| `action` | get、create、update、delete、sync など |
| `object` | リソース識別子（project/app または *） |
| `effect` | allow または deny |

### 組み込みロール

| ロール | 説明 |
|------|-------------|
| `role:readonly` | すべてのリソースへの読み取り専用アクセス |
| `role:admin` | すべてのリソースへのフルアクセス |

### RBAC 設定の全体例

この例では Application への暗黙的なアクセスを一切付与せず、グループに明示的な権限を割り当てます。開発者のスコープは team-frontend に限定されます。role:authenticated にはポリシーエントリを設定しないでください。デフォルトポリシーで付与された権限はユーザーの deny では取り消せません。デフォルトを role:readonly にすると、プロジェクトをまたいだ読み取りが可能になります。組み込みロールのルールを policy.csv にコピーしたり、再定義したりしないでください。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
data:
  policy.default: role:authenticated
  policy.matchMode: glob
  scopes: '[groups]'
  policy.csv: |
    # Built-in role:admin and role:readonly are already provided by Argo CD.
    p, role:developer, applications, get, team-frontend/*, allow
    p, role:developer, applications, sync, team-frontend/*, allow
    p, role:developer, applications, action/apps/Deployment/restart, team-frontend/*, allow
    p, role:developer, logs, get, team-frontend/*, allow
    p, role:viewer, applications, get, team-frontend/*, allow
    p, role:frontend-admin, applications, *, team-frontend/*, allow
    p, role:frontend-admin, logs, get, team-frontend/*, allow
    p, role:backend-admin, applications, *, team-b/*, allow
    p, role:backend-admin, logs, get, team-b/*, allow
    p, role:sre, applications, get, production/*, allow
    p, role:sre, applications, sync, production/*, allow
    p, role:sre, applications, action/apps/Deployment/restart, production/*, allow
    p, role:sre, logs, get, production/*, allow
    p, role:sre, exec, create, production/*, allow
    p, role:security-auditor, applications, get, */*, allow
    p, role:security-auditor, projects, get, *, allow
    p, role:security-auditor, repositories, get, *, allow
    g, platform-team, role:admin
    g, developers, role:developer
    g, frontend-team, role:frontend-admin
    g, backend-team, role:backend-admin
    g, viewers, role:viewer
    g, sre-team, role:sre
    g, security-team, role:security-auditor
    p, role:developer, projects, get, team-frontend, allow
    p, role:viewer, projects, get, team-frontend, allow
    p, role:frontend-admin, projects, get, team-frontend, allow
    p, role:backend-admin, projects, get, team-b, allow
    p, role:sre, projects, get, production, allow
```

追加のポリシー断片は、Kustomize/Helm を使って既存の ConfigMap の data に統合してください。Argo CD は policy.example-N.csv キーを policy.csv に追加します。各断片を ConfigMap 全体の置き換えとして適用しないでください。また、無関係で広範な allow の例を蓄積しないでください。

Argo CD API の RBAC は Kubernetes RBAC とは別です。object の project/app は宛先 Namespace を識別しません。コントロールプレーンの Namespace 外にある Application でも、project/application-namespace/app を使います。glob マッチングではスラッシュは区切り文字として扱われないため、リソースのアクションパス全体を含めてください。

3.x のデフォルトでは、Application の update/delete 権限によって、子 Kubernetes リソースに対する同じ操作が自動的に許可されることはありません。それらの操作には `update/<group>/<kind>/<namespace>/<name>` または `delete/...` を使用し、`server.rbac.disableApplicationFineGrainedRBACInheritance` の設定も考慮してください。

sync はデプロイ済みリソースの作成、更新、prune を実行できます。Application の削除を拒否しても、sync/prune による削除は防げません。rollback API でも sync が確認されます。独立した action/rollback 権限や、ロールバック専用の権限はありません。override はローカルマニフェストなどへのソース置き換えを許可するもので、単に強制同期するためのものではありません。リビジョンを指定したときに override を必須にするには、application.sync.requireOverridePrivilegeForRevisionSync を設定します。

### リソース固有の権限

```yaml
policy.example-1.csv: |
  # Applications - fine-grained permissions
  p, role:deployer, applications, get, production/*, allow
  p, role:deployer, applications, sync, production/*, allow
  p, role:deployer, applications, update, production/*, deny
  p, role:deployer, applications, delete, production/*, deny

  # Cluster management
  p, role:cluster-admin, clusters, *, *, allow
  p, role:cluster-viewer, clusters, get, *, allow

  # Repository management
  p, role:repo-admin, repositories, *, *, allow
  p, role:repo-viewer, repositories, get, *, allow

  # Project-specific permissions
  p, role:team-a-admin, applications, *, team-a/*, allow
  p, role:team-a-admin, projects, get, team-a, allow

  # Exec into running pods (debugging)
  p, role:debugger, exec, create, production/*, allow
  p, role:debugger, applications, get, production/*, allow
```

### Application 固有のアクション

```yaml
policy.example-2.csv: |
  # Sync-only role (for CI/CD)
  p, role:sync-only, applications, get, production/*, allow
  p, role:sync-only, applications, sync, production/*, allow

  # Explicit Deployment restart resource action
  p, role:operator, applications, action/apps/Deployment/restart, production/*, allow

  # Rollback API requires sync; update is for changing the Application
  p, role:operator, applications, sync, production/*, allow
  p, role:operator, applications, get, production/*, allow
```

## マルチテナンシーのパターン

### チームごとの Namespace

![Team A、Team B、Platform Team に、各自の Namespace（team-a、team-b、および共有の monitoring と logging Namespace）だけに Argo CD のデプロイ先を制限する AppProject 内で、アプリケーションロールを割り当てる構成。](../../.gitbook/assets/en-gitops-argocd-06-projects-rbac-0.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-06-projects-rbac-0.html)

実装例:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-a
  namespace: argocd
spec:
  sourceRepos:
  - https://github.com/myorg/team-a-*
  destinations:
  - namespace: team-a
    server: https://kubernetes.default.svc
  - namespace: team-a-*
    server: https://kubernetes.default.svc
  clusterResourceWhitelist: []
  roles:
  - name: admin
    policies:
    - p, proj:team-a:admin, applications, *, team-a/*, allow
    groups:
    - team-a-admins
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-b
  namespace: argocd
spec:
  sourceRepos:
  - https://github.com/myorg/team-b-*
  destinations:
  - namespace: team-b
    server: https://kubernetes.default.svc
  - namespace: team-b-*
    server: https://kubernetes.default.svc
  clusterResourceWhitelist: []
  roles:
  - name: admin
    policies:
    - p, proj:team-b:admin, applications, *, team-b/*, allow
    groups:
    - team-b-admins
```

### 環境ごとのクラスター

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: development
  namespace: argocd
spec:
  sourceRepos:
  - https://github.com/myorg/dev-*
  destinations:
  - namespace: dev-*
    server: https://dev.k8s.local
  clusterResourceWhitelist: []
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: production
  namespace: argocd
spec:
  sourceRepos:
  - https://github.com/myorg/gitops-prod
  destinations:
  - namespace: prod-*
    server: https://prod.k8s.local
  clusterResourceWhitelist: []
  syncWindows:
  - kind: deny
    schedule: 0 0 * * 6
    duration: 48h
    applications:
    - '*'
    timeZone: Asia/Seoul
  namespaceResourceBlacklist:
  - group: ''
    kind: ResourceQuota
  - group: ''
    kind: LimitRange
```

<span id="jwt-tokens-for-cicd"></span>

## CI/CD 用 JWT トークン

自動化にはプロジェクトスコープのトークンを作成します。

### JWT トークンの作成

プロジェクトの更新を許可されたオペレーターがトークンを発行／失効させます。CI ロール自体が持つ権限は get/sync のみです。まず my-project、その ci-deployer ロール、および my-app Application を用意してください。有効期限が切れる前にローテーションしてください。CLI のデフォルトでは有効期限がありません。

```bash
set -euo pipefail
umask 077
# Run as an operator authorized to update my-project.
argocd proj role create-token my-project ci-deployer \
  --expires-in 24h --token-only > ./argocd-ci.token
# Store this file's value in the approved CI secret store; do not commit or print it.
```

明示的な識別子が必要な場合は `--id UNIQUE_ID` を使います。--token-id は 3.5.4 のフラグではありません。expires-in には 24h などの期間を指定できます。署名済みトークンの値は発行時に返され、後から取得できるように保存されることはありません。

### CI/CD でのトークンの使用

このロールを既存の my-project AppProject に統合してください。これだけではソース／宛先の権限や Application は作成されません。

```yaml
spec:
  roles:
  - name: ci-deployer
    policies:
    - p, proj:my-project:ci-deployer, applications, get, my-project/*, allow
    - p, proj:my-project:ci-deployer, applications, sync, my-project/*, allow
```

このワークフローは、ワークフローの SHA を強制するのではなく、Application で宣言されたリビジョンを同期します。変更不能なリビジョンが必要な場合は、Git で targetRevision を固定してください。--revision を使う前に、サーバーの override 設定を確認してください。本番 Environment の承認／保護ルールは別途設定してください。

```yaml
name: Sync declared Argo CD application
'on':
  push:
    branches:
    - main
  workflow_dispatch: {}
permissions: {}
concurrency:
  group: argocd-my-project-my-app
  cancel-in-progress: false
jobs:
  sync:
    runs-on: ubuntu-24.04
    timeout-minutes: 15
    environment: production
    steps:
    - name: Install verified CLI
      shell: bash
      run: |
        set -euo pipefail
        ARGOCD_VERSION=v3.5.13
        case "$(uname -m)" in
          x86_64) cli_arch=amd64 ;;
          aarch64|arm64) cli_arch=arm64 ;;
          *) echo "Unsupported runner architecture" >&2; exit 1 ;;
        esac
        cli_asset="argocd-linux-${cli_arch}"
        cli_dir="$(mktemp -d)"
        trap 'rm -rf "$cli_dir"' EXIT
        cli_base="https://github.com/argoproj/argo-cd/releases/download/${ARGOCD_VERSION}"
        curl --fail --location --retry 3 "$cli_base/$cli_asset" -o "$cli_dir/$cli_asset"
        curl --fail --location --retry 3 "$cli_base/cli_checksums.txt" -o "$cli_dir/checksums.txt"
        awk -v artifact="$cli_asset" '$2 == artifact { print }' "$cli_dir/checksums.txt" > "$cli_dir/selected.sha256"
        test -s "$cli_dir/selected.sha256"
        (cd "$cli_dir" && sha256sum --check selected.sha256)
        install -m 0755 "$cli_dir/$cli_asset" "$RUNNER_TEMP/argocd"
    - name: Sync and wait
      shell: bash
      env:
        ARGOCD_SERVER: ${{ secrets.ARGOCD_SERVER }}
        ARGOCD_AUTH_TOKEN: ${{ secrets.ARGOCD_TOKEN }}
      run: |
        set -euo pipefail
        "$RUNNER_TEMP/argocd" app sync my-app --server "$ARGOCD_SERVER" --grpc-web --timeout 300
        "$RUNNER_TEMP/argocd" app wait my-app --server "$ARGOCD_SERVER" --grpc-web --sync --health --timeout 300
```

### トークンの管理

トークンのメタデータは、プロジェクトのロール／ステータスレコードに保存・正規化されます。iat/exp/id を手動で宣言しても、署名済みトークンは発行されません。ロールポリシーを変更すると、発行済みトークンにも影響します。トークンを失効させるには、ID ラベルではなく、発行時刻を示す ISSUED AT の整数値を使い、オペレーターの認証情報で操作してください。

```bash
argocd proj role list-tokens my-project ci-deployer --unixtime

# Select one token's ISSUED AT value from the list, using operator credentials.
: "${SELECTED_ISSUED_AT:?Set the selected integer ISSUED AT value}"
argocd proj role delete-token my-project ci-deployer "$SELECTED_ISSUED_AT"
```

### クラスター内 CI 用のトークン保存

Kubernetes Secret を使って、以前に発行したトークンを CI ジョブ用に保存できます。これは Argo CD のトークン発行機能ではなく、特別な argocd-token Secret タイプもありません。たとえば、CI ジョブの Namespace を使って、ファイル入力を安全に行ってください。

```bash
kubectl create secret generic argocd-ci-token -n ci \
  --from-file=token=./argocd-ci.token
```

まず ci Namespace とジョブの RBAC を用意してください。Secret をマウント／読み取りできるのは、許可された CI ジョブだけにします。トークンの有効期限前に値をローテーションしてください。トークンの値を Git に置かないでください。

## 孤立リソースの監視

ArgoCD によって管理されていない、対象 Namespace 内のリソースを検出します。

### 孤立リソース監視の有効化

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: my-project
  namespace: argocd
spec:
  orphanedResources:
    warn: true
    ignore:
    - group: ''
      kind: ConfigMap
      name: kube-root-ca.crt
    - group: ''
      kind: ServiceAccount
      name: default
    - group: ''
      kind: Secret
      name: default-token-*
  clusterResourceWhitelist: []
```

### 孤立リソースの表示

```bash
argocd app resources my-app --orphaned

: "${ARGOCD_AUTH_TOKEN:?Provide an authorized token securely}"
curl --fail --silent --show-error --max-time 30 \
  -H "Authorization: Bearer $ARGOCD_AUTH_TOKEN" \
  https://argocd.example.com/api/v1/applications/my-app/resource-tree \
  | jq '.orphanedNodes'
```

警告は任意です。warn:false でも、孤立候補を表示できます。プロジェクトによって拒否されたリソースや、組み込みのデフォルトオブジェクトには例外があります。kube-system を大規模にスキャンしないよう、監視対象の Namespace を絞ってください。

### 削除前の確認

孤立リソース監視では、Argo CD Application に追跡されていない、Namespace スコープのトップレベルリソースが報告されます。それでも、別の Operator に属していたり、GitOps の外で意図的に管理されていたりする可能性があります。ラベルセレクター `managed-by!=argocd` は、そのラベルがないリソースにも一致し、Argo CD の追跡機能を実装するものではありません。このセレクターを PostSync の削除ジョブに転用しないでください。

リソースが不要かどうかを判断する前に、孤立リスト、owner reference、実際の Argo CD 追跡メタデータ、所有するコントローラーを確認してください。孤立リソース監視の ignore ルールは、正当なリソースだけを対象とするよう範囲を絞ってください。削除する場合は、明示的に確認したリソースリストと適切なバックアップ／復旧手順を使用してください。ここに示した例は候補を報告するだけです。

## ポリシーの検証

基本の ConfigMap 例を argocd-rbac-cm.yaml として保存してください。CLI は有効な kubeconfig も初期化しますが、ポリシーファイルのチェックによって稼働中の設定が変更されることはありません。動的な AppProject ロール、実際の SSO クレーム、Kubernetes Admission はそれぞれ別途確認してください。

```bash
argocd admin settings rbac validate --policy-file ./argocd-rbac-cm.yaml
argocd admin settings rbac can developers sync applications team-frontend/my-app \
  --policy-file ./argocd-rbac-cm.yaml
# Expected: No (exit 1)
argocd admin settings rbac can developers get applications team-b/my-app \
  --policy-file ./argocd-rbac-cm.yaml
```

validate は、組み込みの role:admin がユーザーの CSV にないと警告する場合があります。can はデフォルトで組み込みポリシーを含みます。警告を消すために組み込みロールを重複定義しないでください。ローカルユーザーと SSO グループの衝突、および実際のグループクレームを確認してください。exec ポリシーだけではターミナルは有効になりません。exec.enabled と、基盤となる Kubernetes 権限も確認してください。

## 参考資料

- [Argo CD 3.5.13 RBAC](https://github.com/argoproj/argo-cd/blob/v3.5.13/docs/operator-manual/rbac.md)
- [プロジェクトのマッチングと検証](https://github.com/argoproj/argo-cd/blob/v3.5.13/pkg/apis/application/v1alpha1/app_project_types.go)
- [ソースの完全性](https://github.com/argoproj/argo-cd/blob/v3.5.13/docs/user-guide/source-integrity-git-gpg.md)
- [プロジェクトトークン CLI](https://github.com/argoproj/argo-cd/blob/v3.5.13/cmd/argocd/commands/project_role.go)

## クイズ

学んだ内容を確認するには、[ArgoCD Projects と RBAC のクイズ](../../quizzes/gitops/argocd/06-projects-rbac-quiz.md)に挑戦してください。
