# 커널 공유 컨테이너

> **re:Invent 2026 시리즈 · 1편**\
> **실측 환경**: Amazon Linux 2023 (커널 6.18.35, aarch64), Docker Engine 25.0.16, cgroup v2\
> **마지막 업데이트**: 2026년 12월 27일

AI 에이전트가 만든 코드를 실행할 때 "컨테이너 안에서 돌리니까 괜찮다"고 말하곤 합니다. 정말 그럴까요? 배포판이 다른 컨테이너 두 개를 한 호스트에 띄우고, **둘이 무엇을 따로 갖고 무엇을 함께 쓰는지** 직접 재 봅니다.

결론부터 말하면 두 컨테이너는 파일 시스템, 프로세스 목록, 네트워크를 따로 갖지만 **커널은 하나를 함께 씁니다.** seccomp와 cgroup은 그 커널에 닿는 길과 쓰는 양을 줄여 줍니다. 커널을 나누어 주지는 않습니다.

네임스페이스, cgroup, seccomp가 각각 무엇인지는 [컨테이너를 지탱하는 커널 기능](./01-container-primitives.md)에서 설명했습니다. 시스템 콜이 사용자 모드와 커널 모드의 경계를 넘는 과정은 [cat으로 파일을 읽을 때 커널이 하는 일](./00-cat-system-calls.md)에서 따라가 봤습니다. 이 문서는 그 설명을 반복하지 않고 질문 하나만 다룹니다. 이 기능을 모두 적용한 뒤에도 컨테이너끼리 공유하는 것은 무엇일까요?

## 실측 환경

| 항목 | 값 |
|---|---|
| 호스트 | Amazon Linux 2023.12.20260622, 커널 `6.18.35-68.127.amzn2023.aarch64` |
| 런타임 | Docker Engine 25.0.16, runc, cgroup v2, 내장 seccomp 프로필 |
| 컨테이너 | `python:3.12-alpine`(Alpine Linux v3.25), `python:3.12-slim-bookworm`(Debian 12) |
| 측정일 | 2026년 12월 20일 (UTC) |

호스트에 Docker가 있어서 `unshare`와 `nsenter` 대신 Docker를 썼습니다. 모든 명령은 이 호스트 안에서만 실행했고 AWS 리소스는 만들지 않았습니다. 아래 출력은 실행 결과를 그대로 옮긴 것입니다. 측정 스크립트와 원본 출력은 [예제 디렉터리](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/shared-kernel/README.md)에 있습니다. 컨테이너의 ID와 PID, 컨테이너마다 분리된 네임스페이스의 번호는 실행할 때마다 달라집니다. 부팅 ID는 스크립트를 다시 실행해도 그대로이고, 호스트를 다시 부팅하면 달라집니다.

먼저 배포판이 다른 컨테이너 두 개를 띄웁니다.

```bash
docker run -d --name ep01-alpine python:3.12-alpine sleep 3600
docker run -d --name ep01-debian python:3.12-slim-bookworm sleep 3600
```

## 실측 1 — 배포판은 셋, 커널은 하나

호스트와 두 컨테이너에서 같은 명령 세 개를 실행합니다. 배포판 이름, 커널 릴리스, 부팅 ID를 차례로 출력합니다.

```text
$ grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id
PRETTY_NAME="Amazon Linux 2023.12.20260622"
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570

$ docker exec ep01-alpine sh -c 'grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
PRETTY_NAME="Alpine Linux v3.25"
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570

$ docker exec ep01-debian sh -c 'grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570
```

