# Harbor

> **最終更新日**: 2026年12月19日

## 概要

Harborは、コンテナイメージの保存、署名、スキャンにエンタープライズ級の機能を提供する、オープンソースのクラウドネイティブなコンテナイメージレジストリです。CNCFのGraduatedプロジェクトとして、業界全体で成熟度、安全性、採用実績が実証されています。

### 主な機能

| 機能 | 説明 |
|---------|-------------|
| **マルチテナンシー** | RBACによるプロジェクト単位の分離 |
| **脆弱性スキャン** | Trivyスキャナーを内蔵 |
| **イメージ署名** | CosignとNotationをサポート |
| **レプリケーション** | レジストリ間のプッシュ／プルレプリケーション |
| **ガベージコレクション** | 未使用レイヤーを自動クリーンアップ |
| **プロキシキャッシュ** | リモートレジストリ（Docker Hubなど）をキャッシュ |
| **監査ログ** | 操作履歴をすべて記録 |
| **OIDC/LDAP** | エンタープライズ向けID連携 |
| **クォータ管理** | プロジェクトごとのストレージ上限 |
| **Robotアカウント** | 自動化用サービスアカウント |

### アーキテクチャ

![Harborの内部構造：PortalがCore APIの前面に立ち、Core APIがRegistry、Job Service、PostgreSQL、Redisに処理を振り分けます。Job ServiceはTrivyスキャナーを動かします。](../.gitbook/assets/en-container-registry-03-harbor-0.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-container-registry-03-harbor-0.html)

### コンポーネントの役割

| コンポーネント | 目的 |
|-----------|---------|
| **Core** | APIサーバー、認証、認可、プロジェクト管理 |
| **Registry** | Docker Distribution v2 APIの実装、イメージストレージ |
| **Job Service** | 非同期タスクの実行（レプリケーション、スキャン、GC） |
| **Trivy** | 脆弱性スキャンエンジン |
| **Portal** | 管理用Web UI |
| **PostgreSQL** | メタデータ、ユーザーデータ、監査ログ |
| **Redis** | ジョブキュー、セッションキャッシュ、レジストリキャッシュ |

## Helmによるインストール

2026-10-16時点で確認したベースラインは **Harbor 2.15.4 / Helm chart 1.19.2** です。アプリケーションのバージョンとChartのバージョンは異なります。Chart 1.19.2のデフォルトのappVersionは引き続き2.15.2であるため、デフォルト設定でHelmをインストールしても、GHSA-2phj-cp9f-qq6wなどの2.15.3のセキュリティ修正は含まれません。より新しいHarbor 2.16.0（2026-11-10リリース、Chart 1.20.0は2026-12-01公開）では、キャッシュバックエンドとしてRedisがValkeyに置き換えられているため、このページのRedis準備手順は同バージョンに対して確認されていません。この例では、外部のHA PostgreSQL、Redis、共有ストレージがすでに存在することを前提としており、valuesファイルではそれらをプロビジョニングしません。

### 前提条件

- サポート対象のKubernetes／Helmバージョン、DNS、メンテナンスされているIngress controller、およびその`IngressClass`を準備します。そのcontrollerのアップロード上限、タイムアウト、TLSを設定します。
- namespace `harbor`に`harbor-tls`証明書／鍵Secretを作成します。証明書はホスト名と一致している必要があります。また、クライアントとノードがそのCAを信頼する必要があります。
- Registryのレプリカを2つ別々のノードで動かすには、**共有RWX PVCまたはオブジェクトストレージ**が必要です。1つのEBS `gp3` RWO PVCを複数ノードで共有しても、HA構成にはなりません。
- PostgreSQLのデータベース`registry`、そのユーザー、およびSecret `harbor-database`内の`password`キーを準備します。`sslmode: require`で必須となるのは暗号化のみです。証明書とホスト名の検証が必要な場合は、CAの信頼と`verify-full`を確認してください。
- RedisはHarborが使用する複数の論理データベースをサポートしている必要があります。DB 0に制限されるRedis Clusterモードは使用しないでください。Secret `harbor-redis`に`REDIS_PASSWORD`を用意し、TLS接続を確認します。プライベートCAを使用する場合は、Chartの`caBundleSecretName`を使用してください。

```bash
helm repo add harbor https://helm.goharbor.io
helm repo update
helm show chart harbor/harbor --version 1.19.2
kubectl create namespace harbor
kubectl get ingressclass
kubectl get storageclass
```

### 初期認証情報

