# Principles of ConfigMap Volume Updates and File References Quiz

This quiz practices reading observations to work out which file a process is holding. Unless stated otherwise, the ConfigMap volume is mounted as a directory at `/config`, and enough time has passed after each change.

1. After changing `log_level` from `INFO` to `DEBUG`, you check the following in the container. Which value is PID 1 reading, and why?

   ```text
   $ cat /config/log_level
   DEBUG
   $ readlink /proc/1/fd/3
   /config/..2026_12_22_13_33_46.3752568784/log_level (deleted)
   ```

   PID 1 opened this file at startup and keeps reading it through fd 3.
   - A) `DEBUG`. fd 3 also came from opening `/config/log_level`, so it reads the same file as `cat`.
   - B) `INFO`. fd 3 still refers to the old file, whose name has been removed.
   - C) A read error. The file was deleted, so fd 3 is unusable.
   - D) An empty value. Deleting the file also emptied its contents.

<details>
<summary>Show Answer</summary>

**Answer: B) `INFO`. fd 3 still refers to the old file, whose name has been removed.**

**Explanation:**
`cat` resolved the path again and opened the file in the new directory that `..data` points to. PID 1's fd holds the inode found when it was first opened. `(deleted)` only says that the file's name is gone. The file stays as long as an fd is open, so reads return the old content without an error.

</details>

2. You check `/config/log_level` with two commands before and after a change. A colleague looks only at the first row and says, "The inode is the same, so the volume was not updated." What is the right reply?

   | Command | Before | After |
   |---|---|---|
   | `stat -c %i /config/log_level` | 104664341 | 104664341 |
   | `stat -L -c %i /config/log_level` | 127562822 | 631049549 |

   - A) Correct. The same inode means the same file, so nothing was updated.
   - B) The two commands disagree, so the volume is corrupted.
   - C) The first inode stayed the same because the kubelet overwrote the old file's contents.
   - D) The first row is the inode of the link itself. The inode of the file behind the link changed, so the volume was updated.

<details>
<summary>Show Answer</summary>

**Answer: D) The first row is the inode of the link itself. The inode of the file behind the link changed, so the volume was updated.**

**Explanation:**
`log_level` is a symbolic link containing the text `..data/log_level`. What gets swapped is `..data`, so the `log_level` link can stay as it is. With `-L`, `stat` follows the links to the real file. Had the file been overwritten in place, the inode in the second row would not have changed either.

</details>

3. Two containers run the same code, which opens `/config/log_level` afresh every time. One reads `DEBUG`, the other `INFO`. Taking the source and mount point from `mountinfo` in the container that reads `INFO` gives the following. Which interpretation is correct?

   ```text
   config/..2026_12_22_13_33_46.3752568784/log_level//deleted  ->  /config/log_level
   ```

   - A) A single file was mounted with `subPath`, and that mount is pinned to the old file, whose name has been removed.
   - B) The kubelet has not synced this Pod yet. Wait longer and it becomes `DEBUG`.
   - C) This happened because the process in the container did not close its fd.
   - D) The mount was deleted, exposing a file from the container image.

<details>
<summary>Show Answer</summary>

**Answer: A) A single file was mounted with `subPath`, and that mount is pinned to the old file, whose name has been removed.**

**Explanation:**
The mount source is a file inside the old directory, not the volume directory. At container start, the links were resolved to the end and the resulting file was bind-mounted. `//deleted` means the kubelet has already removed the old file, so the volume update is finished and waiting longer changes nothing. The code opens the path every time, so a held fd is not the cause either.

</details>

4. When an app receives `SIGHUP`, it opens the path again and stores the value it reads in memory. You send `SIGHUP` right after `kubectl patch configmap`. A minute later, `cat /config/log_level` in that app's container prints `WARN`, but the app uses the previous value, `DEBUG`. The signal was handled normally. What is the most likely explanation?
   - A) `SIGHUP` cannot change a value in memory.
   - B) The app read a file mounted with `subPath`.
   - C) When the signal arrived, the path still led to the old file, so the app read the old value again.
   - D) The API Server took a minute to store `WARN`.

<details>
<summary>Show Answer</summary>

**Answer: C) When the signal arrived, the path still led to the old file, so the app read the old value again.**

