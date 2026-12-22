# Principles of ConfigMap Volume Updates and File References

> **Supported Versions**: Kubernetes v1.37 (source code and lab baseline), Linux nodes\
> **Last Updated**: December 22, 2026

You change a ConfigMap, wait, and run `cat /config/log_level` in the container. It prints the new value. Yet a process running in that same container keeps reading the old one. **The path is the same, so why are the values different?**

The short answer is that they are reading **different files**. `cat` followed the path just now and opened the new file. The process still holds the old file it opened earlier. This document explains how that happens in terms of paths, inodes and file descriptors (fds).

## What You Need First

| Concept | As much as this document needs | Read more |
|---|---|---|
| File descriptor | A number that refers to a file the process opened | [What the Kernel Does When cat Reads a File](./00-cat-system-calls.md) |
| Mount namespace | Each container can have a different file system at the same path | [Kernel Features Behind Containers](./01-container-primitives.md) |
| Pods and volumes | A volume is mounted at a path in a container | [Storage](../core/04-storage.md) |
| Using ConfigMaps | Injected as environment variables, volumes or `subPath` | [Configuration](../core/05-configuration-secrets.md) |

Inodes and symbolic links are explained next.

## 1. A Path Is Directions, an Inode Is the File

A file's contents, permissions and size belong to its **inode**, which a file system identifies by number. A directory is a list of "name → inode number" entries. Names and files are therefore separate things. Removing a name, or attaching it to another file, does not edit the original file's contents.

An inode keeps a **link count**, the number of names that refer to it. Removing a name lowers the count by one.

A **symbolic link** is a special file whose content is another path. The kernel follows a path one component at a time, and when it meets a symbolic link it continues along the path written there ([path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html)). What matters is that **this happens again every time the path is used**. If a link in the middle changes, the same path string leads to a different inode.

A ConfigMap volume is built exactly this way. Mount a volume with a single key, `log_level`, at `/config`, and there are two links between the path and the real file.

```text
/config/log_level  →  ..data/log_level
/config/..data     →  ..2026_12_22_10_38_44.2911705480   (timestamped directory)
```

## 2. open Turns a Path into an Inode and Holds It

`open()` follows the path to its end, finds an inode, and records the result in an **open file description** inside the kernel. It holds which file this is and how far it has been read. The fd the process receives is a number that refers to it.

```text
path  ──(resolved once, at open)──▶  inode
fd    ──▶  open file description  ──▶  inode      (the path is no longer involved)
```

