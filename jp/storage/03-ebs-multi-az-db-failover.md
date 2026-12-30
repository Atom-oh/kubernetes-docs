# EBS Multi-AZ ボリュームを使用した EC2 上のセルフマネージドデータベースのフェイルオーバー

> **re:Invent 2026 シリーズ · 第19回**\
> **テスト環境**: ソウルリージョン（2a、2b）、`r8g.xlarge`、データボリューム gp3 300 GiB、6,000 IOPS、150 MB/s、MySQL 8.4.11、PostgreSQL 17.11\
> **ドキュメントの基準日**: 2026年12月4日\
> **最終更新日**: 2026年12月28日

[EBS Multi-AZ ボリューム](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-multi-az-volumes.html)は、ブロック書き込みを別の AZ に同期的にレプリケートします。このページでは、EC2 上の MySQL と PostgreSQL について、**S**（単一インスタンスとスナップショット）、**M**（Multi-AZ ボリュームとスタンバイインスタンス）、**R**（参考としてのデータベース同期レプリケーション）を比較します。RTO は、受領確認済みの書き込みの間に生じる最長の空白時間です。実際の AZ 障害は再現しておらず、EKS StatefulSet/CSI の構成は対象外です。

## 1. 仕組み

```mermaid
flowchart LR
    P[Primary EC2<br/>AZ a] --> V[(Multi-AZ volume<br/>active a / standby b)]
    W[Watchdog on standby] -->|FailoverVolumes| V
    V --> S[Standby EC2 AZ b:<br/>mount, crash recovery, DNS]
```

- **EBS 自体がフェイルオーバーするわけではありません。** `FailoverVolumes` を誰が、いつ呼び出すのかを構築する必要があります。
- スタンバイインスタンスには同じボリューム ID を事前にアタッチできますが、読み取りは `Remote I/O error` で失敗します。フェイルオーバー後、データベースは**クラッシュリカバリ**を実行して起動します。
- R では、非同期レプリケーションへの意図しない切り替わりを防ぐため、MySQL の `rpl_semi_sync_source_timeout` を実質的に無限（4294967295 ms）に設定しました。デフォルトの10秒では、データ損失ゼロを保証できません。

## 2. 計画外の障害（各3回実施、OS をシャットダウンせずにプライマリを停止）

| 構成 | MySQL RTO の中央値（範囲） | PostgreSQL |
|---|---|---|
| R: レプリカを昇格 | 9.3秒（9.3～9.3） | 10.4秒（9.3～10.4） |
| M: watchdog | 124.3秒（117.9～154.6） | 78.1秒（77.3～78.9） |
| M: EventBridge と Lambda（1回） | 117.1秒 | 74.4秒 |
| S: 同じインスタンスを再起動 | 142.2秒（129.0～188.8） | 89.7秒（87.0～95.0） |

S はスクリプトによって直ちに再起動されたため、RTO に障害検出時間は含まれません。どの構成でも受領確認済みの書き込みは失われませんでした（各回で処理中だったリクエストが1件あり、結果は不明です。台帳を確認してください）。M の RTO は、**固定の10秒強に、残っている redo/WAL に比例するクラッシュリカバリ時間を加えたもの**です。

| M のフェーズ（秒） | PostgreSQL | MySQL |
|---|---|---|
| 検出 / ボリュームのフェイルオーバーとスタンバイデバイスの読み取り可能化 | 2.7 / 2.4 | 2.8 / 2.5 |
| ファイルシステムジャーナル | 0.2 | 15.6 |
| Redo/WAL の再生 | 25.5 | 95.7 |
| リカバリ終了時のチェックポイント | 40.3 | — |
| DNS と再接続 | 6.9 | 7.7 |

