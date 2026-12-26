# Part 1: MLflow Tracking

> **レビュー時の基準**: MLflow 3.16.0、最新リリースの3.18.2を確認 · 2026年12月19日

## ラボ環境のセットアップ

Python 3.10以降で`mlflow==3.16.0`をインストールしてください。以下の例はPython 3.12、SQLite、ローカルのArtifact Storeで確認済みです。GPU、学習済みモデル、リモートサーバーは必要ありません。

3.16.1のパッチリリースと、それ以降の3.17.xおよび3.18.x系列（最新は3.18.2）が利用できますが、この例は3.16.0より後のバージョンでは再実行していません。[Part 3](03-eks-deployment.md)では、チーム向けHTTPサーバーとEKSの運用を扱います。

## MLflow Trackingとは？

Trackingは、実験、Run、パラメーター、メトリクス、Artifact、記録されたモデル、トレースのためのAPIとUIを提供します。SDKはHTTP Tracking Serverに接続することも、ローカルのファイル／SQLバックエンドに直接接続することもできます。利用のたびに別個のサーバープロセスが必要なわけではありません。

リモートサーバーを使用する場合でも、メタデータとArtifactの転送経路は異なることがあります。メタデータはTracking APIを経由します。Artifactはサーバー経由でプロキシされることも、クライアントとS3などのストア間で直接転送されることもあります。以下では、これらの構成を区別します。

## 基本概念：ExperimentとRun

**Experiment**は、Runと関連する結果をまとめます。**Run**は、学習だけでなく、評価、前処理、比較を表すこともできます。1つのRun内では、パラメーターキーの値を別の値に変更できません。メトリクスには、ステップを伴うタイムスタンプ付きの観測値を複数記録できます。現在のサマリーと全履歴を区別してください。

以下の値は**Tracking APIのテスト用データであり、測定されたモデル精度ではありません**。この例では、定義されていない画像ファイルに依存せず、JSON Artifactを作成します。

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

コンテキストを通常どおり抜けるとRunは`FINISHED`になり、ブロック内で例外が発生すると`FAILED`になります。Runの終了は、Artifactをバックアップしたり、学習プロセス全体の成功を検証したりするものではありません。この例を繰り返すと、同じExperimentにRunが追加されます。この条件分岐によって、既存ExperimentのArtifactの保存先が変更されることはありません。

### 自動ログ記録

`mlflow.autolog()`は、対応する連携機能を設定します。取得される値、対応するフレームワークのバージョン、モデルの記録、入力例の収集内容は、連携機能によって異なります。一般的なPyTorchループとLightningのワークフローで、同一の自動計測が行われるとは限りません。フレームワーク固有のAPIとバージョン対応状況を確認し、追加のメトリクスは手動で記録してください。

自動ログ記録を有効にする前に、入力、出力、モデル、データサンプルの保存先を確認してください。この機能を有効にしても、PIIが除去されたり、すべてのカスタムコード経路が計測されたりするわけではありません。

## MLflow 3での変化：第一級エンティティとしてのモデル

`LoggedModel`は独自の`model_id`、ステータス、Artifactの保存先、メタデータを持ちます。`source_run_id`を通じて学習Runを参照し、他の評価Run、メトリクス、トレースとの関連付けを持つこともできます。これはRegistered ModelやModel Versionとは別のものです。

**明示的な`start_run()`ブロックなしで`log_model()`を呼び出すこと自体は、3.xで新たに可能になったことではありません。** 2.22.0の`Model.log()`は、必要に応じてすでに`_get_or_start_run()`を使用していました。3.16.0のモデル記録処理にも、この動作が引き継がれています。重要な変化は、モデルの識別と関連付けの追跡が独立して行われることです。

上記のTracking設定の後、アクティブなRunがない状態で次を実行すると、モデルのメタデータが作成されます。

```python
model = mlflow.initialize_logged_model(
    name="metadata-only", model_type="demo"
)
assert mlflow.active_run() is None
assert model.source_run_id is None
print(model.model_id, model.status)  # PENDING
```

この時点では、使用可能なモデル重みやモデルFlavorは含まれていません。実際にモデルを使う前に、モデルの記録、Artifactの保持、最終化を完了してください。`READY`であることは、デプロイの承認、品質、安全性のレビューを意味するものではありません。

## GenAIとLLMの可観測性：トレース

