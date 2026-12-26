# 컨테이너 이미지 속 패키지 목록의 원리 퀴즈

출력과 상태를 보고 무엇을 말할 수 있고 무엇을 말할 수 없는지 판단하는 연습입니다. 다이제스트는 `sha256:A…`처럼 줄여 썼습니다. 같은 글자는 같은 값입니다.

1. 문제가 된 패키지 `libdemo`를 찾고 있습니다. 결과가 다음과 같습니다. 옳은 판단은 무엇일까요?

   ```text
   $ syft registry:registry.example.com/shop/api:2.4 | grep libdemo
   (출력 없음)

   $ kubectl get pods -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
   POD     IMAGE                              IMAGE_ID
   api-1   registry.example.com/shop/api:2.4  registry.example.com/shop/api@sha256:A…
   api-2   registry.example.com/shop/api:2.4  registry.example.com/shop/api@sha256:B…
   ```

   - A) 두 Pod 모두 `2.4`이고 `2.4`에 `libdemo`가 없으므로 둘 다 해당 없음이다.
   - B) imageID가 서로 다르므로 레지스트리가 손상됐다.
   - C) 태그가 지금 가리키는 이미지만 확인했다. `sha256:A…`와 `sha256:B…`를 각각 검사해야 한다.
   - D) `api-2`가 나중에 떴을 테니 `api-2`만 새로 검사하면 된다.

<details>
<summary>정답 보기</summary>

**정답: C) 태그가 지금 가리키는 이미지만 확인했다. `sha256:A…`와 `sha256:B…`를 각각 검사해야 한다.**

**설명:**
같은 태그의 두 Pod가 다른 이미지로 돌고 있습니다. 태그가 옮겨 가기 전과 후에 이미지를 받으면 생기는 정상적인 모습입니다. 태그 검사는 둘 중 많아야 하나만 확인한 셈이고, 이 출력만으로는 어느 쪽인지도 알 수 없습니다. 이름이나 순서로 짐작하지 말고 두 다이제스트를 모두 검사합니다.

</details>

2. 같은 이미지를 두 가지 범위로 검사했습니다. 이 이미지에 대한 설명으로 옳은 것은 무엇일까요?

   | 범위 | 패키지 수 | `dpkg-db-cataloger`가 찾은 수 |
   |---|---|---|
   | `squashed` (기본값) | 7 | 0 |
   | `all-layers` | 79 | 79 |

   - A) 위쪽 레이어에서 패키지 기록을 지웠지만, 아래 레이어에는 기록이 남아 있다.
   - B) 이미지에 패키지 7개만 설치되어 있고 나머지 72개는 검사 도구의 오류다.
   - C) 패키지 72개의 프로그램 파일이 모두 지워졌다.
   - D) 이미지의 다이제스트가 검사할 때마다 바뀌었다.

<details>
<summary>정답 보기</summary>

**정답: A) 위쪽 레이어에서 패키지 기록을 지웠지만, 아래 레이어에는 기록이 남아 있다.**

**설명:**
레이어는 겹치기만 합니다. 위에서 파일을 지우면 가림 표시가 생기고 최종 모습에서만 사라집니다. `squashed`는 최종 모습을, `all-layers`는 모든 레이어를 봅니다. `squashed`의 7개는 다른 cataloger가 실행 파일의 내용으로 알아낸 것입니다. 기록이 사라졌다고 프로그램까지 지워진 것은 아닙니다. 이 표만으로는 프로그램이 남았는지 알 수 없으니 파일을 직접 확인해야 합니다.

</details>

3. Dockerfile에 다음 줄이 있습니다. `mytool`은 회사에서 직접 만든 셸 스크립트입니다. Syft의 목록에 다른 Debian 패키지 78개는 나오는데 `mytool`은 없습니다. 이유로 가장 알맞은 것은 무엇일까요?

   ```dockerfile
   FROM debian:trixie-slim
   COPY mytool /usr/local/bin/mytool
   ```

   - A) `COPY`로 넣은 파일은 레이어에 들어가지 않기 때문이다.
   - B) 이미지를 한 번 실행해야 목록이 갱신되기 때문이다.
   - C) Syft는 `/usr/local` 아래를 볼 수 없기 때문이다.
   - D) 파일은 레이어에 있지만, dpkg의 기록에도 없고 도구가 알아볼 다른 단서도 없기 때문이다.

