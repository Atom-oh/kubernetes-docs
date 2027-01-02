# 镜像软件包列表与 Pod 实验

> **难度**：中级
> **预计时间**：30 分钟（如果只连续运行命令，大约需要 5 分钟；首次运行还需要花时间拉取镜像）
> **已验证环境**：Docker Engine 25.0.16、kind v0.33.0（Kubernetes v1.37.0，containerd 2.3.4）、kubectl v1.36.2、Syft 1.58.0、jq 1.8.1、Linux arm64
> **最后更新**：2026 年 12 月 26 日

## 学习目标

- 自己解开镜像的一个层，并找到软件包记录文件。
- 比较三种镜像的软件包列表：已安装软件包的镜像、只复制了文件的镜像，以及删除了记录的镜像。
- 在同一个标签下推送不同内容，然后查看按标签查询和按 imageID 查询的结果如何产生差异。
- 为实验中启动的每个 Pod 标记为“已找到”“未列出”或“未知”。

[容器镜像中软件包列表的原理](../../security/19-image-package-records.md)解释了每个结果背后的原因。

## 本实验会创建什么

要查找的软件包是 `lab-tool`，这是你自己构建的一个无害软件包。它只包含一个会打印自身版本的脚本。本实验不会在你的计算机上安装任何软件包，Syft 也会在容器中运行。本地仓库只监听 `127.0.0.1`，并且不会触碰你常用的 `~/.kube/config`。

## 前提条件

