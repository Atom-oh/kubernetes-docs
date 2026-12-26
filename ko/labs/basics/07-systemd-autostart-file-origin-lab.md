# systemd 자동 실행과 파일 출처 추적 실습

> **난이도**: 초급 (단계 6, 8은 중급)\
> **예상 소요 시간**: 30분 (이미지를 처음 내려받는 시간은 별도)\
> **검증 환경**: Docker Engine 25.0.16, kind v0.33.0 (Kubernetes v1.37.0, Debian 13, systemd 257, dpkg 1.22.22), Amazon Linux 2023 컨테이너 (rpm 4.16), kubectl v1.36.2, Linux arm64\
> **마지막 업데이트**: 2026년 12월 26일

## 학습 목표

- 자동으로 실행되는 프로그램의 설정 파일과 실행 파일을 찾습니다.
- 각 파일을 어느 패키지가 넣었는지 묻고, 패키지 밖의 정상 파일을 직접 봅니다.
- 서비스를 추가하고 노드 컨테이너를 다시 시작해, `enable`한 것만 다시 실행되는 것을 확인합니다.
- 패키지 파일을 **고쳤을 때**와 파일을 **새로 추가했을 때** `dpkg`와 `rpm`의 답이 어떻게 다른지 비교합니다.
- 노드를 교체하면 무엇이 사라지고 무엇이 다시 뜨는지 봅니다.
- (선택) cron 작업과 사용자 유닛이 시스템 유닛 목록에 나오지 않는 것을 확인합니다.

각 결과의 이유는 [systemd 자동 실행과 파일 출처의 원리](../../basics/07-systemd-autostart-file-origin.md)에서 설명합니다.

## 이 실습이 바꾸지 않는 것

여러분 컴퓨터의 systemd 유닛, cron, 패키지는 바꾸지 않습니다. 변경은 모두 실습용 컨테이너 안에서 하고 마지막에 컨테이너를 지웁니다. 평소에 쓰는 `~/.kube/config`도 건드리지 않습니다.

::: warning kind 노드는 특권 컨테이너입니다
컨테이너 안에서 systemd와 kubelet을 돌리려고 kind는 노드를 `--privileged`로 띄웁니다. 특권 컨테이너의 root는 호스트의 장치와 커널 설정에 손댈 수 있어 **격리가 약합니다.** 개인용 컴퓨터나 버려도 되는 VM에서 실습하고, 이 문서에 없는 명령이나 출처를 모르는 프로그램을 노드 안에서 실행하지 마세요.

이 문서의 `systemctl`은 모두 `node`라는 함수로 컨테이너 안에서 실행합니다. 앞의 `node`를 빼면 **여러분의 컴퓨터**에서 실행되니 주의하세요.
:::

## 사전 요구 사항

