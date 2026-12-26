# 5. 使用 SSH 远程访问

> **支持的版本**：Ubuntu Server 24.04 LTS（主要版本）、Rocky Linux 9（备选版本）
> **最后更新**：2026年12月23日

[上一课：DNS 和连接](04-dns-connectivity.md) | [课程](README.md) | [测验](../../quizzes/networking/beginner/05-ssh-access-quiz.md) | [下一课：主机安全](06-firewalls-host-security.md)

SSH 可在另一台计算机上为你提供加密终端。仅有加密还不够：客户端必须识别服务器，服务器也必须验证你的账户。更改登录策略之前，我们会分别建立这两种身份验证。

[SSH 密钥交换、主机密钥和用户密钥原理](05-ssh-access-key-principles.md)说明了连接过程中各密钥的用途，以及实际负责加密通信的是什么。如果想先通过容器（不使用 VM）观察这些过程，请从[实验](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md)开始。

## 前提条件、预期结果和恢复边界

完成第 1–4 课。客户端 `192.0.2.10/24` 和服务器 `192.0.2.20/24` 使用经过 MAC 验证、仅供内部使用的 NIC，不配置实验 DHCP、网关或上行连接。单独的 NAT/DHCP 管理 NIC 保持不变。使用普通账户，并且**在整个过程中保持服务器的虚拟机管理程序控制台打开**。你需要在服务器上拥有 sudo 权限，需要服务器普通账户密码或控制台访问权限以安装公钥，还需要现有管理连接来下载软件包。

你将安装/检查 SSH 工具、验证主机指纹、创建受口令保护的用户密钥、仅安装其公钥、验证第二次独立的纯密钥登录、检查服务器的有效配置，并撤销所做更改。以下示例仅供说明，**不是对 VM 的实际测试记录**。以下每条命令都应在指定的客户机中运行，绝不能在物理主机/文档主机上运行。遇到任何意外错误都应停止。

为两台客户机创建名为 `before-ssh-lesson` 的快照。安装前记录现有 SSH 监听器以及服务/socket 状态。快照是软件包/依赖项变更的完整回滚方式；卸载软件包并不等同于精确还原。不要为了让实际环境符合示例而替换现有密钥或配置文件。

## 1. 找到客户端和服务器

**SSH 客户端**是你用于连接的 `ssh` 命令。**SSH 服务器**是等待连接的 `sshd`，通常监听 TCP 22 端口。**主机密钥**属于服务器，用于证明服务器身份。**用户密钥**属于你，用于证明你有权使用某个账户。指纹是公钥的简短表示形式，适合通过可信渠道进行比对。

**两台客户机，普通用户；先检查：**

```bash
hostname
cat /etc/os-release
ip -br link
ip -4 -br address
command -v ssh
```

将 NIC 的 MAC 地址与虚拟机管理程序记录比对，并确认角色地址。在客户端上，`ip -4 route get 192.0.2.20` 应选择实验 NIC，源地址为 `.10`；有关如何解读，请参阅第 2 课。

**Ubuntu 服务器，普通用户；先记录状态，仅在缺少时安装：**

```bash
dpkg-query -W openssh-server
systemctl status ssh.service ssh.socket --no-pager
```

如果未安装，请运行 `sudo apt update`，然后运行 `sudo apt install openssh-server`。Ubuntu 24.04 安装可使用 `ssh.socket` socket 激活；`ssh.service` 仍是服务名称。检查两者，而不是禁用 socket。本课保留现有监听地址/端口，因此不需要更改 socket 绑定。

**Rocky 服务器，普通用户；先记录状态，仅在缺少时安装：**

```bash
rpm -q openssh-server
systemctl status sshd.service --no-pager
```

如果未安装，请运行 `sudo dnf install openssh-server`。在 Ubuntu 客户端上，工具由 `openssh-client` 提供；在 Rocky 客户端上，则由 `openssh-clients` 提供。如果缺少，请按照第 1 课中的发行版软件包管理程序安装相应软件包。检查事务；不要为 OpenSSH 添加软件仓库。

