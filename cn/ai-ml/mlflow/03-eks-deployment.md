# 第 3 部分：在 EKS 上部署 MLflow

> **审查基线**：MLflow 3.16.0 · 社区 Helm Chart 1.11.7；已检查最新版本 3.18.2 · 2026 年 12 月 19 日

## 实验环境设置

准备受支持的 EKS Kubernetes 版本、兼容的 kubectl、Helm 3、元数据数据库和制品存储。`kubectl >=1.34` 这样的最低版本要求，并不能证明它与每个 API Server 都兼容。请根据实际集群检查客户端与服务器的版本偏差策略。

本章基于下载的 Helm Chart、原生 Helm 渲染结果和 MLflow 3.16.0 服务器源代码。**本章并未证明 AWS 资源能够成功预置、RDS 能够连接、文件能够上传到 S3，或 EKS 部署能够成功**。本地 SQLite/API 检查请参阅[第 1 部分](01-tracking.md)，Registry 检查请参阅[第 2 部分](02-model-registry.md)。

## 为什么要在 EKS 上运行 MLflow Tracking Server

你可以复用 Kubernetes 部署、可观测性和 IAM 模式，但需要自行负责服务器、数据库、制品、访问控制、备份和升级。SageMaker MLflow Apps 及其他托管注册表也是可选方案；它们支持的版本、身份验证方式、功能和成本不一定相同。

与团队共享并不意味着一定要新建独立的 RDS 和 S3 资源。小规模 SQLite/PVC 实验是可行的；生产架构应根据并发、持久性和恢复要求来选择。

## 架构

| 层 | 职责和需要检查的状态 |
|---|---|
| HTTP 服务器 | SDK API、UI、制品代理；身份验证、授权、主机/CORS 策略、工作进程 |
| 元数据数据库 | 实验/run/指标/模型/注册表元数据；连接池、迁移、备份 |
| 制品存储 | 模型/数据/绘图文件；存储桶/前缀、IAM、加密、保留策略 |
| 身份验证存储 | 用户/权限数据库、会话/签名密钥，以及所选身份验证机制的缓存 |
| 可选功能状态 | 启用作业、追踪/评估或网关功能所使用的队列、缓存和临时文件 |

使用 PostgreSQL 加 S3 并不会让所有功能都变成无状态。例如，Pod 本地的基本身份验证 SQLite 数据库可能导致各个副本中的用户或权限不一致。请单独检查 OIDC 插件缓存和作业存储。

SQLite 是关系数据库，支持多个进程，并通过串行化写入来处理并发。第二个用户连接时，它不会立即失败。不过，Pod 本地的独立 SQLite 文件并不是共享数据库；即使共享文件，也会受到写入、文件系统锁定和恢复方面的限制。应根据这些要求来决定生产环境是否使用 PostgreSQL。

![受保护的访问入口连接到使用元数据/身份验证数据库和 S3 制品存储的 MLflow 服务器。S3 IAM 权限与 PostgreSQL 登录权限彼此独立；扩展副本之前，应先将共享状态外置。](../../.gitbook/assets/en-ai-ml-mlflow-03-eks-deployment-0.png)

[交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-mlflow-03-eks-deployment-0.html)

## 安装方式与版本固定

| 方式 | 已验证内容 |
|---|---|
| 社区 Helm Chart | 已下载并渲染 `community-charts/mlflow` 1.11.7；appVersion 为 3.16.0，默认镜像为 `burakince/mlflow` |
| MLflow 仓库中的 Helm Chart | `v3.16.0/charts` 中包含 chart 0.1.1，appVersion 为 3.15.2；源代码标签、chart 版本和镜像版本并不相同 |
| 直接使用清单 | 当需要直接控制基于文件的凭据交付、网络、身份验证或迁移策略时，可选用此方式 |

上游仓库中的源代码并不能证明存在版本号相同的 OCI 包。审查期间，拉取官方 OCI chart 0.1.1 返回了 `not found`，因此本文不会将其作为已验证的安装命令提供。

这些命令通过发现、下载和渲染来检查 chart 默认值。请根据下文的检查项单独准备生产环境 values。

```bash
helm repo add community-charts https://community-charts.github.io/helm-charts
helm repo update community-charts
helm show chart community-charts/mlflow --version 1.11.7
helm pull community-charts/mlflow --version 1.11.7 --untar --untardir ./vendor
helm show values community-charts/mlflow --version 1.11.7 > values.reference.yaml
helm template mlflow ./vendor/mlflow --namespace mlflow -f values.reference.yaml > rendered.yaml
```

应用前请检查渲染后的镜像/摘要、ServiceAccount、凭据交付方式、CLI 参数、探针、Service 和 Ingress。此 chart 默认使用社区镜像，而不是上游 MLflow 镜像；还应验证其中的数据库驱动程序、AWS SDK 和身份验证插件。

### Chart 1.11.7 的重要默认值

