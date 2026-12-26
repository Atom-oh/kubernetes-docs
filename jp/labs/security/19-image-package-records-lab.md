# イメージパッケージ一覧とPodのラボ

> **難易度**: 中級
> **所要時間**: 30分（コマンドを続けて実行するだけなら約5分。初回はイメージの取得にも時間がかかります）
> **検証環境**: Docker Engine 25.0.16、kind v0.33.0（Kubernetes v1.37.0、containerd 2.3.4）、kubectl v1.36.2、Syft 1.58.0、jq 1.8.1、Linux arm64
> **最終更新日**: 2026年12月26日

## 学習目標

- イメージのレイヤーを自分で展開し、パッケージの記録ファイルを見つける。
- パッケージがインストールされたイメージ、ファイルだけがコピーされたイメージ、記録が削除されたイメージの一覧を比較する。
- 同じタグで異なる内容をプッシュし、タグで調べた結果とimageIDで調べた結果が食い違うことを確認する。
- ラボで起動したすべてのPodに「found」「not listed」「unknown」のいずれかのラベルを付ける。

[コンテナイメージのパッケージ一覧の原則](../../security/19-image-package-records.md)では、それぞれの結果が得られる理由を説明しています。

## このラボで作成するもの

検索対象のパッケージは、自分でビルドする無害な`lab-tool`です。自分のバージョンを表示するスクリプトが1つ入っています。このラボではコンピューターにパッケージをインストールしません。また、Syftもコンテナ内で実行します。ローカルレジストリが待ち受けるのは`127.0.0.1`だけで、通常使っている`~/.kube/config`には触れません。

## 前提条件

