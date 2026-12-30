# 共享内核的容器

> **re:Invent 2026 系列 · 第 1 部分**\
> **测试环境**：Amazon Linux 2023（内核 6.18.35，aarch64）、Docker Engine 25.0.16、cgroup v2\
> **最后更新**：2026年12月27日

当 AI 代理编写了代码，而你必须运行它时，一种常见的回答是“它在容器中运行，所以没问题”。真的是这样吗？本页在同一台主机上启动两个来自不同发行版的容器，并测量**每个容器各自拥有的内容，以及它们共享的内容**。

简而言之：这两个容器各自拥有独立的文件系统、进程列表和网络，但**它们共用一个内核。** Seccomp 和 cgroups 会缩小通往该内核的路径，并限制容器可以使用多少内核资源，但它们不会为容器提供自己的内核。

[容器背后的内核特性](./01-container-primitives.md)介绍命名空间、cgroups 和 seccomp。[内核在 cat 读取文件时做了什么](./00-cat-system-calls.md)则跟踪系统调用如何跨越用户态与内核态的边界。本页不重复这些内容，而是提出一个问题：应用所有这些特性之后，容器仍然共享什么？

## 测试环境

| 项目 | 值 |
|---|---|
| 主机 | Amazon Linux 2023.12.20260622，内核 `6.18.35-68.127.amzn2023.aarch64` |
| 运行时 | Docker Engine 25.0.16、runc、cgroup v2、内置 seccomp 配置文件 |
| 容器 | `python:3.12-alpine`（Alpine Linux v3.25）、`python:3.12-slim-bookworm`（Debian 12） |
| 测量日期 | 2026年12月20日（UTC） |

主机上已经有 Docker，因此测量使用 Docker，而不是 `unshare` 和 `nsenter`。所有命令只在这台主机上运行，没有创建任何 AWS 资源。下面的输出直接复制自运行结果，未作修改。测量脚本和原始输出位于[示例目录](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/shared-kernel/README.md)。容器 ID、PID 以及每个容器独有的命名空间编号每次运行都会变化。重新运行脚本时，启动 ID 保持不变；主机重启后，启动 ID 会改变。

从不同发行版启动两个容器。

```bash
docker run -d --name ep01-alpine python:3.12-alpine sleep 3600
docker run -d --name ep01-debian python:3.12-slim-bookworm sleep 3600
```

## 测量 1：三个发行版，一个内核

在主机和两个容器中运行相同的三个命令。它们会打印发行版名称、内核版本和启动 ID。

```text
$ grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id
PRETTY_NAME="Amazon Linux 2023.12.20260622"
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570

$ docker exec ep01-alpine sh -c 'grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
PRETTY_NAME="Alpine Linux v3.25"
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570

$ docker exec ep01-debian sh -c 'grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570
```

