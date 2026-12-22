# ConfigMap 볼륨 갱신과 파일 참조 실습

> **난이도**: 중급
> **예상 소요 시간**: 25분 (볼륨 갱신을 기다리는 시간 최대 3분 포함)
> **검증 환경**: kind v0.33.0 (Kubernetes v1.37.0), kubectl v1.36.2, Linux arm64 (커널 6.18.35)
> **마지막 업데이트**: 2026년 12월 22일

## 학습 목표

- ConfigMap 볼륨의 `..data` 링크와 inode를 변경 전후로 비교합니다.
- 같은 프로세스 안에서 유지한 fd, 새로 연 파일, 메모리에 저장한 값이 어떻게 갈리는지 봅니다.
- `subPath` 마운트가 붙잡은 파일을 `mountinfo`에서 찾고, 컨테이너를 재시작하면 무엇이 달라지는지 확인합니다.
- 리로드가 새 값을 읽는 시점과, 파일 감시가 두 번째 변경을 놓치는 모습을 관찰합니다.

각 결과의 이유는 [ConfigMap 볼륨 갱신과 파일 참조의 원리](../../kernel/05-configmap-volume-file-reference.md)에서 설명합니다. ConfigMap을 만들고 주입하는 기본 방법은 [ConfigMap과 Secret 실습](../core/05-configuration-secrets-lab.md)을 먼저 보세요.

## 사전 요구 사항

