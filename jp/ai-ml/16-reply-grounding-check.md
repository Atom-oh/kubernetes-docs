# AI顧客返信の文単位グラウンディング検証

> **re:Invent 2026シリーズ · 第34回**\
> **テスト環境**: ソウルおよび東京リージョンのAmazon Bedrock、Claude Haiku 5.5（`jp`）およびOpus 5.5（ソウルのリージョン内）、Bedrock Guardrailsのコンテキストグラウンディング、boto3 1.45.8、合成マニュアル50文と質問50件\
> **測定日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

「この返信は正しいか」と尋ねてはいけません。モデルに**各文の根拠となる文**の表を作成させ、判定は**コードに任せます**。参照するのはマニュアルだけです。マニュアルが間違っていれば、間違った返信が通過します。

```mermaid
flowchart LR
  R[Reply] --> S[Code splits sentences] --> M[Model: kind/verdict/evidence per sentence] --> D{Code decides}
  D -->|pass| H[Agent reviews and sends]
  D -->|block| F[Fix or rewrite]
  D -->|error| F
```

## 1. リクエストの構築

ルールとマニュアルを`system`に、返信を`messages`に入れ、`cachePoint`で分けます。構造化出力のJSONスキーマを使って、出力形式を固定します。

以下の文字列リテラルは、韓国語のソースコードから翻訳したものです。

```python
r = client.converse(
    modelId=model, system=[{"text": RULES + listing}, {"cachePoint": {"type": "default"}}],
    messages=[{"role": "user", "content": [{"text": "Reply:\n" + "\n".join(f"A{i} {s}" for i, s in enumerate(sentences(reply), 1))}]}],
    inferenceConfig={"maxTokens": max_tokens}, additionalModelRequestFields={"output_config": {"effort": "low"}},
    outputConfig={"textFormat": {"type": "json_schema", "structure": {"jsonSchema": {"name": "rows", "schema": json.dumps(schema(manual))}}}})
```

`evidence`の`enum`にマニュアルのIDを入れると、存在しないIDが作られるのを防げます。マニュアルの文を追加または削除すると新しいスキーマが作成され、初回のコンパイルに約90秒かかることがあります。そのため、読み取りタイムアウトを120秒以上に設定し、変更のたびにウォームアップ用の呼び出しを1回行ってください。「文ごとに行がちょうど1つある」ことはスキーマでは強制されないため、コードで確認します。

判定の順序：(1) 各文番号が重複なく1回ずつ出現すること、(2) すべての根拠IDが存在すること、(3) 「主張ではない」というラベルが妥当であること、(4) `supported`ではない主張をブロックすること、(5) `supported`と判定された文でも、メニュー名がマニュアルにない場合はブロックすること。

```python
if not parts or sorted(r["n"] for r in rows) != list(range(1, len(parts) + 1)):
    return result("error", ["a sentence is missing or duplicated in the table"])
```

## 2. 結果

| チェック（誤った返信50件／正しい返信50件） | ブロックされた誤った返信 | ブロックされた正しい返信 |
|---|---:|---:|
| コードのみ（メニュー名、番号） | 22 | 5 |
| 文単位チェック、Haiku | 48（95%信頼区間 87–99%） | 2 |
| 文単位チェック、Opus | 50（93–100%） | 1 |
| Guardrails Classic | 28 | 15 |
| Guardrails Standard | 37 | 13 |

コードだけでは、既存のメニューへ誤誘導した10件の返信を1件もブロックできませんでした。一方、マニュアルを基にAIが作成した正しい返信393件のうち、Haikuは94件（さらに「検証できない」が8件）、Opusは105件をブロックしました。その大半は、マニュアルの抜けや追加された注釈が原因でした。マニュアルに2文を追加すると、Opusではブロック数が105件から74件に、Haikuでは94件から78件に減りました。**しかしOpusでは、それまで通過していた返信18件が新たにブロックされました**。同じ返信でも、再チェック時に判定が変わることがあります。

