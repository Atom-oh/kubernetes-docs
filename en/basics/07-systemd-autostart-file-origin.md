# Principles of systemd Autostart and File Origin

> **Supported Versions**: Kubernetes v1.37; examples from systemd 257 (Debian 13)\
> **Last Updated**: December 26, 2026

You rebooted a server, and a program you never started is running. Nobody has logged in.

```text
$ ps -eo pid,ppid,lstart,args
    PID    PPID                  STARTED COMMAND
…
    131       1 Sat Dec 26 09:18:02 2026 sleep infinity
…
```

The name is just `sleep`, and its parent process (PPID) is number 1. **What started it?** We collect four clues along the way, and the [last section](#the-steps-in-order) gives the answer.

Behind every program that starts by itself there is a **configuration file** somewhere that says what to run and when. So the question splits in two: which configuration started it, and **who put** that configuration and the program there. This document follows the path from boot to the configuration file, then explains how to ask the package records where a file came from and what those records cannot tell you.

The example output comes from the kind v0.33.0 node in the [lab](../labs/basics/07-systemd-autostart-file-origin-lab.md), run on December 26, 2026, and `…` marks omitted parts. The "reboot" in this scene is a restart of the node container. systemd starts again from the beginning, but the kernel does not.

## What to Know First

| Concept | As much as you need here | More |
|---|---|---|
| Services and `systemctl` | Background programs managed by systemd, and the command that queries and controls systemd | [Linux Basics](./01-linux-basics.md#systemd-and-service-management) |
| Boot | How control passes to systemd after the kernel is loaded into memory | [Principles of Installed and Running Kernels](../kernel/06-installed-vs-running-kernel.md#_1-the-kernel-is-read-into-memory-at-boot) |
| Package | A unit of installation that bundles programs and configuration files. `dpkg` keeps the records on Debian-based systems and `rpm` on Amazon Linux 2023 | [Linux Basics](./01-linux-basics.md#package-management) |

## 1. Everything starts from PID 1

When the kernel finishes booting, it runs one program. That first program has process ID (PID) 1, and on most current server distributions it is **systemd** ([systemd(1)](https://www.freedesktop.org/software/systemd/man/latest/systemd.html)). systemd reads configuration files called **units** from a fixed set of directories and runs the programs they name.

Give systemd a PID and it tells you the unit of that process.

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

- `ExecStart` says **what** to run, and `WantedBy` says **when**, once the unit is enabled.
- **Clue 1**: the `sleep` is really `lab-clock.service`. The `lab-clock` script replaces itself with `sleep` at the end, so the name alone did not tell you.

So autostart always has **two parts**: the configuration file (the unit) and the executable that `ExecStart` points to. This document looks at them separately throughout.

## 2. Unit directories have an order

systemd looks for units in several directories. These are the four you see most often, highest priority first ([systemd.unit(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html#Unit%20File%20Load%20Path)).

| Directory | Who uses it |
|---|---|
| `/etc/systemd/system` | The administrator |
| `/run/systemd/system` | Units created at run time. It is in memory, so a reboot clears it |
| `/usr/local/lib/systemd/system` | Programs the administrator installed by hand |
| `/usr/lib/systemd/system` | The distribution's packages |

`systemctl show -p UnitPath --value` prints the full list. These roles are only a **convention**. Root can put a file in `/usr/lib` too, so the directory alone does not prove where a file came from.

This structure gives two ways to change behavior without touching the original.

- **Override**: put a unit with the **same name** in `/etc`. systemd reads only that one and ignores the one in `/usr/lib`. Improvements that a package update makes to the original do not take effect.
- **Extend (drop-in)**: put a `.conf` fragment in a `name.service.d/` directory. systemd reads it **after** the original unit, so it can add or change settings.

![Two cases that show the order of unit directories. The upper half is overriding. systemd looks for systemd-tmpfiles-clean.timer in /etc, /run, /usr/local/lib and /usr/lib in that order. A file with that name exists in /etc, so only that one is read, and the original in /usr/lib is not read. The lower half is extending. For systemd-tmpfiles-clean.service, systemd reads the original in /usr/lib first and then the drop-in lab.conf in /etc. As a result, both the original ExecStart and the drop-in's ExecStartPost run.](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-2.svg)

A drop-in does not only add. Look at the kubelet on a kind node.

```text
$ systemctl cat kubelet.service | grep -E '^# /|^Exec'
# /etc/systemd/system/kubelet.service
ExecStart=/usr/bin/kubelet
# /etc/systemd/system/kubelet.service.d/10-kubeadm.conf
ExecStart=
ExecStart=/usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS …
…
```

The empty `ExecStart=` in the drop-in **clears** the command read earlier, and the next line sets a new one ([systemd.service(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#ExecStart=)). If you had opened only the unit file, you would have misread what actually runs. `systemctl cat` shows the original and all drop-ins with their paths.

What about the unit in our scene?

```text
$ systemctl show lab-clock.service -p FragmentPath -p DropInPaths
FragmentPath=/etc/systemd/system/lab-clock.service
DropInPaths=
```

**Clue 2**: the configuration is in `/etc`, the administrator's place, and has no drop-ins. This is the only configuration file to read.

## 3. enable creates a link

A unit file in one of these directories does not run at boot just by being there. **Something has to call it.**

At boot, systemd activates a goal named `default.target`. This is usually an alias for `multi-user.target` or `graphical.target`, and `graphical.target` in turn calls `multi-user.target`. systemd starts the units that the goal needs, then the units those need ([bootup(7)](https://www.freedesktop.org/software/systemd/man/latest/bootup.html)). This is a common path on a server.

![The path from boot to the executable, from top to bottom. systemd, which is PID 1, activates default.target, an alias for the boot goal. multi-user.target is on that path and is activated directly or through graphical.target. The multi-user.target.wants directory has a link for lab-clock.service and none for lab-manual.service. systemd reads the lab-clock.service unit file that the link points to and runs /usr/local/bin/lab-clock from its ExecStart. lab-manual.service has a unit file, but nothing calls it, so it does not run.](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-1.svg)

`systemctl enable` reads the `[Install]` section of the unit, creates links, usually in a `.wants/` directory, and makes systemd reload its configuration. It does not start the unit now. In contrast, `start` runs the unit now and creates no link.

| Command | Runs now | Runs at the next boot |
|---|---|---|
| `start` | Yes | Unchanged (no, if there is no link) |
| `enable` | No | Yes |
| `enable --now` | Yes | Yes |

In the lab, `lab-clock` was started with `enable --now` and `lab-manual` with `start`, and then the node was restarted. This is the state afterwards.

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

**Clue 3**: what called the program in our scene is the `lab-clock.service` link in `multi-user.target.wants/`. `lab-manual` has no link, so it is not running even though its unit file is still there.

Read the answer of `systemctl is-enabled` in terms of this link ([systemctl(1)](https://www.freedesktop.org/software/systemd/man/257/systemctl.html)). `disabled` means there is no enabling link. `static` means the unit has no `[Install]` section, so it cannot be enabled. **Neither means "does not run".** A timer, a socket or another unit can still start it. Packages may also ship `.wants/` links under `/usr/lib`. That is why the timer below is `static` and still becomes active at boot.

```text
$ systemctl is-enabled systemd-tmpfiles-clean.timer
static
$ systemctl is-active systemd-tmpfiles-clean.timer
active
$ ls -l /usr/lib/systemd/system/timers.target.wants/
…
lrwxrwxrwx. 1 root root 31 Apr 13  2026 systemd-tmpfiles-clean.timer -> ../systemd-tmpfiles-clean.timer
```

## 4. Running on a schedule: timers and cron

A **timer** is a unit that holds only the "when". When the time comes, it starts the service with the same name, or another unit given in `Unit=` ([systemd.timer(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)). So when you find a timer, you have one more step to follow.

```text
$ systemctl list-timers --all
NEXT                         LEFT LAST PASSED UNIT                         ACTIVATES
Sat 2026-12-26 09:33:03 UTC 14min -         - systemd-tmpfiles-clean.timer systemd-tmpfiles-clean.service
…
```

`UNIT` is the timer that says when. What it runs is in the service under `ACTIVATES`.

**cron** is the older method. The cron program reads its own configuration files and runs each command when it is due. It reads `/etc/crontab`, `/etc/cron.d/`, and a directory of per-user files (`/var/spool/cron/crontabs/` on Debian, [cron(8)](https://manpages.debian.org/trixie/cron/cron.8.en.html); `/var/spool/cron/` on Amazon Linux 2023). Scripts placed in `/etc/cron.hourly`, `cron.daily`, `cron.weekly` and `cron.monthly` also run at those intervals.

systemd knows only **one service called cron**. The jobs inside cron are not units, so they do not appear in `systemctl` lists. On the **new node** that replaces the old one in the lab, we installed cron, put a job that runs `sleep 45` every minute in `/etc/cron.d/lab-cron`, and asked about that process.

```text
$ systemctl status 1426
● cron.service - Regular background program processing daemon
…
     CGroup: /system.slice/cron.service
             ├─1064 /usr/sbin/cron -f
             ├─1424 /usr/sbin/CRON -f
             └─1426 sleep 45
```

The answer stops at `cron.service`. `/etc/cron.d/lab-cron`, where the job is written, appears nowhere. Even if every file of the cron service is an unmodified package file, you still have to check what someone put in those directories.

## 5. User units and linger

You do not have to be an administrator to set up autostart. Users can put units in `~/.config/systemd/user/` in their own home directory (an administrator can provide units for all users in `/etc/systemd/user`, [systemd.unit(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)), and a separate systemd instance for that user reads them ([user@.service(5)](https://www.freedesktop.org/software/systemd/man/latest/user@.service.html)).

Normally these start when the user **logs in** and stop when the user's last login ends. **Linger** changes that. With it enabled, the user's systemd instance starts at boot and stays after logout ([loginctl(1)](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html)).

![Four time lines that run through boot, login and logout. An enabled system service runs from boot onward. A service started by a timer and a cron job run at each scheduled time, whether or not anyone is logged in. A unit of a user with linger off runs only from login to logout. A unit of a user with linger on runs from boot until after logout. The user units are enabled too.](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-3.svg)

The [measurements in the blog post](https://blog.atomai.click/unpackaged-autostart-services/#survive) (in Korean) match the figure. After a reboot of five servers (Amazon Linux 2023.12.20261219, systemd 252, December 26, 2026), the service of the user with linger on ran without a login, and the service of the user with linger off ran only after that user logged in.

Unless told otherwise, `systemctl` answers about **system units only**. Even as root, other users' units are not in the list. On the same new node, we created `labuser`, added the unit `lab-user.service`, turned linger on and asked as root. This is not the node of our scene, so `lab-clock` is not here.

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

`lingering` means the user has no login session and is there only because of linger. `lab-user.service` is running, yet the unit list shows 0. You find it only by looking at the files in the linger directory and the home directories. **Read the files** rather than asking another user's systemd for the status. In the blog's experiment, just asking with `systemctl --user -M user@ status …` about a user who had linger off and was logged out started a stopped service ([on all five Amazon Linux 2023 servers](https://blog.atomai.click/unpackaged-autostart-services/#found), in Korean).

## 6. What package records know and do not know

Once you have followed the path to a file, ask where it came from. Installing a package records **which paths it put files at** and **a fingerprint (hash) of their content**. That lets you ask two questions.

| Question | Debian-based | rpm-based |
|---|---|---|
| Which package owns this file? | `dpkg -S <path>` | `rpm -qf <path>` |
| Do the package's files match the records? | `dpkg -V <package>` | `rpm -V <package>` |

Each command is blind to something different. Asking for the owner **does not look at the content**, and the content check looks **only at files in the records**.

| What happened to the file | Ask the owner (`-S`, `-qf`) | Check the content (`-V`) |
|---|---|---|
| Nothing | Package name | Silent |
| A package file was **modified** | Package name (looks fine) | **Reported** |
| A new file was **added** | **No owner** | Silent (looks fine) |

In the lab, we added a comment to the package's unit `systemd-tmpfiles-clean.service` and a blank line to the end of its executable `systemd-tmpfiles`. `lab-clock.service` is a newly added file.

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

The modified file looks fine if you ask only for its owner, and `-V` reports it with `5` (the fingerprint of the content differs). The added `lab-clock` is the opposite: `-V` has no line for it. `journald.conf` at the top was edited by kind when it built the image.

**Clue 4**: `lab-clock.service` does not belong to any package. The executable `/usr/local/bin/lab-clock` gets the same answer.

You need both questions to close the gaps. Silence from `-V` does not mean "no autostart entry was added". In the blog's experiment (the same five servers, with 12 autostart entries planted), `rpm -Va` reported only the two that modified package files and did not report the ten that were added ([results by method](https://blog.atomai.click/unpackaged-autostart-services/#results), in Korean).

### Differences between dpkg and rpm

The [lab](../labs/basics/07-systemd-autostart-file-origin-lab.md) confirms these differences (dpkg 1.22.22, rpm 4.16).

| | dpkg | rpm |
|---|---|---|
| What it compares | Currently only the md5 fingerprint of the content ([dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html)) | Size, fingerprint, permissions, owner, modification time and more ([rpm(8)](https://rpm.org/docs/4.20.x/man/rpm.8.html), documentation for 4.20) |
| A file with only its permissions changed | Not reported | Reported as `M` |
| Exit code when there are differences | 0 | 1 |
| Asking for the owner through a link (`/bin/bash`) | Not found. Ask with the path resolved by `realpath` | Found |
| The path printed by the content check | As recorded | As recorded. A change to `/usr/lib/…` can appear as `/lib/…`, so resolve links before comparing |

### Limits of the records themselves

- **The records do not know people.** They answer only which package put a file there. For a file that did not come through a package, "none" is the whole answer.
- **Belonging to a package does not prove a file is safe.** Whether the package came from a trustworthy source is a different question.
- **Root can change the records too.** dpkg's fingerprints are text files in `/var/lib/dpkg/info/`. The dpkg manual itself says not to treat this check as security verification. If you suspect the server is compromised, you need [a method that does not trust that server's answers](https://blog.atomai.click/unpackaged-autostart-services/#found) (in Korean).

## 7. Why ask about the configuration file and the executable separately

The two parts can come from different places. If you ask about one, you miss the other.

![The two parts of autostart and the origin of each. In each pair, the upper box is the configuration file and the lower box is the file it runs. First, systemd-tmpfiles-clean.service and systemd-tmpfiles both belong to the systemd package and are unchanged. Second, for the same service, the configuration is unchanged but the content of the executable was changed; asking only about the configuration misses it. Third, the drop-in lab.conf, which is not in a package, calls /bin/sh, a normal file of the dash package; asking only about the executable misses it. Fourth, kubelet.service and kubelet are both outside packages but are normal files from the kind node image. Fifth, lab-clock.service and lab-clock are also both outside packages and were added by a person in the lab. The package records give the same answer for the fourth and fifth.](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-0.svg)

- **A normal configuration calls a changed program** (number 2): if you check only the unit, nothing looks wrong. In the figure, only the executable has changed.
- **A configuration outside packages calls a normal program** (number 3): the shell is a normal package file, and what really happens is in the command or script that follows.

This is what number 3 looks like.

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

If you had asked only about `/bin/sh`, you would have stopped at "package `dash`, normal". Do not stop at the first word of `Exec…`. Look at **the command and files passed to it** as well.

### Not in a package does not mean malicious

Numbers 4 and 5 in the figure get the same answer. The package records **cannot tell** the normal kubelet from a file someone added a moment ago. "Not in a package" is not a verdict but a list of things to ask about. Many normal files are outside packages.

- Programs copied in directly when the node image (AMI) was built
- Services created at first boot by user data (a script passed to a server when it is launched) or by cloud-init, the program that runs it
- Programs that a deployment tool or an administrator installed in `/usr/local`
- Units in `/run/systemd/generator`, which systemd creates at every boot

So the next question is not "can I delete it?" but **"which of the image, the user data and the deployment records says it put this here?"** Comparing with a server freshly started from the same image narrows it down quickly. If nothing explains it, follow [the response order in the blog post](https://blog.atomai.click/unpackaged-autostart-services/#found) (in Korean).

## 8. On a Kubernetes node

### The kubelet is a systemd service too

When a node starts, systemd starts containerd and the kubelet, and the kubelet starts Pods. The kubelet has to run all the time, so something must manage it. When it is installed from DEBs or RPMs, [systemd is configured to manage it](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/kubelet-integration/#the-kubelet-drop-in-file-for-systemd). You therefore find the kubelet's configuration on a node the same way as for any other service.

```text
$ systemctl is-active kubelet.service
active
$ dpkg -S /etc/systemd/system/kubelet.service /usr/bin/kubelet
dpkg-query: no path found matching pattern /etc/systemd/system/kubelet.service
dpkg-query: no path found matching pattern /usr/bin/kubelet
```

This is a normal, working kubelet, yet neither part is in the records. Whether it belongs to a package **depends on how the node was built.**

| Node | kubelet unit and executable | Evidence |
|---|---|---|
| kind v0.33.0 (Kubernetes v1.37.0) | Both outside packages | Output in the lab |
| Amazon Linux 2023 AMI for EKS 1.35 | Both outside packages | [Blog measurement](https://blog.atomai.click/unpackaged-autostart-services/#normal) (one server, not joined to a cluster; version from the [test plan](https://blog.atomai.click/assets/data/unpackaged-autostart-services/plan.md); both in Korean) |
| A node with DEBs or RPMs installed as kubeadm describes | Expected to belong to a package | Official documentation. Not checked by us |

A rule that says "delete whatever is not in a package" would delete the kubelet on the first two.

Bottlerocket is built differently. Its root file system is read-only and `/etc` is in memory ([security features](https://github.com/bottlerocket-os/bottlerocket/blob/develop/SECURITY_FEATURES.md)), so you cannot use the directories and package commands of this document as they are. The blog post describes [how to check it](https://blog.atomai.click/unpackaged-autostart-services/#check) (in Korean).

### Containers usually have no systemd

When a container starts, the program named in the image becomes PID 1 directly. Application images usually do not contain systemd, and even if one does, it does not read units unless it runs as PID 1. A `.service` file inside an image therefore does not start by itself. Images that deliberately run systemd as PID 1, such as kind nodes, are the exception. This is the inside of the Pod from the lab.

```text
$ kubectl exec daemonset/lab-agent -- sh -c 'echo "PID 1: $(cat /proc/1/comm)"; command -v systemctl || echo "no systemctl"'
PID 1: sleep
no systemctl
```

There is a trap in the other direction too. If you investigate with `systemctl` or `dpkg` inside a container, you investigate **that container**, not the node. Look at a node's autostart on the node.

### Why a DaemonSet comes back after a node is replaced

The configuration that started the Pod is not on the node's disk but in the **cluster's API server**. When a node joins the cluster, a DaemonSet [gets a Pod on that node too](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/). That is why it comes back even on a brand-new node. **Where the autostart configuration is stored** decides what happens after a replacement.

| Where the configuration is | Node reboot | Replacement with a new node |
|---|---|---|
| The node's disk (units in `/etc`, cron) | Runs again | Gone |
| The node's disk (static Pod manifests) | Starts again | Gone |
| A service in the node image (AMI), or a service created by user data | Runs again | Created again |
| The cluster (DaemonSet, Deployment) | Starts again | A DaemonSet also starts on the new node |

This is for ordinary Linux nodes with a writable disk. The blog post [measured the first and third rows on Amazon Linux 2023](https://blog.atomai.click/unpackaged-autostart-services/#survive) (in Korean), and the lab shows the replacement in the last row. A user data script itself [runs only at the first boot by default](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html). What runs again after a reboot is the service that the script created.

The **static Pod** in the second row is an exceptional kind of Pod. The kubelet [reads its manifest directly](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/) from a directory on the node (`/etc/kubernetes/manifests` with kubeadm), without going through the API server. That directory, named in the kubelet's configuration, is therefore an autostart directory too.

If you find an unfamiliar container on a node, first see who created its Pod.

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

- `DaemonSet` or `ReplicaSet`: look at the cluster's configuration.
- `Node`: a static Pod. Look at the manifest directory on that node.
- `<none>`: no controller manages the Pod now, often because someone created it directly.

If it is not a Pod at all, it may have been started directly with Docker or containerd, so go back to the node's units and scripts.

Watching the **behavior** of running processes is a job for other tools, covered in [Runtime Security](../security/08-runtime-security.md). The list of what is configured to start by itself is needed separately from that monitoring.

## The steps in order

This is the order for following one unfamiliar program to the end.

| Step | Question | Where to look |
|---|---|---|
| 1 | Which unit started it? | `systemctl status <PID>` |
| 2 | What calls that unit? | `systemctl list-dependencies --reverse <unit>`, `systemctl list-timers --all`, and the `TriggeredBy:` line from step 1 (timers, sockets) |
| 3 | Which configuration files were actually read? | `systemctl cat <unit>`: the unit file and every drop-in |
| 4 | Which files actually run? | Every `Exec…` line. If it calls a shell, the script passed to it as well |
| 5 | Who put the files from 3 and 4 there, and are they unchanged? | For each file, the owner (`-S`, `-qf`) and the content (`-V`) |
| 6 | If it is not in a package, where did it come from? | The image, user data, deployment records, the person in charge |

These are the answers, in the same order, for the `sleep infinity` in the opening scene.

1. `lab-clock.service`
2. The link in `multi-user.target.wants/`
3. `/etc/systemd/system/lab-clock.service`
4. `/usr/local/bin/lab-clock`
5. Both outside packages
6. The commands in step 3 of the lab

**Answer**: it was a service that the person doing the lab added and enabled. systemd and the package records take you only as far as step 5. The last answer came from a record of who did what, and here the lab document is that record. Without such a record, you would not yet know whether it is normal.

The path can also branch. If step 1 leads to the cron service instead of the program's own service, go to cron's configuration. If it is under `user@….service`, go to that user's home directory. If it is a container, go to [whatever created its Pod](#why-a-daemonset-comes-back-after-a-node-is-replaced). On Amazon Linux 2023, a cron job can also appear as `session-<number>.scope` ([pam_systemd(8)](https://www.freedesktop.org/software/systemd/man/latest/pam_systemd.html)). That name is used for programs run by someone who logged in too, so check cron's configuration before concluding that a person ran it.

These steps do not find everything. There are more autostart locations that this document does not cover: `rc.local`, cloud-init `per-boot` scripts that run at every boot, `at` jobs, shell startup files (`/etc/profile.d`, `.bashrc`), udev rules and others. If you trace a `per-boot` script backwards, for example, you arrive at cloud-init, a normal service from a package. **Even when the unit is normal, look at the directories its program reads.** The [blog post](https://blog.atomai.click/unpackaged-autostart-services/#check) (in Korean) has a script that checks many locations at once, and describes its limits.

## Check Your Understanding

To check a server for autostart entries, you ran `rpm -Va`. No line mentions a unit file or a service program. Can you report that there are no unknown autostart entries?

<details>
<summary>Show Answer</summary>

No. `rpm -Va` only checks whether files installed by packages match the records. Newly added units and scripts are not in the records, so they are not in the output. For each file in the autostart directories, and each executable those files call, also ask for the owner with `rpm -qf`. A file with no owner is not malicious on that basis alone, so find out who put it there.

</details>

## Try It Yourself

- [systemd Autostart and File Origin Lab](../labs/basics/07-systemd-autostart-file-origin-lab.md): inside a kind node, add a service, restart, and compare the check results for modified and added files.
- [Interpret output with the quiz](../quizzes/basics/07-systemd-autostart-file-origin-quiz.md)
