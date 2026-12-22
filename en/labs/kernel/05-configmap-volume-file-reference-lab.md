# ConfigMap Volume Update and File Reference Lab

> **Difficulty**: Intermediate
> **Estimated Time**: 25 minutes (includes up to 3 minutes waiting for volume updates)
> **Verified With**: kind v0.33.0 (Kubernetes v1.37.0), kubectl v1.36.2, Linux arm64 (kernel 6.18.35)
> **Last Updated**: December 22, 2026

## Learning Objectives

- Compare the `..data` link and inodes of a ConfigMap volume before and after a change.
- See how a held fd, a freshly opened file and a value kept in memory diverge within one process.
- Find the file a `subPath` mount holds in `mountinfo`, and see what a container restart changes.
- Observe when a reload picks up the new value, and how a file watch misses the second change.

[Principles of ConfigMap Volume Updates and File References](../../kernel/05-configmap-volume-file-reference.md) explains the reason behind each result. For the basics of creating and injecting ConfigMaps, start with the [ConfigMap and Secret Lab](../core/05-configuration-secrets-lab.md).

## Prerequisites

- [ ] Docker running, [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0, and kubectl v1.36 or later
- [ ] bash. Run the commands in order in **one newly opened terminal**. They share shell variables and functions, so do not switch terminals partway. A new terminal does not have the dedicated `KUBECONFIG`, so `kubectl` would send commands to your usual cluster.
- [ ] Internet access (to pull the kind node image and a Python image)
- [ ] A Linux host. We ran this only on arm64 and did not check macOS or Windows.

A second terminal is optional. You need it only if you want to follow the logs live in step 1.

Timestamps in directory names, inode numbers and wait times differ on every run. **Compare whether values stay the same or change**, not the values themselves.

## Step 0: A Dedicated Cluster

This lab uses a temporary directory and its own kubeconfig. Your usual `~/.kube/config` and current context do not change.

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/cm-ref-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
kind create cluster --name cm-ref-lab --wait 120s \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
kubectl create namespace cm-ref-lab
kubectl config set-context --current --namespace=cm-ref-lab
kubectl get nodes
```

Expected output of the last command. Continue once it shows `Ready`.

```text
NAME                       STATUS   ROLES           AGE   VERSION
cm-ref-lab-control-plane   Ready    control-plane   22s   v1.37.0
```

<details>
<summary>If the node does not become ready</summary>

If the kind node logs show `too many open files`, the host has run out of its inotify limits. See [kind's known issues](https://kind.sigs.k8s.io/docs/user/known-issues/#pod-errors-due-to-too-many-open-files). On a shared server, talk to the administrator before changing limits.

</details>

## Step 1: ConfigMap and Volume Mounts

First, create a small program that reads the value in three ways. It collects all three every 0.2 seconds and prints a line whenever one of them changes.

```bash
cat > "$LAB_DIR/reader.py" <<'EOF'
import os, signal, sys, time

PATH = "/config/log_level"

def read_path():                      # path: open the path again every time
    with open(PATH) as f:
        return f.read().strip()

fd = os.open(PATH, os.O_RDONLY)       # fd: open once and never close
memory = read_path()                  # memory: keep the value read at startup

def reload(signum, frame):            # SIGHUP: open the path again, update memory
    global memory
    memory = read_path()

signal.signal(signal.SIGHUP, reload)
signal.signal(signal.SIGTERM, lambda signum, frame: sys.exit(0))

last = None
while True:
    held = os.pread(fd, 100, 0).decode().strip()   # read the held fd from offset 0
    now = f"path={read_path()} fd={held} memory={memory}"
    if now != last:
        print(time.strftime("%H:%M:%S"), now, flush=True)
        last = now
    time.sleep(0.2)
EOF
kubectl create configmap app-config --from-literal=log_level=INFO
kubectl create configmap lab-code --from-file="$LAB_DIR/reader.py"
```

Now start three containers in one Pod.

| Container | Code | How the ConfigMap is attached |
|---|---|---|
| `dir` | `reader.py` | Volume directory mounted at `/config` |
| `subpath` | `reader.py` (same code) | A single file mounted at `/config/log_level` with `subPath` |
| `watch` | BusyBox `inotifyd` | Directory of its own volume mounted at `/config` |

```bash
cat > "$LAB_DIR/pod.yaml" <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: reader
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: dir
    image: public.ecr.aws/docker/library/python:3.13-alpine
    command: ["python3", "/lab/reader.py"]
    volumeMounts:
    - name: config
      mountPath: /config
      readOnly: true
    - name: code
      mountPath: /lab
      readOnly: true
  - name: subpath
    image: public.ecr.aws/docker/library/python:3.13-alpine
    command: ["python3", "/lab/reader.py"]
    volumeMounts:
    - name: config
      mountPath: /config/log_level
      subPath: log_level
      readOnly: true
    - name: code
      mountPath: /lab
      readOnly: true
  - name: watch
    image: public.ecr.aws/docker/library/python:3.13-alpine
    command: ["inotifyd", "-", "/config/log_level:cweDMx", "/config:y"]
    volumeMounts:
    - name: config-watch
      mountPath: /config
      readOnly: true
  volumes:
  - name: config
    configMap:
      name: app-config
  - name: config-watch
    configMap:
      name: app-config
  - name: code
    configMap:
      name: lab-code
EOF
kubectl apply -f "$LAB_DIR/pod.yaml"
kubectl wait --for=condition=Ready pod/reader --timeout=180s
```

Define four functions you will reuse.

```bash
in_dir() { kubectl exec reader -c dir -- "$@"; }
in_sub() { kubectl exec reader -c subpath -- "$@"; }

# Print the inode of the link itself, then the inode of the file it leads to.
show_inode() {
  in_dir stat -c 'link   inode=%i  %N' /config/log_level
  in_dir stat -L -c 'target inode=%i  links=%h' /config/log_level
}

# Open the path once a second until it shows the wanted value.
wait_level() {
  local start=$SECONDS
  while [ $((SECONDS - start)) -lt 180 ]; do
    if [ "$(in_dir cat /config/log_level)" = "$1" ]; then
      echo "$1 visible after $((SECONDS - start))s"
      return 0
    fi
    sleep 1
  done
  echo "still not $1 after 180s: run 'kubectl describe pod reader'" >&2
  return 1
}
```

Check the startup logs.

```bash
kubectl logs reader -c dir
kubectl logs reader -c subpath
```

```text
13:33:50 path=INFO fd=INFO memory=INFO
13:33:50 path=INFO fd=INFO memory=INFO
```

All three values still match in both containers.

<details>
<summary>Optional: follow the logs live in a second terminal</summary>

Print the path with `echo "$KUBECONFIG"` in the first terminal, then use it in place of `<path>` in the second.

```sh
export KUBECONFIG=<path>
kubectl logs -f reader -c dir
```

</details>

## Step 2: Observe the `..data` Link

```bash
in_dir ls -la /config
in_dir readlink -f /config/log_level
```

```text
total 0
drwxrwxrwx    3 root     root            77 Dec 22 13:33 .
drwxr-xr-x    1 root     root            82 Dec 22 13:33 ..
drwxr-xr-x    2 root     root            23 Dec 22 13:33 ..2026_12_22_13_33_46.3752568784
lrwxrwxrwx    1 root     root            32 Dec 22 13:33 ..data -> ..2026_12_22_13_33_46.3752568784
lrwxrwxrwx    1 root     root            16 Dec 22 13:33 log_level -> ..data/log_level
/config/..2026_12_22_13_33_46.3752568784/log_level
```

`log_level`, which looked like a file, is a link, and so is `..data`. It takes two links to reach the real file inside the timestamped directory.

## Step 3: Compare Inodes Before and After a Change

Record the state before the change. `stat` shows the link itself. `stat -L` shows the file you reach by following the links to the end.

```bash
show_inode
```

```text
link   inode=104664341  '/config/log_level' -> '..data/log_level'
target inode=127562822  links=1
```

Change the value to `DEBUG` and read the file right away.

```bash
kubectl patch configmap app-config -p '{"data":{"log_level":"DEBUG"}}'
kubectl get configmap app-config -o jsonpath='{.data.log_level}{"\n"}'
in_dir cat /config/log_level; echo
```

```text
configmap/app-config patched
DEBUG
INFO
```

The API already has `DEBUG`, but the file still says `INFO`. It changes the next time the kubelet syncs this Pod. If your change happened to land just before a sync, both lines may show `DEBUG`.

**Wait for the update.** Instead of sleeping for a fixed time, open the path once a second until the value appears. With default settings this usually takes less than 90 seconds.

```bash
wait_level DEBUG
```

```text
DEBUG visible after 59s
```

Compare again.

```bash
show_inode
in_dir ls -la /config
```

```text
link   inode=104664341  '/config/log_level' -> '..data/log_level'
target inode=631049549  links=1
total 0
drwxrwxrwx    3 root     root            77 Dec 22 13:35 .
drwxr-xr-x    1 root     root            82 Dec 22 13:33 ..
drwxr-xr-x    2 root     root            23 Dec 22 13:35 ..2026_12_22_13_35_20.3270150209
lrwxrwxrwx    1 root     root            32 Dec 22 13:35 ..data -> ..2026_12_22_13_35_20.3270150209
lrwxrwxrwx    1 root     root            16 Dec 22 13:33 log_level -> ..data/log_level
```

- The inode of the `log_level` link is **the same**. The text stored in it, `..data/log_level`, is unchanged too.
- The inode of the file behind the link is **different**. The file was not edited. It is another file.
- `..data` points to a new directory, and the old directory is no longer listed.

## Step 4: Compare the Held fd with a Freshly Opened File

`reader.py` is PID 1 in the container, and it never closed fd 3, which it opened at startup.

```bash
in_dir cat /config/log_level; echo
in_dir cat /proc/1/fd/3; echo
in_dir readlink /proc/1/fd/3
in_dir stat -L -c 'fd 3 inode=%i  links=%h' /proc/1/fd/3
```

```text
DEBUG
INFO
/config/..2026_12_22_13_33_46.3752568784/log_level (deleted)
fd 3 inode=127562822  links=0
```

Opening the path gives `DEBUG`. Reading through the fd the process holds gives `INFO`. Compare the inode of fd 3 with the value from before the change in step 3. It is the same number. All of its names are gone and its link count is 0, yet the file is still there.

The process saw the same thing.

```bash
kubectl logs reader -c dir
```

```text
13:33:50 path=INFO fd=INFO memory=INFO
13:35:20 path=DEBUG fd=INFO memory=INFO
```

`memory` is `INFO` as well. The symptom looks the same as the fd, but this value lives in a variable, not in a file. The two diverge in step 6.

## Step 5: Compare `subPath` and Restart the Container

The `subpath` container runs the same code as `dir`. It also opens the path afresh every time.

```bash
in_sub cat /config/log_level; echo
in_sub stat -c 'inode=%i  links=%h  %F' /config/log_level
```

```text
INFO
inode=127562822  links=0  regular file
```

The file was just opened, yet it says `INFO`, and its inode matches fd 3 from step 4. It is also a regular file, not a symbolic link. Compare the mount sources of the two containers. `/proc/1/mountinfo` lists the mounts PID 1 sees. Its fourth field is the path of the source and its fifth is the mount point. `show_mount` keeps just those two fields for lines under `/config` and cuts the long kubelet prefix. It is written for this lab's Pod, whose volume names start with `config`. On other Pods, look at the whole line with `grep ' /config' /proc/1/mountinfo`.

```bash
show_mount() { sed -nE 's#^.*kubernetes.io~configmap/(config[^ ]*) (/config[^ ]*) .*#\1  ->  \2#p'; }
in_dir cat /proc/1/mountinfo | show_mount
in_sub cat /proc/1/mountinfo | show_mount
```

```text
config  ->  /config
config/..2026_12_22_13_33_46.3752568784/log_level//deleted  ->  /config/log_level
```

`dir` has the volume directory mounted. `subpath` has a single file from the old directory. `//deleted` means that file's name has been removed.

Now restart only the `subpath` container. The program exits on `SIGTERM`, and the kubelet starts the container again in the same Pod. Run this block only once. It waits for a restart count of 1, so a second run ends in a timeout.

```bash
in_sub kill -TERM 1
kubectl wait pod/reader --timeout=60s \
  --for=jsonpath='{.status.containerStatuses[?(@.name=="subpath")].restartCount}'=1
kubectl wait --for=condition=Ready pod/reader --timeout=60s
sleep 1
kubectl logs reader -c subpath
in_sub cat /proc/1/mountinfo | show_mount
in_dir readlink /proc/1/fd/3
```

```text
pod/reader condition met
pod/reader condition met
13:35:52 path=DEBUG fd=DEBUG memory=DEBUG
config/..2026_12_22_13_35_20.3270150209/log_level  ->  /config/log_level
/config/..2026_12_22_13_33_46.3752568784/log_level (deleted)
```

The restarted container mounted the new file, so all three values are `DEBUG`. In `dir`, which was not restarted, fd 3 still points to the deleted file. What held the old file was not the Pod but **the running container and its process**.

## Step 6: Check Reloads

On `SIGHUP`, the program in `dir` opens the path again and updates `memory`.

```bash
in_dir kill -HUP 1
sleep 1
kubectl logs reader -c dir --tail=1
```

```text
13:36:00 path=DEBUG fd=INFO memory=DEBUG
```

`memory` is now `DEBUG`, and `fd` is still `INFO`. This reload opens the path again to update the variable. It does not close and reopen the fd it was holding.

Next, do it in the wrong order. Change the value to `WARN` and reload **before the file is updated**.

```bash
kubectl patch configmap app-config -p '{"data":{"log_level":"WARN"}}'
in_dir kill -HUP 1
wait_level WARN
sleep 1
kubectl logs reader -c dir --tail=1
```

```text
configmap/app-config patched
WARN visible after 50s
13:36:56 path=WARN fd=INFO memory=DEBUG
```

The file says `WARN`, but `memory` says `DEBUG`. The reload did not fail. At that moment the path still led to the old file. If a sync happened to come before the signal, you may see `memory=WARN` instead. Now that the file has changed, send the signal again.

```bash
in_dir kill -HUP 1
sleep 1
kubectl logs reader -c dir
```

```text
13:33:50 path=INFO fd=INFO memory=INFO
13:35:20 path=DEBUG fd=INFO memory=INFO
13:36:00 path=DEBUG fd=INFO memory=DEBUG
13:36:56 path=WARN fd=INFO memory=DEBUG
13:37:02 path=WARN fd=INFO memory=WARN
```

In the last line, `fd` is still the `INFO` it first opened, two changes later.

Now see how the file watch did. The `watch` container watched both the file `/config/log_level` and the directory `/config` on the same volume.

```bash
kubectl logs reader -c watch
```

```text
y	/config	..data
e	/config/log_level
D	/config/log_level
x	/config/log_level
y	/config	..data
```

| Letter | Meaning (BusyBox `inotifyd`) |
|---|---|
| `y` | A name was moved into the directory (`IN_MOVED_TO`) |
| `e` | Metadata changed (`IN_ATTRIB`). Here, the link count dropped |
| `D` | The watched file was deleted (`IN_DELETE_SELF`) |
| `x` | The file can no longer be watched (`IN_IGNORED`) |

The ConfigMap changed twice, but the file watch (`/config/log_level`) ended with the first change. The directory watch (`/config`) saw `..data` change both times. There is no `c` (content modified) or `w` (writable file closed) anywhere.

## Step 7: Clean Up

```bash
kind delete cluster --name cm-ref-lab
rm -f -- "$LAB_DIR/reader.py" "$LAB_DIR/pod.yaml" "$LAB_DIR/kubeconfig"
rmdir -- "$LAB_DIR"
unset KUBECONFIG LAB_DIR
kind get clusters
```

You are done when `cm-ref-lab` is not in the last line. If you have no other kind clusters, it prints `No kind clusters found.` You can close this terminal.

On a busy host you may see `failed to delete cluster`, and the cluster stays behind. This happened once while we were verifying this document, when Docker did not see the node container exit in time. Running `kind delete cluster --name cm-ref-lab` again removed it.

## Summarize Your Results

Fill in the blanks with your own results.

| Observation | Before the first change | After the first change |
|---|---|---|
| Inode of the `log_level` link | | Same / different |
| Inode of the file behind the link | | Same / different |
| Inode and link count behind fd 3 in `dir` | | |
| Inode and link count of the file `subpath` opens | | |

<details>
<summary>Show sample answers (values from the verification run)</summary>

| Observation | Before the first change | After the first change |
|---|---|---|
| Inode of the `log_level` link | 104664341 | 104664341 (same) |
| Inode of the file behind the link | 127562822 | 631049549 (different) |
| Inode and link count behind fd 3 in `dir` | 127562822, 1 | 127562822, 0 |
| Inode and link count of the file `subpath` opens | 127562822, 1 | 127562822, 0 |

The lab does not print the fd 3 and `subpath` values from before the change. All three references point to the same file at that point, so they come from step 3.

</details>

## Verification Scope

On December 22, 2026, we ran the `bash` blocks in this document from start to finish in the environment above, unmodified and with a 5-second pause between blocks, and copied the output. These outputs come from a single run, so the wait time is not representative. The [principles document](../../kernel/05-configmap-volume-file-reference.md#when-the-swap-happens) has results from repeated delay measurements.

## Next Steps

- [Principles of ConfigMap Volume Updates and File References Quiz](../../quizzes/kernel/05-configmap-volume-file-reference-quiz.md)
- To choose between restarting, reloading and waiting in production, see the blog's [restart decision table](https://blog.atomai.click/configmap-stale-value/#decision) (in Korean).
