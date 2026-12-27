# Kernel-Sharing Containers Quiz

This quiz reviews what namespaces, seccomp and cgroups reduce, and what containers still share.

1. `uname -r` in an Alpine container and in a Debian container both print the host's `6.18.35-68.127.amzn2023.aarch64`. Why?
   - A) Both images happen to include the same kernel package.
   - B) Docker rewrites the output of `uname` with the host's value.
   - C) A container image has no kernel, and the host kernel runs the container's processes.
   - D) Both containers share the host's UTS namespace.

<details>
<summary>Show Answer</summary>

**Answer: C) A container image has no kernel, and the host kernel runs the container's processes.**

**Explanation:**
An image brings user-space files: a C library, a shell, packages. In the measurement, the boot ID, which the kernel generates once per boot, also matched on the host and in both containers. The UTS namespace was separate for each container, and what it separates is the host name.

</details>

2. You compare `/proc/self/ns` on the host and in two containers started with Docker's defaults. Which namespaces had the same number in all three?
   - A) user and time
   - B) pid and net
   - C) mnt and uts
   - D) ipc and cgroup

<details>
<summary>Show Answer</summary>

**Answer: A) user and time**

**Explanation:**
In the measurement, cgroup, ipc, mnt, net, pid and uts had a different number in each container, while user and time matched the host. That is why the container's first process appeared on the host as owned by `root`. None of the eight namespace types separates the kernel version or kernel modules.

</details>

3. While the Alpine container opens `/dev/null` 30,000 times and holds the 30,000 file handles, the first number of `/proc/sys/fs/file-nr` read in the Debian container rises from 7538 to 37478. What does this show?
   - A) The two containers use the same mount namespace.
   - B) One kernel counts the file handles of both containers in a single kernel-wide counter.
   - C) The Debian container can read the Alpine container's files.
   - D) The cgroup failed to limit the number of open files.

<details>
<summary>Show Answer</summary>

**Answer: B) One kernel counts the file handles of both containers in a single kernel-wide counter.**

**Explanation:**
The first number in `file-nr` is the count of file handles allocated in the whole kernel. The mount namespaces are separate, so the Debian container cannot see the contents of the Alpine container's files. There is still only one kernel counting file handles, so one container's activity appears in a value another container reads.

</details>

4. Under Docker's default seccomp profile, the probe gets `EPERM` from `keyctl()` and `ok` from `getpid()`. Which statement is correct?
   - A) Seccomp gave the container its own kernel, so a kernel vulnerability cannot affect anything outside the container.
   - B) Because some calls return `EPERM`, kernel bugs cannot be reached through the allowed system calls either.
   - C) Seccomp reduces CPU and memory usage.
   - D) Seccomp blocks some system calls, but the same host kernel handles the allowed ones.

<details>
<summary>Show Answer</summary>

**Answer: D) Seccomp blocks some system calls, but the same host kernel handles the allowed ones.**

**Explanation:**
The Docker documentation says the default profile blocks around 44 of more than 300 system calls. With the profile off, `keyctl()` succeeded, so seccomp did narrow the paths into the kernel. It cannot stop a kernel bug that is reachable through allowed calls. Docker's [Security non-events](https://docs.docker.com/engine/security/non-events/) page lists Dirty COW (CVE-2016-5195) as a bug that was not mitigated.

</details>

5. In a container limited with `--memory 64m`, `MemTotal` in `/proc/meminfo` shows `129545800 kB`, the same as the host. How should you read this?
   - A) The memory limit was not applied.
   - B) A cgroup enforces a ceiling on usage. It does not give the container another kernel.
   - C) The container can use all of the host's memory.
   - D) Docker is using cgroup v1.

<details>
<summary>Show Answer</summary>

**Answer: B) A cgroup enforces a ceiling on usage. It does not give the container another kernel.**

**Explanation:**
In a container with the same memory limit, `memory.max` was `67108864`, and a process that tried to allocate 256 MiB exited with code 137. The limit is in force. `MemTotal` and `nproc` show the host's values because the container reads the host kernel's information as is. The record of the kill was also in the host's kernel log.

</details>

6. For untrusted code, such as code written by an AI, what approach do AWS Lambda MicroVMs and AWS Nitro Sandboxes have in common?
   - A) Block more system calls in the seccomp profile.
   - B) Set lower cgroup limits on each container.
   - C) Put a virtual machine boundary around each workload.
   - D) Run every container without a user namespace.

<details>
<summary>Show Answer</summary>

**Answer: C) Put a virtual machine boundary around each workload.**

**Explanation:**
According to the announcements, Lambda MicroVMs provide VM-level isolation on Firecracker virtualization, and Nitro Sandboxes run EKS pods and ECS tasks in lightweight VMs managed by the Nitro Hypervisor. The Kubernetes multi-tenancy documentation also recommends sandboxing with a virtual machine or a userspace kernel for untrusted code.

</details>

[Kernel-Sharing Containers](../../kernel/04-containers-share-kernel.md)
