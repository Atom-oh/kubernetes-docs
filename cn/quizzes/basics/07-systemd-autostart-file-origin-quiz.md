# systemd 自动启动与文件来源原理测验

本测验练习通过阅读命令输出，判断哪些内容会自动启动，以及文件来自哪里。这里只显示相关行；`app` 和 `report` 等名称均为虚构。

1. 服务器重启后，你检查了它。`report.service` 每天都会运行。最可能的原因是什么？

   ```text
   $ systemctl is-enabled report.service
   static
   $ systemctl list-timers
   NEXT                        LEFT  UNIT          ACTIVATES
   Sun 2026-12-27 03:00:00 UTC 9h    report.timer  report.service
   ```

   - A) `static` 表示始终开启，所以它会在每次启动时运行。
   - B) 它在启动时启动，并且从那以后一直运行，从未停止。
   - C) `report.timer` 会在时间到时启动 `report.service`。
   - D) 这些输出互相矛盾，因此 systemd 配置已损坏。

<details>
<summary>显示答案</summary>

**答案：C) `report.timer` 会在时间到时启动 `report.service`。**

**说明：**
`static` 表示该单元没有 `[Install]` 部分，因此无法启用。这并不表示该单元永远不会运行。定时器、套接字或其他单元都可以启动它。如果你只查看 `enabled` 服务来查找自动启动项，就会漏掉这类情况。

</details>

2. 软件包更新为 `/usr/lib/systemd/system/app.service` 带来了新设置。服务重启后仍使用旧设置。为什么？

   ```text
   $ systemctl show app.service -p FragmentPath -p DropInPaths
   FragmentPath=/etc/systemd/system/app.service
   DropInPaths=
   $ rpm -V app
   $ rpm -qf /etc/systemd/system/app.service
   file /etc/systemd/system/app.service is not owned by any package
   ```

   - A) 只会读取 `/etc` 中同名的单元。
   - B) `rpm -V` 没有输出，所以软件包安装不正确。
   - C) systemd 会合并这两个文件，并在内容重叠时使用 `/usr/lib` 中的值。
   - D) 更改单元文件总是需要重启服务器。

<details>
<summary>显示答案</summary>

**答案：A) 只会读取 `/etc` 中同名的单元。**

**说明：**
`FragmentPath` 是实际读取的文件。对于同名文件，`/etc` 优先，`/usr/lib` 中的文件不会被读取。合并文件是 drop-in 的作用。`rpm -V` 没有输出，只表示软件包中的文件未发生变化，并不表示这些文件正在使用。

</details>

3. 在一台 Debian 13 服务器上，你检查了某个服务调用的 shell 的来源。哪种解释正确？

   ```text
   $ dpkg -S /bin/bash
   dpkg-query: no path found matching pattern /bin/bash
   $ realpath /bin/bash
   /usr/bin/bash
   ```

   - A) `bash` 来自软件包以外，这意味着有人替换了它。
   - B) dpkg 记录已损坏，必须重建。
   - C) `bash` 未安装。
   - D) 目前还无法确定。用解析后的路径重新查询。

<details>
<summary>显示答案</summary>

**答案：D) 目前还无法确定。用解析后的路径重新查询。**

**说明：**
dpkg 会查找记录中保存的路径。在这个发行版中，`bash` 软件包记录的文件路径是 `/usr/bin/bash`，所以找不到 `/bin/bash`。如果结果是“无”，首先检查你是否解析过该路径。

</details>

4. 你正在检查服务器上的自动启动项。一位同事说：“`rpm -Va` 没有显示与服务有关的行，所以没有新增服务。”正确的回应是什么？
   - A) 没错。`rpm -Va` 会将磁盘上的每个文件与记录进行比较。
   - B) 不对。`rpm -Va` 不会显示新添加的文件。
   - C) 没错，不过再运行 `dpkg -V` 检查会更确定。
   - D) 不对。`rpm -Va` 不检查单元等配置文件。

<details>
<summary>显示答案</summary>

**答案：B) 不对。`rpm -Va` 不会显示新添加的文件。**

