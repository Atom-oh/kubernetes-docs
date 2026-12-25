# Principles of Installed and Running Kernels

> **Supported Versions**: Kubernetes v1.37; examples from Amazon Linux 2023 (kernel 6.1)\
> **Last Updated**: December 25, 2026

You installed a new kernel on a server. The package list shows it, but `uname -r` still answers with the old version. **Did the installation fail?**

No. The two commands look at **different places**. The package list tells you which files are on disk. `uname -r` tells you which kernel is running in memory right now. The kernel moves from disk to memory at boot, and changing the file on disk afterwards does not change the kernel in memory. This document follows that process and shows how to tell the two apart on a server and on a Kubernetes node.

## What to Know First

| Concept | As much as you need here | More |
|---|---|---|
| Kernel | The base program that handles requests from every other program. One computer or one VM runs one | [What the Kernel Does When cat Reads a File](./00-cat-system-calls.md) |
| Container | Isolated processes that use the host's kernel instead of having their own | [Kernel-Sharing Containers](./04-containers-share-kernel.md) |
| inode | The file itself, separate from its name | [Principles of ConfigMap Volume Updates and File References](./05-configmap-volume-file-reference.md#_1-a-path-is-directions-an-inode-is-the-file) |

## 1. The kernel is read into memory at boot

The kernel is also a file on disk. Amazon Linux 2023 keeps one set per version in `/boot`.

| File | What it does |
|---|---|
| `/boot/vmlinuz-<version>` | The kernel itself |
| `/boot/initramfs-<version>.img` | A temporary file system used until the real disk is mounted. It holds what is needed at that point, such as disk drivers |
| `/lib/modules/<version>/` | Modules (drivers and so on) that are added to the kernel when needed |

Powering on goes through these steps ([bootup(7)](https://man7.org/linux/man-pages/man7/bootup.7.html), [boot(7)](https://man7.org/linux/man-pages/man7/boot.7.html)).

1. The firmware runs the **boot loader**. Amazon Linux 2023 uses GRUB.
2. The boot loader picks one kernel, **reads that kernel and its initramfs into memory**, and starts the kernel.
3. The kernel unpacks the initramfs and runs the `init` inside it. That `init` finds and mounts the real root disk.
4. Control passes to `systemd` on the root disk, which starts the services.

Once step 2 is done, the kernel runs from memory. Adding a new `/boot/vmlinuz-…` or deleting one later **does not affect the kernel that is already in memory.**

`uname -r` does not search `/boot`. It calls [uname(2)](https://man7.org/linux/man-pages/man2/uname.2.html), a system call that asks the running kernel for its name, and the kernel answers with the version that was built into it.

## 2. What a package update changes and what it does not

Updating the kernel package does the following on disk.

| | What the update does |
|---|---|
| Changes | **Adds** a new `vmlinuz`, `initramfs` and module directory, and adds a boot menu entry. It can also change the default for the next boot ([section 3](#_3-the-default-decides-the-next-kernel)) |
| Keeps | The files of the old kernel that is running now. They are the way back if the new kernel fails to boot, and the running kernel needs them when it loads a module later |
| Does not touch | The kernel running in memory |

This is the output right after an update in the VM from the [lab](../labs/kernel/06-installed-vs-running-kernel-lab.md) (Amazon Linux 2023, kernel 6.1, arm64).

```text
installed: kernel-6.1.193-244.421.amzn2023.aarch64 kernel-6.1.193-244.422.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.422.amzn2023.aarch64
running:   6.1.193-244.421.amzn2023.aarch64
boot_id:   98da5df1-0b4c-4bcf-b47f-d6460119a8c4
```

The four lines answer four different questions: what is on disk, what will boot next, what is running now, and which boot this is. Only the first two show the new kernel.

## 3. The default decides the next kernel

When several kernels are on disk, which one does the boot loader pick? Not "the newest", but **the entry recorded as the default**.

Each bootable kernel has a small configuration file in `/boot/loader/entries/`. It says which kernel and initramfs to read ([Boot Loader Specification](https://uapi-group.org/specifications/specs/boot_loader_specification/)). One of them is the default. On Amazon Linux 2023, `grubby` shows it.

```bash
sudo grubby --default-kernel
```

In the lab's VM, the package update also switched the default to the new kernel. That is not always the case. The script that runs when a kernel is installed (`20-grub.install` in `grub2-common` 2.06-61) moves the default **only when the new kernel is in the same series as the current default**. If `GRUB_UPDATE_DEFAULT_KERNEL` in `/etc/default/grub` is not `true`, it does not move the default even within a series.

| Situation | Kernel that comes up after a reboot |
|---|---|
| Update within the 6.1 series | The new kernel, even if the old one had been picked as the default earlier |
| Install a different series, such as going from 6.1 to 6.18 | The old kernel. You must switch with `grubby --set-default` ([AWS procedure](https://docs.aws.amazon.com/linux/al2023/ug/kernel-update.html)) |
| Someone sets the default back to the old kernel **after** the installation | The old kernel. You create this case in the last step of the lab |

Tools and default behavior differ between distributions.

## 4. What a reboot changes

A reboot repeats the process in section 1 from the start. The boot loader reads whatever is the default at that moment into memory, and only then does the running kernel change.

Two values tell you whether a reboot happened.

- **`uname -r`**: the version of the running kernel. If the machine boots the same kernel again, it stays the same even after a reboot.
- **`boot_id`**: a random value in `/proc/sys/kernel/random/boot_id`. According to the [kernel documentation](https://docs.kernel.org/admin-guide/sysctl/kernel.html#random), it is generated the first time it is read and does not vary after that. It lives only in memory, so each boot gets a new one.

Reading them together separates the cases.

| `boot_id` | `uname -r` | Meaning |
|---|---|---|
| Same | Same | Not rebooted |
| Changed | Changed | Rebooted into a different kernel |
| Changed | Same | Rebooted, but into the same kernel. Check the default |

There is also `kexec`, which goes straight into a new kernel without passing through the firmware or the boot loader. It replaces the whole running kernel and starts over ([kexec(8)](https://man7.org/linux/man-pages/man8/kexec.8.html)), so, as with an ordinary reboot, running programs do not carry on.

## 5. A live patch changes only functions

A **live patch** fixes an urgent defect without a reboot. It does not replace the kernel. It inserts a module containing the corrected functions into the running kernel.

It works like a detour sign. When the function to be fixed is called, a hook at its entrance (ftrace) **redirects the call to the new function**. The old function's code stays in memory. Tasks switch to the new function one by one, each at a point that is safe for it ([Livepatch documentation](https://docs.kernel.org/livepatch/livepatch.html)).

That is why `uname -r` does not change. The version was fixed when the kernel was built, and the live patch only rerouted a few functions. The AWS documentation also says that [the kernel version is not updated after applying live patches and changes only after a reboot](https://docs.aws.amazon.com/linux/al2023/ug/live-patching.html). To see which patches are loaded, use `kpatch list` or `/sys/kernel/livepatch/`.

The [blog's measurements](https://blog.atomai.click/running-kernel-after-patch/#livepatch) (in Korean) show the same. On 5 EC2 servers (Amazon Linux 2023.12.20261029, Seoul Region, December 24, 2026), after live patches were applied, `kpatch list` showed two `[enabled]` modules and `uname -r` stayed at `6.1.189-236.399` ([raw data](https://github.com/Atom-oh/tech-blog/tree/089fbef/assets/data/running-kernel-after-patch/measured), `c2-1` to `c2-5`).

The limits follow from how it works.

- **The applied state exists only in memory.** The patch module file stays on disk, but the corrected functions are gone after a reboot, so it must be loaded again at boot, or the machine must boot a new kernel that contains the fix.
- **Only functions that can be traced** can be patched. Not every defect can be fixed with a live patch.
- Each patch fixes different defects. The fact that something is loaded does not mean **the defect you care about** is fixed.

## At a Glance

The highlighted parts are what changed in that step. The live patch row starts from the state before the update.

![State of disk and memory in four steps. Before the update, kernel A is on disk and in memory. After the update, kernel B is added on disk and becomes the default for the next boot, while memory still holds kernel A with boot_id 1. After the reboot, the disk is unchanged and memory holds kernel B with boot_id 2. A live patch applied to the state before the update adds a patch module on disk and replaces one function of kernel A in memory; uname -r stays A and boot_id stays 1.](../.gitbook/assets/en-kernel-06-installed-vs-running-kernel-0.svg)

## 6. Ordinary programs are similar, but not the same

After you update a web server's package, the old version keeps running until you restart it. Package managers usually write a new file separately and then rename it into place. The running process still holds the **old inode**, so it keeps running the old content, and `/proc/<PID>/exe` [shows `(deleted)`](https://man7.org/linux/man-pages/man5/proc_pid_exe.5.html).

The result is the same as for the kernel: changing the disk does not change what is running. The reason is different.

| | Ordinary program | Kernel |
|---|---|---|
| Relation to the file on disk | The file is **mapped** into memory. When execution needs a part that has not been read yet, it is read from the file then | The boot loader **reads it once** at boot. `vmlinuz` is not looked at again |
| If the old file's name is removed | The process holds the inode, so the content remains | The kernel does not hold the file. It only has a copy in memory |
| To switch to the new one | Restart that program alone | Reboot. Every program runs on top of the kernel |

The analogy breaks in two more places. If a file is **overwritten in place** instead of being replaced, the inode stays the same, so the explanation for programs no longer holds. Linux normally blocks such a write to a running file with the error `Text file busy` (`ETXTBSY` in [open(2)](https://man7.org/linux/man-pages/man2/open.2.html)). And the kernel reads only its main image once. Modules are read from `/lib/modules/<version>/` when they are needed. That is why you should not delete the old kernel's modules right away.

## 7. Containers and Pods use the node's running kernel

A container image holds libraries and programs, and nothing in starting it boots a kernel. Starting a container means **starting a process** on the node, not the boot described in section 1. So the node's kernel answers `uname -r` inside a container. Even if you put a `vmlinuz` file in the image, nothing boots it. [Kernel-Sharing Containers](./04-containers-share-kernel.md) measures what namespaces separate and what they do not.

Two things follow.

- **Deploying a new image leaves the node's kernel as it was.** To change it, reboot or replace the node.
- **All Pods on one node use the same kernel.** A Pod that moves to another node uses that node's kernel.

There are exceptions. With runtimes that use a sandbox or a VM, such as [gVisor](https://gvisor.dev/docs/) and [Kata Containers](https://katacontainers.io/), a Pod sees a different kernel from the node. Docker Desktop on macOS and Windows runs containers [inside a Linux VM](https://docs.docker.com/desktop/features/vmm/), so the kernel a container sees is that VM's kernel.

### What a node's kernelVersion means

You can see the running kernel without logging in to the node.

```bash
kubectl get nodes -o custom-columns='NAME:.metadata.name,KERNEL:.status.nodeInfo.kernelVersion,BOOT_ID:.status.nodeInfo.bootID,OS_IMAGE:.status.nodeInfo.osImage'
```

`kubectl explain node.status.nodeInfo` (v1.37) describes the three fields as follows.

| Field | Meaning | What it cannot tell you |
|---|---|---|
| `kernelVersion` | The version the node reported from `uname -r`. **The running kernel** | Whether a new kernel is installed on disk and waiting for a reboot, or whether a live patch is loaded |
| `bootID` | The boot ID the node reported | |
| `osImage` | The distribution name from `/etc/os-release` | The kernel. The name comes from a file on disk, so it is not evidence of the running kernel |

With several nodes, each line can differ. Do not judge the whole cluster by `uname -r` from a Pod on one node.

## Where to Look

| Question | Where to look | What answers |
|---|---|---|
| Kernels installed on disk | `rpm -q kernel` (the package name differs by distribution and kernel series; the 6.18 series on AL2023 is `kernel6.18`), `ls /boot` | Disk |
| Kernel for the next boot | `sudo grubby --default-kernel` | Boot configuration on disk |
| Running kernel | `uname -r`, the node's `kernelVersion` | Memory |
| Which boot this is | `/proc/sys/kernel/random/boot_id`, the node's `bootID` | Memory |
| Loaded live patches | `kpatch list`, `/sys/kernel/livepatch/` | Memory |

Check the first two on the node itself. Running `rpm -q kernel` inside a container shows the packages of the **image**, not of the node.

All of this answers "what is running". Whether that kernel **contains a security fix** is a separate question. The pitfalls of comparing version numbers, pinned repository versions, a script that gives a verdict, and the order in which to reboot are covered in [the blog post on running kernels after a security patch](https://blog.atomai.click/running-kernel-after-patch/) (in Korean). For what to check when choosing and changing a node's kernel version, see [EKS Node Kernel Tuning](./03-eks-node-tuning.md#kernel-version-al2023-s-6-1-→-6-18-transition).

## Check Your Understanding

You installed a new kernel on a node and rebooted. `boot_id` changed, but `uname -r` shows the old version. What do you check first?

<details>
<summary>Show Answer</summary>

The default for the next boot. `boot_id` changed, so the reboot did happen. If the old kernel came up anyway, the boot loader picked the old kernel. Check with `sudo grubby --default-kernel`. If the default is the new kernel and you still see this, also consider that the new kernel may have failed to boot and the machine fell back to the old one.

</details>

## Try It Yourself

- [Installed vs. Running Kernel Lab](../labs/kernel/06-installed-vs-running-kernel-lab.md): replace a program's file, compare the kernel in containers and Pods, and update the kernel of a disposable VM.
- [Interpret outputs in the quiz](../quizzes/kernel/06-installed-vs-running-kernel-quiz.md)

## References

- Linux kernel documentation: [Livepatch](https://docs.kernel.org/livepatch/livepatch.html) · [ramfs, rootfs and initramfs](https://docs.kernel.org/filesystems/ramfs-rootfs-initramfs.html) · [/proc/sys/kernel](https://docs.kernel.org/admin-guide/sysctl/kernel.html)
- Linux man-pages: [bootup(7)](https://man7.org/linux/man-pages/man7/bootup.7.html) · [boot(7)](https://man7.org/linux/man-pages/man7/boot.7.html) · [uname(2)](https://man7.org/linux/man-pages/man2/uname.2.html) · [proc_pid_exe(5)](https://man7.org/linux/man-pages/man5/proc_pid_exe.5.html) · [kexec(8)](https://man7.org/linux/man-pages/man8/kexec.8.html)
- [Boot Loader Specification](https://uapi-group.org/specifications/specs/boot_loader_specification/)
- AWS: [Updating the kernel on AL2023](https://docs.aws.amazon.com/linux/al2023/ug/kernel-update.html) · [Kernel Live Patching on AL2023](https://docs.aws.amazon.com/linux/al2023/ug/live-patching.html)
- [Kubernetes documentation · Node Status](https://kubernetes.io/docs/reference/node/node-status/#info)
- Measurements and operational decisions: [the blog post on running kernels after a security patch](https://blog.atomai.click/running-kernel-after-patch/) (in Korean)
