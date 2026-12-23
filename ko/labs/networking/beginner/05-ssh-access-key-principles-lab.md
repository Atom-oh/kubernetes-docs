# SSH 키 교환과 호스트 키·사용자 키 실습

> **난이도**: 초급
> **예상 소요 시간**: 30분
> **검증 환경**: Docker 25.0.16, 컨테이너 Ubuntu 26.04 LTS(OpenSSH 10.2p1), Linux arm64
> **마지막 업데이트**: 2026년 12월 23일

## 학습 목표

- `ssh -v` 출력에서 키 교환, 호스트 키, 사용자 키가 쓰인 줄을 찾습니다.
- 서버에서 직접 읽은 지문과 접속 화면의 지문, `known_hosts`의 기록을 대조합니다.
- 호스트 키가 바뀌었을 때와 사용자 키가 빠졌을 때, 연결이 각각 어느 단계에서 멈추는지 구분합니다.
- 세 부분을 하나씩 바꿔 나머지 둘은 그대로인지 확인합니다.

각 결과의 이유는 [SSH 키 교환과 호스트 키·사용자 키의 원리](../../../networking/beginner/05-ssh-access-key-principles.md)에서 설명합니다.

## 사전 요구 사항

- [ ] 실행 중인 Docker와 인터넷 연결(이미지와 패키지를 내려받음). `docker version`에 `Server` 항목이 나오면 준비된 것입니다. Docker가 처음이면 [컨테이너 기술 실습](../../basics/03-container-technology-lab.md)을 먼저 보세요.
- [ ] bash. **새로 연 터미널 하나**에서 순서대로 실행합니다. 중간에 터미널을 바꾸면 단계 0의 함수 두 개를 다시 정의해야 합니다.

Linux arm64에서만 실행해 봤습니다. Linux x86_64, macOS, Windows(WSL2)에서는 확인하지 않았습니다.

**여러분의 SSH 설정은 쓰지 않습니다.** 클라이언트와 서버를 모두 컨테이너로 띄우고, 키와 기록도 컨테이너 안에만 만듭니다. 컴퓨터의 `~/.ssh`, ssh-agent, sshd는 읽지도 바꾸지도 않으며 포트도 열지 않습니다.

지문, IP 주소, 컨테이너 ID는 실행할 때마다 다릅니다. **값 자체가 아니라 어느 값끼리 같은지**를 비교하세요.

## 단계 0: 클라이언트와 서버 준비

클라이언트와 서버가 함께 쓸 이미지를 만듭니다. 1분쯤 걸릴 수 있고, 끝나면 이미지 ID 한 줄이 나옵니다.

```bash
docker build -q -t sshkey-lab - <<'EOF'
FROM public.ecr.aws/docker/library/ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssh-server openssh-client \
 && rm -f /etc/ssh/ssh_host_* \
 && useradd -m -s /bin/bash lab
EOF
```

패키지를 설치하면 호스트 키도 자동으로 생깁니다. 이미지에 남겨 두면 이 이미지로 띄운 서버가 모두 **같은 호스트 키**를 갖게 되므로 지웠습니다. 호스트 키는 서버가 시작할 때 `ssh-keygen -A`로 만듭니다.

외부와 연결되지 않는 전용 네트워크에 두 컨테이너를 띄웁니다.

```bash
docker network create --internal sshkey-lab
docker run -d --init --name sshkey-lab-server \
  --network sshkey-lab --network-alias server --hostname server sshkey-lab \
  sh -c 'mkdir -p /run/sshd && ssh-keygen -A && exec /usr/sbin/sshd -D -e \
    -o LogLevel=VERBOSE -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no'
docker run -d --init --name sshkey-lab-client \
  --network sshkey-lab --hostname client --user lab --workdir /home/lab sshkey-lab \
  sleep infinity
```

