# SSH 키 교환과 호스트 키·사용자 키의 원리 퀴즈

> **마지막 업데이트**: 2026년 12월 23일

[본문](../../../networking/beginner/05-ssh-access-key-principles.md) | [실습](../../../labs/networking/beginner/05-ssh-access-key-principles-lab.md) | [과정](../../../networking/beginner/README.md)

출력과 증상을 보고 키 교환, 호스트 키, 사용자 키 가운데 무엇에 관한 내용인지 구분하는 연습입니다. 지문은 `SHA256:AAAA…`처럼 줄여 적었습니다.

1. 접속에 실패했습니다. `ssh -v`에서 중요한 줄만 뽑으니 다음과 같습니다. 옳은 해석은 무엇일까요?

   ```text
   debug1: Host 'server' is known and matches the ED25519 host key.
   debug1: SSH2_MSG_NEWKEYS received
   debug1: Offering public key: id_ed25519 ED25519 SHA256:BBBB… explicit
   lab@server: Permission denied (publickey).
   ```

   - A) 서버가 보낸 호스트 키가 기록과 달라서 클라이언트가 접속을 멈췄다.
   - B) 암호화된 통로는 만들어졌지만 서버가 사용자 키를 받아 주지 않았다.
   - C) 사용자 키가 거부됐으므로 세션 키를 만들지 못해 통신이 암호화되지 않았다.
   - D) 양쪽이 함께 지원하는 키 교환 방식이 없어 협상 단계에서 끝났다.

<details>
<summary>정답 보기</summary>

**정답: B) 암호화된 통로는 만들어졌지만 서버가 사용자 키를 받아 주지 않았다.**

**설명:**
첫 줄에서 서버 확인을 통과했고, `NEWKEYS`에서 세션 키를 쓰기 시작했습니다. 그 뒤에 내민 사용자 키에 `Server accepts key`가 이어지지 않았습니다. 서버의 계정과 `authorized_keys`, 파일 권한, 허용하는 키 종류를 볼 차례입니다. 통신을 암호화하는 것은 세션 키이므로 사용자 키가 거부되어도 암호화는 되어 있습니다.

</details>

2. 서버 콘솔에서 `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`을 실행해 지문을 읽었습니다. 접속 기록의 어느 줄에 나온 지문과 같아야 할까요?

   - A) `Offering public key: id_ed25519 ED25519 SHA256:…`
   - B) `Server accepts key: id_ed25519 ED25519 SHA256:…`
   - C) 세 줄 모두. 한 연결에서는 같은 키를 쓴다.
   - D) `Server host key: ssh-ed25519 SHA256:…`

<details>
<summary>정답 보기</summary>

**정답: D) `Server host key: ssh-ed25519 SHA256:…`**

**설명:**
`/etc/ssh/ssh_host_…`는 서버의 호스트 키입니다. A와 B는 클라이언트가 내민 사용자 키의 지문이라 `ssh-keygen -lf id_ed25519.pub`의 결과와 같아야 합니다. 둘 다 ED25519라서 종류만 보면 헷갈립니다. 어느 줄에 나온 지문인지를 함께 보세요.

</details>

3. 어제까지 잘 되던 서버에서 `REMOTE HOST IDENTIFICATION HAS CHANGED!`가 나옵니다. 가장 먼저 할 일은 무엇일까요?

   - A) SSH가 아닌 경로로 새 지문을 받아 경고의 지문과 비교한다.
   - B) `ssh-keygen -R`로 옛 기록을 지우고 다시 접속해 `yes`를 입력한다.
   - C) 이 서버의 설정에만 `StrictHostKeyChecking no`를 넣고 접속한다.
   - D) 사용자 키를 새로 만들어 `authorized_keys`에 등록한다.

<details>
<summary>정답 보기</summary>

**정답: A) SSH가 아닌 경로로 새 지문을 받아 경고의 지문과 비교한다.**