只有第一行不同。内核版本和启动 ID 逐字符完全相同。启动 ID 是内核在启动后首次读取时生成的一次性随机值，并会一直保持到下次启动（[random(4)](https://man7.org/linux/man-pages/man4/random.4.html)、[内核文档](https://docs.kernel.org/admin-guide/sysctl/kernel.html)）。三个地方报告了相同的值，说明它们看到的是同一次启动，也就是说，它们看到的是同一个正在运行的内核。

`/proc/version` 的内容也一致。在 Alpine 容器和 Debian 容器中读取时，其中都写着内核是为 Amazon Linux 构建的。

```text
$ cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026

$ docker exec ep01-alpine cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026

$ docker exec ep01-debian cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026
```

容器映像不包含内核。Alpine 和 Debian 映像提供的是用户态文件：C 库、shell 和软件包。[容器技术](../basics/03-container-technology.md)介绍映像和运行时，[已安装内核与正在运行的内核原理](./06-installed-vs-running-kernel.md)则介绍节点内核何时会发生变化。

## 测量 2：命名空间隐藏了什么，又无法隐藏什么

### 哪些命名空间彼此独立

`/proc/self/ns` 下的链接会显示进程所属的各类命名空间编号。编号相同表示属于同一个命名空间。列依次是主机、Alpine 容器和 Debian 容器。

```text
$ paste <(for n in /proc/self/ns/*; do readlink $n; done) <(docker exec ep01-alpine sh -c 'for n in /proc/self/ns/*; do readlink $n; done') <(docker exec ep01-debian sh -c 'for n in /proc/self/ns/*; do readlink $n; done')
cgroup:[4026531835]	cgroup:[4026533575]	cgroup:[4026533651]
ipc:[4026531839]	ipc:[4026533567]	ipc:[4026533649]
mnt:[4026531832]	mnt:[4026533196]	mnt:[4026533647]
net:[4026531833]	net:[4026533576]	net:[4026533652]
pid:[4026531836]	pid:[4026533568]	pid:[4026533650]
pid:[4026531836]	pid:[4026533568]	pid:[4026533650]
time:[4026531834]	time:[4026531834]	time:[4026531834]
time:[4026531834]	time:[4026531834]	time:[4026531834]
user:[4026531837]	user:[4026531837]	user:[4026531837]
uts:[4026531838]	uts:[4026533566]	uts:[4026533648]
```

`pid` 和 `time` 各出现两次，因为该目录还包含 `pid_for_children` 和 `time_for_children` 条目。

- `cgroup`、`ipc`、`mnt`、`net`、`pid` 和 `uts` 在三列中都不同。每个容器都有自己的命名空间。
- `time` 和 `user` 在三列中都相同。使用 Docker 默认设置时，容器使用主机的用户命名空间和时间命名空间。[容器背后的内核特性](./01-container-primitives.md#user-namespaces-why-they-were-not-the-default-for-so-long)解释了用户命名空间为何长期以来不是默认设置。

[namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html)定义了这八种命名空间类型。它们都不会隔离内核版本或内核模块。

### 被隐藏的内容：进程和网络接口

打印 PID 1 的名称，然后统计可见进程和网络接口的数量。

```text
$ sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=systemd processes=539 interfaces=12

$ docker exec ep01-alpine sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=sleep processes=5 interfaces=2

$ docker exec ep01-debian sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=sleep processes=5 interfaces=2
```

主机能看到 539 个进程和 12 个接口。每个容器能看到 5 个进程和 2 个接口，而这 5 个进程中还包括负责计数的 `sh`、`ls` 和 `grep`。这就是 PID 命名空间和网络命名空间的作用。测量 1 已经展示了挂载命名空间：相同的路径 `/etc/os-release`，在每个容器中对应的却是不同文件。

### 未被隐藏的内容：内核模块

统计内核中已加载的模块，并用 MD5 对模块名称列表进行哈希处理。

```text
$ wc -l < /proc/modules; cut -d" " -f1 /proc/modules | sort | md5sum
44
4dbe330ae0d7e82c7c8ac8a8fdbca014  -

$ docker exec ep01-alpine sh -c 'wc -l < /proc/modules; cut -d" " -f1 /proc/modules | sort | md5sum'
44
4dbe330ae0d7e82c7c8ac8a8fdbca014  -

$ docker exec ep01-debian sh -c 'wc -l < /proc/modules; cut -d" " -f1 /proc/modules | sort | md5sum'
44
4dbe330ae0d7e82c7c8ac8a8fdbca014  -

$ docker exec ep01-alpine sh -c 'head -3 /proc/modules | cut -d" " -f1-3'
af_packet_diag 12288 0
udp_diag 12288 0
veth 36864 0
```

三个地方都报告了 44 个模块，名称哈希也相同。Alpine 容器并没有加载它列出的 `veth` 模块。它读取的是主机内核中已加载的模块。

### 主机如何看到容器

从主机上查找 Alpine 容器的第一个进程。

```text
$ pid=$(docker inspect -f '{{.State.Pid}}' ep01-alpine); ps -o pid,user,comm -p $pid; grep NSpid /proc/$pid/status
    PID USER     COMMAND
 620177 root     sleep
NSpid:	620177	1
```

在容器内 PID 为 1 的 `sleep`，在主机上是 PID 620177。`NSpid` 后的两个数字分别是同一进程在主机 PID 命名空间和容器 PID 命名空间中的 ID（[proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)）。主机内核像调度其他进程一样调度它。它的所有者是主机的 `root`，因为它使用的是主机的用户命名空间。

### 一个容器的活动会显示在另一个容器中

`/proc/sys/fs/file-nr` 中的第一个数字是整个内核已分配的文件句柄数量（[proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html)）。先在 Debian 容器中读取该值。然后在 Alpine 容器中打开 `/dev/null` 30,000 次，并将这 30,000 个文件句柄保持打开五秒钟。每次 `open()` 调用都会创建一个新的文件句柄，即使打开的是同一个文件也是如此（[open(2)](https://man7.org/linux/man-pages/man2/open.2.html)）。在句柄仍打开时，以及句柄关闭后，分别在 Debian 容器中读取一次该值。

```text
$ docker exec ep01-debian cat /proc/sys/fs/file-nr
7538	0	9223372036854775807

$ docker exec -d ep01-alpine python3 -c 'import os, time; fds = [os.open("/dev/null", os.O_RDONLY) for _ in range(30000)]; time.sleep(5)'

$ sleep 2; docker exec ep01-debian cat /proc/sys/fs/file-nr
37478	0	9223372036854775807

$ sleep 6; docker exec ep01-debian cat /proc/sys/fs/file-nr
7360	0	9223372036854775807
```

Alpine 容器保持文件句柄打开期间，在 Debian 容器中读到的值从 7538 上升到 37478。句柄关闭后，数值降到了 7360。主机上的其他进程也会打开和关闭文件，因此差值并不正好是 30,000。每个进程都有自己的文件描述符表，但已分配文件句柄的数量由一个全内核共享的计数器记录，两个容器的句柄都会计入其中。

## 测量 3：seccomp 缩小通往内核的路径

Seccomp 会过滤进程可以调用的系统调用。先检查是否附加了过滤器。`Seccomp: 2` 表示处于过滤模式，`0` 表示关闭。

```text
$ grep Seccomp /proc/self/status
Seccomp:	0
Seccomp_filters:	0

$ docker exec ep01-alpine grep Seccomp /proc/self/status
Seccomp:	2
Seccomp_filters:	1
```

接下来，[syscall_probe.py](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/shared-kernel/syscall_probe.py) 会执行五个系统调用。探测程序会请求 ID、获取文件描述符并将其关闭，最后调用 `unshare(CLONE_NEWUSER)`。如果调用成功，探测进程就会移至新的用户命名空间，打印结果并退出。它不会加载任何模块、挂载任何内容，也不会触碰任何漏洞。先在 Docker 默认 seccomp 配置文件下运行一次，再关闭该配置文件后运行一次。

```text
$ docker run --rm -v "$PWD/syscall_probe.py:/probe.py:ro" python:3.12-alpine python3 /probe.py
arch=aarch64 kernel=6.18.35-68.127.amzn2023.aarch64 Seccomp=2
getpid()                           -> ok (1)
keyctl(KEYCTL_GET_KEYRING_ID)      -> EPERM (Operation not permitted)
io_uring_setup(1)                  -> EPERM (Operation not permitted)
userfaultfd(UFFD_USER_MODE_ONLY)   -> EPERM (Operation not permitted)
unshare(CLONE_NEWUSER)             -> EPERM (Operation not permitted)

$ docker run --rm --security-opt seccomp=unconfined -v "$PWD/syscall_probe.py:/probe.py:ro" python:3.12-alpine python3 /probe.py
arch=aarch64 kernel=6.18.35-68.127.amzn2023.aarch64 Seccomp=0
getpid()                           -> ok (1)
keyctl(KEYCTL_GET_KEYRING_ID)      -> ok (440238886)
io_uring_setup(1)                  -> ok (3)
userfaultfd(UFFD_USER_MODE_ONLY)   -> ok (3)
unshare(CLONE_NEWUSER)             -> ok (0)
```

**它能限制什么。** 在默认配置文件下，有四个调用被拒绝，并返回 `EPERM`。关闭配置文件且不做其他改动时，这四个调用都成功了。请求会到达内核中的密钥环、io_uring、userfaultfd 和用户命名空间创建代码。[Docker 文档](https://docs.docker.com/engine/security/seccomp/)将默认配置文件描述为一份允许列表，它会阻止 300 多个系统调用中的约 44 个。其效果也有记录可查。Docker 的[安全性未发生事件](https://docs.docker.com/engine/security/non-events/)页面将 CVE-2016-0728 列为默认 seccomp 配置文件阻止的漏洞；该漏洞可通过 `keyctl()` 调用提升权限。探测程序中返回 `EPERM` 的正是这个系统调用。

**它不能限制什么。** 同一个主机内核仍然会处理每个获准的系统调用。两段输出中的 `kernel=` 值都是主机的内核版本。允许的调用范围也很广。统计这个主机内核头文件中定义的系统调用编号数量。此操作需要 `gcc` 和内核头文件。

```text
$ printf '#include <sys/syscall.h>\n' | gcc -E -dM - | grep -c '^#define __NR_'
325
```

此内核（aarch64）定义了 325 个系统调用编号。根据 Docker 提供的数据，配置文件会阻止其中一部分，其余调用仍可由容器中的代码发起。Docker 的[安全性未发生事件](https://docs.docker.com/engine/security/non-events/)页面在“未缓解的漏洞”一节中列出了 Dirty COW（CVE-2016-5195）。页面还指出，在某些操作系统上，将 seccomp 对 `ptrace` 的过滤与只读的 `/proc/self/mem` 结合，可以部分缓解该漏洞。对于可通过获准系统调用触及的内核漏洞，seccomp 无法阻止它。

Kubernetes 还需要检查一点。根据 [Kubernetes seccomp 教程](https://kubernetes.io/docs/tutorials/security/seccomp/)，如果节点上的 kubelet 未启用 `--seccomp-default`，那么没有设置配置文件的 Pod 会以 `Unconfined` 状态运行。这正是上面第二段输出中的状态。[Pod 安全标准](../security/03-pod-security-standards.md)介绍了如何设置配置文件。

## 测量 4：cgroups 限制资源用量

创建一个容器，将其内存限制为 64 MiB、进程数限制为 16、CPU 限制为半个 CPU，然后读取它的 cgroup 文件。

```text
$ docker run --rm --memory 64m --memory-swap 64m --pids-limit 16 --cpus 0.5 python:3.12-alpine sh -c 'cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/pids.max /sys/fs/cgroup/cpu.max'
67108864
16
50000 100000
```

**它能限制什么。** 内核会强制执行这些限制。尝试分配 256 MiB 的进程不会打印 `allocated 256 MiB`，而是以代码 137（128 + SIGKILL 9）退出。尝试启动 30 个进程的 shell 会在 `fork` 时失败。

```text
$ docker run --rm --memory 64m --memory-swap 64m python:3.12-alpine python3 -c 'data = bytearray(256 * 1024 * 1024); print("allocated 256 MiB")'; echo "exit code: $?"
exit code: 137

$ sudo dmesg | grep -o 'Memory cgroup out of memory: Killed process [0-9]* ([^)]*)' | tail -1
Memory cgroup out of memory: Killed process 622431 (python3)

$ docker run --rm --pids-limit 16 python:3.12-alpine sh -c 'for i in $(seq 1 30); do sleep 2 & done; wait; echo done'
sh: line 0: can't fork: Resource temporarily unavailable
```

终止记录保存在主机的内核日志中。强制执行限制的也是这个共享内核。

**它不能限制什么。** 在同样受限的容器中，读取总内存、CPU 数量、内核版本和启动 ID，然后与主机进行比较。

```text
$ docker run --rm --memory 64m --memory-swap 64m --pids-limit 16 --cpus 0.5 python:3.12-alpine sh -c 'grep MemTotal /proc/meminfo; nproc; uname -r; cat /proc/sys/kernel/random/boot_id'
MemTotal:       129545800 kB
16
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570

$ grep MemTotal /proc/meminfo; nproc
MemTotal:       129545800 kB
16
```

容器虽然被限制为 64 MiB，但 `MemTotal` 显示的是主机约 123.5 GiB 的总内存，`nproc` 显示的是主机的 16 个 CPU。内核版本和启动 ID 与测量 1 中相同。cgroup 会统计资源用量并强制执行上限，但它不会为容器提供另一个内核，也不会减少容器可以发起的系统调用。[容器背后的内核特性](./01-container-primitives.md#cgroups-how-much-can-it-use)介绍了 cgroup v2 下的 OOM 诊断和 CPU 限流。

完成后删除容器。

```bash
docker rm -f ep01-alpine ep01-debian
```

## 单个内核漏洞的影响范围

本节不会执行任何操作，只引用公开的 CVE 记录和官方文档。

这些测量结果可以归结为一句话：一台 6.18.35 内核会处理这台主机上所有容器的系统调用。如果该内核代码存在权限提升漏洞，那么从任意容器发起的攻击都会到达同一个内核。

[Kubernetes 多租户文档](https://kubernetes.io/docs/concepts/security/multi-tenancy/)描述了相同的结构：容器是运行在共享内核上的进程，逃逸容器的攻击者可以访问主机，以及主机上的所有进程和文件。对于不受信任的代码，该文档建议使用沙箱隔离：将每个 Pod 运行在独立的执行环境中，例如虚拟机或用户态内核。

下表列出了公开的 Linux 内核 CVE。描述内容为 NVD 记录的摘要。

| CVE | NVD 描述摘要 | 与本页测量结果的关联 |
|---|---|---|
| [CVE-2022-0847](https://nvd.nist.gov/vuln/detail/CVE-2022-0847)（Dirty Pipe） | 管道缓冲区中存在未初始化的标志。未提权的本地用户可以写入由只读文件支撑的页缓存页面并提升权限 | 管道是容器中的常用功能。公开的 [Docker 默认 seccomp 配置文件](https://github.com/moby/profiles/blob/main/seccomp/default.json)允许列表中包含 `pipe2` 和 `splice` |
| [CVE-2022-0492](https://nvd.nist.gov/vuln/detail/CVE-2022-0492) | cgroup v1 `release_agent` 处理逻辑存在缺陷。在某些情况下，该缺陷会提升权限并绕过命名空间隔离 | cgroups 本身也是内核代码，尽管它是一种隔离机制。该代码中的漏洞破坏了隔离 |
| [CVE-2022-0185](https://nvd.nist.gov/vuln/detail/CVE-2022-0185) | 文件系统上下文中的堆缓冲区溢出。启用非特权用户命名空间时，或在命名空间中拥有 `CAP_SYS_ADMIN` 时，可能导致权限提升 | `unshare(CLONE_NEWUSER)` 是此漏洞前置条件所需的这类调用。测量 3 中默认配置文件阻止了它；在未启用 seccomp 的容器中，该调用成功了 |
| [CVE-2024-1086](https://nvd.nist.gov/vuln/detail/CVE-2024-1086) | netfilter nf_tables 中存在释放后使用漏洞，可在本地提升权限 | Netfilter 是主机内核的一项功能（[容器背后的内核特性](./01-container-primitives.md#netfilter-and-conntrack-the-reality-of-kubernetes-networking)） |

根据 NVD 记录，这四个漏洞都在 [CISA 已知遭利用漏洞目录](https://www.cisa.gov/known-exploited-vulnerabilities-catalog)中，这意味着它们曾被用于真实攻击。

这些都是已经修复的历史案例。请查看你的发行版安全公告，以确认所运行内核的补丁状态，例如查看 [Amazon Linux 安全中心](https://alas.aws.amazon.com/alas2023.html)。每个补丁都会修复一个漏洞，但整体结构不会改变。当新漏洞可以从容器内触发并使攻击者控制主机内核时，其影响范围仍会覆盖主机，以及所有共享该内核的容器。攻击可以从哪些容器发起，取决于漏洞的前置条件。表中的 CVE-2022-0185 就要求启用非特权用户命名空间，或在命名空间中拥有 `CAP_SYS_ADMIN`。

## 总结

| 机制 | 限制了什么（实测） | 仍然存在什么（实测） |
|---|---|---|
| 命名空间 | 可见进程数从 539 降至 5，接口数从 12 降至 2；每个容器拥有自己的文件系统 | 内核版本、启动 ID、44 个内核模块、用户和时间命名空间、全内核共享的文件句柄计数 |
| seccomp | 探测程序中的四个调用返回 `EPERM` | 所有获准调用仍由同一个主机内核处理 |
| cgroups | 超过 64 MiB 的进程被终止，进程数上限为 16 | 可见主机的内存总量和 CPU 数量；内核和系统调用不变 |

AI 编写的代码，其行为可能无法事先确定。仅靠容器来隔离时，这类代码仍会直接调用主机内核的系统调用。仍然有必要叠加使用 seccomp、功能权限（capabilities）和 LSM。不过，所有这些防御机制都位于共享内核之内。[运行时安全](../security/08-runtime-security.md)介绍检测和策略，[EKS 上的代理沙箱](../ai-ml/09-agent-sandbox.md)则介绍如何通过更改运行时来强化 Kubernetes 中的隔离边界。

## 检查你的理解

容器使用 `--memory 64m` 和默认 seccomp 配置文件运行。在容器内执行 `uname -r` 时，输出值会与主机不同吗？

<details>
<summary>显示答案</summary>

不会。测量 4 中，内存限制为 64 MiB 的容器打印出的内核版本与主机相同，都是 `6.18.35-68.127.amzn2023.aarch64`。cgroup 会限制资源用量，seccomp 会减少可发起的系统调用。它们都不会改变容器所使用的内核。

</details>

[在测验中回顾哪些内容被隐藏、哪些没有](../quizzes/kernel/04-containers-share-kernel-quiz.md)

## 下一篇：AWS 为何使用虚拟机边界

[Kubernetes 多租户文档](https://kubernetes.io/docs/concepts/security/multi-tenancy/)指出了两种避免工作负载直接共享主机内核的方式：虚拟机和用户态内核。虚拟机会为每个工作负载提供自己的内核。像 [gVisor](https://gvisor.dev/docs/) 这样的用户态内核会先在用户态处理应用的系统调用，而不是将它们直接传递给主机内核。本系列接下来的两部分将介绍虚拟机边界。re:Invent 2026 演讲 SVS337 [AWS Lambda MicroVM：为代理及更多场景提供强隔离](https://youtu.be/KVQbayaDUkQ)的介绍总结了现有方案：“虚拟机隔离效果好，但启动较慢”，“容器速度快，但共享内核”，而函数可以缩容至零，但会限制状态。

AWS 于 2026 年宣布的两项服务将隔离边界向虚拟机方向推进。下表只复述公告中明确说明的内容。

| | [AWS Lambda MicroVM](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/)（2026年6月） | [AWS Nitro Sandboxes](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)（2026年11月） |
|---|---|---|
| 隔离边界 | 基于 Firecracker 虚拟化的虚拟机级隔离 | 由 Nitro Hypervisor 管理的轻量级虚拟机，提供硬件隔离 |
| 目标对象 | 用户或 AI 提供的代码。每位用户或每个任务对应一个 MicroVM | Amazon EKS Pods、Amazon ECS 任务、轻量级虚拟机，以及在其中运行的 AI 代理 |
| 公告中说明的功能 | 几乎即时启动和恢复，最长可暂停并恢复 8 小时，可从 Dockerfile 构建 MicroVM 映像，每个 MicroVM 都有专属 HTTPS URL | 多个工作负载共享一台 EC2 实例，而每个 Pod 或任务都获得自己的虚拟机；在 EKS 和 ECS 中只需一行改动即可启用；Pod Identity、VPC CNI、EBS/EFS/S3 和 CloudWatch 继续正常工作；支持加密证明 |
| 可用区域 | 美国东部（弗吉尼亚北部）、美国东部（俄亥俄）、美国西部（俄勒冈）、亚太地区（东京）、欧洲（爱尔兰） | 大多数基于 Nitro 的 EC2 实例；所有商业区域；无需额外付费 |

演讲 CMP303 [AWS Nitro 系统深入解析：安全、隔离与创新](https://youtu.be/MybIXIXfhQU)的介绍称，第六代 Nitro 系统引入了 AWS Nitro Isolation Engine，将形式化验证引入云隔离，并将 Nitro 级隔离扩展到容器。

本页未验证的内容留待后续部分介绍。

- **未验证**：MicroVM 或 Nitro Sandbox 内部的 `uname -r` 和启动 ID 是否不同于主机及相邻工作负载。后续部分将使用相同命令进行测量。
- **未验证**：Nitro Sandboxes 的“只需一行改动”具体指哪个字段，以及支持哪些实例类型。
- **未验证**：启动时间和开销数据。两份公告都没有给出具体数值。

第 2 部分介绍 Lambda MicroVM（Firecracker）。第 3 部分介绍通过硬件隔离 EKS Pod 的 Nitro Sandboxes。

## 参考资料

- [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) · [seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) · [random(4)](https://man7.org/linux/man-pages/man4/random.4.html) · [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) · [proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html)
- [控制组 v2 · Linux 内核文档](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [Docker 的 Seccomp 安全配置文件](https://docs.docker.com/engine/security/seccomp/) · [Docker 安全性未发生事件](https://docs.docker.com/engine/security/non-events/)
- [多租户 · Kubernetes](https://kubernetes.io/docs/concepts/security/multi-tenancy/) · [使用 seccomp 限制容器的系统调用 · Kubernetes](https://kubernetes.io/docs/tutorials/security/seccomp/)
- NVD：[CVE-2022-0847](https://nvd.nist.gov/vuln/detail/CVE-2022-0847) · [CVE-2022-0492](https://nvd.nist.gov/vuln/detail/CVE-2022-0492) · [CVE-2022-0185](https://nvd.nist.gov/vuln/detail/CVE-2022-0185) · [CVE-2024-1086](https://nvd.nist.gov/vuln/detail/CVE-2024-1086) · [CVE-2016-5195](https://nvd.nist.gov/vuln/detail/CVE-2016-5195)
- [AWS 推出 Lambda MicroVM，为用户和 AI 生成的代码提供隔离执行环境](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/)
- [推出 AWS Nitro Sandboxes：在 Amazon EKS、ECS 和 EC2 上提供硬件隔离的 Pod、任务和虚拟机](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)
- [AWS Lambda MicroVM：为代理及更多场景提供强隔离（SVS337）](https://youtu.be/KVQbayaDUkQ) · [AWS Nitro 系统深入解析：安全、隔离与创新（CMP303）](https://youtu.be/MybIXIXfhQU)