명령을 어느 컴퓨터에서 실행하는지 드러나도록 함수를 두 개 만듭니다. `on_server`는 서버 앞에 앉아 콘솔을 쓰는 것과 같습니다. SSH를 거치지 않으므로, 서버의 진짜 지문을 확인하는 **믿을 수 있는 경로**가 됩니다.

```bash
on_client() { docker exec sshkey-lab-client "$@"; }
on_server() { docker exec sshkey-lab-server "$@"; }
on_client ssh -V
```

```text
OpenSSH_10.2p1 Ubuntu-2ubuntu3.8, OpenSSL 3.5.5 27 Jan 2026
```

## 단계 1: 실험용 사용자 키 만들기

클라이언트에서 키 한 쌍을 만듭니다. `-N ''`는 암호문구를 비운다는 뜻으로, **곧 버릴 실험용 키라서** 씁니다. 실제로 쓸 키에는 암호문구를 설정하세요([SSH로 원격 접속하기](../../../networking/beginner/05-ssh-access.md)).

```bash
on_client ssh-keygen -q -t ed25519 -N '' -C lab-user-key -f id_ed25519
on_client ls
on_client ssh-keygen -lf id_ed25519.pub
```

```text
id_ed25519
id_ed25519.pub
256 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q lab-user-key (ED25519)
```

`id_ed25519`가 개인 키, `id_ed25519.pub`이 공개 키입니다. 마지막 줄은 **사용자 키의 지문**입니다. 단계 2에서 다시 만나니 앞 몇 글자를 기억해 두세요.

공개 키만 서버의 `authorized_keys`에 넣습니다. 실제 서버라면 `ssh-copy-id`나 관리 도구가 하는 일입니다.

```bash
on_server install -d -m 700 -o lab -g lab /home/lab/.ssh
on_client cat id_ed25519.pub | docker exec -i sshkey-lab-server \
  sh -c 'cd /home/lab/.ssh && cat >> authorized_keys && chown lab: authorized_keys && chmod 600 authorized_keys'
on_server ls /home/lab/.ssh
on_server ssh-keygen -lf /home/lab/.ssh/authorized_keys
```

```text
authorized_keys
256 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q lab-user-key (ED25519)
```

서버로 간 것은 공개 키 한 줄입니다. 지문이 클라이언트의 사용자 키와 같고, 개인 키 파일은 없습니다.

접속 설정은 전용 파일에 적고 매번 `-F lab.conf`로 지정합니다. `-F`를 쓰면 `~/.ssh/config`와 시스템 전체 설정을 읽지 않습니다.

```bash
docker exec -i sshkey-lab-client sh -c 'cat > lab.conf' <<'EOF'
Host server
  User lab
  IdentitiesOnly yes
  IdentityAgent none
  PreferredAuthentications publickey
  UserKnownHostsFile /home/lab/known_hosts
  GlobalKnownHostsFile /dev/null
  StrictHostKeyChecking ask
EOF
```

| 설정 | 이 실습에서 하는 일 |
|---|---|
| `IdentitiesOnly yes`, `IdentityAgent none` | `-i`로 지정한 키만 내밀게 함. 다른 키로 로그인되고도 성공으로 착각하는 일을 막음 |
| `UserKnownHostsFile`, `GlobalKnownHostsFile` | 서버 기록을 실습 파일에서만 읽고 씀 |
| `StrictHostKeyChecking ask` | 모르는 서버면 물어보고, 기록과 다르면 거부함. OpenSSH의 기본값 |

## 단계 2: `ssh -v`에서 세 부분 찾기

접속하기 **전에** 서버 콘솔에서 호스트 키의 지문을 읽어 둡니다.

```bash
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 root@server (ED25519)
```

이제 처음으로 접속합니다. `-v`는 진행 과정을 자세히 출력하고, `-E first.log`는 그 출력을 파일에 모읍니다. 질문에 답해야 하는 명령은 `docker exec -it`로 실행합니다.

```bash
docker exec -it sshkey-lab-client \
  ssh -v -E first.log -F lab.conf -i id_ed25519 server whoami
```

