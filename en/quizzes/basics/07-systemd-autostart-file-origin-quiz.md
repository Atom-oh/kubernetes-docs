# Principles of systemd Autostart and File Origin Quiz

This quiz practices reading command output to tell what starts automatically and where a file came from. Only the relevant lines are shown, and names such as `app` and `report` are made up.

1. You checked a server after a reboot. `report.service` runs every day. What is the most likely reason?

   ```text
   $ systemctl is-enabled report.service
   static
   $ systemctl list-timers
   NEXT                        LEFT  UNIT          ACTIVATES
   Sun 2026-12-27 03:00:00 UTC 9h    report.timer  report.service
   ```

   - A) `static` means always on, so it runs at every boot.
   - B) Someone logs in every day and runs it by hand.
   - C) `report.timer` starts `report.service` when the time comes. The service runs even without an enabling link of its own.
   - D) The outputs contradict each other, so the systemd configuration is broken.

<details>
<summary>Show Answer</summary>

**Answer: C) `report.timer` starts `report.service` when the time comes. The service runs even without an enabling link of its own.**

**Explanation:**
`static` means the unit has no `[Install]` section and cannot be enabled. It does not mean the unit never runs. A timer, a socket or another unit can start it. If you look only at `enabled` services when searching for autostart entries, you miss ones like this.

</details>

2. A package update brought new settings in `/usr/lib/systemd/system/app.service`. The service still runs with the old settings after a restart. Why?

   ```text
   $ systemctl show app.service -p FragmentPath -p DropInPaths
   FragmentPath=/etc/systemd/system/app.service
   DropInPaths=
   $ rpm -V app
   $ rpm -qf /etc/systemd/system/app.service
   file /etc/systemd/system/app.service is not owned by any package
   ```

   - A) A unit with the same name exists in `/etc`, and only that one is read. The package's unit is hidden.
   - B) `rpm -V` printed nothing, so the package was not installed correctly.
   - C) systemd merges the two files and uses the `/usr/lib` value where they overlap.
   - D) Changing a unit file always requires a server reboot.

<details>
<summary>Show Answer</summary>

**Answer: A) A unit with the same name exists in `/etc`, and only that one is read. The package's unit is hidden.**

**Explanation:**
`FragmentPath` is the file that was actually read. For the same name, `/etc` wins and the file in `/usr/lib` is not read. Merging is what drop-ins do. The silence of `rpm -V` only means the package's files are unchanged, not that they are in use.

</details>

3. On a Debian 13 server, you checked the origin of the shell that a service calls. Which interpretation is correct?

   ```text
   $ dpkg -S /bin/bash
   dpkg-query: no path found matching pattern /bin/bash
   $ realpath /bin/bash
   /usr/bin/bash
   ```

   - A) `bash` came from outside packages. It has been swapped.
   - B) The dpkg records are corrupted and must be rebuilt.
   - C) `bash` is not installed.
   - D) You do not know yet. `/bin` is a link, so ask again with `dpkg -S /usr/bin/bash`.

<details>
<summary>Show Answer</summary>

**Answer: D) You do not know yet. `/bin` is a link, so ask again with `dpkg -S /usr/bin/bash`.**

**Explanation:**
dpkg looks for the path as it was recorded. On this distribution the `bash` package records the file as `/usr/bin/bash`, so `/bin/bash` is not found. When the answer is "none", first check whether you resolved the path.

</details>

4. You are checking a server for autostart entries. A colleague says, "`rpm -Va` has no lines about services, so no new service was added." What is the right reply?
   - A) Correct. `rpm -Va` checks every file on disk.
   - B) Not correct. `rpm -Va` checks only files in the records, so newly added files do not appear. Ask for the owner of each file with `rpm -qf`.
   - C) Correct, but running `dpkg -V` as well makes it more certain.
   - D) Not correct. `rpm -Va` does not check configuration files.

<details>
<summary>Show Answer</summary>

**Answer: B) Not correct. `rpm -Va` checks only files in the records, so newly added files do not appear. Ask for the owner of each file with `rpm -qf`.**

**Explanation:**
The content check asks whether the files a package installed are unchanged. A file that no package installed is not part of the question, so it passes silently. `dpkg -V` has the same limit. Configuration files are checked and marked with `c`.

</details>

5. You checked the origin of both parts. What should you do next?

   ```text
   $ systemctl show app.service -p FragmentPath
   FragmentPath=/usr/lib/systemd/system/app.service
   $ rpm -qf /usr/lib/systemd/system/app.service /usr/sbin/appd
   app-1.4-2.x86_64
   app-1.4-2.x86_64
   $ rpm -V app
   S.5....T.    /usr/sbin/appd
   ```

   - A) Move on, because both belong to the `app` package.
   - B) The unit file changed, so restore the package's version of the unit.
   - C) The unit is unchanged, but the content of the executable differs from the records. Find out who changed it and when.
   - D) There is a `T`, so only the time changed and the content is the same.

<details>
<summary>Show Answer</summary>

