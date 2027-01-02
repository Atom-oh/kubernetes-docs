# Lambda Managed Instances の損益分岐点に関するクイズ

1. 損益分岐点の計算には、どの数値を使うべきですか？
   - A) ピーク時のメモリ使用量のみ
   - B) 平均同時実行数
   - C) スロット使用率のみ
   - D) 関数の数

<details>
<summary>回答を表示</summary>

**回答: B) 平均同時実行数**

**解説:**
1秒あたりの呼び出し回数に実行時間を掛けます。

</details>

2. 512 MB の関数を移行すると、どうなりますか？
   - A) 何も変わらない
   - B) 管理料金はかからない
   - C) 最低 2 GB のため、損益分岐点が遠のく
   - D) コストが4分の1になる

<details>
<summary>回答を表示</summary>

**回答: C) 最低 2 GB のため、損益分岐点が遠のく**

**解説:**
約15.9の同時実行が必要でした。

</details>

3. CPU バウンドの関数では、最初に何が不足しましたか？
   - A) スロット
   - B) ディスク
   - C) IPアドレス
   - D) CPU

<details>
<summary>回答を表示</summary>

**回答: D) CPU**

**解説:**
ハンドラーの使用率が34%のときに429が発生しました。

</details>

4. どのエラーの場合にフォールバックすべきですか？
   - A) 429 (TooManyRequestsException) のみ
   - B) すべてのエラー
   - C) タイムアウト
   - D) 権限エラー

<details>
<summary>回答を表示</summary>

**回答: A) 429 (TooManyRequestsException) のみ**

**解説:**
その他のエラーは、すでに実行されている可能性があります。

</details>

5. リクエストが同じ環境を共有する場合、リクエストの状態を安全に保持できるのはどこですか？
   - A) モジュールレベルの現在のユーザー
   - B) ハンドラー内のローカル変数
   - C) グローバル変数
   - D) 固定名の `/tmp` ファイル

<details>
<summary>回答を表示</summary>

**回答: B) ハンドラー内のローカル変数**

**解説:**
`await` の時点で、ほかのリクエストが割り込むことがあります。

</details>

[ドキュメントに戻る](../../serverless/02-lambda-managed-instances-break-even.md)
