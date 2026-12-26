# SSH 密钥交换、主机密钥和用户密钥原理

> **支持的版本**：OpenSSH 10.2（实验中使用）。这些原理通常适用于 SSH 协议 2.0
> **最后更新**：2026 年 12 月 23 日

[使用 SSH 远程访问](05-ssh-access.md) | [课程](README.md) | [实验](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md) | [测验](../../quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md)

运行一次 `ssh server` 时，会用到三次公钥密码学。这三次都涉及“密钥”，但保护的对象各不相同。

| 部分 | 它回答的问题 | 它保护的内容 |
|---|---|---|
| **密钥交换** | 窃听者能读到内容吗？ | 会话内容 |
| **主机密钥** | 这真的是我想连接的服务器吗？ | 服务器身份 |
| **用户密钥** | 发起连接的人是获准登录的用户吗？ | 账户访问权限 |

读完本页后，你就能在 `ssh -v` 输出中找到这三个部分，并判断连接失败时停在哪一步。有关准备服务器和注册密钥的步骤，请参阅[使用 SSH 远程访问](05-ssh-access.md)。

## 开始之前：签名和指纹

- **密钥对**由一把私钥和一把公钥组成，两者共同生成。只有所有者持有私钥，任何人都可以看到公钥。
- **签名**由私钥生成，并用公钥验证。如果验证成功，就说明持有这把公钥另一半的人签署了这段内容。私钥永远不会发送给对方。
- **指纹**是公钥的短哈希值（`SHA256:…`），用于代替长密钥进行比对。
- 密钥有多种**类型**，例如 ED25519、ECDSA 和 RSA。这些是签名方法的名称。`curve25519` 看起来相似，但它是一种密钥交换方法。

在 SSH 中，主机密钥和用户密钥都是**签名密钥**，不会用于加密内容。

## 连接顺序

![SSH 连接的四个步骤。1 协商：双方交换版本和算法列表。2 密钥交换：双方只交换临时密钥的公开值，并推导出相同的会话密钥。3 服务器检查：服务器使用主机私钥签名，客户端将密钥与 known_hosts 比对。从这一步起，会话密钥开始加密流量。4 登录：客户端使用用户私钥签名，服务器检查 authorized_keys。](../../.gitbook/assets/en-networking-beginner-05-ssh-access-key-principles-0.svg)

