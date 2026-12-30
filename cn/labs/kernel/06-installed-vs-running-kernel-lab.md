# 已安装的内核与正在运行的内核实验

> **难度**：初级（可选部分为中级）
> **预计时间**：必做部分 15 分钟，可选部分 20 分钟（大多在等待）
> **验证环境**：Docker Engine 25.0.16、kind v0.33.0 (Kubernetes v1.37.0)、kubectl v1.36.2、Linux arm64
> **最后更新**：2026 年 12 月 25 日

## 学习目标

- 替换正在运行的程序文件，并通过 `/proc/<PID>/exe` 看到旧进程没有变化。
- 使用 `uname -r` 和 `boot_id` 确认使用不同镜像的容器和 Pod 共享节点正在运行的内核。
- 确认部署新镜像后，节点的 `kernelVersion` 仍与之前相同。
- （可选）在一次性 VM 中比较内核更新前、更新后以及重启后的状态。

[已安装的内核与正在运行的内核原理](../../kernel/06-installed-vs-running-kernel.md)解释了每个结果背后的原因。

## 本实验不会更改的内容

本实验不会更改你电脑上的内核、软件包或启动配置，也不会重启电脑。内核更新只会在容器内部运行的 VM 中进行。你平时使用的 `~/.kube/config` 也不会受到影响。

## 前提条件

