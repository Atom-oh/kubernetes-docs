# コンテナイメージにおけるパッケージ一覧の原則

> **サポート対象バージョン**: Kubernetes v1.37。例は containerd 2.3 と Syft 1.58.0 を使用\
> **最終更新日**: 2026年12月26日

あるパッケージに問題があると聞いたとします。レジストリ内の `app:1.0` をスキャンしても、そのパッケージは見つかりません。**`app:1.0` を実行している Pod も安全だということでしょうか？**

まだ分かりません。タグは別のイメージに付け替えられるラベルなので、今スキャンしたイメージと、Pod が実行しているイメージは異なる可能性があります。さらに、スキャナーの一覧はたいてい、イメージ内に残された**記録**を読み取って作られます。その記録がなければ、実際に存在するものが一覧から抜けることがあります。このドキュメントでは、一覧の由来をたどったうえで、実行中の Pod と正確に照合する方法を説明します。

## まず知っておくこと

| 概念 | ここで必要な範囲の説明 | 詳細 |
|---|---|---|
| イメージ、レジストリ、タグ | イメージはファイルと設定のまとまりで、レジストリはイメージを保管し、タグは人が読めるラベルです | [コンテナ技術](../basics/03-container-technology.md#container-images) |
| SBOM | ソフトウェアに含まれるコンポーネントの一覧 | [イメージセキュリティにおける SBOM とアテステーション](./07-image-security.md#sbom-and-attestations) |
| パッケージマネージャー | プログラムをインストールし、インストールしたものを記録するツール。Debian の `dpkg` や Alpine の `apk` などがあります | 以下のセクション 2 |

## 概要

タグ `app:1.0` がイメージ A からイメージ B に移動した後の状態です。どちらの Pod にも同じタグが表示されていますが、実行しているイメージは異なります。

![タグ app:1.0 は以前はイメージ A を指していましたが、現在はイメージ B を指しています。イメージ A のレイヤー 2 には lab-tool とその dpkg レコードがあり、イメージ B のレイヤー 2 にはメモファイルしかありません。SBOM ツールはレコードを読み取るため、ダイジェスト A の一覧には lab-tool 1.0-1 が含まれ、ダイジェスト B の一覧には含まれません。old と new の両方の Pod のイメージは app:1.0 ですが、old の imageID は A、new の imageID は B です。一致するダイジェストによって一覧と Pod を照合します。](../.gitbook/assets/en-security-19-image-package-records-0.svg)

## 1. イメージはレイヤーと設定で構成される

イメージは単一の固まりのファイルではありません。[OCI イメージ仕様](https://github.com/opencontainers/image-spec/blob/main/manifest.md)では、1 つのプラットフォーム向けのイメージは 3 つの部分で構成されます。

| 部分 | 含まれるもの |
|---|---|
| **レイヤー** | ファイルの追加、変更、削除をまとめた圧縮アーカイブ。下から上へ積み重ねることで、コンテナから見えるファイルシステムになります |
| **設定** | 実行するコマンド、環境変数、CPU アーキテクチャなどを含む JSON |
| **マニフェスト** | 上記 2 つのダイジェストを含む JSON。「このイメージはこの設定とこれらのレイヤーで構成される」という情報です |

「パッケージ一覧」専用のフィールドはありません。では、ツールが表示する一覧はどこから来るのでしょうか？

## 2. パッケージの記録もレイヤー内のファイル

パッケージマネージャーが何かをインストールすると、プログラムのファイルを配置し、**インストールしたものをファイルに記録します**。後でパッケージを更新したり削除したりするときに、その記録が必要だからです。

| ディストリビューション | 記録ファイル |
|---|---|
| Debian、Ubuntu | [`/var/lib/dpkg/status`](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html#FILES) |
| Alpine | [`/lib/apk/db/installed`](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk.8.scd) |
| Amazon Linux、RHEL | [`/var/lib/rpm` または類似のパス](https://github.com/anchore/syft/blob/v1.58.0/syft/pkg/rpm.go)にあるデータベースファイル。場所と形式はバージョンによって異なり、プレーンテキストではないため、`rpm -qa` で読み取ります |

イメージのビルドで `RUN dpkg -i …` や `RUN apt-get install …` を実行すると、変更された記録ファイルはプログラムとともにそのレイヤーに入ります。これが、[ラボ](../labs/security/19-image-package-records-lab.md)のイメージの最上位レイヤーに含まれるものです。

```text
usr/bin/lab-tool
var/lib/dpkg/info/lab-tool.list
var/lib/dpkg/info/lab-tool.md5sums
var/lib/dpkg/status
```

`status` は読み取り可能なテキストです。

```text
Package: lab-tool
Status: install ok installed
Maintainer: lab <lab@example.invalid>
Architecture: all
Version: 1.0-1
```

記録が通常のファイルであることから、2 つのことが分かります。**イメージを実行せずに**一覧を読み取れること、そして通常のファイルと同じように、記録が**存在しない場合や削除されている場合がある**ことです。

## 3. SBOM ツールが記録を見つけて読み取る

[Syft](https://github.com/anchore/syft) などのツールは、レイヤーを積み重ねて最終的なファイルシステムを作り、合意された場所に記録ファイルがないか探します。Syft は、記録の種類ごとに処理を担当する部分を**カタロガー**と呼びます。たとえば `dpkg-db-cataloger` は [`lib/dpkg/status` で終わるパス](https://github.com/anchore/syft/blob/v1.58.0/syft/pkg/cataloger/debian/cataloger.go)を探し、`apk-db-cataloger` は `lib/apk/db/installed` を探します。

以下はラボのイメージで得られた結果を、必要なフィールドだけに絞ったものです。`record` は Syft の `locations[0].path` です。`foundBy` と `record` を見れば、**その主張の根拠**が分かります。

```json
{
  "name": "lab-tool",
  "version": "1.0-1",
  "foundBy": "dpkg-db-cataloger",
  "purl": "pkg:deb/debian/lab-tool@1.0-1?arch=all&distro=debian-13.8",
  "record": "/var/lib/dpkg/status"
}
```

結果を別のツールに渡すには、[SPDX](https://spdx.github.io/spdx-spec/v2.3/) や [CycloneDX](https://cyclonedx.org/specification/overview/) などの標準形式で記述します。形式とは、**一覧をどのように記述するか**についての取り決めです。SPDX 形式で記述しても、記録がないパッケージが補われるわけではありません。

## 4. 記録がなければ、パッケージが一覧から抜けることがある

同じプログラム `lab-tool` を 3 通りの方法でイメージに追加し、Syft で読み取りました。`lab-tool` は 3 つすべてのコンテナで正常に動作します。

| イメージ | 追加方法 | 一覧にあるパッケージ | `lab-tool` |
|---|---|---|---|
| `app` | パッケージとしてインストール | 79 | 記載あり |
| `copied` | `COPY` でファイルだけを追加 | 78 | **抜けている** |
| `erased` | パッケージとしてインストールした後、`/var/lib/dpkg/status` を削除 | 7 | **抜けている** |

*ラボ環境での結果（Debian 13、Linux arm64、Syft 1.58.0 に基づく）。2 回実行し、件数は同じでした。*

**`copied` のほうが危険なケースです。** 残り 78 個のパッケージは通常どおり表示されるので、一覧に問題があるようには見えません。ダウンロードしたバイナリをコピーするイメージや、`curl` でインストールするイメージはこのケースに該当します。

`erased` のパッケージ数が 0 ではなく 7 なのは、Syft がほかの手掛かりも探すためです。Syft は[ファイル内のパターンから一部のよく知られたプログラムを認識し](https://oss.anchore.com/docs/capabilities/binary/)、実行ファイルにパッケージ名が埋め込まれた記録（[ELF パッケージノート](https://uapi-group.org/specifications/specs/package_metadata_for_executable_files/)）があれば読み取ります。Go バイナリや npm、pip のパッケージには、それぞれ独自の記録があります。したがって、「記録がなければ常に一覧から抜ける」というのは正確ではありません。正確なのは、「**ツールが認識できる手掛かりがなければ、一覧から抜ける**」ということです。自分たちで作成したシェルスクリプトの `lab-tool` には、そのような手掛かりがありません。

::: tip 削除したファイルは下位レイヤーに残る
レイヤーは積み重なるだけで、下位のレイヤーを編集することはありません。上位レイヤーでファイルを削除すると、`.wh.status` のような [whiteout](https://github.com/opencontainers/image-spec/blob/main/layer.md#whiteouts) が作成されます。Syft はデフォルトでは最終的な表示（`squashed`）だけを調べます。`--scope all-layers` を使ってすべてのレイヤーを調べると、`erased` でも `lab-tool` を含む 79 個すべてのパッケージが再び見つかりました。ただし、その代わりに、すでに削除されていて実行できないものも表示されます。マルチステージビルドで最終結果だけをコピーした場合、以前のレイヤーはイメージにそもそも含まれないため、この方法では解決できません。
:::

### 一覧にない ≠ イメージ内にない

したがって、答えは次の 3 つに分けるのが安全です。

- **見つかった**: 一覧に含まれています。
- **一覧にない**: パッケージの記録を読み取りましたが、そこにはありません。パッケージとしてインストールされなかったファイルについては、依然として分かりません。
- **不明**: イメージを読み取れなかったか、パッケージの記録がまったくありません。「存在しない」と記録してはいけません。

### 一覧が把握するのは、イメージのビルド時点で存在したものだけ

コンテナの起動後にコンテナ内へインストールされたものは、[コンテナの書き込み可能レイヤー](../basics/03-container-technology.md#layer-management-through-overlayfs)に入ります。イメージは変わらないため、ダイジェストも、イメージから作成した一覧も変わりません。ラボでは、実行中の Pod にパッケージをインストールしました。コンテナ内の `dpkg-query` は `installed` と返しましたが、同じ imageID に対する一覧には一度も表示されませんでした。実行時の変更を観察するには、[ランタイムセキュリティ](./08-runtime-security.md)ツールを使う必要があります。

## 5. タグは移動するが、ダイジェストは内容で決まる

レジストリにおいて、**タグ**はマニフェストへの[ポインター](https://github.com/opencontainers/distribution-spec/blob/main/spec.md#definitions)です。同じタグで新しいイメージをプッシュすると、ポインターが移動します。古いイメージはすぐに消えるわけではなく、ラベルを失うだけです。

**ダイジェスト**はそれとは異なります。これは[マニフェストのバイト列をハッシュ関数に通した結果](https://github.com/opencontainers/image-spec/blob/main/descriptor.md#digests)です。誰かが割り当てるのではなく、計算によって決まります。マニフェストには設定とレイヤーのダイジェストが含まれるため、レイヤー内のファイルを 1 つでも変更すると、レイヤーのダイジェストが変わり、マニフェストの内容が変わり、イメージのダイジェストも変わります。

```text
file changes → layer digest changes → manifest content changes → image digest changes
```

ラボではレジストリからマニフェストをダウンロードし、`sha256sum` に渡します。その結果は Pod の imageID に含まれる値と完全に一致します。

レジストリを設定して、[タグの変更を拒否する](../container-registry/04-best-practices.md)こともできます。それでもタグが依存するのはレジストリの設定であり、ダイジェストが依存するのはコンテンツそのものです。

## 6. Pod 内の image と imageID

Pod には複数の場所にイメージ名が記録されています。

| フィールド | 意味 |
|---|---|
| `spec.containers[].image` | **要求**。「この名前のイメージから起動する」 |
| `status.containerStatuses[].image` | 実行中のイメージ名。ランタイムが解決した値なので、要求と[異なる場合があります](https://pkg.go.dev/k8s.io/api/core/v1#ContainerStatus) |
| `status.containerStatuses[].imageID` | **結果**: ランタイムが実際に使用したイメージの ID |

ラボでは `app:1.0` をプッシュして `old` を起動し、同じタグで別のイメージをプッシュしてから、さらに 2 つの Pod を起動しました。

```text
POD      PULL           IMAGE                    IMAGE_ID (shortened)
old      IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d…
cached   IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d…
new      Always         localhost:5050/app:1.0   localhost:5050/app@sha256:00f50f…
```

`IMAGE` だけを見ると、3 つとも同じです。しかし、`cached` はタグが移動した**後に**起動したにもかかわらず、古いイメージを実行しています。`:latest` 以外のタグでは、[デフォルトのポリシーは `IfNotPresent`](https://kubernetes.io/docs/concepts/containers/images/#imagepullpolicy-defaulting) です。そのため、対象の名前のイメージがすでにあるノードは、再度プルしません。ノードごとに異なる時点でイメージをプルしていた場合、同じ Deployment に属する Pod でも異なることがあります。

タグでスキャンすると、現在レジストリにあるイメージが調べられます。imageID で検索して初めて、`old` と `cached` に `lab-tool` が含まれていることが分かります。[ブログでの測定結果](https://blog.atomai.click/backdoored-package-locator/#images)（韓国語）でも同じことが示されています。EKS 1.37（arm64 ノード 2 台、ソウルリージョン、2026年12月26日、Syft 1.58.0）では、タグによる検索はタグが移動したイメージを見つけられませんでしたが、Pod の imageID による検索では、5 回の実行すべてでそのイメージを見つけました。

### イメージ ID と呼ばれる値はいくつかある

ツールによって「イメージ ID」が指すものは異なります。[OCI 仕様](https://github.com/opencontainers/image-spec/blob/main/config.md#imageid)によると、実装は分岐しており、値の定義はもはやありません。

| 表示される場所 | この環境で指していたもの |
|---|---|
| Pod の `imageID` | `repository@digest`: レジストリから要求されたマニフェストまたはインデックス |
| `crictl images` の `IMAGE ID`、Syft JSON の `source.metadata.imageID` | **設定**のダイジェスト |
| Syft JSON の `source.metadata.manifestDigest` | 実際に読み取られたプラットフォームのマニフェスト |

設定のダイジェストは、Pod の `imageID` と比較する値ではありません。imageID の形式はランタイムによって決まるため、ほかの環境では異なる場合があります。たとえば、レジストリを使わずに `kind load` で読み込んだイメージは、`docker.io/library/import-2026-12-26@sha256:…` として表示されました（日付は読み込んだ日です）。その名前のイメージはどのレジストリにもないため、そのままではスキャンできません。これがラボでローカルレジストリを使う理由です。

### マルチアーキテクチャイメージには 2 階層のダイジェストがある

amd64 と arm64 の両方に対応するイメージのタグは、マニフェストではなく[**インデックス**](https://github.com/opencontainers/image-spec/blob/main/image-index.md)を指します。インデックスは「amd64 にはこのマニフェスト、arm64 にはあのマニフェスト」という一覧で、独自のダイジェストを持ちます。

```text
alpine:3.24.1 → index sha256:28bd5f…            ← the Pod's imageID
                 ├─ amd64 manifest sha256:79ff19…
                 └─ arm64 manifest sha256:e7a1a9…   ← the image Syft actually read
```

Pod は arm64 ノード上にありましたが、その imageID にはインデックスのダイジェストが表示されていました。SBOM にマニフェストのダイジェストしか記録されていない場合、この 2 つの値は異なり、「**一致する一覧なし**」となります。一方、インデックスのダイジェストだけでは、どのアーキテクチャ向けの一覧なのか分かりません。一覧を保存する際は、**要求したダイジェスト、実際に読み取られたダイジェスト、アーキテクチャ**を併せて記録してください。

## 7. 一覧を実行中の Pod と照合する

これで 2 つの情報を結び付けられます。照合のキーは**ダイジェスト**です。

1. **Pod から imageID を収集します。** すべての Namespace が必要なので、`kubectl get pods -A` を使います。メインのコンテナだけでなく、`initContainerStatuses` と `ephemeralContainerStatuses` も確認してください。
2. **imageID とノードのアーキテクチャの組み合わせごとに一覧を用意します。** imageID がインデックスの場合、実行されるイメージはノードの CPU によって異なります。`--platform linux/arm64` のように、**Pod が配置されているノードの**アーキテクチャを Syft に指定します。ビルド時に保存した SBOM があれば、それを使います。なければ、そのダイジェストを今スキャンします。
3. **パッケージ名で検索し、結果を Pod に紐付けます。** 名前が完全に一致するか比較し、読み取れなかったものは「不明」のままにします。

[ラボの最後の表](../labs/security/19-image-package-records-lab.md#step-7-connect-the-lists-to-pods)は、この手順の結果です。

| 見落としやすいもの | 理由 |
|---|---|
| タグのないイメージ | タグを失った古いイメージが、今も実行されている可能性があります |
| すでにレジストリから削除されたイメージ | ノード上のコピーから Pod が引き続き実行されている場合があります。保存済みの SBOM がなければ、答えは「不明」です |
| [イメージボリューム](https://kubernetes.io/docs/tasks/configure-pod-container/image-volumes/)としてマウントされたイメージ | コンテナの imageID には表示されません。ダイジェストをボリュームのステータスに書き込む機能（`ImageVolumeWithDigest`）は v1.37 では[アルファ版で、デフォルトでは無効](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/features/kube_features.go)です。通常確認できるのは `spec.volumes[].image.reference` にある要求だけなので、そこがタグであれば答えは「不明」です |
| ノードにインストールされたパッケージ | Pod のイメージ内ではなく、ノード上のファイルです。[ノード上](../kernel/06-installed-vs-running-kernel.md#where-to-look)で別途確認してください |

これで「それを**含んでいる** Pod はどれか」に答えられます。パッケージ一覧から、そのプログラムが実行されたか、悪用されたかを知ることはできません。見つけた後に何をすべきかについては、[侵害が疑われる場合の対応](./13-defense-in-depth-incident-response.md#_6-response-to-suspected-compromise)を参照してください。

## 8. バージョンだけで安全性を判断しない

パッケージのバージョンが「修正済みバージョン」より低ければ危険で、それより高ければ安全でしょうか？ディストリビューションのパッケージでは、必ずしもそうとは限りません。

ディストリビューションは、新しいリリースに移行する代わりに、**修正だけを、すでに提供しているバージョンへバックポートする**ことがよくあります。Debian は安定版の変更をできる限り少なくするためにそうしていると[説明しています](https://www.debian.org/security/faq#version)。そのため、上流プロジェクトの修正済みバージョンより番号が低くても、すでに修正済みのパッケージがあります。

ブログで取り上げられている `anacron` パッケージのバックドア（[CVE-2026-159651](https://security-tracker.debian.org/tracker/CVE-2026-159651)）がその例です。Debian sid では `2.3-53.1`、Ubuntu 26.10 では [`2.3-50ubuntu1.1`](https://ubuntu.com/security/notices/USN-9926-1) で修正されました。`dpkg --compare-versions` の規則では、Ubuntu の修正済みバージョンのほうが低くなります。「`2.3-53.1` より低ければ危険」という単一のルールでは、すでに修正済みの Ubuntu パッケージを誤って危険と判定してしまいます。逆に、番号が高くても、ほかの不具合が残っている場合があります。

- **そのディストリビューションのセキュリティ通知**に記載された修正済みバージョンと比較します。SBOM の purl にある `distro=debian-13.8` は、どの通知を確認すべきかを判断する手掛かりになります。
- アルファベット順に比較してはいけません。`dpkg --compare-versions` のような、**パッケージマネージャー独自の規則**を使います。

## 確認する項目

| 質問 | 確認する場所 | 分からないこと |
|---|---|---|
| このタグは現在どのイメージを指しているか？ | レジストリ内のタグ | Pod が実際に実行しているイメージ |
| この Pod はどのイメージを実行しているか？ | `status` 内の `imageID` | そのイメージ内のパッケージ |
| イメージの記録にはどのパッケージがあるか？ | そのダイジェストの SBOM | 記録なしでコピーされたファイル、起動後の変更 |
| 現在コンテナにインストールされているパッケージは何か？ | コンテナ内の `dpkg-query`、`apk info` または `rpm -q` | 記録なしでコピーされたファイル。シェルやこれらのツールがないイメージでは実行できません |

AWS 上のサーバーとコンテナを検索する 5 つの方法の速度や見落としやすい点、すぐに使えるコマンドについては、[バックドア入りパッケージを使ったサーバーとコンテナの特定](https://blog.atomai.click/backdoored-package-locator/)（韓国語）を参照してください。SBOM に署名し、イメージとともに保管する方法については、[イメージセキュリティ](./07-image-security.md#sbom-and-attestations)を参照してください。

## 理解度チェック

レジストリのすべてのタグをスキャンしましたが、対象のパッケージは見つかりませんでした。実行中の Pod にはどれも含まれていないと言えるでしょうか？

<details>
<summary>回答を表示</summary>

まだ言えません。タグを失った古いイメージや、別のレジストリにあるイメージを Pod が実行している可能性があります。Pod の `imageID` の値を収集し、それらのダイジェストに対応する一覧を確認してください。そこにもなければ、「一覧にない」と言えます。この方法では、パッケージとしてインストールされていないファイルや、コンテナの起動後にインストールされたものは見つけられません。

</details>

## 自分で試す

- [イメージのパッケージ一覧と Pod のラボ](../labs/security/19-image-package-records-lab.md): ローカルの kind クラスターで、記録を削除し、タグを移動し、imageID で検索します。
- [クイズで出力の読み方を練習する](../quizzes/security/19-image-package-records-quiz.md)

## 参考資料

- OCI イメージ仕様: [マニフェスト](https://github.com/opencontainers/image-spec/blob/main/manifest.md) · [インデックス](https://github.com/opencontainers/image-spec/blob/main/image-index.md) · [レイヤー](https://github.com/opencontainers/image-spec/blob/main/layer.md) · [設定](https://github.com/opencontainers/image-spec/blob/main/config.md) · [ダイジェスト](https://github.com/opencontainers/image-spec/blob/main/descriptor.md#digests)
- [OCI ディストリビューション仕様](https://github.com/opencontainers/distribution-spec/blob/main/spec.md)
- Kubernetes: [イメージ](https://kubernetes.io/docs/concepts/containers/images/) · [ContainerStatus API](https://pkg.go.dev/k8s.io/api/core/v1#ContainerStatus)
- パッケージの記録: [dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html) · [apk(8)](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk.8.scd) · [apk パッケージフィールド](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk-package.5.scd)
- SBOM: [Syft カタロガー](https://oss.anchore.com/docs/guides/sbom/catalogers/) · [Syft バイナリ解析](https://oss.anchore.com/docs/capabilities/binary/) · [SPDX 2.3](https://spdx.github.io/spdx-spec/v2.3/) · [CycloneDX](https://cyclonedx.org/specification/overview/)
- [Debian セキュリティ FAQ](https://www.debian.org/security/faq)
- 測定結果とコマンド: [バックドア入りパッケージを使ったサーバーとコンテナの特定](https://blog.atomai.click/backdoored-package-locator/)（韓国語）
