# Harbor

> **最后更新**：2026年12月19日

## 概述

Harbor 是一个开源、云原生的容器镜像仓库，提供企业级功能，用于存储、签名和扫描容器镜像。作为 CNCF 毕业项目，Harbor 已证明其成熟度、安全性，并在业内得到广泛采用。

### 主要功能

| 功能 | 描述 |
|---------|-------------|
| **多租户** | 基于项目的隔离和 RBAC |
| **漏洞扫描** | 内置 Trivy 扫描器 |
| **镜像签名** | 支持 Cosign 和 Notation |
| **复制** | 在镜像仓库之间推送/拉取复制 |
| **垃圾回收** | 自动清理未使用的层 |
| **代理缓存** | 缓存远程镜像仓库（Docker Hub 等） |
| **审计日志** | 完整的操作历史 |
| **OIDC/LDAP** | 企业身份集成 |
| **配额管理** | 为每个项目设置存储限制 |
| **机器人账户** | 用于自动化的服务账户 |

### 架构

![Harbor 的内部结构：Portal 位于 Core API 前端；Core API 将请求分发到 Registry、Job Service、PostgreSQL 和 Redis，而 Job Service 则驱动 Trivy 扫描器。](../.gitbook/assets/en-container-registry-03-harbor-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-container-registry-03-harbor-0.html)

### 组件职责

| 组件 | 用途 |
|-----------|---------|
| **Core** | API 服务器、身份验证、授权、项目管理 |
| **Registry** | Docker Distribution v2 API 实现、镜像存储 |
| **Job Service** | 异步任务执行（复制、扫描、GC） |
| **Trivy** | 漏洞扫描引擎 |
| **Portal** | 用于管理的 Web UI |
| **PostgreSQL** | 元数据、用户数据、审计日志 |
| **Redis** | 任务队列、会话缓存、镜像仓库缓存 |

## Helm 安装

截至 2026年10月16日，审查过的基准版本为 **Harbor 2.15.4 / Helm Chart 1.19.2**。应用版本和 Chart 版本不同：Chart 1.19.2 仍默认使用 appVersion 2.15.2，因此默认 Helm 安装不会包含 2.15.3 的安全修复（例如 GHSA-2phj-cp9f-qq6w）。Harbor 2.16.0（于 2026年11月10日发布；Chart 1.20.0 于 2026年12月1日发布）更新一些，并以 Valkey 替代 Redis 作为缓存后端，因此本页中的 Redis 准备步骤尚未针对该版本进行验证。此示例假定外部 HA PostgreSQL、Redis 和共享存储已就绪；values 文件不会为其配置资源。

### 先决条件

- 准备受支持的 Kubernetes/Helm 版本、DNS、维护中的 Ingress 控制器及其 `IngressClass`。为该控制器配置上传限制、超时和 TLS。
- 在命名空间 `harbor` 中创建 `harbor-tls` 证书/密钥 Secret。证书必须与主机名匹配；客户端和节点必须信任其 CA。
- 在不同节点上运行两个 Registry 副本需要**共享的 RWX PVC 或对象存储**。在多个节点之间共享一个 EBS `gp3` RWO PVC 并不构成 HA 配置。
- 准备 PostgreSQL 数据库 `registry`、其用户，以及 Secret `harbor-database` 中的 `password` 键。`sslmode: require` 只要求加密；需要验证 CA 信任以及证书和主机名时，请使用 `verify-full`。
- Redis 必须支持 Harbor 使用的多个逻辑数据库。不要使用仅支持 DB 0 的 Redis Cluster 模式。将 `REDIS_PASSWORD` 准备在 Secret `harbor-redis` 中，并验证 TLS 连接。使用 Chart 的 `caBundleSecretName` 配置私有 CA。

```bash
helm repo add harbor https://helm.goharbor.io
helm repo update
helm show chart harbor/harbor --version 1.19.2
kubectl create namespace harbor
kubectl get ingressclass
kubectl get storageclass
```

### 初始凭据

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

### 生产环境 values.yaml

保存为 `harbor-values.yaml`，并替换所有示例主机名和 StorageClass。根据测得的负载和可用节点添加资源请求/限制及 Pod 分散配置。仅在安装 Prometheus Operator CRD 后启用 `serviceMonitor.enabled`。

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

### 使用自定义值安装

```bash
helm template harbor harbor/harbor --version 1.19.2   --namespace harbor --values harbor-values.yaml > harbor-rendered.yaml
helm install harbor harbor/harbor --version 1.19.2   --namespace harbor --values harbor-values.yaml --wait --timeout 15m
kubectl get pods,svc,ingress,pvc -n harbor
docker login harbor.example.com --username admin
```

