# AIエージェントのAPI呼び出しに対する準備状況の評価と検証

> **re:Invent 2026シリーズ・第31回**\
> **情報源**: 公開されている採点基準、AWSのドキュメント、およびシリーズ記事で説明されている設定\
> **対象範囲**: AWSのドキュメントでは、`agentic-readiness-analysis` の定義は**早期アクセス**とされています。そのため、記事に記載された実行結果（評価、検出件数、時間とコストの測定値）はここでは再掲していません。\
> **最終更新日**: 2026年12月28日

AWS Transform CLI（`atx ct`）のチェックによる評価が問うのは、**エージェントが稼働中のシステムを呼び出す際の安全性**です。コーディングエージェントがリポジトリでうまく動作するかどうかは、別の問題です。

## 1. 採点ルール

基準に関する質問から検出された項目は高・中・低で示されます。評価は、どちらも「高」に分類されるBLOCKERとRISK-SAFETYの項目数**だけ**で決まります。中または低の検出項目は、何件あってもカウントされません。

| 評価 | BLOCKER | RISK-SAFETY |
|---|---:|---:|
| エージェント対応可能 | 0 | 0 |
| パイロット対応可能 | 0 | 1～2 |
| パイロット対応可能（安全性の懸念あり） | 0 | 3件以上 |
| 是正が必要 | 1～2 | 任意 |
| エージェント連携不可 | 3件以上 | 任意 |

質問数は情報源によって異なります。公開されている採点基準では43問、AWSユーザーガイドでは56問です。

## 2. 実行方法

```bash
atx ct source add --name shop --provider local --path /work
atx ct discovery scan --source shop
atx ct analysis run --type agentic-readiness --source shop --repo shop::orders-api --wait --json
```

コマンドはローカルで実行されますが、モデルはAWS上にあるため、**読み取られるコードはAWSに送信されます**。実行時にリポジトリのテストやチェック用スクリプトが動く可能性があるため、実行環境を隔離してください。

```mermaid
flowchart LR
  R[Mount only the repository under test] --> C[Non-root, capabilities dropped, IMDS blocked container]
  K[2-hour temporary credentials, least-privilege role] --> C
  C --> A[AWS Transform]
```

まず、リージョン間推論とサービス改善に関する規約を確認してください（オプトアウトにはAWS OrganizationsのAIオプトアウトポリシーを使用します）。`ATXCT_DO_NOT_LEARN=1` は、そのオプトアウトの代わりにはなりません。

## 3. 評価からは分からないこと

- 中と低の検出項目はカウントされません。たとえば、承認なしで状態を変更する入力処理が中に分類された場合、評価は変わりません。
- 公開されている基準には、実行方法やテストの手順、AGENTS.mdに関する質問はありません。コーディングエージェントへの準備状況は、別途確認してください。何もない環境から、文書化されたコマンドだけを使ってテストを実行します。
- 検出項目がないことは、問題がない証拠にはなりません。

たとえば、以下のコードでは、`"draft": "true"`（文字列）を送ると、`is True` は偽になります。そのため、数量が承認上限以下の注文は、承認を待たずに確定されます。型が誤っている値は422で拒否してください。

```python
waits = data.get("draft") is True or data["quantity"] > APPROVAL_ABOVE["orders:write"]
```

## 4. 検出項目の検証

レポートの記述だけをもとに修正してはいけません。**各検出項目をリクエストで再現してください**。そのリクエストをテストとして残し、修正後は評価ではなく、レスポンスが変わったことを確認します。

```mermaid
flowchart LR
  F[Finding] --> R[Reproduce with a request] --> T[Failing test] --> X[Fix] --> V[Replay the request]
```

## 5. 修正の優先順位

1. チェックを少なくとも2回実行し、検出項目を統合する。
2. 各検出項目を1つのリクエストで再現し、それをテストとして残す。
3. 重大度にかかわらず、承認または認可が欠けているもの
4. 停止または取り消しができないもの：レート制限、キーの失効、キャンセル
5. 仕様と動作の不一致
6. メトリクス、イベント、ドキュメント

ツールを使わずに行うチェック：読み取り専用キーで書き込みを試みると403になること、各キーを無効化できること、重複リクエストが冪等であること、再試行方法の案内とともに429が返ること、承認者が承認対象を読めること、自己承認が拒否されること、`true` の代わりに `"true"` を指定すると拒否されること、仕様で許可された値は受け入れられること、監査記録を残して取り消せること。

## 6. コストと制限

料金はエージェントの実行時間（分）単位です。料金については[料金ページ](https://aws.amazon.com/transform/pricing/)を参照してください。同時に動作するエージェントの時間は合算されるため、実行数を決める前に、1回の実行での使用量を確認してください。定義は早期アクセスのため、質問やルールが変更される可能性があります。

## 参考資料

- [AIエージェント対応度の評価で測定される内容（韓国語）](https://blog.atomai.click/ai-agent-readiness-grade/) · [スクリプトとレポート](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-readiness-grade)
- [AWS Transformによる継続的なモダナイゼーション](https://docs.aws.amazon.com/transform/latest/userguide/continuous-modernization.html)
- [公開されている採点基準](https://github.com/aws-samples/sample-agentic-readiness-analysis-orchestrator)

[クイズ](../quizzes/ai-ml/14-agent-readiness-assessment-quiz.md)