- [ ] Docker 正在运行，已安装 [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0 和 kubectl v1.36 或更高版本
- [ ] bash。请在**新打开的同一个终端**中按顺序运行这些命令。它们共用 shell 变量和函数，因此中途不要切换终端。新终端没有专用的 `KUBECONFIG`，所以 `kubectl` 会把命令发送到你平时使用的集群。
- [ ] 可以访问互联网
- [ ] 可选部分还需要 6 GB 可用磁盘空间和 3 GB 可用内存。

::: tip macOS 和 Windows 上的 Docker Desktop
Docker Desktop [在 Linux VM 内运行容器](https://docs.docker.com/desktop/features/vmm/)。因此，容器显示的内核是**该 VM 的 Linux 内核**，而不是 macOS 或 Windows 的内核。本文提到“主机的内核”时，请将其理解为该 VM 的内核。我们没有在 macOS 或 Windows 上运行本实验。
:::

**预期输出中的值**。在步骤 2 到 6 中，主机的内核版本替换为 `6.12.0-example`，boot ID 替换为 `11111111-2222-4333-8444-555555555555`。这样可以保护用于验证的电脑上的实际值，同时相同的值都替换成相同的示例。你的屏幕上会显示不同的值。**请比较它们是否相同**，而不是比较值本身。

## 步骤 0：准备

创建专用目录和 kubeconfig，然后启动一个小型集群。

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/kernel-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
DEBIAN=public.ecr.aws/docker/library/debian:trixie-slim
ALPINE=public.ecr.aws/docker/library/alpine:3.22
kind create cluster --name kernel-lab --wait 120s \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
kubectl get nodes
```

这是最后一条命令的预期输出。看到 `Ready` 后再继续。

```text
NAME                       STATUS   ROLES           AGE   VERSION
kernel-lab-control-plane   Ready    control-plane   21s   v1.37.0
```

## 步骤 1：替换正在运行的程序文件

先不看内核，针对普通程序提出同样的问题。**如果用新文件替换一个文件，已经在运行的程序也会随之改变吗？**

练习程序是 `sleep` 的副本。为了区分不同版本，我们在文件末尾追加 `v1`。这些额外文本不会影响程序运行。

```bash
docker run -d --name kernel-lab-app "$DEBIAN" sleep infinity
in_app() { docker exec kernel-lab-app sh -c "$1"; }

in_app 'mkdir /lab && cp /bin/sleep /lab/app && echo v1 >> /lab/app'
docker exec -d kernel-lab-app /lab/app infinity
sleep 1

# Compare the file on disk with the file the running process was started from.
show_app() {
  in_app 'pid=$(pidof app)
    echo "disk:    $(tail -c 3 /lab/app)  inode=$(stat -c %i /lab/app)"
    echo "process: $(tail -c 3 /proc/$pid/exe)  inode=$(stat -L -c %i /proc/$pid/exe)  pid=$pid"
    echo "exe ->   $(readlink /proc/$pid/exe)"'
}
show_app
```

以下是预期输出的最后部分。每次运行时，inode 和 PID 都会不同。

```text
disk:    v1  inode=59758327
process: v1  inode=59758327  pid=15
exe ->   /lab/app
```

`/proc/<PID>/exe` 指向进程正在执行的文件。此时它与磁盘上的文件具有相同的 inode。

现在，像软件包管理器那样替换文件：先单独写入一个新文件，再将它重命名到原位置。

```bash
in_app 'cp /bin/sleep /lab/app.new && echo v2 >> /lab/app.new && mv /lab/app.new /lab/app'
show_app
```

```text
disk:    v2  inode=59758328
process: v1  inode=59758327  pid=15
exe ->   /lab/app (deleted)
```

磁盘上的内容是 `v2`，而进程中的内容是 `v1`。PID 没有改变，因此这是同一个进程。`(deleted)` 表示进程正在执行的文件的**名称**已从磁盘上消失。进程仍持有该文件，所以仍然可以读取其中的内容。

重启程序。

```bash
in_app 'kill $(pidof app)'
docker exec -d kernel-lab-app /lab/app infinity
sleep 1
show_app
```

```text
disk:    v2  inode=59758328
process: v2  inode=59758328  pid=60
exe ->   /lab/app
```

新进程重新打开了该路径，并以 `v2` 启动。与内核一样，**更改文件和更改正在运行的内容是两个独立的操作**。区别在于，重启内核的方式是重启系统。

## 步骤 2：使用不同镜像的容器中的内核

Debian 容器已在步骤 1 中启动。再启动一个 Alpine 容器，然后向这两个容器询问相同的三个问题。

```bash
docker run -d --name kernel-lab-alpine "$ALPINE" sleep infinity
ask='grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
for c in kernel-lab-app kernel-lab-alpine; do
  echo "== $c"
  docker exec "$c" sh -c "$ask"
done
```

以下是预期输出的末尾部分。

```text
== kernel-lab-app
PRETTY_NAME="Debian GNU/Linux 13 (trixie)"
6.12.0-example
11111111-2222-4333-8444-555555555555
== kernel-lab-alpine
PRETTY_NAME="Alpine Linux v3.22"
6.12.0-example
11111111-2222-4333-8444-555555555555
```

发行版名称不同，但内核版本和 boot ID 相同。`boot_id` 是一个启动后不会改变的随机值，因此值相同意味着它们使用的是**同一次启动所运行的同一个内核**。

这些镜像里甚至包含内核文件吗？

```bash
for c in kernel-lab-app kernel-lab-alpine; do
  echo "$c: $(docker exec "$c" sh -c 'ls /boot 2>/dev/null | wc -l') files in /boot"
done
```

```text
kernel-lab-app: 0 files in /boot
kernel-lab-alpine: 0 files in /boot
```

两个镜像中的 `/boot` 都是空的。`uname -r` 仍然能给出结果，因为它不会查找文件，而是直接询问正在运行的内核。

## 步骤 3：Pod 中的节点 `kernelVersion` 和 `uname -r`

启动一个 Pod，并将两处获取的值并排列出。

```bash
kubectl create deployment web --image="$ALPINE" -- sleep infinity
kubectl rollout status deployment/web --timeout=120s

show_kernels() {
  echo "node API: $(kubectl get nodes -o jsonpath='{.items[0].status.nodeInfo.kernelVersion}  {.items[0].status.nodeInfo.bootID}')"
  echo "node OS:  $(kubectl get nodes -o jsonpath='{.items[0].status.nodeInfo.osImage}')"
  echo "in Pod:   $(kubectl exec deploy/web -- sh -c 'echo "$(uname -r)  $(cat /proc/sys/kernel/random/boot_id)"')"
  echo "Pod OS:   $(kubectl exec deploy/web -- sh -c '. /etc/os-release; echo "$PRETTY_NAME"')"
}
show_kernels
```

```text
node API: 6.12.0-example  11111111-2222-4333-8444-555555555555
node OS:  Debian GNU/Linux 13 (trixie)
in Pod:   6.12.0-example  11111111-2222-4333-8444-555555555555
Pod OS:   Alpine Linux v3.22
```

`node API` 是 kubelet 报告的值，`in Pod` 是我们直接在 Pod 内部查询的值。内核版本和 boot ID 相同，并且也与步骤 2 中两个容器的值相符。kind 节点是一个 Docker 容器，所以节点和 Pod 最终使用的是同一个内核。在节点是真实服务器的集群中，每个节点都有自己的内核。

`node OS` 是从节点镜像中的 `/etc/os-release` 读取的发行版名称。**它不是内核的名称。**

## 步骤 4：部署新镜像

将应用的镜像从 Alpine 更改为 Debian 并进行滚动更新。旧 Pod 终止期间会暂停约 30 秒。

```bash
kubectl set image deployment/web alpine="$DEBIAN"
kubectl rollout status deployment/web --timeout=120s
kubectl wait --for=delete pod --timeout=90s \
  -l "app=web,pod-template-hash=$(kubectl get rs -l app=web -o jsonpath='{.items[?(@.spec.replicas==0)].metadata.labels.pod-template-hash}')"
show_kernels
```

以下是预期输出的末尾部分。

```text
node API: 6.12.0-example  11111111-2222-4333-8444-555555555555
node OS:  Debian GNU/Linux 13 (trixie)
in Pod:   6.12.0-example  11111111-2222-4333-8444-555555555555
Pod OS:   Debian GNU/Linux 13 (trixie)
```

只有 `Pod OS` 发生了变化。节点的内核版本和 boot ID 与之前相同。无论镜像有多新，内核都不会改变，**除非你重启或替换节点**。

必做部分到此结束。如果你要跳过可选部分，请前往[清理](#clean-up)。

## 可选：在一次性 VM 中更新内核

到目前为止，你看到的是内核**没有**改变。现在，我们在容器内部运行的 VM 中真正更新内核，而不是在你的电脑上更新。

```text
Your computer (or the Docker Desktop VM)
└─ container kernel-lab-vm      ← shares the host's kernel
   └─ QEMU
      └─ Amazon Linux 2023 VM   ← boots its own kernel; only this is updated and rebooted
```

QEMU 通过软件模拟 CPU，因此不需要 KVM 之类的虚拟化功能，但它**运行很慢**。下载内容包括一个约 2 GB 的 VM 镜像和一些 Debian 软件包。每个步骤都列出了在用于验证的电脑上花费的时间（16 个 vCPU）。

为便于比较，这台 VM 启动时使用的是**缺少某项安全修复的旧内核**。容器外部无法访问任何端口。请勿在其中存放机密或其他工作内容，完成后请将其删除。

### 步骤 5：准备 VM

创建用于启动 VM 和容器镜像的脚本。你不需要理解每一行的含义。这些脚本会创建登录密钥，并从下载的磁盘镜像启动 VM。

```bash
mkdir "$LAB_DIR/vm"
cat > "$LAB_DIR/vm/get-image" <<'EOF'
#!/bin/sh
# Download the Amazon Linux 2023 VM image for this CPU and verify its checksum.
set -eu
cd /vm
base=https://cdn.amazonlinux.com/al2023/os-images/2023.12.20261217.0
case $(uname -m) in
  aarch64) dir=kvm-arm64 arch=arm64 sum=df90d03b8a05c7373d50e69c4055094b88f0a6e1048e88f18e6862a969ce3042 ;;
  x86_64)  dir=kvm arch=x86_64 sum=e44b6391f224d7bf1fe03193a73ac3c913bbab127942edb2b3944b040e341762 ;;
