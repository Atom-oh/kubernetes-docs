# Principles of Package Lists in Container Images

> **Supported Versions**: Kubernetes v1.37; examples from containerd 2.3 and Syft 1.58.0\
> **Last Updated**: December 26, 2026

You hear that a package has a problem. You scan `app:1.0` in your registry, and the package is not there. **Does that mean the Pods running `app:1.0` are safe too?**

You do not know yet. A tag is a label that can be moved to another image, so the image you just scanned and the image the Pod is running may differ. Besides, a scanner's list mostly comes from reading a **record** left inside the image. Without the record, things that are present can be missing from the list. This document follows where the list comes from, then shows how to connect it accurately to running Pods.

## What to Know First

| Concept | As much as you need here | More |
|---|---|---|
| Image, registry, tag | An image is a bundle of files and settings, a registry stores images, and a tag is a human-readable label | [Container Technology](../basics/03-container-technology.md#container-images) |
| SBOM | A list of the components in a piece of software | [SBOM and attestations in Image Security](./07-image-security.md#sbom-and-attestations) |
| Package manager | A tool that installs programs and writes down what it installed, such as `dpkg` on Debian and `apk` on Alpine | Section 2 below |

## At a Glance

This is the state after the tag `app:1.0` moved from image A to image B. Both Pods show the same tag, but they run different images.

![The tag app:1.0 used to point at image A and now points at image B. Layer 2 of image A holds lab-tool and its dpkg record; layer 2 of image B holds only a note file. An SBOM tool reads the record, so the list for digest A includes lab-tool 1.0-1 and the list for digest B does not. Pods old and new both have the image app:1.0, but the imageID of old is A and the imageID of new is B. Lists and Pods are matched by equal digest.](../.gitbook/assets/en-security-19-image-package-records-0.svg)

## 1. An image is layers and a config

An image is not one solid file. In the [OCI image specification](https://github.com/opencontainers/image-spec/blob/main/manifest.md), an image for one platform has three parts.

| Part | What it holds |
|---|---|
| **Layers** | Compressed archives of file additions, changes and deletions. Stacked from bottom to top, they become the file system the container sees |
| **Config** | JSON with the command to run, environment variables, CPU architecture and so on |
| **Manifest** | JSON with the digests of the two above: "this image is this config and these layers" |

There is no separate "package list" field. So where does the list that tools show come from?

## 2. The package record is also a file in a layer

When a package manager installs something, it puts the program's files in place and **also writes down what it installed, in a file**. It needs to know this later, to update or remove the package.

| Distribution | Record file |
|---|---|
| Debian, Ubuntu | [`/var/lib/dpkg/status`](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html#FILES) |
| Alpine | [`/lib/apk/db/installed`](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk.8.scd) |
| Amazon Linux, RHEL | A database file under [`/var/lib/rpm` or a similar path](https://github.com/anchore/syft/blob/v1.58.0/syft/pkg/rpm.go). The location and format vary by version, and it is not plain text, so you read it with `rpm -qa` |

When an image build runs `RUN dpkg -i …` or `RUN apt-get install …`, the changed record file goes into that layer along with the program. This is what the top layer of the image from the [lab](../labs/security/19-image-package-records-lab.md) contains.

```text
usr/bin/lab-tool
var/lib/dpkg/info/lab-tool.list
var/lib/dpkg/info/lab-tool.md5sums
var/lib/dpkg/status
```

`status` is readable text.

```text
Package: lab-tool
Status: install ok installed
Maintainer: lab <lab@example.invalid>
Architecture: all
Version: 1.0-1
```

Two things follow from the record being an ordinary file. The list can be read **without running the image**, and, like any ordinary file, the record can be **missing or deleted**.

## 3. An SBOM tool finds the record and reads it

A tool such as [Syft](https://github.com/anchore/syft) stacks the layers into the final file system, then looks for record files in their agreed locations. Syft calls the part responsible for each kind of record a **cataloger**. For example, `dpkg-db-cataloger` looks for [paths that end in `lib/dpkg/status`](https://github.com/anchore/syft/blob/v1.58.0/syft/pkg/cataloger/debian/cataloger.go), and `apk-db-cataloger` looks for `lib/apk/db/installed`.

This is the result for the lab image, reduced to the fields we need. `record` is Syft's `locations[0].path`. `foundBy` and `record` tell you **what the claim is based on**.

```json
{
  "name": "lab-tool",
  "version": "1.0-1",
  "foundBy": "dpkg-db-cataloger",
  "purl": "pkg:deb/debian/lab-tool@1.0-1?arch=all&distro=debian-13.8",
  "record": "/var/lib/dpkg/status"
}
```

To hand the result to another tool, you write it in a standard format such as [SPDX](https://spdx.github.io/spdx-spec/v2.3/) or [CycloneDX](https://cyclonedx.org/specification/overview/). A format is an agreement about **how to write the list down**. Writing it as SPDX does not fill in a missing package.

## 4. Without a record, a package can be missing from the list

We put the same program, `lab-tool`, into images in three ways and read them with Syft. `lab-tool` runs fine in all three containers.

| Image | How it was added | Packages in the list | `lab-tool` |
|---|---|---|---|
| `app` | Installed as a package | 79 | Listed |
| `copied` | Only the file, with `COPY` | 78 | **Missing** |
| `erased` | Installed as a package, then `/var/lib/dpkg/status` deleted | 7 | **Missing** |

*Results from the lab environment (based on Debian 13, Linux arm64, Syft 1.58.0). We ran it twice and the counts were the same.*

**`copied` is the more dangerous case.** The other 78 packages appear as usual, so nothing in the list looks wrong. Images that copy in a downloaded binary, or install one with `curl`, belong here.

`erased` shows 7 packages rather than 0 because Syft also looks at other clues. It [recognizes some well-known programs by patterns in the file](https://oss.anchore.com/docs/capabilities/binary/), and it reads notes with the package name embedded in executables ([ELF package notes](https://uapi-group.org/specifications/specs/package_metadata_for_executable_files/)) when they exist. Go binaries and npm or pip packages carry records of their own. So "no record means it is always missing" is not accurate. **"It is missing when there is no clue the tool understands"** is. `lab-tool`, a shell script we wrote ourselves, has no such clue.

::: tip A deleted file remains in the lower layer
Layers only stack; they do not edit the layers below. Deleting a file in an upper layer creates a [whiteout](https://github.com/opencontainers/image-spec/blob/main/layer.md#whiteouts) such as `.wh.status`. By default Syft looks only at the final view (`squashed`). When we looked at every layer with `--scope all-layers`, all 79 packages including `lab-tool` came back for `erased` as well. In exchange, this option also shows things that were already deleted and can no longer run. If a multi-stage build copies only the final result, the earlier layers are not in the image at all, so this does not help.
:::

### Not listed ≠ not in the image

It is therefore safer to split the answer into three.

- **Found**: it is in the list.
- **Not listed**: the package record was read and it is not there. Files that were not installed as packages are still unknown.
- **Unknown**: the image could not be read, or it has no package record at all. Do not write this down as "absent".

### The list knows only what existed when the image was built

Anything installed inside a container after it starts goes into [the container's writable layer](../basics/03-container-technology.md#layer-management-through-overlayfs). The image does not change, so neither does its digest or a list made from it. In the lab, we installed a package in a running Pod. `dpkg-query` inside the container answered `installed`, but the list for the same imageID never showed it. Changes at run time have to be observed with [runtime security](./08-runtime-security.md) tools.

## 5. Tags move; digests are determined by content

In a registry, a **tag** is a [pointer](https://github.com/opencontainers/distribution-spec/blob/main/spec.md#definitions) to a manifest. Pushing a new image with the same tag moves the pointer. The old image does not disappear right away. It only loses its label.

A **digest** is different. It is the [result of putting the manifest's bytes through a hash function](https://github.com/opencontainers/image-spec/blob/main/descriptor.md#digests). Nobody assigns it; it is computed. The manifest contains the digests of the config and the layers, so changing even one file in a layer changes the layer's digest, which changes the content of the manifest, which changes the image's digest.

```text
file changes → layer digest changes → manifest content changes → image digest changes
```

In the lab you download a manifest from the registry and run it through `sha256sum`. The result is exactly the value in the Pod's imageID.

You can also configure a registry to [refuse tag changes](../container-registry/04-best-practices.md). Still, a tag relies on the registry's settings, while a digest relies on the content itself.

## 6. image and imageID in a Pod

A Pod names its image in several places.

| Field | Meaning |
|---|---|
| `spec.containers[].image` | The **request**: "start this from the image with this name" |
| `status.containerStatuses[].image` | The name of the running image. The runtime resolved it, so it [may differ](https://pkg.go.dev/k8s.io/api/core/v1#ContainerStatus) from the request |
| `status.containerStatuses[].imageID` | The **result**: the ID of the image the runtime actually used |

In the lab we pushed `app:1.0`, started `old`, pushed a different image with the same tag, and started two more Pods.

```text
POD      PULL           IMAGE                    IMAGE_ID (shortened)
old      IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d…
cached   IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d…
new      Always         localhost:5050/app:1.0   localhost:5050/app@sha256:00f50f…
```

Judging by `IMAGE`, all three are the same. Yet `cached` runs the old image even though it started **after** the tag moved. For tags other than `:latest`, the [default policy is `IfNotPresent`](https://kubernetes.io/docs/concepts/containers/images/#imagepullpolicy-defaulting), so a node that already has an image with that name does not pull it again. If nodes pulled the image at different times, even Pods of one Deployment can differ.

Scanning by tag looks at the image in the registry now. Only a search by imageID reveals that `old` and `cached` contain `lab-tool`. The [blog's measurements](https://blog.atomai.click/backdoored-package-locator/#images) (in Korean) show the same. On EKS 1.37 (2 arm64 nodes, Seoul Region, December 26, 2026, Syft 1.58.0), searching by tag missed the one image whose tag had moved, while searching by the Pod's imageID found it in all 5 runs.

### Several values are called an image ID

Different tools use "image ID" for different things. [The OCI specification](https://github.com/opencontainers/image-spec/blob/main/config.md#imageid) notes that implementations have diverged and no longer defines the value.

| Where you see it | What it referred to in our environment |
|---|---|
| A Pod's `imageID` | `repository@digest`: the manifest or index requested from the registry |
| `IMAGE ID` in `crictl images`, `source.metadata.imageID` in Syft JSON | The digest of the **config** |
| `source.metadata.manifestDigest` in Syft JSON | The manifest of the platform that was actually read |

The config digest is not the value to compare with a Pod's `imageID`. The runtime decides what imageID looks like, so it can differ in other environments. For example, an image loaded with `kind load`, without a registry, showed up as `docker.io/library/import-2026-12-26@sha256:…` (the date is the day it was loaded). No registry has an image with that name, so it cannot be scanned as is. That is why the lab uses a local registry.

### A multi-architecture image has two levels of digests

The tag of an image that supports both amd64 and arm64 points not at a manifest but at an [**index**](https://github.com/opencontainers/image-spec/blob/main/image-index.md). The index is a list that says "this manifest for amd64, that manifest for arm64", and it has a digest of its own.

```text
alpine:3.24.1 → index sha256:28bd5f…            ← the Pod's imageID
                 ├─ amd64 manifest sha256:79ff19…
                 └─ arm64 manifest sha256:e7a1a9…   ← the image Syft actually read
```

The Pod was on an arm64 node, yet its imageID showed the digest of the index. If the SBOM records only the manifest's digest, the two values differ and you get **"no matching list"**. The index digest alone, in turn, does not tell you which architecture a list is for. When you store a list, record **the digest you asked for, the digest that was actually read, and the architecture** together.

## 7. Connect the lists to running Pods

Now the two pieces can be joined. The key that joins them is the **digest**.

1. **Collect the imageIDs from the Pods.** You need every namespace, so use `kubectl get pods -A`. Look at `initContainerStatuses` and `ephemeralContainerStatuses` as well as the main containers.
2. **Prepare a list for each combination of imageID and node architecture.** If the imageID is an index, the image that runs depends on the node's CPU. Tell Syft the architecture of **the node the Pod is on**, as in `--platform linux/arm64`. Use the SBOM saved at build time if there is one. Otherwise scan that digest now.
3. **Search by package name and attach the answer to the Pods.** Compare names for an exact match, and leave anything you could not read as "unknown".

[The final table in the lab](../labs/security/19-image-package-records-lab.md#step-7-connect-the-lists-to-pods) is the result of this procedure.

| Easy to miss | Why |
|---|---|
| Images without a tag | An old image that lost its tag may be running right now |
| Images already deleted from the registry | A Pod can keep running from the copy on its node. Without a saved SBOM, the answer is "unknown" |
| Images mounted as [image volumes](https://kubernetes.io/docs/tasks/configure-pod-container/image-volumes/) | They do not appear in the container's imageID. The feature that writes their digest to the volume status (`ImageVolumeWithDigest`) is [alpha and off by default](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/features/kube_features.go) in v1.37. Normally you see only the request in `spec.volumes[].image.reference`, so if that is a tag, the answer is "unknown" |
| Packages installed on the node | They are files on the node, not in a Pod's image. Check [on the node](../kernel/06-installed-vs-running-kernel.md#where-to-look) separately |

This answers "which Pods **contain** it". A package list cannot tell you whether the program ran or was abused. For what to do after you find it, follow [Response to suspected compromise](./13-defense-in-depth-incident-response.md#_6-response-to-suspected-compromise).

## 8. Do not judge safety by the version alone

Is a package dangerous if its version is lower than "the fixed version", and safe if it is higher? For distribution packages, not necessarily.

Instead of moving to a new release, distributions often **carry only the fix back to the version they already ship**. Debian [explains that it does this](https://www.debian.org/security/faq#version) so that a stable release changes as little as possible. A package can therefore already be fixed even though its number is lower than the upstream project's fixed version.

The backdoor in the `anacron` package covered in the blog ([CVE-2026-159651](https://security-tracker.debian.org/tracker/CVE-2026-159651)) is an example. Debian sid was fixed in `2.3-53.1`, and Ubuntu 26.10 in [`2.3-50ubuntu1.1`](https://ubuntu.com/security/notices/USN-9926-1). By the rules of `dpkg --compare-versions`, Ubuntu's fixed version is the lower one. A single rule, "anything below `2.3-53.1` is dangerous", wrongly flags the Ubuntu package that is already fixed. Conversely, a higher number can still have other defects.

- Compare with the fixed version in **that distribution's security notice**. `distro=debian-13.8` in the SBOM's purl is a clue to which notice to read.
- Do not compare alphabetically. Use **the package manager's own rules**, such as `dpkg --compare-versions`.

## What to Look At

| Question | Where to look | What it cannot tell you |
|---|---|---|
| Which image does this tag point at now? | The tag in the registry | The image a Pod is actually running |
| Which image is this Pod running? | `imageID` in `status` | The packages inside it |
| Which packages does the image record? | The SBOM for that digest | Files copied without a record, changes after start |
| Which packages are installed in the container now? | `dpkg-query`, `apk info` or `rpm -q` inside the container | Files copied without a record. It cannot run in an image without a shell or these tools |

For the speed and blind spots of five ways to search servers and containers on AWS, and for ready-to-use commands, see [Locating servers and containers with a backdoored package](https://blog.atomai.click/backdoored-package-locator/) (in Korean). For signing an SBOM and keeping it with the image, see [Image Security](./07-image-security.md#sbom-and-attestations).

## Check Your Understanding

You scanned every tag in the registry and the package in question did not appear. Can you say that no running Pod has it?

<details>
<summary>Show Answer</summary>

Not yet. A Pod may be running an old image that lost its tag, or an image from another registry. Collect the Pods' `imageID` values and look at the lists for those digests. If it is not there either, you can say "not listed". This method cannot reveal files that were not installed as packages, or anything installed after the container started.

</details>

## Try It Yourself

- [Image Package Lists and Pods Lab](../labs/security/19-image-package-records-lab.md): on a local kind cluster, delete a record, move a tag, and search by imageID.
- [Practice reading output with the quiz](../quizzes/security/19-image-package-records-quiz.md)

## References

- OCI image specification: [manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md) · [index](https://github.com/opencontainers/image-spec/blob/main/image-index.md) · [layer](https://github.com/opencontainers/image-spec/blob/main/layer.md) · [config](https://github.com/opencontainers/image-spec/blob/main/config.md) · [digests](https://github.com/opencontainers/image-spec/blob/main/descriptor.md#digests)
- [OCI distribution specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md)
- Kubernetes: [Images](https://kubernetes.io/docs/concepts/containers/images/) · [ContainerStatus API](https://pkg.go.dev/k8s.io/api/core/v1#ContainerStatus)
- Package records: [dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html) · [apk(8)](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk.8.scd) · [apk package fields](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk-package.5.scd)
- SBOM: [Syft catalogers](https://oss.anchore.com/docs/guides/sbom/catalogers/) · [Syft binary analysis](https://oss.anchore.com/docs/capabilities/binary/) · [SPDX 2.3](https://spdx.github.io/spdx-spec/v2.3/) · [CycloneDX](https://cyclonedx.org/specification/overview/)
- [Debian security FAQ](https://www.debian.org/security/faq)
- Measurements and commands: [Locating servers and containers with a backdoored package](https://blog.atomai.click/backdoored-package-locator/) (in Korean)
