# 第 2 部分：MLflow 模型注册表

> **审查基线**：MLflow 3.16.0；已检查最新版本 3.18.2 · 2026年12月19日

## 实验环境设置

使用 Python 3.10 或更高版本以及 `mlflow==3.16.0`。注册表 API 也可与本地 SQLite 配合使用；不一定需要单独的 HTTP 服务器。3.16.1 补丁版本以及后续的 3.17.x 和 3.18.x 系列（最新版本为 3.18.2）均已推出，但本章示例使用 3.16.0，且未在任何后续版本上重新运行。

团队部署请参阅[第 3 部分](03-eks-deployment.md)，Tracking 设置请参阅[第 1 部分](01-tracking.md)。本章介绍的是 OSS MLflow。Databricks Unity Catalog 等托管注册表在权限、复制和保留行为方面可能有所不同。

## 模型注册表是什么

注册表管理逻辑模型名称、编号版本、别名和元数据。记录候选模型、批准晋级以及部署端点是彼此独立的操作。使用注册表不会自动实现审批或服务行为。

## 核心概念

| 实体 | 含义和可变范围 |
|---|---|
| 已注册模型 | 按逻辑名称（如 `fraud-detector`）组织的版本集合 |
| 模型版本 | 带有来源信息的编号记录；描述、标签以及阶段/别名关系可以更改 |
| 别名 | 指向某个版本的可变名称；多个别名可以指向同一版本 |
| LoggedModel | 独立的 Tracking 模型实体；与已注册模型和模型版本不同 |

### 模型版本

新的模型结果通常应创建为新版本。不过，**并非每个版本字段和工件字节都不可变**。`update_model_version` 会更改描述；版本标签也可以更改。有写入权限的人可以更改外部 `source` URI 中的文件。注册表版本号不会强制实现对象不可变性或内容哈希校验。

`create_model_version` 中的 `run_id` 和 `model_id` 都是可选的。直接从来源 URI 注册时，可能没有训练运行关联。注册究竟是创建指针、复制工件，还是使用其他存储位置，取决于注册表后端和具体操作；请核实实际行为。

### 别名

`models:/fraud-detector@champion` 会在**解析/加载时**查找该别名指向的版本。`models:/fraud-detector/7` 是对明确版本的引用。移动别名不会自动替换已加载到内存中的模型或缓存中的模型。请单独实现服务控制器的部署、重新加载和缓存策略，并记录实际处理请求的版本。

`champion` 和 `challenger` 是团队自定义的名称。它们不会配置实时/影子流量比例，也不会自行运行评估。更新别名并不能证明模型已通过质量或安全审批。

### 旧版阶段模型

旧版阶段包括 `None`、`Staging`、`Production` 和 `Archived`。`transition_model_version_stage` 自 **2.9.0 起已弃用**，且仍存在于 3.16.0 API 中。不要将其描述为已从所有当前版本中移除。新的工作流可以结合别名和标签，使用特定环境的已注册模型以及明确的权限。阶段名称或标签不是访问控制。

## 注册模型

记录实际的 flavor 模型后，调用 `mlflow.register_model(model_uri, name)`，或者在 flavor 的 `log_model` 调用中传入 `registered_model_name`。底层的 `MlflowClient.create_model_version` API 可以直接指定来源。注册和重新指定别名是两个独立操作。

这项**注册表元数据练习**不会创建可用于推理的模型。已使用 Python 3.12、MLflow 3.16.0 和 SQLite 进行检查。

```python
from pathlib import Path
import mlflow
from mlflow import MlflowClient

root = Path(".registry-demo").resolve()
root.mkdir(exist_ok=True)
mlflow.set_tracking_uri(f"sqlite:///{root / 'registry.db'}")
client = MlflowClient()
name = "registry-contract-demo"
# Run once in a fresh demo DB. Inspect the existing name before repeating.
client.create_registered_model(name)
versions = []
for number in (1, 2):
    source = root / f"candidate-{number}"
    source.mkdir(exist_ok=True)
    (source / "metadata.json").write_text('{"fixture": true}')
    versions.append(client.create_model_version(name, source=source.as_uri()))

first, second = versions
assert first.run_id is None
client.update_model_version(name, first.version, description="metadata fixture")
client.set_model_version_tag(name, first.version, "review_state", "demo-only")
client.set_registered_model_alias(name, "champion", first.version)
snapshot = client.get_model_version_by_alias(name, "champion")
client.set_registered_model_alias(name, "champion", second.version)
assert snapshot.version == first.version
assert client.get_model_version_by_alias(name, "champion").version == second.version
```

`READY` 是一种注册状态。可以像上面那样注册没有模型 flavor 或权重的元数据样例；推理兼容性和评估标准应另行测试。该练习会在 `.registry-demo` 中保留本地数据库和样例文件。

## 治理与交接工作流

1. 记录实际源工件、模型/代码/数据哈希、依赖项以及运行/模型引用。
2. 评估质量、安全性和业务标准；保留审批证据。
3. 经授权的操作方调用 `set_registered_model_alias`。完成训练并不代表自动获批。
4. 服务系统解析新引用并执行重新加载或部署。为保证可复现性和回滚能力，必要时固定版本号和工件哈希。

要将候选模型创建与晋级分开，需要身份验证、授权和操作流水线。单独使用 `review_state=approved` 这样的标签，既不能限制写入权限，也不能使审批证据具备防篡改能力。请协调多个部署作业之间可能发生的别名并发更新。

![使用方将 champion 和 challenger 别名解析为模型版本引用。别名解析不会路由流量，也不会自动替换已加载的模型。](../../.gitbook/assets/en-ai-ml-mlflow-02-model-registry-0.png)

[交互式示意图](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-mlflow-02-model-registry-0.html)

## 血缘与可复现性

血缘信息是否完整，取决于所记录和保留的信息。注册表无法事后重建缺失的 `run_id`、`model_id`、代码修订版本或数据集哈希。源文件变更、Run/模型版本删除以及工件清理也可能导致关联信息不完整。

审计需要记录实际提供服务的版本/模型 ID、工件哈希和位置、源代码提交、数据集快照、依赖项以及评估/审批记录。应同时管理元数据数据库和工件存储的备份与保留策略。别名不是永久记录所有变更的审计日志。

## 后续步骤

[第 3 部分：EKS 部署](03-eks-deployment.md)介绍服务器、数据库和工件权限边界。

## 主要来源

- [模型注册表](https://mlflow.org/docs/3.16.0/ml/model-registry/)
- [3.16.0 注册表客户端 API](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/tracking/client.py)
- [ModelVersion 字段](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/entities/model_registry/model_version.py)
- [OSS SQL 注册表实现](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/store/model_registry/sqlalchemy_store.py)

[主页](README.md) · [测验](../../quizzes/ai-ml/mlflow/02-model-registry-quiz.md)
