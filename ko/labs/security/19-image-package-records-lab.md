# 이미지 속 패키지 목록과 Pod 잇기 실습

> **난이도**: 중급
> **예상 소요 시간**: 30분 (명령만 이어서 실행하면 5분 안팎, 처음에는 이미지를 받는 시간이 더 걸림)
> **검증 환경**: Docker Engine 25.0.16, kind v0.33.0 (Kubernetes v1.37.0, containerd 2.3.4), kubectl v1.36.2, Syft 1.58.0, jq 1.8.1, Linux arm64
> **마지막 업데이트**: 2026년 12월 26일

## 학습 목표

- 이미지의 레이어를 직접 풀어 패키지 기록 파일을 찾습니다.
- 패키지로 설치한 이미지, 파일만 복사한 이미지, 기록을 지운 이미지의 목록을 비교합니다.
- 같은 태그로 내용이 다른 이미지를 올린 뒤, 태그로 찾은 답과 imageID로 찾은 답이 갈리는 것을 확인합니다.
- 실습에서 띄운 모든 Pod에 "있음", "목록에 없음", "확인 불가"를 붙입니다.

각 결과의 이유는 [컨테이너 이미지 속 패키지 목록의 원리](../../security/19-image-package-records.md)에서 설명합니다.

## 이 실습이 만드는 것

찾을 대상은 직접 만든 무해한 패키지 `lab-tool`입니다. 자기 버전을 출력하는 스크립트 하나만 들어 있습니다. 여러분의 컴퓨터에는 아무 패키지도 설치하지 않으며 Syft도 컨테이너로 실행합니다. 로컬 레지스트리는 `127.0.0.1`에만 열고, 평소에 쓰는 `~/.kube/config`는 건드리지 않습니다.

## 사전 요구 사항

