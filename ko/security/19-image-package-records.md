# 컨테이너 이미지 속 패키지 목록의 원리

> **지원 버전**: Kubernetes v1.37, containerd 2.3, Syft 1.58.0 기준 예시\
> **마지막 업데이트**: 2026년 12월 26일

어떤 패키지에 문제가 생겼다는 소식을 들었습니다. 레지스트리에서 `app:1.0`을 검사했더니 그 패키지가 없습니다. **그러면 `app:1.0`으로 떠 있는 Pod도 안전할까요?**

아직 모릅니다. 태그는 다른 이미지로 옮겨 붙일 수 있는 이름표라서, 방금 검사한 이미지와 Pod가 돌리는 이미지가 다를 수 있습니다. 게다가 검사 도구의 목록은 대개 이미지 안에 남은 **기록**을 읽은 것이라, 기록이 없으면 있는 것도 빠집니다. 이 문서는 목록이 어디에서 나오는지 따라간 다음, 그 목록을 실행 중인 Pod와 정확히 잇는 방법을 설명합니다.

## 먼저 알아둘 것

| 개념 | 이 문서에서 필요한 만큼 | 더 보기 |
|---|---|---|
| 이미지, 레지스트리, 태그 | 이미지는 파일과 설정의 묶음, 레지스트리는 보관소, 태그는 사람이 읽는 이름표 | [컨테이너 기술](../basics/03-container-technology.md#컨테이너-이미지) |
| SBOM | 소프트웨어에 든 구성 요소의 목록 | [이미지 보안의 SBOM과 attestation](./07-image-security.md#sbom과-attestation) |
| 패키지 관리자 | 프로그램을 설치하고 무엇을 설치했는지 적어 두는 도구. Debian의 `dpkg`, Alpine의 `apk` 등 | 아래 2절 |

## 한눈에 보기

태그 `app:1.0`이 이미지 A에서 B로 옮겨 간 뒤의 모습입니다. 두 Pod에는 같은 태그가 적혀 있지만 실행하는 이미지는 다릅니다.

![태그 app:1.0은 전에 이미지 A를, 지금은 이미지 B를 가리킨다. 이미지 A의 레이어 2에는 lab-tool과 그 dpkg 기록이 있고, 이미지 B의 레이어 2에는 메모 파일만 있다. SBOM 도구가 기록을 읽어 만든 목록은 다이제스트 A에는 lab-tool 1.0-1이 있고 다이제스트 B에는 없다. Pod old와 new는 모두 image가 app:1.0이지만 imageID는 old가 A, new가 B다. 목록과 Pod는 다이제스트가 같은 것끼리 이어진다.](../.gitbook/assets/ko-security-19-image-package-records-0.svg)

## 1. 이미지는 레이어와 설정이다

이미지는 한 덩어리 파일이 아닙니다. [OCI 이미지 규격](https://github.com/opencontainers/image-spec/blob/main/manifest.md)에서 플랫폼 하나의 이미지는 세 가지로 이루어집니다.

| 부분 | 들어 있는 것 |
|---|---|
| **레이어** | 파일의 추가, 변경, 삭제를 담은 압축 묶음. 아래에서 위로 순서대로 겹치면 컨테이너가 보는 파일 시스템이 됨 |
| **설정**(config) | 실행할 명령, 환경 변수, CPU 아키텍처 등을 적은 JSON |
| **매니페스트**(manifest) | 위 둘의 다이제스트를 적은 JSON. "이 이미지는 이 설정과 이 레이어들이다" |

이미지에 "패키지 목록"이라는 칸은 따로 없습니다. 그렇다면 도구가 보여 주는 목록은 어디에서 올까요?

## 2. 패키지 기록도 레이어 안의 파일이다

패키지 관리자는 설치할 때 프로그램 파일을 놓고, **무엇을 설치했는지도 파일에 적습니다.** 나중에 업데이트하거나 지우려면 알아야 하기 때문입니다.

| 배포판 | 기록 파일 |
|---|---|
| Debian, Ubuntu | [`/var/lib/dpkg/status`](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html#FILES) |
| Alpine | [`/lib/apk/db/installed`](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk.8.scd) |
| Amazon Linux, RHEL | [`/var/lib/rpm` 등](https://github.com/anchore/syft/blob/v1.58.0/syft/pkg/rpm.go)의 데이터베이스 파일. 위치와 형식은 버전마다 다르고, 글이 아니라서 `rpm -qa`로 읽음 |

이미지를 만들 때 `RUN dpkg -i …`나 `RUN apt-get install …`을 실행하면 프로그램과 함께 바뀐 기록 파일도 그 레이어에 담깁니다. [실습](../labs/security/19-image-package-records-lab.md)에서 만든 이미지의 맨 위 레이어를 풀어 보면 이렇습니다.

```text
usr/bin/lab-tool
var/lib/dpkg/info/lab-tool.list
var/lib/dpkg/info/lab-tool.md5sums
var/lib/dpkg/status
```

`status`를 열면 사람이 읽을 수 있는 글이 나옵니다.

```text
Package: lab-tool
Status: install ok installed
Maintainer: lab <lab@example.invalid>
Architecture: all
Version: 1.0-1
```

기록이 보통 파일이라는 사실에서 두 가지가 따라 나옵니다. **이미지를 실행하지 않아도** 목록을 읽을 수 있고, 보통 파일처럼 **빠지거나 지워질 수도** 있습니다.

## 3. SBOM 도구는 기록을 찾아 읽는다

[Syft](https://github.com/anchore/syft) 같은 도구는 레이어를 겹쳐 최종 파일 시스템을 만든 뒤, 약속된 자리의 기록 파일을 찾아 읽습니다. Syft에서는 기록의 종류마다 담당하는 부분을 **cataloger**라고 부릅니다. 예를 들어 `dpkg-db-cataloger`는 [`lib/dpkg/status`로 끝나는 경로](https://github.com/anchore/syft/blob/v1.58.0/syft/pkg/cataloger/debian/cataloger.go)를, `apk-db-cataloger`는 `lib/apk/db/installed`를 찾습니다.

실습 이미지의 결과에서 필요한 칸만 추렸습니다. `record`는 Syft의 `locations[0].path`를 옮긴 것입니다. `foundBy`와 `record`가 **무엇을 근거로 있다고 하는지** 알려 줍니다.

```json
{
  "name": "lab-tool",
  "version": "1.0-1",
  "foundBy": "dpkg-db-cataloger",
  "purl": "pkg:deb/debian/lab-tool@1.0-1?arch=all&distro=debian-13.8",
  "record": "/var/lib/dpkg/status"
}
```

결과를 다른 도구에 넘길 때는 [SPDX](https://spdx.github.io/spdx-spec/v2.3/)나 [CycloneDX](https://cyclonedx.org/specification/overview/) 같은 표준 형식으로 적습니다. 형식은 **적는 방법**의 약속입니다. SPDX로 적었다고 빠진 패키지가 채워지지는 않습니다.

## 4. 기록이 없으면 목록에서 빠질 수 있다

같은 프로그램 `lab-tool`을 세 가지 방법으로 담아 Syft로 읽었습니다. 세 컨테이너 모두에서 `lab-tool`은 잘 실행됩니다.

| 이미지 | 담은 방법 | 목록의 패키지 수 | `lab-tool` |
|---|---|---|---|
| `app` | 패키지로 설치 | 79 | 있음 |
| `copied` | 파일만 `COPY` | 78 | **빠짐** |
| `erased` | 패키지로 설치한 뒤 `/var/lib/dpkg/status`를 삭제 | 7 | **빠짐** |

*실습 환경(Debian 13 기반, Linux arm64, Syft 1.58.0)의 결과입니다. 두 번 실행했고 수는 같았습니다.*

**`copied`가 더 위험합니다.** 나머지 78개가 멀쩡히 나오므로 목록만 봐서는 이상을 알 수 없습니다. 내려받은 바이너리를 복사하거나 `curl`로 받아 설치하는 이미지가 이 경우에 들어갑니다.

`erased`가 0개가 아니라 7개인 이유는 Syft가 다른 단서도 보기 때문입니다. 유명한 프로그램 몇 가지는 [파일 내용의 무늬로 알아보고](https://oss.anchore.com/docs/capabilities/binary/), 실행 파일 안에 패키지 이름을 적어 둔 메모([ELF 패키지 노트](https://uapi-group.org/specifications/specs/package_metadata_for_executable_files/))가 있으면 그것도 읽습니다. Go 바이너리나 npm, pip 패키지처럼 자기 기록을 따로 가진 것도 있습니다. 그래서 "기록이 없으면 무조건 빠진다"가 아니라 **"도구가 아는 단서가 하나도 없으면 빠진다"**가 정확합니다. 직접 만든 셸 스크립트인 `lab-tool`에는 그런 단서가 없습니다.

::: tip 지운 파일은 아래 레이어에 남아 있다
레이어는 겹치기만 할 뿐 아래 레이어를 고치지 않습니다. 위 레이어에서 파일을 지우면 `.wh.status`처럼 [가림 표시(whiteout)](https://github.com/opencontainers/image-spec/blob/main/layer.md#whiteouts)가 생깁니다. Syft는 기본으로 최종 모습(`squashed`)만 보지만, `--scope all-layers`로 모든 레이어를 보면 `erased`에서도 79개와 `lab-tool`이 다시 나왔습니다. 대신 이 방법은 이미 지워서 실행할 수 없는 것까지 보여 줍니다. 여러 단계 빌드로 결과물만 복사하면 이전 레이어 자체가 없으므로 이 방법도 통하지 않습니다.
:::

### 목록에 없다 ≠ 이미지에 없다

그래서 답을 셋으로 나누는 편이 안전합니다.

- **있음**: 목록에 나왔습니다.
- **목록에 없음**: 패키지 기록을 읽었고 거기에는 없습니다. 패키지로 설치하지 않은 파일은 여전히 모릅니다.
- **확인 불가**: 이미지를 읽지 못했거나 패키지 기록이 아예 없습니다. "없음"으로 적으면 안 됩니다.

### 목록은 이미지를 만든 순간까지만 안다

컨테이너가 뜬 뒤 그 안에서 설치한 것은 [컨테이너의 쓰기 레이어](../basics/03-container-technology.md#overlayfs를-통한-레이어-관리)에 들어갑니다. 이미지는 바뀌지 않으므로 다이제스트도, 이미지로 만든 목록도 그대로입니다. 실습에서 실행 중인 Pod에 패키지를 설치하자 컨테이너 안의 `dpkg-query`는 `installed`라고 답했지만, 같은 imageID의 목록에는 끝까지 나오지 않았습니다. 실행 중에 생기는 변화는 [런타임 보안](./08-runtime-security.md) 도구로 봐야 합니다.

## 5. 태그는 움직이고 다이제스트는 내용이 정한다

레지스트리에서 **태그**는 매니페스트를 가리키는 [이름표](https://github.com/opencontainers/distribution-spec/blob/main/spec.md#definitions)입니다. 같은 태그로 새 이미지를 올리면 이름표가 옮겨 갑니다. 옛 이미지가 바로 사라지는 것은 아니고, 이름표만 잃습니다.

**다이제스트**는 다릅니다. 매니페스트의 바이트를 [해시 함수에 넣어 나온 값](https://github.com/opencontainers/image-spec/blob/main/descriptor.md#digests)입니다. 누가 정해 주는 이름이 아니라 계산 결과입니다. 매니페스트에는 설정과 레이어의 다이제스트가 적혀 있으므로, 레이어 속 파일이 하나라도 바뀌면 레이어의 다이제스트가 바뀌고, 매니페스트의 내용이 바뀌고, 이미지의 다이제스트도 바뀝니다.

```text
파일 변경 → 레이어의 다이제스트 변경 → 매니페스트의 내용 변경 → 이미지의 다이제스트 변경
```

실습에서는 레지스트리에서 매니페스트를 받아 `sha256sum`에 넣어 봅니다. Pod의 imageID에 적힌 값과 똑같은 값이 나옵니다.

레지스트리가 [태그 변경을 막도록](../container-registry/04-best-practices.md) 설정할 수도 있습니다. 하지만 태그는 레지스트리의 설정에 기대고, 다이제스트는 내용 자체에 기댑니다.

## 6. Pod의 image와 imageID

Pod에는 이미지를 적는 자리가 여러 곳 있습니다.

| 필드 | 뜻 |
|---|---|
| `spec.containers[].image` | **요청**. "이 이름의 이미지로 띄워 달라" |
| `status.containerStatuses[].image` | 실행 중인 이미지의 이름. 런타임이 풀어 쓴 이름이라 요청과 [다를 수 있음](https://pkg.go.dev/k8s.io/api/core/v1#ContainerStatus) |
| `status.containerStatuses[].imageID` | **결과**. 런타임이 실제로 쓴 이미지의 ID |

실습에서 `app:1.0`을 올려 `old`를 띄우고, 같은 태그로 다른 이미지를 올린 뒤 Pod 두 개를 더 띄웠습니다.

```text
POD      PULL           IMAGE                    IMAGE_ID (줄여 씀)
old      IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d…
cached   IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d…
new      Always         localhost:5050/app:1.0   localhost:5050/app@sha256:00f50f…
```

`IMAGE`만 보면 셋이 같습니다. 그런데 `cached`는 태그가 **옮겨 간 뒤에** 떴는데도 옛 이미지입니다. `:latest`가 아닌 태그의 [기본 정책은 `IfNotPresent`](https://kubernetes.io/docs/concepts/containers/images/#imagepullpolicy-defaulting)라서, 노드에 같은 이름의 이미지가 있으면 다시 받지 않기 때문입니다. 노드마다 받아 둔 때가 다르면 같은 Deployment의 Pod끼리도 갈릴 수 있습니다.

태그로 검사하면 지금 레지스트리의 이미지를 봅니다. `old`와 `cached`에 `lab-tool`이 있다는 사실은 imageID로 찾아야 나옵니다. [블로그의 실측](https://blog.atomai.click/backdoored-package-locator/#images)에서도 그랬습니다. EKS 1.37(arm64 노드 2대, 서울 리전, 2026년 12월 26일, Syft 1.58.0)에서 태그가 옮겨 간 이미지 하나를 태그로 찾으면 놓쳤고, Pod의 imageID로는 5번 모두 찾았습니다.

### 이미지의 ID라고 부르는 값이 여럿이다

도구마다 "image ID"가 다른 것을 가리킵니다. [OCI 규격도](https://github.com/opencontainers/image-spec/blob/main/config.md#imageid) 구현마다 달라졌다며 더는 이 값을 정의하지 않습니다.

| 어디에서 본 값 | 이 문서의 환경에서 가리킨 것 |
|---|---|
| Pod의 `imageID` | `저장소@다이제스트`. 레지스트리에 요청한 매니페스트나 인덱스 |
| `crictl images`의 `IMAGE ID`, Syft JSON의 `source.metadata.imageID` | **설정**의 다이제스트 |
| Syft JSON의 `source.metadata.manifestDigest` | 실제로 읽은 플랫폼의 매니페스트 |

Pod의 `imageID`와 맞춰 볼 값은 설정의 다이제스트가 아닙니다. imageID의 모양은 런타임이 정하므로 다른 환경에서는 다를 수 있습니다. 예를 들어 레지스트리를 거치지 않고 `kind load`로 넣은 이미지는 `docker.io/library/import-2026-12-26@sha256:…`처럼 나왔습니다(중간의 날짜는 넣은 날). 이 이름은 어느 레지스트리에도 없어서 그대로는 검사할 수 없습니다. 실습에서 로컬 레지스트리를 쓰는 이유입니다.

### 여러 아키텍처 이미지는 다이제스트가 두 겹이다

amd64와 arm64를 함께 지원하는 이미지의 태그는 매니페스트가 아니라 [**인덱스**](https://github.com/opencontainers/image-spec/blob/main/image-index.md)를 가리킵니다. 인덱스는 "amd64는 이 매니페스트, arm64는 저 매니페스트"라고 적은 목록이고, 인덱스에도 자기 다이제스트가 있습니다.

```text
alpine:3.24.1 → 인덱스 sha256:28bd5f…        ← Pod의 imageID
                 ├─ amd64 매니페스트 sha256:79ff19…
                 └─ arm64 매니페스트 sha256:e7a1a9…   ← Syft가 실제로 읽은 이미지
```

arm64 노드의 Pod인데도 imageID에는 인덱스의 다이제스트가 나왔습니다. SBOM에 매니페스트의 다이제스트만 적어 두었다면 두 값이 달라 **"맞는 목록 없음"**이 됩니다. 반대로 인덱스의 다이제스트만으로는 어느 아키텍처의 목록인지 알 수 없습니다. 목록을 저장할 때 **요청한 다이제스트와 실제로 읽은 다이제스트, 아키텍처를 함께** 적어 두세요.

## 7. 목록과 실행 중인 Pod를 잇는다

이제 두 조각을 이을 수 있습니다. 이어 주는 열쇠는 **다이제스트**입니다.

1. **Pod에서 imageID를 모읍니다.** 네임스페이스를 모두 봐야 하므로 `kubectl get pods -A`를 씁니다. 본 컨테이너만 보지 말고 `initContainerStatuses`와 `ephemeralContainerStatuses`도 봅니다.
2. **imageID와 노드 아키텍처의 조합마다 목록을 준비합니다.** imageID가 인덱스라면 노드의 CPU에 따라 실행하는 이미지가 다릅니다. Syft에는 `--platform linux/arm64`처럼 **Pod가 있는 노드의** 아키텍처를 알려 줍니다. 빌드할 때 저장해 둔 SBOM이 있으면 쓰고, 없으면 그 다이제스트를 지금 검사합니다.
3. **패키지 이름으로 찾아 Pod에 답을 붙입니다.** 이름은 정확히 같은지 비교하고, 읽지 못한 것은 "확인 불가"로 남깁니다.

[실습의 마지막 표](../labs/security/19-image-package-records-lab.md#단계-7-목록과-pod를-잇기)가 이 과정의 결과입니다.

| 빠지기 쉬운 곳 | 이유 |
|---|---|
| 태그가 없는 이미지 | 이름표를 빼앗긴 옛 이미지가 지금 실행 중일 수 있음 |
| 레지스트리에서 이미 지운 이미지 | Pod는 노드에 받아 둔 사본으로 계속 돌 수 있음. 저장해 둔 SBOM이 없으면 "확인 불가" |
| [이미지 볼륨](https://kubernetes.io/docs/tasks/configure-pod-container/image-volumes/)으로 붙인 이미지 | 컨테이너의 imageID에는 나오지 않음. 다이제스트를 볼륨 상태에 적는 기능(`ImageVolumeWithDigest`)은 v1.37에서 [alpha이고 기본으로 꺼져 있음](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/features/kube_features.go). 보통은 `spec.volumes[].image.reference`의 요청만 보이므로, 거기에 태그가 있으면 "확인 불가" |
| 노드에 설치된 패키지 | Pod의 이미지가 아니라 노드의 파일. [노드에서 따로](../kernel/06-installed-vs-running-kernel.md#무엇을-보면-되나) 확인 |

여기까지는 "어느 Pod에 **들어 있나**"의 답입니다. 그 프로그램이 실제로 실행됐는지, 악용됐는지는 패키지 목록으로 알 수 없습니다. 찾은 다음의 절차는 [침해 의심 시 대응 절차](./13-defense-in-depth-incident-response.md#_6-침해-의심-시-대응-절차)를 따르세요.

## 8. 버전 하나만 보고 안전하다고 판단하지 않는다

찾은 패키지의 버전이 "수정됐다는 버전"보다 낮으면 위험하고, 높으면 안전할까요? 배포판 패키지에서는 그렇지 않을 수 있습니다.

배포판은 새 버전으로 올리는 대신 **쓰던 버전에 수정만 옮겨 담는** 일이 많습니다. Debian은 안정판이 되도록 적게 바뀌게 하려고 [이렇게 한다고 설명합니다](https://www.debian.org/security/faq#version). 그래서 원본 프로젝트의 수정 버전보다 숫자가 낮아도 이미 고친 패키지일 수 있습니다.

블로그가 다룬 `anacron` 패키지의 백도어([CVE-2026-159651](https://security-tracker.debian.org/tracker/CVE-2026-159651))가 그런 예입니다. Debian sid는 `2.3-53.1`에서 고쳤고 Ubuntu 26.10은 [`2.3-50ubuntu1.1`](https://ubuntu.com/security/notices/USN-9926-1)에서 고쳤습니다. `dpkg --compare-versions`로 비교하면 Ubuntu의 수정판이 더 낮습니다. "`2.3-53.1`보다 낮으면 위험"이라는 규칙 하나로는 이미 고친 Ubuntu를 잘못 짚습니다. 반대로 숫자가 높아도 다른 결함이 있을 수 있습니다.

- **그 배포판의 보안 공지**에 적힌 수정 버전과 비교합니다. SBOM의 purl에 있는 `distro=debian-13.8`이 어느 공지를 볼지 알려 주는 단서입니다.
- 글자 순서로 비교하지 말고 `dpkg --compare-versions` 같은 **패키지 관리자의 규칙**을 씁니다.

## 무엇을 보면 되나

| 궁금한 것 | 보는 곳 | 알 수 없는 것 |
|---|---|---|
| 이 태그가 지금 가리키는 이미지 | 레지스트리의 태그 | Pod가 실제로 돌리는 이미지 |
| 이 Pod가 돌리는 이미지 | `status`의 `imageID` | 그 안에 든 패키지 |
| 이미지에 기록된 패키지 | 그 다이제스트의 SBOM | 기록 없이 복사한 파일, 실행 뒤의 변화 |
| 지금 컨테이너 안에 설치된 패키지 | 컨테이너 안의 `dpkg-query`, `apk info`, `rpm -q` | 기록 없이 복사한 파일. 셸이나 이 도구가 없는 이미지에서는 실행 불가 |

서버와 컨테이너를 합쳐 AWS에서 찾는 다섯 가지 방법의 속도와 빈틈, 바로 쓸 명령은 [백도어 패키지가 설치된 서버와 컨테이너의 위치](https://blog.atomai.click/backdoored-package-locator/)에서 다룹니다. SBOM을 서명해 이미지와 함께 보관하는 방법은 [이미지 보안](./07-image-security.md#sbom과-attestation)에 있습니다.

## 확인 질문

레지스트리의 모든 태그를 검사했고 문제의 패키지는 나오지 않았습니다. 실행 중인 Pod에도 없다고 말할 수 있을까요?

<details>
<summary>정답 보기</summary>

아직 말할 수 없습니다. Pod는 태그를 잃은 옛 이미지나 다른 레지스트리의 이미지로 돌고 있을 수 있습니다. Pod의 `imageID`를 모아 그 다이제스트의 목록을 봐야 합니다. 거기에도 없다면 "목록에 없음"까지 말할 수 있습니다. 패키지로 설치하지 않은 파일과 실행 뒤에 설치한 것은 이 방법으로 알 수 없습니다.

</details>

## 직접 해 보기

- [이미지 속 패키지 목록과 Pod 잇기 실습](../labs/security/19-image-package-records-lab.md): 로컬 kind에서 기록을 지우고, 태그를 옮기고, imageID로 찾아 봅니다.
- [퀴즈로 출력 해석하기](../quizzes/security/19-image-package-records-quiz.md)

## 참고 자료

- OCI 이미지 규격: [매니페스트](https://github.com/opencontainers/image-spec/blob/main/manifest.md) · [인덱스](https://github.com/opencontainers/image-spec/blob/main/image-index.md) · [레이어](https://github.com/opencontainers/image-spec/blob/main/layer.md) · [설정](https://github.com/opencontainers/image-spec/blob/main/config.md) · [다이제스트](https://github.com/opencontainers/image-spec/blob/main/descriptor.md#digests)
- [OCI 배포 규격](https://github.com/opencontainers/distribution-spec/blob/main/spec.md)
- Kubernetes: [이미지](https://kubernetes.io/docs/concepts/containers/images/) · [ContainerStatus API](https://pkg.go.dev/k8s.io/api/core/v1#ContainerStatus)
- 패키지 기록: [dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html) · [apk(8)](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk.8.scd) · [apk 패키지 필드](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk-package.5.scd)
- SBOM: [Syft의 cataloger](https://oss.anchore.com/docs/guides/sbom/catalogers/) · [Syft의 바이너리 분석](https://oss.anchore.com/docs/capabilities/binary/) · [SPDX 2.3](https://spdx.github.io/spdx-spec/v2.3/) · [CycloneDX](https://cyclonedx.org/specification/overview/)
- [Debian 보안 FAQ](https://www.debian.org/security/faq)
- 측정과 명령: [백도어 패키지가 설치된 서버와 컨테이너의 위치](https://blog.atomai.click/backdoored-package-locator/)