**说明：**
内容检查会确认软件包安装的文件是否保持不变。没有任何软件包安装的文件不在检查范围内，因此不会显示任何结果。`dpkg -V` 也有相同的限制。软件包安装的单元文件也会被检查。只有软件包将文件登记为配置文件时（大多位于 `/etc`），才会出现 `c` 标记；单元文件通常不会带有此标记，因此不要只查看带有 `c` 的行。

</details>

5. 你检查了这两部分的来源。接下来应该怎么做？

   ```text
   $ systemctl show app.service -p FragmentPath
   FragmentPath=/usr/lib/systemd/system/app.service
   $ rpm -qf /usr/lib/systemd/system/app.service /usr/sbin/appd
   app-1.4-2.x86_64
   app-1.4-2.x86_64
   $ rpm -V app
   S.5....T.    /usr/sbin/appd
   ```

   - A) 继续检查其他内容，因为两者都属于 `app` 软件包。
   - B) 单元文件已更改，因此恢复软件包中的单元版本并重启服务。
   - C) 可执行文件的内容已更改，因此查明是谁改的。
   - D) 有一个 `T`，所以只有时间发生了变化，内容没有变。

<details>
<summary>显示答案</summary>

**答案：C) 可执行文件的内容已更改，因此查明是谁改的。**

**说明：**
`5` 表示内容指纹不匹配，`S` 表示大小不匹配。只查询文件归属看起来没有问题，只检查单元也没有问题。只有同时对两部分分别提出这两个问题时，才能发现这种状态。原因可能是有人出于正当理由手动替换了文件，因此先查明情况。

</details>

6. 一位同事检查了某个陌生服务的可执行文件后得出结论：“这是 `bash` 软件包中的正常文件，所以没有问题。”他漏掉了什么？

   ```text
   $ systemctl cat helper.service
   # /etc/systemd/system/helper.service
   [Service]
   ExecStart=/usr/bin/bash /opt/helper/run.sh
   $ rpm -qf /usr/bin/bash
   bash-5.2.15-1.amzn2023.0.2.x86_64
   ```

   - A) `bash` 是否为最新版本。
   - B) 尚未检查单元文件和 `/opt/helper/run.sh`。
   - C) 什么都没漏。唯一运行的程序是 `bash`。
   - D) 所有调用 `bash` 的服务都是恶意的，所以应该立刻删除。

<details>
<summary>显示答案</summary>

**答案：B) 尚未检查单元文件和 `/opt/helper/run.sh`。**

**说明：**
`ExecStart` 的第一个词只是读取脚本的程序。你还必须检查传给它的文件。许多正常服务会通过 shell 调用脚本（kind 节点上的 kubelet 也会这样做），因此仅凭这一点不能证明存在恶意行为。

</details>

7. 一个用于检查节点的自动化程序报告了以下内容，并问：“要删除不属于任何软件包的服务吗？”你应该怎么做？

   ```text
   $ rpm -qf /etc/systemd/system/kubelet.service /usr/bin/kubelet
   file /etc/systemd/system/kubelet.service is not owned by any package
   file /usr/bin/kubelet is not owned by any package
   ```

   - A) 删除它们，因为不属于软件包的可执行文件表明系统已遭入侵。
   - B) 不要删除它们。检查它们是否来自节点镜像。
   - C) 删除它们并用 `rpm` 重新安装 kubelet，这样会得到相同的状态。
   - D) 将这两个文件添加到 `rpm` 记录中，以消除警告。

<details>
<summary>显示答案</summary>

**答案：B) 不要删除它们。检查它们是否来自节点镜像。**

**说明：**
“不属于任何软件包”意味着软件包记录不知道是谁放入该文件的。将它与同一镜像创建的新节点进行比较，并查看镜像构建记录。在适用于 EKS 的 Amazon Linux 2023 镜像和 kind 节点上，kubelet 确实不属于任何软件包。没有 kubelet，节点就无法运行 Pod。另一方面，仅凭 `kubelet` 这个名称也不能证明它是正常的，因此要确认它的来源。

</details>