- [ ] Dockerが起動しており、buildxが使えること。[kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0、kubectl v1.36以降、`jq`、`curl`が必要です。
- [ ] bashが必要です。コマンドは順番どおり、**新しく開いた1つのターミナル**で実行してください。コマンド間でシェル変数と関数を共有するため、途中でターミナルを切り替えないでください。新しいターミナルには専用の`KUBECONFIG`が設定されていないため、`kubectl`のコマンドが通常使っているクラスターに送られてしまいます。
- [ ] ポート5050が空いていること、インターネットに接続できること、ディスクの空き容量が3 GBあること

Docker Engine 29の新規インストールでデフォルトになっているcontainerdイメージストアでは、このラボをテストしていません。`docker info`の`driver-type`に`io.containerd.snapshotter.v1`と表示される場合は、containerdイメージストアが有効です。

**期待される出力の値について。** ビルドするイメージの`sha256:`の値、コンテナID、日付は、画面に表示される値と異なります。**値そのものではなく、値が同じか異なるか**に注目してください。Alpineイメージはダイジェストで固定されているため、全員同じ値になります。例外はステップ5の「Syftが読み取った値」で、コンピューターのCPUによって異なります。

## ステップ0: レジストリとクラスター

ローカルレジストリとkindクラスターを起動します。ここで取得するすべてのイメージはダイジェストで固定されています。

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/pkg-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
REG=localhost:5050
DEBIAN=public.ecr.aws/docker/library/debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979
ALPINE=public.ecr.aws/docker/library/alpine:3.24.1@sha256:28bd5fe8b56d1bd048e5babf5b10710ebe0bae67db86916198a6eec434943f8b
REGISTRY=public.ecr.aws/docker/library/registry:3.1.5@sha256:b16f50434f3fc0f545c4b340b166b0d80f229c027859729bff1407396d006586
SYFT=anchore/syft:v1.58.0@sha256:1be4f32a53fdf0e20751603b88a26853044648089a017cc5cad7f5778a9fda03

docker run -d --name pkg-lab-registry -p 127.0.0.1:5050:5050 \
  -e REGISTRY_HTTP_ADDR=:5050 "$REGISTRY"
kind create cluster --name pkg-lab --wait 120s \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
```

kindのノード自体がコンテナなので、ノード上の`localhost`はそのノードを指します。`localhost:5050`を見つけたときにレジストリコンテナへ接続するよう、[ノードに設定します](https://kind.sigs.k8s.io/docs/user/local-registry/)。Syftはレジストリコンテナのネットワークに接続して実行します。こうすれば、コンピューター、ノード、Syftがすべて**同じ名前**`localhost:5050/…`を使うため、PodのimageIDを書き換えずにスキャンできます。

```bash
docker network connect kind pkg-lab-registry
docker exec -i pkg-lab-control-plane sh -c \
  'd=/etc/containerd/certs.d/localhost:5050; mkdir -p "$d" && cat > "$d/hosts.toml"' <<'TOML'
[host."http://pkg-lab-registry:5050"]
TOML

syft() {
  docker run --rm --network container:pkg-lab-registry \
    -e SYFT_CHECK_FOR_APP_UPDATE=false "$SYFT" -q "$@"
}
syft version | grep -E '^(Application|Version)'
kubectl get nodes
```

期待される出力です。ノードが`Ready`になったら続けてください。

```text
Application:   syft
Version:       1.58.0
NAME                    STATUS   ROLES           AGE   VERSION
pkg-lab-control-plane   Ready    control-plane   20s   v1.37.0
```

::: tip レジストリの代わりにkind loadを使う場合
`kind load`で読み込んだイメージからもPodを起動できますが、そのimageIDはレジストリ内のダイジェストとは異なります。ステップ6で確認します。
:::

## ステップ1: イメージをビルドする

1つのDockerfileから複数のイメージをビルドします。`make-package`はパッケージファイルを作成する中間ステージです。

| ターゲット | 内容 |
|---|---|
| `installed` | `lab-tool`が**パッケージとしてインストール済み** |
| `without` | `lab-tool`なし |
| `copied` | `lab-tool`の**ファイルだけ**をコピー |
| `erased` | インストール後に**パッケージの記録を削除** |
| `loaded` | インストール済み。ステップ6でレジストリを経由せずにノードへ配置 |

```bash
cat > "$LAB_DIR/Dockerfile" <<DOCKERFILE
FROM $DEBIAN AS base
LABEL pkg-lab=true
CMD ["sleep", "infinity"]

# A harmless package: one script that prints its own version.
FROM base AS make-package
RUN mkdir -p /pkg/DEBIAN /pkg/usr/bin \\
 && printf '%s\n' 'Package: lab-tool' 'Version: 1.0-1' 'Architecture: all' \\
      'Maintainer: lab <lab@example.invalid>' 'Description: harmless lab package' \\
      > /pkg/DEBIAN/control \\
 && printf '%s\n' '#!/bin/sh' 'echo lab-tool 1.0-1' > /pkg/usr/bin/lab-tool \\
 && chmod 755 /pkg/usr/bin/lab-tool \\
 && dpkg-deb --root-owner-group --build /pkg /lab-tool.deb

FROM base AS installed
RUN --mount=from=make-package,source=/lab-tool.deb,target=/tmp/lab-tool.deb \\
    dpkg -i /tmp/lab-tool.deb

FROM base AS without
RUN echo 'lab-tool is not here' > /etc/lab-note

FROM base AS copied
COPY --from=make-package /pkg/usr/bin/lab-tool /usr/bin/lab-tool

FROM installed AS erased
RUN rm /var/lib/dpkg/status

FROM installed AS loaded
RUN echo 'loaded without a registry' > /etc/lab-note
DOCKERFILE

# push <target in the Dockerfile> <name:tag>
push() {
  docker build -q --load --provenance=false --target "$1" -t "$REG/$2" "$LAB_DIR" > /dev/null &&
    docker push -q "$REG/$2"
}
push installed app:1.0
push copied copied:1.0
push erased erased:1.0
```

```text
localhost:5050/app:1.0
localhost:5050/copied:1.0
localhost:5050/erased:1.0
```

`--provenance=false`を指定すると、ビルド情報を含むマニフェストがビルドに付加されなくなります。これを指定しない場合、単一プラットフォームでもタグは最初からインデックスを指し、ダイジェストが2段階になります。ステップ5ではそのケースを別に確認します。

## ステップ2: レイヤー内の記録とSyftの一覧

レジストリからマニフェストを取得し、最上位のレイヤーをダウンロードして中身を確認します。

```bash
accept='application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json'
manifest() { curl -fsS -H "Accept: $accept" "http://$REG/v2/$1/manifests/$2"; }
top_layer() {
  curl -fsS "http://$REG/v2/$1/blobs/$(manifest "$1" 1.0 | jq -r '.layers[-1].digest')"
}

manifest app 1.0 | jq '{config: .config.digest, layers: [.layers[].digest]}'
echo "== files in the top layer"
top_layer app | tar -tzf - | grep -E 'lab-tool|dpkg/status$'
echo "== the record"
top_layer app | tar -xzOf - var/lib/dpkg/status | grep -A 5 '^Package: lab-tool$'
```

```text
{
  "config": "sha256:af9b32c61be682ea69b6ec1bf60c2ce2cb3354df75b02eb7c343afcf0b053879",
  "layers": [
    "sha256:fea7d73563aaea6ecb39998adc821871db7149fdec2a431a653b1161d7b5ab2f",
    "sha256:c7442e6a76d02e61cac59c147b0acbd7d2ad580e8a361dfa35eebc32081b6368"
  ]
}
== files in the top layer
usr/bin/lab-tool
var/lib/dpkg/info/lab-tool.list
var/lib/dpkg/info/lab-tool.md5sums
var/lib/dpkg/status
== the record
Package: lab-tool
Status: install ok installed
Maintainer: lab <lab@example.invalid>
Architecture: all
Version: 1.0-1
Description: harmless lab package
```

プログラム（`usr/bin/lab-tool`）と記録（`var/lib/dpkg/status`）は同じレイヤー内にあります。コンテナを一度も実行せずに、両方を読み取れました。

次にSyftで一覧を作成します。

```bash
syft "registry:$REG/app:1.0" -o json > "$LAB_DIR/app.json"
jq '.artifacts | length' "$LAB_DIR/app.json"
jq '.artifacts[] | select(.name == "lab-tool")
  | {name, version, foundBy, purl, record: .locations[0].path}' "$LAB_DIR/app.json"
```

```text
79
{
  "name": "lab-tool",
  "version": "1.0-1",
  "foundBy": "dpkg-db-cataloger",
  "purl": "pkg:deb/debian/lab-tool@1.0-1?arch=all&distro=debian-13.8",
  "record": "/var/lib/dpkg/status"
}
```

`lab-tool`は79個のパッケージのうちの1つで、その根拠はたった今確認した記録ファイルです。Alpineイメージではどうでしょうか。

```bash
docker run --rm "$ALPINE" sh -c 'head -3 /lib/apk/db/installed'
syft "registry:$ALPINE" -o json |
  jq -c '.artifacts[0] | {name, version, foundBy, record: .locations[0].path}'
```

```text
C:Q17hOhjufinXWHIBdAPVnASE2s2WM=
P:alpine-baselayout
V:3.7.2-r1
{"name":"alpine-baselayout","version":"3.7.2-r1","foundBy":"apk-db-cataloger","record":"/lib/apk/db/installed"}
```

ファイルの場所や形式はディストリビューションによって異なりますが、原則は同じです。`P:`が名前、`V:`がバージョンです。

## ステップ3: 記録がない場合

3つのイメージで`lab-tool`を実行し、Syftの一覧と比較します。**どのイメージでも実行できます。3つの一覧はすべて同じでしょうか？**

```bash
for name in app copied erased; do
  echo "== $name: $(docker run --rm "$REG/$name:1.0" lab-tool)"
  syft "registry:$REG/$name:1.0" -o json |
    jq -c '{packages: (.artifacts | length),
            lab_tool: ([.artifacts[] | select(.name == "lab-tool")] | length),
            found_by: (.artifacts | group_by(.foundBy) | map({(.[0].foundBy): length}) | add)}'
