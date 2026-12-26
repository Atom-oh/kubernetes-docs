# インストール済みカーネルと実行中カーネルのラボ

> **難易度**: 初級（オプション部分は中級）
> **所要時間の目安**: 必須部分は15分、オプション部分は20分（ほとんどが待ち時間）
> **検証環境**: Docker Engine 25.0.16、kind v0.33.0（Kubernetes v1.37.0）、kubectl v1.36.2、Linux arm64
> **最終更新日**: 2026年12月25日

## 学習目標

- 実行中のプログラムのファイルを置き換え、`/proc/<PID>/exe` を確認して、古いプロセスが変わっていないことを確かめる。
- `uname -r` と `boot_id` を使って、異なるイメージのコンテナとPodが、ノードの実行中カーネルを共有していることを確認する。
- 新しいイメージをデプロイしても、ノードの `kernelVersion` が変わらないことを確認する。
- （オプション）使い捨てVMで、カーネル更新前、更新後、再起動後の状態を比較する。

[インストール済みカーネルと実行中カーネルの原則](../../kernel/06-installed-vs-running-kernel.md)では、それぞれの結果になる理由を説明しています。

## このラボで変更しないもの

コンピューターのカーネル、パッケージ、ブート設定は変更せず、再起動もしません。カーネルの更新は、コンテナ内で動作するVMでのみ行います。普段使っている `~/.kube/config` も変更されません。

## 前提条件

