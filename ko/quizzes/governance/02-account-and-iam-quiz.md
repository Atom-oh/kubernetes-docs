# Account 구성과 IAM 경계 퀴즈

> 이 퀴즈는 [Account 구성과 IAM 경계](../../governance/02-account-and-iam.md) 문서의 학습 내용을 테스트합니다.

---

1. Identity Center의100group 한도가 적용되는 범위는?
   - A) 전체 조직의 group
   - B) Account 전체의 모든 group
   - C) 한 Account의 한 Permission Set 또는 한 application에 할당된 group
   - D) 동시 로그인 사용자

<details>
<summary>정답 보기</summary>

**정답: C) 한 Account의 한 Permission Set 또는 한 application에 할당된 group**

**설명:**
Permission Set–Account 조합별 한도입니다. 서로 다른 Permission Set의 group을 합산한 Account 전체 상한이 아니며 ABAC를 무조건 강제하지 않습니다.

</details>

---

2. Shared VPC를 사용하는 Account의 분사를 계획할 때 맞는 설명은?
   - A) 기존 resource가 즉시 전부 삭제됨
   - B) 동일 Organization 요건과 공유 해제 후 생성·교체 제한을 고려해 network 이전을 준비함
   - C) RAM subnet은 외부 조직에도 그대로 공유 가능
   - D) EKS가 자동으로 다른 VPC로 이동함

<details>
<summary>정답 보기</summary>

**정답: B) 동일 Organization 요건과 공유 해제 후 생성·교체 제한을 고려해 network 이전을 준비함**

**설명:**
공유 해제 후 기존 resource는 실행될 수 있지만 새 생성과 managed-service scaling/replacement가 영향을 받습니다. 장기 운영 가능한 독립 경로를 이탈 전에 설계합니다.

</details>

---

3. Shared Cluster에서 다른 Account의 AWS resource에 접근하는 방법은?
   - A) 항상 IAM user key 필요
   - B) Target-role chaining, 지원 resource policy 또는 IRSA 등 요구에 맞는 경로 선택
   - C) 모든 workload에 반드시2개씩 role 생성
   - D) aws-auth만 수정하면 AWS 권한 부여됨

<details>
<summary>정답 보기</summary>

**정답: B) Target-role chaining, 지원 resource policy 또는 IRSA 등 요구에 맞는 경로 선택**

**설명:**
Pod Identity 기본 role의 같은 Account 제약은 모든 요청에 target role을 강제하지 않습니다. EKS를 생성한 Cluster Account와 DB만 소유한 Workload Account도 구분합니다.

</details>

---

4. Access Policy와 Kubernetes RBAC를 함께 쓰면?
   - A) 마지막 설정만 적용
   - B) 허용 권한이 합쳐지고 한쪽으로 다른 쪽을 제한할 수 없음
   - C) 동시 사용 불가
   - D) RBAC가 항상 덮어씀

<details>
<summary>정답 보기</summary>

**정답: B) 허용 권한이 합쳐지고 한쪽으로 다른 쪽을 제한할 수 없음**

**설명:**
의도된 grant와 중복 권한을 검토합니다. 자동 검사는 유용하지만 API 사용의 필수 조건은 아닙니다.

</details>

---

5. Member Account에 security 대체 연락처가 없습니다. AWS Organizations로 중앙에서 설정하는 방법은?
   - A) Organizations는 member 연락처를 바꿀 수 없으므로 각 member Account의 root user로만 로그인해 설정
   - B) AWS Account Management trusted access를 켠 뒤 management 또는 delegated admin Account에서 `put-alternate-contact --account-id` 실행
   - C) management Account의 대체 연락처를 기존 member Account와 이후 생성되는 모든 Account에 자동 복사하는 SCP를 연결
   - D) AWS는 보안 알림을 root 이메일에만 보내므로 각 member의 root 이메일을 보안 팀 alias로 교체해 모든 알림을 받도록 함

<details>
<summary>정답 보기</summary>

**정답: B) AWS Account Management trusted access를 켠 뒤 management 또는 delegated admin Account에서 `put-alternate-contact --account-id` 실행**

**설명:**
Organization의 all features도 필요합니다. management Account는 자기 ID를 지정할 수 없어 `--account-id` 없이 직접 설정합니다. 대체 연락처는 root 이메일에 추가되며 root 이메일은 계속 모든 연락을 받습니다. SCP는 연락처를 설정하지 않습니다.

</details>

---

6. 한 Region에서 `aws ec2 modify-instance-metadata-defaults --http-tokens required`를 실행하면?
   - A) 모든 Region의 기존 instance가 즉시 IMDSv2로 전환됨
   - B) 해당 Region의 새 instance 기본값이 IMDSv2가 되고 기존 instance 설정은 유지됨
   - C) IMDSv1으로 받은 credential을 사용하는 API 호출이 조직 전체에서 거부됨
   - D) 해당 Region의 새 instance에서 metadata endpoint가 꺼져 Pod와 노드 agent가 더 이상 노드 credential을 읽을 수 없음

<details>
<summary>정답 보기</summary>

**정답: B) 해당 Region의 새 instance 기본값이 IMDSv2가 되고 기존 instance 설정은 유지됨**

**설명:**
기본값은 실행 시 재정의할 수 있으며, `--http-tokens-enforced enabled`를 써야 조건에 맞지 않는 실행이 실패합니다. 남은 instance는 `ImdsV1Enabled`, 실제 IMDSv1 호출은 `MetadataNoToken`으로 찾고 `modify-instance-metadata-options`로 바꿉니다. IMDSv1 credential 거부는 이 설정이 아니라 `NumericLessThan` `{"ec2:RoleDelivery": "2.0"}` Deny 조건입니다.

</details>