**설명:**
ssh는 서버를 다시 설치한 것과 누군가 끼어든 것을 구분하지 못합니다. 관리자에게 바꾼 이유를 묻고 지문을 비교해야 알 수 있습니다. B의 명령은 지문을 확인한 **다음에** 쓰면 맞는 방법이지만, 확인 없이 먼저 쓰면 가짜 서버의 키를 새로 기록할 수 있습니다. C는 경고의 원인을 해결하지 않고 검사를 없앱니다. D의 사용자 키는 이 단계와 관계가 없습니다.

</details>

4. 서버를 다시 설치하지 않았습니다. 클라이언트에 `HostKeyAlgorithms ecdsa-sha2-nistp256`을 넣은 뒤부터 같은 경고가 나옵니다. 출력은 다음과 같습니다. 가장 그럴듯한 설명은 무엇일까요?

   ```text
   debug1: Server host key: ecdsa-sha2-nistp256 SHA256:CCCC…
   @    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
   Offending ED25519 key in /home/lab/known_hosts:1
   ```

   - A) 설정을 바꾸자 서버의 ED25519 호스트 키가 ECDSA 키로 변환되었다.
   - B) 사용자 키가 ED25519라서 ECDSA 호스트 키를 쓰는 서버와 맞지 않는다.
   - C) 기록에 없는 종류의 호스트 키를 서버가 보냈다.
   - D) 키 교환이 실패해 이전 키가 다시 쓰였다.

<details>
<summary>정답 보기</summary>

**정답: C) 기록에 없는 종류의 호스트 키를 서버가 보냈다.**

**설명:**
`Server host key`는 ECDSA, `Offending`은 ED25519로 종류가 다릅니다. 서버는 여러 종류의 호스트 키를 함께 가질 수 있고 `known_hosts`에도 종류마다 따로 기록합니다. 설정을 바꾼 시점과도 맞습니다. 그래도 추측으로 끝내지 말고 서버 콘솔에서 ECDSA 지문을 확인한 뒤 기록을 추가합니다.

</details>

5. 접속할 때마다 `connection is not using a post-quantum key exchange algorithm` 안내가 나옵니다. 동료가 "양자내성 사용자 키를 만들어 등록하면 사라진다"고 말합니다. 어떻게 답해야 할까요?

   - A) 맞다. 사용자 키의 종류에 맞춰 키 교환 방식이 정해진다.
   - B) 아니다. 서버가 양자내성 키 교환을 허용하는지 봐야 한다.
   - C) 아니다. 서버의 호스트 키를 양자내성 종류로 새로 만들어야 한다.
   - D) 맞다. 다만 서버가 `authorized_keys`에서 옛 사용자 키를 지워야 사라진다.

<details>
<summary>정답 보기</summary>

**정답: B) 아니다. 서버가 양자내성 키 교환을 허용하는지 봐야 한다.**

**설명:**
키 교환, 호스트 키, 사용자 키는 따로 정해집니다. 하나를 바꿔도 나머지는 그대로입니다. 안내문은 키 교환을 가리키므로 서버의 OpenSSH 버전과 `KexAlgorithms` 설정을 확인합니다. 보통은 서버를 업데이트하면 해결됩니다.

</details>

6. 공격자가 지난달부터 어떤 서버의 SSH 통신을 녹화했습니다. 오늘 그 서버의 **호스트 개인 키**가 유출됐습니다. 접속은 모두 `mlkem768x25519-sha256`으로 키를 교환했습니다. 공격자가 할 수 있게 된 일은 무엇일까요?

   - A) 호스트 개인 키로 세션 키를 계산해 녹화해 둔 통신을 읽는다.
   - B) 호스트 개인 키로 서명해 `authorized_keys`에 등록된 사용자로 로그인한다.
   - C) 로그인 기록에 남은 서명에서 사용자의 개인 키를 계산해 낸다.
   - D) 사용자의 접속을 가로채 그 서버인 척한다.

