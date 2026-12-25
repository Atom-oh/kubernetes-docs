# Principles of Installed and Running Kernels Quiz

This quiz practices reading the state of disk and memory from command output. `A` stands for the version of the old kernel and `B` for the new one, and only the first part of each `boot_id` is shown.

1. You checked a server after updating its kernel package. Which statement describes this server?

   ```text
   $ rpm -q kernel
   kernel-A
   kernel-B
   $ sudo grubby --default-kernel
   /boot/vmlinuz-B
   $ uname -r
   A
   ```

   - A) The installation failed partway. Remove the old kernel and install again.
   - B) `B` is installed on disk and will be used at the next boot. `A` is running now.
   - C) `B` is running, but `uname -r` shows an old value. It will change if you wait.
   - D) Both kernels are running in memory together.

<details>
<summary>Show Answer</summary>

**Answer: B) `B` is installed on disk and will be used at the next boot. `A` is running now.**

**Explanation:**
`rpm` and `grubby` show the state of the disk, and `uname -r` shows the kernel running in memory. The kernel moves into memory at boot, so waiting does not change it. It is also normal that the old kernel's files remain. They are the way back if the new kernel fails to boot.

</details>

2. A security check reported that the kernel on your nodes is old. The team changed the base image of every app from Alpine to Debian and redeployed them all. How do you interpret the result?

   | | Before the rollout | After the rollout |
   |---|---|---|
   | `/etc/os-release` in the Pod | Alpine | Debian |
   | `uname -r` in the Pod | `A` | `A` |
   | The node's `bootID` | `3f0c…` | `3f0c…` |

   - A) The image has no kernel package. Add one and redeploy, and the kernel changes.
   - B) The rollout has not finished and you are looking at an old Pod.
   - C) The value of `uname -r` is cached in the image. Restart the Pod once more.
   - D) This is expected. A Pod uses the node's kernel, so the node must be rebooted or replaced.

<details>
<summary>Show Answer</summary>

**Answer: D) This is expected. A Pod uses the node's kernel, so the node must be rebooted or replaced.**

**Explanation:**
`/etc/os-release` changed, so this is a Pod from the new image. An image brings libraries and programs, and starting a container starts a process rather than booting. A kernel file in the image would not be booted, so it would not be used. The `bootID` is the same, so the node has not rebooted.

</details>

3. You applied a live patch for a defect. A colleague says, "`uname -r` did not change, so it failed." What is the best answer?

   ```text
   $ uname -r
   A
   $ sudo kpatch list
   Loaded patch modules:
   livepatch_example [enabled]
   ```

   - A) `uname -r` cannot tell you. A patch is loaded, so check whether that patch covers the defect in question.
   - B) Correct. When a live patch succeeds, `uname -r` changes to the new version.
   - C) `[enabled]` means it applies at the next reboot, so reboot now.
   - D) If any live patch is loaded, all known defects are fixed.

<details>
<summary>Show Answer</summary>

**Answer: A) `uname -r` cannot tell you. A patch is loaded, so check whether that patch covers the defect in question.**

**Explanation:**
A live patch only redirects function calls to new functions in the running kernel. The kernel itself is the same, so its version is the same. `kpatch list` shows whether a patch is loaded. Each patch fixes different defects, though, so "something is loaded" is not enough.

</details>

4. You installed a new kernel `B` and rebooted the server. What is the most likely cause of this result?

   | | Before the reboot | After the reboot |
   |---|---|---|
   | `boot_id` | `ad1c…` | `72e9…` |
   | `uname -r` | `A` | `A` |
   | Installed kernels | `A`, `B` | `A`, `B` |
   | `grubby --default-kernel` | `vmlinuz-A` | `vmlinuz-A` |

   - A) The reboot command was ignored and the server never went down.
   - B) The files of `B` are not on disk.
   - C) The default for the next boot is `A`, so the boot loader picked `A` again.
   - D) The kernel changes only after two reboots.

<details>
<summary>Show Answer</summary>

**Answer: C) The default for the next boot is `A`, so the boot loader picked `A` again.**