```bash
# Initial installation only: preserve this encryption key during upgrades.
umask 077
HARBOR_SETUP_DIR=$(mktemp -d)
python3 - "$HARBOR_SETUP_DIR" <<'PYTHON'
import getpass
import pathlib
import secrets
import sys
root = pathlib.Path(sys.argv[1])
(root / "admin-password").write_text(getpass.getpass("Initial Harbor admin password: "))
(root / "secretKey").write_text(secrets.token_hex(8))  # exactly 16 characters
PYTHON
kubectl create secret generic harbor-admin -n harbor \
  --from-file=HARBOR_ADMIN_PASSWORD="$HARBOR_SETUP_DIR/admin-password"
kubectl create secret generic harbor-encryption-key -n harbor \
  --from-file=secretKey="$HARBOR_SETUP_DIR/secretKey"
rm -rf -- "$HARBOR_SETUP_DIR"
```

### 本番用values.yaml

`harbor-values.yaml`として保存し、例示されているすべてのホスト名とStorageClassを置き換えます。負荷の実測値と利用可能なノードに合わせて、リソースのrequests／limitsとPodの分散設定を追加します。`serviceMonitor.enabled`を有効にするのは、Prometheus OperatorのCRDをインストールした後にしてください。

```yaml
expose:
  type: ingress
  tls:
    enabled: true
    certSource: secret
    secret:
      secretName: harbor-tls
  ingress:
    hosts:
      core: harbor.example.com
    className: your-ingress-class
    annotations: {}
externalURL: https://harbor.example.com
existingSecretAdminPassword: harbor-admin
existingSecretSecretKey: harbor-encryption-key
internalTLS:
  enabled: true
  certSource: auto
persistence:
  enabled: true
  resourcePolicy: keep
  persistentVolumeClaim:
    registry:
      storageClass: your-rwx-storage-class
      accessMode: ReadWriteMany
      size: 100Gi
    trivy:
      storageClass: your-storage-class
      size: 10Gi
core:
  replicas: 2
portal:
  replicas: 2
registry:
  replicas: 2
jobservice:
  replicas: 2
  jobLoggers: [database]
database:
  type: external
  external:
    host: harbor-db.internal
    port: "5432"
    username: harbor
    coreDatabase: registry
    existingSecret: harbor-database
    sslmode: require
redis:
  type: external
  external:
    addr: harbor-redis.internal:6379
    existingSecret: harbor-redis
    tlsOptions:
      enable: true
trivy:
  enabled: true
  skipUpdate: false
  skipJavaDBUpdate: false
  offlineScan: false
metrics:
  enabled: true
  serviceMonitor:
    enabled: false
```

### カスタム値を指定したインストール

```bash
helm template harbor harbor/harbor --version 1.19.2   --namespace harbor --values harbor-values.yaml > harbor-rendered.yaml
helm install harbor harbor/harbor --version 1.19.2   --namespace harbor --values harbor-values.yaml --wait --timeout 15m
kubectl get pods,svc,ingress,pvc -n harbor
docker login harbor.example.com --username admin
```

### Harborのアップグレード

アップグレードする前に、リリースノートでサポートされるアップグレード経路を確認します。メタデータ、レジストリデータ、設定、暗号化キーを一貫した復旧時点でバックアップし、復元をテストしてください。旧Chartと新Chartの値を比較し、ステージング環境でレンダリングとマイグレーションをテストします。`helm upgrade`では移行先のChartを固定してください。Helmのロールバックだけでは、データベースのマイグレーションが元に戻らない場合があります。

Notary v1はHarbor 2.9で削除されました。CosignとNotationは外部の署名ツールであり、その署名はレジストリ内にOCI artifactとして保存されます。

## プロジェクトとRBAC

APIの例では、HTTPS経由で到達できるテスト用Harborインスタンス、`curl`、`jq`があることを前提としています。必要な権限を持つユーザーを`HARBOR_USER`に設定してください。`curl --user "$HARBOR_USER"`を実行すると、パスワードの入力が求められます。自動化では、スコープを限定したRobot認証情報をSecret manager経由で渡し、ログに記録しないでください。

```bash
export HARBOR_USER=admin
```

### プロジェクトの種類

| 種類 | 説明 | ユースケース |
|------|-------------|----------|
| **Public** | 誰でもイメージをプルできる | オープンソース、共有ベースイメージ |
| **Private** | メンバーのみアクセス可能 | アプリケーションイメージ、内部ツール |

### プロジェクトの作成

```bash
# Create project via API
curl --fail-with-body -X POST "https://harbor.example.com/api/v2.0/projects" \
  -H "Content-Type: application/json" \
  --user "$HARBOR_USER" \
  -d '{
    "project_name": "myapp",
    "metadata": {
      "public": "false",
      "prevent_vul": "true",
      "auto_scan": "true",
      "severity": "high"
    },
    "storage_limit": 107374182400
  }'
```

### RBACロール

| ロール | 権限 |
|------|-------------|
| **Project Admin** | 全権限：メンバー、ポリシー、イメージの管理 |
| **Maintainer** | イメージのプッシュ／プル、スキャン、タグの削除 |
| **Developer** | イメージのプッシュ／プル。メンバー管理は含まれない |
| **Guest** | イメージのプルのみ |
| **Limited Guest** | artifactのプル／読み取り。プロジェクトメンバーやログの一覧表示は不可 |