8. 一个节点上有两个陌生程序。你用一台使用相同 AMI 和用户数据的新节点替换了它。哪种说法最能解释结果？

   | | 旧节点 | 新节点 |
   |---|---|---|
   | `/etc/systemd/system/sync-x.service` | 存在，正在运行 | 不存在 |
   | `agent-y` 容器 | 正在运行 | 正在运行 |

   - A) 启动 `agent-y` 的配置存在于旧节点磁盘以外的某处。
   - B) 替换尚未完成，因此旧节点上的容器已经迁移到了新节点。
   - C) `agent-y` 也是一个 systemd 单元，因此要检查新节点上的 `/etc/systemd/system`。
   - D) 两个问题都解决了。`agent-y` 很快就会消失。

<details>
<summary>显示答案</summary>

**答案：A) 启动 `agent-y` 的配置存在于旧节点磁盘以外的某处。**

**说明：**
替换节点会移除只存在于该节点磁盘上的内容，例如 `sync-x`。集群 API 服务器中的 DaemonSet 也会在新节点上创建 Pod。用 `kubectl get daemonsets -A` 查找。如果集群中没有相关内容，用户数据或 AMI 也可能会启动容器，因此还要检查这些地方。`sync-x` 消失也不代表问题就此结束。如果你不知道它是如何出现的，它就可能再次出现。

</details>

9. 用户 `dev` 的主目录中有 `~/.config/systemd/user/notify.service`，并且已将其启用为该用户的单元。服务器重启后，还没有人登录。此时哪种说法正确？

   ```text
   $ sudo systemctl list-unit-files | grep notify
   $ ls /var/lib/systemd/linger
   dev
   ```

   - A) `notify.service` 不会运行，因为它不在 `systemctl` 列表中。
   - B) 它只会在 `dev` 登录后运行，就像所有用户单元一样。
   - C) 文件位于错误的目录，因为即使以 root 身份运行 `systemctl` 也看不到它。
   - D) 它已在启动时运行，尽管 `dev` 尚未登录。

<details>
<summary>显示答案</summary>

**答案：D) 它已在启动时运行，尽管 `dev` 尚未登录。**

**说明：**
`/var/lib/systemd/linger` 中保存着已启用 linger 的用户名称。此类用户的 systemd 实例会在启动时运行，并启动该用户的单元。默认情况下，`systemctl` 查询的是系统单元，因此即使以 root 身份运行，它也不会显示用户单元。请另行检查用户主目录中的单元文件。

</details>

10. 一台服务器上有个名为 `backup-x` 的陌生程序，每五分钟运行一次。它运行时，你按 PID 查询了状态。接下来应该去哪里查？

    ```text
    $ systemctl status 2417
    ● cron.service - Regular background program processing daemon
         CGroup: /system.slice/cron.service
                 ├─ 611 /usr/sbin/cron -f
                 ├─2415 /usr/sbin/CRON -f
                 └─2417 /opt/backup-x/run
    $ dpkg -S /usr/lib/systemd/system/cron.service /usr/sbin/cron
    cron: /usr/lib/systemd/system/cron.service
    cron: /usr/sbin/cron
    ```

    - A) `systemctl list-timers`。它每五分钟运行一次，所以一定有一个定时器。
    - B) 不用查别处。单元和可执行文件都属于软件包，所以这是正常的。
    - C) `/etc/crontab`、`/etc/cron.d/` 和各用户的 crontab。
    - D) 查看 `systemctl cat cron.service` 中的 `ExecStart`。那里写着 `backup-x`。

<details>
<summary>显示答案</summary>

**答案：C) `/etc/crontab`、`/etc/cron.d/` 和各用户的 crontab。**

**说明：**
systemd 只知道名为 cron 的服务。每五分钟运行一次 `backup-x` 的那一行，位于 cron 会读取的文件中。即使 cron 本身是来自软件包的正常程序，你仍然需要检查是否有人在这些文件中写入了相关内容。然后，分别查明包含该行的文件和 `/opt/backup-x/run` 来自哪里。

</details>

## 相关文档

- [systemd 自动启动与文件来源原理](../../basics/07-systemd-autostart-file-origin.md)
- [systemd 自动启动与文件来源实验](../../labs/basics/07-systemd-autostart-file-origin-lab.md)
