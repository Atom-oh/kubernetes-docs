# SSH 密钥交换、主机密钥和用户密钥原理测验

> **最后更新**：2026年12月23日

[课程](../../../networking/beginner/05-ssh-access-key-principles.md) | [实验](../../../labs/networking/beginner/05-ssh-access-key-principles-lab.md) | [课程目录](../../../networking/beginner/README.md)

练习阅读输出和症状，并判断它们与密钥交换、主机密钥还是用户密钥有关。指纹已缩短，例如 `SHA256:AAAA…`。

1. 连接失败了。以下是 `ssh -v` 输出中的重要行。哪种解释正确？

   ```text
   debug1: Host 'server' is known and matches the ED25519 host key.
   debug1: SSH2_MSG_NEWKEYS received
   debug1: Offering public key: id_ed25519 ED25519 SHA256:BBBB… explicit
   lab@server: Permission denied (publickey).
   ```

   - A) 客户端停止连接，因为服务器发送的主机密钥与记录不符。
   - B) 加密通道已建立，但服务器没有接受用户密钥。
   - C) 用户密钥被拒绝，因此没有生成会话密钥，流量也未加密。
   - D) 双方没有共同支持的密钥交换方法，因此协商失败。

<details>
<summary>显示答案</summary>

**答案：B) 加密通道已建立，但服务器没有接受用户密钥。**

**解释：**
第一行表明服务器检查通过，`NEWKEYS` 表明会话密钥已开始使用。之后提供的用户密钥没有得到 `Server accepts key` 的响应。接下来检查服务器上的账户、`authorized_keys`、文件权限和允许的密钥类型。会话密钥会加密流量，因此即使用户密钥被拒绝，流量仍然是加密的。

</details>

2. 你在服务器控制台上运行了 `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`，并读取了一个指纹。连接日志中的哪一行应该显示相同的指纹？

   - A) `Offering public key: id_ed25519 ED25519 SHA256:…`
   - B) `Server accepts key: id_ed25519 ED25519 SHA256:…`
   - C) 三行都会显示，因为一次连接只使用一个密钥。
   - D) `Server host key: ssh-ed25519 SHA256:…`

<details>
<summary>显示答案</summary>

**答案：D) `Server host key: ssh-ed25519 SHA256:…`**

**解释：**
`/etc/ssh/ssh_host_…` 是服务器的主机密钥。A 和 B 显示的是客户端提供的用户密钥的指纹，该指纹应与 `ssh-keygen -lf id_ed25519.pub` 的结果相符。它们都是 ED25519，因此仅凭类型容易造成误判。要看指纹出现在哪一行。

</details>

3. 一台直到昨天还正常工作的服务器现在显示 `REMOTE HOST IDENTIFICATION HAS CHANGED!`。你首先应该怎么做？

   - A) 通过 SSH 以外的途径获取新指纹，并将其与警告中的指纹进行比较。
   - B) 用 `ssh-keygen -R` 删除旧记录，重新连接并输入 `yes`。
   - C) 仅针对这台服务器设置 `StrictHostKeyChecking no`，然后连接。
   - D) 创建新的用户密钥，并将其登记到 `authorized_keys` 中。

<details>
<summary>显示答案</summary>

**答案：A) 通过 SSH 以外的途径获取新指纹，并将其与警告中的指纹进行比较。**

**解释：**
ssh 无法区分重新安装的服务器和中间人。询问管理员为什么密钥发生了变化，并将指纹与警告中的指纹进行比较。B 中的命令只有在你**确认**指纹之后才适用。如果先执行，可能会记录伪造服务器的密钥。C 会取消检查，却没有查明原因。D 中的用户密钥与这一步无关。

</details>

4. 服务器没有重新安装。在你将 `HostKeyAlgorithms ecdsa-sha2-nistp256` 添加到客户端配置后，同样的警告开始出现。下面是输出。最可能的解释是什么？

   ```text
   debug1: Server host key: ecdsa-sha2-nistp256 SHA256:CCCC…
   @    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
   Offending ED25519 key in /home/lab/known_hosts:1
   ```

   - A) 该设置将服务器的 ED25519 主机密钥转换成了 ECDSA 密钥。
   - B) 用户密钥是 ED25519，不适用于使用 ECDSA 主机密钥的服务器。
   - C) 服务器发送了一种记录中没有的主机密钥类型。
   - D) 密钥交换失败，并且重新使用了旧密钥。

<details>
<summary>显示答案</summary>

**答案：C) 服务器发送了一种记录中没有的主机密钥类型。**

**解释：**
`Server host key` 显示的是 ECDSA，而 `Offending` 显示的是 ED25519，因此类型不同。服务器可以有多种类型的主机密钥，而 `known_hosts` 会分别记录每种类型。配置变更的时间也与此情况吻合。不过不要仅凭猜测下结论：先在服务器控制台上验证 ECDSA 指纹，然后再添加记录。

