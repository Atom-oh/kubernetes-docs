# 容器镜像中软件包列表的原理

> **支持的版本**：Kubernetes v1.37；示例使用 containerd 2.3 和 Syft 1.58.0\
> **最后更新**：2026年12月26日

你听说某个软件包存在问题。你扫描了容器镜像仓库中的 `app:1.0`，却没有找到这个软件包。**这是否意味着运行 `app:1.0` 的 Pod 也很安全？**

目前还无法确定。标签只是一个可以指向其他镜像的标记，因此你刚扫描的镜像可能与 Pod 正在运行的镜像不同。此外，扫描器列出的内容大多来自它读取的镜像内部的一份**记录**。如果没有这份记录，实际存在的内容也可能不会出现在列表中。本文将追踪这份列表的来源，然后说明如何准确地将它与正在运行的 Pod 对应起来。

## 首先要了解的内容

| 概念 | 这里需要了解的内容 | 更多信息 |
|---|---|---|
| 镜像、容器镜像仓库、标签 | 镜像是一组文件和设置，容器镜像仓库存储镜像，标签是便于人阅读的标记 | [容器技术](../basics/03-container-technology.md#container-images) |
| SBOM | 软件组件清单 | [镜像安全中的 SBOM 和证明](./07-image-security.md#sbom-and-attestations) |
| 软件包管理器 | 用于安装程序并记录所安装内容的工具，例如 Debian 上的 `dpkg` 和 Alpine 上的 `apk` | 下文第 2 节 |

## 概览

这是标签 `app:1.0` 从镜像 A 移到镜像 B 之后的情况。两个 Pod 显示的是同一个标签，但运行的是不同的镜像。

![标签 app:1.0 过去指向镜像 A，现在指向镜像 B。镜像 A 的第 2 层包含 lab-tool 及其 dpkg 记录；镜像 B 的第 2 层只包含一个说明文件。SBOM 工具会读取这份记录，因此摘要 A 的列表中包含 lab-tool 1.0-1，而摘要 B 的列表中不包含它。旧 Pod 和新 Pod 的镜像都标为 app:1.0，但旧 Pod 的 imageID 是 A，新 Pod 的 imageID 是 B。列表与 Pod 按相同的摘要进行匹配。](../.gitbook/assets/en-security-19-image-package-records-0.svg)

## 1. 镜像由多个层和一个配置组成

镜像并不是一个单独的完整文件。根据 [OCI 镜像规范](https://github.com/opencontainers/image-spec/blob/main/manifest.md)，单个平台的镜像由三个部分组成。

| 部分 | 内容 |
|---|---|
| **层** | 包含文件新增、变更和删除内容的压缩归档。从下到上叠加后，就形成容器所看到的文件系统 |
| **配置** | JSON 文件，其中包含要运行的命令、环境变量、CPU 架构等信息 |
| **清单** | JSON 文件，其中包含上述两项的摘要，也就是“这个镜像由这个配置和这些层组成” |

镜像中没有单独的“软件包列表”字段。那么工具显示的列表是从哪里来的？

## 2. 软件包记录本身也是层中的一个文件

软件包管理器安装内容时，会放置程序文件，**还会把所安装的内容记录在一个文件中**。之后更新或删除软件包时，它需要查看这份记录。

| 发行版 | 记录文件 |
|---|---|
| Debian、Ubuntu | [`/var/lib/dpkg/status`](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html#FILES) |
| Alpine | [`/lib/apk/db/installed`](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk.8.scd) |
| Amazon Linux、RHEL | [`/var/lib/rpm` 或类似路径](https://github.com/anchore/syft/blob/v1.58.0/syft/pkg/rpm.go)下的数据库文件。位置和格式会因版本而异，而且它不是纯文本，因此要用 `rpm -qa` 读取 |

镜像构建过程中运行 `RUN dpkg -i …` 或 `RUN apt-get install …` 时，变更后的记录文件会与程序一起写入该层。这就是[实验](../labs/security/19-image-package-records-lab.md)中镜像顶层所包含的内容。

```text
usr/bin/lab-tool
var/lib/dpkg/info/lab-tool.list
var/lib/dpkg/info/lab-tool.md5sums
var/lib/dpkg/status
```

`status` 是可读文本。

```text
Package: lab-tool
Status: install ok installed
Maintainer: lab <lab@example.invalid>
Architecture: all
Version: 1.0-1
```

由记录是普通文件这一点，可以得出两件事。**无需运行镜像**就能读取列表；而且和任何普通文件一样，这份记录也可能**缺失或被删除**。

## 3. SBOM 工具会查找并读取这份记录

[Syft](https://github.com/anchore/syft) 之类的工具会将各层叠加成最终文件系统，然后在约定的位置查找记录文件。Syft 将负责处理每种记录的部分称为**cataloger**。例如，`dpkg-db-cataloger` 会查找[以 `lib/dpkg/status` 结尾的路径](https://github.com/anchore/syft/blob/v1.58.0/syft/pkg/cataloger/debian/cataloger.go)，而 `apk-db-cataloger` 会查找 `lib/apk/db/installed`。

以下是实验镜像的结果，仅保留了所需字段。`record` 是 Syft 的 `locations[0].path`。`foundBy` 和 `record` 会告诉你**这项声明所依据的内容**。

```json
{
  "name": "lab-tool",
  "version": "1.0-1",
  "foundBy": "dpkg-db-cataloger",
  "purl": "pkg:deb/debian/lab-tool@1.0-1?arch=all&distro=debian-13.8",
  "record": "/var/lib/dpkg/status"
}
```

要将结果交给其他工具，可以用 [SPDX](https://spdx.github.io/spdx-spec/v2.3/) 或 [CycloneDX](https://cyclonedx.org/specification/overview/) 等标准格式来编写。格式约定的是**如何记录列表**。把列表写成 SPDX，并不会补上缺失的软件包。

## 4. 没有记录时，软件包可能不会出现在列表中

我们用三种方式将同一个程序 `lab-tool` 放进镜像，再用 Syft 读取。`lab-tool` 在这三种容器中都能正常运行。

| 镜像 | 添加方式 | 列表中的软件包数量 | `lab-tool` |
|---|---|---|---|
| `app` | 作为软件包安装 | 79 | 已列出 |
| `copied` | 只复制文件，使用 `COPY` | 78 | **缺失** |
| `erased` | 作为软件包安装，然后删除 `/var/lib/dpkg/status` | 7 | **缺失** |

*实验环境中的结果（基于 Debian 13、Linux arm64、Syft 1.58.0）。我们运行了两次，计数相同。*

**`copied` 是更危险的情况。其他** 78 个软件包照常显示，因此列表看起来没有任何异常。通过复制下载的二进制文件，或使用 `curl` 安装程序的镜像都属于这种情况。

`erased` 显示了 7 个软件包，而不是 0 个，因为 Syft 还会查看其他线索。它会[根据文件中的模式识别一些知名程序](https://oss.anchore.com/docs/capabilities/binary/)，还会读取可执行文件中嵌入软件包名称的说明（[ELF 软件包说明](https://uapi-group.org/specifications/specs/package_metadata_for_executable_files/)），前提是这些说明存在。Go 二进制文件以及 npm 或 pip 软件包各自也带有记录。因此，“没有记录就一定会缺失”并不准确。准确的说法是：“**没有工具能够识别的线索时，才会缺失**。”我们自己编写的 shell 脚本 `lab-tool` 就没有这类线索。

::: tip 被删除的文件仍留在较低层中
层只会叠加，不会修改下面的层。在上层删除文件时，会创建类似 `.wh.status` 的 [whiteout 文件](https://github.com/opencontainers/image-spec/blob/main/layer.md#whiteouts)。Syft 默认只查看最终视图（`squashed`）。当我们用 `--scope all-layers` 检查每一层时，`erased` 中的 79 个软件包（包括 `lab-tool`）也都重新出现了。不过，这个选项也会显示已删除且无法再运行的内容。如果多阶段构建只复制最终结果，那么较早的层根本不在镜像中，因此此方法无济于事。
:::

### 未列出 ≠ 镜像中不存在

因此，更安全的做法是将答案分成三种情况。

- **已发现**：列表中有此项。
- **未列出**：已读取软件包记录，但其中没有此项。未作为软件包安装的文件仍然无法确定。
- **未知**：无法读取镜像，或镜像中根本没有软件包记录。不要把这种情况记为“不存在”。

### 列表只知道构建镜像时存在的内容

容器启动后在容器内安装的任何内容都会进入[容器的可写层](../basics/03-container-technology.md#layer-management-through-overlayfs)。镜像不会改变，因此它的摘要以及根据该镜像生成的列表也不会改变。在实验中，我们在正在运行的 Pod 中安装了一个软件包。容器内的 `dpkg-query` 返回了 `installed`，但同一 imageID 对应的列表始终没有显示它。必须使用[运行时安全](./08-runtime-security.md)工具观察运行时的变更。

## 5. 标签会移动；摘要由内容决定

在容器镜像仓库中，**标签**是指向清单的一个[指针](https://github.com/opencontainers/distribution-spec/blob/main/spec.md#definitions)。用相同标签推送新镜像时，指针就会移动。旧镜像不会立即消失，只是失去了标签。

**摘要**则不同。它是[将清单的字节输入哈希函数后得到的结果](https://github.com/opencontainers/image-spec/blob/main/descriptor.md#digests)。没有人分配这个值；它是计算得出的。清单中包含配置和各层的摘要，因此即使只更改一层中的一个文件，也会改变该层的摘要，进而改变清单内容，最终改变镜像的摘要。

```text
file changes → layer digest changes → manifest content changes → image digest changes
```

在实验中，你从容器镜像仓库下载清单并用 `sha256sum` 计算摘要。结果与 Pod 的 imageID 中的值完全相同。

你也可以将容器镜像仓库配置为[拒绝标签变更](../container-registry/04-best-practices.md)。不过，标签依赖于容器镜像仓库的设置，而摘要取决于内容本身。

## 6. Pod 中的 image 和 imageID

Pod 会在多个位置记录镜像信息。

| 字段 | 含义 |
|---|---|
| `spec.containers[].image` | **请求**：“使用这个名称的镜像启动” |
| `status.containerStatuses[].image` | 正在运行的镜像名称。运行时已解析该名称，因此它[可能不同于](https://pkg.go.dev/k8s.io/api/core/v1#ContainerStatus)请求中的名称 |
| `status.containerStatuses[].imageID` | **结果**：运行时实际使用的镜像 ID |

在实验中，我们推送了 `app:1.0`，启动了 `old`，又推送了一个使用相同标签的不同镜像，然后再启动两个 Pod。

```text
POD      PULL           IMAGE                    IMAGE_ID (shortened)
old      IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d…
cached   IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d…
new      Always         localhost:5050/app:1.0   localhost:5050/app@sha256:00f50f…
```

从 `IMAGE` 来看，三个 Pod 都一样。然而，`cached` 运行的是旧镜像，尽管它是在标签移动**之后**启动的。对于 `:latest` 以外的标签，[默认策略是 `IfNotPresent`](https://kubernetes.io/docs/concepts/containers/images/#imagepullpolicy-defaulting)，因此如果某个节点已经有了同名镜像，就不会再次拉取。如果节点拉取镜像的时间不同，即使属于同一个 Deployment 的 Pod 也可能运行不同的镜像。

按标签扫描查看的是容器镜像仓库中当前的镜像。只有按 imageID 搜索，才能发现 `old` 和 `cached` 包含 `lab-tool`。[博客中的测量结果](https://blog.atomai.click/backdoored-package-locator/#images)（韩文）也显示了相同情况。在 EKS 1.37 上（2 个 arm64 节点、首尔区域、2026年12月26日、Syft 1.58.0），按标签搜索漏掉了标签已移动的那个镜像，而按 Pod 的 imageID 搜索则在全部 5 次运行中都找到了它。

### 多种值都被称为镜像 ID

不同工具对“镜像 ID”的含义各不相同。[OCI 规范](https://github.com/opencontainers/image-spec/blob/main/config.md#imageid)指出，各实现已出现分歧，因此不再定义这个值。

| 显示位置 | 在我们的环境中指代的内容 |
|---|---|
| Pod 的 `imageID` | `repository@digest`：从容器镜像仓库请求的清单或索引 |
| `crictl images` 中的 `IMAGE ID`、Syft JSON 中的 `source.metadata.imageID` | **配置**的摘要 |
| Syft JSON 中的 `source.metadata.manifestDigest` | 实际读取的平台清单 |

配置摘要不是应当与 Pod 的 `imageID` 进行比较的值。imageID 的格式由运行时决定，因此在其他环境中可能有所不同。例如，在没有容器镜像仓库的情况下使用 `kind load` 加载的镜像，会显示为 `docker.io/library/import-2026-12-26@sha256:…`（日期为加载当天）。没有任何容器镜像仓库中存在这个名称的镜像，因此无法直接扫描它。这就是实验中使用本地容器镜像仓库的原因。

### 多架构镜像包含两级摘要

同时支持 amd64 和 arm64 的镜像，其标签指向的不是清单，而是一个[**索引**](https://github.com/opencontainers/image-spec/blob/main/image-index.md)。索引是一个列表，说明“这个清单用于 amd64，那个清单用于 arm64”，并且它本身也有一个摘要。

```text
alpine:3.24.1 → index sha256:28bd5f…            ← the Pod's imageID
                 ├─ amd64 manifest sha256:79ff19…
                 └─ arm64 manifest sha256:e7a1a9…   ← the image Syft actually read
```

Pod 所在的节点是 arm64，但它的 imageID 显示的却是索引的摘要。如果 SBOM 只记录清单的摘要，两个值就会不同，于是你会得到“**没有匹配的列表**”。反过来，仅有索引摘要也无法说明列表对应哪个架构。保存列表时，应当同时记录**请求的摘要、实际读取的摘要以及架构**。

## 7. 将列表与正在运行的 Pod 对应起来

现在可以将这两部分信息关联起来了。关联两者的关键是**摘要**。

1. **收集 Pod 的 imageID**。你需要覆盖所有命名空间，因此要使用 `kubectl get pods -A`。除主容器外，还要查看 `initContainerStatuses` 和 `ephemeralContainerStatuses`。
2. **为每种 imageID 与节点架构组合准备一份列表**。如果 imageID 是索引，实际运行的镜像就取决于节点的 CPU 架构。将 **Pod 所在节点的架构**告知 Syft，例如使用 `--platform linux/arm64`。如果有构建时保存的 SBOM，就使用它；否则现在扫描该摘要。
3. **按软件包名称搜索，并将结果关联到 Pod**。进行精确名称匹配；无法读取的内容应标记为“未知”。

[实验中的最终表格](../labs/security/19-image-package-records-lab.md#step-7-connect-the-lists-to-pods)展示了这一流程的结果。

| 容易忽略的情况 | 原因 |
|---|---|
| 没有标签的镜像 | 失去标签的旧镜像此刻可能仍在运行 |
| 已从容器镜像仓库删除的镜像 | Pod 仍可使用节点上的副本继续运行。如果没有保存的 SBOM，答案就是“未知” |
| 挂载为[镜像卷](https://kubernetes.io/docs/tasks/configure-pod-container/image-volumes/)的镜像 | 它们不会出现在容器的 imageID 中。将其摘要写入卷状态的功能（`ImageVolumeWithDigest`）在 v1.37 中仍处于 [alpha 阶段且默认关闭](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/features/kube_features.go)。通常只能看到 `spec.volumes[].image.reference` 中的请求，因此如果那里使用的是标签，答案就是“未知” |
| 安装在节点上的软件包 | 它们是节点上的文件，不属于 Pod 的镜像。请[单独检查节点](../kernel/06-installed-vs-running-kernel.md#where-to-look) |

这回答的是“哪些 Pod **包含**它”。软件包列表无法告诉你程序是否运行过，或是否遭到滥用。找到软件包后该怎么做，请参阅[疑似入侵事件响应](./13-defense-in-depth-incident-response.md#_6-response-to-suspected-compromise)。

## 8. 不要只凭版本判断安全性

如果某个软件包的版本低于“修复版本”，它就有危险；如果版本更高，它就安全？对于发行版软件包，情况未必如此。

发行版往往**只把修复补丁回移到当前发布的版本中**，而不是升级到新版本。Debian [解释了这样做的原因](https://www.debian.org/security/faq#version)：尽可能减少稳定版中的变更。因此，即使软件包的版本号低于上游项目的修复版本，它也可能已经修复。

博客中介绍的 `anacron` 软件包后门（[CVE-2026-159651](https://security-tracker.debian.org/tracker/CVE-2026-159651)）就是一个例子。Debian sid 在 `2.3-53.1` 中修复了问题，Ubuntu 26.10 则在 [`2.3-50ubuntu1.1`](https://ubuntu.com/security/notices/USN-9926-1) 中修复。按照 `dpkg --compare-versions` 的规则，Ubuntu 的修复版本更低。若一概采用“低于 `2.3-53.1` 都有危险”这一规则，就会错误地将已经修复的 Ubuntu 软件包标记为有问题。反过来，更高的版本号也可能仍存在其他缺陷。

- 与**该发行版安全公告**中的修复版本进行比较。SBOM 的 purl 中 `distro=debian-13.8` 是一个线索，可帮助你确定应该查看哪份公告。
- 不要按字母顺序比较。请使用**软件包管理器自身的规则**，例如 `dpkg --compare-versions`。

## 应该查看什么

| 问题 | 查看位置 | 无法告诉你的内容 |
|---|---|---|
| 这个标签现在指向哪个镜像？ | 容器镜像仓库中的标签 | Pod 实际正在运行的镜像 |
| 这个 Pod 正在运行哪个镜像？ | `status` 中的 `imageID` | 镜像中的软件包 |
| 镜像记录了哪些软件包？ | 该摘要对应的 SBOM | 没有记录的复制文件、启动后的变更 |
| 容器当前安装了哪些软件包？ | 容器内的 `dpkg-query`、`apk info` 或 `rpm -q` | 没有记录的复制文件。如果镜像中没有 shell 或这些工具，就无法运行它们 |

如需了解在 AWS 上通过五种方法搜索服务器和容器时的速度和盲区，以及可直接使用的命令，请参阅[定位含有后门软件包的服务器和容器](https://blog.atomai.click/backdoored-package-locator/)（韩文）。如需了解如何为 SBOM 签名并将其与镜像一同保存，请参阅[镜像安全](./07-image-security.md#sbom-and-attestations)。

## 检查理解情况

你扫描了容器镜像仓库中的每个标签，却没有找到相关软件包。你能否断定没有任何正在运行的 Pod 包含它？

<details>
<summary>显示答案</summary>

还不能。Pod 可能正在运行一个已失去标签的旧镜像，也可能运行来自其他容器镜像仓库的镜像。收集 Pod 的 `imageID` 值，并查看这些摘要对应的列表。如果列表中也没有，就可以说“未列出”。这种方法无法发现未作为软件包安装的文件，也无法发现容器启动后安装的内容。

</details>

## 动手试试

- [镜像软件包列表与 Pod 实验](../labs/security/19-image-package-records-lab.md)：在本地 kind 集群中删除一条记录、移动一个标签，并按 imageID 搜索。
- [通过测验练习阅读输出](../quizzes/security/19-image-package-records-quiz.md)

## 参考资料

- OCI 镜像规范：[清单](https://github.com/opencontainers/image-spec/blob/main/manifest.md) · [索引](https://github.com/opencontainers/image-spec/blob/main/image-index.md) · [层](https://github.com/opencontainers/image-spec/blob/main/layer.md) · [配置](https://github.com/opencontainers/image-spec/blob/main/config.md) · [摘要](https://github.com/opencontainers/image-spec/blob/main/descriptor.md#digests)
- [OCI 分发规范](https://github.com/opencontainers/distribution-spec/blob/main/spec.md)
- Kubernetes：[镜像](https://kubernetes.io/docs/concepts/containers/images/) · [ContainerStatus API](https://pkg.go.dev/k8s.io/api/core/v1#ContainerStatus)
- 软件包记录：[dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html) · [apk(8)](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk.8.scd) · [apk 软件包字段](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk-package.5.scd)
- SBOM：[Syft cataloger](https://oss.anchore.com/docs/guides/sbom/catalogers/) · [Syft 二进制分析](https://oss.anchore.com/docs/capabilities/binary/) · [SPDX 2.3](https://spdx.github.io/spdx-spec/v2.3/) · [CycloneDX](https://cyclonedx.org/specification/overview/)
- [Debian 安全常见问题](https://www.debian.org/security/faq)
- 测量结果和命令：[定位含有后门软件包的服务器和容器](https://blog.atomai.click/backdoored-package-locator/)（韩文）
