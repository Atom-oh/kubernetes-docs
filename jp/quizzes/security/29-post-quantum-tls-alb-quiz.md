# ALB と AWS API におけるポスト量子 TLS の検証クイズ

1. CLI で HTTPS リスナーを作成する際、ポリシーを指定しなかった場合のデフォルトのポリシーは？
   - A) ELBSecurityPolicy-2016-08
   - B) TLS13-1-2-Res-PQ-2025-09
   - C) TLS13-1-3-PQ
   - D) 作成に失敗する

<details>
<summary>回答を表示</summary>

**回答: A) ELBSecurityPolicy-2016-08**

**説明:**
TLS 1.3 に対応していないため、PQ にも対応していません。

</details>

2. PQ ポリシーが有効な場合、従来型のクライアントはどうなる？
   - A) TLS エラーが発生する
   - B) 従来型の方式で接続できる
   - C) すべて拒否される
   - D) PQ に対応するようになる

<details>
<summary>回答を表示</summary>

**回答: B) 従来型の方式で接続できる**

**説明:**
PQ ポリシーは PQ を強制しません（TLS 1.3 のみのポリシーでは、TLS 1.2 のクライアントは拒否されます）。

</details>

3. ALB からターゲットへのポリシーはどのように決まる？
   - A) リスナーごとに個別に決まる
   - B) クライアントが選択する
   - C) リスナーのポリシーに基づいてロードバランサーごとに決まる
   - D) ターゲットグループごとに設定する

<details>
<summary>回答を表示</summary>

**回答: C) リスナーのポリシーに基づいてロードバランサーごとに決まる**

**説明:**
PQ リスナーが1つでもあれば、バックエンドにも PQ ポリシーが適用されます。

</details>

4. AL2023 の OpenSSL 3.5.8 がデフォルトで PQ を提供しないのはなぜ？
   - A) バージョンが古すぎる
   - B) ALB が拒否する
   - C) TLS 1.3 に対応していない
   - D) システムの暗号化ポリシーに ML-KEM が含まれていない

<details>
<summary>回答を表示</summary>

**回答: D) システムの暗号化ポリシーに ML-KEM が含まれていない**

**説明:**
`DEFAULT:PQ` を適用してください。

</details>

5. PQ がネゴシエートされたことを適切に証明するものは？
   - A) ALB 接続ログの鍵交換フィールド、または CloudTrail の keyExchange
   - B) TLSv1.3 が表示されていること
   - C) 暗号スイート名
   - D) HTTP 200

<details>
<summary>回答を表示</summary>

**回答: A) ALB 接続ログの鍵交換フィールド、または CloudTrail の keyExchange**

**説明:**
TLS 1.3 の暗号スイート名には鍵交換方式が含まれません。

</details>

[ドキュメントに戻る](../../security/29-post-quantum-tls-alb.md)
