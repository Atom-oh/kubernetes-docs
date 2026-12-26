# Image Package Lists and Pods Lab

> **Difficulty**: Intermediate
> **Estimated Time**: 30 minutes (about 5 minutes if you only run the commands back to back; the first run also spends time pulling images)
> **Verified With**: Docker Engine 25.0.16, kind v0.33.0 (Kubernetes v1.37.0, containerd 2.3.4), kubectl v1.36.2, Syft 1.58.0, jq 1.8.1, Linux arm64
> **Last Updated**: December 26, 2026

## Learning Objectives

- Unpack an image's layer yourself and find the package record file.
- Compare the lists of an image with an installed package, an image with only the file copied in, and an image whose record was deleted.
- Push different content under the same tag, then see the answer by tag and the answer by imageID diverge.
- Label every Pod you start in the lab "found", "not listed" or "unknown".

[Principles of Package Lists in Container Images](../../security/19-image-package-records.md) explains the reason behind each result.

## What This Lab Creates

The package to search for is `lab-tool`, a harmless one you build yourself. It contains a single script that prints its own version. The lab installs no packages on your computer, and Syft also runs in a container. The local registry listens only on `127.0.0.1`, and your usual `~/.kube/config` is not touched.

## Prerequisites

- [ ] Docker running, with buildx; [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0; kubectl v1.36 or later; `jq` and `curl`
- [ ] bash. Run the commands in order in **one newly opened terminal**. They share shell variables and functions, so do not switch terminals partway. A new terminal does not have the dedicated `KUBECONFIG`, so `kubectl` would send commands to your usual cluster.
- [ ] Port 5050 free, internet access, and 3 GB of free disk space

We did not test this lab with the containerd image store, the default on fresh installs of Docker Engine 29. You have it if `driver-type` in `docker info` shows `io.containerd.snapshotter.v1`.

**Values in the expected output.** The `sha256:` values of the images you build, container IDs and dates will differ on your screen. Look at **whether values are the same or different, not at the values themselves**. The Alpine image is pinned by digest, so its values are the same for everyone. The exception is the "read by Syft" value in step 5, which depends on your computer's CPU.

## Step 0: Registry and Cluster

Start a local registry and a kind cluster. Every image pulled here is pinned by digest.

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

A kind node is itself a container, so `localhost` on the node means the node. [Tell the node](https://kind.sigs.k8s.io/docs/user/local-registry/) to go to the registry container when it sees `localhost:5050`. Syft runs attached to the registry container's network. This way your computer, the node and Syft all use **the same name**, `localhost:5050/…`, and you can scan a Pod's imageID without editing it.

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

Expected output. Continue when the node is `Ready`.

```text
Application:   syft
Version:       1.58.0
NAME                    STATUS   ROLES           AGE   VERSION
pkg-lab-control-plane   Ready    control-plane   20s   v1.37.0
```

::: tip What if you use kind load instead of a registry?
Pods also start from images loaded with `kind load`, but their imageID differs from the digest in a registry. You will see this in step 6.
:::

## Step 1: Build the Images

One Dockerfile builds several images. `make-package` is an intermediate stage that produces the package file.

| Target | Content |
|---|---|
| `installed` | `lab-tool` **installed as a package** |
| `without` | No `lab-tool` |
| `copied` | **Only the file** of `lab-tool` copied in |
| `erased` | Installed, then **the package record deleted** |
| `loaded` | Installed. Step 6 puts it on the node without going through a registry |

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

`--provenance=false` stops the build from attaching a manifest with build information. With it, the tag would point at an index even for a single platform, giving two levels of digests from the start. Step 5 looks at that case separately.

## Step 2: The Record in the Layer and Syft's List

Get the manifest from the registry, then download the top layer and look inside.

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

The program (`usr/bin/lab-tool`) and the record (`var/lib/dpkg/status`) are in the same layer. You read both without ever running the container.

Now let Syft make the list.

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

`lab-tool` is one of 79 packages, and the evidence is the record file you just saw. What about an Alpine image?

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

The location and shape of the file differ by distribution, but the principle is the same. `P:` is the name and `V:` the version.

## Step 3: When There Is No Record

Run `lab-tool` in three images and compare with Syft's lists. **It runs in all three. Are all three lists the same?**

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

- `copied`: the file is there but has no record, so it is missing. The other 78 packages look fine, so nothing in the list seems wrong.
- `erased`: 79 packages dropped to 7. `dpkg-db-cataloger` is gone, and only what could be recognized from the contents of executables remains. The programs are unchanged; this comes from **deleting one record file**.

Is the deleted record really gone? Look at the top layer, then at all layers.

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

The top layer holds only a marker (`.wh.status`) that says "hide the `status` below". The original record is still in the lower layer, so it comes back with `--scope all-layers`.

## Step 4: Move the Tag and Compare Pods

Start the Pod `old` from `app:1.0`. Then push an image without `lab-tool` under **the same tag** and start two more Pods. `cached` uses the default policy, and `new` uses the policy that always checks the registry.

```bash
kubectl run old --image="$REG/app:1.0"
kubectl wait --for=condition=Ready pod/old --timeout=60s

push without app:1.0

kubectl run cached --image="$REG/app:1.0"
kubectl wait --for=condition=Ready pod/cached --timeout=60s
kubectl run new --image="$REG/app:1.0" --image-pull-policy=Always
kubectl wait --for=condition=Ready pod/new --timeout=60s
```

Before you run the next command, make a prediction. Which of the three Pods contain `lab-tool`?

```bash
kubectl get pods -o custom-columns='POD:.metadata.name,PULL:.spec.containers[0].imagePullPolicy,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
```

```text
POD      PULL           IMAGE                    IMAGE_ID
cached   IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d692dfd17a9aed1c907775fc3bbb1877e0b4613ae6fcf6dca54f2eec160
new      Always         localhost:5050/app:1.0   localhost:5050/app@sha256:00f50f0ef6aab4b010940d26a5cd694719a88a1d0eb3d1f3bb1df656a6a4a43c
old      IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d692dfd17a9aed1c907775fc3bbb1877e0b4613ae6fcf6dca54f2eec160
```

`IMAGE` is the same for all three. `IMAGE_ID` differs only for `new`. `cached` started after the tag moved, but the node already had `app:1.0`, so it used the old image without asking the registry.

Compare a search by tag with a search by the imageID of `old`. The last line is the hash you compute yourself from the manifest with that digest.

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

Searching by tag gives 0. That is the right answer for the image the tag points at now, but **the wrong answer for the running Pod `old`**. The computed hash equals the value in the `IMAGE_ID` of `old` in the table above. A digest is not a name someone assigned; it comes from the content.

The image of `old` no longer has a tag in the registry. If you go through tagged images only, this is exactly the image you miss.

## Step 5: An Image with Two Levels of Digests

Start a Pod from the public Alpine image, which supports several architectures, and compare the digests.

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

The Pod's imageID is the digest of the **index**, and what Syft read is the **arm64 manifest** inside it. On an x86_64 computer, the value on the `amd64` line should appear instead. If an SBOM records only the `read by Syft` value, it does not match the Pod's imageID. That is why you also need to keep `asked for`, the digest that was requested.

## Step 6: An Image That Skipped the Registry

Start the remaining Pods. `loaded` is not pushed to the registry; `kind load` puts it straight on the node.

```bash
docker build -q --load --provenance=false --target loaded -t pkg-lab-loaded:1.0 "$LAB_DIR" > /dev/null
kind load docker-image pkg-lab-loaded:1.0 --name pkg-lab
kubectl run loaded --image=pkg-lab-loaded:1.0
kubectl run copied --image="$REG/copied:1.0"
kubectl run erased --image="$REG/erased:1.0"
kubectl wait --for=condition=Ready pod/loaded pod/copied pod/erased --timeout=60s
kubectl get pods loaded copied -o custom-columns='POD:.metadata.name,IMAGE_ID:.status.containerStatuses[0].imageID'
```

The end of the expected output:

```text
POD      IMAGE_ID
loaded   docker.io/library/import-2026-12-26@sha256:b1091f0396e30d848e5c70a28f53626136b6bbf69ce284077d63a5d86a837097
copied   localhost:5050/copied@sha256:edb3687287908f307ef2852c66b71906b50dd2dedeb43689f9cdd72c687b71ac
```

The imageID of `loaded` is a name created when the image was put on the node. It starts with `docker.io`, but Docker Hub has no such image. This value alone does not tell you where to get the image to scan it.

::: warning When the node already has an image with the same content
We saw one more thing while verifying this lab. After loading an image with `kind load`, we started a Pod under a `localhost:5050/…` name whose content was exactly the same. That Pod's imageID also showed `import-…`. The repository name in imageID can therefore differ from the name in `spec`. This lab avoids it by deliberately giving `loaded` different content.
:::

## Step 7: Connect the Lists to Pods

Put the pieces together. Collect the imageID and the node architecture of every Pod that has not finished, scan each combination once, and attach the answer. When the imageID is an index, as with Alpine in step 5, Syft needs the architecture to read the image the node really uses. Without it, Syft follows the CPU of the computer it runs on. When the image cannot be read or has no package record, the `answer` function says `unknown` rather than "absent".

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

Read what each line means.

- `old`, `cached`: they have it. Searching by tag did not give this answer.
- `new`, `multi`: not listed, and actually absent.
- `erased`, `loaded`: both **contain** `lab-tool`. Had you written `unknown` down as "absent", you would have missed them.
- `copied`: it contains `lab-tool`, yet the answer is `not listed`. **This method cannot detect this case.** That is why "not listed" and "absent" must be kept apart.

::: warning In a real cluster, look at every namespace
The command above looks only at the `default` namespace, where the lab Pods are. Other namespaces are **skipped without any message**. For a real search, change it to `kubectl get nodes,pods -A`. You also need permission to read nodes. Images in a private registry come out as `unknown` unless you give Syft permission to read them.
:::

The function checks only for Debian, Alpine and RPM records. To search for language packages, change the criteria.

## Step 8: Install Inside a Running Container

`new` does not have `lab-tool`. If you install it inside the running container, does the list change?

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

The end of the expected output:

```text
inside the container: installed 1.0-1
in the image's list:  not listed
imageID:              sha256:00f50f0ef6aab4b010940d26a5cd694719a88a1d0eb3d1f3bb1df656a6a4a43c
```

It is installed inside the container but not in the image's list. The installed files exist only in this container's writable layer, and the image and its imageID are the same as in step 4.

## Step 9: The Version Comparison Trap

Last, versions. For the backdoor in the `anacron` package covered in the blog ([CVE-2026-159651](https://security-tracker.debian.org/tracker/CVE-2026-159651)), the fixed version is `2.3-53.1` on Debian sid and [`2.3-50ubuntu1.1`](https://ubuntu.com/security/notices/USN-9926-1) on Ubuntu 26.10. Without downloading any package, compare **just the version strings** by dpkg's rules.

```bash
docker run --rm "$DEBIAN" sh -c '
  if dpkg --compare-versions 2.3-50ubuntu1.1 lt 2.3-53.1; then echo "2.3-50ubuntu1.1 is lower than 2.3-53.1"; fi'
```

```text
2.3-50ubuntu1.1 is lower than 2.3-53.1
```

The Ubuntu version that is already fixed is lower than Debian's fixed version. Judging every image by the single rule "anything below `2.3-53.1` is dangerous" wrongly flags the fixed Ubuntu package. Check the fixed version for each distribution separately.

## Cleanup

Remove only what this lab created. The images you built carry the label `pkg-lab=true`, so they are selected by that label.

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

The last two commands show containers and images that **remain**. If you see only the header line, as above, everything is gone. You can close this terminal.

The downloaded Debian, Alpine, Syft, registry and kind node images are left in place because other work may use them. The Docker network `kind` that kind creates and the build cache also remain. If you do not need the images, check with `docker image ls` and remove them yourself.

## Record Your Results

Fill in the blanks from your own run. Write both answers as in step 7: "found", "not listed" or "unknown".

| Pod | Is `lab-tool` really in the image? | Answer by tag | Answer by imageID |
|---|---|---|---|
| `old` | | | |
| `new` | | | |
| `copied` | | | |
| `erased` | | | |

<details>
<summary>Show Example Answers</summary>

| Pod | Is `lab-tool` really in the image? | Answer by tag | Answer by imageID |
|---|---|---|---|
| `old` | Yes | Not listed (looked at another image) | **Found** |
| `new` | No | Not listed | Not listed |
| `copied` | Yes | Not listed (missed) | Not listed (missed) |
| `erased` | Yes | Unknown | Unknown |

Only the answer for `old` changes. The imageID corrects **which image you look at**. It does not solve the problem of a missing record. The tags of `copied` and `erased` did not move, so both searches read the same image and give the same answer. The `lab_tool` count of 0 for `erased` in step 3 should be read as "unknown", not "absent".

</details>

## Verification Scope

On December 26, 2026, we extracted the 17 `bash` blocks of this document, ran them in order from start to finish in the environment above, and copied the output. The images had been pulled beforehand. This computer has several buildx builders, so we set the environment variable `BUILDX_BUILDER=default` before the run.

We did not run the lab on x86_64 Linux, macOS or Windows. We also did not test an environment with Docker's containerd image store enabled.

For ways to search for the same problem on EKS and ECR, and how long they took, see [the measurements in the blog](https://blog.atomai.click/backdoored-package-locator/) (in Korean).

## Next Steps

- [Principles of Package Lists in Container Images Quiz](../../quizzes/security/19-image-package-records-quiz.md)
- To create, sign and keep an SBOM when you build an image, see [Container Image Security](../../security/07-image-security.md#sbom-and-attestations).