### 升级 Harbor

升级前，请在发行说明中检查受支持的升级路径。在一致的恢复时间点备份元数据、镜像仓库数据、配置和加密密钥，并测试恢复过程。对比新旧 Chart 值，并在预发布环境中测试渲染和迁移。在 `helm upgrade` 中固定目标 Chart；仅执行 Helm 回滚可能无法撤销数据库迁移。

Notary v1 已在 Harbor 2.9 中移除。Cosign 和 Notation 是外部签名工具；其签名以 OCI 制品的形式存储在镜像仓库中。

## 项目和 RBAC

API 示例假定可通过 HTTPS 访问一个测试 Harbor 实例，并已安装 `curl` 和 `jq`。将 `HARBOR_USER` 设置为具有所需权限的用户。`curl --user "$HARBOR_USER"` 会提示输入密码。用于自动化时，请通过密钥管理器提供受限范围的机器人凭据，并确保不会记录这些凭据。

```bash
export HARBOR_USER=admin
```

### 项目类型

| 类型 | 描述 | 使用场景 |
|------|-------------|----------|
| **公开** | 任何人都可以拉取镜像 | 开源项目、共享基础镜像 |
| **私有** | 只有成员可以访问 | 应用镜像、内部工具 |

### 创建项目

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

### RBAC 角色

| 角色 | 权限 |
|------|-------------|
| **项目管理员** | 完全控制：管理成员、策略和镜像 |
| **维护者** | 推送/拉取镜像、扫描、删除标签 |
| **开发者** | 推送/拉取镜像；不包含成员管理 |
| **访客** | 只能拉取镜像 |
| **受限访客** | 拉取/读取制品；不能查看项目成员或日志列表 |

### 添加成员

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

### 机器人账户

机器人账户是用于 CI/CD 自动化的服务账户：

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

在 CI/CD 中使用机器人账户：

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

## 镜像复制

![Harbor 支持两个复制方向：从外部镜像仓库拉取镜像并在本地镜像仓库中保存副本，以及从源 Harbor 推送镜像到远程镜像仓库进行分发。](../.gitbook/assets/en-container-registry-03-harbor-1.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-container-registry-03-harbor-1.html)

Harbor 支持镜像仓库之间的双向复制。

以下的端点 ID `1` 和 `3` 仅为示例：请从创建响应中的 `Location` 或端点列表获取实际 ID。计划任务的 cron 表达式包含六个字段（含秒），例如 `0 0 0 * * *`；请检查 Job Service 的时区。拉取复制需要连接到上游，无法将内容导入完全断网的环境。事件复制会响应本地 Harbor 的推送/重新标记/删除事件，而不会响应远程镜像仓库中的任意更改。

### 复制模式

| 模式 | 描述 | 使用场景 |
|------|-------------|----------|
| **推送** | Harbor 推送到远程端 | 分发到边缘位置 |
| **拉取** | Harbor 从远程端拉取 | 镜像 Docker Hub、与 ECR 同步 |

### 设置复制端点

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

### 创建复制规则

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

### 复制筛选条件

| 筛选类型 | 描述 | 示例 |
|-------------|-------------|---------|
| `name` | 仓库名称模式 | `library/**`, `myapp/*` |
| `tag` | 标签模式 | `v*`, `latest` |
| `label` | Harbor 标签 | `production`, `approved` |
| `resource` | 资源类型 | `image`, `chart` |

## 漏洞扫描

### Trivy 集成

Harbor 使用 Trivy 作为默认漏洞扫描器。Trivy 会扫描：

- OS 软件包漏洞（Alpine、Debian、Ubuntu、RHEL 等）
- 应用程序依赖项（npm、pip、gem、maven、go modules）


### 推送时扫描配置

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

### 手动扫描

```bash
# Use the digest of an existing artifact from the Harbor UI/API.
: "${HARBOR_DIGEST:?Set the complete sha256 digest}"
curl --fail-with-body --user "$HARBOR_USER" -X POST \
  "https://harbor.example.com/api/v2.0/projects/myapp/repositories/app/artifacts/${HARBOR_DIGEST}/scan"
curl --fail-with-body --user "$HARBOR_USER" \
  "https://harbor.example.com/api/v2.0/projects/myapp/repositories/app/artifacts/${HARBOR_DIGEST}?with_scan_overview=true"
```