- 残っていた redo は432～540 MB（MySQL）、WAL は2.0～2.2 GB（PostgreSQL）でした。`max_wal_size`、`checkpoint_timeout`、または `innodb_redo_log_capacity` を増やすと、M と S の最悪ケースも長くなります。最後のチェックポイントはボリュームの IOPS に制約されました。
- S では、`StartInstances` が `InsufficientInstanceCapacity` によって1回拒否されました。
- AZ を失った後、スナップショットから S を復元すると、**データは`CreateSnapshot` の呼び出し時点**の状態になりました。作成には16～32分かかり、その間の書き込みは失われました。AZ の喪失から書き込み再開まで194～275秒かかりました（PostgreSQL）。遅延読み込みは復元したボリュームを遅くします（[初期化レート](https://docs.aws.amazon.com/ebs/latest/userguide/initalize-volume.html)を設定できます）。

## 3. 定常状態のコスト

| fio（データベース停止中） | Single-AZ | Multi-AZ |
|---|---|---|
| 4 KiB 書き込み + fsync、QD1（1秒あたり） | 559 | 325（−42%） |
| 16 KiB 書き込み、QD16 IOPS | 6,100 | 6,091 |

AZ 間の ping は1.17 ms でした。S（Single-AZ）と比べた MySQL `oltp_write_only` の16スレッドでの TPS は、M が−25%、R が−11%（64スレッドでは M が−11%）でした。16スレッドでの PostgreSQL pgbench は、M が−7%、R が−38%でした（原因不明の逆転があったため、1スレッドの結果は除外）。**ご自身のワークロードで測定してください。**

ソウルの料金（2026年12月4日確認）：上記のボリュームは、Single-AZ が月額45.60米ドル、Multi-AZ が月額91.20米ドルです（[料金](https://aws.amazon.com/ebs/pricing/)）。[TRIM](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-trim.html) と Adaptive Volumes（gp3a、io2a）は Multi-AZ では利用できません。

## 4. 計画的な作業

Multi-AZ ボリュームをアタッチしたインスタンスのタイプは、`ModifyInstanceAttribute` では変更できません。ボリュームを別のスタンバイインスタンスに移動する際の書き込み停止時間：

| 操作 | M（移動） | S（インプレース） |
|---|---|---|
| タイプ変更（2回） | 13～26秒 | 28～47秒 |
| マイナーアップグレード（1回） | MySQL 30.5秒、PostgreSQL 18.8秒 | MySQL 19.6秒、PostgreSQL 4.8秒 |
| ロールバック（1回） | MySQL 20.5秒、PostgreSQL 16.5秒 | MySQL 16.7秒、PostgreSQL 7.9秒 |

M のアップグレード上の利点は速度ではなく、**手を加えていない元のインスタンスにロールバックできること**です（[MySQL のダウングレード](https://dev.mysql.com/doc/refman/8.4/en/downgrading.html)、[PostgreSQL のバージョン管理](https://www.postgresql.org/support/versioning/)。メジャーアップグレードには適用されません）。停止前に `CHECKPOINT`（PostgreSQL）または `innodb_max_dirty_pages_pct=0`（MySQL）でダーティページをフラッシュしてください。PostgreSQL では、シャットダウン時の67秒のチェックポイントが、1.6～10.7秒の停止時間になりました。

## 5. 検出とフェンシング

- **TCP チェックだけでは不十分です。** PostgreSQL はシャットダウン時のチェックポイント中もリッスンを続けますが、`57P03` で接続を拒否します。StartupMessage を送信して認証要求（`R`）を待つ方法では、検出時間が33秒から2.5秒に短縮されました。
- `Force` だけを指定した `StopInstances` は、引き続き正常な OS シャットダウンを試みます。障害を注入するには [`SkipOsShutdown`](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-stop-methods.html) を使用してください。
- watchdog は連続3回の失敗後、**別ホスト上の witness** に確認を求めます。本番環境では3つ目の AZ に配置してください。計画的な作業中は watchdog と Lambda の経路を無効にしてください。

```python
def maz_failover(ec2, instance_id, source_az, retry_s=60):
    # pin source_az to the primary's original AZ in configuration
    if source_az not in _active_azs(ec2, instance_id):
        return "already"
    end = time.monotonic() + retry_s
    while True:
        try:
            ec2.failover_volumes(InstanceId=instance_id, SourceActiveAvailabilityZone=source_az)
            return "done"
        except ClientError as e:
            code = e.response["Error"]["Code"]
            if code == "IncorrectState":
                return "already"
            if code != "FailoverNotReady":
                raise
            if time.monotonic() >= end:
                return "not_ready_timeout"
            time.sleep(1)
```

毎回 `DescribeVolumes` から `SourceActiveAvailabilityZone` を読み取ると、**すでにフェイルオーバーしたボリュームを元に戻してしまいます。** インスタンス ID を渡すと、アタッチされているすべての Multi-AZ ボリュームがクラッシュ整合性を保ってフェイルオーバーします。

- バックアップ経路：EC2 の状態変更イベント → Lambda → `FailoverVolumes` → SSM Run Command。また、状態チェックだけで検出される障害に備えて `StatusCheckFailed` アラームも接続してください（測定していません。こちらのほうが遅くなります）。

```json
{"source": ["aws.ec2"], "detail-type": ["EC2 Instance State-change Notification"],
 "detail": {"instance-id": ["<instance-id>"], "state": ["stopping", "stopped", "shutting-down"]}}
```

- 後続処理には `EBS Failover Notification`（`completed`/`stalled`）だけを使用してください。
- **フェンシング**：誤ったフェイルオーバーでは、旧プライマリの I/O は NVMe エラー（`sc 0x82`）で失敗し、データは分岐しませんでした。ただし、**接続は切断されません**。PostgreSQL のプローブは300秒待ちました。クライアントのクエリタイムアウトを設定し、旧データベースを停止してください。
- TTL が1秒の DNS レコードを `UPSERT` してください。クライアントが解決する前に新しい名前を作成してください（デフォルトの SOA ネガティブキャッシュは900秒です）。

スタンバイのロールには、タグ付けされたボリュームとインスタンスに対する `ec2:FailoverVolumes`、状態を読み取るための `ec2:DescribeVolumes`、およびレコード名に制限した `route53:ChangeResourceRecordSets` が必要です。

## 6. 冗長性の復旧

ホスト障害後、M は3.2～5.3秒で `in-sync` と `ready` を報告しました。R では、旧プライマリを同期接続に戻すのに MySQL で121～468秒、PostgreSQL（`pg_rewind`）で141～319秒かかりました。これは M とは異なる基準です。MySQL の `AFTER_SYNC` では不整合な GTID が残る場合があり、4回中2回で完全なクローンが必要になりました。`WAIT_FOR_EXECUTED_GTID_SET()` はタイムアウト時に **1 を返す**ため、昇格の前に戻り値を確認してください。適用遅延が R の RTO の下限になります（昇格に447秒かかった例もありました）。再参加の前に `rpl_semi_sync_source_enabled` を無効にしてください。

## 7. 選択の目安

| 状況 | 選択 |
|---|---|
| ホットスタンバイがすでにある、または RTO が1分未満 | R |
| レプリケーションなしの単一データベースで、AZ 喪失に耐える必要がある | M（AZ 障害は再現していません） |
| インスタンスタイプを頻繁に変更する | M |
| 主にマイナーアップグレードを行う | S で十分 |
| 書き込み負荷が高く、コミットレイテンシに敏感 | S |

## AZ 障害時の違い（ドキュメントに記載、再現せず）

- プライマリと同じ AZ に witness があると、フェイルオーバーが妨げられます。
- 旧 AZ が停止したままの場合、ボリュームは `out-of-sync` になり、通常は最大60秒間 I/O が一時停止することがあります。
- `ModifyVolume` でスタンバイ AZ を変更すると、最初から再コピーが行われます（最初の1 TiB では最大6時間）。その間、フェイルオーバーは `FailoverNotAllowed` になります。先にスタンバイインスタンスをデタッチするか、`ForceDetachStandby` を使用してください。

## 参考資料

- [元記事（韓国語）](https://blog.atomai.click/ebs-multi-az-db-failover/) · [フェイルオーバーコード、IAM、結果](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ebs-multi-az-db-failover)
- [EBS gp2/gp3 ベンチマーク](./01-ebs-gp2-gp3-benchmark.md) · [クイズ](../quizzes/storage/03-ebs-multi-az-db-failover-quiz.md)