- [ ] 실행 중인 Docker와 buildx, [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0, kubectl v1.36 이상, `jq`, `curl`
- [ ] bash. **새로 연 터미널 하나**에서 순서대로 실행합니다. 셸 변수와 함수를 이어서 쓰므로 중간에 터미널을 바꾸지 마세요. 새 터미널에는 전용 `KUBECONFIG`가 없어서 `kubectl`이 평소에 쓰는 클러스터로 명령을 보냅니다.
- [ ] 비어 있는 5050번 포트, 인터넷 연결, 디스크 여유 3GB

Docker Engine 29를 새로 설치하면 기본이 되는 containerd 이미지 저장소에서는 이 실습을 시험하지 않았습니다. `docker info`의 `driver-type`에 `io.containerd.snapshotter.v1`이 보이면 그 환경입니다.

**예상 출력의 값.** 직접 만든 이미지의 `sha256:` 값, 컨테이너 ID, 날짜는 여러분의 화면에서 다릅니다. **값 자체가 아니라 서로 같은지 다른지**를 보세요. 다이제스트로 고정해 받는 Alpine 이미지의 값은 같습니다. 다만 단계 5의 "Syft가 읽은" 값은 컴퓨터의 CPU에 따라 달라집니다.

## 단계 0: 레지스트리와 클러스터

로컬 레지스트리와 kind 클러스터를 띄웁니다. 받는 이미지는 모두 다이제스트로 고정했습니다.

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

kind 노드도 컨테이너라서 노드에게 `localhost`는 노드 자신입니다. 노드가 `localhost:5050`을 보면 레지스트리 컨테이너로 가도록 [알려 줍니다](https://kind.sigs.k8s.io/docs/user/local-registry/). Syft는 레지스트리 컨테이너의 네트워크에 붙여 실행합니다. 이러면 여러분의 컴퓨터, 노드, Syft가 **같은 이름** `localhost:5050/…`을 쓰므로 Pod의 imageID를 고치지 않고 그대로 검사할 수 있습니다.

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

예상 출력입니다. `Ready`이면 다음으로 갑니다.

```text
Application:   syft
Version:       1.58.0
NAME                    STATUS   ROLES           AGE   VERSION
pkg-lab-control-plane   Ready    control-plane   20s   v1.37.0
```

::: tip 레지스트리 없이 kind load를 쓰면?
`kind load`로 이미지를 넣어도 Pod는 뜹니다. 하지만 imageID가 레지스트리의 다이제스트와 다르게 나옵니다. 단계 6에서 직접 봅니다.
:::

## 단계 1: 이미지 만들기

Dockerfile 하나로 이미지를 여러 가지 만듭니다. `make-package`는 패키지 파일을 만드는 중간 단계입니다.

| 대상 | 내용 |
|---|---|
| `installed` | `lab-tool`을 **패키지로 설치** |
| `without` | `lab-tool` 없음 |
| `copied` | `lab-tool` **파일만 복사** |
| `erased` | 설치한 뒤 **패키지 기록을 삭제** |
| `loaded` | 설치함. 단계 6에서 레지스트리를 거치지 않고 노드에 넣음 |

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

`--provenance=false`는 빌드 정보를 담은 매니페스트를 덧붙이지 않게 합니다. 붙이면 플랫폼이 하나여도 태그가 인덱스를 가리켜 처음부터 다이제스트가 두 겹이 됩니다. 두 겹인 경우는 단계 5에서 따로 봅니다.

## 단계 2: 레이어 안의 기록과 Syft의 목록

레지스트리에서 매니페스트를 받고, 맨 위 레이어를 내려받아 안을 봅니다.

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

프로그램(`usr/bin/lab-tool`)과 기록(`var/lib/dpkg/status`)이 같은 레이어에 있습니다. 컨테이너를 한 번도 실행하지 않고 읽었습니다.

이제 Syft에게 목록을 만들게 합니다.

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

패키지 79개 중 하나로 `lab-tool`이 나왔고, 근거는 방금 본 그 기록 파일입니다. Alpine 이미지는 어떨까요?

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

배포판마다 파일의 자리와 모양은 다르지만 원리는 같습니다. `P:`는 이름, `V:`는 버전입니다.

## 단계 3: 기록이 없을 때

세 이미지에서 `lab-tool`을 실행해 보고, Syft의 목록과 비교합니다. **셋 다 실행되는데 목록도 셋 다 같을까요?**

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

- `copied`: 파일은 있지만 기록이 없어 빠졌습니다. 나머지 78개가 멀쩡해서 목록만 보면 이상한 점이 없습니다.
- `erased`: 79개가 7개로 줄었습니다. `dpkg-db-cataloger`가 사라지고, 실행 파일의 내용을 보고 알아낸 것만 남았습니다. 프로그램은 그대로인데 **기록 파일 하나를 지워** 생긴 일입니다.

지운 기록은 정말 없어졌을까요? 맨 위 레이어와 모든 레이어를 봅니다.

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

맨 위 레이어에는 "아래의 `status`를 가려라"라는 표시(`.wh.status`)만 있습니다. 원래 기록은 아래 레이어에 남아 있어서 `--scope all-layers`로 보면 다시 나옵니다.

## 단계 4: 태그를 옮기고 Pod를 비교하기

`app:1.0`으로 Pod `old`를 띄웁니다. 그다음 **같은 태그**로 `lab-tool`이 없는 이미지를 올리고 Pod 두 개를 더 띄웁니다. `cached`는 기본 정책으로, `new`는 항상 레지스트리에 확인하는 정책으로 띄웁니다.

```bash
kubectl run old --image="$REG/app:1.0"
kubectl wait --for=condition=Ready pod/old --timeout=60s

push without app:1.0

kubectl run cached --image="$REG/app:1.0"
kubectl wait --for=condition=Ready pod/cached --timeout=60s
kubectl run new --image="$REG/app:1.0" --image-pull-policy=Always
kubectl wait --for=condition=Ready pod/new --timeout=60s
```

실행하기 전에 예상해 보세요. 세 Pod 중 `lab-tool`이 든 것은 어느 것일까요?

```bash
kubectl get pods -o custom-columns='POD:.metadata.name,PULL:.spec.containers[0].imagePullPolicy,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
```

```text
POD      PULL           IMAGE                    IMAGE_ID
cached   IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d692dfd17a9aed1c907775fc3bbb1877e0b4613ae6fcf6dca54f2eec160
new      Always         localhost:5050/app:1.0   localhost:5050/app@sha256:00f50f0ef6aab4b010940d26a5cd694719a88a1d0eb3d1f3bb1df656a6a4a43c
old      IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d692dfd17a9aed1c907775fc3bbb1877e0b4613ae6fcf6dca54f2eec160
```

`IMAGE`는 셋 다 같습니다. `IMAGE_ID`는 `new`만 다릅니다. `cached`는 태그가 옮겨 간 뒤에 떴지만, 노드에 이미 `app:1.0`이 있어 레지스트리에 묻지 않고 옛 이미지를 썼습니다.

태그로 찾을 때와 `old`의 imageID로 찾을 때를 비교합니다. 마지막 줄은 그 다이제스트의 매니페스트를 받아 직접 해시를 계산한 값입니다.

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

태그로 찾으면 "0개"입니다. 지금 태그가 가리키는 이미지에 대해서는 맞는 답이지만, **실행 중인 `old`에 대해서는 틀린 답**입니다. 계산한 해시는 위 표에서 `old`의 `IMAGE_ID`에 있는 값과 같습니다. 다이제스트는 누가 붙인 이름이 아니라 내용에서 나온 값입니다.

`old`의 이미지는 이제 레지스트리에서 태그가 없습니다. 태그가 있는 이미지만 훑으면 바로 이 이미지를 놓칩니다.

## 단계 5: 다이제스트가 두 겹인 이미지

여러 아키텍처를 지원하는 공개 Alpine 이미지로 Pod를 띄우고 다이제스트를 비교합니다.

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

Pod의 imageID는 **인덱스**의 다이제스트이고, Syft가 읽은 것은 그 안의 **arm64 매니페스트**입니다. x86_64 컴퓨터에서는 `amd64` 줄의 값이 나와야 합니다. SBOM에 `read by Syft` 값만 적어 두면 Pod의 imageID와 맞지 않습니다. 그래서 `asked for`, 즉 요청한 다이제스트도 함께 남겨야 합니다.

## 단계 6: 레지스트리를 거치지 않은 이미지

나머지 Pod를 띄웁니다. `loaded`는 레지스트리에 올리지 않고 `kind load`로 노드에 바로 넣습니다.

```bash
docker build -q --load --provenance=false --target loaded -t pkg-lab-loaded:1.0 "$LAB_DIR" > /dev/null
kind load docker-image pkg-lab-loaded:1.0 --name pkg-lab
kubectl run loaded --image=pkg-lab-loaded:1.0
kubectl run copied --image="$REG/copied:1.0"
kubectl run erased --image="$REG/erased:1.0"
kubectl wait --for=condition=Ready pod/loaded pod/copied pod/erased --timeout=60s
kubectl get pods loaded copied -o custom-columns='POD:.metadata.name,IMAGE_ID:.status.containerStatuses[0].imageID'
```

예상 출력의 끝부분입니다.

```text
POD      IMAGE_ID
loaded   docker.io/library/import-2026-12-26@sha256:b1091f0396e30d848e5c70a28f53626136b6bbf69ce284077d63a5d86a837097
copied   localhost:5050/copied@sha256:edb3687287908f307ef2852c66b71906b50dd2dedeb43689f9cdd72c687b71ac
```

`loaded`의 imageID는 노드에 넣을 때 만들어진 이름입니다. `docker.io`로 시작하지만 Docker Hub에 이런 이미지는 없습니다. 이 값만으로는 어디에서 이미지를 받아 검사해야 할지 알 수 없습니다.

::: warning 같은 내용의 이미지가 이미 노드에 있을 때
검증하면서 한 가지를 더 봤습니다. 내용이 완전히 같은 이미지를 먼저 `kind load`로 넣고 나서 `localhost:5050/…` 이름으로 Pod를 띄우자, 그 Pod의 imageID에도 `import-…`가 나왔습니다. imageID의 저장소 이름이 `spec`의 이름과 다를 수 있다는 뜻입니다. 이 실습에서는 `loaded`의 내용을 일부러 다르게 만들어 이 일을 피했습니다.
:::

## 단계 7: 목록과 Pod를 잇기

지금까지의 조각을 모읍니다. 끝나지 않은 Pod의 imageID와 노드의 아키텍처를 모으고, 그 조합마다 한 번씩 검사해 답을 붙입니다. 단계 5의 Alpine처럼 imageID가 인덱스이면 아키텍처를 알려 줘야 노드가 실제로 쓰는 이미지를 읽습니다. 알려 주지 않으면 Syft를 실행한 컴퓨터의 CPU를 따릅니다. `answer` 함수는 이미지를 읽지 못했거나 패키지 기록이 없으면 "없음"이 아니라 `unknown`으로 답합니다.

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

줄마다 뜻을 읽어 보세요.

- `old`, `cached`: 있습니다. 태그로 찾았을 때는 나오지 않던 답입니다.
- `new`, `multi`: 목록에 없고, 실제로도 없습니다.
- `erased`, `loaded`: 둘 다 `lab-tool`이 **들어 있습니다.** `unknown`을 "없음"으로 적었다면 놓쳤을 것입니다.
- `copied`: `lab-tool`이 들어 있는데 `not listed`입니다. **이 방법으로는 알아낼 수 없는 경우**입니다. "목록에 없음"과 "없음"을 나눠 말해야 하는 이유입니다.

::: warning 실제 클러스터에서는 네임스페이스를 모두 보세요
위 명령은 실습 Pod가 있는 `default` 네임스페이스만 봅니다. 다른 네임스페이스는 **아무 말 없이 빠집니다.** 실제로 찾을 때는 `kubectl get nodes,pods -A`로 바꾸세요. 노드를 조회할 권한도 필요합니다. 비공개 레지스트리의 이미지는 Syft에 읽기 권한을 주지 않으면 `unknown`이 됩니다.
:::

이 함수는 Debian, Alpine, RPM 계열의 기록만 확인합니다. 언어별 패키지를 찾을 때는 기준을 바꿔야 합니다.

## 단계 8: 실행 중인 컨테이너에 설치하기

`new`에는 `lab-tool`이 없습니다. 실행 중인 컨테이너 안에 직접 설치하면 목록이 바뀔까요?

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

예상 출력의 끝부분입니다.

```text
inside the container: installed 1.0-1
in the image's list:  not listed
imageID:              sha256:00f50f0ef6aab4b010940d26a5cd694719a88a1d0eb3d1f3bb1df656a6a4a43c
```

컨테이너 안에서는 설치됐는데 이미지의 목록에는 없습니다. 설치한 파일은 이 컨테이너의 쓰기 레이어에만 있고, 이미지와 imageID는 단계 4와 같습니다.

## 단계 9: 버전 비교의 함정

마지막으로 버전입니다. 블로그가 다룬 `anacron` 패키지의 백도어([CVE-2026-159651](https://security-tracker.debian.org/tracker/CVE-2026-159651))에서 Debian sid의 수정 버전은 `2.3-53.1`, Ubuntu 26.10의 수정 버전은 [`2.3-50ubuntu1.1`](https://ubuntu.com/security/notices/USN-9926-1)입니다. 패키지를 받지 않고 **버전 글자만** dpkg의 규칙으로 비교합니다.

```bash
docker run --rm "$DEBIAN" sh -c '
  if dpkg --compare-versions 2.3-50ubuntu1.1 lt 2.3-53.1; then echo "2.3-50ubuntu1.1 is lower than 2.3-53.1"; fi'
```

```text
2.3-50ubuntu1.1 is lower than 2.3-53.1
```

이미 고친 Ubuntu 버전이 Debian의 수정 버전보다 낮습니다. "`2.3-53.1`보다 낮으면 위험"이라는 규칙 하나로 모든 이미지를 판정하면 고친 Ubuntu를 잘못 짚습니다. 수정 버전은 배포판마다 따로 확인하세요.

## 정리

이 실습이 만든 것만 지웁니다. 만든 이미지에는 `pkg-lab=true`라는 라벨을 붙여 두었으므로 그 라벨로 골라 지웁니다.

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

마지막 두 명령은 **남은** 컨테이너와 이미지를 보여 줍니다. 위처럼 제목 줄만 나오면 모두 지워진 것입니다. 이 터미널은 닫아도 됩니다.

내려받은 Debian, Alpine, Syft, 레지스트리, kind 노드 이미지는 다른 작업에서 쓰고 있을 수 있어 지우지 않았습니다. kind가 만든 Docker 네트워크 `kind`와 빌드 캐시도 남습니다. 필요 없다면 `docker image ls`로 확인한 뒤 직접 지우세요.

## 결과 정리

여러분의 결과로 빈칸을 채워 보세요. 두 답 모두 단계 7처럼 "있음", "목록에 없음", "확인 불가" 중 하나로 적습니다.

| Pod | 실제로 `lab-tool`이 이미지에 있나 | 태그로 찾은 답 | imageID로 찾은 답 |
|---|---|---|---|
| `old` | | | |
| `new` | | | |
| `copied` | | | |
| `erased` | | | |

<details>
<summary>예시 답 보기</summary>

| Pod | 실제로 `lab-tool`이 이미지에 있나 | 태그로 찾은 답 | imageID로 찾은 답 |
|---|---|---|---|
| `old` | 있음 | 목록에 없음 (다른 이미지를 봄) | **있음** |
| `new` | 없음 | 목록에 없음 | 목록에 없음 |
| `copied` | 있음 | 목록에 없음 (놓침) | 목록에 없음 (놓침) |
| `erased` | 있음 | 확인 불가 | 확인 불가 |

답이 바뀐 것은 `old` 하나입니다. imageID는 **어느 이미지를 볼지**를 바로잡아 줍니다. 기록이 없는 문제까지 풀어 주지는 않습니다. `copied`와 `erased`는 태그가 옮겨 가지 않았으므로 어느 쪽으로 찾아도 같은 이미지이고, 답도 같습니다. 단계 3에서 `erased`의 `lab_tool`이 0이었던 것은 "없음"이 아니라 "확인 불가"로 읽어야 합니다.

</details>

## 검증 범위

2026년 12월 26일에 이 문서의 `bash` 블록 17개를 뽑아 위 검증 환경에서 처음부터 끝까지 순서대로 실행하고 그 출력을 옮겼습니다. 이미지를 미리 받아 둔 상태였습니다. 이 컴퓨터는 buildx 빌더가 여러 개라서 환경 변수 `BUILDX_BUILDER=default`를 미리 두고 실행했습니다.

x86_64 Linux, macOS, Windows에서는 실행해 보지 않았습니다. Docker의 containerd 이미지 저장소를 켠 환경도 시험하지 않았습니다.

EKS와 ECR에서 같은 문제를 찾는 방법과 걸린 시간은 [블로그의 실측](https://blog.atomai.click/backdoored-package-locator/)에 있습니다.

## 다음 단계

- [컨테이너 이미지 속 패키지 목록의 원리 퀴즈](../../quizzes/security/19-image-package-records-quiz.md)
- 이미지를 빌드할 때 SBOM을 만들어 서명하고 보관하는 방법은 [컨테이너 이미지 보안](../../security/07-image-security.md#sbom과-attestation)을 보세요.
