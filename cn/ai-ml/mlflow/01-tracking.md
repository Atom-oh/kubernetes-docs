# 第 1 部分：MLflow 跟踪

> **审查基线**：MLflow 3.16.0；已检查最新版本 3.18.2 · 2026年12月19日

## 实验环境设置

使用 Python 3.10 或更高版本安装 `mlflow==3.16.0`。以下示例已使用 Python 3.12、SQLite 和本地制品存储进行检查。它不需要 GPU、训练好的模型或远程服务器。

3.16.1 补丁版本以及后续的 3.17.x 和 3.18.x 系列（最新版本为 3.18.2）均已发布，但此示例尚未在 3.16.0 之后的任何版本上重新运行。[第 3 部分](03-eks-deployment.md)介绍团队 HTTP 服务器和 EKS 操作。

## 什么是 MLflow 跟踪？

跟踪功能提供用于管理实验、运行、参数、指标、制品、已记录模型和跟踪信息的 API 与 UI。SDK 可以连接到 HTTP 跟踪服务器，也可以直接连接到本地文件/SQL 后端。并非每次使用都需要单独的服务器进程。

即使使用远程服务器，元数据和制品传输也可能采用不同路径。元数据通过跟踪 API 传输；制品可以由服务器代理，也可以在客户端与 S3 等存储之间直接传输。下文将区分这些配置。

## 核心概念：实验和运行

**Experiment**（实验）用于归组运行及相关结果。**Run**（运行）既可以表示训练，也可以表示评估、预处理或比较。一个运行中的参数键不能更改为其他值。指标可以包含多个带时间戳和步骤信息的观测值；请区分当前摘要与完整历史记录。

以下数值是**跟踪 API 测试数据，并非测得的模型准确率**。该示例会自行创建 JSON 制品，不依赖未定义的图像文件。

```python
from pathlib import Path
import mlflow
from mlflow import MlflowClient

root = Path(".mlflow-demo").resolve()
root.mkdir(exist_ok=True)
mlflow.set_tracking_uri(f"sqlite:///{root / 'mlflow.db'}")
client = MlflowClient()
experiment = client.get_experiment_by_name("tracking-demo")
experiment_id = (
    experiment.experiment_id if experiment else
    client.create_experiment(
        "tracking-demo", artifact_location=(root / "artifacts").as_uri()
    )
)
mlflow.set_experiment(experiment_id=experiment_id)

with mlflow.start_run(run_name="demo") as run:
    mlflow.log_param("learning_rate", 0.01)
    mlflow.log_metric("demo_score", 0.92, step=0)
    mlflow.log_metric("demo_score", 0.95, step=1)
    mlflow.log_dict({"synthetic_example": True}, "summary.json")
    run_id = run.info.run_id

assert client.get_run(run_id).info.status == "FINISHED"
assert len(client.get_metric_history(run_id, "demo_score")) == 2
```

上下文正常退出时，运行会以 `FINISHED` 状态结束；如果代码块中发生异常，则会以 `FAILED` 状态结束。运行终止并不意味着制品已备份，也不代表整个训练流程已验证成功。重复运行此示例会在同一实验中新增一个运行。该条件判断不会更改已有实验的制品位置。

### 自动记录

`mlflow.autolog()` 用于配置受支持的集成。捕获的值、支持的框架版本、模型记录和输入示例收集情况因集成而异。不要假设普通的 PyTorch 循环和 Lightning 工作流会获得相同的自动检测功能。请查看特定框架的 API 和版本支持情况，并手动记录其他指标。

启用自动记录之前，请检查输入、输出、模型和数据样本将存储在哪里。启用此功能既不会删除个人身份信息（PII），也不会检测所有自定义代码路径。

## MLflow 3 的转变：将模型作为一等实体

`LoggedModel` 有自己的 `model_id`、状态、制品位置和元数据。它可以通过 `source_run_id` 关联到训练运行，也可以与其他评估运行、指标和跟踪信息建立关系。它不同于 Registered Models 和 Model Versions。

**不显式使用 `start_run()` 代码块而调用 `log_model()`，本身并不是 3.x 中的新功能。** 2.22.0 中的 `Model.log()` 已会在需要时使用 `_get_or_start_run()`；3.16.0 的模型记录路径仍保留此行为。重要变化在于模型身份独立，以及关系跟踪功能。

