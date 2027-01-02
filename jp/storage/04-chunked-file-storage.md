# S3 と DynamoDB を使ったチャンク分割ファイルストレージ

> **re:Invent 2026 シリーズ · 第33回**\
> **テスト環境**: ソウルリージョン、`c8gn.2xlarge`、Python 3.9.25、boto3 1.42.97、NumPy 2.0.2、Amazon Linux 2023 (arm64)、専用に作成したサンプル（Lore の再現ではありません）\
> **測定日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

ファイルを、コンテンツアドレス方式のチャンクと**マニフェスト**（チャンクの一覧）に分割します。編集後は変更されたチャンクだけをアップロードし、コピーではマニフェストを指す名前を追加するだけです。

```mermaid
flowchart LR
  F[File] -->|content-defined chunking| C[Chunk: S3 key = SHA-256]
  C --> M[Manifest in S3]
  N[DynamoDB: name → root hash] --> M
```

## 1. チャンク境界

固定サイズでは、先頭に1バイト挿入するだけで、それ以降のすべてのチャンクが変わります。直近32バイトの gear hash が小さくなった位置で切る方式（FastCDC 方式）なら、境界がコンテンツに沿って決まります。

```python
h = (h << 1) + GEAR[b]   # 32-bit
if h < limit:
    cut_here()
```

目標サイズ64KiB、最小サイズ16KiB、最大サイズ256KiBの場合、実際の平均は73.3KiBでした（1GiB = 14,296チャンク）。同じ1バイト値が長く続く場合は、最大サイズでのみ区切られます。長さが変わらないファイルなら、固定サイズで問題ありません。

## 2. 再アップロード（1GiBのファイル、1KiBの変更、3回の中央値）

| 変更 | オブジェクト全体 | 固定サイズ | コンテンツ定義方式 |
|---|---|---|---|
| 先頭に挿入 | 1.0GiB | 1.0GiB | 180KiB |
| 中央に挿入 | 1.0GiB | 591MiB | 193KiB |
| 中央を上書き | 1.0GiB | 128KiB | 156KiB |

- 送信量は減りますが、境界を見つけるために**ファイル全体を読み込みます**。高速なサーバーでは、中央への挿入にかかる時間はどちらの方式でも1.7秒でした。100Mbpsの回線では、転送だけで0.02秒に対して86秒かかる計算です（境界検索とハッシュ計算を除く）。
- マニフェストもチャンク分割してください。1GiBのチャンク一覧は503KiBです。中央への挿入では、新しいチャンクを含む合計送信量は、マニフェスト全体を使う場合587KiB、チャンク分割した場合151KiBです（計算による20回の実行の中央値）。
- S3 の `UploadPartCopy` でも5MiBだけ送信できますが、編集位置を把握している必要があり、所要時間は10.3秒でした。

## 3. 名前のコピーと並行処理

`TransactWriteItems` は、ソースの root を確認しながら新しい名前を書き込みます。1TiBのコピーは0.02秒でした。一方、128MiBのパートを使い、並行度256で行ったS3オブジェクトのコピーには1分2秒かかりました。

```python
self.write(("ConditionCheck", {"Key": {"name": {"S": name}}, "ConditionExpression": "root = :root",
                               "ExpressionAttributeValues": {":root": {"B": ref["root"]}}}),
           ("Put", {"Item": self.item(new, ref), "ConditionExpression": "attribute_not_exists(#n)",
                    "ExpressionAttributeNames": {"#n": "name"}}))
```

チャンクのアップロードでは `IfNoneMatch="*"` と `ChecksumSHA256` を使います。条件付き書き込みで防げるのは**重複保存であり、重複転送ではありません**。412応答にも料金が発生します。`TransactionConflict` はバックオフを入れて再試行し、`ConditionalCheckFailed` は再試行しないでください。

既存の名前を置き換える場合も、`root = :old` 条件が必要です。テストでは、10個の同時書き込みのうち毎回ちょうど1つが成功しました。これはアップロードが重複して進行するのを防ぐだけで、以前取得したファイルで同僚の変更を上書きすることは防げません。

## 4. 削除とガベージコレクション

- ソースと一緒にチャンクを削除すると、コピーが `NoSuchKey` で失敗します。`rm` は名前だけを削除し、`gc` は**どの名前からも到達できないチャンクだけ**を削除します。
- アップロード中に `gc` を実行すると、まだ名前のない新しいチャンクが削除されます。相互排他のため、ゲート項目1つに条件を設定してください。

```python
self.gate("ADD pushers :me", "attribute_not_exists(gc)", **{":me": me})          # push
self.gate("SET gc = :t", "attribute_not_exists(gc) AND attribute_not_exists(pushers)")  # gc (values omitted)
```

アップロードが絶えず行われるサービスでは、これに加えて「マークしてから遅延削除」する必要があります。マルチテナントサービスでは、ハッシュだけで別のテナントのチャンクを取得したり、存在を探ったりできないよう、アクセスを分離する必要があります（このサンプルでは未対応）。

## 5. コストとメリットがなくなる場合

64KiBのチャンクで1GiBをアップロードする最初のPUT料金は6.4セントで、約2.6か月分のストレージ料金に相当します。読み込みには25.0秒かかりました（単一オブジェクトの場合は2.1秒）。CPUを1つに制限したこのサンプルでは、毎秒わずか500～600件のリクエストしか処理できず、1MiBのチャンクでは3.2秒かかりました。一部のストレージクラスでは、128KB未満のオブジェクトも128KBとして課金されます。すべての料金は計算値であり、請求書から取得したものではありません。

| ファイル（1KiBの挿入など） | 再アップロードされる割合 |
|---|---:|
| 非圧縮ログ | 0.04% |
| Gzip 圧縮後にチャンク分割（圧縮済みファイルの10%の位置に挿入した場合の割合） | 90% |
| 暗号化後にチャンク分割 | 100% |
| Linux カーネルのパッチリリース `tar` | 65% |

**先にチャンク分割し、チャンクごとに圧縮してください**。クライアント側の暗号化ではメリットがなくなります（S3 のサーバー側暗号化ではなくなりません）。変更箇所が散在する場合（1GiBのファイル内の1,000か所）、64KiBのチャンクでは7.6%、1MiBのチャンクでは69%が再アップロードされます。まず、自分のファイルの2つのバージョンで測定してください。

```bash
python3 measure_diff.py tar yesterday.pak today.pak
```

`pip install boto3 numpy` を実行してから、[scripts フォルダー](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/chunked-file-copy/scripts)で実行してください。`tar` は、任意の形式の2つのファイルを比較するためのサブコマンド名にすぎません。出力の `chunk_bytes` ÷ `size` が、再アップロードされる割合です。

## 6. 制限事項

Lore との性能比較はなく、実際のゲームファイルも使っていません。また、異なるチャンクが1TiBあるデータセットの読み込みや `gc`、他のリージョンでのテストも行っていません。このサンプルはファイル全体をメモリに読み込むため、実験用です。

## 参考資料

- [再アップロードせずに大きなファイルを編集・コピーする（韓国語）](https://blog.atomai.click/chunked-file-copy/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/chunked-file-copy)
- [S3 の条件付き書き込み](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html) · [DynamoDB のトランザクション](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html)
- [Lore](https://github.com/EpicGames/lore) · [FastCDC](https://www.usenix.org/conference/atc16/technical-sessions/presentation/xia)

[クイズ](../quizzes/storage/04-chunked-file-storage-quiz.md)
