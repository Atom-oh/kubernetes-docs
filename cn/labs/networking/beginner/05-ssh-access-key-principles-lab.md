# SSH 密钥交换、主机密钥与用户密钥实验

> **难度**：初级
> **预计时间**：30 分钟
> **已验证环境**：Docker 25.0.16、Ubuntu 26.04 LTS 容器（OpenSSH 10.2p1）、Linux arm64
> **最后更新**：2026 年 12 月 23 日

## 学习目标

- 找出 `ssh -v` 输出中使用密钥交换、主机密钥和用户密钥的行。
- 对比在服务器本机读取的指纹、连接时显示的指纹，以及记录在 `known_hosts` 中的指纹。
- 分辨主机密钥已更改和缺少用户密钥时，连接分别会在哪个环节停止。
- 每次只更改三个部分中的一个，并检查另外两个是否保持不变。

[SSH 密钥交换、主机密钥和用户密钥原理](../../../networking/beginner/05-ssh-access-key-principles.md)解释了每种结果背后的原因。

## 先决条件

- [ ] Docker 正在运行，并且可以访问互联网（以拉取镜像和软件包）。如果运行 `docker version` 后显示 `Server` 部分，就表示 Docker 已就绪。如果你还不熟悉 Docker，请先完成[容器技术实验](../../basics/03-container-technology-lab.md)。
- [ ] bash。请在**一个新打开的终端**中按顺序运行所有命令。如果中途切换终端，请重新定义步骤 0 中的两个函数。

我们只在 Linux arm64 上运行过此实验，未在 Linux x86_64、macOS 或 Windows（WSL2）上检查。

**本实验不会使用你的 SSH 配置。** 客户端和服务器都在容器中运行，所有密钥和记录也只会在容器内创建。不会读取或更改你电脑上的 `~/.ssh`、ssh-agent 和 sshd，也不会开放任何端口。

每次运行生成的指纹、IP 地址和容器 ID 都不同。请比较**哪些值彼此匹配**，而不是比较值本身。

## 步骤 0：准备客户端和服务器

为客户端和服务器构建同一个镜像。构建大约需要一分钟，完成时会打印一个镜像 ID。

```bash
docker build -q -t sshkey-lab - <<'EOF'
FROM public.ecr.aws/docker/library/ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssh-server openssh-client \
 && rm -f /etc/ssh/ssh_host_* \
 && useradd -m -s /bin/bash lab
EOF
```

安装软件包时也会生成主机密钥。如果把这些密钥保留在镜像中，从该镜像启动的每台服务器都会使用**相同的主机密钥**，因此我们将它们删除了。服务器启动时会通过 `ssh-keygen -A` 创建自己的主机密钥。

在一个专用网络上启动两个容器，不与外部建立连接。

```bash
docker network create --internal sshkey-lab
docker run -d --init --name sshkey-lab-server \
  --network sshkey-lab --network-alias server --hostname server sshkey-lab \
  sh -c 'mkdir -p /run/sshd && ssh-keygen -A && exec /usr/sbin/sshd -D -e \
    -o LogLevel=VERBOSE -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no'
docker run -d --init --name sshkey-lab-client \
  --network sshkey-lab --hostname client --user lab --workdir /home/lab sshkey-lab \
  sleep infinity
```

定义两个函数，让每条命令都能显示自己在哪台计算机上运行。`on_server` 相当于直接坐在服务器控制台前操作。它不会通过 SSH，因此是检查服务器真实指纹的**可信路径**。

```bash
on_client() { docker exec sshkey-lab-client "$@"; }
on_server() { docker exec sshkey-lab-server "$@"; }
on_client ssh -V
```

```text
OpenSSH_10.2p1 Ubuntu-2ubuntu3.8, OpenSSL 3.5.5 27 Jan 2026
```

## 步骤 1：创建实验用的用户密钥

在客户端创建密钥对。`-N ''` 表示不设置口令。我们**只在这里这样做，是因为这个密钥之后会被丢弃**。真实密钥应使用口令保护，参见 [SSH 远程访问](../../../networking/beginner/05-ssh-access.md)。

