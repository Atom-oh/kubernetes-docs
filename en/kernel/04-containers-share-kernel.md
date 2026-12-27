# Kernel-Sharing Containers

> **re:Invent 2026 Series · Part 1**\
> **Test environment**: Amazon Linux 2023 (kernel 6.18.35, aarch64), Docker Engine 25.0.16, cgroup v2\
> **Last Updated**: December 27, 2026

When an AI agent writes code and you have to run it, a common answer is "it runs in a container, so it is fine." Is it? This page starts two containers from different distributions on one host and measures **what each has to itself and what they share**.

The short answer: the two containers have separate file systems, process lists and networks, but **they use one kernel together.** Seccomp and cgroups narrow the paths into that kernel and cap how much of it a container can use. They do not give a container a kernel of its own.

[Kernel Features Behind Containers](./01-container-primitives.md) explains what namespaces, cgroups and seccomp are. [What the Kernel Does When cat Reads a File](./00-cat-system-calls.md) follows a system call across the boundary between user mode and kernel mode. This page does not repeat either. It asks one question: after all of those features are applied, what do containers still share?

## Test environment

| Item | Value |
|---|---|
| Host | Amazon Linux 2023.12.20260622, kernel `6.18.35-68.127.amzn2023.aarch64` |
| Runtime | Docker Engine 25.0.16, runc, cgroup v2, built-in seccomp profile |
| Containers | `python:3.12-alpine` (Alpine Linux v3.25), `python:3.12-slim-bookworm` (Debian 12) |
| Measured on | December 20, 2026 (UTC) |

Docker was available on the host, so the measurements use Docker rather than `unshare` and `nsenter`. Every command ran on this host only, and no AWS resource was created. The output below is copied from the run without edits. The measurement script and the raw output are in the [example directory](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/shared-kernel/README.md). The containers' IDs and PIDs, and the numbers of the namespaces each container has to itself, change on every run. The boot ID stays the same when you rerun the script and changes when the host reboots.

Start two containers from different distributions.

```bash
docker run -d --name ep01-alpine python:3.12-alpine sleep 3600
docker run -d --name ep01-debian python:3.12-slim-bookworm sleep 3600
```

## Measurement 1: three distributions, one kernel

Run the same three commands on the host and in both containers. They print the distribution name, the kernel release and the boot ID.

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

