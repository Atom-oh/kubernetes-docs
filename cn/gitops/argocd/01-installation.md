# ArgoCD 安装

> **审查基线**：Argo CD 3.5.2 / Helm Chart 10.8.4；清单和 CLI 固定版本已更新至补丁版本 3.5.13（示例未重新运行）
> **最后更新**：2026年12月19日

## 目录
- [前提条件](#prerequisites)
- [安装方法](#installation-methods)
- [CLI 安装](#cli-installation)
- [初始访问](#initial-access)
- [高可用设置](#high-availability-setup)
- [Amazon EKS 上的 ArgoCD](#argocd-on-amazon-eks)
- [声明式设置](#declarative-setup)
- [升级 ArgoCD](#upgrading-argocd)

## 前提条件

本指南介绍自管理安装。EKS 托管 Argo CD 使用单独的功能创建、授权和配置流程；不要在该环境中叠加自管理安装。请查看[概览兼容性表](README.md)和 EKS 支持时段。Chart 的最低 kubeVersion 不代表经过测试或获得支持。

拥有创建命名空间的权限，并不能证明你拥有操作 CRD、ClusterRole 和绑定的权限。请检查实际上下文和授权。HA 套件需要至少三个节点才能实现反亲和性。应根据应用、集群和仓库规模测量 CPU/内存需求；固定使用 10/50GB Redis PVC 并非普遍必要。

```bash
kubectl version --client
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create customresourcedefinitions.apiextensions.k8s.io
kubectl auth can-i create clusterrolebindings.rbac.authorization.k8s.io
```

## 安装方法

选择一种安装管理方式：manifests、Helm 或 Kustomize。以下非 HA/HA 命令是可选方案，并非需要依次执行的步骤。使用自定义命名空间时，还需要更新 ClusterRoleBindings 中的 ServiceAccount 主体。

### 方法 1：普通 Manifests（推荐用于入门）

使用官方 manifests 的最简单安装方法：

```bash
# Create namespace
kubectl create namespace argocd

# Install ArgoCD (non-HA)
kubectl apply --server-side -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.13/manifests/install.yaml

```

要实现高可用：

```bash
# Install HA manifests
kubectl apply --server-side -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.13/manifests/ha/install.yaml
```

### 方法 2：Helm Chart（推荐用于生产环境）

Helm Chart 提供更多配置选项：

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

Chart 10.8.4 部署的是 Argo CD v3.5.2（其 `appVersion`），而不是 manifests 示例中固定的 3.5.13 补丁版本，因此缺少 3.5.4 及之后补丁版本中的修复。没有 argo-cd Chart 发布 3.5.13：最后一个 3.5.x Chart 是 10.11.7（v3.5.7），而 10.12+ 部署 Argo CD 3.6，因此若不经过审查升级到次要版本，Helm 路径就无法达到这个补丁版本。更改固定版本前，请先阅读 Chart 更新日志。

生产环境的 `values.yaml` 示例：

以下是需要在实际负载下调整的 HA 起始配置。该 Chart 配置了控制器分片数量和 ApplicationSet 领导者选举；Dex 仍为一个副本。请选择默认安装或自定义安装。请先检查 `helm template` 的输出；只有在已安装 Operator CRD 时才启用 ServiceMonitor。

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

### 方法 3：Kustomize

用于通过 GitOps 管理的 ArgoCD 安装：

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

使用以下命令应用：

```bash
kubectl apply --server-side -k .
```

## CLI 安装

### Linux / macOS

将以下内容保存为脚本并运行。请确保 CPU 架构与服务器版本匹配，并验证官方发布包校验和。在 macOS 上也可以使用 Homebrew；请检查已安装的版本。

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

从 v3.5.13 发布包下载 `argocd-windows-amd64.exe` 和 `cli_checksums.txt`。将 `Get-FileHash -Algorithm SHA256` 的结果与对应的校验和条目进行比较。将其安装到由用户拥有的目录，并添加到用户 PATH 中，而不是默认使用 System32。

### 命令补全

```bash
# Bash session
source <(argocd completion bash)
# Zsh alternative:
# source <(argocd completion zsh)
```

## 初始访问

### 选项 1：端口转发（开发环境）

```bash
# Forward API server port
kubectl port-forward svc/argocd-server -n argocd 8080:443

# Access at https://localhost:8080
```

### 通过 Ingress 访问

使用维护中的控制器、有效证书和明确设定的访问边界。社区版 ingress-nginx 已于 2026 年 3 月退役，因此此处不将其作为新的默认方案。下方 EKS 部分提供了统一的内部 ALB/HTTPS 后端示例；如需透传/gRPC，请遵循其他控制器的文档。

### 获取初始密码

```bash
# Get the auto-generated admin password
kubectl -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath="{.data.password}" | base64 -d && echo
```

### 登录

```bash
# CLI login
argocd login argocd.example.com

# Or with port-forwarding
argocd login localhost:8080

# Use the interactive password prompt
argocd login localhost:8080 --username admin
```

### 更改管理员密码

```bash
# Update password interactively
argocd account update-password

# Delete the initial secret after changing password
kubectl -n argocd delete secret argocd-initial-admin-secret
```

## 高可用设置

### HA 架构

![API/Repo 副本和 Application Controller 分片使用 Redis HA 缓存，并由 Sentinel 支持 Redis 故障转移。](../../.gitbook/assets/en-gitops-argocd-01-installation-0.png)

[🔍 查看交互式图示](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-01-installation-0.html)

请检查渲染后的 Helm 示例中的以下内容。

- Application Controller 会将集群分配到各个分片，而不是使用一个全局领导者和备用实例。该 Chart 会使副本数与 `ARGOCD_CONTROLLER_REPLICAS` 保持一致。请验证算法、重新分配和恢复行为；动态分配是单独的功能。
- ApplicationSet 领导者选举与 Application Controller 分片不同。此 Chart 会为多个 ApplicationSet 副本启用领导者选举。
- 随附的 Dex 使用内存存储；增加副本可能导致数据不一致。请保持默认的单副本设置，并为其他 HA 需求验证受支持的设计。
- Redis 是可丢弃的缓存；Argo 配置持久保存在 Kubernetes 对象中。Redis HA 副本数由 `redis-ha.replicas` 指定，而不是 `redis-ha.redis.replicas`。该套件使用三个 Redis/Sentinel 实例。
- PDB 限制自愿驱逐，不限制节点故障或所有滚动更新。请测试实例分布、就绪状态、依赖关系和协调恢复。
- 请根据实际的清单生成/内存负载调整 Repo Server 并发数、HPA 和 CPU 限制。不存在“100 个应用就需要两个分片”这样的通用阈值。

## Amazon EKS 上的 ArgoCD

### ALB 和 TLS

本示例使用内部 ALB。请准备好 AWS Load Balancer Controller、子网/标签/安全组、DNS 和有效的同区域 ACM 证书。替换证书占位符/主机名，并为管理客户端提供访问 ALB 的网络连接。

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

由于后端使用 HTTPS，请保持 `server.insecure=false`。CLI 流量通过这个单一 HTTP 目标组时，请使用 `--grpc-web`。如需原生 gRPC，则必须按照上游文档配置单独的 gRPC 目标组和路由条件。

```bash
argocd login argocd.example.com --grpc-web
```

### IRSA 和特定功能所需的权限

仅添加 IAM 注解并不能配置 AWS 集成或令牌续期。请区分各项功能实际使用的身份。

| 功能 | 身份 |
|---|---|
| 部署到另一个 EKS API | Controller 和所需的 ApplicationSet/Server 管理角色 → 目标 AssumeRole → EKS Access Entry/RBAC |
| 读取 OCI/Helm 源 | 实际的 Repo Server 仓库认证、凭据提供程序和令牌续期 |
| 发现镜像/更新 Git | 单独的 Image Updater |
| 读取 Secrets Manager | 实际 AWS 调用方的角色，例如 External Secrets |
| 拉取 Pod 镜像 | 节点角色或 Fargate 执行角色 |

IRSA 需要 OIDC 提供程序以及限制了 aud/sub 的信任关系；Pod Identity 则需要 Agent、关联配置和受支持的 SDK。请将目标信任关系和管理角色的 AssumeRole 权限限制到预期的 ARN。另行配置目标 EKS 访问条目、命名空间授权和 API 连通性。在需要的情况下，更改工作负载身份后应重新创建受影响的 Pod。

### 声明式注册 EKS 集群

建立角色和权限后，使用实际的端点和 CA 进行注册。明确选择管理集群的 kubeconfig 上下文。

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

命令式的 `argocd cluster add` 接受 kubeconfig 上下文名称。EKS 默认上下文可能是 ARN，但这并不意味着它会调用一个接受任意 ARN 的 AWS API。该命令可能会创建目标 ServiceAccount/RBAC 对象；请将其权限限定在所需的命名空间和权限范围内。

## 声明式设置

对于 Helm，请在 values 中管理 `configs.cm`/`configs.params`。对于 manifests，请将下方所需的键合并到现有设置中。避免 Helm 和单独的 kubectl 管理方同时争用同一字段。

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

只有在测试了 SSO 授权和恢复访问后，才将 admin.enabled 设为 false。应结合 ingress 路由和 server.rootpath/basehref 一起设计任何 /argocd 子路径；这不是默认要求。命令行/环境设置可能需要滚动重启相应组件。

对于受支持的资源（如 Rollouts），优先使用内置健康检查。自定义 Lua 即使在 status 缺失时也必须返回有效状态；不要将未知状态等同于 Healthy。自定义 Kustomize 版本需要配置 `kustomize.path.<version>` 并提供实际可执行文件。请使用下方的仓库 Secrets，而不要使用旧版 repositories/repository.credentials ConfigMap 字段。

### 仓库凭据

以下示例通过受保护的文件初始化 Secrets。请提供实际的用户/仓库/App ID，并且只授予所需的读取权限。不要将令牌、私钥或 base64 编码的 Secret 提交到 Git。后续轮换应交由单一管理方负责，例如 External Secrets。

#### HTTPS 凭据模板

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

repo-creds 是 URL 前缀凭据模板；repository 用于注册单个仓库。如果仓库已有显式凭据，请检查凭据优先级。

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

将 SSH 服务器主机密钥添加到 known hosts 前，请通过可信渠道验证该密钥；不要信任未经验证的密钥扫描结果。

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

## 升级 ArgoCD

### 升级前检查清单

查看从当前安装版本到目标版本期间所有相关的破坏性变更指南，并在暂存环境中测试。不要认为将 2.x 版本直接替换为 3.5 版本就足够了。继续使用同一个安装管理方。加密 Secret 备份并限制其访问权限；这些备份不适合提交到 Git。

1. **查看发行说明**，了解破坏性变更
2. **备份当前安装**：
   ```bash
   umask 077
   kubectl get applications,applicationsets -n argocd -o yaml > applications-backup.yaml
   kubectl get appprojects -n argocd -o yaml > projects-backup.yaml
   kubectl get secrets -n argocd -l argocd.argoproj.io/secret-type -o yaml > secrets-backup.yaml
   ```
3. **检查集群兼容性**、Chart values、目标集群权限以及回滚/恢复流程。配置备份不包含应用数据库。

### 通过 Manifests 升级

```bash
# Apply new version manifests
kubectl apply --server-side -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.13/manifests/install.yaml

# Wait for rollout
kubectl rollout status deployment argocd-server -n argocd
kubectl rollout status deployment argocd-repo-server -n argocd
kubectl rollout status statefulset/argocd-application-controller -n argocd
```

### 通过 Helm 升级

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

### 升级后验证

```bash
# Verify versions
argocd version

# Check all applications sync status
argocd app list

# Verify component health
kubectl get pods -n argocd
```

## 安装故障排除

### 常见问题

**Pod 无法启动：**
```bash
# Check pod events
kubectl describe pod -n argocd -l app.kubernetes.io/name=argocd-server

# Check logs
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-server --tail=100
```

**仓库连接失败：**
```bash
# Test repository access
argocd repo list
argocd repo get https://github.com/myorg/myrepo.git
```

**证书问题：**
```bash
# Check TLS certificates
# Select the Secret actually used by the server (argocd-server-tls or its configured fallback).
: "${ARGOCD_TLS_SECRET:?Set the actual TLS Secret name}"
kubectl get secret -n argocd "$ARGOCD_TLS_SECRET" -o jsonpath='{.data.tls\.crt}' \
  | base64 -d | openssl x509 -noout -dates -subject -issuer
# An ALB frontend ACM certificate is a separate TLS layer.
```

## 测验

要检验所学内容，请尝试 [ArgoCD 安装测验](../../quizzes/gitops/argocd/01-installation-quiz.md)。

### 参考资料

- [Argo CD 3.5.13 安装](https://github.com/argoproj/argo-cd/blob/v3.5.13/docs/operator-manual/installation.md)
- [Argo CD HA](https://github.com/argoproj/argo-cd/blob/v3.5.13/docs/operator-manual/high_availability.md)
- [EKS 和仓库设置](https://github.com/argoproj/argo-cd/blob/v3.5.13/docs/operator-manual/declarative-setup.md)
- [Ingress 和 gRPC](https://github.com/argoproj/argo-cd/blob/v3.5.13/docs/operator-manual/ingress.md)
- [Chart 10.8.4](https://github.com/argoproj/argo-helm/releases/tag/argo-cd-10.8.4)
- [Ingress NGINX 退役公告](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)