### メンバーの追加

```bash
# Add user to project
curl --fail-with-body -X POST "https://harbor.example.com/api/v2.0/projects/myapp/members" \
  -H "Content-Type: application/json" \
  --user "$HARBOR_USER" \
  -d '{
    "role_id": 2,
    "member_user": {
      "username": "developer1"
    }
  }'

# Role IDs: 1=Admin, 2=Developer, 3=Guest, 4=Maintainer, 5=Limited Guest
```

### Robotアカウント

Robotアカウントは、CI/CD自動化用のサービスアカウントです。

```bash
# Create robot account
curl --fail-with-body -X POST "https://harbor.example.com/api/v2.0/robots" \
  -H "Content-Type: application/json" \
  --user "$HARBOR_USER" \
  -d '{
    "name": "ci-robot",
    "description": "Robot account for CI/CD pipelines",
    "duration": 90,
    "level": "project",
    "permissions": [
      {
        "kind": "project",
        "namespace": "myapp",
        "access": [
          {"resource": "repository", "action": "push"},
          {"resource": "repository", "action": "pull"}
        ]
      }
    ]
  }'

# Response includes robot name and secret
# {
#   "name": "robot$myapp+ci-robot",
#   "secret": "xxxxxxxxxxxxxxxxxxxx",
#   ...
# }
```

CI/CDでのRobotアカウントの使用方法：

```bash
# Docker login with robot account
read -r -p 'Robot name returned by Harbor: ' ROBOT_NAME
read -r -s -p 'Robot secret: ' ROBOT_SECRET
printf '\n'
printf '%s' "$ROBOT_SECRET" | docker login harbor.example.com \
  --username "$ROBOT_NAME" --password-stdin
unset ROBOT_SECRET

# Push image
docker push harbor.example.com/myapp/app:v1.0.0
```

## イメージレプリケーション

![Harborは2つのレプリケーション方向をサポートしています。外部レジストリからイメージをプルしてローカルにミラーする方法と、ソースHarborからリモートレジストリにイメージをプッシュして配布する方法です。](../.gitbook/assets/en-container-registry-03-harbor-1.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-container-registry-03-harbor-1.html)

Harborはレジストリ間の双方向レプリケーションをサポートしています。

以下のエンドポイントID `1`と`3`は例です。作成レスポンスの`Location`またはエンドポイント一覧から実際のIDを取得してください。スケジュール用cron式は秒を含む6フィールド形式です（`0 0 0 * * *`）。Job Serviceのタイムゾーンを確認してください。プルレプリケーションでは上流への接続が必要であり、完全に切断されたネットワークにはインポートできません。イベントレプリケーションが追従するのは、ローカルHarborでのプッシュ／タグ付けし直し／削除イベントであり、リモートレジストリで発生した任意の変更ではありません。

### レプリケーションモード

| モード | 説明 | ユースケース |
|------|-------------|----------|
| **Push** | Harborがリモートにプッシュする | エッジ拠点への配布 |
| **Pull** | Harborがリモートからプルする | Docker Hubのミラー、ECRとの同期 |

### レプリケーションエンドポイントの設定

```bash
# Create registry endpoint (e.g., Docker Hub)
curl --fail-with-body -X POST "https://harbor.example.com/api/v2.0/registries" \
  -H "Content-Type: application/json" \
  --user "$HARBOR_USER" \
  -d '{
    "name": "docker-hub",
    "type": "docker-hub",
    "url": "https://hub.docker.com",
    "credential": {
      "type": "basic",
      "access_key": "dockerhub-username",
      "access_secret": "<dockerhub-PAT>"
    }
  }'

# Create registry endpoint (ECR)
curl --fail-with-body -X POST "https://harbor.example.com/api/v2.0/registries" \
  -H "Content-Type: application/json" \
  --user "$HARBOR_USER" \
  -d '{
    "name": "aws-ecr",
    "type": "aws-ecr",
    "url": "https://123456789012.dkr.ecr.us-east-1.amazonaws.com",
    "credential": {
      "type": "basic",
      "access_key": "AKIAIOSFODNN7EXAMPLE",
      "access_secret": "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
    }
  }'

# Create registry endpoint (another Harbor)
curl --fail-with-body -X POST "https://harbor.example.com/api/v2.0/registries" \
  -H "Content-Type: application/json" \
  --user "$HARBOR_USER" \
  -d '{
    "name": "harbor-dr",
    "type": "harbor",
    "url": "https://harbor-dr.example.com",
    "credential": {
      "type": "basic",
      "access_key": "<replication-user>",
      "access_secret": "<replication-secret>"
    }
  }'
```

### レプリケーションルールの作成

