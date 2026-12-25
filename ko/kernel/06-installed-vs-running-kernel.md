# 설치된 커널과 실행 중인 커널의 원리

> **지원 버전**: Kubernetes v1.37, Amazon Linux 2023 (커널 6.1) 기준 예시\
> **마지막 업데이트**: 2026년 12월 25일

서버에 새 커널을 설치했습니다. 패키지 목록에는 새 커널이 보이는데 `uname -r`은 옛 버전을 답합니다. **설치가 실패한 걸까요?**

아닙니다. 두 명령이 **서로 다른 곳**을 보고 있습니다. 패키지 목록은 디스크에 있는 파일을, `uname -r`은 지금 메모리에서 도는 커널을 알려 줍니다. 커널은 부팅할 때 디스크에서 메모리로 올라가고, 그 뒤에 디스크의 파일을 바꿔도 메모리의 커널은 바뀌지 않습니다. 이 문서는 그 과정을 따라가며 서버와 Kubernetes 노드에서 둘을 구분하는 방법을 설명합니다.

## 먼저 알아둘 것

| 개념 | 이 문서에서 필요한 만큼 | 더 보기 |
|---|---|---|
| 커널 | 모든 프로그램의 요청을 처리하는 바탕 프로그램. 컴퓨터 한 대나 VM 한 대에서 하나가 돈다 | [cat으로 파일을 읽을 때 커널이 하는 일](./00-cat-system-calls.md) |
| 컨테이너 | 자기 커널 없이 호스트의 커널을 쓰는 격리된 프로세스 | [커널 공유 컨테이너](./04-containers-share-kernel.md) |
| inode | 파일의 이름과 별개인 파일 자체 | [ConfigMap 볼륨 갱신과 파일 참조의 원리](./05-configmap-volume-file-reference.md#_1-경로는-길-안내-inode는-파일) |

## 1. 부팅할 때 커널을 메모리로 읽는다

커널도 디스크에 있는 파일입니다. Amazon Linux 2023에서는 `/boot`에 버전마다 한 벌씩 있습니다.

| 파일 | 하는 일 |
|---|---|
| `/boot/vmlinuz-<버전>` | 커널 본체 |
| `/boot/initramfs-<버전>.img` | 진짜 디스크를 마운트하기 전까지 쓰는 임시 파일 시스템. 디스크 드라이버처럼 그때 필요한 것이 들어 있음 |
| `/lib/modules/<버전>/` | 필요할 때 커널에 끼워 넣는 모듈(드라이버 등) |

전원을 켜면 이 순서로 진행됩니다([bootup(7)](https://man7.org/linux/man-pages/man7/bootup.7.html), [boot(7)](https://man7.org/linux/man-pages/man7/boot.7.html)).

1. 펌웨어가 **부트로더**를 실행합니다. Amazon Linux 2023은 GRUB을 씁니다.
2. 부트로더가 커널 하나를 골라 **커널과 initramfs를 메모리로 읽고** 커널을 시작합니다.
3. 커널이 initramfs를 풀어 그 안의 `init`을 실행하고, 그 `init`이 진짜 루트 디스크를 찾아 마운트합니다.
4. 루트 디스크의 `systemd`로 넘어가 서비스를 켭니다.

2번이 끝나면 커널은 메모리에서 돕니다. 이후에 `/boot/vmlinuz-…`를 새로 놓거나 지워도 **이미 메모리에 올라온 커널에는 영향이 없습니다.**

`uname -r`은 `/boot`를 뒤지지 않습니다. 실행 중인 커널에게 이름을 묻는 시스템 콜 [uname(2)](https://man7.org/linux/man-pages/man2/uname.2.html)을 부르고, 커널은 만들 때 자기 안에 새겨 둔 버전을 답합니다.

## 2. 패키지 업데이트가 바꾸는 것과 바꾸지 않는 것

커널 패키지를 업데이트하면 디스크에서 이런 일이 일어납니다.

| | 업데이트가 하는 일 |
|---|---|
| 바꾸는 것 | 새 `vmlinuz`, `initramfs`, 모듈 디렉터리를 **추가**하고, 부팅 메뉴에 항목을 더함. 다음 부팅의 기본값도 바꿀 수 있음([3절](#_3-다음-부팅의-커널은-기본값이-정한다)) |
| 남겨 두는 것 | 지금 도는 옛 커널의 파일. 새 커널로 부팅이 안 될 때 돌아갈 곳이고, 실행 중인 커널이 나중에 모듈을 읽을 때도 필요함 |
| 건드리지 않는 것 | 메모리에서 도는 커널 |

아래는 [실습](../labs/kernel/06-installed-vs-running-kernel-lab.md)의 VM(Amazon Linux 2023, 커널 6.1, arm64)에서 업데이트한 직후의 출력입니다.

```text
installed: kernel-6.1.193-244.421.amzn2023.aarch64 kernel-6.1.193-244.422.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.422.amzn2023.aarch64
running:   6.1.193-244.421.amzn2023.aarch64
boot_id:   98da5df1-0b4c-4bcf-b47f-d6460119a8c4
```

네 줄이 서로 다른 질문에 답합니다. 디스크에 무엇이 있나, 다음에는 무엇으로 부팅하나, 지금은 무엇이 도나, 어느 부팅인가. 새 커널은 앞의 두 줄에만 보입니다.

## 3. 다음 부팅의 커널은 기본값이 정한다

디스크에 커널이 여러 개면 부트로더는 무엇을 고를까요? "가장 새것"이 아니라 **기본값으로 적힌 항목**입니다.

부팅할 수 있는 커널마다 `/boot/loader/entries/`에 작은 설정 파일이 하나씩 있습니다. 이 파일에는 어떤 커널과 initramfs를 읽을지 적혀 있습니다([Boot Loader Specification](https://uapi-group.org/specifications/specs/boot_loader_specification/)). 그중 하나가 기본값입니다. Amazon Linux 2023에서는 `grubby`로 봅니다.

```bash
sudo grubby --default-kernel
```

실습의 VM에서는 패키지 업데이트가 기본값도 새 커널로 바꿨습니다. 하지만 항상 그렇지는 않습니다. 커널을 설치할 때 도는 스크립트(`grub2-common` 2.06-61의 `20-grub.install`)를 보면, 기본값은 **새 커널이 지금의 기본값과 같은 계열일 때만** 옮겨집니다. `/etc/default/grub`의 `GRUB_UPDATE_DEFAULT_KERNEL`이 `true`가 아니면 같은 계열이어도 옮기지 않습니다.

| 상황 | 재부팅하면 뜨는 커널 |
|---|---|
| 6.1 계열 안에서 업데이트 | 새 커널. 전에 옛 커널을 기본값으로 골라 두었어도 새 커널로 바뀜 |
| 6.1에서 6.18처럼 계열을 바꿔 설치 | 옛 커널. `grubby --set-default`로 직접 바꿔야 함 ([AWS의 절차](https://docs.aws.amazon.com/linux/al2023/ug/kernel-update.html)) |
| 설치한 **뒤에** 누군가 기본값을 옛 커널로 돌려놓음 | 옛 커널. 실습 마지막 단계에서 직접 만들어 봄 |

배포판마다 도구와 기본 동작이 다릅니다.

## 4. 재부팅하면 바뀌는 것

재부팅은 1절의 과정을 처음부터 다시 합니다. 부트로더가 그때의 기본값을 읽어 메모리에 올리므로, 이때 비로소 실행 중인 커널이 바뀝니다.

재부팅했는지는 두 값으로 확인합니다.

- **`uname -r`**: 실행 중인 커널의 버전. 같은 커널로 다시 부팅하면 재부팅해도 그대로입니다.
- **`boot_id`**: `/proc/sys/kernel/random/boot_id`에 있는 무작위 값. [커널 문서](https://docs.kernel.org/admin-guide/sysctl/kernel.html#random)에 따르면 처음 읽을 때 만들어지고 그 뒤로는 바뀌지 않습니다. 메모리에만 있는 값이라 부팅할 때마다 새로 생깁니다.

둘을 함께 보면 상황이 갈립니다.

| `boot_id` | `uname -r` | 해석 |
|---|---|---|
| 그대로 | 그대로 | 재부팅하지 않음 |
| 바뀜 | 바뀜 | 다른 커널로 재부팅함 |
| 바뀜 | 그대로 | 재부팅은 했지만 같은 커널로 켜짐. 기본값을 확인 |

펌웨어와 부트로더를 거치지 않고 새 커널로 바로 넘어가는 `kexec`도 있습니다. 실행 중인 커널을 통째로 새것으로 바꾸고 처음부터 시작하므로([kexec(8)](https://man7.org/linux/man-pages/man8/kexec.8.html)), 돌던 프로그램이 이어지지 않는 점은 보통의 재부팅과 같습니다.

## 5. 라이브 패치는 함수만 바꾼다

재부팅하지 않고 급한 결함만 고치는 방법이 **라이브 패치**입니다. 커널을 바꾸는 것이 아니라, 도는 커널에 고친 함수를 담은 모듈을 끼워 넣습니다.

원리는 길 안내 표지판과 비슷합니다. 고칠 함수가 불리면 입구에 걸어 둔 갈고리(ftrace)가 호출을 **새 함수로 돌립니다.** 옛 함수의 코드는 메모리에 그대로 있습니다. 작업(task)마다 안전한 시점을 골라 하나씩 새 함수로 넘어가게 합니다([Livepatch 문서](https://docs.kernel.org/livepatch/livepatch.html)).

그래서 `uname -r`은 바뀌지 않습니다. 버전은 커널을 만들 때 정해진 값이고, 라이브 패치는 함수 몇 개의 길만 바꿨기 때문입니다. AWS 문서도 라이브 패치를 적용해도 [커널 버전은 갱신되지 않고 재부팅해야 새 버전이 된다](https://docs.aws.amazon.com/linux/al2023/ug/live-patching.html)고 설명합니다. 대신 `kpatch list`나 `/sys/kernel/livepatch/`에서 걸려 있는 패치를 봅니다.

[블로그의 실측](https://blog.atomai.click/running-kernel-after-patch/#livepatch)에서도 그랬습니다. EC2 서버 5대(Amazon Linux 2023.12.20261029, 서울 리전, 2026년 12월 24일)에 라이브 패치를 걸자 `kpatch list`에는 `[enabled]`인 모듈 두 개가 보였고 `uname -r`은 `6.1.189-236.399`로 그대로였습니다([원자료](https://github.com/Atom-oh/tech-blog/tree/089fbef/assets/data/running-kernel-after-patch/measured), `c2-1`~`c2-5`).

한계도 원리에서 나옵니다.

- **적용된 상태는 메모리에만 있습니다.** 패치 모듈 파일은 디스크에 남지만 고쳐진 함수는 재부팅하면 사라지므로, 부팅할 때 다시 걸거나 수정이 들어간 새 커널로 부팅해야 합니다.
- **추적할 수 있는 함수만** 바꿀 수 있습니다. 모든 결함을 라이브 패치로 고칠 수는 없습니다.
- 패치마다 고치는 결함이 다릅니다. 무언가 걸려 있다는 사실이 **내가 걱정하는 결함**이 고쳐졌다는 뜻은 아닙니다.

## 한눈에 보기

색이 다른 부분이 그 단계에서 바뀐 것입니다. 라이브 패치는 업데이트 전의 상태에서 적용한 경우입니다.

![네 단계에서 디스크와 메모리의 상태. 업데이트 전에는 디스크에 커널 A, 메모리에 커널 A가 있다. 업데이트 뒤에는 디스크에 커널 B가 추가되고 다음 부팅의 기본값이 B가 되지만 메모리는 커널 A, boot_id 1 그대로다. 재부팅 뒤에는 디스크는 그대로이고 메모리가 커널 B, boot_id 2로 바뀐다. 업데이트 전 상태에서 라이브 패치를 하면 디스크에 패치 모듈이 추가되고 메모리의 커널 A에서 함수 하나만 새것으로 바뀌며 uname -r은 A, boot_id는 1 그대로다.](../.gitbook/assets/ko-kernel-06-installed-vs-running-kernel-0.svg)

## 6. 일반 프로그램도 비슷하지만 똑같지는 않다

웹 서버의 패키지를 업데이트해도 다시 시작하기 전까지는 옛 버전이 돕니다. 패키지 관리자는 보통 새 파일을 따로 만든 뒤 이름을 바꿔 교체합니다. 실행 중인 프로세스는 **옛 inode**를 붙잡고 있으므로 옛 내용으로 계속 돌고, `/proc/<PID>/exe`에는 [`(deleted)`가 붙습니다](https://man7.org/linux/man-pages/man5/proc_pid_exe.5.html).

"디스크를 바꿔도 실행 중인 것은 그대로"라는 결과는 커널과 같습니다. 하지만 이유가 다릅니다.

| | 일반 프로그램 | 커널 |
|---|---|---|
| 디스크 파일과의 관계 | 파일을 메모리에 **매핑**함. 실행하다가 아직 읽지 않은 부분이 필요하면 그때 파일에서 읽음 | 부트로더가 부팅 때 **한 번 읽음**. 그 뒤 `vmlinuz`를 다시 보지 않음 |
| 옛 파일의 이름을 지우면 | 프로세스가 inode를 붙잡아 내용이 남음 | 커널은 파일을 붙잡지 않음. 메모리에 사본이 있을 뿐 |
| 새것으로 바꾸려면 | 그 프로그램만 다시 시작 | 재부팅. 모든 프로그램이 커널 위에서 돌고 있음 |

비유가 통하지 않는 곳이 두 군데 더 있습니다. 파일을 교체하지 않고 **제자리에서 덮어쓰면** inode가 같으므로 프로그램 쪽의 설명은 성립하지 않습니다. 실행 중인 파일을 이렇게 쓰려고 하면 Linux는 보통 `Text file busy` 오류로 막습니다([open(2)](https://man7.org/linux/man-pages/man2/open.2.html)의 `ETXTBSY`). 커널도 본체만 한 번 읽을 뿐이고, 모듈은 돌다가 필요할 때 `/lib/modules/<버전>/`에서 읽습니다. 옛 커널의 모듈을 바로 지우면 안 되는 이유입니다.

## 7. 컨테이너와 Pod는 노드의 실행 중인 커널을 쓴다

컨테이너 이미지에는 라이브러리와 프로그램이 들어 있고, 커널을 부팅하는 과정이 없습니다. 컨테이너를 시작하는 일은 노드에서 **프로세스를 시작하는 일**이지 1절의 부팅이 아닙니다. 그래서 컨테이너 안의 `uname -r`은 노드의 커널이 답합니다. 이미지에 `vmlinuz` 파일을 넣어도 아무도 부팅하지 않습니다. 네임스페이스가 나누는 것과 나누지 않는 것은 [커널 공유 컨테이너](./04-containers-share-kernel.md)에서 실측했습니다.

여기서 두 가지가 따라 나옵니다.

- **이미지를 새로 배포해도 노드의 커널은 그대로입니다.** 바꾸려면 노드를 재부팅하거나 교체해야 합니다.
- **같은 노드의 Pod는 모두 같은 커널을 씁니다.** 다른 노드로 옮겨 간 Pod는 그 노드의 커널을 씁니다.

예외도 있습니다. [gVisor](https://gvisor.dev/docs/)나 [Kata Containers](https://katacontainers.io/)처럼 샌드박스나 VM을 쓰는 런타임에서는 Pod가 노드와 다른 커널을 봅니다. macOS와 Windows의 Docker Desktop은 [Linux VM 안에서](https://docs.docker.com/desktop/features/vmm/) 컨테이너를 돌리므로, 컨테이너가 보는 커널은 그 VM의 커널입니다.

### 노드의 kernelVersion이 뜻하는 것

노드에 들어가지 않고도 실행 중인 커널을 볼 수 있습니다.

```bash
kubectl get nodes -o custom-columns='NAME:.metadata.name,KERNEL:.status.nodeInfo.kernelVersion,BOOT_ID:.status.nodeInfo.bootID,OS_IMAGE:.status.nodeInfo.osImage'
```

`kubectl explain node.status.nodeInfo`(v1.37)는 세 필드를 이렇게 설명합니다.

| 필드 | 뜻 | 알 수 없는 것 |
|---|---|---|
| `kernelVersion` | 노드가 `uname -r`로 얻어 보고한 버전. **실행 중인 커널** | 디스크에 새 커널이 설치되어 재부팅을 기다리는지, 라이브 패치가 걸려 있는지 |
| `bootID` | 노드가 보고한 부팅 ID | |
| `osImage` | `/etc/os-release`의 배포판 이름 | 커널. 디스크의 파일에서 온 이름이라 실행 중인 커널의 근거가 되지 않음 |

노드가 여러 대면 줄마다 다를 수 있습니다. 한 노드의 Pod에서 본 `uname -r`로 클러스터 전체를 판단하지 마세요.

## 무엇을 보면 되나

| 궁금한 것 | 보는 곳 | 답하는 쪽 |
|---|---|---|
| 디스크에 설치된 커널 | `rpm -q kernel` (패키지 이름은 배포판과 커널 계열마다 다름. AL2023의 6.18 계열은 `kernel6.18`), `ls /boot` | 디스크 |
| 다음 부팅에 쓸 커널 | `sudo grubby --default-kernel` | 디스크의 부트 설정 |
| 실행 중인 커널 | `uname -r`, 노드의 `kernelVersion` | 메모리 |
| 어느 부팅인가 | `/proc/sys/kernel/random/boot_id`, 노드의 `bootID` | 메모리 |
| 걸려 있는 라이브 패치 | `kpatch list`, `/sys/kernel/livepatch/` | 메모리 |

앞의 두 줄은 노드 안에서 확인해야 합니다. 컨테이너 안에서 `rpm -q kernel`을 실행하면 노드가 아니라 **이미지**의 패키지 목록을 봅니다.

여기까지는 "무엇이 돌고 있나"입니다. 그 커널이 **보안 수정을 담고 있는지**는 다른 질문입니다. 버전 숫자를 비교할 때의 함정, 저장소 버전 고정, 판정 스크립트, 재부팅 순서는 [보안 패치 뒤에도 그대로인 실행 중 커널](https://blog.atomai.click/running-kernel-after-patch/)에 있습니다. 노드의 커널 버전을 고르고 바꿀 때 점검할 것은 [EKS 노드 커널 튜닝](./03-eks-node-tuning.md#커널-버전-al2023의-6-1-→-6-18-전환)을 보세요.

## 확인 질문

노드에서 새 커널을 설치하고 재부팅했습니다. `boot_id`는 바뀌었는데 `uname -r`은 옛 버전입니다. 무엇을 먼저 볼까요?

<details>
<summary>정답 보기</summary>

다음 부팅의 기본값입니다. `boot_id`가 바뀌었으니 재부팅은 했습니다. 그런데 옛 커널로 켜졌다면 부트로더가 옛 커널을 골랐다는 뜻입니다. `sudo grubby --default-kernel`로 확인합니다. 기본값이 새 커널인데도 이렇다면, 새 커널로 부팅하지 못해 옛 커널로 돌아왔을 가능성도 살펴봅니다.

</details>

## 직접 해 보기

- [설치된 커널과 실행 중인 커널 구분 실습](../labs/kernel/06-installed-vs-running-kernel-lab.md): 프로그램 파일 교체, 컨테이너와 Pod의 커널, 버려도 되는 VM의 커널 업데이트를 차례로 해 봅니다.
- [퀴즈로 출력 해석하기](../quizzes/kernel/06-installed-vs-running-kernel-quiz.md)

## 참고 자료

- Linux 커널 문서: [Livepatch](https://docs.kernel.org/livepatch/livepatch.html) · [ramfs, rootfs and initramfs](https://docs.kernel.org/filesystems/ramfs-rootfs-initramfs.html) · [/proc/sys/kernel](https://docs.kernel.org/admin-guide/sysctl/kernel.html)
- Linux man-pages: [bootup(7)](https://man7.org/linux/man-pages/man7/bootup.7.html) · [boot(7)](https://man7.org/linux/man-pages/man7/boot.7.html) · [uname(2)](https://man7.org/linux/man-pages/man2/uname.2.html) · [proc_pid_exe(5)](https://man7.org/linux/man-pages/man5/proc_pid_exe.5.html) · [kexec(8)](https://man7.org/linux/man-pages/man8/kexec.8.html)
- [Boot Loader Specification](https://uapi-group.org/specifications/specs/boot_loader_specification/)
- AWS: [AL2023의 커널 업데이트](https://docs.aws.amazon.com/linux/al2023/ug/kernel-update.html) · [AL2023의 커널 라이브 패치](https://docs.aws.amazon.com/linux/al2023/ug/live-patching.html)
- [Kubernetes 공식 문서 · Node Status](https://kubernetes.io/docs/reference/node/node-status/#info)
- 측정과 운영 판단: [보안 패치 뒤에도 그대로인 실행 중 커널](https://blog.atomai.click/running-kernel-after-patch/)
