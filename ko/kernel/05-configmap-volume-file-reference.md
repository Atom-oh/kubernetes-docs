# ConfigMap 볼륨 갱신과 파일 참조의 원리

> **지원 버전**: Kubernetes v1.37 (소스 코드와 실습 기준), Linux 노드\
> **마지막 업데이트**: 2026년 12월 22일

ConfigMap을 바꾸고 기다린 뒤 컨테이너에서 `cat /config/log_level`을 실행하면 새 값이 나옵니다. 그런데 같은 컨테이너에서 실행 중인 프로세스는 이전 값을 읽습니다. **같은 경로인데 왜 다른 값이 나올까요?**

짧게 답하면 둘이 **다른 파일**을 읽고 있습니다. `cat`은 지금 경로를 따라가 새 파일을 열었고, 프로세스는 예전에 열어 둔 옛 파일을 계속 쥐고 있습니다. 이 문서는 그 일이 일어나는 과정을 경로, inode, 파일 디스크립터(fd)로 설명합니다.

## 먼저 알아둘 것

| 개념 | 이 문서에서 필요한 만큼 | 더 보기 |
|---|---|---|
| 파일 디스크립터 | 프로세스가 연 파일을 가리키는 번호 | [cat으로 파일을 읽을 때 커널이 하는 일](./00-cat-system-calls.md) |
| 마운트 네임스페이스 | 컨테이너마다 같은 경로에 다른 파일 시스템을 붙일 수 있음 | [컨테이너를 지탱하는 커널 기능](./01-container-primitives.md) |
| Pod와 볼륨 | 볼륨을 컨테이너의 경로에 마운트함 | [스토리지](../core/04-storage.md) |
| ConfigMap 사용법 | 환경 변수, 볼륨, `subPath`로 주입 | [구성](../core/05-configuration-secrets.md) |

inode와 심볼릭 링크는 바로 아래에서 설명합니다.

## 1. 경로는 길 안내, inode는 파일

파일의 내용과 권한, 크기는 **inode**에 딸려 있습니다. inode는 파일 시스템 안에서 번호로 구분합니다. 디렉터리는 "이름 → inode 번호"를 적은 목록입니다. 그래서 이름과 파일은 별개입니다. 이름을 지우거나 다른 파일에 붙여도, 원래 파일의 내용이 고쳐지는 것은 아닙니다.

inode에는 자신을 가리키는 이름의 수인 **링크 수**(link count)가 있습니다. 이름을 하나 지우면 1 줄어듭니다.

**심볼릭 링크**는 내용이 "다른 경로"인 특별한 파일입니다. 커널은 경로를 앞에서부터 한 조각씩 따라가다가 심볼릭 링크를 만나면 거기 적힌 경로로 이어서 갑니다([path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html)). 중요한 점은 **경로를 쓸 때마다 이 과정을 새로 한다**는 것입니다. 중간의 링크가 바뀌면 같은 경로 문자열이 다른 inode로 이어집니다.

ConfigMap 볼륨이 바로 이런 구조입니다. `log_level` 키 하나를 담은 볼륨을 `/config`에 붙이면 실제 파일까지 링크를 두 번 지납니다.

```text
/config/log_level  →  ..data/log_level
/config/..data     →  ..2026_12_22_10_38_44.2911705480   (시각이 적힌 디렉터리)
```

## 2. open은 경로를 inode로 바꿔 붙잡는다

`open()`은 경로를 끝까지 따라가 inode를 찾고, 그 결과를 커널 안의 **열린 파일 디스크립션**(open file description)에 담습니다. 여기에는 어떤 파일인지와 어디까지 읽었는지가 들어 있습니다. 이름이 비슷한 파일 **디스크립터**(fd)는 프로세스가 받는 번호이고, 이 디스크립션을 가리킵니다.

```text
경로  ──(open할 때 한 번 해석)──▶  inode
fd    ──▶  열린 파일 디스크립션  ──▶  inode      (경로는 더 이상 거치지 않음)
```