```bash
# Pull replication from Docker Hub (mirror official images)
curl --fail-with-body -X POST "https://harbor.example.com/api/v2.0/replication/policies" \
  -H "Content-Type: application/json" \
  --user "$HARBOR_USER" \
  -d '{
    "name": "mirror-dockerhub-nginx",
    "src_registry": {"id": 1},
    "dest_namespace": "dockerhub-mirror",
    "filters": [
      {"type": "name", "value": "library/nginx"},
      {"type": "tag", "value": "1.*"}
    ],
    "trigger": {
      "type": "scheduled",
      "trigger_settings": {
        "cron": "0 0 0 * * *"
      }
    },
    "enabled": true,
    "replicate_deletion": false,
    "override": true,
    "speed": -1
  }'

# Push replication to DR site
curl --fail-with-body -X POST "https://harbor.example.com/api/v2.0/replication/policies" \
  -H "Content-Type: application/json" \
  --user "$HARBOR_USER" \
  -d '{
    "name": "replicate-to-dr",
    "dest_registry": {"id": 3},
    "filters": [
      {"type": "name", "value": "production/**"},
      {"type": "tag", "value": "v*"}
    ],
    "trigger": {
      "type": "event_based"
    },
    "enabled": true,
    "replicate_deletion": false,
    "override": true,
    "speed": 102400
  }'
```

### レプリケーションフィルター

| フィルターの種類 | 説明 | 例 |
|-------------|-------------|---------|
| `name` | リポジトリ名のパターン | `library/**`, `myapp/*` |
| `tag` | タグのパターン | `v*`, `latest` |
| `label` | Harborラベル | `production`, `approved` |
| `resource` | リソースの種類 | `image`, `chart` |

## 脆弱性スキャン

### Trivyとの連携

Harborはデフォルトの脆弱性スキャナーとしてTrivyを使用します。Trivyは次の項目をスキャンします。

- OSパッケージの脆弱性（Alpine、Debian、Ubuntu、RHELなど）
- アプリケーションの依存関係（npm、pip、gem、maven、go modules）


### プッシュ時スキャンの設定

```bash
# Enable automatic scanning for a project
curl --fail-with-body -X PUT "https://harbor.example.com/api/v2.0/projects/myapp" \
  -H "Content-Type: application/json" \
  --user "$HARBOR_USER" \
  -d '{
    "metadata": {
      "auto_scan": "true"
    }
  }'
```

### 手動スキャン

```bash
# Use the digest of an existing artifact from the Harbor UI/API.
: "${HARBOR_DIGEST:?Set the complete sha256 digest}"
curl --fail-with-body --user "$HARBOR_USER" -X POST \
  "https://harbor.example.com/api/v2.0/projects/myapp/repositories/app/artifacts/${HARBOR_DIGEST}/scan"
curl --fail-with-body --user "$HARBOR_USER" \
  "https://harbor.example.com/api/v2.0/projects/myapp/repositories/app/artifacts/${HARBOR_DIGEST}?with_scan_overview=true"
```

スキャンは非同期で実行されます。処理の完了とデータベースの鮮度を確認してください。レポートが空または不完全でも、問題のないスキャン結果とは限りません。単一コンポーネントの`app`の例とは異なり、`team/app`のようなネストされたリポジトリ名では、Harbor API向けに二重URLエンコードが必要です。

### CVE許可リスト

例外は、担当者、理由、有効期限を定めた承認済みCVEに限定してください。以下のPUTはプロジェクトの許可リストを置き換えるため、先に既存のエントリーを統合してください。システムリストの再利用を無効にし、承認済みの識別子と将来の有効期限を指定する必要があります。

```bash
# Review the existing project allowlist before replacing it.
: "${APPROVED_CVE:?Set an approved CVE identifier}"
: "${ALLOWLIST_EXPIRES_AT:?Set a future Unix timestamp in seconds}"
jq -n --arg cve "$APPROVED_CVE" --argjson expires "$ALLOWLIST_EXPIRES_AT" \
  '{metadata:{reuse_sys_cve_allowlist:"false"},
    cve_allowlist:{items:[{cve_id:$cve}],expires_at:$expires}}' > cve-allowlist.json
curl --fail-with-body --user "$HARBOR_USER" -X PUT \
  -H 'Content-Type: application/json' \
  --data-binary @cve-allowlist.json \
  'https://harbor.example.com/api/v2.0/projects/myapp'
```

### 脆弱なイメージのデプロイ防止

脆弱なイメージのプルをブロックするようにHarborを設定します。

```bash
# Set vulnerability prevention policy
curl --fail-with-body -X PUT "https://harbor.example.com/api/v2.0/projects/myapp" \
  -H "Content-Type: application/json" \
  --user "$HARBOR_USER" \
  -d '{
    "metadata": {
      "prevent_vul": "true",
      "severity": "high"
    }
  }'

# Severity options: none, low, medium, high, critical
```