完成上述跟踪设置后，以下代码会在没有活动运行的情况下创建模型元数据：

```python
model = mlflow.initialize_logged_model(
    name="metadata-only", model_type="demo"
)
assert mlflow.active_run() is None
assert model.source_run_id is None
print(model.model_id, model.status)  # PENDING
```

此时它还不包含可用的模型权重或模型风格。使用之前，请完成实际模型记录、制品保留和最终状态设置。`READY` 并不能证明模型已获准部署、质量合格或通过安全审查。

## GenAI 和 LLM 可观测性：跟踪

MLflow Tracing 于 **2024年6月17日随 2.14.0 引入**。3.x 扩展了模型、评估和 GenAI UI 集成；3.16.0 增加了 Span 链接，并重新设计了跟踪 UI。跟踪功能并非直到 3 版才首次实现。

跟踪通过 Span 表示请求步骤，例如检索、工具执行和 LLM 调用。请区分父子结构与 Span 链接。令牌收集取决于集成和提供方响应；检索或工具 Span 不一定具有 LLM 令牌或成本字段。成本估算需要模型身份、用量和价格信息，并不等同于核对后的账单总额。

在适当情况下，可将自动检测与手动 Span 结合使用。输入、输出、异常、工具参数和推理内容可能包含敏感信息；请定义收集范围、访问权限、遮蔽方式和保留期限。安装集成并不能确保覆盖所有路径或完成成本核算。

## 后端存储与制品存储

| 存储或默认值 | 含义 |
|---|---|
| 后端 | 实验/运行/参数/指标/模型元数据；SQLite、PostgreSQL、MySQL 及其他受支持的 SQL 存储 |
| 制品 | 模型文件、绘图、JSON 和其他文件；本地路径、S3 及其他存储 |
| 默认值 | 新建的 3.16.0 环境使用 `sqlite:///mlflow.db`；如果 `./mlruns` 已存在，请检查兼容性行为 |
| 旧版文件后端 | 处于维护模式；对于新的运行环境，应选择明确的 SQL 后端和迁移计划 |

SQLite 也是一种关系型数据库，适合小型本地练习；并发写入、多个服务器副本、备份和高可用性则需要单独评估。备份元数据库并不会自动包含制品文件。

### 远程服务器下的两种制品路径

- **代理模式**：客户端使用 `mlflow-artifacts:` 位置并通过服务器发送文件，由服务器持有制品存储权限。客户端可能不需要自己的 S3 访问权限，因此跟踪服务器的身份验证和授权十分重要。
- **直连模式**：使用 `--no-serve-artifacts` 和直接的 `s3://...` 制品根路径时，客户端自行访问存储。客户端需要相应的 AWS 权限、网络访问权限和库。

更改服务器标志不会追溯改写已有实验的制品 URI。请检查实际的实验/运行 URI。浏览器 UI 会查询服务器 HTTP API；它不会直接连接 PostgreSQL。

![客户端和 Web UI 连接到跟踪服务器 API，由该 API 访问 SQL 元数据和制品存储。在制品直连模式下，获得授权的客户端通过单独的文件传输路径访问存储。](../../.gitbook/assets/en-ai-ml-mlflow-01-tracking-0.png)

[交互式图示](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-mlflow-01-tracking-0.html)

## 后续步骤

[第 2 部分](02-model-registry.md)介绍注册、版本和别名。[第 3 部分](03-eks-deployment.md)介绍 EKS 存储和访问控制。仅更改别名不会自动重新部署所有服务进程。

## 主要来源

- [MLflow 3.16.0 发布说明](https://github.com/mlflow/mlflow/releases/tag/v3.16.0)
- [后端存储](https://mlflow.org/docs/3.16.0/self-hosting/architecture/backend-store/)
- [制品存储](https://mlflow.org/docs/3.16.0/self-hosting/architecture/artifact-store/)
- [2.22.0 模型记录实现](https://github.com/mlflow/mlflow/blob/v2.22.0/mlflow/models/model.py)
- [3.16.0 跟踪 API 实现](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/tracking/fluent.py)
- [2.14.0 中引入跟踪功能](https://github.com/mlflow/mlflow/releases/tag/v2.14.0)

[返回主页](README.md) · [测验](../../quizzes/ai-ml/mlflow/01-tracking-quiz.md)
