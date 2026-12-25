# 설치된 커널과 실행 중인 커널 구분 실습

> **난이도**: 초급 (선택 실습은 중급)
> **예상 소요 시간**: 필수 15분, 선택 20분 (대부분 기다리는 시간)
> **검증 환경**: Docker Engine 25.0.16, kind v0.33.0 (Kubernetes v1.37.0), kubectl v1.36.2, Linux arm64
> **마지막 업데이트**: 2026년 12월 25일

## 학습 목표

- 실행 중인 프로그램의 파일을 교체해도 옛 프로세스가 그대로인 것을 `/proc/<PID>/exe`에서 봅니다.
- 이미지가 다른 컨테이너와 Pod가 노드의 실행 중인 커널을 함께 쓰는지 `uname -r`과 `boot_id`로 확인합니다.
- 이미지를 새로 배포해도 노드의 `kernelVersion`이 그대로인 것을 확인합니다.
- (선택) 버려도 되는 VM에서 커널 업데이트 전, 업데이트 뒤, 재부팅 뒤를 비교합니다.

각 결과의 이유는 [설치된 커널과 실행 중인 커널의 원리](../../kernel/06-installed-vs-running-kernel.md)에서 설명합니다.

## 이 실습이 바꾸지 않는 것

여러분의 컴퓨터에 설치된 커널, 패키지, 부트 설정은 바꾸지 않고 재부팅도 하지 않습니다. 커널 업데이트는 컨테이너 안에서 도는 VM에만 합니다. 평소에 쓰는 `~/.kube/config`도 건드리지 않습니다.

## 사전 요구 사항