질문이 나오면 `yes` 대신 **방금 서버 콘솔에서 읽은 `SHA256:…` 지문을 붙여 넣으세요.** 서버가 보낸 지문과 똑같을 때만 ssh가 접속을 계속합니다. 눈으로 비교하다 놓치는 일이 없습니다.

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])? SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
lab
```

마지막 줄 `lab`은 서버에서 실행한 `whoami`의 결과입니다. 로그인됐습니다. 서버를 기록에 추가했다는 `Permanently added` 안내는 `-E` 때문에 화면 대신 파일에 들어갔습니다. 기록에서 중요한 줄만 뽑습니다.

```bash
on_client grep -E 'remote software|kex: (algorithm|host key)|Server host key|NEWKEYS received|Offering|accepts key|Authenticated' first.log
```

```text
debug1: Remote protocol version 2.0, remote software version OpenSSH_10.2p1 Ubuntu-2ubuntu3.8
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: kex: host key algorithm: ssh-ed25519
debug1: Server host key: ssh-ed25519 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
debug1: SSH2_MSG_NEWKEYS received
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
Authenticated to server ([172.26.0.2]:22) using "publickey".
```

위에서 아래로 연결 순서와 같습니다.

| 줄 | 뜻 | 부분 |
|---|---|---|
| `Remote protocol version` | 상대의 버전 확인 | 협상 |
| `kex: algorithm` | 고른 키 교환 방식 | **키 교환** |
| `kex: host key algorithm` | 고른 호스트 키 서명 방식 | **호스트 키** |
| `Server host key` | 서버가 보낸 호스트 키의 지문 | **호스트 키** |
| `SSH2_MSG_NEWKEYS received` | 서버가 보내는 내용은 여기서부터 새 세션 키로 암호화됨 | 키 교환의 결과 |
| `Offering public key` | 내 공개 키를 받아 주는지 물음 | **사용자 키** |
| `Server accepts key` | 허용 목록에 있다는 답. 아직 로그인 전 | **사용자 키** |
| `Authenticated to` | 서명까지 확인되어 로그인됨 | **사용자 키** |

지문은 두 가지입니다. `Server host key`의 지문은 단계 2 첫머리에서 서버 콘솔로 읽은 값과, `Offering public key`의 지문은 단계 1의 사용자 키와 같아야 합니다.

## 단계 3: `known_hosts` 기록과 지문 대조

지문이 맞다고 답했으므로 ssh가 서버의 호스트 공개 키를 기록했습니다.

```bash
on_client cat known_hosts
on_client ssh-keygen -lf known_hosts
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
server ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAzrgJuFTSoVSQeZlhfO/ZBdFXY2nCqO/wQaBLVhrO2d
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 server (ED25519)
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 root@server (ED25519)
```

첫 줄은 "`server`라는 이름의 서버는 이 공개 키를 쓴다"는 기록입니다. 아래 두 줄의 지문이 같습니다. 지문은 공개 키를 해시로 줄인 값이라, 같으면 같은 키로 볼 수 있습니다. 평소 쓰는 `~/.ssh/known_hosts`에서는 서버 이름이 해시로 가려져 있을 수 있습니다. 그때는 `ssh-keygen -F 서버이름`으로 찾습니다.

다시 접속하면 묻지 않습니다.

```bash
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 | grep -E 'Server host key|is known|Authenticated'
```

```text
debug1: Server host key: ssh-ed25519 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
debug1: Host 'server' is known and matches the ED25519 host key.
Authenticated to server ([172.26.0.2]:22) using "publickey".
```

`is known and matches`는 서버가 보낸 키를 기록과 비교해 통과시켰다는 뜻입니다.

## 단계 4: 호스트 키를 바꿔 경고 보기

서버를 다시 설치한 상황을 만듭니다. 호스트 키를 지우고 서버를 재시작하면 `ssh-keygen -A`가 새로 만듭니다.

```bash
on_server rm /etc/ssh/ssh_host_ed25519_key /etc/ssh/ssh_host_ed25519_key.pub
docker restart -t 2 sshkey-lab-server
sleep 2
on_client ssh -v -E changed.log -F lab.conf -i id_ed25519 server true
echo "exit code: $?"
```

```text
sshkey-lab-server
exit code: 255
```

기록에는 이유가 남아 있습니다.

```bash
on_client grep -v '^debug1' changed.log
echo "--- Offering: $(on_client grep -c 'Offering public key' changed.log)"
```

```text
@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
@    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
IT IS POSSIBLE THAT SOMEONE IS DOING SOMETHING NASTY!
Someone could be eavesdropping on you right now (man-in-the-middle attack)!
It is also possible that a host key has just been changed.
The fingerprint for the ED25519 key sent by the remote host is
SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40.
Please contact your system administrator.
Add correct host key in /home/lab/known_hosts to get rid of this message.
Offending ED25519 key in /home/lab/known_hosts:1
  remove with:
  ssh-keygen -f '/home/lab/known_hosts' -R 'server'
