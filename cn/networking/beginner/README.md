# 从零开始学习 Linux 网络

> **学习基线**：Ubuntu Server 24.04 LTS，另提供 Rocky Linux 9 路径
>
> **最后更新**：2026 年 12 月 23 日

本课程从你的第一个终端开始。先创建文件并安装程序，然后配置 IP 和 DNS、通过 SSH 连接、应用防火墙规则并观察数据包。最后，诊断一个小型 Web 服务，并将所学知识与 Docker、Kubernetes 和云网络联系起来。

你不需要记住每条命令。我们的目标是让你能够说明**你正在更改哪台机器、什么能证明操作成功，以及如何恢复到之前的状态**。

## 课程概览 {#course-map}

如果你是新手，请从第 1 课开始。有经验的 Linux 用户也需要先熟悉第 2 课中的共享实验环境和接口识别。表中时间为规划估算，包含个人练习；实际用时取决于经验。

| 顺序 | 课程 | 学完后你将能够 | 预计用时 |
|---|---|---|---|
| 1 | [Linux 和命令行界面](01-linux-cli.md) · [测验](../../quizzes/networking/beginner/01-linux-cli-quiz.md) | 识别发行版，并使用文件、编辑器、软件包和服务 | 2–3 小时 |
| 2 | [地址和接口](02-addressing-interfaces.md) · [测验](../../quizzes/networking/beginner/02-addressing-interfaces-quiz.md) | 区分 IP、子网、网关和 DNS 的作用，并识别网卡 | 2–3 小时 |
| 3 | [持久网络配置](03-persistent-configuration.md) · [测验](../../quizzes/networking/beginner/03-persistent-configuration-quiz.md) | 配置 Netplan 或 NetworkManager，并验证重启和恢复行为 | 3–4 小时 |
| 4 | [DNS 和连通性](04-dns-connectivity.md) · [测验](../../quizzes/networking/beginner/04-dns-connectivity-quiz.md) | 分别排查名称、路由、端口和 HTTP | 2–3 小时 |
| 5 | [使用 SSH 远程访问](05-ssh-access.md) · [测验](../../quizzes/networking/beginner/05-ssh-access-quiz.md)<br>深入阅读：[密钥交换和两把密钥](05-ssh-access-key-principles.md) | 验证主机密钥，使用用户密钥登录，并检查生效的设置 | 2–3 小时 |
| 6 | [防火墙和主机安全](06-firewalls-host-security.md) · [测验](../../quizzes/networking/beginner/06-firewalls-host-security-quiz.md) | 允许所需流量，并说明 SELinux 和 Fail2ban 的作用 | 3–4 小时 |
| 7 | [监控和性能](07-monitoring-performance.md) · [测验](../../quizzes/networking/beginner/07-monitoring-performance-quiz.md) | 观察套接字、数据包和流量，并说明测量的局限性 | 2–3 小时 |
| 8 | [综合实践和云网络](08-container-cloud-capstone.md) · [测验](../../quizzes/networking/beginner/08-container-cloud-capstone-quiz.md) | 重现、隔离并恢复小型故障，选择后续学习步骤 | 3–4 小时 |