- [ ] Dockerが起動していること、[kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0、およびkubectl v1.36以降
- [ ] bash。コマンドは順番どおりに、**新しく開いた1つのターミナル**で実行してください。コマンド間でシェル変数や関数を共有するため、途中でターミナルを切り替えないでください。新しいターミナルには専用の `KUBECONFIG` が設定されていないため、`kubectl` は普段使っているクラスターにコマンドを送ってしまいます。
- [ ] インターネット接続
- [ ] オプション部分には、ディスクの空き容量6 GBとメモリの空き容量3 GBも必要です。

::: tip macOSおよびWindowsでのDocker Desktop
Docker Desktopは[Linux VM内でコンテナを実行します](https://docs.docker.com/desktop/features/vmm/)。そのため、コンテナに表示されるカーネルは、macOSやWindowsのカーネルではなく、**そのVMのLinuxカーネル**です。このドキュメントで「ホストのカーネル」と書かれている箇所は、そのVMのカーネルを指すものとして読んでください。このラボはmacOSやWindowsでは実行していません。
:::

**想定される出力の値について。** 手順2から6では、ホストのカーネルバージョンを `6.12.0-example` に、ブートIDを `11111111-2222-4333-8444-555555555555` に置き換えています。これは検証に使用したコンピューターの値を非公開にし、同じ値は同じ例示値に置き換えるためです。画面には異なる値が表示されます。値そのものではなく、**値が一致しているかどうか**を比較してください。

## 手順0: 準備

専用のディレクトリとkubeconfigを作成し、小さなクラスターを起動します。

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/kernel-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
DEBIAN=public.ecr.aws/docker/library/debian:trixie-slim
ALPINE=public.ecr.aws/docker/library/alpine:3.22
kind create cluster --name kernel-lab --wait 120s \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
kubectl get nodes
```

最後のコマンドで次のように表示されます。`Ready` と表示されたら続けてください。

```text
NAME                       STATUS   ROLES           AGE   VERSION
kernel-lab-control-plane   Ready    control-plane   21s   v1.37.0
```

## 手順1: 実行中のプログラムのファイルを置き換える

カーネルを見る前に、まずは普通のプログラムで同じことを確認しましょう。**新しいファイルでファイルを置き換えると、すでに実行中のプログラムも変わるでしょうか？**

練習用のプログラムは、`sleep` のコピーです。バージョンを区別できるよう、ファイルの末尾に `v1` を追加します。この追加テキストは実行に影響しません。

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

想定される出力の最後の部分は次のとおりです。inodeとPIDは実行するたびに異なります。

```text
disk:    v1  inode=59758327
process: v1  inode=59758327  pid=15
exe ->   /lab/app
```

`/proc/<PID>/exe` は、プロセスが実行しているファイルを指します。今のところ、ディスク上のファイルと同じinodeです。

パッケージマネージャーと同じ方法でファイルを置き換えてみましょう。新しいファイルを別に書き込み、それから所定の場所に名前を変更して配置します。

```bash
in_app 'cp /bin/sleep /lab/app.new && echo v2 >> /lab/app.new && mv /lab/app.new /lab/app'
show_app
```

```text
disk:    v2  inode=59758328
process: v1  inode=59758327  pid=15
exe ->   /lab/app (deleted)
```

ディスク上のファイルは `v2` ですが、プロセスは `v1` です。PIDは変わっていないため、同じプロセスです。(deleted) は、プロセスが実行しているファイルの**名前**がディスク上からなくなったことを意味します。プロセスはファイルを保持しているため、その内容は引き続き読み取れます。

プログラムを再起動します。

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

新しいプロセスはパスを再び開き、`v2` として起動しました。カーネルの場合と同様、**ファイルを変更することと、実行中のものを変更することは別の操作です**。異なるのは、カーネルを再起動する方法がコンピューターの再起動である点です。

## 手順2: 異なるイメージのコンテナで動作するカーネル

Debianコンテナは手順1ですでに起動しています。Alpineコンテナも起動し、両方に同じ3つの質問をしてみましょう。

```bash
docker run -d --name kernel-lab-alpine "$ALPINE" sleep infinity
ask='grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
for c in kernel-lab-app kernel-lab-alpine; do
  echo "== $c"
  docker exec "$c" sh -c "$ask"
done
```

想定される出力の最後の部分は次のとおりです。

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

ディストリビューション名は異なりますが、カーネルバージョンとブートIDは同じです。`boot_id` は起動後に変わらないランダムな値なので、値が一致していれば**同じ起動時の同じカーネル**を使っていることになります。

イメージには、そもそもカーネルファイルが含まれているのでしょうか？

```bash
for c in kernel-lab-app kernel-lab-alpine; do
  echo "$c: $(docker exec "$c" sh -c 'ls /boot 2>/dev/null | wc -l') files in /boot"
done
```

```text
kernel-lab-app: 0 files in /boot
kernel-lab-alpine: 0 files in /boot
```

どちらのイメージでも `/boot` は空です。それでも `uname -r` が答えを返すのは、ファイルを探しているのではなく、実行中のカーネルに問い合わせているからです。

## 手順3: Pod内のノードのkernelVersionとuname -r

Podを1つ起動し、それぞれの場所から値を取得して並べて表示します。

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

`node API` はkubeletが報告した値で、`in Pod` はPod内から直接取得した値です。カーネルバージョンとブートIDは同じで、手順2の2つのコンテナとも一致します。kindのノードはDockerコンテナなので、ノードとPodは最終的に1つのカーネルを使います。ノードが実際のサーバーであるクラスターでは、各ノードがそれぞれ独自のカーネルを持ちます。

`node OS` は、ノードイメージ内の `/etc/os-release` から取得したディストリビューション名です。**カーネルの名前ではありません。**

## 手順4: 新しいイメージをデプロイする

アプリのイメージをAlpineからDebianに変更して、ロールアウトします。古いPodが終了する間、約30秒停止します。

```bash
kubectl set image deployment/web alpine="$DEBIAN"
kubectl rollout status deployment/web --timeout=120s
kubectl wait --for=delete pod --timeout=90s \
  -l "app=web,pod-template-hash=$(kubectl get rs -l app=web -o jsonpath='{.items[?(@.spec.replicas==0)].metadata.labels.pod-template-hash}')"
show_kernels
```

想定される出力の最後の部分は次のとおりです。

```text
node API: 6.12.0-example  11111111-2222-4333-8444-555555555555
node OS:  Debian GNU/Linux 13 (trixie)
in Pod:   6.12.0-example  11111111-2222-4333-8444-555555555555
Pod OS:   Debian GNU/Linux 13 (trixie)
```

変わったのは `Pod OS` だけです。ノードのカーネルバージョンとブートIDは以前と同じです。イメージがどれだけ新しくても、**ノードを再起動するか置き換えない限り**カーネルは変わりません。

ここまでが必須部分です。オプション部分を省略する場合は、[後片付け](#clean-up)に進んでください。

## オプション: 使い捨てVMでカーネルを更新する

ここまではカーネルが**変わらない**ことを確認しました。次は、コンピューター上ではなく、コンテナ内で動作するVMで実際に変更してみましょう。

```text
Your computer (or the Docker Desktop VM)
└─ container kernel-lab-vm      ← shares the host's kernel
   └─ QEMU
      └─ Amazon Linux 2023 VM   ← boots its own kernel; only this is updated and rebooted
```

QEMUはCPUをソフトウェアでエミュレートするため、KVMなどの仮想化機能は必要ありませんが、**動作は遅くなります**。ダウンロードするものは約2 GBのVMイメージと、Debianのいくつかのパッケージです。各手順には、検証に使ったコンピューター（16個のvCPU）でかかった時間を記載しています。

比較のため、このVMは**セキュリティ修正が適用されていない古いカーネル**で起動します。コンテナの外部から到達できるポートはありません。秘密情報や他の作業データを入れないでください。作業が終わったら削除してください。

### 手順5: VMを準備する

VMを起動するスクリプトとコンテナイメージを作成します。すべての行を理解する必要はありません。これらのスクリプトはログイン用の鍵を作り、ダウンロードしたディスクイメージからVMを起動します。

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

最後のコマンドは、2 GBのダウンロード中には何も表示しません。完了すると、次のように表示されます。

```text
disk.qcow2: OK
```

VMを起動し、ログインできるようになるまで待ちます。検証時には約1分かかりました。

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

### 手順6: 更新前、更新後、再起動後

4つのことを一度に確認する関数を定義します。

```bash
show_vm() {
  vm 'echo "installed: $(rpm -q kernel | xargs)"
    echo "next boot: $(sudo grubby --default-kernel)"
    echo "running:   $(uname -r)"
    echo "boot_id:   $(cat /proc/sys/kernel/random/boot_id)"'
}
show_vm
```

これは**更新前**の状態です。この手順以降の値はVM内から取得したものなので、そのまま表示しています。x86_64では `aarch64` の代わりに `x86_64` と表示されます。

```text
installed: kernel-6.1.193-244.421.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.421.amzn2023.aarch64
running:   6.1.193-244.421.amzn2023.aarch64
boot_id:   98da5df1-0b4c-4bcf-b47f-d6460119a8c4
```

VMを含むコンテナにも同じ質問をします。

```bash
docker exec kernel-lab-vm uname -r
```

```text
6.12.0-example
```

コンテナにはホストのカーネルが表示され、VMにはVM自身が起動したカーネルが表示されます。独自のカーネルを持つ境界はコンテナではなくVMです。

それではカーネルを更新します。このコマンドでは、新しいカーネルを含むリポジトリのバージョンを指定しています。**エミュレーションを使うため10～15分かかり、出力が何分も止まることがあります。** プロンプトが戻るまで待ってください。インストールの途中で再起動すると、新しいカーネルが起動に失敗する可能性があります。

```bash
vm sudo dnf upgrade -y --releasever=2023.12.20261219 kernel
echo "dnf exit code: $?"
```

途中に表示される `depmod: WARNING`、`dracut[E]`、`efivar` の行も検証時に表示されましたが、VMの起動には影響しませんでした。想定される出力の最後の部分は次のとおりです。`dnf exit code: 0` と表示されていることを確認してください。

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

これは**更新後、再起動前**の状態です。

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

`installed` に新しいカーネルが追加され、`next boot` も新しいカーネルを指しています。一方、`running` と `boot_id` は**変わっていません**。古いカーネルのファイルも削除されていません。

VMを再起動します。再起動するのはVMであり、コンピューターではありません。`Connection to 127.0.0.1 closed by remote host.` はVMの停止に伴って接続が切れたことを意味するので、そのまま待ってください。

```bash
old_boot=$(vm cat /proc/sys/kernel/random/boot_id)
vm sudo systemctl reboot
wait_boot "$old_boot"
show_vm
```

これは**再起動後**の状態です。最初の起動と同じく、約1分かかります。

```text
Connection to 127.0.0.1 closed by remote host.
VM is up after 64s
installed: kernel-6.1.193-244.421.amzn2023.aarch64 kernel-6.1.193-244.422.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.422.amzn2023.aarch64
running:   6.1.193-244.422.amzn2023.aarch64
boot_id:   411eabd2-5bf8-459f-b8ba-94e3f7eaa9ab
```

`installed` と `next boot` は変わらず、今度は `running` と `boot_id` が変わりました。

### 手順7: 再起動しても古いカーネルが起動することがある

再起動すると起動するのは**デフォルトに設定されたカーネル**であり、「最新のカーネル」ではありません。デフォルトを古いカーネルに戻して確認しましょう。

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

`boot_id` が再び変わっているので、再起動は実際に行われました。新しいカーネルもインストールされています。それでも実行中のカーネルは古いままです。このため、再起動後に `uname -r` をもう一度確認する必要があります。

## 後片付け

このラボで作成したものだけを削除します。オプション部分を省略した場合も、そのまま実行してください。存在しないものはスキップされます。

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

オプション部分も実施した場合、次のように表示されます。

```text
Deleting cluster "kernel-lab" ...
Deleted nodes: ["kernel-lab-control-plane"]
kernel-lab-app
kernel-lab-alpine
kernel-lab-vm
Untagged: kernel-lab-vm:latest
Deleted: sha256:a8f919a7499fe306c66ed3a6cb076fcce8c8303c30fd95a4346712cd5c13d766
```

`kernel-lab-…` という名前は削除されたコンテナを示し、`sha256:` の値はコンピューターによって異なる場合があります。最後の `docker ps` は**残っている**コンテナだけを表示するため、後片付けが成功していれば何も追加表示されません。確認するには、最後の行だけをもう一度実行してください。VMのディスクはコンテナ内にあったため、これも削除されています。このターミナルは閉じてかまいません。

ダウンロードしたDebian、Alpine、kindのノードイメージは、他の作業で使う可能性があるため残してあります。不要であれば `docker image ls` で確認して、自分で削除してください。オプション部分で作成したイメージのビルドキャッシュも残っている場合があります。`docker builder prune` で削除できますが、他のプロジェクトのキャッシュも消去されます。

## 結果を記録する

自分の実行結果に基づき、空欄に「変化した」または「同じ」と記入してください。

| 操作 | ディスク上のファイル | 実行中のもの | `boot_id` |
|---|---|---|---|
| プログラムのファイルを置き換えた（手順1） | | | |
| プログラムを再起動した（手順1） | | | |
| 新しいイメージをデプロイした（手順4） | （ノードのカーネルファイル） | （ノードのカーネル） | |
| VMのカーネルを更新した（手順6） | | | |
| VMを再起動した（手順6） | | | |

<details>
<summary>回答例を表示</summary>

| 操作 | ディスク上のファイル | 実行中のもの | `boot_id` |
|---|---|---|---|
| プログラムのファイルを置き換えた | 変化した（`v2`） | 同じ（`v1`） | 同じ |
| プログラムを再起動した | 同じ | 変化した（`v2`） | 同じ |
| 新しいイメージをデプロイした | 同じ | 同じ | 同じ |
| VMのカーネルを更新した | 変化した（新しいカーネルが追加された） | 同じ | 同じ |
| VMを再起動した | 同じ | 変化した | 変化した |

手順1では `boot_id` を、手順4ではカーネルファイルを出力していません。プログラムの再起動はコンピューターの再起動ではありません。また、イメージのデプロイによってノードの `/boot` に書き込みが行われることもないため、どちらも同じ状態のままです。

</details>

## 検証範囲

2026年12月25日に、このドキュメントの `bash` ブロック17個を抽出し、上記の環境で最初から最後まで1回実行して、出力を転記しました。手順2から6に登場するホストのカーネルバージョンとブートIDのみ、例示値に置き換えています。VM内の値は実際の出力です。所要時間は、他の作業も行っていたコンピューターで1回だけ計測したため、一般的な目安ではありません。

同じarm64コンピューター上でQEMUを使い、x86_64のVMも起動して、起動、カーネル更新、再起動を確認しました。このドキュメント全体をx86_64のコンピューターで実行したわけではありません。

EC2サーバーやEKSノードで同じことをした場合の動作については、[ブログの計測結果](https://blog.atomai.click/running-kernel-after-patch/)（韓国語）を参照してください。

## 次のステップ

- [インストール済みカーネルと実行中カーネルの原則に関するクイズ](../../quizzes/kernel/06-installed-vs-running-kernel-quiz.md)
- サーバーで修正済みのカーネルが実行されているかどうかを判断するには、ブログの[判断手順](https://blog.atomai.click/running-kernel-after-patch/#decision)（韓国語）に従ってください。