done
```

```text
== app: lab-tool 1.0-1
{"packages":79,"lab_tool":1,"found_by":{"dpkg-db-cataloger":79}}
== copied: lab-tool 1.0-1
{"packages":78,"lab_tool":0,"found_by":{"dpkg-db-cataloger":78}}
== erased: lab-tool 1.0-1
{"packages":7,"lab_tool":0,"found_by":{"binary-classifier-cataloger":2,"elf-binary-package-cataloger":5}}
```

- `copied`: ファイルはありますが記録がないため、一覧から漏れています。他の78個のパッケージは問題なさそうなので、一覧に誤りがあるようには見えません。
- `erased`: パッケージが79個から7個に減りました。`dpkg-db-cataloger`はなくなり、実行ファイルの内容から識別できたものだけが残っています。プログラムは変更されていません。これは**記録ファイルを1つ削除した**ことによるものです。

削除された記録は本当に消えてしまったのでしょうか。最上位のレイヤーを確認してから、すべてのレイヤーを確認します。

```bash
top_layer erased | tar -tzf - | grep dpkg/
syft "registry:$REG/erased:1.0" --scope all-layers -o json |
  jq -c '{packages: (.artifacts | length), lab_tool: [.artifacts[] | select(.name == "lab-tool") | .version]}'