```bash
on_client ssh-keygen -q -t ed25519 -N '' -C lab-user-key -f id_ed25519
on_client ls
on_client ssh-keygen -lf id_ed25519.pub
```

```text
id_ed25519
id_ed25519.pub
256 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q lab-user-key (ED25519)
```

`id_ed25519` 是私钥，`id_ed25519.pub` 是公钥。最后一行是**用户密钥的指纹**。它会在步骤 2 中再次出现，请记住它开头的几个字符。

只将公钥添加到服务器的 `authorized_keys` 中。在真实服务器上，可以使用 `ssh-copy-id` 或管理工具完成此操作。

```bash
on_server install -d -m 700 -o lab -g lab /home/lab/.ssh
on_client cat id_ed25519.pub | docker exec -i sshkey-lab-server \
  sh -c 'cd /home/lab/.ssh && cat >> authorized_keys && chown lab: authorized_keys && chmod 600 authorized_keys'
on_server ls /home/lab/.ssh
on_server ssh-keygen -lf /home/lab/.ssh/authorized_keys
```

```text
authorized_keys
256 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q lab-user-key (ED25519)
```

服务器收到了一行公钥。它的指纹与客户端上的用户密钥指纹匹配，而且服务器上没有私钥文件。

将连接设置放入一个专用文件，每次都用 `-F lab.conf` 指定它。使用 `-F` 后，ssh 不会读取 `~/.ssh/config` 或系统级配置文件。

```bash
docker exec -i sshkey-lab-client sh -c 'cat > lab.conf' <<'EOF'
Host server
  User lab
  IdentitiesOnly yes
  IdentityAgent none
  PreferredAuthentications publickey
  UserKnownHostsFile /home/lab/known_hosts
  GlobalKnownHostsFile /dev/null
  StrictHostKeyChecking ask
EOF
```

| 设置 | 在本实验中的作用 |
|---|---|
| `IdentitiesOnly yes`, `IdentityAgent none` | 只提供通过 `-i` 指定的密钥，避免使用其他密钥登录却被误认为成功 |
| `UserKnownHostsFile`, `GlobalKnownHostsFile` | 只在实验文件中读取和写入服务器记录 |
| `StrictHostKeyChecking ask` | 对未知服务器进行询问；如果服务器与记录不符则拒绝连接。这是 OpenSSH 的默认设置 |

## 步骤 2：在 `ssh -v` 中找到三个部分

连接之前，先在服务器控制台读取主机密钥指纹。

```bash
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 root@server (ED25519)
```

现在进行首次连接。`-v` 会详细打印每个步骤，`-E first.log` 会将输出保存到文件。需要回答问题的命令要使用 `docker exec -it` 运行。

```bash
docker exec -it sshkey-lab-client \
  ssh -v -E first.log -F lab.conf -i id_ed25519 server whoami
```