Host key for server has changed and you have requested strict checking.
Host key verification failed.
--- Offering: 0
```

경고는 두 가지 가능성을 함께 말합니다. 누군가 중간에 끼어들었거나 호스트 키가 정말 바뀐 것입니다. **ssh는 둘을 구분하지 못합니다.** 마지막 줄의 0은 내 공개 키를 내밀기도 전에 멈췄다는 뜻입니다.

구분하는 방법은 서버 콘솔에서 지문을 다시 읽는 것입니다.

```bash
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
256 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40 root@server (ED25519)
```

경고에 나온 지문과 같습니다. 방금 우리가 바꾼 키가 맞습니다. **확인한 다음에** 옛 기록만 지웁니다.

```bash
on_client ssh-keygen -R server -f known_hosts
```

```text
# Host server found: line 1
known_hosts updated.
Original contents retained as known_hosts.old
```

`-f known_hosts`를 빼면 `~/.ssh/known_hosts`를 고치니 주의하세요. 다시 접속하고, 질문에는 방금 읽은 **새 지문**을 붙여 넣습니다.

```bash
docker exec -it sshkey-lab-client ssh -F lab.conf -i id_ed25519 server whoami
```

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])? SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
Warning: Permanently added 'server' (ED25519) to the list of known hosts.
lab
```

<details>
<summary>지문을 확인할 수 없는 서버라면</summary>

기록을 지우지 말고 멈추세요. 서버 관리자에게 호스트 키를 바꿨는지 묻고, 새 지문을 SSH가 아닌 다른 경로로 받습니다. 확인을 끄는 설정(`StrictHostKeyChecking no`)은 경고를 해결하지 않습니다. 가짜 서버를 걸러 낼 수단을 없앨 뿐입니다.

</details>

## 단계 5: `authorized_keys`에서 키를 빼고 넣기

이번에는 반대쪽 목록을 바꿉니다. 서버의 `authorized_keys`를 비우고 접속합니다.

```bash
on_server cp -p /home/lab/.ssh/authorized_keys /home/lab/.ssh/saved_keys
on_server truncate -s 0 /home/lab/.ssh/authorized_keys
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 |
  grep -E 'is known|NEWKEYS received|Offering|accepts key|Authenticated|Permission denied'
```

```text
debug1: Host 'server' is known and matches the ED25519 host key.
debug1: SSH2_MSG_NEWKEYS received
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
lab@server: Permission denied (publickey).
```

단계 4와 멈춘 곳이 다릅니다. 호스트 키 확인을 통과했고 `NEWKEYS`까지 끝났습니다. **내 사용자 키가 거부됐는데도 암호화된 통로는 이미 만들어져 있습니다.** 통신을 암호화하는 것이 사용자 키가 아니라는 증거입니다. `Offering`은 있는데 `Server accepts key`가 없으니, 서버가 이 공개 키를 허용하지 않은 것입니다.

