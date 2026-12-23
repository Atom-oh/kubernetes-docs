# SSH 키 교환과 호스트 키·사용자 키의 원리

> **지원 버전**: OpenSSH 10.2(실습 기준). 원리는 SSH 프로토콜 2.0 공통
> **마지막 업데이트**: 2026년 12월 23일

[SSH로 원격 접속하기](05-ssh-access.md) | [과정](README.md) | [실습](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md) | [퀴즈](../../quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md)

`ssh 서버`를 한 번 실행하면 공개 키 암호가 세 번 쓰입니다. 셋 다 "키"라고 부르지만 지키는 것이 다릅니다.

| 부분 | 답하는 질문 | 지키는 것 |
|---|---|---|
| **키 교환** | 엿듣는 사람이 내용을 읽을 수 있나? | 통신 내용 |
| **호스트 키** | 상대가 정말 그 서버인가? | 서버의 신원 |
| **사용자 키** | 접속하려는 사람이 허용된 사용자인가? | 계정에 들어올 권한 |

이 문서를 읽고 나면 `ssh -v`의 출력에서 세 부분을 찾고, 접속이 실패했을 때 어느 부분에서 멈췄는지 말할 수 있습니다. 서버를 준비하고 키를 등록하는 절차는 [SSH로 원격 접속하기](05-ssh-access.md)에 있습니다.

## 먼저 알아둘 것: 서명과 지문

- **키 쌍**은 함께 만들어지는 개인 키와 공개 키입니다. 개인 키는 주인만 갖고, 공개 키는 누구에게 보여도 됩니다.
- **서명**은 개인 키로 만들고 공개 키로 확인합니다. 확인에 성공하면 "이 공개 키의 짝을 가진 쪽이 이 내용에 서명했다"는 뜻입니다. 이때 개인 키는 상대에게 보내지 않습니다.
- **지문**은 공개 키를 해시로 줄인 짧은 값입니다(`SHA256:…`). 긴 공개 키 대신 비교할 때 씁니다.
- 키에는 ED25519, ECDSA, RSA 같은 **종류**가 있습니다. 서명 방식의 이름입니다. `curve25519`는 이름이 비슷하지만 키 교환 방식입니다.

SSH의 호스트 키와 사용자 키는 둘 다 **서명용**입니다. 내용을 암호화하는 데 쓰이지 않습니다.

## 연결 순서

![SSH 연결의 네 단계. 1 협상에서는 양쪽이 버전과 알고리즘 목록을 주고받는다. 2 키 교환에서는 임시 키의 공개 값만 주고받아 같은 세션 키를 계산한다. 3 서버 확인에서는 서버가 호스트 개인 키로 서명하고 클라이언트가 known_hosts와 비교한다. 여기서부터 세션 키로 암호화된다. 4 로그인에서는 클라이언트가 사용자 개인 키로 서명하고 서버가 authorized_keys와 비교한다.](../../.gitbook/assets/ko-networking-beginner-05-ssh-access-key-principles-0.svg)

