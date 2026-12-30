# ConfigMap 卷更新与文件引用原理测验

本测验通过解读观察结果，练习判断进程正在读取哪个文件。除非另有说明，ConfigMap 卷均以目录形式挂载到 `/config`，并且每次更改后都已过了足够长的时间。

1. 将 `log_level` 从 `INFO` 改为 `DEBUG` 后，你在容器中检查以下内容。PID 1 读取的值是什么？为什么？

   ```text
   $ cat /config/log_level
   DEBUG
   $ readlink /proc/1/fd/3
   /config/..2026_12_22_13_33_46.3752568784/log_level (deleted)
   ```

   PID 1 在启动时打开了这个文件，并一直通过 fd 3 读取它。
   - A) `DEBUG`。fd 3 也是通过打开 `/config/log_level` 得到的，所以它读取的文件和 `cat` 相同。
   - B) `INFO`。fd 3 仍然指向旧文件，只是该文件的名称已被移除。
   - C) 读取错误。文件已被删除，所以 fd 3 无法使用。
   - D) 空值。删除文件也会清空其内容。

<details>
<summary>显示答案</summary>

**答案：B) `INFO`。fd 3 仍然指向旧文件，只是该文件的名称已被移除。**

**解释：**
`cat` 重新解析了该路径，并在 `..data` 当前指向的新目录中打开了文件。PID 1 的 fd 指向它首次打开文件时找到的 inode。`(deleted)` 仅表示文件名称已不存在。只要 fd 仍处于打开状态，文件就会保留，因此读取时会返回旧内容，不会报错。

</details>

2. 更改前后，你分别用两条命令检查 `/config/log_level`。一位同事只看第一行就说：“inode 相同，所以卷没有更新。”正确的回应是什么？

   | 命令 | 更改前 | 更改后 |
   |---|---|---|
   | `stat -c %i /config/log_level` | 104664341 | 104664341 |
   | `stat -L -c %i /config/log_level` | 127562822 | 631049549 |

   - A) 正确。inode 相同就表示文件相同，因此没有任何更新。
   - B) 两条命令的结果互相矛盾，所以卷已损坏。
   - C) 第一行的 inode 保持不变，是因为 kubelet 覆写了旧文件的内容。
   - D) 第一行显示的是链接本身的 inode。链接指向的文件 inode 已更改，因此卷已更新。

<details>
<summary>显示答案</summary>

**答案：D) 第一行显示的是链接本身的 inode。链接指向的文件 inode 已更改，因此卷已更新。**

**解释：**
`log_level` 是一个符号链接，内容为文本 `..data/log_level`。被替换的是 `..data`，因此 `log_level` 链接可以保持不变。使用 `-L` 时，`stat` 会跟随链接，找到实际文件。如果文件是在原位置被覆写，第二行的 inode 也不会改变。

</details>

3. 两个容器运行相同的代码，每次都会重新打开 `/config/log_level`。其中一个读取到 `DEBUG`，另一个读取到 `INFO`。在读取到 `INFO` 的容器中，从 `mountinfo` 获取源路径和挂载点后，得到以下结果。哪种解释正确？

   ```text
   config/..2026_12_22_13_33_46.3752568784/log_level//deleted  ->  /config/log_level
   ```

   - A) 单个文件通过 `subPath` 挂载，该挂载固定指向旧文件，而旧文件的名称已被移除。
   - B) kubelet 尚未同步此 Pod。再等一会儿，它就会变成 `DEBUG`。
   - C) 这是因为容器中的进程没有关闭自己的 fd。
   - D) 挂载已被删除，因此露出了容器镜像中的文件。

<details>
<summary>显示答案</summary>

**答案：A) 单个文件通过 `subPath` 挂载，该挂载固定指向旧文件，而旧文件的名称已被移除。**

**解释：**
挂载源是旧目录中的一个文件，而不是卷目录。容器启动时，链接已被解析到底层目标，随后得到的文件被绑定挂载。`//deleted` 表示 kubelet 已经移除了旧文件，因此卷更新已经完成；继续等待也不会改变任何结果。代码每次都会重新打开路径，所以持有 fd 并不是原因。

</details>

4. 应用收到 `SIGHUP` 时会重新打开路径，并将读取到的值保存到内存中。你在 `kubectl patch configmap` 后立即发送 `SIGHUP`。一分钟后，该应用容器中的 `cat /config/log_level` 输出 `WARN`，但应用使用的仍是旧值 `DEBUG`。信号已正常处理。最可能的解释是什么？
   - A) `SIGHUP` 无法更改内存中的值。
   - B) 应用读取的是通过 `subPath` 挂载的文件。
   - C) 信号到达时，该路径仍指向旧文件，因此应用再次读取到了旧值。
   - D) API Server 花了一分钟才存储 `WARN`。

<details>
<summary>显示答案</summary>

**答案：C) 信号到达时，该路径仍指向旧文件，因此应用再次读取到了旧值。**