```

```text
var/lib/dpkg/
var/lib/dpkg/.wh.status
{"packages":79,"lab_tool":["1.0-1"]}
```

最上位のレイヤーにあるのは、「下にある`status`を隠す」というマーカー（`.wh.status`）だけです。元の記録は下位レイヤーに残っているため、`--scope all-layers`を指定すると再び見つかります。

## ステップ4: タグを移動してPodを比較する

`app:1.0`から`old`というPodを起動します。次に、`lab-tool`を含まないイメージを**同じタグ**でプッシュし、さらに2つのPodを起動します。`cached`はデフォルトのポリシーを使い、`new`は常にレジストリを確認するポリシーを使います。

```bash
kubectl run old --image="$REG/app:1.0"
kubectl wait --for=condition=Ready pod/old --timeout=60s

push without app:1.0

kubectl run cached --image="$REG/app:1.0"
kubectl wait --for=condition=Ready pod/cached --timeout=60s
kubectl run new --image="$REG/app:1.0" --image-pull-policy=Always
kubectl wait --for=condition=Ready pod/new --timeout=60s
```

次のコマンドを実行する前に、結果を予想してください。3つのPodのうち、`lab-tool`を含むのはどれでしょうか？

```bash
kubectl get pods -o custom-columns='POD:.metadata.name,PULL:.spec.containers[0].imagePullPolicy,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
```

```text
POD      PULL           IMAGE                    IMAGE_ID
cached   IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d692dfd17a9aed1c907775fc3bbb1877e0b4613ae6fcf6dca54f2eec160
new      Always         localhost:5050/app:1.0   localhost:5050/app@sha256:00f50f0ef6aab4b010940d26a5cd694719a88a1d0eb3d1f3bb1df656a6a4a43c
old      IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d692dfd17a9aed1c907775fc3bbb1877e0b4613ae6fcf6dca54f2eec160
```

3つとも`IMAGE`は同じです。`IMAGE_ID`が異なるのは`new`だけです。`cached`はタグが移動した後に起動しましたが、ノードにはすでに`app:1.0`があったため、レジストリに問い合わせずに古いイメージを使いました。

タグで検索した結果と、`old`のimageIDで検索した結果を比較します。最後の行は、そのダイジェストを使ってマニフェストから自分で計算したハッシュです。

```bash
count_tool() { syft "registry:$1" -o json | jq '[.artifacts[] | select(.name == "lab-tool")] | length'; }
echo "by tag:     $(count_tool "$REG/app:1.0")"
old_id=$(kubectl get pod old -o jsonpath='{.status.containerStatuses[0].imageID}')
echo "by imageID: $(count_tool "$old_id")"
manifest app "${old_id#*@}" | sha256sum
```

```text
by tag:     0
by imageID: 1
4f745d692dfd17a9aed1c907775fc3bbb1877e0b4613ae6fcf6dca54f2eec160  -
```

タグで検索すると0件です。これは現在そのタグが指しているイメージについては正しい結果ですが、**実行中のPod `old`については誤った結果**です。計算したハッシュは、上の表にある`old`の`IMAGE_ID`の値と一致します。ダイジェストは誰かが付けた名前ではなく、内容から得られるものです。

`old`のイメージは、レジストリ内でタグが付いていない状態になりました。タグ付きイメージだけを調べる場合、まさにこのイメージを見落とします。

## ステップ5: ダイジェストが2段階あるイメージ

複数のアーキテクチャに対応した公開AlpineイメージからPodを起動し、ダイジェストを比較します。

```bash
kubectl run multi --image="$ALPINE" -- sleep infinity
kubectl wait --for=condition=Ready pod/multi --timeout=60s
multi_id=$(kubectl get pod multi -o jsonpath='{.status.containerStatuses[0].imageID}')
echo "Pod imageID:      ${multi_id#*@}"
syft "registry:$multi_id" -o json |
  jq -r '.source.metadata | "asked for:        \(.userInput | split("@")[1])\nread by Syft:     \(.manifestDigest) (\(.architecture))"'