このポリシーはレジストリからのプルを制御します。すでに実行中のコンテナや、キャッシュ済みイメージを使用するコンテナを検査したり停止したりするものではありません。自動スキャンを有効にしただけでは、プル防止は有効になりません。

## イメージ署名

署名はartifactの完全性と信頼された署名者を検証します。脆弱性を修正したり、実行中のPodを検査したりするものではありません。Cosign／Notationはそれぞれの公式ガイドに従ってインストールし、Harborおよびポリシーエンジンとの署名形式の互換性を確認してください。

### Cosignとの連携

```bash
# HARBOR_IMAGE must include an existing image digest, not a mutable tag.
: "${HARBOR_IMAGE:?Set harbor.example.com/myapp/app@sha256:<actual-digest>}"
cosign version
cosign generate-key-pair
cosign sign --key cosign.key "$HARBOR_IMAGE"
cosign verify --key cosign.pub "$HARBOR_IMAGE"
```

Keyless署名ではOIDC IDと透明性ログを使用します。検証時には、信頼するissuerとIDを制限する必要があります。鍵を使う例では、秘密鍵とそのパスワードを保護してください。完全に切断された環境では、公開Sigstoreサービスに依存するワークフローを直接使用できません。

### Notation（Notary v2）との連携

これはテスト専用の自己署名証明書を使用します。検証する前に、`generate-test`で作成したtrust store用の信頼ポリシーをインポートしてください。本番用ポリシーでは、組織のCA／鍵管理を使用し、署名者IDを明示的に制限してください。

```bash
notation version
notation login harbor.example.com
notation cert generate-test --default harbor-demo
notation sign "$HARBOR_IMAGE"
cat > trustpolicy.json <<'JSON'
{
  "version": "1.0",
  "trustPolicies": [{
    "name": "harbor-demo",
    "registryScopes": ["harbor.example.com/myapp/app"],
    "signatureVerification": {"level": "strict"},
    "trustStores": ["ca:harbor-demo"],
    "trustedIdentities": ["*"]
  }]
}
JSON
notation policy import trustpolicy.json
notation verify "$HARBOR_IMAGE"
```

### HarborでのCosign設定

プロジェクトのConfigurationでCosignまたはNotationのポリシーを選択します。両方を有効にすると、両方の署名タイプが必要になります。Chartには公開鍵検証用の`core.cosignKeyFile`オプションはありません。レジストリによる署名付属物の確認と、組織が信頼する鍵およびIDを用いた検証は区別してください。

### Kubernetesでのポリシー適用

デプロイ時の適用には、[イメージセキュリティ](../security/07-image-security.md)で説明されているKyvernoなどのadmission policyを設定します。有効な鍵または信頼できるOIDC issuer／ID、厳密なイメージスコープ、プライベートレジストリの認証情報を指定し、init／ephemeral containerも対象に含めてください。Enforceの前にAuditで、誤った鍵、署名のないイメージ、タグの付け替えによる失敗を含めて検証します。

## エアギャップ環境

Docker ComposeのオフラインインストーラーとKubernetes Helmによるデプロイは、別々のインストール経路です。オフラインインストーラーにはHarborのイメージが同梱されていますが、すべてのDocker／Composeパッケージ、Kubernetes chart、CNI、アプリケーションイメージ、Trivyデータベースが含まれるわけではありません。

### オフラインインストーラー

```bash
HARBOR_VERSION=2.15.4
curl --fail --location --remote-name \
  "https://github.com/goharbor/harbor/releases/download/v${HARBOR_VERSION}/harbor-offline-installer-v${HARBOR_VERSION}.tgz"
# Verify the release checksum/signature before transporting the bundle.
sha256sum "harbor-offline-installer-v${HARBOR_VERSION}.tgz" > harbor-bundle.sha256
# Transfer both files through the approved offline transport.
```

切断されたホストで、次のコマンドを実行します。ローカルで生成したSHA-256は転送時の完全性を検証するものですが、公開元のリリース署名の検証に代わるものではありません。

```bash
sha256sum -c harbor-bundle.sha256
tar xzf harbor-offline-installer-v2.15.4.tgz
cd harbor
cp harbor.yml.tmpl harbor.yml
# Set hostname, HTTPS certificate/key, strong admin/DB passwords and data_volume.
# For Trivy: preload DBs, set skip_update, skip_java_db_update and offline_scan.
# Install Docker Engine/Compose and other prerequisites from offline packages first.
./install.sh --with-trivy
```

### エアギャップKubernetes向けのイメージ事前ロード

対象となるサポート済みKubernetesバージョンに対応したkubeadmバイナリを使い、コントロールプレーンのイメージ一覧を取得します。CNI、CSI、Ingress、監視用イメージに加え、Chart／CRDも別途追加してください。kubeadmで管理されていないクラスターでは、そのディストリビューション独自のイメージ一覧を使用します。

