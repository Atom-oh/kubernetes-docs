# Linux 基础

> **支持的版本**：已审阅的示例：Ubuntu 24.04 LTS、Debian 13、Amazon Linux 2023；软件包/服务名称因发行版而异 **最后更新**：2026年9月15日

理解 Linux 基础知识对于理解 Kubernetes 和容器技术至关重要。本文介绍了在 Kubernetes 环境中特别重要的 Linux 核心概念。

如果你还不熟悉终端和网络，请从[从零开始学习 Linux 网络](../networking/beginner/README.md)的第 1 课开始。之后，本文也可作为容器和内核概念的深入参考资料。

## 实验环境设置

如需跟随本文示例操作，你需要准备以下环境：

### 必需环境

* Linux 操作系统（推荐 Ubuntu 24.04 LTS、Debian 13 或 Amazon Linux 2023）
* 终端访问权限
* sudo 权限

### 云环境设置（可选）

请使用隔离的培训 VM。对于 AWS，请选择架构和区域均正确的 AL2023；旧的硬编码 AMI 不具备可移植性。AWS 列出的 AL2 标准支持已于 2026 年 6 月 30 日结束。以下命令仅用于查找 AMI；请另行安排实例创建和范围受限的访问权限，然后连接到现有实例。

```bash
# Read-only AMI discovery; select a kernel-specific parameter when reproducibility is required.
aws ssm get-parameter --region us-east-1 \
  --name /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64 \
  --query Parameter.Value --output text

# SSH connection
ssh -i your-key.pem ec2-user@your-instance-public-ip
```

### 本地环境设置（可选）

如需在本地练习，可以使用以下任一方式：

* **VirtualBox + Vagrant**：搭建虚拟机环境
* **WSL2**：在 Windows 上使用 Linux 环境
* **Docker**：适用于基本的 shell 练习；普通容器无法提供完整的 systemd 主机，也没有权限进行主机网络/内核练习。

## 目录

