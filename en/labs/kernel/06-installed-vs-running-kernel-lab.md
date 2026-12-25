# Installed vs. Running Kernel Lab

> **Difficulty**: Beginner (the optional part is intermediate)
> **Estimated Time**: 15 minutes for the required part, 20 minutes for the optional part (mostly waiting)
> **Verified With**: Docker Engine 25.0.16, kind v0.33.0 (Kubernetes v1.37.0), kubectl v1.36.2, Linux arm64
> **Last Updated**: December 25, 2026

## Learning Objectives

- Replace the file of a running program and see in `/proc/<PID>/exe` that the old process is unchanged.
- Use `uname -r` and `boot_id` to confirm that containers and Pods with different images share the node's running kernel.
- Confirm that deploying a new image leaves the node's `kernelVersion` as it was.
- (Optional) In a disposable VM, compare the state before a kernel update, after it, and after a reboot.

[Principles of Installed and Running Kernels](../../kernel/06-installed-vs-running-kernel.md) explains the reason behind each result.

## What This Lab Does Not Change

It does not change the kernel, packages or boot configuration of your computer, and it does not reboot it. The kernel update happens only in a VM that runs inside a container. Your usual `~/.kube/config` is not touched either.

## Prerequisites

- [ ] Docker running, [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0, and kubectl v1.36 or later
- [ ] bash. Run the commands in order in **one newly opened terminal**. They share shell variables and functions, so do not switch terminals partway. A new terminal does not have the dedicated `KUBECONFIG`, so `kubectl` would send commands to your usual cluster.
- [ ] Internet access
- [ ] The optional part also needs 6 GB of free disk space and 3 GB of free memory.

::: tip Docker Desktop on macOS and Windows
Docker Desktop [runs containers inside a Linux VM](https://docs.docker.com/desktop/features/vmm/). The kernel a container shows is therefore **that VM's Linux kernel**, not the kernel of macOS or Windows. Where this document says "the host's kernel", read it as that VM's kernel. We did not run this lab on macOS or Windows.
:::

**Values in the expected output.** In steps 2 to 6, the host's kernel version is replaced with `6.12.0-example` and the boot ID with `11111111-2222-4333-8444-555555555555`. This keeps the values of the computer used for verification private, and equal values were replaced with the same example. Your screen will show different values. **Compare whether they are equal**, not the values themselves.

## Step 0: Prepare

Create a dedicated directory and kubeconfig, then start a small cluster.

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/kernel-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
DEBIAN=public.ecr.aws/docker/library/debian:trixie-slim
ALPINE=public.ecr.aws/docker/library/alpine:3.22
kind create cluster --name kernel-lab --wait 120s \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
kubectl get nodes
```

This is the expected output of the last command. Continue when it says `Ready`.

```text
NAME                       STATUS   ROLES           AGE   VERSION
kernel-lab-control-plane   Ready    control-plane   21s   v1.37.0
```

## Step 1: Replace the File of a Running Program

Before looking at the kernel, ask the same question about an ordinary program. **If you replace a file with a new one, does the program that is already running change too?**

The practice program is a copy of `sleep`. To tell the versions apart, `v1` is appended to the end of the file. The extra text does not affect execution.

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

This is the last part of the expected output. The inode and PID differ on every run.

```text
disk:    v1  inode=59758327
process: v1  inode=59758327  pid=15
exe ->   /lab/app
```

`/proc/<PID>/exe` points to the file that the process is executing. For now it is the same inode as the file on disk.

Now replace the file the way a package manager does: write a new file separately, then rename it into place.

```bash
in_app 'cp /bin/sleep /lab/app.new && echo v2 >> /lab/app.new && mv /lab/app.new /lab/app'
show_app
```

```text
disk:    v2  inode=59758328
process: v1  inode=59758327  pid=15
exe ->   /lab/app (deleted)
```

The disk has `v2`, but the process has `v1`. The PID is unchanged, so it is the same process. `(deleted)` means that the **name** of the file the process is executing is gone from the disk. The process still holds the file, so its content can still be read.

Restart the program.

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

The new process opened the path again and started as `v2`. As with the kernel, **changing the file and changing what is running are separate actions**. The difference is that for the kernel, the way to restart is a reboot.

## Step 2: The Kernel in Containers With Different Images

The Debian container is already running from step 1. Start an Alpine container as well and ask both the same three questions.

```bash
docker run -d --name kernel-lab-alpine "$ALPINE" sleep infinity
ask='grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
for c in kernel-lab-app kernel-lab-alpine; do
  echo "== $c"
  docker exec "$c" sh -c "$ask"
done
```

This is the end of the expected output.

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

The distribution names differ, while the kernel version and boot ID are the same. `boot_id` is a random value that does not change after boot, so equal values mean **the same kernel from the same boot**.

Do the images even contain a kernel file?

```bash
for c in kernel-lab-app kernel-lab-alpine; do
  echo "$c: $(docker exec "$c" sh -c 'ls /boot 2>/dev/null | wc -l') files in /boot"
done
```

```text
kernel-lab-app: 0 files in /boot
kernel-lab-alpine: 0 files in /boot
```

`/boot` is empty in both images. `uname -r` still answers because it does not look for a file. It asks the running kernel.

## Step 3: The Node's kernelVersion and uname -r in a Pod

Start one Pod and view the values from each place side by side.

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

`node API` is what the kubelet reported and `in Pod` is what we asked directly inside the Pod. The kernel version and boot ID are the same, and they also match the two containers in step 2. A kind node is a Docker container, so the node and the Pod end up using one kernel. In a cluster whose nodes are real servers, each node has its own kernel.

`node OS` is the distribution name read from `/etc/os-release` in the node image. **It is not the name of the kernel.**

## Step 4: Deploy a New Image

Change the app's image from Alpine to Debian and roll it out. It pauses for about 30 seconds while the old Pod terminates.

```bash
kubectl set image deployment/web alpine="$DEBIAN"
kubectl rollout status deployment/web --timeout=120s
kubectl wait --for=delete pod --timeout=90s \
  -l "app=web,pod-template-hash=$(kubectl get rs -l app=web -o jsonpath='{.items[?(@.spec.replicas==0)].metadata.labels.pod-template-hash}')"
show_kernels
```

This is the end of the expected output.

```text
node API: 6.12.0-example  11111111-2222-4333-8444-555555555555
node OS:  Debian GNU/Linux 13 (trixie)
in Pod:   6.12.0-example  11111111-2222-4333-8444-555555555555
Pod OS:   Debian GNU/Linux 13 (trixie)
```

Only `Pod OS` changed. The node's kernel version and boot ID are the same as before. No matter how new the image is, the kernel does not change **unless you reboot or replace the node**.

This is the end of the required part. If you are skipping the optional part, go to [Clean Up](#clean-up).

## Optional: Update the Kernel in a Disposable VM

So far you have seen the kernel **not** change. Now change it for real, in a VM that runs inside a container instead of on your computer.

```text
Your computer (or the Docker Desktop VM)
└─ container kernel-lab-vm      ← shares the host's kernel
   └─ QEMU
      └─ Amazon Linux 2023 VM   ← boots its own kernel; only this is updated and rebooted
```

QEMU emulates the CPU in software, so you do not need virtualization features such as KVM, but it is **slow**. The downloads are a VM image of about 2 GB and some Debian packages. Each step lists the time it took on the computer used for verification (16 vCPUs).

For the comparison, this VM starts with **an older kernel that lacks a security fix**. No port is reachable from outside the container. Do not put secrets or other work in it, and delete it when you are done.

### Step 5: Prepare the VM

Create the scripts that start the VM and the container image. You do not need to understand every line. They create a login key and boot a VM from the downloaded disk image.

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

The last command prints nothing while it downloads 2 GB. When it finishes, you see this.

```text
disk.qcow2: OK
```

Start the VM and wait until you can log in. It took about a minute during verification.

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

### Step 6: Before the Update, After It, and After a Reboot

Define a function that asks four things at once.

```bash
show_vm() {
  vm 'echo "installed: $(rpm -q kernel | xargs)"
    echo "next boot: $(sudo grubby --default-kernel)"
    echo "running:   $(uname -r)"
    echo "boot_id:   $(cat /proc/sys/kernel/random/boot_id)"'
}
show_vm
```

This is the state **before the update**. From this step on, the values come from inside the VM, so they are shown unchanged. On x86_64 you will see `x86_64` instead of `aarch64`.

```text
installed: kernel-6.1.193-244.421.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.421.amzn2023.aarch64
running:   6.1.193-244.421.amzn2023.aarch64
boot_id:   98da5df1-0b4c-4bcf-b47f-d6460119a8c4
```

Ask the container that holds the VM the same question.

```bash
docker exec kernel-lab-vm uname -r
```

```text
6.12.0-example
```

The container shows the host's kernel, and the VM shows the kernel it booted itself. The boundary that comes with its own kernel is the VM, not the container.

Now update the kernel. The command names the repository version that contains the new kernel. **Because of the emulation it takes 10 to 15 minutes, and the output pauses for minutes at a time.** Wait until the prompt returns. If you reboot in the middle of the installation, the new kernel may fail to boot.

```bash
vm sudo dnf upgrade -y --releasever=2023.12.20261219 kernel
echo "dnf exit code: $?"
```

The `depmod: WARNING`, `dracut[E]` and `efivar` lines along the way also appeared during verification and did not stop the VM from booting. This is the last part of the expected output. Check that it says `dnf exit code: 0`.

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

This is the state **after the update and before the reboot**.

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

`installed` gained the new kernel and `next boot` points at it too. `running` and `boot_id` are **unchanged**. The old kernel's files were not removed either.

Reboot the VM. This is the VM, not your computer. `Connection to 127.0.0.1 closed by remote host.` means the connection dropped as the VM went down, so keep waiting.

```bash
old_boot=$(vm cat /proc/sys/kernel/random/boot_id)
vm sudo systemctl reboot
wait_boot "$old_boot"
show_vm
```

This is the state **after the reboot**. It takes about a minute, like the first boot.

```text
Connection to 127.0.0.1 closed by remote host.
VM is up after 64s
installed: kernel-6.1.193-244.421.amzn2023.aarch64 kernel-6.1.193-244.422.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.422.amzn2023.aarch64
running:   6.1.193-244.422.amzn2023.aarch64
boot_id:   411eabd2-5bf8-459f-b8ba-94e3f7eaa9ab
```

`installed` and `next boot` are unchanged, and this time `running` and `boot_id` changed.

### Step 7: A Reboot Can Still Give You the Old Kernel

A reboot starts **the kernel set as the default**, not "the newest kernel". Set the default back to the old kernel and see.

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

`boot_id` changed again, so the reboot did happen. The new kernel is installed as well. Yet the running kernel is the old one. This is why you check `uname -r` again after a reboot.

## Clean Up

Remove only what this lab created. Run this as is even if you skipped the optional part. Anything missing is skipped.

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

This is the expected output when you also did the optional part.

```text
Deleting cluster "kernel-lab" ...
Deleted nodes: ["kernel-lab-control-plane"]
kernel-lab-app
kernel-lab-alpine
kernel-lab-vm
Untagged: kernel-lab-vm:latest
Deleted: sha256:a8f919a7499fe306c66ed3a6cb076fcce8c8303c30fd95a4346712cd5c13d766
```

The `kernel-lab-…` names confirm the containers that were removed, and the `sha256:` value can differ on your computer. The final `docker ps` prints only containers that **remain**, so it adds nothing when the cleanup succeeded. To check, run just the last line again. The VM's disk was inside the container, so it is gone too. You can close this terminal.

The downloaded Debian, Alpine and kind node images are left in place because other work may use them. If you do not need them, check with `docker image ls` and remove them yourself. Build cache from the image in the optional part may also remain. `docker builder prune` removes it, but it also clears the cache of your other projects.

## Record Your Results

Fill in the blanks with "changed" or "same" from your own run.

| Action | File on disk | What is running | `boot_id` |
|---|---|---|---|
| Replaced the program's file (step 1) | | | |
| Restarted the program (step 1) | | | |
| Deployed a new image (step 4) | (the node's kernel file) | (the node's kernel) | |
| Updated the kernel in the VM (step 6) | | | |
| Rebooted the VM (step 6) | | | |

<details>
<summary>Show Example Answers</summary>

| Action | File on disk | What is running | `boot_id` |
|---|---|---|---|
| Replaced the program's file | changed (`v2`) | same (`v1`) | same |
| Restarted the program | same | changed (`v2`) | same |
| Deployed a new image | same | same | same |
| Updated the kernel in the VM | changed (new kernel added) | same | same |
| Rebooted the VM | same | changed | changed |

The lab did not print `boot_id` in step 1 or the kernel file in step 4. Restarting a program is not a reboot, and deploying an image does not write to the node's `/boot`, so both stay the same.

</details>

## Verification Scope

On December 25, 2026, we extracted the 17 `bash` blocks of this document, ran them once from start to finish in the environment above, and copied the output. Only the host's kernel version and boot ID, which appear in steps 2 to 6, were replaced with example values. Values inside the VM are the actual output. The times were measured once on a computer that was also doing other work, so they are not representative.

We also booted the x86_64 VM with QEMU on the same arm64 computer and confirmed the boot, the kernel update and the reboot. We did not run the whole document on an x86_64 computer.

For what happens when you do the same on EC2 servers and EKS nodes, see [the measurements in the blog](https://blog.atomai.click/running-kernel-after-patch/) (in Korean).

## Next Steps

- [Principles of Installed and Running Kernels Quiz](../../quizzes/kernel/06-installed-vs-running-kernel-quiz.md)
- To decide whether your server is running a fixed kernel, follow the [decision steps](https://blog.atomai.click/running-kernel-after-patch/#decision) in the blog (in Korean).
