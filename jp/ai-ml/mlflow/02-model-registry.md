# パート2: MLflow モデルレジストリ

> **レビュー基準**: MLflow 3.16.0。最新リリース 3.18.2 を確認 · 2026年12月19日

## ラボ環境のセットアップ

Python 3.10 以降と `mlflow==3.16.0` を使用してください。レジストリ API はローカルの SQLite でも動作するため、別途 HTTP サーバーを用意する必要はありません。パッチリリース 3.16.1 と、それ以降の 3.17.x および 3.18.x 系（最新は 3.18.2）も利用できますが、この章の例は 3.16.0 を使用しており、それ以降のバージョンでは再実行していません。

チームへのデプロイについては[パート3](03-eks-deployment.md)、Tracking のセットアップについては[パート1](01-tracking.md)を参照してください。この章では OSS MLflow について説明します。Databricks Unity Catalog などのマネージドレジストリでは、権限、コピー、保持の動作が異なる場合があります。

## モデルレジストリとは

レジストリは、論理モデル名、番号付きバージョン、エイリアス、メタデータを管理します。候補モデルの記録、昇格の承認、エンドポイントのデプロイは、それぞれ別の操作です。レジストリを導入しただけでは、承認やサービングの動作が自動的に実装されるわけではありません。

## 基本概念

| エンティティ | 意味と変更可能な範囲 |
|---|---|
| 登録モデル | `fraud-detector` などの論理名でまとめられたバージョンの集合 |
| モデルバージョン | ソース情報を持つ番号付きレコード。説明、タグ、ステージ／エイリアスの関係は変更可能 |
| エイリアス | 1つのバージョンを指す変更可能な名前。同じバージョンを複数のエイリアスから参照可能 |
| LoggedModel | Tracking の独立したモデルエンティティ。登録モデルやモデルバージョンとは別のもの |

### モデルバージョン

新しいモデルの成果物は、通常、新しいバージョンとして登録します。ただし、**すべてのバージョンフィールドやアーティファクトのバイト列が不変というわけではありません**。`update_model_version` で説明を変更でき、バージョンタグも変更可能です。書き込み権限を持つユーザーは、外部の `source` URI にあるファイルを変更できます。レジストリのバージョン番号は、オブジェクトの不変性やコンテンツハッシュを保証しません。

`create_model_version` では `run_id` と `model_id` は省略可能です。直接指定したソース URI から登録すると、トレーニング Run へのリンクがない場合があります。登録がポインターとして機能するのか、アーティファクトをコピーするのか、別のストレージロケーションを使うのかは、レジストリのバックエンドと操作によって異なります。実際の動作を確認してください。

### エイリアス

`models:/fraud-detector@champion` は、**解決／ロード時点で**そのエイリアスが指すバージョンを取得します。`models:/fraud-detector/7` は、バージョンを明示して参照します。エイリアスを移動しても、すでにメモリやキャッシュにロードされたモデルが自動的に置き換わることはありません。サービングコントローラーのデプロイ、再ロード、キャッシュのポリシーは別途実装し、実際にリクエストを処理しているバージョンを記録してください。

`champion` と `challenger` はチームが定義する名前です。これらによってライブ／シャドウトラフィックの割合が設定されることも、評価が自動実行されることもありません。エイリアスを更新しても、品質やセキュリティの承認を得た証拠にはなりません。

### レガシーのステージモデル

レガシーのステージは `None`、`Staging`、`Production`、`Archived` です。`transition_model_version_stage` は **2.9.0 以降、非推奨**となっており、3.16.0 の API にも引き続き存在します。現在のすべてのバージョンから削除済みだと説明しないでください。新しいワークフローでは、エイリアスやタグを、環境ごとの登録モデルおよび明示的な権限と組み合わせることができます。ステージ名やタグはアクセス制御ではありません。

## モデルの登録

実際のフレーバーモデルをログに記録した後、`mlflow.register_model(model_uri, name)` を呼び出すか、フレーバーの `log_model` 呼び出しに `registered_model_name` を渡します。より低レベルの `MlflowClient.create_model_version` API では、ソースを直接指定できます。登録とエイリアスの再割り当ては別々の操作です。

この**レジストリメタデータの演習**では、推論可能なモデルは作成されません。Python 3.12、MLflow 3.16.0、SQLite を使って確認しています。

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

`READY` は登録ステータスです。上記のように、モデルフレーバーや重みを含まないメタデータ用フィクスチャも登録できます。推論の互換性と評価基準は別途テストしてください。この演習では、ローカル DB とフィクスチャが `.registry-demo` に残ります。

## ガバナンスと引き継ぎのワークフロー

1. 実際のソースアーティファクト、モデル／コード／データのハッシュ、依存関係、Run／モデルへの参照を記録します。
2. 品質、安全性、ビジネス上の基準を評価し、承認の証拠を保持します。
3. 権限を持つ担当者が `set_registered_model_alias` を呼び出します。トレーニングの完了によって承認が自動的に行われるわけではありません。
4. サービングシステムが新しい参照を解決し、再ロードまたはデプロイを実行します。再現性やロールバックのために必要であれば、バージョン番号とアーティファクトのハッシュを固定します。

候補の作成と昇格を分離するには、認証、認可、運用パイプラインが必要です。`review_state=approved` のようなタグだけでは、書き込みアクセスを制限できず、承認の証拠を改ざんできない状態にすることもできません。複数のデプロイジョブによるエイリアス更新が同時に発生する場合は、調整してください。

![コンシューマーは champion と challenger のエイリアスを解決し、モデルバージョンへの参照を取得します。エイリアスの解決でトラフィックがルーティングされることも、すでにロード済みのモデルが自動的に置き換わることもありません。](../../.gitbook/assets/en-ai-ml-mlflow-02-model-registry-0.png)

[インタラクティブ図](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-mlflow-02-model-registry-0.html)

## リネージと再現性

リネージの完全性は、記録され、保持されている情報の範囲に限られます。レジストリは、記録されていない `run_id`、`model_id`、コードのリビジョン、データセットのハッシュを後から復元できません。ソースファイルの変更、Run／モデルバージョンの削除、アーティファクトのクリーンアップによっても、リンクが不完全になる場合があります。

監査には、実際にサービングしているバージョン／モデル ID、アーティファクトのハッシュとロケーション、ソースコミット、データセットのスナップショット、依存関係、評価／承認の記録が必要です。メタデータ DB とアーティファクトストアのバックアップおよび保持を、合わせて管理してください。エイリアスは、すべての変更を記録する恒久的な監査ログではありません。

## 次のステップ

[パート3: EKS へのデプロイ](03-eks-deployment.md)では、サーバー、データベース、アーティファクトの権限境界について説明します。

## 主な情報源

- [モデルレジストリ](https://mlflow.org/docs/3.16.0/ml/model-registry/)
- [3.16.0 レジストリクライアント API](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/tracking/client.py)
- [ModelVersion のフィールド](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/entities/model_registry/model_version.py)
- [OSS SQL レジストリの実装](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/store/model_registry/sqlalchemy_store.py)

[メインページ](README.md) · [クイズ](../../quizzes/ai-ml/mlflow/02-model-registry-quiz.md)