echo "== the index lists"
docker buildx imagetools inspect --raw "$ALPINE" |
  jq -r '.manifests[] | select(.platform.architecture | test("^(amd64|arm64)$")) | "\(.platform.architecture)  \(.digest)"'
```

```text
pod/multi created
pod/multi condition met
Pod imageID:      sha256:28bd5fe8b56d1bd048e5babf5b10710ebe0bae67db86916198a6eec434943f8b
asked for:        sha256:28bd5fe8b56d1bd048e5babf5b10710ebe0bae67db86916198a6eec434943f8b
read by Syft:     sha256:e7a1a92a5bfeee40966aea60f0796b0e7917cc35591542701834f03a68fa3d18 (arm64)
== the index lists
amd64  sha256:79ff19e9084a00eece421b2523fb93e22d730e2c0e525905de047e848e56d95f
arm64  sha256:e7a1a92a5bfeee40966aea60f0796b0e7917cc35591542701834f03a68fa3d18
```

PodのimageIDは**インデックス**のダイジェストで、Syftが読み取ったのはその中にある**arm64マニフェスト**です。x86_64のコンピューターでは、代わりに`amd64`の行にある値が表示されるはずです。SBOMに「Syftが読み取った値」しか記録されていないと、PodのimageIDとは一致しません。そのため、要求したダイジェストである「asked for」も保持する必要があります。

## ステップ6: レジストリを経由しないイメージ

残りのPodを起動します。`loaded`はレジストリにプッシュせず、`kind load`で直接ノードに配置します。

```bash
docker build -q --load --provenance=false --target loaded -t pkg-lab-loaded:1.0 "$LAB_DIR" > /dev/null
kind load docker-image pkg-lab-loaded:1.0 --name pkg-lab
kubectl run loaded --image=pkg-lab-loaded:1.0
kubectl run copied --image="$REG/copied:1.0"
kubectl run erased --image="$REG/erased:1.0"
kubectl wait --for=condition=Ready pod/loaded pod/copied pod/erased --timeout=60s
kubectl get pods loaded copied -o custom-columns='POD:.metadata.name,IMAGE_ID:.status.containerStatuses[0].imageID'
```

期待される出力の末尾：

```text
POD      IMAGE_ID
loaded   docker.io/library/import-2026-12-26@sha256:b1091f0396e30d848e5c70a28f53626136b6bbf69ce284077d63a5d86a837097
copied   localhost:5050/copied@sha256:edb3687287908f307ef2852c66b71906b50dd2dedeb43689f9cdd72c687b71ac
```

`loaded`のimageIDは、イメージがノードに配置されたときに作成された名前です。`docker.io`で始まりますが、Docker Hubにそのようなイメージはありません。この値だけでは、スキャンするためにイメージをどこから取得すればよいか分かりません。

::: warning ノードに同じ内容のイメージがすでにある場合
このラボの検証中に、もう1つ分かったことがあります。`kind load`でイメージを読み込んだ後、内容が完全に同じイメージを`localhost:5050/…`という名前でPodに起動しました。そのPodのimageIDにも`import-…`と表示されました。したがって、imageID内のリポジトリ名は`spec`内の名前と異なることがあります。このラボでは、意図的に`loaded`の内容を異なるものにして、この状況を避けています。
:::

## ステップ7: 一覧とPodを結び付ける

これまでの結果をまとめます。完了していないすべてのPodについてimageIDとノードのアーキテクチャを収集し、それぞれの組み合わせを一度だけスキャンして、結果を割り当てます。ステップ5のAlpineのようにimageIDがインデックスの場合、Syftがノードで実際に使われているイメージを読み取るにはアーキテクチャが必要です。アーキテクチャを指定しないと、Syftは実行中のコンピューターのCPUに従います。イメージを読み取れない場合やパッケージの記録がない場合、`answer`関数は「存在しない」ではなく`unknown`と返します。

```bash
# answer <image> <arch>: "found", "not listed", or "unknown" with the reason.
answer() {
  local sbom
  sbom=$(syft "registry:$1" --platform "linux/$2" -o json 2>/dev/null) || { echo "unknown: cannot read the image"; return; }
  jq -r 'if any(.artifacts[]; .name == "lab-tool") then "found"
         elif any(.artifacts[]; .foundBy | test("^(dpkg|apk|rpm)-db-cataloger$")) then "not listed"
         else "unknown: no package record" end' <<< "$sbom"
}