出现询问时，不要输入 `yes`。**粘贴刚才在服务器控制台读取的 `SHA256:…` 指纹。** 只有当它与服务器发送的指纹完全相同时，ssh 才会继续，因此你不会因为肉眼比对而漏掉差异。

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])? SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
lab
```

最后一行 `lab` 是在服务器上运行 `whoami` 的结果。你已经登录。由于使用了 `-E`，有关记录服务器的 `Permanently added` 提示被写入文件，而不是显示在屏幕上。从日志中找出重要行。

```bash
on_client grep -E 'remote software|kex: (algorithm|host key)|Server host key|NEWKEYS received|Offering|accepts key|Authenticated' first.log
```

```text
debug1: Remote protocol version 2.0, remote software version OpenSSH_10.2p1 Ubuntu-2ubuntu3.8
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: kex: host key algorithm: ssh-ed25519
debug1: Server host key: ssh-ed25519 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
debug1: SSH2_MSG_NEWKEYS received
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
Authenticated to server ([172.26.0.2]:22) using "publickey".
```

从上到下，这些行依次对应连接过程中的各个步骤。

| 行 | 含义 | 部分 |
|---|---|---|
| `Remote protocol version` | 对端的软件版本 | 协商 |
| `kex: algorithm` | 选定的密钥交换方法 | **密钥交换** |
| `kex: host key algorithm` | 选定的主机密钥签名方法 | **主机密钥** |
| `Server host key` | 服务器发送的主机密钥指纹 | **主机密钥** |
| `SSH2_MSG_NEWKEYS received` | 从这里开始，服务器发送的内容会使用新的会话密钥加密 | 密钥交换的结果 |
| `Offering public key` | 询问我的公钥是否可接受 | **用户密钥** |
| `Server accepts key` | 该密钥在允许列表中，但尚未登录 | **用户密钥** |
| `Authenticated to` | 签名已验证，你已登录 | **用户密钥** |

这里有两个不同的指纹。`Server host key` 后面的指纹必须与步骤 2 开始时在服务器控制台读取的指纹匹配。`Offering public key` 后面的指纹必须与步骤 1 中的用户密钥指纹匹配。

## 步骤 3：`known_hosts` 记录及其指纹

你确认了指纹，因此 ssh 记录了服务器的主机公钥。

```bash
on_client cat known_hosts
on_client ssh-keygen -lf known_hosts
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
server ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAzrgJuFTSoVSQeZlhfO/ZBdFXY2nCqO/wQaBLVhrO2d
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 server (ED25519)
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 root@server (ED25519)
```

第一行记录了名为 `server` 的服务器使用了这个公钥。下面的两个指纹相匹配。指纹是公钥的哈希值，因此可以将相同的指纹视为相同的密钥。在你日常使用的 `~/.ssh/known_hosts` 中，服务器名称可能会以哈希形式隐藏。这种情况下，可以用 `ssh-keygen -F servername` 查找对应条目。

再次连接时，不会再出现询问。

```bash
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 | grep -E 'Server host key|is known|Authenticated'
```

```text
debug1: Server host key: ssh-ed25519 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
debug1: Host 'server' is known and matches the ED25519 host key.
Authenticated to server ([172.26.0.2]:22) using "publickey".
```

`is known and matches` 表示 ssh 将服务器发送的密钥与记录进行了比对，并验证通过。

## 步骤 4：更改主机密钥并查看警告

模拟重新安装服务器。删除主机密钥并重启服务器，`ssh-keygen -A` 就会创建一个新密钥。

```bash
on_server rm /etc/ssh/ssh_host_ed25519_key /etc/ssh/ssh_host_ed25519_key.pub
docker restart -t 2 sshkey-lab-server
sleep 2
on_client ssh -v -E changed.log -F lab.conf -i id_ed25519 server true
echo "exit code: $?"
```

```text
sshkey-lab-server
exit code: 255
```

日志中记录了失败原因。

```bash
on_client grep -v '^debug1' changed.log
echo "--- Offering: $(on_client grep -c 'Offering public key' changed.log)"
```

```text
@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
@    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
IT IS POSSIBLE THAT SOMEONE IS DOING SOMETHING NASTY!
Someone could be eavesdropping on you right now (man-in-the-middle attack)!
It is also possible that a host key has just been changed.
The fingerprint for the ED25519 key sent by the remote host is
SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40.
Please contact your system administrator.
Add correct host key in /home/lab/known_hosts to get rid of this message.
Offending ED25519 key in /home/lab/known_hosts:1
  remove with:
  ssh-keygen -f '/home/lab/known_hosts' -R 'server'
Host key for server has changed and you have requested strict checking.
Host key verification failed.
--- Offering: 0
```

警告列出了两种可能：有人从中作梗，或者主机密钥确实发生了更改。**ssh 无法区分这两种情况。** 最后一行的 0 表示连接在提供公钥之前就已停止。

要区分这两种情况，请再次在服务器控制台读取指纹。

```bash
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
256 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40 root@server (ED25519)
```

它与警告中的指纹匹配，因此这就是我们刚才更改的密钥。**完成检查后**，只删除旧记录。

```bash
on_client ssh-keygen -R server -f known_hosts
```

```text
# Host server found: line 1
known_hosts updated.
Original contents retained as known_hosts.old
```

请注意：如果不加 `-f known_hosts`，此命令会修改 `~/.ssh/known_hosts`。再次连接，并用刚才读取的**新指纹**回答询问。

```bash
docker exec -it sshkey-lab-client ssh -F lab.conf -i id_ed25519 server whoami
```

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])? SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
Warning: Permanently added 'server' (ED25519) to the list of known hosts.
lab
```

