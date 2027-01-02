# ConfigMap ボリュームの更新とファイル参照の原則

> **サポート対象バージョン**: Kubernetes v1.37（ソースコードおよびラボの基準）、Linux ノード\
> **最終更新日**: 2026年12月22日

ConfigMap を変更してしばらく待ち、コンテナ内で `cat /config/log_level` を実行します。新しい値が表示されます。それなのに、同じコンテナ内で動いているプロセスは、古い値を読み続けています。**パスは同じなのに、なぜ値が異なるのでしょうか？**

簡単に言うと、両者は**別のファイル**を読んでいます。`cat` はたった今パスをたどって新しいファイルを開きました。プロセスが保持しているのは、以前に開いた古いファイルです。このドキュメントでは、パス、inode、ファイルディスクリプター（fd）の観点から、これがどのように起きるのかを説明します。

## まず必要な知識

| 概念 | このドキュメントで必要な知識 | 詳細 |
|---|---|---|
| ファイルディスクリプター | プロセスが開いたファイルを参照する番号 | [cat がファイルを読み込むときにカーネルが行うこと](./00-cat-system-calls.md) |
| マウント名前空間 | コンテナごとに、同じパスでも異なるファイルシステムを使える | [コンテナを支えるカーネル機能](./01-container-primitives.md) |
| Pod とボリューム | ボリュームはコンテナ内のパスにマウントされる | [ストレージ](../core/04-storage.md) |
| ConfigMap の利用 | 環境変数、ボリューム、または `subPath` として注入される | [設定](../core/05-configuration-secrets.md) |

inode とシンボリックリンクについては、次のセクションで説明します。

## 1. パスは道順、inode はファイル

ファイルの内容、権限、サイズは、ファイルシステムが番号で識別する**inode**に属します。ディレクトリは「名前 → inode 番号」のエントリーの一覧です。つまり、名前とファイルは別のものです。名前を削除したり、別のファイルに結び付けたりしても、元のファイルの内容は変更されません。

inode は**リンク数**を保持します。これは、その inode を参照する名前の数です。名前を削除すると、リンク数は 1 減ります。

**シンボリックリンク**は、内容として別のパスを持つ特殊なファイルです。カーネルはパスをコンポーネントごとにたどり、シンボリックリンクに出会うと、そこに書かれたパスをたどり続けます（[path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html)）。重要なのは、**パスが使われるたびに、この処理が繰り返される**ことです。途中のリンクが変われば、同じパス文字列でも別の inode にたどり着きます。

ConfigMap ボリュームは、まさにこの仕組みで構成されています。単一のキー `log_level` を持つボリュームを `/config` にマウントすると、パスと実際のファイルの間に 2 つのリンクがあります。

```text
/config/log_level  →  ..data/log_level
/config/..data     →  ..2026_12_22_10_38_44.2911705480   (timestamped directory)
```

## 2. open はパスを inode に変換し、それを保持する

`open()` はパスを最後までたどって inode を見つけ、その結果をカーネル内の**オープンファイル記述**に記録します。そこには、どのファイルなのか、どこまで読み込んだのかが保持されます。プロセスが受け取る fd は、それを参照する番号です。

```text
path  ──(resolved once, at open)──▶  inode
fd    ──▶  open file description  ──▶  inode      (the path is no longer involved)
```