```bash
: "${K8S_VERSION:?Set the exact supported Kubernetes patch version}"
kubeadm config images list --kubernetes-version "$K8S_VERSION" > kubeadm-images.txt
```

### イメージ同期の自動化スクリプト

TSVファイルで、ソースとターゲットの参照先を明示的に対応付けてください。ベース名だけでタグを付け直すと、レジストリ／namespace間で名前が衝突する場合があります。以下のBash／Skopeoの例では、すべてのプラットフォームをOCI archive経由で転送します。署名／SBOMのreferrerは、ツールのサポートに従って別途転送・検証する必要があります。

```text
# images.tsv: two columns separated by a TAB; replace the internal hostname.
docker.io/library/nginx:1.30.6	harbor.airgap.local/k8s-system/dockerhub/library/nginx:1.30.6
```

接続された環境で実行します。

```bash
#!/usr/bin/env bash
set -euo pipefail
mkdir -p image-bundle
: > image-bundle/import.tsv
index=0
while IFS=$'\t' read -r source target || [[ -n "$source" ]]; do
  [[ -z "$source" || "$source" == \#* ]] && continue
  [[ -n "$target" ]] || { echo 'Missing target image' >&2; exit 1; }
  index=$((index + 1))
  file="image-${index}.tar"
  skopeo copy --all "docker://${source}" "oci-archive:image-bundle/${file}"
  printf '%s\t%s\n' "$file" "$target" >> image-bundle/import.tsv
done < images.tsv
(cd image-bundle && sha256sum image-*.tar import.tsv > SHA256SUMS)
```

`image-bundle`を転送した後、切断された環境で実行します。

```bash
#!/usr/bin/env bash
set -euo pipefail
cd image-bundle
sha256sum -c SHA256SUMS
# Pre-create the target Harbor projects and trust its TLS CA.
skopeo login harbor.airgap.local
while IFS=$'\t' read -r file target; do
  skopeo copy --all "oci-archive:${file}" "docker://${target}"
done < import.tsv
```

対応付けた内部イメージURIをPod／Helm／kubeadmの設定に適用し、digest、プラットフォーム、プルを検証してください。`--all`はすべてのプラットフォームのmanifestを要求します。形式の変換によってdigestが変わることがあるため、ソースと転送先の結果を比較してください。

### エアギャップ環境でのTrivyデータベース更新

```bash
# Use a Trivy version compatible with the deployed Harbor scanner adapter.
trivy image --cache-dir ./trivy-cache --download-db-only
trivy image --cache-dir ./trivy-cache --download-java-db-only
tar -C trivy-cache -czf trivy-db-bundle.tgz db java-db
```

バンドルを各Trivyレプリカの永続キャッシュルート`/home/scanner/.cache/trivy`に展開します。`db/trivy.db`、`db/metadata.json`、`java-db/trivy-java.db`およびそのメタデータに対して、適切な所有権を設定してください。開いているデータベースを上書きするのではなく、スキャナーを停止するか、置き換え用PVC／init jobを使用します。上記の`tar -C`形式を使うと、キャッシュ内にホームディレクトリのパスが誤って入れ子になることを防げます。

```yaml
trivy:
  skipUpdate: true
  skipJavaDBUpdate: true
  offlineScan: true
```

`offlineScan`だけでは、すべてのデータベース更新が無効になるわけでも、欠落したデータベースが作成されるわけでもありません。データベースのインポートと鮮度を保つスケジュールを確立し、更新後に再スキャンしてください。Composeの`harbor.yml`における同等のキーは`skip_update`、`skip_java_db_update`、`offline_scan`です。

### Containerdの信頼設定

オフラインマニフェストでは、明示的な内部Harborイメージ参照を使用してください。任意の外部レジストリを`/v2/<project>`にリダイレクトしても、リポジトリパスや認証情報が自動的に書き換えられるわけではありません。各ノードにCAをインストールし、ランタイムのバージョンに適した設定を使用してください。

```toml
# containerd 2.x: /etc/containerd/config.toml
[plugins."io.containerd.cri.v1.images".registry]
  config_path = "/etc/containerd/certs.d"
# containerd 1.x uses plugins."io.containerd.grpc.v1.cri".registry instead.
```

```toml
# /etc/containerd/certs.d/harbor.airgap.local/hosts.toml
server = "https://harbor.airgap.local"
[host."https://harbor.airgap.local"]
  capabilities = ["pull", "resolve"]
  ca = "/etc/containerd/certs.d/harbor.airgap.local/ca.crt"
```

`config_path`を変更する場合は、ノードのメンテナンス手順に従ってcontainerdを再起動し、実際にCRIでプルできることを確認してください。namespaceを限定したプル専用認証情報を`imagePullSecrets`経由で渡します。

## HarborとKubernetesの連携

### imagePullSecretsの作成