继续学习之前，请达到每课的完成标准，并用自己的话解释测验答案。学完第 1 课的软件包操作后，请返回[准备虚拟机工具](#guest-tools)，然后再学习第 2–4 课。内核调优和 CNI 实现对比将在核心练习之后进行。

## 准备实验虚拟机 {#lab-environment}

### 从一台虚拟机开始

1. 使用 PC 支持的虚拟化应用。虚拟机操作系统映像必须与其支持的虚拟 CPU 架构相匹配。例如，Arm 机器需要使用该虚拟化工具支持的 Arm 映像。
2. 从[官方 Ubuntu Server 下载页面](https://ubuntu.com/download/server)选择 **24.04 LTS** 映像。如果使用其他版本，请重新检查软件包和服务的默认设置。按照[安装指南](https://documentation.ubuntu.com/server/tutorial/basic-installation/)操作，并创建一个带密码的普通用户。示例中使用 `student`；请替换为你自己的用户名。
3. 每台虚拟机的起始资源配置建议为 2 个 vCPU、2 GiB 内存和 20 GiB 磁盘。这只是实验规划建议，并不保证性能，也不是所有虚拟机管理程序的最低规格。
4. 将第一块网卡连接到虚拟机管理程序的**启用 DHCP 的 NAT 网络**。它用于安装和下载软件包，并在后续练习中保持不变。
5. 通过虚拟机管理程序的**控制台窗口**登录。此时不需要 SSH。正常关闭虚拟机，并为干净安装状态创建快照。

第 1 课只需要一台虚拟机。普通容器不能替代具备完整 systemd 和网络管理器的虚拟机。WSL 可用于 shell 练习，但不能假定其后续网络和防火墙环境完全相同。

### 为第 2 课及后续课程准备两台虚拟机

两台虚拟机都使用 Ubuntu，可以让你专注于一种发行版。Rocky Linux 9 是另一种可选路径。请使用[官方 Rocky 映像](https://rockylinux.org/download)和[文档](https://docs.rockylinux.org/)；你不必同时学习这两个发行版。

1. 单独安装第二台虚拟机，并将两台虚拟机分别标识为 `net-client` 和 `net-server`。简单克隆可能会复制机器标识符和 SSH 主机密钥，因此一开始应分别安装。
2. 正常关闭两台虚拟机，并为每台添加**第二块网卡**。
3. 将两台虚拟机的第二块网卡都连接到同一个**内部虚拟网络**，例如 `linux-net-lab`。不要将 DHCP 服务器或外部上行链路连接到该网络。“桥接”“NAT”和“仅主机”设置不能互换使用：请确认所选模式实际连接到了哪里。
4. 在虚拟机管理程序设置中记录每块网卡的 MAC 地址。启动虚拟机，并在第 2 课中将这些地址与 `ip -br link` 的输出对应起来。接口名称可能是 `eth1`、`enp0s8` 或 `ens19` 等；不要盲目照抄接口名称。
5. 在第 2 和第 3 课中配置 IP 地址。不要在安装程序中为第二块网卡随意添加网关或 DNS 服务器。

| 项目 | 客户端虚拟机 | 服务器虚拟机 |
|---|---|---|
| 角色 | 发送 SSH 和 curl 请求 | 接收 SSH 和 HTTP 请求 |
| 管理网卡 | 保留现有的 NAT/DHCP 设置 | 保留现有的 NAT/DHCP 设置 |
| 实验网卡 | `192.0.2.10/24` | `192.0.2.20/24` |
| 实验网卡网关/DNS | 无 | 无 |
| 恢复访问 | 虚拟机管理程序控制台和快照 | 虚拟机管理程序控制台和快照 |

```text
Client lab NIC                       Server lab NIC
192.0.2.10/24 ── internal virtual network ── 192.0.2.20/24
      |                                       |
Separate NAT/DHCP management NIC     Separate NAT/DHCP management NIC
```

`192.0.2.0/24` 是此处仅用于隔离本地网络的文档专用地址范围，不是用于公共路由网络设计的地址。管理网卡仍会将虚拟机连接到另一个网络，因此整个虚拟机并未与外界完全隔离。

## 在第 1 课之后准备虚拟机工具 {#guest-tools}

先学习[第 1 课的软件包工作流程](01-linux-cli.md)，然后在第 2–4 课开始前，**在每台一次性虚拟机中**完成此检查点。使用已有的 NAT/DHCP 管理连接访问软件仓库；不要为内部实验网卡连接上行链路、网关或 DNS 服务器。即使网络正常，最精简的映像也可能缺少诊断工具。

### 确认缺少的命令及其对应软件包

**每台虚拟机上，以普通用户身份检查：**

```bash
hostname
cat /etc/os-release
command -v ip ss ping getent grep timeout dig tracepath traceroute python3 curl nc ncat
```

如果输出了可执行文件路径，就表示该命令可用。如果结果不明确，请查询单个命令名称，例如 `command -v dig`。缺少某个可选命令时没有路径或返回非零状态属于正常情况。只记录**该虚拟机所选练习需要的**缺失命令，而不是每个缺失的名称。

| 命令/用途 | Ubuntu Server 24.04 软件包 | Rocky Linux 9 软件包 | 需要在哪台虚拟机上 |
|---|---|---|---|
| `ip`、`ss`：接口、路由、套接字 | `iproute2` | `iproute` | 两台虚拟机 |
| `ping`：有次数限制的 ICMP 检查 | `iputils-ping` | `iputils` | 两台虚拟机 |
| `dig`：DNS 协议查询 | `bind9-dnsutils` | `bind-utils` | 第 4 课的客户端 |
| `tracepath`：默认跟踪路径工具 | `iputils-tracepath` | `iputils` | 客户端；在本行或下一行中选择一个 |
| Linux `traceroute`：跟踪路径的替代工具 | `traceroute` | `traceroute` | 客户端，仅在选择此替代工具时需要 |
| `python3`：临时 HTTP 服务器 | `python3`（会安装解释器软件包） | `python3` | 服务器 |
| `curl`：HTTP 请求 | `curl` | 已有的 `curl-minimal` **或** `curl` 提供者 | 客户端和服务器自检 |
| OpenBSD `nc` / Ncat `ncat`：TCP 探测 | `netcat-openbsd` → 使用 `nc` | `nmap-ncat` → 使用 `ncat` | 客户端 |

此检查点默认选择 **`tracepath`**；如果已安装 Linux `traceroute`，也可以使用它，并执行第 4 课中相应的命令。无需两者都安装。在 Rocky 上，`iputils` 同时提供 `ping` 和 `tracepath`。请使用表中指定的 netcat 实现：命令名称相似并不意味着选项也相同。

`getent`、`grep`、`timeout`、sudo 和编辑器属于虚拟机及第 1 课的基线工具。如果这些检查失败，请先解决基线工具问题。不要为了满足此表而安装第二个网络管理器或解析器。在**已由 NetworkManager 管理的 Rocky 虚拟机**上，可选的 `nmtui` 由 `NetworkManager-tui` 提供；如果你选择使用该界面，请通过同一套选定软件包工作流程检查并安装它。使用 networkd 的虚拟机不需要它。

### 预览并仅安装所选的缺失工具

首次安装前，为虚拟机创建快照 `before-guest-tools`，并记录已安装的软件包和提供者状态。只使用以下与你的发行版对应的**分支**。每个示例都假设**缺少 `dig`**。如果该命令已经可用，请跳过对应安装。如果所选的其他命令缺失，请将 `TOOL_PACKAGE` 替换为表中对应的一个软件包，并重复检查候选版本和事务的步骤；不要把整个矩阵粘贴到安装命令中。

**Ubuntu 虚拟机，以普通用户身份操作；只在标记的行使用 sudo：**

```bash
TOOL_PACKAGE=bind9-dnsutils
dpkg-query -W "$TOOL_PACKAGE"
sudo apt update
apt-cache policy "$TOOL_PACKAGE"
sudo apt-get --simulate install "$TOOL_PACKAGE"
```

如果本地查询显示“No packages found”，说明该软件包当前不存在，这是预期情况。成功刷新软件仓库索引后，请检查 `Candidate` 版本，以及模拟安装中的依赖项、升级项和删除项。如果没有候选版本或出现软件仓库错误，请停止操作并检查已配置的 Ubuntu 软件仓库或管理路径。如果软件包已经安装，但找不到其命令，请检查软件包文件及命令搜索路径，而不是安装一个会冲突的提供者。

只有在**所选命令缺失**且预览中包含预期的软件包和依赖项时，才在**Ubuntu 虚拟机**上安装：

```bash
sudo apt install "$TOOL_PACKAGE"
```

也请检查实际安装提示；预览和安装之间的软件包元数据可能发生变化。不要自动确认意料之外的升级或删除操作。

**Rocky 虚拟机，以普通用户身份操作**：选择任何软件包前，先单独检查 curl 的提供者。

```bash
command -v curl
rpm -q curl curl-minimal
```

其中一条软件包查询可能报告“not installed”；这是正常的。如果 `curl` 已经可用，**保留当前提供它的软件包**，不要请求安装另一个软件包。成功确认命令可用后，可通过 `rpm -qf "$(command -v curl)"` 查询提供该命令的软件包。对于这些 HTTP 练习，已有的 `curl-minimal` 已足够。`curl` 和 `curl-minimal` 会发生冲突；请勿使用 `--allowerasing`，也不要为了学习本课程而交换软件包。

如果缺少 `curl`，并且**两个提供者都未安装**，请通过以下工作流程选择 `curl-minimal`。如果已安装某个提供者但找不到命令，请检查软件包文件和 PATH，而不是替换它。

**Rocky 虚拟机，以普通用户身份操作；以下示例仅适用于缺少 `dig` 的情况：**

```bash
TOOL_PACKAGE=bind-utils
rpm -q "$TOOL_PACKAGE"
dnf info "$TOOL_PACKAGE"
sudo dnf --assumeno install "$TOOL_PACKAGE"
```

请检查可用软件包、架构、软件仓库以及拟执行的依赖安装和删除操作。`--assumeno` 会在不安装的情况下拒绝执行事务；拒绝事务导致的非零状态不代表网络探测失败。如果没有候选版本，请检查已配置的 Rocky 9 软件仓库。必需软件包表不要求 EPEL。然后，**仅针对所选的缺失命令**，在**Rocky 虚拟机**上安装：

```bash
sudo dnf install "$TOOL_PACKAGE"
```

确认前请检查最终事务。保留已安装的 curl 提供者和现有网络管理器。软件包候选版本和版本号取决于虚拟机中的实际情况，并非本文档保证的值。

### 重新检查命令并保存恢复记录

**两台虚拟机上，以普通用户身份操作：**`command -v ip ss ping getent grep timeout` 必须能找到基线工具。对于此检查点的默认选择，请在指定的虚拟机上执行以下检查：

```bash
# Client, either distribution; substitute traceroute only if you selected it:
command -v dig tracepath curl
```

```bash
# Ubuntu client only:
command -v nc
```

```bash
# Rocky client only:
command -v ncat
```

```bash
# Server, either distribution:
command -v python3 curl
python3 --version
```

所选工具应显示路径，Python 版本应为 3.9 或更高。记录添加了哪些软件包；这些检查只能确认工具可用，不能证明网络通信成功。如果第 4 课发现缺少必需工具，请返回此处。

后续课程会继续使用这些工具。删除指定软件包无法准确还原依赖项、配置、缓存或日志；切勿删除预先存在的提供者，也不要运行大范围的 autoremove 进行清理。若要完全回滚此次准备工作，请在完成依赖于这些工具的练习后恢复 `before-guest-tools` 快照；请注意，该快照也会丢弃此后对虚拟机所做的工作。

软件包映射于 2026 年 9 月 15 日对照发行版一手资料核验：Ubuntu Noble 的文件列表包括 [iproute2](https://packages.ubuntu.com/noble/amd64/iproute2/filelist)、[ping](https://packages.ubuntu.com/noble/amd64/iputils-ping/filelist)、[dig](https://packages.ubuntu.com/noble/amd64/bind9-dnsutils/filelist)、[tracepath](https://packages.ubuntu.com/noble/amd64/iputils-tracepath/filelist)、[traceroute](https://packages.ubuntu.com/noble/amd64/traceroute/filelist)、[netcat](https://packages.ubuntu.com/noble/amd64/netcat-openbsd/filelist)、[curl](https://packages.ubuntu.com/noble/amd64/curl/filelist) 和 [Python 软件包依赖项](https://packages.ubuntu.com/noble/python3)；Rocky 9 软件包规范包括 [iproute](https://git.rockylinux.org/staging/rpms/iproute/-/blob/r9/SPECS/iproute.spec)、[iputils](https://git.rockylinux.org/staging/rpms/iputils/-/blob/r9/SPECS/iputils.spec)、[BIND 工具](https://git.rockylinux.org/staging/rpms/bind/-/blob/r9/SPECS/bind.spec)、[Ncat](https://git.rockylinux.org/staging/rpms/nmap/-/blob/r9/SPECS/nmap.spec) 和 [curl 提供者](https://git.rockylinux.org/staging/rpms/curl/-/blob/r9/SPECS/curl.spec)。实时虚拟机查询会选取相应的架构和版本；示例中的 x86_64 文件列表并不意味着必须使用该架构。

## 命令阅读说明 {#command-conventions}

- **客户端**、**服务器**和**两台虚拟机**用于标明命令的执行位置。先检查主机名。
- 命令代码块省略 `$` 和 `#` 提示符。`sudo` 用于请求该命令所需的管理员权限。
- `LAB_IF` 这类大写名称是当前 shell 中的变量。在新终端中或按说明识别实际网卡后，都需要重新设置这些变量。
- YAML 和 INI 代码块是配置文件内容，不是要粘贴到 shell 中的命令。
- “示例输出”不能保证与你实际运行时的结果相同。请将地址、接口、计数器和时间与自己的环境进行比较。
- 更改之前先记录原有状态和配置。每次只更改一项；检查失败时，按照课程中的恢复步骤处理。

这些练习将在你的一次性虚拟机上进行。它们不会要求你更改用于阅读课程的设备或远程生产服务器的网络或防火墙设置。

## 入门术语表 {#starter-glossary}

| 术语 | 基本含义 |
|---|---|
| 内核 / 用户空间 | 管理硬件和资源的核心 / 运行在其上的 shell 和程序 |
| NIC / 接口 | 通信设备 / 操作系统中用于配置和操作该设备的名称与设置 |
| MAC / IP | 用于在链路上交付帧的地址 / 用于跨网络交付数据包的地址 |
| 子网 / 前缀 | 共享相同前导位的地址范围 / 这些前导位的长度 |
| 网关 / 路由 | 要转发到的下一台路由器 / 针对某个目的地选择的转发规则 |
| DHCP / DNS | 分配网络配置租约 / 查询与名称相关的信息 |
| TCP / UDP / 端口 | 两种传输协议 / 用于标识主机上通信端点的数字 |
| HTTP / SSH | Web 请求/响应协议 / 经过身份验证和加密的远程访问协议 |
| 套接字 / 监听器 | 程序的通信端点 / 等待新连接的套接字 |
| 防火墙 / SELinux | 流量规则 / 控制进程访问资源的策略 |
| NAT / CNI | 地址转换 / 用于设置容器网络的接口和实现生态系统 |

## 完成标准 {#completion}

完成课程不应仅仅意味着“命令运行了”。

- 说明你使用的发行版和软件包管理器，并编辑一个文件。
- 区分实验网卡和管理网卡，并找到 IP、路由和 DNS 设置的管理者。
- 验证 SSH 主机身份、密钥登录、生效配置和恢复方式。
- 仅允许预期客户端访问实验服务，并撤销你添加的规则。
- 根据观测结果区分 DNS 故障、TCP 连接故障和 HTTP 错误。
- 在[综合实践报告](08-container-cloud-capstone.md#capstone-report)中结合套接字、数据包和应用层证据。

接下来学习[协议细节](../../basics/06-network-fundamentals-part1.md)、[内核数据包路径](../../kernel/02-network-stack.md)、[更深入的 Linux 诊断](../07-linux-network-diagnostics.md)和 [Kubernetes Service 实验](../../labs/core/03-services-networking-lab.md)。安装 CNI 产品不必是你的第一步。

## 继续学习专家路径

[网络专家路径](../expert/README.md)承接本入门课程，提供九本工作手册，涵盖协议、路由、数据包路径，以及策略和故障发生前、中、后的证据。不同章节使用的环境各不相同；请从其[入门检查](../expert/README.md#entry-check)开始。

## 使用外部课程 {#further-study}

外部课程为选修内容。[Bootlin 的 Linux 网络课程](https://bootlin.com/training/networking/)可辅助后续的内核网络学习；[Linux Foundation 网络课程目录](https://training.linuxfoundation.org/networking/)可帮助你寻找专业进阶课程。请向课程提供方确认范围、价格和时间安排。

阅读 CentOS 7 资料或基于旧版 `ifconfig` 的课程时，要将概念与执行环境区分开来。本课程使用 `ip`、`ss` 以及上文列出的发行版。

**开始学习：**[第 1 课：Linux 和命令行界面](01-linux-cli.md)