在**服务器**上确认发行版后，设置一个服务变量：

```bash
# Ubuntu server only:
SSH_UNIT=ssh.service
```

```bash
# Rocky server only:
SSH_UNIT=sshd.service
```

**服务器，普通用户在标明处调用 sudo：**

```bash
sudo /usr/sbin/sshd -t
sudo systemctl start "$SSH_UNIT"
systemctl cat "$SSH_UNIT"
systemctl status "$SSH_UNIT" --no-pager
sudo ss -ltnp 'sport = :22'
```

`sshd -t` 会检查配置和密钥是否正常；成功时通常不显示任何内容。验证出错后不要启动/重新加载服务。`start` 只影响当前运行状态，不会启用开机启动。`systemctl cat` 会显示单元和覆盖配置：本流程假定使用常规配置路径。如果自定义的 `ExecStart`/环境选项提供了 `-f` 或 `-o`，后续验证/有效配置检查也要使用相同选项，而不是测试其他配置。监听 `0.0.0.0:22`/`[::]:22` 的范围大于实验地址；它并不限制来源。此处不要更改网络绑定，因为这可能会断开管理访问。第 6 课会按来源和接口限制实验流量。

如果防火墙当前阻止实验连接，请仅完成第 6 课中**与之匹配的防火墙分支**，允许 `.10` 到 `.20` 的 TCP 22 流量，然后返回本课。保持控制台访问，不要关闭防火墙。“Connection refused”通常表示没有监听器/连接被拒绝；超时则可能表示流量被过滤或路径故障。按照第 4 课的证据检查顺序进行排查。

## 2. 通过服务器控制台验证主机密钥

**服务器虚拟机管理程序控制台，普通用户调用 sudo：**

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

记录完整的 `SHA256:...` 指纹，并记录这是 **ED25519 主机密钥**。此路径指向公钥，不是你之后创建的用户密钥。绝不要输出或复制 `/etc/ssh/ssh_host_ed25519_key` 及其私钥。此路径假定客户机使用常规的非 FIPS 基线；如果加密策略禁止使用 Ed25519，应采用获准的算法路径，而不是禁用安全策略。

**客户端，普通用户：**

```bash
SSH_LAB_DIR=$(mktemp -d "$HOME/network-beginner-ssh.XXXXXX")
printf '%s\n' "$SSH_LAB_DIR"
read -r -p 'Normal account name on the server: ' SERVER_USER
```

记录目录和账户；如果创建失败、路径为空或账户是 root，则停止。此私有目录用于存放专用课程密钥和主机记录，不会改动现有的 `~/.ssh` 客户端文件。

**客户端，普通用户：**

```bash
ssh -o HostKeyAlgorithms=ssh-ed25519 \
  -o UserKnownHostsFile="$SSH_LAB_DIR/known_hosts" \
  -o StrictHostKeyChecking=ask \
  "$SERVER_USER@192.0.2.20"
```

首次出现主机密钥提示时，将**完整指纹**与服务器控制台上的指纹比对。只有完全匹配时才输入 `yes`。如果不匹配，请停止并检查 VM/地址；不要禁用主机密钥检查，也不要盲目删除已保存的记录。`ssh-keyscan` 可以收集密钥，但仅凭它本身无法证明密钥提供者的身份。

如果允许密码登录，请输入**服务器账户密码**，并在远程运行 `hostname`、`whoami` 和 `printf '%s\n' "$SSH_CONNECTION"`，然后运行 `exit` 返回客户端。`SSH_CONNECTION` 包含客户端 IP/端口和服务器 IP/端口；预期实验地址为 `.10` 和 `.20`。保持独立的虚拟机管理程序控制台可用。如果密码登录已经禁用，主机密钥验证仍可在身份验证失败前完成；此时可使用下文的控制台安装替代方法，不要启用密码登录。

## 3. 创建用户密钥并准备服务器权限