扫描是异步的。请检查扫描是否完成以及数据库是否为最新；空报告或不完整报告并不代表扫描结果干净。与单组件的 `app` 示例不同，嵌套仓库名称（如 `team/app`）需要对 Harbor API 执行双重 URL 编码。

### CVE 允许列表

仅针对经过批准的 CVE 设置例外，并指定负责人、理由和到期时间。以下 PUT 请求会替换项目允许列表，因此请先合并现有条目。此操作会停用系统列表复用，并要求提供经批准的标识符和未来的到期时间。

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

### 防止部署存在漏洞的镜像

配置 Harbor 阻止拉取存在漏洞的镜像：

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

此策略会限制从镜像仓库拉取镜像；它不会检查或停止已经运行或正在使用缓存镜像的容器。仅启用自动扫描并不会启用拉取防护。

## 镜像签名

签名用于验证制品完整性和签名者是否可信。它们不会修补漏洞，也不会检查正在运行的 Pod。请按照 Cosign/Notation 官方指南进行安装，并验证签名格式与 Harbor 及策略引擎的兼容性。

### Cosign 集成

```bash
# HARBOR_IMAGE must include an existing image digest, not a mutable tag.
: "${HARBOR_IMAGE:?Set harbor.example.com/myapp/app@sha256:<actual-digest>}"
cosign version
cosign generate-key-pair
cosign sign --key cosign.key "$HARBOR_IMAGE"
cosign verify --key cosign.pub "$HARBOR_IMAGE"
```

无密钥签名使用 OIDC 身份和透明度日志；验证时必须限制可信的签发者和身份。在基于密钥的示例中，请保护私钥及其密码。完全断网的环境无法直接使用依赖公共 Sigstore 服务的工作流。

### Notation（Notary v2）集成

此处使用仅供测试的自签名证书。验证前，请为 `generate-test` 创建的信任存储导入信任策略。生产环境策略应使用组织的 CA/密钥管理，并明确限制签名者身份。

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

### 在 Harbor 中配置 Cosign

在项目的 Configuration 中选择 Cosign 或 Notation 策略。若同时启用两者，则需要两种签名类型。Chart 没有用于公钥验证的 `core.cosignKeyFile` 选项。请区分镜像仓库的签名附属项检查，以及针对组织可信密钥和身份进行的验证。

### Kubernetes 策略强制执行

若要在部署时强制执行策略，请按照[镜像安全](../security/07-image-security.md)中的说明配置 Kyverno 等准入策略。提供有效密钥或可信的 OIDC 签发者/身份、精确的镜像范围和私有镜像仓库凭据；同时涵盖 init/ephemeral 容器。先在 Audit 模式下验证，再切换到 Enforce 模式，并测试错误密钥、未签名镜像和标签重新指向等失败场景。

## 气隙环境

Docker Compose 离线安装程序和 Kubernetes Helm 部署是两种独立的安装路径。离线安装程序会打包 Harbor 镜像，但不会包含所有 Docker/Compose 软件包、Kubernetes Chart、CNI、应用镜像或 Trivy 数据库。

### 离线安装程序

```bash
HARBOR_VERSION=2.15.4
curl --fail --location --remote-name \
  "https://github.com/goharbor/harbor/releases/download/v${HARBOR_VERSION}/harbor-offline-installer-v${HARBOR_VERSION}.tgz"
# Verify the release checksum/signature before transporting the bundle.
sha256sum "harbor-offline-installer-v${HARBOR_VERSION}.tgz" > harbor-bundle.sha256
# Transfer both files through the approved offline transport.
```

在断网主机上运行以下命令。本地生成的 SHA-256 校验和只能验证传输完整性，不能替代对发布者签名的验证。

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

### 为气隙 Kubernetes 预载镜像

使用匹配的 kubeadm 二进制文件，列出与确切受支持 Kubernetes 版本对应的控制平面镜像。请另行添加 CNI、CSI、Ingress 和监控镜像以及 Chart/CRD。对于非 kubeadm 管理的集群，请使用该发行版自身的镜像清单。

```bash
: "${K8S_VERSION:?Set the exact supported Kubernetes patch version}"
kubeadm config images list --kubernetes-version "$K8S_VERSION" > kubeadm-images.txt
```

### 自动化镜像同步脚本

在 TSV 文件中明确映射源和目标镜像引用。仅根据基本名称重新标记镜像可能导致不同镜像仓库/命名空间之间发生冲突。以下 Bash/Skopeo 示例通过 OCI 归档传输所有平台。签名/SBOM referrer 需要根据工具支持情况单独传输和验证。