- [ ] 실행 중인 Docker, [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0, kubectl v1.36 이상
- [ ] bash. **새로 연 터미널 하나**에서 순서대로 실행합니다. 셸 변수와 함수를 이어서 쓰므로 중간에 터미널을 바꾸지 마세요. 새 터미널에는 전용 `KUBECONFIG`가 없어서 `kubectl`이 평소에 쓰는 클러스터로 명령을 보냅니다.
- [ ] 인터넷 연결

macOS와 Windows의 Docker Desktop에서는 실행해 보지 않았습니다.

**예상 출력의 값.** 시각, Pod 이름, IP, 컨테이너 ID는 실행할 때마다 다릅니다. `boot_id`는 검증한 컴퓨터의 값을 공개하지 않으려고 `11111111-2222-4333-8444-555555555555`로 바꿔 적었습니다. 패키지 버전도 나중에는 달라질 수 있습니다.

## 단계 0: 준비

컨트롤 플레인 노드 하나와 워커 노드 하나로 된 클러스터를 만듭니다. 바꾸는 것은 워커 노드뿐입니다.

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/autostart-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
NODE_IMAGE=kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
WORKER=autostart-lab-worker
cat > "$LAB_DIR/kind.yaml" <<'EOF'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
EOF
kind create cluster --name autostart-lab --config "$LAB_DIR/kind.yaml" --image "$NODE_IMAGE" --wait 120s
kubectl wait --for=condition=Ready node --all --timeout=120s

# Run a command inside the worker node, never on your own computer.
node() { docker exec "$WORKER" "$@"; }

# Wait up to 60 seconds for a service in the worker node to become active.
wait_active() {
  for _ in $(seq 60); do
    node systemctl is-active --quiet "$1" 2>/dev/null && return 0
    sleep 1
  done
  echo "$1 is not active. Check: docker logs $WORKER" >&2
  return 1
}
```

마지막 두 줄이 다음과 같으면 됩니다.

```text
node/autostart-lab-control-plane condition met
node/autostart-lab-worker condition met
```

## 단계 1: 자동 실행 항목에서 파일까지 따라가기

노드에서 가장 먼저 실행된 프로그램과, 정해진 때에 실행되도록 예약된 것을 봅니다.

```bash
node ps -p 1 -o pid,args
node realpath /sbin/init
node systemctl list-timers --all --no-pager
```

```text
    PID COMMAND
      1 /sbin/init
/usr/lib/systemd/systemd
NEXT                         LEFT LAST PASSED UNIT                         ACTIVATES
Sat 2026-12-26 09:32:25 UTC 14min -         - systemd-tmpfiles-clean.timer systemd-tmpfiles-clean.service

1 timers listed.
```

PID 1은 `/sbin/init`이고, 링크를 풀면 진짜 파일은 systemd입니다. 타이머 `systemd-tmpfiles-clean.timer`는 때가 되면 같은 이름의 서비스를 부릅니다(`ACTIVATES`).

이제 유닛 하나가 어떤 파일들로 이루어져 있는지 물어봅니다.

```bash
# Show which files a unit is made of: the unit file, its drop-ins, and the programs it starts.
parts() {
  node systemctl show "$1" -p FragmentPath -p DropInPaths --no-pager
  node systemctl show "$1" -p ExecStartPre -p ExecStart -p ExecStartPost --no-pager |
    sed -n 's/^\(Exec[A-Za-z]*\)=.*argv\[\]=\(.*\) ; ignore_errors=.*/\1: \2/p'
}
parts systemd-tmpfiles-clean.timer
echo ---
parts systemd-tmpfiles-clean.service
echo ---
parts kubelet.service
```

```text
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.timer
DropInPaths=
---
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.service
DropInPaths=
ExecStart: systemd-tmpfiles --clean
---
FragmentPath=/etc/systemd/system/kubelet.service
DropInPaths=/etc/systemd/system/kubelet.service.d/10-kubeadm.conf /etc/systemd/system/kubelet.service.d/11-kind.conf
ExecStartPre: /bin/sh -euc if [ -f /sys/fs/cgroup/cgroup.controllers ]; then /kind/bin/create-kubelet-cgroup-v2.sh; fi
ExecStartPre: /bin/sh -euc if [ ! -f /sys/fs/cgroup/cgroup.controllers ] && [ ! -d /sys/fs/cgroup/systemd/kubelet ]; then mkdir -p /sys/fs/cgroup/systemd/kubelet; fi
ExecStart: /usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS $KUBELET_KUBEADM_ARGS $KUBELET_EXTRA_ARGS
```

- `FragmentPath`는 systemd가 실제로 읽은 유닛 파일입니다. 청소용 타이머와 서비스는 `/usr/lib`에, kubelet은 `/etc`에 있습니다.
- `DropInPaths`는 거기에 덧붙은 조각 설정입니다. kubelet에는 두 개가 있습니다.
- `Exec…`는 실행하는 명령입니다. kubelet은 본 프로그램 앞에 `/bin/sh`로 다른 스크립트도 실행합니다.

`systemd-tmpfiles`처럼 경로 없이 이름만 적힌 프로그램은 전체 경로를 구합니다. 그리고 kubelet의 `Exec…` 줄이 각각 어느 파일에 적혀 있는지 봅니다.

```bash
node sh -c 'command -v systemd-tmpfiles'
node systemctl cat kubelet.service --no-pager | grep -E '^# /|^Exec'
```

```text
/usr/bin/systemd-tmpfiles
# /etc/systemd/system/kubelet.service
ExecStart=/usr/bin/kubelet
# /etc/systemd/system/kubelet.service.d/10-kubeadm.conf
ExecStart=
ExecStart=/usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS $KUBELET_KUBEADM_ARGS $KUBELET_EXTRA_ARGS
# /etc/systemd/system/kubelet.service.d/11-kind.conf
ExecStartPre=/bin/sh -euc "if [ -f /sys/fs/cgroup/cgroup.controllers ]; then /kind/bin/create-kubelet-cgroup-v2.sh; fi"
ExecStartPre=/bin/sh -euc "if [ ! -f /sys/fs/cgroup/cgroup.controllers ] && [ ! -d /sys/fs/cgroup/systemd/kubelet ]; then mkdir -p /sys/fs/cgroup/systemd/kubelet; fi"
```

`#`으로 시작하는 줄이 파일의 경로입니다. 유닛 파일의 명령을 `10-kubeadm.conf`가 빈 `ExecStart=`로 지우고 새로 적었고, 앞서 실행하는 스크립트는 `11-kind.conf`가 더했습니다. 유닛 파일만 읽었다면 둘 다 몰랐을 것입니다.

## 단계 2: 어느 패키지가 넣었나

kind 노드는 Debian 계열이라 `rpm`이 아니라 `dpkg`로 묻습니다. `-S`는 "이 경로를 가진 패키지"를 찾습니다.

```bash
node dpkg -S /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles
node dpkg -S /etc/systemd/system/kubelet.service
node dpkg -S /usr/bin/kubelet
```

```text
systemd: /usr/lib/systemd/system/systemd-tmpfiles-clean.service
systemd: /usr/bin/systemd-tmpfiles
dpkg-query: no path found matching pattern /etc/systemd/system/kubelet.service
dpkg-query: no path found matching pattern /usr/bin/kubelet
```

청소 서비스는 설정 파일도 실행 파일도 `systemd` 패키지의 것입니다. **kubelet은 둘 다 패키지 기록에 없습니다.** 그래도 이 노드의 핵심 프로그램이고 정상입니다. kind가 이미지를 만들 때 패키지로 설치하지 않고 파일을 직접 넣었기 때문입니다. "패키지 밖"은 악성이라는 뜻이 아니라 **누가 넣었는지 다른 곳에 물어봐야 한다**는 뜻입니다.

### 경로를 풀어서 묻기

`dpkg -S`에는 함정이 하나 있습니다.

```bash
node dpkg -S /bin/bash
node realpath /bin/bash
node dpkg -S /usr/bin/bash
```

```text
dpkg-query: no path found matching pattern /bin/bash
/usr/bin/bash
bash: /usr/bin/bash
```

같은 파일인데 `/bin/bash`로 물으면 없다고 합니다. 이 배포판에서 `/bin`은 `/usr/bin`을 가리키는 링크이고, dpkg는 기록된 경로의 글자만 찾기 때문입니다. **`realpath`로 진짜 경로를 구한 뒤** 물어야 합니다.

## 단계 3: 서비스를 추가하고 다시 시작하기

시각만 기록하는 스크립트와, 그것을 부르는 서비스 두 개를 추가합니다. `lab-clock`은 `enable`하고 `lab-manual`은 `start`만 합니다.

```bash
docker exec -i "$WORKER" sh -c 'cat > /usr/local/bin/lab-clock && chmod 755 /usr/local/bin/lab-clock' <<'EOF'
#!/bin/sh
# Harmless: append the time to a log file, then sleep.
echo "$(date -u +%FT%TZ) started by $1" >> /var/log/lab-clock.log
exec sleep infinity
EOF
for name in lab-clock lab-manual; do
  docker exec -i "$WORKER" sh -c "cat > /etc/systemd/system/$name.service" <<EOF
[Unit]
Description=Lab: record the start time ($name)

[Service]
ExecStart=/usr/local/bin/lab-clock $name

[Install]
WantedBy=multi-user.target
EOF
done
node systemctl daemon-reload
node systemctl enable --now lab-clock.service
node systemctl start lab-manual.service
node systemctl is-enabled lab-clock.service lab-manual.service
node ls -l /etc/systemd/system/multi-user.target.wants/
node cat /var/log/lab-clock.log
```

```text
Created symlink '/etc/systemd/system/multi-user.target.wants/lab-clock.service' → '/etc/systemd/system/lab-clock.service'.
enabled
disabled
total 0
lrwxrwxrwx. 1 root root 38 Aug 20 11:30 containerd.service -> /etc/systemd/system/containerd.service
lrwxrwxrwx. 1 root root 35 Aug 20 11:30 kubelet.service -> /etc/systemd/system/kubelet.service
lrwxrwxrwx. 1 root root 37 Dec 26 09:18 lab-clock.service -> /etc/systemd/system/lab-clock.service
lrwxrwxrwx. 1 root root 44 Aug 20 11:30 undo-mount-hacks.service -> /etc/systemd/system/undo-mount-hacks.service
2026-12-26T09:18:01Z started by lab-clock
2026-12-26T09:18:01Z started by lab-manual
```

둘 다 지금은 실행 중이지만 `multi-user.target.wants` 폴더에는 `lab-clock`의 링크만 생겼습니다. `enable`이 한 일은 이 링크를 만든 것입니다.

이제 노드 컨테이너를 다시 시작합니다.

```bash
boot_info() {
  echo "PID 1 started: $(node ps -p 1 -o lstart=)"
  echo "boot_id:       $(node cat /proc/sys/kernel/random/boot_id)"
}
boot_info
docker restart "$WORKER"
wait_active lab-clock.service
boot_info
node systemctl is-active lab-clock.service lab-manual.service
node cat /var/log/lab-clock.log
```

```text
PID 1 started: Sat Dec 26 09:17:24 2026
boot_id:       11111111-2222-4333-8444-555555555555
autostart-lab-worker
PID 1 started: Sat Dec 26 09:18:02 2026
boot_id:       11111111-2222-4333-8444-555555555555
active
inactive
2026-12-26T09:18:01Z started by lab-clock
2026-12-26T09:18:01Z started by lab-manual
2026-12-26T09:18:03Z started by lab-clock
```

`lab-clock`만 다시 실행됐습니다. 기록의 셋째 줄이 그 증거입니다. `lab-manual`은 파일이 그대로 있지만 부르는 링크가 없어 `inactive`입니다.

### 실행 중인 프로그램에서 거꾸로 따라가기

방금까지는 서비스 이름을 이미 알고 있었습니다. 실제로는 **모르는 프로그램**을 먼저 보게 됩니다. 프로세스 목록에 `sleep infinity`가 보인다고 해 봅시다. 누가 시작했을까요? `systemctl status`에 PID를 주면 그 프로세스가 속한 유닛을 알려 줍니다.

```bash
node ps -eo pid,ppid,lstart,args | grep -E 'PID|[s]leep infinity'
PID=$(node ps -eo pid,args | awk '/[s]leep infinity/ {print $1; exit}')
node systemctl status "$PID" --no-pager --lines=0
echo ---
node systemctl list-dependencies --reverse --no-pager lab-clock.service
echo ---
node systemctl cat lab-clock.service --no-pager
```

PID와 메모리 같은 값은 실행할 때마다 다릅니다.

```text
    PID    PPID                  STARTED COMMAND
    131       1 Sat Dec 26 09:18:02 2026 sleep infinity
● lab-clock.service - Lab: record the start time (lab-clock)
     Loaded: loaded (/etc/systemd/system/lab-clock.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:18:03 UTC; 1s ago
 Invocation: c72a4e1131e94e2f85fb7200f21825f3
   Main PID: 131 (sleep)
      Tasks: 1 (limit: 22769)
     Memory: 176K (peak: 1.7M)
        CPU: 6ms
     CGroup: /system.slice/lab-clock.service
             └─131 sleep infinity
---
lab-clock.service
● └─multi-user.target
●   └─graphical.target
---
# /etc/systemd/system/lab-clock.service
[Unit]
Description=Lab: record the start time (lab-clock)

[Service]
ExecStart=/usr/local/bin/lab-clock lab-clock

[Install]
WantedBy=multi-user.target
```

1. 프로세스의 이름은 `sleep`이지만 유닛은 `lab-clock.service`입니다. 스크립트가 마지막에 `exec sleep`으로 자신을 바꿨기 때문에 이름만으로는 알 수 없습니다.
2. 이 유닛을 부르는 것은 `multi-user.target`이고, 그것을 부르는 것은 `graphical.target`입니다. 이 노드의 `default.target`이 `graphical.target`이어서 부팅할 때 둘 다 켜집니다.
3. 유닛 파일을 읽으면 실제 실행 파일이 `/usr/local/bin/lab-clock`이라는 것을 알 수 있습니다.

설정 파일과 실행 파일을 모두 찾았습니다. 단계 4에서 이 두 파일의 출처를 묻습니다.

### 컨테이너 재시작은 서버 재부팅이 아니다

다시 시작한 직후의 출력에서 PID 1의 시작 시각은 바뀌었는데 **`boot_id`는 그대로입니다.** 컨테이너를 다시 시작하면 systemd는 처음부터 다시 돌지만 커널은 다시 뜨지 않습니다.

| | 노드 컨테이너 재시작 | 서버 재부팅 |
|---|---|---|
| systemd(PID 1)가 유닛을 다시 읽고 실행 | 함 | 함 |
| 펌웨어, 부트로더, 커널, initramfs | 거치지 않음 | 거침 |
| `boot_id` | 그대로 | 바뀜 |

이 실습이 보여 주는 것은 첫 줄뿐입니다. 서버에서 다시 실행됐는지 판단할 때는 `boot_id`를 쓸 수 있지만, 여기서는 쓸 수 없습니다.

## 단계 4: 추가한 파일은 패키지 검사에 나올까

파일마다 두 가지를 묻는 함수를 만듭니다. **어느 패키지가 넣었나**, 그리고 **내용이 그대로인가**입니다.

```bash
# Ask two questions about each file: which package put it here, and is the content still the same?
origin() {
  docker exec -i "$WORKER" bash -s -- "$@" <<'EOF'
for path in "$@"; do
  real=$(realpath "$path")
  if owner=$(dpkg -S "$real" 2>/dev/null); then
    package=${owner%%: *}
    if dpkg -V "$package" | grep -q "^..5.* $real\$"; then state=CHANGED; else state="no change found"; fi
    echo "$path -> package $package, $state"
  else
    echo "$path -> no package"
  fi
done
EOF
}
origin /etc/systemd/system/lab-clock.service /usr/local/bin/lab-clock
origin /etc/systemd/system/kubelet.service /usr/bin/kubelet
origin /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles
```

```text
/etc/systemd/system/lab-clock.service -> no package
/usr/local/bin/lab-clock -> no package
/etc/systemd/system/kubelet.service -> no package
/usr/bin/kubelet -> no package
/usr/lib/systemd/system/systemd-tmpfiles-clean.service -> package systemd, no change found
/usr/bin/systemd-tmpfiles -> package systemd, no change found
```

`lab-clock`과 `kubelet`의 답이 **똑같습니다.** 하나는 여러분이 방금 넣었고 하나는 이미지에 들어 있던 정상 프로그램인데, 패키지 기록은 둘을 구분하지 못합니다.

`dpkg -V`는 설치된 모든 패키지의 파일을 기록과 견줍니다. 추가한 서비스가 여기 나올까요?

```bash
# "missing" lines are files this slim image left out on purpose, such as manuals.
node dpkg -V > "$LAB_DIR/verify.txt"
echo "exit code: $?"
grep -c '^missing' "$LAB_DIR/verify.txt"
grep -v '^missing' "$LAB_DIR/verify.txt"
grep -c lab-clock "$LAB_DIR/verify.txt"
```

```text
exit code: 0
5446
??5?????? c /etc/systemd/journald.conf
0
```

- 마지막 `0`은 `lab-clock`이 나온 줄의 수입니다. **새로 추가한 파일은 검사 결과에 아예 나오지 않습니다.**
- `missing` 5,446줄은 이 이미지가 크기를 줄이려고 뺀 설명서와 번역 파일 등입니다. 이 이미지에서는 정상이라 뒤에서는 걸러 냅니다. 보통 서버에서 `missing`은 있어야 할 파일이 없다는 뜻이니 걸러 내지 말고 확인하세요.
- `journald.conf`의 `5`는 내용의 지문이 기록과 다르다는 뜻이고, `c`는 패키지가 설정 파일로 등록한 파일이라는 표시입니다. kind가 이미지를 만들 때 고친 것이라 역시 정상입니다.
- 다른 점이 있는데도 **종료 코드는 0**입니다. 스크립트에서 `dpkg -V`의 종료 코드로 판단하면 안 됩니다.

## 단계 5: 패키지 파일을 고치면

이번에는 반대로 패키지가 넣은 파일을 건드립니다. 서비스의 유닛 파일에 주석을 한 줄 더하고, 실행 파일의 끝에 빈 줄을 하나 붙이고, 타이머 파일은 권한만 바꿉니다. 어느 것도 동작에는 영향이 없습니다.

```bash
node sh -c 'echo "# edited in the lab" >> /usr/lib/systemd/system/systemd-tmpfiles-clean.service'
node sh -c 'echo >> /usr/bin/systemd-tmpfiles'
node chmod 600 /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
node dpkg -V systemd | grep -v '^missing'
origin /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles \
  /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
```

```text
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
/usr/lib/systemd/system/systemd-tmpfiles-clean.service -> package systemd, CHANGED
/usr/bin/systemd-tmpfiles -> package systemd, CHANGED
/usr/lib/systemd/system/systemd-tmpfiles-clean.timer -> package systemd, no change found
```

내용을 고친 두 파일이 나왔습니다. 그런데 **권한만 바꾼 타이머는 나오지 않습니다.** `?`는 검사하지 않았다는 뜻입니다. dpkg는 지금 내용의 지문(md5)만 견줍니다.

### 고치지 않고 바꾸기: 덧붙이기와 가리기

패키지 파일을 건드리지 않고도 동작을 바꿀 수 있습니다. `/etc`에 drop-in을 하나 두고, 타이머 유닛은 `/etc`로 복사합니다.

```bash
node mkdir /etc/systemd/system/systemd-tmpfiles-clean.service.d
docker exec -i "$WORKER" sh -c 'cat > /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf' <<'EOF'
[Service]
ExecStartPost=/bin/sh -c 'echo "$(date -u +%%FT%%TZ) started by drop-in" >> /var/log/lab-clock.log'
EOF
node cp /usr/lib/systemd/system/systemd-tmpfiles-clean.timer /etc/systemd/system/
node systemctl daemon-reload
parts systemd-tmpfiles-clean.timer
echo ---
parts systemd-tmpfiles-clean.service
echo ---
node systemctl start systemd-tmpfiles-clean.service
node tail -n 1 /var/log/lab-clock.log
node dpkg -V systemd | grep -v '^missing'
```

```text
FragmentPath=/etc/systemd/system/systemd-tmpfiles-clean.timer
DropInPaths=
---
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.service
DropInPaths=/etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
ExecStart: systemd-tmpfiles --clean
ExecStartPost: /bin/sh -c echo "$(date -u +%FT%TZ) started by drop-in" >> /var/log/lab-clock.log
---
2026-12-26T09:18:08Z started by drop-in
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
```

- 타이머의 `FragmentPath`가 `/etc`로 바뀌었습니다. `/usr/lib`의 원본은 이제 읽지 않습니다.
- 서비스의 유닛 파일은 그대로 `/usr/lib`인데, drop-in이 더한 `ExecStartPost`가 실제로 실행됐습니다.
- `dpkg -V`의 출력은 앞과 **같습니다.** 두 파일 모두 새로 추가한 것이기 때문입니다.

이런 변경은 systemd에 물으면 보입니다.

```bash
node systemd-delta --no-pager --diff=false systemd/system | grep tmpfiles-clean
origin /etc/systemd/system/systemd-tmpfiles-clean.timer \
  /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf /bin/sh
```

```text
[OVERRIDDEN] /etc/systemd/system/systemd-tmpfiles-clean.timer → /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
[EXTENDED]   /usr/lib/systemd/system/systemd-tmpfiles-clean.service → /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
/etc/systemd/system/systemd-tmpfiles-clean.timer -> no package
/etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf -> no package
/bin/sh -> package dash, no change found
```

`[OVERRIDDEN]`은 가려진 것, `[EXTENDED]`는 덧붙은 것입니다. 마지막 줄도 보세요. drop-in이 부르는 첫 프로그램 `/bin/sh`는 `dash` 패키지의 정상 파일입니다. **실행 파일만 물었다면 이상이 없다고 답했을 것입니다.** 설정 파일과, 셸에 넘긴 내용까지 봐야 합니다.

## 단계 6: 노드를 교체하면

DaemonSet을 하나 띄우고 그 안에 systemd가 있는지 봅니다.

```bash
kubectl apply -f - <<'EOF'
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: lab-agent
spec:
  selector:
    matchLabels: {app: lab-agent}
  template:
    metadata:
      labels: {app: lab-agent}
    spec:
      terminationGracePeriodSeconds: 1
      containers:
        - name: agent
          image: public.ecr.aws/docker/library/debian:trixie-slim
          command: ["sleep", "infinity"]
EOF
kubectl rollout status daemonset/lab-agent --timeout=120s
kubectl exec daemonset/lab-agent -- sh -c 'echo "PID 1: $(cat /proc/1/comm)"; command -v systemctl || echo "no systemctl"'
kubectl get pods -l app=lab-agent -o wide
```

예상 출력의 끝부분입니다.

```text
daemon set "lab-agent" successfully rolled out
PID 1: sleep
no systemctl
NAME              READY   STATUS    RESTARTS   AGE   IP           NODE                   NOMINATED NODE   READINESS GATES
lab-agent-zw6bw   1/1     Running   0          4s    10.244.1.2   autostart-lab-worker   <none>           <none>
```

이 컨테이너의 PID 1은 systemd가 아니라 `sleep`입니다. 노드에서와 같은 방법으로는 이 Pod를 누가 시작했는지 알 수 없습니다. 시작하게 한 설정은 노드의 파일이 아니라 클러스터의 DaemonSet입니다.

이제 워커 노드를 통째로 버리고 같은 이미지로 새 노드를 만들어 클러스터에 붙입니다. 실제 클러스터에서는 노드 그룹이나 오토스케일러가 하는 일입니다. `docker run`의 옵션은 kind가 노드를 만들 때 쓰는 것을 따랐습니다. kind의 공식 기능은 아니어서 다른 버전에서는 안 될 수 있습니다.

```bash
kubectl delete node "$WORKER"
docker rm -f -v "$WORKER"

WORKER=autostart-lab-worker2
docker run -d --name "$WORKER" --hostname "$WORKER" \
  --label io.x-k8s.kind.cluster=autostart-lab --label io.x-k8s.kind.role=worker \
  --privileged --security-opt seccomp=unconfined --security-opt apparmor=unconfined \
  --cgroupns=private --network kind --tmpfs /tmp --tmpfs /run --volume /var \
  --volume /lib/modules:/lib/modules:ro "$NODE_IMAGE"
wait_active containerd.service

JOIN=$(docker exec autostart-lab-control-plane kubeadm token create --print-join-command)
node $JOIN --ignore-preflight-errors=all > "$LAB_DIR/join.log" 2>&1
kubectl wait --for=create "node/$WORKER" --timeout=60s
kubectl wait --for=condition=Ready "node/$WORKER" --timeout=120s
kubectl rollout status daemonset/lab-agent --timeout=120s
```

예상 출력에서 확인할 줄만 옮겼습니다.

```text
node/autostart-lab-worker2 condition met
node/autostart-lab-worker2 condition met
daemon set "lab-agent" successfully rolled out
```

새 노드에 무엇이 있는지 봅니다.

```bash
kubectl get pods -l app=lab-agent -o wide --field-selector "spec.nodeName=$WORKER"
node ls /etc/systemd/system/lab-clock.service /usr/local/bin/lab-clock
node systemctl is-active kubelet.service
```

```text
NAME              READY   STATUS    RESTARTS   AGE   IP           NODE                    NOMINATED NODE   READINESS GATES
lab-agent-z9d5r   1/1     Running   0          4s    10.244.2.2   autostart-lab-worker2   <none>           <none>
ls: cannot access '/etc/systemd/system/lab-clock.service': No such file or directory
ls: cannot access '/usr/local/bin/lab-clock': No such file or directory
active
```

| | 새 노드에서 | 이유 |
|---|---|---|
| `lab-clock` | 없음 | 옛 노드의 디스크에만 있었음 |
| `kubelet` | 있음 | 노드 이미지에 들어 있음 |
| `lab-agent` Pod | 다시 뜸 | 클러스터에 저장된 DaemonSet이 새 노드에도 만들게 함 |

**노드를 바꿔도 돌아오는 것은 그 설정이 노드 밖에 있는 것입니다.**

## 단계 7: 같은 질문을 rpm에 하기

Amazon Linux 2023처럼 rpm을 쓰는 서버에서는 명령과 답이 조금 다릅니다. 패키지 검사에는 systemd가 필요 없으므로 이번에는 **특권이 없는** 보통 컨테이너를 씁니다. cron을 담은 `cronie` 패키지를 설치하고 묻습니다.

```bash
docker run -d --name autostart-lab-rpm public.ecr.aws/amazonlinux/amazonlinux:2023 sleep infinity
rpm_box() { docker exec autostart-lab-rpm "$@"; }
rpm_box dnf -q -y install cronie > "$LAB_DIR/dnf.log" 2>&1
UNIT=/usr/lib/systemd/system/crond.service
rpm_box rpm -qf "$UNIT" /usr/sbin/crond /bin/bash
rpm_box rpm -V cronie
echo "exit code: $?"
```

컨테이너 ID 다음의 예상 출력입니다.

```text
cronie-1.5.7-1.amzn2023.0.2.aarch64
cronie-1.5.7-1.amzn2023.0.2.aarch64
bash-5.2.15-1.amzn2023.0.2.aarch64
exit code: 0
```

rpm은 `/bin/bash`를 포함해 세 경로에 모두 답했습니다. `rpm -V`는 이상이 없으면 아무것도 출력하지 않습니다.

유닛 파일의 내용을 고치고, 실행 파일은 권한만 바꾸고, 새 유닛을 하나 추가합니다.

```bash
rpm_box sh -c "echo '# edited in the lab' >> $UNIT"
rpm_box chmod 600 /usr/sbin/crond
rpm_box sh -c 'echo "# added in the lab" > /usr/lib/systemd/system/lab-clock.service'
rpm_box rpm -V cronie
echo "exit code: $?"
rpm_box rpm -qf /usr/lib/systemd/system/lab-clock.service
```

```text
S.5....T.    /lib/systemd/system/crond.service
.M.......    /usr/sbin/crond
exit code: 1
file /usr/lib/systemd/system/lab-clock.service is not owned by any package
```

고친 파일은 `/usr/lib/systemd/system/crond.service`인데 출력에는 `/lib/systemd/system/crond.service`로 나옵니다. `rpm -V`는 **패키지에 기록된 경로**를 그대로 출력하고, 여기서 `/lib`는 `/usr/lib`를 가리키는 링크이기 때문입니다. 출력에서 경로를 찾을 때는 양쪽 모두 링크를 풀어서 견주세요.

| | dpkg (단계 4, 5) | rpm (단계 7) |
|---|---|---|
| 새로 추가한 파일 | 검사에 나오지 않음 | 검사에 나오지 않음 |
| 내용을 고친 파일 | `5` 표시 | `S`(크기) `5`(지문) `T`(시각) 표시 |
| 권한만 바꾼 파일 | 나오지 않음 | `M` 표시 |
| 다른 점이 있을 때의 종료 코드 | 0 | 1 |
| 어느 패키지인지 묻기 | `dpkg -S`, 경로를 풀어서 | `rpm -qf` |

도구가 달라도 첫 줄은 같습니다. **기록에 없는 파일은 `-V`로 찾을 수 없고, 파일마다 소속을 물어야 합니다.**

## 단계 8: cron과 사용자 유닛 (선택)

지금까지의 항목은 모두 시스템 유닛이었습니다. 유닛 목록만 봐서는 놓치는 두 가지를 더 만들어 봅니다. kind 노드에는 cron이 없고 로그인 관리자(`systemd-logind`)도 켜져 있지 않으므로, 단계 6에서 만든 새 노드에 설치하고 켭니다.

먼저 cron입니다. 매분 `sleep 45`를 실행하는 작업을 넣고, 그 프로세스의 유닛을 묻습니다.

```bash
node sh -c 'apt-get -qq update && DEBIAN_FRONTEND=noninteractive apt-get -qq install -y --no-install-recommends cron libpam-systemd' > "$LAB_DIR/apt.log" 2>&1
node systemctl start cron.service systemd-logind.service
echo '* * * * * root exec sleep 45' | docker exec -i "$WORKER" sh -c 'cat > /etc/cron.d/lab-cron'
# cron runs this job at the start of every minute, so wait up to 90 seconds.
for _ in $(seq 90); do PID=$(node pgrep -xf 'sleep 45') && break; sleep 1; done
node systemctl status "$PID" --no-pager --lines=0
echo ---
node dpkg -S /usr/sbin/cron
node dpkg -S /etc/cron.d/lab-cron
```

```text
● cron.service - Regular background program processing daemon
     Loaded: loaded (/usr/lib/systemd/system/cron.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:19:00 UTC; 1min 1s ago
 Invocation: 4128ded07a974543acf079aa30af30cd
       Docs: man:cron(8)
   Main PID: 1064 (cron)
      Tasks: 3 (limit: 22769)
     Memory: 1M (peak: 1.7M)
        CPU: 12ms
     CGroup: /system.slice/cron.service
             ├─1064 /usr/sbin/cron -f
             ├─1424 /usr/sbin/CRON -f
             └─1426 sleep 45
---
cron: /usr/sbin/cron
dpkg-query: no path found matching pattern /etc/cron.d/lab-cron
```

유닛은 `cron.service`이고 `cron` 패키지의 정상 프로그램입니다. 하지만 `sleep 45`를 적어 둔 곳은 패키지 밖의 `/etc/cron.d/lab-cron`입니다. 유닛에서 멈추면 찾지 못합니다.

이번에는 일반 사용자의 유닛입니다. `labuser`를 만들고 홈 폴더에 유닛과 켜는 링크를 둡니다. `systemctl --user enable`이 하는 일을 손으로 한 것입니다. 그다음 linger를 켭니다.

```bash
node useradd -m labuser
node mkdir -p /home/labuser/.config/systemd/user/default.target.wants
docker exec -i "$WORKER" sh -c 'cat > /home/labuser/.config/systemd/user/lab-user.service' <<'EOF'
[Unit]
Description=Lab: a user service

[Service]
ExecStart=/usr/bin/sleep infinity

[Install]
WantedBy=default.target
EOF
node ln -s ../lab-user.service /home/labuser/.config/systemd/user/default.target.wants/
echo "linger off: $(node pgrep -u labuser -xf '/usr/bin/sleep infinity' || echo 'not running')"
node loginctl enable-linger labuser
for _ in $(seq 30); do PID=$(node pgrep -u labuser -xf '/usr/bin/sleep infinity') && break; sleep 1; done
echo "linger on:  running, PID $PID"
node loginctl list-users --no-pager
echo ---
node systemctl status "$PID" --no-pager --lines=0
echo ---
node systemctl list-unit-files --no-pager 'lab-*'
node ls /var/lib/systemd/linger
node find /home -path '*/systemd/user/*' -name '*.service'
```

```text
linger off: not running
linger on:  running, PID 1506
 UID USER    LINGER STATE
1000 labuser yes    lingering

1 users listed.
---
● user@1000.service - User Manager for UID 1000
     Loaded: loaded (/usr/lib/systemd/system/user@.service; static)
    Drop-In: /usr/lib/systemd/system/user@.service.d
             └─10-login-barrier.conf
     Active: active (running) since Sat 2026-12-26 09:20:02 UTC; 1s ago
 Invocation: dd3e90297176417696158c6bb4ebbedc
       Docs: man:user@.service(5)
   Main PID: 1493 (systemd)
     Status: "Ready."
      Tasks: 3
     Memory: 4.5M (peak: 8.5M)
        CPU: 43ms
     CGroup: /user.slice/user-1000.slice/user@1000.service
             ├─app.slice
             │ └─lab-user.service
             │   └─1506 /usr/bin/sleep infinity
             └─init.scope
               ├─1493 /usr/lib/systemd/systemd --user
               └─1495 "(sd-pam)"
---
UNIT FILE STATE PRESET

0 unit files listed.
labuser
/home/labuser/.config/systemd/user/default.target.wants/lab-user.service
/home/labuser/.config/systemd/user/lab-user.service
```

- linger를 켜자 **로그인 없이** 실행됐습니다. `STATE`의 `lingering`은 로그인한 세션 없이 linger로만 떠 있다는 뜻입니다. linger를 켜면 그 사용자의 systemd가 곧바로 뜨고, 다음 부팅부터는 부팅할 때 뜹니다.
- `systemctl status`는 `user@1000.service`까지만 알려 줍니다. 그 아래 `CGroup`에 `lab-user.service`가 보입니다.
- root로 물었는데도 `lab-*` 유닛은 **0개**입니다. 다른 사용자의 유닛은 시스템 유닛 목록에 없습니다. 마지막 두 명령처럼 linger 폴더와 홈 폴더의 파일을 봐야 나옵니다.

## 정리

실습이 만든 클러스터, 컨테이너, 파일만 지웁니다. 새로 붙인 노드도 kind의 표시(label)를 달아 두었으므로 함께 지워집니다.

```bash
kind delete cluster --name autostart-lab
docker rm -f -v autostart-lab-rpm
rm -f -- "${LAB_DIR:?}"/{kubeconfig,kind.yaml,verify.txt,join.log,dnf.log,apt.log}
rmdir -- "${LAB_DIR:?}"
unset KUBECONFIG LAB_DIR NODE_IMAGE WORKER PID JOIN UNIT
unset -f node wait_active parts boot_info origin rpm_box
docker ps -a --filter name=autostart-lab --format '{{.Names}}'
```

```text
Deleting cluster "autostart-lab" ...
Deleted nodes: ["autostart-lab-worker2" "autostart-lab-control-plane"]
autostart-lab-rpm
```

맨 끝의 `docker ps`는 **남은** 실습 컨테이너의 이름을 출력하므로, 성공하면 아무것도 덧붙지 않습니다. 이 터미널은 닫아도 됩니다. 내려받은 kind 노드, Debian, Amazon Linux 이미지와 `kind` Docker 네트워크는 다른 작업에서 쓰고 있을 수 있어 지우지 않았습니다. 필요 없다면 `docker image ls`로 확인한 뒤 직접 지우세요.

## 결과 정리

여러분의 결과로 빈칸을 채워 보세요.

| 파일 | 어느 패키지 | `dpkg -V`에 나오나 | 재시작 뒤 실행 |
|---|---|---|---|
| `kubelet.service`와 `/usr/bin/kubelet` | | | |
| `lab-clock.service`와 스크립트 | | | |
| `lab-manual.service` | | | |
| 주석을 더한 `systemd-tmpfiles-clean.service` | | | (타이머가 부름) |
| drop-in `lab.conf` | | | (서비스가 돌 때) |

<details>
<summary>예시 답 보기</summary>

| 파일 | 어느 패키지 | `dpkg -V`에 나오나 | 재시작 뒤 실행 |
|---|---|---|---|
| `kubelet.service`와 `/usr/bin/kubelet` | 없음 (kind 이미지가 넣음) | 아니요 | 예 |
| `lab-clock.service`와 스크립트 | 없음 (내가 넣음) | 아니요 | 예 |
| `lab-manual.service` | 없음 (내가 넣음) | 아니요 | 아니요 |
| 주석을 더한 `systemd-tmpfiles-clean.service` | `systemd` | 예 | (타이머가 부름) |
| drop-in `lab.conf` | 없음 (내가 넣음) | 아니요 | (서비스가 돌 때) |

</details>

## 검증 범위

2026년 12월 26일에 이 문서의 `bash` 블록 22개를 뽑아 위 검증 환경에서 처음부터 끝까지 그대로 실행하고 그 출력을 옮겼습니다. 바꾼 값은 `boot_id`뿐입니다. x86_64, macOS, Windows에서는 실행하지 않았습니다.

단계 8은 linger를 켠 순간만 보여 줍니다. 실제 서버를 재부팅하고 로그인과 로그아웃까지 시험한 결과는 [블로그의 실측](https://blog.atomai.click/unpackaged-autostart-services/#survive)에 있습니다.

## 다음 단계

- [systemd 자동 실행과 파일 출처의 원리 퀴즈](../../quizzes/basics/07-systemd-autostart-file-origin-quiz.md)
- 내 서버를 점검하는 스크립트와, 모르는 항목을 찾았을 때 지우기 전에 할 일은 블로그의 [점검 방법](https://blog.atomai.click/unpackaged-autostart-services/#check)과 [대응 순서](https://blog.atomai.click/unpackaged-autostart-services/#found)를 보세요.