**客户端，普通用户，使用同一个 shell：**

```bash
ssh-keygen -t ed25519 -a 64 -f "$SSH_LAB_DIR/id_ed25519" \
  -C "network-beginner-$(basename "$SSH_LAB_DIR")"
ssh-keygen -lf "$SSH_LAB_DIR/id_ed25519.pub"
ls -l "$SSH_LAB_DIR"
```

输入一个非空口令，并输入两次。它会加密磁盘上的私钥，不是服务器账户密码。`-a 64` 用于设置密钥派生工作因子。`id_ed25519` 保留在客户端；只有 `id_ed25519.pub` 会传到服务器。唯一的目录可避免意外替换现有密钥。如果出现意料之外的覆盖提示，请停止，不要回答 yes。

安装之前，为 `SERVER_USER` 中的**同一个服务器普通账户**准备恢复记录。

**服务器控制台，以该普通账户登录：**

```bash
SERVER_NOTE=$(mktemp -d "$HOME/network-beginner-ssh-state.XXXXXX")
printf '%s\n' "$SERVER_NOTE"
stat -c '%a %U %n' "$HOME"
ls -ld "$HOME/.ssh" "$HOME/.ssh/authorized_keys"
```

如果目录创建失败或输出的路径为空，则停止。记录新路径和原始主目录权限。全新账户的 `.ssh` 或 `authorized_keys` 不存在属于正常情况；记录哪些路径原本不存在。如果它们存在，使用 `stat -c '%a %U %n'` 记录其数字权限，并检查所有权。如果其中任何一个是符号链接、所有者不是当前用户、具有意外 ACL，或由其他系统管理，请停止并处理所有权问题，不要递归更改权限。

如果 `authorized_keys` 已存在，**服务器普通用户**运行：`cp -p -- "$HOME/.ssh/authorized_keys" "$SERVER_NOTE/authorized_keys.before"`，在新目录中创建备份。更改 `.ssh` 权限前，也要记录其权限。仅在 `.ssh` 不存在时使用 `mkdir -m 700 -- "$HOME/.ssh"` 创建。对此账户，使用 `chmod go-w "$HOME"` 和 `chmod 700 "$HOME/.ssh"`；记录原始权限，以便还原。OpenSSH 的严格检查会拒绝所有权不安全或组/其他用户可写的路径。不要使用递归 `chmod`，也不要移动他人的密钥。

## 4. 安装公钥并验证纯密钥访问

**客户端，普通用户：**

```bash
ssh-copy-id -i "$SSH_LAB_DIR/id_ed25519.pub" \
  -o UserKnownHostsFile="$SSH_LAB_DIR/known_hosts" \
  -o StrictHostKeyChecking=yes \
  "$SERVER_USER@192.0.2.20"
```

`ssh-copy-id` 使用现有的身份验证方式，将选定的公钥追加到服务器账户的 `~/.ssh/authorized_keys`；它不会复制你的私钥。查看添加的密钥数量。它应添加你的这一把密钥，或报告该密钥已经安装。不要使用强制模式来添加重复项。

**密码/引导 SSH 不可用时的控制台替代方法**：在客户端上，仅显示 `cat "$SSH_LAB_DIR/id_ed25519.pub"` 的内容。在服务器控制台上以目标用户身份打开 `nano "$HOME/.ssh/authorized_keys"`，并**追加完整的一行公钥**，保留原有行。保存后，将 `ssh-keygen -lf "$HOME/.ssh/authorized_keys"` 的结果与客户端用户密钥指纹进行比对。这不是第 2 步中的主机密钥指纹。

**服务器控制台，目标普通用户：**

```bash
chmod 600 "$HOME/.ssh/authorized_keys"
ls -ld "$HOME" "$HOME/.ssh"
ls -l "$HOME/.ssh/authorized_keys"
ssh-keygen -lf "$HOME/.ssh/authorized_keys"
```

