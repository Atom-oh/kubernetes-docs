# AI顧客返信の文単位グラウンディング確認クイズ

1. 文単位の確認で合格を判定するのは誰ですか？
   - A) モデル全体の意見
   - B) 返信を作成したモデル
   - C) Guardrailsのスコアのみ
   - D) モデルが作成した表を読み取るコード

<details>
<summary>回答を表示</summary>

**回答: D) モデルが作成した表を読み取るコード**

**説明:**
モデルが証拠を見つけ、コードが判定します。

</details>

2. 確認が気づかれないままスキップされたことを、どうすれば検出できますか？
   - A) 確認が実行された証拠を必須にする
   - B) try/exceptで囲むだけにする
   - C) タイムアウトを延ばす
   - D) temperatureを下げる

<details>
<summary>回答を表示</summary>

**回答: A) 確認が実行された証拠を必須にする**

**説明:**
`source="INPUT"`ではエラーも発生せず、スコアも返されませんでした。

</details>

3. 手順書を編集した後、何を確認しますか？
   - A) 再測定は不要
   - B) 誤ブロックと、検出された誤った返信の両方を再測定する
   - C) 検出された誤った返信のみを再測定する
   - D) レイテンシのみを測定する

<details>
<summary>回答を表示</summary>

**回答: B) 誤ブロックと、検出された誤った返信の両方を再測定する**

**説明:**
ブロック数は105件から74件に減りましたが、Opus 18では新たにブロックされました。

</details>

4. 処理するRegionを制限する必要がある場合、重要なのはどれですか？
   - A) Classicは韓国語向けに最適化されている
   - B) 構造化出力にはクロスRegionが必要
   - C) Guardrails StandardにはクロスRegionプロファイルが必要
   - D) Standardは呼び出し元のRegion内にとどまる

<details>
<summary>回答を表示</summary>

**回答: C) Guardrails StandardにはクロスRegionプロファイルが必要**

**説明:**
Standardへのリクエストは、別のAPAC Regionで処理される場合があります。

</details>

[ドキュメントに戻る](../../ai-ml/16-reply-grounding-check.md)