Only the first line differs. The kernel release and the boot ID match character for character. The boot ID is a random value that the kernel generates once, the first time it is read after boot, and keeps until the next boot ([random(4)](https://man7.org/linux/man-pages/man4/random.4.html), [kernel documentation](https://docs.kernel.org/admin-guide/sysctl/kernel.html)). Three places reporting the same value are looking at the same boot, which means the same running kernel.

`/proc/version` matches too. Read from inside an Alpine container and a Debian container, it names a kernel built for Amazon Linux.

```text
$ cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026

$ docker exec ep01-alpine cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026

$ docker exec ep01-debian cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026
```

A container image does not contain a kernel. The Alpine and Debian images bring user-space files: a C library, a shell, packages. [Container Technology](../basics/03-container-technology.md) covers images and runtimes, and [Principles of Installed and Running Kernels](./06-installed-vs-running-kernel.md) covers when a node's kernel changes.

## Measurement 2: what namespaces hide and what they cannot

### Which namespaces are separate

The links under `/proc/self/ns` show the number of each namespace a process belongs to. Equal numbers mean the same namespace. The columns are the host, the Alpine container and the Debian container.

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

`pid` and `time` appear twice because the directory also has `pid_for_children` and `time_for_children` entries.

- `cgroup`, `ipc`, `mnt`, `net`, `pid` and `uts` differ in all three columns. Each container has its own.
- `time` and `user` are the same in all three columns. With Docker's defaults, a container uses the host's user namespace and time namespace. [Kernel Features Behind Containers](./01-container-primitives.md#user-namespaces-why-they-were-not-the-default-for-so-long) explains why user namespaces were not the default.

[namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) defines these eight namespace types. None of them separates the kernel version or the kernel's modules.

### Hidden: processes and network interfaces

Print the name of PID 1, then count the visible processes and the network interfaces.

```text
$ sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=systemd processes=539 interfaces=12

$ docker exec ep01-alpine sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=sleep processes=5 interfaces=2

$ docker exec ep01-debian sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=sleep processes=5 interfaces=2
```

The host sees 539 processes and 12 interfaces. Each container sees 5 processes and 2 interfaces, and those 5 include the `sh`, `ls` and `grep` doing the counting. That is the work of the PID and network namespaces. Measurement 1 already showed the mount namespace: the same path, `/etc/os-release`, was a different file in each container.

### Not hidden: kernel modules

Count the modules loaded in the kernel and hash the list of module names with MD5.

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

All three report 44 modules with the same hash of names. The Alpine container did not load the `veth` module it lists. It is reading the modules loaded in the host kernel.

### How the host sees a container

Look up the first process of the Alpine container from the host.

```text
$ pid=$(docker inspect -f '{{.State.Pid}}' ep01-alpine); ps -o pid,user,comm -p $pid; grep NSpid /proc/$pid/status
    PID USER     COMMAND
 620177 root     sleep
NSpid:	620177	1
```

The `sleep` that is PID 1 inside the container is PID 620177 on the host. The two numbers after `NSpid` are the IDs the same process has in the host PID namespace and in the container's PID namespace ([proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)). The host kernel schedules it like any other process. Its owner is the host's `root`, because the user namespace is the host's.

### One container's activity shows up in another

The first number in `/proc/sys/fs/file-nr` is the count of file handles allocated in the whole kernel ([proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html)). Read it in the Debian container first. Then open `/dev/null` 30,000 times in the Alpine container and hold the 30,000 file handles for five seconds. Each `open()` call creates a new file handle, even for the same file ([open(2)](https://man7.org/linux/man-pages/man2/open.2.html)). Read the value in the Debian container once while the handles are open and once after they close.

```text
$ docker exec ep01-debian cat /proc/sys/fs/file-nr
7538	0	9223372036854775807

$ docker exec -d ep01-alpine python3 -c 'import os, time; fds = [os.open("/dev/null", os.O_RDONLY) for _ in range(30000)]; time.sleep(5)'

$ sleep 2; docker exec ep01-debian cat /proc/sys/fs/file-nr
37478	0	9223372036854775807

$ sleep 6; docker exec ep01-debian cat /proc/sys/fs/file-nr
7360	0	9223372036854775807
```

While the Alpine container held its file handles open, the value read in the Debian container rose from 7538 to 37478. After they closed, it fell to 7360. Other processes on the host open and close files as well, so the difference is not exactly 30,000. Each process has its own file descriptor table. The number of allocated file handles, however, is kept in one kernel-wide counter, and the handles of both containers are added to it.

## Measurement 3: seccomp narrows the paths into the kernel

Seccomp filters the system calls a process may make. First check whether a filter is attached. `Seccomp: 2` is filter mode and `0` is off.

```text
$ grep Seccomp /proc/self/status
Seccomp:	0
Seccomp_filters:	0

$ docker exec ep01-alpine grep Seccomp /proc/self/status
Seccomp:	2
Seccomp_filters:	1
```

Next, [syscall_probe.py](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/shared-kernel/syscall_probe.py) makes five system calls. The probe asks for IDs, receives file descriptors and closes them, and finally calls `unshare(CLONE_NEWUSER)`. If that call succeeds, the probe process moves to a new user namespace, prints the result and exits. It loads no module, mounts nothing and touches no vulnerability. Run it once under Docker's default seccomp profile and once with the profile turned off.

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

**What it reduces.** Under the default profile, four calls are refused with `EPERM`. With the profile off and nothing else changed, all four succeed. The requests reach the kernel's keyring, io_uring, userfaultfd and user namespace creation code. The [Docker documentation](https://docs.docker.com/engine/security/seccomp/) describes the default profile as an allowlist that blocks around 44 of more than 300 system calls. The effect is on record as well. Docker's [Security non-events](https://docs.docker.com/engine/security/non-events/) page lists CVE-2016-0728, a privilege escalation through `keyctl()` calls, as a bug the default seccomp profile blocked. That is the same system call that returned `EPERM` in the probe.

**What it does not reduce.** The same host kernel still handles every allowed system call. The `kernel=` value in both outputs is the host's. The allowed range is also wide. Count the system call numbers defined in this host's kernel headers. This needs `gcc` and the kernel headers.

```text
$ printf '#include <sys/syscall.h>\n' | gcc -E -dM - | grep -c '^#define __NR_'
325
```

This kernel (aarch64) defines 325 system call numbers. By Docker's figure, the profile blocks a fraction of them, and code in the container can call the rest. Docker's [Security non-events](https://docs.docker.com/engine/security/non-events/) page lists Dirty COW (CVE-2016-5195) under "Bugs not mitigated." It adds that on some operating systems, seccomp filtering of `ptrace` combined with a read-only `/proc/self/mem` partially mitigates it. Seccomp cannot stop a kernel bug that is reachable through allowed system calls.

Kubernetes adds one thing to check. According to the [Kubernetes seccomp tutorial](https://kubernetes.io/docs/tutorials/security/seccomp/), a node whose kubelet does not have `--seccomp-default` enabled runs a Pod that sets no profile as `Unconfined`. That is the state of the second output above. [Pod Security Standards](../security/03-pod-security-standards.md) shows how to set a profile.

## Measurement 4: cgroups cap how much is used

Create a container limited to 64 MiB of memory, 16 processes and half a CPU, and read its cgroup files.

```text
$ docker run --rm --memory 64m --memory-swap 64m --pids-limit 16 --cpus 0.5 python:3.12-alpine sh -c 'cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/pids.max /sys/fs/cgroup/cpu.max'
67108864
16
50000 100000
```

**What it reduces.** The kernel enforces the limits. A process that tries to allocate 256 MiB never prints `allocated 256 MiB` and exits with code 137 (128 + SIGKILL 9). A shell that tries to start 30 processes fails to `fork`.

```text
$ docker run --rm --memory 64m --memory-swap 64m python:3.12-alpine python3 -c 'data = bytearray(256 * 1024 * 1024); print("allocated 256 MiB")'; echo "exit code: $?"
exit code: 137

$ sudo dmesg | grep -o 'Memory cgroup out of memory: Killed process [0-9]* ([^)]*)' | tail -1
Memory cgroup out of memory: Killed process 622431 (python3)

$ docker run --rm --pids-limit 16 python:3.12-alpine sh -c 'for i in $(seq 1 30); do sleep 2 & done; wait; echo done'
sh: line 0: can't fork: Resource temporarily unavailable
```

The record of the kill is in the host's kernel log. The shared kernel is also what enforces the limit.

**What it does not reduce.** In a container with the same limits, read the total memory, the CPU count, the kernel release and the boot ID, then compare with the host.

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

The container is limited to 64 MiB, yet `MemTotal` shows the host's roughly 123.5 GiB and `nproc` shows the host's 16 CPUs. The kernel release and boot ID are the same as in Measurement 1. A cgroup counts resource usage and enforces a ceiling. It does not give the container another kernel, and it does not reduce the system calls the container can make. [Kernel Features Behind Containers](./01-container-primitives.md#cgroups-how-much-can-it-use) covers OOM diagnosis and CPU throttling on cgroup v2.

Remove the containers when you are done.

```bash
docker rm -f ep01-alpine ep01-debian
```

## How far one kernel vulnerability reaches

Nothing is executed in this section. It cites public CVE records and official documentation only.

The measurements reduce to one sentence. One 6.18.35 kernel handles the system calls of every container on this host. If that kernel's code has a privilege escalation bug, an attack starting in any container arrives at the same kernel.

The [Kubernetes multi-tenancy documentation](https://kubernetes.io/docs/concepts/security/multi-tenancy/) describes the same structure. Containers are processes running on a shared kernel, and an attacker who escapes a container can reach the host and every process and file on it. For untrusted code, it recommends sandboxing: running each Pod in a separate execution environment such as a virtual machine or a userspace kernel.

The table lists public Linux kernel CVEs. The descriptions summarize the NVD records.

| CVE | NVD description, summarized | Where it meets the measurements on this page |
|---|---|---|
| [CVE-2022-0847](https://nvd.nist.gov/vuln/detail/CVE-2022-0847) (Dirty Pipe) | Uninitialized flags in the pipe buffer. An unprivileged local user can write to page cache pages backed by read-only files and escalate privileges | Pipes are an everyday feature in containers. The allowlist in the public [Docker default seccomp profile](https://github.com/moby/profiles/blob/main/seccomp/default.json) includes `pipe2` and `splice` |
| [CVE-2022-0492](https://nvd.nist.gov/vuln/detail/CVE-2022-0492) | A flaw in cgroup v1 `release_agent` handling. Under certain circumstances it escalates privileges and bypasses namespace isolation | Cgroups, an isolation mechanism, are kernel code too. A bug in that code broke the isolation |
| [CVE-2022-0185](https://nvd.nist.gov/vuln/detail/CVE-2022-0185) | Heap buffer overflow in Filesystem Context. Privilege escalation when unprivileged user namespaces are enabled, or with `CAP_SYS_ADMIN` in a namespace | `unshare(CLONE_NEWUSER)`, which the default profile blocked in Measurement 3, is the kind of call this precondition needs. It succeeded in the container without seccomp |
| [CVE-2024-1086](https://nvd.nist.gov/vuln/detail/CVE-2024-1086) | Use-after-free in netfilter nf_tables. Local privilege escalation | Netfilter is a feature of the host kernel ([Kernel Features Behind Containers](./01-container-primitives.md#netfilter-and-conntrack-the-reality-of-kubernetes-networking)) |

According to the NVD records, all four are in [CISA's Known Exploited Vulnerabilities catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog), which means they were used in real attacks.

All of them are past cases that have been fixed. Check the patch state of the kernel you run in your distribution's advisories, such as the [Amazon Linux Security Center](https://alas.aws.amazon.com/alas2023.html). A patch removes one bug at a time. The structure stays. When a new bug can be triggered from inside a container and gives control of the host kernel, its reach is again the host and every container that shares that kernel. Which containers an attack can start from depends on the bug's preconditions. CVE-2022-0185 in the table needs unprivileged user namespaces or `CAP_SYS_ADMIN` in a namespace.

## Summary

| Mechanism | What it reduced (measured) | What remained (measured) |
|---|---|---|
| Namespaces | Visible processes 539 → 5, interfaces 12 → 2, a file system per container | Kernel release, boot ID, 44 kernel modules, user and time namespaces, kernel-wide file handle count |
| seccomp | Four probe calls returned `EPERM` | The same host kernel handles every allowed call |
| cgroups | The process over 64 MiB was killed, processes capped at 16 | Host memory total and CPU count are visible, kernel and system calls unchanged |

Code written by an AI is code whose behavior you cannot know in advance. Confined by a container alone, that code calls the host kernel's system calls directly. Layering seccomp, capabilities and an LSM is still necessary. All of those defenses, though, sit inside the shared kernel. [Runtime Security](../security/08-runtime-security.md) covers detection and policy, and [Agent Sandbox on EKS](../ai-ml/09-agent-sandbox.md) covers strengthening the boundary in Kubernetes by changing the runtime.

## Check your understanding

A container runs with `--memory 64m` and the default seccomp profile. Does `uname -r` inside it print a value different from the host's?

<details>
<summary>Show Answer</summary>

No. In Measurement 4 the container limited to 64 MiB printed the same `6.18.35-68.127.amzn2023.aarch64` as the host. A cgroup reduces usage and seccomp reduces the system calls that can be made. Neither changes the kernel the container uses.

</details>

[Review what is hidden and what is not in the quiz](../quizzes/kernel/04-containers-share-kernel-quiz.md)

## Next: why AWS uses a VM boundary

The [Kubernetes multi-tenancy documentation](https://kubernetes.io/docs/concepts/security/multi-tenancy/) names two ways to keep workloads from sharing the host kernel directly: virtual machines and userspace kernels. A virtual machine gives each workload its own kernel. A userspace kernel such as [gVisor](https://gvisor.dev/docs/) handles an application's system calls in user space first instead of passing them straight to the host kernel. The next two parts of this series cover the virtual machine boundary. The description of re:Invent 2026 session SVS337, [AWS Lambda MicroVMs: Strong isolation for agents & beyond](https://youtu.be/KVQbayaDUkQ), sums up the existing options: VMs isolate well but start slowly, "Containers are fast but share a kernel," and functions scale to zero but limit state.

Two services AWS announced in 2026 move the boundary toward the VM. The table repeats only what the announcements state.

| | [AWS Lambda MicroVMs](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/) (June 2026) | [AWS Nitro Sandboxes](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/) (November 2026) |
|---|---|---|
| Isolation boundary | VM-level isolation on Firecracker virtualization | Lightweight VMs managed by the Nitro Hypervisor, hardware isolation |
| Target | Code supplied by users or AI. One MicroVM per user or job | Amazon EKS pods, Amazon ECS tasks, lightweight VMs and the AI agents running in them |
| Features the announcement states | Near-instant launch and resume, suspend and resume for up to 8 hours, MicroVM images built from a Dockerfile, a dedicated HTTPS URL per MicroVM | Several workloads share one EC2 instance while each pod or task gets its own VM, a one-line change to enable it in EKS and ECS, Pod Identity, VPC CNI, EBS/EFS/S3 and CloudWatch keep working, cryptographic attestation |
| Availability | US East (N. Virginia), US East (Ohio), US West (Oregon), Asia Pacific (Tokyo), Europe (Ireland) | Most Nitro-based EC2 instances, all commercial Regions, no additional charge |

The description of session CMP303, [AWS Nitro System deep dive: Security, isolation, and innovation](https://youtu.be/MybIXIXfhQU), says the sixth-generation Nitro System introduces the AWS Nitro Isolation Engine, brings formal verification to cloud isolation and extends Nitro-level isolation to containers.

What this page did not verify is left for the next parts.

- **Not verified**: whether `uname -r` and the boot ID inside a MicroVM or a Nitro Sandbox differ from the host and from neighboring workloads. The next parts will measure it with the same commands.
- **Not verified**: which field the "one-line change" for Nitro Sandboxes is, and which instance types are supported.
- **Not verified**: launch time and overhead figures. Neither announcement gives numbers.

Part 2 covers Lambda MicroVMs (Firecracker). Part 3 covers Nitro Sandboxes, which isolate EKS pods with hardware.

## References

- [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) · [seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) · [random(4)](https://man7.org/linux/man-pages/man4/random.4.html) · [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) · [proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html)
- [Control Group v2 · Linux kernel documentation](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [Seccomp security profiles for Docker](https://docs.docker.com/engine/security/seccomp/) · [Docker security non-events](https://docs.docker.com/engine/security/non-events/)
- [Multi-tenancy · Kubernetes](https://kubernetes.io/docs/concepts/security/multi-tenancy/) · [Restrict a Container's Syscalls with seccomp · Kubernetes](https://kubernetes.io/docs/tutorials/security/seccomp/)
- NVD: [CVE-2022-0847](https://nvd.nist.gov/vuln/detail/CVE-2022-0847) · [CVE-2022-0492](https://nvd.nist.gov/vuln/detail/CVE-2022-0492) · [CVE-2022-0185](https://nvd.nist.gov/vuln/detail/CVE-2022-0185) · [CVE-2024-1086](https://nvd.nist.gov/vuln/detail/CVE-2024-1086) · [CVE-2016-5195](https://nvd.nist.gov/vuln/detail/CVE-2016-5195)
- [AWS introduces Lambda MicroVMs for isolated execution of user and AI-generated code](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/)
- [Introducing AWS Nitro Sandboxes on Amazon EKS, ECS and EC2 for hardware isolated pods, tasks and VMs](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)
- [AWS Lambda MicroVMs: Strong isolation for agents & beyond (SVS337)](https://youtu.be/KVQbayaDUkQ) · [AWS Nitro System deep dive: Security, isolation, and innovation (CMP303)](https://youtu.be/MybIXIXfhQU)