预期所有者是目标账户，`.ssh` 权限是私有的，并且新增公钥的指纹会出现在已有条目中。在启用 SELinux 的 Rocky 上，如果标准主目录路径的标签不正确，也要运行 `sudo restorecon -v "$HOME/.ssh" "$HOME/.ssh/authorized_keys"`；第 6 课会解释为什么 Unix 权限并非全部安全策略。

**客户端控制台 A，普通用户；启动并保持此会话：**

```bash
ssh -i "$SSH_LAB_DIR/id_ed25519" -o IdentitiesOnly=yes \
  -o PreferredAuthentications=publickey \
  -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no \
  -o ControlMaster=no -o ControlPath=none \
  -o UserKnownHostsFile="$SSH_LAB_DIR/known_hosts" \
  -o StrictHostKeyChecking=yes "$SERVER_USER@192.0.2.20"
```

系统提示输入私钥口令是预期行为。此纯密钥测试不应提示输入远程账户密码。`IdentitiesOnly` 会限制提供的密钥；禁用连接共享可确保测试的是一次全新的身份验证，而不是复用多路复用会话。

在该**远程服务器会话**中运行 `whoami` 和 `printf '%s\n' "$SSH_CONNECTION"`，并保持会话打开。现在打开**客户端控制台 B**，将 `SSH_LAB_DIR` 设为记录的准确客户端目录，并将 `SERVER_USER` 设为同一账户，然后重复运行上面的**完整纯密钥命令**。再次确认账户以及 `.10`→`.20` 的连接。只有第二次独立登录成功，才算通过此关。

如果你已经通过**管理 NIC**使用 SSH，那么在禁用服务器范围的密码身份验证之前，必须对每个需要继续使用的管理账户/路径重复纯密钥测试。仅有一个现存会话还不够。如果无法验证某条必需路径，请保留当前身份验证策略并完成准备工作；NIC 的 IP 地址保持不变，并不能保证登录访问也保持不变。

## 5. 加强安全设置前检查配置优先级

**服务器控制台，普通用户调用 sudo：**

```bash
sudo cat /etc/ssh/sshd_config
sudo ls -la /etc/ssh/sshd_config.d
sudo grep -RnsE '^[[:space:]]*(Include|Match|PasswordAuthentication|KbdInteractiveAuthentication|PermitRootLogin|PubkeyAuthentication|AuthenticationMethods|AuthorizedKeysFile)' \
  /etc/ssh/sshd_config /etc/ssh/sshd_config.d
```

阅读实际包含的文件，包括 `Include` 指定的其他路径；`grep` 只是辅助工具，不是完整的解析器。OpenSSH 通常会采用某个关键字**首次读取到的值**。包含文件在 `Include` 出现的位置进行处理，通配文件名按字典序排列。匹配的 `Match` 块可以覆盖针对该连接的全局值；对适用的 Match 配置，顺序也同样重要。较晚加载的 `99-...conf` 文件并不是可靠的覆盖方式。

本练习使用一个**全新的、仅包含全局配置的 drop-in 文件**，因此主文件的全局部分必须包含有效的 `/etc/ssh/sshd_config.d/*.conf` Include。确认没有更早的配置项会覆盖它。不要在本课程的 drop-in 文件中加入 `Match` 块，也不要编辑无关的包含文件来强行改变优先级。如果已安装的配置布局无法按预期支持新文件，请停止加强安全设置的步骤，并调查配置的所有者/布局，同时保持现有访问正常。

**服务器控制台；在此 shell 中重新设置目标账户：**

```bash
read -r -p 'Normal SSH account on this server: ' SERVER_USER
SSH_CASE="user=$SERVER_USER,addr=192.0.2.10,host=net-client,laddr=192.0.2.20,lport=22"
sudo /usr/sbin/sshd -T -C "$SSH_CASE"
```