키를 되돌리고 다시 접속합니다.

```bash
on_server mv /home/lab/.ssh/saved_keys /home/lab/.ssh/authorized_keys
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 |
  grep -E 'Offering|accepts key|Authenticated|Permission denied'
docker logs sshkey-lab-server 2>&1 | grep 'Accepted publickey' | tail -n 1
```

```text
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
Authenticated to server ([172.26.0.2]:22) using "publickey".
Accepted publickey for lab from 172.26.0.3 port 42602 ssh2: ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q
```

마지막 줄은 서버의 로그입니다. 어느 계정에 어떤 지문의 키로 들어왔는지 남습니다. 단계 1의 사용자 키 지문과 같습니다.

## 단계 6: 세 부분을 하나씩 바꾸기

세 부분만 뽑아 보여 주는 함수를 만들고 지금 상태를 봅니다.

```bash
show_three() {
  on_client ssh -v -F lab.conf "$@" server true 2>&1 |
    grep -E 'kex: algorithm|Server host key|accepts key|^\*\*|IDENTIFICATION|Offending|verification failed|Permission denied'
}
show_three -i id_ed25519
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

**키 교환만 바꾸기.** 서버가 `curve25519-sha256` 하나만 제시하게 설정합니다. 클라이언트의 명령은 그대로입니다.

```bash
on_server sh -c 'echo "KexAlgorithms curve25519-sha256" > /etc/ssh/sshd_config.d/10-lab.conf'
docker restart -t 2 sshkey-lab-server
sleep 2
show_three -i id_ed25519
```

```text
sshkey-lab-server
debug1: kex: algorithm: curve25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
** WARNING: connection is not using a post-quantum key exchange algorithm.
** This session may be vulnerable to "store now, decrypt later" attacks.
** The server may need to be upgraded. See https://openssh.com/pq.html
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