- [ ] 실행 중인 Docker, [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0, kubectl v1.36 이상
- [ ] bash. 아래 명령은 **새로 연 터미널 하나**에서 순서대로 실행합니다. 셸 변수와 함수를 이어서 쓰므로 중간에 터미널을 바꾸지 마세요. 새 터미널에는 전용 `KUBECONFIG`가 없어서 `kubectl`이 평소에 쓰는 클러스터로 명령을 보냅니다.
- [ ] 인터넷 연결 (kind 노드 이미지와 Python 이미지를 내려받음)
- [ ] Linux 호스트. arm64에서만 실행해 봤습니다. macOS와 Windows에서는 확인하지 않았습니다.

두 번째 터미널은 선택입니다. 단계 1에서 로그를 실시간으로 보고 싶을 때만 엽니다.

디렉터리 이름의 시각, inode 번호, 기다린 시간은 실행할 때마다 다릅니다. **값 자체가 아니라 앞뒤로 같은지 달라졌는지**를 비교하세요.

## 단계 0: 전용 클러스터

이 실습은 임시 디렉터리와 전용 kubeconfig를 씁니다. 평소에 쓰는 `~/.kube/config`와 현재 컨텍스트는 바뀌지 않습니다.

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/cm-ref-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
kind create cluster --name cm-ref-lab --wait 120s \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
kubectl create namespace cm-ref-lab
kubectl config set-context --current --namespace=cm-ref-lab
kubectl get nodes
```

마지막 명령의 예상 출력입니다. `Ready`이면 다음으로 갑니다.

```text
NAME                       STATUS   ROLES           AGE   VERSION
cm-ref-lab-control-plane   Ready    control-plane   22s   v1.37.0
```

<details>
<summary>노드가 준비되지 않는다면</summary>

kind 노드 로그에 `too many open files`가 보이면 호스트의 inotify 한도가 찼다는 뜻입니다. [kind의 알려진 문제](https://kind.sigs.k8s.io/docs/user/known-issues/#pod-errors-due-to-too-many-open-files)를 참고하세요. 공용 서버라면 한도를 바꾸기 전에 관리자와 상의하세요.

</details>

## 단계 1: ConfigMap과 볼륨 마운트

먼저 값을 세 가지 방법으로 읽는 작은 프로그램을 만듭니다. 0.2초마다 세 값을 모으고, 하나라도 달라지면 한 줄을 출력합니다.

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

이제 컨테이너 세 개를 한 Pod에 띄웁니다.

| 컨테이너 | 코드 | ConfigMap을 붙이는 방법 |
|---|---|---|
| `dir` | `reader.py` | 볼륨 디렉터리를 `/config`에 마운트 |
| `subpath` | `reader.py` (같은 코드) | `subPath`로 파일 하나를 `/config/log_level`에 마운트 |
| `watch` | BusyBox `inotifyd` | 전용 볼륨의 디렉터리를 `/config`에 마운트 |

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

뒤에서 반복해서 쓸 함수 네 개를 정의합니다.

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

시작 로그를 확인합니다.

```bash
kubectl logs reader -c dir
kubectl logs reader -c subpath
```

```text
13:33:50 path=INFO fd=INFO memory=INFO
13:33:50 path=INFO fd=INFO memory=INFO
```

아직은 두 컨테이너 모두 세 값이 같습니다.

<details>
<summary>선택: 두 번째 터미널에서 로그를 실시간으로 보기</summary>

첫 번째 터미널에서 `echo "$KUBECONFIG"`로 경로를 확인하고, 두 번째 터미널에서 아래 `<경로>` 자리에 넣습니다.

```sh
export KUBECONFIG=<경로>
kubectl logs -f reader -c dir
```

</details>

## 단계 2: `..data` 링크 관찰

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

파일처럼 쓰던 `log_level`은 링크이고, `..data`도 링크입니다. 링크 두 개를 지나야 시각이 적힌 디렉터리 안의 실제 파일에 닿습니다.

## 단계 3: 변경 전후 inode 비교

변경 전 상태를 기록합니다. `stat`은 링크 자체를, `stat -L`은 링크를 끝까지 따라간 파일을 보여 줍니다.

```bash
show_inode
```

```text
link   inode=104664341  '/config/log_level' -> '..data/log_level'
target inode=127562822  links=1
```

값을 `DEBUG`로 바꾸고 곧바로 파일을 읽어 봅니다.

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

API의 값은 `DEBUG`인데 파일은 아직 `INFO`입니다. kubelet이 다음에 이 Pod를 동기화할 때 파일이 바뀝니다. 우연히 동기화 직전에 바꿨다면 두 줄 모두 `DEBUG`일 수 있습니다.

**갱신 기다리기.** `sleep`으로 정해진 시간을 기다리는 대신 값이 보일 때까지 1초마다 다시 엽니다. 기본 설정에서는 대개 90초 안에 끝납니다.

```bash
wait_level DEBUG
```

```text
DEBUG visible after 59s
```

다시 비교합니다.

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

- `log_level` 링크의 inode는 **그대로**입니다. 링크에 적힌 글자 `..data/log_level`도 같습니다.
- 링크를 따라간 파일의 inode는 **달라졌습니다**. 파일을 고쳐 쓴 것이 아니라 다른 파일입니다.
- `..data`가 새 디렉터리를 가리키고, 옛 디렉터리는 목록에 없습니다.

## 단계 4: 유지한 fd와 새로 연 파일 비교

`reader.py`는 컨테이너의 PID 1이고, 시작할 때 연 fd 3을 닫지 않았습니다.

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

경로로 열면 `DEBUG`, 프로세스가 쥔 fd로 읽으면 `INFO`입니다. fd 3의 inode를 단계 3의 변경 전 값과 비교하세요. 같은 번호입니다. 이름이 모두 지워져 링크 수가 0인데도 파일은 남아 있습니다.

프로세스 자신이 본 값도 같습니다.

```bash
kubectl logs reader -c dir
```

```text
13:33:50 path=INFO fd=INFO memory=INFO
13:35:20 path=DEBUG fd=INFO memory=INFO
```

`memory`도 `INFO`입니다. 겉으로는 fd와 같은 증상이지만, 이 값은 파일이 아니라 변수에 있습니다. 단계 6에서 둘이 갈립니다.

## 단계 5: `subPath` 비교와 컨테이너 재시작

`subpath` 컨테이너의 코드는 `dir`과 같습니다. 경로를 매번 새로 여는 것도 같습니다.

```bash
in_sub cat /config/log_level; echo
in_sub stat -c 'inode=%i  links=%h  %F' /config/log_level
```

```text
INFO
inode=127562822  links=0  regular file
```

새로 열었는데 `INFO`이고, inode는 단계 4의 fd 3과 같습니다. 종류도 심볼릭 링크가 아니라 일반 파일입니다. 두 컨테이너의 마운트 원본을 비교합니다. `/proc/1/mountinfo`는 PID 1이 보는 마운트 목록이고, 네 번째 칸이 원본의 경로, 다섯 번째 칸이 마운트 지점입니다. `show_mount`는 `/config` 아래의 줄에서 이 두 칸만 뽑아 kubelet 경로의 긴 앞부분을 뗍니다. 볼륨 이름이 `config`로 시작하는 이 실습의 Pod에 맞춘 함수이므로, 다른 Pod에서는 `grep ' /config' /proc/1/mountinfo`로 줄 전체를 보세요.

```bash
show_mount() { sed -nE 's#^.*kubernetes.io~configmap/(config[^ ]*) (/config[^ ]*) .*#\1  ->  \2#p'; }
in_dir cat /proc/1/mountinfo | show_mount
in_sub cat /proc/1/mountinfo | show_mount
```

```text
config  ->  /config
config/..2026_12_22_13_33_46.3752568784/log_level//deleted  ->  /config/log_level
```

`dir`에는 볼륨 디렉터리가, `subpath`에는 옛 디렉터리 안의 파일 하나가 붙어 있습니다. `//deleted`는 그 파일의 이름이 지워졌다는 표시입니다.

이제 `subpath` 컨테이너만 재시작합니다. `SIGTERM`을 받으면 프로그램이 끝나고, kubelet이 같은 Pod 안에서 컨테이너를 다시 띄웁니다. 이 블록은 한 번만 실행하세요. 재시작 횟수가 1이 되기를 기다리므로 두 번째에는 시간 초과로 끝납니다.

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

재시작한 컨테이너는 새 파일을 다시 마운트해 세 값 모두 `DEBUG`입니다. 재시작하지 않은 `dir`의 fd 3은 여전히 지워진 파일을 가리킵니다. 옛 파일을 붙잡고 있던 것은 Pod가 아니라 **실행 중인 컨테이너와 그 프로세스**입니다.

## 단계 6: 리로드 확인

`dir`의 프로그램은 `SIGHUP`을 받으면 경로를 다시 열어 `memory`를 바꿉니다.

```bash
in_dir kill -HUP 1
sleep 1
kubectl logs reader -c dir --tail=1
```

```text
13:36:00 path=DEBUG fd=INFO memory=DEBUG
```

`memory`는 `DEBUG`가 됐고 `fd`는 `INFO` 그대로입니다. 이 리로드는 경로를 다시 열어 변수를 바꿀 뿐, 쥐고 있던 fd를 닫고 다시 열지 않기 때문입니다.

이번에는 순서를 어겨 봅니다. 값을 `WARN`으로 바꾸고 **파일이 갱신되기 전에** 리로드합니다.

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

파일은 `WARN`인데 `memory`는 `DEBUG`입니다. 리로드가 실패한 것이 아니라, 그때 경로가 가리키던 파일이 아직 옛 파일이었습니다. 우연히 신호보다 동기화가 먼저 일어났다면 `memory=WARN`이 나올 수 있습니다. 파일이 바뀐 지금 다시 보냅니다.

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

마지막 줄에서 `fd`는 두 번의 변경을 지나고도 처음 연 `INFO`입니다.

파일 감시는 어땠는지 봅니다. `watch` 컨테이너는 같은 볼륨에서 파일 `/config/log_level`과 디렉터리 `/config`를 함께 감시했습니다.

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

| 글자 | 뜻 (BusyBox `inotifyd`) |
|---|---|
| `y` | 디렉터리 안으로 이름이 옮겨짐 (`IN_MOVED_TO`) |
| `e` | 메타데이터가 바뀜 (`IN_ATTRIB`). 여기서는 링크 수 감소 |
| `D` | 감시하던 파일이 지워짐 (`IN_DELETE_SELF`) |
| `x` | 더는 감시할 수 없음 (`IN_IGNORED`) |

ConfigMap을 두 번 바꿨는데 파일 감시(`/config/log_level`)는 첫 변경에서 끝났습니다. 디렉터리 감시(`/config`)는 `..data`가 바뀐 순간을 두 번 모두 봤습니다. 파일의 내용이 수정됐다는 `c`와 쓰기를 마쳤다는 `w`는 한 번도 없습니다.

## 단계 7: 정리

```bash
kind delete cluster --name cm-ref-lab
rm -f -- "$LAB_DIR/reader.py" "$LAB_DIR/pod.yaml" "$LAB_DIR/kubeconfig"
rmdir -- "$LAB_DIR"
unset KUBECONFIG LAB_DIR
kind get clusters
```

마지막 줄에 `cm-ref-lab`이 없으면 끝입니다. 다른 kind 클러스터가 없으면 `No kind clusters found.`가 나옵니다. 이 터미널은 닫아도 됩니다.

호스트가 바쁘면 `failed to delete cluster`가 나오고 클러스터가 남을 수 있습니다. 이 문서를 검증할 때도 Docker가 노드 컨테이너의 종료를 제때 확인하지 못해 한 번 실패했고, `kind delete cluster --name cm-ref-lab`을 다시 실행해 지웠습니다.

## 결과 정리

여러분의 결과로 빈칸을 채워 보세요.

| 관찰 | 첫 변경 전 | 첫 변경 후 |
|---|---|---|
| `log_level` 링크의 inode | | 같음 / 다름 |
| 링크를 따라간 파일의 inode | | 같음 / 다름 |
| `dir`의 fd 3이 가리키는 inode와 링크 수 | | |
| `subpath`가 연 파일의 inode와 링크 수 | | |

<details>
<summary>예시 답 보기 (검증 실행의 값)</summary>

| 관찰 | 첫 변경 전 | 첫 변경 후 |
|---|---|---|
| `log_level` 링크의 inode | 104664341 | 104664341 (같음) |
| 링크를 따라간 파일의 inode | 127562822 | 631049549 (다름) |
| `dir`의 fd 3이 가리키는 inode와 링크 수 | 127562822, 1 | 127562822, 0 |
| `subpath`가 연 파일의 inode와 링크 수 | 127562822, 1 | 127562822, 0 |

변경 전의 fd 3과 `subpath` 값은 실습에서 따로 출력하지 않았습니다. 세 참조 모두 같은 파일을 가리키므로 단계 3의 값에서 얻습니다.

</details>

## 검증 범위

이 문서의 `bash` 블록을 2026년 12월 22일에 위 검증 환경에서 처음부터 끝까지 그대로 실행하고 그 출력을 옮겼습니다. 블록 사이는 5초씩 쉬었습니다. 출력은 한 번의 실행에서 나온 것이므로 기다린 시간은 대표값이 아닙니다. 지연을 여러 번 잰 결과는 [원리 문서](../../kernel/05-configmap-volume-file-reference.md#언제-교체되나)에 있습니다.

## 다음 단계

- [ConfigMap 볼륨 갱신과 파일 참조의 원리 퀴즈](../../quizzes/kernel/05-configmap-volume-file-reference-quiz.md)
- 운영에서 재시작, 리로드, 대기 중 무엇을 고를지는 블로그의 [재시작 판단표](https://blog.atomai.click/configmap-stale-value/#decision)를 보세요.