esac
curl -fsS --retry 3 -o disk.qcow2 "$base/$dir/al2023-kvm-2023.12.20261217.0-kernel-6.1-$arch.xfs.gpt.qcow2"
echo "$sum  disk.qcow2" | sha256sum -c -
EOF
cat > "$LAB_DIR/vm/start-vm" <<'EOF'
#!/bin/sh
# Create a login key, hand it to the VM through cloud-init, then boot the VM.
set -eu
cd /vm
ssh-keygen -q -t ed25519 -N '' -f key
echo 'local-hostname: kernel-lab' > meta-data
cat > user-data <<CLOUD
#cloud-config
users:
  - name: ec2-user
    sudo: ALL=(ALL) NOPASSWD:ALL
    ssh_authorized_keys: ["$(cat key.pub)"]
CLOUD
genisoimage -quiet -output seed.iso -volid cidata -joliet -rock user-data meta-data
case $(uname -m) in
  aarch64)
    cp /usr/share/AAVMF/AAVMF_VARS.fd vars.fd
    set -- qemu-system-aarch64 -machine virt -cpu max,pauth-impdef=on \
      -drive if=pflash,format=raw,readonly=on,file=/usr/share/AAVMF/AAVMF_CODE.no-secboot.fd \
      -drive if=pflash,format=raw,file=vars.fd ;;
  x86_64)
    set -- qemu-system-x86_64 -machine q35 -cpu max ;;
