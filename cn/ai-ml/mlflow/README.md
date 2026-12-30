# EKS 上的 MLflow 深入解析

> **审查基线版本**：MLflow 3.16.0
> **已检查的最新版本**：MLflow 3.18.2（2026 年 12 月 17 日）；3.16 的最新补丁版为 3.16.1（2026 年 9 月 17 日）
> **文档审查日期**：2026 年 12 月 19 日

## 概述

MLflow 提供实验跟踪、模型记录与注册、版本管理、GenAI 评估和追踪功能。追踪功能于 2.14.0 引入；3.x 扩展了 LoggedModel、评估和 UI 集成。3.16.0 版于 2026 年 9 月 4 日发布。

补丁版 3.16.1 随后于 2026 年 9 月 17 日发布，并移除了随软件提供的默认基本身份验证管理员密码。以下示例已使用 3.16.0 检查，未在 3.16.1 上重新运行。MLflow 3.17.0（2026 年 10 月 7 日）是后续的小版本更新，SQL 后端服务器需要协调进行 SQL Schema 升级；3.17.1（2026 年 10 月 13 日）是其补丁版。本系列不涵盖 3.17.x。

你可以在本地搭配 SDK 和 SQLite 使用它，也可以运行一个 HTTP 跟踪服务，并分别使用 SQL 元数据存储和制品存储。一个逻辑服务不一定只对应一个 Pod 或一个存储系统。本系列涵盖 Tracking、Registry 和 EKS 部署；不会验证 MLflow 的所有功能，也不会验证 GPU 训练是否成功。

## 组件一览

| 概念 | 解决的问题 | 深入解析 |
|---------|--------------------|-----------|
| **Tracking** | 记录并查询实验参数、指标、制品、模型和 GenAI 追踪数据 | [第 1 部分](01-tracking.md) |
| **Model Registry** | 为模型提供稳定且有版本管理的身份标识，使其独立于任何一次训练运行 | [第 2 部分](02-model-registry.md) |
| **EKS 部署** | 在 EKS 上运行跟踪服务器、后端存储和制品存储 | [第 3 部分](03-eks-deployment.md) |

![一个分为三个阶段的流水线示意图：MLflow Tracking（实验、运行、追踪数据）流向 Model Registry（已注册模型、别名），随后由 Serving 阶段解析；本系列文档不涵盖 Serving 阶段。](../../.gitbook/assets/en-ai-ml-mlflow-readme-0.png)

[🔍 查看交互式示意图](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-mlflow-readme-0.html)

## 为什么在 EKS 上运行

权衡与本文档站点数据/ML 部分其他内容中所述的相同：已经运行 EKS 的团队可以让 MLflow 跟踪服务器复用集群中其他服务使用的部署、IAM（IRSA/Pod Identity）和可观测性模式，但需要自行运行跟踪服务器、后端数据库和制品存储，而不是使用托管替代方案。

[SageMaker AI 指南](../sagemaker-ai/README.md)介绍了一种 Qwen 对比设计。该示例使用了单独的历史版本固定配置；由于其 DLC 已停止补丁维护，目前无法执行 GPU。对本系列中 MLflow 3.16.0 的本地检查，并不构成对该示例的端到端验证。

Model Registry 注册是可选的生命周期步骤。Serving 系统通过单独的配置使用模型 URI 或别名；注册模型或更改别名不会自动部署模型。

## 当前涵盖内容

1. [第 1 部分：MLflow Tracking](01-tracking.md)：实验、运行、自动日志记录、MLflow 3 中 `LoggedModel` 的变化，以及 GenAI 追踪
2. [第 2 部分：MLflow Model Registry](02-model-registry.md)：Registered Models、Model Versions、别名和沿袭关系
3. [第 3 部分：在 EKS 上部署 MLflow](03-eks-deployment.md)：跟踪服务器、PostgreSQL 后端存储、S3 制品存储和 IAM 访问

## 主要资料

- [MLflow 3.18.2 发布说明](https://github.com/mlflow/mlflow/releases/tag/v3.18.2)
- [MLflow 3.17.0 发布说明（数据库升级说明）](https://github.com/mlflow/mlflow/releases/tag/v3.17.0)
- [MLflow 3.16.1 发布说明](https://github.com/mlflow/mlflow/releases/tag/v3.16.1)
- [MLflow 3.16.0 审查基线版本](https://github.com/mlflow/mlflow/releases/tag/v3.16.0)
- [MLflow 2.14.0 引入追踪功能](https://github.com/mlflow/mlflow/releases/tag/v2.14.0)
- [后端存储](https://mlflow.org/docs/3.16.0/self-hosting/architecture/backend-store/)