**解释：**
API 中的值与卷的 `..data` 更改时间不同。kubelet 同步该 Pod 时才会进行切换。在此之前打开路径，打开的仍是旧文件。同一容器中的 `cat` 已输出 `WARN`，所以这不是 `subPath` 问题。确认文件已更改后，再发送一次信号，应用就会读取新值。

</details>

5. 你用 BusyBox `inotifyd` 同时监视文件 `/config/log_level` 和目录 `/config`，并更改 ConfigMap 两次。只有监视器使用此卷。以下输出应如何解释？

   ```text
   y	/config	..data
   e	/config/log_level
   D	/config/log_level
   x	/config/log_level
   y	/config	..data
   ```

   `y` 表示有名称被移入目录，`e` 表示元数据发生更改，`D` 表示文件已删除，`x` 表示该文件已无法继续监视。
   - A) 第二次更改后的文件内容相同，因此没有文件事件。
   - B) 文件监视随旧 inode 一同结束，只有目录监视器检测到了第二次更改。
   - C) kubelet 打开了 `/config/log_level`，并将新值写入其中。
   - D) 出现了 `D`，所以第二次更改后无法打开路径 `/config/log_level`。

<details>
<summary>显示答案</summary>

**答案：B) 文件监视随旧 inode 一同结束，只有目录监视器检测到了第二次更改。**

**解释：**
文件监视绑定到添加监视时找到的 inode。该文件被删除时，内核会移除监视（`x`），此后就没有任何监视器监视新文件。这就是为什么只测试一次更改时看起来一切正常。没有内容更改（`c`）或写入完成事件（`w`），所以文件并未在原位置被写入。事件顺序也符合 AtomicWriter 的行为：先切换 `..data`（`y`），再删除旧文件。

</details>

6. 你修复了一个文件监视器，使其在收到 `IN_IGNORED` 时重新添加对 `/config/log_level` 的监视。该监视器在独占使用此卷时工作正常。在某个 Pod 中，另一个进程一直打开着同一个 `/config/log_level` 文件；监视器在第一次更改时只收到一个 `IN_ATTRIB`，从第二次更改起就什么都收不到。为什么？
   - A) 另一个进程持有旧文件，因此文件尚未消失，`IN_IGNORED` 还没有到达。
   - B) 只要有进程打开文件，kubelet 就不会更新卷。
   - C) 使用 `inotify` 时，同一个文件只能由一个进程监视。
   - D) `IN_ATTRIB` 表示创建了新文件，因此监视器已经转移到新文件上。

<details>
<summary>显示答案</summary>

**答案：A) 另一个进程持有旧文件，因此文件尚未消失，`IN_IGNORED` 还没有到达。**

**解释：**
移除名称会减少链接计数，从而产生 `IN_ATTRIB`。但只要还有进程打开着文件，文件本身就仍然存在，因此不会收到 `IN_DELETE_SELF` 和 `IN_IGNORED`。只有当该进程释放文件后，才会收到这些事件。在此之前，监视仍绑定在旧 inode 上，会漏掉期间发生的所有更改。监视目录中 `..data` 的 `IN_MOVED_TO` 事件，无论旧文件是否消失，都能检测到切换。

</details>

7. 值依次从 `INFO` 变为 `DEBUG`，再变为 `WARN`；一个进程用三种方式记录读取到的值。`SIGHUP` 只发送了一次，处理程序会重新打开路径并更新 `memory`。日志说明了什么？

   ```text
   path=INFO fd=INFO memory=INFO
   path=DEBUG fd=INFO memory=INFO
   path=DEBUG fd=INFO memory=DEBUG
   path=WARN fd=INFO memory=DEBUG
   ```

   - A) `fd` 是 `INFO`，因为 kubelet 在第二次更改时失败了。
   - B) `memory` 会自动跟随每次文件更改，只是始终滞后一步。
   - C) `SIGHUP` 是在 `DEBUG` 文件可见后处理的，即使如此，`fd` 也没有重新打开。
   - D) `memory` 和 `fd` 指向同一个文件。

<details>
<summary>显示答案</summary>

**答案：C) `SIGHUP` 是在 `DEBUG` 文件可见后处理的，即使如此，`fd` 也没有重新打开。**

**解释：**
在第三行中，`path` 已经是 `DEBUG`，只有 `memory` 从 `INFO` 变成了 `DEBUG`。重新加载发生在新文件可见之后。`fd` 指向它首次打开的 inode，因此无论值变化多少次，它都保持为 `INFO`。`memory` 并不指向文件，而是读取到的值的副本；在下次重新加载之前，它会保持为 `DEBUG`。

</details>

## 相关文档

- [ConfigMap 卷更新与文件引用原理](../../kernel/05-configmap-volume-file-reference.md)
- [ConfigMap 卷更新与文件引用实验](../../labs/kernel/05-configmap-volume-file-reference-lab.md)