esac
exec "$@" -accel tcg,thread=multi -smp 4 -m 2048 -display none -serial file:console.log \
  -device virtio-rng-pci \
  -drive if=virtio,format=qcow2,file=disk.qcow2 \
  -drive if=virtio,format=raw,readonly=on,file=seed.iso \
  -nic user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:2222-:22
EOF
cat > "$LAB_DIR/vm/in-vm" <<'EOF'
#!/bin/sh
# Run one command inside the VM over SSH.
exec ssh -q -i /vm/key -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
  -o ConnectTimeout=5 -o ServerAliveInterval=30 ec2-user@127.0.0.1 "$@"
EOF
cat > "$LAB_DIR/vm/Dockerfile" <<'EOF'
FROM public.ecr.aws/docker/library/debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl genisoimage openssh-client qemu-efi-aarch64 \
      qemu-system-arm qemu-system-x86 && rm -rf /var/lib/apt/lists/* && mkdir /vm
COPY --chmod=755 get-image start-vm in-vm /usr/local/bin/
CMD ["sleep", "infinity"]
EOF
docker build -q -t kernel-lab-vm "$LAB_DIR/vm"
docker run -d --name kernel-lab-vm kernel-lab-vm
docker exec kernel-lab-vm get-image
```

最后一条命令在下载 2 GB 内容期间不会打印任何内容。下载完成后，你会看到如下内容。

```text
disk.qcow2: OK
```

启动 VM 并等待其可以登录。验证时大约等待了一分钟。

```bash
vm() { docker exec kernel-lab-vm in-vm "$@"; }

# Wait until the VM answers with a boot_id different from the one given.
wait_boot() {
  local start=$SECONDS id
  while [ $((SECONDS - start)) -lt 900 ]; do
    if id=$(vm cat /proc/sys/kernel/random/boot_id) && [ -n "$id" ] && [ "$id" != "$1" ]; then
      echo "VM is up after $((SECONDS - start))s"
      return 0
    fi
    sleep 3
  done
  echo "VM did not answer: docker exec kernel-lab-vm tail /vm/console.log" >&2
  return 1
}

docker exec -d kernel-lab-vm start-vm
wait_boot none
```

```text
VM is up after 65s
```

### 步骤 6：更新前、更新后以及重启后

定义一个函数，一次查询四项内容。

```bash
show_vm() {
  vm 'echo "installed: $(rpm -q kernel | xargs)"
    echo "next boot: $(sudo grubby --default-kernel)"
    echo "running:   $(uname -r)"
    echo "boot_id:   $(cat /proc/sys/kernel/random/boot_id)"'
}
show_vm
```

这是**更新前**的状态。从这一步开始，值来自 VM 内部，因此会原样显示。若使用 x86_64，你会看到 `x86_64`，而不是 `aarch64`。

```text
installed: kernel-6.1.193-244.421.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.421.amzn2023.aarch64
running:   6.1.193-244.421.amzn2023.aarch64
boot_id:   98da5df1-0b4c-4bcf-b47f-d6460119a8c4
```

向承载 VM 的容器询问同样的问题。

```bash
docker exec kernel-lab-vm uname -r
```

```text
6.12.0-example
```

容器显示的是主机的内核，而 VM 显示的是它自行启动的内核。拥有独立内核的边界是 VM，而不是容器。

现在更新内核。该命令指定了包含新内核的仓库版本。**由于模拟运行需要 10 到 15 分钟，而且输出可能每次停顿几分钟**。请等待命令提示符重新出现。如果在安装过程中重启，新的内核可能无法启动。

```bash
vm sudo dnf upgrade -y --releasever=2023.12.20261219 kernel
echo "dnf exit code: $?"
```

验证过程中也出现了 `depmod: WARNING`、`dracut[E]` 和 `efivar` 相关行，但没有阻止 VM 启动。以下是预期输出的最后部分。请确认显示 `dnf exit code: 0`。

```text
Installed:
  kernel-1:6.1.193-244.422.amzn2023.aarch64
  kernel-modules-extra-1:6.1.193-244.422.amzn2023.aarch64

Complete!
dnf exit code: 0
```

```bash
show_vm
vm 'ls /boot | grep -E "^(vmlinuz|initramfs)"'
```

这是**更新后、重启前**的状态。

```text
installed: kernel-6.1.193-244.421.amzn2023.aarch64 kernel-6.1.193-244.422.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.422.amzn2023.aarch64
running:   6.1.193-244.421.amzn2023.aarch64
boot_id:   98da5df1-0b4c-4bcf-b47f-d6460119a8c4
initramfs-6.1.193-244.421.amzn2023.aarch64.img
initramfs-6.1.193-244.422.amzn2023.aarch64.img
vmlinuz-6.1.193-244.421.amzn2023.aarch64
vmlinuz-6.1.193-244.422.amzn2023.aarch64
```

`installed` 中新增了内核，`next boot` 也指向了它。`running` 和 `boot_id` **没有改变**。旧内核的文件也没有被删除。

重启 VM。这是 VM，不是你的电脑。`Connection to 127.0.0.1 closed by remote host.` 表示 VM 关闭时连接断开了，因此请继续等待。

```bash
old_boot=$(vm cat /proc/sys/kernel/random/boot_id)
vm sudo systemctl reboot
wait_boot "$old_boot"
show_vm
```

这是**重启后**的状态。与首次启动一样，这需要大约一分钟。

```text
Connection to 127.0.0.1 closed by remote host.
VM is up after 64s
installed: kernel-6.1.193-244.421.amzn2023.aarch64 kernel-6.1.193-244.422.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.422.amzn2023.aarch64
running:   6.1.193-244.422.amzn2023.aarch64
boot_id:   411eabd2-5bf8-459f-b8ba-94e3f7eaa9ab
```

`installed` 和 `next boot` 没有改变，而这次 `running` 和 `boot_id` 发生了变化。

### 步骤 7：重启后仍可能运行旧内核

重启会启动**设为默认的内核**，而不是“最新的内核”。将默认内核设回旧内核并查看结果。

```bash
vm 'sudo grubby --set-default "$(ls /boot/vmlinuz-* | sort -V | head -1)"'
old_boot=$(vm cat /proc/sys/kernel/random/boot_id)
vm sudo systemctl reboot
wait_boot "$old_boot"
show_vm
```

```text
The default is /boot/loader/entries/ff23b237199c46668611c02a42c44b29-6.1.193-244.421.amzn2023.aarch64.conf with index 0 and kernel /boot/vmlinuz-6.1.193-244.421.amzn2023.aarch64
Connection to 127.0.0.1 closed by remote host.
VM is up after 63s
installed: kernel-6.1.193-244.421.amzn2023.aarch64 kernel-6.1.193-244.422.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.421.amzn2023.aarch64
running:   6.1.193-244.421.amzn2023.aarch64
boot_id:   ce24912c-c04b-4bd8-a86a-be5b57473157
```

`boot_id` 再次改变，因此确实发生了重启。新内核也已安装，但当前运行的仍然是旧内核。这就是为什么重启后要再次检查 `uname -r`。

## 清理

只删除本实验创建的内容。即使跳过了可选部分，也请照原样运行。缺少的项目会自动跳过。

```bash
kind delete cluster --name kernel-lab
for c in kernel-lab-app kernel-lab-alpine kernel-lab-vm; do
  docker rm -f "$c" 2>/dev/null
done
docker image rm kernel-lab-vm 2>/dev/null
rm -f -- "${LAB_DIR:?}"/kubeconfig "${LAB_DIR:?}"/vm/{get-image,start-vm,in-vm,Dockerfile}
[ ! -d "${LAB_DIR:?}/vm" ] || rmdir -- "${LAB_DIR:?}/vm"
rmdir -- "${LAB_DIR:?}"
unset KUBECONFIG LAB_DIR
docker ps -a --filter name=kernel-lab --format '{{.Names}}'
```

如果还完成了可选部分，预期输出如下。

```text
Deleting cluster "kernel-lab" ...
Deleted nodes: ["kernel-lab-control-plane"]
kernel-lab-app
kernel-lab-alpine
kernel-lab-vm
Untagged: kernel-lab-vm:latest
Deleted: sha256:a8f919a7499fe306c66ed3a6cb076fcce8c8303c30fd95a4346712cd5c13d766
```

`kernel-lab-…` 名称表示已删除的容器，`sha256:` 值在你的电脑上可能不同。最后的 `docker ps` 只会列出**仍然存在**的容器，因此清理成功时不会再输出其他内容。要检查这一点，请再次单独运行最后一行。VM 的磁盘位于容器内部，所以也会随之删除。现在可以关闭此终端。

下载的 Debian、Alpine 和 kind 节点镜像会保留，因为其他工作可能还会用到它们。如果不需要，请先用 `docker image ls` 检查，再自行删除。可选部分构建的镜像产生的构建缓存也可能仍然存在。`docker builder prune` 可以删除这些缓存，但也会清除其他项目的缓存。

## 记录你的结果

根据你自己的运行结果，在空格处填写“改变”或“相同”。

| 操作 | 磁盘上的文件 | 正在运行的内容 | `boot_id` |
|---|---|---|---|
| 替换程序文件（步骤 1） | | | |
| 重启程序（步骤 1） | | | |
| 部署新镜像（步骤 4） | （节点的内核文件） | （节点的内核） | |
| 在 VM 中更新内核（步骤 6） | | | |
| 重启 VM（步骤 6） | | | |

<details>
<summary>显示示例答案</summary>

| 操作 | 磁盘上的文件 | 正在运行的内容 | `boot_id` |
|---|---|---|---|
| 替换程序文件 | 改变（`v2`） | 相同（`v1`） | 相同 |
| 重启程序 | 相同 | 改变（`v2`） | 相同 |
| 部署新镜像 | 相同 | 相同 | 相同 |
| 在 VM 中更新内核 | 改变（添加了新内核） | 相同 | 相同 |
| 重启 VM | 相同 | 改变 | 改变 |

步骤 1 没有打印 `boot_id`，步骤 4 也没有打印内核文件。重启程序并不等于重启系统，部署镜像也不会写入节点的 `/boot`，所以这两者都保持不变。

</details>

## 验证范围

2026 年 12 月 25 日，我们提取了本文中的 17 个 `bash` 代码块，在上述环境中从头到尾运行了一次，并复制了输出。只有步骤 2 到 6 中出现的主机内核版本和 boot ID 被替换为示例值。VM 内部的值均为实际输出。时间只在一台同时执行其他任务的电脑上测量过一次，因此不具有代表性。

我们还在同一台 arm64 电脑上用 QEMU 启动了 x86_64 VM，并确认了启动、内核更新和重启均正常。我们没有在 x86_64 电脑上运行完整文档。

有关在 EC2 服务器和 EKS 节点上执行相同操作时的情况，请参阅[博客中的测量结果](https://blog.atomai.click/running-kernel-after-patch/)（韩语）。

## 后续步骤

- [已安装的内核与正在运行的内核测验](../../quizzes/kernel/06-installed-vs-running-kernel-quiz.md)
- 如果要判断服务器是否正在运行已修复的内核，请按照博客中的[判断步骤](https://blog.atomai.click/running-kernel-after-patch/#decision)操作（韩语）。