```bash
# Create pull credentials in the same namespace as the consuming Pod.
umask 077
HARBOR_AUTH_DIR=$(mktemp -d)
python3 - "$HARBOR_AUTH_DIR/config.json" <<'PYTHON'
import base64
import getpass
import json
import pathlib
import sys
name = input("Pull robot name returned by Harbor: ")
password = getpass.getpass("Pull robot secret: ")
auth = base64.b64encode(f"{name}:{password}".encode()).decode()
pathlib.Path(sys.argv[1]).write_text(json.dumps({
    "auths": {"harbor.example.com": {"auth": auth}}
}))
PYTHON
kubectl create secret generic harbor-secret -n default \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson="$HARBOR_AUTH_DIR/config.json" \
  --dry-run=client -o yaml \
  | kubectl apply --server-side --field-manager=harbor-pull-secret -f -
rm -rf -- "$HARBOR_AUTH_DIR"
kubectl get secret harbor-secret -n default -o jsonpath='{.type}'
```

### ServiceAccountの設定

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-sa
  namespace: default
imagePullSecrets:
- name: harbor-secret
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: myapp
spec:
  replicas: 3
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      serviceAccountName: app-sa
      containers:
      - name: app
        image: harbor.example.com/myapp/app:v1.0.0
```

### プロキシキャッシュの設定

![クライアントからのプル要求がHarborのプロキシキャッシュに届きます。キャッシュヒットの場合はキャッシュ済みイメージが直接返され、キャッシュミスの場合は上流レジストリからイメージを取得してHarborに保存した後、クライアントに返します。](../.gitbook/assets/en-container-registry-03-harbor-2.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-container-registry-03-harbor-2.html)

外部レジストリのプロキシキャッシュとしてHarborを設定します。

```bash
# Create proxy cache project via API
curl --fail-with-body -X POST "https://harbor.example.com/api/v2.0/projects" \
  -H "Content-Type: application/json" \
  --user "$HARBOR_USER" \
  -d '{
    "project_name": "dockerhub-proxy",
    "registry_id": 1,
    "metadata": {
      "public": "true"
    }
  }'
```

たとえば`harbor.example.com/dockerhub-proxy/library/nginx:1.30.6`のように、明示的なプロキシパスをプルします。キャッシュミス時には上流へのアクセスが必要です。キャッシュ内容の鮮度、上流での削除の扱い、認証はプロキシプロジェクトの設定によって異なります。この機能はオフライン環境で必要なイメージがすべて揃うことを保証するものではありません。

### ガベージコレクション

GCは参照されていないblobを回収します。`delete_untagged`を有効にすると、タグのないartifactも削除されますが、digestでデプロイされている場合があります。デプロイ済み／ロールバック用イメージを事前に保護してください。以下の例では削除を行わず、ドライランを実行します。

```bash
curl --fail-with-body --user "$HARBOR_USER" -X POST \
  'https://harbor.example.com/api/v2.0/system/gc/schedule' \
  -H 'Content-Type: application/json' \
  -d '{"schedule":{"type":"Manual"},
       "parameters":{"delete_untagged":false,"dry_run":true}}'
curl --fail-with-body --user "$HARBOR_USER"   'https://harbor.example.com/api/v2.0/system/gc'
```

UIで実際の実行／スケジュールを設定する前に、結果を確認してください。HarborではGC中もプッシュ／プルが可能ですが、I/O負荷と直近アップロードの保護期間によって、空き容量の回収が遅れることがあります。

### タグ保持ポリシー

プロジェクトのPolicy → Tag Retention画面では、**保持する**対象を定義します。直近10回のプッシュと過去30日間の条件を組み合わせると、その**OR／和集合**が保持され、artifactが10個を超える場合があります。Dry Runを使って、除外されるタグ／artifact、署名との関連、デプロイ済み／ロールバック用digestを確認してください。

ポリシー作成エンドポイントは`/api/v2.0/retentions`であり、プロジェクトの`/tag-retention`エンドポイントではありません。推測したproject IDでポリシーを作成するのではなく、UIで設定済みの既存ポリシーを確認してドライランしてください。

```bash
curl --fail-with-body --user "$HARBOR_USER" \
  'https://harbor.example.com/api/v2.0/projects/myapp' \
  | jq '{project_id, retention_id: .metadata.retention_id}'
# Use the actual non-empty policy ID returned above.
: "${RETENTION_ID:?Set an existing retention policy ID}"
curl --fail-with-body --user "$HARBOR_USER"   "https://harbor.example.com/api/v2.0/retentions/${RETENTION_ID}"
curl --fail-with-body --user "$HARBOR_USER" -X POST \
  "https://harbor.example.com/api/v2.0/retentions/${RETENTION_ID}/executions" \
  -H 'Content-Type: application/json' -d '{"dry_run":true}'
