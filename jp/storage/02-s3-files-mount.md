# Amazon S3 Files マウント: 同期タイミング、読み取りパス、同時書き込み、コスト

> **re:Invent 2026 シリーズ · 第17部・第18部**\
> **テスト環境**: ソウルリージョン、EC2 `m7g.xlarge` (Amazon Linux 2023 arm64、カーネル 6.18、amazon-efs-utils 4.0.2)、Lambda Python 3.13 (arm64)\
> **測定日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

[S3 Files](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-s3-files/) ([Lambda サポート](https://aws.amazon.com/about-aws/whats-new/2026/04/aws-lambda-amazon-s3/)) は、S3 バケットをファイルシステムとしてマウントします。バケットが信頼できる唯一の情報源であり、**高パフォーマンスストレージ**層には、最近使われたファイルのコピーと、まだエクスポートされていない変更が保持されます。ここでは EKS との統合は扱いません。

## 1. 構成

```mermaid
flowchart LR
    P[Program] --> K[Linux NFS 4.2 client<br/>127.0.0.1] --> E[efs-proxy<br/>TLS and IAM] --> H[High-performance storage]
    E --> S[(S3 bucket)]
    H <-->|sync| S
```

```bash
mount -t s3files fs-0123456789abcdef0:/ /mnt/s3files
echo "demo" > /mnt/s3files/demo/memo.txt     # appears as an S3 object after about a minute
```

[mount](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-mounting.html) は `hard` なので、接続が失われると `read()` は失敗するのではなく**ハング**します ([nfs(5)](https://man7.org/linux/man-pages/man5/nfs.5.html))。アプリケーションでタイムアウトを設定してください。暗号化と IAM 認証を無効にすることはできません。

## 2. 読み取りパス

1. 変更後、まだエクスポートされていないファイルは、サイズにかかわらずファイルシステムから読み取られます。
2. 高パフォーマンスストレージにないファイルは、S3 から読み取られます。
3. ファイルが存在していても、**1 MiB 以上の単一の読み取りリクエストは S3 に送られます** ([パフォーマンス](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-performance.html))。

デフォルトでは、128 KiB 未満のファイルはディレクトリに初めてアクセスしたときにインポートされます。

```yaml
ImportDataRules:
  - {Prefix: "", Trigger: ON_DIRECTORY_FIRST_ACCESS, SizeLessThan: 131072}
  - {Prefix: "tuned/", Trigger: ON_DIRECTORY_FIRST_ACCESS, SizeLessThan: 209715200}
ExpirationDataRules: [{DaysAfterLastAccess: 1}]   # default 30 days
```

| 読み取り (キャッシュを破棄して測定した中央値。4 KiB のランダム行は100回、それ以外は20回) | フォルダー | S3 から直接 |
|---|---|---|
| 64 KiB 初回 / 2回目 | 218 ms / 12.5 ms | 28 ms |
| 1 MiB 2回目 | 84 ms | 36 ms |
| 100 MiB 2回目 | 387 ms | 1,054 ms (単一)、335 ms (10並列) |
| 100 MiB 中のランダムな 4 KiB (デフォルト / 調整後) | 25 ms / 3.8 ms | 29 ms |

- 初回の 64 KiB 読み取りが遅いのは、ディレクトリ内の小さなファイルがインポートされるためです。`ls` の後は 12.5 ms です。
- 1 MiB 前後の単一ファイルは、フォルダー経由の方が遅くなることがあります。128 KiB から 1 MiB の範囲では 1,000,000 バイトのみ測定したため、実際のファイルでテストしてください。
- `echo 3 > /proc/sys/vm/drop_caches` を実行しない場合、ページキャッシュが測定されます (100 MiB は 9 ms)。

## 3. 可視化までの遅延

| パス | 観測結果 |
|---|---|
| フォルダーから S3 | 60秒間アイドル状態が続いた**後に**エクスポート。16 KiB の S3 反映まで 61.2–66.0秒 |
| 既存ファイルの編集から別サーバーのフォルダー | 2–26 ms |
| S3 からフォルダー | 通常 1–2秒 |
| 名前を指定して `ls`/`stat` した後、S3 からフォルダー | **最大 60.1秒** |

- 50秒ごとに書き換えられるファイルは、5分間 S3 に反映されませんでした ([同期](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-synchronization.html))。追記型ログは新しいファイルにローテーションしてください。
- NFS クライアントは、「その名前は存在しない」という結果もディレクトリ属性の有効期限が切れるまでキャッシュします (30–60秒)。`os.path.exists()` ではなく、ディレクトリの一覧表示で存在を確認してください。

```python
while "result.txt" not in os.listdir(folder):
    time.sleep(1)
```

`noac,lookupcache=none` を指定した場合は 0.9–1.5秒でしたが、リクエスト数は増えます (`noac` を指定すると書き込みは同期的になります)。

- 初回エクスポートと恒久的な失敗は、拡張属性で確認できます (自動再試行される失敗は表示されません)。

```bash
getfattr --only-values -n "user.s3files.status;$(date -u +%s)" memo.txt
```

CloudWatch の [`PendingExports`, `ExportAge`, `ExportFailures`, `LostAndFoundFiles`](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-monitoring-cloudwatch.html) を監視してください。フォルダー名の変更は、S3 ではオブジェクトごとのコピーと削除になるため、マーカーファイルで S3 のコンシューマーに通知してください (提案であり、測定はしていません)。

## 4. 同時書き込み

**ロックがない場合、2台のサーバーが1つのファイルを変更し、最初のバージョンがエクスポート前 (約1分) に上書きされると、そのバージョンは復元できません**。バージョンにも `lost+found` にも残りません。

| ケース (各10回実行。カウンターテストは5セット) | 結果 |
|---|---|
| フォルダーで未エクスポートの変更 + S3 での変更 | S3 側が優先される。フォルダーのバージョンは `.s3files-lost+found-*` に移動する (エクスポートされず、ストレージ料金が発生) |
| 2台のサーバーが2秒差で保存 | 後のバージョンだけが残り、前のバージョンは残らない |
| 100までカウント (2台のサーバー x 50、5セット) | ロックなしでは 32–52、`flock` では 100 |

```python
with open("count.txt.lock", "w") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    n = int(open("count.txt").read())
    with open("count.txt", "w") as f:      # closed before the lock is released
        f.write(str(n + 1))
```

NFS の close-to-open の動作により、**ロックを解除する前にファイルを閉じ、ロック取得後にファイルを開いてください**。また、専用のロックファイルを使ってください。`flock` は助言的ロックであり、S3 に直接書き込むライターは止められないため、[各パスにつきライターを1つにしてください](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-best-practices.html)。

## 5. Lambda

1 GiB のファイル、1,769 MB:

| 方法 | 全体の読み取り |
|---|---|
| フォルダー、逐次 | 31.4 s |
| フォルダー、`os.pread` で8並列 | 14.3 s |
| S3 から直接 | 14.5 s |
| `/tmp` にダウンロード | 15.2 s |

1 GiB のうち 1 MiB を読む場合は、フォルダーからの部分読み取り (0.09 s) または S3 の範囲 GET (0.10 s) の方が、ダウンロード (13.1 s) より高速です。512 MB では並列読み取りと直接読み取りはほぼ同じで、逐次読み取りは 96 s に達しました。

```python
import os
from concurrent.futures import ThreadPoolExecutor

MIB = 1 << 20
fd = os.open(path, os.O_RDONLY)
def piece(at):
    n = 0
    while n < 8 * MIB and (b := os.pread(fd, MIB, at + n)):
        n += len(b)
    return n

with ThreadPoolExecutor(8) as ex:
    total = sum(ex.map(piece, range(0, os.fstat(fd).st_size, 8 * MIB)))
```

**`s3:ListBucket` を付与してください。** [Lambda ドキュメントの例](https://docs.aws.amazon.com/lambda/latest/dg/configuration-filesystem-s3files.html)のように `GetObject`/`GetObjectVersion` だけを付与した場合、読み取り自体は動作しますが、マウントヘルパーのプローブは 403 を受け取り、S3 からの直接読み取りが無効になっているように見えました。同じテストで S3 Files の読み取り料金は約 0.2 USD から 30 USD に増加しました (1,000回実行あたり)。512 MB 未満の関数では `DirectS3Read` を `ENABLED` にする必要があります (未測定)。大きなファイルのみを読む場合、CloudWatch の `DataReadBytes` がほぼ 0 であることを確認してください。

## 6. コスト

[最低課金単位](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-metering.html): 読み取りまたは書き込みあたり 32 KiB、メタデータ 4 KiB、ファイルあたりのストレージ 10 KiB。そのため、4 KiB のファイルは読み取りと書き込みで8倍、ストレージで2.5倍の課金対象になります。ソウルの料金で**算出**しました (請求書は確認していません)。

| 4 KiB x 100万 | S3 Files | S3 から直接 |
|---|---|---|
| S3 からの初回インポート | 2.75 USD | 該当なし |
| インポート後の読み取り1回 | 1.14 USD | 0.35 USD |
| 書き込み1回 (エクスポートを含む) | 8.05 USD | 4.50 USD |
| 月あたりのストレージ | S3 + 3.15 USD | 0.10 USD |

1 MiB 以上の読み取りでは、S3 Files のデータ読み取り料金は発生しませんでした (S3 GET と 4 KiB のメタデータ料金は発生)。

## 7. 選択肢

| 選択肢 | 適しているケース | 適していないケース |
|---|---|---|
| S3 Files | 複数のサーバーから S3 のファイルをフォルダーとして読み書きする。エクスポートに1分かかっても問題ない | 保存直後に S3 から読み取る必要がある場合。同じファイルを両側から編集する場合 |
| S3 API | S3 への変更をすぐに参照できる ([整合性](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html#ConsistencyModel)) | パスだけを扱うプログラム |
| [Mountpoint for S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mountpoint.html) (未測定) | 読み取り負荷が高い場合、新しいファイルを書き込む場合 | ファイルの編集、ロック |
| [EFS](https://docs.aws.amazon.com/efs/latest/ug/whatisefs.html) (未測定) | S3 を使わずに共有ファイルを編集する場合 | S3 経由でもデータを利用する必要がある場合 |

マウントターゲットのセキュリティグループでは、コンピューティングのセキュリティグループからのポート 2049 のみを許可してください。

## 制限事項

`lookupcache=pos`、実際の請求額、数百万個のファイルがあるディレクトリ、数十台のホストによる同時アクセス、新しいファイルが他のサーバーから見えるまでの時間、5分を超える継続的な書き込みは検証していません。

## 参考資料

- [元記事 (韓国語)](https://blog.atomai.click/s3-files-mount/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/s3-files-mount)
- [IAM の前提条件](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-prereq-policies.html) · [STG303](https://youtu.be/xH2zxbHAUxw)
- [クイズ](../quizzes/storage/02-s3-files-mount-quiz.md)