<details>
<summary>如果无法验证服务器的指纹</summary>

不要删除记录。请停止操作，向服务器管理员确认主机密钥是否已更改，并通过 SSH 以外的路径获取新指纹。关闭检查（`StrictHostKeyChecking no`）并不能消除警告，只会让你失去发现假服务器的手段。

</details>

## 步骤 5：移除并恢复 `authorized_keys` 中的密钥

现在更改另一端的密钥列表。清空服务器上的 `authorized_keys`，然后尝试连接。

```bash
on_server cp -p /home/lab/.ssh/authorized_keys /home/lab/.ssh/saved_keys
on_server truncate -s 0 /home/lab/.ssh/authorized_keys
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 |
  grep -E 'is known|NEWKEYS received|Offering|accepts key|Authenticated|Permission denied'
```

```text
debug1: Host 'server' is known and matches the ED25519 host key.
debug1: SSH2_MSG_NEWKEYS received
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
lab@server: Permission denied (publickey).
```

这次连接停止的位置与步骤 4 不同。主机密钥检查已通过，`NEWKEYS` 也已完成。**用户密钥被拒绝了，但加密通道已经建立。** 这说明加密流量的不是用户密钥。日志中有 `Offering`，但没有 `Server accepts key`，因此服务器不允许使用这个公钥。

恢复密钥并再次连接。

```bash
on_server mv /home/lab/.ssh/saved_keys /home/lab/.ssh/authorized_keys
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 |
  grep -E 'Offering|accepts key|Authenticated|Permission denied'
docker logs sshkey-lab-server 2>&1 | grep 'Accepted publickey' | tail -n 1
```

```text
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
Authenticated to server ([172.26.0.2]:22) using "publickey".
Accepted publickey for lab from 172.26.0.3 port 42602 ssh2: ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q
```

最后一行来自服务器日志。它记录了哪个账户通过哪个密钥指纹登录。指纹与步骤 1 中的用户密钥指纹匹配。

## 步骤 6：每次只更改三个部分中的一个

定义一个只显示三个部分的函数，然后查看当前状态。

```bash
show_three() {
  on_client ssh -v -F lab.conf "$@" server true 2>&1 |
    grep -E 'kex: algorithm|Server host key|accepts key|^\*\*|IDENTIFICATION|Offending|verification failed|Permission denied'
}
show_three -i id_ed25519
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

**只更改密钥交换。** 将服务器设置为只提供 `curve25519-sha256`。客户端命令保持不变。

```bash
on_server sh -c 'echo "KexAlgorithms curve25519-sha256" > /etc/ssh/sshd_config.d/10-lab.conf'
docker restart -t 2 sshkey-lab-server
sleep 2
show_three -i id_ed25519
```

```text
sshkey-lab-server
debug1: kex: algorithm: curve25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
** WARNING: connection is not using a post-quantum key exchange algorithm.
** This session may be vulnerable to "store now, decrypt later" attacks.
** The server may need to be upgraded. See https://openssh.com/pq.html
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