图中把步骤 2 和步骤 3 分开表示，但服务器会在**同一个回复**中发送临时公钥值、主机公钥和签名（[RFC 4253，第 8 节](https://www.rfc-editor.org/rfc/rfc4253#section-8)）。

## 1. 版本和算法协商

TCP 连接建立后，双方各自公布版本。然后交换支持的算法列表。每个项目都有**单独的列表**，例如密钥交换、主机密钥和密码算法。

选择规则很简单：从**客户端列表的开头开始检查，选择服务器也支持的第一个算法**（[RFC 4253，第 7.1 节](https://www.rfc-editor.org/rfc/rfc4253#section-7.1)）。如果双方没有任何共同算法，连接就会在此处报错并结束，例如出现 `no matching key exchange method found`。这时还远未检查任何密码或密钥。

```text
debug1: kex: algorithm: mlkem768x25519-sha256      ← key exchange method chosen
debug1: kex: host key algorithm: ssh-ed25519       ← host key signature method chosen
```

`kex` 是 key exchange（密钥交换）的缩写。此时还不会决定用户密钥的类型；它会在步骤 4 中单独确定。

## 2. 密钥交换：生成会话密钥

现在双方需要一个秘密值来加密通信。直接发送秘密值会让窃听者得知它。密钥交换让双方能够**在不发送秘密值的情况下得到相同的秘密值**。

1. 客户端和服务器各自为这次连接生成一个临时密钥。
2. 双方只发送可以公开的值。
3. 双方各自将自己的秘密值与对方的公开值结合，得到相同的结果。只看到公开值的人无法计算出这个结果。

这是对经典 Diffie-Hellman 系列方法的描述。如今的默认方法 `mlkem768x25519-sha256` 还加入了第二种方法（ML-KEM），并将两种方法的结果混合起来。数学原理有所不同，但结果相同：只有双方知道这个秘密值。

**会话密钥**由这个秘密值推导而来。它们才是真正用于加密通信的密钥，每个方向各有一把；连接结束时，这些密钥会被丢弃。

临时密钥还有一项好处。如果服务器的主机私钥或你的用户私钥日后泄露，仅凭这一点**无法解密之前录制的会话**。这项特性称为前向保密（[RFC 4251，第 9.3.7 节](https://www.rfc-editor.org/rfc/rfc4251#section-9.3.7)）。

### 仅有密钥交换为何还不够

密钥交换无法告诉你对方**是谁**。中间人可以与你进行一次密钥交换，再与服务器进行另一次密钥交换。两个连接都经过加密，但通信内容仍然会泄露。因此需要步骤 3。

## 3. 主机密钥：检查服务器

服务器会保留初次设置时生成的**主机密钥**。通常每种类型各有一对，服务器会使用协商时选定的类型。服务器会在密钥交换回复中一并发送主机公钥和签名。签名的内容是一个哈希值，它涵盖双方的版本、算法列表、主机公钥、临时公钥值以及刚刚生成的秘密值。

客户端会检查两件事。

1. **签名有效吗？** 这能证明对方持有这把主机密钥对应的私钥，并参与了**这一次密钥交换**。中间人与双方各自使用不同的临时值，因此无法重复利用真实服务器的签名。
2. **这把密钥属于我认识的那台服务器吗？** 光靠签名无法判断。假服务器也能用自己的密钥正确签名。因此，客户端会将这把密钥与 `known_hosts` 中的记录比对。

### 首次连接时建立信任

对于从未连接过的服务器，客户端没有相关记录，因此 ssh 会询问你。

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])?
```

不检查就输入 `yes`，意思是“**这次先信任它，以后都与这把密钥比对**”。这称为 TOFU（首次使用时信任）。它仍能阻止仅仅进行窃听的人。但如果有人恰好在首次连接时充当中间人，你记录下来的就会是假服务器的密钥。

你可以提前通过**SSH 以外的途径**获取指纹来避免这个问题，例如通过服务器控制台，或使用管理员提供给你的值。将指纹粘贴到 `[fingerprint]` 提示符处，只有当它与服务器发送的指纹相同时，ssh 才会连接。通过同一网络路径运行 `ssh-keyscan` 获得的值并不能作为证据，因为中间人也能篡改它返回的内容。

### 主机密钥发生变化时

如果收到的密钥与记录不同，ssh 会发出 `REMOTE HOST IDENTIFICATION HAS CHANGED!` 警告并停止连接。可能的原因有好几种。

- 服务器重新安装了，或者重新生成了主机密钥。
- 现在有另一台服务器使用了相同的名称或 IP 地址。这在云环境中很常见。
- 服务器没有变化，但它发送的主机密钥**类型**不在 `known_hosts` 中。在这种情况下，输出会显示记录中的密钥类型，例如 `Offending ED25519 key`。
- 有人在中间。

**ssh 无法判断究竟是哪种情况。** 必须由人来做出判断。首先通过其他途径验证新指纹；只有确认无误后，才使用 `ssh-keygen -R servername` 删除旧记录。先删除记录，或通过 `StrictHostKeyChecking no` 关闭检查，也会放过警告原本要阻止的情况。

检查完成后，双方就开始使用会话密钥。在 `ssh -v` 中，`SSH2_MSG_NEWKEYS` 行标记了这个时刻。到这里为止，**用户密钥还没有发送给服务器**。输出顶部附近的 `identity file` 行，只表示 ssh 正在你的电脑上查找密钥文件。`type -1` 表示无法从那里加载公钥，例如文件不存在。

## 4. 用户密钥：通过加密信道登录

现在轮到服务器进行检查。OpenSSH 的 `ssh` 通常按以下步骤进行（[RFC 4252，第 7 节](https://www.rfc-editor.org/rfc/rfc4252#section-7)）。

1. 客户端发送公钥并询问：“我可以使用这把密钥登录吗？” → `Offering public key`
2. 服务器在该账户的 `authorized_keys` 中查找这把密钥，并回答：“可以，证明给我看。” → `Server accepts key`
3. 客户端使用私钥签名并发送签名。签名内容包括这次连接的**会话标识符**和账户名称。
4. 服务器使用公钥验证签名。→ `Authenticated to`

会话标识符来自步骤 2 中的密钥交换，因此每次连接都不相同。收到你签名的假服务器无法将它拿去向另一台服务器验证。密码则不同：密码会通过加密信道传输，但另一端的服务器会收到密码本身。

## 常见误解

**“用户密钥会加密通信。”** 不会。真正加密通信的是步骤 2 中生成的会话密钥。即使你使用密码登录，通信也照样会加密。在[实验的步骤 5](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md)中，你可以看到，即使用户密钥遭到拒绝，连接也已经开始加密。

**“登录时会把我的私钥发送给服务器。”** 不会。发送给服务器的是公钥和签名。如果有人索要你的私钥文件，或者让你把它上传到服务器，那么这种指示就是错的。

**“`known_hosts` 和 `authorized_keys` 是类似的文件。”** 它们的检查方向恰好相反。

| | `known_hosts` | `authorized_keys` |
|---|---|---|
| 位置 | 客户端上的 `~/.ssh/known_hosts` | 服务器账户中的 `~/.ssh/authorized_keys` |
| 包含内容 | 服务器的**主机公钥** | 用户的**用户公钥** |
| 谁检查 → 检查谁 | 客户端 → 服务器 | 服务器 → 用户 |
| 如果为空 | 像面对新服务器一样发出询问 | `Permission denied (publickey)` |

这两个文件都只保存公钥，但**并非任何人都可以编辑它们**。任何能在 `authorized_keys` 中添加一行的人，都可以登录该账户。

## 判断连接停在哪一步

| 屏幕或 `ssh -v` 显示的内容 | 停止步骤 | 首先检查 |
|---|---|---|
| `no matching key exchange method found` | 1. 协商 | 双方各自支持的密钥交换方法 |
| `The authenticity of host … can't be established` | 3. 服务器检查 | 通过其他途径获得的指纹 |
| `REMOTE HOST IDENTIFICATION HAS CHANGED!` | 3. 服务器检查 | 新指纹及密钥变化的原因；`Offending` 后面的密钥类型 |
| `Permission denied (publickey)`，且没有 `Offering` | 4. 登录 | 客户端是否找到了可供发送的密钥（`-i` 路径、配置） |
| 有 `Offering`，但没有 `Server accepts key` | 4. 登录 | 服务器上的账户和 `authorized_keys`、文件权限、允许的密钥类型 |

在最后一种情况下，客户端无法知道密钥被拒绝的原因。请在服务器上查找原因；要看到相关信息，可能需要将 `LogLevel` 提高到 `VERBOSE` 或更高。如果服务器也允许使用密码登录，ssh 可能会提示输入密码，而不是立即失败。

## 后量子密码学：三个部分分别变化 {#post-quantum}

足够强大的量子计算机可以破解如今广泛使用的公钥密码学。目前还不存在这样的计算机。SSH 正在转向新方法，**三个部分各自独立变化**。

| 部分 | 后量子方法示例 | OpenSSH 中默认启用的版本 | 是否紧急？ |
|---|---|---|---|
| 密钥交换 | `mlkem768x25519-sha256` | 从 9.0 开始默认使用后量子方法。此方法从 9.9 开始启用，并从 10.0 开始成为首选 | 首先处理 |
| 主机密钥、用户密钥 | `ssh-mldsa44-ed25519` | 10.6 | 稍后处理 |

**密钥交换要优先处理，因为存在“现在窃取，以后解密”的风险。** 今天录制的通信可能会被保存下来，并在未来解密，因此只有现在就进行更改，今天的通信才有保障。从 OpenSSH 10.1 开始，如果使用的是经典密钥交换方法，ssh 会提示 `connection is not using a post-quantum key exchange algorithm`。这并不是让你断开连接，而是表示服务器上的 OpenSSH 版本过旧，或者其配置未包含后量子方法；请检查具体是哪种情况。

**签名密钥就没那么紧急。** 签名只在连接时验证。即使将来有人能够伪造签名，也无法进入已经结束的连接。在这类计算机出现之前完成迁移就足够了（[OpenSSH 的说明](https://www.openssh.org/pq.html)）。

这篇[在 EC2 上进行测量的博客文章（韩文）](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/)提供了一个不同部分分别迁移的真实案例。在一台 Amazon Linux 2023 服务器（OpenSSH 9.9p1，t4g.small）上，更改加密策略后，密钥交换从 `curve25519-sha256` 变为 `mlkem768x25519-sha256`。主机密钥仍为 `ssh-ed25519`，而后量子用户密钥类型仍未列入允许列表（[原始测量数据](https://github.com/Atom-oh/tech-blog/blob/9f41d92/assets/data/ec2-post-quantum-ssh-login-key/measured/al2023-kex.txt)）。

有关如何在 EC2 上注册新密钥以及哪些方法会失败，请参阅文章中的[注册途径](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/#routes)。有关现在需要更改什么、哪些事情可以稍后处理，请参阅其中的[决策表](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/#decision)。

## 检查理解情况

一位同事换了新笔记本电脑，并且安全地只迁移了自己的用户私钥，没有迁移 `known_hosts`。当他们连接每天都在使用的服务器时，会有什么变化？

<details>
<summary>显示答案</summary>

由于新笔记本电脑没有该服务器的记录，ssh 会像从未见过这台服务器一样询问其主机密钥。他们验证指纹并作出回应后，就可以正常登录。服务器的 `authorized_keys` 中仍然有这个用户密钥。这说明这两个文件的检查方向相反。

</details>

## 动手试试

- [SSH 密钥交换、主机密钥和用户密钥实验](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md)：通过两个容器阅读 `ssh -v` 输出，并更改主机密钥和 `authorized_keys`。
- [在测验中解读输出和症状](../../quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md)

## 本页范围

本页介绍使用公钥登录的 SSH 连接，不涵盖 SSH 证书（CA）、代理转发、硬件安全密钥或端口转发。示例输出来自实验环境中的 OpenSSH 10.2p1，不同版本的措辞可能有所差异。

## 参考资料

- 协议：[RFC 4251 架构](https://www.rfc-editor.org/rfc/rfc4251) · [RFC 4252 身份验证](https://www.rfc-editor.org/rfc/rfc4252) · [RFC 4253 传输层](https://www.rfc-editor.org/rfc/rfc4253)
- OpenSSH 手册：[ssh(1)](https://man.openbsd.org/ssh.1) · [ssh_config(5)](https://man.openbsd.org/ssh_config.5) · [sshd(8)](https://man.openbsd.org/sshd.8) · [ssh-keygen(1)](https://man.openbsd.org/ssh-keygen.1)
- OpenSSH：[后量子密码学](https://www.openssh.org/pq.html) · [发行说明](https://www.openssh.com/releasenotes.html)
- 测量结果和迁移决策：[EC2 后量子 SSH 登录密钥（韩文）](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/)