```text
# images.tsv: two columns separated by a TAB; replace the internal hostname.
docker.io/library/nginx:1.30.6	harbor.airgap.local/k8s-system/dockerhub/library/nginx:1.30.6
```

在联网环境中运行：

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

传输 `image-bundle` 后，在断网环境中运行：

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

将映射后的内部镜像 URI 应用到 Pod/Helm/kubeadm 配置中，并验证摘要、平台和拉取操作。`--all` 会请求所有平台的 manifest；表示方式转换可能会改变摘要，因此请对比源端和目标端的结果。

### 气隙环境中的 Trivy 数据库更新

```bash
# Use a Trivy version compatible with the deployed Harbor scanner adapter.
trivy image --cache-dir ./trivy-cache --download-db-only
trivy image --cache-dir ./trivy-cache --download-java-db-only
tar -C trivy-cache -czf trivy-db-bundle.tgz db java-db
```

将归档解压到每个 Trivy 副本的持久缓存根目录 `/home/scanner/.cache/trivy` 中，并确保 `db/trivy.db`、`db/metadata.json`、`java-db/trivy-java.db` 及其元数据的所有权正确。请停止扫描器，或使用替换用 PVC/init job，而不要覆盖正在打开的数据库。上述 `tar -C` 写法可避免意外将 home 目录路径嵌套到缓存目录中。

```yaml
trivy:
  skipUpdate: true
  skipJavaDBUpdate: true
  offlineScan: true
```

仅设置 `offlineScan` 既不会禁用所有数据库更新，也不会创建缺失的数据库。请制定数据库导入/新鲜度计划，并在更新后重新扫描。Compose `harbor.yml` 中对应的键为 `skip_update`、`skip_java_db_update` 和 `offline_scan`。

### Containerd 信任配置

在离线 manifest 中使用明确的内部 Harbor 镜像引用。将任意外部镜像仓库重定向到 `/v2/<project>` 并不会自动重写仓库路径或凭据。在每个节点上安装 CA，并使用适合其运行时版本的配置。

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

更改 `config_path` 时，请按照节点维护流程重启 containerd，然后验证实际 CRI 拉取操作。通过命名空间范围内仅具有拉取权限的 `imagePullSecrets` 提供凭据。

## Harbor 与 Kubernetes 集成

### 创建 imagePullSecrets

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

### ServiceAccount 配置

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

### 代理缓存配置

![客户端的拉取请求会到达 Harbor 代理缓存；命中缓存时，缓存的镜像会直接返回给客户端；未命中时，Harbor 会从上游镜像仓库获取镜像、将其存储在 Harbor 中，然后返回给客户端。](../.gitbook/assets/en-container-registry-03-harbor-2.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-container-registry-03-harbor-2.html)

将 Harbor 配置为外部镜像仓库的代理缓存：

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

拉取明确指定的代理路径，例如 `harbor.example.com/dockerhub-proxy/library/nginx:1.30.6`。缓存未命中时需要访问上游。缓存内容的新鲜度、上游删除行为和身份验证方式取决于代理项目配置；这并不保证离线环境中所需内容完整无缺。

### 垃圾回收

GC 会回收不再被引用的 Blob。`delete_untagged` 还会删除无标签制品，但这些制品仍可能通过摘要部署。请先保护已部署/用于回滚的镜像。以下示例会执行试运行，不会删除内容。

```bash
curl --fail-with-body --user "$HARBOR_USER" -X POST \
  'https://harbor.example.com/api/v2.0/system/gc/schedule' \
  -H 'Content-Type: application/json' \
  -d '{"schedule":{"type":"Manual"},
       "parameters":{"delete_untagged":false,"dry_run":true}}'
curl --fail-with-body --user "$HARBOR_USER"   'https://harbor.example.com/api/v2.0/system/gc'
```

请先检查结果，再在 UI 中配置实际运行或计划任务。Harbor 支持在 GC 期间进行推送/拉取，但 I/O 负载和近期上传保护时间窗口可能会延迟空间回收。

### 标签保留策略

在项目的 Policy → Tag Retention 视图中，定义要**保留**的内容。将最近 10 次推送与最近 30 天的内容条件组合后，会保留二者的 **OR/并集**，因此制品数量可能超过 10 个。使用 Dry Run 检查排除的标签/制品、签名关系以及已部署/用于回滚的摘要。

策略创建端点是 `/api/v2.0/retentions`，而不是项目级 `/tag-retention` 端点。不要使用猜测的项目 ID 创建策略；请检查并试运行在 UI 中配置的现有策略。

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

