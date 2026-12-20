# cat 读取文件时内核会做什么

> **安全周第 1 周 · 第 1 天**\
> **最后更新**：2026 年 12 月 17 日

你输入 `cat note.txt`，然后在终端上看到 `hello`。**是谁决定你可以读取这个文件？**

在 [Linux 基础](../basics/01-linux-basics.md)中，你了解了如何使用 `ls -l` 检查权限。想象一下，如果每个程序都必须自行检查这些权限位会怎样。程序员完全可以省略检查。Linux 将检查访问权限的责任交给内核：程序请求打开文件时，由内核来检查。

## 用户模式和内核模式

内核管理内存、文件和设备等共享资源。CPU 会限制当前运行的代码可以执行哪些操作。

- 在**用户模式**下，`cat` 处理文件名，并在内存中为数据准备空间。它不能随意更改 CPU 的内存保护设置。
- 在**内核模式**下，内核代码可以查阅受保护的数据结构，并要求设备驱动程序执行操作。

**系统调用**让程序可以向内核请求特定操作。通常，程序会调用一个 C 库函数来准备参数，然后执行一条特殊的 CPU 指令。

```text
User mode       cat supplies a name          cat gets a result
                        │                           ▲
                      openat                   3 or an error
                        ▼                           │
Kernel mode       resolve path ── check access ── return
```

沿着向下的箭头看。CPU 会从指定的入口点开始执行内核代码。内核返回后，CPU 恢复运行用户代码。读取文件和写入结果各自还需要再跨越一次这个边界。

## root 会带来什么变化？

Linux 账户 `root` 的用户 ID（UID）为 0。**CPU 模式**决定代码可以执行哪些特权指令。**进程凭据**告诉内核应当应用谁的权限。

假设只有文件所有者才能读取某个文件。所有者和另一个普通用户都运行 `cat`。两个程序都从用户模式开始，并进入内核。如果没有额外权限，第二个用户在打开文件时会收到 `Permission denied`。即使是拒绝访问的代码，也是在内核模式下运行的。

由 root 启动的 `cat` 副本会遵循相同的步骤。主机上的 root 通常拥有可以绕过某些文件权限检查的特权。Linux 将特权划分为**能力**。容器内 UID 为 0 的进程可能只拥有一部分能力。

## 文件名何时变成数字

假设 `note.txt` 包含五个 ASCII 字母和一个换行符。下面展示了一种终端会话读取这一行内容的方式。

1. **打开。** 使用 `openat` 时，程序会提供一个名称，并请求只读访问权限。虚拟文件系统（VFS）为不同文件系统提供统一接口。内核遍历路径、检查权限，并在成功时返回一个**文件描述符（fd）**。在本例中，数字 `3` 表示此进程中打开的文件。
2. **读取。** `read` 的参数包括 fd `3`、一块称为缓冲区的内存区域，以及最大字节数。对于普通的本地缓冲文件读取，内核会在**页缓存**中查找文件数据；如果数据缺失，则从存储设备读取。这里，内核会将六个字节复制到缓冲区，并将文件位置向前移动六个字节。
3. **写入。** 程序使用 `write` 将这些字节发送到标准输出（fd `1`）。由于终端连接到标准输出，因此会显示这些字节。
4. **检查是否到达末尾。** 下一次 `read` 返回 0，表示已到达文件末尾。程序通过 `close(3)` 释放该描述符。

对于较大的文件，程序可以重复读取和写入步骤。内核会跟踪已打开文件中的位置，因此程序无需再次查找路径，就能继续读取。

## 本地实验——跟踪一行内容

使用装有 `strace` 和 GNU `cat` 的 Linux 终端。跟踪工具会显示系统调用及其返回值。本练习会创建两个临时文件，并在结束后将其删除。只有跟踪结果会写入 `trace.log`，标准输出仍连接到终端。

```bash
(
  workdir=$(mktemp -d) || exit 1
  cd "$workdir" || exit 1
  printf 'hello\n' > note.txt
  strace -o trace.log -e trace=open,openat,read,write,close cat note.txt
  grep -A 4 'note.txt' trace.log
  rm note.txt trace.log
  rmdir "$PWD"
)
```

下面是一次本地 Linux 运行的输出。第一行来自 `cat`。后面的五行来自 `grep`，从文件名那一行开始。

```text
hello
openat(AT_FDCWD, "note.txt", O_RDONLY)  = 3
read(3, "hello\n", 131072)              = 6
write(1, "hello\n", 6)                  = 6
read(3, "", 131072)                     = 0
close(3)                                = 0
```

找到第一个等号后面的 `3`。内核会相对于当前目录（`AT_FDCWD`）解析路径，并以只读方式（`O_RDONLY`）打开文件。下一行会在 `read` 的第一个参数中使用同一个 `3`。

比较请求的最大大小 `131072` 和实际字节数 `6`。数一下 `hello` 后面的换行符（`\n`），总共是六个字节。下一行中，第一个参数变为 `1`，因为 `write` 正在将数据发送到标准输出。

你可能会看到 `open`、不同的描述符或缓冲区大小，也可能看到不同的调用顺序。如果容器限制了跟踪操作，而你看到 `Operation not permitted`，可以试试本地 Linux 主机或个人 Linux 虚拟机。仅凭跟踪记录无法判断内核是否访问了磁盘。

## 检查理解情况

假设跟踪记录显示 `openat(...) = -1 EACCES (Permission denied)`。CPU 是否进入了内核模式？

<details>
<summary>显示答案</summary>

是。内核处理了请求并拒绝了访问。程序没有获得该文件的描述符，因此无法将其传给后续的读取操作。进入内核和获得执行某项操作的权限是两件不同的事。

</details>

[在测验中复习描述符和返回值](../quizzes/kernel/00-cat-system-calls-quiz.md)

## 容器与下一个概念：虚拟内存

在两个容器中运行 `cat /data/note.txt`，可能会得到不同的结果。如果 `/data` 上挂载了不同的文件系统，内核可能会将同一个路径解析为不同的文件。挂载命名空间会分隔进程可见的挂载点集合。[容器背后的内核特性](./01-container-primitives.md)将介绍这一机制。

今天我们讲到了接收字节的缓冲区。如果两个进程传入相同的数字缓冲区地址，它们会写入同一块内存吗？要回答这个问题，就要了解下一个概念：**虚拟内存**。内核为每个进程提供各自的地址空间，并分别将每个地址映射到物理内存中的某个位置。两个进程传入相同的地址时，通常指向的是不同的内存。

## 参考资料

- [Linux 内核文档 · 进入与退出处理](https://docs.kernel.org/core-api/entry.html)
- [Linux 内核文档 · 虚拟文件系统](https://docs.kernel.org/filesystems/vfs.html)
- [Linux 手册页 · capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html)
- [open(2) / openat(2)](https://man7.org/linux/man-pages/man2/open.2.html) · [read(2)](https://man7.org/linux/man-pages/man2/read.2.html) · [write(2)](https://man7.org/linux/man-pages/man2/write.2.html) · [close(2)](https://man7.org/linux/man-pages/man2/close.2.html)
- [strace(1)](https://man7.org/linux/man-pages/man1/strace.1.html)
