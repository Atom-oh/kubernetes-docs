# ConfigMap 卷更新与文件引用实验

> **难度**：中级
> **预计时间**：25 分钟（包括最多 3 分钟的卷更新等待时间）
> **验证环境**：kind v0.33.0（Kubernetes v1.37.0）、kubectl v1.36.2、Linux arm64（内核 6.18.35）
> **最后更新**：2026 年 12 月 22 日

## 学习目标

- 比较 ConfigMap 卷变更前后的 `..data` 链接和 inode。
- 观察同一进程中，已持有的 fd、重新打开的文件和保存在内存中的值如何出现差异。
- 在 `mountinfo` 中找出 `subPath` 挂载所持有的文件，并观察容器重启会带来哪些变化。
- 观察重新加载何时获取新值，以及文件监视为何会漏掉第二次变更。

[ConfigMap 卷更新与文件引用原理](../../kernel/05-configmap-volume-file-reference.md)解释了每个结果背后的原因。若要了解创建和注入 ConfigMap 的基础知识，请从 [ConfigMap 和 Secret 实验](../core/05-configuration-secrets-lab.md)开始。

## 先决条件

- [ ] Docker 正在运行、已安装 [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0，以及 kubectl v1.36 或更高版本
- [ ] bash。请在**一个新打开的终端**中按顺序运行命令。这些命令共用 shell 变量和函数，因此中途不要切换终端。新终端中没有专用的 `KUBECONFIG`，所以 `kubectl` 会向你平时使用的集群发送命令。
- [ ] 可访问互联网（用于拉取 kind 节点镜像和 Python 镜像）
- [ ] Linux 主机。我们只在 arm64 上运行过此实验，未在 macOS 或 Windows 上检查。

第二个终端是可选的。只有在步骤 1 中想要实时查看日志时才需要它。

目录名称中的时间戳、inode 编号和等待时间每次运行都会不同。**请比较数值是否保持不变或发生变化**，而不是比较数值本身。

## 步骤 0：专用集群

本实验使用临时目录和独立的 kubeconfig。你平时使用的 `~/.kube/config` 和当前上下文不会改变。

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/cm-ref-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
kind create cluster --name cm-ref-lab --wait 120s \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
kubectl create namespace cm-ref-lab
kubectl config set-context --current --namespace=cm-ref-lab
kubectl get nodes
```

最后一条命令的预期输出。显示 `Ready` 后即可继续。

```text
NAME                       STATUS   ROLES           AGE   VERSION
cm-ref-lab-control-plane   Ready    control-plane   22s   v1.37.0
```

<details>
<summary>如果节点未变为就绪状态</summary>

如果 kind 节点日志显示 `too many open files`，则主机已耗尽 inotify 限制。请参阅 [kind 的已知问题](https://kind.sigs.k8s.io/docs/user/known-issues/#pod-errors-due-to-too-many-open-files)。在共享服务器上，更改限制之前请先咨询管理员。

</details>

## 步骤 1：ConfigMap 和卷挂载

首先，创建一个以三种方式读取值的小程序。它每 0.2 秒收集一次这三种值，并在其中任一值发生变化时打印一行。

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

现在，在一个 Pod 中启动三个容器。

| 容器 | 代码 | ConfigMap 的挂载方式 |
|---|---|---|
| `dir` | `reader.py` | 将卷目录挂载到 `/config` |
| `subpath` | `reader.py`（相同代码） | 使用 `subPath` 将单个文件挂载到 `/config/log_level` |
| `watch` | BusyBox `inotifyd` | 将其独立卷的目录挂载到 `/config` |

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

定义四个稍后会重复使用的函数。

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

检查启动日志。

```bash
kubectl logs reader -c dir
kubectl logs reader -c subpath
```

```text
13:33:50 path=INFO fd=INFO memory=INFO
13:33:50 path=INFO fd=INFO memory=INFO
```

两个容器中的三种值都仍然一致。

<details>
<summary>可选：在第二个终端中实时查看日志</summary>

在第一个终端中运行 `echo "$KUBECONFIG"` 打印路径，然后在第二个终端中用该路径替换 `<path>`。

```sh
export KUBECONFIG=<path>
kubectl logs -f reader -c dir
```

</details>

## 步骤 2：观察 `..data` 链接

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

看起来像文件的 `log_level` 实际上是一个链接，`..data` 也是如此。要访问带时间戳目录中的真实文件，需要经过两层链接。

## 步骤 3：比较变更前后的 inode

记录变更前的状态。`stat` 显示链接本身。`stat -L` 显示沿链接一路跟随后到达的文件。

```bash
show_inode
```

```text
link   inode=104664341  '/config/log_level' -> '..data/log_level'
target inode=127562822  links=1
```

将值改为 `DEBUG` 并立即读取文件。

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

API 中已经是 `DEBUG`，但文件仍显示 `INFO`。该文件会在 kubelet 下次同步这个 Pod 时发生变化。如果你的变更恰好在一次同步之前生效，两行都可能显示 `DEBUG`。

**等待更新。** 不要固定休眠一段时间，而是每秒打开一次路径，直到出现目标值。在默认设置下，这通常不到 90 秒。

```bash
wait_level DEBUG
```

```text
DEBUG visible after 59s
```

再次比较。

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

- `log_level` 链接的 inode **相同**。其中存储的文本 `..data/log_level` 也没有变化。
- 链接指向的文件 inode **不同**。文件并未被编辑，而是换成了另一个文件。
- `..data` 指向一个新目录，旧目录已不再显示。

## 步骤 4：比较已持有的 fd 与重新打开的文件

`reader.py` 是容器中的 PID 1，它从未关闭启动时打开的 fd 3。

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

打开该路径会读到 `DEBUG`。通过进程持有的 fd 读取则会读到 `INFO`。将 fd 3 的 inode 与步骤 3 中变更前的值进行比较，数字相同。它的所有名称都已消失，链接数为 0，但文件仍然存在。

进程看到的情况也一样。

```bash
kubectl logs reader -c dir
```

```text
13:33:50 path=INFO fd=INFO memory=INFO
13:35:20 path=DEBUG fd=INFO memory=INFO
```

`memory` 也还是 `INFO`。它的表现与 fd 相同，但这个值保存在变量中，而不是文件里。步骤 6 中两者会出现差异。

## 步骤 5：比较 `subPath` 并重启容器

`subpath` 容器运行的代码与 `dir` 相同。它也会在每次读取时重新打开路径。

```bash
in_sub cat /config/log_level; echo
in_sub stat -c 'inode=%i  links=%h  %F' /config/log_level
```

```text
INFO
inode=127562822  links=0  regular file
```

文件刚刚才被打开，但显示的仍是 `INFO`，其 inode 与步骤 4 中 fd 3 的 inode 相同。它也是一个普通文件，而不是符号链接。比较两个容器的挂载源。`/proc/1/mountinfo` 列出 PID 1 所见的挂载。第四个字段是源路径，第五个字段是挂载点。`show_mount` 只保留 `/config` 下各行中的这两个字段，并去掉较长的 kubelet 前缀。该函数适用于本实验的 Pod，其卷名称以 `config` 开头。在其他 Pod 中，可以用 `grep ' /config' /proc/1/mountinfo` 查看完整行。

```bash
show_mount() { sed -nE 's#^.*kubernetes.io~configmap/(config[^ ]*) (/config[^ ]*) .*#\1  ->  \2#p'; }
in_dir cat /proc/1/mountinfo | show_mount
in_sub cat /proc/1/mountinfo | show_mount
```

```text
config  ->  /config
config/..2026_12_22_13_33_46.3752568784/log_level//deleted  ->  /config/log_level
```

`dir` 挂载的是卷目录。`subpath` 挂载的是旧目录中的单个文件。`//deleted` 表示该文件的名称已被移除。

现在只重启 `subpath` 容器。程序收到 `SIGTERM` 后退出，kubelet 会在同一个 Pod 中再次启动该容器。此代码块只能运行一次。它会等待重启计数变为 1，因此第二次运行会超时。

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

重启后的容器挂载了新文件，因此三种值都是 `DEBUG`。而未重启的 `dir` 中，fd 3 仍指向已删除的文件。持有旧文件的不是 Pod，而是**正在运行的容器及其进程**。

## 步骤 6：检查重新加载

收到 `SIGHUP` 时，`dir` 中的程序会重新打开路径并更新 `memory`。

```bash
in_dir kill -HUP 1
sleep 1
kubectl logs reader -c dir --tail=1
```

```text
13:36:00 path=DEBUG fd=INFO memory=DEBUG
```

`memory` 现在是 `DEBUG`，而 `fd` 仍是 `INFO`。这次重新加载会重新打开路径来更新变量，但不会关闭并重新打开它持有的 fd。

接下来，按错误的顺序操作。将值改为 `WARN`，并在**文件更新之前**触发重新加载。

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

文件显示 `WARN`，但 `memory` 显示 `DEBUG`。重新加载并没有失败。当时路径仍指向旧文件。如果同步恰好在信号之前完成，你可能会看到 `memory=WARN`。现在文件已经改变，再发送一次信号。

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

最后一行中，`fd` 仍是它最初打开的 `INFO`，尽管之后又发生了两次变更。

现在看看文件监视的情况。`watch` 容器同时监视了同一个卷中的文件 `/config/log_level` 和目录 `/config`。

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

| 字母 | 含义（BusyBox `inotifyd`） |
|---|---|
| `y` | 一个名称被移入目录（`IN_MOVED_TO`） |
| `e` | 元数据发生变化（`IN_ATTRIB`）。此处是链接数减少 |
| `D` | 被监视的文件已删除（`IN_DELETE_SELF`） |
| `x` | 无法继续监视该文件（`IN_IGNORED`） |

ConfigMap 变更了两次，但文件监视（`/config/log_level`）在第一次变更时就结束了。目录监视（`/config`）两次都观察到了 `..data` 的变化。整个过程中都没有出现 `c`（内容已修改）或 `w`（可写文件已关闭）。

## 步骤 7：清理

```bash
kind delete cluster --name cm-ref-lab
rm -f -- "$LAB_DIR/reader.py" "$LAB_DIR/pod.yaml" "$LAB_DIR/kubeconfig"
rmdir -- "$LAB_DIR"
unset KUBECONFIG LAB_DIR
kind get clusters
```

最后一行中没有 `cm-ref-lab` 时，清理就完成了。如果没有其他 kind 集群，命令会打印 `No kind clusters found.`。现在可以关闭这个终端。

在繁忙的主机上，你可能会看到 `failed to delete cluster`，集群也会残留。我们验证本文档时曾遇到一次这种情况：Docker 没能及时发现节点容器已退出。再次运行 `kind delete cluster --name cm-ref-lab` 后便删除了该集群。

## 总结实验结果

根据自己的实验结果填写空白处。

| 观察项 | 第一次变更前 | 第一次变更后 |
|---|---|---|
| `log_level` 链接的 inode | | 相同 / 不同 |
| 链接所指文件的 inode | | 相同 / 不同 |
| `dir` 中 fd 3 所指文件的 inode 和链接数 | | |
| `subpath` 打开的文件的 inode 和链接数 | | |

<details>
<summary>显示示例答案（取自验证运行的数据）</summary>

| 观察项 | 第一次变更前 | 第一次变更后 |
|---|---|---|
| `log_level` 链接的 inode | 104664341 | 104664341（相同） |
| 链接所指文件的 inode | 127562822 | 631049549（不同） |
| `dir` 中 fd 3 所指文件的 inode 和链接数 | 127562822, 1 | 127562822, 0 |
| `subpath` 打开的文件的 inode 和链接数 | 127562822, 1 | 127562822, 0 |

实验没有打印变更前 fd 3 和 `subpath` 的值。当时这三个引用都指向同一个文件，因此可从步骤 3 得出这些值。

</details>

## 验证范围

2026 年 12 月 22 日，我们在上述环境中从头到尾运行了本文档中的 `bash` 代码块，未作修改，并在代码块之间暂停 5 秒，然后复制了输出。这些输出来自单次运行，因此等待时间不具代表性。[原理文档](../../kernel/05-configmap-volume-file-reference.md#when-the-swap-happens)包含重复延迟测量的结果。

## 后续步骤

- [ConfigMap 卷更新与文件引用原理测验](../../quizzes/kernel/05-configmap-volume-file-reference-quiz.md)
- 若要在生产环境中决定是重启、重新加载还是等待，请参阅博客中的[重启决策表](https://blog.atomai.click/configmap-stale-value/#decision)（韩语）。