`-T` 会输出有效配置；`-C` 会提供一个假设的连接，以便评估 Match 规则。`host` 表示发起连接的主机，用于主机名匹配，而不是服务器主机名。本课程不依赖按主机名匹配的规则；如果你的配置依赖此类规则，请使用 sshd 实际评估的名称。检查 `pubkeyauthentication`、`passwordauthentication`、`kbdinteractiveauthentication`、`permitrootlogin`、`authenticationmethods` 和 `authorizedkeysfile`。即使配置有效，`AllowUsers`、`DenyUsers`、组限制、PAM 或账户状态仍可能导致你的账户被拒绝。

在添加任何配置前，保存有效配置基线：

```bash
sudo /usr/sbin/sshd -T -C "$SSH_CASE" > "$SERVER_NOTE/effective.before"
sudo /usr/sbin/sshd -T -C \
  'user=root,addr=192.0.2.10,host=net-client,laddr=192.0.2.20,lport=22' \
  > "$SERVER_NOTE/root-effective.before"
```

使用实际的来源/本地地址和账户，为任何现有管理 SSH 路径记录等效的基线。实际管理端点不应被任何示例地址取代。

## 6. 添加一个自有策略文件，验证、重新加载并重新测试

只有在第二次纯密钥登录以及必需的管理路径测试均成功后，才能继续。这些设置会更改**服务器范围的身份验证**，但仍受有效 Match 规则约束；它们不会更改 NIC 配置。

**服务器控制台，普通用户调用 sudo；以独占方式创建文件：**

```bash
sudo sh -c 'umask 077; set -C; : > /etc/ssh/sshd_config.d/00-network-beginner.conf'
sudoedit /etc/ssh/sshd_config.d/00-network-beginner.conf
```

`set -C` 会拒绝覆盖现有文件。如果失败，请停止：没有恢复记录时，不要编辑或删除之前的尝试。仅将以下**配置文本**写入刚创建的文件：

```text
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
```

仅设置 `PasswordAuthentication no` 并不会禁用类似密码的键盘交互式/PAM 身份验证。保留普通用户的密钥登录并使用 sudo，可避免直接通过 SSH 以 root 登录。不要全局禁用 PAM。

**服务器控制台，普通用户调用 sudo：**

```bash
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T -C "$SSH_CASE"
sudo /usr/sbin/sshd -T -C \
  'user=root,addr=192.0.2.10,host=net-client,laddr=192.0.2.20,lport=22'
```

仅当语法检查通过，且预期连接显示 `pubkeyauthentication yes`、密码和键盘交互式身份验证均为 `no`，并且 `permitrootlogin no` 时，才能继续。对必需的管理路径重复进行有效配置检查。如果更早的设置或 Match 规则优先生效，**不要重新加载**：仅移除你新建的文件，验证还原后的配置，然后调查优先级问题。随意重命名文件并不能解决问题。

**服务器控制台，普通用户调用 sudo：**

```bash
sudo systemctl reload "$SSH_UNIT"
systemctl status "$SSH_UNIT" --no-pager
sudo journalctl -u "$SSH_UNIT" -b -n 30 --no-pager
```

重新加载会要求运行中的守护进程重新读取配置。这不是防火墙重新加载，也不会更改 socket 绑定。保持控制台和原有会话打开，然后使用第 4 步创建**另一次全新的客户端纯密钥登录**，并重新检查管理 SSH 路径。旧的已验证会话仍然存在，并不能证明新登录可用。

## 完成和精确恢复

成功的标准包括：主机指纹已验证、专用的口令保护用户密钥已创建、所有权/权限正确、加强安全设置前完成第二次全新的登录、相关账户/路径的 `-T -C` 结果符合预期，以及**重新加载之后**仍能成功进行全新登录。说明身份验证失败与 TCP 连接被拒绝有何不同。

通过**服务器控制台**练习回滚策略：

