# 容器镜像中软件包列表原则测验

本测验练习判断某个输出或状态能让你得出什么结论，以及不能得出什么结论。摘要值已缩短，例如 `sha256:A…`。相同字母表示相同的值。

1. 你正在查找有问题的软件包 `libdemo`。以下是结果。哪项判断正确？

   ```text
   $ syft registry:registry.example.com/shop/api:2.4 | grep libdemo
   (no output)

   $ kubectl get pods -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
   POD     IMAGE                              IMAGE_ID
   api-1   registry.example.com/shop/api:2.4  registry.example.com/shop/api@sha256:A…
   api-2   registry.example.com/shop/api:2.4  registry.example.com/shop/api@sha256:B…
   ```

   - A) 两个 Pod 都使用 `2.4`，而 `2.4` 不含 `libdemo`，因此都未受影响。
   - B) imageID 不同，因此容器镜像仓库已损坏。
   - C) 只检查了当前标签所指向的镜像。`sha256:A…` 和 `sha256:B…` 都需要扫描。
   - D) `api-2` 可能启动得较晚，所以只要重新扫描 `api-2` 就够了。

<details>
<summary>显示答案</summary>

**答案：C) 只检查了当前标签所指向的镜像。`sha256:A…` 和 `sha256:B…` 都需要扫描。**

**解释：**
两个使用相同标签的 Pod 正在运行不同的镜像。一个镜像在标签发生变更前拉取，另一个在变更后拉取时，就会正常出现这种情况。按标签进行的扫描最多覆盖了其中一个镜像，而且从这个输出甚至无法判断是哪一个。不要根据名称或顺序猜测；请扫描两个摘要值。

</details>

2. 你用两种范围扫描了同一个镜像。从这个表格中可以得出什么结论？

   | 范围 | 软件包数 | `dpkg-db-cataloger` 检出的数量 |
   |---|---|---|
   | `squashed`（默认） | 7 | 0 |
   | `all-layers` | 79 | 79 |

   - A) 软件包记录已在上层删除，但仍保留在较低层中。
   - B) 镜像中只安装了 7 个软件包，另外 72 个是扫描器错误。
   - C) 72 个软件包的程序文件都已删除。
   - D) 两次扫描之间镜像的摘要值发生了变化。

<details>
<summary>显示答案</summary>

**答案：A) 软件包记录已在上层删除，但仍保留在较低层中。**

**解释：**
各层只是叠加在一起。在上层删除文件会创建一个 whiteout，该文件只会从最终视图中消失。`squashed` 检查最终视图，而 `all-layers` 检查每一层。`squashed` 中的 7 个软件包是其他 cataloger 根据可执行文件的内容识别出来的。缺少记录并不意味着程序已被删除。仅凭这个表格无法判断这些程序是否仍然存在，因此请直接检查文件。

</details>

3. Dockerfile 包含以下几行。`mytool` 是一个内部编写的 shell 脚本。Syft 的列表显示了其他 78 个 Debian 软件包，却没有 `mytool`。最合理的解释是什么？

   ```dockerfile
   FROM debian:trixie-slim
   COPY mytool /usr/local/bin/mytool
   ```

   - A) 用 `COPY` 添加的文件不会进入层。
   - B) 镜像必须运行一次后，列表才会更新。
   - C) Syft 看不到 `/usr/local` 下的任何内容。
   - D) 该文件位于某个层中，但不在 dpkg 的记录里，也没有其他 Syft 能识别的线索。

<details>
<summary>显示答案</summary>

**答案：D) 该文件位于某个层中，但不在 dpkg 的记录里，也没有其他 Syft 能识别的线索。**

**解释：**
`COPY` 只会将文件放到指定位置，不会通知 dpkg。Syft 还可以识别知名二进制文件、带有软件包注释的可执行文件以及语言软件包的记录，但你自己编写的脚本没有这些线索。由于其他 78 个软件包都照常显示，因此很难注意到有内容缺失。

</details>

4. 你正在将已保存的 SBOM 与运行中的 Pod 对应起来。对于一个运行在 arm64 节点上的 Pod，结果显示没有匹配的 SBOM。你首先应该怀疑什么？

   ```text
   Pod imageID:              registry.example.com/web@sha256:I…
   Digest in the SBOM:       sha256:M…  (arm64)

   Content of sha256:I… :
     amd64 → sha256:K…
     arm64 → sha256:M…
   ```

   - A) Pod 正在运行被篡改的镜像。
   - B) `I` 是索引，`M` 是其中的 arm64 清单。比较的是同一镜像的两个层级。
   - C) SBOM 是根据 amd64 镜像生成的。
   - D) 标签发生了变更，因此 SBOM 已经没有用处。

<details>
<summary>显示答案</summary>

**答案：B) `I` 是索引，`M` 是其中的 arm64 清单。比较的是同一镜像的两个层级。**

**解释：**
通过标签拉取多架构镜像时，imageID 可能会显示索引的摘要值。查看索引后可以发现，其 arm64 条目是 `M`，所以这个 SBOM 是正确的。保存 SBOM 时，同时记录你请求的摘要值（`I`）、实际读取的摘要值（`M`）和架构，就能避免这种情况。

</details>

