# 測定に基づく CPU ターゲット追跡しきい値の設定に関するクイズ

1. CPU ターゲットを決める要因は何ですか？
   - A) インスタンスの料金のみ
   - B) vCPU 数のみ
   - C) メモリサイズ
   - D) レイテンシの上限、新しい容量が利用可能になるまでの時間、成長率

<details>
<summary>回答を表示</summary>

**回答: D) レイテンシの上限、新しい容量が利用可能になるまでの時間、成長率**

**解説:**
同じサーバーでも、CPU 使用率は49～80%の範囲でした。

</details>

2. Intel m7i の vCPU とは何ですか？
   - A) SMT スレッド
   - B) 物理コア
   - C) ソケット
   - D) NUMA ノード

<details>
<summary>回答を表示</summary>

**回答: A) SMT スレッド**

**解説:**
Graviton の vCPU は物理コアです。

</details>

3. 1分間隔のメトリクスでは、待ち時間の大部分を占めたのは何ですか？
   - A) アプリケーションのビルド
   - B) 検知（アラーム）時間
   - C) インスタンスの起動
   - D) DNS

<details>
<summary>回答を表示</summary>

**回答: B) 検知（アラーム）時間**

**解説:**
アラーム発生から最初の応答までに12～20秒かかりました。

</details>

4. アラームが INSUFFICIENT_DATA のままになった原因は何ですか？
   - A) 空のグループ
   - B) 詳細モニタリングのコスト
   - C) OpenTelemetry のメトリクス名の選択
   - D) 低い TargetValue

<details>
<summary>回答を表示</summary>

**回答: C) OpenTelemetry のメトリクス名の選択**

**解説:**
アラームの状態を確認してください。

</details>

5. 負荷生成器で、ほかに何を検証する必要がありますか？
   - A) 平均応答サイズ
   - B) TLS のバージョン
   - C) リージョン数
   - D) リクエストがスケジュールどおりに送信されたかどうか

<details>
<summary>回答を表示</summary>

**回答: D) リクエストがスケジュールどおりに送信されたかどうか**

**解説:**
CPU の余力だけでは不十分でした。

</details>

[ドキュメントに戻る](../../autoscaling/04-cpu-target-tracking-threshold.md)