**Answer: C) The unit is unchanged, but the content of the executable differs from the records. Find out who changed it and when.**

**Explanation:**
`5` means the fingerprint of the content differs, and `S` means the size differs. Asking only for the owner looks fine, and so does checking only the unit. This state shows up only when you ask both questions about each part. The reason may be a legitimate manual replacement, so find out first.

</details>

6. A colleague looked into the executable of an unfamiliar service and concluded, "It is a normal file from the `bash` package, so there is no problem." What was missed?

   ```text
   $ systemctl cat helper.service
   # /etc/systemd/system/helper.service
   [Service]
   ExecStart=/usr/bin/bash /opt/helper/run.sh
   $ rpm -qf /usr/bin/bash
   bash-5.2.15-1.amzn2023.0.2.x86_64
   ```

   - A) Whether `bash` is the latest version.
   - B) The origin and content of the unit file and of `/opt/helper/run.sh`. What really happens is in that script.
   - C) Nothing. The only program that runs is `bash`.
   - D) Every service that calls `bash` is malicious, so it should have been deleted right away.

<details>
<summary>Show Answer</summary>

**Answer: B) The origin and content of the unit file and of `/opt/helper/run.sh`. What really happens is in that script.**

**Explanation:**
The first word of `ExecStart` is only the program that reads the script. You have to ask about the file passed to it as well. Many normal services call scripts through a shell (the kubelet on a kind node does too), so this alone is not evidence of malice.

</details>

7. An automation that checks nodes reports the following and asks, "Delete the services that are not in a package?" What should you do?

   ```text
   $ rpm -qf /etc/systemd/system/kubelet.service /usr/bin/kubelet
   file /etc/systemd/system/kubelet.service is not owned by any package
   file /usr/bin/kubelet is not owned by any package
   ```

   - A) Delete them. An executable outside packages is evidence of a compromise.
   - B) Do not delete them. The node image may have put them there directly, so confirm the origin with a fresh node from the same image and with the records of how the image was built.
   - C) Delete them and reinstall the kubelet with `rpm`, which gives the same state.
   - D) Add the two files to the `rpm` records to silence the warning.

<details>
<summary>Show Answer</summary>

**Answer: B) Do not delete them. The node image may have put them there directly, so confirm the origin with a fresh node from the same image and with the records of how the image was built.**

**Explanation:**
"Not in a package" means the package records do not know who put the file there. In the Amazon Linux 2023 image for EKS and on kind nodes, the kubelet really is outside packages. Without the kubelet, the node cannot run Pods. On the other hand, the name `kubelet` alone does not prove it is normal, so confirm the origin.

</details>

8. A node had two unfamiliar programs. You replaced it with a new node that uses the same AMI and user data. Which statement explains the result best?

   | | Old node | New node |
   |---|---|---|
   | `/etc/systemd/system/sync-x.service` | Present, running | Absent |
   | `agent-y` container | Running | Running |

   - A) `sync-x` existed only on the old node's disk. The configuration of `agent-y` is outside the node, so check cluster configuration such as DaemonSets.
   - B) The replacement failed and the old node's container moved over.
   - C) `agent-y` is a systemd unit too, so look in `/etc/systemd/system` on the new node.
   - D) Both are solved. `agent-y` will disappear soon.

<details>
<summary>Show Answer</summary>

**Answer: A) `sync-x` existed only on the old node's disk. The configuration of `agent-y` is outside the node, so check cluster configuration such as DaemonSets.**

**Explanation:**
A replacement removes whatever was only on the node's disk. A DaemonSet in the cluster's API server creates a Pod on the new node too. Find it with `kubectl get daemonsets -A`. User data or the AMI can also start a container, so look there if the cluster has no answer. The disappearance of `sync-x` is not the end either. If you do not know how it got in, it can come back.

</details>

9. The home directory of user `dev` contains `~/.config/systemd/user/notify.service`, enabled as that user's unit. The server was rebooted and nobody has logged in yet. Which statement is correct in this state?

   ```text
   $ sudo systemctl list-unit-files | grep notify
   $ ls /var/lib/systemd/linger
   dev
   ```

   - A) `notify.service` does not run, because it is not in the `systemctl` list.
   - B) It runs only after `dev` logs in.
   - C) The file is in the wrong directory, because even `systemctl` run as root does not show it.
   - D) Linger is on for `dev`, so it runs at boot without a login. The list above shows only system units.

<details>
<summary>Show Answer</summary>

**Answer: D) Linger is on for `dev`, so it runs at boot without a login. The list above shows only system units.**

**Explanation:**
`/var/lib/systemd/linger` holds the names of users with linger on. The systemd instance of such a user starts at boot and starts the user's units. By default `systemctl` answers about system units only, so user units do not appear even when you run it as root. Look at the unit files in home directories separately.

</details>

## Related Documents

- [Principles of systemd Autostart and File Origin](../../basics/07-systemd-autostart-file-origin.md)
- [systemd Autostart and File Origin Lab](../../labs/basics/07-systemd-autostart-file-origin-lab.md)
