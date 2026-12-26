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
   - B) It was started at boot and has been running without stopping ever since.
   - C) `report.timer` starts `report.service` when the time comes.
   - D) The outputs contradict each other, so the systemd configuration is broken.

<details>
<summary>Show Answer</summary>

**Answer: C) `report.timer` starts `report.service` when the time comes.**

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

   - A) Only the unit with the same name in `/etc` is read.
   - B) `rpm -V` printed nothing, so the package was not installed correctly.
   - C) systemd merges the two files and uses the `/usr/lib` value where they overlap.
   - D) Changing a unit file always requires a server reboot.

<details>
<summary>Show Answer</summary>

**Answer: A) Only the unit with the same name in `/etc` is read.**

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

   - A) `bash` came from outside packages, which means someone swapped it.
   - B) The dpkg records are corrupted and must be rebuilt.
   - C) `bash` is not installed.
   - D) You do not know yet. Ask again with the resolved path.

<details>
<summary>Show Answer</summary>

**Answer: D) You do not know yet. Ask again with the resolved path.**

**Explanation:**
dpkg looks for the path as it was recorded. On this distribution the `bash` package records the file as `/usr/bin/bash`, so `/bin/bash` is not found. When the answer is "none", first check whether you resolved the path.

</details>

4. You are checking a server for autostart entries. A colleague says, "`rpm -Va` has no lines about services, so no new service was added." What is the right reply?
   - A) Correct. `rpm -Va` compares every file on disk with the records.
   - B) Not correct. Newly added files do not appear in `rpm -Va`.
   - C) Correct, but running `dpkg -V` as well makes it more certain.
   - D) Not correct. `rpm -Va` does not check configuration files such as units.

<details>
<summary>Show Answer</summary>

**Answer: B) Not correct. Newly added files do not appear in `rpm -Va`.**

**Explanation:**
The content check asks whether the files a package installed are unchanged. A file that no package installed is not part of the question, so it passes silently. `dpkg -V` has the same limit. Unit files installed by a package are checked too. The `c` mark appears only on files the package registers as configuration files (mostly in `/etc`) and usually not on units, so do not look only at lines with `c`.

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
   - B) The unit file changed, so restore the package's version of the unit and restart it.
   - C) The content of the executable changed, so find out who changed it.
   - D) There is a `T`, so only the time changed and the content is the same.

<details>
<summary>Show Answer</summary>

**Answer: C) The content of the executable changed, so find out who changed it.**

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
   - B) The unit file and `/opt/helper/run.sh` were not checked.
   - C) Nothing. The only program that runs is `bash`.
   - D) Every service that calls `bash` is malicious, so it should have been deleted right away.

<details>
<summary>Show Answer</summary>

**Answer: B) The unit file and `/opt/helper/run.sh` were not checked.**

**Explanation:**
The first word of `ExecStart` is only the program that reads the script. You have to ask about the file passed to it as well. Many normal services call scripts through a shell (the kubelet on a kind node does too), so this alone is not evidence of malice.

</details>

7. An automation that checks nodes reports the following and asks, "Delete the services that are not in a package?" What should you do?

   ```text
   $ rpm -qf /etc/systemd/system/kubelet.service /usr/bin/kubelet
   file /etc/systemd/system/kubelet.service is not owned by any package
   file /usr/bin/kubelet is not owned by any package
   ```

   - A) Delete them, because an executable outside packages is evidence of a compromise.
   - B) Do not delete them. Check whether they came from the node image.
   - C) Delete them and reinstall the kubelet with `rpm`, which gives the same state.
   - D) Add the two files to the `rpm` records to silence the warning.

<details>
<summary>Show Answer</summary>

**Answer: B) Do not delete them. Check whether they came from the node image.**

**Explanation:**
"Not in a package" means the package records do not know who put the file there. Compare with a fresh node from the same image, and look at the records of how the image was built. In the Amazon Linux 2023 image for EKS and on kind nodes, the kubelet really is outside packages. Without the kubelet, the node cannot run Pods. On the other hand, the name `kubelet` alone does not prove it is normal, so confirm the origin.

</details>

8. A node had two unfamiliar programs. You replaced it with a new node that uses the same AMI and user data. Which statement explains the result best?

   | | Old node | New node |
   |---|---|---|
   | `/etc/systemd/system/sync-x.service` | Present, running | Absent |
   | `agent-y` container | Running | Running |

   - A) The configuration that starts `agent-y` exists somewhere outside the old node's disk.
   - B) The replacement has not finished, so the old node's container moved over to the new one.
   - C) `agent-y` is a systemd unit too, so look in `/etc/systemd/system` on the new node.
   - D) Both are solved. `agent-y` will disappear soon.

<details>
<summary>Show Answer</summary>

**Answer: A) The configuration that starts `agent-y` exists somewhere outside the old node's disk.**

**Explanation:**
A replacement removes whatever was only on the node's disk, such as `sync-x`. A DaemonSet in the cluster's API server creates a Pod on the new node too. Find it with `kubectl get daemonsets -A`. User data or the AMI can also start a container, so look there if the cluster has no answer. The disappearance of `sync-x` is not the end either. If you do not know how it got in, it can come back.

</details>

9. The home directory of user `dev` contains `~/.config/systemd/user/notify.service`, enabled as that user's unit. The server was rebooted and nobody has logged in yet. Which statement is correct in this state?

   ```text
   $ sudo systemctl list-unit-files | grep notify
   $ ls /var/lib/systemd/linger
   dev
   ```

   - A) `notify.service` does not run, because it is not in the `systemctl` list.
   - B) It runs only after `dev` logs in, like every user unit.
   - C) The file is in the wrong directory, because even `systemctl` run as root does not show it.
   - D) It ran at boot, even though `dev` has not logged in.

<details>
<summary>Show Answer</summary>

**Answer: D) It ran at boot, even though `dev` has not logged in.**

**Explanation:**
`/var/lib/systemd/linger` holds the names of users with linger on. The systemd instance of such a user starts at boot and starts the user's units. By default `systemctl` answers about system units only, so user units do not appear even when you run it as root. Look at the unit files in home directories separately.

</details>

10. On a server, an unfamiliar program called `backup-x` runs every five minutes. While it was running, you asked by PID. Where do you look next?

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

    - A) `systemctl list-timers`. It runs every five minutes, so there must be a timer.
    - B) Nowhere. The unit and the executable both belong to a package, so this is normal.
    - C) `/etc/crontab`, `/etc/cron.d/` and the per-user crontabs.
    - D) `ExecStart` in `systemctl cat cron.service`. `backup-x` is written there.

<details>
<summary>Show Answer</summary>

**Answer: C) `/etc/crontab`, `/etc/cron.d/` and the per-user crontabs.**

**Explanation:**
systemd knows only the service called cron. The line that says to run `backup-x` every five minutes is in a file that cron reads. Even when cron itself is a normal program from a package, you still have to check what someone wrote in those files. Then ask where that line's file and `/opt/backup-x/run` each came from.

</details>

## Related Documents

- [Principles of systemd Autostart and File Origin](../../basics/07-systemd-autostart-file-origin.md)
- [systemd Autostart and File Origin Lab](../../labs/basics/07-systemd-autostart-file-origin-lab.md)