세 출력에서 다른 것은 첫 줄뿐입니다. 커널 릴리스와 부팅 ID는 글자 하나 다르지 않습니다. 부팅 ID는 부팅 후 처음 읽을 때 한 번 만들어지고 다음 부팅까지 바뀌지 않는 무작위 값입니다([random(4)](https://man7.org/linux/man-pages/man4/random.4.html), [커널 문서](https://docs.kernel.org/admin-guide/sysctl/kernel.html)). 세 곳이 같은 값을 보여 준다는 것은 셋이 같은 부팅, 곧 같은 커널 인스턴스를 보고 있다는 뜻입니다.

`/proc/version`도 같습니다. Alpine 컨테이너와 Debian 컨테이너 안에서 읽었는데 Amazon Linux용으로 빌드한 커널이 나옵니다.

```text
$ cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026

$ docker exec ep01-alpine cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026

$ docker exec ep01-debian cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026
```

컨테이너 이미지에는 커널이 들어 있지 않습니다. Alpine과 Debian 이미지가 가져온 것은 C 라이브러리, 셸, 패키지 같은 사용자 공간 파일입니다. 이미지와 런타임의 구조는 [컨테이너 기술](../basics/03-container-technology.md)에서, 노드의 커널이 언제 바뀌는지는 [설치된 커널과 실행 중인 커널의 원리](./06-installed-vs-running-kernel.md)에서 다룹니다.

## 실측 2 — 네임스페이스가 숨기는 것과 숨기지 못하는 것

### 어떤 네임스페이스가 분리되었나

`/proc/self/ns` 아래의 링크는 프로세스가 속한 네임스페이스의 번호를 보여 줍니다. 번호가 같으면 같은 네임스페이스입니다. 왼쪽부터 호스트, Alpine 컨테이너, Debian 컨테이너입니다.

```text
$ paste <(for n in /proc/self/ns/*; do readlink $n; done) <(docker exec ep01-alpine sh -c 'for n in /proc/self/ns/*; do readlink $n; done') <(docker exec ep01-debian sh -c 'for n in /proc/self/ns/*; do readlink $n; done')
cgroup:[4026531835]	cgroup:[4026533575]	cgroup:[4026533651]
ipc:[4026531839]	ipc:[4026533567]	ipc:[4026533649]
mnt:[4026531832]	mnt:[4026533196]	mnt:[4026533647]
net:[4026531833]	net:[4026533576]	net:[4026533652]
pid:[4026531836]	pid:[4026533568]	pid:[4026533650]
pid:[4026531836]	pid:[4026533568]	pid:[4026533650]
time:[4026531834]	time:[4026531834]	time:[4026531834]
time:[4026531834]	time:[4026531834]	time:[4026531834]
user:[4026531837]	user:[4026531837]	user:[4026531837]
uts:[4026531838]	uts:[4026533566]	uts:[4026533648]
```

`pid`와 `time`이 두 번 나오는 이유는 이 디렉터리에 `pid_for_children`, `time_for_children` 항목이 따로 있기 때문입니다.

- `cgroup`, `ipc`, `mnt`, `net`, `pid`, `uts`는 세 열이 모두 다릅니다. 이 여섯 가지는 컨테이너마다 분리되어 있습니다.
- `time`과 `user`는 세 열이 같습니다. 이 Docker 기본 설정에서 컨테이너는 호스트의 user 네임스페이스와 time 네임스페이스를 그대로 씁니다. user 네임스페이스가 기본이 아니었던 이유는 [컨테이너를 지탱하는 커널 기능](./01-container-primitives.md#user-namespace-왜-오래-기본이-아니었는가)에 있습니다.

[namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html)가 정의하는 네임스페이스는 이 여덟 종류입니다. 커널 버전이나 커널 모듈을 나누는 종류는 없습니다.

### 숨기는 것: 프로세스와 네트워크 인터페이스

PID 1의 이름을 확인하고, 보이는 프로세스 수와 네트워크 인터페이스 수를 셉니다.

```text
$ sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=systemd processes=539 interfaces=12

$ docker exec ep01-alpine sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=sleep processes=5 interfaces=2

$ docker exec ep01-debian sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=sleep processes=5 interfaces=2
```

호스트에서는 프로세스 539개와 인터페이스 12개가 보입니다. 컨테이너에서는 프로세스 5개와 인터페이스 2개만 보입니다. 컨테이너의 5개에는 측정에 쓴 `sh`, `ls`, `grep`이 들어 있습니다. PID 네임스페이스와 네트워크 네임스페이스가 하는 일이 이것입니다. 마운트 네임스페이스의 효과는 실측 1에서 이미 봤습니다. 같은 경로 `/etc/os-release`가 컨테이너마다 다른 파일이었습니다.

### 숨기지 못하는 것: 커널 모듈

커널에 로드된 모듈 수와, 모듈 이름 목록의 MD5 해시를 구합니다.

```text
$ wc -l < /proc/modules; cut -d" " -f1 /proc/modules | sort | md5sum
44
4dbe330ae0d7e82c7c8ac8a8fdbca014  -

$ docker exec ep01-alpine sh -c 'wc -l < /proc/modules; cut -d" " -f1 /proc/modules | sort | md5sum'
44
4dbe330ae0d7e82c7c8ac8a8fdbca014  -

$ docker exec ep01-debian sh -c 'wc -l < /proc/modules; cut -d" " -f1 /proc/modules | sort | md5sum'
44
4dbe330ae0d7e82c7c8ac8a8fdbca014  -

$ docker exec ep01-alpine sh -c 'head -3 /proc/modules | cut -d" " -f1-3'
af_packet_diag 12288 0
udp_diag 12288 0
veth 36864 0
```

세 곳 모두 모듈 44개이고 이름 목록의 해시가 같습니다. Alpine 컨테이너에 보이는 `veth` 모듈은 이 컨테이너가 로드한 것이 아닙니다. 호스트 커널에 로드된 모듈이 그대로 보입니다.

### 호스트가 보는 컨테이너

호스트에서 Alpine 컨테이너의 첫 프로세스를 찾아봅니다.

```text
$ pid=$(docker inspect -f '{{.State.Pid}}' ep01-alpine); ps -o pid,user,comm -p $pid; grep NSpid /proc/$pid/status
    PID USER     COMMAND
 620177 root     sleep
NSpid:	620177	1
```

컨테이너 안에서 PID 1이던 `sleep`은 호스트에서 PID 620177인 프로세스입니다. `NSpid`의 두 숫자는 같은 프로세스가 호스트 PID 네임스페이스와 컨테이너 PID 네임스페이스에서 갖는 번호입니다([proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)). 호스트 커널은 이 프로세스를 다른 프로세스와 똑같이 스케줄합니다. 소유자는 호스트의 `root`입니다. 앞에서 user 네임스페이스가 호스트와 같았기 때문입니다.

### 한 컨테이너의 동작이 다른 컨테이너에 보인다

`/proc/sys/fs/file-nr`의 첫 숫자는 커널 전체에 할당된 파일 핸들 수입니다([proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html)). 먼저 Debian 컨테이너에서 이 값을 읽습니다. 그다음 Alpine 컨테이너에서 `/dev/null`을 30,000번 열어 파일 핸들 30,000개를 5초 동안 유지합니다. `open()`은 같은 파일을 열어도 호출마다 파일 핸들을 새로 만듭니다([open(2)](https://man7.org/linux/man-pages/man2/open.2.html)). 핸들이 열려 있는 동안 한 번, 닫힌 뒤 한 번 더 Debian 컨테이너에서 값을 읽습니다.

```text
$ docker exec ep01-debian cat /proc/sys/fs/file-nr
7538	0	9223372036854775807

$ docker exec -d ep01-alpine python3 -c 'import os, time; fds = [os.open("/dev/null", os.O_RDONLY) for _ in range(30000)]; time.sleep(5)'

$ sleep 2; docker exec ep01-debian cat /proc/sys/fs/file-nr
37478	0	9223372036854775807

$ sleep 6; docker exec ep01-debian cat /proc/sys/fs/file-nr
7360	0	9223372036854775807
```

Alpine 컨테이너가 파일 핸들을 열어 둔 동안 Debian 컨테이너가 읽은 값이 7538에서 37478로 늘었고, 핸들이 닫힌 뒤 7360으로 줄었습니다. 호스트의 다른 프로세스도 파일을 열고 닫으므로 차이가 정확히 30,000은 아닙니다. 파일 디스크립터 테이블은 프로세스마다 따로 있습니다. 하지만 할당된 파일 핸들 수는 커널 전체 카운터 하나로 세고, 두 컨테이너의 핸들이 모두 이 카운터에 더해집니다.

## 실측 3 — seccomp: 커널에 닿는 길을 줄인다

seccomp는 프로세스가 호출할 수 있는 시스템 콜을 걸러 냅니다. 먼저 필터가 걸려 있는지 확인합니다. `Seccomp: 2`는 필터 모드, `0`은 꺼진 상태입니다.

```text
$ grep Seccomp /proc/self/status
Seccomp:	0
Seccomp_filters:	0

$ docker exec ep01-alpine grep Seccomp /proc/self/status
Seccomp:	2
Seccomp_filters:	1
```

이제 [syscall_probe.py](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/shared-kernel/syscall_probe.py)로 시스템 콜 다섯 개를 호출해 봅니다. 이 프로브는 ID를 묻고, 파일 디스크립터를 받아 바로 닫고, 마지막으로 `unshare(CLONE_NEWUSER)`를 호출합니다. 이 호출이 성공하면 프로브 프로세스는 새 user 네임스페이스로 옮겨 가고, 결과를 출력한 뒤 종료합니다. 모듈을 올리거나 마운트하지 않고, 취약점을 건드리지도 않습니다. 같은 프로브를 Docker 기본 seccomp 프로필에서 한 번, 프로필을 끈 컨테이너에서 한 번 실행합니다.

```text
$ docker run --rm -v "$PWD/syscall_probe.py:/probe.py:ro" python:3.12-alpine python3 /probe.py
arch=aarch64 kernel=6.18.35-68.127.amzn2023.aarch64 Seccomp=2
getpid()                           -> ok (1)
keyctl(KEYCTL_GET_KEYRING_ID)      -> EPERM (Operation not permitted)
io_uring_setup(1)                  -> EPERM (Operation not permitted)
userfaultfd(UFFD_USER_MODE_ONLY)   -> EPERM (Operation not permitted)
unshare(CLONE_NEWUSER)             -> EPERM (Operation not permitted)

$ docker run --rm --security-opt seccomp=unconfined -v "$PWD/syscall_probe.py:/probe.py:ro" python:3.12-alpine python3 /probe.py
arch=aarch64 kernel=6.18.35-68.127.amzn2023.aarch64 Seccomp=0
getpid()                           -> ok (1)
keyctl(KEYCTL_GET_KEYRING_ID)      -> ok (440238886)
io_uring_setup(1)                  -> ok (3)
userfaultfd(UFFD_USER_MODE_ONLY)   -> ok (3)
unshare(CLONE_NEWUSER)             -> ok (0)
```

**줄어드는 것.** 기본 프로필에서는 네 호출이 `EPERM`으로 거절됩니다. 프로필을 끄면 같은 컨테이너 설정에서 네 호출이 모두 성공합니다. 커널의 키링, io_uring, userfaultfd, user 네임스페이스 생성 코드까지 요청이 들어간다는 뜻입니다. [Docker 문서](https://docs.docker.com/engine/security/seccomp/)는 기본 프로필이 허용 목록 방식이며 300개가 넘는 시스템 콜 가운데 약 44개를 막는다고 설명합니다. 효과도 기록되어 있습니다. Docker의 [Security non-events](https://docs.docker.com/engine/security/non-events/) 문서는 `keyctl()` 호출로 권한을 올리는 CVE-2016-0728을 기본 seccomp 프로필이 막은 사례로 듭니다. 위 프로브에서 `EPERM`이 나온 바로 그 시스템 콜입니다.

**줄어들지 않는 것.** 허용된 시스템 콜은 여전히 같은 호스트 커널이 처리합니다. 두 출력의 `kernel=` 값이 호스트와 같습니다. 허용되는 범위도 넓습니다. 이 호스트의 커널 헤더에 정의된 시스템 콜 번호를 세어 봅니다. `gcc`와 커널 헤더가 필요합니다.

```text
$ printf '#include <sys/syscall.h>\n' | gcc -E -dM - | grep -c '^#define __NR_'
325
```

이 커널(aarch64)의 시스템 콜 번호는 325개입니다. Docker 문서의 수치대로라면 막히는 것은 그중 일부이고, 나머지는 컨테이너 안의 코드가 그대로 호출할 수 있습니다. Docker의 [Security non-events](https://docs.docker.com/engine/security/non-events/) 문서는 "완화하지 못한 버그(Bugs not mitigated)" 목록에 Dirty COW(CVE-2016-5195)를 올려 두었습니다. 일부 운영 체제에서는 seccomp의 `ptrace` 필터링과 읽기 전용 `/proc/self/mem`이 함께 이 취약점을 부분적으로 완화한다는 단서도 있습니다. 허용된 시스템 콜만으로 닿는 커널 버그는 seccomp로 막지 못합니다.

Kubernetes에서는 한 가지를 더 확인해야 합니다. [Kubernetes seccomp 문서](https://kubernetes.io/docs/tutorials/security/seccomp/)에 따르면 kubelet에서 `--seccomp-default`를 켜지 않은 노드는 프로필을 지정하지 않은 Pod를 `Unconfined`로 실행합니다. 위 두 번째 출력과 같은 상태입니다. 프로필을 지정하는 방법은 [Pod Security Standards](../security/03-pod-security-standards.md)를 참고하세요.

## 실측 4 — cgroup: 쓰는 양을 줄인다

메모리 64MiB, 프로세스 16개, CPU 0.5개로 제한한 컨테이너를 만들고 cgroup 파일을 읽습니다.

```text
$ docker run --rm --memory 64m --memory-swap 64m --pids-limit 16 --cpus 0.5 python:3.12-alpine sh -c 'cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/pids.max /sys/fs/cgroup/cpu.max'
67108864
16
50000 100000
```

**줄어드는 것.** 제한을 넘기면 커널이 막습니다. 256MiB를 할당하려던 프로세스는 `allocated 256 MiB`를 출력하지 못하고 종료 코드 137(128 + SIGKILL 9)로 끝납니다. 프로세스를 30개 만들려던 셸은 `fork`에 실패합니다.

```text
$ docker run --rm --memory 64m --memory-swap 64m python:3.12-alpine python3 -c 'data = bytearray(256 * 1024 * 1024); print("allocated 256 MiB")'; echo "exit code: $?"
exit code: 137

$ sudo dmesg | grep -o 'Memory cgroup out of memory: Killed process [0-9]* ([^)]*)' | tail -1
Memory cgroup out of memory: Killed process 622431 (python3)

$ docker run --rm --pids-limit 16 python:3.12-alpine sh -c 'for i in $(seq 1 30); do sleep 2 & done; wait; echo done'
sh: line 0: can't fork: Resource temporarily unavailable
```

컨테이너의 프로세스를 종료시킨 기록은 호스트의 커널 로그에 남습니다. 제한을 집행하는 주체도 그 공유 커널입니다.

**줄어들지 않는 것.** 같은 제한을 건 컨테이너에서 메모리 총량, CPU 수, 커널 릴리스, 부팅 ID를 읽고 호스트와 비교합니다.

```text
$ docker run --rm --memory 64m --memory-swap 64m --pids-limit 16 --cpus 0.5 python:3.12-alpine sh -c 'grep MemTotal /proc/meminfo; nproc; uname -r; cat /proc/sys/kernel/random/boot_id'
MemTotal:       129545800 kB
16
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570

$ grep MemTotal /proc/meminfo; nproc
MemTotal:       129545800 kB
16
```

64MiB로 제한한 컨테이너인데 `MemTotal`은 호스트의 약 123.5GiB를, `nproc`은 호스트의 CPU 16개를 보여 줍니다. 커널 릴리스와 부팅 ID도 실측 1과 같습니다. cgroup은 자원 사용량을 세고 상한을 집행합니다. 컨테이너에 다른 커널을 주지 않고, 호출할 수 있는 시스템 콜을 줄이지도 않습니다. cgroup v2의 OOM 진단과 CPU throttling은 [컨테이너를 지탱하는 커널 기능](./01-container-primitives.md#cgroup-얼마나-쓸-수-있는가)에서 다룹니다.

측정이 끝나면 컨테이너를 지웁니다.

```bash
docker rm -f ep01-alpine ep01-debian
```

## 커널 취약점 하나가 닿는 범위

이 절에서는 아무것도 실행하지 않습니다. 공개된 CVE 기록과 공식 문서만 인용합니다.

실측을 한 문장으로 줄이면 이렇습니다. 이 호스트의 모든 컨테이너가 보내는 시스템 콜은 6.18.35 커널 하나가 처리합니다. 그 커널 코드에 권한 상승 버그가 있다면 어느 컨테이너에서 출발해도 도착하는 곳은 같은 커널입니다.

[Kubernetes 멀티테넌시 문서](https://kubernetes.io/docs/concepts/security/multi-tenancy/)도 같은 구조를 설명합니다. 컨테이너는 공유 커널 위에서 실행되는 프로세스이고, 컨테이너를 탈출한 공격자는 호스트와 그 호스트에서 실행되는 모든 프로세스와 파일에 접근할 수 있습니다. 그래서 신뢰할 수 없는 코드를 실행할 때는 Pod마다 가상 머신이나 사용자 공간 커널 같은 별도 실행 환경을 두는 샌드박싱을 권장합니다.

아래는 공개된 Linux 커널 CVE입니다. 설명은 NVD 기록을 요약했습니다.

| CVE | NVD 설명 요약 | 이 문서의 실측과 닿는 지점 |
|---|---|---|
| [CVE-2022-0847](https://nvd.nist.gov/vuln/detail/CVE-2022-0847) (Dirty Pipe) | 파이프 버퍼의 플래그 초기화 누락. 권한 없는 로컬 사용자가 읽기 전용 파일의 페이지 캐시에 쓸 수 있어 권한 상승으로 이어짐 | 파이프는 컨테이너에서 흔히 쓰는 기능입니다. 공개된 [Docker 기본 seccomp 프로필](https://github.com/moby/profiles/blob/main/seccomp/default.json)의 허용 목록에 `pipe2`와 `splice`가 있습니다 |
| [CVE-2022-0492](https://nvd.nist.gov/vuln/detail/CVE-2022-0492) | cgroup v1의 `release_agent` 처리 결함. 특정 조건에서 권한을 올리고 네임스페이스 격리를 우회 | 격리 장치인 cgroup도 커널 코드입니다. 그 코드의 버그가 격리를 깼습니다 |
| [CVE-2022-0185](https://nvd.nist.gov/vuln/detail/CVE-2022-0185) | Filesystem Context의 힙 버퍼 오버플로. 비특권 user 네임스페이스가 켜져 있거나 네임스페이스 안의 `CAP_SYS_ADMIN`이 있을 때 권한 상승 | 실측 3에서 기본 프로필이 막은 `unshare(CLONE_NEWUSER)`가 이 전제 조건과 같은 종류의 호출입니다. seccomp를 끈 컨테이너에서는 성공했습니다 |
| [CVE-2024-1086](https://nvd.nist.gov/vuln/detail/CVE-2024-1086) | netfilter nf_tables의 use-after-free. 로컬 권한 상승 | netfilter는 호스트 커널의 기능입니다([컨테이너를 지탱하는 커널 기능](./01-container-primitives.md#netfilter와-conntrack-kubernetes-네트워킹의-실체)) |

NVD 기록에 따르면 네 건 모두 [CISA의 Known Exploited Vulnerabilities 목록](https://www.cisa.gov/known-exploited-vulnerabilities-catalog)에 올라 있습니다. 실제 공격에 쓰였다는 뜻입니다.

모두 이미 수정된 과거 사례입니다. 지금 쓰는 커널의 패치 상태는 [Amazon Linux 보안 공지](https://alas.aws.amazon.com/alas2023.html) 같은 배포판 공지에서 확인하세요. 패치는 버그를 하나씩 없앱니다. 구조는 그대로 남습니다. 컨테이너 안에서 일으킬 수 있고 호스트 커널의 권한까지 얻게 하는 버그가 새로 나오면, 영향 범위는 다시 호스트, 그리고 그 커널을 함께 쓰는 모든 컨테이너입니다. 공격을 시작할 수 있는 컨테이너는 버그의 전제 조건에 따라 달라집니다. 위 표의 CVE-2022-0185는 비특권 user 네임스페이스나 네임스페이스 안의 `CAP_SYS_ADMIN`이 있어야 합니다.

## 정리

| 장치 | 줄여 준 것 (실측) | 남은 것 (실측) |
|---|---|---|
| 네임스페이스 | 보이는 프로세스 539개 → 5개, 인터페이스 12개 → 2개, 컨테이너별 파일 시스템 | 커널 릴리스, 부팅 ID, 커널 모듈 44개, user·time 네임스페이스, 커널 전체 파일 핸들 수 |
| seccomp | 프로브의 네 호출이 `EPERM` | 허용된 호출은 같은 호스트 커널이 처리 |
| cgroup | 64MiB를 넘긴 프로세스 종료, 프로세스 수 16개 제한 | 호스트의 메모리 총량과 CPU 수가 보임, 커널과 시스템 콜은 그대로 |

AI가 만든 코드는 무엇을 실행할지 미리 알 수 없는 코드입니다. 컨테이너만으로 가두면 그 코드는 호스트 커널의 시스템 콜을 직접 호출합니다. seccomp, capability, LSM을 겹쳐 쓰는 일은 여전히 필요합니다. 다만 그 방어선은 모두 공유 커널 안에 있습니다. 탐지와 정책은 [런타임 보안](../security/08-runtime-security.md)에서, Kubernetes에서 런타임을 바꿔 경계를 강화하는 방법은 [EKS에서 Agent Sandbox 운영하기](../ai-ml/09-agent-sandbox.md)에서 다룹니다.

## 확인 질문

컨테이너에 `--memory 64m`을 걸고 기본 seccomp 프로필도 적용했습니다. 이 컨테이너 안에서 `uname -r`을 실행하면 호스트와 다른 값이 나올까요?

<details>
<summary>정답 보기</summary>

아니요. 실측 4에서 메모리를 64MiB로 제한한 컨테이너도 호스트와 같은 `6.18.35-68.127.amzn2023.aarch64`를 출력했습니다. cgroup은 사용량을, seccomp는 호출할 수 있는 시스템 콜을 줄입니다. 둘 다 컨테이너가 쓰는 커널을 바꾸지 않습니다.

</details>

[퀴즈로 숨기는 것과 숨기지 못하는 것 복습하기](../quizzes/kernel/04-containers-share-kernel-quiz.md)

## 다음 편으로: 그래서 AWS는 VM 경계를 쓴다

워크로드가 호스트 커널을 직접 공유하지 않게 하는 방법으로 [Kubernetes 멀티테넌시 문서](https://kubernetes.io/docs/concepts/security/multi-tenancy/)는 가상 머신과 사용자 공간 커널을 듭니다. 가상 머신은 워크로드마다 자체 커널을 둡니다. [gVisor](https://gvisor.dev/docs/) 같은 사용자 공간 커널은 애플리케이션의 시스템 콜을 호스트 커널에 바로 넘기지 않고 사용자 공간에서 먼저 처리합니다. 이 시리즈의 다음 두 편은 가상 머신 경계를 다룹니다. re:Invent 2026 세션 SVS337 「[AWS Lambda MicroVMs: Strong isolation for agents & beyond](https://youtu.be/KVQbayaDUkQ)」의 소개문은 기존 선택지를 이렇게 정리합니다. VM은 격리가 강하지만 시작이 느리고, 컨테이너는 빠르지만 커널을 공유하고("Containers are fast but share a kernel"), 함수는 0까지 줄어들지만 상태를 제한합니다.

2026년에 AWS가 발표한 두 서비스는 이 경계를 VM 쪽으로 옮깁니다. 아래 표는 발표문에 적힌 내용만 옮긴 것입니다.

| | [AWS Lambda MicroVMs](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/) (2026년 6월) | [AWS Nitro Sandboxes](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/) (2026년 11월) |
|---|---|---|
| 격리 경계 | Firecracker 가상화 위의 VM 수준 격리 | Nitro Hypervisor가 관리하는 경량 VM, 하드웨어 격리 |
| 대상 | 사용자나 AI가 만든 코드. 사용자 또는 작업마다 별도 MicroVM | Amazon EKS 파드, Amazon ECS 태스크, 경량 VM과 그 안에서 실행하는 AI 에이전트 |
| 발표문이 밝힌 특징 | 즉시에 가까운 시작과 재개, 최대 8시간의 일시 중지·재개(suspend and resume), Dockerfile로 MicroVM 이미지 생성, MicroVM마다 전용 HTTPS URL | EC2 인스턴스 하나를 여러 워크로드가 나눠 쓰면서 파드·태스크마다 자체 VM, EKS와 ECS에서 한 줄 변경으로 활성화, Pod Identity·VPC CNI·EBS/EFS/S3·CloudWatch 그대로 동작, 암호학적 증명(attestation) |
| 제공 범위 | 버지니아 북부, 오하이오, 오리건, 도쿄, 아일랜드 리전 | 대부분의 Nitro 기반 EC2 인스턴스, 모든 상용 리전, 추가 요금 없음 |

세션 CMP303 「[AWS Nitro System deep dive: Security, isolation, and innovation](https://youtu.be/MybIXIXfhQU)」의 소개문은 6세대 Nitro System이 AWS Nitro Isolation Engine을 도입해 클라우드 격리에 정형 검증(formal verification)을 적용하고, Nitro 수준의 격리를 컨테이너까지 확장한다고 설명합니다.

이 문서에서 확인하지 못한 것은 다음 편에서 다룹니다.

- **미확인**: MicroVM과 Nitro Sandbox 안에서 `uname -r`과 부팅 ID가 호스트나 이웃 워크로드와 다른지. 이 문서와 같은 명령으로 실측할 예정입니다.
- **미확인**: Nitro Sandboxes를 켜는 "한 줄"이 어떤 필드인지, 지원하는 인스턴스 유형이 무엇인지.
- **미확인**: 시작 시간과 오버헤드 수치. 두 발표문에는 수치가 없습니다.

2편에서는 Lambda MicroVMs(Firecracker)를, 3편에서는 EKS 파드를 하드웨어로 격리하는 Nitro Sandboxes를 다룹니다.

## 참고 자료

- [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) · [seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) · [random(4)](https://man7.org/linux/man-pages/man4/random.4.html) · [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) · [proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html)
- [Control Group v2 · Linux kernel documentation](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [Seccomp security profiles for Docker](https://docs.docker.com/engine/security/seccomp/) · [Docker security non-events](https://docs.docker.com/engine/security/non-events/)
- [Multi-tenancy · Kubernetes](https://kubernetes.io/docs/concepts/security/multi-tenancy/) · [Restrict a Container's Syscalls with seccomp · Kubernetes](https://kubernetes.io/docs/tutorials/security/seccomp/)
- NVD: [CVE-2022-0847](https://nvd.nist.gov/vuln/detail/CVE-2022-0847) · [CVE-2022-0492](https://nvd.nist.gov/vuln/detail/CVE-2022-0492) · [CVE-2022-0185](https://nvd.nist.gov/vuln/detail/CVE-2022-0185) · [CVE-2024-1086](https://nvd.nist.gov/vuln/detail/CVE-2024-1086) · [CVE-2016-5195](https://nvd.nist.gov/vuln/detail/CVE-2016-5195)
- [AWS introduces Lambda MicroVMs for isolated execution of user and AI-generated code](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/)
- [Introducing AWS Nitro Sandboxes on Amazon EKS, ECS and EC2 for hardware isolated pods, tasks and VMs](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)
- [AWS Lambda MicroVMs: Strong isolation for agents & beyond (SVS337)](https://youtu.be/KVQbayaDUkQ) · [AWS Nitro System deep dive: Security, isolation, and innovation (CMP303)](https://youtu.be/MybIXIXfhQU)