服务器不再提供客户端的首选方法，因此双方改用另一个都支持的方法。主机密钥和用户密钥的指纹没有变化。以 `**` 开头的三行是 OpenSSH 10.1 新增的提示，原理页面的[后量子部分](../../../networking/beginner/05-ssh-access-key-principles.md#post-quantum)对此有说明。撤销此设置。

```bash
on_server rm /etc/ssh/sshd_config.d/10-lab.conf
docker restart -t 2 sshkey-lab-server
sleep 2
```

**只更改主机密钥。** 服务器还有一个由 `ssh-keygen -A` 生成的 ECDSA 主机密钥。告诉客户端只接受这种类型。

```bash
show_three -i id_ed25519 -o HostKeyAlgorithms=ecdsa-sha2-nistp256
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ecdsa-sha2-nistp256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM
@    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
Offending ED25519 key in /home/lab/known_hosts:1
Host key verification failed.
```

服务器没有更改，但步骤 4 中的警告又出现了。`Offending ED25519 key` 是关键线索。`known_hosts` 中只有 `server` 的 ED25519 密钥，而服务器发送的是 ECDSA 密钥。主机密钥必须**按类型**验证和记录。

这次不要回答询问，而是通过可信路径在服务器控制台读取公钥，并自行记录。

```bash
echo "server $(on_server cat /etc/ssh/ssh_host_ecdsa_key.pub)" |
  docker exec -i sshkey-lab-client sh -c 'cat >> known_hosts'
on_client ssh-keygen -lf known_hosts
show_three -i id_ed25519 -o HostKeyAlgorithms=ecdsa-sha2-nistp256
```

```text
256 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40 server (ED25519)
256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM root@server (ECDSA)
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ecdsa-sha2-nistp256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

只有 `Server host key` 发生了变化。

**只更改用户密钥。** 创建一个新的 ECDSA 用户密钥，将它添加到服务器，然后使用它连接。

```bash
on_client ssh-keygen -q -t ecdsa -N '' -C lab-user-key-2 -f id_ecdsa
on_client cat id_ecdsa.pub | docker exec -i sshkey-lab-server \
  sh -c 'cat >> /home/lab/.ssh/authorized_keys'
show_three -i id_ecdsa
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
debug1: Server accepts key: id_ecdsa ECDSA SHA256:Yc3QrDWaZnb/Li4qHTe8DzB8vZ7E8HkIWrguG7sHvwg explicit
```

这次只有 `Server accepts key` 发生了变化。以下是汇总结果。

| 更改内容 | 密钥交换 | 主机密钥 | 用户密钥 |
|---|---|---|---|
| 无 | `mlkem768x25519-sha256` | ED25519 | ED25519 |
| 服务器上的 `KexAlgorithms` | **`curve25519-sha256`** | ED25519 | ED25519 |
| 客户端上的 `HostKeyAlgorithms` | `mlkem768x25519-sha256` | **ECDSA** | ED25519 |
| 通过 `-i` 选择的密钥 | `mlkem768x25519-sha256` | ED25519 | **ECDSA** |

不能根据其中一部分推断其他部分。请分别检查这三行。

## 步骤 7：清理

所有密钥和记录都在容器内，因此删除容器也会将它们一并删除。只删除本实验创建的名称。

```bash
docker rm -f sshkey-lab-client sshkey-lab-server
docker network rm sshkey-lab
docker image rm sshkey-lab
unset -f on_client on_server show_three
docker ps -a --filter name=sshkey-lab --format '{{.Names}}'
docker network ls --filter name=sshkey-lab --format '{{.Name}}'
```

如果最后两个命令没有打印任何内容，就说明清理完成。下载的 Ubuntu 镜像和 Docker 构建缓存仍会保留，因为其他工作可能会用到它们。

## 如果遇到问题

| 症状 | 检查内容 |
|---|---|
| `Conflict. The container name … is already in use` | 先前运行的容器仍然存在。运行步骤 7，然后从步骤 0 重新开始 |
| `Could not resolve hostname server` | 如果 `docker ps` 未列出服务器，请查看 `docker logs sshkey-lab-server` |
| `Connection refused` | 服务器刚刚重启。几秒钟后重试 |
| 步骤 2 出现 `Permission denied (publickey)` | 检查是否在步骤 1 注册了公钥：运行 `on_server ssh-keygen -lf /home/lab/.ssh/authorized_keys` |
| 粘贴后出现 `Please type 'yes', 'no' or the fingerprint` | 指纹不匹配。确认你从 `SHA256:` 开始一直复制到了末尾，并且复制的是 ED25519 指纹 |

## 验证范围

我们于 2026 年 12 月 23 日在上述环境中从头到尾按顺序运行了本页的 `bash` 代码块，并复制了输出。在两次要求输入指纹时，我们输入了前一步读取的指纹。Ubuntu 的软件包更新可能会改变 OpenSSH 的具体版本和提示文本。

## 后续步骤

- [在测验中解读输出和症状](../../../quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md)
- [SSH 远程访问](../../../networking/beginner/05-ssh-access.md)：在两台 VM 上更改真实的登录策略。
