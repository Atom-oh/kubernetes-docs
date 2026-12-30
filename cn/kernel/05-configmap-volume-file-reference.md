# ConfigMap 卷更新与文件引用原理

> **支持的版本**：Kubernetes v1.37（源码和实验基线）、Linux 节点\
> **最后更新**：2026 年 12 月 22 日

你修改了一个 ConfigMap，等待一段时间，然后在容器中运行 `cat /config/log_level`。它打印出新值。然而，在同一个容器中运行的进程仍然读到旧值。**路径明明相同，为什么值却不同？**

简而言之，它们读取的是**不同的文件**。`cat` 刚才沿着路径查找并打开了新文件。进程仍然持有它之前打开的旧文件。本文将从路径、inode 和文件描述符（fd）的角度解释这种情况是如何发生的。

## 你需要先了解的内容

| 概念 | 本文所需了解的内容 | 延伸阅读 |
|---|---|---|
| 文件描述符 | 引用进程打开的文件的一个数字 | [内核在 cat 读取文件时做了什么](./00-cat-system-calls.md) |
| 挂载命名空间 | 每个容器在同一路径上都可以有不同的文件系统 | [容器背后的内核功能](./01-container-primitives.md) |
| Pod 和卷 | 卷会挂载到容器中的某个路径 | [存储](../core/04-storage.md) |
| 使用 ConfigMap | 作为环境变量、卷或 `subPath` 注入 | [配置](../core/05-configuration-secrets.md) |

下文将介绍 inode 和符号链接。

## 1. 路径是指路信息，inode 才是文件

文件的内容、权限和大小都属于它的 **inode**，文件系统通过编号来标识 inode。目录是一系列“名称 → inode 编号”条目的列表。因此，名称和文件是两回事。删除一个名称，或将它关联到另一个文件，并不会修改原文件的内容。

inode 会记录**链接计数**，即指向它的名称数量。删除一个名称，链接计数就会减一。

**符号链接**是一种特殊文件，其内容是另一个路径。内核会逐个组件地解析路径；遇到符号链接时，就会沿着其中写明的路径继续查找（[path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html)）。关键在于，**每次使用该路径时，都会重新进行这个过程**。如果中间的某个链接发生变化，同一条路径字符串就会指向不同的 inode。

ConfigMap 卷正是以这种方式构建的。将一个只包含单个键 `log_level` 的卷挂载到 `/config`，路径与实际文件之间就有两个链接。

```text
/config/log_level  →  ..data/log_level
/config/..data     →  ..2026_12_22_10_38_44.2911705480   (timestamped directory)
```

## 2. open 将路径解析为 inode 并持有它

`open()` 会沿着路径查找到末尾，找到一个 inode，并在内核中将结果记录到一个**打开文件描述**中。它会保存文件的身份，以及文件已读取到什么位置。进程收到的 fd 是一个指向它的数字。

```text
path  ──(resolved once, at open)──▶  inode
fd    ──▶  open file description  ──▶  inode      (the path is no longer involved)
```

