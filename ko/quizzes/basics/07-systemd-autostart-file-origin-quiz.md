# systemd 자동 실행과 파일 출처의 원리 퀴즈

명령의 출력을 보고 무엇이 자동으로 실행되는지, 파일이 어디서 왔는지 해석하는 연습입니다. 출력은 필요한 줄만 옮겼고, `app`과 `report` 같은 이름은 지어낸 것입니다.

1. 서버를 재부팅한 뒤 확인했습니다. `report.service`는 매일 실행되고 있습니다. 이유로 가장 알맞은 것은 무엇일까요?

   ```text
   $ systemctl is-enabled report.service
   static
   $ systemctl list-timers
   NEXT                        LEFT  UNIT          ACTIVATES
   Sun 2026-12-27 03:00:00 UTC 9h    report.timer  report.service
   ```

   - A) `static`은 항상 켜져 있다는 뜻이다. 그래서 부팅할 때마다 실행된다.
   - B) 부팅할 때 켜진 뒤 멈추지 않고 하루 종일 돌고 있다.
   - C) `report.timer`가 때가 되면 `report.service`를 부른다.
   - D) 출력이 서로 모순되므로 systemd의 설정이 깨졌다.

<details>
<summary>정답 보기</summary>

**정답: C) `report.timer`가 때가 되면 `report.service`를 부른다.**

**설명:**
`static`은 `[Install]` 부분이 없어 `enable`할 수 없다는 뜻이고, 실행되지 않는다는 뜻이 아닙니다. 타이머, 소켓, 다른 유닛이 부르면 실행됩니다. 자동 실행을 찾을 때 `enabled`인 서비스만 보면 이런 항목을 놓칩니다.

</details>

2. 패키지를 업데이트해 `/usr/lib/systemd/system/app.service`의 설정이 새로워졌습니다. 그런데 서비스를 다시 시작해도 옛 설정으로 돕니다. 이유는 무엇일까요?

   ```text
   $ systemctl show app.service -p FragmentPath -p DropInPaths
   FragmentPath=/etc/systemd/system/app.service
   DropInPaths=
   $ rpm -V app
   $ rpm -qf /etc/systemd/system/app.service
   file /etc/systemd/system/app.service is not owned by any package
   ```

   - A) `/etc`에 있는 같은 이름의 유닛만 읽는다.
   - B) `rpm -V`가 아무것도 출력하지 않았으니 패키지가 제대로 설치되지 않았다.
   - C) systemd는 두 파일을 합쳐 읽고, 겹치는 설정은 `/usr/lib`의 것을 쓴다.
   - D) 유닛 파일을 바꾸면 반드시 서버를 재부팅해야 한다.

<details>
<summary>정답 보기</summary>

**정답: A) `/etc`에 있는 같은 이름의 유닛만 읽는다.**

**설명:**
`FragmentPath`가 실제로 읽은 파일입니다. 같은 이름이면 `/etc`가 이기고 `/usr/lib`의 파일은 읽지 않습니다. 합쳐 읽는 것은 drop-in입니다. `rpm -V`가 조용한 것은 패키지의 파일이 그대로라는 뜻일 뿐, 그 파일이 쓰이고 있다는 뜻은 아닙니다.

</details>

3. Debian 13 서버에서 서비스가 부르는 셸의 출처를 확인했습니다. 옳은 해석은 무엇일까요?

   ```text
   $ dpkg -S /bin/bash
   dpkg-query: no path found matching pattern /bin/bash
   $ realpath /bin/bash
   /usr/bin/bash
   ```

   - A) `bash`가 패키지 밖에서 왔으므로 누군가 바꿔치기한 것이다.
   - B) dpkg의 기록이 망가졌으니 다시 만들어야 한다.
   - C) `bash`가 설치되어 있지 않다.
   - D) 아직 모른다. 푼 경로로 다시 물어야 한다.

<details>
<summary>정답 보기</summary>

**정답: D) 아직 모른다. 푼 경로로 다시 물어야 한다.**

**설명:**
dpkg는 기록된 경로의 글자를 찾습니다. 이 배포판의 `bash` 패키지는 파일을 `/usr/bin/bash`로 기록하므로 `/bin/bash`로는 찾지 못합니다. "없음"이라는 답을 받으면 먼저 경로를 풀었는지 확인하세요.

</details>

4. 서버의 자동 실행을 점검했습니다. 동료가 "`rpm -Va`에 서비스 관련 줄이 없으니 새로 생긴 서비스는 없다"고 말합니다. 알맞은 답은 무엇일까요?
   - A) 맞다. `rpm -Va`는 디스크의 모든 파일을 기록과 견준다.
   - B) 아니다. 새로 추가된 파일은 `rpm -Va`에 나오지 않는다.
   - C) 맞다. 다만 `dpkg -V`로 한 번 더 확인하면 더 확실하다.
   - D) 아니다. `rpm -Va`는 유닛 같은 설정 파일을 검사하지 않는다.