## 最佳实践

### 高可用性

至少将两个 Portal/Core/Job Service/Registry 副本分散运行，并验证 PostgreSQL、Redis 和共享存储本身的故障转移能力。对于 S3，设置 `persistence.imageChartStorage.type: s3`、存储桶/区域，以及明确的 Registry Pod IAM 身份或 `existingSecret`。不要在 values 中嵌入长期密钥。IRSA/Pod Identity 需要 Registry 镜像中的 SDK 支持、正确的 ServiceAccount 和范围受限的 S3 权限；仅省略静态密钥并不会配置 IAM 角色。

### 加固安全性

使用外部/内部 TLS、OIDC/LDAP、设有到期时间且范围受限的机器人账户、审计日志和补丁管理。根据渲染后的 Pod 标签/容器端口以及所需的 DNS、Core/Registry/Job Service、PostgreSQL/Redis、扫描器数据库和复制流量配置 NetworkPolicy。仅允许 443 端口的宽泛策略可能会破坏内部流量和 DNS。请通过身份提供方管理密码/MFA 要求，不要假定 Harbor UI 中存在未记录的控制项。

### 备份策略

协调写入、复制和 GC，在一致的恢复时间点备份 PostgreSQL、镜像仓库 Blob、配置、TLS 和加密密钥。Helm values 不会备份数据库/镜像；仅使用 S3 版本控制或 `aws s3 sync` 也无法保证快照一致性。Secret YAML 只是经过 Base64 编码，因此应将其存储在经过加密且受访问控制的备份中。测试项目/机器人身份验证、摘要拉取、签名、策略和扫描结果的恢复过程。

### 监控

使用 Chart 的 `metrics.enabled`，并在 Operator CRD 已就绪时启用 `metrics.serviceMonitor.enabled`。检查生成的 ServiceMonitor/Service 端口，而不要猜测 `http-metrics` 端口。使 Prometheus ServiceMonitor 和命名空间选择器相匹配。监控存储/数据库容量、复制/扫描/GC 失败、队列延迟、Trivy DB 新鲜度以及证书/机器人账户到期情况。

## 总结

Harbor 提供全面的企业级容器镜像仓库解决方案，在以下方面表现出色：

- **安全性**：内置漏洞扫描、镜像签名和 RBAC
- **灵活性**：自托管，可完全控制数据和基础设施
- **气隙支持**：专为断网环境设计
- **多租户**：基于项目的隔离和细粒度访问控制
- **集成能力**：通过受支持的镜像仓库适配器和制品格式进行复制

### 何时选择 Harbor

| 场景 | 建议 |
|----------|----------------|
| 气隙环境 | Harbor 或其他受支持的自托管镜像仓库 |
| 严格的数据主权要求 | Harbor |
| 多云部署 | Harbor |
| 采用 EKS 的 AWS 原生环境 | 优先考虑 ECR；需要高级功能时考虑 Harbor |
| 团队规模小、运维资源有限 | Docker Hub 或 ECR |
| 有合规要求的企业 | Harbor 或 ECR |

### 要点

1. **谨慎规划存储**：在生产环境中使用兼容 S3 的存储
2. **配置复制**：从第一天起就设置 DR 复制
3. **启用扫描**：推送时自动扫描，并设置严重程度阈值
4. **使用机器人账户**：切勿在 CI/CD 中使用个人凭据
5. **实施保留策略**：配置垃圾回收和保留策略
6. **监控并告警**：使用 Prometheus 指标和告警
7. **定期备份**：数据库备份对于灾难恢复至关重要

## 参考资料

- [Harbor 2.15.4 发布说明](https://github.com/goharbor/harbor/releases/tag/v2.15.4)
- [Harbor 2.16.0 发布说明](https://github.com/goharbor/harbor/releases/tag/v2.16.0)（访问日期：2026年12月19日）
- [Helm Chart 1.19.2 values](https://github.com/goharbor/harbor-helm/blob/v1.19.2/values.yaml)
- [Harbor 2.15.4 API Schema](https://github.com/goharbor/harbor/blob/v2.15.4/api/v2.0/swagger.yaml)
- [项目角色权限](https://goharbor.io/docs/main/administration/managing-users/user-permissions-by-role/)
- [Cosign 和 Notation](https://goharbor.io/docs/main/working-with-projects/working-with-images/sign-images/)
- [Containerd 镜像仓库主机配置](https://github.com/containerd/containerd/blob/main/docs/hosts.md)
