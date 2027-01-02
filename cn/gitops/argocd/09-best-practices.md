# ArgoCD 最佳实践

> **审查基线**：Argo CD 3.5.2 / Helm Chart 10.8.4 / Kustomize 5.8.1；清单示例已更新至补丁版本 3.5.13（3.5.13 捆绑了 Kustomize 5.8.3；示例未重新运行）
> **最后更新**：2026 年 12 月 19 日

## 目录

- [仓库结构](#repository-structure)
- [环境晋级](#environment-promotion)
- [资源管理](#resource-management)
- [性能调优](#performance-tuning)
- [灾难恢复](#disaster-recovery)
- [升级策略](#upgrade-strategies)
- [故障排查](#troubleshooting)
- [EKS 最佳实践](#eks-best-practices)
- [生产环境检查清单](#production-checklist)

## 仓库结构

### Monorepo 模式

所有应用和环境都放在单个仓库中：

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

**优点：**
- 单一事实来源
- 便于跨应用变更
- 简化 CI/CD
- 一次原子 Git 提交可以描述多个应用；但它们在集群中的部署并非一个原子事务

**缺点：**
- 仓库可能变得很大
- 访问控制复杂
- 存在单点故障

![对比 Monorepo 和 Polyrepo 的示意图：Monorepo 中，一个 Git 仓库包含 app-a、app-b 和 infra 目录；Polyrepo 中，相同组件被拆分到三个独立的 Git 仓库：app-a-repo、app-b-repo 和 infra-repo。](../../.gitbook/assets/en-gitops-argocd-09-best-practices-0.png)

[🔍 查看交互式示意图](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-09-best-practices-0.html)

### Polyrepo 模式

每个应用或团队使用独立的仓库：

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

**优点：**
- 所有权清晰
- 可独立部署
- 精细的访问控制
- 仓库体积更小

**缺点：**
- 协调变更更困难
- 需要管理更多仓库
- 可能出现配置漂移

### App of Apps 仓库结构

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

### 建议的命名约定

| 类型 | 模式 | 示例 |
|------|---------|---------|
| Application | `{app}-{env}` | `frontend-production` |
| Project | `{team}` 或 `{env}` | `platform`、`production` |
| Namespace | `{app}` 或 `{app}-{env}` | `frontend`、`frontend-prod` |
| Repository | `gitops-{scope}` | `gitops-platform` |

## 环境晋级

### Git 分支策略

长期存在的环境分支是一种选择；在共享的 main 分支上使用基于目录的 overlays，通常可以减少分支分歧。App of Apps 是一种管理能力：应限制对根仓库的访问以及创建子 Application 的权限。手动同步生产环境是独立于经审查的 Git 变更的另一道关卡。

### 基于目录的晋级

在不同环境中晋级同一个经过测试的制品，不要为每个环境重新构建。以下示例假设已有基础配置，并且容器镜像仓库强制执行不可变标签；如果无法保证标签不可变，请优先使用摘要。修改可变标签的内容本身不会更新 Git 或 Deployment Pod 模板。基础镜像名称为 `my-app`；在 overlay 中同时应用名称和标签转换。若 overlay 匹配的是旧名称，就无法更新已被基础配置重命名的镜像。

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

### 自动化晋级流水线

此工作流会为**已测试的摘要**创建 PR。请根据实际情况调整示例中的容器镜像仓库和 overlay 路径。使用具有目标仓库内容和拉取请求写入权限的 GitHub App 令牌或受限令牌设置 `GITOPS_PR_TOKEN`。使用默认 GITHUB_TOKEN 进行的变更会受到后续工作流触发限制；请验证所需检查能否运行。通过仓库 rulesets/分支保护规则执行审查、测试和制品策略。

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

## 资源管理

### 组件资源

这些 Chart 10.8.4 配置值是**测量起点**，并非保证适用的资源规格表。请将它们合并到现有 values 中，并保留唯一的 Deployment 所有者。Chart 会提供正确的容器名称和工作负载类型；避免使用不完整的 Deployment 补丁，以免意外添加容器。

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

| 测量项 | 调优方向 |
|---|---|
| 清单生成时间、并发请求数、仓库大小 | repo-server 的 CPU/内存、并行度、磁盘 |
| 每个集群的资源数量和 watch/cache 内存 | Controller 内存和集群分布 |
| 协调/同步队列延迟和 API 限流 | 处理器并发度，并结合目标 API 容量 |
| CPU 限流、OOM 和重启 | requests/limits，并结合并发执行情况 |

仅凭 Application 数量无法确定 100/500 个应用的分片阈值。Redis 是可重建的缓存，但缓存丢失可能导致重新计算负载和延迟。请应用[高可用安装部分](01-installation.md#high-availability-setup)中的节点/反亲和性/PDB 前置要求。不要盲目复制每个组件。

### 可选的 repo-server HPA

此配置需要 Metrics Server 和 CPU requests。启用 HPA 后，副本数由 HPA 管理。CPU 扩缩容无法解释所有清单生成瓶颈；仅根据持续占用的缓存内存进行扩缩容，可能导致不必要的副本持续运行。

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

## 性能调优

### 配置位置和含义

将这些配置合并到同一份 Helm values 中。`configs.params` 会生成 `argocd-cmd-params-cm`；`configs.cm` 会生成 `argocd-cm`。通过命令行/环境设置读取的值，需要重启受影响的 controller/repo-server/server；请检查渲染后的 Pod 和启动日志。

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

- 状态/操作处理器控制并发度，而不是轮询频率；20/10 是默认并发值。
- 180 秒的 repo-server RPC 超时、两分钟的工具执行超时和三十秒的 Git 请求超时是不同的限制。提高这些值之前，请先确定耗时阶段和取消行为。
- `reposerver.parallelism.limit` 限制的是并发清单生成数量，而不是缓存 TTL。请根据内存/进程限制进行负载测试。
- 默认定期协调间隔为 120 秒，另加最多 60 秒的抖动。示例使用 300 + 60 秒（五到六分钟）；Webhook 和其他刷新触发因素则另行处理。
- `application.resourceTrackingMethod` 设置资源跟踪方式，而不是刷新频率。更改现有跟踪方式前，请审查迁移影响。

### 对多个目标集群进行分片

默认分片单位是目标**集群**。增加副本数并不会将所有指向同一集群的 Application 均匀分配开。Chart 会协调 StatefulSet 副本数与 `ARGOCD_CONTROLLER_REPLICAS`。此版本中的轮询/一致性哈希和动态集群分布功能仍属实验性质；不要将它们视为适用于所有生产环境的默认设置。

```yaml
controller:
  replicas: 3
configs:
  params:
    controller.sharding.algorithm: legacy
```

### Application 边界和 HPA

请根据所有权和生命周期边界拆分大型 Application。随意按资源类型拆分，会使 Secret/Service/Deployment 依赖关系和删除顺序变得复杂。App of Apps 中的子 Application 并非单一原子部署。

此示例假设已存在 `workloads` project、目标 namespace，以及控制 Deployment `my-app` 的 HPA。建议从 Git 中省略 replicas；如确有必要，请将 diff/apply 排除规则限定到该资源。`ignoreDifferences.name` 应与应用任何 Kustomize 前缀/后缀后的最终名称一致。`ApplyOutOfSyncOnly` 会优化 apply 目标；它不会改变同步频率。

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

## 灾难恢复

### 备份范围

`argocd admin export` 会导出 Applications/AppProjects/ApplicationSets、四个核心 ConfigMap，以及选定的 Argo CD Secret。它**不是完整的 namespace 备份**。不要假设它会包含 cmd-params、Notifications/CMP 配置，以及单独管理的 TLS/通知 Secret。还要检查已配置的额外 Application/ApplicationSet namespace。

使用匹配的 CLI 版本、经过验证的 kubecontext、`age` 工具和获批的公开接收方。将私钥身份文件单独保存，并测试解密/恢复。补充快照会加密 namespace 中的所有 ConfigMap/Secret，其中可能包括 Helm release Secret。恢复时应选择所需对象；不要盲目应用整个补充快照。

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

还应保留固定版本的安装清单/Helm values、CRD 和扩展控制器，以及外部 Secret/KMS、SSO、DNS 和证书的恢复流程。应用数据库/PV 需要单独备份。请根据 RPO/RTO 和访问策略确定备份频率与保留期限。

### Velero 配置备份替代方案

此 Schedule 假设已安装 Velero，且有可用的 `aws-s3` BackupStorageLocation。请验证计划任务的时区、加密和访问控制。part-of 标签选择器可能会遗漏用户创建的 Application，因此此示例不使用此类过滤器。CRD/安装/PV 恢复仍是灾难恢复的独立部分。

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

### 分阶段恢复

首先使用原版本和安装方式准备一个**隔离的恢复安装**。确保只有一个活动管理器，避免主实例和恢复实例同时修改相同工作负载。对于默认的 StatefulSet 布局，在检查导入变更时停止 Application 和 ApplicationSet controller。对于动态分布，请相应调整工作负载类型。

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

在同一个 Shell 中检查受保护的恢复文件：目标集群/namespace、仓库/集群凭据、删除 finalizer、自动同步策略，以及存储的 `operation` 字段。若要暂停自动同步，请同时更新 Applications 和 ApplicationSet 模板，并从恢复副本中移除待处理的操作。重启 controller 前，请检查 Git/Helm 源是否会恢复这些暂停设置。

```bash
argocd admin import -n argocd "$ARGO_RESTORE_DIR/data.yaml"
```

恢复所需的补充 ConfigMap/Secret 和外部依赖，然后根据经审查的安装配置恢复 controller 副本数。逐个恢复部署之前，请检查有代表性的 Application diff/健康状态。同步所有应用、使用 `--prune` 导入或删除 namespace 都不是默认的恢复步骤。

## 升级策略

### 版本和安装方式的所有权

此示例针对经过审查的 3.5.x 补丁版本升级至 3.5.13，并不适用于从 2.x 或更早的次版本无条件跳升。请先在非生产环境中审查所有中间次版本/主版本的迁移说明、经过测试的 Kubernetes 版本组合，以及 CRD/RBAC/SSO/CMP 变更。保留现有的 manifest/Helm/GitOps 所有者。不要将此自管理流程用于 EKS 托管的 Argo CD 功能。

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

HA manifest 安装应使用 `manifests/ha/install.yaml`；对于自定义 overlay，请更新并渲染固定版本的基础配置。Server-side apply 可处理大型 CRD。请先检查字段所有权冲突；只有在确实要转移所有权时，才使用官方指南中的 `--force-conflicts`。Pod 成功滚动更新并不意味着迁移、SSO、diff 和同步验证都已完成。

### Helm 管理安装的替代方案

经审查的 Chart 10.8.4 部署的是 Argo CD v3.5.2，因此此 Helm 流程无法达到上述使用的 3.5.13 补丁版本。没有 argo-cd Chart 随附 3.5.13：最后一个 3.5.x Chart 是 10.11.7（v3.5.7），而 10.12+ 部署的是 Argo CD 3.6，因此 Helm 流程若不进行经过审查的次版本升级，就无法达到此补丁版本。

```bash
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update argo
helm upgrade argocd argo/argo-cd --version 10.8.4 \
  --namespace argocd -f reviewed-values.yaml --dry-run=server --hide-secret
# After reviewing the dry run and the version-specific migration notes:
helm upgrade argocd argo/argo-cd --version 10.8.4 \
  --namespace argocd -f reviewed-values.yaml --wait --timeout 10m
```

`--hide-secret` 会在 dry-run 输出中隐藏 Secret 清单；还要检查其他位置是否嵌入了敏感值。镜像回滚可能无法撤销 CRD、持久化数据和集成方面的变更，因此请保留经过测试的备份/恢复计划。

### 并行验证的局限

同一集群中的两个 namespace 仍会共享 CRD 和其他集群范围的资源。仅更改安装 namespace 并不会重写 ClusterRoleBinding 的 subject。Kubernetes 没有 `kubectl rename namespace` 命令。建议在独立集群中进行验证，并明确规划凭据、跟踪/实例 ID、活动 controller 和流量切换。删除旧 namespace 可能会通过 Application finalizer 级联影响托管工作负载。

## 故障排查

### 检查同步和差异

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

`--force` 不是通用故障排查选项，而且可能重新创建资源。Hard refresh 不会应用或回滚工作负载，但会重新生成清单；请避免对所有应用反复执行此操作。

### 仓库和 Webhook

```bash
argocd repo list
argocd repo get https://github.com/myorg/myrepo.git
kubectl logs -n argocd deployment/argocd-repo-server --tail=100
kubectl get secrets -n argocd -l argocd.argoproj.io/secret-type=repository
kubectl logs -n argocd deployment/argocd-server --tail=100 | grep -i webhook
```

请检查 TLS/SSH 信任、凭据范围、DNS/出站连接，以及提供商的 Webhook 签名、URL 和投递日志。列出 Secret 名称不需要打印凭据值。`argocd repo update --repo-cache-expiration` 不是有效的缓存配置命令。

### OOM 和处理缓慢

```bash
kubectl top pods -n argocd
kubectl get pods -n argocd
kubectl describe pods -n argocd -l app.kubernetes.io/name=argocd-repo-server
argocd app get my-app -o json |
  jq '.status.operationState | {phase, startedAt, finishedAt}'
```

应区分 OOMKilled、CPU 限流、克隆磁盘压力、大型清单、Git 超时和 API 限流。通过 Helm/Git 所有者调整资源/并发度。删除所有 repo-server Pod 并不能清除 Redis 清单缓存，还会增加中断和克隆负载。

### 其他检查

```bash
argocd app manifests my-app
argocd app list -o wide
argocd cluster list
argocd cluster get https://my-target-cluster.example.com
kubectl logs -n argocd statefulset/argocd-application-controller --tail=100
kubectl logs -n argocd deployment/argocd-server --tail=100
kubectl logs -n argocd deployment/argocd-repo-server --tail=100
```

渲染后的清单可能包含生成的 Secret；请勿将其放入共享日志。默认 controller 是 StatefulSet；如果启用了动态分布，请检查实际的 Deployment。将临时调试日志限定到受影响的组件，并管理好其滚动更新和移除。

## EKS 最佳实践

### AWS 凭据

仅有 ServiceAccount 的角色 ARN，并不足以完成对目标 EKS 的访问配置。请配置 controller/server 的 EKS 身份验证、assume-role 权限、目标 EKS access entry 或旧版身份验证映射，以及 Kubernetes RBAC。仅当 S3/OCI/CMP 访问需要时，才为 repo-server 配置单独的最小权限角色。还需要 IRSA OIDC 信任或 Pod Identity 关联；这与镜像拉取授权并不相同。请参阅 [EKS 安装部分](01-installation.md#argocd-on-amazon-eks)，了解实际目标和 ServiceAccount。

### 使用 HTTPS 的内部 ALB

此方案需要 AWS Load Balancer Controller、管理员到 VPC 的连通性、匹配的 DNS/ACM 证书、受限的安全组，以及 SSO。请替换证书 ARN 和主机名。后端仍使用 HTTPS，并设置 `server.insecure=false`；通过此单一 HTTP 目标组访问的 CLI 需要使用 `--grpc-web`。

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

通过单独的注解，在同一区域关联经过审查的区域性 WAF Web ACL。请验证 ALB 访问日志存储桶策略和区域。不要默认启用 Shield Advanced 等需要订阅/产生费用的选项。

### EKS 版本升级

请检查经过测试的当前/目标 EKS 和 Argo CD 版本组合、附加组件/CRD/节点/kubelet 兼容性，以及已移除的 API。EKS 控制平面每次升级一个次版本；节点/附加组件更新则单独进行。原地版本更新不需要更改现有 API 终结点。替换集群则需要更新终结点/CA/访问配置。

如果要暂停自动同步，请记录原始设置，并通过其 Git/ApplicationSet 所有者进行更改。仅通过 CLI 更改子 Application，可能会被其父级还原。验证连通性、diff 和示例同步后，应恢复**原有** prune/selfHeal/自动化策略，而不是无条件启用自动化。

## 生产环境检查清单

- [ ] 禁用默认 admin 前，验证 SSO/RBAC/TLS 和恢复访问
- [ ] 加密/外部化 Secret，并限定仓库/集群凭据的权限范围
- [ ] 测量资源和并发情况，并判断是否需要集群分片
- [ ] 验证 HA 节点/反亲和性/PDB，以及特定组件的副本数/主节点选举
- [ ] 验证指标/ServiceMonitor 选择和告警投递；收集 JSON 日志及 Kubernetes 审计/事件
- [ ] 执行 AppProject 源/目标限制、同步窗口和经审查的晋级 PR
- [ ] 测试加密备份解密、补充配置恢复，以及单管理器灾难恢复
- [ ] 维护特定版本的升级、故障排查和配置恢复操作手册

## 参考资料

- [最佳实践](https://argo-cd.readthedocs.io/en/release-3.5/user-guide/best_practices/)
- [高可用与扩缩容](https://argo-cd.readthedocs.io/en/release-3.5/operator-manual/high_availability/)
- [备份实现与范围](https://github.com/argoproj/argo-cd/blob/v3.5.13/cmd/argocd/commands/admin/backup.go)
- [升级指南](https://argo-cd.readthedocs.io/en/release-3.5/operator-manual/upgrading/overview/)
- [Chart 10.8.4 values](https://github.com/argoproj/argo-helm/blob/argo-cd-10.8.4/charts/argo-cd/values.yaml)
- [Kustomize 捆绑版本](https://github.com/argoproj/argo-cd/blob/v3.5.13/hack/tool-versions.sh)
- [Velero 计划任务](https://velero.io/docs/main/backup-reference/#schedule-a-backup)

## 测验

试试[最佳实践测验](../../quizzes/gitops/argocd/09-best-practices-quiz.md)。
