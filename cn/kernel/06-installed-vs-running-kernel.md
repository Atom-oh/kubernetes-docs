# 已安装内核与正在运行的内核原理

> **支持版本**：Kubernetes v1.37；示例来自 Amazon Linux 2023（内核 6.1）\
> **最后更新**：2026年12月25日

你在服务器上安装了新内核。软件包列表中显示了它，但 `uname -r` 返回的仍是旧版本。**安装失败了吗？**

没有。这两个命令查看的是**不同的位置**。软件包列表告诉你磁盘上有哪些文件。`uname -r` 告诉你此刻内存中运行的是哪个内核。启动时，内核会从磁盘载入内存；之后更改磁盘上的文件，不会改变内存中的内核。本文将梳理这一过程，并介绍如何在服务器和 Kubernetes 节点上区分这两者。

## 首先需要了解的内容

| 概念 | 了解以下内容即可 | 更多信息 |
|---|---|---|
| 内核 | 处理其他所有程序请求的基础程序。一台计算机或一个 VM 运行一个内核 | [cat 读取文件时内核做了什么](./00-cat-system-calls.md) |
| 容器 | 使用宿主机内核而不是自带内核的隔离进程 | [共享内核的容器](./04-containers-share-kernel.md) |
| inode | 文件本身，与文件名分开 | [ConfigMap 卷更新与文件引用原理](./05-configmap-volume-file-reference.md#_1-a-path-is-directions-an-inode-is-the-file) |

## 1. 启动时会将内核读入内存

内核也是磁盘上的一个文件。Amazon Linux 2023 会在 `/boot` 中为每个版本保存一组文件。

| 文件 | 用途 |
|---|---|
| `/boot/vmlinuz-<version>` | 内核本身 |
| `/boot/initramfs-<version>.img` | 挂载实际磁盘之前使用的临时文件系统。它包含此阶段所需的内容，例如磁盘驱动程序 |
| `/lib/modules/<version>/` | 需要时添加到内核中的模块（驱动程序等） |

开机过程包括以下步骤（[bootup(7)](https://man7.org/linux/man-pages/man7/bootup.7.html)、[boot(7)](https://man7.org/linux/man-pages/man7/boot.7.html)）。

1. 固件运行**引导加载程序**。Amazon Linux 2023 使用 GRUB。
2. 引导加载程序选择一个内核，**将该内核及其 initramfs 读入内存**，然后启动内核。
3. 内核解包 initramfs，并运行其中的 `init`。这个 `init` 会找到并挂载实际的根磁盘。
4. 控制权交给根磁盘上的 `systemd`，由它启动服务。

第 2 步完成后，内核便在内存中运行。之后添加新的 `/boot/vmlinuz-…` 或删除已有文件，**都不会影响已经载入内存的内核。**

`uname -r` 不会搜索 `/boot`。它会调用 [uname(2)](https://man7.org/linux/man-pages/man2/uname.2.html)，这是一个向正在运行的内核询问其名称的系统调用；内核会返回构建时写入其中的版本。

## 2. 软件包更新会改变什么，不会改变什么

更新内核软件包会在磁盘上执行以下操作。

| | 更新所做的事 |
|---|---|
| 更改 | **添加**新的 `vmlinuz`、`initramfs` 和模块目录，并添加一个引导菜单项。它也可能更改下次启动时使用的默认内核（见[第 3 节](#_3-the-default-decides-the-next-kernel)） |
| 保留 | 当前正在运行的旧内核文件。如果新内核无法启动，这些文件可以让你恢复；运行中的内核之后加载模块时也需要这些文件 |
| 不触及 | 内存中正在运行的内核 |

以下是在[实验](../labs/kernel/06-installed-vs-running-kernel-lab.md)中的 VM（Amazon Linux 2023，内核 6.1，arm64）更新后立即看到的输出。

```text
installed: kernel-6.1.193-244.421.amzn2023.aarch64 kernel-6.1.193-244.422.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.422.amzn2023.aarch64
running:   6.1.193-244.421.amzn2023.aarch64
boot_id:   98da5df1-0b4c-4bcf-b47f-d6460119a8c4
```

这四行分别回答四个不同的问题：磁盘上有哪些内容、下次将启动哪个内核、当前正在运行哪个内核，以及这是哪次启动。只有前两行显示了新内核。

## 3. 默认设置决定下次启动的内核

磁盘上有多个内核时，引导加载程序会选择哪一个？不是“最新的”，而是**记录为默认值的那个条目**。

每个可启动内核在 `/boot/loader/entries/` 中都有一个小型配置文件，其中说明要读取哪个内核和 initramfs（[引导加载程序规范](https://uapi-group.org/specifications/specs/boot_loader_specification/)）。其中一个条目是默认条目。在 Amazon Linux 2023 上，可以用 `grubby` 查看。

```bash
sudo grubby --default-kernel
```

在实验的 VM 中，软件包更新也将默认值切换到了新内核，但并非总是如此。安装内核时运行的脚本（`grub2-common` 2.06-61 中的 `20-grub.install`）**只有在新内核与当前默认内核属于同一系列时**才会更改默认值。如果 `/etc/default/grub` 中的 `GRUB_UPDATE_DEFAULT_KERNEL` 不是 `true`，即使属于同一系列，它也不会更改默认值。

| 情况 | 重启后启动的内核 |
|---|---|
| 在 6.1 系列内更新 | 新内核，即使此前默认选择的是旧内核 |
| 安装不同系列的内核，例如从 6.1 升级到 6.18 | 旧内核。你必须使用 `grubby --set-default` 切换（[AWS 操作步骤](https://docs.aws.amazon.com/linux/al2023/ug/kernel-update.html)） |
| 有人在安装**之后**将默认值改回旧内核 | 旧内核。你可以在实验的最后一步重现这种情况 |

不同发行版使用的工具和默认行为各不相同。

## 4. 重启会改变什么

重启会从头开始重复第 1 节所述的过程。引导加载程序会将当时的默认内核读入内存，只有到那时，正在运行的内核才会改变。

有两个值可以告诉你是否发生过重启。

- **`uname -r`**：正在运行的内核版本。如果机器再次启动的是同一个内核，即使发生过重启，这个值也不会改变。
- **`boot_id`**：`/proc/sys/kernel/random/boot_id` 中的随机值。根据[内核文档](https://docs.kernel.org/admin-guide/sysctl/kernel.html#random)，它在首次读取时生成，此后不会变化。它只存在于内存中，因此每次启动都会获得一个新值。

结合读取这两个值，就能区分不同情况。

| `boot_id` | `uname -r` | 含义 |
|---|---|---|
| 相同 | 相同 | 未重启 |
| 已改变 | 已改变 | 已重启，并启动了不同的内核 |
| 已改变 | 相同 | 已重启，但启动的是同一个内核。检查默认设置 |

还有一种方式叫 `kexec`，它可以直接进入新内核，而不经过固件或引导加载程序。它会替换整个正在运行的内核并重新开始（[kexec(8)](https://man7.org/linux/man-pages/man8/kexec.8.html)），因此和普通重启一样，正在运行的程序不会继续运行。

## 5. 实时补丁只更改函数

**实时补丁**可以在不重启的情况下修复紧急缺陷。它不会替换内核，而是将包含修正函数的模块插入正在运行的内核。

它的工作方式类似于设置一块绕行指示牌。当调用需要修复的函数时，其入口处的钩子（ftrace）会**将调用重定向到新函数**。旧函数的代码仍留在内存中。各项任务会逐个切换到新函数，并且每项任务都会在自身安全的时机完成切换（[Livepatch 文档](https://docs.kernel.org/livepatch/livepatch.html)）。

这就是 `uname -r` 不会改变的原因。内核版本在构建时就已确定，而实时补丁只会重定向少数函数。AWS 文档也说明，[应用实时补丁后内核版本不会更新，只有重启后才会改变](https://docs.aws.amazon.com/linux/al2023/ug/live-patching.html)。要查看已加载的补丁，可以使用 `kpatch list` 或 `/sys/kernel/livepatch/`。

这与[博客中的测量结果](https://blog.atomai.click/running-kernel-after-patch/#livepatch)（韩语）一致。在 5 台 EC2 服务器上（Amazon Linux 2023.12.20261029，首尔区域，2026 年 12 月 24 日），应用实时补丁后，`kpatch list` 显示两个 `[enabled]` 模块，而 `uname -r` 保持为 `6.1.189-236.399`（[原始数据](https://github.com/Atom-oh/tech-blog/tree/089fbef/assets/data/running-kernel-after-patch/measured)，`c2-1` 至 `c2-5`）。

这种工作方式也决定了它的局限。

- **已应用的状态只存在于内存中。** 补丁模块文件仍留在磁盘上，但重启后修正过的函数就会消失，因此必须在启动时重新加载补丁，或者让机器启动包含该修复的新内核。
- **只有可跟踪的函数**才能打补丁。实时补丁无法修复所有缺陷。
- 每个补丁修复的缺陷各不相同。某个补丁已加载，并不意味着**你关心的那个缺陷**已得到修复。

## 一览

高亮部分表示该步骤中发生的变化。实时补丁这一行从更新前的状态开始。

![四个步骤中磁盘和内存的状态。更新前，内核 A 位于磁盘和内存中。更新后，内核 B 被添加到磁盘，并成为下次启动的默认内核；内存中仍是带有 boot_id 1 的内核 A。重启后，磁盘保持不变，内存中变为带有 boot_id 2 的内核 B。在更新前的状态下应用实时补丁后，磁盘上新增一个补丁模块，内存中内核 A 的一个函数被替换；uname -r 仍为 A，boot_id 仍为 1。](../.gitbook/assets/en-kernel-06-installed-vs-running-kernel-0.svg)

## 6. 普通程序的情况类似，但并不相同

更新 Web 服务器的软件包后，旧版本会继续运行，直到你重启它。软件包管理器通常会先单独写入新文件，再将其重命名到目标位置。正在运行的进程仍持有**旧 inode**，所以它会继续运行旧内容，而 `/proc/<PID>/exe` 会[显示 `(deleted)`](https://man7.org/linux/man-pages/man5/proc_pid_exe.5.html)。

结果与内核的情况相同：更改磁盘不会改变正在运行的内容。两者背后的原因则不同。

| | 普通程序 | 内核 |
|---|---|---|
| 与磁盘文件的关系 | 文件被**映射**到内存中。执行过程中需要读取尚未载入的部分时，才会从文件中读取 | 引导加载程序在启动时**只读取一次**。之后不会再查看 `vmlinuz` |
| 如果旧文件的名称被移除 | 进程持有 inode，因此内容仍会保留 | 内核不持有文件，只有文件在内存中的副本 |
| 如何切换到新版本 | 只需重启该程序 | 重启。所有程序都运行在内核之上 |

这个类比还有两处不适用。如果文件被**原地覆盖**而不是替换，inode 就会保持不变，因此上述对程序的解释不再成立。Linux 通常会阻止对正在运行的文件进行此类写入，并返回错误 `Text file busy`（在 [open(2)](https://man7.org/linux/man-pages/man2/open.2.html) 中为 `ETXTBSY`）。此外，内核只会读取一次主映像；需要模块时，才会从 `/lib/modules/<version>/` 中读取。因此，不应立即删除旧内核的模块。

## 7. 容器和 Pod 使用节点正在运行的内核

容器镜像包含库和程序，启动容器的过程不会启动内核。启动容器意味着在节点上**启动一个进程**，而不是执行第 1 节所述的启动过程。因此，容器内的 `uname -r` 会由节点的内核响应。即使你在镜像中放入 `vmlinuz` 文件，也没有任何东西会启动它。[共享内核的容器](./04-containers-share-kernel.md)介绍了命名空间会隔离哪些内容、又不会隔离哪些内容。

由此可得两点。

- **部署新镜像不会改变节点的内核。** 要更改内核，需要重启或替换节点。
- **同一节点上的所有 Pod 都使用相同的内核。** Pod 移到其他节点后，就会使用该节点的内核。

也有例外。使用沙箱或 VM 的运行时（例如 [gVisor](https://gvisor.dev/docs/) 和 [Kata Containers](https://katacontainers.io/)）会让 Pod 看到与节点不同的内核。macOS 和 Windows 上的 Docker Desktop 会在[一个 Linux VM 内](https://docs.docker.com/desktop/features/vmm/)运行容器，因此容器看到的内核是该 VM 的内核。

### 节点的 kernelVersion 表示什么

无需登录节点，也能查看正在运行的内核。

```bash
kubectl get nodes -o custom-columns='NAME:.metadata.name,KERNEL:.status.nodeInfo.kernelVersion,BOOT_ID:.status.nodeInfo.bootID,OS_IMAGE:.status.nodeInfo.osImage'
```

`kubectl explain node.status.nodeInfo`（v1.37）对这三个字段的说明如下。

| 字段 | 含义 | 无法告诉你的内容 |
|---|---|---|
| `kernelVersion` | 节点通过 `uname -r` 报告的版本。即**正在运行的内核** | 磁盘上是否已安装新内核并等待重启，或者是否已加载实时补丁 |
| `bootID` | 节点报告的启动 ID | |
| `osImage` | `/etc/os-release` 中的发行版名称 | 内核版本。该名称来自磁盘上的文件，因此不能证明当前运行的内核版本 |

有多个节点时，每行的值都可能不同。不要根据某个节点上 Pod 的 `uname -r` 来判断整个集群。

## 查看位置

| 问题 | 查看位置 | 反映的状态 |
|---|---|---|
| 磁盘上已安装的内核 | `rpm -q kernel`（软件包名称因发行版和内核系列而异；AL2023 上的 6.18 系列名为 `kernel6.18`）、`ls /boot` | 磁盘 |
| 下次启动的内核 | `sudo grubby --default-kernel` | 磁盘上的启动配置 |
| 正在运行的内核 | `uname -r`、节点的 `kernelVersion` | 内存 |
| 当前启动的标识 | `/proc/sys/kernel/random/boot_id`、节点的 `bootID` | 内存 |
| 已加载的实时补丁 | `kpatch list`、`/sys/kernel/livepatch/` | 内存 |

前两项应直接在节点上检查。在容器内运行 `rpm -q kernel`，显示的是**镜像**中的软件包，而不是节点上的软件包。

以上内容回答的都是“正在运行什么”。这个内核**是否包含安全修复**，则是另一个问题。[关于应用安全补丁后正在运行的内核的博客文章](https://blog.atomai.click/running-kernel-after-patch/)（韩语）讨论了比较版本号时的陷阱、固定的仓库版本、用于给出判断结果的脚本，以及重启顺序。有关选择和更改节点内核版本时需要检查的内容，请参阅 [EKS 节点内核调优](./03-eks-node-tuning.md#kernel-version-al2023-s-6-1-→-6-18-transition)。

## 检查理解情况

你在一个节点上安装了新内核并重启。`boot_id` 发生了变化，但 `uname -r` 显示的仍是旧版本。你首先要检查什么？

<details>
<summary>显示答案</summary>

检查下次启动的默认值。`boot_id` 发生了变化，说明确实重启了。如果启动的仍是旧内核，说明引导加载程序选择了旧内核。使用 `sudo grubby --default-kernel` 检查。如果默认值是新内核，但仍看到这种情况，也要考虑新内核可能启动失败，机器随后回退到了旧内核。

</details>

## 动手试试

- [已安装内核与正在运行的内核实验](../labs/kernel/06-installed-vs-running-kernel-lab.md)：替换程序文件，比较容器和 Pod 中的内核，并更新一次性 VM 的内核。
- [解读测验中的输出](../quizzes/kernel/06-installed-vs-running-kernel-quiz.md)

## 参考资料

- Linux 内核文档：[Livepatch](https://docs.kernel.org/livepatch/livepatch.html) · [ramfs、rootfs 和 initramfs](https://docs.kernel.org/filesystems/ramfs-rootfs-initramfs.html) · [/proc/sys/kernel](https://docs.kernel.org/admin-guide/sysctl/kernel.html)
- Linux 手册页：[bootup(7)](https://man7.org/linux/man-pages/man7/bootup.7.html) · [boot(7)](https://man7.org/linux/man-pages/man7/boot.7.html) · [uname(2)](https://man7.org/linux/man-pages/man2/uname.2.html) · [proc_pid_exe(5)](https://man7.org/linux/man-pages/man5/proc_pid_exe.5.html) · [kexec(8)](https://man7.org/linux/man-pages/man8/kexec.8.html)
- [引导加载程序规范](https://uapi-group.org/specifications/specs/boot_loader_specification/)
- AWS：[在 AL2023 上更新内核](https://docs.aws.amazon.com/linux/al2023/ug/kernel-update.html) · [AL2023 上的内核实时补丁](https://docs.aws.amazon.com/linux/al2023/ug/live-patching.html)
- [Kubernetes 文档 · 节点状态](https://kubernetes.io/docs/reference/node/node-status/#info)
- 测量结果和运维决策：[关于应用安全补丁后正在运行的内核的博客文章](https://blog.atomai.click/running-kernel-after-patch/)（韩语）