```bash
sudo rm -i -- /etc/ssh/sshd_config.d/00-network-beginner.conf
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T -C "$SSH_CASE" > "$SERVER_NOTE/effective.restored"
diff -u "$SERVER_NOTE/effective.before" "$SERVER_NOTE/effective.restored"
sudo /usr/sbin/sshd -T -C \
  'user=root,addr=192.0.2.10,host=net-client,laddr=192.0.2.20,lport=22' \
  > "$SERVER_NOTE/root-effective.restored"
diff -u "$SERVER_NOTE/root-effective.before" "$SERVER_NOTE/root-effective.restored"
```

确认只删除你创建的文件。没有 diff 输出表示普通账户的有效配置与基线一致；还要检查 root 和已记录的管理连接情况。如果其他管理员/配置管理器在此期间更改了状态，应调查差异，而不是还原整个旧目录。只有语法检查和预期的还原值均通过后，才能重新加载 `$SSH_UNIT`，然后验证一次新的登录。如果加强安全设置后新登录失败，同样可以通过此控制台流程恢复。

如果要保留本课程的加强安全设置，可以在满足相同验证关卡后重新应用自有 drop-in 文件。否则，按以下顺序完成清理：

1. **服务器目标账户**：用 nano 打开 `~/.ssh/authorized_keys`，仅删除通过课程注释和已记录的用户密钥指纹确定的那一行密钥。保留所有无关密钥。如果该文件原本存在，请与 `"$SERVER_NOTE/authorized_keys.before"` 比对。恢复已记录的数字权限。如果文件原本不存在且现在为空，则仅删除这个空文件；只有 `.ssh` 是你创建的且目录为空时，才使用 `rmdir` 删除它。在这些路径原本存在的情况下，恢复记录的主目录/`.ssh` 权限。对于共享账户，应协调并处理并发变更，不要用备份覆盖它们。
2. **客户端**：关闭课程会话并撤销公钥后，使用 `rm -i` 仅删除记录的 `SSH_LAB_DIR` 中的 `id_ed25519`、`id_ed25519.pub` 和 `known_hosts`，然后运行 `rmdir "$SSH_LAB_DIR"`。如果存在额外文件，请检查其确切名称；不要使用递归删除。现有客户端 SSH 文件从未被替换。
3. **服务器**：确认无误后，从 `SERVER_NOTE` 中删除本课确切创建的基线/备份文件，然后删除该空目录。记录你创建的任何管理基线文件名，以便明确清理。
4. 仅当你更改过服务/socket 的**已记录**运行时状态，并且后续课程不再需要 SSH 时，才还原该状态。如果 Ubuntu 的 socket 激活原本处于活动状态，请保留该 socket；不要仅仅因为服务最初处于非活动状态就禁用它。如果你新安装了软件包，保留它们以供后续课程使用是合理的；完整的软件包回滚应使用快照，这也会丢弃客户机之后的工作。

## 主要参考资料

核查日期：2026年9月15日：

- [Ubuntu Server OpenSSH](https://documentation.ubuntu.com/server/how-to/security/openssh-server/)：安装、`ssh.service` 和包含文件优先级。
- [Ubuntu 24.04 发行说明](https://discourse.ubuntu.com/t/noble-numbat-release-notes/39890)：OpenSSH socket 激活和 socket 配置生成器。
- [Rocky Linux OpenSSH 密钥设置](https://docs.rockylinux.org/9/guides/security/ssh_public_private_keys/)：Rocky 的 OpenSSH 工作流程。
- [OpenSSH `ssh`](https://man.openbsd.org/ssh)、[`ssh-keygen`](https://man.openbsd.org/ssh-keygen)、[`sshd`](https://man.openbsd.org/sshd) 和 [`sshd_config`](https://man.openbsd.org/sshd_config)：身份、密钥、验证、Include/Match 和有效设置。
- [Ubuntu 24.04 `ssh-copy-id`](https://manpages.ubuntu.com/manpages/noble/man1/ssh-copy-id.1.html)：选定密钥的安装和现有密钥处理。

[测验](../../quizzes/networking/beginner/05-ssh-access-quiz.md) | [继续学习主机安全](06-firewalls-host-security.md)
