# systemd 자동 실행과 파일 출처의 원리

> **지원 버전**: Kubernetes v1.37, systemd 257 (Debian 13) 기준 예시\
> **마지막 업데이트**: 2026년 12월 26일

서버를 재부팅했더니 내가 켠 적 없는 프로그램이 떠 있습니다. 아무도 로그인하지 않았습니다.

```text
$ ps -eo pid,ppid,lstart,args
    PID    PPID                  STARTED COMMAND
…
    131       1 Sat Dec 26 09:18:02 2026 sleep infinity
…
```

이름은 `sleep`뿐이고 부모 프로세스(PPID)는 1번입니다. **누가 시작했을까요?** 길을 따라가며 단서 네 개를 모아 [마지막](#순서로-정리하기)에 답하겠습니다.

저절로 실행되는 프로그램에는 "무엇을 언제 실행하라"고 적힌 **설정 파일**이 어딘가에 있습니다. 그래서 질문은 둘로 나뉩니다. 어느 설정이 시작했나, 그리고 그 설정과 프로그램을 **누가 넣었나**입니다. 이 문서는 부팅부터 설정 파일까지 길을 따라가고, 파일의 출처를 패키지 기록에 묻는 방법과 그 기록이 답하지 못하는 것을 설명합니다.

예시의 출력은 [실습](../labs/basics/07-systemd-autostart-file-origin-lab.md)의 kind v0.33.0 노드에서 2026년 12월 26일에 실행한 것이고, `…`는 줄인 곳입니다. 이 장면의 "재부팅"은 노드 컨테이너를 다시 시작한 것입니다. systemd는 처음부터 다시 돌지만 커널은 다시 뜨지 않습니다.

## 먼저 알아둘 것

| 개념 | 이 문서에서 필요한 만큼 | 더 보기 |
|---|---|---|
| 서비스와 `systemctl` | systemd가 관리하는 백그라운드 프로그램과, systemd에 묻고 시키는 명령 | [Linux 기초](./01-linux-basics.md#systemd와-서비스-관리) |
| 부팅 | 커널이 메모리에 올라온 뒤 systemd로 넘어가는 과정 | [설치된 커널과 실행 중인 커널의 원리](../kernel/06-installed-vs-running-kernel.md#_1-부팅할-때-커널을-메모리로-읽는다) |
| 패키지 | 프로그램과 설정 파일을 묶은 설치 단위. Debian 계열은 `dpkg`, Amazon Linux 2023은 `rpm`이 기록을 관리 | [Linux 기초](./01-linux-basics.md#패키지-관리) |

## 1. 모든 것은 PID 1에서 시작한다

커널은 부팅을 마치면 프로그램 하나를 실행합니다. 이 첫 프로그램의 번호(PID)가 1이고, 요즘 서버용 배포판은 대부분 **systemd**입니다([systemd(1)](https://www.freedesktop.org/software/systemd/man/latest/systemd.html)). systemd는 정해진 폴더에서 **유닛**이라는 설정 파일을 읽고, 거기 적힌 프로그램을 실행합니다.

PID를 주면 systemd가 그 프로세스의 유닛을 알려 줍니다.

```text
$ systemctl status 131
● lab-clock.service - Lab: record the start time (lab-clock)
     Loaded: loaded (/etc/systemd/system/lab-clock.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:18:03 UTC; 1s ago
…
$ systemctl cat lab-clock.service
# /etc/systemd/system/lab-clock.service
[Unit]
Description=Lab: record the start time (lab-clock)

[Service]
ExecStart=/usr/local/bin/lab-clock lab-clock

[Install]
WantedBy=multi-user.target
```

- `ExecStart`는 **무엇을** 실행할지, `WantedBy`는 `enable`했을 때 **언제** 실행할지입니다.
- **단서 1**: `sleep`의 정체는 `lab-clock.service`입니다. `lab-clock` 스크립트가 마지막에 자신을 `sleep`으로 바꿔서 이름만으로는 알 수 없었습니다.

자동 실행은 이렇게 **두 조각**입니다. 설정 파일(유닛)과, `ExecStart`가 가리키는 실행 파일입니다. 이 문서 내내 둘을 나눠 봅니다.

## 2. 유닛을 읽는 폴더에는 순서가 있다

systemd는 폴더 여러 곳에서 유닛을 찾습니다. 자주 보는 네 곳을 우선순위가 높은 것부터 적었습니다([systemd.unit(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html#Unit%20File%20Load%20Path)).

| 폴더 | 누가 쓰는 자리인가 |
|---|---|
| `/etc/systemd/system` | 관리자 |
| `/run/systemd/system` | 실행 중에 만들어진 것. 메모리에 있어 재부팅하면 사라짐 |
| `/usr/local/lib/systemd/system` | 관리자가 직접 설치한 프로그램 |
| `/usr/lib/systemd/system` | 배포판의 패키지 |

전체 목록은 `systemctl show -p UnitPath --value`로 봅니다. 자리는 **관례**일 뿐입니다. root라면 누구든 `/usr/lib`에도 파일을 넣을 수 있으므로, 폴더만 보고 출처를 단정하면 안 됩니다.

이 구조에서 원본을 건드리지 않고 동작을 바꾸는 방법이 두 가지 나옵니다.

- **가리기**: `/etc`에 **같은 이름**의 유닛을 두면 그것만 읽고 `/usr/lib`의 것은 읽지 않습니다. 패키지를 업데이트해 원본이 좋아져도 반영되지 않습니다.
- **덧붙이기(drop-in)**: `이름.service.d/` 폴더에 `.conf` 조각을 두면 원래 유닛을 읽은 **뒤에** 이어서 읽습니다. 설정을 더하거나 바꿀 수 있습니다.

![유닛 폴더의 우선순위를 두 경우로 보인 그림. 위는 가리기다. systemd-tmpfiles-clean.timer를 /etc, /run, /usr/local/lib, /usr/lib 순서로 찾는다. /etc에 같은 이름의 파일이 있어 이것만 읽고, /usr/lib의 원본은 있어도 읽지 않는다. 아래는 덧붙이기다. systemd-tmpfiles-clean.service는 /usr/lib의 원본을 먼저 읽고 /etc의 drop-in lab.conf를 이어서 읽는다. 그 결과 원본의 ExecStart와 drop-in의 ExecStartPost가 모두 실행된다.](../.gitbook/assets/ko-basics-07-systemd-autostart-file-origin-2.svg)

덧붙이기라고 해서 더하기만 하는 것은 아닙니다. kind 노드의 kubelet을 보세요.

```text
$ systemctl cat kubelet.service | grep -E '^# /|^Exec'
# /etc/systemd/system/kubelet.service
ExecStart=/usr/bin/kubelet
# /etc/systemd/system/kubelet.service.d/10-kubeadm.conf
ExecStart=
ExecStart=/usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS …
…
```

drop-in의 빈 `ExecStart=`가 앞에서 읽은 명령을 **지우고**, 다음 줄이 새 명령을 넣습니다([systemd.service(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#ExecStart=)). 유닛 파일만 열었다면 실제로 무엇이 실행되는지 틀리게 읽었을 것입니다. `systemctl cat`은 원본과 drop-in을 경로와 함께 모두 보여 줍니다.

장면의 유닛은 어떨까요?

```text
$ systemctl show lab-clock.service -p FragmentPath -p DropInPaths
FragmentPath=/etc/systemd/system/lab-clock.service
DropInPaths=
```

**단서 2**: 설정은 관리자의 자리인 `/etc`에 있고 덧붙은 조각은 없습니다. 읽어야 할 설정 파일은 이것 하나입니다.

## 3. enable은 링크를 만드는 일이다

유닛 파일이 폴더에 있다고 부팅할 때 실행되지는 않습니다. **부르는 쪽**이 있어야 합니다.

부팅할 때 systemd는 `default.target`이라는 목표를 켭니다. 이것은 보통 `multi-user.target`이나 `graphical.target`을 가리키는 별칭이고, `graphical.target`이면 그것이 다시 `multi-user.target`을 부릅니다. systemd는 목표가 필요로 하는 유닛을 켜고, 그 유닛이 필요로 하는 유닛도 켭니다([bootup(7)](https://www.freedesktop.org/software/systemd/man/latest/bootup.html)). 서버에서 흔한 길은 이렇습니다.

![부팅에서 실행 파일까지 위에서 아래로 이어지는 길. PID 1인 systemd가 부팅 목표의 별칭인 default.target을 켠다. 그 길에 multi-user.target이 있고, 직접 또는 graphical.target을 거쳐 켜진다. multi-user.target.wants 폴더에는 lab-clock.service의 링크가 있고 lab-manual.service의 링크는 없다. 링크가 가리키는 lab-clock.service 유닛 파일을 읽어 ExecStart에 적힌 /usr/local/bin/lab-clock을 실행한다. lab-manual.service는 유닛 파일이 있어도 부르는 쪽이 없어 실행되지 않는다.](../.gitbook/assets/ko-basics-07-systemd-autostart-file-origin-1.svg)

`systemctl enable`은 유닛의 `[Install]` 부분을 읽어 `.wants/` 폴더 등에 링크를 만들고 systemd가 설정을 다시 읽게 합니다. 지금 실행하지는 않습니다. 반대로 `start`는 지금 실행할 뿐 링크를 만들지 않습니다.

| 명령 | 지금 실행 | 다음 부팅에 실행 |
|---|---|---|
| `start` | 함 | 바꾸지 않음 (링크가 없으면 안 함) |
| `enable` | 안 함 | 함 |
| `enable --now` | 함 | 함 |

실습에서는 `lab-clock`을 `enable --now`로, `lab-manual`을 `start`로 실행한 뒤 노드를 다시 시작했습니다. 그 뒤의 상태입니다.

```text
$ systemctl is-enabled lab-clock.service lab-manual.service
enabled
disabled
$ ls -l /etc/systemd/system/multi-user.target.wants/
…
lrwxrwxrwx. 1 root root 37 Dec 26 09:18 lab-clock.service -> /etc/systemd/system/lab-clock.service
…
$ systemctl is-active lab-clock.service lab-manual.service
active
inactive
```

**단서 3**: 장면의 프로그램을 부른 것은 `multi-user.target.wants/`의 `lab-clock.service` 링크입니다. 링크가 없는 `lab-manual`은 유닛 파일이 남아 있어도 돌지 않습니다.

`systemctl is-enabled`의 답도 이 링크를 기준으로 읽습니다([systemctl(1)](https://www.freedesktop.org/software/systemd/man/257/systemctl.html)). `disabled`는 켜는 링크가 없다는 뜻이고, `static`은 `[Install]`이 없어서 `enable`할 수 없는 유닛입니다. **둘 다 "실행되지 않는다"는 뜻이 아닙니다.** 타이머, 소켓, 다른 유닛이 부르면 실행됩니다. 패키지가 `/usr/lib` 아래에 `.wants/` 링크를 함께 넣기도 합니다. 그래서 아래 타이머는 `static`인데도 부팅할 때 켜집니다.

```text
$ systemctl is-enabled systemd-tmpfiles-clean.timer
static
$ systemctl is-active systemd-tmpfiles-clean.timer
active
$ ls -l /usr/lib/systemd/system/timers.target.wants/
…
lrwxrwxrwx. 1 root root 31 Apr 13  2026 systemd-tmpfiles-clean.timer -> ../systemd-tmpfiles-clean.timer
```

## 4. 정해진 때에 실행하기: 타이머와 cron

**타이머**는 "언제"만 따로 적은 유닛입니다. 때가 되면 같은 이름의 서비스를 부릅니다. `Unit=`으로 다른 이름을 지정할 수도 있습니다([systemd.timer(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)). 그래서 타이머를 찾았다면 한 단계를 더 가야 합니다.

```text
$ systemctl list-timers --all
NEXT                         LEFT LAST PASSED UNIT                         ACTIVATES
Sat 2026-12-26 09:33:03 UTC 14min -         - systemd-tmpfiles-clean.timer systemd-tmpfiles-clean.service
…
```

`UNIT`은 언제를 적은 타이머이고, 실행할 내용은 `ACTIVATES`의 서비스에 있습니다.

**cron**은 더 오래된 방법입니다. cron 프로그램이 자기 설정 파일을 읽고 때가 된 명령을 실행합니다. 읽는 곳은 `/etc/crontab`, `/etc/cron.d/`, 그리고 사용자별 파일을 모아 둔 폴더입니다(Debian은 `/var/spool/cron/crontabs/`, [cron(8)](https://manpages.debian.org/trixie/cron/cron.8.en.html). Amazon Linux 2023은 `/var/spool/cron/`). `/etc/cron.hourly`, `cron.daily`, `cron.weekly`, `cron.monthly` 폴더에 넣은 스크립트도 정해진 주기로 실행됩니다.

systemd가 아는 것은 **cron이라는 서비스 하나**입니다. cron 안에 적힌 작업은 유닛이 아니어서 `systemctl` 목록에 나오지 않습니다. 실습에서 교체한 **새 노드**에 cron을 설치하고 `/etc/cron.d/lab-cron`에 매분 `sleep 45`를 실행하는 작업을 넣은 뒤, 그 프로세스를 물었습니다.

```text
$ systemctl status 1426
● cron.service - Regular background program processing daemon
…
     CGroup: /system.slice/cron.service
             ├─1064 /usr/sbin/cron -f
             ├─1424 /usr/sbin/CRON -f
             └─1426 sleep 45
```

답은 `cron.service`에서 멈춥니다. 작업이 적힌 `/etc/cron.d/lab-cron`은 어디에도 나오지 않습니다. cron 서비스의 파일이 모두 패키지의 정상 파일이어도, 위의 폴더들에 누가 무엇을 넣었는지는 따로 봐야 합니다.

## 5. 사용자 유닛과 linger

관리자가 아니어도 자동 실행을 만들 수 있습니다. 사용자는 자기 홈의 `~/.config/systemd/user/`에 유닛을 둘 수 있고(관리자가 모든 사용자에게 주는 유닛은 `/etc/systemd/user`, [systemd.unit(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)), 그 사용자 몫의 systemd가 따로 떠서 이것을 읽습니다([user@.service(5)](https://www.freedesktop.org/software/systemd/man/latest/user@.service.html)).

보통은 그 사용자가 **로그인하면** 시작하고 마지막 로그인이 끝나면 멈춥니다. **linger**를 켜면 달라집니다. 부팅할 때 그 사용자의 systemd가 뜨고 로그아웃한 뒤에도 남습니다([loginctl(1)](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html)).

![부팅, 로그인, 로그아웃 순서의 시간 줄 네 개. enable한 시스템 서비스는 부팅부터 계속 돈다. 타이머가 부르는 서비스와 cron 작업은 로그인과 상관없이 정해진 시각마다 실행된다. linger를 끈 사용자의 유닛은 로그인부터 로그아웃까지만 돈다. linger를 켠 사용자의 유닛은 부팅부터 로그아웃 뒤까지 계속 돈다. 사용자 유닛도 enable해 둔 경우다.](../.gitbook/assets/ko-basics-07-systemd-autostart-file-origin-3.svg)

[블로그의 실측](https://blog.atomai.click/unpackaged-autostart-services/#survive)도 그림과 같았습니다. 서버 5대(Amazon Linux 2023.12.20261219, systemd 252, 2026년 12월 26일)를 재부팅하자 linger를 켠 사용자의 서비스는 로그인 없이 실행됐고, 끈 사용자의 서비스는 로그인한 뒤에 실행됐습니다.

`systemctl`은 따로 말하지 않으면 **시스템 유닛만** 답합니다. root로 실행해도 다른 사용자의 유닛은 목록에 없습니다. 같은 새 노드에 `labuser`를 만들어 유닛 `lab-user.service`를 넣고 linger를 켠 뒤 root로 물었습니다. 장면의 노드가 아니므로 `lab-clock`은 여기 없습니다.

```text
$ loginctl list-users
 UID USER    LINGER STATE
1000 labuser yes    lingering
…
$ systemctl list-unit-files 'lab-*'
UNIT FILE STATE PRESET

0 unit files listed.
$ ls /var/lib/systemd/linger
labuser
$ find /home -path '*/systemd/user/*' -name '*.service'
/home/labuser/.config/systemd/user/default.target.wants/lab-user.service
/home/labuser/.config/systemd/user/lab-user.service
```

`lingering`은 로그인한 세션 없이 linger로만 떠 있다는 뜻입니다. `lab-user.service`가 돌고 있는데도 유닛 목록은 0개이고, linger 폴더와 홈 폴더의 파일을 봐야 나옵니다. 이때 다른 사용자의 systemd에 상태를 묻기보다 **파일을 읽으세요.** 블로그의 실험에서는 linger를 끄고 로그아웃한 사용자에게 `systemctl --user -M 사용자@ status …`로 묻기만 했는데도 멈춰 있던 서비스가 실행됐습니다([Amazon Linux 2023 서버 5대 모두](https://blog.atomai.click/unpackaged-autostart-services/#found)).

## 6. 패키지 기록이 아는 것과 모르는 것

길을 따라가 파일을 찾았다면 이제 출처를 묻습니다. 패키지를 설치하면 **어떤 경로에 파일을 넣었는지**와 **내용의 지문**(해시)이 기록에 남습니다. 그래서 두 가지를 물을 수 있습니다.

| 질문 | Debian 계열 | rpm 계열 |
|---|---|---|
| 이 파일은 어느 패키지 것인가 | `dpkg -S <경로>` | `rpm -qf <경로>` |
| 패키지의 파일이 기록과 같은가 | `dpkg -V <패키지>` | `rpm -V <패키지>` |

두 명령은 서로 다른 것을 모릅니다. 소속 묻기는 **내용을 보지 않고**, 내용 검사는 **기록에 있는 파일만** 봅니다.

| 파일에 일어난 일 | 소속 묻기 (`-S`, `-qf`) | 내용 검사 (`-V`) |
|---|---|---|
| 그대로 | 패키지 이름 | 조용함 |
| 패키지 파일을 **고침** | 패키지 이름 (이상해 보이지 않음) | **알려 줌** |
| 새 파일을 **추가함** | **소속 없음** | 조용함 (이상해 보이지 않음) |

실습에서는 패키지의 유닛 `systemd-tmpfiles-clean.service`에 주석을, 실행 파일 `systemd-tmpfiles`의 끝에 빈 줄을 더했습니다. `lab-clock.service`는 새로 넣은 파일입니다.

```text
$ dpkg -S /usr/lib/systemd/system/systemd-tmpfiles-clean.service
systemd: /usr/lib/systemd/system/systemd-tmpfiles-clean.service
$ dpkg -S /etc/systemd/system/lab-clock.service
dpkg-query: no path found matching pattern /etc/systemd/system/lab-clock.service
$ dpkg -V | grep -v '^missing'
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
```

고친 파일은 소속만 물으면 이상이 없고 `-V`에서 `5`(내용의 지문이 다름)로 나옵니다. 추가한 `lab-clock`은 반대로 `-V`에 한 줄도 없습니다. 맨 위의 `journald.conf`는 kind가 이미지를 만들 때 고친 것입니다.

**단서 4**: `lab-clock.service`는 어느 패키지의 것도 아닙니다. 실행 파일 `/usr/local/bin/lab-clock`도 답이 같습니다.

둘을 함께 물어야 빈틈이 메워집니다. `-V`가 조용하다는 것은 "추가된 자동 실행이 없다"는 뜻이 아닙니다. 블로그의 실험(위와 같은 서버 5대, 자동 실행 항목 12가지를 심음)에서 `rpm -Va`는 패키지 파일을 고친 2가지만 알려 주고 추가한 10가지는 알려 주지 않았습니다([방법별 결과](https://blog.atomai.click/unpackaged-autostart-services/#results)).

### dpkg와 rpm의 차이

[실습](../labs/basics/07-systemd-autostart-file-origin-lab.md)에서 확인한 차이입니다(dpkg 1.22.22, rpm 4.16).

| | dpkg | rpm |
|---|---|---|
| 견주는 것 | 지금은 내용의 md5 지문뿐([dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html)) | 크기, 지문, 권한, 소유자, 수정 시각 등([rpm(8)](https://rpm.org/docs/4.20.x/man/rpm.8.html), 문서는 4.20 기준) |
| 권한만 바뀐 파일 | 알려 주지 않음 | `M`으로 알려 줌 |
| 다른 점이 있을 때의 종료 코드 | 0 | 1 |
| 링크를 거친 경로(`/bin/bash`)로 소속 묻기 | 찾지 못함. `realpath`로 푼 경로로 물어야 함 | 찾음 |
| 내용 검사가 출력하는 경로 | 기록된 경로 | 기록된 경로. `/usr/lib/…`를 고쳐도 `/lib/…`로 나올 수 있어, 견줄 때는 링크를 풀어야 함 |

### 기록 자체의 한계

- **기록은 사람을 모릅니다.** 어느 패키지가 넣었는지까지만 답합니다. 패키지를 거치지 않은 파일은 "없음"이 끝입니다.
- **패키지 소속이라고 안전이 증명되지는 않습니다.** 패키지 자체가 믿을 만한 곳에서 왔는지는 다른 질문입니다.
- **root는 기록도 고칠 수 있습니다.** dpkg의 지문은 `/var/lib/dpkg/info/`의 텍스트 파일입니다. dpkg 문서도 이 검사를 보안 검증으로 여기지 말라고 적습니다. 서버를 빼앗겼다고 의심될 때는 [그 서버의 답을 믿지 않는 방법](https://blog.atomai.click/unpackaged-autostart-services/#found)이 필요합니다.

## 7. 설정 파일과 실행 파일을 따로 묻는 이유

두 조각의 출처는 서로 다를 수 있습니다. 한쪽만 물으면 다른 쪽을 놓칩니다.

![자동 실행의 두 조각과 각각의 출처. 위 상자는 설정 파일, 아래 상자는 그 설정이 실행하는 파일이다. 첫째, systemd-tmpfiles-clean.service와 systemd-tmpfiles는 둘 다 systemd 패키지의 것이고 내용도 그대로다. 둘째, 같은 서비스에서 설정은 그대로인데 실행 파일의 내용이 바뀐 경우로, 설정만 물으면 놓친다. 셋째, 패키지 밖의 drop-in lab.conf가 dash 패키지의 정상 파일 /bin/sh를 부르는 경우로, 실행 파일만 물으면 놓친다. 넷째, kubelet.service와 kubelet은 둘 다 패키지 밖이지만 kind 노드 이미지가 넣은 정상 파일이다. 다섯째, lab-clock.service와 lab-clock도 둘 다 패키지 밖이고 실습에서 사람이 넣었다. 넷째와 다섯째는 패키지 기록의 답이 같다.](../.gitbook/assets/ko-basics-07-systemd-autostart-file-origin-0.svg)

- **정상 설정이 바뀐 프로그램을 부르는 경우**(2번): 유닛만 확인하면 이상이 없습니다. 그림은 실행 파일만 바뀐 경우입니다.
- **패키지 밖 설정이 정상 프로그램을 부르는 경우**(3번): 셸은 패키지의 정상 파일이고, 실제로 하는 일은 그 뒤에 적힌 명령이나 스크립트에 있습니다.

3번의 실제 모습입니다.

```text
$ cat /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
[Service]
ExecStartPost=/bin/sh -c 'echo "$(date -u +%%FT%%TZ) started by drop-in" >> /var/log/lab-clock.log'
$ dpkg -S /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
dpkg-query: no path found matching pattern /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
$ realpath /bin/sh
/usr/bin/dash
$ dpkg -S /usr/bin/dash
dash: /usr/bin/dash
```

`/bin/sh`만 물었다면 "`dash` 패키지, 정상"에서 끝났을 것입니다. `Exec…`의 첫 단어에서 멈추지 말고 **넘겨받는 명령과 파일**까지 봐야 합니다.

### 패키지 밖은 악성이라는 뜻이 아니다

그림의 4번과 5번은 답이 같습니다. 패키지 기록은 정상인 kubelet과 누군가 방금 넣은 파일을 **구분하지 못합니다.** "패키지 밖"은 판결이 아니라 질문 목록입니다. 정상적으로 패키지 밖에 있는 것은 흔합니다.

- 노드 이미지(AMI)를 만들 때 직접 복사한 프로그램
- user data(서버를 처음 켤 때 넘기는 스크립트)나 그것을 실행하는 프로그램인 cloud-init이 첫 부팅 때 만든 서비스
- 배포 도구나 관리자가 `/usr/local`에 설치한 프로그램
- systemd가 부팅할 때마다 만드는 `/run/systemd/generator`의 유닛

그래서 다음 질문은 "지워도 되나"가 아니라 **이미지, user data, 배포 기록 중 어디에 이것을 넣었다고 적혀 있나**입니다. 같은 이미지로 새로 켠 서버와 견주면 빠르게 좁힐 수 있습니다. 어디에서도 설명을 찾지 못했을 때 할 일은 [블로그의 대응 순서](https://blog.atomai.click/unpackaged-autostart-services/#found)를 따르세요.

## 8. Kubernetes 노드에서

### kubelet도 systemd 서비스다

노드가 켜지면 systemd가 containerd와 kubelet을 시작하고, kubelet이 Pod를 시작합니다. kubelet은 늘 돌아야 하는 프로그램이라 누군가 관리해야 하고, DEB나 RPM으로 설치하면 [systemd가 관리하도록 설정됩니다](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/kubelet-integration/#the-kubelet-drop-in-file-for-systemd). 그래서 노드에서 kubelet의 설정을 찾는 방법은 다른 서비스와 같습니다.

```text
$ systemctl is-active kubelet.service
active
$ dpkg -S /etc/systemd/system/kubelet.service /usr/bin/kubelet
dpkg-query: no path found matching pattern /etc/systemd/system/kubelet.service
dpkg-query: no path found matching pattern /usr/bin/kubelet
```

잘 도는 정상 kubelet인데 두 조각 모두 기록에 없습니다. 패키지 소속인지는 **노드를 만든 방법에 따라 다릅니다.**

| 노드 | kubelet 유닛과 실행 파일 | 근거 |
|---|---|---|
| kind v0.33.0 (Kubernetes v1.37.0) | 둘 다 패키지 밖 | 실습의 출력 |
| EKS 1.35용 Amazon Linux 2023 AMI | 둘 다 패키지 밖 | [블로그의 실측](https://blog.atomai.click/unpackaged-autostart-services/#normal) (1대, 클러스터에 붙이지 않음. 버전은 [실험 계획](https://blog.atomai.click/assets/data/unpackaged-autostart-services/plan.md)) |
| kubeadm 안내대로 DEB, RPM을 설치한 노드 | 패키지 소속일 것으로 예상 | 공식 문서. 직접 확인하지 않음 |

"패키지 밖이면 지운다"는 규칙을 앞의 두 노드에 적용하면 kubelet을 지우게 됩니다.

Bottlerocket은 구조가 다릅니다. 루트 파일 시스템이 읽기 전용이고 `/etc`가 메모리에 있어([보안 기능](https://github.com/bottlerocket-os/bottlerocket/blob/develop/SECURITY_FEATURES.md)), 이 문서의 폴더와 패키지 명령을 그대로 쓸 수 없습니다. 확인하는 방법은 [블로그의 점검 방법](https://blog.atomai.click/unpackaged-autostart-services/#check)에 있습니다.

### 컨테이너 안에는 보통 systemd가 없다

컨테이너를 시작하면 이미지에 적힌 프로그램이 곧바로 PID 1이 됩니다. 앱 이미지에는 대개 systemd가 없고, 있어도 PID 1로 실행하지 않으면 유닛을 읽지 않습니다. 그래서 이미지 안에 `.service` 파일이 있어도 저절로 실행되지 않습니다. kind 노드처럼 일부러 systemd를 PID 1로 띄운 이미지는 예외입니다. 실습에서 띄운 Pod의 안쪽입니다.

```text
$ kubectl exec daemonset/lab-agent -- sh -c 'echo "PID 1: $(cat /proc/1/comm)"; command -v systemctl || echo "no systemctl"'
PID 1: sleep
no systemctl
```

반대 방향의 함정도 있습니다. 컨테이너 안에서 `systemctl`이나 `dpkg`로 조사하면 노드가 아니라 **그 컨테이너**를 조사하게 됩니다. 노드의 자동 실행은 노드에서 봐야 합니다.

### 노드를 바꿔도 DaemonSet이 다시 뜨는 이유

Pod를 시작하게 한 설정은 노드의 디스크가 아니라 **클러스터의 API 서버**에 있습니다. DaemonSet은 노드가 클러스터에 들어오면 그 노드에도 [Pod를 하나 만듭니다](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/). 그래서 노드를 새것으로 바꿔도 다시 뜹니다. 자동 실행 설정이 **어디에 저장되어 있는지**가 교체 뒤의 결과를 정합니다.

| 설정이 있는 곳 | 노드 재부팅 | 새 노드로 교체 |
|---|---|---|
| 노드의 디스크 (`/etc`의 유닛, cron) | 다시 실행 | 사라짐 |
| 노드의 디스크 (static Pod의 매니페스트) | 다시 뜸 | 사라짐 |
| 노드 이미지(AMI)에 든 서비스, user data가 만든 서비스 | 다시 실행 | 다시 생김 |
| 클러스터 (DaemonSet, Deployment) | 다시 뜸 | DaemonSet은 새 노드에도 뜸 |

디스크에 쓸 수 있는 일반 Linux 노드의 경우입니다. 첫 줄과 셋째 줄은 [블로그에서 Amazon Linux 2023으로 쟀고](https://blog.atomai.click/unpackaged-autostart-services/#survive), 마지막 줄의 교체는 실습에서 확인합니다. user data 스크립트 자체는 기본으로 [첫 부팅에만 실행됩니다](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html). 재부팅 뒤에 다시 실행되는 것은 그 스크립트가 만들어 둔 서비스입니다.

둘째 줄의 **static Pod**는 예외적인 Pod입니다. kubelet이 API 서버를 거치지 않고 노드의 폴더(kubeadm은 `/etc/kubernetes/manifests`)에 있는 매니페스트를 [직접 읽어 띄웁니다](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/). 그래서 kubelet의 설정이 가리키는 이 폴더도 자동 실행 폴더입니다.

노드에서 모르는 컨테이너를 찾았다면 먼저 그 Pod를 누가 만들었는지 봅니다.

```text
$ kubectl get pods -A -o custom-columns='NAME:.metadata.name,OWNER:.metadata.ownerReferences[*].kind'
NAME                                                  OWNER
lab-agent-z9d5r                                       DaemonSet
…
coredns-559f6c778d-9wkbp                              ReplicaSet
…
etcd-autostart-lab-control-plane                      Node
…
```

- `DaemonSet`이나 `ReplicaSet`: 클러스터의 설정을 봅니다.
- `Node`: static Pod입니다. 그 노드의 매니페스트 폴더를 봅니다.
- `<none>`: 지금 관리하는 컨트롤러가 없는 Pod입니다. 누군가 직접 만든 경우가 많습니다.

Pod가 아니라면 Docker나 containerd로 직접 띄운 컨테이너일 수 있으니 노드의 유닛과 스크립트로 돌아갑니다.

실행 중인 프로세스의 **행동**을 감시하는 일은 다른 도구의 몫입니다. [런타임 보안](../security/08-runtime-security.md)에서 다룹니다. 여기서 본 "무엇이 저절로 실행되도록 설정되어 있나"라는 목록은 그 감시와 별개로 필요합니다.

## 순서로 정리하기

모르는 프로그램 하나를 끝까지 따라가는 순서입니다.

| 순서 | 질문 | 보는 곳 |
|---|---|---|
| 1 | 어느 유닛이 시작했나 | `systemctl status <PID>` |
| 2 | 그 유닛은 무엇이 부르나 | `systemctl list-dependencies --reverse <유닛>`, `systemctl list-timers --all`, 1번 출력의 `TriggeredBy:` 줄(타이머, 소켓) |
| 3 | 실제로 읽은 설정은 어느 파일인가 | `systemctl cat <유닛>`. 유닛 파일과 drop-in 모두 |
| 4 | 실제로 실행되는 파일은 무엇인가 | `Exec…` 줄 전부. 셸을 부르면 넘겨받는 스크립트까지 |
| 5 | 3과 4의 파일을 누가 넣었고 그대로인가 | 파일마다 소속(`-S`, `-qf`)과 내용(`-V`) |
| 6 | 패키지 밖이면 어디서 왔나 | 이미지, user data, 배포 기록, 담당자 |

처음 장면의 `sleep infinity`에 같은 순서로 답하면 이렇습니다.

1. `lab-clock.service`
2. `multi-user.target.wants/`의 링크
3. `/etc/systemd/system/lab-clock.service`
4. `/usr/local/bin/lab-clock`
5. 둘 다 패키지 밖
6. 실습 단계 3의 명령

**답**: 실습을 하던 사람이 넣고 `enable`한 서비스였습니다. systemd와 패키지 기록은 5번까지만 데려다줍니다. 마지막 답은 "누가 무엇을 했는지" 적힌 기록에서 나왔고, 여기서는 실습 문서가 그 기록입니다. 그런 기록이 없었다면 정상인지 아닌지 아직 모르는 상태입니다.

길이 갈라지는 경우도 있습니다. 1번에서 그 프로그램의 서비스가 아니라 cron 서비스가 나오면 cron의 설정으로, `user@….service` 아래면 그 사용자의 홈 폴더로, 컨테이너면 [Pod를 만든 쪽](#노드를-바꿔도-daemonset이-다시-뜨는-이유)으로 갈라집니다. Amazon Linux 2023에서는 cron 작업이 `session-번호.scope`로 나올 수도 있습니다([pam_systemd(8)](https://www.freedesktop.org/software/systemd/man/latest/pam_systemd.html)). 사람이 로그인해서 실행한 프로그램도 같은 이름을 쓰므로, 사람이 실행했다고 단정하기 전에 cron의 설정을 확인하세요.

이 순서로 다 찾을 수 있는 것은 아닙니다. 이 문서에서 다루지 않은 자동 실행 자리가 더 있습니다. `rc.local`, 부팅할 때마다 도는 cloud-init의 `per-boot` 스크립트, `at` 예약, 셸 시작 파일(`/etc/profile.d`, `.bashrc`), udev 규칙 등입니다. 예를 들어 `per-boot` 스크립트를 거꾸로 따라가면 패키지의 정상 서비스인 cloud-init이 나옵니다. **유닛이 정상이어도 그 프로그램이 읽는 폴더까지** 봐야 합니다. 여러 자리를 한꺼번에 보는 스크립트와 그 한계는 [블로그](https://blog.atomai.click/unpackaged-autostart-services/#check)에 있습니다.

## 확인 질문

서버의 자동 실행을 점검하려고 `rpm -Va`를 실행했습니다. 유닛 파일이나 서비스 프로그램에 관한 줄은 하나도 없습니다. "모르는 자동 실행은 없다"고 보고해도 될까요?

<details>
<summary>정답 보기</summary>

안 됩니다. `rpm -Va`는 패키지가 넣은 파일이 기록과 같은지만 검사합니다. 새로 추가한 유닛과 스크립트는 기록에 없어 출력에도 없습니다. 자동 실행 폴더의 파일과 그 파일이 부르는 실행 파일마다 `rpm -qf`로 소속을 함께 물어야 합니다. 소속이 없는 파일이 나와도 그것만으로 악성은 아니므로 누가 넣었는지 확인합니다.

</details>

## 직접 해 보기

- [systemd 자동 실행과 파일 출처 추적 실습](../labs/basics/07-systemd-autostart-file-origin-lab.md): kind 노드 안에서 서비스를 추가하고, 다시 시작하고, 고친 파일과 추가한 파일의 검사 결과를 비교합니다.
- [퀴즈로 출력 해석하기](../quizzes/basics/07-systemd-autostart-file-origin-quiz.md)