```

## ベストプラクティス

### 高可用性

portal／core／jobservice／registryのレプリカをそれぞれ少なくとも2つに分散し、PostgreSQL、Redis、共有ストレージ自体のフェイルオーバーを検証してください。S3を使用する場合は、`persistence.imageChartStorage.type: s3`、bucket／region、明示的なregistry PodのIAM IDまたは`existingSecret`を設定します。長期間有効な鍵をvaluesに埋め込まないでください。IRSA／Pod Identityの利用には、registryイメージでの互換SDKサポート、正しいServiceAccount、スコープを限定したS3権限が必要です。静的鍵を省略しただけでは、IAMロールは設定されません。

### セキュリティ強化

外部／内部TLS、OIDC／LDAP、有効期限付きのスコープ限定Robotアカウント、監査ログ、パッチ管理を使用してください。レンダリング後のPodラベルとコンテナポート、および必要なDNS、core／registry／jobservice、PostgreSQL／Redis、スキャナーDB、レプリケーションの通信フローに基づいてNetworkPolicyを作成します。ポート443だけを一律に許可するポリシーでは、内部通信やDNSに支障が出ることがあります。文書化されていないHarbor UIの機能があると想定せず、IDプロバイダー側でパスワード／MFA要件を管理してください。

### バックアップ戦略

書き込み、レプリケーション、GCを調整し、PostgreSQL、registryのblob、設定、TLS、暗号化キーを一貫した復旧時点で取得してください。Helm valuesはデータベースやイメージをバックアップしません。S3のバージョニングや`aws s3 sync`だけでは、一貫性のあるスナップショットは保証されません。SecretのYAMLは単なるBase64エンコードなので、暗号化し、アクセスを制限したバックアップに保存してください。プロジェクト／Robot認証、digestによるプル、署名、ポリシー、スキャン結果の復元をテストします。

### 監視

Chartの`metrics.enabled`を使用し、Operator CRDが存在する場合は`metrics.serviceMonitor.enabled`も有効にします。`http-metrics`ポートを推測せず、生成されたServiceMonitor／Serviceのポートを確認してください。PrometheusのServiceMonitor selectorとnamespace selectorを一致させます。ストレージ／データベース容量、レプリケーション／スキャン／GCの失敗、キューの遅延、Trivy DBの鮮度、証明書／Robotアカウントの有効期限を監視します。

## まとめ

Harborは包括的なエンタープライズ級コンテナイメージレジストリソリューションであり、次の点に優れています。

- **セキュリティ**：脆弱性スキャン、イメージ署名、RBACを内蔵
- **柔軟性**：セルフホスト型で、データとインフラストラクチャを完全に管理可能
- **エアギャップ対応**：切断された環境向けに設計
- **マルチテナンシー**：プロジェクト単位の分離と細粒度のアクセス制御
- **連携**：サポート対象のレジストリアダプターとartifact形式を通じたレプリケーション

### Harborを選ぶ場面

| シナリオ | 推奨 |
|----------|----------------|
| エアギャップ環境 | Harborまたはその他のサポート対象セルフホスト型レジストリ |
| 厳格なデータ主権要件 | Harbor |
| マルチクラウドデプロイ | Harbor |
| AWSネイティブ環境でEKSを使用 | まずECRを検討し、高度な機能が必要ならHarbor |
| 小規模チームで運用リソースが限られる | Docker HubまたはECR |
| コンプライアンス対応が必要なエンタープライズ | HarborまたはECR |

### 主なポイント

1. **ストレージを慎重に計画する**：本番環境ではS3互換ストレージを使用
2. **レプリケーションを設定する**：初日からDRレプリケーションを構成
3. **スキャンを有効にする**：プッシュ時の自動スキャンと重大度しきい値を設定
4. **Robotアカウントを使用する**：CI/CDで個人の認証情報を使わない
5. **保持ポリシーを実装する**：ガベージコレクションと保持ポリシーを設定
6. **監視してアラートを出す**：Prometheusのメトリクスとアラートを使用
7. **定期的にバックアップする**：データベースのバックアップは災害復旧に不可欠

## 参考資料

- [Harbor 2.15.4リリース](https://github.com/goharbor/harbor/releases/tag/v2.15.4)
- [Harbor 2.16.0リリース](https://github.com/goharbor/harbor/releases/tag/v2.16.0)（2026-12-19参照）
- [Helm chart 1.19.2のvalues](https://github.com/goharbor/harbor-helm/blob/v1.19.2/values.yaml)
- [Harbor 2.15.4 APIスキーマ](https://github.com/goharbor/harbor/blob/v2.15.4/api/v2.0/swagger.yaml)
- [プロジェクトロールの権限](https://goharbor.io/docs/main/administration/managing-users/user-permissions-by-role/)
- [CosignとNotation](https://goharbor.io/docs/main/working-with-projects/working-with-images/sign-images/)
- [Containerdのレジストリホスト](https://github.com/containerd/containerd/blob/main/docs/hosts.md)
