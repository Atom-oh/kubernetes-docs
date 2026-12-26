# ArgoCD のベストプラクティス

> **レビュー済みベースライン**: Argo CD 3.5.2 / Helm Chart 10.8.4 / Kustomize 5.8.1。マニフェストの例はパッチバージョン 3.5.13 に更新済み（3.5.13 には Kustomize 5.8.3 がバンドルされています。例は再実行していません）
> **最終更新日**: 2026年12月19日

## 目次

- [リポジトリ構成](#repository-structure)
- [環境への昇格](#environment-promotion)
- [リソース管理](#resource-management)
- [パフォーマンス調整](#performance-tuning)
- [ディザスタリカバリ](#disaster-recovery)
- [アップグレード戦略](#upgrade-strategies)
- [トラブルシューティング](#troubleshooting)
- [EKS のベストプラクティス](#eks-best-practices)
- [本番環境チェックリスト](#production-checklist)

## リポジトリ構成

### モノレポパターン

すべてのアプリケーションと環境を1つのリポジトリで管理します。

```
gitops-repo/
├── apps/
│   ├── app-a/
│   │   ├── base/
│   │   │   ├── deployment.yaml
│   │   │   ├── service.yaml
│   │   │   └── kustomization.yaml
│   │   └── overlays/
│   │       ├── dev/
│   │       │   ├── kustomization.yaml
│   │       │   └── patch.yaml
│   │       ├── staging/
│   │       │   ├── kustomization.yaml
│   │       │   └── patch.yaml
│   │       └── production/
│   │           ├── kustomization.yaml
│   │           └── patch.yaml
│   └── app-b/
│       └── ...
├── platform/
│   ├── argocd/
│   ├── monitoring/
│   └── ingress/
└── clusters/
    ├── dev/
    ├── staging/
    └── production/
```

**利点:**
- 信頼できる唯一の情報源を1つにできる
- 複数アプリケーションにまたがる変更が容易
- CI/CD を簡素化できる
- 1つのアトミックな Git コミットで複数のアプリを記述できる。ただし、それらのクラスターへのデプロイは1つのアトミックなトランザクションではない

**欠点:**
- リポジトリが大きくなる可能性がある
- アクセス制御が複雑になる
- 単一障害点になる

![モノレポとポリレポを比較する図。モノレポでは1つの Git リポジトリに app-a、app-b、infra の各ディレクトリが含まれ、ポリレポでは同じコンポーネントが app-a-repo、app-b-repo、infra-repo の3つの独立した Git リポジトリに分割されています。](../../.gitbook/assets/en-gitops-argocd-09-best-practices-0.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-09-best-practices-0.html)

### ポリレポパターン

アプリケーションまたはチームごとにリポジトリを分けます。

```
Organization:
├── gitops-platform/          # Platform team
│   ├── argocd/
│   ├── monitoring/
│   └── ingress/
├── gitops-team-a/            # Team A applications
│   ├── app-a/
│   └── app-b/
├── gitops-team-b/            # Team B applications
│   ├── app-c/
│   └── app-d/
└── gitops-infra/             # Infrastructure
    ├── terraform/
    └── clusters/
```

**利点:**
- 所有者が明確
- 独立してデプロイできる
- きめ細かなアクセス制御が可能
- リポジトリのサイズを小さくできる

**欠点:**
- 変更の調整が難しくなる
- 管理するリポジトリが増える
- 構成のずれが生じる可能性がある

### App of Apps のリポジトリ構成

```
gitops-root/
├── argocd-apps/
│   ├── Chart.yaml
│   ├── values.yaml
│   ├── values-dev.yaml
│   ├── values-staging.yaml
│   ├── values-production.yaml
│   └── templates/
│       ├── _helpers.tpl
│       ├── namespace.yaml
│       ├── project.yaml
│       ├── app-a.yaml
│       ├── app-b.yaml
│       └── platform-apps.yaml
└── bootstrap/
    └── root-app.yaml
```

### 推奨する命名規則

| 種類 | パターン | 例 |
|------|---------|---------|
| Application | `{app}-{env}` | `frontend-production` |
| Project | `{team}` または `{env}` | `platform`, `production` |
| Namespace | `{app}` または `{app}-{env}` | `frontend`, `frontend-prod` |
| Repository | `gitops-{scope}` | `gitops-platform` |

## 環境への昇格

### Git ブランチ戦略

環境ごとに長期間維持するブランチを使う方法もありますが、共有の main ブランチ上でディレクトリベースのオーバーレイを使うと、ブランチ間の乖離を抑えられることがよくあります。App of Apps は管理機能です。root リポジトリへのアクセスと子 Application の作成を制限してください。本番環境での手動同期は、レビュー済みの Git 変更とは別のゲートです。

### ディレクトリベースの昇格

環境ごとに再ビルドせず、同じテスト済みアーティファクトを昇格させます。以下の例では、既存の base と、レジストリ側で不変タグが強制されていることを前提としています。タグの不変性が保証されない場合は、ダイジェストを優先してください。可変タグの内容を変更しても、それだけで Git や Deployment の Pod テンプレートが更新されることはありません。base イメージ名は `my-app` です。オーバーレイでは名前とタグをまとめて変換してください。古い名前に一致するオーバーレイでは、base によってすでに名前が変更されたイメージは更新されません。

```yaml
# overlays/dev/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
images:
  - name: my-app
    newName: my-registry/my-app
    newTag: v1.2.3

---
# overlays/staging/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
images:
  - name: my-app
    newName: my-registry/my-app
    newTag: v1.2.3

---
# overlays/production/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
images:
  - name: my-app
    newName: my-registry/my-app
    newTag: v1.2.3
```

### 自動昇格パイプライン

このワークフローは、**すでにテスト済みのダイジェスト**に対する PR を作成します。レジストリとオーバーレイのパスは、使用環境に合わせて変更してください。対象リポジトリへの contents/pull requests の書き込み権限を持つ GitHub App トークンまたはスコープを限定したトークンを使って、`GITOPS_PR_TOKEN` を設定してください。デフォルトの GITHUB_TOKEN で行った変更には、後続ワークフローのトリガーに関する制限があります。必要なチェックを実行できることを確認してください。リポジトリのルールセットやブランチ保護を使って、レビュー、テスト、アーティファクトのポリシーを適用してください。

```yaml
name: Promote tested image to production
on:
  workflow_dispatch:
    inputs:
      digest:
        description: 'Tested image digest (sha256: followed by 64 hex characters)'
        required: true
        type: string
permissions:
  contents: read
concurrency:
  group: promote-production
  cancel-in-progress: false
jobs:
  promote:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: Install verified Kustomize
        shell: bash
        run: |
          set -euo pipefail
          tool_dir="$RUNNER_TEMP/kustomize-bin"
          mkdir -p "$tool_dir"
          cd "$tool_dir"
          curl -fsSL -o kustomize.tar.gz \
            https://github.com/kubernetes-sigs/kustomize/releases/download/kustomize/v5.8.3/kustomize_v5.8.3_linux_amd64.tar.gz
          echo "cb9e31198d3f63b44848bd0afc4c8efc56e6cfef9c93a4a39a211940e6decd61  kustomize.tar.gz" | sha256sum -c -
          tar -xzf kustomize.tar.gz kustomize
          echo "$tool_dir" >> "$GITHUB_PATH"
      - name: Update production overlay
        env:
          IMAGE_DIGEST: ${{ inputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          [[ "$IMAGE_DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]] || exit 1
          cd overlays/production
          kustomize edit set image "my-app=my-registry/my-app@${IMAGE_DIGEST}"
          kustomize build . > /dev/null
      - name: Create reviewed promotion PR
        uses: peter-evans/create-pull-request@197560e40247a4a511e4a792e6dbcfbcabd37b03 # v8.1.4
        with:
          token: ${{ secrets.GITOPS_PR_TOKEN }}
          branch: promote-production
          title: 'Promote tested image to production'
          commit-message: 'chore: promote tested image digest'
          add-paths: overlays/production/kustomization.yaml
          body: |
            Promote the already tested image digest: ${{ inputs.digest }}
            Require the repository's validation and approval checks before merging.
```

## リソース管理

### コンポーネントのリソース

Chart 10.8.4 の以下の値は、**測定を始めるための目安**であり、サイズを保証する表ではありません。既存の values にマージし、デプロイを管理する主体は1つにしてください。Chart は正しいコンテナ名とワークロードの種類を設定します。不完全な Deployment パッチによって、誤ってコンテナが追加されないようにしてください。

```yaml
fullnameOverride: argocd
controller:
  replicas: 1
  resources:
    requests:
      cpu: 500m
      memory: 1Gi
    limits:
      cpu: '2'
      memory: 4Gi
server:
  replicas: 2
  resources:
    requests:
      cpu: 100m
      memory: 256Mi
    limits:
      cpu: 500m
      memory: 512Mi
repoServer:
  replicas: 2
  resources:
    requests:
      cpu: 200m
      memory: 512Mi
    limits:
      cpu: '1'
      memory: 2Gi
```

| 測定項目 | 調整の方向性 |
|---|---|
| マニフェスト生成時間、同時リクエスト数、リポジトリサイズ | repo-server の CPU/メモリ、並列度、ディスク |
| クラスターごとのリソース数と watch/cache に使われるメモリ | Controller のメモリとクラスターの分散 |
| Reconciliation/同期キューの遅延と API スロットリング | プロセッサーの並行数と対象 API の処理能力 |
| CPU スロットリング、OOM、再起動 | 並行実行と合わせた requests/limits |

Application 数だけでは、100個または500個でシャーディングが必要になるとは判断できません。Redis は再構築可能なキャッシュですが、キャッシュが失われると再計算の負荷と遅延が発生する可能性があります。[HA インストールのセクション](01-installation.md#high-availability-setup)に記載されている、ノード、アンチアフィニティ、PDB の前提条件を適用してください。すべてのコンポーネントを無条件に複製しないでください。

### オプションの repo-server HPA

これには Metrics Server と CPU requests が必要です。HPA を有効にすると、HPA がレプリカ数を管理します。CPU によるスケーリングだけでは、マニフェスト生成のボトルネックをすべて説明できません。キャッシュメモリが継続しているという理由だけでスケーリングすると、不要なレプリカが稼働し続ける可能性があります。

```yaml
repoServer:
  autoscaling:
    enabled: true
    minReplicas: 2
    maxReplicas: 5
    targetCPUUtilizationPercentage: 70
    targetMemoryUtilizationPercentage: null
    behavior:
      scaleDown:
        stabilizationWindowSeconds: 300
```

## パフォーマンス調整

### 設定場所と意味

以下の設定は同じ Helm values にマージしてください。`configs.params` は `argocd-cmd-params-cm` を生成し、`configs.cm` は `argocd-cm` を生成します。コマンドラインまたは環境変数の設定で値を受け取る場合は、影響を受ける controller/repo-server/server のロールアウトが必要です。レンダリングされた Pod と起動ログを確認してください。

```yaml
configs:
  params:
    controller.status.processors: '20'
    controller.operation.processors: '10'
    controller.repo.server.timeout.seconds: '180'
    server.repo.server.timeout.seconds: '180'
    reposerver.parallelism.limit: '2'
    reposerver.repo.cache.expiration: 24h
    reposerver.git.request.timeout: 30s
    reposerver.git.lsremote.parallelism.limit: '5'
  cm:
    timeout.reconciliation: 300s
    timeout.reconciliation.jitter: 60s
    application.resourceTrackingMethod: annotation
repoServer:
  env:
  - name: ARGOCD_EXEC_TIMEOUT
    value: 2m
```

- Status/operation プロセッサーが制御するのは並行数であり、ポーリング頻度ではありません。20/10 はデフォルトの並行数です。
- repo-server の RPC タイムアウト180秒、ツール実行タイムアウト2分、Git リクエストタイムアウト30秒は、それぞれ異なる制限です。制限を延長する前に、処理の遅い段階とキャンセル時の動作を特定してください。
- `reposerver.parallelism.limit` が制限するのは、同時に実行できるマニフェスト生成数であり、キャッシュ TTL ではありません。メモリやプロセスの制限を考慮して負荷テストしてください。
- 定期的な reconciliation のデフォルトは120秒に最大60秒のジッターを加えた値です。この例では300秒に60秒を加えた5～6分を使っています。Webhook など、他の更新要因は別です。
- `application.resourceTrackingMethod` が設定するのはリソース追跡方式であり、更新頻度ではありません。既存の追跡方式を変更する前に、移行による影響を確認してください。

### 複数の接続先クラスターのシャーディング

デフォルトのシャーディング単位は接続先の**クラスター**です。レプリカを増やしても、1つのクラスターを対象とするすべての Application が均等に分散されるわけではありません。Chart は StatefulSet のレプリカ数と `ARGOCD_CONTROLLER_REPLICAS` を連動させます。このバージョンのラウンドロビン/一貫性ハッシュと動的クラスター分散は実験的な機能です。あらゆる環境に適用できる本番環境のデフォルトとして扱わないでください。

```yaml
controller:
  replicas: 3
configs:
  params:
    controller.sharding.algorithm: legacy
```

### Application の境界と HPA

所有権とライフサイクルの境界に沿って、大規模な Application を分割してください。リソースの種類だけで任意に分割すると、Secret/Service/Deployment の依存関係や削除順序が複雑になります。App of Apps の子 Application は、単一のアトミックなデプロイではありません。

この例では、`workloads` プロジェクト、接続先の namespace、および Deployment `my-app` を制御する HPA がすでに存在することを前提としています。replicas は Git から省略するのが望ましいです。必要な場合は、そのリソースに対象を限定して diff/apply の除外を設定してください。`ignoreDifferences.name` は、Kustomize の prefix/suffix を適用した後の最終的な名前に合わせてください。`ApplyOutOfSyncOnly` は apply 対象を最適化しますが、同期頻度は変更しません。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: large-app
  namespace: argocd
spec:
  project: workloads
  source:
    repoURL: https://github.com/myorg/gitops.git
    targetRevision: main
    path: overlays/production
  destination:
    server: https://kubernetes.default.svc
    namespace: my-app-production
  syncPolicy:
    automated:
      enabled: true
      prune: true
      selfHeal: true
    syncOptions:
    - ApplyOutOfSyncOnly=true
    - RespectIgnoreDifferences=true
  ignoreDifferences:
  - group: apps
    kind: Deployment
    name: my-app
    namespace: my-app-production
    jsonPointers:
    - /spec/replicas
```

## ディザスタリカバリ

### バックアップの対象範囲

`argocd admin export` は、Applications/AppProjects/ApplicationSets、4つのコア ConfigMap、および選択された Argo CD Secret をエクスポートします。**namespace 全体のバックアップではありません**。cmd-params、Notifications/CMP の設定、個別に管理されている TLS/通知用 Secret がすべて含まれるとは限りません。追加で設定されている Application/ApplicationSet の namespace も確認してください。

一致するバージョンの CLI、検証済みの kubecontext、`age` ツール、承認済みの公開鍵を使用してください。秘密鍵は別途保管し、復号と復旧をテストしてください。補助スナップショットは namespace 内のすべての ConfigMap/Secret を暗号化するため、Helm のリリース Secret が含まれる可能性があります。復旧時には必要なオブジェクトを選択し、補助スナップショット全体を無条件に適用しないでください。

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${ARGO_BACKUP_RECIPIENT:?Set the approved age public recipient}"
ARGO_BACKUP_DIR="./argocd-backup-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -m 700 "$ARGO_BACKUP_DIR"
kubectl config current-context
kubectl get configmap argocd-cm -n argocd -o name

argocd admin export -n argocd |
  age --recipient "$ARGO_BACKUP_RECIPIENT" --output "$ARGO_BACKUP_DIR/data.yaml.age.tmp"
mv "$ARGO_BACKUP_DIR/data.yaml.age.tmp" "$ARGO_BACKUP_DIR/data.yaml.age"

# Supplement: all namespace ConfigMaps/Secrets, including custom configuration.
kubectl get configmaps,secrets -n argocd -o yaml |
  age --recipient "$ARGO_BACKUP_RECIPIENT" --output "$ARGO_BACKUP_DIR/namespace-config.yaml.age.tmp"
mv "$ARGO_BACKUP_DIR/namespace-config.yaml.age.tmp" "$ARGO_BACKUP_DIR/namespace-config.yaml.age"
```

ピン留めしたインストールマニフェスト/Helm values、CRD と拡張コントローラー、外部 Secret/KMS、SSO、DNS、証明書の復旧手順も保持してください。Application のデータベース/PV は別途バックアップが必要です。RPO/RTO とアクセス制御ポリシーに基づいて、バックアップ頻度と保持期間を決めてください。

### Velero による設定バックアップの代替方法

この Schedule では、Velero がインストール済みで、`aws-s3` BackupStorageLocation が利用可能であることを前提としています。スケジュールのタイムゾーン、暗号化、アクセス制御を確認してください。part-of ラベルによるセレクターではユーザーが作成した Application が除外される可能性があるため、この例ではそのようなフィルターを設定していません。CRD/インストール/PV の復旧は、引き続き DR の別の作業です。

```yaml
apiVersion: velero.io/v1
kind: Schedule
metadata:
  name: argocd-config-backup
  namespace: velero
spec:
  schedule: 0 2 * * *
  template:
    includedNamespaces:
    - argocd
    includedResources:
    - applications.argoproj.io
    - applicationsets.argoproj.io
    - appprojects.argoproj.io
    - secrets
    - configmaps
    includeClusterResources: false
    storageLocation: aws-s3
    ttl: 720h0m0s
```

### 段階的な復旧

最初に、元のバージョンとインストール方法を使って**隔離された復旧用インストール環境**を準備します。本番環境と復旧環境の両方が同じワークロードを同時に変更しないよう、稼働中の管理インスタンスを1つにします。デフォルトの StatefulSet 構成では、インポートによる変更を調査する間、Application と ApplicationSet のコントローラーを停止してください。動的分散を使う場合は、ワークロードの種類を適宜変更してください。

```bash
set -euo pipefail
umask 077
: "${ARGO_BACKUP_FILE:?Set the encrypted data.yaml.age path}"
: "${ARGO_BACKUP_IDENTITY:?Set the protected age identity file}"

# Fresh, isolated recovery installation: default StatefulSet controller layout.
kubectl config current-context
kubectl scale statefulset/argocd-application-controller -n argocd --replicas=0
kubectl scale deployment/argocd-applicationset-controller -n argocd --replicas=0

ARGO_RESTORE_DIR="$(mktemp -d)"
trap 'rm -rf "$ARGO_RESTORE_DIR"' EXIT
age --decrypt --identity "$ARGO_BACKUP_IDENTITY" "$ARGO_BACKUP_FILE" \
  > "$ARGO_RESTORE_DIR/data.yaml"
argocd admin import -n argocd --dry-run "$ARGO_RESTORE_DIR/data.yaml"
# Keep controllers stopped while reviewing the recovery copy and destinations.
```

同じシェルで、保護されている復旧ファイルを確認してください。対象クラスター/namespace、リポジトリ/クラスターの認証情報、削除 finalizer、自動同期ポリシー、保存済みの `operation` フィールドを確認します。自動同期を保留するには、Application と ApplicationSet の両方のテンプレートを更新し、復旧用コピーから保留中の操作を削除してください。コントローラーを再起動する前に、Git/Helm のソースによって保留設定が元に戻らないか確認してください。

```bash
argocd admin import -n argocd "$ARGO_RESTORE_DIR/data.yaml"
```

必要な補助 ConfigMap/Secret と外部依存関係を復旧した後、レビュー済みのインストール設定に従ってコントローラーのレプリカ数を戻します。デプロイを個別に再開する前に、代表的な Application の差分とヘルス状態を確認してください。すべてのアプリの同期、`--prune` を指定したインポート、namespace の削除は、デフォルトの復旧手順ではありません。

## アップグレード戦略

### バージョンとインストール管理の所有者

この例の対象は、レビュー済みの 3.5.x パッチ更新である 3.5.13 であり、2.x やそれ以前のマイナーバージョンから無条件にアップグレードする手順ではありません。本番以外の環境で、間にあるすべてのマイナー/メジャー移行に関する注意事項、テスト済みの Kubernetes バージョンの組み合わせ、CRD/RBAC/SSO/CMP の変更を確認してください。既存のマニフェスト/Helm/GitOps の管理主体を維持してください。このセルフマネージド手順を、EKS のマネージド Argo CD 機能に適用しないでください。

```bash
# Example: reviewed 3.5.x patch upgrade to 3.5.13, manifest-managed non-HA install.
kubectl config current-context
argocd version
kubectl apply --server-side -n argocd \
  -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.13/manifests/install.yaml
kubectl rollout status deployment/argocd-server -n argocd --timeout=5m
kubectl rollout status deployment/argocd-repo-server -n argocd --timeout=5m
kubectl rollout status statefulset/argocd-application-controller -n argocd --timeout=5m
kubectl rollout status deployment/argocd-applicationset-controller -n argocd --timeout=5m
kubectl rollout status deployment/argocd-notifications-controller -n argocd --timeout=5m
argocd version
argocd app list
```

HA マニフェストによるインストールでは `manifests/ha/install.yaml` を使います。カスタムオーバーレイを使っている場合は、ピン留めした base を更新してレンダリングしてください。Server-side apply は大きな CRD を処理できます。まずフィールド所有権の競合を調べてください。所有権を意図的に移転する場合に限り、公式ガイドにある `--force-conflicts` を使ってください。Pod のロールアウトが成功しても、移行、SSO、差分、同期の検証が完了したことにはなりません。

### Helm で管理するインストール環境の代替手順

レビュー済みの Chart 10.8.4 は Argo CD v3.5.2 をデプロイするため、この Helm 手順では上記のパッチバージョン 3.5.13 には到達しません。3.5.13 を同梱する argo-cd Chart はありません。最後の 3.5.x Chart は 10.11.7（v3.5.7）で、10.12 以降は Argo CD 3.6 をデプロイするため、レビュー済みのマイナーアップグレードなしでは Helm 手順でこのパッチバージョンに到達できません。

```bash
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update argo
helm upgrade argocd argo/argo-cd --version 10.8.4 \
  --namespace argocd -f reviewed-values.yaml --dry-run=server --hide-secret
# After reviewing the dry run and the version-specific migration notes:
helm upgrade argocd argo/argo-cd --version 10.8.4 \
  --namespace argocd -f reviewed-values.yaml --wait --timeout 10m
```

`--hide-secret` は dry-run の出力に Secret マニフェストを表示しないようにします。ほかの場所に機密性の高い値が埋め込まれていないかも確認してください。CRD、永続化されたデータ、連携機能への変更は、イメージをロールバックしても元に戻らない可能性があります。テスト済みのバックアップ/復旧計画を維持してください。

### 並行環境での検証の限界

1つのクラスター内に2つの namespace を用意しても、CRD やその他のクラスター範囲のリソースは共有されます。インストール先の namespace だけを変えても、ClusterRoleBinding の subject は書き換えられません。Kubernetes には `kubectl rename namespace` コマンドはありません。別のクラスターで検証し、認証情報、追跡/インスタンス ID、稼働中のコントローラー、トラフィック切り替えを明示的に計画してください。古い namespace を削除すると、Application の finalizer を介して管理対象ワークロードまで連鎖的に削除される可能性があります。

## トラブルシューティング

### 同期状態と差分の確認

```bash
argocd app get my-app
argocd app diff my-app
argocd app history my-app
argocd app resources my-app
kubectl describe application my-app -n argocd
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-application-controller --tail=100

# Re-check desired state after identifying the cause; this does not apply resources.
argocd app get my-app --refresh
# Invalidates the cached target manifests for this Application; use sparingly.
argocd app get my-app --hard-refresh
```

`--force` は汎用的なトラブルシューティング用オプションではなく、リソースを再作成する可能性があります。Hard refresh はワークロードを適用したりロールバックしたりせず、マニフェストを再生成します。すべてのアプリに対して繰り返し実行しないでください。

### リポジトリと Webhook

```bash
argocd repo list
argocd repo get https://github.com/myorg/myrepo.git
kubectl logs -n argocd deployment/argocd-repo-server --tail=100
kubectl get secrets -n argocd -l argocd.argoproj.io/secret-type=repository
kubectl logs -n argocd deployment/argocd-server --tail=100 | grep -i webhook
```

TLS/SSH の信頼設定、認証情報のスコープ、DNS/外向き通信、プロバイダーの Webhook 署名、URL、配信ログを確認してください。Secret 名の一覧表示に認証情報の値を出力する必要はありません。`argocd repo update --repo-cache-expiration` は有効なキャッシュ設定コマンドではありません。

### OOM と処理の遅延

```bash
kubectl top pods -n argocd
kubectl get pods -n argocd
kubectl describe pods -n argocd -l app.kubernetes.io/name=argocd-repo-server
argocd app get my-app -o json |
  jq '.status.operationState | {phase, startedAt, finishedAt}'
```

OOMKilled、CPU スロットリング、clone 用ディスクの逼迫、大きなマニフェスト、Git タイムアウト、API スロットリングを区別してください。Helm/Git の管理主体を通じて、リソースや並行数を調整してください。repo-server の Pod をすべて削除しても Redis のマニフェストキャッシュは消去されず、中断や clone の負荷が増加します。

### その他の確認項目

```bash
argocd app manifests my-app
argocd app list -o wide
argocd cluster list
argocd cluster get https://my-target-cluster.example.com
kubectl logs -n argocd statefulset/argocd-application-controller --tail=100
kubectl logs -n argocd deployment/argocd-server --tail=100
kubectl logs -n argocd deployment/argocd-repo-server --tail=100
```

レンダリングされたマニフェストに、生成された Secret が含まれる場合があります。共有ログに含めないでください。デフォルトの controller は StatefulSet です。動的分散が有効な場合は、実際の Deployment を確認してください。一時的なデバッグログは影響を受けるコンポーネントだけに限定し、ロールアウトと設定の削除も管理してください。

## EKS のベストプラクティス

### AWS 認証情報

ServiceAccount にロール ARN を指定するだけでは、接続先 EKS へのアクセスは完了しません。controller/server の EKS 認証、ロール引き受けの権限、接続先 EKS の access entry または従来の認証マッピング、Kubernetes RBAC を設定してください。repo-server に別の最小権限ロールを付与するのは、S3/OCI/CMP へのアクセスが必要な場合に限ります。IRSA の OIDC 信頼設定または Pod Identity の関連付けも必要です。これはイメージの pull 認証とは異なります。実際の接続先と ServiceAccount については、[EKS インストールのセクション](01-installation.md#argocd-on-amazon-eks)を参照してください。

### HTTPS を使用した内部 ALB

この構成には、AWS Load Balancer Controller、VPC への管理者接続、DNS と ACM 証明書の一致、制限されたセキュリティグループ、SSO が必要です。証明書 ARN とホスト名を置き換えてください。バックエンドは `server.insecure=false` の HTTPS のままです。この単一の HTTP ターゲットグループを通じて CLI からアクセスする場合は `--grpc-web` を使います。

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: argocd
  namespace: argocd
  annotations:
    alb.ingress.kubernetes.io/scheme: internal
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/backend-protocol: HTTPS
    alb.ingress.kubernetes.io/healthcheck-protocol: HTTPS
    alb.ingress.kubernetes.io/healthcheck-path: /healthz
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTPS":443}]'
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:ap-northeast-2:123456789012:certificate/REPLACE_WITH_CERTIFICATE_ID
    alb.ingress.kubernetes.io/ssl-policy: ELBSecurityPolicy-TLS13-1-2-2021-06
spec:
  ingressClassName: alb
  rules:
  - host: argocd.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: argocd-server
            port:
              number: 443
```

同じリージョンにある、レビュー済みのリージョン別 WAF Web ACL を、別途指定するアノテーションを使って関連付けてください。ALB のアクセスログ用バケットポリシーとリージョンを確認してください。Shield Advanced など、サブスクリプションや費用が発生するオプションはデフォルトで有効にしないでください。

### EKS のバージョンアップグレード

テスト済みの現在/移行先 EKS と Argo CD のバージョンの組み合わせ、アドオン/CRD/ノード/kubelet の互換性、削除される API を確認してください。EKS コントロールプレーンはマイナーバージョンを一度に1つずつアップグレードします。ノードやアドオンの更新は別途行います。既存の API エンドポイントは、インプレースのバージョン更新では変更する必要がありません。クラスターを置き換える場合は、エンドポイント/CA/アクセス設定の更新が必要です。

自動同期を保留する場合は、元の設定を記録し、その設定を管理する Git/ApplicationSet 側を変更してください。CLI だけで変更した子 Application の設定は、親によって元に戻される可能性があります。接続、差分、サンプル同期の検証後は、自動化を無条件に有効にするのではなく、**元の** prune/selfHeal/自動同期ポリシーに戻してください。

## 本番環境チェックリスト

- [ ] デフォルトの admin を無効にする前に、SSO/RBAC/TLS と復旧用アクセスを確認する
- [ ] Secret を暗号化または外部管理し、リポジトリ/クラスターの認証情報のスコープを限定する
- [ ] リソース、並行数、クラスターのシャーディングが必要かどうかを測定する
- [ ] HA のノード/アンチアフィニティ/PDB と、コンポーネントごとのレプリカ/リーダー選出を確認する
- [ ] メトリクス/ServiceMonitor の選択とアラート配信を検証する。JSON ログと Kubernetes の監査ログ/イベントを収集する
- [ ] AppProject のソース/接続先、同期ウィンドウ、レビュー済み昇格 PR を適用する
- [ ] 暗号化バックアップの復号、補助設定の復旧、単一管理インスタンスによる DR をテストする
- [ ] バージョン固有のアップグレード、トラブルシューティング、設定復元の手順書を維持する

## 参考資料

- [ベストプラクティス](https://argo-cd.readthedocs.io/en/release-3.5/user-guide/best_practices/)
- [高可用性とスケーリング](https://argo-cd.readthedocs.io/en/release-3.5/operator-manual/high_availability/)
- [バックアップの実装と対象範囲](https://github.com/argoproj/argo-cd/blob/v3.5.13/cmd/argocd/commands/admin/backup.go)
- [アップグレードガイド](https://argo-cd.readthedocs.io/en/release-3.5/operator-manual/upgrading/overview/)
- [Chart 10.8.4 の values](https://github.com/argoproj/argo-helm/blob/argo-cd-10.8.4/charts/argo-cd/values.yaml)
- [バンドルされている Kustomize のバージョン](https://github.com/argoproj/argo-cd/blob/v3.5.13/hack/tool-versions.sh)
- [Velero のスケジュール](https://velero.io/docs/main/backup-reference/#schedule-a-backup)

## クイズ

[ベストプラクティスのクイズ](../../quizzes/gitops/argocd/09-best-practices-quiz.md)に挑戦してください。