5. 一段调查脚本给出了以下结果。你的经理问：“那么有多少个是安全的？”怎样报告最准确？

   ```text
   web      sha256:A…  not listed
   batch    sha256:B…  found
   legacy   sha256:C…  unknown: no package record
   vendor   sha256:D…  unknown: cannot read the image
   ```

   - A) 一个已检出，一个未列出，两个未知。必须用其他方式检查 `legacy` 和 `vendor`。
   - B) 修复 `batch`，其他三个就都安全了。
   - C) `unknown` 是脚本中的错误，因此应丢弃所有结果。
   - D) `legacy` 没有软件包记录，所以它不含软件包。只需要检查 `vendor`。

<details>
<summary>显示答案</summary>

**答案：A) 一个已检出，一个未列出，两个未知。必须用其他方式检查 `legacy` 和 `vendor`。**

**解释：**
`unknown` 表示没有得到答案，而不是“不存在”。`legacy` 可能是软件包记录已被删除或从未存在过的镜像，因此要检查其构建流程或直接检查文件。对于 `vendor`，请获取读取镜像的权限，或者查找已保存的 SBOM。即使对于 `web`，你也只能说“未列出”，不能说“安全”。有人可能只复制了文件进去。

</details>

6. 以下是某个节点上发生的情况。事件 5 之后，`job-2` 正在运行哪个镜像？

   ```text
   1. In the registry, tool:1.0 → sha256:A…
   2. job-1 starts (image: tool:1.0)          the node pulls sha256:A…
   3. A new image is pushed under the same tag. tool:1.0 → sha256:B…
   4. The images on the node are not deleted
   5. job-2 starts (image: tool:1.0, imagePullPolicy: IfNotPresent)
   ```

   - A) `sha256:B…`。新启动的 Pod 总是使用容器镜像仓库中最新的镜像。
   - B) 一个将两个镜像合并起来的新镜像
   - C) `sha256:A…`。节点上已经有 `tool:1.0`，因此不会再次拉取。
   - D) 标签发生了变化，因此 `job-2` 无法启动。

<details>
<summary>显示答案</summary>

**答案：C) `sha256:A…`。节点上已经有 `tool:1.0`，因此不会再次拉取。**

**解释：**
使用 `IfNotPresent` 时，节点会使用自己已有的同名镜像。因此，不能假定“它是在标签发生变更后启动的，所以运行的是新镜像”。在从未拉取过该镜像的另一个节点上，使用的会是 `sha256:B…`。要确认具体情况，请检查 imageID。若要从一开始就避免这种混用，请像 `tool@sha256:…` 这样按摘要值部署。

</details>

7. 运行中的 Pod 给出了以下结果。哪种原因最能解释这种差异？

   ```text
   $ kubectl exec web -- dpkg-query -W -f '${db:Status-Status} ${Version}' nettool
   installed 1.2-1

   $ syft registry:registry.example.com/web@sha256:A… | grep nettool     # imageID of web
   (no output)
   ```

   - A) imageID 错了。安装软件包应该会使其变成一个新值。
   - B) 软件包可能是在容器启动后安装的。这种变更会留在容器的可写层中，而不在镜像里。
   - C) `dpkg-query` 显示的是安装在节点上的软件包。
   - D) Syft 无法读取正在运行的镜像。

<details>
<summary>显示答案</summary>

**答案：B) 软件包可能是在容器启动后安装的。这种变更会留在容器的可写层中，而不在镜像里。**

**解释：**
镜像没有变化，因此 imageID 保持不变，而根据镜像生成的列表并不知道启动后发生了什么。容器内的 `dpkg-query` 查看的是容器的文件系统，而不是节点的文件系统。谁在生产环境的容器中安装了它，以及为什么要安装，需要另行调查。重新创建 Pod 会移除可写层及其痕迹，因此如果需要证据，请先保留它。

</details>

8. 一个上游项目宣布已在 `4.0` 中修复了一个缺陷。你在 SBOM 中发现了以下条目。下一步最适合做什么？

   ```text
   pkg:deb/debian/demo@3.8-2+deb13u4?arch=arm64&distro=debian-13.8
   ```

   - A) `3.8` 低于 `4.0`，因此得出它存在漏洞的结论。
   - B) 它带有 `+deb13u4`，因此得出这个缺陷已修复的结论。
   - C) 按字母顺序比较 `3.8-2+deb13u4` 和 `4.0`。
   - D) 在 Debian 13 安全公告中查找此缺陷的修复版本，并按照 dpkg 的规则进行比较。

<details>
<summary>显示答案</summary>

**答案：D) 在 Debian 13 安全公告中查找此缺陷的修复版本，并按照 dpkg 的规则进行比较。**

**解释：**
在稳定版中，Debian 通常只会将修复补丁回移到当前发布的软件包版本，而不会升级到新版本。因此，即使软件包版本低于 `4.0`，也可能已经修复了缺陷。`+deb13u4` 只是软件包在 Debian 13 中经过更新的线索，并不能证明**这个缺陷**已经修复。使用 `distro=debian-13.8` 查找适用于该发行版的公告。

</details>

## 相关文档

- [容器镜像中软件包列表的原则](../../security/19-image-package-records.md)
- [镜像软件包列表与 Pod 实验](../../labs/security/19-image-package-records-lab.md)