- 默认值包括 `replicaCount: 1`、`auth.enabled: false` 和 `ingress.enabled: false`。
- `backendStore.defaultSqlitePath: ":memory:"` 会将元数据配置为存储在内存中。**这与上游 CLI 新的 SQLite 文件默认值不同**。默认安装的 chart 并不是持久化的生产服务。
- 外部 PostgreSQL 使用 `backendStore.postgres.*`；凭据引用使用 `backendStore.existingDatabaseSecret.*`。
- 请同时检查 `artifactRoot.s3.*` 和 `artifactRoot.proxiedArtifactStorage: true`。原生渲染生成了 `--artifacts-destination=s3://...` 和 `--serve-artifacts`。
- 基本身份验证数据库设置单独放在 `auth.postgres.*` 下。更改 Tracking 数据库并不会自动共享身份验证状态。
- `backendStore.databaseMigration: true` 会添加一个 Pod init-container 路径。允许多个副本并发迁移之前，应先规划备份、一次协调一致的迁移阶段和兼容性检查。

仅填写名称，而不提供实际值和 Secrets，并不能完成生产环境配置。此 chart 中的一些数据库/身份验证引用通过**容器环境变量**传递。SecretKeyRef 可以避免在 Git 中明文保存值，但不能消除进程环境中的暴露风险。如果策略禁止在环境变量中存放密钥值，请准备由 Secrets Manager/SSM 或同等存储提供的凭据文件，并部署能够使用这些文件的配置。不要将静态 AWS 密钥放入 Helm values 或镜像中。

## IAM 与数据库身份验证

将 S3 权限限制在预期的存储桶/前缀范围内。根据实际操作检查 `GetObject`、`PutObject`、列举对象、分段上传和 KMS 权限。代理模式使用服务器的 AWS 权限；直接制品模式使用客户端权限。仅仅更改服务器标志，不会重写已有的实验 URI。

EKS Pod Identity 需要 Agent、关联配置和受支持的 SDK，并且适用于 Linux EC2 工作节点。它并非对 Fargate 或 Windows Pod 普遍可用。在受支持的配置中，IRSA 仍是另一种选择。指定 ServiceAccount 名称或添加一个注解，并不能完成 IAM 信任、关联配置和 SDK 设置。

用于 S3 的 IAM 角色不会自动授予 PostgreSQL 登录权限。请验证数据库网络访问、TLS 验证、用户/凭据，或单独配置的 IAM 数据库身份验证。检查 IMDS 和 SDK 配置，以防意外回退使用节点角色凭据。

## 服务器访问与运行状况检查

ClusterIP、私有 ALB 和 TLS 提供网络或传输层控制，但不能取代逐用户的 MLflow 权限。请使用组织的受保护 Ingress 架构，而不要想当然地直接公开公共 ALB。

请为实际调用方配置 MLflow 3.16.0 的 `allowed_hosts` 和 CORS 源。在此社区 Helm Chart 中，通过 `extraArgs.allowedHosts` 和 `extraArgs.corsAllowedOrigins` 设置相应的 CLI 参数。主机/CORS 限制不能取代登录或授权。

在 3.16.0 中，基本身份验证默认改为采用失败时关闭授权的模式。3.16.1 移除了随附的默认管理员密码，因此不要依赖默认凭据。启动前请明确配置经批准的管理员密码和身份验证设置。本章中的 chart 与 MLflow 3.16.0 组合未在 3.16.1 或 3.17.x 上重新验证；升级到 3.17.0 或更高版本需要升级 SQL 后端 Schema。

已验证的健康检查端点为 **`/health`**，其实现会返回 `"OK", 200`。它检查的是 HTTP 进程是否有响应，而不是持续检查 RDS/S3 连接或用户授权。此版本将健康检查端点排除在主机验证之外。使用 `static-prefix`、Ingress 重写或插件时，请检查实际服务路径。

## 运维说明

扩展副本之前，应共享或外置元数据/身份验证数据库、会话密钥以及启用的队列/缓存，并测试故障转移。然后再配置拓扑分布约束、PDB、就绪状态和资源限制。仅有两个 Pod 并不能保证高可用性。

一次 API 调用并不总是对应一次 SQL 写入。请综合测量批量日志记录、事务、追踪有效载荷、指标历史记录和每个工作进程的连接池。各个副本/工作进程的连接池需求会累加；单个连接池的配置无法反映数据库总连接需求。

Aurora Serverless v2 在配置的容量范围内运行，并受到连接、I/O 和事务限制。它无法吸收无限突发负载，也不保证成本更低。请根据实测负载和恢复要求，将其与预置容量的 RDS/Aurora 进行比较。

应同时备份元数据/身份验证数据库和制品，并测试恢复。请根据保留策略评估 `mlflow gc` 等永久删除工具，而不要将其作为常规清理步骤。模型别名变更和服务重新部署也是彼此独立的操作。

## 主要来源

- [MLflow 3.16.1 补丁版本发布说明](https://github.com/mlflow/mlflow/releases/tag/v3.16.1)
- [MLflow 3.16.0 审查基线](https://github.com/mlflow/mlflow/releases/tag/v3.16.0)
- [Tracking Server 架构](https://mlflow.org/docs/3.16.0/self-hosting/architecture/tracking-server/)
- [社区 Helm Chart](https://github.com/community-charts/helm-charts/tree/main/charts/mlflow)
- [MLflow 仓库中的 Helm Chart](https://github.com/mlflow/mlflow/tree/v3.16.0/charts)
- [服务器健康检查实现](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/server/__init__.py)
- [EKS Pod Identity 限制](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- [SQLite 使用场景与并发](https://www.sqlite.org/whentouse.html)
- [Aurora Serverless v2 容量配置](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2.setting-capacity.html)

[主页](README.md) · [测验](../../quizzes/ai-ml/mlflow/03-eks-deployment-quiz.md)
