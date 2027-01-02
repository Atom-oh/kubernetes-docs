# systemd 自动启动与文件来源实验

> **难度**：初级（步骤 6 和 8 为中级）\
> **预计时间**：30 分钟，另加首次下载镜像的时间\
> **已验证环境**：Docker Engine 25.0.16、kind v0.33.0（Kubernetes v1.37.0、Debian 13、systemd 257、dpkg 1.22.22）、Amazon Linux 2023 容器（rpm 4.16）、kubectl v1.36.2、Linux arm64\
> **最后更新**：2026 年 12 月 26 日

## 学习目标

- 找到一个自动启动的程序所用的配置文件和可执行文件。
- 查询每个文件是由哪个软件包放置在那里的，并查看一个没有任何软件包归属的普通文件。
- 添加服务、重启节点容器，并确认只有你 `enable` 的那个服务会再次运行。
- 对比 `dpkg` 和 `rpm` 在你**修改**软件包文件和**添加**新文件时的检查结果。
- 查看替换节点时，哪些内容会消失，哪些会重新出现。
- （可选）确认 cron 作业和用户单元不在系统单元列表中。

[systemd 自动启动与文件来源原理](../../basics/07-systemd-autostart-file-origin.md)解释了每个结果背后的原因。

## 本实验不会更改什么

本实验不会更改你电脑上的 systemd 单元、cron 或软件包。所有更改都发生在实验容器中，你会在最后删除这些容器。你平时使用的 `~/.kube/config` 也不会被触碰。

::: warning kind 节点是特权容器
为了在容器内运行 systemd 和 kubelet，kind 使用 `--privileged` 启动节点。特权容器中的 root 可以访问主机设备和内核设置，因此**隔离性较弱**。请使用个人电脑或一次性 VM；不要在节点内运行本文档未列出的命令，也不要运行你不信任的程序。

本文档中的每个 `systemctl` 命令都通过名为 `node` 的函数在容器内运行。如果省略 `node`，命令就会在**你自己的电脑**上运行。
:::

## 前提条件