<details>
<summary>정답 보기</summary>

**정답: D) 파일은 레이어에 있지만, dpkg의 기록에도 없고 도구가 알아볼 다른 단서도 없기 때문이다.**

**설명:**
`COPY`는 파일만 놓고 dpkg에 알리지 않습니다. Syft는 유명한 바이너리나 패키지 노트가 든 실행 파일, 언어별 패키지 기록도 알아보지만 직접 만든 스크립트에는 그런 단서가 없습니다. 나머지 78개가 정상으로 나오므로 빠졌다는 사실을 눈치채기 어렵습니다.

</details>

4. 저장해 둔 SBOM과 실행 중인 Pod를 맞춰 보는 중입니다. arm64 노드의 Pod인데 맞는 SBOM이 없다고 나왔습니다. 가장 먼저 의심할 것은 무엇일까요?

   ```text
   Pod의 imageID:             registry.example.com/web@sha256:I…
   SBOM에 적힌 다이제스트:     sha256:M…  (arm64)

   sha256:I… 의 내용:
     amd64 → sha256:K…
     arm64 → sha256:M…
   ```

   - A) Pod가 변조된 이미지를 돌리고 있다.
   - B) `I`는 인덱스, `M`은 그 안의 arm64 매니페스트다. 같은 이미지의 두 층을 비교했다.
   - C) SBOM을 amd64 이미지로 만들었다.
   - D) 태그가 옮겨 가서 SBOM이 쓸모없어졌다.

<details>
<summary>정답 보기</summary>

**정답: B) `I`는 인덱스, `M`은 그 안의 arm64 매니페스트다. 같은 이미지의 두 층을 비교했다.**

**설명:**
여러 아키텍처 이미지를 태그로 받으면 imageID에 인덱스의 다이제스트가 나올 수 있습니다. 인덱스를 펼쳐 보면 arm64 항목이 `M`이므로 이 SBOM이 맞습니다. SBOM을 저장할 때 요청한 다이제스트(`I`), 실제로 읽은 다이제스트(`M`), 아키텍처를 함께 적어 두면 이런 일을 막을 수 있습니다.

</details>

5. 조사 스크립트가 다음과 같이 답했습니다. 팀장이 "그래서 몇 개가 안전하냐"고 묻습니다. 가장 정확한 보고는 무엇일까요?

   ```text
   web      sha256:A…  not listed
   batch    sha256:B…  found
   legacy   sha256:C…  unknown: no package record
   vendor   sha256:D…  unknown: cannot read the image
   ```

   - A) 하나는 있음, 하나는 목록에 없음, 둘은 확인 불가다. `legacy`와 `vendor`는 다른 방법으로 확인해야 한다.
   - B) `batch`만 고치면 나머지 셋은 안전하다.
   - C) `unknown`은 스크립트의 버그이므로 결과를 모두 버린다.
   - D) `legacy`는 패키지 기록이 없으니 패키지도 없다. `vendor`만 확인하면 된다.

<details>
<summary>정답 보기</summary>

**정답: A) 하나는 있음, 하나는 목록에 없음, 둘은 확인 불가다. `legacy`와 `vendor`는 다른 방법으로 확인해야 한다.**

**설명:**
`unknown`은 "없음"이 아니라 답을 얻지 못했다는 뜻입니다. `legacy`는 기록이 지워졌거나 처음부터 없는 이미지일 수 있으니 빌드 과정이나 파일을 직접 확인합니다. `vendor`는 읽을 권한을 얻거나 저장해 둔 SBOM을 찾습니다. `web`도 "안전"이 아니라 "목록에 없음"까지만 말할 수 있습니다. 파일만 복사해 넣었을 가능성은 남습니다.

</details>

6. 노드 한 대에서 있었던 일입니다. 5번까지 끝난 뒤 `job-2`는 어느 이미지로 돌고 있을까요?

   ```text
   1. 레지스트리의 tool:1.0 → sha256:A…
   2. job-1을 띄움 (image: tool:1.0)          노드가 sha256:A…를 받음
   3. 같은 태그로 새 이미지를 올림. tool:1.0 → sha256:B…
   4. 노드의 이미지는 지우지 않음
   5. job-2를 띄움 (image: tool:1.0, imagePullPolicy: IfNotPresent)
   ```

   - A) `sha256:B…`. Pod를 새로 띄우면 항상 레지스트리의 최신 이미지를 쓴다.
   - B) 두 이미지를 합친 새 이미지
   - C) `sha256:A…`. 노드에 `tool:1.0`이 이미 있어 다시 받지 않는다.
   - D) 태그가 바뀌었으므로 `job-2`는 뜨지 못한다.