- [ ] 실행 중인 Docker, [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0, kubectl v1.36 이상
- [ ] bash. **새로 연 터미널 하나**에서 순서대로 실행합니다. 셸 변수와 함수를 이어서 쓰므로 중간에 터미널을 바꾸지 마세요. 새 터미널에는 전용 `KUBECONFIG`가 없어서 `kubectl`이 평소에 쓰는 클러스터로 명령을 보냅니다.
- [ ] 인터넷 연결
- [ ] 선택 실습에는 디스크 여유 6GB와 메모리 여유 3GB가 더 필요합니다.

::: tip macOS와 Windows의 Docker Desktop
Docker Desktop은 [Linux VM 안에서 컨테이너를 실행합니다](https://docs.docker.com/desktop/features/vmm/). 그래서 컨테이너가 보여 주는 커널은 macOS나 Windows의 커널이 아니라 **그 VM의 Linux 커널**입니다. 이 문서에서 "호스트의 커널"은 그 VM의 커널로 읽으세요. macOS와 Windows에서는 이 실습을 실행해 보지 않았습니다.
:::

**예상 출력의 값.** 단계 2~6에서 호스트의 커널 버전은 `6.12.0-example`, 부팅 ID는 `11111111-2222-4333-8444-555555555555`로 바꿔 적었습니다. 검증한 컴퓨터의 값을 공개하지 않으려는 것이고, 같은 값은 같은 예시로 바꿨습니다. 여러분의 화면에는 다른 값이 나옵니다. **값 자체가 아니라 서로 같은지 다른지**를 비교하세요.

## 단계 0: 준비

전용 디렉터리와 kubeconfig를 만들고 작은 클러스터를 띄웁니다.

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/kernel-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
DEBIAN=public.ecr.aws/docker/library/debian:trixie-slim
ALPINE=public.ecr.aws/docker/library/alpine:3.22
kind create cluster --name kernel-lab --wait 120s \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
kubectl get nodes
```

마지막 명령의 예상 출력입니다. `Ready`이면 다음으로 갑니다.

```text
NAME                       STATUS   ROLES           AGE   VERSION
kernel-lab-control-plane   Ready    control-plane   21s   v1.37.0
```

## 단계 1: 실행 중인 프로그램의 파일을 교체하기

커널을 보기 전에 일반 프로그램으로 같은 질문을 해 봅니다. **파일을 새것으로 바꾸면 이미 돌고 있는 프로그램도 바뀔까요?**

연습용 프로그램은 `sleep`을 복사한 파일입니다. 어느 버전인지 알아볼 수 있게 파일 끝에 `v1`이라고 덧붙입니다. 끝에 붙은 글자는 실행에 영향을 주지 않습니다.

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

마지막 부분의 예상 출력입니다. inode와 PID는 실행할 때마다 다릅니다.

```text
disk:    v1  inode=59758327
process: v1  inode=59758327  pid=15
exe ->   /lab/app
```

`/proc/<PID>/exe`는 그 프로세스가 실행한 파일을 가리킵니다. 지금은 디스크의 파일과 같은 inode입니다.

이제 패키지 관리자가 하듯이 새 파일을 따로 만든 뒤 이름을 바꿔 교체합니다.

```bash
in_app 'cp /bin/sleep /lab/app.new && echo v2 >> /lab/app.new && mv /lab/app.new /lab/app'
show_app
```

```text
disk:    v2  inode=59758328
process: v1  inode=59758327  pid=15
exe ->   /lab/app (deleted)
```

디스크는 `v2`인데 프로세스는 `v1`입니다. PID도 그대로이니 같은 프로세스입니다. `(deleted)`는 프로세스가 실행한 파일의 **이름**이 디스크에서 없어졌다는 표시입니다. 파일의 내용은 프로세스가 붙잡고 있어서 아직 읽을 수 있습니다.

프로그램을 다시 시작합니다.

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

새 프로세스는 경로를 다시 열어 `v2`로 시작했습니다. **파일을 바꾸는 일과 실행 중인 것을 바꾸는 일은 별개**라는 점이 커널과 같습니다. 다시 시작할 방법이 재부팅이라는 점이 다릅니다.

## 단계 2: 이미지가 다른 컨테이너의 커널

Debian 컨테이너는 단계 1에서 이미 떠 있습니다. Alpine 컨테이너를 하나 더 띄우고 같은 세 가지를 물어봅니다.

```bash
docker run -d --name kernel-lab-alpine "$ALPINE" sleep infinity
ask='grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
for c in kernel-lab-app kernel-lab-alpine; do
  echo "== $c"
  docker exec "$c" sh -c "$ask"
done
```

예상 출력의 끝부분입니다.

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

배포판 이름은 다르고, 커널 버전과 부팅 ID는 같습니다. `boot_id`는 부팅한 뒤 바뀌지 않는 무작위 값이라, 같으면 **같은 부팅의 같은 커널**입니다.

이미지에는 커널 파일이 있기는 할까요?

```bash
for c in kernel-lab-app kernel-lab-alpine; do
  echo "$c: $(docker exec "$c" sh -c 'ls /boot 2>/dev/null | wc -l') files in /boot"
done
```

```text
kernel-lab-app: 0 files in /boot
kernel-lab-alpine: 0 files in /boot
```

두 이미지의 `/boot`에는 아무것도 없습니다. 그런데도 `uname -r`이 답하는 것은, 이 명령이 파일을 찾지 않고 실행 중인 커널에 묻기 때문입니다.

## 단계 3: 노드의 kernelVersion과 Pod의 uname -r

Pod 하나를 띄우고 세 곳의 값을 나란히 봅니다.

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

`node API`는 kubelet이 보고한 값이고 `in Pod`는 Pod 안에서 직접 물은 값인데, 커널 버전과 부팅 ID가 같습니다. 단계 2의 두 컨테이너와도 같습니다. kind의 노드는 Docker 컨테이너라서, 노드도 Pod도 결국 같은 커널을 씁니다. 실제 서버를 노드로 쓰는 클러스터라면 노드마다 커널이 따로 있습니다.

`node OS`는 노드 이미지의 `/etc/os-release`에서 읽은 배포판 이름입니다. **커널의 이름이 아닙니다.**

## 단계 4: 이미지를 새로 배포하기

앱 이미지를 Alpine에서 Debian으로 바꿔 배포합니다. 옛 Pod가 끝나기를 기다리느라 30초쯤 멈춥니다.

```bash
kubectl set image deployment/web alpine="$DEBIAN"
kubectl rollout status deployment/web --timeout=120s
kubectl wait --for=delete pod --timeout=90s \
  -l "app=web,pod-template-hash=$(kubectl get rs -l app=web -o jsonpath='{.items[?(@.spec.replicas==0)].metadata.labels.pod-template-hash}')"
show_kernels
```

예상 출력의 끝부분입니다.

```text
node API: 6.12.0-example  11111111-2222-4333-8444-555555555555
node OS:  Debian GNU/Linux 13 (trixie)
in Pod:   6.12.0-example  11111111-2222-4333-8444-555555555555
Pod OS:   Debian GNU/Linux 13 (trixie)
```

`Pod OS`만 바뀌었습니다. 노드의 커널 버전도 부팅 ID도 그대로입니다. 이미지를 아무리 새것으로 바꿔도 **노드를 재부팅하거나 교체하지 않으면** 커널은 바뀌지 않습니다.

여기까지가 필수 실습입니다. 선택 실습을 하지 않는다면 [정리](#정리)로 가세요.

## 선택 실습: 버려도 되는 VM에서 커널 업데이트

지금까지는 커널이 바뀌지 **않는** 모습을 봤습니다. 이제 커널을 실제로 바꿔 봅니다. 여러분의 컴퓨터 대신 컨테이너 안에서 도는 VM을 씁니다.

```text
여러분의 컴퓨터 (또는 Docker Desktop의 VM)
└─ 컨테이너 kernel-lab-vm      ← 호스트의 커널을 함께 씀
   └─ QEMU
      └─ Amazon Linux 2023 VM  ← 자기 커널을 부팅함. 여기만 업데이트하고 재부팅
```

QEMU가 CPU를 소프트웨어로 흉내 내므로 KVM 같은 가상화 기능이 없어도 되지만 **느립니다**. 내려받는 양은 VM 이미지 약 2GB와 Debian 패키지입니다. 검증한 컴퓨터(16 vCPU)에서 걸린 시간은 각 단계에 적었습니다.

이 VM은 비교를 위해 **보안 수정이 빠진 이전 커널**로 시작합니다. 컨테이너 밖에서 접속할 수 있는 포트는 열지 않습니다. 비밀 값이나 다른 작업물을 넣지 말고, 끝나면 지우세요.

### 단계 5: VM 준비

VM을 시작하는 스크립트와 컨테이너 이미지를 만듭니다. 내용을 모두 이해할 필요는 없습니다. 로그인 키를 만들고, 내려받은 디스크 이미지로 VM을 켜는 일을 합니다.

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

마지막 명령은 2GB를 내려받는 동안 아무것도 출력하지 않습니다. 끝나면 다음이 나옵니다.

```text
disk.qcow2: OK
```

VM을 켜고 로그인할 수 있을 때까지 기다립니다. 검증할 때는 1분쯤 걸렸습니다.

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

### 단계 6: 업데이트 전, 업데이트 뒤, 재부팅 뒤

네 가지를 한 번에 묻는 함수를 만듭니다.

```bash
show_vm() {
  vm 'echo "installed: $(rpm -q kernel | xargs)"
    echo "next boot: $(sudo grubby --default-kernel)"
    echo "running:   $(uname -r)"
    echo "boot_id:   $(cat /proc/sys/kernel/random/boot_id)"'
}
show_vm
```

**업데이트 전**입니다. 이 단계부터는 VM 안의 값이라 바꾸지 않고 그대로 옮겼습니다. x86_64에서는 `aarch64` 자리에 `x86_64`가 나옵니다.

```text
installed: kernel-6.1.193-244.421.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.421.amzn2023.aarch64
running:   6.1.193-244.421.amzn2023.aarch64
boot_id:   98da5df1-0b4c-4bcf-b47f-d6460119a8c4
```

VM을 품은 컨테이너에도 같은 질문을 해 보세요.

```bash
docker exec kernel-lab-vm uname -r
```

```text
6.12.0-example
```

컨테이너는 호스트의 커널을, VM은 자기가 부팅한 커널을 보여 줍니다. 커널을 따로 갖는 경계는 컨테이너가 아니라 VM입니다.

이제 커널을 업데이트합니다. 새 커널이 들어 있는 저장소 버전을 직접 적습니다. **에뮬레이션이라 10~15분 걸리고, 중간에 몇 분씩 출력이 멈춥니다.** 프롬프트가 돌아올 때까지 기다리세요. 설치 도중에 재부팅하면 새 커널로 부팅하지 못할 수 있습니다.

```bash
vm sudo dnf upgrade -y --releasever=2023.12.20261219 kernel
echo "dnf exit code: $?"
```

중간에 나오는 `depmod: WARNING`, `dracut[E]`, `efivar` 줄은 검증할 때도 나왔고 부팅에는 문제가 없었습니다. 마지막 부분의 예상 출력입니다. `dnf exit code: 0`인지 확인하세요.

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

**업데이트 뒤, 재부팅 전**입니다.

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

`installed`에 새 커널이 늘었고 `next boot`도 새 커널을 가리킵니다. `running`과 `boot_id`는 **그대로**입니다. 옛 커널의 파일도 지워지지 않았습니다.

VM을 재부팅합니다. 여러분의 컴퓨터가 아니라 VM입니다. `Connection to 127.0.0.1 closed by remote host.`는 VM이 꺼지면서 접속이 끊겼다는 뜻이니 그대로 기다리세요.

```bash
old_boot=$(vm cat /proc/sys/kernel/random/boot_id)
vm sudo systemctl reboot
wait_boot "$old_boot"
show_vm
```

**재부팅 뒤**입니다. 처음 부팅과 비슷하게 1분쯤 걸립니다.

```text
Connection to 127.0.0.1 closed by remote host.
VM is up after 64s
installed: kernel-6.1.193-244.421.amzn2023.aarch64 kernel-6.1.193-244.422.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.422.amzn2023.aarch64
running:   6.1.193-244.422.amzn2023.aarch64
boot_id:   411eabd2-5bf8-459f-b8ba-94e3f7eaa9ab
```

`installed`와 `next boot`는 그대로이고 이번에는 `running`과 `boot_id`가 바뀌었습니다.

### 단계 7: 재부팅해도 옛 커널일 수 있다

재부팅은 "가장 새로운 커널"이 아니라 **기본값으로 정해진 커널**을 켭니다. 기본값을 옛 커널로 돌려놓고 확인합니다.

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

`boot_id`가 또 바뀌었으니 재부팅은 분명히 했습니다. 새 커널도 설치되어 있습니다. 그런데 실행 중인 커널은 옛것입니다. 재부팅한 뒤에도 `uname -r`을 다시 보는 이유입니다.

## 정리

이 실습이 만든 것만 지웁니다. 선택 실습을 하지 않았어도 그대로 실행하면 됩니다. 없는 것은 건너뜁니다.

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

선택 실습까지 했을 때의 예상 출력입니다.

```text
Deleting cluster "kernel-lab" ...
Deleted nodes: ["kernel-lab-control-plane"]
kernel-lab-app
kernel-lab-alpine
kernel-lab-vm
Untagged: kernel-lab-vm:latest
Deleted: sha256:a8f919a7499fe306c66ed3a6cb076fcce8c8303c30fd95a4346712cd5c13d766
```

`kernel-lab-…` 이름은 지운 컨테이너를 알려 주는 줄이고, `sha256:` 값은 컴퓨터마다 다를 수 있습니다. 맨 끝의 `docker ps`는 **남은** 컨테이너만 출력하므로 성공하면 아무것도 덧붙지 않습니다. 확인하려면 마지막 줄만 다시 실행해 보세요. VM의 디스크는 컨테이너 안에 있었으므로 함께 사라집니다. 이 터미널은 닫아도 됩니다.

내려받은 Debian, Alpine, kind 노드 이미지는 다른 작업에서 쓰고 있을 수 있어 지우지 않았습니다. 필요 없다면 `docker image ls`로 확인한 뒤 직접 지우세요. 선택 실습에서 이미지를 만들 때 생긴 빌드 캐시도 남을 수 있습니다. `docker builder prune`으로 지울 수 있지만 다른 프로젝트의 캐시도 함께 지워집니다.

## 결과 정리

여러분의 결과로 빈칸을 채워 보세요. "바뀜" 또는 "그대로"를 적습니다.

| 한 일 | 디스크의 파일 | 실행 중인 것 | `boot_id` |
|---|---|---|---|
| 프로그램 파일을 교체 (단계 1) | | | |
| 프로그램을 다시 시작 (단계 1) | | | |
| 이미지를 새로 배포 (단계 4) | (노드의 커널 파일) | (노드의 커널) | |
| VM에서 커널 업데이트 (단계 6) | | | |
| VM 재부팅 (단계 6) | | | |

<details>
<summary>예시 답 보기</summary>

| 한 일 | 디스크의 파일 | 실행 중인 것 | `boot_id` |
|---|---|---|---|
| 프로그램 파일을 교체 | 바뀜 (`v2`) | 그대로 (`v1`) | 그대로 |
| 프로그램을 다시 시작 | 그대로 | 바뀜 (`v2`) | 그대로 |
| 이미지를 새로 배포 | 그대로 | 그대로 | 그대로 |
| VM에서 커널 업데이트 | 바뀜 (새 커널 추가) | 그대로 | 그대로 |
| VM 재부팅 | 그대로 | 바뀜 | 바뀜 |

단계 1의 `boot_id`와 단계 4의 커널 파일은 실습에서 따로 출력하지 않았습니다. 프로그램을 다시 시작하는 일은 재부팅이 아니고, 이미지 배포는 노드의 `/boot`에 쓰지 않으므로 그대로입니다.

</details>

## 검증 범위

2026년 12월 25일에 이 문서의 `bash` 블록 17개를 뽑아 위 검증 환경에서 처음부터 끝까지 그대로 한 번 실행하고 그 출력을 옮겼습니다. 단계 2~6에 나오는 호스트의 커널 버전과 부팅 ID만 예시 값으로 바꿨고, VM 안의 값은 실제 출력입니다. 걸린 시간은 다른 작업도 함께 돌던 컴퓨터에서 한 번 잰 값이라 대표값이 아닙니다.

x86_64 VM은 같은 arm64 컴퓨터에서 QEMU로 띄워 부팅, 커널 업데이트, 재부팅까지 확인했습니다. x86_64 컴퓨터에서 이 문서 전체를 실행해 보지는 않았습니다.

EC2 서버와 EKS 노드에서 같은 일을 하면 어떻게 되는지는 [블로그의 실측](https://blog.atomai.click/running-kernel-after-patch/)에 있습니다.

## 다음 단계

- [설치된 커널과 실행 중인 커널의 원리 퀴즈](../../quizzes/kernel/06-installed-vs-running-kernel-quiz.md)
- 내 서버가 수정된 커널로 돌고 있는지 판정하는 순서는 블로그의 [판정 순서](https://blog.atomai.click/running-kernel-after-patch/#decision)를 보세요.