**Explanation:**
The value in the API and the volume's `..data` change at different times. The swap happens when the kubelet syncs that Pod. Opening the path before then opens the old file. `cat` in the same container prints `WARN`, so this is not a `subPath` problem. Confirm that the file has changed, send the signal again, and the app reads the new value.

</details>

5. You watch both the file `/config/log_level` and the directory `/config` with BusyBox `inotifyd` and change the ConfigMap twice. Only the watcher uses this volume. Which interpretation of the output is correct?

   ```text
   y	/config	..data
   e	/config/log_level
   D	/config/log_level
   x	/config/log_level
   y	/config	..data
   ```

   `y` means a name was moved into the directory, `e` a metadata change, `D` a deleted file, and `x` that the file can no longer be watched.
   - A) The second change had the same file content, so there was no file event.
   - B) The file watch ended along with the old inode, and only the directory watch noticed the second change.
   - C) The kubelet opened `/config/log_level` and wrote the new value into it.
   - D) `D` appeared, so the path `/config/log_level` cannot be opened after the second change.

<details>
<summary>Show Answer</summary>

**Answer: B) The file watch ended along with the old inode, and only the directory watch noticed the second change.**

**Explanation:**
A file watch is tied to the inode found when the watch was added. When that file was deleted, the kernel removed the watch (`x`), and nothing watches the new file. This is why testing only one change looks fine. There is no content change (`c`) or completed write (`w`), so the file was not written in place. The order also matches AtomicWriter: it swaps `..data` first (`y`) and deletes the old file afterwards.

</details>

6. You fix a file watcher so that it re-adds its watch on `/config/log_level` when it receives `IN_IGNORED`. It works on a volume it has to itself. In a Pod where another process keeps the same `/config/log_level` file open, it gets a single `IN_ATTRIB` on the first change and misses everything from the second change on. Why?
   - A) Another process holds the old file, so the file did not go away and `IN_IGNORED` has not arrived yet.
   - B) The kubelet does not update a volume while a process has a file open.
   - C) With `inotify`, only one process can watch a given file.
   - D) `IN_ATTRIB` means a new file was created, so the watch had already moved to the new file.

<details>
<summary>Show Answer</summary>

**Answer: A) Another process holds the old file, so the file did not go away and `IN_IGNORED` has not arrived yet.**

**Explanation:**
Removing the name lowers the link count, which produces `IN_ATTRIB`. But while someone has the file open, the file itself remains, so `IN_DELETE_SELF` and `IN_IGNORED` do not arrive. They come only after that process lets go of the file. Until then the watch stays on the old inode and misses every change in between. Watching the directory for `IN_MOVED_TO` on `..data` detects the swap whether or not the old file goes away.

</details>

7. The value changes `INFO` → `DEBUG` → `WARN`, and one process logs what it reads in three ways. `SIGHUP` was sent only once, and its handler opens the path again to update `memory`. What does the log tell you?

   ```text
   path=INFO fd=INFO memory=INFO
   path=DEBUG fd=INFO memory=INFO
   path=DEBUG fd=INFO memory=DEBUG
   path=WARN fd=INFO memory=DEBUG
   ```

   - A) `fd` is `INFO` because the kubelet failed on the second change.
   - B) `memory` follows every file change automatically, one step behind.
   - C) `SIGHUP` was handled after the `DEBUG` file became visible, and `fd` was not reopened even then.
   - D) `memory` and `fd` hold the same file.

<details>
<summary>Show Answer</summary>

**Answer: C) `SIGHUP` was handled after the `DEBUG` file became visible, and `fd` was not reopened even then.**

**Explanation:**
In the third line, `path` is already `DEBUG` and only `memory` goes from `INFO` to `DEBUG`. The reload happened after the new file was visible. `fd` holds the inode it first opened, so it stays `INFO` however many times the value changes. `memory` does not hold a file. It is a copy of the value that was read, and it stays at `DEBUG` until the next reload.

</details>

## Related Documents

- [Principles of ConfigMap Volume Updates and File References](../../kernel/05-configmap-volume-file-reference.md)
- [ConfigMap Volume Update and File Reference Lab](../../labs/kernel/05-configmap-volume-file-reference-lab.md)