* [Linux 内核和用户空间](01-linux-basics.md#linux-kernel-and-user-space)
* [进程管理](01-linux-basics.md#process-management)
* [命名空间](01-linux-basics.md#namespaces)
* [cgroups（控制组）](01-linux-basics.md#cgroups-control-groups)
* [文件系统](01-linux-basics.md#file-system)
* [网络基础](01-linux-basics.md#networking-basics)
* [安全上下文](01-linux-basics.md#security-context)
* [systemd 和服务管理](01-linux-basics.md#systemd-and-service-management)
* [内核参数和模块](01-linux-basics.md#kernel-parameters-and-modules)
* [系统资源限制](01-linux-basics.md#system-resource-limits)
* [日志管理](01-linux-basics.md#log-management)
* [DNS 和网络配置](01-linux-basics.md#dns-and-network-configuration)
* [时间同步](01-linux-basics.md#time-synchronization)
* [软件包管理](01-linux-basics.md#package-management)
* [Linux 必备命令](01-linux-basics.md#essential-linux-commands)
* [与容器相关的 Linux 功能](01-linux-basics.md#container-related-linux-features)

## Linux 内核和用户空间

### 内核的作用

> **核心概念**：Linux 内核是操作系统的核心，充当硬件和软件之间的中介。

Linux 内核是操作系统的核心，充当硬件和软件之间的中介。其主要功能包括：

* **进程管理**：创建、调度和终止进程
* **内存管理**：分配虚拟内存和物理内存
* **设备管理**：与硬件设备通信
* **系统调用接口**：为用户空间程序访问内核服务提供途径

### 用户空间

用户空间是普通应用程序运行的内存区域。用户空间程序通过系统调用访问内核服务。

![Linux 用户空间、内核空间和硬件层：应用程序和 shell 通过系统库和系统调用接口访问内核子系统，设备驱动程序则访问 CPU、内存、存储设备和网卡。](../.gitbook/assets/en-basics-01-linux-basics-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-01-linux-basics-0.html)

### 系统调用示例

| 系统调用 | 描述           | 相关命令    |
| ----------- | --------------------- | ------------------- |
| `fork()`    | 创建新进程    | `ps`、`top`         |
| `exec()`    | 执行程序       | `bash`、`sh`        |
| `open()`    | 打开文件             | `cat`、`less`       |
| `read()`    | 从文件读取数据   | `cat`、`grep`       |
| `write()`   | 向文件写入数据    | `echo`、`tee`       |
| `socket()`  | 创建网络套接字 | `netstat`、`ss`     |
| `clone()`   | 创建命名空间      | `unshare`、`docker` |

这个跟踪示例：[使用 strace 跟踪 cat 读取文件一行内容时的 openat、read 和 write 系统调用](https://blog.atomai.click/linux-file-read/)（韩语）展示了文件描述符和权限检查的实际运行过程。

### Linux 内核架构

![分层展示的 Linux 内核架构：应用程序和 shell 通过系统库和系统调用接口进入内核，内核子系统则通过设备驱动程序控制硬件。](../.gitbook/assets/en-basics-01-linux-basics-1.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-01-linux-basics-1.html)

## 进程管理

### 进程和线程

* **进程**：正在运行的程序实例，拥有独立的内存空间
* **线程**：在进程内执行的工作单元；同一进程中的线程共享内存空间

### 进程状态

* **运行中**：当前正在 CPU 上执行
* **等待中**：等待 I/O 完成或事件发生
* **就绪**：已准备好运行，但正在等待分配 CPU
* **僵尸**：已终止，但父进程尚未检查其状态
* **已停止**：处于挂起状态

### 进程管理常用命令

```bash
# View process list
ps aux

# Real-time process monitoring
top

# Enhanced real-time process monitoring
htop

# Terminate process
kill <PID>
killall <process-name>

# Background execution
command &

# Job management
jobs
fg %<job-number>
bg %<job-number>
```

## 命名空间

命名空间是 Linux 内核的一项功能，可隔离进程组，使每个组都能独立查看系统资源。这是容器技术的核心组成部分。

### 主要命名空间类型

* **PID 命名空间**：隔离进程 ID，使容器可以拥有自己的 PID 1（init）
* **网络命名空间**：隔离网络栈（接口、IP 地址、路由表、防火墙等），是容器网络的基础
* **挂载命名空间**：隔离挂载表；隔离文件系统内容和容器根目录需要适当的挂载/根目录配置
* **UTS 命名空间**：隔离主机名和 NIS 域名（不是 DNS 域名），使每个容器都拥有唯一的主机标识符
* **IPC 命名空间**：隔离进程间通信资源（共享内存、信号量、消息队列等），对于微服务架构中的服务隔离十分重要
* **用户命名空间**：隔离用户 ID 和组 ID，支持无 root 容器执行，从而增强安全性
* **cgroup 命名空间**：隔离 cgroup 根目录，为容器内部提供资源限制的可见性
* **时间命名空间**：虚拟化 CLOCK_MONOTONIC/CLOCK_BOOTTIME 偏移量（Linux 5.6+），不虚拟化实时时钟

### 命名空间相关命令

```bash
# Check process namespaces
ls -la /proc/<PID>/ns/

# Execute command in new namespace
sudo unshare --mount --net --pid --fork --mount-proc bash

# Enter existing process's namespace
sudo nsenter --target <PID> --net --pid bash

# Create and manage network namespaces
ip netns add <name>
ip netns exec <name> <command>

# Using user namespace for rootless container execution
unshare --user --map-root-user --mount --net bash

# Using time namespace (Linux 5.6+)
sudo unshare --time --fork bash
```

## cgroups（控制组）

cgroups 是 Linux 内核的一项功能，可限制和隔离进程组的资源使用。它用于实现容器资源限制，是云原生环境和 Kubernetes 中资源管理的核心技术。

### cgroups 的主要功能

* **CPU 时间限制**：限制进程组可使用的 CPU 时间并分配 CPU 核心
* **内存限制**：限制进程组可使用的内存并控制 OOM（内存不足）行为
* **块 I/O 限制**：限制磁盘 I/O 带宽并设置优先级
* **网络流量控制**：将 tc/eBPF 与 cgroup 分类结合使用；cgroup v2 没有独立的网络带宽控制项
* **设备访问控制**：控制对特定设备的访问并管理权限
* **PIDs 控制**：限制进程创建数量，以防止 fork 炸弹
* **冻结器**：暂停和恢复进程组（用于暂停容器）
* **cpuset**：将进程绑定到特定 CPU 核心和 NUMA 节点

### cgroups v1 和 v2

* **cgroups v1**：每种资源类型分别使用独立的层级结构，旧版系统仍在使用
* **cgroups v2**：使用统一的单一层级结构，便于更一致地管理，是现代发行版中的默认版本
* **混合模式**：同时使用 v1 和 v2，在保持兼容性的同时利用新功能

### cgroups 相关命令

```bash
# Check cgroups
ls -la /sys/fs/cgroup/                     # cgroups v2
ls -la /sys/fs/cgroup/cpu /sys/fs/cgroup/memory  # cgroups v1

# cgroups management through systemd (modern approach)
sudo systemctl set-property --runtime <service-name> CPUQuota=20%
sudo systemctl set-property --runtime <service-name> MemoryMax=1G
sudo systemctl set-property --runtime <service-name> IOWeight=500

# Check process cgroup
cat /proc/<PID>/cgroup

# Run only the example command inside a transient cgroup managed by systemd.
sudo systemd-run --scope -p CPUQuota=20% -p MemoryHigh=768M -p MemoryMax=1G sleep 60
# memory.max/high take one byte count or "max"; cpu.max takes quota and period.
# Do not move your shell into systemd-owned user.slice or edit its control files.

# Container runtime and cgroups
podman stats  # Monitor container resource usage
docker run --cpus=0.5 --memory=512m nginx  # Set resource limits
```

## 文件系统

### 文件系统层次结构

Linux 采用层次化的文件系统结构，起点是单个根目录（`/`）。

主要目录：

* `/bin`：基本命令
* `/sbin`：系统管理命令
* `/etc`：系统配置文件
* `/home`：用户主目录
* `/var`：可变数据（日志、缓存等）
* `/tmp`：临时文件
* `/usr`：用户程序和数据
* `/proc`：进程和内核信息（虚拟文件系统）
* `/sys`：系统和硬件信息（虚拟文件系统）

### 文件系统类型

* **ext4**：常见的 Linux 文件系统；默认值因发行版而异
* **XFS**：适用于大型文件系统
* **Btrfs**：提供快照和压缩等高级功能
* **OverlayFS**：将多个目录呈现为单个目录（常用于容器）
* **tmpfs**：以内存为后备存储的临时文件系统；除非为其禁用 swap，否则页面可能会被换出

### 挂载和卷

```bash
# Mount file system
mount -t <filesystem-type> <source> <mount-point>

# Check mounted file systems
mount
df -h

# Unmount file system
umount <mount-point>
```

## 网络基础

### 网络接口

* **lo**：环回接口（127.0.0.1）
* **eth0、ens3 等**：物理网络接口
* **docker0、cni0 等**：虚拟网桥接口（容器网络）

### 网络配置命令

```bash
# Check network interfaces
ip addr show
ifconfig

# Check routing table
ip route
route -n

# Check network connections
netstat -tuln
ss -tuln

# Network packet analysis
tcpdump -i <interface>
```

### 网络命名空间和虚拟接口

```bash
# Create network namespace
ip netns add <namespace-name>

# Create virtual ethernet pair
ip link add <veth1> type veth peer name <veth2>

# Connect virtual interface to namespace
ip link set <veth2> netns <namespace-name>
```

## 安全上下文

### 用户和组

* **UID（用户 ID）**：用户标识符
* **GID（组 ID）**：组标识符
* **root（UID 0）**：具有管理权限的特殊用户

### 文件权限

Linux 文件权限由读取（r）、写入（w）和执行（x）权限组成，分别适用于所有者、所属组和其他用户。

![10 个字符的 ls -l 权限字符串如何拆分为一个文件类型字符，以及分别表示所有者、所属组和其他用户的 r w x 三元组；并解析 drwxr-xr-- 为一个目录，其中所有者拥有全部权限，所属组拥有读取/执行权限，其他用户只有读取权限。](../.gitbook/assets/en-basics-01-linux-basics-2.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-01-linux-basics-2.html)

### 权限相关命令

```bash
# Change file permissions
chmod 755 <filename>  # rwxr-xr-x
chmod u+x <filename>  # Add execute permission for owner

# Change file owner
chown <user>:<group> <filename>

# Special permissions
chmod 4755 <filename>  # Set setuid
chmod 2755 <filename>  # Set setgid
chmod 1755 <filename>  # Set sticky bit
```

### SELinux 和 AppArmor

* **SELinux（安全增强型 Linux）**：由 NSA 开发的强制访问控制系统
* **AppArmor**：使用针对各个程序的安全配置文件进行访问控制的系统

```bash
# Check SELinux status
getenforce

# Only in a reviewed isolated lab: permissive disables enforcement system-wide.
# sudo setenforce 0
# Restore the original mode after investigation; do not use permissive as a generic fix.

# Check AppArmor status
aa-status

# AppArmor profile management
aa-enforce /etc/apparmor.d/<profile>
aa-complain /etc/apparmor.d/<profile>
```

## systemd 和服务管理

systemd 是现代 Linux 系统的 init 系统和服务管理器。它用于管理 Kubernetes 节点上的 kubelet 和 containerd 等核心服务。

### systemd 的主要功能

* **服务管理**：启动、停止、重启、启用/禁用系统服务
* **依赖管理**：自动管理服务依赖关系并并行启动
* **日志记录**：通过 journald 集成管理日志
* **定时器**：可替代 cron 的定时器单元
* **资源管理**：通过 cgroups 设置各服务的资源限制

### systemd 单元类型

* **service**：系统服务（例如 kubelet.service、containerd.service）
* **socket**：基于套接字的激活
* **target**：单元组（类似运行级别）
* **timer**：计划任务
* **mount**：文件系统挂载
* **device**：设备单元

### systemd 命令

```bash
# Check service status
systemctl status kubelet
systemctl status containerd

# Service control
systemctl start <service>
systemctl stop <service>
systemctl restart <service>
systemctl reload <service>  # Reload configuration

# Set auto-start at boot
systemctl enable <service>
systemctl disable <service>

# Check service logs
journalctl -u kubelet -f  # Real-time logs
journalctl -u kubelet --since "1 hour ago"
journalctl -u kubelet --no-pager

# List all services
systemctl list-units --type=service
systemctl list-unit-files --type=service

# Check failed services
systemctl --failed

# Reload systemd configuration
systemctl daemon-reload
```

### 编写 systemd 单元文件

下面通过一个简单的培训服务说明单元结构。使用 systemctl cat kubelet 检查 kubelet；保留由发行版/kubeadm 管理的单元和 drop-in 文件，不要替换它们。

```ini
# /etc/systemd/system/linux-basics-demo.service
[Unit]
Description=Linux basics training service
Documentation=man:systemd.service(5)
Wants=network-online.target
After=network-online.target

[Service]
ExecStart=/usr/bin/sleep infinity
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

[systemd 自动启动与文件来源原则](./07-systemd-autostart-file-origin.md)介绍哪些单元会在启动时运行、原因何在，以及如何追踪哪个软件包将单元及其可执行文件安装到了相应位置。

### systemd 资源限制

以下命令假设上面的培训单元已保存，并且已在实验 VM 中完成 daemon-reload。不要将这些教学用限制应用到生产环境的 kubelet/containerd。

```bash
# CPU limit (20%)
sudo systemctl set-property --runtime linux-basics-demo.service CPUQuota=20%

# Memory limit (1GB)
sudo systemctl set-property --runtime linux-basics-demo.service MemoryMax=1G

# I/O weight setting (1-10000, default 100)
sudo systemctl set-property --runtime linux-basics-demo.service IOWeight=500

# Check settings
systemctl show linux-basics-demo.service | grep -E 'CPUQuota|MemoryMax|IOWeight'
```

## 内核参数和模块

### 通过 sysctl 设置内核参数

sysctl 是用于查询和修改正在运行的内核参数的工具。在配置 Kubernetes 集群时，它对于调整网络和系统参数至关重要。

#### CNI 专用 sysctl 设置和调优示例

这些设置并非每个 Kubernetes 节点的强制默认值。请检查所选 IP 地址族、CNI 和 Service 代理的要求。网桥 netfilter 设置仅适用于使用 br_netfilter 的配置。未经测量，不要将性能/ARP/conntrack 数值应用到生产环境；请记录现有数值，并使用隔离的培训 VM。

```bash
# Enable IP forwarding (required for container networking)
sudo sysctl -w net.ipv4.ip_forward=1
sudo sysctl -w net.ipv6.conf.all.forwarding=1

# Enable bridge traffic to pass through iptables (only for CNI configurations requiring bridge netfilter)
sudo sysctl -w net.bridge.bridge-nf-call-iptables=1
sudo sysctl -w net.bridge.bridge-nf-call-ip6tables=1

# Increase maximum file descriptor count
sudo sysctl -w fs.file-max=2097152

# Network performance tuning
sudo sysctl -w net.core.somaxconn=32768
sudo sysctl -w net.ipv4.tcp_max_syn_backlog=8192
sudo sysctl -w net.core.netdev_max_backlog=16384

# ARP cache settings (for large clusters)
sudo sysctl -w net.ipv4.neigh.default.gc_thresh1=80000
sudo sysctl -w net.ipv4.neigh.default.gc_thresh2=90000
sudo sysctl -w net.ipv4.neigh.default.gc_thresh3=100000

# Check current settings
sysctl net.ipv4.ip_forward
sysctl -a | grep bridge-nf-call

# Persistent settings (/etc/sysctl.conf or /etc/sysctl.d/*.conf)
cat <<EOF | sudo tee /etc/sysctl.d/99-kubernetes.conf
net.ipv4.ip_forward = 1
net.bridge.bridge-nf-call-iptables = 1
net.bridge.bridge-nf-call-ip6tables = 1
EOF

# Apply settings
sudo sysctl --system
```

### 内核模块管理

模块取决于运行时/CNI/存储方案。自 Kubernetes 1.35 起，IPVS 模式已弃用；以下 IPVS 命令仅适用于现有的 IPVS 集群。不要在新集群中预加载列出的所有模块。

```bash
# Load modules
sudo modprobe overlay  # OverlayFS (container storage)
sudo modprobe br_netfilter  # Bridge networking
sudo modprobe ip_vs  # IPVS load balancing (kube-proxy IPVS mode)
sudo modprobe ip_vs_rr  # Round Robin algorithm
sudo modprobe ip_vs_wrr  # Weighted Round Robin
sudo modprobe ip_vs_sh  # Source Hashing

# Check loaded modules
lsmod | grep overlay
lsmod | grep br_netfilter

# Check module information
modinfo overlay

# Set auto-load at boot
cat <<EOF | sudo tee /etc/modules-load.d/kubernetes.conf
overlay
# Add br_netfilter only if required by the chosen CNI.
EOF

# Unload module
sudo modprobe -r <module-name>
```

### 检查内核版本和功能

```bash
# Check kernel version
uname -r

# Check kernel compile options
cat /boot/config-$(uname -r) | grep OVERLAY
cat /boot/config-$(uname -r) | grep NETFILTER

# Check available kernel features
cat /proc/filesystems  # Supported file systems
cat /proc/sys/net/ipv4/ip_forward  # IP forwarding status
```

## 系统资源限制

### ulimit - 每用户资源限制

ulimit 用于限制进程可使用的系统资源。Kubernetes 节点可能需要调整这些限制，以确保资源充足。

```bash
# Check current limits
ulimit -a

# Key limit items
ulimit -n      # Number of open file descriptors
ulimit -u      # Maximum number of processes
ulimit -m      # RSS limit; not enforced on modern Linux
ulimit -v      # Virtual memory size

# Change limits (current session)
ulimit -n 65536  # Increase file descriptors to 65536

# Persistent settings (/etc/security/limits.conf)
sudo tee -a /etc/security/limits.conf <<EOF
*               soft    nofile          65536
*               hard    nofile          65536
*               soft    nproc           32768
*               hard    nproc           32768
EOF

# Settings for specific users/groups
sudo tee -a /etc/security/limits.conf <<EOF
root            soft    nofile          65536
root            hard    nofile          65536
@docker         soft    nofile          65536
@docker         hard    nofile          65536
EOF
```

### PAM 限制设置

limits.conf 适用于使用 pam_limits 的新登录会话。普通 systemd 系统服务不会自动继承这些限制；请使用 LimitNOFILE/TasksMax 等服务 drop-in 文件。现有会话/进程不会受到影响。请检查发行版的 PAM 配置链，不要盲目追加重复的 common-session 条目。

```bash
# Inspect the active configuration; PAM file names differ by distribution.
grep -R pam_limits.so /etc/pam.d
systemctl show kubelet -p LimitNOFILE -p TasksMax
```

### 检查每个进程的资源

```bash
# Check current resource limits for a process
cat /proc/<PID>/limits

# Check file descriptors for a specific process
find /proc/<PID>/fd -mindepth 1 -maxdepth 1 -printf '%f\n' | wc -l
```

## 日志管理

### journald - systemd 集成式日志记录

journald 是 systemd 的日志系统，用于管理 Kubernetes 节点上的系统服务日志。

```bash
# Full system logs
journalctl

# Specific service logs
journalctl -u kubelet
journalctl -u containerd
journalctl -u docker

# Real-time logs (similar to tail -f)
journalctl -u kubelet -f

# Time range specification
journalctl --since "2025-11-24 10:00:00"
journalctl --since "1 hour ago"
journalctl --since yesterday
journalctl --until "2025-11-24 12:00:00"

# Filter by priority
journalctl -p err        # Error and higher severity (0-3)
journalctl -p warning    # Warnings and above
journalctl -p debug      # All including debug

# Change output format
journalctl -u kubelet -o json        # JSON format
journalctl -u kubelet -o json-pretty # Pretty JSON
journalctl -u kubelet -o cat         # Messages only

# Boot logs
journalctl -b           # Current boot logs
journalctl -b -1        # Previous boot logs
journalctl --list-boots # Boot list

# Check disk usage
journalctl --disk-usage

# Clean logs
journalctl --vacuum-time=7d   # Remove archived journal files older than 7 days
journalctl --vacuum-size=1G   # Remove oldest archived journals toward 1GiB total
```

### journald 配置

```bash
# journald configuration file
sudo vi /etc/systemd/journald.conf

# Key configuration options
# Storage=persistent        # Persistent storage to disk
# SystemMaxUse=1G          # Maximum disk usage
# SystemKeepFree=500M      # Minimum free space
# MaxRetentionSec=1month   # Maximum retention period

# Apply configuration
sudo systemctl restart systemd-journald
```

### 传统 syslog

部分系统仍使用 syslog。

```bash
# syslog file locations
# /var/log/syslog         # Debian/Ubuntu
# /var/log/messages       # RHEL/CentOS

# Real-time log viewing
tail -f /var/log/syslog

# Log search
grep "kubelet" /var/log/syslog
grep -i "error" /var/log/syslog
```

### 日志轮转

对于普通应用程序文件，请使用 logrotate。copytruncate 存在复制/截断竞态，可能导致记录丢失；如果应用程序支持重新打开日志，优先采用这种方式。Kubelet 自行管理 CRI 容器日志的轮转。

```bash
# logrotate configuration
sudo vi /etc/logrotate.d/linux-basics-demo

# File content (only application text logs not managed by kubelet):
```

```text
/var/log/linux-basics-demo/*.log {
    daily
    rotate 7
    missingok
    notifempty
    compress
    delaycompress
    copytruncate
}
```

```bash
# Run rotation manually
sudo logrotate -f /etc/logrotate.d/linux-basics-demo
```

## DNS 和网络配置

### DNS 配置

NetworkManager/systemd-resolved 可能负责管理主机的 resolv.conf，因此请先检查该文件。8.8.8.8 等公共解析器无法解析 cluster.local Service。使用 ClusterFirst 策略的 Pod 使用 kubelet 配置的集群 DNS；在主机解析器中添加集群搜索后缀并不能提供集群 DNS 连接能力。

```bash
# On the Linux host
cat /etc/resolv.conf
cat /etc/hosts
# If a cluster is available, inspect its actual DNS Service address.
kubectl -n kube-system get service kube-dns
# Run inside an existing Pod with DNS utilities and ClusterFirst policy:
# nslookup kubernetes.default.svc.cluster.local
```

以下示例展示了 **Pod 解析器文件格式**。请将 IP、命名空间和集群域名替换为实际值；不要将其复制到主机配置中。

```text
nameserver <cluster-dns-service-ip>
search <namespace>.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

### systemd-resolved

现代 Linux 发行版使用 systemd-resolved。

```bash
# Check systemd-resolved status
systemctl status systemd-resolved

# Check DNS servers
resolvectl status

# DNS cache statistics
resolvectl statistics

# Clear DNS cache
resolvectl flush-caches
```

### 网络配置文件

确认发行版使用的是 NetworkManager 还是 netplan。Netplan YAML 是 /etc/netplan 下的文件内容，不是 shell 命令。更改远程地址/路由之前，请准备好恢复方案，并使用 netplan try 验证。

```bash
nmcli connection show
nmcli device status
# On a netplan-based installation:
ls /etc/netplan
```

```yaml
# Example netplan file: replace eth0 with the actual interface name.
network:
  version: 2
  ethernets:
    eth0:
      dhcp4: true
```

```bash
sudo netplan generate
sudo netplan try
```

## 时间同步

时间同步对于分布式系统非常重要。Kubernetes 集群中的所有节点都必须保持时间准确。

### chronyd（推荐）

chronyd 是适用于各种网络状况的 NTP 客户端/服务器。同步性能取决于时钟、时间源和配置。

```bash
# Install chronyd (RHEL/CentOS)
sudo yum install chrony

# Install chronyd (Ubuntu/Debian)
sudo apt install chrony

# Check the installed unit: chronyd on RHEL/Amazon Linux, chrony on Debian/Ubuntu.
systemctl status chronyd

# Check time synchronization status
chronyc tracking

# NTP server list
chronyc sources

# Detailed information
chronyc sourcestats

# Manual time synchronization
# Only during a reviewed maintenance window; stepping can disrupt time-sensitive workloads.
# sudo chronyc makestep
```

### chronyd 配置

RHEL 系统通常使用 /etc/chrony.conf；Debian/Ubuntu 使用 /etc/chrony/chrony.conf。用公共服务器替换现有设置之前，请检查发行版/提供商的设置（包括 EC2 上的 Amazon Time Sync Service）。以下内容是配置文件内容。

```text
# Choose an approved reachable time source.
server <approved-ntp-server> iburst
# Permit stepping only during the first three clock updates.
makestep 1.0 3
```

```bash
# Choose the unit actually installed on your distribution:
systemctl status chronyd.service  # RHEL/Amazon Linux
systemctl status chrony.service   # Debian/Ubuntu
chronyc tracking
chronyc sources
```

### timesyncd（按发行版选择）

Ubuntu 在 25.10 中将默认时间服务切换为 chrony；更早的发行版/镜像可能使用 systemd-timesyncd。请只启用一个时间服务。show-timesync 专用于 timesyncd；检查 chrony 时请使用 chronyc。

```bash
timedatectl status
# Only for installations using systemd-timesyncd:
timedatectl show-timesync --all
systemctl status systemd-timesyncd
```

```ini
# /etc/systemd/timesyncd.conf: use approved servers for this environment.
[Time]
NTP=<approved-ntp-server>
```

```bash
# After editing a timesyncd installation:
sudo systemctl restart systemd-timesyncd
```

### 时区设置

```bash
# Check current time and timezone
timedatectl

# List timezones
timedatectl list-timezones

# Change timezone
sudo timedatectl set-timezone Asia/Seoul

# Manually set time (when NTP is disabled)
: "${LAB_TIME:?Set an intentional time for an isolated VM with NTP disabled}"
# sudo timedatectl set-time "$LAB_TIME"

# Enable/disable NTP
sudo timedatectl set-ntp true
```

## 软件包管理

使用软件包管理器安装和管理 Kubernetes 及相关工具。

### apt（Debian/Ubuntu）

```bash
# Update package list
sudo apt update

# Upgrade packages
sudo apt upgrade

# Install package
sudo apt install <package-name>

# Remove package
sudo apt remove <package-name>
sudo apt purge <package-name>  # Remove configuration files as well

# Search packages
apt search <keyword>

# Package information
apt show <package-name>

# List installed packages
apt list --installed

# Add repository (Kubernetes example)
set -o pipefail
: "${KUBERNETES_MINOR:?Choose a supported cluster-compatible minor, for example v1.37}"
sudo apt install -y ca-certificates curl gnupg
sudo mkdir -p -m 755 /etc/apt/keyrings
curl -fsSL "https://pkgs.k8s.io/core:/stable:/${KUBERNETES_MINOR}/deb/Release.key" | \
  sudo gpg --dearmor -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg
echo "deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/${KUBERNETES_MINOR}/deb/ /" | \
  sudo tee /etc/apt/sources.list.d/kubernetes.list

# Clean unnecessary packages
sudo apt autoremove
sudo apt autoclean
```

### yum/dnf（RHEL/CentOS/Fedora）

```bash
# Install package
sudo yum install <package-name>
sudo dnf install <package-name>  # Fedora/RHEL 8+

# Update packages
sudo yum update
sudo dnf update

# Remove package
sudo yum remove <package-name>
sudo dnf remove <package-name>

# Search packages
yum search <keyword>
dnf search <keyword>

# Package information
yum info <package-name>
dnf info <package-name>

# List installed packages
yum list installed
dnf list installed

# Add repository (Kubernetes example)
: "${KUBERNETES_MINOR:?Choose a supported cluster-compatible minor, for example v1.37}"
cat <<EOF | sudo tee /etc/yum.repos.d/kubernetes.repo
[kubernetes]
name=Kubernetes
baseurl=https://pkgs.k8s.io/core:/stable:/${KUBERNETES_MINOR}/rpm/
enabled=1
gpgcheck=1
gpgkey=https://pkgs.k8s.io/core:/stable:/${KUBERNETES_MINOR}/rpm/repodata/repomd.xml.key
exclude=kubelet kubeadm kubectl cri-tools kubernetes-cni
EOF

# Clean cache
sudo yum clean all
sudo dnf clean all
```

### 锁定软件包版本

Kubernetes 组件有版本兼容性要求，因此应阻止自动更新。

```bash
# apt (Ubuntu/Debian)
sudo apt-mark hold kubelet kubeadm kubectl

# Remove apt hold
sudo apt-mark unhold kubelet kubeadm kubectl

# DNF: install the distribution-supported versionlock plugin first.
# Alternatively, use the Kubernetes repository exclusions shown above.
sudo dnf versionlock add kubelet kubeadm kubectl

# Remove the versionlock entry
sudo dnf versionlock delete kubelet kubeadm kubectl
```

## Linux 必备命令

### 文件和目录管理

```bash
ls -la           # List files (including hidden)
cd <directory>   # Change directory
pwd              # Print current directory
mkdir -p <path>  # Create directory (create parent directories if needed)
rm -rf <path>    # Remove files/directories
cp -r <source> <destination> # Copy files/directories
mv <source> <destination>    # Move or rename files/directories
find <path> -name "<pattern>" # Search files
```

### 文本处理

```bash
cat <file>        # Output file contents
less <file>       # View file contents page by page
grep "<pattern>" <file> # Search pattern in file
sed 's/<pattern>/<replacement>/' <file> # Text substitution
awk '{print $1}' <file> # Text processing
```

### 系统信息

```bash
uname -a         # Kernel information
lsb_release -a   # Distribution information
free -h          # Memory usage
df -h            # Disk usage
du -sh <path>    # Directory size
```

### 进程和服务管理

```bash
systemctl status <service> # Check service status
systemctl restart <service> # Or use start/stop as separate subcommands
journalctl -u <service> # View service logs
```

## 与容器相关的 Linux 功能

### OverlayFS

OverlayFS 是一种联合挂载文件系统，可将多个目录呈现为单个目录。Docker 等容器运行时使用它来实现镜像分层。

### 网络网桥和 NAT

Docker 的默认网桥网络使用网桥和 NAT 处理外部流量。Kubernetes CNI 实现可能使用路由、覆盖网络或 VPC 原生网络；Pod 到 Pod 的流量并非一律经过 NAT。

![单主机上的 Docker 网桥网络：两个容器通过 veth 对连接到 docker0 网桥，流量经过 iptables NAT 规则和主机 eth0 接口后到达外部互联网。](../.gitbook/assets/en-basics-01-linux-basics-10.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-01-linux-basics-10.html)

### 系统调用过滤（seccomp）

seccomp（安全计算模式）是 Linux 内核的一项功能，可限制进程可使用的系统调用。它用于增强容器安全性。

### 能力限制

Linux capabilities 将传统的 root 权限拆分为更小的权限单元。容器只获得必要的能力，以增强安全性。

常见能力：

* `CAP_NET_ADMIN`：更改网络配置
* `CAP_SYS_ADMIN`：执行系统管理任务
* `CAP_CHOWN`：更改文件所有权
* `CAP_DAC_OVERRIDE`：绕过文件权限检查

## 总结

Linux 基础知识和功能对于理解 Kubernetes 和容器技术至关重要。以下是本文所涵盖的主要主题概要：

### 核心技术

* **命名空间和 cgroups**：容器隔离和资源管理的基础
* **OverlayFS**：容器镜像分层的核心
* **systemd**：管理 Kubernetes 节点服务

### 必备运维知识

* **内核参数调优**：通过 sysctl 优化网络和系统
* **模块管理**：支持 CNI 插件和存储驱动程序
* **日志管理**：通过 journald 分析系统和服务日志
* **时间同步**：保持分布式系统的一致性

### 故障排除

* **资源限制**：通过 ulimit 和 cgroups 管理资源
* **网络**：DNS、网桥、iptables 配置
* **软件包管理**：管理 Kubernetes 组件的版本

掌握这些 Linux 基础知识后，你就能有效排查 Kubernetes 环境中的问题、优化集群并可靠地运行集群。

## 测验

如需检验你对本章内容的掌握情况，请完成 [Linux 基础测验](../quizzes/basics/01-linux-basics-quiz.md)。

## 参考资料

* [Linux 文档项目](https://tldp.org/)
* [Linux 内核文档](https://www.kernel.org/doc/)
* [Linux 命名空间](https://man7.org/linux/man-pages/man7/namespaces.7.html)
* [控制组 v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html)

## 验证参考资料

- https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html
- https://kubernetes.io/docs/concepts/architecture/cgroups/
- https://man7.org/linux/man-pages/man7/time_namespaces.7.html
- https://man7.org/linux/man-pages/man2/getrlimit.2.html
- https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html
- https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html
- https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html
- https://www.freedesktop.org/software/systemd/man/latest/journalctl.html
- https://kubernetes.io/docs/concepts/cluster-administration/logging/
- https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/install-kubeadm/
- https://ubuntu.com/about/release-cycle
- https://www.debian.org/releases/
- https://www.centos.org/centos-linux-eol/
- https://documentation.ubuntu.com/server/how-to/networking/timedatectl-and-timesyncd/
- https://aws.amazon.com/amazon-linux-2/faqs/
- https://docs.aws.amazon.com/linux/al2023/ug/ec2.html
- https://github.com/logrotate/logrotate/blob/main/logrotate.8.in
- https://github.com/linux-pam/linux-pam/blob/master/modules/pam_limits/limits.conf.5.xml