<details>
<summary>정답 보기</summary>

**정답: B) 아니다. 새로 추가된 파일은 `rpm -Va`에 나오지 않는다.**

**설명:**
내용 검사는 "패키지가 넣은 파일이 그대로인가"를 묻습니다. 패키지가 넣지 않은 파일은 물을 대상이 아니어서 조용히 지나갑니다. `dpkg -V`도 같은 한계가 있습니다. 패키지가 넣은 유닛 파일도 검사합니다. 출력의 `c`는 패키지가 설정 파일로 등록한 파일(주로 `/etc`)에만 붙고 유닛에는 보통 붙지 않으니, `c`가 있는 줄만 골라 보면 안 됩니다.

</details>

5. 두 조각의 출처를 확인했습니다. 다음으로 할 일은 무엇일까요?

   ```text
   $ systemctl show app.service -p FragmentPath
   FragmentPath=/usr/lib/systemd/system/app.service
   $ rpm -qf /usr/lib/systemd/system/app.service /usr/sbin/appd
   app-1.4-2.x86_64
   app-1.4-2.x86_64
   $ rpm -V app
   S.5....T.    /usr/sbin/appd
   ```

   - A) 둘 다 `app` 패키지 소속이므로 넘어간다.
   - B) 유닛 파일이 바뀌었으니 유닛을 패키지의 것으로 되돌리고 다시 시작한다.
   - C) 실행 파일의 내용이 바뀌었으니 누가 바꿨는지 확인한다.
   - D) `T`가 있으니 시각만 바뀐 것이고 내용은 같다.

<details>
<summary>정답 보기</summary>

**정답: C) 실행 파일의 내용이 바뀌었으니 누가 바꿨는지 확인한다.**

**설명:**
`5`는 내용의 지문이, `S`는 크기가 다르다는 뜻입니다. 소속만 물으면 정상으로 보이고, 유닛만 검사해도 정상으로 보입니다. 두 조각을 각각, 두 질문으로 물어야 이 상태가 드러납니다. 바뀐 이유가 정상적인 수동 교체일 수도 있으므로 먼저 확인합니다.

</details>

6. 모르는 서비스의 실행 파일을 조사한 동료가 "`bash` 패키지의 정상 파일이니 문제없다"고 결론 내렸습니다. 무엇을 빠뜨렸을까요?

   ```text
   $ systemctl cat helper.service
   # /etc/systemd/system/helper.service
   [Service]
   ExecStart=/usr/bin/bash /opt/helper/run.sh
   $ rpm -qf /usr/bin/bash
   bash-5.2.15-1.amzn2023.0.2.x86_64
   ```

   - A) `bash`의 버전이 최신인지 확인하지 않았다.
   - B) 유닛 파일과 `/opt/helper/run.sh`를 확인하지 않았다.
   - C) 빠뜨린 것이 없다. 실행되는 프로그램은 `bash`뿐이다.
   - D) `bash`를 부르는 서비스는 모두 악성이므로 바로 지웠어야 한다.

<details>
<summary>정답 보기</summary>

**정답: B) 유닛 파일과 `/opt/helper/run.sh`를 확인하지 않았다.**

**설명:**
`ExecStart`의 첫 단어는 스크립트를 읽어 줄 프로그램일 뿐입니다. 뒤에 넘긴 파일까지 물어야 합니다. 셸로 스크립트를 부르는 정상 서비스도 많으므로(kind 노드의 kubelet도 그렇습니다) 그 자체가 악성의 근거는 아닙니다.

</details>

7. 노드를 점검하는 자동화가 다음 결과를 보고 "패키지에 없는 서비스를 삭제할까요?"라고 묻습니다. 어떻게 해야 할까요?

   ```text
   $ rpm -qf /etc/systemd/system/kubelet.service /usr/bin/kubelet
   file /etc/systemd/system/kubelet.service is not owned by any package
   file /usr/bin/kubelet is not owned by any package
   ```

   - A) 삭제한다. 패키지 밖의 실행 파일은 침해의 증거이기 때문이다.
   - B) 삭제하지 않고, 노드 이미지에서 온 파일인지 확인한다.
   - C) 삭제하고 `rpm`으로 kubelet을 다시 설치하면 같은 상태가 된다.
   - D) `rpm`의 기록에 두 파일을 추가해 경고를 없앤다.

<details>
<summary>정답 보기</summary>

**정답: B) 삭제하지 않고, 노드 이미지에서 온 파일인지 확인한다.**

**설명:**
"패키지 밖"은 누가 넣었는지 패키지 기록이 모른다는 뜻입니다. 같은 이미지로 새로 켠 노드와 견주고, 이미지를 만든 기록을 봅니다. EKS용 Amazon Linux 2023 이미지와 kind 노드에서 kubelet은 실제로 패키지 밖입니다. kubelet을 지우면 노드가 Pod를 돌리지 못합니다. 반대로 이름이 `kubelet`이라는 것만으로 정상이라고 단정할 수도 없으므로 출처를 확인합니다.

