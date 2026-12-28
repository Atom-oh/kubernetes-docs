# EKS workload ID의 발급, 접근 제어와 외부 API 인증 퀴즈

1. 같은 ServiceAccount를 쓰는 Pod 3개가 기본 template의 ID를 받습니다. 결과는 무엇입니까?
   - A) ID를 받지 못한다
   - B) 세 Pod의 ID가 같다
   - C) Pod 이름마다 다른 ID
   - D) node마다 다른 ID

<details>
<summary>정답 보기</summary>

**정답: B) 세 Pod의 ID가 같다**

**설명:**
기본 경로는 ServiceAccount 단위입니다.

</details>

2. 버킷 정책에서 함께 확인해야 하는 두 조건 키는 무엇입니까?
   - A) `aws:PrincipalArn`과 `s3:prefix`
   - B) `sts:RoleSessionName`과 `aws:Region`
   - C) `aws:OriginIdentity/Subject`와 `aws:OriginIdentity/Issuer`
   - D) `aws:SourceIp`와 `aws:UserAgent`

<details>
<summary>정답 보기</summary>

**정답: C) `aws:OriginIdentity/Subject`와 `aws:OriginIdentity/Issuer`**

**설명:**
이름은 provider 안에서만 고유합니다.

</details>

3. attestation 정책에서 workload를 제외했습니다. 실행 중인 Pod에 대해 옳은 것은 무엇입니까?
   - A) 즉시 모든 token이 취소된다
   - B) JWT만 즉시 실패한다
   - C) Pod가 자동 삭제된다
   - D) 세션 갱신 전까지 최대 6시간 ID를 유지할 수 있다

<details>
<summary>정답 보기</summary>

**정답: D) 세션 갱신 전까지 최대 6시간 ID를 유지할 수 있다**

**설명:**
이미 발급한 자격 증명은 취소할 수 없습니다.

</details>

4. AWS 호출은 유지하면서 새 JWT만 막으려면 어떻게 합니까?
   - A) 역할에서 해당 Subject와 Issuer의 `sts:GetWebIdentityToken`을 Deny
   - B) attestation 정책에서 제외
   - C) provider 삭제
   - D) template 삭제

<details>
<summary>정답 보기</summary>

**정답: A) 역할에서 해당 Subject와 Issuer의 `sts:GetWebIdentityToken`을 Deny**

**설명:**
다른 방법은 AWS 자격 증명까지 영향을 줍니다.

</details>

5. 외부 서비스가 JWT의 서명을 검증했습니다. 추가로 반드시 해야 하는 것은 무엇입니까?
   - A) CSR을 요청
   - B) `iss`, `aud`, `exp`, `sub`를 확인해 허용 여부를 판단
   - C) AWS에 매번 문의
   - D) token을 log에 저장

<details>
<summary>정답 보기</summary>

**정답: B) `iss`, `aud`, `exp`, `sub`를 확인해 허용 여부를 판단**

**설명:**
서명은 발급 사실만 알려 줍니다.

</details>

[본문으로 돌아가기](../../security/22-eks-workload-identity-for-agents.md)