測定前に固定した**元のルール**では、モデルが主張とラベル付けした文だけをマニュアルと照合します。結果を確認した後に追加した**改訂ルール**では、「知らない」とラベル付けされた文が否定でも挨拶でもない場合、および挨拶とラベル付けされた文にマニュアルにないメニュー名や番号が含まれる場合もブロックします。表では元のルールを使用しています。上記の393件の数値には改訂ルールを使用しており、そのルールではHaikuが誤った返信49件をブロックします。同じ393件で、Guardrails Standardは44件をブロックしましたが、マニュアルなしで作成された誤った返信168件のうち24件を通過させました。この24件はすべてHaikuがブロックしました。

## 3. 抜けとルールの変更

Haikuは、根拠のない日付の文を「知らない」という文としてラベル付けしました。主張だけをチェックするコードでは、その文を通過させていました。モデルが付けたラベルも、信頼境界の外にあります。ルールを変更するたびに、ブロックされた誤った返信とブロックされた正しい返信の**両方**を再測定してください。単語ベースのルールには、依然として抜けがあります。

## 4. フェイルクローズ

```python
if check_claims(client, model, manual, reply)["status"] == "pass":
    to_reviewer(reply)
else:            # both 'block' and 'error' stop
    to_rewrite(reply)
```

エラーがなくてもチェックが省略されることがあります。`source="INPUT"`を指定して返信をGuardrailsに送ると、スコアが返されず「no action」になりました。また、文が抜けた表もエラーになりません。**チェックが行われた証拠**（すべての文に対する行、または両方のスコア）を必須にしてください。タイムアウト、`maxTokens`による切り詰め（`stopReason`が`end_turn`ではない場合）、`AccessDeniedException`はエラーです。エラー件数に対してアラームを設定してください。

## 5. Guardrailsと文単位チェックの選択

| | Classic | Standard |
|---|---|---|
| 韓国語 | 非対応 | 対応 |
| 処理場所 | 呼び出し元のリージョン | クロスリージョンプロファイルが必要（別のAPACリージョンを使う場合あり） |

スコアは返信全体を対象としており、どの文が間違っているかは示しません。処理リージョンを制約する必要がある場合や、文ごとの理由が必要な場合は文単位チェックを使用してください。保守するプロンプトが不要で、応答が速く、クロスリージョン処理を許容できる場合はStandardを使用します。しきい値は自分のデータで調整してください。

| チェック | p50 | p95 | 1,000件あたり（計算値） |
|---|---:|---:|---:|
| Haikuチェック | 0.82秒 | 3.11秒 | 0.12米ドル |
| Opusチェック | 1.31秒 | 3.45秒 | 3.69米ドル |
| Standard | 0.40秒 | 0.47秒 | 0.23米ドル |

値はキャッシュがウォーム状態を保つことを前提としています。5分以内に呼び出しがない場合はキャッシュへの書き込み分だけが課金されるため、コストが高くなります。

## 6. 制限事項

合成アプリ1つと質問50件を対象としており、人による採点は行っていません（AIによる返信600件を回答キーのルールで採点し、そのうち120件のサンプルをClaudeで再チェックしました）。生成、チェック、レビューはいずれもClaudeが行ったため、共通する見落としがある可能性があります。長いマニュアル、誤ったマニュアル、チェックモデルを欺こうとする入力、実際の顧客からの質問は測定していません。入力攻撃のチェックについては[プロンプトインジェクションの検出](./10-prompt-injection-detection.md)を、実行の承認については[ツール呼び出しの制御](./11-agent-tool-call-authorization.md)を参照してください。

## 参考資料

- [AI返信を送信する前のグラウンディングチェック（韓国語）](https://blog.atomai.click/ai-reply-grounding-check/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-reply-grounding-check)
- [コンテキストグラウンディングチェック](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-contextual-grounding-check.html) · [構造化出力](https://docs.aws.amazon.com/bedrock/latest/userguide/structured-output.html) · [プロンプトキャッシュ](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html)

[クイズ](../quizzes/ai-ml/16-reply-grounding-check-quiz.md)