[open(2)](https://man7.org/linux/man-pages/man2/open.2.html) states that this reference is unaffected if the path is later removed or changed to refer to a different file. Rewinding the fd with `lseek()` therefore goes back to **the start of the same file**. It does not look up the path again.

That is enough to tell these two pieces of code apart.

| What the code does | Resolves the path each time? | File it reads after the link changes |
|---|---|---|
| `open` → `read` → `close` on every read | Yes | The new file |
| `open` once, then repeat `lseek` → `read` | No | The file it first opened |

## 3. kubelet Swaps a Link Instead of Editing the File

The files in a ConfigMap volume are written by the kubelet on the node, using code called **AtomicWriter**. When it decides the content has changed, it proceeds in this order ([atomic_writer.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/atomic_writer.go), condensed for Linux).

1. Create a **new directory** named after the current time.
2. Write every key into it as a **new file**. New files have new inodes.
3. Create a symbolic link `..data_tmp` that points to the new directory.
4. Rename `..data_tmp` to `..data`.
5. Delete the old directory and the files in it.

Step 4 is the key. [rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html) atomically replaces a name that already exists. If that name is a symbolic link, **the link itself** is replaced, not what it points to. Anyone following `..data` sees either the old directory or the new one, never a half-written file. Overwriting a file in place could expose a reader to partly changed content.

Atomicity covers only a single resolution of `..data`. If a ConfigMap has several keys and the swap lands between two opens, the first file can come from the old version and the second from the new one.

The diagram shows which file each of three references reaches before and after the swap. It leaves out the `log_level` link, which does not change, and draws only `..data`.

![What three references point at before and after a ConfigMap volume swap. Before the swap, the path /config/log_level, the held fd 3 and the subPath mount all point at inode A (INFO, link count 1) in the old directory. After the swap, the ..data link points at the new directory, so only the path reaches inode B (DEBUG, link count 1). fd 3 and the subPath mount still point at inode A (INFO), which has no name left and a link count of 0.](../.gitbook/assets/en-kernel-05-configmap-volume-file-reference-0.svg)

### When the Swap Happens

Changing a ConfigMap does not trigger the swap at once. The kubelet has to reach its next sync of that Pod. The default sync interval is 60 seconds, and the v1.37 source adds up to 50% at random ([pod_workers.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/kubelet/pod_workers.go)). On top of that comes the time for the new value to reach the kubelet, which depends on its change detection strategy. The measurements below use the default, `Watch`.

A [blog post that measured this topic](https://blog.atomai.click/configmap-stale-value/#sync) (in Korean) recorded the time from the completed API change until the new file was visible. After each new file appeared, the test waited a random 5–95 seconds before the next change. Each environment used one Pod on one node.

| Environment | Samples | Median | Maximum |
|---|---|---|---|
| kind (Kubernetes v1.37.0) | 30 | 43.9 s | 83.3 s |
| EKS (node v1.37.4, Seoul Region) | 30 | 41.7 s | 82.2 s |

The same post covers a run with a shorter sync interval and a way to trigger the update sooner.

## 4. An Open File Outlives Its Name

AtomicWriter's last step deletes the old file. You might expect a process that has it open to hit an error, but it does not. According to [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html), if a process still has the file open when its last name is removed, the file remains until the last fd is closed. What gets deleted is the **name**. The file goes away only when nothing refers to it.

The blog recorded these values around one change, in one Pod on EKS (node v1.37.4).

| | Before the change | After the change |
|---|---|---|
| Inode reached through the path | 35718116 (`INFO`) | 18943584 (`DEBUG`) |
| Inode behind the process's fd 3 | 35718116 | 35718116 |
| Link count of that inode | 1 | 0 |
| What `/proc/<PID>/fd/3` shows | `…/log_level` | `…/log_level (deleted)` |

Source: [snapshot.jsonl in the measurement data](https://github.com/Atom-oh/tech-blog/blob/d3fdea1/assets/data/configmap-stale-value/eks/snapshot.jsonl). The kind run had different numbers and the same pattern.

The process reads `INFO` without an error. **That is what makes the problem hard to notice.** The read succeeded. It just read the old file.

### The Same Situation Without Kubernetes

Nothing so far is specific to Kubernetes. Directories, symbolic links and `rename` in a Linux terminal are enough to reproduce it. GNU `mv -T` replaces the link itself instead of moving into the directory it points to.

```bash
(
  cd "$(mktemp -d)" || exit 1
  mkdir v1 && echo INFO > v1/log_level
  ln -s v1 ..data && ln -s ..data/log_level log_level
  exec 3< log_level                               # open it and never close it

  mkdir v2 && echo DEBUG > v2/log_level           # new directory, new file
  ln -s v2 ..data_tmp && mv -T ..data_tmp ..data  # swap the link with rename
  rm -r v1                                        # delete the old file's name

  echo "path: $(cat log_level)"
  echo "fd 3: $(cat <&3)"
  readlink /proc/self/fd/3
  rm -r v2 ..data log_level && rmdir "$PWD"
)
```

This is the output on a local Linux machine. The temporary directory name differs on every run.

```text
path: DEBUG
fd 3: INFO
/tmp/tmp.3zsDpelCal/v1/log_level (deleted)
```

`cat log_level` resolved the path again. `cat <&3` inherited the fd the shell was holding. That is the question from the introduction, reproduced in a few lines.

## 5. subPath Bind-Mounts a Single File

A container that mounts with `subPath` reads the old value even if it opens the path afresh every time. Going by the table in section 2, it should see the new one. This time the **mount**, not an fd, is holding the old file.

A bind mount makes an existing directory or file visible at another path. The difference is what gets mounted.

| | Directory mount | `subPath` mount |
|---|---|---|
| What is mounted | The whole volume directory | One file, found at container start |
| What the container sees | The `..data` and `log_level` links | A regular file, `log_level` |
| Opening the path again | Follows the current `..data` | Has no link to follow |

When it starts a container, the kubelet **resolves the symbolic links in the `subPath` all the way, in advance**. It opens the real file it found and bind-mounts it using that fd (`/proc/<kubelet PID>/fd/<number>`) as the source ([subpath_linux.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/subpath/subpath_linux.go)). The design prevents links from escaping the volume, but it also pins the container's `/config/log_level` to one inode.

When `..data` changes later and the old file loses its name, the mount still holds the file, so it stays. In `/proc/<PID>/mountinfo`, the source path gains a `//deleted` suffix. The principle is the same as with an fd. Only the holder differs.

When the container starts again, the kubelet compares the mounted file with the file the path leads to now. If they differ, it unmounts and mounts again. That is why restarting only the container, without recreating the Pod, is enough for `subPath` to point at the new file.

## 6. What File Watches Miss

Many programs use `inotify` to reread a file only when it changes, instead of opening the path every time. But when `inotify` watches a file, the kernel watches **the inode it found at that moment**, not the path. It also follows symbolic links by default ([inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html)). After fds and `subPath`, this is the third way to get tied to the old file.

Here is AtomicWriter's sequence from the watcher's side.

| What AtomicWriter does | Watching the file `/config/log_level` | Watching the directory `/config` |
|---|---|---|
| Writes new files in a new directory | Nothing (a different inode) | `IN_CREATE` for the new directory |
| Creates `..data_tmp` | Nothing | `IN_CREATE`, name `..data_tmp` |
| Renames `..data_tmp` to `..data` | Nothing | `IN_MOVED_FROM` `..data_tmp`, `IN_MOVED_TO` `..data` |
| Removes the old file's name | `IN_ATTRIB` → `IN_DELETE_SELF` → `IN_IGNORED` | `IN_DELETE` for the old directory |

Three ways to miss an update follow from this.

- **Waiting for content-change events.** Nothing writes to the old file, so `IN_MODIFY` and `IN_CLOSE_WRITE` never arrive.
- **Watching the directory but filtering for the name `log_level`.** The name that changes is `..data`. The `log_level` link itself stays as it was.
- **Not re-adding the file watch.** `IN_IGNORED` means the kernel removed the watch. The program notices the first change and silently misses every one after it.

The blog compared five watching methods over the 30 changes that followed the first. The three above noticed 0 of 30 on both kind (v1.37.0) and EKS (v1.37.4). Watching for `IN_MOVED_TO` on `..data` noticed 30 of 30 on both ([file watch results](https://blog.atomai.click/configmap-stale-value/#watch), in Korean). AtomicWriter's own comments also tell consumers to monitor the `..data` link.

### While Someone Holds the Old File, the Delete Signal Is Delayed

Is it enough, then, to re-add the watch on every `IN_IGNORED`? On a volume that only the watcher uses, it works. In the same blog measurement it noticed 30 of 30 changes in both environments. It is different when another process has the old file open. The inode stays after its name is removed, and `IN_DELETE_SELF` and `IN_IGNORED` arrive only when the inode actually goes away. Any change in between is missed.

We checked this three times on kind (v1.37.0), with a fresh Pod each time. One volume was used only by the watcher. On the other, a separate process kept `/config/log_level` open. We changed the ConfigMap twice and then stopped that process. The table lists the events the **file watch** received. All three runs gave the same result.

| When | Volume used only by the watcher | Volume where another process has the old file open |
|---|---|---|
| First change | `IN_ATTRIB`, `IN_DELETE_SELF`, `IN_IGNORED` | `IN_ATTRIB` only |
| Second change | Nothing (the watch has already ended) | Nothing (the watch is still on the old inode) |
| After the holding process stopped | Nothing | `IN_DELETE_SELF`, `IN_IGNORED` |

In the same test, watching the directory for `..data` noticed both changes on both volumes. It looks at the name at the moment of the swap, so it does not matter when the old file goes away. To shorten the wait, the test changed a Pod annotation after each update, which triggers an earlier sync. The script and raw output are in the [example directory](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/configmap-file-reference/README.md).

## Narrowing Down the Cause from What You Observe

When a process reads an old value, `/proc` shows what is holding it. Wait long enough for the update, then check three things inside the container. If the process is not PID 1, replace the `1`.

```bash
cat /config/log_level                             # the value the path leads to now
ls -l /proc/1/fd | grep '/config/.*(deleted)'     # fds holding a deleted config file
grep ' /config' /proc/1/mountinfo                 # mounts under /config and their sources
```

| What you see | What holds the old value |
|---|---|
| The path has the new value, and the `fd` list shows `/config/..<timestamp>/log_level (deleted)` | An fd the process opened |
| The path has the old value too, and the source in `mountinfo` shows `//deleted` | A `subPath` mount |
| The path has the old value too, and there is no `//deleted` | Nothing. The volume has not been updated yet. Wait longer, or check that you changed the right ConfigMap and that the Pod events show no errors |
| The path has the new value and neither trace is present | A value stored in process memory or an environment variable. Not a file reference problem |

`(deleted)` also appears on deleted temporary files and logs, so check that the path is your config file. The last row is **a copy inside the process**, not an old file. Inspecting the file will not give you the answer.

Whether to restart, reload or wait once you know the cause is an operational decision. See the blog's [restart decision table](https://blog.atomai.click/configmap-stale-value/#decision) (in Korean).

## Check Your Understanding

A program opens `/config/log_level` once, then rewinds with `lseek` and reads it every second. You change the ConfigMap twice, `INFO` → `DEBUG` → `WARN`, waiting long enough each time. What does the program read now?

<details>
<summary>Show Answer</summary>

`INFO`. The fd holds the inode that was opened first, and `lseek` only moves the read position within that file. Note that it stays at **the first value it opened**, not at the previous value, `DEBUG`. The program never opened the `DEBUG` file.

</details>

## Try It Yourself

- [ConfigMap Volume Update and File Reference Lab](../labs/kernel/05-configmap-volume-file-reference-lab.md): observe links, inodes, fds, `subPath` and reloads step by step in kind.
- [Interpret observations in the quiz](../quizzes/kernel/05-configmap-volume-file-reference-quiz.md)

## Scope of This Document

This document covers ConfigMap volumes on Linux nodes. On Windows, AtomicWriter removes and recreates the link instead of using `rename`, so the atomicity described in section 3 does not carry over. We did not check updates of Secret, downward API or projected volumes here. The source code descriptions are based on v1.37.0 and may differ in other versions.

## References

- Linux man-pages: [open(2)](https://man7.org/linux/man-pages/man2/open.2.html) · [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html) · [rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html) · [path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html) · [inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html)
- Kubernetes v1.37.0 source: [atomic_writer.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/atomic_writer.go) · [subpath_linux.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/subpath/subpath_linux.go) · [pod_workers.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/kubelet/pod_workers.go)
- [Kubernetes documentation · ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- Measurements and operational guidance: [the ConfigMap stale-value post](https://blog.atomai.click/configmap-stale-value/) (in Korean)