[open(2)](https://man7.org/linux/man-pages/man2/open.2.html) 指出，即使之后路径被删除，或被修改为指向另一个文件，这个引用也不会受到影响。因此，使用 `lseek()` 倒回 fd 会回到**同一个文件的开头**，而不会重新查找路径。

这足以区分下面两段代码的行为。

| 代码的操作 | 每次都会解析路径吗？ | 链接变化后读取的文件 |
|---|---|---|
| 每次读取都执行 `open` → `read` → `close` | 是 | 新文件 |
| 只执行一次 `open`，然后重复执行 `lseek` → `read` | 否 | 首次打开的文件 |

## 3. kubelet 通过替换链接而非编辑文件来更新内容

ConfigMap 卷中的文件由节点上的 kubelet 使用名为 **AtomicWriter** 的代码写入。kubelet 判断内容发生变化时，会按以下顺序操作（[atomic_writer.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/atomic_writer.go)，为 Linux 精简整理）。

1. 创建一个以当前时间命名的**新目录**。
2. 将每个键都写入该目录，作为一个**新文件**。新文件拥有新的 inode。
3. 创建一个指向新目录的符号链接 `..data_tmp`。
4. 将 `..data_tmp` 重命名为 `..data`。
5. 删除旧目录及其中的文件。

第 4 步是关键。[rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html) 会原子地替换一个已存在的名称。如果该名称是符号链接，**被替换的是链接本身**，而不是链接指向的内容。任何沿着 `..data` 查找的进程看到的要么是旧目录，要么是新目录，不会看到只写了一半的文件。原地覆盖文件则可能让读取者看到部分变更的内容。

原子性只涵盖对 `..data` 的一次解析。如果 ConfigMap 有多个键，而两次打开操作之间恰好发生了链接替换，那么第一个文件可能来自旧版本，第二个文件则来自新版本。

下图展示了替换前后三种引用各自指向的文件。图中省略了不会变化的 `log_level` 链接，只画出了 `..data`。

![ConfigMap 卷替换前后三种引用的指向。替换前，路径 /config/log_level、持有的 fd 3 和 subPath 挂载都指向旧目录中的 inode A (INFO，链接计数为 1)。替换后，..data 链接指向新目录，因此只有路径指向 inode B (DEBUG，链接计数为 1)。fd 3 和 subPath 挂载仍指向 inode A (INFO)，但它已没有任何名称，链接计数为 0。](../.gitbook/assets/en-kernel-05-configmap-volume-file-reference-0.svg)

### 替换何时发生

修改 ConfigMap 不会立即触发替换。kubelet 必须等到对该 Pod 进行下一次同步。默认同步间隔为 60 秒，v1.37 源码还会在此基础上随机增加最多 50%（[pod_workers.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/kubelet/pod_workers.go)）。除此之外，新值到达 kubelet 还需要时间，而这取决于它的变更检测策略。以下测量使用默认策略 `Watch`。

一篇对此主题进行测量的[博客文章](https://blog.atomai.click/configmap-stale-value/#sync)（韩语）记录了从 API 变更完成到新文件可见所需的时间。每次新文件出现后，测试会随机等待 5–95 秒再进行下一次变更。每个环境都在一个节点上使用一个 Pod。

| 环境 | 样本数 | 中位数 | 最大值 |
|---|---|---|---|
| kind（Kubernetes v1.37.0） | 30 | 43.9 秒 | 83.3 秒 |
| EKS（节点 v1.37.4，首尔区域） | 30 | 41.7 秒 | 82.2 秒 |

同一篇文章还介绍了一次使用较短同步间隔的测试，以及一种更早触发更新的方法。

## 4. 打开的文件会比它的名称存续更久

AtomicWriter 的最后一步会删除旧文件。你可能会以为仍然打开该文件的进程会遇到错误，但事实并非如此。根据 [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html)，如果进程仍然打开着文件，而该文件最后一个名称被删除，文件会一直保留到最后一个 fd 关闭为止。被删除的是**名称**。只有在没有任何引用指向它时，文件才会消失。

这篇博客记录了一次变更前后的数值，测试环境是在 EKS（节点 v1.37.4）上的一个 Pod。

| | 变更前 | 变更后 |
|---|---|---|
| 通过路径找到的 inode | 35718116 (`INFO`) | 18943584 (`DEBUG`) |
| 进程的 fd 3 所指向的 inode | 35718116 | 35718116 |
| 该 inode 的链接计数 | 1 | 0 |
| `/proc/<PID>/fd/3` 显示的内容 | `…/log_level` | `…/log_level (deleted)` |

来源：[测量数据中的 snapshot.jsonl](https://github.com/Atom-oh/tech-blog/blob/d3fdea1/assets/data/configmap-stale-value/eks/snapshot.jsonl)。kind 测试的数据不同，但模式相同。

进程读取到 `INFO`，没有报错。**这正是问题难以察觉的原因**。读取成功了，只不过读到的是旧文件。

### 不使用 Kubernetes 也会出现同样的情况

到目前为止，所述内容都不是 Kubernetes 特有的。在 Linux 终端中使用目录、符号链接和 `rename` 就足以复现这个问题。GNU `mv -T` 会替换链接本身，而不是将内容移入链接所指向的目录。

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

这是在本地 Linux 计算机上的输出。临时目录名每次运行都会不同。

```text
path: DEBUG
fd 3: INFO
/tmp/tmp.3zsDpelCal/v1/log_level (deleted)
```

`cat log_level` 重新解析了路径。`cat <&3` 继承了 shell 持有的 fd。这就是引言中的问题，只用几行代码就能复现。

## 5. subPath 会将单个文件绑定挂载

使用 `subPath` 挂载的容器，即使每次都重新打开路径，也会读到旧值。按照第 2 节中的表格，它本应看到新值。这次持有旧文件的不是 fd，而是**挂载**。

绑定挂载会让现有目录或文件在另一个路径下可见。两者的区别在于挂载的对象。

| | 目录挂载 | `subPath` 挂载 |
|---|---|---|
| 挂载的对象 | 整个卷目录 | 一个在容器启动时找到的文件 |
| 容器看到的内容 | `..data` 和 `log_level` 链接 | 普通文件 `log_level` |
| 再次打开路径时 | 跟随当前的 `..data` | 没有可跟随的链接 |

启动容器时，kubelet 会**预先解析 `subPath` 中的符号链接，直至路径末尾**。它会打开找到的实际文件，并使用该 fd（`/proc/<kubelet PID>/fd/<number>`）作为源进行绑定挂载（[subpath_linux.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/subpath/subpath_linux.go)）。这种设计可防止链接逃逸出卷，但也会将容器的 `/config/log_level` 固定到某个 inode 上。

之后 `..data` 发生变化、旧文件失去名称时，挂载仍然持有该文件，所以文件会继续存在。在 `/proc/<PID>/mountinfo` 中，源路径会多出一个 `//deleted` 后缀。这与 fd 的原理相同，只是持有者不同。

容器再次启动时，kubelet 会比较已挂载的文件与当前路径所指向的文件。如果两者不同，就会重新执行卸载和挂载。因此，只重启容器而不重新创建 Pod，也足以让 `subPath` 指向新文件。

## 6. 文件监视会漏掉哪些变化

许多程序使用 `inotify`，只在文件变化时重新读取，而不是每次都打开路径。但是，当 `inotify` 监视一个文件时，内核监视的是**当时找到的 inode**，而不是路径。默认情况下，它还会跟随符号链接（[inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html)）。继 fd 和 `subPath` 之后，这是第三种会让程序继续关联到旧文件的方式。

下面从监视程序的角度来看 AtomicWriter 的操作顺序。

| AtomicWriter 的操作 | 监视文件 `/config/log_level` | 监视目录 `/config` |
|---|---|---|
| 在新目录中写入新文件 | 无事件（不同的 inode） | 新目录的 `IN_CREATE` |
| 创建 `..data_tmp` | 无事件 | `IN_CREATE`，名称为 `..data_tmp` |
| 将 `..data_tmp` 重命名为 `..data` | 无事件 | `IN_MOVED_FROM` `..data_tmp`、`IN_MOVED_TO` `..data` |
| 删除旧文件的名称 | `IN_ATTRIB` → `IN_DELETE_SELF` → `IN_IGNORED` | 旧目录的 `IN_DELETE` |

由此会有三种漏掉更新的情况。

- **等待内容变更事件**。旧文件没有被写入，因此不会出现 `IN_MODIFY` 和 `IN_CLOSE_WRITE`。
- **监视目录，却只筛选名称 `log_level`。发生变化的名称是** `..data`。`log_level` 链接本身保持不变。
- **不重新添加文件监视。**`IN_IGNORED` 表示内核移除了监视。程序发现第一次变化后，就会悄无声息地漏掉之后的所有变化。

这篇博客针对首次变更之后的 30 次变更，对比了五种监视方法。上面提到的三种方法在 kind（v1.37.0）和 EKS（v1.37.4）上都只发现了 0 次变化（共 30 次）。在 `..data` 上监视 `IN_MOVED_TO` 的方法则在两种环境中都发现了 30 次变化（共 30 次）（[文件监视结果](https://blog.atomai.click/configmap-stale-value/#watch)，韩语）。AtomicWriter 自身的注释也建议使用者监视 `..data` 链接。

### 只要有人持有旧文件，删除信号就会延迟

那么，每次收到 `IN_IGNORED` 时重新添加监视就够了吗？对于只有监视程序使用的卷，这样做有效。在同一篇博客的测量中，这种方法在两种环境下都发现了 30 次变化（共 30 次）。但如果另一个进程打开了旧文件，情况就不同了。旧文件的名称被删除后，inode 仍然存在；只有 inode 真正消失时，才会出现 `IN_DELETE_SELF` 和 `IN_IGNORED`。期间的任何变化都会被漏掉。

我们在 kind（v1.37.0）上对此进行了三次检查，每次都使用一个全新的 Pod。一个卷只由监视程序使用。另一个卷则有单独的进程一直打开着 `/config/log_level`。我们修改了两次 ConfigMap，然后停止该进程。表格列出了**文件监视**收到的事件。三次测试的结果完全相同。

| 时间 | 仅由监视程序使用的卷 | 另一个进程打开着旧文件的卷 |
|---|---|---|
| 第一次变更 | `IN_ATTRIB`、`IN_DELETE_SELF`、`IN_IGNORED` | 仅 `IN_ATTRIB` |
| 第二次变更 | 无（监视已结束） | 无（监视仍指向旧 inode） |
| 持有文件的进程停止后 | 无 | `IN_DELETE_SELF`、`IN_IGNORED` |

在同一项测试中，监视目录里的 `..data` 能在两个卷上都发现两次变更。它会在发生替换时查看名称，因此旧文件何时消失并不重要。为缩短等待时间，测试在每次更新后修改了 Pod 注解，以触发更早的同步。脚本和原始输出位于[示例目录](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/configmap-file-reference/README.md)。

## 根据观察结果缩小原因范围

进程读到旧值时，`/proc` 会显示是什么在持有它。等待足够长的时间让更新完成，然后在容器内检查以下三项。如果进程不是 PID 1，请替换其中的 `1`。

```bash
cat /config/log_level                             # the value the path leads to now
ls -l /proc/1/fd | grep '/config/.*(deleted)'     # fds holding a deleted config file
grep ' /config' /proc/1/mountinfo                 # mounts under /config and their sources
```

| 观察结果 | 持有旧值的对象 |
|---|---|
| 路径指向新值，且 `fd` 列表显示 `/config/..<timestamp>/log_level (deleted)` | 进程打开的 fd |
| 路径也指向旧值，且 `mountinfo` 中的源路径显示 `//deleted` | `subPath` 挂载 |
| 路径也指向旧值，且没有 `//deleted` | 没有持有者。卷尚未更新。再多等一会儿，或检查修改的是否为正确的 ConfigMap，以及 Pod 事件中是否没有错误 |
| 路径指向新值，且没有上述任何迹象 | 存储在进程内存或环境变量中的值。这不是文件引用问题 |

已删除的临时文件和日志也会显示 `(deleted)`，所以请确认该路径是你的配置文件。最后一行所指的是**进程内部的一份副本**，而不是旧文件。检查文件不会让你找到答案。

知道原因后，该重启、重新加载还是继续等待，属于运维决策。请参阅博客中的[重启决策表](https://blog.atomai.click/configmap-stale-value/#decision)（韩语）。

## 检查你的理解

一个程序打开 `/config/log_level` 一次，然后使用 `lseek` 倒回文件，并每秒读取一次。你将 ConfigMap 连续修改两次，依次从 `INFO` → `DEBUG` → `WARN`，每次都等待足够长的时间。现在程序会读到什么？

<details>
<summary>显示答案</summary>

`INFO`。fd 持有的是最初打开的 inode，而 `lseek` 只会移动该文件中的读取位置。注意，它会一直读到**最初打开时的值**，而不是前一个值 `DEBUG`。程序从未打开过 `DEBUG` 文件。

</details>

## 亲自试试

- [ConfigMap 卷更新与文件引用实验](../labs/kernel/05-configmap-volume-file-reference-lab.md)：在 kind 中逐步观察链接、inode、fd、`subPath` 和重新加载。
- [解读测验中的观察结果](../quizzes/kernel/05-configmap-volume-file-reference-quiz.md)

## 本文范围

本文介绍 Linux 节点上的 ConfigMap 卷。在 Windows 上，AtomicWriter 会删除并重新创建链接，而不是使用 `rename`，因此第 3 节所述的原子性不适用。本文没有检查 Secret、downward API 或投射卷的更新。源码说明基于 v1.37.0，其他版本可能有所不同。

## 参考资料

- Linux man-pages：[open(2)](https://man7.org/linux/man-pages/man2/open.2.html) · [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html) · [rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html) · [path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html) · [inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html)
- Kubernetes v1.37.0 源码：[atomic_writer.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/atomic_writer.go) · [subpath_linux.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/subpath/subpath_linux.go) · [pod_workers.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/kubelet/pod_workers.go)
- [Kubernetes 文档 · ConfigMap](https://kubernetes.io/docs/concepts/configuration/configmap/)
- 测量数据与运维建议：[ConfigMap 旧值问题文章](https://blog.atomai.click/configmap-stale-value/)（韩语）