</details>

5. 每次连接都会显示提示 `connection is not using a post-quantum key exchange algorithm`。一位同事说：“登记一个后量子用户密钥，这个提示就会消失。”你应该如何回答？

   - A) 没错。密钥交换方法取决于用户密钥的类型。
   - B) 不对。检查服务器是否允许使用后量子密钥交换。
   - C) 不对。必须将服务器的主机密钥重新生成成后量子类型。
   - D) 没错，但只有先从 `authorized_keys` 中删除旧用户密钥后才行。

<details>
<summary>显示答案</summary>

**答案：B) 不对。检查服务器是否允许使用后量子密钥交换。**

**解释：**
密钥交换、主机密钥和用户密钥是分别决定的。更改其中一项，不会改变其他项。该提示针对的是密钥交换，因此请检查服务器的 OpenSSH 版本及其 `KexAlgorithms` 设置。更新服务器通常可以解决此问题。

</details>

6. 一名攻击者从上个月起一直在记录某台服务器的 SSH 流量。今天，这台服务器的**主机私钥**泄露了。每次连接都使用 `mlkem768x25519-sha256` 进行密钥交换。攻击者现在能做什么？

   - A) 根据主机私钥计算会话密钥，并读取记录下来的流量。
   - B) 使用主机私钥进行签名，并以 `authorized_keys` 中的某个用户身份登录。
   - C) 根据过去登录时使用的签名计算出用户的私钥。
   - D) 拦截用户的连接并冒充该服务器。

<details>
<summary>显示答案</summary>

**答案：D) 拦截用户的连接并冒充该服务器。**

**解释：**
主机密钥用于保护服务器身份。能够拦截连接的攻击者可以冒充服务器。持有主机私钥的人可以生成与 `known_hosts` 匹配的签名，因此不会出现警告。过去的流量受到每次连接都会重新生成的临时密钥保护，主机密钥无法将其解密。登录则需要用户私钥。请重新生成已泄露的主机密钥，并通过其他途径将新指纹告知用户。

</details>

7. 你需要登录一台新服务器。管理员说：“把你的密钥发给我，我会帮你登记。”你应该发送什么，又应该收到什么？

   - A) 发送 `id_ed25519.pub`，并获取主机密钥的指纹。
   - B) 发送 `id_ed25519`，并获取服务器的 `authorized_keys` 文件。
   - C) 发送 `id_ed25519.pub`，并获取服务器的主机私钥。
   - D) 连同密码短语一起发送 `id_ed25519`，无需获取任何内容。

<details>
<summary>显示答案</summary>

**答案：A) 发送 `id_ed25519.pub`，并获取主机密钥的指纹。**

**解释：**
服务器需要你的用户**公钥**来验证你的身份，而你需要主机密钥指纹来验证服务器。两项验证的方向相反，因此需要交换一对信息。任何一方都不应发送私钥。拿到指纹后，你就能有依据地回答首次连接时出现的问题。

</details>

8. 你只比较了两份连接日志中的以下几行。两次连接之间有什么变化？

   ```text
   # First
   debug1: kex: algorithm: mlkem768x25519-sha256
   debug1: Server host key: ssh-ed25519 SHA256:AAAA…
   debug1: Server accepts key: id_ed25519 ED25519 SHA256:BBBB… explicit

   # Second
   debug1: kex: algorithm: curve25519-sha256
   debug1: Server host key: ssh-ed25519 SHA256:AAAA…
   debug1: Server accepts key: id_ed25519 ED25519 SHA256:BBBB… explicit
   ```

   - A) 连接到了另一台服务器，因为密钥交换方法不同。
   - B) 使用了不同的用户密钥登录，以适配密钥交换方法。
   - C) 只有密钥交换方法发生了变化；服务器和用户密钥都相同。
   - D) 会话密钥保持不变，只有签名方法发生了变化。

<details>
<summary>显示答案</summary>

**答案：C) 只有密钥交换方法发生了变化；服务器和用户密钥都相同。**

**解释：**
两次连接中的主机密钥和用户密钥指纹相同。只有 `kex: algorithm` 不同。检查服务器或客户端上的 `KexAlgorithms` 设置或版本是否发生了变化。D 不对：即使密钥交换方法相同，每次连接也都会重新生成会话密钥。

</details>

## 相关页面

- [SSH 密钥交换、主机密钥和用户密钥原理](../../../networking/beginner/05-ssh-access-key-principles.md)
- [SSH 密钥交换、主机密钥和用户密钥实验](../../../labs/networking/beginner/05-ssh-access-key-principles-lab.md)
- [使用 SSH 进行远程访问](../../../networking/beginner/05-ssh-access.md)