[open(2)](https://man7.org/linux/man-pages/man2/open.2.html) によると、パスが後から削除されたり、別のファイルを参照するように変更されたりしても、この参照には影響しません。そのため、`lseek()` で fd を巻き戻すと、**同じファイルの先頭**に戻ります。パスを再度検索することはありません。

これだけで、次の 2 つのコードの違いが分かります。

| コードの動作 | 毎回パスを解決するか？ | リンク変更後に読み取るファイル |
|---|---|---|
| 読み取るたびに `open` → `read` → `close` | はい | 新しいファイル |
| 一度だけ `open` し、その後 `lseek` → `read` を繰り返す | いいえ | 最初に開いたファイル |

## 3. kubelet はファイルを編集する代わりにリンクを入れ替える

ConfigMap ボリューム内のファイルは、**AtomicWriter** と呼ばれるコードを使って、ノード上の kubelet によって書き込まれます。内容が変更されたと判断すると、次の順序で処理が進みます（[atomic_writer.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/atomic_writer.go)、Linux 向けに要約）。

1. 現在時刻に基づく名前の**新しいディレクトリ**を作成する。
2. すべてのキーを、その中に**新しいファイル**として書き込む。新しいファイルには新しい inode が割り当てられる。
3. 新しいディレクトリを指すシンボリックリンク `..data_tmp` を作成する。
4. `..data_tmp` の名前を `..data` に変更する。
5. 古いディレクトリと、その中のファイルを削除する。

重要なのはステップ 4 です。[rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html) は、すでに存在する名前をアトミックに置き換えます。その名前がシンボリックリンクの場合、置き換わるのはリンク先ではなく、**リンク自体**です。`..data` をたどる側からは、古いディレクトリか新しいディレクトリのどちらかが見え、書き込み途中のファイルが見えることはありません。ファイルをその場で上書きすると、読み取り側に変更途中の内容が見えるおそれがあります。

アトミック性が保証されるのは、`..data` を 1 回解決する間だけです。ConfigMap に複数のキーがあり、2 回の `open` の間にリンクが入れ替わると、最初のファイルは古いバージョンから、2 つ目のファイルは新しいバージョンから読み込まれることがあります。

図は、入れ替えの前後で 3 つの参照がそれぞれどのファイルにたどり着くかを示しています。変化しない `log_level` リンクは省略し、`..data` のみを描いています。

![ConfigMap ボリュームの入れ替え前後で、3 つの参照が指す先。入れ替え前は、パス /config/log_level、保持されている fd 3、subPath マウントのすべてが、古いディレクトリ内の inode A（INFO、リンク数 1）を指している。入れ替え後は、..data リンクが新しいディレクトリを指すため、inode B（DEBUG、リンク数 1）にたどり着くのはパスだけとなる。fd 3 と subPath マウントは引き続き inode A（INFO）を指しており、inode A は名前が残っておらず、リンク数は 0 である。](../.gitbook/assets/en-kernel-05-configmap-volume-file-reference-0.svg)

### 入れ替えが起きるタイミング

ConfigMap を変更しても、すぐにリンクが入れ替わるわけではありません。kubelet がその Pod の次の同期を行うまで待つ必要があります。デフォルトの同期間隔は 60 秒で、v1.37 のソースコードでは、ここに最大 50% のランダムな時間が追加されます（[pod_workers.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/kubelet/pod_workers.go)）。さらに、新しい値が kubelet に届くまでの時間も加わります。これは変更検出方式によって異なります。以下の測定値では、デフォルトの `Watch` を使用しています。

この話題を測定した[ブログ記事](https://blog.atomai.click/configmap-stale-value/#sync)（韓国語）では、API の変更が完了してから新しいファイルが見えるようになるまでの時間を記録しています。新しいファイルが現れるたびに、次の変更までランダムに 5～95 秒待ちました。各環境では、1 つのノード上で 1 つの Pod を使用しました。

| 環境 | サンプル数 | 中央値 | 最大値 |
|---|---|---|---|
| kind (Kubernetes v1.37.0) | 30 | 43.9 s | 83.3 s |
| EKS (node v1.37.4, Seoul Region) | 30 | 41.7 s | 82.2 s |

同じ記事では、同期間隔を短くした場合の測定と、更新をより早く発生させる方法も紹介しています。

## 4. 開いたファイルは、その名前がなくなっても存続する

AtomicWriter の最後のステップでは古いファイルを削除します。そのファイルを開いているプロセスはエラーになると思うかもしれませんが、そうはなりません。[unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html) によると、最後の名前が削除された時点でプロセスがまだファイルを開いている場合、最後の fd が閉じられるまでファイルは残ります。削除されるのは**名前**です。ファイルが消えるのは、それを参照するものが何もなくなったときだけです。

ブログでは、EKS 上の 1 つの Pod（node v1.37.4）で、1 回の変更を挟んだこれらの値を記録しました。

| | 変更前 | 変更後 |
|---|---|---|
| パス経由でたどり着く inode | 35718116 (`INFO`) | 18943584 (`DEBUG`) |
| プロセスの fd 3 が参照する inode | 35718116 | 35718116 |
| その inode のリンク数 | 1 | 0 |
| `/proc/<PID>/fd/3` の表示 | `…/log_level` | `…/log_level (deleted)` |

出典: [測定データ内の snapshot.jsonl](https://github.com/Atom-oh/tech-blog/blob/d3fdea1/assets/data/configmap-stale-value/eks/snapshot.jsonl)。kind での実行では数値は異なりましたが、同じパターンでした。

プロセスはエラーなく `INFO` を読み込みます。**だからこそ、この問題には気付きにくいのです**。読み取りは成功しています。ただ、古いファイルを読み込んだだけです。

### Kubernetes を使わずに同じ状況を再現する

ここまでの内容は、Kubernetes に固有のものではありません。Linux ターミナルでディレクトリ、シンボリックリンク、`rename` を使えば再現できます。GNU `mv -T` は、リンク先のディレクトリ内へ移動するのではなく、リンク自体を置き換えます。

```bash
(
  cd "$(mktemp -d)" || exit 1
  mkdir v1 && echo INFO > v1/log_level
  ln -s v1 ..data && ln -s ..data/log_level log_level
  exec 3< log_level                               # open it and never close it

  mkdir v2 && echo DEBUG > v2/log_level           # new directory, new file
  ln -s v2 ..data_tmp && mv -T ..data_tmp ..data  # swap the link with rename
  rm -r v1                                        # delete the old file's name

  echo "path: $(cat log_level)"
  echo "fd 3: $(cat <&3)"
  readlink /proc/self/fd/3
  rm -r v2 ..data log_level && rmdir "$PWD"
)
```

以下は、ローカルの Linux マシンでの出力です。一時ディレクトリ名は実行ごとに異なります。

```text
path: DEBUG
fd 3: INFO
/tmp/tmp.3zsDpelCal/v1/log_level (deleted)
```

`cat log_level` はパスを再度解決しました。`cat <&3` は、シェルが保持していた fd を引き継ぎました。これが、冒頭で提示した疑問を数行で再現したものです。

## 5. subPath は単一ファイルをバインドマウントする

`subPath` でマウントしたコンテナは、毎回パスを新たに開いても古い値を読みます。セクション 2 の表に従えば、新しい値が見えるはずです。今回は fd ではなく、**マウント**が古いファイルを保持しています。

バインドマウントは、既存のディレクトリやファイルを別のパスで見えるようにします。違いは、何をマウントするかです。

| | ディレクトリのマウント | `subPath` のマウント |
|---|---|---|
| マウントするもの | ボリューム全体のディレクトリ | コンテナ起動時に見つかった単一のファイル |
| コンテナから見えるもの | `..data` と `log_level` のリンク | 通常のファイル `log_level` |
| パスを再度開いたとき | 現在の `..data` をたどる | たどるリンクがない |

コンテナを起動するとき、kubelet **は`subPath` 内のシンボリックリンクを事前に最後まで解決**します。見つけた実ファイルを開き、その fd (`/proc/<kubelet PID>/fd/<number>`) をソースとしてバインドマウントします（[subpath_linux.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/subpath/subpath_linux.go)）。この設計により、リンクがボリュームの外へ抜けるのを防ぎますが、同時にコンテナの `/config/log_level` を 1 つの inode に固定します。

その後 `..data` が変更されて古いファイルの名前がなくなっても、マウントは引き続きそのファイルを保持するため、ファイルは残ります。`/proc/<PID>/mountinfo` では、ソースパスの末尾に `//deleted` が付きます。原理は fd の場合と同じです。異なるのは、保持しているものだけです。

コンテナを再度起動すると、kubelet はマウント済みのファイルと、現在パスが指しているファイルを比較します。異なる場合は、アンマウントして再マウントします。そのため、Pod を作り直さずにコンテナだけを再起動すれば、`subPath` は新しいファイルを指すようになります。

## 6. ファイル監視で見逃すこと

多くのプログラムは、毎回パスを開く代わりに `inotify` を使い、ファイルが変更されたときだけ再読み込みします。しかし、`inotify` がファイルを監視する場合、カーネルが監視するのはその時点で見つかった**inode**であり、パスではありません。また、デフォルトではシンボリックリンクをたどります（[inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html)）。fd と `subPath` に続き、これが古いファイルに結び付けられる 3 つ目の方法です。

監視側から見た AtomicWriter の処理は次のとおりです。

| AtomicWriter の動作 | ファイル `/config/log_level` の監視 | ディレクトリ `/config` の監視 |
|---|---|---|
| 新しいディレクトリに新しいファイルを書き込む | 何も起きない（別の inode） | 新しいディレクトリに対する `IN_CREATE` |
| `..data_tmp` を作成する | 何も起きない | `IN_CREATE`、名前は `..data_tmp` |
| `..data_tmp` の名前を `..data` に変更する | 何も起きない | `IN_MOVED_FROM` `..data_tmp`、`IN_MOVED_TO` `..data` |
| 古いファイルの名前を削除する | `IN_ATTRIB` → `IN_DELETE_SELF` → `IN_IGNORED` | 古いディレクトリに対する `IN_DELETE` |

ここから、更新を見逃す 3 つのパターンが分かります。

- **内容変更イベントを待つ**。古いファイルには何も書き込まれないため、`IN_MODIFY` と `IN_CLOSE_WRITE` は届きません。
- **ディレクトリを監視していて、名前 `log_level` で絞り込む。変わる名前は** `..data` です。`log_level` リンク自体はそのままです。
- **ファイル監視を再登録しない。**`IN_IGNORED` は、カーネルが監視を削除したことを意味します。プログラムは最初の変更に気付きますが、その後の変更をすべてひそかに見逃します。

ブログでは、最初の変更後に行った 30 回の変更を対象に、5 つの監視方法を比較しました。上記の 3 つの方法では、kind (v1.37.0) と EKS (v1.37.4) のどちらでも 30 回中 0 回しか検知できませんでした。`..data` に対する `IN_MOVED_TO` を監視すると、どちらの環境でも 30 回中 30 回を検知しました（[ファイル監視の結果](https://blog.atomai.click/configmap-stale-value/#watch)、韓国語）。AtomicWriter のコメントでも、利用側に `..data` リンクを監視するよう案内しています。

### 古いファイルを誰かが保持している間、削除シグナルは遅れる

では、`IN_IGNORED` のたびに監視を再登録すればよいのでしょうか？監視プロセスだけが使うボリュームなら機能します。同じブログの測定では、両方の環境で 30 回中 30 回の変更を検知しました。別のプロセスが古いファイルを開いている場合は異なります。名前が削除されても inode は残り、`IN_DELETE_SELF` と `IN_IGNORED` が届くのは inode が実際に消えたときだけです。その間の変更は見逃されます。

kind (v1.37.0) で、新しい Pod を使って 3 回確認しました。1 つのボリュームは監視プロセスだけが使用しました。もう 1 つでは、別のプロセスが `/config/log_level` を開いたままにしました。ConfigMap を 2 回変更してから、そのプロセスを停止しました。この表は、**ファイル監視**が受け取ったイベントを示しています。3 回の実行すべてで同じ結果になりました。

| タイミング | 監視プロセスだけが使うボリューム | 別のプロセスが古いファイルを開いているボリューム |
|---|---|---|
| 1 回目の変更 | `IN_ATTRIB`、`IN_DELETE_SELF`、`IN_IGNORED` | `IN_ATTRIB` のみ |
| 2 回目の変更 | 何も起きない（監視はすでに終了している） | 何も起きない（監視は引き続き古い inode を対象にしている） |
| ファイルを保持しているプロセスの停止後 | 何も起きない | `IN_DELETE_SELF`、`IN_IGNORED` |

同じテストでは、両方のボリュームで `..data` を対象にディレクトリを監視すると、2 回の変更をどちらも検知しました。これは入れ替え時点の名前を見るため、古いファイルがいつ消えるかは関係ありません。待ち時間を短くするため、テストでは更新のたびに Pod のアノテーションを変更し、より早い同期を発生させました。スクリプトと生の出力は[サンプルディレクトリ](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/configmap-file-reference/README.md)にあります。

## 観察結果から原因を絞り込む

プロセスが古い値を読み込んでいるとき、`/proc` を見れば何がそれを保持しているか分かります。更新に十分な時間を置いてから、コンテナ内で次の 3 つを確認してください。プロセスが PID 1 でない場合は、`1` を置き換えてください。

```bash
cat /config/log_level                             # the value the path leads to now
ls -l /proc/1/fd | grep '/config/.*(deleted)'     # fds holding a deleted config file
grep ' /config' /proc/1/mountinfo                 # mounts under /config and their sources
```

| 表示されるもの | 古い値を保持しているもの |
|---|---|
| パスには新しい値があり、`fd` の一覧に `/config/..<timestamp>/log_level (deleted)` が表示される | プロセスが開いた fd |
| パスにも古い値があり、`mountinfo` のソースに `//deleted` が表示される | `subPath` マウント |
| パスにも古い値があり、`//deleted` がない | 何もない。ボリュームがまだ更新されていない。もう少し待つか、変更した ConfigMap が正しいこと、および Pod のイベントにエラーがないことを確認する |
| パスには新しい値があり、どちらの痕跡もない | プロセスメモリ内に保存された値、または環境変数。ファイル参照の問題ではない |

`(deleted)` は削除済みの一時ファイルやログにも表示されるため、対象のパスが設定ファイルかどうか確認してください。最後の行は**プロセス内のコピー**であり、古いファイルではありません。ファイルを調べても答えは分かりません。

原因が分かった後に再起動、再読み込み、または待機のどれを行うかは、運用上の判断です。ブログの[再起動の判断表](https://blog.atomai.click/configmap-stale-value/#decision)（韓国語）を参照してください。

## 理解度を確認する

あるプログラムが `/config/log_level` を 1 回だけ開き、その後 `lseek` で巻き戻して、毎秒読み込みます。ConfigMap を 2 回変更し、それぞれ十分に待ちます。値は `INFO` → `DEBUG` → `WARN` と変わります。プログラムは今、何を読み込むでしょうか？

<details>
<summary>答えを表示</summary>

`INFO` です。fd は最初に開いた inode を保持し、`lseek` はそのファイル内の読み取り位置を移動するだけです。読み込むのは、直前の値である `DEBUG` ではなく、**最初に開いた値**のままであることに注意してください。プログラムは `DEBUG` のファイルを開いたことがありません。

</details>

## 自分で試す

- [ConfigMap ボリュームの更新とファイル参照のラボ](../labs/kernel/05-configmap-volume-file-reference-lab.md): kind で、リンク、inode、fd、`subPath`、再読み込みを順に確認します。
- [クイズの観察結果を読み解く](../quizzes/kernel/05-configmap-volume-file-reference-quiz.md)

## このドキュメントの対象範囲

このドキュメントでは、Linux ノード上の ConfigMap ボリュームを扱います。Windows では、AtomicWriter は `rename` を使わずにリンクを削除して再作成するため、セクション 3 で説明したアトミック性は当てはまりません。Secret、downward API、projected ボリュームの更新については、ここでは確認していません。ソースコードについての説明は v1.37.0 に基づいており、他のバージョンでは異なる可能性があります。

## 参考資料

- Linux man-pages: [open(2)](https://man7.org/linux/man-pages/man2/open.2.html) · [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html) · [rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html) · [path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html) · [inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html)
- Kubernetes v1.37.0 ソース: [atomic_writer.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/atomic_writer.go) · [subpath_linux.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/subpath/subpath_linux.go) · [pod_workers.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/kubelet/pod_workers.go)
- [Kubernetes ドキュメント · ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- 測定と運用上のガイダンス: [ConfigMap の古い値に関する記事](https://blog.atomai.click/configmap-stale-value/)（韓国語）
