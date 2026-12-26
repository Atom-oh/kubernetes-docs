# 共享内核容器测验

本测验回顾命名空间、seccomp 和 cgroups 能减少什么，以及容器仍然共享什么。

1. 在 Alpine 容器和 Debian 容器中运行 `uname -r`，两者都输出宿主机的 `6.18.35-68.127.amzn2023.aarch64`。为什么？
   - A) 两个镜像恰好包含相同的内核软件包。
   - B) Docker 将 `uname` 的输出改写为宿主机的值。
   - C) 容器镜像没有内核，宿主机内核负责运行容器中的进程。
   - D) 两个容器共享宿主机的 UTS 命名空间。

<details>
<summary>显示答案</summary>

**答案：C) 容器镜像没有内核，宿主机内核负责运行容器中的进程。**

**解释：**
镜像包含用户空间文件：C 库、Shell 和软件包。在测量中，由内核在每次启动时生成一次的启动 ID，在宿主机和两个容器中也都相同。每个容器都有独立的 UTS 命名空间；UTS 命名空间隔离的是主机名。

</details>

2. 比较宿主机和使用 Docker 默认设置启动的两个容器中的 `/proc/self/ns`。哪几个命名空间在这三者中编号相同？
   - A) user 和 time
   - B) pid 和 net
   - C) mnt 和 uts
   - D) ipc 和 cgroup

<details>
<summary>显示答案</summary>

**答案：A) user 和 time**

**解释：**
测量结果显示，两个容器中的 cgroup、ipc、mnt、net、pid 和 uts 编号各不相同，而 user 和 time 与宿主机相同。这就是为什么容器的第一个进程在宿主机上显示为由 `root` 所有。八种命名空间类型都无法隔离内核版本或内核模块。

</details>

3. 当 Alpine 容器保持打开 30,000 个文件时，在 Debian 容器中读取的 `/proc/sys/fs/file-nr` 第一个数字从 7538 升至 37478。这说明了什么？
   - A) 两个容器使用相同的挂载命名空间。
   - B) 一个内核在同一个数据结构中管理两个容器打开的文件。
   - C) Debian 容器可以读取 Alpine 容器中的文件。
   - D) cgroup 未能限制打开文件的数量。

<details>
<summary>显示答案</summary>

**答案：B) 一个内核在同一个数据结构中管理两个容器打开的文件。**

**解释：**
`file-nr` 的第一个数字表示整个内核中已分配的文件句柄数量。两个容器的挂载命名空间彼此独立，因此 Debian 容器无法看到 Alpine 容器中文件的内容。不过，仍然只有一个内核在统计文件句柄，所以一个容器中的活动会反映在另一个容器读取到的值中。

</details>

4. 在 Docker 的默认 seccomp 配置下，探测程序调用 `keyctl()` 得到 `EPERM`，调用 `getpid()` 得到 `ok`。哪项说法正确？
   - A) Seccomp 为容器提供了自己的内核，因此内核漏洞不会影响容器之外的任何对象。
   - B) 由于某些调用返回 `EPERM`，即使通过允许的系统调用也无法触发内核漏洞。
   - C) Seccomp 会减少 CPU 和内存用量。
   - D) Seccomp 会阻止某些系统调用，但同一个宿主机内核仍会处理允许的调用。

<details>
<summary>显示答案</summary>

**答案：D) Seccomp 会阻止某些系统调用，但同一个宿主机内核仍会处理允许的调用。**

**解释：**
Docker 文档指出，默认配置会阻止 300 多个系统调用中的约 44 个。关闭该配置后，`keyctl()` 调用成功，因此 seccomp 确实缩小了进入内核的路径范围。它无法阻止通过允许的调用触发的内核漏洞，因此 Docker 文档将 Dirty COW (CVE-2016-5195) 列为未被缓解的漏洞。

</details>

5. 在使用 `--memory 64m` 限制的容器中，`/proc/meminfo` 里的 `MemTotal` 显示为 `129545800 kB`，与宿主机相同。应该如何理解这一点？
   - A) 内存限制没有生效。
   - B) cgroup 会强制实施用量上限，但不会为容器提供另一个内核。
   - C) 容器可以使用宿主机的全部内存。
   - D) Docker 正在使用 cgroup v1。

<details>
<summary>显示答案</summary>

**答案：B) cgroup 会强制实施用量上限，但不会为容器提供另一个内核。**

**解释：**
同一容器的 `memory.max` 为 `67108864`，而一个尝试分配 256 MiB 的进程以代码 137 退出。限制确实已生效。`MemTotal` 和 `nproc` 显示宿主机的值，是因为容器读取的是宿主机内核提供的原始信息。有关该进程被终止的记录也出现在宿主机的内核日志中。

</details>

6. 对于不可信代码（例如由 AI 编写的代码），AWS Lambda MicroVM 和 AWS Nitro Sandboxes 有什么共同做法？
   - A) 在 seccomp 配置中阻止更多系统调用。
   - B) 为每个容器设置更低的 cgroup 限制。
   - C) 在每个工作负载周围设置虚拟机边界。
   - D) 运行每个容器时都不使用用户命名空间。

<details>
<summary>显示答案</summary>

**答案：C) 在每个工作负载周围设置虚拟机边界。**

**解释：**
根据公告，Lambda MicroVM 基于 Firecracker 虚拟化提供虚拟机级隔离；Nitro Sandboxes 则在由 Nitro Hypervisor 管理的轻量级虚拟机中运行 EKS Pod 和 ECS 任务。Kubernetes 多租户文档也建议使用虚拟机或用户空间内核进行沙箱隔离，以运行不可信代码。

</details>

[共享内核容器](../../kernel/04-containers-share-kernel.md)