- [ ] Docker 正在运行，已安装 kind v0.33.0 和 kubectl v1.36 或更高版本；[kind 安装说明](https://kind.sigs.k8s.io/docs/user/quick-start/#installation)
- [ ] bash。请在**一个新打开的终端**中按顺序运行这些命令。它们会共享 shell 变量和函数，因此中途不要切换终端。新终端没有专用的 `KUBECONFIG`，所以 `kubectl` 会把命令发送到你平时使用的集群。
- [ ] 可以访问互联网

我们没有在 macOS 或 Windows 上使用 Docker Desktop 运行本实验。

**预期输出中的值。** 每次运行时，时间、Pod 名称、IP 地址和容器 ID 都会不同。为保护用于验证的电脑信息，`boot_id` 会替换为 `11111111-2222-4333-8444-555555555555`。软件包版本之后也可能发生变化。

## 步骤 0：准备

创建一个包含一个控制平面节点和一个工作节点的集群。只有工作节点会被更改。

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/autostart-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
NODE_IMAGE=kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
WORKER=autostart-lab-worker
cat > "$LAB_DIR/kind.yaml" <<'EOF'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
EOF
kind create cluster --name autostart-lab --config "$LAB_DIR/kind.yaml" --image "$NODE_IMAGE" --wait 120s
kubectl wait --for=condition=Ready node --all --timeout=120s

# Run a command inside the worker node, never on your own computer.
node() { docker exec "$WORKER" "$@"; }

# Wait up to 60 seconds for a service in the worker node to become active.
wait_active() {
  for _ in $(seq 60); do
    node systemctl is-active --quiet "$1" 2>/dev/null && return 0
    sleep 1
  done
  echo "$1 is not active. Check: docker logs $WORKER" >&2
  return 1
}
```

当最后两行显示如下内容时，继续操作。

```text
node/autostart-lab-control-plane condition met
node/autostart-lab-worker condition met
```

## 步骤 1：从自动启动项追踪到对应文件

查看节点上最先运行的程序，以及计划稍后运行的内容。

```bash
node ps -p 1 -o pid,args
node realpath /sbin/init
node systemctl list-timers --all --no-pager
```

```text
    PID COMMAND
      1 /sbin/init
/usr/lib/systemd/systemd
NEXT                         LEFT LAST PASSED UNIT                         ACTIVATES
Sat 2026-12-26 09:32:25 UTC 14min -         - systemd-tmpfiles-clean.timer systemd-tmpfiles-clean.service

1 timers listed.
```

PID 1 是 `/sbin/init`，解析这个链接后可以看到实际文件是 systemd。到了计划时间，定时器 `systemd-tmpfiles-clean.timer` 会启动同名服务（`ACTIVATES`）。

接下来查看一个单元由哪些文件组成。

```bash
# Show which files a unit is made of: the unit file, its drop-ins, and the programs it starts.
parts() {
  node systemctl show "$1" -p FragmentPath -p DropInPaths --no-pager
  node systemctl show "$1" -p ExecStartPre -p ExecStart -p ExecStartPost --no-pager |
    sed -n 's/^\(Exec[A-Za-z]*\)=.*argv\[\]=\(.*\) ; ignore_errors=.*/\1: \2/p'
}
parts systemd-tmpfiles-clean.timer
echo ---
parts systemd-tmpfiles-clean.service
echo ---
parts kubelet.service
```

```text
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.timer
DropInPaths=
---
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.service
DropInPaths=
ExecStart: systemd-tmpfiles --clean
---
FragmentPath=/etc/systemd/system/kubelet.service
DropInPaths=/etc/systemd/system/kubelet.service.d/10-kubeadm.conf /etc/systemd/system/kubelet.service.d/11-kind.conf
ExecStartPre: /bin/sh -euc if [ -f /sys/fs/cgroup/cgroup.controllers ]; then /kind/bin/create-kubelet-cgroup-v2.sh; fi
ExecStartPre: /bin/sh -euc if [ ! -f /sys/fs/cgroup/cgroup.controllers ] && [ ! -d /sys/fs/cgroup/systemd/kubelet ]; then mkdir -p /sys/fs/cgroup/systemd/kubelet; fi
ExecStart: /usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS $KUBELET_KUBEADM_ARGS $KUBELET_EXTRA_ARGS
```

- `FragmentPath` 是 systemd 实际读取的单元文件。清理单元位于 `/usr/lib`，而 kubelet 单元位于 `/etc`。
- `DropInPaths` 列出添加到单元中的配置片段。kubelet 有两个。
- `Exec…` 行是它运行的命令。运行主程序之前，kubelet 单元还会通过 `/bin/sh` 运行另一个脚本。

如果某个程序没有写路径，例如 `systemd-tmpfiles`，请获取它的完整路径。然后查看 kubelet 的每条 `Exec…` 命令写在哪个文件中。

```bash
node sh -c 'command -v systemd-tmpfiles'
node systemctl cat kubelet.service --no-pager | grep -E '^# /|^Exec'
```

```text
/usr/bin/systemd-tmpfiles
# /etc/systemd/system/kubelet.service
ExecStart=/usr/bin/kubelet
# /etc/systemd/system/kubelet.service.d/10-kubeadm.conf
ExecStart=
ExecStart=/usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS $KUBELET_KUBEADM_ARGS $KUBELET_EXTRA_ARGS
# /etc/systemd/system/kubelet.service.d/11-kind.conf
ExecStartPre=/bin/sh -euc "if [ -f /sys/fs/cgroup/cgroup.controllers ]; then /kind/bin/create-kubelet-cgroup-v2.sh; fi"
ExecStartPre=/bin/sh -euc "if [ ! -f /sys/fs/cgroup/cgroup.controllers ] && [ ! -d /sys/fs/cgroup/systemd/kubelet ]; then mkdir -p /sys/fs/cgroup/systemd/kubelet; fi"
```

以 `#` 开头的行是文件路径。`10-kubeadm.conf` 用空的 `ExecStart=` 清除了单元文件中的命令，并写入了一个新命令；`11-kind.conf` 则添加了先运行的脚本。只读单元文件的话，这两点都无从得知。

## 步骤 2：是哪个软件包把它放在那里的？

kind 节点基于 Debian，因此要使用 `dpkg` 而不是 `rpm`。`-S` 可以查出某个路径归属的软件包。

```bash
node dpkg -S /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles
node dpkg -S /etc/systemd/system/kubelet.service
node dpkg -S /usr/bin/kubelet
```

```text
systemd: /usr/lib/systemd/system/systemd-tmpfiles-clean.service
systemd: /usr/bin/systemd-tmpfiles
dpkg-query: no path found matching pattern /etc/systemd/system/kubelet.service
dpkg-query: no path found matching pattern /usr/bin/kubelet
```

对于清理服务，配置文件和可执行文件都属于 `systemd` 软件包。**至于 kubelet，这两个文件都不在软件包记录中**。它仍然是此节点的核心程序，而且这很正常：kind 在构建镜像时复制了这些文件，而不是通过安装软件包来安装它们。“不属于任何软件包”并不意味着它有恶意，而是意味着**你必须在别处查询是谁把它放在那里的**。

### 查询前先解析路径

`dpkg -S` 有一个需要注意的问题。

```bash
node dpkg -S /bin/bash
node realpath /bin/bash
node dpkg -S /usr/bin/bash
```

```text
dpkg-query: no path found matching pattern /bin/bash
/usr/bin/bash
bash: /usr/bin/bash
```

这是同一个文件，但查询 `/bin/bash` 时却找不到。在这个发行版中，`/bin` 是指向 `/usr/bin` 的链接，而 dpkg 只会查找记录中保存的路径。**先用 `realpath` 获取实际路径**，再进行查询。

## 步骤 3：添加服务并重启

添加一个只记录时间的脚本，再添加两个调用它的服务。对 `lab-clock` 执行 `enable`，而对 `lab-manual` 只执行 `start`。

```bash
docker exec -i "$WORKER" sh -c 'cat > /usr/local/bin/lab-clock && chmod 755 /usr/local/bin/lab-clock' <<'EOF'
#!/bin/sh
# Harmless: append the time to a log file, then sleep.
echo "$(date -u +%FT%TZ) started by $1" >> /var/log/lab-clock.log
exec sleep infinity
EOF
for name in lab-clock lab-manual; do
  docker exec -i "$WORKER" sh -c "cat > /etc/systemd/system/$name.service" <<EOF
[Unit]
Description=Lab: record the start time ($name)

[Service]
ExecStart=/usr/local/bin/lab-clock $name

[Install]
WantedBy=multi-user.target
EOF
done
node systemctl daemon-reload
node systemctl enable --now lab-clock.service
node systemctl start lab-manual.service
node systemctl is-enabled lab-clock.service lab-manual.service
node ls -l /etc/systemd/system/multi-user.target.wants/
node cat /var/log/lab-clock.log
```

```text
Created symlink '/etc/systemd/system/multi-user.target.wants/lab-clock.service' → '/etc/systemd/system/lab-clock.service'.
enabled
disabled
total 0
lrwxrwxrwx. 1 root root 38 Aug 20 11:30 containerd.service -> /etc/systemd/system/containerd.service
lrwxrwxrwx. 1 root root 35 Aug 20 11:30 kubelet.service -> /etc/systemd/system/kubelet.service
lrwxrwxrwx. 1 root root 37 Dec 26 09:18 lab-clock.service -> /etc/systemd/system/lab-clock.service
lrwxrwxrwx. 1 root root 44 Aug 20 11:30 undo-mount-hacks.service -> /etc/systemd/system/undo-mount-hacks.service
2026-12-26T09:18:01Z started by lab-clock
2026-12-26T09:18:01Z started by lab-manual
```

现在两个服务都在运行，但只有 `lab-clock` 在 `multi-user.target.wants` 目录中有链接。`enable` 执行的就是创建这个链接的操作。

现在重启节点容器。

```bash
boot_info() {
  echo "PID 1 started: $(node ps -p 1 -o lstart=)"
  echo "boot_id:       $(node cat /proc/sys/kernel/random/boot_id)"
}
boot_info
docker restart "$WORKER"
wait_active lab-clock.service
boot_info
node systemctl is-active lab-clock.service lab-manual.service
node cat /var/log/lab-clock.log
```

```text
PID 1 started: Sat Dec 26 09:17:24 2026
boot_id:       11111111-2222-4333-8444-555555555555
autostart-lab-worker
PID 1 started: Sat Dec 26 09:18:02 2026
boot_id:       11111111-2222-4333-8444-555555555555
active
inactive
2026-12-26T09:18:01Z started by lab-clock
2026-12-26T09:18:01Z started by lab-manual
2026-12-26T09:18:03Z started by lab-clock
```

只有 `lab-clock` 再次运行。日志的第三行就是证据。`lab-manual` 的文件仍然存在，但没有链接来调用它，因此它处于 `inactive` 状态。

### 从正在运行的程序反向追踪

到目前为止，你已经知道服务名称。在实际操作中，你最先看到的可能是一个**不熟悉的程序**。假设进程列表显示 `sleep infinity`。是什么启动了它？把 PID 传给 `systemctl status`，它会告诉你这个进程属于哪个单元。

```bash
node ps -eo pid,ppid,lstart,args | grep -E 'PID|[s]leep infinity'
PID=$(node ps -eo pid,args | awk '/[s]leep infinity/ {print $1; exit}')
node systemctl status "$PID" --no-pager --lines=0
echo ---
node systemctl list-dependencies --reverse --no-pager lab-clock.service
echo ---
node systemctl cat lab-clock.service --no-pager
```

PID、内存等值每次运行时都会不同。

```text
    PID    PPID                  STARTED COMMAND
    131       1 Sat Dec 26 09:18:02 2026 sleep infinity
● lab-clock.service - Lab: record the start time (lab-clock)
     Loaded: loaded (/etc/systemd/system/lab-clock.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:18:03 UTC; 1s ago
 Invocation: c72a4e1131e94e2f85fb7200f21825f3
   Main PID: 131 (sleep)
      Tasks: 1 (limit: 22769)
     Memory: 176K (peak: 1.7M)
        CPU: 6ms
     CGroup: /system.slice/lab-clock.service
             └─131 sleep infinity
---
lab-clock.service
● └─multi-user.target
●   └─graphical.target
---
# /etc/systemd/system/lab-clock.service
[Unit]
Description=Lab: record the start time (lab-clock)

[Service]
ExecStart=/usr/local/bin/lab-clock lab-clock

[Install]
WantedBy=multi-user.target
```

1. 进程名是 `sleep`，但单元名是 `lab-clock.service`。脚本最后通过 `exec sleep` 替换了自身，因此仅凭进程名无法判断。
2. 调用此单元的是 `multi-user.target`，而调用它的是 `graphical.target`。在此节点上，`default.target` 是 `graphical.target`，所以两者都会在启动时激活。
3. 查看单元文件可以发现，实际的可执行文件是 `/usr/local/bin/lab-clock`。

你已经找到了配置文件和可执行文件。在步骤 4 中，你会查询这两个文件的来源。

### 重启容器并不等于重启服务器

在重启后立即查看的输出中，PID 1 的启动时间发生了变化，但 **`boot_id` 没有变化**。重启容器会让 systemd 从头运行，但内核并未重新启动。

| | 重启节点容器 | 重启服务器 |
|---|---|---|
| systemd（PID 1）读取单元并再次启动它们 | 是 | 是 |
| 固件、引导加载程序、内核、initramfs | 跳过 | 运行 |
| `boot_id` | 相同 | 新值 |

本实验只演示了第一行。在服务器上，你可以用 `boot_id` 判断某项内容是否在重启后再次运行过。在这里则无法这么做。

## 步骤 4：软件包检查能发现新增文件吗？

定义一个函数，针对每个文件查询两个问题：**哪个软件包把它放在这里，以及文件内容是否仍然相同？**

```bash
# Ask two questions about each file: which package put it here, and is the content still the same?
origin() {
  docker exec -i "$WORKER" bash -s -- "$@" <<'EOF'
for path in "$@"; do
  real=$(realpath "$path")
  if owner=$(dpkg -S "$real" 2>/dev/null); then
    package=${owner%%: *}
    if dpkg -V "$package" | grep -q "^..5.* $real\$"; then state=CHANGED; else state="no change found"; fi
    echo "$path -> package $package, $state"
  else
    echo "$path -> no package"
  fi
done
EOF
}
origin /etc/systemd/system/lab-clock.service /usr/local/bin/lab-clock
origin /etc/systemd/system/kubelet.service /usr/bin/kubelet
origin /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles
```

```text
/etc/systemd/system/lab-clock.service -> no package
/usr/local/bin/lab-clock -> no package
/etc/systemd/system/kubelet.service -> no package
/usr/bin/kubelet -> no package
/usr/lib/systemd/system/systemd-tmpfiles-clean.service -> package systemd, no change found
/usr/bin/systemd-tmpfiles -> package systemd, no change found
```

`lab-clock` 和 `kubelet` 的查询结果**完全相同**。你刚才添加了前者，而后者是镜像中自带的普通程序。软件包记录无法区分它们。

`dpkg -V` 会将每个已安装软件包中的文件与记录进行比较。你添加的服务会出现在检查结果中吗？

```bash
# "missing" lines are files this slim image left out on purpose, such as manuals.
node dpkg -V > "$LAB_DIR/verify.txt"
echo "exit code: $?"
grep -c '^missing' "$LAB_DIR/verify.txt"
grep -v '^missing' "$LAB_DIR/verify.txt"
grep -c lab-clock "$LAB_DIR/verify.txt"
```

```text
exit code: 0
5446
??5?????? c /etc/systemd/journald.conf
0
```

- 最后的 `0` 表示提及 `lab-clock` 的行数。**新添加的文件根本不会出现在检查结果中。**
- 5,446 行 `missing` 对应的是为了节省空间而从此镜像中省略的手册、翻译等类似文件。它们在此镜像中属于正常情况，所以后续步骤会将它们筛掉。在普通服务器上，`missing` 表示本应存在的文件已经不见了，因此应该调查，而不是筛掉这些结果。
- `journald.conf` 上的 `5` 表示其内容指纹与记录不同，`c` 表示该文件在软件包中被登记为配置文件。kind 在构建镜像时修改了它，因此这也属于正常情况。
- 虽然存在差异，**退出代码仍为 0**。不要在脚本中依赖 `dpkg -V` 的退出代码。

## 步骤 5：如果修改软件包文件会怎样？

现在反过来操作，修改由软件包安装的文件。在服务的单元文件中添加一条注释，在可执行文件末尾追加一个空行，并且只更改定时器文件的权限。这些操作都不会影响它们的运行方式。

```bash
node sh -c 'echo "# edited in the lab" >> /usr/lib/systemd/system/systemd-tmpfiles-clean.service'
node sh -c 'echo >> /usr/bin/systemd-tmpfiles'
node chmod 600 /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
node dpkg -V systemd | grep -v '^missing'
origin /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles \
  /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
```

```text
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
/usr/lib/systemd/system/systemd-tmpfiles-clean.service -> package systemd, CHANGED
/usr/bin/systemd-tmpfiles -> package systemd, CHANGED
/usr/lib/systemd/system/systemd-tmpfiles-clean.timer -> package systemd, no change found
```

内容发生变化的两个文件都出现在结果中。**权限发生变化的定时器却没有出现。**`?` 表示没有执行这项检查。dpkg 目前只会比较内容指纹（md5）。

### 不修改文件也能改变行为：扩展与覆盖

你可以不碰软件包文件就改变行为。在 `/etc` 中添加一个 drop-in，并将定时器单元复制到 `/etc`。

```bash
node mkdir /etc/systemd/system/systemd-tmpfiles-clean.service.d
docker exec -i "$WORKER" sh -c 'cat > /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf' <<'EOF'
[Service]
ExecStartPost=/bin/sh -c 'echo "$(date -u +%%FT%%TZ) started by drop-in" >> /var/log/lab-clock.log'
EOF
node cp /usr/lib/systemd/system/systemd-tmpfiles-clean.timer /etc/systemd/system/
node systemctl daemon-reload
parts systemd-tmpfiles-clean.timer
echo ---
parts systemd-tmpfiles-clean.service
echo ---
node systemctl start systemd-tmpfiles-clean.service
node tail -n 1 /var/log/lab-clock.log
node dpkg -V systemd | grep -v '^missing'
```

```text
FragmentPath=/etc/systemd/system/systemd-tmpfiles-clean.timer
DropInPaths=
---
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.service
DropInPaths=/etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
ExecStart: systemd-tmpfiles --clean
ExecStartPost: /bin/sh -c echo "$(date -u +%FT%TZ) started by drop-in" >> /var/log/lab-clock.log
---
2026-12-26T09:18:08Z started by drop-in
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
```

- 定时器的 `FragmentPath` 变成了 `/etc`。systemd 不再读取 `/usr/lib` 中的原始文件。
- 服务仍使用 `/usr/lib` 中的单元文件，但由 drop-in 添加的 `ExecStartPost` 确实运行了。
- `dpkg -V` 的输出**与之前相同**，因为这两个文件都是新添加的。

向 systemd 查询，这些更改就会显示出来。

```bash
node systemd-delta --no-pager --diff=false systemd/system | grep tmpfiles-clean
origin /etc/systemd/system/systemd-tmpfiles-clean.timer \
  /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf /bin/sh
```

```text
[OVERRIDDEN] /etc/systemd/system/systemd-tmpfiles-clean.timer → /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
[EXTENDED]   /usr/lib/systemd/system/systemd-tmpfiles-clean.service → /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
/etc/systemd/system/systemd-tmpfiles-clean.timer -> no package
/etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf -> no package
/bin/sh -> package dash, no change found
```

`[OVERRIDDEN]` 表示有文件被覆盖，`[EXTENDED]` 表示添加了配置片段。也要留意最后一行。drop-in 调用的第一个程序 `/bin/sh` 是 `dash` 软件包中的普通文件。**如果你只查询可执行文件，得到的结果就会是“没有问题**”。还必须检查配置文件，以及传递给 shell 的内容。

## 步骤 6：如果节点被替换会怎样？

启动一个 DaemonSet，并检查其中是否有 systemd。

```bash
kubectl apply -f - <<'EOF'
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: lab-agent
spec:
  selector:
    matchLabels: {app: lab-agent}
  template:
    metadata:
      labels: {app: lab-agent}
    spec:
      terminationGracePeriodSeconds: 1
      containers:
        - name: agent
          image: public.ecr.aws/docker/library/debian:trixie-slim
          command: ["sleep", "infinity"]
EOF
kubectl rollout status daemonset/lab-agent --timeout=120s
kubectl exec daemonset/lab-agent -- sh -c 'echo "PID 1: $(cat /proc/1/comm)"; command -v systemctl || echo "no systemctl"'
kubectl get pods -l app=lab-agent -o wide
```

预期输出到此结束。

```text
daemon set "lab-agent" successfully rolled out
PID 1: sleep
no systemctl
NAME              READY   STATUS    RESTARTS   AGE   IP           NODE                   NOMINATED NODE   READINESS GATES
lab-agent-zw6bw   1/1     Running   0          4s    10.244.1.2   autostart-lab-worker   <none>           <none>
```

这个容器中的 PID 1 是 `sleep`，而不是 systemd。你在节点上使用的方法无法告诉你是谁启动了这个 Pod。启动它的配置不是节点上的文件，而是集群中的 DaemonSet。

现在丢弃工作节点，从同一个镜像创建一个新节点，并将它加入集群。在真实集群中，节点组或自动扩缩器会执行这个操作。`docker run` 选项参照 kind 创建节点时使用的选项。这不是 kind 的官方功能，因此不一定适用于其他版本。

```bash
kubectl delete node "$WORKER"
docker rm -f -v "$WORKER"

WORKER=autostart-lab-worker2
docker run -d --name "$WORKER" --hostname "$WORKER" \
  --label io.x-k8s.kind.cluster=autostart-lab --label io.x-k8s.kind.role=worker \
  --privileged --security-opt seccomp=unconfined --security-opt apparmor=unconfined \
  --cgroupns=private --network kind --tmpfs /tmp --tmpfs /run --volume /var \
  --volume /lib/modules:/lib/modules:ro "$NODE_IMAGE"
wait_active containerd.service

JOIN=$(docker exec autostart-lab-control-plane kubeadm token create --print-join-command)
node $JOIN --ignore-preflight-errors=all > "$LAB_DIR/join.log" 2>&1
kubectl wait --for=create "node/$WORKER" --timeout=60s
kubectl wait --for=condition=Ready "node/$WORKER" --timeout=120s
kubectl rollout status daemonset/lab-agent --timeout=120s
```

请在预期输出中检查以下几行。

```text
node/autostart-lab-worker2 condition met
node/autostart-lab-worker2 condition met
daemon set "lab-agent" successfully rolled out
```

查看新节点上的内容。

```bash
kubectl get pods -l app=lab-agent -o wide --field-selector "spec.nodeName=$WORKER"
node ls /etc/systemd/system/lab-clock.service /usr/local/bin/lab-clock
node systemctl is-active kubelet.service
```

```text
NAME              READY   STATUS    RESTARTS   AGE   IP           NODE                    NOMINATED NODE   READINESS GATES
lab-agent-z9d5r   1/1     Running   0          4s    10.244.2.2   autostart-lab-worker2   <none>           <none>
ls: cannot access '/etc/systemd/system/lab-clock.service': No such file or directory
ls: cannot access '/usr/local/bin/lab-clock': No such file or directory
active
```

| | 新节点上的情况 | 原因 |
|---|---|---|
| `lab-clock` | 已消失 | 它只存在于旧节点的磁盘上 |
| `kubelet` | 存在 | 它属于节点镜像的一部分 |
| `lab-agent` Pod | 再次运行 | 集群中保存的 DaemonSet 也会让它在新节点上创建 |

**节点被替换后能够恢复的，是配置保存在节点之外的内容。**

## 步骤 7：对 rpm 提出同样的问题

在使用 rpm 的服务器（例如 Amazon Linux 2023）上，命令和结果会略有不同。检查软件包并不需要 systemd，因此这次使用一个**没有特权的**普通容器。安装包含 cron 的 `cronie` 软件包，然后进行查询。

```bash
docker run -d --name autostart-lab-rpm public.ecr.aws/amazonlinux/amazonlinux:2023 sleep infinity
rpm_box() { docker exec autostart-lab-rpm "$@"; }
rpm_box dnf -q -y install cronie > "$LAB_DIR/dnf.log" 2>&1
UNIT=/usr/lib/systemd/system/crond.service
rpm_box rpm -qf "$UNIT" /usr/sbin/crond /bin/bash
rpm_box rpm -V cronie
echo "exit code: $?"
```

容器 ID 之后的预期输出如下。

```text
cronie-1.5.7-1.amzn2023.0.2.aarch64
cronie-1.5.7-1.amzn2023.0.2.aarch64
bash-5.2.15-1.amzn2023.0.2.aarch64
exit code: 0
```

rpm 对这三个路径都给出了结果，包括 `/bin/bash`。没有问题时，`rpm -V` 不会打印任何内容。

更改单元文件的内容，只更改可执行文件的权限，并添加一个新单元。

```bash
rpm_box sh -c "echo '# edited in the lab' >> $UNIT"
rpm_box chmod 600 /usr/sbin/crond
rpm_box sh -c 'echo "# added in the lab" > /usr/lib/systemd/system/lab-clock.service'
rpm_box rpm -V cronie
echo "exit code: $?"
rpm_box rpm -qf /usr/lib/systemd/system/lab-clock.service
```

```text
S.5....T.    /lib/systemd/system/crond.service
.M.......    /usr/sbin/crond
exit code: 1
file /usr/lib/systemd/system/lab-clock.service is not owned by any package
```

你编辑的是 `/usr/lib/systemd/system/crond.service`，但输出却显示 `/lib/systemd/system/crond.service`。`rpm -V` 打印的是**软件包中记录的路径**，而这里的 `/lib` 是指向 `/usr/lib` 的链接。按路径查找输出时，请先解析两边的链接，再进行比较。

| | dpkg（步骤 4 和 5） | rpm（步骤 7） |
|---|---|---|
| 新添加的文件 | 不在检查结果中 | 不在检查结果中 |
| 内容发生变化的文件 | 标记为 `5` | 标记为 `S`（大小）、`5`（指纹）、`T`（时间） |
| 仅权限发生变化的文件 | 不显示 | 标记为 `M` |
| 存在差异时的退出代码 | 0 | 1 |
| 查询文件所属软件包 | `dpkg -S`，需先解析路径 | `rpm -qf` |

第一行对这两种工具来说是一样的。**`-V` 无法找出记录中不存在的文件。你必须逐个查询文件的所有者。**

## 步骤 8：cron 和用户单元（可选）

到目前为止，每个条目都是系统单元。现在创建两个只查看单元列表就会漏掉的条目。kind 节点没有 cron，而且它的登录管理器（`systemd-logind`）没有运行，因此请在步骤 6 中创建的新节点上安装并启动它们。

首先处理 cron。添加一个每分钟运行一次 `sleep 45` 的作业，然后查询该进程所属的单元。

```bash
node sh -c 'apt-get -qq update && DEBIAN_FRONTEND=noninteractive apt-get -qq install -y --no-install-recommends cron libpam-systemd' > "$LAB_DIR/apt.log" 2>&1
node systemctl start cron.service systemd-logind.service
echo '* * * * * root exec sleep 45' | docker exec -i "$WORKER" sh -c 'cat > /etc/cron.d/lab-cron'
# cron runs this job at the start of every minute, so wait up to 90 seconds.
for _ in $(seq 90); do PID=$(node pgrep -xf 'sleep 45') && break; sleep 1; done
node systemctl status "$PID" --no-pager --lines=0
echo ---
node dpkg -S /usr/sbin/cron
node dpkg -S /etc/cron.d/lab-cron
```

```text
● cron.service - Regular background program processing daemon
     Loaded: loaded (/usr/lib/systemd/system/cron.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:19:00 UTC; 1min 1s ago
 Invocation: 4128ded07a974543acf079aa30af30cd
       Docs: man:cron(8)
   Main PID: 1064 (cron)
      Tasks: 3 (limit: 22769)
     Memory: 1M (peak: 1.7M)
        CPU: 12ms
     CGroup: /system.slice/cron.service
             ├─1064 /usr/sbin/cron -f
             ├─1424 /usr/sbin/CRON -f
             └─1426 sleep 45
---
cron: /usr/sbin/cron
dpkg-query: no path found matching pattern /etc/cron.d/lab-cron
```

这个单元是 `cron.service`，它是 `cron` 软件包中的普通程序。但 `sleep 45` 写在**不属于任何软件包的 `/etc/cron.d/lab-cron` 文件中**。如果只查到单元为止，就找不到这个作业。

接下来创建一个属于普通用户的单元。创建 `labuser`，并在其主目录中放置一个单元及其启用链接。这里手动完成了 `systemctl --user enable` 的操作。然后启用 linger。

```bash
node useradd -m labuser
node mkdir -p /home/labuser/.config/systemd/user/default.target.wants
docker exec -i "$WORKER" sh -c 'cat > /home/labuser/.config/systemd/user/lab-user.service' <<'EOF'
[Unit]
Description=Lab: a user service

[Service]
ExecStart=/usr/bin/sleep infinity

[Install]
WantedBy=default.target
EOF
node ln -s ../lab-user.service /home/labuser/.config/systemd/user/default.target.wants/
echo "linger off: $(node pgrep -u labuser -xf '/usr/bin/sleep infinity' || echo 'not running')"
node loginctl enable-linger labuser
for _ in $(seq 30); do PID=$(node pgrep -u labuser -xf '/usr/bin/sleep infinity') && break; sleep 1; done
echo "linger on:  running, PID $PID"
node loginctl list-users --no-pager
echo ---
node systemctl status "$PID" --no-pager --lines=0
echo ---
node systemctl list-unit-files --no-pager 'lab-*'
node ls /var/lib/systemd/linger
node find /home -path '*/systemd/user/*' -name '*.service'
```

```text
linger off: not running
linger on:  running, PID 1506
 UID USER    LINGER STATE
1000 labuser yes    lingering

1 users listed.
---
● user@1000.service - User Manager for UID 1000
     Loaded: loaded (/usr/lib/systemd/system/user@.service; static)
    Drop-In: /usr/lib/systemd/system/user@.service.d
             └─10-login-barrier.conf
     Active: active (running) since Sat 2026-12-26 09:20:02 UTC; 1s ago
 Invocation: dd3e90297176417696158c6bb4ebbedc
       Docs: man:user@.service(5)
   Main PID: 1493 (systemd)
     Status: "Ready."
      Tasks: 3
     Memory: 4.5M (peak: 8.5M)
        CPU: 43ms
     CGroup: /user.slice/user-1000.slice/user@1000.service
             ├─app.slice
             │ └─lab-user.service
             │   └─1506 /usr/bin/sleep infinity
             └─init.scope
               ├─1493 /usr/lib/systemd/systemd --user
               └─1495 "(sd-pam)"
---
UNIT FILE STATE PRESET

0 unit files listed.
labuser
/home/labuser/.config/systemd/user/default.target.wants/lab-user.service
/home/labuser/.config/systemd/user/lab-user.service
```

- 启用 linger 后，服务会在**没有登录的情况下**启动。`STATE` 下的 `lingering` 表示该用户没有登录会话，linger 是其存在的唯一原因。启用 linger 会立即启动该用户的 systemd，并且从下一次启动开始，它会随系统启动。
- `systemctl status` 只会追踪到 `user@1000.service`。`lab-user.service` 显示在其下方的 `CGroup` 中。
- 你以 root 身份查询，但仍然得到 **0** 个 `lab-*` 单元。其他用户的单元不在系统单元列表中。你可以像最后两条命令那样查看 linger 目录和各用户的主目录来找到它们。

## 清理

只删除本实验创建的集群、容器和文件。你添加的节点带有 kind 的标签，因此会随集群一起删除。

```bash
kind delete cluster --name autostart-lab
docker rm -f -v autostart-lab-rpm
rm -f -- "${LAB_DIR:?}"/{kubeconfig,kind.yaml,verify.txt,join.log,dnf.log,apt.log}
rmdir -- "${LAB_DIR:?}"
unset KUBECONFIG LAB_DIR NODE_IMAGE WORKER PID JOIN UNIT
unset -f node wait_active parts boot_info origin rpm_box
docker ps -a --filter name=autostart-lab --format '{{.Names}}'
```

```text
Deleting cluster "autostart-lab" ...
Deleted nodes: ["autostart-lab-worker2" "autostart-lab-control-plane"]
autostart-lab-rpm
```

最后的 `docker ps` 会打印**仍然存在**的实验容器名称，因此清理成功时不会增加任何输出。你可以关闭这个终端。kind 节点、Debian 和 Amazon Linux 镜像，以及 `kind` Docker 网络都没有被删除，因为其他工作可能还会用到它们。如果不需要这些镜像，请用 `docker image ls` 查看并自行删除。

## 总结实验结果

根据你的实验结果填写空白处。

| 文件 | 所属软件包 | `dpkg -V` 会显示吗？ | 重启后会运行吗？ |
|---|---|---|---|
| `kubelet.service` 和 `/usr/bin/kubelet` | | | |
| `lab-clock.service` 和它的脚本 | | | |
| `lab-manual.service` | | | |
| 添加了注释的 `systemd-tmpfiles-clean.service` | | |（由定时器调用） |
| drop-in `lab.conf` | | |（服务运行时） |

<details>
<summary>显示示例答案</summary>

| 文件 | 所属软件包 | `dpkg -V` 会显示吗？ | 重启后会运行吗？ |
|---|---|---|---|
| `kubelet.service` 和 `/usr/bin/kubelet` | 无（来自 kind 镜像） | 否 | 是 |
| `lab-clock.service` 和它的脚本 | 无（由你添加） | 否 | 是 |
| `lab-manual.service` | 无（由你添加） | 否 | 否 |
| 添加了注释的 `systemd-tmpfiles-clean.service` | `systemd` | 是 |（由定时器调用） |
| drop-in `lab.conf` | 无（由你添加） | 否 |（服务运行时） |

</details>

## 验证范围

2026 年 12 月 26 日，我们提取了本文档中的 22 个 `bash` 代码块，在上述环境中从头到尾原样运行，并复制了输出。唯一替换的值是 `boot_id`。我们没有在 x86_64、macOS 或 Windows 上运行本实验。

步骤 8 只展示了启用 linger 的时刻。[博客文章中的测量结果](https://blog.atomai.click/unpackaged-autostart-services/#survive)（韩文）涵盖了服务器上的实际重启、登录和注销情况。

## 后续步骤

- [systemd 自动启动与文件来源原理测验](../../quizzes/basics/07-systemd-autostart-file-origin-quiz.md)
- 如需检查自己服务器的脚本，以及删除未知条目之前应采取的措施，请参阅博客文章中的[检查方法](https://blog.atomai.click/unpackaged-autostart-services/#check)和[处理顺序](https://blog.atomai.click/unpackaged-autostart-services/#found)（韩文）。
