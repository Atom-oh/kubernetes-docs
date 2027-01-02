# Aurora PostgreSQL のフェイルオーバー後のバッファキャッシュとクラスターキャッシュの管理

> **re:Invent 2026 シリーズ · 第22回**\
> **テスト環境**: ソウルリージョン、Aurora PostgreSQL 17.9、同一 AZ 内の `db.r8g.large` ライターとリーダー、約 8 GB の orders テーブル、オープンループ 3,000 req/s（読み取り 95%）\
> **測定日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

ライターとリーダーはストレージを共有しますが、**バッファキャッシュは共有しません**。フェイルオーバー直後、新しいライターのキャッシュがコールド状態で読み取りがストレージに向かっていても、書き込みは成功する場合があります。そのため、ドリルでは**書き込み停止時間**と**レイテンシが回復するまでの時間**を分けて測定する必要があります。実際の障害と AZ 間フェイルオーバーはテストしていません。

Aurora MySQL については、[Aurora MySQL の手動・自動フェイルオーバー、ライターエンドポイントへの再接続、Multi-AZ で保護される内容](https://blog.atomai.click/aurora-mysql-failover/)（韓国語）を参照してください。

## 1. クラスターキャッシュ管理（CCM）の仕組み

```mermaid
sequenceDiagram
    participant W as Writer
    participant D as Designated reader
    D->>W: summary of held pages (Bloom filter)
    W->>D: addresses of frequently used pages (by usage count)
    D->>D: reads them from storage
```

[CCM](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/AuroraPostgreSQL.cluster-cache-mgmt.html) は、将来ライターになるインスタンス 1 台のキャッシュをウォーム状態に保ちます。ドキュメントに記載されている条件は、ライターの昇格ティアが 0、**ティア 0 のリーダーがちょうど 1 台**、そして同じインスタンスクラスとサイズであることです。まず Aurora Global Database の制約を確認してください。

```bash
aws rds modify-db-cluster-parameter-group --db-cluster-parameter-group-name my-cluster-params \
  --parameters ParameterName=apg_ccm_enabled,ParameterValue=1,ApplyMethod=immediate
for i in my-db-1 my-db-2; do
  aws rds modify-db-instance --db-instance-identifier $i --promotion-tier 0 --apply-immediately
done
```

## 2. 結果（各 6 回の実行の中央値）

| | CCM 無効 | CCM 有効 |
|---|---|---|
| 書き込み停止時間 | 0.5 s | 0.7 s |
| p50 の回復（ベースラインは約 0.4 ms） | 118 s（110–127） | 3.0 s（2.5–3.5） |
| テーブルのヒット率の回復 | 210 s | 即時 |
| コマンド実行後の失敗リクエスト数 | 11,018 | 2,863 |

- CCM が無効の場合、最初の 10 秒間はテーブルのヒット率が 8%、p50 が 1,017 ms でした（1 秒を超えて待機したリクエストは失敗としてカウントし、除外）。データベース全体のヒット率は 73% だったため、**テーブルごとに**監視してください（`pg_statio_user_tables`）。
- クエリあたり 8 ページの場合、すべてのページがヒットする確率は h⁸ なので、p50 の達成には h ≈ 91.7% が必要です。これは、回復時に測定された 91–94% と一致します。
- 条件は CCM に有利でした（データがキャッシュに収まり、ページが頻繁に使われるものとして準備されていた）。

## 3. 有効にしてもウォームアップされない場合

リーダーの `shared_buffers` がライターより 0.1–0.15% 小さい場合、7 回中 6 回でウォームアップに失敗し、`aurora_ccm_status()` から算出したウォームアップ率が**100**%と表示されることもありました。リーダーを直接確認してください。

```sql
SHOW shared_buffers;  -- compare writer and reader
SELECT c.relname, count(*) AS pages,
       round(100.0 * count(*) / greatest(c.relpages, 1), 1) AS percent_of_table
FROM pg_buffercache b JOIN pg_class c ON b.relfilenode = pg_relation_filenode(c.oid)
 AND b.reldatabase = (SELECT oid FROM pg_database WHERE datname = current_database())
WHERE c.relkind IN ('r','i','m')
GROUP BY c.relname, c.relpages ORDER BY pages DESC LIMIT 10;
```

リーダーは読み取り専用なので、まずライターで `CREATE EXTENSION pg_buffercache` を一度実行してください。このクエリはキャッシュ全体をスキャンするため、負荷の低い時間帯に実行してください。CCM が無効の場合、`aurora_ccm_status()` はエラーを返します。監視ではこのエラーを 0 として扱わないでください。

## 4. 他の負荷も処理するリーダー

| フェイルオーバー前のリーダー（3,000 req/s） | CCM 無効、同じテーブル（3 回） | CCM 有効、別のテーブル（4 回） |
|---|---|---|
| 保持されていた Orders ページ | 97% | 73% |
| p50 の回復 | 3.6 s | 116 s |
| 失敗リクエスト数 | 1,450 | 4,276 |

同じテーブルを処理するリーダーは、CCM がなくてもすでにウォーム状態でした。別のテーブルを読み取る場合（合計 16 GB、キャッシュは約 10 GB）には、CCM によって回復時間が短くなる効果はわずかでした（別のテーブルを使った CCM 無効の条件は測定していないため、CCM の寄与は不明です）。ドキュメントでは、指定リーダーに負荷をかけないよう推奨しています。

## 5. 回復時間の推定

ライターで、`heap_blks_hit + heap_blks_read` の増加率 r（ページ/秒）と、頻繁に読み取られるページ数 N を取得します。

- ヒット率 99% まで ≈ 4.6 × N ÷ r（95% なら 3.0）。このケースでは、計算値は 207 s、実測値は 210 s でした。
- p50 まで ≈ ln(1 ÷ (1 − 0.5^(1/k))) × N ÷ r（クエリあたり k ページ）。k=8 の場合、計算値は 112 s、実測値は 118 s でした。

一様アクセスのワークロード 1 つでのみ検証しました。一部がウォーム状態のリーダーには当てはまりませんでした（計算値 53 s、実測値 116 s）。

## 6. 判断とドリル

- 専用のスタンバイリーダーをすでに用意している場合、CCM を有効にするのは十分に妥当です。追加コストは月額約 316 米ドルです（`db.r8g.large`、I/O 最適化、2026年12月26日時点の価格）。Aurora Standard では、リーダーのウォームアップ読み取りに料金がかかります（[料金](https://aws.amazon.com/rds/aurora/pricing/)）。
- テスト環境で `aws rds failover-db-cluster` を実行し、書き込みの成功、p50、失敗リクエスト数、テーブルのヒット率を同時に記録してください。クラスターエンドポイントは直接接続より遅れることがありました（12 回中 7 回で 0.1 s 以上）。
- CCM は Aurora PostgreSQL の機能であり、Aurora MySQL のフェイルオーバーには適用されません。

## 制限事項

単一 AZ、`db.r8g.large`、キャッシュに収まるデータ、一様アクセス、64 接続での検証です。複数のリーダー、キャッシュより大きなデータ、実際の障害、その他のエンジンバージョンはテストしていません。

## 参考資料

- [元記事（韓国語）](https://blog.atomai.click/aurora-failover-cold-cache/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/aurora-cold-cache)
- [CCM の推奨事項](https://docs.aws.amazon.com/prescriptive-guidance/latest/ccm-and-qpm-aurora-postgresql/cluster-cache-management.html) · [pg_buffercache](https://www.postgresql.org/docs/17/pgbuffercache.html)
- [クイズ](../quizzes/database/03-aurora-failover-cold-cache-quiz.md)