<details>
<summary>정답 보기</summary>

**정답: D) 사용자의 접속을 가로채 그 서버인 척한다.**

**설명:**
호스트 키가 지키는 것은 서버의 신원입니다. 공격자가 접속을 가로챌 수 있는 위치에 있다면 서버 행세를 할 수 있습니다. 개인 키를 가진 사람은 `known_hosts`와 맞는 서명을 만들 수 있어 경고도 나오지 않습니다. 지난 통신은 연결마다 새로 만든 임시 키로 보호되므로 호스트 키로는 풀 수 없습니다. 로그인 권한은 사용자 개인 키가 있어야 합니다. 유출된 호스트 키는 새로 만들고, 새 지문을 사용자에게 다른 경로로 알려야 합니다.

</details>

7. 새 서버에 로그인하려고 합니다. 관리자가 "서버에 등록할 테니 키를 보내 달라"고 합니다. 무엇을 보내고, 관리자에게 무엇을 받아야 할까요?

   - A) `id_ed25519.pub`을 보내고, 호스트 키의 지문을 받는다.
   - B) `id_ed25519`를 보내고, 서버의 `authorized_keys` 파일을 받는다.
   - C) `id_ed25519.pub`을 보내고, 서버의 호스트 개인 키를 받는다.
   - D) `id_ed25519`와 암호문구를 함께 보내고, 받을 것은 없다.

<details>
<summary>정답 보기</summary>

**정답: A) `id_ed25519.pub`을 보내고, 호스트 키의 지문을 받는다.**

**설명:**
서버는 여러분을 확인할 사용자 **공개** 키가 필요하고, 여러분은 서버를 확인할 호스트 키의 지문이 필요합니다. 서로 반대 방향의 확인이라 주고받는 것도 짝을 이룹니다. 개인 키는 어느 쪽 것이든 보내지 않습니다. 지문을 미리 받아 두면 첫 접속의 질문에 근거를 갖고 답할 수 있습니다.

</details>

8. 두 번 접속한 기록에서 다음 줄만 비교했습니다. 두 접속 사이에 바뀐 것은 무엇일까요?

   ```text
   # 첫 번째
   debug1: kex: algorithm: mlkem768x25519-sha256
   debug1: Server host key: ssh-ed25519 SHA256:AAAA…
   debug1: Server accepts key: id_ed25519 ED25519 SHA256:BBBB… explicit

   # 두 번째
   debug1: kex: algorithm: curve25519-sha256
   debug1: Server host key: ssh-ed25519 SHA256:AAAA…
   debug1: Server accepts key: id_ed25519 ED25519 SHA256:BBBB… explicit
   ```

   - A) 키 교환 방식이 다르므로 다른 서버에 접속했다.
   - B) 키 교환 방식에 맞춰 다른 사용자 키로 로그인했다.
   - C) 키 교환 방식만 바뀌고 서버와 사용자 키는 같다.
   - D) 세션 키는 그대로 쓰고 서명 방식만 바뀌었다.

<details>
<summary>정답 보기</summary>

**정답: C) 키 교환 방식만 바뀌고 서버와 사용자 키는 같다.**

**설명:**
호스트 키와 사용자 키의 지문은 두 번 모두 같습니다. 달라진 것은 `kex: algorithm`뿐입니다. 서버나 클라이언트의 `KexAlgorithms`, 또는 어느 한쪽의 버전이 바뀌었는지 봅니다. D는 틀렸습니다. 세션 키는 키 교환 방식이 같아도 연결할 때마다 새로 만듭니다.

</details>

## 관련 문서

- [SSH 키 교환과 호스트 키·사용자 키의 원리](../../../networking/beginner/05-ssh-access-key-principles.md)
- [SSH 키 교환과 호스트 키·사용자 키 실습](../../../labs/networking/beginner/05-ssh-access-key-principles-lab.md)
- [SSH로 원격 접속하기](../../../networking/beginner/05-ssh-access.md)
