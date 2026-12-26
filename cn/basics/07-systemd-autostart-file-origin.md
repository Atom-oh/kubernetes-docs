# systemd 自动启动与文件来源原理

> **支持的版本**：Kubernetes v1.37；示例来自 systemd 257（Debian 13）\
> **最后更新**：2026年12月26日

你重启了一台服务器，一个你从未启动过的程序却正在运行。没有人登录过。

```text
$ ps -eo pid,ppid,lstart,args
    PID    PPID                  STARTED COMMAND
…
    131       1 Sat Dec 26 09:18:02 2026 sleep infinity
…
```

它的名称只是 `sleep`，父进程（PPID）的编号是 1。**是谁启动了它？** 我们一路收集四条线索，[最后一节](#the-steps-in-order)会给出答案。

每个自动启动的程序背后，都有某处的一个**配置文件**，说明要运行什么以及何时运行。因此，这个问题可以拆成两个：是哪份配置启动了它，以及**是谁放置了**这份配置和这个程序。本文将沿着从启动到配置文件的路径展开，然后说明如何通过软件包记录查询文件的来源，以及这些记录无法告诉你什么。

示例输出来自 [实验](../labs/basics/07-systemd-autostart-file-origin-lab.md)中 kind v0.33.0 的节点，实验于2026年12月26日运行；`…` 表示省略的内容。这个场景中的“重启”是指重启节点容器。systemd 会从头重新启动，但内核不会。

## 先了解这些内容

| 概念 | 这里需要了解的内容 | 更多信息 |
|---|---|---|
| 服务和 `systemctl` | 由 systemd 管理的后台程序，以及用于查询和控制 systemd 的命令 | [Linux 基础](./01-linux-basics.md#systemd-and-service-management) |
| 启动 | 内核加载到内存后，控制权如何传递给 systemd | [已安装内核与正在运行的内核原理](../kernel/06-installed-vs-running-kernel.md#_1-the-kernel-is-read-into-memory-at-boot) |
| 软件包 | 一种安装单元，包含程序和配置文件。基于 Debian 的系统由 `dpkg` 保存记录，Amazon Linux 2023 则由 `rpm` 保存 | [Linux 基础](./01-linux-basics.md#package-management) |

## 1. 一切都从 PID 1 开始

内核完成启动后，会运行一个程序。这个首个程序的进程 ID（PID）为 1，在大多数当前的服务器发行版中，它是 **systemd**（[systemd(1)](https://www.freedesktop.org/software/systemd/man/latest/systemd.html)）。systemd 会从一组固定目录中读取称为 **unit** 的配置文件，并运行这些文件中指定的程序。

向 systemd 提供一个 PID，它就会告诉你该进程对应的 unit。

```text
$ systemctl status 131
● lab-clock.service - Lab: record the start time (lab-clock)
     Loaded: loaded (/etc/systemd/system/lab-clock.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:18:03 UTC; 1s ago
…
$ systemctl cat lab-clock.service
# /etc/systemd/system/lab-clock.service
[Unit]
Description=Lab: record the start time (lab-clock)

[Service]
ExecStart=/usr/local/bin/lab-clock lab-clock

[Install]
WantedBy=multi-user.target
```

- `ExecStart` 说明要运行**什么**，而 `WantedBy` 说明启用该 unit 后要在**什么时候**运行。
- **线索 1**：这个 `sleep` 实际上是 `lab-clock.service`。`lab-clock` 脚本最后会用 `sleep` 替换自身，所以仅凭名称是看不出来的。

因此，自动启动总是包含**两部分**：配置文件（unit）以及 `ExecStart` 指向的可执行文件。本文会始终分别考察这两部分。

## 2. Unit 目录有优先顺序

systemd 会在多个目录中查找 unit。以下是最常见的四个目录，按优先级从高到低排列（[systemd.unit(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html#Unit%20File%20Load%20Path)）。

| 目录 | 谁会使用它 |
|---|---|
| `/etc/systemd/system` | 管理员 |
| `/run/systemd/system` | 运行时创建的 unit。该目录位于内存中，因此重启后会被清空 |
| `/usr/local/lib/systemd/system` | 管理员手动安装的程序 |
| `/usr/lib/systemd/system` | 发行版的软件包 |

`systemctl show -p UnitPath --value` 会打印完整列表。这些用途只是**惯例**。root 也可以把文件放进 `/usr/lib`，因此仅凭目录无法证明文件的来源。

这种结构提供了两种不修改原始文件就能改变行为的方法。

- **覆盖（Override）**：在 `/etc` 中放置一个**名称相同**的 unit。systemd 只读取这个文件，并忽略 `/usr/lib` 中的文件。软件包更新对原始文件所做的改进不会生效。
- **扩展（drop-in）**：在 `name.service.d/` 目录中放置一个 `.conf` 片段。systemd 会在原始 unit **之后**读取它，因此它可以添加或更改设置。

![两个示例展示了 unit 目录的读取顺序。上半部分是覆盖。systemd 会依次在 /etc、/run、/usr/local/lib 和 /usr/lib 中查找 systemd-tmpfiles-clean.timer。/etc 中存在同名文件，因此只读取这个文件，不读取 /usr/lib 中的原始文件。下半部分是扩展。对于 systemd-tmpfiles-clean.service，systemd 先读取 /usr/lib 中的原始文件，然后读取 /etc 中的 drop-in 文件 lab.conf。因此，原始文件中的 ExecStart 和 drop-in 中的 ExecStartPost 都会运行。](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-2.svg)

Drop-in 不只是添加设置。来看 kind 节点上的 kubelet。

```text
$ systemctl cat kubelet.service | grep -E '^# /|^Exec'
# /etc/systemd/system/kubelet.service
ExecStart=/usr/bin/kubelet
# /etc/systemd/system/kubelet.service.d/10-kubeadm.conf
ExecStart=
ExecStart=/usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS …
…
```

Drop-in 中的空 `ExecStart=` 会**清除**之前读取的命令，下一行则设置新命令（[systemd.service(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#ExecStart=)）。如果你只打开 unit 文件，就会误解实际运行的内容。`systemctl cat` 会显示原始文件和所有 drop-in，以及它们的路径。

那么，我们场景中的 unit 呢？

```text
$ systemctl show lab-clock.service -p FragmentPath -p DropInPaths
FragmentPath=/etc/systemd/system/lab-clock.service
DropInPaths=
```

**线索 2**：配置位于管理员使用的 `/etc` 中，而且没有 drop-in。这是唯一需要查看的配置文件。

## 3. enable 会创建链接

unit 文件位于这些目录之一，并不意味着它仅凭存在就会在启动时运行。**必须有某个东西调用它。**

启动时，systemd 会激活一个名为 `default.target` 的目标。它通常是 `multi-user.target` 或 `graphical.target` 的别名，而 `graphical.target` 又会调用 `multi-user.target`。systemd 会启动该目标所需的 unit，然后再启动这些 unit 所需的其他 unit（[bootup(7)](https://www.freedesktop.org/software/systemd/man/latest/bootup.html)）。这是服务器上常见的启动路径。

![从启动到可执行文件的路径，自上而下排列。作为 PID 1 的 systemd 会激活 default.target，它是启动目标的别名。multi-user.target 位于这条路径上，由 systemd 直接激活或通过 graphical.target 激活。multi-user.target.wants 目录中有一个指向 lab-clock.service 的链接，但没有指向 lab-manual.service 的链接。systemd 会读取该链接指向的 lab-clock.service unit 文件，并运行其 ExecStart 中指定的 /usr/local/bin/lab-clock。lab-manual.service 虽然有 unit 文件，但没有任何东西调用它，因此它不会运行。](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-1.svg)

`systemctl enable` 会读取 unit 的 `[Install]` 部分，创建链接（通常位于 `.wants/` 目录中），并让 systemd 重新加载其配置。它不会立即启动该 unit。相比之下，`start` 会立即运行该 unit，但不会创建链接。

| 命令 | 立即运行 | 下次启动时运行 |
|---|---|---|
| `start` | 是 | 不变（如果没有链接，则不运行） |
| `enable` | 否 | 是 |
| `enable --now` | 是 | 是 |

在实验中，`lab-clock` 使用 `enable --now` 启动，`lab-manual` 使用 `start` 启动，随后节点被重启。重启后的状态如下。

```text
$ systemctl is-enabled lab-clock.service lab-manual.service
enabled
disabled
$ ls -l /etc/systemd/system/multi-user.target.wants/
…
lrwxrwxrwx. 1 root root 37 Dec 26 09:18 lab-clock.service -> /etc/systemd/system/lab-clock.service
…
$ systemctl is-active lab-clock.service lab-manual.service
active
inactive
```

**线索 3**：我们场景中的程序是由 `multi-user.target.wants/` 中的 `lab-clock.service` 链接调用的。`lab-manual` 没有链接，因此它没有运行，尽管它的 unit 文件仍然存在。

应结合这个链接来理解 `systemctl is-enabled` 的结果（[systemctl(1)](https://www.freedesktop.org/software/systemd/man/257/systemctl.html)）。`disabled` 表示没有启用链接。`static` 表示该 unit 没有 `[Install]` 部分，因此无法启用。**这两者都不表示“不会运行”。** Timer、socket 或其他 unit 仍可能启动它。软件包也可能在 `/usr/lib` 下提供 `.wants/` 链接。因此，下面的 timer 虽然是 `static`，仍会在启动时激活。

```text
$ systemctl is-enabled systemd-tmpfiles-clean.timer
static
$ systemctl is-active systemd-tmpfiles-clean.timer
active
$ ls -l /usr/lib/systemd/system/timers.target.wants/
…
lrwxrwxrwx. 1 root root 31 Apr 13  2026 systemd-tmpfiles-clean.timer -> ../systemd-tmpfiles-clean.timer
```

## 4. 按计划运行：timer 和 cron

**Timer** 是一种只保存“何时运行”的 unit。到了设定时间，它会启动同名服务，或 `Unit=` 中指定的其他 unit（[systemd.timer(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)）。因此，找到 timer 后，还需要再追踪一步。

```text
$ systemctl list-timers --all
NEXT                         LEFT LAST PASSED UNIT                         ACTIVATES
Sat 2026-12-26 09:33:03 UTC 14min -         - systemd-tmpfiles-clean.timer systemd-tmpfiles-clean.service
…
```

`UNIT` 是说明何时运行的 timer。它所运行的内容位于 `ACTIVATES` 下的服务中。

**cron** 是较早出现的方法。cron 程序会读取自己的配置文件，并在指定时间运行每条命令。它会读取 `/etc/crontab`、`/etc/cron.d/`，以及每用户文件所在的目录（Debian 上是 `/var/spool/cron/crontabs/`，[cron(8)](https://manpages.debian.org/trixie/cron/cron.8.en.html)；Amazon Linux 2023 上是 `/var/spool/cron/`）。放在 `/etc/cron.hourly`、`cron.daily`、`cron.weekly` 和 `cron.monthly` 中的脚本也会按相应间隔运行。

systemd 只知道一个名为 cron 的服务。cron 内部的作业不是 unit，因此不会出现在 `systemctl` 列表中。在实验中，我们在**新节点**上安装了 cron，以替换旧节点；随后在 `/etc/cron.d/lab-cron` 中添加了一个每分钟运行 `sleep 45` 的作业，并查询了该进程。

```text
$ systemctl status 1426
● cron.service - Regular background program processing daemon
…
     CGroup: /system.slice/cron.service
             ├─1064 /usr/sbin/cron -f
             ├─1424 /usr/sbin/CRON -f
             └─1426 sleep 45
```

查询结果到 `cron.service` 为止。作业所在的 `/etc/cron.d/lab-cron` 完全没有显示出来。即使 cron 服务的每个文件都是未经修改的软件包文件，你仍然必须检查是否有人在这些目录中放入了内容。

## 5. 用户级 unit 和 linger

设置自动启动不一定需要管理员权限。用户可以在自己的主目录下，将 unit 放入 `~/.config/systemd/user/`（管理员也可以在 `/etc/systemd/user` 中为所有用户提供 unit，[systemd.unit(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)），该用户独立的 systemd 实例会读取这些 unit（[user@.service(5)](https://www.freedesktop.org/software/systemd/man/latest/user@.service.html)）。

通常，这些 unit 会在用户**登录**时启动，并在用户最后一个登录会话结束时停止。**Linger** 会改变这一行为。启用后，该用户的 systemd 实例会在启动时运行，并在用户注销后继续运行（[loginctl(1)](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html)）。

![四条时间线贯穿启动、登录和注销。已启用的系统服务从启动开始运行。由 timer 启动的服务和 cron 作业会在每个计划时间运行，无论是否有人登录。关闭 linger 的用户，其 unit 只在登录到注销期间运行。开启 linger 的用户，其 unit 从启动时运行，并在注销后继续运行。用户级 unit 也处于启用状态。](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-3.svg)

[博客文章中的测量结果](https://blog.atomai.click/unpackaged-autostart-services/#survive)（韩语）与图示相符。重启五台服务器后（Amazon Linux 2023.12.20261219、systemd 252，2026年12月26日），开启 linger 的用户所拥有的服务无需登录就运行了；关闭 linger 的用户所拥有的服务则只在该用户登录后运行。

如果没有特别指定，`systemctl` 只会查询**系统级 unit**。即使以 root 身份运行，列表中也不会包含其他用户的 unit。在同一台新节点上，我们创建了 `labuser`，添加了 `lab-user.service` unit，开启 linger，然后以 root 身份查询。这里不是我们场景中的节点，因此没有 `lab-clock`。

```text
$ loginctl list-users
 UID USER    LINGER STATE
1000 labuser yes    lingering
…
$ systemctl list-unit-files 'lab-*'
UNIT FILE STATE PRESET

0 unit files listed.
$ ls /var/lib/systemd/linger
labuser
$ find /home -path '*/systemd/user/*' -name '*.service'
/home/labuser/.config/systemd/user/default.target.wants/lab-user.service
/home/labuser/.config/systemd/user/lab-user.service
```

`lingering` 表示该用户没有登录会话，系统中仅因 linger 才保留该用户。`lab-user.service` 正在运行，但 unit 列表显示有 0 个 unit。只有查看 linger 目录和各用户主目录中的文件，才能找到它。**应直接读取这些文件**，而不是向其他用户的 systemd 查询状态。在博客的实验中，仅仅使用 `systemctl --user -M user@ status …` 查询一位已注销且关闭了 linger 的用户，就会启动一个原本已停止的服务（[五台 Amazon Linux 2023 服务器上都如此](https://blog.atomai.click/unpackaged-autostart-services/#found)，韩语）。

## 6. 软件包记录知道什么，又不知道什么

沿着路径找到文件后，就可以查询它的来源。安装软件包时，系统会记录**它在哪些路径放置了文件**以及**文件内容的指纹（哈希值）**。因此，你可以询问两个问题。

| 问题 | 基于 Debian 的系统 | 基于 rpm 的系统 |
|---|---|---|
| 哪个软件包拥有此文件？ | `dpkg -S <path>` | `rpm -qf <path>` |
| 软件包的文件是否与记录一致？ | `dpkg -V <package>` | `rpm -V <package>` |

每条命令各有盲点。查询文件所有者时**不会检查内容**，而内容检查**只检查记录中的文件**。

| 文件发生了什么 | 查询所有者（`-S`、`-qf`） | 检查内容（`-V`） |
|---|---|---|
| 没有变化 | 软件包名称 | 无输出 |
| 软件包文件被**修改** | 软件包名称（看起来正常） | **报告出来** |
| **新增**了文件 | **没有所有者** | 无输出（看起来正常） |

在实验中，我们在软件包提供的 `systemd-tmpfiles-clean.service` unit 中添加了一条注释，并在其可执行文件 `systemd-tmpfiles` 的末尾添加了一个空行。`lab-clock.service` 则是新添加的文件。

```text
$ dpkg -S /usr/lib/systemd/system/systemd-tmpfiles-clean.service
systemd: /usr/lib/systemd/system/systemd-tmpfiles-clean.service
$ dpkg -S /etc/systemd/system/lab-clock.service
dpkg-query: no path found matching pattern /etc/systemd/system/lab-clock.service
$ dpkg -V | grep -v '^missing'
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
```

如果只查询所有者，被修改的文件看起来没有问题；而 `-V` 会用 `5` 报告它（内容指纹不同）。新添加的 `lab-clock` 则恰好相反：`-V` 不会为它输出任何一行。顶部的 `journald.conf` 是 kind 在构建镜像时修改的。

**线索 4**：`lab-clock.service` 不属于任何软件包。可执行文件 `/usr/local/bin/lab-clock` 的查询结果也一样。

你需要同时提出这两个问题，才能弥补盲点。`-V` 没有输出，并不意味着“没有添加自动启动项”。在博客的实验中（同样是那五台服务器，植入了 12 个自动启动项），`rpm -Va` 只报告了两个被修改的软件包文件，没有报告新增的十个文件（[按方法分类的结果](https://blog.atomai.click/unpackaged-autostart-services/#results)，韩语）。

### dpkg 和 rpm 的区别

[实验](../labs/basics/07-systemd-autostart-file-origin-lab.md)确认了以下区别（dpkg 1.22.22、rpm 4.16）。

| | dpkg | rpm |
|---|---|---|
| 比较内容 | 目前只比较内容的 md5 指纹（[dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html)） | 大小、指纹、权限、所有者、修改时间等（[rpm(8)](https://rpm.org/docs/4.20.x/man/rpm.8.html)，4.20 版文档） |
| 只更改了权限的文件 | 不报告 | 报告为 `M` |
| 存在差异时的退出码 | 0 | 1 |
| 通过链接查询所有者（`/bin/bash`） | 找不到。应使用经 `realpath` 解析后的路径查询 | 找得到 |
| 内容检查输出的路径 | 按记录中的路径输出 | 按记录中的路径输出。对 `/usr/lib/…` 的更改可能显示为 `/lib/…`，因此比较前应解析链接 |

### 记录本身的局限

- **记录不认识人。** 它们只会回答哪个软件包把文件放在那里。对于非软件包提供的文件，“没有软件包”就是全部答案。
- **文件属于某个软件包，并不能证明它安全。** 软件包是否来自可信来源，是另一个问题。
- **root 也可以更改记录。** dpkg 的指纹存储在 `/var/lib/dpkg/info/` 下的文本文件中。dpkg 手册本身就提醒，不要把这项检查当作安全验证。如果怀疑服务器已遭入侵，你需要使用[一种不信任该服务器所提供答案的方法](https://blog.atomai.click/unpackaged-autostart-services/#found)（韩语）。

## 7. 为什么要分别查询配置文件和可执行文件

这两部分可能来自不同地方。只查询其中一部分，就会漏掉另一部分。

![自动启动的两部分及各自的来源。每组中，上方方框是配置文件，下方方框是它运行的文件。第一组中，systemd-tmpfiles-clean.service 和 systemd-tmpfiles 都属于 systemd 软件包，且未经更改。第二组中，对于同一个服务，配置未变，但可执行文件的内容被修改；如果只查询配置，就会漏掉这一点。第三组中，不属于任何软件包的 drop-in 文件 lab.conf 调用 /bin/sh，而它是 dash 软件包的常规文件；如果只查询可执行文件，就会漏掉这一点。第四组中，kubelet.service 和 kubelet 都不属于软件包，但它们是 kind 节点镜像中的常规文件。第五组中，lab-clock.service 和 lab-clock 也都不属于软件包，是实验中由某人添加的。软件包记录对第四组和第五组给出的答案相同。](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-0.svg)

- **常规配置调用了被修改的程序**（编号 2）：如果只检查 unit，就看不出问题。图中只有可执行文件被修改了。
- **软件包之外的配置调用了常规程序**（编号 3）：shell 是软件包中的常规文件，而真正发生的事情写在后续命令或脚本中。

编号 3 的情况如下。

```text
$ cat /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
[Service]
ExecStartPost=/bin/sh -c 'echo "$(date -u +%%FT%%TZ) started by drop-in" >> /var/log/lab-clock.log'
$ dpkg -S /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
dpkg-query: no path found matching pattern /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
$ realpath /bin/sh
/usr/bin/dash
$ dpkg -S /usr/bin/dash
dash: /usr/bin/dash
```

如果你只查询 `/bin/sh`，就会得出“属于软件包 `dash`，是常规文件”的结论，然后就此打住。不要只看 `Exec…` 的第一个词，还要查看**传给它的命令和文件**。

### 不属于软件包，不代表恶意

图中的编号 4 和 5 得到相同的查询结果。软件包记录**无法区分**常规的 kubelet 和刚刚由某人添加的文件。“不属于软件包”不是判定结果，而是一组有待追查的问题。许多常规文件都不属于软件包。

- 构建节点镜像（AMI）时直接复制进去的程序
- 首次启动时由用户数据（启动服务器时传给它的脚本）或 cloud-init（运行该脚本的程序）创建的服务
- 部署工具或管理员安装到 `/usr/local` 的程序
- systemd 在每次启动时创建的 `/run/systemd/generator` 中的 unit

所以接下来的问题不是“我能不能删掉它？”，而是“**镜像、用户数据和部署记录中，哪一项说明了是谁把它放在这里的**？” 使用同一镜像新启动一台服务器进行比较，可以快速缩小范围。如果没有任何记录能解释，请按照[博客文章中的响应顺序](https://blog.atomai.click/unpackaged-autostart-services/#found)继续处理（韩语）。

## 8. 在 Kubernetes 节点上

### kubelet 也是 systemd 服务

节点启动时，systemd 会启动 containerd 和 kubelet，而 kubelet 会启动 Pods。kubelet 必须持续运行，因此必须有某种机制来管理它。通过 DEB 或 RPM 安装时，[systemd 会被配置为管理它](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/kubelet-integration/#the-kubelet-drop-in-file-for-systemd)。因此，你可以像查看其他服务一样，在节点上查找 kubelet 的配置。

```text
$ systemctl is-active kubelet.service
active
$ dpkg -S /etc/systemd/system/kubelet.service /usr/bin/kubelet
dpkg-query: no path found matching pattern /etc/systemd/system/kubelet.service
dpkg-query: no path found matching pattern /usr/bin/kubelet
```

这是一个正常运行的 kubelet，但这两部分都不在记录中。它是否属于某个软件包，**取决于节点的构建方式。**

| 节点 | kubelet unit 和可执行文件 | 证据 |
|---|---|---|
| kind v0.33.0（Kubernetes v1.37.0） | 两者都不属于软件包 | 实验输出 |
| 用于 EKS 1.35 的 Amazon Linux 2023 AMI | 两者都不属于软件包 | [博客测量结果](https://blog.atomai.click/unpackaged-autostart-services/#normal)（一台未加入集群的服务器；版本来自[测试计划](https://blog.atomai.click/assets/data/unpackaged-autostart-services/plan.md)；两者均为韩语） |
| 按 kubeadm 文档安装 DEB 或 RPM 的节点 | 预计属于某个软件包 | 官方文档。我们没有自行验证 |

如果按“删除任何不属于软件包的文件”这条规则操作，就会把前两种节点上的 kubelet 删除。

Bottlerocket 的构建方式不同。它的根文件系统是只读的，`/etc` 位于内存中（[安全功能](https://github.com/bottlerocket-os/bottlerocket/blob/develop/SECURITY_FEATURES.md)），因此无法直接使用本文介绍的目录和软件包命令。博客文章介绍了[如何检查它](https://blog.atomai.click/unpackaged-autostart-services/#check)（韩语）。

### 容器通常没有 systemd

容器启动时，镜像中指定的程序会直接成为 PID 1。应用镜像通常不包含 systemd；即使包含，如果它不是以 PID 1 运行，也不会读取 unit。因此，镜像中的 `.service` 文件不会自行启动。刻意让 systemd 作为 PID 1 运行的镜像（例如 kind 节点）是例外。下面是实验中 Pod 的内部情况。

```text
$ kubectl exec daemonset/lab-agent -- sh -c 'echo "PID 1: $(cat /proc/1/comm)"; command -v systemctl || echo "no systemctl"'
PID 1: sleep
no systemctl
```

反过来也有一个陷阱。如果你在容器中使用 `systemctl` 或 `dpkg` 进行调查，调查的是**该容器**，而不是节点。要查看节点的自动启动配置，就应在节点上查看。

### 为什么节点替换后 DaemonSet 会重新出现

启动 Pod 的配置不在节点磁盘上，而是在**集群的 API server** 中。节点加入集群时，DaemonSet 也会[在该节点上创建一个 Pod](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/)。因此，即使换成全新的节点，它也会再次出现。**自动启动配置的存储位置**决定了节点替换后会发生什么。

| 配置所在的位置 | 节点重启 | 替换为新节点 |
|---|---|---|
| 节点磁盘（`/etc` 中的 unit、cron） | 再次运行 | 消失 |
| 节点磁盘（静态 Pod 清单） | 再次启动 | 消失 |
| 节点镜像（AMI）中的服务，或由用户数据创建的服务 | 再次运行 | 再次创建 |
| 集群（DaemonSet、Deployment） | 再次启动 | 新节点上也会启动 DaemonSet |

以上针对的是磁盘可写的普通 Linux 节点。博客文章[测量了 Amazon Linux 2023 上的第一行和第三行](https://blog.atomai.click/unpackaged-autostart-services/#survive)（韩语），而实验展示了最后一行中的节点替换情形。默认情况下，用户数据脚本本身[只会在首次启动时运行](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html)。重启后再次运行的是该脚本创建的服务。

第二行中的**静态 Pod**是一种特殊类型的 Pod。kubelet 会[直接从节点上的目录读取其清单](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/)（使用 kubeadm 时为 `/etc/kubernetes/manifests`），不经过 API server。因此，在 kubelet 配置中指定的这个目录也属于自动启动目录。

如果你在节点上发现了不熟悉的容器，首先要查明是谁创建了它的 Pod。

```text
$ kubectl get pods -A -o custom-columns='NAME:.metadata.name,OWNER:.metadata.ownerReferences[*].kind'
NAME                                                  OWNER
lab-agent-z9d5r                                       DaemonSet
…
coredns-559f6c778d-9wkbp                              ReplicaSet
…
etcd-autostart-lab-control-plane                      Node
…
```

- `DaemonSet` 或 `ReplicaSet`：查看集群配置。
- `Node`：这是静态 Pod。查看该节点上的清单目录。
- `<none>`：当前没有控制器管理此 Pod，通常是因为有人直接创建了它。

如果它根本不是 Pod，那么它可能是通过 Docker 或 containerd 直接启动的，因此应回到节点上的 unit 和脚本继续排查。

监控运行中进程的**行为**是其他工具的工作，相关内容见[运行时安全](../security/08-runtime-security.md)。监控之外，还需要单独掌握哪些内容配置为自动启动。

## 按步骤排查

按以下顺序追踪一个不熟悉的程序，直到查清它的来龙去脉。

| 步骤 | 问题 | 查看位置 |
|---|---|---|
| 1 | 是哪个 unit 启动了它？ | `systemctl status <PID>` |
| 2 | 是什么调用了该 unit？ | `systemctl list-dependencies --reverse <unit>`、`systemctl list-timers --all`，以及步骤 1 中的 `TriggeredBy:` 行（timer、socket） |
| 3 | 实际读取了哪些配置文件？ | `systemctl cat <unit>`：unit 文件和每个 drop-in |
| 4 | 实际运行了哪些文件？ | 每一行 `Exec…`。如果它调用了 shell，还要查看传给 shell 的脚本 |
| 5 | 是谁放置了步骤 3 和 4 中的文件？它们是否未经修改？ | 对每个文件分别查询所有者（`-S`、`-qf`）和内容（`-V`） |
| 6 | 如果文件不属于软件包，它来自哪里？ | 镜像、用户数据、部署记录、负责人 |

对于开头场景中的 `sleep infinity`，按同一顺序得到的答案如下。

1. `lab-clock.service`
2. `multi-user.target.wants/` 中的链接
3. `/etc/systemd/system/lab-clock.service`
4. `/usr/local/bin/lab-clock`
5. 两者都不属于软件包
6. 实验步骤 3 中的命令

**答案**：这是由实验参与者添加并启用的服务。systemd 和软件包记录只能帮你查到步骤 5。最后的答案来自一份记录谁做了什么的文档；在这里，这份记录就是实验文档。没有这样的记录，你还无法判断它是否正常。

排查路径也可能分叉。如果步骤 1 指向的是 cron 服务，而不是程序自己的服务，就去查看 cron 的配置。如果它隶属于 `user@….service`，就去查看该用户的主目录。如果它是一个容器，就去查明[是什么创建了它的 Pod](#why-a-daemonset-comes-back-after-a-node-is-replaced)。在 Amazon Linux 2023 上，cron 作业也可能显示为 `session-<number>.scope`（[pam_systemd(8)](https://www.freedesktop.org/software/systemd/man/latest/pam_systemd.html)）。登录用户运行的程序也会使用这个名称，因此在断定程序是由某个人运行之前，先检查 cron 的配置。

这些步骤无法找到所有内容。本文没有涵盖其他自动启动位置，例如 `rc.local`、每次启动都会运行的 cloud-init `per-boot` 脚本、`at` 作业、shell 启动文件（`/etc/profile.d`、`.bashrc`）、udev 规则等。例如，沿着某个 `per-boot` 脚本反向追查，最终会找到 cloud-init；它是软件包中的常规服务。**即使 unit 本身正常，也要查看它运行的程序会读取哪些目录。**[博客文章](https://blog.atomai.click/unpackaged-autostart-services/#check)（韩语）提供了一个可一次性检查多个位置的脚本，并说明了该脚本的局限。

## 检查你的理解

为了检查服务器上的自动启动项，你运行了 `rpm -Va`。没有任何一行提到 unit 文件或服务程序。你能否据此报告说不存在未知的自动启动项？

<details>
<summary>显示答案</summary>

不能。`rpm -Va` 只会检查软件包安装的文件是否与记录一致。新增的 unit 和脚本不在记录中，因此不会出现在输出中。对于自动启动目录中的每个文件，以及这些文件调用的每个可执行文件，都要使用 `rpm -qf` 查询所有者。文件没有所有者本身并不能证明它有恶意，因此要查明是谁放置了它。

</details>

## 亲自尝试

- [systemd 自动启动与文件来源实验](../labs/basics/07-systemd-autostart-file-origin-lab.md)：在 kind 节点中添加服务、重启，并比较修改文件和新增文件的检查结果。
- [通过测验解读输出](../quizzes/basics/07-systemd-autostart-file-origin-quiz.md)
