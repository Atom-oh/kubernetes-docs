# 内核共享容器测验

本测验回顾命名空间、seccomp 和 cgroups 能减少什么，以及容器仍然共享什么。

1. 在 Alpine 容器和 Debian 容器中运行 `uname -r`，两者都输出主机的 `6.18.35-68.127.amzn2023.aarch64`。为什么？
   - A) 两个镜像碰巧包含相同的内核软件包。
   - B) Docker 将 `uname` 的输出改写为主机的值。
   - C) 容器镜像没有内核，主机内核运行容器的进程。
   - D) 两个容器共享主机的 UTS 命名空间。

<details>
<summary>显示答案</summary>

**答案：C) 容器镜像没有内核，主机内核运行容器的进程。**

**说明：**
镜像包含用户空间文件：C 库、shell 和软件包。在这次测量中，内核每次启动时生成一次的启动 ID，在主机和两个容器中也都相同。每个容器都有独立的 UTS 命名空间，它隔离的是主机名。

</details>

2. 比较主机和使用 Docker 默认设置启动的两个容器中的 `/proc/self/ns`。哪些命名空间在这三处的编号都相同？
   - A) user 和 time
   - B) pid 和 net
   - C) mnt 和 uts
   - D) ipc 和 cgroup

<details>
<summary>显示答案</summary>

**答案：A) user 和 time**

**说明：**
在这次测量中，cgroup、ipc、mnt、net、pid 和 uts 在每个容器中的编号都不同，而 user 和 time 与主机相同。这就是为什么容器的第一个进程在主机上显示为由 `root` 所有。八种命名空间类型都不能隔离内核版本或内核模块。

</details>

3. Alpine 容器打开 `/dev/null` 30,000 次并持有这 30,000 个文件句柄时，在 Debian 容器中读取的 `/proc/sys/fs/file-nr` 第一个数字从 7538 上升到 37478。这说明了什么？
   - A) 两个容器使用同一个挂载命名空间。
   - B) 同一个内核会在一个全内核范围的计数器中统计两个容器的文件句柄。
   - C) Debian 容器可以读取 Alpine 容器的文件。
   - D) cgroup 未能限制打开文件的数量。

<details>
<summary>显示答案</summary>

**答案：B) 同一个内核会在一个全内核范围的计数器中统计两个容器的文件句柄。**

**说明：**
`file-nr` 中的第一个数字是整个内核中已分配文件句柄的数量。挂载命名空间彼此独立，因此 Debian 容器无法看到 Alpine 容器中文件的内容。但内核仍然只有一个，它会统计文件句柄，所以一个容器的活动会反映在另一个容器读取的数值中。

</details>

4. 使用 Docker 的默认 seccomp 策略时，探测程序从 `keyctl()` 得到 `EPERM`，从 `getpid()` 得到 `ok`。以下哪项说法正确？
   - A) Seccomp 为容器提供了自己的内核，因此内核漏洞不会影响容器之外的任何内容。
   - B) 由于某些调用会返回 `EPERM`，因此也无法通过允许的系统调用触发内核漏洞。
   - C) Seccomp 会降低 CPU 和内存用量。
   - D) Seccomp 会阻止某些系统调用，但同一个主机内核仍会处理允许的调用。

<details>
<summary>显示答案</summary>

**答案：D) Seccomp 会阻止某些系统调用，但同一个主机内核仍会处理允许的调用。**

**说明：**
Docker 文档指出，默认策略会阻止 300 多个系统调用中的约 44 个。关闭该策略后，`keyctl()` 调用成功了，因此 seccomp 确实缩小了进入内核的路径范围。但它无法阻止通过允许的调用可以触发的内核漏洞。Docker 的[安全性并非如此](https://docs.docker.com/engine/security/non-events/)页面将 Dirty COW (CVE-2016-5195) 列为未得到缓解的漏洞。

</details>

5. 在使用 `--memory 64m` 限制的容器中，`/proc/meminfo` 里的 `MemTotal` 显示为 `129545800 kB`，与主机相同。应该如何理解这一点？
   - A) 内存限制没有生效。
   - B) cgroup 会对用量实施上限，但不会为容器提供另一个内核。
   - C) 容器可以使用主机的全部内存。
   - D) Docker 使用的是 cgroup v1。

<details>
<summary>显示答案</summary>

**答案：B) cgroup 会对用量实施上限，但不会为容器提供另一个内核。**

**说明：**
在内存限制相同的容器中，`memory.max` 为 `67108864`，而尝试分配 256 MiB 的进程以代码 137 退出。限制确实生效了。`MemTotal` 和 `nproc` 显示的是主机的值，因为容器会原样读取主机内核的信息。进程被终止的记录也出现在主机的内核日志中。

</details>

6. 对于不可信代码（例如由 AI 编写的代码），AWS Lambda MicroVM 和 AWS Nitro Sandboxes 有什么共同做法？
   - A) 在 seccomp 策略中阻止更多系统调用。
   - B) 为每个容器设置更低的 cgroup 限制。
   - C) 在每个工作负载周围设置虚拟机边界。
   - D) 运行每个容器时都不使用用户命名空间。

<details>
<summary>显示答案</summary>

**答案：C) 在每个工作负载周围设置虚拟机边界。**

**说明：**
根据相关公告，Lambda MicroVM 基于 Firecracker 虚拟化提供虚拟机级别的隔离，而 Nitro Sandboxes 则在由 Nitro Hypervisor 管理的轻量级虚拟机中运行 EKS Pod 和 ECS 任务。Kubernetes 多租户文档也建议使用虚拟机或用户空间内核对不可信代码进行沙箱隔离。

</details>

[内核共享容器](../../kernel/04-containers-share-kernel.md)
