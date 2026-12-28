# Pod의 Node 자격 증명 접근 차단과 세션 회수 퀴즈

1. Pod Identity를 쓰는 Pod의 IMDS 경로에 대한 설명으로 맞는 것은?
   - A) Pod Identity가 경로를 자동 차단한다
   - B) Node role이 삭제된다
   - C) IMDSv1만 차단된다
   - D) 별도로 막지 않으면 Node role 자격 증명도 받을 수 있다

<details>
<summary>정답 보기</summary>

**정답: D) 별도로 막지 않으면 Node role 자격 증명도 받을 수 있다**

**설명:**
SDK가 전용 role을 먼저 쓸 뿐입니다.

</details>

2. hop limit 1로 막히지 않는 것은?
   - A) hostNetwork Pod
   - B) 일반 Pod의 IMDSv2 token 요청
   - C) 모든 namespace의 일반 Pod
   - D) IRSA를 쓰는 일반 Pod

<details>
<summary>정답 보기</summary>

**정답: A) hostNetwork Pod**

**설명:**
hostNetwork는 Node network를 그대로 씁니다.

</details>

3. 발급 시각 Deny를 먼저 붙이고 IMDS를 열어 두면?
   - A) 아무 자격 증명도 발급되지 않는다
   - B) 새 자격 증명을 다시 받을 수 있다
   - C) Node가 NotReady가 된다
   - D) role이 비활성화된다

<details>
<summary>정답 보기</summary>

**정답: B) 새 자격 증명을 다시 받을 수 있다**

**설명:**
새 세션은 cutoff 이후에 발급됩니다. 차단이 먼저입니다.

</details>

4. 세션 회수 뒤 kubectl get nodes가 모두 Ready라면?
   - A) 회수가 실패했다
   - B) S3 접근은 정상이다
   - C) 새 Pod를 띄워 image pull·IP·Pod Identity를 확인해야 한다
   - D) 정상이므로 조치가 없다

<details>
<summary>정답 보기</summary>

**정답: C) 새 Pod를 띄워 image pull·IP·Pod Identity를 확인해야 한다**

**설명:**
GetCallerIdentity는 거부되지 않아 Ready가 유지됩니다.

</details>

[본문으로 돌아가기](../../security/30-node-credential-exposure-response.md)