[open(2)](https://man7.org/linux/man-pages/man2/open.2.html)은 이 참조가 나중에 경로가 지워지거나 다른 파일을 가리키게 바뀌어도 영향을 받지 않는다고 설명합니다. 그래서 fd로 다시 읽을 때 `lseek()`로 처음 위치로 돌아가도 **같은 파일의 처음**으로 갈 뿐, 경로를 다시 찾지는 않습니다.

여기까지로 다음 두 코드의 차이를 말할 수 있습니다.

| 코드가 하는 일 | 매번 경로를 해석하나 | 링크가 바뀐 뒤 읽는 파일 |
|---|---|---|
| 읽을 때마다 `open` → `read` → `close` | 예 | 새 파일 |
| 한 번 `open`하고 `lseek` → `read` 반복 | 아니요 | 처음 연 파일 |

## 3. kubelet은 파일을 고치지 않고 링크를 교체한다

ConfigMap 볼륨의 파일은 노드의 kubelet이 씁니다. 이 일을 맡은 코드가 **AtomicWriter**입니다. 내용이 달라졌다고 판단하면 다음 순서로 바꿉니다([atomic_writer.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/atomic_writer.go), Linux 기준으로 추렸습니다).

1. 현재 시각으로 이름 지은 **새 디렉터리**를 만듭니다.
2. 그 안에 모든 키를 **새 파일**로 씁니다. 새 파일이므로 inode도 새것입니다.
3. 새 디렉터리를 가리키는 심볼릭 링크 `..data_tmp`를 만듭니다.
4. `..data_tmp`의 이름을 `..data`로 바꿉니다(`rename`).
5. 옛 디렉터리와 그 안의 파일을 지웁니다.

4번이 핵심입니다. [rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html)은 이미 있는 이름을 원자적으로 교체합니다. 바꾸려는 이름이 심볼릭 링크면 링크가 가리키는 곳이 아니라 **링크 자체**를 바꿉니다. 그래서 `..data`를 따라가는 쪽은 옛 디렉터리 아니면 새 디렉터리를 보고, 쓰다 만 파일은 보지 않습니다. 파일을 제자리에서 덮어쓰는 방식이라면 읽는 도중에 내용이 반쯤 바뀐 파일을 볼 수 있습니다.

원자성은 `..data`를 한 번 해석하는 데까지만 보장합니다. 키가 여러 개라 경로를 두 번 여는 사이에 교체가 일어나면, 앞 파일은 이전 버전이고 뒤 파일은 새 버전일 수 있습니다.

아래 그림은 교체 전후에 세 가지 참조가 닿는 파일입니다. 바뀌지 않는 `log_level` 링크는 생략하고 `..data`만 그렸습니다.

![ConfigMap 볼륨 교체 전후에 세 가지 참조가 가리키는 파일. 교체 전에는 경로 /config/log_level, 열어 둔 fd 3, subPath 마운트가 모두 옛 디렉터리의 inode A(INFO, 링크 수 1)를 가리킨다. 교체 후에는 ..data 링크가 새 디렉터리를 가리켜 경로만 inode B(DEBUG, 링크 수 1)에 닿는다. fd 3과 subPath 마운트는 이름이 지워져 링크 수가 0인 inode A(INFO)를 그대로 가리킨다.](../.gitbook/assets/ko-kernel-05-configmap-volume-file-reference-0.svg)

### 언제 교체되나

ConfigMap을 바꿨다고 곧바로 교체되지는 않습니다. kubelet이 그 Pod를 동기화할 차례가 되어야 합니다. 기본 동기화 간격은 60초이고, v1.37 소스는 여기에 무작위로 최대 50%를 더합니다([pod_workers.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/kubelet/pod_workers.go)). 여기에 kubelet이 새 값을 전달받는 시간도 더해지며, 그 시간은 변경 감지 방식에 따라 다릅니다. 아래 측정은 기본값인 `Watch` 방식입니다.

[이 주제를 측정한 블로그 글](https://blog.atomai.click/configmap-stale-value/#sync)에서 API 변경이 끝난 뒤 새 파일이 보일 때까지 걸린 시간은 다음과 같습니다. 앞 회차의 새 파일이 보인 뒤 5~95초를 무작위로 기다렸다가 다시 바꾸는 조건이며, 환경마다 노드 하나의 Pod 하나에서 쟀습니다.

| 환경 | 표본 | 중앙값 | 최대 |
|---|---|---|---|
| kind (Kubernetes v1.37.0) | 30회 | 43.9초 | 83.3초 |
| EKS (노드 v1.37.4, 서울 리전) | 30회 | 41.7초 | 82.2초 |

동기화 주기를 바꾼 실험과 갱신을 앞당기는 방법도 그 글에 있습니다.

## 4. 이름이 지워져도 열린 파일은 남는다

AtomicWriter의 마지막 단계는 옛 파일을 지웁니다. 그러면 옛 파일을 열어 둔 프로세스는 오류를 만날 것 같지만, 그렇지 않습니다. [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html)에 따르면 마지막 이름을 지워도 열어 둔 프로세스가 있으면 파일은 마지막 fd가 닫힐 때까지 남습니다. 지워지는 것은 **이름**이고, 파일은 참조가 모두 사라져야 없어집니다.

블로그가 EKS(노드 v1.37.4)의 Pod 하나에서 변경 한 번의 앞뒤를 기록한 값입니다.

| | 변경 전 | 변경 후 |
|---|---|---|
| 경로를 따라간 파일의 inode | 35718116 (`INFO`) | 18943584 (`DEBUG`) |
| 프로세스의 fd 3이 가리키는 inode | 35718116 | 35718116 |
| 그 inode의 링크 수 | 1 | 0 |
| `/proc/<PID>/fd/3`의 표시 | `…/log_level` | `…/log_level (deleted)` |

출처: [측정 자료의 snapshot.jsonl](https://github.com/Atom-oh/tech-blog/blob/d3fdea1/assets/data/configmap-stale-value/eks/snapshot.jsonl). kind에서도 번호만 다르고 같은 모양이었습니다.

프로세스는 오류 없이 `INFO`를 읽습니다. **오류가 없다는 점이 이 문제를 알아채기 어렵게 만듭니다.** 읽기는 성공했고, 읽은 파일이 옛 파일일 뿐입니다.

### Kubernetes 없이 같은 상황 만들기

지금까지의 동작에 Kubernetes만의 기능은 없습니다. Linux 터미널에서 디렉터리, 심볼릭 링크, `rename`만으로 재현됩니다. GNU `mv`의 `-T`는 대상이 디렉터리를 가리키는 링크여도 그 안으로 옮기지 않고 링크 자체를 교체하게 합니다.

```bash
(
  cd "$(mktemp -d)" || exit 1
  mkdir v1 && echo INFO > v1/log_level
  ln -s v1 ..data && ln -s ..data/log_level log_level
  exec 3< log_level                               # 열어 두고 닫지 않는다

  mkdir v2 && echo DEBUG > v2/log_level           # 새 디렉터리, 새 파일
  ln -s v2 ..data_tmp && mv -T ..data_tmp ..data  # rename으로 링크 교체
  rm -r v1                                        # 옛 파일의 이름 삭제

  echo "path: $(cat log_level)"
  echo "fd 3: $(cat <&3)"
  readlink /proc/self/fd/3
  rm -r v2 ..data log_level && rmdir "$PWD"
)
```

로컬 Linux에서 실행한 결과입니다. 임시 디렉터리 이름은 실행할 때마다 다릅니다.

```text
path: DEBUG
fd 3: INFO
/tmp/tmp.3zsDpelCal/v1/log_level (deleted)
```

`cat log_level`은 경로를 다시 해석했고, `cat <&3`은 셸이 쥔 fd를 물려받았습니다. 도입의 질문이 명령 몇 줄로 재현됐습니다.

## 5. subPath는 파일 하나를 bind mount한다

`subPath`로 마운트한 컨테이너는 경로를 매번 새로 열어도 이전 값을 읽습니다. 2절의 표대로라면 새 값이 나와야 할 것 같습니다. 이번에는 fd가 아니라 **마운트**가 옛 파일을 붙잡고 있습니다.

bind mount는 이미 있는 디렉터리나 파일을 다른 경로에도 보이게 붙이는 기능입니다. 무엇을 붙였는지가 다릅니다.

| | 디렉터리 마운트 | `subPath` 마운트 |
|---|---|---|
| 붙인 대상 | 볼륨 디렉터리 전체 | 시작할 때 찾은 파일 하나 |
| 컨테이너에서 보이는 것 | `..data` 링크와 `log_level` 링크 | 일반 파일 `log_level` |
| 경로를 다시 열면 | 지금의 `..data`를 따라감 | 따라갈 링크가 없음 |

kubelet은 컨테이너를 시작할 때 `subPath`의 심볼릭 링크를 **미리 끝까지 해석**합니다. 그렇게 찾은 실제 파일을 열고, 그 fd(`/proc/<kubelet PID>/fd/<번호>`)를 원본으로 bind mount합니다([subpath_linux.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/subpath/subpath_linux.go)). 볼륨 밖으로 빠져나가는 링크를 막으려는 설계이지만, 그 결과 컨테이너의 `/config/log_level`은 특정 inode에 고정됩니다.

그 뒤 `..data`가 바뀌고 옛 파일의 이름이 지워져도 마운트가 파일을 붙잡고 있어 파일은 남습니다. `/proc/<PID>/mountinfo`에는 원본 경로 끝에 `//deleted`가 붙습니다. fd가 옛 파일을 붙잡는 것과 원리가 같고, 붙잡는 주체만 다릅니다.

컨테이너를 다시 시작하면 kubelet은 기존 마운트의 파일과 지금 경로의 파일이 같은지 비교하고, 다르면 풀고 새로 마운트합니다. 그래서 Pod를 새로 만들지 않고 컨테이너만 재시작해도 `subPath`가 새 파일을 가리킵니다.

## 6. 파일 감시가 놓치는 경우

경로를 매번 여는 대신 파일이 바뀔 때만 다시 읽으려고 `inotify`를 쓰는 프로그램이 많습니다. 그런데 `inotify`로 파일을 감시하면 커널은 경로가 아니라 **그때 찾은 inode**를 감시합니다. 심볼릭 링크도 기본으로 따라갑니다([inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html)). fd, `subPath`에 이어 옛 파일에 묶이는 세 번째 방법입니다.

AtomicWriter의 순서를 감시하는 쪽에서 보면 이렇습니다.

| AtomicWriter가 하는 일 | 파일 `/config/log_level`을 감시 | 디렉터리 `/config`를 감시 |
|---|---|---|
| 새 디렉터리에 새 파일을 씀 | 없음 (다른 inode) | 새 디렉터리의 `IN_CREATE` |
| `..data_tmp`를 만듦 | 없음 | `IN_CREATE`, 이름은 `..data_tmp` |
| `..data_tmp`를 `..data`로 rename | 없음 | `IN_MOVED_FROM` `..data_tmp`, `IN_MOVED_TO` `..data` |
| 옛 파일의 이름을 지움 | `IN_ATTRIB` → `IN_DELETE_SELF` → `IN_IGNORED` | 옛 디렉터리의 `IN_DELETE` |

여기서 놓치는 경우 세 가지가 나옵니다.

- **내용 수정 이벤트를 기다리는 경우.** 옛 파일에 쓰는 일이 없으므로 `IN_MODIFY`나 `IN_CLOSE_WRITE`는 오지 않습니다.
- **디렉터리를 보면서 이름 `log_level`만 고르는 경우.** 바뀐 이름은 `..data`입니다. `log_level` 링크 자체는 그대로입니다.
- **파일 감시를 다시 걸지 않는 경우.** `IN_IGNORED`는 커널이 감시를 없앴다는 뜻입니다. 첫 변경은 알아채고 두 번째부터 조용히 놓칩니다.

블로그는 첫 변경 뒤 이어진 30회를 다섯 가지 방법으로 감시했습니다. 위의 세 방법은 kind(v1.37.0)와 EKS(v1.37.4) 모두 30회 중 0회, `..data`의 `IN_MOVED_TO`를 보는 방법은 모두 30회 중 30회 알아챘습니다([파일 감시 결과](https://blog.atomai.click/configmap-stale-value/#watch)). AtomicWriter의 주석도 `..data` 링크를 감시하라고 안내합니다.

### 옛 파일을 열어 둔 동안에는 삭제 신호가 늦어진다

그러면 `IN_IGNORED`를 받을 때마다 감시를 다시 걸면 될까요? 감시 프로그램만 쓰는 볼륨에서는 잘 동작합니다. 블로그의 같은 측정에서 두 환경 모두 30회 중 30회 알아챘습니다. 하지만 다른 프로세스가 옛 파일을 열어 두었다면 사정이 다릅니다. 이름이 지워져도 inode는 남고, `IN_DELETE_SELF`와 `IN_IGNORED`는 inode가 실제로 없어질 때 옵니다. 그 사이의 변경은 놓칩니다.

kind(v1.37.0)에서 Pod를 새로 만들어 3회 확인했습니다. 한 볼륨은 감시 프로그램만 쓰고, 다른 볼륨은 별도 프로세스가 `/config/log_level`을 열어 둡니다. ConfigMap을 두 번 바꾼 뒤 그 프로세스를 끝냈습니다. 표는 **파일 감시**에 온 이벤트이고, 3회의 결과가 모두 같았습니다.

| 시점 | 감시 프로그램만 쓰는 볼륨 | 다른 프로세스가 옛 파일을 연 볼륨 |
|---|---|---|
| 첫 변경 | `IN_ATTRIB`, `IN_DELETE_SELF`, `IN_IGNORED` | `IN_ATTRIB`만 |
| 두 번째 변경 | 없음 (감시가 이미 끝남) | 없음 (감시가 옛 inode에 남음) |
| 연 프로세스를 끝낸 뒤 | 없음 | `IN_DELETE_SELF`, `IN_IGNORED` |

같은 시험에서 디렉터리의 `..data`를 본 감시는 두 볼륨 모두 두 번의 변경을 전부 알아챘습니다. 교체하는 순간의 이름을 보므로 옛 파일이 언제 없어지는지와 관계가 없습니다. 시험할 때는 기다리는 시간을 줄이려고 Pod의 annotation을 바꿔 동기화를 앞당겼습니다. 스크립트와 원본 출력은 [예제 디렉터리](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/configmap-file-reference/README.md)에 있습니다.

## 관찰로 원인 좁히기

이전 값을 읽는 프로세스를 만났을 때, 무엇이 옛 값을 붙잡고 있는지는 `/proc`에 드러납니다. 갱신을 충분히 기다린 뒤 컨테이너 안에서 세 가지를 봅니다. 프로세스 번호가 1이 아니면 `1`을 바꾸세요.

```bash
cat /config/log_level                             # 지금 경로가 닿는 값
ls -l /proc/1/fd | grep '/config/.*(deleted)'     # 지워진 설정 파일을 쥔 fd
grep ' /config' /proc/1/mountinfo                 # /config 아래의 마운트와 그 원본
```

| 본 것 | 붙잡고 있는 것 |
|---|---|
| 경로는 새 값, `fd` 목록에 `/config/..<시각>/log_level (deleted)` | 프로세스가 연 fd |
| 경로도 이전 값, `mountinfo`의 원본에 `//deleted` | `subPath` 마운트 |
| 경로도 이전 값, `//deleted` 없음 | 없음. 볼륨이 아직 갱신되지 않음. 더 기다리거나 바꾼 ConfigMap이 맞는지, Pod 이벤트에 오류가 없는지 확인 |
| 경로는 새 값이고 위의 두 흔적이 없음 | 프로세스 메모리에 저장한 값이나 환경 변수. 파일 참조의 문제가 아님 |

`(deleted)`는 지워진 임시 파일이나 로그에도 붙으므로 설정 파일의 경로인지 함께 보세요. 마지막 줄은 옛 파일이 아니라 **프로세스 안의 사본**입니다. 파일을 아무리 확인해도 답이 나오지 않습니다.

원인을 찾은 뒤 재시작할지, 리로드할지, 기다릴지는 운영 판단입니다. 블로그의 [재시작 판단표](https://blog.atomai.click/configmap-stale-value/#decision)를 보세요.

## 확인 질문

어떤 프로그램이 `/config/log_level`을 한 번 열어 둔 채 `lseek`으로 되감아 1초마다 읽습니다. ConfigMap을 `INFO` → `DEBUG` → `WARN`으로 두 번 바꾸고 매번 충분히 기다렸습니다. 이 프로그램은 지금 무엇을 읽을까요?

<details>
<summary>정답 보기</summary>

`INFO`입니다. fd는 처음 연 inode를 붙잡고 있고, `lseek`은 그 파일의 읽기 위치만 바꿉니다. 바로 전 값인 `DEBUG`가 아니라 **처음 연 값**에 머문다는 점이 중요합니다. `DEBUG` 파일은 이 프로그램이 연 적이 없습니다.

</details>

## 직접 해 보기

- [ConfigMap 볼륨 갱신과 파일 참조 실습](../labs/kernel/05-configmap-volume-file-reference-lab.md): kind에서 링크, inode, fd, `subPath`, 리로드를 차례로 관찰합니다.
- [퀴즈로 관찰 결과 해석하기](../quizzes/kernel/05-configmap-volume-file-reference-quiz.md)

## 이 문서의 범위

Linux 노드의 ConfigMap 볼륨을 다룹니다. AtomicWriter는 Windows에서 `rename` 대신 링크를 지우고 다시 만들므로 3절의 원자성 설명이 그대로 적용되지 않습니다. Secret, downward API, projected 볼륨의 갱신은 이 문서에서 확인하지 않았습니다. 소스 코드 설명은 v1.37.0 기준이며 다른 버전에서는 달라질 수 있습니다.

## 참고 자료

- Linux man-pages: [open(2)](https://man7.org/linux/man-pages/man2/open.2.html) · [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html) · [rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html) · [path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html) · [inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html)
- Kubernetes v1.37.0 소스: [atomic_writer.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/atomic_writer.go) · [subpath_linux.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/subpath/subpath_linux.go) · [pod_workers.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/kubelet/pod_workers.go)
- [Kubernetes 공식 문서 · ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- 측정과 운영 판단: [ConfigMap 변경 후에도 남아 있는 이전 설정값의 정체](https://blog.atomai.click/configmap-stale-value/)