- [ ] Docker 正在运行并带有 buildx；[kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0；kubectl v1.36 或更高版本；`jq` 和 `curl`
- [ ] bash。请在**新打开的一个终端**中按顺序运行命令。它们会共享 shell 变量和函数，因此中途不要切换终端。新终端没有专用的 `KUBECONFIG`，因此 `kubectl` 会将命令发送到你常用的集群。
- [ ] 5050 端口空闲，有互联网连接，并有 3 GB 可用磁盘空间

我们没有在使用 containerd 镜像存储的情况下测试本实验；该存储是全新安装的 Docker Engine 29 的默认设置。如果 `docker info` 中的 `driver-type` 显示为 `io.containerd.snapshotter.v1`，说明你正在使用它。

**预期输出中的值。** 你构建的镜像的 `sha256:` 值、容器 ID 和日期在你的屏幕上会有所不同。请关注**值是否相同或不同，而不是值本身**。Alpine 镜像已按摘要固定，因此所有人的值都相同。例外是步骤 5 中“Syft 读取到的”值，它取决于你的计算机 CPU。

## 步骤 0：仓库与集群

启动本地仓库和 kind 集群。此处拉取的每个镜像都按摘要固定。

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

kind 节点本身是一个容器，因此节点上的 `localhost` 指的是节点本身。[告知节点](https://kind.sigs.k8s.io/docs/user/local-registry/)在看到 `localhost:5050` 时连接到仓库容器。Syft 在连接到仓库容器的网络中运行。这样，你的计算机、节点和 Syft 都使用**同一个名称** `localhost:5050/…`，你就可以扫描 Pod 的 imageID，而不用修改它。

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

预期输出。节点状态为 `Ready` 后继续。

```text
Application:   syft
Version:       1.58.0
NAME                    STATUS   ROLES           AGE   VERSION
pkg-lab-control-plane   Ready    control-plane   20s   v1.37.0
```

::: tip 如果你使用 kind load 而不是仓库，会怎样？
Pod 也可以从通过 `kind load` 加载的镜像启动，但它们的 imageID 会与仓库中的摘要不同。你会在步骤 6 中看到这种情况。
:::

## 步骤 1：构建镜像

一个 Dockerfile 会构建多个镜像。`make-package` 是一个中间阶段，用于生成软件包文件。

| 目标 | 内容 |
|---|---|
| `installed` | `lab-tool` **作为软件包安装** |
| `without` | 没有 `lab-tool` |
| `copied` | 只复制了 `lab-tool` 的**文件** |
| `erased` | 已安装，然后**删除软件包记录** |
| `loaded` | 已安装。步骤 6 会将它直接放到节点上，不经过仓库 |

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

`--provenance=false` 会阻止构建过程附加包含构建信息的清单。若不加此参数，即使只有一个平台，标签也会指向一个索引，从一开始就有两层摘要。步骤 5 会单独查看这种情况。

## 步骤 2：层中的记录与 Syft 的列表

从仓库获取清单，然后下载最上层并查看其中内容。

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

程序（`usr/bin/lab-tool`）和记录（`var/lib/dpkg/status`）位于同一层。你无需运行容器，就能读取这两者。

现在让 Syft 生成列表。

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

`lab-tool` 是 79 个软件包之一，证据就是你刚才看到的记录文件。Alpine 镜像又如何呢？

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

文件的位置和格式因发行版而异，但原理相同。`P:` 表示名称，`V:` 表示版本。

## 步骤 3：没有记录时

在三个镜像中运行 `lab-tool`，并与 Syft 的列表进行比较。**它在三个镜像中都能运行。三个列表都一样吗？**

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

- `copied`：文件存在，但没有记录，因此它未被列出。其他 78 个软件包看起来都正常，所以列表中看不出任何问题。
- `erased`：软件包数量从 79 降到了 7。`dpkg-db-cataloger` 不见了，只剩下那些能根据可执行文件内容识别出来的软件包。程序没有变化；这是因为**删除了一个记录文件**。

被删除的记录真的不见了吗？查看最上层，然后查看所有层。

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

最上层只有一个标记（`.wh.status`），表示“隐藏下面的 `status`”。原始记录仍在较低层中，因此使用 `--scope all-layers` 后它又会出现。

## 步骤 4：移动标签并比较 Pod

使用 `app:1.0` 启动 Pod `old`。然后在**同一个标签**下推送一个不含 `lab-tool` 的镜像，并再启动两个 Pod。`cached` 使用默认策略，`new` 使用始终检查仓库的策略。

```bash
kubectl run old --image="$REG/app:1.0"
kubectl wait --for=condition=Ready pod/old --timeout=60s

push without app:1.0

kubectl run cached --image="$REG/app:1.0"
kubectl wait --for=condition=Ready pod/cached --timeout=60s
kubectl run new --image="$REG/app:1.0" --image-pull-policy=Always
kubectl wait --for=condition=Ready pod/new --timeout=60s
```

运行下一个命令前，先预测一下：这三个 Pod 中哪些包含 `lab-tool`？

```bash
kubectl get pods -o custom-columns='POD:.metadata.name,PULL:.spec.containers[0].imagePullPolicy,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
```

```text
POD      PULL           IMAGE                    IMAGE_ID
cached   IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d692dfd17a9aed1c907775fc3bbb1877e0b4613ae6fcf6dca54f2eec160
new      Always         localhost:5050/app:1.0   localhost:5050/app@sha256:00f50f0ef6aab4b010940d26a5cd694719a88a1d0eb3d1f3bb1df656a6a4a43c
old      IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d692dfd17a9aed1c907775fc3bbb1877e0b4613ae6fcf6dca54f2eec160
```

三个 Pod 的 `IMAGE` 都相同。只有 `new` 的 `IMAGE_ID` 不同。`cached` 是在标签移动后启动的，但节点上已经有 `app:1.0`，所以它使用了旧镜像，没有向仓库查询。

比较按标签查询和按 `old` 的 imageID 查询。最后一行是你根据该摘要对应的清单自行计算出的哈希值。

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

按标签查询得到 0。对于标签当前指向的镜像来说，这是正确答案，但对于正在运行的 Pod `old` 来说，**这是错误答案**。计算出的哈希值与上表中 `old` 的 `IMAGE_ID` 值相同。摘要不是某人指定的名称，而是由内容计算得出的。

`old` 的镜像在仓库中已经没有标签。如果你只检查带标签的镜像，就会恰好漏掉这个镜像。

## 步骤 5：具有两层摘要的镜像

使用支持多种架构的公开 Alpine 镜像启动 Pod，并比较摘要。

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

Pod 的 imageID 是**索引**的摘要，而 Syft 读取的是其中的 **arm64 清单**。在 x86_64 计算机上，应当会看到 `amd64` 行中的值。如果 SBOM 只记录“Syft 读取到的”值，它就与 Pod 的 imageID 不匹配。这就是为什么还需要保留“请求的”值，也就是当时请求的摘要。

## 步骤 6：绕过仓库的镜像

启动剩余的 Pod。`loaded` 不会推送到仓库；`kind load` 会把它直接放到节点上。

```bash
docker build -q --load --provenance=false --target loaded -t pkg-lab-loaded:1.0 "$LAB_DIR" > /dev/null
kind load docker-image pkg-lab-loaded:1.0 --name pkg-lab
kubectl run loaded --image=pkg-lab-loaded:1.0
kubectl run copied --image="$REG/copied:1.0"
kubectl run erased --image="$REG/erased:1.0"
kubectl wait --for=condition=Ready pod/loaded pod/copied pod/erased --timeout=60s
kubectl get pods loaded copied -o custom-columns='POD:.metadata.name,IMAGE_ID:.status.containerStatuses[0].imageID'
```

预期输出的末尾：

```text
POD      IMAGE_ID
loaded   docker.io/library/import-2026-12-26@sha256:b1091f0396e30d848e5c70a28f53626136b6bbf69ce284077d63a5d86a837097
copied   localhost:5050/copied@sha256:edb3687287908f307ef2852c66b71906b50dd2dedeb43689f9cdd72c687b71ac
```

`loaded` 的 imageID 是镜像放到节点上时生成的名称。它以 `docker.io` 开头，但 Docker Hub 上并没有这个镜像。单凭这个值，你无法知道应该去哪里获取镜像以进行扫描。

::: warning 如果节点上已经有内容相同的镜像
验证本实验时，我们还发现了另一种情况。使用 `kind load` 加载镜像后，我们以 `localhost:5050/…` 名称启动了一个内容完全相同的 Pod。该 Pod 的 imageID 也显示为 `import-…`。因此，imageID 中的仓库名称可能与 `spec` 中的名称不同。本实验特意让 `loaded` 使用不同的内容，以避免这种情况。
:::

## 步骤 7：将列表与 Pod 对应起来

把各部分串起来。收集每个尚未结束的 Pod 的 imageID 和节点架构，对每种组合扫描一次，然后附上结果。如果 imageID 是一个索引（如步骤 5 中的 Alpine 镜像），Syft 需要知道架构，才能读取节点实际使用的镜像。否则，Syft 会根据运行它的计算机的 CPU 选择镜像。如果镜像无法读取或没有软件包记录，`answer` 函数会返回 `unknown`，而不是“缺失”。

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

看看每一行的含义。

- `old`、`cached`：它们包含该软件包。按标签查询没有得出这个结果。
- `new`、`multi`：未列出，实际上也确实不存在。
- `erased`、`loaded`：两者都**包含** `lab-tool`。如果你把 `unknown` 记成“缺失”，就会漏掉它们。
- `copied`：它包含 `lab-tool`，但结果是 `not listed`。**这种方法无法检测到这种情况**。因此，必须区分“未列出”和“不存在”。

::: warning 在真实集群中，检查每个命名空间
上述命令只检查 `default` 命名空间，实验中的 Pod 都在这里。其他命名空间会被**静默跳过**。在实际搜索时，将命令改为 `kubectl get nodes,pods -A`。你还需要有权限读取节点信息。除非授予 Syft 读取权限，否则私有仓库中的镜像会显示为 `unknown`。
:::

该函数只检查 Debian、Alpine 和 RPM 记录。若要搜索语言软件包，请更改判断条件。

## 步骤 8：在运行中的容器内安装

`new` 不包含 `lab-tool`。如果在运行中的容器内安装它，列表会发生变化吗？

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

预期输出的末尾：

```text
inside the container: installed 1.0-1
in the image's list:  not listed
imageID:              sha256:00f50f0ef6aab4b010940d26a5cd694719a88a1d0eb3d1f3bb1df656a6a4a43c
```

它已安装在容器内部，但不在镜像的软件包列表中。已安装的文件只存在于该容器的可写层中；镜像及其 imageID 与步骤 4 中的相同。

## 步骤 9：版本比较陷阱

最后来看版本。对于博客中介绍的 `anacron` 软件包后门（[CVE-2026-159651](https://security-tracker.debian.org/tracker/CVE-2026-159651)），Debian sid 上的修复版本是 `2.3-53.1`，Ubuntu 26.10 上的修复版本是 [`2.3-50ubuntu1.1`](https://ubuntu.com/security/notices/USN-9926-1)。不下载任何软件包，只按照 dpkg 的规则比较**版本字符串**。

```bash
docker run --rm "$DEBIAN" sh -c '
  if dpkg --compare-versions 2.3-50ubuntu1.1 lt 2.3-53.1; then echo "2.3-50ubuntu1.1 is lower than 2.3-53.1"; fi'
```

```text
2.3-50ubuntu1.1 is lower than 2.3-53.1
```

已经修复的 Ubuntu 版本低于 Debian 的修复版本。如果用“低于 `2.3-53.1` 都危险”这一条规则判断所有镜像，就会错误地将已修复的 Ubuntu 软件包标记为危险。请分别检查每个发行版的修复版本。

## 清理

只删除本实验创建的内容。你构建的镜像带有标签 `pkg-lab=true`，因此会通过该标签选中它们。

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

最后两个命令会显示**剩余**的容器和镜像。如果像上面一样只看到标题行，说明所有内容都已删除。你可以关闭此终端。

下载的 Debian、Alpine、Syft、registry 和 kind 节点镜像会保留下来，因为其他工作可能会用到它们。kind 创建的 Docker 网络 `kind` 和构建缓存也会保留。如果不需要这些镜像，请用 `docker image ls` 检查后自行删除。

## 记录结果

根据你自己的运行结果填空。按照步骤 7 的方式填写两个结果：“已找到”“未列出”或“未知”。

| Pod | `lab-tool` 确实在镜像中吗？ | 按标签查询的结果 | 按 imageID 查询的结果 |
|---|---|---|---|
| `old` | | | |
| `new` | | | |
| `copied` | | | |
| `erased` | | | |

<details>
<summary>显示示例答案</summary>

| Pod | `lab-tool` 确实在镜像中吗？ | 按标签查询的结果 | 按 imageID 查询的结果 |
|---|---|---|---|
| `old` | 是 | 未列出（查到了另一个镜像） | **已找到** |
| `new` | 否 | 未列出 | 未列出 |
| `copied` | 是 | 未列出（漏掉了） | 未列出（漏掉了） |
| `erased` | 是 | 未知 | 未知 |

只有 `old` 的结果发生变化。imageID 修正了**你查询的是哪个镜像**，但它无法解决记录缺失的问题。`copied` 和 `erased` 的标签没有移动，因此两种查询都会读取同一个镜像，并得出相同结果。步骤 3 中 `erased` 的 `lab_tool` 数量为 0，应理解为“未知”，而不是“不存在”。

</details>

## 验证范围

2026 年 12 月 26 日，我们提取了本文档中的 17 个 `bash` 代码块，在上述环境中按顺序从头到尾运行，并复制了输出。镜像此前已经拉取。此计算机上有多个 buildx 构建器，因此我们在运行前设置了环境变量 `BUILDX_BUILDER=default`。

我们没有在 x86_64 Linux、macOS 或 Windows 上运行本实验，也没有测试启用了 Docker containerd 镜像存储的环境。

有关如何在 EKS 和 ECR 上搜索同一问题，以及所需时间，请参阅[博客中的测量结果](https://blog.atomai.click/backdoored-package-locator/)（韩文）。

## 后续步骤

- [容器镜像中软件包列表原理测验](../../quizzes/security/19-image-package-records-quiz.md)
- 要在构建镜像时生成、签名并保存 SBOM，请参阅[容器镜像安全](../../security/07-image-security.md#sbom-and-attestations)。
