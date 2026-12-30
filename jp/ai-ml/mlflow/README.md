# EKS 上の MLflow を深掘り

> **レビューの基準バージョン**: MLflow 3.16.0
> **確認した最新リリース**: MLflow 3.18.2（2026年12月17日）；3.16 系の最新パッチは 3.16.1（2026年9月17日）
> **ドキュメント確認日**: 2026年12月19日

## 概要

MLflow は、実験の追跡、モデルの記録と登録、バージョン管理、GenAI の評価、トレーシングを提供します。トレーシングは 2.14.0 で導入され、3.x では LoggedModel、評価、UI との連携が拡充されました。バージョン 3.16.0 は 2026-09-04 にリリースされました。

パッチ 3.16.1 は 2026-09-17 にリリースされ、同梱されていた既定の basic-auth 管理者パスワードが削除されました。以下の例は 3.16.0 で確認したもので、3.16.1 では再実行していません。MLflow 3.17.0（2026-10-07）は後続のマイナーリリースで、SQL を使用するサーバーでは SQL スキーマの調整されたアップグレードが必要です。3.17.1（2026-10-13）はそのパッチリリースです。このシリーズでは 3.17.x を扱いません。

SDK と SQLite を使ってローカルで利用することも、SQL メタデータストアとアーティファクトストアを分離した HTTP 追跡サービスを運用することもできます。論理上のサービスは、単一の Pod やストレージシステムである必要はありません。このシリーズでは Tracking、Registry、EKS へのデプロイを扱いますが、MLflow のすべての機能を検証するものではなく、GPU トレーニングの成功も検証しません。

## コンポーネント一覧

| 概念 | 解決する課題 | 詳細 |
|---------|--------------------|-----------|
| **Tracking** | 実験のパラメーター、メトリクス、アーティファクト、モデル、GenAI トレースを記録し、照会する | [パート 1](01-tracking.md) |
| **Model Registry** | 特定のトレーニング実行に依存しない、安定したバージョン管理された識別子をモデルに付与する | [パート 2](02-model-registry.md) |
| **EKS へのデプロイ** | EKS 上で追跡サーバー、バックエンドストア、アーティファクトストアを実行する | [パート 3](03-eks-deployment.md) |

![MLflow Tracking（実験、実行、トレース）から Model Registry（登録済みモデル、エイリアス）へと続き、さらにこのドキュメントシリーズの対象外である Serving 段階で解決される、3 段階のパイプライン図。](../../.gitbook/assets/en-ai-ml-mlflow-readme-0.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-mlflow-readme-0.html)

## EKS で運用する理由

トレードオフは、このドキュメントサイトのデータ／ML セクションでほかにも説明しているものと同じです。すでに EKS を運用しているチームは、クラスター内のほかのすべてのものと同様に、MLflow の追跡サーバーにも同じデプロイ、IAM（IRSA／Pod Identity）、オブザーバビリティのパターンを再利用できます。その代わり、マネージドサービスを利用するのではなく、追跡サーバー、バックエンドデータベース、アーティファクトストアを直接運用する必要があります。

[SageMaker AI ガイドブック](../sagemaker-ai/README.md)では、Qwen の比較設計について説明しています。この例では別個の過去のバージョン固定を使っており、DLC のパッチ提供が終了したため、現在は GPU 実行がブロックされています。このシリーズで行った MLflow 3.16.0 のローカル確認は、その例のエンドツーエンド検証ではありません。

Model Registry への登録は、任意のライフサイクル手順です。Serving システムは別個の設定を通じてモデル URI またはエイリアスを利用します。登録やエイリアスの変更によってモデルが自動的にデプロイされることはありません。

## 現在の対象範囲

1. [パート 1: MLflow Tracking](01-tracking.md): 実験、実行、自動ロギング、MLflow 3 における `LoggedModel` への移行、GenAI トレーシング
2. [パート 2: MLflow Model Registry](02-model-registry.md): 登録済みモデル、モデルバージョン、エイリアス、系譜
3. [パート 3: EKS への MLflow のデプロイ](03-eks-deployment.md): 追跡サーバー、PostgreSQL バックエンドストア、S3 アーティファクトストア、IAM アクセス

## 主な情報源

- [MLflow 3.18.2 リリース](https://github.com/mlflow/mlflow/releases/tag/v3.18.2)
- [MLflow 3.17.0 リリース（データベースのアップグレードに関する注記）](https://github.com/mlflow/mlflow/releases/tag/v3.17.0)
- [MLflow 3.16.1 リリース](https://github.com/mlflow/mlflow/releases/tag/v3.16.1)
- [レビューの基準バージョン: MLflow 3.16.0](https://github.com/mlflow/mlflow/releases/tag/v3.16.0)
- [MLflow 2.14.0 で導入されたトレーシング](https://github.com/mlflow/mlflow/releases/tag/v2.14.0)
- [バックエンドストア](https://mlflow.org/docs/3.16.0/self-hosting/architecture/backend-store/)
