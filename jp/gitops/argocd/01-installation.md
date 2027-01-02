# ArgoCD のインストール

> **レビュー基準**: Argo CD 3.5.2 / Helm Chart 10.8.4。マニフェストと CLI の固定バージョンはパッチ 3.5.13 に更新済み（例は再実行していません）
> **最終更新日**: 2026年12月19日

## 目次
- [前提条件](#prerequisites)
- [インストール方法](#installation-methods)
- [CLI のインストール](#cli-installation)
- [初回アクセス](#initial-access)
- [高可用性の設定](#high-availability-setup)
- [Amazon EKS 上の ArgoCD](#argocd-on-amazon-eks)
- [宣言的な設定](#declarative-setup)
- [ArgoCD のアップグレード](#upgrading-argocd)

## 前提条件

このガイドはセルフマネージド型のインストールを対象としています。EKS マネージド Argo CD では、Capability の作成、認可、設定に別の方法を使用します。セルフマネージド型のインストールをその環境に重ねて適用しないでください。[概要の互換性表](README.md)と EKS のサポート期間を確認してください。Chart の最小 kubeVersion は、テストやサポートを保証するものではありません。

Namespace を作成する権限があっても、CRD、ClusterRole、Binding を作成する権限があるとは限りません。実際の Context と認可を確認してください。HA バンドルでは、アンチアフィニティのために少なくとも 3 つの Node が必要です。アプリケーション、Cluster、Repository の規模に応じて CPU とメモリを測定してください。Redis PVC が一律に 10/50GB 必要というわけではありません。

```bash
kubectl version --client
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create customresourcedefinitions.apiextensions.k8s.io
kubectl auth can-i create clusterrolebindings.rbac.authorization.k8s.io
```

## インストール方法

インストールを管理する主体は、マニフェスト、Helm、Kustomize のいずれか 1 つにしてください。以下の非 HA 用と HA 用のコマンドは、順番に実行する手順ではなく、どちらかを選ぶ代替手順です。カスタム Namespace を使う場合は、ClusterRoleBindings の ServiceAccount の subject も更新する必要があります。

### 方法 1: プレーンマニフェスト（導入時に推奨）

公式マニフェストを使う、最もシンプルなインストール方法です。

```bash
# Create namespace
kubectl create namespace argocd

# Install ArgoCD (non-HA)
kubectl apply --server-side -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.13/manifests/install.yaml

```

高可用性を構成する場合:

```bash
# Install HA manifests
kubectl apply --server-side -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.13/manifests/ha/install.yaml
```

### 方法 2: Helm Chart（本番環境に推奨）

Helm Chart では、より多くの設定オプションを利用できます。

```bash
# Add Argo Helm repository
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update

# Install with default values
helm install argocd argo/argo-cd --version 10.8.4 \
  --namespace argocd \
  --create-namespace

# Install with custom values
helm install argocd argo/argo-cd --version 10.8.4 \
  --namespace argocd \
  --create-namespace \
  --values values.yaml
```

Chart 10.8.4 がデプロイするのは、（その `appVersion` である）Argo CD v3.5.2 であり、マニフェストの例で固定している 3.5.13 パッチではありません。そのため、3.5.4 以降のパッチに含まれる修正は適用されません。Argo CD 3.5.13 を同梱する argo-cd Chart はありません。最後の 3.5.x Chart は 10.11.7（v3.5.7）で、10.12 以降は Argo CD 3.6 をデプロイします。そのため、レビュー済みのマイナーバージョンアップグレードを行わずに、Helm でこのパッチに到達することはできません。バージョンを更新する前に Chart の変更履歴を確認してください。

本番環境向け `values.yaml` の例:

以下は HA の初期値です。実際の負荷に合わせて調整してください。Chart は Controller のシャード数と ApplicationSet のリーダー選出を設定します。Dex は引き続き 1 レプリカです。デフォルトのインストールかカスタムインストールのどちらかを選んでください。まず `helm template` の出力を確認してください。ServiceMonitor を有効にするのは、Operator の CRD がインストール済みの場合に限ります。

```yaml
fullnameOverride: argocd
global:
  domain: argocd.example.com
configs:
  params:
    server.insecure: false
  cm:
    url: https://argocd.example.com
    users.anonymous.enabled: 'false'
    exec.enabled: 'false'
controller:
  replicas: 2
  resources:
    requests:
      cpu: 250m
      memory: 512Mi
    limits:
      cpu: '1'
      memory: 2Gi
  pdb:
    enabled: true
    minAvailable: 1
server:
  replicas: 2
  service:
    type: ClusterIP
  ingress:
    enabled: false
  resources:
    requests:
      cpu: 100m
      memory: 128Mi
    limits:
      cpu: 500m
      memory: 512Mi
  pdb:
    enabled: true
    minAvailable: 1
repoServer:
  replicas: 2
  resources:
    requests:
      cpu: 100m
      memory: 256Mi
    limits:
      cpu: '1'
      memory: 1Gi
  pdb:
    enabled: true
    minAvailable: 1
applicationSet:
  replicas: 2
  pdb:
    enabled: true
    minAvailable: 1
notifications:
  enabled: true
redis:
  enabled: false
redis-ha:
  enabled: true
  replicas: 3
  persistentVolume:
    enabled: false
  haproxy:
    enabled: true
    replicas: 3
```

### 方法 3: Kustomize

GitOps で管理する ArgoCD インストールの場合:

```yaml
# kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: argocd

resources:
  - https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.13/manifests/install.yaml

patches:
  - patch: |-
      - op: replace
        path: /spec/template/spec/containers/0/resources
        value:
          requests:
            cpu: 500m
            memory: 512Mi
          limits:
            cpu: 2000m
            memory: 2Gi
    target:
      kind: Deployment
      name: argocd-server

configMapGenerator:
  - name: argocd-cm
    behavior: merge
    literals:
      - url=https://argocd.example.com
```

以下のコマンドで適用します:

```bash
kubectl apply --server-side -k .
```

## CLI のインストール

### Linux / macOS

以下をスクリプトとして保存して実行します。CPU アーキテクチャとサーバーバージョンを一致させ、公式リリースのチェックサムを検証してください。macOS では Homebrew も使用できます。インストールされたバージョンを確認してください。

```bash
#!/usr/bin/env bash
set -euo pipefail
ARGOCD_VERSION=v3.5.13
case "$(uname -s)" in
  Linux) ARGOCD_OS=linux ;;
  Darwin) ARGOCD_OS=darwin ;;
  *) echo 'Select the release package for your OS' >&2; exit 1 ;;
esac
case "$(uname -m)" in
  x86_64) ARGOCD_ARCH=amd64 ;;
  arm64|aarch64) ARGOCD_ARCH=arm64 ;;
  *) echo 'Select a supported release architecture' >&2; exit 1 ;;
esac
ARGOCD_BINARY="argocd-${ARGOCD_OS}-${ARGOCD_ARCH}"
ARGOCD_INSTALL_TMP=$(mktemp -d)
trap 'rm -rf -- "$ARGOCD_INSTALL_TMP"' EXIT
cd "$ARGOCD_INSTALL_TMP"
curl --fail --location --remote-name \
  "https://github.com/argoproj/argo-cd/releases/download/${ARGOCD_VERSION}/${ARGOCD_BINARY}"
curl --fail --location --remote-name \
  "https://github.com/argoproj/argo-cd/releases/download/${ARGOCD_VERSION}/cli_checksums.txt"
EXPECTED=$(awk -v name="$ARGOCD_BINARY" '$2 == name || $2 == "*" name {print $1}' cli_checksums.txt)
[[ "$EXPECTED" =~ ^[a-f0-9]{64}$ ]]
if command -v sha256sum >/dev/null; then
  ACTUAL=$(sha256sum "$ARGOCD_BINARY" | awk '{print $1}')
else
  ACTUAL=$(shasum -a 256 "$ARGOCD_BINARY" | awk '{print $1}')
fi
[[ "$ACTUAL" == "$EXPECTED" ]]
sudo install -m 0755 "$ARGOCD_BINARY" /usr/local/bin/argocd
argocd version --client
```

### Windows

v3.5.13 リリースから `argocd-windows-amd64.exe` と `cli_checksums.txt` をダウンロードします。`Get-FileHash -Algorithm SHA256` の結果を、該当するチェックサムの項目と照合してください。ユーザーが所有するディレクトリにインストールし、既定の保存先として System32 を使うのではなく、そのディレクトリをユーザーの PATH に追加してください。

### 補完機能

```bash
# Bash session
source <(argocd completion bash)
# Zsh alternative:
# source <(argocd completion zsh)
```

## 初回アクセス

### オプション 1: ポートフォワーディング（開発環境）

```bash
# Forward API server port
kubectl port-forward svc/argocd-server -n argocd 8080:443

# Access at https://localhost:8080
```

### Ingress 経由のアクセス

保守されている Controller、有効な証明書、適切に設計されたアクセス境界を使用してください。コミュニティ版 ingress-nginx は 2026年3月にサポートを終了しているため、ここでは新しい既定の選択肢として扱いません。以下の EKS のセクションでは、内部 ALB と HTTPS バックエンドの一貫した例を示します。パススルーや gRPC については、別の Controller のドキュメントに従ってください。

### 初期パスワードの取得

```bash
# Get the auto-generated admin password
kubectl -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath="{.data.password}" | base64 -d && echo
```

### ログイン

```bash
# CLI login
argocd login argocd.example.com

# Or with port-forwarding
argocd login localhost:8080

# Use the interactive password prompt
argocd login localhost:8080 --username admin
```

### Admin パスワードの変更

```bash
# Update password interactively
argocd account update-password

# Delete the initial secret after changing password
kubectl -n argocd delete secret argocd-initial-admin-secret
```

## 高可用性の設定

### HA アーキテクチャ

![API/Repo のレプリカと Application Controller のシャードは Redis HA キャッシュを使用し、Sentinel が Redis のフェイルオーバーを支援します。](../../.gitbook/assets/en-gitops-argocd-01-installation-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-01-installation-0.html)

レンダリングされた Helm の例で、次の点を確認してください。

- Application Controller は、1 つのグローバルリーダーとスタンバイを使うのではなく、クラスターをシャードに分散します。Chart はレプリカ数を `ARGOCD_CONTROLLER_REPLICAS` に合わせます。アルゴリズム、再分散、復旧を検証してください。動的な分散は別の機能です。
- ApplicationSet のリーダー選出は、Application Controller のシャーディングとは異なります。この Chart は、複数の ApplicationSet レプリカ向けにリーダー選出を有効にします。
- 同梱の Dex はインメモリストレージを使用するため、レプリカを増やすとデータに不整合が生じる可能性があります。既定の 1 レプリカを維持し、追加の HA 要件に対応する場合は、サポートされている設計を検証してください。
- Redis は破棄可能なキャッシュです。Argo の設定は Kubernetes オブジェクトに永続化されます。Redis HA のレプリカ数は `redis-ha.replicas` であり、`redis-ha.redis.replicas` ではありません。このバンドルでは Redis/Sentinel のインスタンスを 3 つ使用します。
- PDB は自発的な退避を制限しますが、Node 障害やあらゆるロールアウトを防ぐものではありません。分散、Readiness、依存関係、調整処理からの復旧をテストしてください。
- 実際のマニフェスト生成負荷とメモリ負荷に基づいて、Repo Server の並行処理数、HPA、CPU 制限を調整してください。「アプリ 100 個ならシャード 2 つ」という普遍的な基準はありません。

## Amazon EKS 上の ArgoCD

### ALB と TLS

この例では内部 ALB を使用します。AWS Load Balancer Controller、サブネットやタグ、セキュリティグループ、DNS、有効な同一リージョンの ACM 証明書を準備してください。証明書のプレースホルダーとホスト名を置き換え、管理クライアントから ALB へのネットワークアクセスを確保してください。

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: argocd-server
  namespace: argocd
  annotations:
    alb.ingress.kubernetes.io/scheme: internal
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/backend-protocol: HTTPS
    alb.ingress.kubernetes.io/healthcheck-protocol: HTTPS
    alb.ingress.kubernetes.io/healthcheck-path: /healthz
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTPS":443}]'
    alb.ingress.kubernetes.io/certificate-arn: REPLACE_WITH_ACM_CERTIFICATE_ARN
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

バックエンドでは HTTPS を使用するため、`server.insecure=false` を維持してください。この単一の HTTP ターゲットグループを通す CLI 通信には `--grpc-web` を使用します。ネイティブ gRPC には、上流ドキュメントに記載されているように、個別の gRPC ターゲットグループとルーティング条件が必要です。

```bash
argocd login argocd.example.com --grpc-web
```

### IRSA と機能ごとの権限

IAM アノテーションだけでは、AWS 統合やトークン更新は設定されません。各機能で実際に使用される Identity を区別してください。

| 機能 | Identity |
|---|---|
| 別の EKS API へのデプロイ | Controller および必要な ApplicationSet/Server の管理ロール → 対象の AssumeRole → EKS Access Entry/RBAC |
| OCI/Helm ソースの読み取り | 実際の Repo Server のレジストリ認証、Credential Provider、トークン更新 |
| イメージの検出/Git の更新 | 独立した Image Updater |
| Secrets Manager の読み取り | External Secrets など、実際に AWS を呼び出す主体のロール |
| Pod イメージの取得 | Node ロールまたは Fargate 実行ロール |

IRSA には OIDC プロバイダーと、aud/sub を制約した信頼ポリシーが必要です。Pod Identity には Agent、Association、サポートされている SDK が必要です。対象側の信頼設定と、管理ロールの AssumeRole 権限は、意図した ARN に限定してください。対象 EKS の Access Entry、Namespace の認可、API への接続は、それぞれ個別に設定してください。必要に応じて、ワークロード Identity を変更した後に該当する Pod を再作成してください。

### EKS クラスターの宣言的な登録

ロールと権限を設定した後、実際のエンドポイントと CA を使って登録します。管理クラスターの kubeconfig Context を明示的に選択してください。

```bash
# IAM roles, trust relationships and target EKS access/RBAC must already exist.
set -euo pipefail
: "${ARGOCD_CONTEXT:?Set the management cluster kubeconfig context}"
: "${TARGET_EKS_NAME:?Set the target EKS cluster name}"
: "${TARGET_AWS_REGION:?Set the target region}"
: "${TARGET_ROLE_ARN:?Set the authorized target-cluster IAM role}"
umask 077
aws eks describe-cluster --name "$TARGET_EKS_NAME" --region "$TARGET_AWS_REGION" \
  --query 'cluster.{name:name,server:endpoint,ca:certificateAuthority.data}' \
  --output json > target-eks.json
jq --arg role "$TARGET_ROLE_ARN" '{
  apiVersion:"v1", kind:"Secret",
  metadata:{name:"target-eks",namespace:"argocd",
    labels:{"argocd.argoproj.io/secret-type":"cluster"}},
  type:"Opaque",
  data:{name:(.name|@base64),server:(.server|@base64),config:({
    awsAuthConfig:{clusterName:.name,roleARN:$role},
    tlsClientConfig:{insecure:false,caData:.ca}
  }|tojson|@base64)}
}' target-eks.json > target-cluster-secret.json
kubectl --context "$ARGOCD_CONTEXT" apply -f target-cluster-secret.json
argocd cluster list
```

命令形式の `argocd cluster add` では、kubeconfig の Context 名を指定します。EKS の既定の Context 名が ARN の場合もありますが、これは任意の ARN を受け付ける AWS API ではありません。対象クラスターに ServiceAccount/RBAC オブジェクトを作成する場合があります。それらの範囲を、必要な Namespace と権限に限定してください。

## 宣言的な設定

Helm の場合は、`configs.cm`/`configs.params` を values で管理してください。マニフェストの場合は、以下の必須キーを既存の設定にマージしてください。同じフィールドを Helm と別の kubectl 管理主体が競合して管理することは避けてください。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
data:
  url: https://argocd.example.com
  users.anonymous.enabled: "false"
  exec.enabled: "false"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cmd-params-cm
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
data:
  server.insecure: "false"
```

SSO の認可と復旧用アクセスをテストした後に限り、admin.enabled=false を設定してください。`/argocd` サブパスを使う場合は、Ingress のルートと server.rootpath/basehref を合わせて設計してください。これは既定で必須の設定ではありません。コマンドラインや環境変数による設定では、コンポーネントのロールアウトが必要になる場合があります。

Rollouts など、サポート対象リソースには組み込みのヘルスチェックを優先してください。カスタム Lua は status がない場合にも有効な状態を返す必要があります。不明な状態を Healthy と同じものとして扱わないでください。カスタム Kustomize バージョンを使用するには、`kustomize.path.<version>` と実際の実行ファイルの両方が必要です。古い repositories/repository.credentials ConfigMap フィールドではなく、以下の Repository Secret を使用してください。

### Repository の認証情報

以下の例では、保護されたファイルから Secret を初期作成します。実際のユーザー、Repository、App ID を指定し、必要な読み取り権限だけを付与してください。トークン、秘密鍵、base64 エンコードされた Secret を Git にコミットしないでください。継続的なローテーションには、External Secrets など、管理主体を 1 つにしてください。

#### HTTPS 認証情報のテンプレート

```bash
set -euo pipefail
# Bootstrap one credential method; use an external secret manager for rotation.
# Credential files must contain only their value, without an accidental trailing newline.
kubectl -n argocd create secret generic github-repo-creds \
  --from-literal=url=https://github.com/myorg/ \
  --from-file=username=/secure/path/github-user \
  --from-file=password=/secure/path/github-token
kubectl -n argocd label secret github-repo-creds \
  argocd.argoproj.io/secret-type=repo-creds
```

repo-creds は URL プレフィックス用の認証情報テンプレートです。repository は個別の Repository を登録します。Repository に明示的な認証情報がすでに設定されている場合は、優先順位を確認してください。

#### SSH

```bash
set -euo pipefail
kubectl -n argocd create secret generic private-repo-ssh \
  --from-literal=type=git \
  --from-literal=url=git@github.com:myorg/private-repo.git \
  --from-file=sshPrivateKey=/secure/path/id_ed25519
kubectl -n argocd label secret private-repo-ssh \
  argocd.argoproj.io/secret-type=repository
```

SSH サーバーのホスト鍵を known hosts に追加する前に、信頼できる経路で検証してください。未検証の鍵スキャン結果を信頼しないでください。

#### GitHub App

```bash
set -euo pipefail
kubectl -n argocd create secret generic github-app-creds \
  --from-literal=url=https://github.com/myorg/ \
  --from-literal=githubAppID=123456 \
  --from-literal=githubAppInstallationID=12345678 \
  --from-file=githubAppPrivateKey=/secure/path/github-app.pem
kubectl -n argocd label secret github-app-creds \
  argocd.argoproj.io/secret-type=repo-creds
```

## ArgoCD のアップグレード

### アップグレード前のチェックリスト

インストール済みバージョンから対象バージョンまでに関係する破壊的変更ガイドをすべて確認し、ステージング環境でテストしてください。2.x から 3.5 へのバージョン表記を直接置き換えるだけで十分だと考えないでください。同じインストール管理主体を維持してください。Secret のバックアップは暗号化し、アクセスを制限してください。Git にコミットしても安全ではありません。

1. **リリースノートを確認**し、破壊的変更を把握する
2. **現在のインストールをバックアップする**:
   ```bash
   umask 077
   kubectl get applications,applicationsets -n argocd -o yaml > applications-backup.yaml
   kubectl get appprojects -n argocd -o yaml > projects-backup.yaml
   kubectl get secrets -n argocd -l argocd.argoproj.io/secret-type -o yaml > secrets-backup.yaml
   ```
3. **クラスターの互換性**、Chart の values、対象クラスターの権限、ロールバック/復元手順を確認する。設定のバックアップでは、アプリケーションのデータベースはバックアップされません。

### マニフェストを使ったアップグレード

```bash
# Apply new version manifests
kubectl apply --server-side -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.13/manifests/install.yaml

# Wait for rollout
kubectl rollout status deployment argocd-server -n argocd
kubectl rollout status deployment argocd-repo-server -n argocd
kubectl rollout status statefulset/argocd-application-controller -n argocd
```

### Helm を使ったアップグレード

```bash
# Update repo
helm repo update

# Check available versions
helm search repo argo/argo-cd --versions

# Upgrade
helm upgrade argocd argo/argo-cd \
  --namespace argocd \
  --values values.yaml \
  --version 10.8.4
```

### アップグレード後の検証

```bash
# Verify versions
argocd version

# Check all applications sync status
argocd app list

# Verify component health
kubectl get pods -n argocd
```

## インストールのトラブルシューティング

### よくある問題

**Pod が起動しない場合:**
```bash
# Check pod events
kubectl describe pod -n argocd -l app.kubernetes.io/name=argocd-server

# Check logs
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-server --tail=100
```

**Repository への接続に失敗する場合:**
```bash
# Test repository access
argocd repo list
argocd repo get https://github.com/myorg/myrepo.git
```

**証明書に問題がある場合:**
```bash
# Check TLS certificates
# Select the Secret actually used by the server (argocd-server-tls or its configured fallback).
: "${ARGOCD_TLS_SECRET:?Set the actual TLS Secret name}"
kubectl get secret -n argocd "$ARGOCD_TLS_SECRET" -o jsonpath='{.data.tls\.crt}' \
  | base64 -d | openssl x509 -noout -dates -subject -issuer
# An ALB frontend ACM certificate is a separate TLS layer.
```

## クイズ

学んだ内容を確認するには、[ArgoCD インストールクイズ](../../quizzes/gitops/argocd/01-installation-quiz.md)に挑戦してください。

### 参照資料

- [Argo CD 3.5.13 のインストール](https://github.com/argoproj/argo-cd/blob/v3.5.13/docs/operator-manual/installation.md)
- [Argo CD HA](https://github.com/argoproj/argo-cd/blob/v3.5.13/docs/operator-manual/high_availability.md)
- [EKS と Repository の設定](https://github.com/argoproj/argo-cd/blob/v3.5.13/docs/operator-manual/declarative-setup.md)
- [Ingress と gRPC](https://github.com/argoproj/argo-cd/blob/v3.5.13/docs/operator-manual/ingress.md)
- [Chart 10.8.4](https://github.com/argoproj/argo-helm/releases/tag/argo-cd-10.8.4)
- [Ingress NGINX のサポート終了](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)
