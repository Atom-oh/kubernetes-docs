# GitOps

> **最后更新**：2026年12月19日

## 目录
- [什么是 GitOps？](#what-is-gitops)
- [核心原则](#core-principles)
- [推送模式与拉取模式](#push-vs-pull-model)
- [GitOps 工具概览](#gitops-tools-overview)
- [工具选择指南](#tool-selection-guide)
- [Amazon EKS 上的 GitOps](#gitops-on-amazon-eks)
- [入门](#getting-started)

## 什么是 GitOps？

GitOps 是一种运维框架，将基础设施自动化的 DevOps 最佳实践（例如版本控制、协作、合规性和 CI/CD）应用于基础设施管理。Weaveworks 于 2017 年创造了这个术语，此后它逐渐成为 CNCF 认可的云原生应用部署方法。

GitOps 的核心是将 Git 仓库用作声明式基础设施和应用配置的唯一事实来源。通过 Git 提交来更改期望状态，并通过自动化流程确保系统的实际状态与声明的状态相符。

![架构图：开发者将更改推送到 Git，GitOps 代理监视并将更改协调到 Kubernetes 集群中，而集群则将状态报告回代理。](../.gitbook/assets/en-gitops-readme-10.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-readme-10.html)

### 历史与演变

| 里程碑 | 已核实的项目历史 |
|---|---|
| Flux | 2019 年 7 月进入 CNCF 沙箱；2021 年 3 月进入孵化阶段；2022 年 11 月 30 日毕业 |
| Argo 项目 | 2020 年 3 月进入 CNCF 孵化阶段；2022 年 12 月 6 日毕业 |
| OpenGitOps | 发布带版本号的原则；区分已发布文档与 main 工作分支 |

### CNCF OpenGitOps 定义

OpenGitOps 项目通过以下四项原则定义 GitOps：

1. **声明式**：由 GitOps 管理的系统必须以声明式方式表达其期望状态
2. **有版本且不可变**：期望状态以确保其不可变性和版本管理的方式存储，并保留完整的版本历史
3. **自动拉取**：软件代理会自动从源拉取期望状态声明
4. **持续协调**：软件代理持续观察系统的实际状态，并尝试应用期望状态

## 核心原则

Git 历史记录期望配置。Git revert 不会还原数据库迁移、已删除的数据或外部状态。Argo CD 的自动同步、prune 和 selfHeal 是相互独立的设置；GitOps 描述的是尝试进行协调的控制循环。

### 声明式配置

所有内容都以代码定义：基础设施、应用、策略和配置。这有助于实现：

- **可复现性**：有版本管理的配置，加上可用的制品、密钥和数据，能够支持重建
- **可审计性**：保留配置历史；仍需收集运行时/API 审计日志
- **一致性**：使用共享基础配置，并明确列出经过审查的环境差异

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

### 将 Git 作为唯一事实来源

Git 仓库存储整个系统的期望状态：

- **应用配置**
- **基础设施定义**
- **安全策略**
- **特定于环境的设置**

### 自动协调

GitOps 代理会持续执行以下操作：

1. 监视 Git 仓库中的更改
2. 比较期望状态与实际状态
3. 应用更改，使系统符合期望状态
4. 报告状态和偏移情况

### 自愈系统

协调尝试取决于同步/self-heal 策略、权限和运行状况。例如，Argo CD 自动同步和 selfHeal 需要进行配置；仅安装 Argo CD 并不会撤销每一项手动更改，也不会恢复丢失的数据。

## 推送模式与拉取模式

对比传统的推送式部署与基于拉取的 GitOps。仅使用 `kubectl apply` 的 CI 流水线本身并不符合 OpenGitOps 关于自动拉取和持续协调的原则：

![流程图对比传统的推送式 CI/CD（由流水线直接将更改应用到集群）与 GitOps 拉取模式（由代理监视 Git 并自行应用更改）。](../.gitbook/assets/en-gitops-readme-11.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-readme-11.html)

### 推送模式

在传统的推送模式中：
- CI/CD 流水线可以直接访问集群
- 凭证存储在 CI 系统中
- 从集群外部推送更改

**缺点：**
- 需要在 CI 系统中存储集群凭证
- 更难审计由谁进行了更改
- 无法自动检测偏移

### 拉取模式（推荐）

在 GitOps 拉取模式中：
- 代理在目标集群或独立的管理集群中运行
- 代理从 Git 拉取更改
- 管理集群中的代理仍需要经过授权的网络/API 访问权限，才能访问远程目标

**优点：**
- 可减少 CI 中存储的目标集群凭证；代理仍持有源/API 访问权限
- Git 中保留完整的审计记录
- 自动检测并纠正偏移
- 可在防火墙后运行

## GitOps 工具概览

### ArgoCD

[ArgoCD](argocd/README.md) 是一款面向 Kubernetes 的声明式 GitOps 持续交付工具。

**主要功能：**
- 用于可视化的 Web UI
- 多集群支持
- SSO 集成
- 回滚功能
- 运行状况监控
- 用于集群群组管理的 ApplicationSet

**最适合：** 希望使用可视化管理、多集群部署和企业级功能的团队

### FluxCD

FluxCD 是一套开放且可扩展的 Kubernetes 持续交付解决方案。

**主要功能：**
- 轻量且模块化
- 原生支持 Helm 和 Kustomize
- 镜像自动化
- 多租户
- 通知控制器

**最适合：** 倾向于优先使用 CLI、轻量级解决方案和镜像自动化工作流的团队

### Jenkins X / JayeX

Jenkins X / JayeX 为 Kubernetes 上的云原生应用提供 CI/CD。

**主要功能：**
- 自动化 CI/CD 流水线
- 预览环境
- GitOps 晋级
- 基于 Tekton 的流水线

**评估用途：** 集成式 CI/CD 和预览环境工作流；Jenkins X / JayeX 并非仅仅是启用了 GitOps 的 Jenkins

### 对比矩阵

| 需求 | Argo CD | Flux |
|---|---|---|
| 默认 UI | 内置 Web UI 和 CLI | 核心控制器/CLI；可选的生态系统 UI |
| Helm 行为 | 使用 helm template；Argo CD 管理资源生命周期 | Helm Controller 管理 Helm 发布生命周期 |
| 镜像更新 | 独立的 Argo CD Image Updater | 可选的 Image Reflector/Automation 控制器 |
| 多租户 | AppProjects、RBAC、目标/源限制 | Kubernetes RBAC、ServiceAccount impersonation、跨命名空间限制 |
| OCI 源 | 通用 OCI/Helm 源；需验证层和媒体类型 | OCIRepository/Helm 源；需验证校验设置/层设置 |
| 容量 | 衡量应用/集群数量和协调负载 | 衡量已安装的控制器、源和协调负载 |

## 工具选择指南

### 选择 ArgoCD 的情况：

- 需要用于运维的可视化仪表板
- 需要多集群管理
- 企业 SSO/RBAC 很重要
- 团队更偏好基于 UI 的工作流
- 需要使用 ApplicationSet 管理集群群组

### 选择 FluxCD 的情况：

- 更偏好轻量、模块化的架构
- 镜像自动化是首要需求
- 更偏好以 CLI 为先的工作流
- 需要考虑资源限制
- 需要与 Helm Controller 紧密集成

### 决策框架

图表展示的是选择问题，而非工具能力的排他性划分。请结合表格和具有代表性的试用，比较当前功能、授权边界和运维成本。

![决策树根据 Web UI 需求、多集群范围、RBAC 要求、镜像自动化优先级和轻量级占用优先级，引导用户选择 ArgoCD、FluxCD 或两者皆可。](../.gitbook/assets/en-gitops-readme-12.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-readme-12.html)

## Amazon EKS 上的 GitOps

### EKS 特定注意事项

在 Amazon EKS 上实施 GitOps 时：

#### IAM 集成

仅添加 ServiceAccount 注释并不能建立 IAM 访问权限。请配置 IRSA OIDC 提供方/信任策略/SDK 支持，或配置 EKS Pod Identity 关联。AWS API 权限与目标 Kubernetes API 身份验证/RBAC 是相互独立的。

使用适用于 ServiceAccount 的 IAM 角色（IRSA）安全地访问 AWS API：

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: gitops-controller
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/GitOpsRole
```

#### 多账户架构

![架构图显示 ArgoCD 在管理账户中从 Git 读取内容，并通过跨账户连接协调分别位于开发、暂存和生产账户中的 EKS 集群。](../.gitbook/assets/en-gitops-readme-13.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-readme-13.html)

#### AWS 服务集成

GitOps 可以通过以下方式管理 AWS 资源：

- **Kubernetes 的 AWS Controllers（ACK）**：用于 AWS 服务的原生 K8s CRD
- **Crossplane**：多云资源配置
- **Terraform Controller**：通过 GitOps 管理 Terraform 状态

### 推荐架构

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

## 入门

### ArgoCD 快速入门

请使用兼容的 Kubernetes 版本、空的专用命名空间，以及用于 CRD/RBAC 的集群权限。以下是一个非 HA 安装示例，固定使用 Argo CD 3.5.13；在生产环境使用前，请先查看完整的[安装指南](argocd/01-installation.md)。必须更改初始管理员凭证，并在使用后删除引导 Secret。

1. **安装 ArgoCD：**
   ```bash
   kubectl create namespace argocd
   kubectl apply --server-side -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.13/manifests/install.yaml
   ```

2. **访问 UI：**
   ```bash
   kubectl port-forward svc/argocd-server -n argocd 8080:443
   ```

3. **获取初始密码：**
   ```bash
   kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d
   ```

有关 ArgoCD 设置的详细信息，请参阅 [ArgoCD 文档](argocd/README.md)。

### FluxCD 快速入门

请准备好 `GITHUB_ORG`/`GITOPS_REPOSITORY`、文档说明的 GitHub 身份验证方式，以及 Kubernetes 权限。引导操作会写入 Git 并安装集群控制器。只有在个人账户作为所有者时才添加 `--personal`；如有需要，请明确选择可选的镜像自动化控制器。

1. **安装 Flux CLI：**
   ```bash
   curl --fail --location https://fluxcd.io/install.sh -o install-flux.sh
   # Review the script and select a supported version before running it.
   sudo bash install-flux.sh
   ```

2. **引导 Flux：**
   ```bash
   flux bootstrap github \
     --owner="$GITHUB_ORG" \
     --repository="$GITOPS_REPOSITORY" \
     --path=clusters/my-cluster
   ```

有关 FluxCD 设置的详细信息，请参阅 FluxCD 文档。

## 章节导航

| 主题 | 描述 |
|-------|-------------|
| [ArgoCD](argocd/README.md) | 完整的 ArgoCD 指南，涵盖安装、应用、同步策略等内容 |
| [FluxCD](02-fluxcd.md) | FluxCD 设置、源控制器和镜像自动化 |

## 延伸阅读

- [CNCF GitOps 工作组](https://github.com/cncf/tag-app-delivery/tree/main/gitops-wg)
- [OpenGitOps 项目](https://opengitops.dev/)
- [GitOps 原则](https://www.gitops.tech/)

## 测验

通过以下测验检验所学内容：
- [ArgoCD 测验](../quizzes/gitops/01-argocd-quiz.md)
- [FluxCD 测验](../quizzes/gitops/02-fluxcd-quiz.md)
- [GitOps 对比测验](../quizzes/gitops/03-gitops-comparison-quiz.md)

### 参考来源

- [OpenGitOps 原则](https://github.com/open-gitops/documents/blob/v1.0.0/PRINCIPLES.md)
- [Argo 项目成熟度](https://www.cncf.io/projects/argo/)
- [Flux 项目成熟度](https://www.cncf.io/projects/flux/)
- [Argo CD OCI 源](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/)
- [Argo CD 自动同步](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)
- [Flux 多租户](https://fluxcd.io/flux/installation/configuration/multitenancy/)
- [Flux 生态系统](https://fluxcd.io/ecosystem/)
- [JayeX 项目](https://jayex.io/v3/about/)