# One line per container: namespace/Pod, container, node architecture, imageID.
kubectl get nodes,pods -o json | jq -r '
  (.items | map(select(.kind == "Node") | {(.metadata.name): .status.nodeInfo.architecture}) | add) as $arch
  | .items[] | select(.kind == "Pod" and (.status.phase | IN("Succeeded", "Failed") | not))
  | "\(.metadata.namespace)/\(.metadata.name)" as $pod | ($arch[.spec.nodeName // ""] // "unknown") as $a
  | (.status.initContainerStatuses, .status.containerStatuses, .status.ephemeralContainerStatuses)[]?
  | select(.imageID != "") | [$pod, .name, $a, .imageID] | @tsv' > "$LAB_DIR/pods.tsv"
cut -f3,4 "$LAB_DIR/pods.tsv" | sort -u | while read -r arch id; do
  printf '%s\t%s\t%s\n' "$arch" "$id" "$(answer "$id" "$arch")"
done > "$LAB_DIR/images.tsv"

awk -F'\t' 'NR == FNR { answer[$1, $2] = $3; next }
  { split($4, id, "@"); printf "%-16s %-20s %s\n", $1, substr(id[2], 1, 19), answer[$3, $4] }' \
  "$LAB_DIR/images.tsv" "$LAB_DIR/pods.tsv"
```

```text
default/cached   sha256:4f745d692dfd  found
default/copied   sha256:edb368728790  not listed
default/erased   sha256:b65f0d5f52e6  unknown: no package record
default/loaded   sha256:b1091f0396e3  unknown: cannot read the image
default/multi    sha256:28bd5fe8b56d  not listed
default/new      sha256:00f50f0ef6aa  not listed
default/old      sha256:4f745d692dfd  found
```

各行の意味を確認しましょう。

- `old`、`cached`: 含まれています。タグで検索しても、この結果にはなりませんでした。
- `new`、`multi`: 一覧にありません。実際に含まれていません。
- `erased`、`loaded`: どちらも`lab-tool`を**含んでいます**。`unknown`を「存在しない」と記録していたら、この2つを見落としていたでしょう。
- `copied`: `lab-tool`を含んでいますが、結果は`not listed`です。**この方法ではこのケースを検出できません。** そのため、「not listed」と「存在しない」は区別しておく必要があります。

::: warning 実際のクラスターではすべてのnamespaceを確認する
上のコマンドが調べるのはラボのPodがある`default` namespaceだけです。他のnamespaceは**メッセージなしでスキップされます**。実際に検索する場合は、`kubectl get nodes,pods -A`に変更してください。また、ノードを読み取る権限も必要です。Syftに読み取り権限を与えない限り、プライベートレジストリ内のイメージは`unknown`になります。
:::

この関数が確認する記録は、Debian、Alpine、RPMだけです。言語パッケージを検索するには、条件を変更してください。

## ステップ8: 実行中のコンテナ内にインストールする

`new`には`lab-tool`がありません。実行中のコンテナ内にインストールすると、一覧は変わるでしょうか？

```bash
docker build -q --load --provenance=false --target make-package -t pkg-lab-make "$LAB_DIR" > /dev/null
docker run --rm pkg-lab-make cat /lab-tool.deb > "$LAB_DIR/lab-tool.deb"
kubectl exec -i new -- sh -c 'cat > /tmp/lab-tool.deb && dpkg -i /tmp/lab-tool.deb' < "$LAB_DIR/lab-tool.deb"

arch=$(kubectl get nodes -o jsonpath='{.items[0].status.nodeInfo.architecture}')
new_id=$(kubectl get pod new -o jsonpath='{.status.containerStatuses[0].imageID}')
echo "inside the container: $(kubectl exec new -- dpkg-query -W -f '${db:Status-Status} ${Version}' lab-tool)"
echo "in the image's list:  $(answer "$new_id" "$arch")"
echo "imageID:              ${new_id#*@}"
```

期待される出力の末尾：

```text
inside the container: installed 1.0-1
in the image's list:  not listed
imageID:              sha256:00f50f0ef6aab4b010940d26a5cd694719a88a1d0eb3d1f3bb1df656a6a4a43c
```

コンテナ内にはインストールされていますが、イメージの一覧にはありません。インストールされたファイルはこのコンテナの書き込み可能レイヤーにしか存在せず、イメージとそのimageIDはステップ4のものと同じです。

## ステップ9: バージョン比較の落とし穴

最後に、バージョンについて確認します。ブログで扱われている`anacron`パッケージのバックドア（[CVE-2026-159651](https://security-tracker.debian.org/tracker/CVE-2026-159651)）について、修正済みバージョンはDebian sidでは`2.3-53.1`、Ubuntu 26.10では[`2.3-50ubuntu1.1`](https://ubuntu.com/security/notices/USN-9926-1)です。パッケージをダウンロードせずに、dpkgの規則で**バージョン文字列だけ**を比較してみます。

```bash
docker run --rm "$DEBIAN" sh -c '
  if dpkg --compare-versions 2.3-50ubuntu1.1 lt 2.3-53.1; then echo "2.3-50ubuntu1.1 is lower than 2.3-53.1"; fi'
```

```text
2.3-50ubuntu1.1 is lower than 2.3-53.1
```

すでに修正済みのUbuntuのバージョンは、Debianの修正済みバージョンより低くなっています。すべてのイメージに「`2.3-53.1`より古ければ危険」という単一のルールを適用すると、修正済みのUbuntuパッケージを誤って検出してしまいます。ディストリビューションごとに修正済みバージョンを確認してください。

## クリーンアップ

このラボで作成したものだけを削除します。ビルドしたイメージには`pkg-lab=true`というラベルが付いているため、そのラベルで選択します。

```bash
kind delete cluster --name pkg-lab
docker rm -f -v pkg-lab-registry > /dev/null
docker image rm -f $(docker image ls -aq --filter label=pkg-lab=true | sort -u) > /dev/null
rm -f -- "${LAB_DIR:?}"/{kubeconfig,Dockerfile,app.json,pods.tsv,images.tsv,lab-tool.deb}
rmdir -- "${LAB_DIR:?}"
unset KUBECONFIG LAB_DIR
docker ps -a --filter name=pkg-lab --format '{{.Names}}'
docker image ls -a --filter label=pkg-lab=true
```

```text
Deleting cluster "pkg-lab" ...
Deleted nodes: ["pkg-lab-control-plane"]
REPOSITORY   TAG       IMAGE ID   CREATED   SIZE
```

最後の2つのコマンドでは、**残っている**コンテナとイメージが表示されます。上の例のように見出しだけが表示されていれば、すべて削除されています。このターミナルは閉じてかまいません。

ダウンロードしたDebian、Alpine、Syft、レジストリ、kindノードの各イメージは、他の作業で使う可能性があるため残してあります。kindが作成したDockerネットワーク`kind`とビルドキャッシュも残ります。イメージが不要な場合は、`docker image ls`で確認して、自分で削除してください。

## 結果を記録する

自分の実行結果を使って空欄を埋めてください。ステップ7と同じように、回答は「found」「not listed」「unknown」のいずれかで記入します。

| Pod | `lab-tool`は実際にイメージに含まれているか？ | タグでの回答 | imageIDでの回答 |
|---|---|---|---|
| `old` | | | |
| `new` | | | |
| `copied` | | | |
| `erased` | | | |

<details>
<summary>回答例を表示</summary>

| Pod | `lab-tool`は実際にイメージに含まれているか？ | タグでの回答 | imageIDでの回答 |
|---|---|---|---|
| `old` | はい | Not listed（別のイメージを調べた） | **Found** |
| `new` | いいえ | Not listed | Not listed |
| `copied` | はい | Not listed（見落とした） | Not listed（見落とした） |
| `erased` | はい | Unknown | Unknown |

回答が変わるのは`old`だけです。imageIDによって修正されるのは、**どのイメージを調べるか**です。記録が欠けている問題は解決しません。`copied`と`erased`のタグは移動していないため、どちらの検索でも同じイメージが調べられ、同じ回答になります。ステップ3で`erased`の`lab_tool`の数が0だった結果は、「存在しない」ではなく「unknown」と読み取る必要があります。

</details>

## 検証範囲

2026年12月26日に、このドキュメントの`bash`ブロック17個を取り出し、上記の環境で最初から最後まで順番に実行して、出力をコピーしました。イメージは事前に取得していました。このコンピューターにはbuildxビルダーが複数あるため、実行前に環境変数`BUILDX_BUILDER=default`を設定しました。

x86_64 Linux、macOS、Windowsではラボを実行していません。また、Dockerのcontainerdイメージストアが有効な環境でもテストしていません。

EKSとECRで同じ問題を検索する方法や、所要時間については、[ブログの測定結果](https://blog.atomai.click/backdoored-package-locator/)（韓国語）を参照してください。

## 次のステップ

- [コンテナイメージのパッケージ一覧の原則に関するクイズ](../../quizzes/security/19-image-package-records-quiz.md)
- イメージのビルド時にSBOMを作成、署名、保存する方法については、[コンテナイメージのセキュリティ](../../security/07-image-security.md#sbom-and-attestations)を参照してください。
