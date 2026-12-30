# Lambda Web Functions の同時実行、グローバル状態、コストに関するクイズ

1. 環境ごとの上限64とは何を意味しますか？
   - A) 上限値。実際の上限はLambdaが設定する
   - B) 常に64を使用する
   - C) 最低64
   - D) 環境数の上限

<details>
<summary>答えを表示</summary>

**答え: A) 上限値。実際の上限はLambdaが設定する**

**解説:**
新しい関数では、動的な上限値は低く始まります。

</details>

2. テスト中、グローバル変数のバグが隠れていたのはどのような場合ですか？
   - A) CPU使用率が高い場合
   - B) 多数の稼働中の環境にリクエストが分散していた場合
   - C) 環境が1つの場合
   - D) awaitを使った場合

<details>
<summary>答えを表示</summary>

**答え: B) 多数の稼働中の環境にリクエストが分散していた場合**

**解説:**
200件のリクエストの直後に、40人のユーザーのリクエストが40個の環境に分散していました。

</details>

3. リクエストの処理が終わった後に課金されるのは何ですか？
   - A) リクエスト料金
   - B) 何もない
   - C) 環境がなくなるまでのメモリ
   - D) CPU時間

<details>
<summary>答えを表示</summary>

**答え: C) 環境がなくなるまでのメモリ**

**解説:**
メモリは環境の存続期間中、課金されます。

</details>

4. `lambda-web-error-type` ヘッダーのない503とは何ですか？
   - A) 設定エラー。再試行してはいけない
   - B) 認証失敗
   - C) 削除された関数
   - D) Lambdaによる負荷遮断。バックオフして再試行する

<details>
<summary>答えを表示</summary>

**答え: D) Lambdaによる負荷遮断。バックオフして再試行する**

**解説:**
ドキュメントに記載されています。

</details>

5. エンドポイントはどのように認証すべきですか？
   - A) CloudFront OACとディストリビューションARN条件を使用するIamAuth
   - B) ApplicationManaged
   - C) 認証なし
   - D) IP許可リストのみ

<details>
<summary>答えを表示</summary>

**答え: A) CloudFront OACとディストリビューションARN条件を使用するIamAuth**

**解説:**
パブリックエンドポイントを作成しないでください。

</details>

[ドキュメントに戻る](../../serverless/01-lambda-web-functions-concurrency.md)