MLflow Tracingは**2024年6月17日の2.14.0**で導入されました。3.xでは、モデル、評価、GenAIのUIとの連携が拡張され、3.16.0ではスパンリンクと再設計されたトレースUIが追加されました。Tracingが初めて可能になったのはバージョン3ではありません。

トレースは、検索、ツール実行、LLM呼び出しなどのリクエスト処理を、スパンで表します。親子構造とスパンリンクを区別してください。トークンの取得は連携機能とプロバイダーのレスポンスによって異なります。検索やツールのスパンに、LLMのトークン数やコストのフィールドが必ず含まれるわけではありません。コストの推定にはモデルの識別情報、使用量、価格情報が必要であり、照合済みの請求総額ではありません。

適切な場合は、自動計測と手動スパンを組み合わせてください。入力、出力、例外、ツール引数、推論には機密情報が含まれる可能性があります。収集範囲、アクセス権、マスキング、保持期間を定めてください。連携機能をインストールしても、処理経路がすべて網羅されたり、コストが完全に記録されたりするとは限りません。

## Backend StoreとArtifact Store

| ストアまたはデフォルト | 意味 |
|---|---|
| Backend | Experiment／Run／パラメーター／メトリクス／モデルのメタデータ。SQLite、PostgreSQL、MySQL、その他の対応SQLストア |
| Artifact | モデルファイル、プロット、JSON、その他のファイル。ローカルパス、S3、その他のストア |
| デフォルト | 新規の3.16.0環境では`sqlite:///mlflow.db`を使用します。既存の`./mlruns`がある場合は、互換性のある動作を確認してください |
| レガシーのファイルバックエンド | メンテナンスモードです。新規運用では、明示的なSQLバックエンドと移行計画を選択してください |

SQLiteもリレーショナルデータベースです。小規模なローカル演習には適していますが、同時書き込み、複数のサーバーレプリカ、バックアップ、高可用性については、別途評価が必要です。メタデータデータベースのバックアップには、Artifactファイルが自動的に含まれるわけではありません。

### リモートサーバー使用時の2つのArtifact経路

- **プロキシモード**：クライアントは`mlflow-artifacts:`の保存先を使用し、ファイルをサーバー経由で送信します。Artifact Storeの権限はサーバーが保持します。クライアントに独自のS3アクセス権限が不要な場合があるため、Tracking Serverの認証と認可が重要です。
- **直接モード：**`--no-serve-artifacts`と直接指定した`s3://...`のArtifactルートを使う場合、クライアント自身がストレージにアクセスします。クライアントには、必要なAWS権限、ネットワークアクセス、ライブラリが必要です。

サーバーフラグを変更しても、既存ExperimentのArtifact URIが遡って書き換えられることはありません。実際のExperiment／RunのURIを確認してください。ブラウザーUIはサーバーのHTTP APIに問い合わせるものであり、PostgreSQLに直接接続するものではありません。

![クライアントとWeb UIはTracking Server APIに接続し、APIはSQLメタデータとArtifactストレージにアクセスします。Artifactを直接転送するモードでは、認可されたクライアントが別のファイル転送経路でストレージを利用します。](../../.gitbook/assets/en-ai-ml-mlflow-01-tracking-0.png)

[インタラクティブな図](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-mlflow-01-tracking-0.html)

## 次のステップ

[Part 2](02-model-registry.md)では、登録、バージョン、エイリアスを扱います。[Part 3](03-eks-deployment.md)では、EKSのストレージとアクセス制御を扱います。エイリアスを変更しただけでは、すべてのサービングプロセスが自動的に再デプロイされるわけではありません。

## 主な情報源

- [MLflow 3.16.0リリース](https://github.com/mlflow/mlflow/releases/tag/v3.16.0)
- [Backend Store](https://mlflow.org/docs/3.16.0/self-hosting/architecture/backend-store/)
- [Artifact Store](https://mlflow.org/docs/3.16.0/self-hosting/architecture/artifact-store/)
- [2.22.0のモデル記録の実装](https://github.com/mlflow/mlflow/blob/v2.22.0/mlflow/models/model.py)
- [3.16.0のTracking API実装](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/tracking/fluent.py)
- [2.14.0でのTracingの導入](https://github.com/mlflow/mlflow/releases/tag/v2.14.0)

[メインページに戻る](README.md) · [クイズ](../../quizzes/ai-ml/mlflow/01-tracking-quiz.md)