**Explanation:**
`boot_id` changed, so the reboot happened. The boot loader reads the kernel recorded as the default, not the newest one. Find out why the default is `A` (someone may have set it back after the installation, or on AL2023 a kernel from a different series may have been installed, such as 6.18 over 6.1), set it to `B`, and reboot again. This is why you check `uname -r` again instead of assuming that a reboot means the new kernel.

</details>

5. You updated a web server's package and then checked its process. Which interpretation is correct?

   ```text
   $ readlink /proc/812/exe
   /usr/sbin/webd (deleted)
   $ ls /usr/sbin/webd
   /usr/sbin/webd
   ```

   - A) The web server's executable is gone, so it will stop soon.
   - B) The new file is on disk, and process 812 is running from the old file whose name was removed. Restarting the web server alone is enough.
   - C) As with the kernel, only a reboot lets you use the new web server.
   - D) Process 812 is already running from the new file, and `(deleted)` means the old file was cleaned up.

<details>
<summary>Show Answer</summary>

**Answer: B) The new file is on disk, and process 812 is running from the old file whose name was removed. Restarting the web server alone is enough.**

**Explanation:**
A file exists at the same path and `(deleted)` still appears, so the inode the process holds is not the inode now at that path. The process holds the old content, so it does not stop. An ordinary program can be restarted on its own. The kernel is the base of every program, so it needs a reboot.

</details>

6. You are replacing nodes with nodes that run a new kernel. `uname -r` in one of the app's Pods shows `B`. The node list at the same moment is below. What is the correct judgment?

   ```text
   NAME     KERNEL   BOOT_ID
   node-1   A        3f0c…
   node-3   B        c81d…
   node-4   B        09be…
   ```

   - A) It is not finished. `node-1` and the Pods on it are using the old kernel.
   - B) The Pod showed `B`, so the whole cluster runs the new kernel.
   - C) `node-1` must have the new kernel installed too, so wait for the list to refresh.
   - D) A cluster cannot work with different kernels per node, so the output is wrong.

<details>
<summary>Show Answer</summary>

**Answer: A) It is not finished. `node-1` and the Pods on it are using the old kernel.**

**Explanation:**
`uname -r` in a Pod tells you only about the kernel of the node that Pod is on. `kernelVersion` is the running kernel of each node, so check every line. Seeing two kernels during a replacement is normal. This list cannot tell you whether `node-1` has a new kernel on disk, and even if it does, `A` runs until a reboot.

</details>

7. You ran a check script as a Pod and got this output. What is the right conclusion?

   ```text
   $ rpm -q kernel
   package kernel is not installed
   $ uname -r
   A
   ```

   - A) The node has no kernel. Create a new node.
   - B) `uname -r` is wrong. A kernel that is not installed cannot run.
   - C) The container is a VM and booted its own kernel `A`.
   - D) `rpm` answered with the image's packages and `uname -r` with the node's kernel. Check the node itself for its installed kernels.

<details>
<summary>Show Answer</summary>

**Answer: D) `rpm` answered with the image's packages and `uname -r` with the node's kernel. Check the node itself for its installed kernels.**

**Explanation:**
A container has its own file system and shares the kernel. Commands that read files show the image, and commands that ask the kernel show the node. From inside a Pod you can therefore learn only the **running** kernel. On the node, the package may not be named `kernel` either, so check the name first.

</details>

8. On a server running kernel `A`, someone deleted `/boot/vmlinuz-A`. The default for the next boot is also `A`. What happens?
   - A) The kernel holds the file, so its content stays on disk and the next boot is fine.
   - B) The kernel loses its executable and the server stops immediately.
   - C) The server keeps running for now, but the next boot has a problem because the boot loader has no file to read.
   - D) `uname -r` starts returning an empty value right away.

<details>
<summary>Show Answer</summary>

**Answer: C) The server keeps running for now, but the next boot has a problem because the boot loader has no file to read.**

**Explanation:**
The boot loader read the kernel into memory at boot, and the kernel does not look at `vmlinuz` again. This is where it differs from an ordinary program. A process holds the inode of its executable, but the kernel does not hold `vmlinuz`, so removing the name removes the file. Installed and running are separate in this direction too.

</details>

## Related Documents

- [Principles of Installed and Running Kernels](../../kernel/06-installed-vs-running-kernel.md)
- [Installed vs. Running Kernel Lab](../../labs/kernel/06-installed-vs-running-kernel-lab.md)
