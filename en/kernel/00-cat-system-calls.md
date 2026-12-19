# What the Kernel Does When cat Reads a File

> **Security Week 1 · Day 1**\
> **Last Updated**: December 17, 2026

You type `cat note.txt` and see `hello` on your terminal. **Who decided you could read that file?**

In [Linux Basics](../basics/01-linux-basics.md), you saw how to inspect permissions with `ls -l`. Imagine if every program had to check those bits itself. A programmer could simply leave out the check. Linux gives the kernel responsibility for checking access when a program asks to open a file.

## User mode and kernel mode

The kernel manages shared resources such as memory, files and devices. The CPU restricts which operations the code currently running can perform.

- In **user mode**, `cat` processes the filename and prepares space in memory for the data. It cannot freely change the CPU's memory protection settings.
- In **kernel mode**, kernel code can consult protected data structures and ask device drivers to perform work.

A **system call** lets a program request a specific operation from the kernel. Typically the program calls a C library function that prepares the arguments and executes a special CPU instruction.

```text
User mode       cat supplies a name          cat gets a result
                        │                           ▲
                      openat                   3 or an error
                        ▼                           │
Kernel mode       resolve path ── check access ── return
```

Follow the downward arrow. The CPU begins executing kernel code at a designated entry point. When the kernel returns, the CPU resumes running user code. Reading the file and writing the result each take another trip across this boundary.

## What changes for root?

The Linux account `root` has user ID (UID) 0. **CPU mode** determines which privileged instructions code can execute. **Process credentials** tell the kernel whose permissions to apply.

Suppose only the owner may read a file. Both the owner and another ordinary user run `cat`. Both programs start in user mode and enter the kernel. Without extra privileges, the second user gets `Permission denied` on open. Even the code that denies access runs in kernel mode.

A copy of `cat` started by root follows the same steps. Host root typically holds privileges that allow it to bypass certain file permission checks. Linux divides privileges into **capabilities**. A process with UID 0 in a container may have a limited set of capabilities.

## When a filename becomes a number

Suppose `note.txt` contains five ASCII letters and a newline. Here is one way a terminal session reads that line.

1. **Open.** With `openat`, the program supplies a name and requests read-only access. The virtual file system (VFS) provides a common interface across file systems. The kernel walks the path, checks permissions and returns a **file descriptor (fd)** on success. In this example, number `3` refers to the open file in this process.
2. **Read.** The arguments to `read` are fd `3`, a region of memory called a buffer and a maximum byte count. For ordinary buffered local file reads, the kernel looks for file data in memory in the **page cache**. It fetches missing data from storage. Here it copies six bytes into the buffer and advances the file position by six.
3. **Write.** The program uses `write` to send those bytes to standard output (fd `1`). The terminal displays them because it is connected to standard output.
4. **Check for the end.** The next `read` returns zero, indicating end of file. The program releases the descriptor with `close(3)`.

For larger files the program can repeat the read and write steps. The kernel keeps track of the position in the open file, so the program can continue without looking up the path again.

## Local lab — follow one line

Use a Linux terminal with `strace` and GNU `cat`. The tracer shows system calls and their return values. This exercise creates two temporary files and removes them afterwards. Only the trace goes to `trace.log`, leaving standard output connected to the terminal.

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

Output from a local Linux run follows. The first line comes from `cat`. The remaining five lines come from `grep`, starting with the filename.

```text
hello
openat(AT_FDCWD, "note.txt", O_RDONLY)  = 3
read(3, "hello\n", 131072)              = 6
write(1, "hello\n", 6)                  = 6
read(3, "", 131072)                     = 0
close(3)                                = 0
```

Find the `3` after the first equals sign. The kernel resolved the path relative to the current directory (`AT_FDCWD`) and opened it for reading (`O_RDONLY`). The next line uses that same `3` as the first argument to `read`.

Compare `131072`, the maximum requested size, with `6`, the actual byte count. Count the newline (`\n`) after `hello` to get six bytes. The first argument changes to `1` on the next line as `write` sends the data to standard output.

You may see `open`, a different descriptor or buffer size, or a different sequence of calls. If a container restricts tracing and you see `Operation not permitted`, try a local Linux host or personal Linux VM. The trace alone cannot tell you whether the kernel accessed the disk.

## Check your understanding

Suppose the trace shows `openat(...) = -1 EACCES (Permission denied)`. Did the CPU enter kernel mode?

<details>
<summary>Show Answer</summary>

Yes. The kernel processed the request and denied access. The program received no descriptor for this file to pass to a subsequent read. Entering the kernel and getting permission to perform an operation are separate events.

</details>

[Review descriptors and return values in the quiz](../quizzes/kernel/00-cat-system-calls-quiz.md)

## Containers and the next concept: virtual memory

Running `cat /data/note.txt` in two containers can produce different results. If different file systems are mounted at `/data`, the kernel may resolve the same path to different files. Mount namespaces separate the sets of mount points visible to processes. [Kernel Features Behind Containers](./01-container-primitives.md) explores this mechanism.

Today we stopped at the buffer that received the bytes. If two processes pass the same numeric buffer address, will they write to the same memory? Answering that takes the next concept, **virtual memory**. The kernel gives each process its own address space and maps each address to a location in physical memory separately. Two processes that pass the same address usually point to different memory.

## References

- [Linux kernel documentation · Entry/exit handling](https://docs.kernel.org/core-api/entry.html)
- [Linux kernel documentation · Virtual File System](https://docs.kernel.org/filesystems/vfs.html)
- [Linux man-pages · capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html)
- [open(2) / openat(2)](https://man7.org/linux/man-pages/man2/open.2.html) · [read(2)](https://man7.org/linux/man-pages/man2/read.2.html) · [write(2)](https://man7.org/linux/man-pages/man2/write.2.html) · [close(2)](https://man7.org/linux/man-pages/man2/close.2.html)
- [strace(1)](https://man7.org/linux/man-pages/man1/strace.1.html)