<details>
<summary>정답 보기</summary>

**정답: C) `sha256:A…`. 노드에 `tool:1.0`이 이미 있어 다시 받지 않는다.**

**설명:**
`IfNotPresent`는 노드에 그 이름의 이미지가 있으면 그대로 씁니다. 그래서 "태그를 바꾼 뒤에 띄웠으니 새 이미지"라고 추측할 수 없습니다. 이미지를 받아 둔 적이 없는 다른 노드에 떴다면 `sha256:B…`가 됩니다. 확실하게 하려면 imageID를 확인하고, 처음부터 섞이지 않게 하려면 `tool@sha256:…`처럼 다이제스트로 배포합니다.

</details>

7. 실행 중인 Pod에서 이런 결과가 나왔습니다. 두 결과가 다른 이유로 알맞은 것은 무엇일까요?

   ```text
   $ kubectl exec web -- dpkg-query -W -f '${db:Status-Status} ${Version}' nettool
   installed 1.2-1

   $ syft registry:registry.example.com/web@sha256:A… | grep nettool     # web의 imageID
   (출력 없음)
   ```

   - A) imageID가 틀렸다. 설치했다면 imageID가 새 값으로 바뀌었어야 한다.
   - B) 컨테이너가 뜬 뒤에 설치했을 수 있다. 그런 변화는 이미지가 아니라 컨테이너의 쓰기 레이어에 남는다.
   - C) `dpkg-query`는 노드에 설치된 패키지를 보여 준다.
   - D) Syft는 실행 중인 이미지를 읽을 수 없다.

<details>
<summary>정답 보기</summary>

**정답: B) 컨테이너가 뜬 뒤에 설치했을 수 있다. 그런 변화는 이미지가 아니라 컨테이너의 쓰기 레이어에 남는다.**

**설명:**
이미지는 바뀌지 않으므로 imageID도 그대로이고, 이미지로 만든 목록은 실행 뒤의 일을 모릅니다. 컨테이너 안의 `dpkg-query`는 노드가 아니라 컨테이너의 파일 시스템을 봅니다. 운영 중인 컨테이너에 누가 왜 설치했는지는 따로 조사해야 합니다. Pod를 새로 만들면 쓰기 레이어가 사라져 흔적도 없어지므로, 증거가 필요하다면 먼저 보존합니다.

</details>

8. 원본 프로젝트가 `4.0`에서 결함을 고쳤다고 발표했습니다. SBOM에서 다음 항목을 찾았습니다. 가장 알맞은 다음 행동은 무엇일까요?

   ```text
   pkg:deb/debian/demo@3.8-2+deb13u4?arch=arm64&distro=debian-13.8
   ```

   - A) `3.8`은 `4.0`보다 낮으므로 취약하다고 확정한다.
   - B) `+deb13u4`가 붙어 있으므로 이 결함은 고쳐졌다고 확정한다.
   - C) 글자 순서로 `3.8-2+deb13u4`와 `4.0`을 비교한다.
   - D) Debian 13의 보안 공지에서 이 결함의 수정 버전을 찾아 dpkg의 규칙으로 비교한다.

<details>
<summary>정답 보기</summary>

**정답: D) Debian 13의 보안 공지에서 이 결함의 수정 버전을 찾아 dpkg의 규칙으로 비교한다.**

**설명:**
Debian은 안정판에서 새 버전으로 올리는 대신 쓰던 버전에 수정만 옮겨 담곤 합니다. 그래서 `4.0`보다 낮아도 이미 고쳤을 수 있습니다. `+deb13u4`는 Debian 13에서 업데이트된 패키지라는 단서일 뿐, **이 결함**을 고쳤다는 증거는 아닙니다. `distro=debian-13.8`을 보고 해당 배포판의 공지를 찾습니다.

</details>

## 관련 문서

- [컨테이너 이미지 속 패키지 목록의 원리](../../security/19-image-package-records.md)
- [이미지 속 패키지 목록과 Pod 잇기 실습](../../labs/security/19-image-package-records-lab.md)