클라이언트가 원하던 첫 번째 방식을 서버가 제시하지 않자, 양쪽이 모두 지원하는 다른 방식을 골랐습니다. 호스트 키와 사용자 키의 지문은 그대로입니다. `**`로 시작하는 세 줄은 OpenSSH 10.1부터 나오는 안내로, 원리 문서의 [양자내성 절](../../../networking/beginner/05-ssh-access-key-principles.md#post-quantum)에서 설명합니다. 설정을 되돌립니다.

```bash
on_server rm /etc/ssh/sshd_config.d/10-lab.conf
docker restart -t 2 sshkey-lab-server
sleep 2
```

**호스트 키만 바꾸기.** 서버에는 `ssh-keygen -A`가 만든 ECDSA 호스트 키도 있습니다. 클라이언트가 이 종류만 받겠다고 해 봅니다.

```bash
show_three -i id_ed25519 -o HostKeyAlgorithms=ecdsa-sha2-nistp256
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ecdsa-sha2-nistp256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM
@    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
Offending ED25519 key in /home/lab/known_hosts:1
Host key verification failed.
```

서버를 바꾸지 않았는데 단계 4와 같은 경고가 나왔습니다. `Offending ED25519 key`가 단서입니다. `known_hosts`에는 `server`의 ED25519 키만 있는데 서버가 ECDSA 키를 보냈습니다. 호스트 키는 **종류마다 따로** 확인하고 기록해야 합니다.

이번에는 질문에 답하는 대신, 믿을 수 있는 경로인 서버 콘솔에서 공개 키를 읽어 직접 기록합니다.

```bash
echo "server $(on_server cat /etc/ssh/ssh_host_ecdsa_key.pub)" |
  docker exec -i sshkey-lab-client sh -c 'cat >> known_hosts'
on_client ssh-keygen -lf known_hosts
show_three -i id_ed25519 -o HostKeyAlgorithms=ecdsa-sha2-nistp256
```

```text
256 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40 server (ED25519)
256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM root@server (ECDSA)
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ecdsa-sha2-nistp256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

`Server host key`만 달라졌습니다.

**사용자 키만 바꾸기.** ECDSA 사용자 키를 새로 만들어 서버에 더하고, 이 키로 접속합니다.

```bash
on_client ssh-keygen -q -t ecdsa -N '' -C lab-user-key-2 -f id_ecdsa
on_client cat id_ecdsa.pub | docker exec -i sshkey-lab-server \
  sh -c 'cat >> /home/lab/.ssh/authorized_keys'
show_three -i id_ecdsa
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
debug1: Server accepts key: id_ecdsa ECDSA SHA256:Yc3QrDWaZnb/Li4qHTe8DzB8vZ7E8HkIWrguG7sHvwg explicit
```

이번에는 `Server accepts key`만 달라졌습니다. 지금까지의 결과를 모으면 다음과 같습니다.

| 바꾼 것 | 키 교환 | 호스트 키 | 사용자 키 |
|---|---|---|---|
| 없음 | `mlkem768x25519-sha256` | ED25519 | ED25519 |
| 서버의 `KexAlgorithms` | **`curve25519-sha256`** | ED25519 | ED25519 |
| 클라이언트의 `HostKeyAlgorithms` | `mlkem768x25519-sha256` | **ECDSA** | ED25519 |
| `-i`로 고른 키 | `mlkem768x25519-sha256` | ED25519 | **ECDSA** |

한 부분을 보고 나머지를 짐작할 수 없습니다. 세 줄을 따로 확인하세요.

## 단계 7: 정리

키와 기록은 모두 컨테이너 안에 있으므로 컨테이너를 지우면 함께 사라집니다. 이 실습에서 만든 이름만 지웁니다.

```bash
docker rm -f sshkey-lab-client sshkey-lab-server
docker network rm sshkey-lab
docker image rm sshkey-lab
unset -f on_client on_server show_three
docker ps -a --filter name=sshkey-lab --format '{{.Names}}'
docker network ls --filter name=sshkey-lab --format '{{.Name}}'
```

마지막 두 명령이 아무것도 출력하지 않으면 끝입니다. 내려받은 Ubuntu 이미지와 Docker 빌드 캐시는 다른 작업에서도 쓸 수 있어 남겨 둡니다.

## 막혔을 때

| 증상 | 볼 곳 |
|---|---|
| `Conflict. The container name … is already in use` | 이전 실습이 남아 있습니다. 단계 7을 실행하고 단계 0부터 다시 합니다 |
| `Could not resolve hostname server` | `docker ps`에 서버가 없으면 `docker logs sshkey-lab-server`를 봅니다 |
| `Connection refused` | 재시작 직후입니다. 몇 초 뒤 다시 합니다 |
| `Permission denied (publickey)`가 단계 2에서 나옴 | 단계 1의 공개 키 등록을 빠뜨리지 않았는지 `on_server ssh-keygen -lf /home/lab/.ssh/authorized_keys`로 확인합니다 |
| 붙여 넣은 뒤 `Please type 'yes', 'no' or the fingerprint` | 지문이 서로 다릅니다. `SHA256:`부터 끝까지 복사했는지, ED25519 지문인지 확인합니다 |

## 검증 범위

이 문서의 `bash` 블록을 2026년 12월 23일에 위 검증 환경에서 처음부터 끝까지 순서대로 실행하고 그 출력을 옮겼습니다. 지문을 묻는 두 곳에는 바로 앞 단계의 출력에서 읽은 지문을 넣었습니다. Ubuntu 패키지가 업데이트되면 OpenSSH의 세부 버전과 문구가 달라질 수 있습니다.

## 다음 단계

- [퀴즈로 출력과 증상 해석하기](../../../quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md)
- [SSH로 원격 접속하기](../../../networking/beginner/05-ssh-access.md): VM 두 대에서 실제 로그인 정책까지 바꿉니다.