</details>

8. 모르는 프로그램 두 개가 있던 노드를 같은 AMI와 user data의 새 노드로 교체했습니다. 결과를 가장 잘 설명하는 것은 무엇일까요?

   | | 옛 노드 | 새 노드 |
   |---|---|---|
   | `/etc/systemd/system/sync-x.service` | 있음, 실행 중 | 없음 |
   | `agent-y` 컨테이너 | 실행 중 | 실행 중 |

   - A) `agent-y`를 띄우는 설정이 옛 노드의 디스크 밖에 있다.
   - B) 노드 교체가 끝나지 않아 옛 노드의 컨테이너가 새 노드로 옮겨 왔다.
   - C) `agent-y`도 systemd 유닛이므로 새 노드의 `/etc/systemd/system`을 찾아보면 된다.
   - D) 둘 다 해결됐다. `agent-y`는 곧 사라진다.

<details>
<summary>정답 보기</summary>

**정답: A) `agent-y`를 띄우는 설정이 옛 노드의 디스크 밖에 있다.**

**설명:**
교체하면 `sync-x`처럼 노드의 디스크에만 있던 것은 사라집니다. 클러스터의 API 서버에 있는 DaemonSet은 새 노드에도 Pod를 만듭니다. `kubectl get daemonsets -A`로 찾습니다. user data나 AMI가 띄우는 컨테이너일 수도 있으므로 클러스터에서 찾지 못하면 그쪽도 봅니다. `sync-x`가 사라졌다고 끝난 것은 아닙니다. 어떻게 들어왔는지 모르면 다시 생길 수 있습니다.

</details>

9. `dev` 사용자의 홈에 `~/.config/systemd/user/notify.service`가 있고, 이 사용자의 유닛으로 `enable`되어 있습니다. 서버를 재부팅했고 아직 아무도 로그인하지 않았습니다. 다음 상태에서 옳은 것은 무엇일까요?

   ```text
   $ sudo systemctl list-unit-files | grep notify
   $ ls /var/lib/systemd/linger
   dev
   ```

   - A) `systemctl` 목록에 없으므로 `notify.service`는 실행되지 않는다.
   - B) `dev`가 로그인해야 실행된다. 사용자 유닛은 모두 그렇다.
   - C) root로 실행한 `systemctl`에도 없으므로 파일이 잘못된 폴더에 있다.
   - D) `dev`가 로그인하지 않았어도 부팅할 때 실행됐다.

<details>
<summary>정답 보기</summary>

**정답: D) `dev`가 로그인하지 않았어도 부팅할 때 실행됐다.**

**설명:**
`/var/lib/systemd/linger`에는 linger를 켠 사용자의 이름이 있습니다. 이 사용자의 systemd는 부팅할 때 떠서 사용자 유닛을 시작합니다. `systemctl`은 기본으로 시스템 유닛만 답하므로 root로 실행해도 사용자 유닛은 나오지 않습니다. 홈 폴더의 유닛 파일을 따로 봐야 합니다.

</details>

10. 서버에서 `backup-x`라는 모르는 프로그램이 5분마다 실행됩니다. 도는 동안 PID로 물었습니다. 다음에 볼 곳은 어디일까요?

    ```text
    $ systemctl status 2417
    ● cron.service - Regular background program processing daemon
         CGroup: /system.slice/cron.service
                 ├─ 611 /usr/sbin/cron -f
                 ├─2415 /usr/sbin/CRON -f
                 └─2417 /opt/backup-x/run
    $ dpkg -S /usr/lib/systemd/system/cron.service /usr/sbin/cron
    cron: /usr/lib/systemd/system/cron.service
    cron: /usr/sbin/cron
    ```

    - A) `systemctl list-timers`. 5분마다 실행되므로 타이머가 있을 것이다.
    - B) 볼 곳이 없다. 유닛과 실행 파일이 모두 패키지의 것이므로 정상이다.
    - C) `/etc/crontab`, `/etc/cron.d/`, 사용자별 crontab.
    - D) `systemctl cat cron.service`의 `ExecStart`. `backup-x`가 거기 적혀 있다.

<details>
<summary>정답 보기</summary>

**정답: C) `/etc/crontab`, `/etc/cron.d/`, 사용자별 crontab.**

**설명:**
systemd는 cron이라는 서비스까지만 압니다. 5분마다 `backup-x`를 실행하라는 줄은 cron이 읽는 파일에 있습니다. cron 자체가 패키지의 정상 프로그램이어도 그 파일에 누가 무엇을 적었는지는 따로 봐야 합니다. 찾은 줄과 `/opt/backup-x/run`의 출처도 각각 묻습니다.

</details>

## 관련 문서

- [systemd 자동 실행과 파일 출처의 원리](../../basics/07-systemd-autostart-file-origin.md)
- [systemd 자동 실행과 파일 출처 추적 실습](../../labs/basics/07-systemd-autostart-file-origin-lab.md)