그림에서는 2와 3을 나눴지만, 서버는 임시 키의 공개 값과 호스트 공개 키, 서명을 **한 번의 답장에** 함께 보냅니다([RFC 4253 8절](https://www.rfc-editor.org/rfc/rfc4253#section-8)).

## 1. 버전과 알고리즘 협상

TCP로 연결되면 양쪽은 먼저 자기 버전을 알립니다. 이어서 지원하는 알고리즘 목록을 주고받습니다. 목록은 키 교환, 호스트 키, 암호화 방식처럼 **항목마다 따로** 있습니다.

고르는 규칙은 단순합니다. **클라이언트의 목록을 앞에서부터 보면서, 서버도 지원하는 첫 번째 것**을 씁니다([RFC 4253 7.1절](https://www.rfc-editor.org/rfc/rfc4253#section-7.1)). 겹치는 것이 하나도 없으면 접속은 여기서 끝나고 `no matching key exchange method found` 같은 오류가 납니다. 비밀번호나 키를 확인하기 한참 전의 일입니다.

```text
debug1: kex: algorithm: mlkem768x25519-sha256      ← 고른 키 교환 방식
debug1: kex: host key algorithm: ssh-ed25519       ← 고른 호스트 키 서명 방식
```

`kex`는 key exchange의 줄임말입니다. 사용자 키의 종류는 여기서 정하지 않고 4단계에서 따로 맞춥니다.

## 2. 키 교환: 세션 키 만들기

이제 통신을 암호화할 비밀이 필요합니다. 그런데 비밀을 그대로 보내면 엿듣는 사람도 알게 됩니다. 키 교환은 **비밀을 보내지 않고 양쪽이 같은 비밀을 만드는** 방법입니다.

1. 클라이언트와 서버가 이번 연결에만 쓸 임시 키를 각자 만듭니다.
2. 임시 키에서 공개해도 되는 값만 상대에게 보냅니다.
3. 각자 자기의 비밀 값과 상대의 공개 값을 합쳐 계산하면 같은 결과가 나옵니다. 공개 값만 본 사람은 이 결과를 구할 수 없습니다.

이것은 고전 방식인 디피-헬먼 계열의 설명입니다. 요즘 기본값인 `mlkem768x25519-sha256`은 여기에 다른 방식(ML-KEM)을 하나 더해 두 결과를 섞습니다. 계산은 달라도 양쪽만 아는 비밀이 남는다는 결과는 같습니다.

이 비밀에서 **세션 키**가 나옵니다. 세션 키는 실제로 통신을 암호화하는 키이고, 보내는 방향마다 따로 있습니다. 연결이 끝나면 버립니다.

임시 키를 쓰는 덕분에 얻는 것이 있습니다. 나중에 서버의 호스트 개인 키나 여러분의 사용자 개인 키가 유출되어도, 그것만으로 **예전에 녹화해 둔 통신을 풀 수는 없습니다**. 이 성질을 순방향 비밀성(forward secrecy)이라고 합니다([RFC 4251 9.3.7절](https://www.rfc-editor.org/rfc/rfc4251#section-9.3.7)).

### 키 교환만으로는 부족한 이유

키 교환은 상대가 **누구인지** 알려 주지 않습니다. 중간에 끼어든 사람이 여러분과 한 번, 서버와 한 번 키를 교환하면 양쪽 모두 암호화된 채로 내용이 새어 나갑니다. 그래서 3단계가 필요합니다.

## 3. 호스트 키: 서버 확인

서버는 처음 설치될 때 만든 **호스트 키**를 계속 갖고 있습니다. 보통 종류마다 한 쌍씩 있고, 협상에서 고른 종류를 씁니다. 키 교환의 답장에 호스트 공개 키와 서명을 함께 보냅니다. 서명한 내용은 양쪽의 버전, 알고리즘 목록, 호스트 공개 키, 임시 공개 값, 방금 만든 비밀을 모두 묶은 해시입니다.

클라이언트는 두 가지를 확인합니다.

1. **서명이 맞는가?** 상대가 이 호스트 키의 개인 키를 갖고 있고, **바로 이 키 교환**에 참여했다는 증거입니다. 중간에 끼어든 사람은 양쪽과 서로 다른 임시 값을 쓰므로 진짜 서버의 서명을 가져다 쓸 수 없습니다.
2. **이 키가 내가 아는 그 서버의 것인가?** 서명만으로는 알 수 없습니다. 가짜 서버도 자기 키로는 올바르게 서명합니다. 그래서 클라이언트는 `known_hosts`의 기록과 비교합니다.

### 첫 접속에서는 무엇을 믿나

처음 가는 서버는 기록이 없습니다. ssh가 여러분에게 묻습니다.

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])?
```

확인 없이 `yes`를 치면 **이번 한 번은 그냥 믿고, 다음부터 같은 키인지 비교하겠다**는 뜻이 됩니다. 이것을 TOFU(trust on first use)라고 부릅니다. 엿듣기만 하는 사람은 여전히 막지만, 하필 첫 접속에 누군가 끼어 있었다면 가짜 서버의 키를 기록하게 됩니다.

이 틈은 지문을 **SSH가 아닌 다른 경로**로 미리 받아 두면 메울 수 있습니다. 서버 콘솔에서 읽거나, 관리자가 알려 준 값을 씁니다. 질문의 `[fingerprint]` 자리에 그 지문을 붙여 넣으면 서버가 보낸 것과 같을 때만 접속합니다. 같은 네트워크 경로로 `ssh-keyscan`을 실행해 얻은 값은 근거가 되지 못합니다. 끼어든 사람이 있다면 그 답도 바꿀 수 있기 때문입니다.

### 호스트 키가 바뀌었을 때

기록과 다른 키가 오면 ssh는 `REMOTE HOST IDENTIFICATION HAS CHANGED!`라고 경고하고 접속을 멈춥니다. 가능한 이유는 여러 가지입니다.

- 서버를 다시 설치했거나 호스트 키를 새로 만들었습니다.
- 같은 이름이나 IP를 다른 서버가 쓰게 됐습니다. 클라우드에서 흔합니다.
- 서버는 그대로인데 `known_hosts`에 없는 **종류**의 호스트 키가 왔습니다. 이때 `Offending ED25519 key`처럼 기록된 키의 종류가 함께 나옵니다.
- 누군가 중간에 끼어들었습니다.

**ssh는 이 가운데 무엇인지 모릅니다.** 구분은 사람이 합니다. 먼저 다른 경로로 새 지문을 확인하고, 맞을 때만 `ssh-keygen -R 서버이름`으로 옛 기록을 지웁니다. 확인을 건너뛰고 기록부터 지우거나 `StrictHostKeyChecking no`로 검사를 끄면, 경고가 막아 주던 경우까지 그냥 통과시킵니다.

확인이 끝나면 양쪽은 세션 키를 쓰기 시작합니다. `ssh -v`에서는 `SSH2_MSG_NEWKEYS` 줄이 그 지점입니다. 여기까지 **사용자 키는 서버로 보내지 않았습니다**. 출력 앞부분의 `identity file` 줄은 내 컴퓨터에서 키 파일을 찾아본 기록일 뿐입니다. `type -1`은 그 파일에서 공개 키를 읽지 못했다는 뜻으로, 파일이 없을 때도 나옵니다.

## 4. 사용자 키: 암호화된 통로에서 로그인

이제 서버가 확인할 차례입니다. OpenSSH의 `ssh`는 보통 다음 순서로 진행합니다([RFC 4252 7절](https://www.rfc-editor.org/rfc/rfc4252#section-7)).

1. 클라이언트가 공개 키를 보내며 묻습니다. "이 키로 로그인해도 되나요?" → `Offering public key`
2. 서버가 그 계정의 `authorized_keys`에서 찾아 답합니다. "네, 증명해 보세요." → `Server accepts key`
3. 클라이언트가 개인 키로 서명해 보냅니다. 서명하는 내용에는 이번 연결의 **세션 식별자**와 계정 이름이 들어갑니다.
4. 서버가 공개 키로 서명을 확인합니다. → `Authenticated to`

세션 식별자는 2단계의 키 교환에서 나온 값이라 연결마다 다릅니다. 그래서 가짜 서버가 여러분의 서명을 받아 다른 서버에 다시 내밀어도 통하지 않습니다. 비밀번호 로그인과 다른 점입니다. 비밀번호는 암호화된 통로로 가긴 하지만 상대 서버가 그대로 받아 봅니다.

## 자주 하는 오해

**"사용자 키가 통신을 암호화한다."** 아닙니다. 암호화는 2단계에서 만든 세션 키가 합니다. 비밀번호로 로그인해도 통신은 똑같이 암호화됩니다. [실습 단계 5](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md)에서는 사용자 키가 거부된 접속에서도 암호화가 먼저 시작된 것을 볼 수 있습니다.

**"로그인할 때 개인 키를 서버에 보낸다."** 아닙니다. 서버로 가는 것은 공개 키와 서명입니다. 누군가 개인 키 파일을 달라고 하거나 서버에 올리라고 하면 잘못된 안내입니다.

**"`known_hosts`와 `authorized_keys`는 비슷한 파일이다."** 방향이 반대입니다.

| | `known_hosts` | `authorized_keys` |
|---|---|---|
| 있는 곳 | 클라이언트의 `~/.ssh/known_hosts` | 서버 계정의 `~/.ssh/authorized_keys` |
| 들어 있는 것 | 서버의 **호스트 공개 키** | 사용자의 **사용자 공개 키** |
| 확인하는 쪽 → 대상 | 클라이언트 → 서버 | 서버 → 사용자 |
| 비어 있으면 | 처음 보는 서버라고 물음 | `Permission denied (publickey)` |

둘 다 공개 키만 담지만 **아무나 고칠 수 있으면 안 됩니다.** `authorized_keys`에 한 줄을 넣을 수 있는 사람은 그 계정으로 로그인할 수 있습니다.

## 증상으로 멈춘 단계 찾기

| 화면이나 `ssh -v`에 보이는 것 | 멈춘 단계 | 먼저 볼 것 |
|---|---|---|
| `no matching key exchange method found` | 1. 협상 | 양쪽이 지원하는 키 교환 목록 |
| `The authenticity of host … can't be established` | 3. 서버 확인 | 다른 경로로 받은 지문 |
| `REMOTE HOST IDENTIFICATION HAS CHANGED!` | 3. 서버 확인 | 새 지문과 바뀐 이유. `Offending` 뒤의 키 종류 |
| `Offering`이 없이 `Permission denied (publickey)` | 4. 로그인 | 클라이언트가 내밀 키를 찾았는지(`-i` 경로, 설정) |
| `Offering`은 있고 `Server accepts key`가 없음 | 4. 로그인 | 서버의 계정과 `authorized_keys`, 파일 권한, 허용하는 키 종류 |

마지막 경우 클라이언트는 거부된 이유를 알 수 없습니다. 이유는 서버 쪽에서 찾아야 하고, 로그 수준(`LogLevel`)을 `VERBOSE` 이상으로 올려야 보일 때도 있습니다. 비밀번호 로그인도 허용하는 서버라면 바로 거부되지 않고 비밀번호를 물을 수 있습니다.

## 양자내성: 세 부분은 따로 바뀐다 {#post-quantum}

충분히 큰 양자컴퓨터가 나오면 지금 널리 쓰는 공개 키 암호를 풀 수 있습니다. 아직 그런 컴퓨터는 없습니다. SSH는 새 방식으로 옮겨 가는 중이고, **세 부분은 각각 따로 바뀝니다.**

| 부분 | 양자내성 방식의 예 | OpenSSH가 기본으로 켠 버전 | 급한가 |
|---|---|---|---|
| 키 교환 | `mlkem768x25519-sha256` | 양자내성 방식은 9.0부터 기본. 이 방식은 9.9부터 켜졌고 10.0부터 첫 번째 선택 | 먼저 |
| 호스트 키, 사용자 키 | `ssh-mldsa44-ed25519` | 10.6 | 나중에 |

**키 교환을 먼저 바꾸는 이유는 저장 후 해독(store now, decrypt later) 때문입니다.** 오늘 녹화한 통신을 보관했다가 나중에 풀 수 있으므로, 지금 하는 통신은 지금 바꿔야 지켜집니다. OpenSSH 10.1부터는 키 교환이 고전 방식이면 `connection is not using a post-quantum key exchange algorithm`이라고 알려 줍니다. 당장 접속을 끊으라는 뜻이 아닙니다. 서버의 OpenSSH가 오래됐거나 설정에서 양자내성 방식이 빠졌으니 확인하라는 안내입니다.

**서명 키는 그만큼 급하지 않습니다.** 서명은 접속하는 순간에만 확인합니다. 미래에 서명을 위조할 수 있게 되어도 이미 끝난 접속에 끼어들 수는 없습니다. 그런 컴퓨터가 나오기 전까지 옮기면 됩니다([OpenSSH의 설명](https://www.openssh.org/pq.html)).

[이 주제를 EC2에서 측정한 블로그 글](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/)에 세 부분이 따로 움직인 실제 사례가 있습니다. Amazon Linux 2023(OpenSSH 9.9p1, t4g.small) 서버 한 대에서 암호화 정책을 바꾸자 키 교환이 `curve25519-sha256`에서 `mlkem768x25519-sha256`으로 바뀌었습니다. 호스트 키는 그대로 `ssh-ed25519`였고, 양자내성 사용자 키는 바꾼 뒤에도 허용 목록에 없었습니다([측정 원본](https://github.com/Atom-oh/tech-blog/blob/9f41d92/assets/data/ec2-post-quantum-ssh-login-key/measured/al2023-kex.txt)).

EC2에 새 키를 등록하는 길과 막히는 곳은 블로그의 [등록 경로](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/#routes)를, 지금 바꿀 것과 기다릴 것은 [판단표](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/#decision)를 보세요.

## 확인 질문

동료가 새 노트북을 받아 사용자 개인 키만 안전하게 옮겼습니다. `known_hosts`는 옮기지 않았습니다. 평소 쓰던 서버에 접속하면 무엇이 달라질까요?

<details>
<summary>정답 보기</summary>

서버의 호스트 키를 처음 보는 것처럼 물어봅니다. 새 노트북에는 그 서버의 기록이 없기 때문입니다. 지문을 확인하고 답하면 로그인은 됩니다. 서버의 `authorized_keys`에는 이 사용자 키가 그대로 있습니다. 두 파일이 서로 다른 방향의 확인이라는 것이 여기서 드러납니다.

</details>

## 직접 해 보기

- [SSH 키 교환과 호스트 키·사용자 키 실습](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md): 컨테이너 두 개로 `ssh -v`를 읽고, 호스트 키와 `authorized_keys`를 바꿔 봅니다.
- [퀴즈로 출력과 증상 해석하기](../../quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md)

## 이 문서의 범위

공개 키로 로그인하는 SSH 연결을 다룹니다. SSH 인증서(CA), 에이전트 전달, 하드웨어 보안 키, 포트 전달은 다루지 않습니다. 예로 든 출력은 실습 환경의 OpenSSH 10.2p1에서 나온 것이며 버전에 따라 문구가 다를 수 있습니다.

## 참고 자료

- 프로토콜: [RFC 4251 구조](https://www.rfc-editor.org/rfc/rfc4251) · [RFC 4252 인증](https://www.rfc-editor.org/rfc/rfc4252) · [RFC 4253 전송 계층](https://www.rfc-editor.org/rfc/rfc4253)
- OpenSSH 매뉴얼: [ssh(1)](https://man.openbsd.org/ssh.1) · [ssh_config(5)](https://man.openbsd.org/ssh_config.5) · [sshd(8)](https://man.openbsd.org/sshd.8) · [ssh-keygen(1)](https://man.openbsd.org/ssh-keygen.1)
- OpenSSH: [양자내성 암호 설명](https://www.openssh.org/pq.html) · [릴리스 노트](https://www.openssh.com/releasenotes.html)
- 측정과 전환 판단: [EC2 양자내성 SSH 로그인 키](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/)
